---
name: add-recipe
description: 在 Notion 食譜主表新增一道食譜，自動套用模板、填入食材與步驟，並同步更新食譜材料表。
triggers:
  - /新增食譜
---

# /新增食譜 — 新增食譜到 Notion

## Notion 相關資訊

- **食譜主表 Collection**：`collection://<RECIPE_COLLECTION_ID>`
- **食譜材料表 Collection**：`collection://<INGREDIENT_COLLECTION_ID>`
- **模板 ID**：`<RECIPE_TEMPLATE_ID>`（名稱：新頁面）

## 頁面格式（標準食譜模板）

```
## 📌 基本資訊
| 項目 | 內容 |
| 人份 | X 人份 |
| 烹調時間 | XX 分鐘 |
| 來源 | [URL](URL) |

---

## 🥩 主食材
| 食材名稱 | 份量 |（表格，第一列為標題列）

---

## 🧂 醃料       ← 若無則刪除；可改為「高湯」等其他名稱
| 食材名稱 | 份量 |

---

## 🍶 調味料
| 食材名稱 | 份量 |

---

## 👨‍🍳 烹飪步驟
1. ...

---

## 📝 筆記
**保存方式** / **變化版本** / **下次改良想法**
```

**份量格式統一：** `數量 + 空格 + 單位`，例如 `300 g`、`2 顆`、`1 大匙`、`適量`。

## 執行步驟

### Step 1：確認食譜資訊

若使用者提供來源 URL（如 iCook、YouTube 等），先用 WebFetch 抓取頁面，取得食材清單與烹飪步驟。
若無來源 URL，直接向使用者詢問。

### Step 2：決定食譜屬性

| 屬性 | 可選值 |
|---|---|
| `類型` | 早餐 / 午餐 / 晚餐 / 點心 / 湯品 |
| `難度` | 簡單 / 普通 / 進階 |
| `烹調時間` | 15分鐘內 / 30分鐘內 / 30-60分鐘 / 60分鐘以上 |
| `標籤` | 常備菜 / 減醣 / 快速料理 / 家常 / 節慶（可複選）|
| `人份` | 數字 |

### Step 3：在食譜主表建立新頁面

使用 `notion-create-pages` 建立新頁面：
- Collection：`collection://<RECIPE_COLLECTION_ID>`
- 設定屬性：食譜名稱、類型、難度、烹調時間、標籤、來源、人份

記錄回傳的 `page_id`，後續步驟需用到。

### Step 4：套用食譜模板

使用 `notion-update-page` 的 `apply_template` 指令：
- `page_id`：Step 3 取得的 page_id
- `template_id`：`<RECIPE_TEMPLATE_ID>`

### Step 5：填入實際食譜內容

使用 `notion-update-page` 的 `replace_content` 指令填入完整內容。

### Step 6：同步更新食譜材料表（upsert 邏輯）

> 食譜材料表是**主食材清單**：每種食材只有一筆，可關聯多道食譜。
> 因此新增食譜時，需對每個食材做「查找或建立」（upsert）。

對此食譜的每一項食材（主食材、醃料、調味料全部段落）：

**1. 先搜尋食譜材料表是否已有此食材：**
- 使用 `notion-search` 或查詢 collection，搜尋 `項目名稱` = 食材名稱
- 名稱比對請精確匹配（原文照抄，包含括號等特殊字元）

**2a. 若已存在 → 更新：**
- 使用 `notion-update-page` 在該食材的 `📖 食譜主表` 欄位加入新食譜的 page_id
- （保留既有的其他食譜關聯，僅新增，不覆蓋）

**2b. 若不存在 → 建立：**
- 使用 `notion-create-pages` 建立新條目：
  - Collection：`collection://<INGREDIENT_COLLECTION_ID>`
  - `項目名稱`（title）：食材名稱（原文照抄，不加食譜名稱前綴）
  - `📖 食譜主表`（relation）：新食譜的 page_id

### Step 7：完成確認

```
✅ 食譜「[名稱]」已成功新增！

📖 食譜主表：已建立頁面
🍆 食譜材料表：新建 X 筆、更新 Y 筆食材
🔗 Notion 連結：[頁面 URL]
```

## 注意事項

- 食譜名稱盡量與 iCook 等來源的名稱保持一致
- 若來源頁面有版權保護無法抓取，請使用者手動提供食材與步驟
- Step 6 的 upsert 邏輯很重要：若直接 create 新條目，會造成食材重複建檔
