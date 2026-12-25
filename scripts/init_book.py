#!/usr/bin/env python3
"""One-command book scaffold & existing-project binder for Webnovel projects.

Usage:
  python3 scripts/init_book.py "Book Title" --mode translate|original --channel ml|fl [--dir PATH]
  python3 scripts/init_book.py "Book Title" --channel ml --bind /path/to/existing_book [--narrator Owen]
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path


def slug(s):
    """Folder name. Chinese titles keep their characters; otherwise all of them would share one folder."""
    return re.sub(r"[\W_]+", "-", s).strip("-").lower() or "new-book"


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

## Money Ledger
| Chapter | Account | Change | Balance | Source |
| :--- | :--- | ---: | ---: | :--- |

## Knowledge
Keywords: words that give the secret away when a character says them, separated by commas.
| Secret | Keywords | Who knows (since) |
| :--- | :--- | :--- |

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

LOVE_LINE = """
## Relationship line
- What she wants that has nothing to do with him:
- What he wants from her, and what he hides:
- Her line: what makes her leave for good
- His price: what he gives up before she softens
- Heat level & ending (HE / open):

| Stage | Chapters | What changes between them | Who caused it | What it costs |
| :--- | :--- | :--- | :--- | :--- |
| 1 Collide | | | | |
| 2 Forced together | | | | |
| 3 First trust | | | | |
| 4 Break | | | | |
| 5 His price | | | | |
| 6 Her choice | | | | |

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


def detect_existing_paths(root: Path):
    """Auto-discover English or Chinese directory layout inside an existing project."""
    chapters = next((d for d in ("chapters", "正文") if (root / d).is_dir()), "chapters")
    bible = next((d for d in ("story-bible.md", "设定", "bible") if (root / d).exists()), "story-bible.md")
    glossary = next((d for d in ("glossary.json", "设定/术语表.md", "GLOSSARY.md") if (root / d).exists()), None)
    outline = next((d for d in ("outline.md", "大纲") if (root / d).exists()), "outline.md")
    source_zh = next((d for d in ("source_zh", "原文") if (root / d).is_dir()), None)
    cards = next((d for d in ("设定/角色", "characters", "bible/characters") if (root / d).is_dir()),
                 "设定/角色" if bible == "设定" else "characters")
    tracking = next((d for d in ("追踪", "tracking") if (root / d).is_dir()), None)
    paths = {"chapters": chapters, "bible": bible, "outline": outline, "cards": cards}
    if glossary:
        paths["glossary"] = glossary
    if source_zh:
        paths["source_zh"] = source_zh
    if tracking:
        paths["tracking"] = tracking
    return paths


def main():
    ap = argparse.ArgumentParser(description="Create or bind a Webnovel book project")
    ap.add_argument("title")
    ap.add_argument("--mode", choices=["translate", "original"], default="original")
    ap.add_argument("--channel", choices=["ml", "fl"], required=True)
    ap.add_argument("--dir", type=Path, default=None, help="parent directory for new book (default: current dir)")
    ap.add_argument("--folder", default=None, help="folder name (default: from the title)")
    ap.add_argument("--bind", type=Path, default=None, help="bind an existing book folder non-destructively")
    ap.add_argument("--narrator", default=None, help="first-person protagonist name for voice_check (optional)")
    a = ap.parse_args()

    ch = a.channel.upper()
    if a.bind:
        root = a.bind.resolve()
        if not root.is_dir():
            print(f"Not a directory: {root}", file=sys.stderr)
            return 2
        cfg_file = root / "book_config.json"
        if cfg_file.exists():
            print(f"Refusing to overwrite existing {cfg_file}", file=sys.stderr)
            return 1
        config = {
            "title": a.title,
            "mode": a.mode,
            "channel": ch,
            "quality": "Normal",
            "de_ai_level": "edit",
            "narrator": a.narrator or "Narrator (I)",
            "paths": detect_existing_paths(root),
            "created": date.today().isoformat(),
        }
        cfg_file.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Bound existing project at {root} -> {cfg_file}")
        print(json.dumps(config["paths"], ensure_ascii=False, indent=2))
        print(f"下一步，让智能体读旧章，整理人物卡和伏笔：webnovel.py import \"{root}\"")
        print('Words per chapter: new ones aim for 1,500-2,000, finished ones need 1,200. To change that, add "words_per_chapter": [low, high].')
        return 0

    root = (a.dir or Path.cwd()) / (a.folder or slug(a.title))
    if root.exists() and any(root.iterdir()):
        print(f"Refusing to overwrite non-empty folder: {root}\n这个文件夹里已经有东西了。换个书名，或者用 --dir 换个位置；要接着用里面的书，用 --bind", file=sys.stderr)
        return 1
    (root / "chapters").mkdir(parents=True, exist_ok=True)
    (root / "characters").mkdir(parents=True, exist_ok=True)
    if a.mode == "translate":
        (root / "source_zh").mkdir(exist_ok=True)

    fmt = dict(title=a.title, channel=ch, mode=a.mode)
    config = {
        "title": a.title,
        "mode": a.mode,
        "channel": ch,
        "quality": "Normal",
        "de_ai_level": "edit",
        "words_per_chapter": [1500, 2000],  # what WebNovel's editors call ideal; one chapter a day then also covers MGS
        "narrator": a.narrator or "Narrator (I)",
        "paths": {
            "chapters": "chapters",
            "bible": "story-bible.md",
            "cards": "characters",
            "glossary": "glossary.json",
            "outline": "outline.md",
            **({"source_zh": "source_zh"} if a.mode == "translate" else {}),
        },
        "created": date.today().isoformat(),
    }
    (root / "book_config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "story-bible.md").write_text(STORY_BIBLE.format(**fmt), encoding="utf-8")
    (root / "glossary.json").write_text(json.dumps({"积分": "Points"}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    outline = OUTLINE.format(**fmt)
    if ch == "FL":
        outline = outline.replace("\n## Beat Sheets", LOVE_LINE + "## Beat Sheets")
    (root / "outline.md").write_text(outline, encoding="utf-8")
    (root / "pitch-pack.md").write_text(PITCH.format(**fmt), encoding="utf-8")
    (root / "chapters" / ".gitkeep").write_text("", encoding="utf-8")
    (root / "characters" / ".gitkeep").write_text("", encoding="utf-8")

    print(f"Created {root}")
    for p in sorted(root.rglob("*")):
        print("  ", p.relative_to(root))
    if a.mode == "original":
        print(f"下一步，定人物卡和伏笔：webnovel.py import \"{root}\" --setup --idea \"作者的点子\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
