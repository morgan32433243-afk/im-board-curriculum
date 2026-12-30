"""Remaining Claude / Codex subscription quota as short Discord text.

Both queries are the CLIs' own account lookups and make no model call:
  Claude: `claude -p /usage`
  Codex:  `codex app-server`, method account/rateLimits/read
Subscriptions only expose the percentage used per window, not a token count.
Every failure becomes a "讀不到" line; nothing here raises to the caller.

  python usage_report.py          print only
"""
from __future__ import annotations

import json
import re
import subprocess
import threading
from datetime import datetime
from pathlib import Path

CLAUDE_BIN = str(Path.home() / ".local/bin/claude")
CODEX_BIN = str(Path.home() / ".local/bin/codex")
TIMEOUT = 45
LOW = 20  # percent left that gets a warning mark
CLAUDE_LINE = re.compile(r"^Current (session|week)(?: \(([^)]*)\))?: (\d+(?:\.\d+)?)% used(.*)$", re.M)


Row = tuple[str, int, str]  # window label, percent left, reset time


def _row(label: str, used: float, reset: str) -> Row:
    return label, max(0, min(100, round(100 - used))), reset


def _format(row: Row) -> str:
    label, left, reset = row
    return f"{'⚠️ ' if left <= LOW else ''}{label}剩 **{left}%**" + (f"（{reset} 重置）" if reset else "")


def _claude_reset(tail: str) -> str:
    """'· resets Dec 31 at 1:10am (Asia/Taipei)' -> '12/31 01:10'; unknown wording is kept."""
    found = re.search(r"resets (.+?)(?: \([^)]*\))?\s*$", tail)
    if not found:
        return ""
    raw = found.group(1)
    m = re.fullmatch(r"([A-Z][a-z]{2}) (\d+)(?:, \d{4})? at (\d+)(?::(\d+))?(am|pm)", raw)
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    if not m or m[1] not in months:
        return raw
    hour = int(m[3]) % 12 + (12 if m[5] == "pm" else 0)
    return f"{months.index(m[1]) + 1}/{int(m[2])} {hour:02d}:{int(m[4] or 0):02d}"


def parse_claude(text: str) -> list[Row]:
    rows = []
    for kind, scope, used, tail in CLAUDE_LINE.findall(text):
        label = "5 小時" if kind == "session" else "本週"
        if scope and scope != "all models":
            label += f"（{scope}）"
        rows.append(_row(label, float(used), _claude_reset(tail)))
    return rows


def parse_codex(result: dict) -> list[Row]:
    rows = []
    limits = result.get("rateLimits") or {}
    for key in ("primary", "secondary"):
        window = limits.get(key)
        if not window:
            continue
        mins = window.get("windowDurationMins")
        label = {300: "5 小時", 10080: "本週"}.get(mins, f"{mins} 分鐘")
        at = window.get("resetsAt")
        when = datetime.fromtimestamp(at) if at else None
        rows.append(_row(label, window["usedPercent"],
                         f"{when.month}/{when.day} {when:%H:%M}" if when else ""))
    return rows


def read_claude() -> list[Row]:
    res = subprocess.run([CLAUDE_BIN, "-p", "/usage", "--output-format", "json",
                          "--no-session-persistence", "--safe-mode", "--strict-mcp-config"],
                         stdin=subprocess.DEVNULL, capture_output=True, text=True,
                         timeout=TIMEOUT, cwd="/private/tmp", check=False)
    return parse_claude(json.loads(res.stdout).get("result") or "")


def read_codex() -> list[Row]:
    proc = subprocess.Popen([CODEX_BIN, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, cwd="/private/tmp")
    timer = threading.Timer(TIMEOUT, proc.kill)  # ends the read loop below if it hangs
    timer.start()
    try:
        for msg in ({"id": 1, "method": "initialize",
                     "params": {"clientInfo": {"name": "usage-report", "version": "1.0"}}},
                    {"method": "initialized"},
                    {"id": 2, "method": "account/rateLimits/read"}):
            proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()
        for line in proc.stdout:
            try:
                reply = json.loads(line)
            except ValueError:
                continue
            if reply.get("id") == 2:
                return parse_codex(reply.get("result") or {})
        return []
    finally:
        timer.cancel()
        proc.kill()
        proc.communicate()


def read_all() -> dict[str, list[Row]]:
    out = {}
    for name, read in (("Claude", read_claude), ("Codex", read_codex)):
        try:
            out[name] = read()
        except Exception as exc:
            print("usage failed", name, type(exc).__name__)
            out[name] = []
    return out


def usage_text() -> str:
    lines = ["🔋 **剩餘額度**"]
    for name, rows in read_all().items():
        lines.append(f"{name}：" + ("・".join(map(_format, rows)) or "⚠️ 讀不到（可能需要重新登入）"))
    return "\n".join(lines)


def five_hour_left() -> dict[str, int]:
    """Percent left in each 5-hour window; an unreadable side is simply absent."""
    return {name: left for name, rows in read_all().items() for label, left, _ in rows if label == "5 小時"}


if __name__ == "__main__":
    print(usage_text())
