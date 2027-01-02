"""Scheduler logic only: fake answer step, temporary state; no model calls, no mail."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import curriculum_runner as r


class DashboardTest(unittest.TestCase):
    def test_links_and_marks(self):
        vault = Path(tempfile.mkdtemp())
        (vault / "Medicine" / "1-Cardiology").mkdir(parents=True)
        (vault / "Medicine" / "1-Cardiology" / "甲病.md").write_text('---\njob_id: "j-pm001"\n---\nx\n')
        state = {"pm001": {"status": "done", "job_id": "j-pm001", "engine": "claude", "mode": "new"},
                 "pm003": {"status": "failed", "error": "RuntimeError", "attempts": 1}}
        items = [dict(i, section="CARDIOLOGY") for i in ITEMS]
        with mock.patch.dict(os.environ, {"MEDMAIL_OBSIDIAN_VAULT": str(vault)}):
            text = r.write_dashboard(items, state).read_text()
        self.assertIn("完成 **1 / 6** 題", text)
        self.assertIn("- ✅ 001. [[1-Cardiology/甲病|甲病]]　claude", text)
        self.assertIn("- ❌ 003. 丙病　RuntimeError（第 1 次）", text)
        self.assertIn("- ⬜ 004. 丁病", text)
        self.assertNotIn("note_type", text)

ITEMS = [{"id": f"pm{n:03d}", "zh": z, "en": "x", "existing_note": e, "chapter": "C",
          "chapter_pages": [1, 2], "pages": [1], "anchor": 1}
         for n, (z, e) in enumerate([("甲病", None), ("乙病", "4-Nephrology/x.md"), ("丙病", None),
                                      ("丁病", None), ("戊病", None), ("己病", None)], start=1)]


class DailyTest(unittest.TestCase):
    restart_result = "restarted"

    def fake_restart(self):
        self.restarts += 1
        return self.restart_result

    def setUp(self):
        self.restarts = 0
        self.tmp = Path(tempfile.mkdtemp())
        env = self.tmp / ".env"
        env.write_text("OBSIDIAN_VAULT_PATH=/nonexistent\nOTHER_SECRET=zzz\n")
        self.patches = [mock.patch.object(r, "STATE", self.tmp / "progress.json"),
                        mock.patch.object(r, "ROOT", self.tmp),
                        mock.patch.object(r, "GATEWAY_ENV", env),
                        mock.patch.object(r, "load_items", lambda: ITEMS),
                        mock.patch.object(r, "load_plugin", lambda: object()),
                        mock.patch.object(r, "usage_text", lambda: ""),
                        mock.patch.object(r, "restart_mail", self.fake_restart),
                        mock.patch.object(r, "five_hour_left", lambda: {}),
                        mock.patch.dict(os.environ, {}, clear=False)]
        for p in self.patches:
            p.start()
        (self.tmp / "data").mkdir()
        self.calls = []

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def fake_ask(self, fail=()):
        def ask(item, engine, *, send_mail, plugin=None):
            self.calls.append((item["id"], engine, send_mail))
            if item["id"] in fail:
                raise RuntimeError("boom")
            return {"job_id": "j-" + item["id"], "mode": "new", "engine": engine, "mail": "submitted", "obsidian": "written", "seconds": 1}
        return ask

    def fake_supplement(self):
        def supplement(item, *, send_mail, attempt, plugin=None):
            self.calls.append((item["id"], "supplement", send_mail))
            return {"job_id": "old-job", "mode": "supplement", "engine": "claude", "mail": "submitted",
                    "obsidian": "updated", "seconds": 1}
        return supplement

    def test_book_order_supplements_existing_and_alternates(self):
        with mock.patch.object(r, "ask", self.fake_ask()), \
             mock.patch.object(r, "supplement_existing", self.fake_supplement()), \
             mock.patch.object(r, "write_dashboard", lambda *a: None):
            self.assertEqual(r.daily(3, False), 0)
            self.assertEqual(r.daily(2, False), 0)
        # The supplement (pm002) does not break the Claude/Codex alternation of new notes.
        self.assertEqual(self.calls, [("pm001", "claude", True), ("pm002", "supplement", True),
                                      ("pm003", "codex", True), ("pm004", "claude", True),
                                      ("pm005", "codex", True)])
        state = json.loads((self.tmp / "progress.json").read_text())
        self.assertEqual(state["pm002"]["mode"], "supplement")
        self.assertNotIn("OTHER_SECRET", os.environ)

    def test_failure_retried_with_same_engine_then_given_up(self):
        with mock.patch.object(r, "ask", self.fake_ask(fail={"pm001"})), \
             mock.patch.object(r, "supplement_existing", self.fake_supplement()), \
             mock.patch.object(r, "write_dashboard", lambda *a: None):
            self.assertEqual(r.daily(2, False), 1)   # pm001 claude fails, pm003 codex ok
            self.assertEqual(r.daily(2, False), 1)   # pm001 retried (claude), pm004 claude
            r.daily(2, False)                        # pm001 given up after 2 attempts
        self.assertEqual(self.calls[:4], [("pm001", "claude", True), ("pm002", "supplement", True),
                                          ("pm001", "claude", True), ("pm003", "codex", True)])
        self.assertEqual(self.calls[4][0], "pm004")
        state = json.loads((self.tmp / "progress.json").read_text())
        self.assertEqual(state["pm001"]["status"], "failed")
        self.assertEqual(state["pm001"]["attempts"], 2)

    def run_with(self, **patches):
        sent = []
        with mock.patch.object(r, "supplement_existing", self.fake_supplement()), \
             mock.patch.object(r, "write_dashboard", lambda *a: None), \
             mock.patch.object(r, "notify_discord", sent.append), \
             mock.patch.multiple(r, **patches):
            r.daily(6, False)
        return json.loads((self.tmp / "progress.json").read_text()), sent[0]

    def test_mail_restarted_once_per_run(self):
        _, text = self.run_with(ask=self.fake_ask())
        self.assertEqual(self.restarts, 1)
        self.assertNotIn("重啟", text)

    def test_skipped_restart_still_runs_and_is_reported(self):
        self.restart_result = "skipped_compose"
        _, text = self.run_with(ask=self.fake_ask())
        self.assertTrue(self.calls)
        self.assertIn("撰寫中的信件", text)

    def test_dead_mail_leaves_topics_for_next_run(self):
        self.restart_result = "failed"
        sent = []
        with mock.patch.object(r, "ask", self.fake_ask()), mock.patch.object(r, "notify_discord", sent.append):
            self.assertEqual(r.daily(2, False), 1)
        self.assertEqual(self.calls, [])
        self.assertFalse((self.tmp / "progress.json").exists())
        self.assertIn("Mail 重啟後仍沒有回應", sent[0])

    def test_no_restart_for_dry_run_or_rehearsal(self):
        r.daily(1, True)
        with mock.patch.object(r, "ask", self.fake_ask()), \
             mock.patch.object(r, "scratch_env", lambda *a: None), \
             mock.patch.object(r, "write_dashboard", lambda *a: None):
            r.daily(1, False, self.tmp)
        self.assertEqual(self.restarts, 0)

    def test_low_quota_leaves_rest_untouched(self):
        left = iter([{"Claude": 30, "Codex": 90}, {"Claude": 29, "Codex": 90}])
        state, text = self.run_with(ask=self.fake_ask(), five_hour_left=lambda: next(left))
        self.assertEqual(list(state), ["pm001"])
        self.assertIn("5 小時額度偏低（Claude 剩 29%）；未執行的 5 題留到下一次", text)

    def test_engine_streak_stops_and_keeps_retries(self):
        # Codex fails pm003 and pm005; Claude succeeding in between does not hide the streak.
        state, text = self.run_with(ask=self.fake_ask(fail={"pm003", "pm005"}))
        self.assertEqual([c[0] for c in self.calls], ["pm001", "pm002", "pm003", "pm004", "pm005"])
        self.assertEqual((state["pm003"]["attempts"], state["pm005"]["attempts"]), (0, 0))
        self.assertNotIn("pm006", state)
        self.assertIn("Codex 連續失敗 2 題", text)
        self.assertIn("未執行的 1 題留到下一次", text)

    def test_refuses_without_vault_setting(self):
        (self.tmp / ".env").write_text("MEDMAIL_AUTO_SEND=1\n")
        os.environ.pop("OBSIDIAN_VAULT_PATH", None)
        with mock.patch.object(r, "ask", self.fake_ask()):
            self.assertEqual(r.daily(2, False), 1)
        self.assertEqual(self.calls, [])

    def test_existing_job_requires_review_instead_of_completion(self):
        with mock.patch.object(r, "ask", side_effect=FileExistsError()), \
             mock.patch.object(r, "write_dashboard", lambda *a: None):
            self.assertEqual(r.daily(1, False), 1)
        entry = json.loads((self.tmp / "progress.json").read_text())["pm001"]
        self.assertEqual(entry["status"], "failed")
        self.assertEqual(entry["error"], "existing_job_needs_review")
        self.assertEqual(entry["attempts"], r.MAX_ATTEMPTS)

    def test_question_wording(self):
        self.assertTrue(r.question_for({"zh": "心電圖判讀", "en": "ECG"}).endswith("重點整理"))
        self.assertTrue(r.question_for({"zh": "痛風", "en": "Gout"}).endswith("診斷及治療"))


class FolderTest(unittest.TestCase):
    def test_list_section_decides_folder(self):
        from medmail import obsidian
        specs = (obsidian.Specialty("cardiology", "Medicine/Cardiology", {"question": ("heart",)}),
                 obsidian.Specialty("critical_care", "Medicine/Critical_Care", {"question": ("catheter",)}))
        classify = r.curriculum_classify({"folder": "1-Cardiology"})
        self.assertEqual(classify("PA catheter", "", specs).folder, "Medicine/Cardiology")
        other = r.curriculum_classify({"folder": "9-Unknown"})
        self.assertEqual(other("PA catheter", "", specs).folder,
                         obsidian.classify("PA catheter", "", specs).folder)


if __name__ == "__main__":
    unittest.main()


class BackupTest(unittest.TestCase):
    def setUp(self):
        import subprocess
        self.sp = subprocess
        self.root = Path(tempfile.mkdtemp())
        self.remote = Path(tempfile.mkdtemp())
        run = lambda *a, cwd=self.root: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)
        run("init", "-q", "--bare", cwd=self.remote)
        run("init", "-q")
        run("config", "user.email", "t@example.invalid"); run("config", "user.name", "t")
        (self.root / "data").mkdir()
        (self.root / "data" / "progress.json").write_text("{}\n")
        (self.root / "other.txt").write_text("a\n")
        run("add", "."); run("commit", "-qm", "init")
        run("remote", "add", "origin", str(self.remote)); run("push", "-q", "-u", "origin", "HEAD")
        self.patches = [mock.patch.object(r, "ROOT", self.root),
                        mock.patch.object(r, "STATE", self.root / "data" / "progress.json")]
        for p in self.patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self.patches])

    def git(self, *a):
        return self.sp.run(["git", "-C", str(self.root), *a], capture_output=True, text=True).stdout

    def test_commits_only_progress_and_pushes(self):
        (self.root / "data" / "progress.json").write_text('{"pm001": {}}\n')
        (self.root / "other.txt").write_text("changed\n")
        self.assertEqual(r.backup_progress(["pm001", "pm004"]), "pushed")
        self.assertIn("(pm001–pm004)", self.git("log", "-1", "--format=%s"))
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").split(), ["data/progress.json"])
        self.assertIn("other.txt", self.git("status", "--porcelain"))  # left uncommitted
        remote_head = self.sp.run(["git", "-C", str(self.remote), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        self.assertEqual(self.git("rev-parse", "HEAD"), remote_head)

    def test_no_change_and_push_failure_are_fail_open(self):
        self.assertEqual(r.backup_progress(["pm001"]), "unchanged")
        self.git("remote", "set-url", "origin", str(self.root / "missing"))
        (self.root / "data" / "progress.json").write_text('{"x": 1}\n')
        self.assertEqual(r.backup_progress(["pm001"]), "failed")
        self.git("remote", "set-url", "origin", str(self.remote))
        self.assertEqual(r.backup_progress([]), "pushed")
        self.assertEqual(self.git("rev-parse", "HEAD"),
                         self.sp.run(["git", "-C", str(self.remote), "rev-parse", "HEAD"],
                                     capture_output=True, text=True).stdout)

    def test_no_repo_skips(self):
        with mock.patch.object(r, "ROOT", Path(tempfile.mkdtemp())):
            self.assertEqual(r.backup_progress([]), "skipped")


class SummaryAndDiscordTest(unittest.TestCase):
    ITEMS = [dict(i, section="CARDIOLOGY" if n < 4 else "NEPHROLOGY") for n, i in enumerate(ITEMS)]

    def test_summary_lists_status_progress_next_and_backup(self):
        state = {"pm001": {"status": "done", "engine": "claude", "mode": "new", "mail": "submitted",
                           "obsidian": "written", "seconds": 185},
                 "pm002": {"status": "done", "engine": "codex", "mode": "supplement", "mail": "failed",
                           "obsidian": "updated", "seconds": 61},
                 "pm003": {"status": "failed", "engine": "codex", "error": "RuntimeError", "attempts": 1}}
        text = r.build_summary(self.ITEMS, state, self.ITEMS[:3], "pushed")
        self.assertIn("**2/6**（33%）", text)
        self.assertIn("✅ 001 甲病｜Claude｜3分05秒\n", text)
        self.assertIn("📝 002 乙病｜Codex｜1分01秒｜⚠️ 寄信失敗", text)
        self.assertIn("❌ 003 丙病｜Codex｜失敗 RuntimeError（第 1 次，下次執行重試）", text)
        self.assertIn("成功 2、失敗 1", text)
        self.assertIn("各科：心臟 2/4・腎臟 0/2", text)
        self.assertIn("下一批：003 丙病、004 丁病、005 戊病、006 己病", text)
        self.assertIn("進度備份：✅ 已推送 GitHub", text)
        self.assertLess(len(text), 2000)

    def test_summary_problem(self):
        text = r.build_summary(self.ITEMS, {}, self.ITEMS[:4], None, problem="X")
        self.assertIn("❌ **本次未執行**：X", text)
        self.assertNotIn("進度備份", text)

    def test_exhausted_failure_remains_visible_in_later_summary(self):
        state = {"pm001": {"status": "failed", "attempts": 2, "error": "RuntimeError"}}
        text = r.build_summary(self.ITEMS, state, self.ITEMS[1:2], None)
        self.assertIn("待人工處理（已停止自動重試）：pm001 甲病", text)
        self.assertNotIn("課表已全部跑完", r.build_summary(self.ITEMS, state, [], None))

    def test_notify_posts_without_mentions_and_fail_open(self):
        env = Path(tempfile.mkdtemp()) / ".env"
        env.write_text("OTHER=1\nDISCORD_BOT_TOKEN='tok123'\n")
        sent = {}

        class Resp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def fake_urlopen(req, timeout):
            sent.update(url=req.full_url, auth=req.get_header("Authorization"), body=json.loads(req.data))
            return Resp()
        with mock.patch.object(r, "GATEWAY_ENV", env), mock.patch.object(r.urllib.request, "urlopen", fake_urlopen):
            self.assertEqual(r.notify_discord("hi"), "sent")
        self.assertTrue(sent["url"].endswith(f"/channels/{r.DISCORD_CHANNEL}/messages"))
        self.assertEqual(sent["auth"], "Bot tok123")
        self.assertEqual(sent["body"], {"content": "hi", "allowed_mentions": {"parse": []}})

        def boom(req, timeout):
            raise OSError("down")
        with mock.patch.object(r, "GATEWAY_ENV", env), mock.patch.object(r.urllib.request, "urlopen", boom):
            self.assertEqual(r.notify_discord("hi"), "failed")
        with mock.patch.object(r, "GATEWAY_ENV", Path(tempfile.mkdtemp()) / "none"):
            self.assertEqual(r.notify_discord("hi"), "skipped")

    def test_daily_never_reaches_network_in_tests(self):
        # DailyTest's env has no token, so a real run path skips the push.
        with mock.patch.object(r, "GATEWAY_ENV", Path(tempfile.mkdtemp()) / ".env"):
            self.assertEqual(r.notify_discord("x"), "skipped")
