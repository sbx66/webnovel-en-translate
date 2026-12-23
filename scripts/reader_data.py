#!/usr/bin/env python3
"""Read the numbers from the author backend and say, in plain Chinese, where readers leave and what to look at.

  python3 scripts/reader_data.py <book_dir>                      # reads every table in 数据/ or data/
  python3 scripts/reader_data.py <book_dir> --file stats.csv
  python3 scripts/reader_data.py <book_dir> --since 2026-03-08   # before and after a change (new cover, new title...)
  python3 scripts/reader_data.py <book_dir> --template           # two empty tables to fill in

Two kinds of table, told apart by their headers (CSV, TSV, or a Markdown table; Chinese or English headers):
  per chapter: chapter, readers or views, [comments, unlocks, published]
  per day:     date, [impressions, clicks, readers, views, collections, power stones, comments, revenue]

Inkstone does not publish a description of its data page, so nothing here depends on one exact layout: unknown columns
are named and skipped. No outside benchmark is used either. A chapter is only compared with its neighbours in the same
book, and a week only with the week before. Never writes to the book.
"""

import argparse
import csv
import datetime as dt
import io
import json
import math
import re
import statistics
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_check  # noqa: E402
import bible_check  # noqa: E402
import qa_check  # noqa: E402

DATA_DIRS = ("数据", "data")
MIN_READERS = 100  # below this a percentage swings too much to judge a chapter
MIN_GAP = 0.03  # a drop must be this much worse than its neighbours
FRESH_CHAPTERS = 3  # without release dates, the newest chapters are left out: readers have not reached them yet
FRESH_DAYS = 7
MIN_DAYS = 5  # recorded days a window needs

ALIASES = {
    "chapter": "chapter ch chapterno chapternumber chapterid chaptername 章节 章 章号 章节号 章节名",
    "date": "date day 日期 时间 天",
    "readers": "readers uniquereaders uniqueusers users uv 读者 读者数 阅读人数 阅读用户 追读 追读人数 人数",
    "views": "views view reads pv pageviews chapterviews 阅读 阅读量 阅读数 阅读次数 浏览 浏览量",
    "impressions": "impressions impression exposure exposures 曝光 曝光量 展示 展示量",
    "clicks": "clicks click 点击 点击量 点击数",
    "collections": "collections collection collected collects libraryadds addedtolibrary 收藏 收藏数 收藏量 新增收藏 加书架 书架",
    "comments": "comments comment 评论 评论数 章评 段评",
    "stones": "powerstones powerstone stones ps 能量石 推荐票 票数",
    "unlocks": "unlocks unlock unlocked paidreaders purchases 解锁 解锁数 解锁人数 订阅 付费人数",
    "revenue": "revenue income earnings 收入 收益",
    "published": "published publishdate publisheddate releasedate released 发布日期 发布时间 上线日期 更新日期",
}
FIELD = {name: key for key, names in ALIASES.items() for name in names.split()}
LABEL = {"readers": "读者数", "views": "阅读量", "impressions": "曝光", "clicks": "点击", "collections": "收藏",
         "comments": "评论", "stones": "能量石", "unlocks": "解锁", "revenue": "收入"}
TOTAL_ROW = re.compile(r"^(?:total|sum|average|avg|合计|总计|平均|小计)", re.I)

TEMPLATE = """# 表一：每章数据，存成 书的文件夹/数据/章节数据.csv（没有的列整列删掉就行）
章节,读者数,评论数,解锁人数,发布日期
1,,,,
2,,,,

# 表二：每天数据，存成 书的文件夹/数据/每日数据.csv
日期,曝光,点击,阅读量,收藏,能量石,评论数,收入
2026-03-01,,,,,,,
2026-03-02,,,,,,,
"""


# ---------- reading tables ----------

def number(s):
    """'1,234' '1.2K' '3.4万' '56%' -> float; blank or dash -> None."""
    s = str(s or "").strip().replace(",", "").replace("，", "").lstrip("$¥￥")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([kKmM万千%]?)\+?", s)
    if not m:
        return None
    return float(m.group(1)) * {"k": 1e3, "千": 1e3, "m": 1e6, "万": 1e4, "%": 0.01}.get(m.group(2).lower(), 1)


