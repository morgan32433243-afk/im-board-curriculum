# im-board-curriculum：Pocket Medicine 內科專科考試學習課表

以 Pocket Medicine 第 9 版的章節為綱，每天自動產生 4 篇疾病學習筆記，依書本順序一科一科涵蓋約 300 個疾病。
筆記產生、寫入 Obsidian、寄信等能力沿用 `~/medical-answer-email-workflow`（只呼叫，不修改該專案）。

## 目前進度
- [x] 第一階段：從私有 Pocket 索引擷取章節、建立 308 題疾病清單並逐題驗證頁碼 → 待使用者審核 `curriculum/疾病清單審核.md`
- [ ] 第二階段：試跑 3 題（暫存 vault，不寫正式筆記、不寄信）
- [ ] 第三階段：每日排程（4 題／天、Claude／Codex 輪流、每篇寄信）、Obsidian 進度總表、Discord 每日摘要

## 已決定（2026-12-05，使用者）
- 獨立新專案；課表細到約 300 個疾病；照書本順序一科一科來。
- 每天 4 題、引擎輪流、每篇都寄信。
- 接受每天把相關的數頁 Pocket Medicine 內容送到雲端模型。
- 已有同主題筆記者補充原筆記，不另建新筆記（`curriculum/existing_notes.yaml`）。

## 檔案
| 檔案 | 用途 |
|---|---|
| `curriculum/diseases.yaml` | 課表來源：科別 → 章節 → 疾病［中文、英文、搜尋詞］，書本順序 |
| `curriculum/existing_notes.yaml` | 已有筆記的對應（改為補充） |
| `curriculum/疾病清單審核.md` | 由腳本產生的審核清單（只含名稱、資料夾、PDF 頁碼） |
| `scripts/extract_candidates.py` | 從索引目錄頁與章節標題擷取章節頁碼範圍 → `data/candidates.json` |
| `scripts/verify_curriculum.py` | 驗證每題的搜尋詞確實出現在該章節頁面 → `data/verified.json`、審核清單 |
| `data/` | 執行資料（不進 Git） |

## 重新產生審核清單
```sh
python3 scripts/extract_candidates.py
~/.hermes/hermes-agent/venv/bin/python scripts/verify_curriculum.py
```

## 規則
- 一律台灣繁體中文溝通；不可提交書本內文、Pocket 索引、筆記正文、信箱設定或任何秘密。
- 不可處理病人識別資訊。
- 不修改 `~/medical-answer-email-workflow`、`~/ward_pipeline_runtime`；需要的改動先徵求同意。
- 測試一律使用暫存 vault，不寫正式 Obsidian、不寄真實信件。
