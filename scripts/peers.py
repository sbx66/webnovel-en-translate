#!/usr/bin/env python3
"""Put a book next to similar books on Webnovel and say, in plain Chinese, where it differs.

  python3 scripts/peers.py <book_dir> [--book-title "English title"] [--per-day 2] [--paywall 31] [--json]
  python3 scripts/peers.py --measure ch1.txt ch2.txt --title "Some Book"    # CSV rows for chapters you may read yourself

The sample in references/peers/ holds public facts only: 60 charting titles with tags and votes, 8 chapter lists, and
measurements (no text) of 21 free opening chapters. To use a newer or closer sample, put books.csv, catalogs.csv or
chapters.csv with the same headers into 对标/同类书/ or peers/ inside the book; each file replaces the built-in one.

Different is not wrong. The sample shows what charting books do, not why they chart. Never writes to the book.
"""

import argparse
import csv
import datetime as dt
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_check  # noqa: E402
import bible_check  # noqa: E402
import qa_check  # noqa: E402
import title_check  # noqa: E402
from reader_data import pad  # noqa: E402

BUILT_IN = Path(__file__).resolve().parent.parent / "references" / "peers"
OWN_DIRS = ("对标/同类书", "peers")
STALE_DAYS = 120
WORD = re.compile(r"[A-Za-z0-9$][\w’'$,.%-]*")
MONEY = re.compile(r"[$€£₩¥]\s?\d|\d[\d,]* (?:dollars|bucks|yuan)|\b(?:thousand|million|hundred) (?:dollars|bucks)", re.I)
SYSTEM = re.compile(r"\bsystem\b|^\[.*\]|ding!", re.I)  # how the sample was measured
SYSTEM_STRICT = re.compile(r"\bsystem\b|\bhost\b|ding!", re.I)  # a phone notice in brackets is not the system
NUMBER_IN_TITLE = re.compile(r"\d|\$|\b(?:hundred|thousand|million|billion)\b", re.I)
FIELDS = ("words", "paragraphs", "median_paragraph_words", "dialogue_percent", "panels", "first_money_at", "first_system_at")


