#!/usr/bin/env python3
"""编辑视角: read the book the way an editor does, many chapters in a row, against the reasons in real rejection letters.

  python3 scripts/editor_check.py <book_dir> [--book-title "..."]   # what a script can count, and a task sheet for one reading agent
  python3 scripts/editor_check.py <book_dir>                        # again when the agent is done: the report
  python3 scripts/editor_check.py <book_dir> --scan                 # only the counting, no agent
  python3 scripts/editor_check.py <book_dir> --again                # after a rewrite: read once more

Checks of single chapters cannot see that seven chapters have the same skeleton. A book that editors rejected for its opening, its
pace and "suspected AI" had 100/100 in the opening checklist of this skill. So there is no score here, and nothing here predicts
a contract or tells who wrote a text. It is about what a reader gets tired of.
"""

import argparse
import difflib
import hashlib
import json
import re
import shlex
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import character_cards  # noqa: E402
import import_book  # noqa: E402
import peers  # noqa: E402
import qa_check  # noqa: E402
from auto_packs import fill  # noqa: E402
from auto_write import dump, items_of, load_json, number, obj, objects, text_of, write  # noqa: E402

UP_TO = 30          # editors judge the first 10 to 30 chapters
TRIES = 3
GAP = 5             # chapters in a row without what the title promises
MULTI = re.compile(r"\b(\d[\d,]*)\s?x\b|[x×]\s?(\d[\d,]*)\b", re.I)
IDLE_PANEL = re.compile(r"\b(?:locked|available|unavailable|capped|requires?)\b", re.I)
NAMES = {"imagined comparisons": "想象出来的比喻（像谁欠了它钱似的）", "looked at": "“看了看……”", "Not X. fragments": "“Not X.” 碎句", "silence as a reaction": "用不说话、不看、不动代替反应",
         "the room freezes or explodes": "全场安静、炸锅、有人愣住", "for a long moment": "“过了好一会儿”", "his voice was low": "“声音很低、很平”",
         "punchline paragraphs": "段尾甩一句五个词以内的金句", "small business with objects": "摆弄小东西（折、推、敲、放下、翻过来）",
         "fingers and thumbs": "写手指、拇指、双手", "stopped or paused": "停住、停了一下", "somebody, nobody": "somebody / nobody 做了什么",
         "exact small numbers": "没必要的精确数字（十一步、四十秒）", "chopped sentences": "五个词以内的碎句"}
USUAL = {"imagined comparisons": 0.4, "looked at": 2.2, "Not X. fragments": 0.1, "silence as a reaction": 0.4, "the room freezes or explodes": 0.6, "for a long moment": 0.8, "his voice was low": 0.1, "punchline paragraphs": 10,
         "small business with objects": 0.4, "fingers and thumbs": 0.6, "stopped or paused": 0.6, "somebody, nobody": 0.2, "exact small numbers": 0.2, "chopped sentences": 13}  # highest rate in Ch.1-30 of three well-known translated web novels
REASONS = {"opening": "开头不抓人", "pace": "节奏拖", "characters": "人物没特点", "formula": "读着像套模板", "market": "不适合平台的读者"}


def multipliers(text):
    return {int((a or b).replace(",", "")) for a, b in MULTI.findall(text)} - {0, 1}


DEVICE = re.compile(r"\b(?:phone|screen|voicemail|texted|(?:a|the|her|his) (?:text|message)|buzz\w*|rang|unknown number|hung up|line (?:went|cut)|dialed)\b", re.I)
RANGE = re.compile(r"(?:up to|\d[\d,]*\s?x\s*(?:to|-|–))\s*\d[\d,]*\s?x", re.I)  # "10x to 10,000x" is a rule, not a payment
PAID_OUT = re.compile(r"\b(?:credited|wired|deposit(?:ed)?|delivered|received|cashback|returned)\b", re.I)
DOLLARS = re.compile(r"[$€£]\s?(\d[\d,]*(?:\.\d+)?)")


