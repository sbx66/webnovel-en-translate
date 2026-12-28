#!/usr/bin/env python3
"""Book Title & Chapter Title Linter / Scorer for Webnovel.

Usage:
  python3 scripts/title_check.py chapters/
  python3 scripts/title_check.py 正文/ --book-title "100x Crit Fishing: The Deckhand's Counterattack" --channel ml
  python3 scripts/title_check.py --book-title "Echoes of Destiny" --channel ml --json

Checks:
  1. Book Title (0-100 score): mobile 42-char truncation preview, channel hook keywords (ML/FL),
     word/char count, AI abstract cliché blacklist ("Echoes of", "Shadows of", "Tapestry", etc.),
     English AP/Chicago Title Case formatting.
  2. Chapter Titles across a folder or file:
     - AI fortune-cookie chapter title clichés ("A New Beginning", "Calm Before the Storm", etc.)
     - Spoiler chapter titles ("... Dies", "... Fired", "... Defeated", "Victory", etc.)
     - Monotonous structure streaks (4+ consecutive "The [Noun]" titles)
     - Title Case capitalization errors, trailing periods, duplicate or missing titles, >60 char length.
"""

import argparse
import json
import re
import sys
from pathlib import Path

MINOR_WORDS = {
    "a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet",
    "at", "by", "in", "of", "on", "to", "up", "as", "vs", "via",
}

AI_TITLE_CLICHES = [
    r"\bechoes of\b", r"\bshadows? of\b", r"\bwhispers? (?:of|in)\b", r"\bthreads? of\b",
    r"\bchronicles? of\b", r"\bsymphony of\b", r"\btapestry of\b", r"\bcrucible of\b",
    r"\bdawn of\b", r"\btides? of\b", r"\bashes of\b", r"\bfragments? of\b",
    r"\ba new (?:beginning|dawn|chapter|era)\b", r"\bcalm before the storm\b",
    r"\bglimmer of hope\b", r"\bturning point\b", r"\bcrossing the threshold\b",
    r"\bunforeseen consequences\b", r"\bpicking up the pieces\b", r"\binto the unknown\b",
    r"\bpoint of no return\b", r"\beye of the storm\b", r"\bbeneath the surface\b",
    r"\bweb of lies\b", r"\bshattered (?:dreams|illusions)\b", r"\bawakening of\b",
    r"\bdance of [a-z]+ and [a-z]+\b",
]
ABSTRACT_SOLO = {"destiny", "fate", "darkness", "awakening", "eternity", "oblivion", "twilight", "rebirth", "redemption", "hope", "despair"}

SPOILER_PATTERNS = [
    r"\b(?:gets?|is|was) (?:fired|arrested|killed|exposed|defeated|destroyed|banished|cured|saved)\b",
    r"\b(?:winning|won) the\b",
    r"\b(?:defeating|killing|exposing) [A-Z][a-z]+\b",
    r"\bproblem solved\b",
    r"\b(?:he|she) forgives\b",
    r"\bfinal victory\b",
]

ML_HOOK_WORDS = re.compile(
    r"\b(?:system|rebate|cashback|tip|points?|level|rank|sss|billionaire|trillionaire|cheat|"
    r"dungeon|cultivat\w*|immortal|apocalypse|necromancer|rider|empire|tycoon|infinite|10,?000x|\d+x)\b",
    re.I,
)
FL_HOOK_WORDS = re.compile(
    r"\b(?:alpha|luna|lycan|mate|reject\w*|billionaire|ceo|duke|divorc\w*|ex-husband|wife|bride|"
    r"heiress|reborn|revenge|villainess|contract|marri\w*|marry\w*|remarr\w*|claim\w*|possess\w*|secret baby|omega|ex-wife|"
    r"husband|fianc[ée]e?|pregnan\w*|twins|triplets|mafia|don(?!['’]t)|prince|emperor|empress|vampire|substitute|fake|regrets?|unwanted|betrayed)\b",
    re.I,
)


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def check_title_case(title: str):
    """Return list of capitalization suggestions under standard English Title Case."""
    # Strip bracketed system prefixes like [Quest] or leading chapter prefixes
    clean = re.sub(r"^\[|\]$", "", title.strip())
    tokens = re.findall(r"[A-Za-z0-9'’#-]+|[:—–.?!-]", clean)
    if not tokens:
        return []
    word_indices = [i for i, t in enumerate(tokens) if re.search(r"[A-Za-z]", t)]
    if not word_indices:
        return []
    first_i, last_i = word_indices[0], word_indices[-1]
    bad = []
    after_break = False
    for idx, tok in enumerate(tokens):
        if tok in (":", "—", "–", "-", "?", "!") or tok == "." and idx and tokens[idx - 1].lower() not in ("mr", "mrs", "ms", "dr", "st", "vs"):
            after_break = True
            continue
        if not re.search(r"[A-Za-z]", tok):
            after_break = False
            continue
        # Skip acronyms / numbers like 10,000x, SSS, CEO, VIP, ID
        if tok.isupper() and len(tok) >= 2 or re.match(r"^\d", tok):
            after_break = False
            continue
        parts = tok.split("-")
        for p_idx, part in enumerate(parts):
            if not part or not re.search(r"[A-Za-z]", part):
                continue
            low = part.lower()
            must_cap = (idx == first_i or idx == last_i or after_break or low not in MINOR_WORDS)
            is_cap = part[0].isupper()
            if must_cap and not is_cap:
                bad.append(f"'{part}' -> '{part[0].upper() + part[1:]}'")
            elif not must_cap and is_cap and p_idx == 0:
                bad.append(f"'{part}' -> '{low}' (minor word)")
        after_break = False
    return bad