def measure(text, strict=False):
    """Structure of one chapter. Positions count the words before the paragraph; None means it never appears."""
    paras = qa_check.split_paragraphs(text)
    sizes = [len(WORD.findall(p)) for p in paras]
    starts = [sum(sizes[:i]) for i in range(len(sizes))]

    def first(pattern):
        return next((at for p, at in zip(paras, starts) if pattern.search(p)), None)

    return {
        "words": sum(sizes),
        "paragraphs": len(paras),
        "median_paragraph_words": sorted(sizes)[len(sizes) // 2] if sizes else 0,
        "dialogue_percent": round(100 * sum(bool(re.search(r"[\"“]", p)) for p in paras) / max(1, len(paras))),
        "panels": sum(p.startswith(("[", "【", "{")) for p in paras),
        "first_money_at": first(MONEY),
        "first_system_at": first(SYSTEM_STRICT if strict else SYSTEM),
    }


def load(book_dir=None):
    """-> (books, catalogs, chapters, about); a table in the book's own peers folder replaces the built-in one."""
    own = next((book_dir / d for d in OWN_DIRS if (book_dir / d).is_dir()), None) if book_dir else None
    tables, used = [], []
    for name in ("books", "catalogs", "chapters"):
        f = own / f"{name}.csv" if own and (own / f"{name}.csv").is_file() else BUILT_IN / f"{name}.csv"
        if f.parent != BUILT_IN:
            used.append(f"{name}.csv")
        with f.open(encoding="utf-8-sig", newline="") as fh:
            tables.append([{k: num(v) if k not in ("title", "tags", "genre", "board") else v for k, v in r.items()} for r in csv.DictReader(fh)])
    about = json.loads((BUILT_IN / "about.json").read_text(encoding="utf-8"))
    about["own_tables"] = used
    return (*tables, about)


def num(s):
    try:
        v = float(str(s).replace(",", ""))
        return int(v) if v == int(v) else v
    except ValueError:
        return None


def spread(values):
    v = sorted(x for x in values if x is not None)
    return {"low": v[0], "mid": statistics.median(v), "high": v[-1], "n": len(v)} if v else None


def since_page_one(chapters, key):
    """Words from the first line of the book to the first time something appears; None when it does not in these chapters."""
    done = 0
    for c in chapters:
        if c.get(key) is not None:
            return done + c[key]
        done += c["words"]
    return None


def english_title(proj):
    """The title in book_config.json, else a '书名：English title' line in the settings; a folder name is not a title."""
    if proj["config_path"] and re.search(r"[A-Za-z]", proj["title"]) and not re.search(r"[\u4e00-\u9fff]", proj["title"]):
        return proj["title"]
    root = proj["bible"]
    files = [] if not root or not root.exists() else [root] if root.is_file() else sorted(root.glob("*.md"))
    for f in files:
        m = re.search(r"^[\s\-*|]*(?:英文)?书名\**\s*[:：]\s*([A-Za-z0-9$\"“][^\n（|]{4,})", f.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip(" *\"“”")
    return None


def analyze(book_dir, chapters_dir, title=None, per_day=None, paywall=None, tables=None, channel="ML"):
    books, catalogs, chapters, about = tables or load(book_dir)
    files = {align_check.chapter_no(f) or i: f for i, f in enumerate(bible_check.chapter_files(chapters_dir), 1)} if chapters_dir and chapters_dir.is_dir() else {}
    texts = {n: f.read_text(encoding="utf-8") for n, f in sorted(files.items())}
    mine = [measure(texts[n], strict=True) for n in (1, 2, 3) if n in texts]
    lengths = [len(WORD.findall(re.sub(r"^#.*$", "", t, flags=re.M))) for t in texts.values()]
    r = {"book": book_dir.resolve().name, "about": about, "written": len(texts), "opening": [], "first": [], "plan": {}, "title": None}
    # The built-in sample is male-lead only. A female-lead book gets no verdict from those tables, only from its own.
    foreign = {x for x in ("books", "catalogs", "chapters") if channel == "FL" and f"{x}.csv" not in about["own_tables"]}
    r["foreign"] = sorted(foreign)

    for key in ("words", "median_paragraph_words", "dialogue_percent"):
        s = spread(c[key] for c in chapters)
        if mine and s:
            own = [m[key] for m in mine]
            mid = statistics.median(own)
            r["opening"].append({"key": key, "own": own, **s, "where": "above" if mid > s["high"] else "below" if mid < s["low"] else "inside"})
    by_book = {}
    for c in chapters:
        by_book.setdefault(c["title"], []).append(c)
    for key in ("first_money_at", "first_system_at"):
        seen = [since_page_one(sorted(cs, key=lambda c: c["chapter"]), key) for cs in by_book.values()]
        s = spread(seen)
        if mine and s and "chapters" not in foreign:
            r["first"].append({"key": key, "own": since_page_one(mine, key), **s, "of": len(seen)})

    r["measured"] = len(by_book)
    average = round(statistics.mean(lengths)) if lengths else 0
    pace = spread(c["chapters_per_day"] for c in catalogs)
    r["plan"] = {"paid": spread(c["first_paid_chapter"] for c in catalogs), "paywall": paywall, "pace": pace, "per_day": per_day, "average_words": average,
                 "days_of_stock": round(len(texts) / pace["mid"]) if pace and texts else None}
    names = [title_check.extract_chapter_title(files[n], t) for n, t in texts.items()]
    names = [re.sub(r"^(?:chapter|ch\.?)\s*\d+\s*[:.–—-]\s*", "", x or "", flags=re.I) for x in names]
    names = [x for x in names if x]
    if names:
        r["chapter_titles"] = {"own_words": statistics.median(len(x.split()) for x in names), "peer_words": spread(c["title_words"] for c in catalogs),
                               "own_numbers": round(100 * sum(bool(NUMBER_IN_TITLE.search(x)) for x in names) / len(names)),
                               "peer_numbers": spread(round(100 * c["titles_with_numbers"] / c["chapters"]) for c in catalogs if c["titles_with_numbers"] is not None)}
    all_titles = [b["title"] for b in books]
    share = lambda pat: sum(bool(re.search(pat, t)) for t in all_titles)  # noqa: E731
    r["chart_titles"] = {"n": len(books), "chars": spread(map(len, all_titles)), "colon": share(r":"), "first_person": share(r"\b(?:I|I'm|My|Me)\b"),
                         "system": share(r"(?i)\bsystem\b"), "multiplier": share(r"\d[\d,]*x\b")}
    if title:
        r["title"] = {"text": title, "chars": len(title), "first_person": bool(re.search(r"\b(?:I|I'm|My|Me)\b", title)), "colon": ":" in title}
    tags = Counter(t for b in books for t in b["tags"].split())
    r["tags"] = tags.most_common(12)
    r["harem"] = (tags["HAREM"], tags["NOHAREM"])
    r["synopsis_words"] = [round(q) for q in statistics.quantiles([b["synopsis_words"] for b in books], n=4)] if len(books) > 3 else None
    return r


NAMES = {"words": "每章词数", "median_paragraph_words": "每段词数（中间值）", "dialogue_percent": "带对话的段落 %",
         "first_money_at": "第一次出现具体金额", "first_system_at": "系统第一次露面"}
ADVICE = {("words", "above"): "比样本里最长的还长，手机上读着累，可以考虑拆章", ("words", "below"): "比样本里最短的还短",
          ("median_paragraph_words", "above"): "段落偏长，手机上会显得密", ("median_paragraph_words", "below"): "段落非常碎",
          ("dialogue_percent", "above"): "几乎全是对话，留意动作和场景够不够", ("dialogue_percent", "below"): "对话偏少，前几章可能显得闷"}


def fmt(v):
    return f"{v:,.0f}" if isinstance(v, int) or v == int(v) else f"{v:,.1f}"


def differences(r):
    if "chapters" in r["foreign"]:
        return []
    out = [f"{NAMES[x['key']].split('（')[0]}{'偏高' if x['where'] == 'above' else '偏低'}" for x in r["opening"] if x["where"] != "inside"]
    out += [f"{NAMES[x['key']]}偏晚" for x in r["first"] if x["own"] is not None and x["own"] > x["high"]]
    p = r["plan"]
    if p["paid"] and p["paywall"] and not p["paid"]["low"] <= p["paywall"] <= p["paid"]["high"]:
        out.append("收费章位置和同类差得多")
    return out


def report_lines(r, today=None):
    p = r["plan"]
    out = [f"=== 和同类书对比：{r['book']} ==="]
    if not r["opening"]:
        return out + ["没找到第 1–3 章，先写出开头再比。"]
    d = differences(r)
    male = r["foreign"]
    if male:
        out += ["[!] 这是女频书，自带样本全是男频：下面来自男频样本的数字只当背景，不要照着改。",
                "    想要真正的对比：把同类女频书的 books.csv、catalogs.csv、chapters.csv 放进 对标/同类书/（表头照抄 references/peers/，chapters.csv 可以用 --measure 量出来）。", ""]
    out += ["一句话：" + ("没有女频样本，开头这一项不下结论。" if "chapters" in male else "和同类书差得比较多的是：" + "、".join(d) + "。" if d else "开头的长短、段落和对话都在同类书的正常范围里。"), "",
            "【前 3 章】", "  " + pad("", 26) + pad("你的书", 24) + pad("同类书（最低–中间–最高）", 30) + "说明"]
    for x in r["opening"]:
        out.append(("  " + pad(NAMES[x["key"]], 26) + pad(" / ".join(map(fmt, x["own"])), 24)
                    + pad(f"{fmt(x['low'])} – {fmt(x['mid'])} – {fmt(x['high'])}", 30) + ("男频数字，仅供参考" if "chapters" in male else ADVICE.get((x["key"], x["where"]), "差不多"))).rstrip())
    for x in r["first"]:
        own = "前 3 章没出现" if x["own"] is None else f"第 {fmt(x['own'])} 词"
        late = x["own"] is None or x["own"] > x["high"]
        out.append("  " + pad(NAMES[x["key"]], 26) + pad(own, 24) + pad(f"第 {fmt(x['low'])} – {fmt(x['mid'])} – {fmt(x['high'])} 词", 30)
                   + ("比同类都晚，看看能不能提前" if late else "差不多") + (f"（{x['of']} 本里 {x['n']} 本有）" if x["n"] < x["of"] else ""))
    out += ["", "【连载安排】"]
    if p["paid"]:
        out.append(f"  从第几章开始收费：{p['paid']['n']} 本同类书是第 {p['paid']['low']}–{p['paid']['high']} 章，中间值第 {fmt(p['paid']['mid'])} 章"
                   + (f"；你定的是第 {p['paywall']} 章" if p["paywall"] else ""))
    if p["pace"]:
        out.append(f"  每天更几章：同类 {p['pace']['low']}–{p['pace']['high']} 章，中间值 {fmt(p['pace']['mid'])} 章" + (f"；你打算每天 {p['per_day']} 章" if p["per_day"] else ""))
        out.append(f"  你写了 {r['written']} 章，平均每章 {p['average_words']:,} 词；照同类的速度只够发 {p['days_of_stock']} 天")
    c, t = r["chart_titles"], r["title"]
    if "books" in male:
        return out + sample_note(r, today)
    out += ["", f"【书名】榜上 {c['n']} 本",
            f"  长度 {c['chars']['low']}–{c['chars']['high']} 个字符，中间值 {fmt(c['chars']['mid'])}" + (f"；你的 {t['chars']} 个" if t else ""),
            f"  用 I / My 的 {c['first_person']} 本，带冒号的 {c['colon']} 本，带 System 的 {c['system']} 本，带倍数（如 10,000x）的 {c['multiplier']} 本"]
    if t:
        out.append(f"  你的：{t['text']}")
    else:
        out.append("  没有拿到你的英文书名；加 --book-title \"书名\" 就能一起比")
    if r.get("chapter_titles"):
        n = r["chapter_titles"]
        out += ["", "【章名】", f"  你的一般 {fmt(n['own_words'])} 个词，同类 {fmt(n['peer_words']['low'])}–{fmt(n['peer_words']['high'])} 个",
                f"  带数字或金额的：你 {n['own_numbers']}%，同类 {n['peer_numbers']['low']}%–{n['peer_numbers']['high']}%"]
    out += ["", "【标签】榜上最常见：" + "、".join(f"{k} {v}" for k, v in r["tags"]),
            f"  写明后宫 {r['harem'][0]} 本，写明无后宫 {r['harem'][1]} 本。只选真的符合你书的标签"]
    if r["synopsis_words"]:
        q = r["synopsis_words"]
        out.append(f"【简介】一半的书在 {q[0]}–{q[2]} 词之间，中间值 {q[1]}（包含作者公告和加更规则，纯简介会更短）")
    return out + sample_note(r, today)


def sample_note(r, today=None):
    a, out = r["about"], []
    age = ((today or dt.date.today()) - dt.date.fromisoformat(a["date"])).days
    out += ["", f"样本：{a['date']} 的 Webnovel 男频公开榜单，前 3 章只量了 {r['measured']} 本。"
            + (f"用了你自己的 {'、'.join(a['own_tables'])}。" if a["own_tables"] else "")]
    if age > STALE_DAYS:
        out.append(f"[!] 样本已经 {age} 天了，榜单早就变了，建议重新取一次")
    out.append("能上榜的书才会被看到，所以这里只说明“大家都这么写”，不说明“这么写就会火”。不一样不等于错。")
    return out


def main():
    ap = argparse.ArgumentParser(description="Compare a book with similar books on Webnovel")
    ap.add_argument("book_dir", type=Path, nargs="?")
    ap.add_argument("--book-title", default=None)
    ap.add_argument("--per-day", type=int, default=None)
    ap.add_argument("--paywall", type=int, default=None)
    ap.add_argument("--measure", type=Path, nargs="+", help="chapter text files to measure instead; prints CSV rows for chapters.csv")
    ap.add_argument("--title", default="", help="with --measure: whose chapters these are")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.measure:
        w = csv.writer(sys.stdout, lineterminator="\n")
        w.writerow(["title", "chapter", *FIELDS])
        for i, f in enumerate(a.measure, 1):
            m = measure(f.read_text(encoding="utf-8"))
            w.writerow([a.title, align_check.chapter_no(f) or i, *("" if m[k] is None else m[k] for k in FIELDS)])
        return 0
    if not a.book_dir or not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(a.book_dir)
    r = analyze(a.book_dir, proj["chapters"], a.book_title or english_title(proj), a.per_day, a.paywall or proj.get("paywall"), channel=proj["channel"])
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else "\n".join(report_lines(r)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