def day(s):
    m = re.search(r"(20\d\d)\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", str(s or ""))
    m = m or re.fullmatch(r"\s*(20\d\d)(\d\d)(\d\d)\s*", str(s or ""))
    try:
        return dt.date(*map(int, m.groups())) if m else None
    except ValueError:
        return None


def chapter_number(s):
    s = str(s or "").strip()
    m = re.match(r"(?:ch(?:apter)?\.?\s*|第\s*)?(\d+)", s, re.I)
    if m:
        return int(m.group(1))
    m = re.match(r"第([零〇一二两三四五六七八九十百千]+)[章回]", s)
    return align_check.cn_to_int(m.group(1)) if m else None


def field(header):
    h = re.sub(r"[(（\[].*?[)）\]]", "", str(header)).lower()
    return FIELD.get(re.sub(r"[\s_\-.#*:：]", "", h))


def split_rows(text):
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        return []
    if lines[0].lstrip().startswith("|") or (lines[0].count("|") >= 1 and "," not in lines[0] and "\t" not in lines[0]):
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines if "|" in ln]
        return [r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)]
    sep = max("\t,;", key=lines[0].count)
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO("\n".join(lines)), delimiter=sep)]


def blocks(text):
    """One file may hold several tables: a new one starts at each header row."""
    out = []
    for ln in text.splitlines():
        if not ln.lstrip().startswith("#") and {field(c.strip(' "')) for c in re.split(r"[|\t,;]", ln)} & {"chapter", "date"}:
            out.append([])
        if out:
            out[-1].append(ln)
    return ["\n".join(b) for b in out]


def parse_table(text):
    """-> {'kind': 'chapter' | 'day', 'rows': {key: {field: value}}, 'unknown': [...], 'notes': [...]} or None."""
    rows = split_rows(text)
    if len(rows) < 2:
        return None
    heads = [field(h) for h in rows[0]]
    kind = "chapter" if "chapter" in heads else "day" if "date" in heads else None
    if kind is None:
        return None
    out = {"kind": kind, "rows": {}, "notes": [], "unknown": [h for h, f in zip(rows[0], heads) if f is None and h]}
    skipped, twice = [], []
    for r in rows[1:]:
        cells = {}
        for f, v in zip(heads, r):
            if f and f not in cells:
                cells[f] = v
        raw = cells.pop("chapter" if kind == "chapter" else "date", "")
        if TOTAL_ROW.match(raw) or not any(r):
            continue
        key = chapter_number(raw) if kind == "chapter" else day(raw)
        if key is None:
            skipped.append(raw)
            continue
        if key in out["rows"]:
            twice.append(str(key))
        vals = {f: (day(v) if f == "published" else number(v)) for f, v in cells.items() if f != "date"}
        out["rows"][key] = {f: v for f, v in vals.items() if v is not None}
    if skipped:
        out["notes"].append(f"有 {len(skipped)} 行没认出是哪一{'章' if kind == 'chapter' else '天'}，已跳过：{'、'.join(skipped[:3])}")
    if twice:
        out["notes"].append(f"重复出现，以最后一行为准：{'、'.join(twice[:5])}")
    return out if out["rows"] else None


def read_text(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):  # Excel on a Chinese system saves CSV as GBK
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def file_day(p):
    m = re.search(r"20\d\d-?\d\d-?\d\d", p.name)
    return (m and day(m.group(0))) or dt.date.fromtimestamp(p.stat().st_mtime)


def load(book_dir, only=None):
    """Newest per-chapter table, and all per-day tables merged. -> (chapter table, day table, files that could not be read)."""
    files = [only] if only else [p for d in DATA_DIRS if (book_dir / d).is_dir() for p in (book_dir / d).iterdir()
                                 if p.suffix.lower() in (".csv", ".tsv", ".txt", ".md") and not p.name.startswith((".", "_"))]
    chapters = days = None
    bad = []
    for p in sorted(files, key=lambda p: (file_day(p), p.stat().st_mtime, p.name)):
        tables = [t for t in map(parse_table, blocks(read_text(p))) if t]
        if not tables:
            bad.append(p.name)
        for t in tables:
            t["file"], t["asof"] = p.name, file_day(p)
            if t["kind"] == "chapter":
                chapters = t
            elif days is None:
                days = t
            else:
                for k, v in t["rows"].items():
                    days["rows"].setdefault(k, {}).update(v)
                days["file"] += "、" + p.name
                days["notes"] += t["notes"]
                days["unknown"] = list(dict.fromkeys(days["unknown"] + t["unknown"]))
    return chapters, days, bad


