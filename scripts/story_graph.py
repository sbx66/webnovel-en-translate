#!/usr/bin/env python3
"""Foreshadowing debt, pacing cooling matrix & character dormancy graph.

Usage:
  python3 scripts/story_graph.py <book_dir_or_bible> <chapters_dir> [--outline 大纲/] [--channel ml] [--json]

Tracks:
  1. Foreshadowing lifecycle: parses foreshadowing tables from Story Bible and/or Volume Outlines,
     reporting overdue hooks (target chapter <= current max chapter and still open), due-soon hooks
     (within 3 chapters), and open P1/P2/P3 threads.
  2. Pacing / Shuangdian cooling matrix: flags 3+ consecutive chapters with low payoff (<1.5/1k)
     or low reader appeal (<70), enforcing the Webnovel anti-slump rule.
  3. Character presence & dormancy: flags recurring characters (seen in 2+ chapters) who have
     disappeared for 10+ consecutive chapters.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bible_check  # noqa: E402
import qa_check  # noqa: E402

RESOLVED_RE = re.compile(r"\b(?:resolved|archived|done|closed|paid off)\b|已回收|已完结|已兑现|归档|已收", re.I)
UNRESOLVED_RE = re.compile(
    r"\b(?:not|never|un|isn(?:'|’)t|hasn(?:'|’)t been|yet to be|to be|half|partly|partially|almost|nearly)[\s-]*(?:yet |fully |been |entirely )*"
    r"(?:resolved|archived|done|closed|paid off)\b|\b(?:open|pending|ongoing)\b|未(?:回收|完结|兑现|归档|收)|没(?:有)?(?:回收|收|兑现)|"
    r"待(?:回收|收|兑现|归档)|部分(?:回收|兑现)", re.I)


def is_resolved(status: str) -> bool:
    return bool(RESOLVED_RE.search(status)) and not UNRESOLVED_RE.search(status)


def chapter_num(name: str, fallback: int) -> int:
    m = re.search(r"(\d+)", name)
    return int(m.group(1)) if m else fallback


def parse_chapter_Nums(cell: str):
    """Extract chapter numbers from cells like '[Ch.1]', 'Ch.5-6', '第52章', '第16-19章'.
    Ignores volume refs like '第2卷' / 'Vol.2' when judging chapter deadlines.
    """
    if re.search(r"第\s*\d+\s*卷|\bvol(?:ume)?\.?\s*\d+", cell, re.I) and not re.search(r"第\s*\d+\s*章|\bch(?:apter)?\.?\s*\d+", cell, re.I):
        return []
    return [int(x) for x in re.findall(r"\d+", cell)]


HEADER_COLS = [
    ("target", r"payoff|target|回收|几章收|计划收"),
    ("planted", r"planted|埋"),
    ("status", r"status|状态"),
    ("prio", r"priority|优先|重要"),
    ("setup", r"setup|hook|伏笔|内容|问题"),
]


def header_map(cells):
    """Column positions from a table header, or None when the first cell is not an ID column."""
    if cells[0].lower() not in ("id", "编号", "#"):
        return None
    cols = {}
    for i, c in enumerate(cells[1:], 1):
        for key, pat in HEADER_COLS:
            if key not in cols and re.search(pat, c, re.I):
                cols[key] = i
                break
    return cols if "setup" in cols else None


def settle_rows(text, n, settled, zh=False):
    """Write "Resolved (Ch.n)" into the status cell of the settled IDs. A row that Chapter n settled before and
    no longer does (the chapter was written again) is open again. Returns (new text, IDs whose row changed)."""
    done, still = (f"已回收（第{n}章）", "未回收") if zh else (f"Resolved (Ch.{n})", "Planned")
    out, changed, section, cols = [], [], "", None
    for line in text.splitlines(keepends=True):
        s = line.strip()
        if s.startswith("#"):
            section, cols = s.lower(), None
        elif s.startswith("|") and not set(s) <= set("|:- ") and (not section or any(k in section for k in ("foreshadow", "open loop", "伏笔", "悬念"))):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells[0].lower() in ("id", "编号", "#"):
                cols = header_map(cells)
            else:
                fid, at = re.sub(r"[`*]", "", cells[0]).strip(), (cols or {}).get("status", 5 if not cols and len(cells) >= 6 else None)
                if fid and at is not None and at < len(cells) and "\\|" not in line:
                    new = done if fid in settled and not is_resolved(cells[at]) else still if fid not in settled and cells[at] == done else None
                    if new:
                        changed.append(fid)
                        raw = line.split("|")  # everything else in the row stays as the author typed it
                        k = at + 1
                        raw[k] = f" {new} "
                        line = "|".join(raw)
        out.append(line)
    return "".join(out), changed


def parse_foreshadowing(texts):
    """Parse foreshadowing tables from Story Bibles, volume outlines and tracking files.

    The first table that lists an ID describes it; a later table (e.g. 追踪/伏笔.md) can still mark it resolved.
    """
    items = []
    seen_ids = {}
    for text in texts:
        section = ""
        in_archive = False
        cols = None
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("#"):
                section = s.lower()
                in_archive = ("archive" in section or "归档" in section)
                cols = None
                continue
            if not s.startswith("|") or set(s) <= set("|:- "):
                continue
            if section and not any(k in section for k in ("foreshadow", "open loop", "伏笔", "悬念")):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) < 4:
                continue
            if cells[0].lower() in ("id", "编号", "#") or "伏笔" in cells[0]:
                cols = header_map(cells)
                continue
            fid = re.sub(r"[`*]", "", cells[0]).strip()
            if not fid:
                continue
            if fid in seen_ids:
                known = seen_ids[fid]
                stat = cells[cols["status"]] if cols and cols.get("status", 99) < len(cells) else ""
                if not known["resolved"] and (in_archive or is_resolved(stat)):
                    known.update(resolved=True, status="resolved")
                continue

            # Support 6-col English: ID | Priority | Setup | Planted | Payoff target | Status
            # and 4-col Chinese:     编号 | 伏笔 | 埋在第几章 | 预计第几章收
            if cols:
                def at(key, default=""):
                    i = cols.get(key)
                    return cells[i] if i is not None and i < len(cells) else default
                prio, setup, planted_raw, target_raw, status_raw = at("prio", "P2"), at("setup"), at("planted"), at("target"), at("status")
            elif len(cells) >= 6:
                prio, setup, planted_raw, target_raw, status_raw = cells[1], cells[2], cells[3], cells[4], cells[5]
            elif len(cells) == 5:
                prio, setup, planted_raw, target_raw, status_raw = "P2", cells[1], cells[2], cells[3], cells[4]
            else:
                prio, setup, planted_raw, target_raw, status_raw = "P2", cells[1], cells[2], cells[3], ""

            prio_clean = re.sub(r"[*`]", "", prio).strip() or "P2"
            planted_nums = parse_chapter_Nums(planted_raw)
            target_nums = parse_chapter_Nums(target_raw)
            resolved = in_archive or is_resolved(status_raw)
            items.append({
                "id": fid,
                "priority": prio_clean,
                "setup": setup,
                "planted": planted_nums[0] if planted_nums else None,
                "target_raw": target_raw,
                "target_max": max(target_nums) if target_nums else None,
                "target_min": min(target_nums) if target_nums else None,
                "resolved": resolved,
                "status": "resolved" if resolved else (status_raw or "open"),
            })
            seen_ids[fid] = items[-1]
    return items


def analyze(bible_text: str, chapters, outline_texts=None, channel="ML"):
    """Analyze foreshadowing debt, pacing cooling streaks, and character dormancy."""
    outline_texts = outline_texts or []
    threads = parse_foreshadowing([bible_text, *outline_texts])

    ch_records = []
    for idx, (fname, text) in enumerate(chapters, 1):
        cnum = chapter_num(fname, idx)
        qr = qa_check.check(text, channel=channel)
        ch_records.append({
            "num": cnum,
            "file": fname,
            "words": qr["word_count"],
            "ai_score": qr["ai_score"],
            "appeal": qr["appeal"]["score"],
            "payoff_per_1k": qr["appeal"]["payoff_per_1k"],
            "hook_type": qr["hook_type"],
            "text": text,
        })

    max_ch = max((c["num"] for c in ch_records), default=0)

    overdue, due_soon, active = [], [], []
    for t in threads:
        if t["resolved"]:
            continue
        active.append(t)
        tmax = t["target_max"]
        tmin = t["target_min"]
        if tmax is not None and tmax < max_ch:
            overdue.append(t)
        elif tmin is not None and max_ch <= tmin <= max_ch + 3:
            due_soon.append(t)

    # Pacing cooling matrix: 3+ consecutive chapters with low payoff (<1.5/1k) or low appeal (<70)
    dry_streaks = []
    streak = []
    for c in ch_records:
        is_cool = c["payoff_per_1k"] < 1.5 or c["appeal"] < 70
        if is_cool:
            streak.append(c)
        else:
            if len(streak) >= 3:
                dry_streaks.append([s["file"] for s in streak])
            streak = []
    if len(streak) >= 3:
        dry_streaks.append([s["file"] for s in streak])

    # Character presence & dormancy (seen in >=2 chapters, absent for >=10 latest chapters)
    known = bible_check.bible_names(bible_text)
    presence = {}
    for name in known:
        first_token = name.split()[0]
        if len(first_token) < 3:
            continue
        pat = re.compile(r"\b" + re.escape(first_token) + r"\b")
        seen_in = [c["num"] for c in ch_records if pat.search(c["text"])]
        if seen_in:
            presence[name] = seen_in

    dormant = []
    for name, seen_in in sorted(presence.items()):
        if len(seen_in) >= 2 and (max_ch - seen_in[-1]) >= 10:
            dormant.append({"character": name, "last_seen_chapter": seen_in[-1], "absent_chapters": max_ch - seen_in[-1]})

    for c in ch_records:
        del c["text"]

    return {
        "latest_chapter": max_ch,
        "foreshadowing_total": len(threads),
        "foreshadowing_open": len(active),
        "overdue_foreshadowing": overdue,
        "due_soon_foreshadowing": due_soon,
        "dry_streaks": dry_streaks,
        "dormant_characters": dormant,
        "chapters": ch_records,
    }


def load_texts(path: Path):
    if not path or not path.exists():
        return []
    if path.is_file():
        return [path.read_text(encoding="utf-8")]
    return [p.read_text(encoding="utf-8") for p in sorted(path.rglob("*.md"), key=qa_check.natural_key) if not p.name.startswith("_")]


def main():
    ap = argparse.ArgumentParser(description="Foreshadowing debt & pacing cooling graph")
    ap.add_argument("bible", type=Path, help="story-bible.md or settings folder (设定/)")
    ap.add_argument("chapters", type=Path, help="chapters folder or file")
    ap.add_argument("--outline", type=Path, default=None, help="optional outline file or folder (大纲/)")
    ap.add_argument("--channel", choices=["ml", "fl", "ML", "FL"], default="ML")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    for p in (a.bible, a.chapters):
        if not p.exists():
            print(f"Not found: {p}", file=sys.stderr)
            return 2

    bible_text = bible_check.load_bible_text(a.bible)
    ch_files = bible_check.chapter_files(a.chapters)
    chapters = [(f.name, f.read_text(encoding="utf-8")) for f in ch_files]
    r = analyze(bible_text, chapters, load_texts(a.outline), a.channel.upper())

    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0

    print(f"Story Graph through Ch.{r['latest_chapter']} ({len(chapters)} files)")
    print(f"Foreshadowing: {r['foreshadowing_total']} total | {r['foreshadowing_open']} open | "
          f"{len(r['overdue_foreshadowing'])} OVERDUE | {len(r['due_soon_foreshadowing'])} due soon")
    for t in r["overdue_foreshadowing"]:
        print(f"  [OVERDUE] {t['id']} ({t['priority']}, target {t['target_raw']}): {t['setup']}")
    for t in r["due_soon_foreshadowing"]:
        print(f"  [DUE SOON] {t['id']} ({t['priority']}, target {t['target_raw']}): {t['setup']}")
    if r["dry_streaks"]:
        print(f"Pacing cooling alert: {len(r['dry_streaks'])} dry streak(s) of 3+ low-payoff/low-appeal chapters:")
        for st in r["dry_streaks"]:
            print(f"  * {' -> '.join(st)}")
    else:
        print("Pacing cooling: OK (no 3+ flat chapters in a row)")
    if r["dormant_characters"]:
        print("Dormant recurring characters (absent 10+ chapters):")
        for d in r["dormant_characters"]:
            print(f"  * {d['character']} (last in Ch.{d['last_seen_chapter']}, absent {d['absent_chapters']} ch)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