def score_book_title(title: str, channel: str = "ML"):
    """Evaluate a Webnovel book title (0-100 score + actionable breakdown)."""
    channel = (channel or "ML").upper()
    t = title.strip()
    ws = re.findall(r"[A-Za-z0-9'’#-]+", t)
    n_words, n_chars = len(ws), len(t)
    mobile_preview = t if n_chars <= 42 else (t[:41].rstrip() + "…")

    notes, pts = [], {}
    # 1. Genre / Hook clarity (30 pts)
    hook_re = FL_HOOK_WORDS if channel == "FL" else ML_HOOK_WORDS
    early_hook = hook_re.search(t[:45])
    any_hook = hook_re.search(t)
    if early_hook:
        pts["genre_hook"] = 30
    elif any_hook:
        pts["genre_hook"] = 18
        notes.append("Move the core trope/hook keyword into the first 42 characters so mobile feeds don't truncate it")
    else:
        pts["genre_hook"] = 10
        notes.append(f"No instant {channel} genre keyword detected; make sure cover & first 3 synopsis lines clarify the subgenre")

    # 2. Length & Mobile Truncation safety (25 pts)
    # 60 charting titles (references/peers, 2026-12): 9 to 70 chars, median 50, and 40 of them over 42. Long is normal.
    if n_chars <= 70:
        pts["length_mobile"] = 25
        if n_chars > 42:
            notes.append(f"{n_chars} chars is a normal length, but phone lists may cut it to '{mobile_preview}', so the first half must work alone")
    else:
        pts["length_mobile"] = 10
        notes.append(f"{n_chars} chars is longer than any of the 60 charting titles we sampled (longest: 70)")

    # 3. Anti-AI / Specificity (25 pts)
    cliches = [pat for pat in AI_TITLE_CLICHES if re.search(pat, t, re.I)]
    abstract_hits = [w for w in ws if w.lower() in ABSTRACT_SOLO]
    if cliches:
        pts["specificity"] = 0
        notes.append("Contains overused AI/generic title template (" + ", ".join(c.replace(r"\b", "") for c in cliches[:2]) + "); replace with concrete stakes or mechanics")
    elif len(abstract_hits) >= 2 or (n_words == 1 and abstract_hits):
        pts["specificity"] = 10
        notes.append(f"Heavy abstract words ({', '.join(abstract_hits)}); anchor with a concrete role, number or object")
    else:
        pts["specificity"] = 25

    # 4. Formatting & Title Case (20 pts)
    case_issues = check_title_case(t)
    trailing_dot = t.endswith(".")
    pts["formatting"] = 20 - min(15, len(case_issues) * 5) - (5 if trailing_dot else 0)
    if case_issues:
        notes.append("Title Case: " + ", ".join(case_issues[:4]))
    if trailing_dot:
        notes.append("Remove trailing period from book title")

    total = sum(pts.values())
    verdict = "STRONG" if total >= 80 else ("USABLE" if total >= 60 else "REWORK")
    return {
        "title": t,
        "channel": channel,
        "words": n_words,
        "chars": n_chars,
        "mobile_42_preview": mobile_preview,
        "score": total,
        "verdict": verdict,
        "parts": pts,
        "notes": notes,
    }


def extract_chapter_title(path: Path, text: str) -> str:
    """Extract chapter title from first Markdown heading or filename suffix."""
    m = re.search(r"^#{1,3}\s*(.+)$", text, re.M)
    raw = m.group(1).strip() if m else ""
    if not raw and "_" in path.stem:
        raw = path.stem.split("_", 1)[1].strip()
    elif not raw:
        raw = path.stem
    # Strip leading "Chapter 12:" / "第012章：" prefix to inspect the actual title phrase
    stripped = re.sub(r"^(?:chapter\s*\d+\s*[:\-—–]\s*|ch\.?\s*\d+\s*[:\-—–]\s*|第\s*\d+\s*章\s*[:：_\-—–]?\s*)", "", raw, flags=re.I).strip()
    return stripped or raw


