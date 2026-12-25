#!/usr/bin/env python3
"""Story Bible consistency checker.

Usage:
  python3 scripts/bible_check.py story-bible.md chapters/ [--json]
  python3 scripts/bible_check.py 设定/ 正文/ [--json]

Upgrades in:
  - Accepts either a single story-bible.md file OR a settings directory (e.g. 设定/ or bible/)
    containing character card .md files (姓名：... / 性别：男|女 or Name: ... / Gender: ...) and tables
  - Natural chapter ordering (ch1, ch2, ..., ch10)
  - Dead/deceased character reappearance check ([Dead] / [Deceased] / 已死亡)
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
Yeah Yep Nope Good Fine Sure Right True Wait Look Listen Sorry Thanks Please Because Though Although
Can Could Will Would Should May Might Must Did Does Done Had Has Have Was Were Are Been Being
Nobody Somebody Everybody Anyone Someone Everyone Nothing Something Everything Anywhere Somewhere
Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen
Sixteen Seventeen Eighteen Nineteen Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety Hundred Thousand Million Billion
Street Avenue Road Boulevard Lane Drive Park Plaza Square Bridge Center Building Hospital Station Hotel
City Town State Federal National Queens Brooklyn Manhattan Bronx Staten York Jersey America American
English Spanish Chinese Korean Japanese Russian French German Italian Indian Dominican Peruvian
North South East West Main Central Elmhurst Flushing Astoria Midtown Downtown Uptown Sunnyside Greenpoint Roosevelt
Christmas Xmas Easter Halloween Thanksgiving Valentine Valentines Hanukkah Diwali Holi Eid Ramadan Songkran Qixi Qingming Juneteenth Oktoberfest
Tier Locked Pending Source Inheritance Lottery Cash App Venmo Google Apple Uber Lyft
""".split())
DEAD_RE = re.compile(r"\[(?:dead|deceased)\]|状态\s*[:：]\s*(?:已?死亡|已故)", re.I)


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def _register_name(names, raw_name, gender):
    clean = re.sub(r"[*`]", "", raw_name).strip()
    for part in re.split(r"\s*[/,(（]\s*", clean):
        part = re.sub(r"^(?:Mr\.|Mrs\.|Ms\.|Dr\.)\s+", "", part.strip(" )）")).strip()
        if part and re.match(r"[A-ZÀ-ÖØ-Þ]", part):
            names.setdefault(part, gender)
            if gender:
                names[part] = gender


def bible_names_with_meta(text):
    """Return ({name: gender or None}, set_of_dead_names) from markdown tables & character cards."""
    names = {}
    dead = set()
    section = ""
    card_name = None
    card_gender = None
    card_dead = False

    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            section = s.lower()
            continue
        # Key-value character card format: 姓名：Omar Haddad / Name: Omar Haddad
        m_name = re.match(r"^(?:姓名|角色名|Name)\s*[:：]\s*(.+)$", s, re.I)
        if m_name:
            if card_name:
                _register_name(names, card_name, card_gender)
                if card_dead:
                    dead.add(card_name.split("（")[0].split("(")[0].strip())
            card_name = m_name.group(1).strip()
            card_gender = None
            card_dead = bool(DEAD_RE.search(s))
            continue
        m_gen = re.match(r"^(?:性别|Gender)\s*[:：]\s*(.+)$", s, re.I)
        if m_gen and card_name:
            val = m_gen.group(1).strip().lower()
            if re.search(r"\b(?:she|female|f)\b|女", val):
                card_gender = "she"
            elif re.search(r"\b(?:he|male|m)\b|男", val):
                card_gender = "he"
            continue
        if card_name and DEAD_RE.search(s):
            card_dead = True

        # Markdown table rows: only parse tables under character / gender / relationship sections
        if not s.startswith("|") or set(s) <= set("|:- "):
            continue
        if section and not any(k in section for k in ("gender", "代词", "character", "角色", "人物", "关系", "cast")):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not cells or cells[0].lower() in ("character", "name", "角色", "姓名", "人物", "角色名（中/英）"):
            continue
        raw_cell = re.sub(r"^示例\s*[:：]\s*", "", cells[0])
        if not raw_cell or not re.search(r"[A-Z]", raw_cell):
            continue
        gender = None
        row_all = " ".join(cells[1:])
        row = row_all.lower()
        if "gender" in section or "代词" in section or re.search(r"\b(?:she/her|he/him)\b", row):
            if re.search(r"\b(?:she/her|female|f)\b|女", row):
                gender = "she"
            elif re.search(r"\b(?:he/him|male|m)\b|男", row):
                gender = "he"
        _register_name(names, raw_cell, gender)
        if DEAD_RE.search(row_all):
            for part in re.split(r"\s*[/,(（]\s*", re.sub(r"[*`]", "", raw_cell)):
                part = part.strip(" )）")
                if part and re.match(r"[A-Z]", part):
                    dead.add(part)

    if card_name:
        _register_name(names, card_name, card_gender)
        if card_dead:
            dead.add(card_name.split("（")[0].split("(")[0].strip())
    return names, dead


def bible_names(text):
    """Backwards-compatible helper returning {name: gender or None}."""
    names, _ = bible_names_with_meta(text)
    return names


def voices(text):
    """{name: how they talk} from the character table of the story bible."""
    out, section, col = {}, "", None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            section, col = s.lower(), None
        elif s.startswith("|") and not set(s) <= set("|:- ") and any(k in section for k in ("character", "cast", "角色", "人物")):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells[0].lower() in ("character", "name", "角色", "姓名", "人物", "角色名（中/英）"):
                col = next((i for i, c in enumerate(cells) if re.search(r"voice|speech|声线|口吻|语气|说话|口头", c, re.I)), None)
            elif col and col < len(cells) and cells[col].strip("-— "):
                out[re.sub(r"[*`]", "", cells[0]).strip()] = cells[col]
    return out


