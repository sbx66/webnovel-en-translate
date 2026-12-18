#!/usr/bin/env python3
"""One-command book scaffold for Webnovel projects.

Usage:
  python3 scripts/init_book.py "Book Title" --mode translate|original --channel ml|fl [--dir PATH]
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "new-book"


STORY_BIBLE = """# Story Bible: {title}

> Fact status: ✅ Confirmed / 🗓️ Planned / ❓ Open. Tag every fact with its source chapter [Ch.X].

## Style Preset
- Average sentence length / short-sentence ratio:
- Paragraph habit:
- Dialogue ratio & tags:
- POV & tense:
- Contractions / slang level:
- Humor style:
- System panel format:
- Banned words & patterns:

## SampleChapter
(Paste one chapter you like or a file path. Learn rhythm only.)

## GENDER LOCK
| Character | Gender | Pronouns | Notes |
| :--- | :--- | :--- | :--- |

## Characters & Voice
| Name | Role / Stance | Motivation | Voice fingerprint | Relationships | Status & Source |
| :--- | :--- | :--- | :--- | :--- | :--- |

## World & System Rules

## Locations & Factions
| Name | Type | Notes | Source |
| :--- | :--- | :--- | :--- |

## Timeline & Ledger
| Chapter | Story time | Key event | Assets / stats change | Who knows what |
| :--- | :--- | :--- | :--- | :--- |

## Foreshadowing (P1 main / P2 arc / P3 detail)
| ID | Priority | Setup | Planted | Payoff target | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |

## Chapter Deltas

## Arc Summaries (every 10 chapters)

## Archived Foreshadowing
"""

OUTLINE = """# Outline: {title}

- Channel: {channel} | Mode: {mode}
- Target: ~1,500 words/chapter, daily updates

## Logline

## Arc 1 (Ch.1-30)
## Arc 2 (Ch.31-100, paywall arc)
## Arc 3 (Ch.100+)

## Beat Sheets
### Ch.1
- Goal:
- Obstacle:
- Twist:
- Hook:
"""

PITCH = """# Pitch Pack: {title}

## Title candidates (score 0-10 each)
## Tags
## Synopsis (1,000-1,500 characters, hook in first 3 lines)
## Inkstone application
### Logline
### World Background
### Main Characters (max 4, real names)
### Story Outline (third person, present tense, no dialogue)
### Wow Factor (1-3 lines)
## Cover prompt
"""


def main():
    ap = argparse.ArgumentParser(description="Create a Webnovel book scaffold")
    ap.add_argument("title")
    ap.add_argument("--mode", choices=["translate", "original"], default="original")
    ap.add_argument("--channel", choices=["ml", "fl"], required=True)
    ap.add_argument("--dir", type=Path, default=None, help="parent directory (default: current dir)")
    a = ap.parse_args()

    root = (a.dir or Path.cwd()) / slug(a.title)
    if root.exists() and any(root.iterdir()):
        print(f"Refusing to overwrite non-empty folder: {root}", file=sys.stderr)
        return 1
    (root / "chapters").mkdir(parents=True, exist_ok=True)
    if a.mode == "translate":
        (root / "source_zh").mkdir(exist_ok=True)

    ch = a.channel.upper()
    fmt = dict(title=a.title, channel=ch, mode=a.mode)
    config = {
        "title": a.title,
        "mode": a.mode,
        "channel": ch,
        "quality": "Normal",
        "de_ai_level": "edit",
        "words_per_chapter": [1200, 1800],
        "created": date.today().isoformat(),
    }
    (root / "book_config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "story-bible.md").write_text(STORY_BIBLE.format(**fmt), encoding="utf-8")
    (root / "glossary.json").write_text(json.dumps({"积分": "Points"}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "outline.md").write_text(OUTLINE.format(**fmt), encoding="utf-8")
    (root / "pitch-pack.md").write_text(PITCH.format(**fmt), encoding="utf-8")
    (root / "chapters" / ".gitkeep").write_text("", encoding="utf-8")

    print(f"Created {root}")
    for p in sorted(root.rglob("*")):
        print("  ", p.relative_to(root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