def check_chapter_titles(files):
    """Audit chapter titles across a sequence of chapter files."""
    rows, issues = [], []
    seen = {}
    the_noun_streak = []

    for f in files:
        txt = f.read_text(encoding="utf-8")
        title = extract_chapter_title(f, txt)
        ch_issues = []

        if not title or re.fullmatch(r"(?:chapter\s*)?\d+|ch\.?\s*\d+|第\d+章", title, re.I):
            ch_issues.append("untarred/number-only title (missed curiosity hook in locked chapter list)")
        else:
            for pat in AI_TITLE_CLICHES:
                if re.search(pat, title, re.I):
                    ch_issues.append(f"AI cliché title pattern ({pat.replace(chr(92)+'b', '')})")
                    break
            if title.lower() in ABSTRACT_SOLO:
                ch_issues.append(f"generic abstract one-word title '{title}'")
            for pat in SPOILER_PATTERNS:
                if re.search(pat, title, re.I):
                    ch_issues.append("potential spoiler title (tease the confrontation, not the outcome)")
                    break
            if len(title) > 60:
                ch_issues.append(f"too long ({len(title)} chars > 60; truncates on mobile TOC)")
            if title.endswith(".") and not title.endswith("..."):
                ch_issues.append("trailing period in chapter title")
            if re.search(r"chapter\s*\d+.*chapter\s*\d+", txt.splitlines()[0] if txt.splitlines() else "", re.I):
                ch_issues.append("duplicated 'Chapter X' prefix")
            # Skip Title Case warnings for quoted dialogue titles or bracketed system notifications
            if not (title.startswith(('"', "“", "[")) and title.endswith(('"', "”", "]"))):
                tc = check_title_case(title)
                if tc:
                    ch_issues.append("Title Case: " + ", ".join(tc[:3]))

            key = title.lower()
            if key in seen:
                ch_issues.append(f"duplicate chapter title (also used in {seen[key]})")
            else:
                seen[key] = f.name

        # Track monotonous "The + SingleWord" streaks
        if re.fullmatch(r"The\s+[A-Z][a-z]+", title):
            the_noun_streak.append(f.name)
            if len(the_noun_streak) == 4:
                issues.append(f"Monotonous 'The + Noun' title streak (4+ in a row): {', '.join(the_noun_streak)}")
        else:
            the_noun_streak = []

        rows.append({"file": f.name, "title": title, "issues": ch_issues})
        for ci in ch_issues:
            issues.append(f"{f.name} ('{title}'): {ci}")

    clean_count = sum(1 for r in rows if not r["issues"])
    return {
        "chapters_checked": len(rows),
        "clean_titles": clean_count,
        "pass": len(issues) == 0,
        "chapters": rows,
        "issues": issues,
    }


def main():
    ap = argparse.ArgumentParser(description="Webnovel Book & Chapter Title Linter / Scorer")
    ap.add_argument("chapters", type=Path, nargs="?", default=None, help="chapter file or folder (optional)")
    ap.add_argument("--book-title", default=None, help="book title to score (0-100)")
    ap.add_argument("--channel", choices=["ml", "fl", "ML", "FL"], default="ML")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if not a.chapters and not a.book_title:
        ap.error("Provide a chapters path, --book-title, or both.")

    out = {}
    if a.book_title:
        out["book_title"] = score_book_title(a.book_title, a.channel)

    if a.chapters:
        if not a.chapters.exists():
            print(f"Not found: {a.chapters}", file=sys.stderr)
            return 2
        files = [a.chapters] if a.chapters.is_file() else sorted(
            (p for p in a.chapters.glob("*") if p.is_file() and p.suffix in (".md", ".txt") and not p.name.startswith("_")),
            key=natural_key,
        )
        out["chapter_titles"] = check_chapter_titles(files)

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if "book_title" in out:
        bt = out["book_title"]
        print(f"=== Book Title Audit [{bt['channel']}] ===")
        print(f"Title:   {bt['title']}  ({bt['words']} words, {bt['chars']} chars)")
        print(f"Mobile:  {bt['mobile_42_preview']}")
        print(f"Score:   {bt['score']}/100 [{bt['verdict']}] - a hint only; on 60 charting books it did not track votes  (" + ", ".join(f"{k} {v}" for k, v in bt["parts"].items()) + ")")
        for n in bt["notes"]:
            print(f"  * {n}")

    if "chapter_titles" in out:
        ct = out["chapter_titles"]
        print(f"\n=== Chapter Titles Audit ({ct['clean_titles']}/{ct['chapters_checked']} clean) ===")
        for r in ct["chapters"]:
            mark = "OK" if not r["issues"] else "CHECK"
            extra = f"  -> {'; '.join(r['issues'])}" if r["issues"] else ""
            print(f"  [{mark:<5}] {r['file']:<38} | {r['title']}{extra}")
        for iss in ct["issues"]:
            if iss.startswith("Monotonous"):
                print(f"  * {iss}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
