#!/usr/bin/env python3
"""Story Bible consistency checker.

Usage:
  python3 scripts/bible_check.py story-bible.md chapters/ [--json]

Reports:
  1. Unrecorded names: capitalized names used 3+ times in chapters but missing from
     the Story Bible (add them, with a GENDER LOCK row, before the next chapter).
  2. Pronoun conflicts: sentences that mention exactly one GENDER LOCK character and
     use only the opposite-gender pronouns (heuristic; verify by hand).
  3. Unused bible characters: in the bible but never seen in these chapters (info).
"""

import argparse
import json
import re
import sys
from pathlib import Path

PRON = {
    "he": re.compile(r"\b(?:he|him|his|himself)\b", re.I),
    "she": re.compile(r"\b(?:she|her|hers|herself)\b", re.I),
}
NOT_NAMES = set("""
The A An And But Or If When Then So As At In On Of To For With From By Into Over Under After Before
He She They It His Her Their Its We You I My Your Our This That These Those There Here What Who Why How
Yes No Not Mr Mrs Ms Dr Sir Madam Lord Lady Chapter Ch System Level Status Quest Reward Points Skill
Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July
August September October November December God Oh Okay OK Hey Well Just Still Even Only Now Maybe
Street Avenue Road City Town
""".split())


def bible_names(text):
    """Return ({name: gender or None}) from markdown tables under GENDER LOCK / Characters."""
    names = {}
    section = ""
    for line in text.splitlines():
        if line.startswith("#"):
            section = line.lower()
            continue
        if not line.strip().startswith("|") or set(line.strip()) <= set("|:- "):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or cells[0].lower() in ("character", "name", "角色", "姓名", "人物"):
            continue
        name = re.sub(r"[*`]", "", cells[0]).strip()
        if not name or not re.match(r"[A-Z]", name):
            continue
        gender = None
        if "gender" in section or "代词" in section:
            row = " ".join(cells[1:]).lower()
            if re.search(r"\b(?:she/her|female|f)\b|女", row):
                gender = "she"
            elif re.search(r"\b(?:he/him|male|m)\b|男", row):
                gender = "he"
        for part in re.split(r"\s*[/,(（]\s*", name):
            part = part.strip(" )）")
            if part and re.match(r"[A-Z]", part):
                names.setdefault(part, gender)
                if gender:
                    names[part] = gender
    return names


def chapter_files(path):
    if path.is_file():
        return [path]
    return sorted(p for p in path.glob("*") if p.is_file() and p.suffix in (".md", ".txt") and not p.name.startswith("_"))


def check(bible_text, chapters):
    known = bible_names(bible_text)
    known_parts = {w for n in known for w in n.split()}
    counts, first_seen, conflicts = {}, {}, []
    seen_known = set()
    for fname, text in chapters:
        body = re.sub(r"^#.*$", "", text, flags=re.M)
        body = re.sub(r"\[[^\]]*\]", " ", body)  # skip system panels
        for m in re.finditer(r"(?<![.!?\"“]\s)(?<!^)\b([A-Z][a-z]{2,})\b", body, re.M):
            w = m.group(1)
            if w in NOT_NAMES:
                continue
            if w in known_parts:
                seen_known.add(w)
                continue
            counts[w] = counts.get(w, 0) + 1
            first_seen.setdefault(w, fname)
        for sent in re.split(r"(?<=[.!?])[\"”]?\s+", body):
            mentioned = [n for n, g in known.items() if g and re.search(r"\b" + re.escape(n) + r"\b", sent)]
            if len(mentioned) != 1:
                continue
            g = known[mentioned[0]]
            other = "she" if g == "he" else "he"
            if PRON[other].search(sent) and not PRON[g].search(sent) and '"' not in sent and "“" not in sent:
                conflicts.append({"file": fname, "character": mentioned[0], "locked": g, "sentence": sent.strip()[:160]})
    unrecorded = sorted(([w, c, first_seen[w]] for w, c in counts.items() if c >= 3), key=lambda x: -x[1])
    unused = sorted(n for n in known if not (set(n.split()) & seen_known))
    return {"unrecorded_names": unrecorded, "pronoun_conflicts": conflicts, "unused_bible_characters": unused}


def main():
    ap = argparse.ArgumentParser(description="Story Bible consistency checker")
    ap.add_argument("bible", type=Path)
    ap.add_argument("chapters", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for p in (a.bible, a.chapters):
        if not p.exists():
            print(f"Not found: {p}", file=sys.stderr)
            return 2
    chapters = [(f.name, f.read_text(encoding="utf-8")) for f in chapter_files(a.chapters)]
    r = check(a.bible.read_text(encoding="utf-8"), chapters)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"Checked {len(chapters)} chapter(s) against {a.bible.name}")
    print(f"\n[1] Unrecorded names (3+ uses, not in bible): {len(r['unrecorded_names'])}")
    for w, c, f in r["unrecorded_names"][:30]:
        print(f"    {w}  x{c}  (first in {f})")
    print(f"\n[2] Possible pronoun conflicts with GENDER LOCK: {len(r['pronoun_conflicts'])}")
    for c in r["pronoun_conflicts"][:20]:
        print(f"    {c['file']}: {c['character']} is {c['locked']}  ->  {c['sentence']}")
    print(f"\n[3] Bible characters not seen in these chapters: {', '.join(r['unused_bible_characters']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
