#!/usr/bin/env python3
"""
fix_ingredients.py - 修正食譜材料表（精簡版）

使用時機: 食譜材料表出現異常時，砍掉重新建立新的食材關聯表
使用方式:
  1. 取得 Notion Integration Token（https://www.notion.so/my-integrations）
  2. 確認 Token 有存取「The Organized Kitchen」頁面的權限
  3. 執行:
       export NOTION_TOKEN=<YOUR_TOKEN>
       pip install requests
       python fix_ingredients.py

資料模型說明：
  食譜材料表是「主食材清單」，每種食材只建立一筆，可關聯多道食譜。
  例如「雞蛋」→ 關聯食譜：[菠菜雞胸義大利麵, 番茄炒蛋, ...]

步驟：
  Step 1 - 封存食譜材料表中所有現有條目
  Step 2 - 從食譜主表抓取所有食譜頁面
  Step 3 - 解析每篇食譜的食材，建立 {食材名稱: [食譜ID, ...]} 對照表
  Step 4 - 每種食材建立一筆，關聯所有包含該食材的食譜
"""

import os
import sys
import time
import requests

# ── 設定 ────────────────────────────────────────────────────────────────────

NOTION_TOKEN = os.environ.get("NOTION_TOKEN", "")
API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"

# Notion 資料庫的 REST API Page ID
# 注意：這與 MCP 使用的 collection:// ID 不同，需從 Notion 頁面 URL 取得
INGREDIENT_DB_ID = os.environ.get("INGREDIENT_DB_ID", "")  # 食譜材料表
RECIPE_DB_ID = os.environ.get("RECIPE_DB_ID", "")  # 食譜主表

# 頁面屬性列的名稱（食譜頁最頂端的「資料庫屬性表」會包含這些，需跳過）
PROPERTY_ROW_NAMES = {
    "人份", "烹調方式", "烹調時間", "難度", "評分",
    "標籤", "類型", "來源", "項目", "內容", "分鐘",
}

# API 速率限制（Notion 免費版每秒最多 3 個請求）
RATE_LIMIT_DELAY = 0.4  # 秒

# ── HTTP 工具 ────────────────────────────────────────────────────────────────

