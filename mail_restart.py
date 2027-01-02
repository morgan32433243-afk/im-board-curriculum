"""Restart Mail.app: before each batch of curriculum mails, and daily at 04:30 on its own
(launchd com.morgan.mail-restart) for the other senders (user decisions 2027-01-02).

Mail keeps every message sent through AppleScript in memory (about 120 MB each, measured
2027-01-02) until it quits. After 31 days it held 15.4 GB and stopped answering, so 21
notes were not mailed. Restarting before each batch keeps it to one batch's worth.

Mail is left alone when it answers and either a compose window is open (the user may be
writing) or the Outbox is not empty. Force is used only when Mail does not quit by itself.
"""
from __future__ import annotations

import fcntl
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
ASK_TIMEOUT = 20
OUTBOX_WAIT = 60
QUIT_WAIT = 20
START_WAIT = 90


def _run(args: list[str], timeout: int = 30) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None


def _tell(command: str) -> str | None:
    """Mail's answer, or None when it does not answer in time."""
    res = _run(["osascript", "-e", f"with timeout of {ASK_TIMEOUT} seconds",
                "-e", f'tell application "Mail" to {command}', "-e", "end timeout"], ASK_TIMEOUT + 10)
    return res.stdout.strip() if res and res.returncode == 0 else None


def _pid() -> str:
    res = _run(["pgrep", "-x", "Mail"])
    return res.stdout.split()[0] if res and res.stdout.split() else ""


def _wait(check, seconds: int, step: float = 2) -> bool:
    deadline = time.monotonic() + seconds  # a check itself may take ASK_TIMEOUT
    while not check():
        if time.monotonic() >= deadline:
            return False
        time.sleep(step)
    return True


def _outbox() -> str | None:
    return _tell("return count of messages of outbox")


def restart_mail() -> str:
    """One restart at a time: a batch starting during the daily restart waits for it."""
    with open(DATA / ".mail_restart.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _restart()


def _batch_running() -> bool:
    with open(DATA / ".daily.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


def main() -> int:
    """The daily restart. Discord is told only when something needs attention."""
    # launchd starts missed jobs together after sleep; never interrupt a batch being mailed.
    result = "skipped_batch" if _batch_running() else restart_mail()
    print(datetime.now().isoformat(timespec="seconds"), "mail restart", result, flush=True)
    from curriculum_runner import MAIL_RESTART_ZH, notify_discord
    text = "❌ Mail 每日重啟後仍沒有回應，寄信與晨報收信可能中斷" if result == "failed" \
        else MAIL_RESTART_ZH.get(result)
    if text:
        notify_discord("📮 **Mail 每日重啟**\n" + text)
    return 1 if result == "failed" else 0


def _restart() -> str:
    """'restarted', 'forced', 'skipped_compose', 'skipped_outbox' or 'failed' (Mail does
    not answer afterwards)."""
    pid = _pid()
    forced = False
    if pid:
        composing = _tell("return count of (outgoing messages whose visible is true)")
        if composing is not None:  # it answers: do not interrupt the user or a delivery
            if composing != "0":
                return "skipped_compose"
            if not _wait(lambda: _outbox() in ("0", None), OUTBOX_WAIT):
                return "skipped_outbox"
        _tell("quit")
        gone = lambda: _pid() != pid
        for signal in ("-TERM", "-KILL"):
            if _wait(gone, QUIT_WAIT):
                break
            forced = True
            _run(["kill", signal, pid])
        if not _wait(gone, QUIT_WAIT):
            return "failed"
    if not _pid():
        _run(["open", "-g", "-a", "Mail"])
    if not _wait(lambda: _outbox() is not None, START_WAIT):
        return "failed"
    return "forced" if forced else "restarted"


if __name__ == "__main__":
    sys.exit(main())
