# im-board-curriculum：Pocket Medicine 內科專科考試學習課表

Pocket Medicine 第 9 版**只當疾病目錄**（308 題、書本順序）。每天依序提問 4 題，筆記完全由 `~/medical-answer-email-workflow` 的原流程產生（作答、指引查證、Pocket 自動搜尋、存檔、Obsidian 分類、寄信），本專案只負責出題（使用者決定 2026-12-05）。

## 目前進度
- [x] 第一階段：從私有 Pocket 索引擷取章節、建立 308 題疾病清單並逐題驗證頁碼 → 待使用者審核 `curriculum/疾病清單審核.md`
- [x] 清單審核：使用者 2026-12-05 決定不刪題
- [x] 第二階段：試跑 1 題（pm007 STEMI，Claude，169 秒，暫存 vault、不寄信）→ 筆記寫入 `1-Cardiology`，格式同原流程；改用清單頁碼後重跑：Pocket 提供 PDF 47–54 頁並被引用（109 秒）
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
| `curriculum_runner.py` | 出題並呼叫原流程函式（`ask()`）；`trial` 子指令只寫暫存資料夾、不寄信 |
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