# ---------- per chapter ----------

def wilson_high(k, n, z=1.96):
    """Upper end of the 95% range for a share k/n."""
    p = min(k / n, 1.0)
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def chapter_steps(table, today, paywall=None):
    """How many readers of Ch.n go on to Ch.n+1, and which steps are worse than their neighbours by more than chance."""
    rows = table["rows"]
    metric = next((m for m in ("readers", "views") if sum(m in r for r in rows.values()) >= 2), None)
    if metric is None:
        return {"metric": None, "steps": [], "missing": []}
    have = sorted(n for n, r in rows.items() if r.get(metric))
    if any("published" in rows[n] for n in have):
        fresh = {n for n in have if "published" in rows[n] and (today - rows[n]["published"]).days < FRESH_DAYS}
        rule = f"发布不满 {FRESH_DAYS} 天"
    else:
        fresh = set(have[-FRESH_CHAPTERS:])
        rule = f"最新 {FRESH_CHAPTERS} 章"
    steps = []
    for a, b in zip(have, have[1:]):
        if b != a + 1:
            continue
        n, k = rows[a][metric], rows[b][metric]
        steps.append({"from": a, "to": b, "before": int(n), "after": int(k), "rate": k / n, "lost": int(n - k), "status": "ok",
                      "fresh": b in fresh, "paywall": b == paywall})
    usable = [s for s in steps if not s["fresh"] and not s["paywall"]]
    for s in steps:
        if s["fresh"]:
            s["status"] = "fresh"
        elif s["paywall"]:
            s["status"] = "paywall"
        elif s["from"] == 1:
            s["status"] = "first"
        elif s["before"] < MIN_READERS:
            s["status"] = "few"
        else:
            # Losses shrink as a book goes on, so a chapter must be worse than both the ones before it and the ones after it
            sides = [[o for o in usable if o["from"] < s["from"]][-3:], [o for o in usable if o["from"] > s["from"]][:3]]
            if sum(map(len, sides)) < 3:
                s["status"] = "alone"
                continue
            s["usual"] = min(statistics.median(min(o["rate"], 1.0) for o in side) for side in sides if side)
            if wilson_high(s["after"], s["before"]) < s["usual"] and s["usual"] - s["rate"] >= MIN_GAP:
                s["status"] = "drop"
                s["extra_lost"] = round(s["before"] * s["usual"] - s["after"])
    return {"metric": metric, "steps": steps, "fresh": sorted(fresh), "fresh_rule": rule,
            "missing": sorted(set(range(have[0], have[-1] + 1)) - set(have)) if have else []}


def paid_share(table, metric):
    """[(chapter, readers, unlocks, share)] where both are known."""
    if metric is None:
        return []
    return [(n, int(r[metric]), int(r["unlocks"]), r["unlocks"] / r[metric])
            for n, r in sorted(table["rows"].items()) if r.get(metric) and r.get("unlocks")]


def chapter_text(files, n):
    """What a reader sees last in a chapter and first in the next one, plus the length of the chapter."""
    out = {}
    if n in files:
        text = files[n].read_text(encoding="utf-8")
        paras = qa_check.split_paragraphs(text)
        end = " / ".join(paras[-2:])
        out["ending"] = end if len(end) <= 260 else "…" + end[-260:].split(" ", 1)[-1]
        out["words"] = len(qa_check.words(re.sub(r"^#.*$", "", text, flags=re.M)))
    if n + 1 in files:
        paras = qa_check.split_paragraphs(files[n + 1].read_text(encoding="utf-8"))
        start = " / ".join(paras[:2])
        out["next_opening"] = start if len(start) <= 260 else start[:260].rsplit(" ", 1)[0] + "…"
    return out


# ---------- per day ----------

def running_totals(rows):
    """Columns that only ever go up over 8+ days are totals so far, not daily counts."""
    days = sorted(rows)
    out = []
    for f in ("impressions", "clicks", "readers", "views", "collections", "stones", "comments", "revenue"):
        v = [rows[d][f] for d in days if f in rows[d]]
        if len(v) >= 8 and all(b >= a for a, b in zip(v, v[1:])) and v[-1] > v[0]:
            out.append(f)
    return out


