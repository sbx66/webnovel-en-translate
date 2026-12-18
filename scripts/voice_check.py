#!/usr/bin/env python3
"""Character voice check: do your characters sound different from each other?

Usage:
  python3 scripts/voice_check.py chapters/ [--min-lines 5] [--json]

Attributes each quoted line to a speaker using dialogue tags ("..." Ivy said / Ivy asked, "...")
or a character name in the same paragraph's narration. For every character with enough lines it
reports average line length, contraction rate, question / exclamation rate, swear rate and
signature words, then flags pairs of characters whose profiles are nearly identical.
Heuristic: an unattributed line is skipped, not guessed.
"""

import argparse
import itertools
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

TAG = r"(?:said|asked|replied|whispered|muttered|shouted|snapped|called|answered|added|told|yelled|growled|sneered|laughed|sighed)"
QUOTE = re.compile(r"[\"“]([^\"”]+)[\"”]")
NAME = r"([A-Z][a-z]+(?: [A-Z][a-z]+)?)"
NOT_SPEAKER = {"He", "She", "They", "It", "The", "Then", "But", "And", "When", "His", "Her", "I", "You", "We"}
SWEAR = re.compile(r"\b(?:damn|hell|shit|fuck\w*|crap|bastard|bloody)\b", re.I)
CONTRACTION = re.compile(r"\b\w+'(?:t|s|re|ve|ll|d|m)\b", re.I)
COMMON = set("""the a an and or but of to in on at for with it is are was were be been i you he she they we me him her
them my your his our their this that what who not no yes do does did don't i'm it's you're just so if then
there here have has had can could will would should get got go going know like now up out all about one
""".split())


def speaker_of(para):
    narr = QUOTE.sub(" ", para)
    for pat in (r"[\"”]\s*,?\s*" + NAME + r"\s+" + TAG + r"\b",
                r"[\"”]\s*,?\s*" + TAG + r"\s+" + NAME + r"\b",
                r"\b" + NAME + r"\s+" + TAG + r"\b"):
        m = re.search(pat, para)
        if m and m.group(1).split()[0] not in NOT_SPEAKER:
            return m.group(1).split()[0]
    names = [n.split()[0] for n in re.findall(NAME, narr) if n.split()[0] not in NOT_SPEAKER]
    if len(set(names)) == 1:
        return names[0]
    return None


def collect(texts):
    lines = {}
    for text in texts:
        for para in re.split(r"\n\s*\n", text):
            quotes = QUOTE.findall(para)
            if not quotes:
                continue
            who = speaker_of(para)
            if who:
                lines.setdefault(who, []).extend(q.strip() for q in quotes)
    return lines


def profile(qs):
    ws = [w.lower() for q in qs for w in re.findall(r"[A-Za-z']+", q)]
    n = max(len(qs), 1)
    wc = max(len(ws), 1)
    sig = Counter(w for w in ws if w not in COMMON and len(w) > 2)
    return {
        "lines": len(qs),
        "avg_words": round(len(ws) / n, 1),
        "contractions_per_100w": round(100 * sum(len(CONTRACTION.findall(q)) for q in qs) / wc, 1),
        "question_rate": round(sum(q.rstrip().endswith("?") for q in qs) / n, 2),
        "exclaim_rate": round(sum("!" in q for q in qs) / n, 2),
        "swear_per_100w": round(100 * sum(len(SWEAR.findall(q)) for q in qs) / wc, 1),
        "signature_words": [w for w, c in sig.most_common(6) if c >= 2],
    }


def distance(a, b):
    """Normalized distance between two voice profiles (0 = identical)."""
    dims = [("avg_words", 12), ("contractions_per_100w", 8), ("question_rate", 0.5),
            ("exclaim_rate", 0.5), ("swear_per_100w", 3)]
    d = math.sqrt(sum(((a[k] - b[k]) / s) ** 2 for k, s in dims) / len(dims))
    overlap = set(a["signature_words"]) & set(b["signature_words"])
    return round(d, 2), sorted(overlap)


def check(texts, min_lines=5):
    lines = collect(texts)
    profiles = {k: profile(v) for k, v in lines.items() if len(v) >= min_lines}
    similar = []
    for x, y in itertools.combinations(sorted(profiles), 2):
        d, overlap = distance(profiles[x], profiles[y])
        if d < 0.35:
            similar.append({"pair": [x, y], "distance": d, "shared_signature_words": overlap})
    skipped = {k: len(v) for k, v in lines.items() if len(v) < min_lines}
    return {"profiles": profiles, "too_similar": similar, "too_few_lines": skipped}


def main():
    ap = argparse.ArgumentParser(description="Character voice distinctiveness check")
    ap.add_argument("path", type=Path)
    ap.add_argument("--min-lines", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    files = [a.path] if a.path.is_file() else sorted(p for p in a.path.glob("*") if p.suffix in (".md", ".txt"))
    r = check([f.read_text(encoding="utf-8") for f in files], a.min_lines)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"{'character':<14}{'lines':>6}{'avg w':>7}{'contr':>7}{'?':>6}{'!':>6}{'swear':>7}  signature words")
    for k, p in sorted(r["profiles"].items(), key=lambda kv: -kv[1]["lines"]):
        print(f"{k:<14}{p['lines']:>6}{p['avg_words']:>7}{p['contractions_per_100w']:>7}{p['question_rate']:>6}"
              f"{p['exclaim_rate']:>6}{p['swear_per_100w']:>7}  {', '.join(p['signature_words']) or '-'}")
    if r["too_similar"]:
        print("\nVoices too similar (give each a distinct rhythm, vocabulary or verbal tic):")
        for s in r["too_similar"]:
            extra = f"; shared words: {', '.join(s['shared_signature_words'])}" if s["shared_signature_words"] else ""
            print(f"  * {s['pair'][0]} vs {s['pair'][1]} (distance {s['distance']}{extra})")
    else:
        print("\nNo near-identical voices found.")
    if r["too_few_lines"]:
        print(f"Not enough lines to judge (<{a.min_lines}): " + ", ".join(f"{k} ({v})" for k, v in r["too_few_lines"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