def headers() -> dict:
    """Return Notion API request headers.

    Returns:
        標準 Notion API headers dict。
    """
    return {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


def api_get(
    path: str,
    params: dict = None,
) -> dict:
    """GET request to Notion API，遇到 429 自動重試。

    Args:
        path: API 路徑，例如 /blocks/{id}/children。
        params: Query parameters dict。

    Returns:
        Notion API 回傳的 JSON dict。
    """
    url = f"{API_BASE}{path}"
    for _ in range(5):
        resp = requests.get(url, headers=headers(), params=params, timeout=30)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", "2"))
            print(f"    [Rate limit] 等待 {wait}s...")
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(f"GET {url} 失敗，已達最大重試次數")


def api_post(
    path: str,
    body: dict,
) -> dict:
    """POST request to Notion API，遇到 429 自動重試。

    Args:
        path: API 路徑，例如 /databases/{id}/query。
        body: Request body dict。

    Returns:
        Notion API 回傳的 JSON dict；失敗時回傳 {}。
    """
    url = f"{API_BASE}{path}"
    for _ in range(5):
        resp = requests.post(url, headers=headers(), json=body, timeout=30)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", "2"))
            print(f"    [Rate limit] 等待 {wait}s...")
            time.sleep(wait)
            continue
        if not resp.ok:
            print(f"    [ERROR] POST {url}: {resp.status_code} {resp.text[:300]}")
            return {}
        return resp.json()
    raise RuntimeError(f"POST {url} 失敗，已達最大重試次數")


def api_patch(
    path: str,
    body: dict,
) -> dict:
    """PATCH request to Notion API，遇到 429 自動重試。

    Args:
        path: API 路徑，例如 /pages/{id}。
        body: Request body dict。

    Returns:
        Notion API 回傳的 JSON dict；失敗時回傳 {}。
    """
    url = f"{API_BASE}{path}"
    for _ in range(5):
        resp = requests.patch(url, headers=headers(), json=body, timeout=30)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", "2"))
            print(f"    [Rate limit] 等待 {wait}s...")
            time.sleep(wait)
            continue
        if not resp.ok:
            print(f"    [ERROR] PATCH {url}: {resp.status_code} {resp.text[:300]}")
            return {}
        return resp.json()
    raise RuntimeError(f"PATCH {url} 失敗，已達最大重試次數")

# ── 工具函式 ─────────────────────────────────────────────────────────────────

def rich_text_to_str(rich_text_array: list) -> str:
    """將 Notion rich text array 轉為純文字。

    Args:
        rich_text_array: Notion API 回傳的 rich_text 陣列。

    Returns:
        合併後的純文字字串。
    """
    return "".join(rt.get("plain_text", "") for rt in rich_text_array)

# ── Step 1: 封存現有條目 ─────────────────────────────────────────────────────

def archive_all_ingredients() -> int:
    """封存食譜材料表中的所有頁面（軟刪除，可復原）。

    Returns:
        封存的頁面數量。
    """
    print("=" * 60)
    print("Step 1: 封存食譜材料表中所有現有條目")
    print("=" * 60)

    archived = 0
    has_more = True
    next_cursor = None

    while has_more:
        body = {"page_size": 100}
        if next_cursor:
            body["start_cursor"] = next_cursor

        result = api_post(f"/databases/{INGREDIENT_DB_ID}/query", body)
        pages = result.get("results", [])

        for page in pages:
            page_id = page["id"]
            api_patch(f"/pages/{page_id}", {"archived": True})
            archived += 1
            print(f"  封存 {archived}: {page_id}")
            time.sleep(RATE_LIMIT_DELAY)

        has_more = result.get("has_more", False)
        next_cursor = result.get("next_cursor")

    print(f"\n共封存 {archived} 筆資料。\n")
    return archived

# ── Step 2: 取得所有食譜頁面 ─────────────────────────────────────────────────

def get_all_recipes() -> list:
    """從食譜主表取得所有食譜，排除「新頁面」模板。

    Returns:
        list of dict，每筆包含 id、url、name。
    """
    print("=" * 60)
    print("Step 2: 從食譜主表抓取所有食譜")
    print("=" * 60)

    recipes = []
    has_more = True
    next_cursor = None

    while has_more:
        body = {"page_size": 100}
        if next_cursor:
            body["start_cursor"] = next_cursor

        result = api_post(f"/databases/{RECIPE_DB_ID}/query", body)

        for page in result.get("results", []):
            title_arr = page["properties"].get("食譜名稱", {}).get("title", [])
            name = rich_text_to_str(title_arr).strip()

            if name and name != "新頁面":
                recipes.append({
                    "id": page["id"],
                    "url": page["url"],
                    "name": name,
                })
                print(f"  ✓ {name}")

        has_more = result.get("has_more", False)
        next_cursor = result.get("next_cursor")

    print(f"\n共找到 {len(recipes)} 篇食譜。\n")
    return recipes

# ── Step 3: 解析食譜頁面，建立食材對照表 ─────────────────────────────────────

def get_block_children(block_id: str) -> list:
    """取得某個 block 的所有子 block（自動分頁）。

    Args:
        block_id: Notion block 或 page 的 ID。

    Returns:
        所有子 block 的 list。
    """
    children = []
    has_more = True
    next_cursor = None

    while has_more:
        params = {"page_size": 100}
        if next_cursor:
            params["start_cursor"] = next_cursor

        result = api_get(f"/blocks/{block_id}/children", params=params)
        children.extend(result.get("results", []))
        has_more = result.get("has_more", False)
        next_cursor = result.get("next_cursor")

    return children


def extract_ingredient_names(
    page_id: str,
    recipe_name: str,
) -> list:
    """解析食譜頁面中所有食材表格，抽出食材名稱清單（原文照抄）。

    食譜頁面的 block 結構：
      - 最頂端：資料庫屬性表（人份/烹調方式/來源等）→ 必須跳過第一個 table
      - Heading / Callout：段落標題（主食材/醃料/調味料等）
      - 各段落下方的 table block：才是真正的食材表

    同時過濾掉明確是屬性列的行（PROPERTY_ROW_NAMES）。
    同一篇食譜內若同一食材出現在多個段落，只回傳一次（在 build_ingredient_map
    層級合併跨食譜的關聯，不需要重複的食譜 ID）。

    Args:
        page_id: 食譜頁面的 Notion page ID。
        recipe_name: 食譜名稱，僅用於 log 顯示。

    Returns:
        食材名稱字串的 list，原文照抄、不加前綴、同食譜內不重複。
    """
    ingredient_names = []
    seen_in_this_recipe: set[str] = set()
    first_table_skipped = False

    def process_table(table_block: dict) -> None:
        """解析單一 table block，抽出食材名稱。

        Args:
            table_block: Notion table block dict。
        """
        table_id = table_block["id"]
        rows = get_block_children(table_id)
        time.sleep(RATE_LIMIT_DELAY)

        header_skipped = False

        for row in rows:
            if row["type"] != "table_row":
                continue

            cells = row["table_row"]["cells"]
            if not cells:
                continue

            name = rich_text_to_str(cells[0]).strip()

            if not name:
                continue

            # 跳過標題列（食材名稱、材料等欄位標題）
            if not header_skipped and any(
                k in name for k in ["食材", "材料", "名稱", "項目"]
            ):
                header_skipped = True
                continue

            # 跳過資料庫屬性名稱
            if name in PROPERTY_ROW_NAMES:
                continue

            # 同食譜內去重（例如蒜頭同時出現在主食材與調味料段落）
            if name in seen_in_this_recipe:
                continue

            seen_in_this_recipe.add(name)
            ingredient_names.append(name)

    blocks = get_block_children(page_id)
    time.sleep(RATE_LIMIT_DELAY)

    for block in blocks:
        btype = block["type"]

        if btype == "table":
            if not first_table_skipped:
                # 跳過第一張表：頁面頂端的資料庫屬性表（人份/烹調方式/來源）
                first_table_skipped = True
                continue
            process_table(block)

        # 遞迴處理有子 block 的 block（toggle、column 等）
        if block.get("has_children") and btype not in ("table", "table_row"):
            child_blocks = get_block_children(block["id"])
            time.sleep(RATE_LIMIT_DELAY)
            for child in child_blocks:
                if child["type"] == "table":
                    if not first_table_skipped:
                        first_table_skipped = True
                        continue
                    process_table(child)

    return ingredient_names


def build_ingredient_map(recipes: list) -> dict:
    """遍歷所有食譜，建立「食材名稱 → 食譜ID清單」的對照表。

    資料模型：每種食材只建一筆，可關聯多道食譜。
    例如：{"雞蛋": ["recipe_id_1", "recipe_id_2"], "蒜頭": [...], ...}

    Args:
        recipes: 食譜 list，每筆包含 id、url、name。

    Returns:
        dict，key 為食材名稱，value 為包含此食材的食譜 ID list。
    """
    print("=" * 60)
    print("Step 3: 解析所有食譜，建立食材對照表")
    print("=" * 60)

    # {食材名稱: [食譜ID, ...]}
    ingredient_map: dict[str, list[str]] = {}
    skipped_recipes = []

    for recipe in recipes:
        print(f"\n▶ {recipe['name']}")
        names = extract_ingredient_names(recipe["id"], recipe["name"])

        if not names:
            print(f"  ⚠️  未找到任何食材（請確認食譜格式）")
            skipped_recipes.append(recipe["name"])
            continue

        print(f"  找到 {len(names)} 項食材")
        for name in names:
            if name not in ingredient_map:
                ingredient_map[name] = []
            # 同一食材不重複關聯同一食譜
            if recipe["id"] not in ingredient_map[name]:
                ingredient_map[name].append(recipe["id"])

    print(f"\n共找到 {len(ingredient_map)} 種不重複食材。")
    if skipped_recipes:
        print(f"未找到食材的食譜（{len(skipped_recipes)} 篇）：")
        for r in skipped_recipes:
            print(f"  - {r}")
    print()

    return ingredient_map

# ── Step 4: 建立食材條目 ──────────────────────────────────────────────────────

def create_ingredient_entry(
    ingredient_name: str,
    recipe_ids: list,
) -> bool:
    """在食譜材料表建立單筆食材條目，關聯到所有包含此食材的食譜。

    欄位設計：
      - 項目名稱（title）：食材名稱，原文照抄，不加食譜前綴
      - 📖 食譜主表（relation）：包含此食材的所有食譜頁面 ID

    Args:
        ingredient_name: 食材名稱字串。
        recipe_ids: 包含此食材的食譜 ID list（可多個）。

    Returns:
        True 表示建立成功，False 表示失敗。
    """
    body = {
        "parent": {"database_id": INGREDIENT_DB_ID},
        "properties": {
            "項目名稱": {
                "title": [{"text": {"content": ingredient_name}}]
            },
            "📖 食譜主表": {
                "relation": [{"id": rid} for rid in recipe_ids]
            },
        },
    }

    result = api_post("/pages", body)
    return bool(result.get("id"))


def create_all_ingredients(ingredient_map: dict) -> None:
    """根據食材對照表，逐一建立食材條目。

    Args:
        ingredient_map: {食材名稱: [食譜ID, ...]} 對照表。
    """
    print("=" * 60)
    print("Step 4: 建立食材條目")
    print("=" * 60)

    total_created = 0
    total_failed  = 0

    for ingredient_name, recipe_ids in ingredient_map.items():
        ok = create_ingredient_entry(ingredient_name, recipe_ids)
        if ok:
            total_created += 1
            recipe_count = len(recipe_ids)
            print(f"  ✓ {ingredient_name}（關聯 {recipe_count} 道食譜）")
        else:
            total_failed += 1
            print(f"  ✗ 建立失敗：{ingredient_name}")
        time.sleep(RATE_LIMIT_DELAY)

    print("\n" + "=" * 60)
    print("完成！")
    print(f"  成功建立：{total_created} 筆")
    print(f"  建立失敗：{total_failed} 筆")
    print("=" * 60)

# ── 主程式 ───────────────────────────────────────────────────────────────────

def main() -> None:
    """主程式入口：驗證 Token → 封存舊資料 → 建立食材對照表 → 建立新條目。"""
    if not NOTION_TOKEN:
        print("錯誤：請先設定 NOTION_TOKEN 環境變數")
        print("  export NOTION_TOKEN=<YOUR_TOKEN>")
        sys.exit(1)

    print("🍳 食譜材料表修正腳本")
    print("   Token: (hidden)")
    print()

    # 驗證 Token
    try:
        me = api_get("/users/me")
        print(f"✓ 已連線 Notion（使用者：{me.get('name', 'unknown')}）\n")
    except Exception as e:
        print(f"✗ 無法連線 Notion API：{e}")
        sys.exit(1)

    # Step 1：封存現有條目
    archive_all_ingredients()

    # Step 2：取得所有食譜
    recipes = get_all_recipes()
    if not recipes:
        print("未找到任何食譜，結束。")
        sys.exit(0)

    # Step 3：遍歷所有食譜，建立食材 → 食譜ID 對照表
    ingredient_map = build_ingredient_map(recipes)
    if not ingredient_map:
        print("未找到任何食材，結束。")
        sys.exit(0)

    # Step 4：建立食材條目
    create_all_ingredients(ingredient_map)


if __name__ == "__main__":
    main()