def daily(rows):
    """Per-day counts, with running totals turned into daily increases."""
    totals = running_totals(rows)
    out = {d: dict(r) for d, r in rows.items()}
    for f in totals:
        prev = None
        for d in sorted(rows):
            if f in rows[d]:
                if prev is None:
                    out[d].pop(f)
                else:
                    out[d][f] = rows[d][f] - prev
                prev = rows[d][f]
    return out, totals


def window(rows, start, end):
    """{field: (sum, recorded days)} for start <= day <= end."""
    out = {}
    for d, r in rows.items():
        if start <= d <= end:
            for f, v in r.items():
                s, n = out.get(f, (0, 0))
                out[f] = (s + v, n + 1)
    return out


def shift(new, old, count=True):
    """'up' | 'down' | 'same' for two (sum, days) pairs: at least 20% and, for counts, more than chance."""
    a, b = new[0] / new[1], old[0] / old[1]
    if b == 0:
        return "up" if new[0] >= 10 else "same"
    if abs(a - b) / b < 0.2:
        return "same"
    if count:
        expected = old[0] * new[1] / old[1]
        if abs(new[0] - expected) < 2 * math.sqrt(new[0] + expected * new[1] / old[1]):
            return "same"
    return "up" if a > b else "down"


def share_shift(k1, n1, k2, n2):
    """Compare two shares k/n (new, old) with a two-proportion test."""
    p = (k1 + k2) / (n1 + n2)
    if p <= 0 or p >= 1 or min(n1, n2) < MIN_READERS:
        return "same"
    z = (k1 / n1 - k2 / n2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return "up" if z > 2 else "down" if z < -2 else "same"


def compare_windows(rows, old, new):
    """Totals and conversion rates of two periods. old/new: (first day, last day)."""
    a, b = window(rows, *old), window(rows, *new)
    out = {"old": [str(d) for d in old], "new": [str(d) for d in new], "counts": [], "rates": []}
    for f in ("impressions", "clicks", "readers", "views", "collections", "stones", "comments", "revenue"):
        if f in a and f in b and min(a[f][1], b[f][1]) >= MIN_DAYS:
            out["counts"].append({"field": f, "old": a[f][0] / a[f][1], "new": b[f][0] / b[f][1],
                                  "trend": shift(b[f], a[f], f != "revenue")})
    base = next((f for f in ("clicks", "readers", "views") if f in a and f in b), None)
    for top, bottom, name in (("clicks", "impressions", "点击率"), ("collections", base, "收藏率")):
        if bottom and all(f in w and w[f][0] > 0 for f in (bottom,) for w in (a, b)) and top in a and top in b:
            if min(w[f][1] for w in (a, b) for f in (top, bottom)) >= MIN_DAYS:
                out["rates"].append({"name": name, "of": bottom, "old": a[top][0] / a[bottom][0], "new": b[top][0] / b[bottom][0],
                                     "trend": share_shift(b[top][0], b[bottom][0], a[top][0], a[bottom][0])})
    return out if out["counts"] or out["rates"] else None


def day_report(table, today, since=None):
    rows, totals = daily(table["rows"])
    rows = {d: r for d, r in rows.items() if d < today}  # today is not over yet
    out = {"totals": totals, "week": None, "change": None, "days": len(rows)}
    if not rows:
        return out
    last, one = max(rows), dt.timedelta(days=1)
    out["week"] = compare_windows(rows, (last - 13 * one, last - 7 * one), (last - 6 * one, last))
    if since:
        span = min((last - since).days + 1, (since - min(rows)).days, 14)
        if span >= MIN_DAYS:
            out["change"] = compare_windows(rows, (since - span * one, since - one), (since, since + (span - 1) * one))
    return out


# ---------- putting it together ----------

def analyze(book_dir, chapters_dir, only=None, today=None, paywall=None, since=None):
    today = today or dt.date.today()
    ch, days, bad = load(book_dir, only)
    files = {}
    if chapters_dir and chapters_dir.is_dir():
        files = {align_check.chapter_no(f) or i: f for i, f in enumerate(bible_check.chapter_files(chapters_dir), 1)}
    r = {"book": book_dir.resolve().name, "chapters_written": len(files), "unreadable": bad, "chapter": None, "day": None}
    if ch:
        s = chapter_steps(ch, ch["asof"] if ch["asof"] < today else today, paywall)
        for x in s["steps"]:
            if x["status"] == "drop":
                x.update(chapter_text(files, x["from"]))
                x["comments"] = ch["rows"][x["from"]].get("comments")
        r["chapter"] = {**{k: ch[k] for k in ("file", "unknown", "notes")}, **s, "rows": len(ch["rows"]), "paid": paid_share(ch, s["metric"])}
    if days:
        r["day"] = {**{k: days[k] for k in ("file", "unknown", "notes")}, **day_report(days, today, since)}
    return r


def pad(s, width):
    """Pad to a display width; a Chinese character takes two columns."""
    return s + " " * max(1, width - sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s))