def paydays(texts):
    """{chapter: dollars} that system panels pay out."""
    out = {}
    for n, t in texts:
        panels = [p.lstrip("* ").split("]")[0] + "]" for p in qa_check.split_paragraphs(t) if p.lstrip("* ").startswith(("[", "【"))]
        got = [max(float(x.replace(",", "")) for x in DOLLARS.findall(p)) for p in panels
               if PAID_OUT.search(p) and DOLLARS.search(p) and not re.search(r"pending|suggested|limit|^\W*reject\b", p, re.I)]
        if got:
            out[n] = sum(got)
    return out


def promise_chapters(title, texts):
    """(the multiplier in the title, chapters where a system panel pays it out). (None, []) for a title without one."""
    big = max(multipliers(title), default=None)
    if not big:
        return None, []
    return big, [n for n, t in texts if any(p.lstrip("* ").startswith(("[", "【", "{")) and big in multipliers(RANGE.sub("", p)) and not IDLE_PANEL.search(p) for p in qa_check.split_paragraphs(t))]


def biggest_multiplier(texts):
    """{chapter: the biggest multiplier a system panel paid in it}. Rules, ranges and idle panels do not count."""
    out = {}
    for n, t in texts:
        got = [m for p in qa_check.split_paragraphs(t) if p.lstrip("* ").startswith(("[", "【")) and not IDLE_PANEL.search(p) for m in multipliers(RANGE.sub("", p))]
        if got:
            out[n] = max(got)
    return out


GROWS = re.compile(r"cultivat|immortal|level|\brank|evol|dungeon|awaken|strongest|martial|realm", re.I)
STEP = re.compile(r"\b(?:Layer|Level|Lv\.?|Stage|Rank|Tier|Star)\s*:?\s*(\d+)\b", re.I)


def steps_up(texts):
    """Chapters where a panel shows the lead one or two steps higher. Panels about other people jump and are passed over."""
    now, out = None, []
    for n, t in texts:
        for p in qa_check.split_paragraphs(t):
            m = STEP.search(p) if p.lstrip("* ").startswith(("[", "【")) and "(" not in p else None
            k = int(m.group(1)) if m else None
            if k and (now is None or now < k <= now + 2):
                now = k
                out += [n] if n not in out else []
    return out


def look_alike(chapters):
    """Pairs of names an English reader mixes up: the same first letter and nearly the same spelling (Lin, Ling)."""
    names = {}
    for c in character_cards.discover_characters(chapters):
        if c["mentions"] >= 10:
            for w in re.findall(r"[A-Z][a-z]+", c["name"]):
                if w not in character_cards.BARE_TITLES and w not in ("Mr", "Mrs", "Ms", "Dr", "Old", "Young", "Hall", "Steward", "Uncle", "Aunt"):
                    names[w] = max(names.get(w, 0), c["mentions"])
    got = sorted(names)
    return [(a, b) for i, a in enumerate(got) for b in got[i + 1:]
            if a[0] == b[0] and difflib.SequenceMatcher(None, a, b).ratio() >= 0.75]


def siblings(root):
    """English titles of the author's other books that lie next to this one."""
    out = []
    for f in sorted(root.resolve().parent.glob("*/book_config.json")):
        if f.parent != root.resolve():
            try:
                out.append(text_of(obj(load_json(f)).get("title")))
            except (OSError, ValueError):
                continue
    return [t for t in out if t]


SMALL = set("a an the i my me you your he she his her it to of in on for with and or is are was every all by from at".split())


def same_idea(title, others):
    """Titles that sell the same thing: the same multiplier, or half of the words."""
    def core(t):
        return {w for w in re.findall(r"[a-z]{2,}", t.lower())} - SMALL
    a = core(title)
    return [t for t in others if t != title and (multipliers(title) & multipliers(t) or a and core(t) and len(a & core(t)) >= max(2, min(len(a), len(core(t))) / 2))]


def ending(text):
    """'panel' or 'phone' when the last lines are a system panel or a phone, else ''."""
    last = qa_check.split_paragraphs(text)[-3:]
    if any(p.lstrip("* ").startswith(("[", "【")) for p in last[-2:]):
        return "panel"
    return "phone" if DEVICE.search(" ".join(last)) else ""


