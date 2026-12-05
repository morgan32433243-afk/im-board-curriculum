"""Extract disease candidates from the private Pocket Medicine index (read-only).

Output: data/candidates.json (ignored by git). Only titles and PDF page numbers are
written; no book text leaves the index.

Usage: python scripts/extract_candidates.py [index_path]
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

DEFAULT_INDEX = Path.home() / "medical-answer-email-workflow/data/pocket_medicine/pages.sqlite3"
TOC_PAGES = range(6, 12)
SECTIONS = ("CARDIOLOGY", "PULMONARY", "GASTROENTEROLOGY", "NEPHROLOGY", "HEMATOLOGY-ONCOLOGY",
            "INFECTIOUS DISEASES", "ENDOCRINOLOGY", "RHEUMATOLOGY", "NEUROLOGY", "CONSULTS")
STOP_SECTIONS = ("APPENDIX", "PHOTO INSERTS", "ABBREVIATIONS", "INDEX", "ACLS")
GENERIC = {
    "OVERVIEW", "DEFINITION", "DEFINITIONS", "ETIOLOGIES", "ETIOLOGY", "DIAGNOSIS", "TREATMENT", "WORKUP",
    "EPIDEMIOLOGY", "PATHOPHYSIOLOGY", "CLINICAL MANIFESTATIONS", "DIAGNOSTIC STUDIES", "PROGNOSIS",
    "COMPLICATIONS", "MANAGEMENT", "APPROACH", "INITIAL EVALUATION", "DIFFERENTIAL DIAGNOSIS", "SCREENING",
    "PREVENTION", "CLASSIFICATION", "PHYSICAL EXAM", "HISTORY", "EVALUATION", "TESTING", "MONITORING",
    "PROPHYLAXIS", "INDICATIONS", "CONTRAINDICATIONS", "SPECIFIC ETIOLOGIES", "DISEASE-SPECIFIC MANAGEMENT",
    "GENERAL PRINCIPLES", "BACKGROUND", "SYMPTOMS", "SIGNS", "RISK FACTORS", "STAGING", "FOLLOW-UP",
    "OUTCOMES", "TREATMENT OPTIONS", "LABORATORY", "IMAGING", "APPROACH TO THE PATIENT",
}


def norm(text: str) -> str:
    text = text.upper().replace("–", "-").replace("—", "-").replace("’", "'")
    text = text.replace(" AND ", " & ")
    text = re.sub(r"\([^)]*\)", " ", text)  # "(HSCT)", "(AOSD)"
    text = re.sub(r"\bINFXNS\b", "INFECTIONS", text)  # the book's own abbreviation
    return re.sub(r"\s+", " ", text).strip()


def parse_toc(con) -> list[tuple[str, str]]:
    lines = []
    for page in TOC_PAGES:
        body = con.execute("SELECT body FROM pages WHERE CAST(page AS INTEGER)=?", (page,)).fetchone()[0]
        lines += [ln.strip() for ln in body.splitlines() if ln.strip()]
    chapters, section, authors = [], None, False
    for line in lines:
        if line in STOP_SECTIONS:
            break
        if line in SECTIONS:
            section, authors = line, True
            continue
        if section is None or line in ("CONTENTS", "Contributing Authors", "Foreword", "Preface"):
            continue
        if authors and ("," in line or line.endswith(",") or re.search(r"\b[A-Z]\. ", line)):
            continue  # contributor names under the section heading
        authors = False
        chapters.append((section, line))
    return chapters


def heading_lines(body: str, strict: bool = True) -> list[str]:
    result = []
    for line in body.splitlines():
        line = line.strip()
        if not re.fullmatch(r"[A-Z][A-Z0-9 ,/()&\-–’'+:]{3,70}", line):
            continue
        if line.count("(") != line.count(")") or len(line.split()) > 8:
            continue  # wrapped fragments such as "IMI)" or "(NEJM"
        if strict and (line in GENERIC or re.fullmatch(r"[A-Z]{1,5}\d*", line)):
            continue
        result.append(line)
    return result


def main(index: Path) -> None:
    con = sqlite3.connect(f"file:{index}?mode=ro", uri=True)
    pages = {int(p): b for p, b in con.execute("SELECT page, body FROM pages")}
    chapters = parse_toc(con)
    # chapter start: first page after the previous start whose heading lines contain the title
    starts, cursor = [], 17
    for section, title in chapters:
        key = norm(title)
        found = None
        for page in range(cursor, 690):
            heads = heading_lines(pages.get(page, ""), strict=False)
            joined = heads + [heads[j] + " " + heads[j + 1] for j in range(len(heads) - 1)]
            if any(norm(h) == key or norm(h).startswith(key) for h in joined):
                found = page
                break
        starts.append(found)
        if found:
            cursor = found
    result = []
    for i, (section, title) in enumerate(chapters):
        start = starts[i]
        later = [s for s in starts[i + 1:] if s]
        end = (later[0] - 1) if later else (start + 5 if start else None)
        heads = []
        if start:
            for page in range(start, (end or start) + 1):
                for h in heading_lines(pages.get(page, "")):
                    if norm(h) != norm(title):
                        heads.append({"heading": h, "page": page})
        result.append({"section": section, "chapter": title, "start": start, "end": end, "headings": heads})
    out = Path(__file__).resolve().parent.parent / "data" / "candidates.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    missing = [c["chapter"] for c in result if not c["start"]]
    print(f"{len(result)} chapters, {sum(len(c['headings']) for c in result)} headings; "
          f"chapters without start page: {missing}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_INDEX)