def pct(x):
    return f"{x * 100:.1f}%" if x < 0.1 else f"{x * 100:.0f}%"


def headline(r):
    c = r["chapter"]
    if c and c["steps"]:
        drops = sorted((s for s in c["steps"] if s["status"] == "drop"), key=lambda s: -s["extra_lost"])
        if drops:
            s = drops[0]
            return f"先看第 {s['from']} 章：读完它的人只有 {pct(s['rate'])} 点开第 {s['to']} 章，附近几章一般是 {pct(s['usual'])}，多走了大约 {s['extra_lost']} 人。"
        if any(s["status"] == "ok" for s in c["steps"]):
            return "没有哪一章掉人特别明显，各章流失都在正常波动里。"
        return "现在的数据还不够判断哪一章有问题，再攒一段时间。"
    d = r["day"]
    if d and d["week"]:
        moved = [LABEL[x["field"]] + ("涨了" if x["trend"] == "up" else "跌了") for x in d["week"]["counts"] if x["trend"] != "same"]
        return "最近 7 天和前 7 天比：" + ("、".join(moved) if moved else "没有明显变化") + "。"
    return "现在的数据还不够下结论。"


STATUS = {"drop": "← 掉得不正常，先看这里", "few": f"人数不到 {MIN_READERS}，不下结论", "fresh": "太新，读者还没追到", "paywall": "付费墙，掉人正常，单独看",
          "first": "第 1 章掉得多很常见，不和别章比", "alone": "可比的章节太少", "ok": ""}


def comparison_lines(c):
    word = {"up": "涨", "down": "跌", "same": "差不多（正常波动）"}
    fmt = lambda v: f"{v:,.1f}" if v < 10 else f"{v:,.0f}"  # noqa: E731
    out = [f"  前：{c['old'][0]} 到 {c['old'][1]}    后：{c['new'][0]} 到 {c['new'][1]}"]
    out += [f"  每天{LABEL[x['field']]}：{fmt(x['old'])} → {fmt(x['new'])}，{word[x['trend']]}" for x in c["counts"]]
    out += [f"  {x['name']}（÷{LABEL[x['of']]}）：{pct(x['old'])} → {pct(x['new'])}，{word[x['trend']]}" for x in c["rates"]]
    return out


