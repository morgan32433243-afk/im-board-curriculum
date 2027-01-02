# im-board-curriculum：Pocket Medicine 內科專科考試學習課表

Pocket Medicine 第 9 版**只當疾病目錄**（308 題、書本順序）。每天依序提問 32 題（06:00、12:00 各 16 題；2026-12-30 起，原為每天 8 題），筆記完全由 `~/medical-answer-email-workflow` 的原流程產生（作答、指引查證、Pocket 自動搜尋、存檔、Obsidian 分類、寄信），本專案只負責出題（使用者決定 2026-12-05）。

## 目前進度
- [x] 2026-12-25 強化失敗處理：遇到既有工作時標記 `existing_job_needs_review` 並停止自動重試，人工核對筆記及寄信狀態；已達重試上限的題目持續列於 Discord 摘要；若備份已 commit 但 push 失敗，下一次即使進度無變更也會補推尚未推送的 commit。測試使用暫存資料與本機模擬 Git 遠端。
- [x] 第一階段：從私有 Pocket 索引擷取章節、建立 308 題疾病清單並逐題驗證頁碼 → 待使用者審核 `curriculum/疾病清單審核.md`
- [x] 清單審核：使用者 2026-12-05 決定不刪題
- [x] 第二階段：試跑 1 題（pm007 STEMI，Claude，169 秒，暫存 vault、不寄信）→ 筆記寫入 `1-Cardiology`，格式同原流程；改用清單頁碼後重跑：Pocket 提供 PDF 47–54 頁並被引用（109 秒）
- [x] 第三階段程式：`curriculum_runner.py daily`（書本順序、引擎依新筆記出題順序嚴格交替、失敗於下一次執行重試同引擎、最多 2 次）、`status`；進度在 `data/progress.json`；單元測試 `tests/test_runner.py`
- [x] 已有筆記的 18 題：輪到時改走原流程的 Pocket 補充（`pdf_supplement.supplement`，同一篇筆記、備份＋可 `#筆記復原`），頁碼用清單；引擎沿用原筆記的引擎；補充後也寄信（使用者決定每篇都寄）
- [x] Obsidian 進度總表 `Medicine/Pocket 學習進度.md`（每次執行後更新；寄信失敗標 ⚠️，不自動重寄）
- [x] 2026-12-05 整體演練（`daily --workdir`，暫存 vault、不寄信）：pm001 新筆記 132 秒、pm002 補充「胸悶評估」副本 115 秒（PDF 26–29 頁，多處引用）、進度表連結正確
- [x] 啟用排程：`launchd/com.morgan.im-board-curriculum.plist`（2026-12-05 載入每天 06:00；2026-12-09 加上 12:00）
- [x] 2026-12-05 使用者決定演練的 pm001、pm002 直接採用為正式版（不補寄）；「胸悶評估」更新前備份在原專案 `data/hermes/manual_backups/20261205-curriculum-adopt/`；正式進度從 pm003 開始
- [x] 2026-12-05 第一天手動執行（pm003–pm006）：4 篇寫入 `1-Cardiology`，寄信皆 submitted，Mail 寄件匣清空；進度 6/308
- [x] 2026-12-05 使用者確認收到 4 封；launchd `com.morgan.im-board-curriculum` 已載入，每天 06:00 執行（第一次：2026-12-06）
- [x] 2026-12-06 第一次自動執行（pm007–pm010）：4 篇皆 submitted，使用者確認收信；launchd 環境寄信正常（`c07522b`）
- [x] 2026-12-06 筆記資料夾改由清單科別決定（`curriculum_classify`）：pm010 肺動脈導管原被分到 critical_care → Unmapped，已移回 `1-Cardiology`；避免日後重症題（休克、敗血症、ARDS）落到 Unmapped
- [x] 2026-12-06 模型升級（原專案 `158fb65`）：課表 Claude 題改 Opus、Codex 題改 gpt-6.2-sol＋reasoning medium；本專案程式不需改（沿用原專案 `_ENGINES`）。每題約 3–4 分鐘
- [x] 2026-12-09 改為每天 8 題：launchd 06:00、12:00 各跑一次 `daily`（每次 4 題）；模型不變（Claude Opus、Codex gpt-6.2-sol＋medium，輪流）。依據：使用者 12/9 回報 Claude Pro 本週用量 3%（含 12/7–12/9 共 6 題 Opus）。`PER_DAY = 8` 用於 status／進度表預估天數；`data/.daily.lock` 避免兩次執行重疊
- [x] 2026-12-09 進度自動備份（使用者決定）：每次正式執行後只 commit＋push `data/progress.json`（`backup_progress`，其他未提交檔案不動；無變更不 commit；失敗只記 `data/daily.log` 的 `backup failed`，不影響當次結果）。演練（`--workdir`）與 `--dry-run` 不備份。之前 12/7–12/9 因無自動備份而漏備，已手動補（`c7011ae`）
- [x] 2026-12-09 Discord 推播（使用者決定：每次跑完就推、與查房 ward health 同一頻道 `1485223898273550443`、內容全包含）：整體與各科進度、本次各題（引擎、新筆記／補充、Obsidian、寄信、耗時、失敗與重試）、下一批、備份狀態；無法啟動（vault 設定缺失、流程載入失敗）也會推。用 `~/.hermes/.env` 的 `DISCORD_BOT_TOKEN`，僅在發送時讀取、不放進環境變數（避免傳給 Claude／Codex 子程序）、不記錄；`allowed_mentions` 關閉。失敗只記 `data/daily.log` 的 `discord failed`，不影響當次結果。12/9 測試推播成功
- [x] 2026-12-30 推播末尾加上「剩餘額度」（使用者要求）：`usage_report.py` 以 `claude -p /usage` 與 `codex app-server` 的 `account/rateLimits/read` 查詢 5 小時／本週剩餘百分比與重置時間，不呼叫模型；訂閱方案只提供百分比，沒有 token 數。剩 20% 以下標 ⚠️；讀取失敗顯示「讀不到」，不影響課表。單獨查看：`python3 usage_report.py`
- [x] 2026-12-30 改為每天 32 題（使用者決定；`PER_RUN = 16`）。依據：兩引擎各試跑 2 題，每題約用掉 5 小時額度的 4%。保護：每題開始前查額度，任一邊 5 小時額度低於 30% 就停止（讀不到則繼續）；同一引擎連續失敗 2 題就停止，且這幾題不計失敗次數；提前停止的原因列於 Discord，剩餘題目留到下一次。摘要每題改為精簡格式，筆記／寄信只在異常時標示
- [x] 2027-01-02 每次正式執行前自動重啟 Mail（使用者要求；`mail_restart.py`）。原因：Mail 每寄一封平均多占約 120 MB 且不釋放，連開 31 天累積到 15.4 GB 後卡死，1/1 12:38 起 pm256–pm276 共 21 封寄信失敗（1/2 重啟 Mail 後補寄）。規則：Mail 有回應但有撰寫中的信或寄件匣未清空時不重啟（照常執行，Discord 註明）；正常結束不了才強制結束；重啟後仍無回應則本次不執行，題目留到下一次並推播。`--dry-run`、`--workdir` 與沒有題目時不重啟
- [x] 2027-01-02 獨立的每日 Mail 重啟（使用者要求）：launchd `com.morgan.mail-restart` 每天 04:30 執行 `mail_restart.py`（在 05:00 晨報、06:00 課表之前），課表跑完後仍持續。課表正在寄信時略過；正常時不通知，略過或失敗才推 Discord；紀錄在 `data/mail_restart.log`。pm255 於 1/1 卡死時只留下草稿，1/2 已補寄

