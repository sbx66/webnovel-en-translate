#!/usr/bin/env python3
"""Daily-update and buffer tracker (MGS / contract milestones).

Usage:
  python3 scripts/schedule.py chapters/ --published 18
  python3 scripts/schedule.py chapters/ --published 18 --daily 1500 --per-day 1 --paywall 40

Reads every chapter file in the folder (natural order). The first N (--published) are live;
the rest are your buffer. Reports:
  - total / published / buffer words, buffer days at your daily target
  - MGS check: release days below the daily word floor (default 1,500 words a day, all chapters added up)
  - distance to 4,000 words (first screening) and 12,000 words (official minimum for a contract application)
  - distance to the paywall chapter if given
  - risk level: buffer < 3 days = HIGH, < 7 = MEDIUM
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_check  # noqa: E402

MILESTONES = [(4000, "Vetting: polish cover, synopsis, Ch.1-3"),
              (12000, "Contract application opens")]


def words(s):
    s = re.sub(r"^#.*$", "", s, flags=re.M)
    return len(qa_check.words(s))


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def plan(word_counts, published, daily=1500, per_day=1, paywall=None):
    pub, buf = word_counts[:published], word_counts[published:]
    total_pub, total_buf = sum(pub), sum(buf)
    days = len(buf) / per_day if per_day else 0
    risk = "HIGH" if days < 3 else "MEDIUM" if days < 7 else "LOW"
    # MGS counts words per day, so add up the chapters released together (1,200 is the per-chapter quality floor)
    short_days = []
    for i in range(0, len(word_counts), max(per_day, 1)):
        day = word_counts[i:i + max(per_day, 1)]
        if len(day) == max(per_day, 1) and sum(day) < daily:
            short_days.append([i + 1, i + len(day), sum(day)])
    short = [n for a, b, _ in short_days for n in range(a, b + 1)]
    nexts = []
    for target, label in MILESTONES:
        if total_pub < target:
            gap = target - total_pub
            avg = (sum(word_counts) / len(word_counts)) if word_counts else daily
            ch = -(-gap // max(int(avg), 1))
            in_buf = total_pub + total_buf >= target
            nexts.append({"milestone": target, "label": label, "words_to_go": gap, "chapters_to_go": ch,
                          "days_to_go": round(ch / per_day, 1), "already_in_buffer": in_buf})
    pw = None
    if paywall:
        pw = {"paywall_chapter": paywall, "chapters_to_go": max(0, paywall - published),
              "written": len(word_counts) >= paywall}
    return {"chapters_total": len(word_counts), "published": len(pub), "buffer_chapters": len(buf),
            "published_words": total_pub, "buffer_words": total_buf, "buffer_days": round(days, 1),
            "risk": risk, "chapters_below_daily_floor": short, "days_below_daily_floor": short_days, "milestones": nexts, "paywall": pw}


def main():
    ap = argparse.ArgumentParser(description="Daily update / buffer tracker")
    ap.add_argument("chapters", type=Path)
    ap.add_argument("--published", type=int, required=True, help="how many chapters are already live")
    ap.add_argument("--daily", type=int, default=1500, help="daily word floor (MGS: 1,500)")
    ap.add_argument("--per-day", type=int, default=1, help="chapters released per day")
    ap.add_argument("--paywall", type=int, help="planned paywall chapter number")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not a.chapters.is_dir():
        print(f"Not a folder: {a.chapters}", file=sys.stderr)
        return 2
    files = sorted((p for p in a.chapters.glob("*") if p.suffix in (".md", ".txt") and not p.name.startswith("_")),
                   key=natural_key)
    if a.published > len(files):
        print(f"--published {a.published} is more than the {len(files)} chapter files found", file=sys.stderr)
        return 2
    r = plan([words(f.read_text(encoding="utf-8")) for f in files], a.published, a.daily, a.per_day, a.paywall)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"Chapters: {r['chapters_total']} written | {r['published']} live | {r['buffer_chapters']} in buffer")
    print(f"Words: {r['published_words']:,} live | {r['buffer_words']:,} in buffer")
    print(f"Buffer: {r['buffer_days']} day(s) at {a.per_day} chapter(s)/day  ->  risk {r['risk']}")
    if r["risk"] != "LOW":
        print("  * Build the buffer to 7+ days before the paywall or contract review; a missed day can void MGS")
    if r["chapters_below_daily_floor"]:
        days = ", ".join(f"Ch.{x}" if x == y else f"Ch.{x}-{y}" for x, y, _ in r["days_below_daily_floor"][:15])
        print(f"  * Under {a.daily:,} words/day at {a.per_day} chapter(s)/day: {days}")
        print("    (only matters for MGS after the paywall; write longer chapters or release more per day)")
    for m in r["milestones"]:
        flag = " (already covered by buffer)" if m["already_in_buffer"] else ""
        print(f"  -> {m['milestone']:,}: {m['label']} | {m['words_to_go']:,} words, ~{m['chapters_to_go']} chapters, "
              f"~{m['days_to_go']} days{flag}")
    if r["paywall"]:
        p = r["paywall"]
        print(f"  -> Paywall at Ch.{p['paywall_chapter']}: {p['chapters_to_go']} chapters to go"
              + ("" if p["written"] else " (not written yet: plan the hook chapter now)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