def load_bible_text(path: Path) -> str:
    """Load a single story-bible.md file or character/relationship .md files inside a settings directory."""
    if path.is_file():
        return path.read_text(encoding="utf-8")
    skip_stems = {"术语表", "题材定位", "全书梗概", "glossary"}
    parts = []
    for p in sorted(path.rglob("*.md"), key=natural_key):
        if not p.name.startswith("_") and p.stem.lower() not in skip_stems and "世界观" not in p.parts:
            parts.append(f"\n#角色: {p.stem}\n" + p.read_text(encoding="utf-8"))
    return "\n".join(parts)


def chapter_files(path):
    if path.is_file():
        return [path]
    return sorted(
        (p for p in path.glob("*") if p.is_file() and p.suffix in (".md", ".txt") and not p.name.startswith("_")),
        key=natural_key,
    )


def check(bible_text, chapters):
    known, dead_names = bible_names_with_meta(bible_text)
    known_parts = {w for n in known for w in n.split()}
    listed = set(re.findall(r"\b[A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,}\b", re.sub(r"^#.*$", "", bible_text, flags=re.M)))  # ships, firms and places too
    counts, first_seen, conflicts, dead_seen, agree = {}, {}, [], [], {}
    seen_known = set()
    for fname, text in chapters:
        body = re.sub(r"^#.*$", "", text, flags=re.M)
        body = re.sub(r"\[[^\]]*\]", " ", body)
        for m in re.finditer(r"(?<![.!?\"“'‘—])(?<![.!?\"“]\s)(?<!^)\b([A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,})\b", body, re.M):
            w = m.group(1)
            if w in NOT_NAMES:
                continue
            if w in known_parts:
                seen_known.add(w)
                continue
            if w in listed:
                continue
            counts[w] = counts.get(w, 0) + 1
            first_seen.setdefault(w, fname)
        for dn in sorted(dead_names):
            first_dn = dn.split()[0]
            pat = r"\b(?:" + re.escape(dn) + (r"|" + re.escape(first_dn) if len(first_dn) >= 3 else "") + r")\b"
            if re.search(pat, body):
                dead_seen.append({"file": fname, "character": dn})
        for sent in re.split(r"(?<=[.!?])[\"”]?\s+", body):
            mentioned = [n for n, g in known.items() if g and re.search(r"\b" + re.escape(n) + r"\b", sent)]
            if len(mentioned) != 1:
                continue
            g = known[mentioned[0]]
            other = "she" if g == "he" else "he"
            if PRON[g].search(sent) and not PRON[other].search(sent):
                agree[mentioned[0]] = agree.get(mentioned[0], 0) + 1
            if PRON[other].search(sent) and not PRON[g].search(sent) and '"' not in sent and "“" not in sent:
                conflicts.append({"file": fname, "character": mentioned[0], "locked": g, "sentence": sent.strip()[:160]})
    # One stray "her" beside Owen may be somebody else; most sentences disagreeing means the lock or the text is wrong
    tally = {}
    for c in conflicts:
        tally[c["character"]] = tally.get(c["character"], 0) + 1
    mismatch = [{"character": n, "locked": known[n], "against": k, "matching": agree.get(n, 0)}
                for n, k in sorted(tally.items()) if k >= 3 and k > agree.get(n, 0)]
    unrecorded = sorted(([w, c, first_seen[w]] for w, c in counts.items() if c >= 3), key=lambda x: -x[1])
    unused = sorted(n for n in known if not (set(n.split()) & seen_known))
    return {
        "recorded_count": len(known),
        "unrecorded_names": unrecorded,
        "pronoun_conflicts": conflicts,
        "gender_mismatches": mismatch,
        "dead_reappearances": dead_seen,
        "unused_bible_characters": unused,
    }


def main():
    ap = argparse.ArgumentParser(description="Story Bible consistency checker")
    ap.add_argument("bible", type=Path, help="story-bible.md file OR settings folder (e.g. 设定/)")
    ap.add_argument("chapters", type=Path, help="chapter file or folder")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for p in (a.bible, a.chapters):
        if not p.exists():
            print(f"Not found: {p}", file=sys.stderr)
            return 2
    chapters = [(f.name, f.read_text(encoding="utf-8")) for f in chapter_files(a.chapters)]
    r = check(load_bible_text(a.bible), chapters)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"Checked {len(chapters)} chapter(s) against {a.bible.name} ({r['recorded_count']} known character entries)")
    print(f"\n[1] Unrecorded names (3+ uses, not in bible): {len(r['unrecorded_names'])}")
    for w, c, f in r["unrecorded_names"][:30]:
        print(f"    {w}  x{c}  (first in {f})")
    print(f"\n[2] Possible pronoun conflicts with GENDER LOCK: {len(r['pronoun_conflicts'])}")
    for c in r["pronoun_conflicts"][:20]:
        print(f"    {c['file']}: {c['character']} is {c['locked']}  ->  {c['sentence']}")
    for g in r["gender_mismatches"]:
        print(f"[!] {g['character']} is locked as {g['locked']}, but {g['against']} sentence(s) disagree and only {g['matching']} agree")
    if r["dead_reappearances"]:
        print(f"\n[!] Dead/deceased characters appearing in text: {len(r['dead_reappearances'])}")
        for d in r["dead_reappearances"][:10]:
            print(f"    {d['file']}: {d['character']}")
    print(f"\n[3] Bible characters not seen in these chapters: {', '.join(r['unused_bible_characters']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