def dry(chapters, first, last):
    """The longest run of chapters without the promise: (from, to) or None."""
    marks = [first - 1, *chapters, last + 1]
    a, b = max(zip(marks, marks[1:]), key=lambda x: x[1] - x[0])
    return (a + 1, b - 1) if b - a > 1 else None


def scan(texts, title, tables=None):
    """What can be counted. texts: [(number, text)] in order. Returns a list of {reason, what}."""
    out, last = [], texts[-1][0]
    books, _, chapters, _ = tables or peers.load()
    one = dict(texts).get(1)
    if one and re.search(r"system|\d\s?x\b", title, re.I):
        here = peers.measure(one, strict=True)
        rows = [r["first_system_at"] for r in chapters if r["chapter"] == 1 and r["first_system_at"] is not None]
        at = here["first_system_at"]
        if rows and (at is None or at > max(rows)):
            out.append({"reason": "opening", "what": (f"书名卖的是系统，第 1 章到第 {at} 词才出现（全章 {here['words']} 词）" if at is not None else "书名卖的是系统，第 1 章里没有出现")
                        + f"；同类上榜书是第 {min(rows)}–{max(rows)} 词（样本只有 {len(rows)} 本）"})
    big, paid = promise_chapters(title, texts)
    if big:
        hole = dry(paid, texts[0][0], last)
        if hole and hole[1] - hole[0] + 1 >= GAP:
            out.append({"reason": "pace", "what": f"书名答应 {big:,} 倍，系统面板" + (f"真正给到的只有第 {'、'.join(map(str, paid))} 章；第 {hole[0]}–{hole[1]} 章都没有" if paid else "到现在一次也没真正给过")})
        same = [r["title"] for r in books if big in multipliers(r["title"])]
        if len(same) >= 3:
            out.append({"reason": "market", "what": f"{len(books)} 本上榜书的样本里，已有 {len(same)} 本书名也写着 {big:,} 倍。光靠倍数大不新鲜，得有别的理由选你"})
    pay = paydays(texts)
    top = max(pay, key=pay.get, default=None)
    rest = [n for n, _ in texts if top and n > top]
    later = max((pay.get(n, 0) for n in rest), default=0)
    if len(pay) >= 3 and len(rest) >= GAP and later < pay[top] / 4:
        out.append({"reason": "pace", "what": f"系统到账在第 {top} 章到顶（${pay[top]:,.0f}），后面 {len(rest)} 章里最多的一章只有 ${later:,.0f}。看看后面拿什么代替这种爽感"})
    times = biggest_multiplier(texts)
    peak = max(times, key=times.get, default=None)
    after = [n for n, _ in texts if peak and n > peak]
    best = max((times.get(n, 0) for n in after), default=0)
    if len(times) >= 4 and len(after) >= GAP and best < times[peak] / 4:
        out.append({"reason": "pace", "what": f"最高倍数在第 {peak} 章就给了（{times[peak]:,} 倍），后面 {len(after)} 章里最多只有 {best:,} 倍。读者等的是越来越大"})
    ups = steps_up(texts) if GROWS.search(title) else []
    if len(ups) >= 3:
        holes = [(a + 1, b - 1) for a, b in zip(ups, [*ups[1:], last + 1]) if b - a - 1 >= GAP]
        if holes:
            out.append({"reason": "pace", "what": f"书名卖的是变强，主角升级在第 {'、'.join(map(str, ups))} 章；" + "、".join(f"第 {a}–{b} 章" for a, b in holes) + "一次也没有。那几章得有别的看得见的长进"})
    twins = look_alike([(f"Ch.{n}", t) for n, t in texts])
    if twins:
        out.append({"reason": "characters", "what": "名字太像，英文读者会认错人：" + "；".join(f"{a} / {b}" for a, b in twins[:6]) + "。改掉戏少的那个"})
    pooled = qa_check.habit_rates("\n\n".join(t for _, t in texts))
    heavy = [f"{NAMES[k]} {c} 处（{'占长段落的 ' if k == 'punchline paragraphs' else '每千词 ' if k in qa_check.HABITS else '占叙述句子的 '}{rate}{qa_check.unit(k)}，出名的书里最多 {USUAL[k]}）"
             for k, (c, rate, _, _) in pooled.items() if c >= len(texts) / 2 and rate > 2 * USUAL[k]]
    if heavy:
        out.append({"reason": "formula", "what": "写法用得太多：" + "；".join(heavy) + "。对的是三本出名翻译网文的前 30 章，只说明偏多，不能证明是谁写的"})
    ends = {n: ending(t) for n, t in texts}
    lazy = [n for n in ends if ends[n]]
    if len(lazy) >= 4 and len(lazy) >= len(texts) / 4:
        out.append({"reason": "formula", "what": f"{len(texts)} 章里有 {len(lazy)} 章靠手机或系统面板收尾（第 {'、'.join(map(str, lazy))} 章）。换成当面发生的事：有人推门、有人撒谎、主角当场做了决定"})
    if len(texts) >= 16:
        def rate(part):
            whole = "\n\n".join(t for _, t in part)
            return 1000 * sum(v[0] for k, v in qa_check.habit_rates(whole).items() if k in qa_check.HABITS) / max(1, len(qa_check.words(whole)))
        front, back = rate(texts[:10]), rate(texts[10:])
        if front > 3 and front > 1.5 * back:
            out.append({"reason": "opening", "what": f"前 10 章的套路写法每千词 {front:.1f} 处，后面只有 {back:.1f} 处。新读者和编辑先看到的是差的那一段：照后面的写法把前 10 章顺一遍"})
    need = max(4, round(len(texts) / 5))
    worn = qa_check.overused_phrases(texts, min_chapters=need, min_total=need, limit=8) if len(texts) >= need else []
    if worn:
        out.append({"reason": "formula", "what": "反复出现的说法：" + "；".join(f"“{w}” {c} 次，{len(ch)} 章" for w, c, ch in worn)})
    return out


