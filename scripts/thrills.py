#!/usr/bin/env python3
"""爽点台账: what readers are waiting for, what was paid, and what each chapter changed.

  python3 scripts/thrills.py <book_dir>             # ledger, reminders and a plan for the next five chapters
  python3 scripts/thrills.py <book_dir> --template  # empty ledger to fill in by hand
  python3 scripts/thrills.py <book_dir> --json

`webnovel.py auto` keeps the ledger up to date. It is plain Markdown in tracking/ (or 追踪/), so it can be edited by hand.
Nobody publishes how many payoffs a chapter needs: the limits below are working rules, and every line is a hint.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import continuity  # noqa: E402

# key: (label, what it means, channels where it is common)
PAYOFFS = {
    "face_slap": ("打脸", "someone who looked down on the lead is proved wrong in front of witnesses", "ML FL"),
    "windfall": ("到账", "money, loot or resources land, with a number the reader can feel", "ML FL"),
    "power_up": ("突破", "a level, skill or tool that changes what the lead can do next", "ML"),
    "hard_win": ("硬仗", "the lead beats something stronger and pays a price for it", "ML"),
    "outsmart": ("智取", "a plan, or a detail planted earlier, springs", "ML FL"),
    "recognition": ("被认可", "the right person finally sees what the lead is worth", "ML FL"),
    "revenge": ("报仇", "a named wrong is repaid", "ML FL"),
    "rescue": ("护短", "the lead protects someone who matters", "ML FL"),
    "gain_ally": ("得助力", "a companion, follower or treasure joins for good", "ML FL"),
    "home": ("安稳", "a home, a meal or a family moment the lead has earned", "ML FL"),
    "chosen": ("偏爱", "the love interest picks or protects her in public", "FL"),
    "regret": ("追悔", "the one who hurt her finds out what he lost", "FL"),
    "grovel": ("挽回代价", "the one who hurt her gives up something real to make it right, and she owes him nothing for it", "FL"),
    "boundary": ("立规矩", "she names her terms and keeps to them when that costs her", "FL"),
    "unmasked": ("掉马", "a hidden identity or skill comes out", "FL ML"),
    "walk_away": ("转身走", "she signs, leaves or refuses, and means it", "FL"),
    "closer": ("靠近", "jealousy, touch or a confession moves the couple one real step", "FL"),
    "exposed": ("揭穿", "a schemer's lie is shown with proof", "FL ML"),
    "truth": ("真相", "a question the reader has carried for a while is answered", "ML FL"),
}
# WebNovel's own three kinds of cliffhanger (Writers Academy, "Cliffhangers", Oct 31 2025)
HOOKS = {"emotional": "情感", "physical": "动作", "narrative": "叙事"}
# How endings look on the page, each under one of the three kinds. Counted in charting books, see references/chart-craft.md
FORMS = {
    "next_step": ("下一步", "the lead has just decided, bet or accepted something concrete; the reader wants to see it done", "physical"),
    "payoff": ("收获", "a reward, a panel or a rule just understood, not used yet", "narrative"),
    "aftertaste": ("余味", "one dry or half-open line that shifts a relationship", "emotional"),
    "threat": ("威胁", "an enemy, a countdown or a sudden danger closes in", "physical"),
    "question": ("问题", "an urgent question nobody can answer yet", "narrative"),
    "reveal": ("揭露", "a truth or an identity comes out", "narrative"),
    "twist": ("反转", "what looked settled turns over", "narrative"),
}
SIZES = {"none": "无", "small": "小", "medium": "中", "big": "大"}
LEDGER_NAMES = continuity.THRILL_LEDGERS

DRY_LIMIT = 2      # chapters in a row without any payoff
SAME_LIMIT = 3     # same payoff or cliffhanger type this many times in a row
FORGET_AFTER = 5   # chapters an open item can go unmentioned
DEFAULT_WAIT = 8   # deadline when nobody set one
BIG_EVERY = 10     # chapters without a big payoff
LOVE_LIMIT = 4     # female-lead books: chapters in a row in which nothing moved between the leads
HER_WINS = 5       # female-lead books: chapters in a row in which she won nothing herself
LOVE = {"chosen", "regret", "walk_away", "closer", "grovel", "boundary"}
HERS = {"face_slap", "windfall", "power_up", "hard_win", "outsmart", "recognition", "revenge", "rescue", "gain_ally", "unmasked", "walk_away", "exposed", "boundary"}


def _key(table, text):
    """'打脸' or 'face_slap' -> 'face_slap'; unknown text is kept so hand-made types survive."""
    t = str(text or "").strip()
    low = re.sub(r"[\s-]+", "_", t.lower())
    if low in table:
        return low
    for k, v in table.items():
        if t == (v[0] if isinstance(v, tuple) else v):
            return k
    return t


def _label(table, key):
    v = table.get(key, key)
    return v[0] if isinstance(v, tuple) else (v or "")


def payoff_key(text):
    return _key(PAYOFFS, text)


def payoff_label(key):
    return _label(PAYOFFS, key)


def ending_of(*texts):
    """(kind, form) of an ending from whatever was written: 'physical', '动作·下一步', 'next step', ('physical', 'next_step').

    The kind is one of WebNovel's three, the form one of the seven in FORMS or ''. A form alone settles the kind.
    """
    parts = [p for t in texts for p in re.split(r"[·/|,，、:：()（）]", str(t or ""))]
    kinds, forms = ({_key(table, p) for p in parts if _key(table, p) in table} for table in (HOOKS, FORMS))
    kind, form = (found.pop() if len(found) == 1 else "" for found in (kinds, forms))  # a copied list of choices is no choice
    own = next((str(t).strip() for t in texts if str(t or "").strip()), "")  # a word of the author's own stays as it is
    return kind or (FORMS[form][2] if form else own), form


def end_word(key):
    """The Chinese word for one kind or one form."""
    return _label(HOOKS if key in HOOKS else FORMS, key)


def ending_label(row):
    """'动作·下一步', or only the kind when nobody wrote down the form."""
    return "·".join(end_word(x) for x in (row["hook"], row.get("form")) if x)


def size_key(text):
    k = _key(SIZES, text)
    return k if k in SIZES else "none"


def is_zh(proj):
    """True when the book folder uses Chinese names (正文/, 设定/, 大纲/), so new files follow suit."""
    return any(proj.get(k) and re.search(r"[\u4e00-\u9fff]", proj[k].name) for k in ("chapters", "bible", "outline", "tracking"))


def tracking_dir(proj):
    t = proj.get("tracking")
    if t and t.is_dir():
        return t
    return proj["root"] / ("追踪" if is_zh(proj) else "tracking")


def ledger_path(proj):
    d = tracking_dir(proj)
    for name in LEDGER_NAMES:
        if (d / name).is_file():
            return d / name
    return d / (LEDGER_NAMES[0] if is_zh(proj) else LEDGER_NAMES[1])


def _nums(cell):
    return [int(x) for x in re.findall(r"\d+", cell or "")]


def load(path):
    data = {"expectations": [], "chapters": []}
    if not path or not path.is_file():
        return data
    for header, rows in continuity._tables(path.read_text(encoding="utf-8")):
        first = header[0].strip()

        def cell(row, pattern):
            i = continuity._col(header, pattern)
            return row[i].strip() if i is not None and i < len(row) else ""

        if re.search(r"编号|^id$", first, re.I):
            for r in rows:
                if not r[0].strip():
                    continue
                planted, paid, by = _nums(cell(r, r"埋|planted")), _nums(cell(r, r"兑现|paid")), _nums(cell(r, r"最晚|by"))
                data["expectations"].append({
                    "id": r[0].strip(), "what": cell(r, r"在等|waiting|what"), "type": payoff_key(cell(r, r"类型|type")),
                    "planted": planted[0] if planted else None, "pressed": _nums(cell(r, r"加压|pressed")),
                    "paid": paid[0] if paid else None, "by": by[0] if by else None})
        elif re.search(r"^章|chapter", first, re.I):
            for r in rows:
                n = _nums(r[0])
                if n:
                    kind, form = ending_of(cell(r, r"结尾|ending|hook"))
                    data["chapters"].append({
                        "n": n[0], "type": payoff_key(cell(r, r"爽点|payoff")), "size": size_key(cell(r, r"大小|size")),
                        "what": cell(r, r"兑现了|delivered"), "before": cell(r, r"章前|before"), "after": cell(r, r"章后|after"),
                        "hook": kind, "form": form, "question": cell(r, r"问题|question")})
    data["chapters"].sort(key=lambda c: c["n"])
    return data


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        v = ", ".join(str(x) for x in v)
    return re.sub(r"\s+", " ", str(v)).replace("|", "／").strip()


def render(data):
    lines = ["# 爽点台账", "",
             "> `webnovel.py auto` 每写完一章自动更新，也可以手改。表头别改，脚本靠它认列。", "",
             "## 读者在等什么", "",
             "| 编号 | 读者在等什么 | 类型 | 埋下 | 加压 | 兑现 | 最晚 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"]
    for e in data["expectations"]:
        lines.append("| " + " | ".join(_cell(x) for x in (e["id"], e["what"], payoff_label(e["type"]), e["planted"], e["pressed"], e["paid"], e["by"])) + " |")
    lines += ["", "## 每章兑现了什么", "",
              "| 章 | 爽点 | 大小 | 兑现了什么 | 章前 | 章后 | 结尾 | 留下的问题 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |"]
    for c in data["chapters"]:
        lines.append("| " + " | ".join(_cell(x) for x in (c["n"], payoff_label(c["type"]), SIZES[c["size"]], c["what"], c["before"], c["after"],
                                                        ending_label(c), c["question"])) + " |")
    return "\n".join(lines) + "\n"


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(data), encoding="utf-8")


def open_items(data, before=None):
    """Items planted and not paid. before: ignore anything planted in this chapter or later."""
    return [e for e in data["expectations"] if not e["paid"] and (before is None or (e["planted"] or 0) < before)]


def deadline(e):
    return e["by"] or (e["planted"] or 0) + DEFAULT_WAIT


def forget_chapter(data, n):
    """Undo what an earlier version of Chapter n wrote, so a rewritten chapter is not counted twice."""
    data["chapters"] = [c for c in data["chapters"] if c["n"] != n]
    keep = []
    for e in data["expectations"]:
        if e["planted"] == n and not [p for p in e["pressed"] if p > n] and not (e["paid"] and e["paid"] > n):
            continue
        e["pressed"] = [p for p in e["pressed"] if p != n]
        if e["paid"] == n:
            e["paid"] = None
        keep.append(e)
    data["expectations"] = keep


def ids_of(v):
    """Item numbers from an answer: ["E1", "E2"], "E1, E2", ["E1: who wrote it"] and [{"id": "E1"}] all count."""
    out = []
    for x in v if isinstance(v, list) else [v]:
        t = str((x.get("id") if isinstance(x, dict) else x) or "").strip()
        out += re.findall(r"(?<![A-Za-z0-9])E\d+(?![A-Za-z0-9])", t) or ([t] if t and t.lower() not in ("none", "null", "无", "-") else [])
    return list(dict.fromkeys(out))


def _plain(text):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", str(text)).lower()


def add_item(data, what, kind="", planted=None, by=None):
    """Put something new on the waiting list, under a number that was never used. Returns None when the list has it already."""
    what = re.sub(r"\s+", " ", str(what or "")).strip()
    if not what or any(_plain(what) == _plain(e["what"]) for e in open_items(data)):
        return None
    top = max([int(m.group(1)) for e in data["expectations"] for m in [re.fullmatch(r"E(\d+)", e["id"])] if m] or [0])
    data["expectations"].append({"id": f"E{top + 1}", "what": what, "type": payoff_key(kind), "planted": planted, "pressed": [], "paid": None, "by": by})
    return data["expectations"][-1]


def _part(wrap, key):
    """One section of an answer; a plain string where an object belongs counts as missing."""
    return wrap[key] if isinstance(wrap.get(key), dict) else {}


def update(data, n, wrap):
    """Write one finished chapter into the ledger. wrap: see auto_packs.WRAP."""
    forget_chapter(data, n)
    pay, hook, change, exp = (_part(wrap, k) for k in ("payoff", "hook", "change", "expectations"))
    kind, form = ending_of(hook.get("type"), hook.get("form"))
    data["chapters"].append({
        "n": n, "type": payoff_key(pay.get("type")), "size": size_key(pay.get("size")), "what": str(pay.get("what") or ""),
        "before": str(change.get("before") or ""), "after": str(change.get("after") or ""),
        "hook": kind, "form": form, "question": str(hook.get("question") or "")})
    data["chapters"].sort(key=lambda c: c["n"])
    by_id = {e["id"]: e for e in data["expectations"] if (e["planted"] or 0) <= n}
    for i in ids_of(exp.get("paid")):
        if i in by_id:
            by_id[i]["paid"] = n
    for i in ids_of(exp.get("pressed")):
        e = by_id.get(i)
        if e and not e["paid"] and n not in e["pressed"]:
            e["pressed"] = sorted([*e["pressed"], n])
    opened = exp.get("opened")
    for new in opened if isinstance(opened, list) else [opened]:
        new = new if isinstance(new, dict) else {"what": new}
        by = _nums(str(new.get("by") or ""))
        add_item(data, new.get("what"), new.get("type"), n, by[0] if by and by[0] > n else n + DEFAULT_WAIT)
    return data


def _run_length(values):
    """How many times the last value repeats at the end of the list."""
    k = 0
    for v in reversed(values):
        if not v or v != values[-1]:
            break
        k += 1
    return k


def ending_run(rows):
    """(how many chapters in a row ended the same way, the form or kind they share).

    Two endings are the same when their forms match. The kind decides only where a form is missing: charting books do use
    one kind three times running, such as decision, decision, threat (references/peers/signals.csv).
    """
    run = []
    for c in reversed(rows):
        last = rows[-1]
        same = c["form"] == last["form"] if c.get("form") and last.get("form") else c["hook"] == last["hook"]
        if not c["hook"] or not same:
            break
        run.append(c)
    if not run:
        return 0, None
    return len(run), run[0]["form"] if all(c.get("form") for c in run) else run[0]["hook"]


def blocked_types(data, next_ch):
    """Payoff type and ending (a form, or a kind when no form is known) that would be the third in a row if used again."""
    rows = [c for c in data["chapters"] if c["n"] < next_ch]
    pay = [c["type"] if c["size"] != "none" else "" for c in rows]
    k, ending = ending_run(rows)
    return pay[-1] if pay and _run_length(pay) >= SAME_LIMIT - 1 else None, ending if k >= SAME_LIMIT - 1 else None


def schedule(data, next_ch, count=5):
    """A simple order for the open items: overdue first, a payoff about every second chapter."""
    waiting = sorted(open_items(data, next_ch), key=lambda e: (deadline(e), e["planted"] or 0))
    rows = [c for c in data["chapters"] if c["n"] < next_ch]
    paid_last = bool(rows) and rows[-1]["size"] != "none"
    out = []
    for ch in range(next_ch, next_ch + count):
        # sorted by deadline: the first k + 1 items need k + 1 chapters, so start early enough for all of them
        due = waiting[0] if any(deadline(e) <= ch + k for k, e in enumerate(waiting)) else None
        if not due and waiting and not paid_last:
            due = waiting[0]
        if due:
            waiting.remove(due)
            out.append({"chapter": ch, "do": "pay", "id": due["id"], "what": due["what"]})
        elif waiting:
            out.append({"chapter": ch, "do": "press", "id": waiting[0]["id"], "what": waiting[0]["what"]})
        else:
            out.append({"chapter": ch, "do": "plant", "id": None, "what": ""})
        paid_last = out[-1]["do"] == "pay"
    return out


def love_tips(rows):
    """Reminders only female-lead books need. rows: the finished chapters in order."""
    kinds = [c["type"] if c["size"] != "none" else "" for c in rows]
    tips = []
    if len(kinds) >= LOVE_LIMIT and not LOVE & set(kinds[-LOVE_LIMIT:]):
        tips.append(f"感情线已经 {LOVE_LIMIT} 章没有实质变化，下一章让两人的关系动一步（近一步、退一步都算）")
    if len(kinds) >= HER_WINS and not HERS & set(kinds[-HER_WINS:]):
        tips.append(f"最近 {HER_WINS} 章的爽点都是别人给女主的，安排一次她自己动手赢的")
    hurt = max((i for i, k in enumerate(kinds) if k in ("regret", "walk_away")), default=None)
    if hurt is not None and kinds and kinds[-1] == "closer" and "grovel" not in kinds[hurt:]:
        tips.append(f"第 {rows[-1]['n']} 章两人又靠近了。如果他就是伤过女主的那个人，中间还没有一章写他付出代价，读者会嫌她原谅得太快")
    return tips


def review(data, next_ch, channel="ML"):
    """Reminders before writing Chapter next_ch, in plain Chinese."""
    rows = [c for c in data["chapters"] if c["n"] < next_ch]
    waiting = open_items(data, next_ch)
    tips = []
    if rows:
        dry = 0
        for c in reversed(rows):
            if c["size"] != "none":
                break
            dry += 1
        if dry >= DRY_LIMIT:
            tips.append(f"已经连着 {dry} 章没有兑现爽点，下一章该给一次")
        pay = [c["type"] if c["size"] != "none" else "" for c in rows]
        if _run_length(pay) >= SAME_LIMIT:
            tips.append(f"最近 {_run_length(pay)} 章都是“{payoff_label(pay[-1])}”，读者会腻，换一种")
        k, ending = ending_run(rows)
        if k >= SAME_LIMIT:
            tips.append(f"最近 {k} 章结尾都是“{end_word(ending)}”类，换一种")
        flat = [c["n"] for c in rows[-3:] if c["before"] and c["before"] == c["after"]]
        if flat:
            tips.append("第 " + "、".join(map(str, flat)) + " 章前后局面没变，等于没发生事")
        last_big = max((c["n"] for c in rows if c["size"] == "big"), default=None)
        since = next_ch - (last_big if last_big is not None else rows[0]["n"])
        if since >= BIG_EVERY:
            tips.append(f"已经 {since} 章没有大爽点了，安排一次大的")
        if channel == "FL":
            tips += love_tips(rows)
    for e in waiting:
        late = next_ch - deadline(e)
        if late > 0:
            tips.append(f"{e['id']}（{e['what']}）最晚该在第 {deadline(e)} 章兑现，已经超了 {late} 章")
        else:
            seen = max([e["planted"] or 0, *e["pressed"]])
            if next_ch - seen > FORGET_AFTER:
                tips.append(f"{e['id']}（{e['what']}）有 {next_ch - seen - 1} 章没提了，读者快忘了，提一下或兑现")
    if rows and not waiting:
        tips.append("读者现在没有在等的事，下一章要埋一个新的期待")
    if len(waiting) > 8:
        tips.append(f"同时开着 {len(waiting)} 件事，太多了，先兑现几件再埋新的")
    return {"open": waiting, "tips": tips, "schedule": schedule(data, next_ch), "blocked": blocked_types(data, next_ch), "recent": rows[-5:]}


def report_lines(data, next_ch, channel="ML"):
    r = review(data, next_ch, channel)
    if not data["chapters"] and not data["expectations"]:
        return ["爽点台账还是空的。跑 `webnovel.py auto` 会自动记，也可以用 --template 打一张空表手填。"]
    out = [f"爽点台账：记了 {len(data['chapters'])} 章，读者还在等 {len(r['open'])} 件事"]
    for e in r["open"]:
        out.append(f"  {e['id']} {e['what']}（第 {e['planted']} 章埋下，等了 {next_ch - (e['planted'] or next_ch)} 章，最晚第 {deadline(e)} 章）")
    if r["recent"]:
        out.append("最近几章：")
        for c in r["recent"]:
            paid = "没有爽点" if c["size"] == "none" else f"{SIZES[c['size']]}·{payoff_label(c['type'])}：{c['what']}"
            out.append(f"  第 {c['n']} 章 {paid}｜结尾 {ending_label(c) or '没记'}")
    out += ["提醒："] + [f"  - {t}" for t in r["tips"]] if r["tips"] else ["提醒：没有"]
    out.append("接下来 5 章可以这样排（只是参考，剧情需要就换）：")
    verb = {"pay": "兑现", "press": "加压"}
    for s in r["schedule"]:
        out.append(f"  第 {s['chapter']} 章：" + (f"{verb[s['do']]} {s['id']}（{s['what']}）" if s["id"] else "埋一个新的期待"))
    return out


def main():
    ap = argparse.ArgumentParser(description="爽点台账：读者在等什么、兑现了什么")
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--template", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.template:
        print(render({"expectations": [], "chapters": []}))
        return 0
    if not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    import align_check  # noqa: E402
    import bible_check  # noqa: E402
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(a.book_dir)
    data = load(ledger_path(proj))
    ch = proj["chapters"]
    written = align_check.numbered(bible_check.chapter_files(ch))[0] if ch and ch.is_dir() else {}
    next_ch = max([*written, *(c["n"] for c in data["chapters"])], default=0) + 1
    if a.json:
        print(json.dumps({"next_chapter": next_ch, **data, **review(data, next_ch, proj["channel"])}, ensure_ascii=False, indent=2))
    else:
        print("\n".join(report_lines(data, next_ch, proj["channel"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
