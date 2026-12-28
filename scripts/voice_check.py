#!/usr/bin/env python3
"""Character voice check: do your characters sound different from each other?

Usage:
  python3 scripts/voice_check.py chapters/ [--narrator Owen] [--min-lines 5] [--json]

Upgrades in:
  - Supports first-person narrator attribution ("..." I said -> --narrator or 'Narrator (I)')
  - Two-pass attribution eliminates sentence-initial non-character false positives
    (My, Swallowed, Thick, Same, Never, etc.)
  - Supports titled names (Mrs. Novak, Mr. Baxter, Dr. Weiss) and natural chapter ordering
  - Active-dimension distance + sentence-length variance avoids false similarity explosions
    when neither character swears or uses exclamation marks
"""

import argparse
import itertools
import json
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_check  # noqa: E402

TAG = r"(?:said|asked|replied|whispered|muttered|shouted|snapped|called|answered|added|told|yelled|growled|sneered|laughed|sighed|rasped|murmured)"
QUOTE = re.compile(r"[\"“]([^\"”]+)[\"”]")
TITLED_NAME = r"((?:Mr\.|Mrs\.|Ms\.|Dr\.)\s+[A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]+|[A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]+(?: [A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]+)?)"
FIRST_PERSON_TAG = re.compile(
    r"(?:[\"”]\s*,?\s*I\s+" + TAG + r"\b|\bI\s+" + TAG + r"\s*(?:,|:|\s+to\b|\s+him\b|\s+her\b|\s+them\b|\s*[\"“]))"
)
NOT_SPEAKER = {
    "He", "She", "They", "It", "The", "Then", "But", "And", "When", "His", "Her", "I", "You", "We",
    "My", "Our", "Your", "Their", "This", "That", "There", "Here", "What", "Who", "Why", "How",
    "Never", "Same", "More", "Not", "Ones", "Everybody", "Someone", "Nobody", "Nothing", "Something",
    "Guy", "Man", "Kid", "Lady", "Dude", "Bro", "Boss", "Buddy",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August", "September",
    "October", "November", "December", "English", "Spanish", "Chinese",
}
SWEAR = re.compile(r"\b(?:damn|hell|shit|fuck\w*|crap|bastard|bloody|ass|bitch)\b", re.I)
CONTRACTION = re.compile(r"\b\w+['’](?:t|s|re|ve|ll|d|m)\b", re.I)
FORMAL = re.compile(r"\b(?:cannot|shall|must|therefore|however|perhaps|indeed|certainly|regarding|pursuant)\b", re.I)
COMMON = set("""the a an and or but of to in on at for with it is are was were be been i you he she they we me him her
them my your his our their this that what who not no yes do does did don't i'm it's you're just so if then
there here have has had can could will would should get got go going know like now up out all about one
""".split())


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def canon_name(raw: str):
    raw = raw.strip()
    if raw.startswith(("Mr. ", "Mrs. ", "Ms. ", "Dr. ")):
        return raw
    first = raw.split()[0]
    return None if first in NOT_SPEAKER else first


def explicit_speaker(para, narrator_label="Narrator (I)"):
    """Pass-1 attribution: only explicit dialogue tags ("..." Tess said / said Owen / I said)."""
    para = QUOTE.sub('""', para)  # "I said no," Elena told him: the words inside the quotes name no speaker
    if FIRST_PERSON_TAG.search(para):
        return narrator_label
    for pat in (
        r"[\"”]\s*,?\s*" + TITLED_NAME + r"\s+" + TAG + r"\b",
        r"[\"”]\s*,?\s*" + TAG + r"\s+" + TITLED_NAME + r"\b",
        r"\b" + TITLED_NAME + r"\s+" + TAG + r"\b",
    ):
        m = re.search(pat, para)
        if m:
            who = canon_name(m.group(1))
            if who:
                return who
    return None


def speaker_of(para, known_speakers=None, narrator_label="Narrator (I)"):
    """Attribute a paragraph's dialogue to a speaker."""
    who = explicit_speaker(para, narrator_label)
    if who:
        return who
    narr = QUOTE.sub(" ", para)
    candidates = []
    for raw in re.findall(TITLED_NAME, narr):
        c = canon_name(raw)
        if not c:
            continue
        if known_speakers is not None and c not in known_speakers:
            continue
        candidates.append(c)
    if len(set(candidates)) == 1:
        return candidates[0]
    return None