SHEET = """# Read a Novel the Way an Editor Does

The author wants to know why readers or editors might stop. Read these chapters in order, in one go:
<<files>>

Title: <<title>>
<<synopsis>>
Do not praise to be kind, and do not invent faults. Well-written sentences are not the question; look at what the chapters do.
Nothing here is about who or what wrote the text: do not guess that. Every quote is copied exactly (5 to 25 words); a script
looks it up. Write in Chinese, quotes as they stand.

Save only this JSON to:
<<out>>

{
  "promise": "中文：读者看了书名，等着看到什么",
  "chapters": [{"n": 1, "shape": "中文一句：这一章的骨架，不写名字，如“遇到可怜人，推让，收下，系统到账”", "wins": "lead | rival | nobody", "gain": "中文：主角得到了什么、能不能马上用；没有就空着", "promise": true, "by": "strength | talk | trick | money | helper | gift | nobody"}],
  "same": [{"what": "中文：哪种骨架、段落收尾或小动作反复出现", "chapters": [4, 6, 8], "quotes": [{"chapter": 4, "quote": ""}, {"chapter": 6, "quote": ""}], "fix": "中文：留哪一次，其余怎么改"}],
  "voices": [{"who": ["name", "name"], "why": "中文：盖住名字分不出是谁，差在哪", "chapter": 5, "quote": "", "fix": "中文：这个人该怎么说话"}],
  "findings": [{"reason": "opening | pace | characters | formula | market", "why": "中文", "fix": "中文：具体改哪里", "chapter": 1, "quote": ""}],
  "keep": [{"why": "中文：好在哪，改稿时不能丢", "chapter": 1, "quote": ""}],
  "stop": {"chapter": 5, "why": "中文：如果只是随便看看，你会在哪一章放下，为什么"}
}

- `chapters`: one entry for each chapter. Use the same words for the same skeleton, so that repetition shows. `promise` is true
  only when the chapter gives what the title sells, not when it talks about it.
- `by`: what settled the chapter's main trouble. strength = the lead's own power or skill; talk = arguing, bluffing, papers and rules;
  trick = a plan that works; helper = somebody stronger or an official steps in; gift = the system hands over exactly the missing thing.
- Set `by` against the title: somebody who opens a cultivation or fighting book waits to see that power used. If the lead mostly talks,
  is rescued, or is handed the answer, that belongs in `findings` (market or characters).
- What was announced with a date or a name (a trial, a duel, the big enemy) and has still not come? Does one joke or one kind of comparison
  about the lead's past come back in most chapters?
- Ask three things of the whole book. Does the lead's reason for holding back still hold after what they have gained since?
  Is it one country throughout (schools, food, police, manners)? Are the first chapters weaker than the later ones, which a new reader never reaches?
- Does anything not ordinary start the trouble, or is the lead only insulted once more? Is the system ever a problem: a limit, a price, a mistake?
  Do the opponents want different things and lose in different ways? Do chapters stop before anything has happened, or on news out of nowhere?
- `same`: only what happens three times or more, the most tiring first.
- `findings`: at most eight, the most serious first. A finding a reader of this genre would not mind does not belong here.
- `keep`: at most four. Lists you do not need stay empty. Inside the JSON write ' instead of ".
"""


