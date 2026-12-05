"""Ask one curriculum question through the existing medical-answer-email-workflow.

Pocket Medicine is only the table of contents (data/verified.json, built from
curriculum/diseases.yaml). Everything else is the unmodified workflow, called the same
way its Discord route `_run_claude_dispatch` does: the same answer functions
(`_claude_answer` / `_codex_answer`: clinical format, guideline web check and the
automatic Pocket lookup), the same job store, Obsidian export (its own folder
classification) and Mail hand-off. Nothing is sent to Discord.

Trial usage (temporary data dir and vault, mail never sent):
  <hermes venv python> curriculum_runner.py trial pm007 --workdir <scratch dir> [--engine claude|codex]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKFLOW = Path.home() / "medical-answer-email-workflow"
REAL_VAULT = Path.home() / "Library/Mobile Documents/iCloud~md~obsidian/Documents"


def load_plugin():
    spec = importlib.util.spec_from_file_location("medmail_plugin", WORKFLOW / "claude_plugin_staged.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_items() -> list[dict]:
    return json.loads((ROOT / "data" / "verified.json").read_text(encoding="utf-8"))


def engine_for(item: dict) -> str:
    """Rotation: odd-numbered topics -> Claude, even -> Codex."""
    return "claude" if int(item["id"][2:]) % 2 == 1 else "codex"


def question_for(item: dict) -> str:
    """What the user would type in Discord; also becomes the note title."""
    return f"{item['zh']}（{item['en']}）診斷及治療"


def job_id_for(item: dict, prefix: str) -> str:
    # Deterministic: the job store refuses a second job with the same id.
    return prefix + hashlib.sha256(("curriculum\0" + item["id"]).encode()).hexdigest()[:32]


def ask(item: dict, engine: str, *, send_mail: bool, plugin=None) -> dict:
    """Headless copy of the workflow's `_run_claude_dispatch`, minus Discord messages."""
    plugin = plugin or load_plugin()
    fn_name, prefix, model_label, _display = plugin._ENGINES[engine]
    question = question_for(item)
    started = time.time()
    answer = getattr(plugin, fn_name)(question)
    AnswerJob, ConversationMetadata, JobStore, MacOSMailAdapter, load_config = plugin._load_workflow_types()
    store = JobStore(plugin._data_dir())
    job_id = job_id_for(item, prefix)
    note = answer + "\n\n---\n*此文件由自動化流程整理；醫療內容需由醫師確認後使用。*\n"
    store.create(AnswerJob(question=question, answer_markdown=note, model=model_label,
                           created_at=datetime.now(timezone.utc).isoformat(),
                           conversation=ConversationMetadata(platform="curriculum", conversation_id=item["id"]),
                           job_id=job_id))
    note_status = plugin._export_obsidian(question=question, answer=note, job_id=job_id,
                                          model=model_label, route=engine, store=store)
    mail = "not_sent"
    if send_mail and plugin._auto_send_enabled():
        try:
            folder = store.move(job_id, "submitting")
            config = load_config(plugin._mail_config_path())
            MacOSMailAdapter().send(recipient=config.get("recipient", ""), sender=config.get("sender", ""),
                                    subject="Medical answer: " + question,
                                    html_path=folder / "report.html", markdown_path=folder / "answer.md")
            store.move(job_id, "submitted")
            mail = "submitted"
        except Exception as exc:
            store.fail(job_id, "Mail hand-off failed or became ambiguous: " + str(exc))
            mail = "failed"
    with plugin._lock:
        pocket = plugin._POCKET_STATUS.pop(question, "")
    return {"id": item["id"], "question": question, "engine": engine, "job_id": job_id,
            "obsidian": note_status, "mail": mail, "pocket": pocket, "seconds": int(time.time() - started)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    trial = sub.add_parser("trial", help="one topic into a temporary data dir and vault; never mails")
    trial.add_argument("topic_id")
    trial.add_argument("--workdir", required=True, type=Path)
    trial.add_argument("--engine", choices=("claude", "codex"))
    args = parser.parse_args(argv)
    work = args.workdir.resolve()
    if work == REAL_VAULT.resolve() or REAL_VAULT.resolve() in work.parents or WORKFLOW.resolve() in work.parents:
        parser.error("trial workdir must be a scratch directory")
    vault = work / "vault"
    (vault / "Medicine").mkdir(parents=True, exist_ok=True)
    # Mirror the real numbered folders so the workflow's folder classification behaves the same.
    for d in (REAL_VAULT / "Medicine").iterdir():
        if d.is_dir() and not d.name.startswith("."):
            (vault / "Medicine" / d.name).mkdir(exist_ok=True)
    os.environ.update(MEDMAIL_DATA_DIR=str(work / "data"), MEDMAIL_OBSIDIAN_VAULT=str(vault))
    os.environ.pop("MEDMAIL_AUTO_SEND", None)
    item = next(i for i in load_items() if i["id"] == args.topic_id)
    print(json.dumps(ask(item, args.engine or engine_for(item), send_mail=False), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
