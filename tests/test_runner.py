"""Scheduler logic only: fake answer step, temporary state; no model calls, no mail."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import curriculum_runner as r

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
            return {"job_id": "j-" + item["id"], "engine": engine, "mail": "submitted", "obsidian": "written", "seconds": 1}
        return ask

    def test_book_order_skips_existing_and_alternates(self):
        with mock.patch.object(r, "ask", self.fake_ask()):
            self.assertEqual(r.daily(2, False), 0)
            self.assertEqual(r.daily(2, False), 0)
        self.assertEqual(self.calls, [("pm001", "claude", True), ("pm003", "codex", True),
                                      ("pm004", "claude", True), ("pm005", "codex", True)])
        self.assertNotIn("OTHER_SECRET", os.environ)

    def test_failure_retried_with_same_engine_then_given_up(self):
        with mock.patch.object(r, "ask", self.fake_ask(fail={"pm001"})):
            self.assertEqual(r.daily(2, False), 1)   # pm001 claude fails, pm003 codex ok
            self.assertEqual(r.daily(2, False), 1)   # pm001 retried (claude), pm004 claude
            r.daily(2, False)                        # pm001 given up after 2 attempts
        self.assertEqual(self.calls[:4], [("pm001", "claude", True), ("pm003", "codex", True),
                                          ("pm001", "claude", True), ("pm004", "codex", True)])
        self.assertEqual(self.calls[4][0], "pm005")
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


if __name__ == "__main__":
    unittest.main()