def check(data, pages, numbers):
    """-> (the answer with checked quotes, problems)."""
    bad, out = [], {"promise": text_of(data.get("promise")), "stop": {"chapter": number(obj(data.get("stop")).get("chapter")), "why": text_of(obj(data.get("stop")).get("why"))}}
    rows = {number(c.get("n")): c for c in objects(data.get("chapters")) if text_of(c.get("shape"))}
    out["chapters"] = [{"n": n, "shape": text_of(rows[n]["shape"]), "wins": text_of(rows[n].get("wins")), "gain": text_of(rows[n].get("gain")), "promise": rows[n].get("promise") is True, "by": text_of(rows[n].get("by"))} for n in numbers if n in rows]
    if len(out["chapters"]) < len(numbers):
        bad.append(f"chapters: a shape is missing for Ch.{', '.join(str(n) for n in numbers if n not in rows)}")

    def quoted(it, where):
        at = pages.find(it.get("quote"), number(it.get("chapter")))
        if at is None:
            bad.append(f"{where}: the quote is not in the book; copy it exactly or delete the entry")
        return at
    for key in ("voices", "findings", "keep"):
        out[key] = []
        for i, it in enumerate(objects(data.get(key)), 1):
            at = quoted(it, f"{key} {i}")
            if key == "findings" and text_of(it.get("reason")) not in REASONS:
                bad.append(f"findings {i}: reason must be one of {', '.join(REASONS)}")
            elif at is not None and text_of(it.get("why")):
                out[key].append({"who": [text_of(x) for x in items_of(it.get("who"))], "reason": text_of(it.get("reason")), "why": text_of(it["why"]), "fix": text_of(it.get("fix")), "chapter": at, "quote": text_of(it["quote"])})
    out["same"] = []
    for i, it in enumerate(objects(data.get("same")), 1):
        quotes = [{"chapter": at, "quote": text_of(q["quote"])} for q in objects(it.get("quotes")) if (at := quoted(q, f"same {i}")) is not None]
        chapters = sorted({k for k in map(number, items_of(it.get("chapters"))) if k in numbers})
        if len(chapters) < 3 or len({q["chapter"] for q in quotes}) < 2:
            bad.append(f"same {i}: name three chapters or more, with quotes from at least two of them")
        else:
            out["same"].append({"what": text_of(it.get("what")), "chapters": chapters, "quotes": quotes, "fix": text_of(it.get("fix"))})
    return out, bad


BY = {"strength": "自己的本事", "talk": "讲道理、吓唬", "trick": "计策", "money": "花钱", "helper": "别人出手", "gift": "系统送来", "nobody": "没解决"}


