"""Quota parsing with recorded output shapes; no CLI is started."""
import unittest
from datetime import datetime
from unittest import mock

import curriculum_runner as r
import usage_report as u

CLAUDE = """You are currently using your subscription to power your Claude Code usage

Current session: 1% used · 14m of 5h · resets Dec 31 at 1:10am (Asia/Taipei)
Current week (all models): 83% used · day 3 of 7 · resets Jan 4, 2027 at 12pm (Asia/Taipei)
Current week (Opus): 0% used

Last 7d · 224 requests · 4 sessions
  55%  Start fresh when you switch tasks
"""


class UsageTest(unittest.TestCase):
    def test_claude(self):
        self.assertEqual([u._format(x) for x in u.parse_claude(CLAUDE)], [
            "5 小時剩 **99%**（12/31 01:10 重置）", "⚠️ 本週剩 **17%**（1/4 12:00 重置）",
            "本週（Opus）剩 **100%**"])
        self.assertEqual(u.parse_claude("Please run /login"), [])

    def test_codex(self):
        at = int(datetime(2027, 1, 6, 9, 5).timestamp())
        self.assertEqual([u._format(x) for x in u.parse_codex({"rateLimits": {
            "primary": {"usedPercent": 3, "windowDurationMins": 300, "resetsAt": at},
            "secondary": {"usedPercent": 100, "windowDurationMins": 10080, "resetsAt": None}}})],
            ["5 小時剩 **97%**（1/6 09:05 重置）", "⚠️ 本週剩 **0%**"])
        self.assertEqual(u.parse_codex({"rateLimits": {"primary": None}}), [])

    def test_one_side_failing_keeps_the_other(self):
        with mock.patch.object(u, "read_claude", side_effect=OSError()), \
             mock.patch.object(u, "read_codex", return_value=[("5 小時", 40, ""), ("本週", 9, "")]):
            text = u.usage_text()
            self.assertEqual(u.five_hour_left(), {"Codex": 40})
        self.assertIn("Claude：⚠️ 讀不到", text)
        self.assertIn("Codex：5 小時剩 **40%**・⚠️ 本週剩 **9%**", text)

    def test_usage_survives_truncation(self):
        items = [{"id": f"pm{n:03d}", "zh": "很長的疾病名稱" * 20, "en": "x", "section": "S"} for n in range(9)]
        text = r.build_summary(items, {}, items, "pushed", usage="🔋 額度")
        self.assertTrue(text.endswith("🔋 額度"))
        self.assertLess(len(text), 2000)


if __name__ == "__main__":
    unittest.main()