def collect(texts, narrator_label="Narrator (I)"):
    # Pass 1: discover real characters who actually have explicit dialogue tags
    known = set()
    for text in texts:
        for para in qa_check.split_paragraphs(text):
            if QUOTE.search(para):
                who = explicit_speaker(para, narrator_label)
                if who and who != narrator_label:
                    known.add(who)
    # Pass 2: attribute lines using explicit tags + verified known speakers
    lines = {}
    use_filter = known if known else None
    for text in texts:
        for para in qa_check.split_paragraphs(text):
            quotes = QUOTE.findall(para)
            if not quotes:
                continue
            who = speaker_of(para, use_filter, narrator_label)
            if who:
                lines.setdefault(who, []).extend(q.strip() for q in quotes)
    return lines


def profile(qs):
    line_lens = [len(re.findall(r"[A-Za-z']+", q)) for q in qs]
    ws = [w.lower() for q in qs for w in re.findall(r"[A-Za-z']+", q)]
    n = max(len(qs), 1)
    wc = max(len(ws), 1)
    sig = Counter(w for w in ws if w not in COMMON and len(w) > 2)
    return {
        "lines": len(qs),
        "avg_words": round(len(ws) / n, 1),
        "words_stdev": round(statistics.pstdev(line_lens), 1) if len(line_lens) > 1 else 0.0,
        "contractions_per_100w": round(100 * sum(len(CONTRACTION.findall(q)) for q in qs) / wc, 1),
        "question_rate": round(sum(q.rstrip().endswith("?") for q in qs) / n, 2),
        "exclaim_rate": round(sum("!" in q for q in qs) / n, 2),
        "swear_per_100w": round(100 * sum(len(SWEAR.findall(q)) for q in qs) / wc, 1),
        "formal_per_100w": round(100 * sum(len(FORMAL.findall(q)) for q in qs) / wc, 1),
        "signature_words": [w for w, c in sig.most_common(6) if c >= 2],
    }


def distance(a, b):
    """Normalized distance across active voice dimensions (0 = identical)."""
    always_dims = [("avg_words", 6.0), ("words_stdev", 4.0), ("contractions_per_100w", 5.0), ("question_rate", 0.25)]
    optional_dims = [("exclaim_rate", 0.35), ("swear_per_100w", 2.5), ("formal_per_100w", 2.0)]
    active = list(always_dims) + [(k, s) for k, s in optional_dims if (a.get(k, 0) > 0 or b.get(k, 0) > 0)]
    d = math.sqrt(sum(((a.get(k, 0) - b.get(k, 0)) / s) ** 2 for k, s in active) / len(active))
    overlap = set(a["signature_words"]) & set(b["signature_words"])
    return round(d, 2), sorted(overlap)


def check(texts, min_lines=5, narrator="Narrator (I)"):
    lines = collect(texts, narrator)
    profiles = {k: profile(v) for k, v in lines.items() if len(v) >= min_lines}
    similar = []
    for x, y in itertools.combinations(sorted(profiles), 2):
        d, overlap = distance(profiles[x], profiles[y])
        if d < 0.25:
            similar.append({"pair": [x, y], "distance": d, "shared_signature_words": overlap})
    skipped = {k: len(v) for k, v in lines.items() if len(v) < min_lines}
    return {"profiles": profiles, "too_similar": similar, "too_few_lines": skipped}


def main():
    ap = argparse.ArgumentParser(description="Character voice distinctiveness check")
    ap.add_argument("path", type=Path)
    ap.add_argument("--narrator", default="Narrator (I)", help="name for first-person 'I' speaker")
    ap.add_argument("--min-lines", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    files = [a.path] if a.path.is_file() else sorted(
        (p for p in a.path.glob("*") if p.is_file() and p.suffix in (".md", ".txt") and not p.name.startswith("_")),
        key=natural_key,
    )
    r = check([f.read_text(encoding="utf-8") for f in files], a.min_lines, a.narrator)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"{'character':<16}{'lines':>6}{'avg w':>7}{'stdev':>7}{'contr':>7}{'?':>6}{'!':>6}{'swear':>7}  signature words")
    for k, p in sorted(r["profiles"].items(), key=lambda kv: -kv[1]["lines"]):
        print(f"{k[:15]:<16}{p['lines']:>6}{p['avg_words']:>7}{p['words_stdev']:>7}{p['contractions_per_100w']:>7}"
              f"{p['question_rate']:>6}{p['exclaim_rate']:>6}{p['swear_per_100w']:>7}  {', '.join(p['signature_words']) or '-'}")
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