def solved(rows):
    """What the `by` column says about the whole book, as findings in the shape of scan()."""
    at = {k: [c["n"] for c in rows if c.get("by") == k] for k in BY}
    known, out = sum(map(len, at.values())), []
    if known < 6:
        return out
    lent = sorted(at["helper"] + at["gift"])
    if len(lent) >= known / 3:
        out.append({"reason": "characters", "what": f"{known} 章里有 {len(lent)} 章的难关是别人出手或系统正好送来的（第 {'、'.join(map(str, lent))} 章）。主角自己的决定要能定输赢：帮手只帮一半，或者帮了要付代价"})
    top = max(("strength", "talk", "trick", "money"), key=lambda k: len(at[k]))
    if len(at[top]) >= known / 2:
        out.append({"reason": "formula", "what": f"{known} 章里有 {len(at[top])} 章都靠“{BY[top]}”过关（第 {'、'.join(map(str, at[top]))} 章）。换一种赢法，也让这一招失灵一次"})
    return out


def report(title, numbers, counted, r=None):
    def at(ns):
        return "第 " + "、".join(map(str, ns)) + " 章"
    counted = counted + solved(r["chapters"]) if r else counted
    out = [f"# 编辑视角：{title}", "", f"看了第 {numbers[0]}–{numbers[-1]} 章。不打分，不预测能不能签约，也判断不了是不是 AI 写的。", ""]
    if r and r["stop"]["why"]:
        out += [f"**随便看看的读者可能在第 {r['stop']['chapter']} 章放下**：{r['stop']['why']}", ""]
    for key, name in REASONS.items():
        lines = [f"- （脚本数的）{c['what']}" for c in counted if c["reason"] == key]
        if r:
            if key == "formula":
                for s in r["same"]:
                    lines += [f"- {s['what']}（{at(s['chapters'])}）", *[f"  > 第 {q['chapter']} 章：{q['quote']}" for q in s["quotes"]], f"  - 改法：{s['fix']}"]
            extra = [{**v, "why": f"{'、'.join(v['who'])}：{v['why']}"} for v in r["voices"]] if key == "characters" else []
            for f in extra + [f for f in r["findings"] if f["reason"] == key]:
                lines += [f"- 第 {f['chapter']} 章：{f['why']}", f"  > {f['quote']}", f"  - 改法：{f['fix']}"]
        if lines:
            out += [f"## {name}", "", *lines, ""]
    if r:
        wins = [c for c in r["chapters"] if c["wins"] == "rival"]
        out += ["## 每章在做什么", "", f"读者等的是：{r['promise']}。真正给到的：{at([c['n'] for c in r['chapters'] if c['promise']]) if any(c['promise'] for c in r['chapters']) else '没有'}。" + (f"对手赢的：{at([c['n'] for c in wins])}。" if wins else ""), "",
                "| 章 | 骨架 | 谁赢 | 靠什么 | 主角得到什么 |", "| ---: | :--- | :--- | :--- | :--- |",
                *[f"| {c['n']} | {import_book.cell(c['shape'])} | {({'lead': '主角', 'rival': '对手', 'nobody': '没人'}).get(c['wins'], '-')} | {BY.get(c['by'], '-')} | {import_book.cell(c['gain'])} |" for c in r["chapters"]], ""]
        if r["keep"]:
            out += ["## 改稿时别丢掉", "", *[x for k in r["keep"] for x in (f"- 第 {k['chapter']} 章：{k['why']}", f"  > {k['quote']}")], ""]
    return "\n".join(out)


def shapes_file(root):
    return root / "_auto" / "shapes.json"


