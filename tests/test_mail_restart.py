"""restart_mail against a simulated Mail; the real app is never touched."""
import fcntl
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import mail_restart as m


class FakeMail:
    def __init__(self, answers=True, composing="0", outbox="0", dies_on="quit", restarts_ok=True):
        self.__dict__.update(answers=answers, composing=composing, outbox=outbox, dies_on=dies_on,
                             restarts_ok=restarts_ok, pid="1", log=[])

    def tell(self, command):
        if not self.pid or not self.answers:
            return None
        if command == "quit":
            self.log.append("quit")
            if self.dies_on == "quit":
                self.pid = ""
            return ""
        return self.composing if "outgoing" in command else self.outbox

    def run(self, args, timeout=30):
        if args[0] == "kill":
            self.log.append(args[1])
            if args[1] == self.dies_on:
                self.pid = ""
        elif args[0] == "open":
            self.log.append("open")
            self.pid, self.answers = "2", self.restarts_ok


class RestartTest(unittest.TestCase):
    def restart(self, mail):
        clock = iter(range(0, 100000, 5))
        with mock.patch.object(m, "_tell", mail.tell), mock.patch.object(m, "_run", mail.run), \
             mock.patch.object(m, "_pid", lambda: mail.pid), \
             mock.patch.object(m, "DATA", Path(tempfile.mkdtemp())), \
             mock.patch.object(m.time, "sleep", lambda s: None), \
             mock.patch.object(m.time, "monotonic", lambda: next(clock)):
            return m.restart_mail()

    def check(self, mail, result, log):
        self.assertEqual(self.restart(mail), result)
        self.assertEqual(mail.log, log)

    def test_normal(self):
        self.check(FakeMail(), "restarted", ["quit", "open"])

    def test_not_running_is_started(self):
        mail = FakeMail()
        mail.pid = ""
        self.check(mail, "restarted", ["open"])

    def test_hung_mail_is_forced(self):
        self.check(FakeMail(answers=False, dies_on="-TERM"), "forced", ["-TERM", "open"])
        self.check(FakeMail(answers=False, dies_on="-KILL"), "forced", ["-TERM", "-KILL", "open"])

    def test_left_alone_while_in_use(self):
        self.check(FakeMail(composing="1"), "skipped_compose", [])
        self.check(FakeMail(outbox="2"), "skipped_outbox", [])

    def test_no_answer_after_restart(self):
        self.check(FakeMail(restarts_ok=False), "failed", ["quit", "open"])

    def daily(self, result, busy=False):
        import curriculum_runner as r
        data, sent = Path(tempfile.mkdtemp()), []
        with mock.patch.object(m, "DATA", data), mock.patch.object(r, "notify_discord", sent.append), \
             mock.patch.object(m, "restart_mail", return_value=result) as restart, \
             open(data / ".daily.lock", "w") as lock:
            if busy:
                fcntl.flock(lock, fcntl.LOCK_EX)
            return m.main(), restart.called, sent

    def test_daily_notifies_only_on_trouble(self):
        self.assertEqual(self.daily("restarted"), (0, True, []))
        code, _, sent = self.daily("failed")
        self.assertEqual(code, 1)
        self.assertIn("仍沒有回應", sent[0])
        self.assertIn("撰寫中", self.daily("skipped_compose")[2][0])

    def test_daily_never_interrupts_a_batch(self):
        self.assertEqual(self.daily("restarted", busy=True), (0, False, []))


if __name__ == "__main__":
    unittest.main()
