# 🍳 Organized Kitchen

## 為什麼做這個專案

外食族養成煮飯的習慣非常困難，難在無法持之以恆，常常一時興起為了煮某道菜，買了食材，煮完當餐後卻不知道剩下的食材該煮什麼菜。
如果有個AI助手可以最大化我買的食材 X 我會煮的飯 就好了！！比起沒有組織又充滿混亂的大雄餐廳，Organized Kitchen 不僅舒爽又充滿成就感！
這個專案目的就是協助你每週規劃菜單、生成採買清單、追蹤伙食費。所有資料存於 Notion（The Organized Kitchen）。

## 簡介

用 Claude Code + Notion MCP 打造的智慧廚房助手：每週自動選菜、算採買差額、追蹤伙食費。
所有資料存在 Notion，Claude 透過 Notion MCP 讀寫。

## 功能

| 指令 | 做什麼 |
|---|---|
| `/規劃` | 從食譜庫選本週晚餐（剩菜當隔天午餐），優先用快到期食材，寫入「週計畫」 |
| `/採買` | 菜單 − 冰箱庫存 = 採買清單，寫入 Notion |
| `/週報` | 統計本週採買清單的實際花費 |
| `/新增食譜` | 新增食譜並同步更新食譜材料表 |

排程任務（`scheduled-tasks/`）：
- `sunday-planner`：每週日 08:00 自動執行 `/規劃` + `/採買`
- `wednesday-reminder`：週三提醒

## 專案結構

```
SKILL.md                  # 總入口 skill（資料庫對照表）
skills/                   # 四個指令各自的 skill
scheduled-tasks/          # 排程任務
fix_ingredients.py        # 用 Notion REST API 重建食譜材料表的腳本
.env.example              # 環境變數範本
```

## 資料表設計（Notion 5 個資料庫）

> 以下欄位依 skill 文件整理。截圖因含個人食譜與花費，未放入。

| 資料庫 | 用途 | 主要欄位 |
|---|---|---|
| 📖 食譜主表 | 所有食譜 | 食譜名稱（title）、類型、難度、烹調時間、標籤、來源、人份、喜歡程度（⭐） |
| 🍆 食譜材料表 | 食材總索引，**每種食材只有一筆** | 項目名稱（title）、📖 食譜主表（relation，可多個） |
| 🧊 冰箱庫存 | 家裡現有食材 | 食材名稱、數量、單位、到期日、存放位置（冷藏/冷凍/常溫） |
| 📅 週計畫 | 本週每天的晚餐 | 日期（title）、星期、週次（`2026-W16`）、晚餐（relation → 食譜主表） |
| 🛒 採買清單 | 要買的東西與花費 | 食材名稱、需要數量、冰箱現有、需採買量、單位、分類、採買日期、關聯食譜、已購買、最後花費 |

### 關聯圖

```mermaid
erDiagram
    食譜主表 ||--o{ 食譜材料表 : "每種食材連到多道食譜"
    食譜主表 ||--o{ 週計畫 : "晚餐"
    食譜材料表 ||--o{ 採買清單 : "關聯食譜"
    冰箱庫存 }o--o{ 採買清單 : "比對庫存算差額"
```

### 食譜材料表的資料長相

```
雞蛋     → 食譜主表：[番茄炒蛋, 滑蛋蝦仁, ...]
蒜頭     → 食譜主表：[番茄炒蛋, 宮保雞丁, ...]
```

- 好處：冰箱有「雞蛋」，一查就知道哪些食譜用得到它。
- 數量不存在這張表，要看份量時直接讀食譜頁面。

### 食譜頁面格式

每篇食譜頁面的結構固定：基本資訊 → 🥩 主食材 → 🧂 醃料（可省略）→ 🍶 調味料 → 👨‍🍳 步驟 → 📝 筆記。
食材表第一列是標題，份量格式統一為「數量 + 空格 + 單位」，例如 `300 g`、`2 顆`、`適量`。

## 實際使用方式

### 每週流程

