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
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        env = self.tmp / ".env"
        env.write_text("OBSIDIAN_VAULT_PATH=/nonexistent\nOTHER_SECRET=zzz\n")
        self.patches = [mock.patch.object(r, "STATE", self.tmp / "progress.json"),
                        mock.patch.object(r, "ROOT", self.tmp),
                        mock.patch.object(r, "GATEWAY_ENV", env),
                        mock.patch.object(r, "load_items", lambda: ITEMS),
                        mock.patch.object(r, "load_plugin", lambda: object()),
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

    def test_refuses_without_vault_setting(self):
        (self.tmp / ".env").write_text("MEDMAIL_AUTO_SEND=1\n")
        os.environ.pop("OBSIDIAN_VAULT_PATH", None)
        with mock.patch.object(r, "ask", self.fake_ask()):
            self.assertEqual(r.daily(2, False), 1)
        self.assertEqual(self.calls, [])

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
