"""Verify every curriculum topic against its Pocket Medicine chapter pages.

Reads curriculum/diseases.yaml and data/candidates.json (chapter page ranges from
extract_candidates.py) plus the private index, read-only. Writes:
  data/verified.json            topic -> pages where its terms occur (ignored by git)
  curriculum/疾病清單審核.md     review list: names, folders and PDF page numbers only

Usage: <hermes venv python> scripts/verify_curriculum.py [index_path]
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INDEX = Path.home() / "medical-answer-email-workflow/data/pocket_medicine/pages.sqlite3"
SECTION_ZH = {
    "CARDIOLOGY": "心臟科", "PULMONARY": "胸腔暨重症", "GASTROENTEROLOGY": "腸胃肝膽科",
    "NEPHROLOGY": "腎臟科", "HEMATOLOGY-ONCOLOGY": "血液腫瘤科", "INFECTIOUS DISEASES": "感染科",
    "ENDOCRINOLOGY": "內分泌科", "RHEUMATOLOGY": "風濕免疫科", "NEUROLOGY": "神經科", "CONSULTS": "會診議題",
}


def clean(text: str) -> str:
    """Undo PDF typography: ligatures (ﬂutter, deﬁciency), dash variants, line wraps."""
    for src, dst in (("ﬁ", "fi"), ("ﬂ", "fl"), ("ﬀ", "ff"), ("ﬃ", "ffi"), ("ﬄ", "ffl"),
                     ("–", "-"), ("—", "-"), ("’", "'")):
        text = text.replace(src, dst)
    return re.sub(r"\s+", " ", text)


def term_pattern(term: str) -> re.Pattern:
    term = clean(term)
    # Short acronyms (PE, VT, ALL, TB…) must match case-sensitively as whole words.
    if len(term) <= 5 and term.upper() == term:
        return re.compile(r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])")
    return re.compile(re.escape(term), re.I)


def compress(pages: list[int]) -> str:
    out, i = [], 0
    while i < len(pages):
        j = i
        while j + 1 < len(pages) and pages[j + 1] == pages[j] + 1:
            j += 1
        out.append(str(pages[i]) if i == j else f"{pages[i]}–{pages[j]}")
        i = j + 1
    return "、".join(out)


def main(index: Path) -> int:
    curriculum = yaml.safe_load((ROOT / "curriculum" / "diseases.yaml").read_text(encoding="utf-8"))
    chapters = {clean(c["chapter"]): c for c in json.loads((ROOT / "data" / "candidates.json").read_text(encoding="utf-8"))}
    existing = yaml.safe_load((ROOT / "curriculum" / "existing_notes.yaml").read_text(encoding="utf-8")) or {}
    medicine = Path.home() / "Library/Mobile Documents/iCloud~md~obsidian/Documents/Medicine"
    con = sqlite3.connect(f"file:{index}?mode=ro", uri=True)
    pages = {int(p): clean(b) for p, b in con.execute("SELECT page, body FROM pages")}

    verified, lines, problems, number = [], [], [], 0
    lines += ["# Pocket Medicine 疾病清單（審核用）", "",
              "依書本順序、一科一科排列。每天 4 題，引擎 Claude／Codex 輪流。",
              "頁碼為 PDF 頁碼（不是印刷頁碼），是該疾病關鍵詞在章節內出現的頁面。", "",
              "**審核方式**：要刪除的項目在行首加 `刪`；要改名或合併請直接寫在該行後面；想補的疾病寫在該章節最後。", ""]
    for section in curriculum:
        sec_topics = sum(len(c["topics"]) for c in section["chapters"])
        lines += [f"## {SECTION_ZH[section['section']]}（{section['section']}，{sec_topics} 題）→ `Medicine/{section['folder']}`", ""]
        for chapter in section["chapters"]:
            info = chapters.get(clean(chapter["chapter"]))
            if not info or not info["start"]:
                problems.append(f"找不到章節：{chapter['chapter']}")
                continue
            # Chapters often start mid-page, so the next chapter's first page is included.
            start, end = info["start"], info["end"] + 1
            lines.append(f"### {chapter['chapter']}（PDF 第 {start}–{end} 頁）")
            for topic in chapter["topics"]:
                zh, en, terms = topic[0], topic[1], topic[2:]
                number += 1
                patterns = [term_pattern(t) for t in terms]
                hits = {p: sum(len(pt.findall(pages.get(p, ""))) for pt in patterns) for p in range(start, end + 1)}
                found = sorted(p for p, n in hits.items() if n)
                anchor = max(found, key=lambda p: (hits[p], -p)) if found else None
                item = {"id": f"pm{number:03d}", "zh": zh, "en": en, "terms": terms, "section": section["section"],
                        "folder": section["folder"], "chapter": chapter["chapter"], "chapter_pages": [start, end],
                        "pages": found, "anchor": anchor, "existing_note": existing.get(zh)}
                if item["existing_note"] and not (medicine / item["existing_note"]).is_file():
                    problems.append(f"{item['id']} {zh}: 既有筆記不存在 {item['existing_note']}")
                verified.append(item)
                note = f"　📝 已有筆記「{Path(item['existing_note']).stem[:20]}」→ 改為補充原筆記" if item["existing_note"] else ""
                if found:
                    lines.append(f"{number}. {zh}（{en}）— PDF 第 {compress(found)} 頁{note}")
                else:
                    lines.append(f"{number}. ⚠️ {zh}（{en}）— 章節內找不到關鍵詞，建議刪除或改名")
                    problems.append(f"{item['id']} {zh}: 找不到 {terms}")
            lines.append("")
    (ROOT / "data" / "verified.json").write_text(json.dumps(verified, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for v in verified if v["pages"])
    supplement = sum(1 for v in verified if v["existing_note"])
    lines[2:2] = [f"共 **{len(verified)} 題**（已驗證 {ok} 題；其中 {supplement} 題已有筆記，會補充原筆記），"
                  f"每天 4 題約 **{-(-len(verified) // 4)} 天**跑完一輪。", ""]
    (ROOT / "curriculum" / "疾病清單審核.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(verified)} topics, {ok} verified")
    for line in problems:
        print("  -", line)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_INDEX))