```mermaid
sequenceDiagram
    participant 我
    participant Claude
    participant Notion
    Note over 我,Notion: 週日 08:00 排程自動跑，也可手動
    我->>Claude: /規劃
    Claude->>Notion: 讀冰箱庫存（到期日）、上週菜單、食譜
    Claude->>我: 建議本週晚餐，說明選擇原因
    我->>Claude: 確認
    Claude->>Notion: 寫入週計畫
    我->>Claude: /採買
    Claude->>Notion: 讀本週菜單、食材份量、冰箱庫存
    Claude->>我: 顯示採買清單（菜單 − 庫存）
    我->>Claude: 確認
    Claude->>Notion: 寫入採買清單
    Note over 我: 去買菜，在 Notion 勾「已購買」、填「最後花費」
    Note over Claude: 週三 07:00 提醒補買葉菜、海鮮
    我->>Claude: /週報
    Claude->>Notion: 讀採買清單的花費
    Claude->>我: 本週總花費、分次、分類
```

### 各指令怎麼用

| 情境 | 做法 |
|---|---|
| 規劃本週菜單 | 輸入 `/規劃`，Claude 會先問「本週哪幾天要煮」：無外食 → 5 天；有外食 → 2–3 天 |
| 產生採買清單 | 輸入 `/採買`，確認清單後才會寫入 Notion |
| 新增食譜 | 輸入 `/新增食譜` 並貼上來源網址（或手動給食材與步驟），會同步更新食譜材料表 |
| 看伙食費 | 輸入 `/週報`；`/週報 上週` 看上週 |
| 更新冰箱庫存 | 直接在 Notion 編輯「冰箱庫存」資料庫（Claude 不會幫你改） |

### 設計重點

- **午餐剩菜模式**：晚餐煮 2–3 人份，剩菜當隔天午餐。
- **兩趟採買**：週日大採買；週三只補買放久會壞的（葉菜、海鮮）。
- **優先用快到期食材**：3 天內到期的先用。
- **評分**：⭐⭐⭐⭐ 以上優先，每週最多 1 道 ⭐⭐⭐。
- **不重複上週菜色**。
- **寫入前一定先給你確認**（週日自動排程除外）。

### 使用小提醒

- `/週報` 要有「最後花費」才算得出來，買完記得填。
- Notion MCP 無法刪除頁面，所以 `/規劃` 是「清空舊欄位再寫入」。
- 讀冰箱庫存請用 `notion-fetch`，`notion-search` 對 collection 不穩定。

## 使用前設定

1. 在 Notion 建立 5 個資料庫：食譜主表、食譜材料表、冰箱庫存、週計畫、採買清單。
2. 連接 Notion MCP 到 Claude Code。
3. 把 `SKILL.md` 與 `skills/*/SKILL.md` 裡的佔位符換成你自己的 ID：

| 佔位符 | 意思 |
|---|---|
| `<RECIPE_COLLECTION_ID>` | 食譜主表的 MCP collection ID |
| `<INGREDIENT_COLLECTION_ID>` | 食譜材料表 |
| `<FRIDGE_COLLECTION_ID>` / `<FRIDGE_PAGE_ID>` | 冰箱庫存（資料庫 / 頁面） |
| `<WEEKLY_PLAN_COLLECTION_ID>` / `<WEEKLY_PLAN_PAGE_ID>` | 週計畫 |
| `<SHOPPING_LIST_COLLECTION_ID>` | 採買清單 |
| `<RECIPE_TEMPLATE_ID>` | 食譜頁面模板 ID |

> MCP 用的 `collection://` ID 和 Notion REST API 用的頁面 ID **不一樣**。

## 執行 fix_ingredients.py

使用時機：食譜材料表出現異常時，砍掉重新建立新的食材關聯表。

```bash
pip install requests
cp .env.example .env   # 填入你的值
export $(grep -v '^#' .env | xargs)
python fix_ingredients.py
```

## 安全提醒

- 公開版已移除所有真實 ID 與 Token。
- 不要把 `.env` 或 `.claude/settings.local.json` 上傳。
