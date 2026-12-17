#!/usr/bin/env python3
"""
Quick QA checker for translated English webnovel chapters.
Checks:
1. Word count (target: 1,200 - 1,800 words for Webnovel)
2. Em-dash / En-dash residue (— / –)
3. High-frequency AI buzzwords & filter words
4. High-risk literal mistranslation traps for System/LitRPG novels
"""

import argparse
import re
import sys
from pathlib import Path

AI_BUZZWORDS = [
    r"\bdelve\b", r"\btapestry\b", r"\blandscape\b", r"\btestament\b",
    r"\bunderscore[sd]?\b", r"\bshowcase[sd]?\b", r"\bpivotal\b",
    r"\bvibrant\b", r"\bfoster(?:ed|ing|s)?\b", r"\bgarner(?:ed|ing|s)?\b",
    r"\bintricate\b", r"\binterplay\b", r"\bopulence\b", r"\bpalpable\b",
    r"\bbreathtaking\b", r"\bserves as\b", r"\bstands as\b", r"\bboasts\b",
    r"\bnot just\b.*\bbut\b", r"\bnot merely\b.*\bbut\b",
    r"\bit is important to note\b", r"\bin order to\b", r"\bdue to the fact that\b",
]

FILTER_WORDS = [
    r"\b(?:he|she|they|i)\s+felt\b",
    r"\b(?:he|she|they|i)\s+realized\b",
    r"\b(?:he|she|they|i)\s+saw\b",
    r"\b(?:he|she|they|i)\s+heard\b",
]

MISTRANSLATION_TRAPS = {
    r"\bintegral[s]?\b": "Check if 积分 -> should be 'Points'",
    r"\bcopy\b": "Check if 副本 -> should be 'Dungeon / Instance'",
    r"\bworkdesk\b": "Check if 工作台 -> should be 'Crafting Bench / Workbench'",
    r"\breturn cash\b": "Check if 返现 -> should be 'Cashback / Rebate'",
    r"\bkrypton gold\b": "Check if 氪金 -> should be 'Pay-to-Win / Top-up'",
    r"\bexplode rate\b": "Check if 爆率 -> should be 'Drop Rate'",
}


def scan_text(text: str) -> None:
    words = re.findall(r"\b[\w'-]+\b", text)
    wc = len(words)
    status = "OK" if 1200 <= wc <= 1800 else ("SHORT (<1200)" if wc < 1200 else "LONG (>1800, consider splitting)")
    print(f"=== Word Count: {wc} ({status}) ===\n")

    lines = text.splitlines()

    # 1. Dashes
    dash_hits = []
    for i, line in enumerate(lines, 1):
        if "—" in line or "–" in line:
            dash_hits.append((i, line.strip()[:100]))
    print(f"[Dashes — / –]: {len(dash_hits)} line(s)")
    for i, snippet in dash_hits[:10]:
        print(f"  L{i}: {snippet}")

    # 2. AI buzzwords
    ai_hits = []
    for i, line in enumerate(lines, 1):
        for pat in AI_BUZZWORDS:
            if re.search(pat, line, re.IGNORECASE):
                ai_hits.append((i, pat.replace(r"\b", ""), line.strip()[:100]))
    print(f"\n[AI Buzzwords / Patterns]: {len(ai_hits)} hit(s)")
    for i, pat, snippet in ai_hits[:15]:
        print(f"  L{i} ({pat}): {snippet}")

    # 3. Filter words
    filter_hits = []
    for i, line in enumerate(lines, 1):
        for pat in FILTER_WORDS:
            m = re.search(pat, line, re.IGNORECASE)
            if m:
                filter_hits.append((i, m.group(0), line.strip()[:100]))
    print(f"\n[Filter Words (he felt/saw/realized)]: {len(filter_hits)} hit(s)")
    for i, term, snippet in filter_hits[:10]:
        print(f"  L{i} ({term}): {snippet}")

    # 4. System/LitRPG mistranslation traps
    trap_hits = []
    for i, line in enumerate(lines, 1):
        for pat, hint in MISTRANSLATION_TRAPS.items():
            if re.search(pat, line, re.IGNORECASE):
                trap_hits.append((i, hint, line.strip()[:100]))
    print(f"\n[Mistranslation Traps]: {len(trap_hits)} hit(s)")
    for i, hint, snippet in trap_hits[:10]:
        print(f"  L{i} ({hint}): {snippet}")


def main() -> int:
    parser = argparse.ArgumentParser(description="QA checker for English webnovel chapters.")
    parser.add_argument("file", type=Path, help="Path to the English chapter markdown/text file")
    args = parser.parse_args()

    if not args.file.exists():
        print(f"Error: file not found: {args.file}", file=sys.stderr)
        return 1

    scan_text(args.file.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