def report_lines(r, since=None):
    out = [f"=== 数据分析：{r['book']} ==="]
    out += [f"[!] 没看懂这个文件，表头里要有“章节”或“日期”：{n}" for n in r["unreadable"]]
    if not r["chapter"] and not r["day"]:
        return out + [
            "还没有读者数据，所以现在分析不了读者在哪里流失。",
            f"书稿现状：已写 {r['chapters_written']} 章。",
            "",
            "书上线后这样做（任选一种）：",
            "  1. 最省事：把后台数据页截图发给 AI，让它帮你抄成表格再分析",
            "  2. 自己填：加 --template 打印两张空表，填好放进书的文件夹里的 数据/ 文件夹",
            "建议上线满 2 周再看，太早的数字波动大，容易误判。",
        ]
    out += [f"一句话：{headline(r)}", ""]
    c = r["chapter"]
    if c:
        out.append(f"【读者在哪一章走掉】数据：{c['file']}，{c['rows']} 章")
        if c["metric"] is None:
            out.append("  表里没有“读者数”或“阅读量”，算不了流失。")
        else:
            if c["metric"] == "views":
                out.append("  用的是阅读量，同一个人重看会重复算，所以只能看大概；有“读者数”会更准。")
            out.append("  " + pad("从 → 到", 12) + pad(LABEL[c["metric"]], 18) + pad("继续读的", 10) + "说明")
            for s in c["steps"]:
                step = f"{s['from']} → {s['to']}"
                nums = f"{s['before']:,} → {s['after']:,}"
                more = "后一章反而更多，可能有外部流量或重看" if s["rate"] > 1.02 and s["status"] == "ok" else STATUS[s["status"]]
                out.append(("  " + pad(step, 12) + pad(nums, 18) + pad(pct(s["rate"]), 10) + more).rstrip())
            head = {s["from"]: s for s in c["steps"] if s["from"] in (1, 2)}
            if len(head) == 2 and not head[2]["fresh"]:
                out.append(f"  前 3 章合计：100 个读完第 1 章的人里，约 {head[2]['after'] / head[1]['before'] * 100:.0f} 个看到第 3 章")
            if c["fresh"]:
                out.append(f"  没有参与判断：{c['fresh_rule']}（第 {'、'.join(map(str, c['fresh']))} 章）")
            if c["missing"]:
                out.append(f"  表里缺这些章：{'、'.join(map(str, c['missing'][:12]))}，缺口前后没法比")
            for s in sorted((s for s in c["steps"] if s["status"] == "drop"), key=lambda s: -s["extra_lost"])[:3]:
                out += ["", f"  第 {s['from']} 章要看什么（没点下一章，原因多半在这一章里）："]
                if "words" in s:
                    out.append(f"    这章 {s['words']:,} 词" + (f"，评论 {int(s['comments'])} 条，先看评论怎么说" if s["comments"] else ""))
                    out.append(f"    结尾：{s['ending']}")
                if "next_opening" in s:
                    out.append(f"    下一章开头：{s['next_opening']}")
                if "words" not in s:
                    out.append("    没找到这一章的正文文件")
            if c["paid"]:
                out += ["", "  付费情况（解锁 ÷ " + LABEL[c["metric"]] + "）："]
                out += [f"    第 {n} 章：{u:,} ÷ {v:,} = {pct(p)}" for n, v, u, p in c["paid"][:8]]
        out.append("")
    d = r["day"]
    if d:
        out.append(f"【最近走势】数据：{d['file']}，{d['days']} 天（不含今天）")
        if d["totals"]:
            out.append(f"  这些列一直在涨，按“累计数”处理，已换算成每天新增：{'、'.join(LABEL[f] for f in d['totals'])}。不对的话告诉 AI")
        out += comparison_lines(d["week"]) if d["week"] else [f"  要连续两个 7 天、每段至少 {MIN_DAYS} 天有数据才能比，现在不够"]
        if since:
            out += ["", f"【{since} 改动前后】"]
            out += (comparison_lines(d["change"]) + ["  只能说明前后有没有变化，不能证明就是这次改动带来的；同一时间别改两样东西"]) if d["change"] else [
                f"  改动前后都至少要有 {MIN_DAYS} 天数据，现在不够"]
        out.append("")
    for t in (c, d):
        if t:
            out += [f"[!] {n}" for n in t["notes"]]
            if t["unknown"]:
                out.append(f"[!] 没认出这些列，没有用上：{'、'.join(t['unknown'])}")
    out.append("数字只告诉你去看哪一章，不告诉你为什么。改之前先读那一章和评论。")
    return out


def main():
    ap = argparse.ArgumentParser(description="Plain-language analysis of author-backend numbers")
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--file", type=Path, help="one table to read instead of the 数据/ folder")
    ap.add_argument("--since", help="date of a change (YYYY-MM-DD), to compare before and after")
    ap.add_argument("--paywall", type=int, help="first paid chapter")
    ap.add_argument("--today", help=argparse.SUPPRESS)
    ap.add_argument("--template", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.template:
        print(TEMPLATE)
        return 0
    if not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    if a.file and not a.file.is_file():
        print(f"Not found: {a.file}", file=sys.stderr)
        return 2
    since = day(a.since)
    if a.since and not since:
        print(f"Not a date (YYYY-MM-DD): {a.since}", file=sys.stderr)
        return 2
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(a.book_dir)
    r = analyze(a.book_dir, proj["chapters"], a.file, day(a.today), a.paywall or proj.get("paywall"), since)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
    else:
        print("\n".join(report_lines(r, since)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
