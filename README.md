# 🍳 Organized Kitchen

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

```bash
pip install requests
cp .env.example .env   # 填入你的值
export $(grep -v '^#' .env | xargs)
python fix_ingredients.py
```

## 安全提醒

- 公開版已移除所有真實 ID 與 Token。
- 不要把 `.env` 或 `.claude/settings.local.json` 上傳。