def load_shapes(root):
    try:
        return {int(k): text_of(v) for k, v in json.loads(shapes_file(root).read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def save_shapes(root, new):
    dump(shapes_file(root), {str(k): v for k, v in sorted({**load_shapes(root), **new}.items())})


def step(book, title=None, only_scan=False, again=False):
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(book)
    files = {n: f for n, f in import_book.chapters_of({**proj, "source_zh": None}).items() if n}
    numbers = sorted(files)[:UP_TO]
    if len(numbers) < 3:
        raise ValueError("至少要有三章英文正文，才看得出整本书的问题")
    title = title or peers.english_title(proj) or proj["title"]
    texts = [(n, files[n].read_text(encoding="utf-8")) for n in numbers]
    counted, folder = scan(texts, title), proj["root"] / "_editor"
    twins = same_idea(title, siblings(proj["root"]))
    if twins:
        counted.append({"reason": "market", "what": f"和作者自己的书撞点子：{'；'.join(twins)}。编辑会一起看到，一次只交一本，下一本换点子"})
    if only_scan:
        return report(title, numbers, counted).split("\n"), 0
    task, out, state = folder / "read.md", folder / "read.json", folder / "state.json"
    print_of = hashlib.sha1("\n".join(t for _, t in texts).encode("utf-8")).hexdigest()[:12]
    s = json.loads(state.read_text(encoding="utf-8")) if state.is_file() else {}
    if again or s.get("text") != print_of:
        for f in (task, out):
            if f.is_file():
                f.replace(f.with_name(f"old_{f.name}"))
        s = {"text": print_of, "tries": []}
        dump(state, s)
    cmd = f"python3 {shlex.quote(str(SCRIPT_DIR / 'webnovel.py'))} editor {shlex.quote(str(proj['root']))}"
    if not task.is_file():
        about = [f for f in (proj["root"] / "pitch-pack.md", *sorted((proj["root"] / "_import" / "other").glob("*.md"))) if f.is_file()]
        write(task, fill(SHEET, files="\n".join(f"- {files[n]}" for n in numbers), title=title, out=out, synopsis="Synopsis, if it is filled in: " + ", ".join(map(str, about)) + "\n" if about else ""))
    if not out.is_file():
        return [f"告诉用户：正在像编辑那样连读第 {numbers[0]}–{numbers[-1]} 章", *[f"  - 脚本先数出来的：{c['what']}" for c in counted], "DO NOW:",
                "  Start one agent with a fresh context (it must not know the author's plans) and give it only this line:", f'  [strongest model] Read "{task}" and do exactly what it says.', "THEN RUN AGAIN:", f"  {cmd}", "STATE: WAIT"], 0
    try:
        r, bad = check(load_json(out), import_book.Pages({n: files[n] for n in numbers}), numbers)
    except ValueError as e:
        r, bad = None, [str(e)]
    if bad:
        now = hashlib.sha1(out.read_bytes()).hexdigest()[:12]
        s["tries"] = [*[x for x in s["tries"] if x != now], now]
        dump(state, s)
        if r is None or len(s["tries"]) < TRIES:
            stop = r is None and len(s["tries"]) >= TRIES
            return ["告诉用户：" + ("阅读结果三次都读不出来，需要重来" if stop else "阅读结果有几处要核对，正在改"), "DO NOW:", f"  Fix {out}:" if not stop else f"  Delete {out} and run the command again.",
                    *[f"  - {b}" for b in bad[:12]], "THEN RUN AGAIN:", f"  {cmd}", "STATE: BLOCKED" if stop else "STATE: WAIT"], int(stop)
    page = proj["root"] / "编辑视角.md"
    write(page, report(title, numbers, counted, r))
    save_shapes(proj["root"], {c["n"]: c["shape"] for c in r["chapters"]})
    return [f"告诉用户：看完了，报告在 {page}", f"  - 可能在第 {r['stop']['chapter']} 章放下：{r['stop']['why']}", *[f"  - {s['what']}（{len(s['chapters'])} 章）" for s in r["same"][:3]],
            "DO NOW:", "  Tell the author the three things that matter most, in plain words. Ask what THEY want to change before rewriting anything.", "STATE: DONE"], 0


def main():
    ap = argparse.ArgumentParser(description="编辑视角：连读前 30 章，对照真实拒签信里的理由找问题")
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--book-title")
    ap.add_argument("--scan", action="store_true", help="only what the script can count")
    ap.add_argument("--again", action="store_true", help="read once more")
    a = ap.parse_args()
    if not a.book_dir.is_dir():
        print(f"找不到文件夹：{a.book_dir}", file=sys.stderr)
        return 2
    try:
        lines, code = step(a.book_dir, a.book_title, a.scan, a.again)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