## 已決定（2026-12-05，使用者）
- 獨立新專案；課表細到約 300 個疾病；照書本順序一科一科來。
- 每天 4 題、引擎輪流、每篇都寄信。（2026-12-09 使用者改為每天 8 題、分兩次跑；2026-12-30 改為每天 32 題、每次 16 題。）
- 接受每天把相關的數頁 Pocket Medicine 內容送到雲端模型。
- 已有同主題筆記者補充原筆記，不另建新筆記（`curriculum/existing_notes.yaml`）。

## 使用說明
給使用者看的簡易說明在原專案 `~/medical-answer-email-workflow/使用說明.md` 第八節（Obsidian 複本：`Medicine/醫學問答系統使用說明.md`）。

## 檔案
| 檔案 | 用途 |
|---|---|
| `curriculum/diseases.yaml` | 課表來源：科別 → 章節 → 疾病［中文、英文、搜尋詞］，書本順序 |
| `curriculum/existing_notes.yaml` | 已有筆記的對應（改為補充） |
| `curriculum/疾病清單審核.md` | 由腳本產生的審核清單（只含名稱、資料夾、PDF 頁碼） |
| `scripts/extract_candidates.py` | 從索引目錄頁與章節標題擷取章節頁碼範圍 → `data/candidates.json` |
| `curriculum_runner.py` | 出題並呼叫原流程函式（`ask()`）；`trial` 子指令只寫暫存資料夾、不寄信 |
| `mail_restart.py` | 每次正式執行前重啟 Mail，避免記憶體累積 |
| `scripts/verify_curriculum.py` | 驗證每題的搜尋詞確實出現在該章節頁面 → `data/verified.json`、審核清單 |
| `data/progress.json` | 進度紀錄（題號、引擎、job_id、時間、寄信狀態；不含筆記內容），進 Git 作為備份 |
| `data/` 其他 | 執行資料（不進 Git） |

## 每日排程
```sh
~/.hermes/hermes-agent/venv/bin/python curriculum_runner.py daily --dry-run   # 看下一批 4 題（一次執行的份量）
~/.hermes/hermes-agent/venv/bin/python curriculum_runner.py status            # 進度
~/.hermes/hermes-agent/venv/bin/python curriculum_runner.py daily --count 2 --workdir <暫存資料夾>   # 演練：不寫正式 vault、不寄信
cp launchd/com.morgan.im-board-curriculum.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.morgan.im-board-curriculum.plist
```
排程只從 `~/.hermes/.env` 讀取 `OBSIDIAN_VAULT_PATH`、`MEDMAIL_AUTO_SEND`、`MEDMAIL_CONFIG`（與 gateway 寫同一個 vault、同一個寄信設定），以及推播用的 `DISCORD_BOT_TOKEN`（只在發送時讀取，不匯出、不印出）；不讀不印其他值。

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
