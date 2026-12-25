#!/usr/bin/env python3
"""季节模式: pick a holiday, and the next chapter `webnovel.py auto` writes grows out of it.

  python3 scripts/season.py <book_dir>                          # the calendar, nearest first
  python3 scripts/season.py <book_dir> --pick christmas         # by number, key, or Chinese / English name
  python3 scripts/season.py <book_dir> --pick 3 --level 1|2|3 --chapter 18 --count 2 --published 12
  python3 scripts/season.py <book_dir> --custom "Founders' Day" [--date 2027-05-20]
  python3 scripts/season.py <book_dir> --idea "..."             # the idea the author chose
  python3 scripts/season.py <book_dir> --off | --status | --remind

Level 1 is background, 2 moves the main plot (default), 3 is a side story. The choice is kept in _auto/season.json and
switches itself off after the chosen chapters. Dates that move every year are listed up to 2035; after that they show as unknown.
"""

import argparse
import datetime as dt
import difflib
import json
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_check  # noqa: E402
import bible_check  # noqa: E402

REMIND_DAYS = 14
FAR = 3  # with more chapters than this in between, the choice is only a booking
LEVELS = {1: "点缀", 2: "融入主线", 3: "番外"}
FIRST_YEAR = 2026


def moving(days):
    """'02-17 02-06 ...' -> {2026: date, 2027: date, ...}"""
    return {y: dt.date(y, *map(int, d.split("-"))) for y, d in enumerate(days.split(), FIRST_YEAR)}


# Checked on 2026-12-25 against the Python packages lunardate, holidays, hijridate and dateutil.
TABLES = {
    "lunar_new_year": moving("02-17 02-06 01-26 02-13 02-03 01-23 02-11 01-31 02-19 02-08"),
    "lantern": moving("03-03 02-20 02-09 02-27 02-17 02-06 02-25 02-14 03-05 02-22"),
    "dragon_boat": moving("06-19 06-09 05-28 06-16 06-05 06-24 06-12 06-01 06-20 06-10"),
    "qixi": moving("08-19 08-08 08-26 08-16 08-05 08-24 08-12 08-01 08-20 08-10"),
    "mid_autumn": moving("09-25 09-15 10-03 09-22 09-12 10-01 09-19 09-08 09-27 09-16"),
    "holi": moving("03-04 03-23 03-11 03-01 03-20 03-09 03-27 03-16 03-05 03-24"),
    "diwali": moving("11-08 10-29 10-17 11-05 10-26 11-14 11-02 10-22 11-10 10-30"),
    "eid_al_fitr": moving("03-20 03-09 02-26 02-14 02-04 01-24 01-14 01-02 12-12 12-01"),  # 2033 has a second one on Dec 23
    "eid_al_adha": moving("05-27 05-16 05-05 04-24 04-13 04-02 03-22 03-11 03-01 02-18"),
    "hanukkah": moving("12-05 12-25 12-13 12-02 12-21 12-10 11-28 12-17 12-07 12-26"),
}


def easter(year):
    """Western Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    return dt.date(year, (h + k - 7 * m + 114) // 31, (h + k - 7 * m + 114) % 31 + 1)


def weekday(year, month, day, nth):
    """The nth weekday (Monday = 0) of a month; nth = -1 is the last one."""
    if nth < 0:
        last = dt.date(year + month // 12, month % 12 + 1, 1) - dt.timedelta(1)
        return last - dt.timedelta((last.weekday() - day) % 7)
    first = dt.date(year, month, 1)
    return first + dt.timedelta((day - first.weekday()) % 7 + 7 * (nth - 1))


def when(rule, year):
    """Date of a holiday in a year, or None. rule: (month, day), (month, weekday, nth), (month, weekday, nth, days later),
    ("easter", offset) or the name of a table."""
    if isinstance(rule, str):
        return TABLES[rule].get(year)
    if rule is None:
        return None
    if rule[0] == "easter":
        return easter(year) + dt.timedelta(rule[1])
    if len(rule) == 2:
        return dt.date(year, *rule)
    return weekday(year, *rule[:3]) + dt.timedelta(rule[3] if len(rule) > 3 else 0)


W, U, A, O, X = "欧美", "美加英", "亚洲", "其他文化", "不限日期"
# key, Chinese, English, group, date, remind the author?, what people want or fear on that day, what a world without it can use
HOLIDAYS = [
    ("new_year", "元旦 / 新年", "New Year's Day", W, (1, 1), True, "a clean slate; promises that are already hard to keep; who is there on the first morning", "the first day of the year, a new seal or ledger opened"),
    ("valentines", "情人节", "Valentine's Day", W, (2, 14), True, "being chosen, or being seen not to be; saying it or hiding it", "a night when couples tie ribbons or exchange tokens"),
    ("womens_day", "国际妇女节", "International Women's Day", W, (3, 8), False, "credit given or withheld; women who stood by each other", "a day honoring a foremother or a guild of women"),
    ("st_patricks", "圣帕特里克节", "St. Patrick's Day", W, (3, 17), False, "loud company, luck, saying too much after a drink", "a luck festival in a tavern town"),
    ("april_fools", "愚人节", "April Fools' Day", W, (4, 1), False, "a truth taken for a joke, or a joke that lands as the truth", "a day when servants may mock their masters"),
    ("mardi_gras", "狂欢节", "Mardi Gras", W, ("easter", -47), False, "masks; one night without rules before the bill arrives", "a masked night before a fast or a siege"),
    ("easter", "复活节", "Easter", W, ("easter", 0), True, "coming back from something; family at one table; hidden things found", "a spring rite of return"),
    ("may_day", "五一国际劳动节", "May Day / Labour Day", W, (5, 1), False, "who does the work and who gets paid; a day off that is owed", "the guilds' day of rest"),
    ("cinco_de_mayo", "五月五日节", "Cinco de Mayo", U, (5, 5), False, "neighborhood pride, food, an underdog's victory", "the anniversary of a battle nobody expected to win"),
    ("mothers_day", "母亲节", "Mother's Day", U, (5, 6, 2), False, "a call made or avoided; a debt that cannot be paid back", "a day of honoring those who raised you"),
    ("canada_day", "加拿大国庆日", "Canada Day", U, (7, 1), False, "a long summer evening, neighbors, fireworks by the water", "the realm's founding day"),
    ("memorial_day", "阵亡将士纪念日", "Memorial Day", U, (5, 0, -1), False, "names of the dead; what the living owe them", "the day the fallen are read out"),
    ("fathers_day", "父亲节", "Father's Day", U, (6, 6, 3), False, "approval that never came; becoming like him, or not", "a day when heirs present themselves"),
    ("juneteenth", "六月节", "Juneteenth", U, (6, 19), False, "freedom that arrived late; elders and stories", "the day a bondage was ended"),
    ("independence_day", "美国独立日", "Independence Day (US)", U, (7, 4), False, "fireworks, breaking away from someone who owned you", "the day a city threw out its lord"),
    ("us_labor_day", "美国劳动节", "Labor Day (US)", U, (9, 0, 1), False, "the last free weekend; what the job has cost", "harvest end, contracts renewed"),
    ("oktoberfest", "慕尼黑啤酒节", "Oktoberfest", W, (9, 5, 3), False, "strangers at one long table; bragging and bets", "a brewers' fair"),
    ("halloween", "万圣节", "Halloween", W, (10, 31), True, "masks that show the real face; fear as a game until it is not one", "the night the dead or the monsters walk"),
    ("day_of_dead", "亡灵节", "Día de los Muertos", W, (11, 2), False, "talking to someone who is gone; food for an empty chair", "a night when ancestors are fed"),
    ("bonfire_night", "英国篝火节", "Bonfire Night (UK)", U, (11, 5), False, "a plot that failed; fire and a crowd", "the burning of a traitor's effigy"),
    ("veterans_day", "退伍军人节 / 阵亡将士纪念日（英联邦）", "Veterans / Remembrance Day", U, (11, 11), False, "what somebody never talks about", "the day old soldiers wear their marks"),
    ("thanksgiving", "感恩节", "Thanksgiving (US)", U, (11, 3, 4), True, "who gets a seat at the table; old fights over dinner; thanks that is hard to say", "a harvest feast with a seating order"),
    ("black_friday", "黑色星期五", "Black Friday", W, (11, 3, 4, 1), False, "wanting what is scarce; a crowd, a limit, a clock", "a one-day market where the vaults open"),
    ("christmas_eve", "平安夜", "Christmas Eve", W, (12, 24), False, "waiting; a door that is or is not opened; who drives home through the dark", "the eve of the longest night, when nobody should be turned away"),
    ("christmas", "圣诞节", "Christmas", W, (12, 25), True, "coming home, or having no home to go to; a gift that shows how well you know someone; a truce", "the longest night, lanterns, gifts and a truce"),
    ("boxing_day", "节礼日", "Boxing Day", U, (12, 26), False, "the day after: leftovers, returns, what was really meant", "the day servants receive their boxes"),
    ("new_years_eve", "跨年夜", "New Year's Eve", W, (12, 31), True, "a countdown; who stands next to you at midnight; a last chance", "the watch-night before the year turns"),
    ("lunar_new_year", "春节", "Lunar New Year", A, "lunar_new_year", True, "going home and being asked about money and marriage; debts settled before midnight; red envelopes", "a year-turning feast where all debts fall due"),
    ("lantern", "元宵节", "Lantern Festival", A, "lantern", False, "a chance meeting in a crowd; riddles", "a night of lanterns when the gates stay open"),
    ("qingming", "清明节", "Qingming (Tomb-Sweeping Day)", A, (4, 5), False, "graves, family secrets, who still comes", "the tending of the ancestors' graves"),
    ("songkran", "泼水节", "Songkran", A, (4, 13), False, "washing the old year off; strangers soaked and laughing", "a water rite that ends a drought"),
    ("dragon_boat", "端午节", "Dragon Boat Festival", A, "dragon_boat", False, "a race between rivals; driving out bad luck", "a river race between houses"),
    ("qixi", "七夕", "Qixi Festival", A, "qixi", False, "two people who may only meet once", "the one night two shores are joined"),
    ("mid_autumn", "中秋节", "Mid-Autumn Festival", A, "mid_autumn", True, "a full moon and someone missing from the table", "a moon feast with an empty seat"),
    ("national_day_cn", "中国国庆节", "National Day (China)", A, (10, 1), False, "a week when everyone travels and plans collide", "a week of open roads"),
    ("singles_day", "双十一", "Singles' Day", A, (11, 11), False, "buying for yourself; being alone on purpose", "a market day for the unmarried"),
    ("eid_al_fitr", "开斋节", "Eid al-Fitr", O, "eid_al_fitr", False, "the end of a long restraint; visits, forgiveness, gifts to those with less", "the feast that ends a long fast"),
    ("eid_al_adha", "宰牲节", "Eid al-Adha", O, "eid_al_adha", False, "giving up what is dear; sharing with neighbors", "a feast of offering and sharing"),
    ("holi", "洒红节", "Holi", O, "holi", False, "color that hides who is who; quarrels forgiven", "a day of colors when rank is forgotten"),
    ("diwali", "排灯节", "Diwali", O, "diwali", False, "light in every window; new accounts opened; coming home", "a night when every house shows a light"),
    ("hanukkah", "光明节", "Hanukkah", O, "hanukkah", False, "a small light that lasts longer than it should", "a siege remembered with one lamp a night"),
    ("first_snow", "初雪", "First snow", X, None, False, "the person you want to tell first", "the same"),
    ("birthday", "生日", "A birthday", X, None, False, "who remembers, who forgot, who was never told the date", "a name day"),
    ("graduation", "毕业季", "Graduation", X, None, False, "the last day of being allowed not to know", "leaving the academy"),
    ("summer", "暑假 / 盛夏", "Summer break", X, None, False, "time that feels endless and is not", "the season when the court travels"),
    ("anniversary", "纪念日", "An anniversary", X, None, False, "what one of them remembers and the other does not", "the same"),
]
FIELDS = ("key", "zh", "en", "group", "rule", "major", "core", "elsewhere")
HOLIDAYS = [dict(zip(FIELDS, h)) for h in HOLIDAYS]
ALIASES = {"christmas": "xmas x-mas noel 圣诞", "lunar_new_year": "过年 新春 除夕 农历新年 中国新年 大年三十 cny chinesenewyear springfestival", "new_years_eve": "nye 除旧迎新 跨年",
           "halloween": "万圣夜 万圣", "valentines": "valentine valentineday 情人", "mid_autumn": "中秋 mooncakefestival moonfestival", "qixi": "七夕情人节 乞巧节 中国情人节",
           "thanksgiving": "感恩 turkeyday", "independence_day": "july4 july4th 4thofjuly fourthofjuly 独立日 美国国庆", "dragon_boat": "端午", "eid_al_fitr": "eid ramadan 斋月",
           "womens_day": "妇女节 三八 三八节 女神节", "may_day": "五一 五一劳动节", "national_day_cn": "国庆 国庆节 十一", "singles_day": "光棍节 双11", "hanukkah": "chanukah",
           "day_of_dead": "dayofthedead", "songkran": "宋干节", "holi": "胡里节", "diwali": "deepavali", "lantern": "元宵", "qingming": "清明", "birthday": "生日 birthday",
           "st_patricks": "stpatricksday stpattysday", "new_year": "newyear newyears", "first_snow": "下雪"}


def upcoming(h, today):
    """The next date of a holiday from today on, or None."""
    days = [d for y in (today.year, today.year + 1) for d in [when(h["rule"], y)] if d and d >= today]
    if h["key"] == "eid_al_fitr" and dt.date(2033, 1, 2) < today <= dt.date(2033, 12, 23):
        days.append(dt.date(2033, 12, 23))
    return min(days, default=None)


def calendar(today):
    """[(holiday, next date or None)], nearest first; what has no date comes last."""
    rows = [(h, upcoming(h, today)) for h in HOLIDAYS]
    return sorted(rows, key=lambda r: (r[1] is None, r[1] or today))


def _flat(s):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", s.lower())


def _names(h):
    return [_flat(x) for x in (h["key"], h["en"], *re.split(r"\s*/\s*", h["zh"]), *ALIASES.get(h["key"], "").split())]


def similar(want, today):
    """The holidays that look most like what was typed."""
    w, rows = _flat(want), calendar(today)
    if not w or w.isdigit():
        return []
    hits = [h["zh"] for h, _ in rows if any(w in x for x in _names(h))]
    if hits:
        return hits[:4]
    near = difflib.get_close_matches(w, [x for h, _ in rows for x in _names(h)], 3, 0.6)
    return list(dict.fromkeys(h["zh"] for x in near for h, _ in rows if x in _names(h)))


def find(want, today):
    """A holiday by its number in today's list, by key or by name; None when nothing or more than one thing fits."""
    want = want.strip()
    rows = calendar(today)
    if want.isdigit():
        return rows[int(want) - 1] if 1 <= int(want) <= len(rows) else None
    w = _flat(want)
    exact = [r for r in rows if w in _names(r[0])]
    loose = exact or [r for r in rows if w and any(w in x for x in _names(r[0]))]
    return loose[0] if len(loose) == 1 else None


# ---------- what is chosen for a book ----------

def path(proj):
    return proj["root"] / "_auto" / "season.json"


def load(proj):
    f = path(proj)
    try:
        data = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except json.JSONDecodeError as e:
        raise ValueError(f"季节模式的记录坏了：{f}（第 {e.lineno} 行）。删掉这个文件，再重新选一次节日") from e
    return data if isinstance(data, dict) else {}


def save(proj, data):
    f = path(proj)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def active(proj, n):
    """The holiday that Chapter n has to be about, or {}."""
    now = load(proj).get("now") or {}
    return now if n in now.get("chapters", []) else {}


def stamp(proj, n):
    """Changes when the choice for a chapter changes, so that a half-made plan is not used for it."""
    s = active(proj, n)
    return json.dumps([s[k] for k in ("key", "en", "level", "idea")]) if s else ""


def settle(proj, written, running=None):
    """Drop chapters that the author wrote by hand in the meantime; otherwise the mode would never end."""
    data = load(proj)
    now = data.get("now")
    if not now:
        return []
    left = [n for n in now["chapters"] if n not in written or n == running]
    if left == now["chapters"]:
        return []
    save(proj, {**data, "now": {**now, "chapters": left} if left else None})
    return [f"第 {'、'.join(str(n) for n in now['chapters'] if n not in left)} 章已经写好了，不再当节日章" + ("" if left else f"；{now['zh']}的季节模式已关闭")]


def postpone(proj, n):
    """Chapter n was planned before the holiday was chosen, so the holiday moves on by one chapter."""
    s = active(proj, n)
    if not s:
        return []
    save(proj, {**load(proj), "now": {**s, "chapters": [x + 1 for x in s["chapters"]]}})
    return [f"第 {n} 章在选{s['zh']}之前就定好了方案，按原方案写完了；节日顺延到第 {n + 1} 章。不要了就跑 season --off"]


def used_in(proj, n):
    """What the report calls the holiday of a finished chapter, or ''."""
    data = load(proj)
    s = next((d for d in reversed(data.get("done", [])) if d["n"] == n), None)
    return f"{s['zh']}（{LEVELS[s['level']]}）" if s else ""


def finish(proj, n):
    """Chapter n is in the book. Returns the holiday it used, or {}; the mode ends with its last chapter."""
    s = active(proj, n)
    if s:
        data = load(proj)
        data.setdefault("done", []).append({"n": n, "zh": s["zh"], "en": s["en"], "level": s["level"]})
        left = [x for x in s["chapters"] if x != n]
        data["now"] = {**s, "chapters": left} if left else None
        save(proj, data)
    return s


def side_story_before(proj, n):
    """How many chapters right before n were side stories."""
    side = {d["n"] for d in load(proj).get("done", []) if d["level"] == 3}
    k = 0
    while n - k - 1 in side:
        k += 1
    return k


def reminder(proj, today=None, mark=True):
    """One line about the big holidays within two weeks that the author was not told about yet."""
    today = today or dt.date.today()
    if proj["mode"] == "translate":
        return []
    data = load(proj)
    told, now, out = data.get("told", []), data.get("now") or {}, []
    for h, day in calendar(today):
        tag = f"{h['key']}-{day.year}" if day else ""
        if day and h["major"] and (day - today).days <= REMIND_DAYS and tag not in told and h["key"] != now.get("key"):
            left = (day - today).days
            out.append(f"{'今天就是' if not left else f'还有 {left} 天就是'}{h['zh']}（{day}）")
            told = [*told, tag]
    if out and mark:
        save(proj, {**data, "told": told})
    return ["，".join(out) + "。想写一章应景的，说“启用特殊季节模式”"] if out else []


# ---------- text for the writer and the reviewers ----------

def plan_rules(proj, n):
    """The part of the plan sheet about the holiday, or about going back to the main story after a side story."""
    s, out = active(proj, n), []
    back = side_story_before(proj, n)
    if back and not (s and s["level"] == 3):
        went = f"Pick up the main plot where Chapter {n - back - 1} left it." if n - back > 1 else "The main story starts here."
        out.append(f"## Back to the main story\n\nThe last {'chapter was a side story' if back == 1 else f'{back} chapters were side stories'}. {went}")
    if not s:
        return "\n\n".join(out)
    level = {
        1: "Background only. A few concrete details show what day it is. The plot of this chapter stays what the outline says.",
        2: "The day moves the main plot. The payoff of this chapter, or the step between two people, happens because it is this day. "
           "Keep the direction of the outline.",
        3: "A side story. It stands alone, a new reader can follow it, and it leaves the main plot, the open questions and the money where they are. "
           "It may show a side character or a quiet evening. It still needs a want, an obstacle and a payoff.",
    }[s["level"]]
    out.append("\n".join([
        f"## Holiday: {s['en']}", "",
        level, *([f"The author chose this idea, build on it: {s['idea']}"] if s["idea"] else []),
        f"- What the day is about for people: {s['core']}. Give that want or fear to somebody in this book. Decorations alone are not a holiday chapter.",
        f"- The world decides the name. Where {s['en']} does not exist, use the book's own version, for example: {s['elsewhere']}. Never drop the real name into such a world.",
        "- The story's own calendar decides whether it fits. Work out from the notes and the last chapters what date it is in the story. "
        "Do not skip weeks or break a running countdown to reach the day.",
        "- Nobody explains the holiday or its history. People who keep it know it already. If it belongs to a faith or a culture, a character who lives it is at the "
        "center, and it is not a costume for others.",
        "- Use it on purpose: somebody who does not celebrate, a tradition that goes wrong, a deadline the day sets.",
        "- When the day is over, something stays: a debt, a gift, a thing that was said.", "",
        "Add this to the plan JSON:",
        '"holiday": {"date": "what date it is in the story and how you know, or \\"does not fit\\" and why", "drives": "what happens only because of this day", '
        '"without": "what would be missing if the day were taken out", "after": "what stays changed when the day is over"}']))
    return "\n\n".join(out)


def draft_rules(proj, n):
    s = active(proj, n)
    if not s:
        return ""
    return (f"- The holiday is {s['en']}, or this world's version of it. Show it through what people do, buy, avoid and argue about. Two or three "
            "exact details are enough. No history lesson, no greeting to the reader, no moral about the season.\n")


def story_rules(proj, n):
    s = active(proj, n)
    if not s:
        return ""
    test = {1: "The day is only background here; it should not slow anything down. (slow)",
            2: "Take the holiday out: would the chapter work just the same? Then it is decoration. (no_change)",
            3: "This is a side story on purpose, so the main plot may stand still. Does it have its own want, obstacle and payoff? (no_payoff)"}[s["level"]]
    return f"H. Holiday chapter ({s['en']}). {test} Does anyone explain the holiday? (info_dump) Does the date fit the story's own calendar? (logic_gap)\n"


def check_plan(proj, n, plan):
    """(problems, the reason why the day does not fit or '')."""
    s = active(proj, n)
    if not s:
        return [], ""
    h = plan.get("holiday") if isinstance(plan.get("holiday"), dict) else {}
    date = str(h.get("date") or "").strip()
    if re.match(r"\W*does(?: not|n['’]t) fit\b", date, re.I):
        return [], date if s["level"] < 3 else ""  # a side story may stand outside the story's calendar
    need = ("date",) if s["level"] == 1 else ("date", "drives", "without", "after")
    miss = [k for k in need if not str(h.get(k) or "").strip()]
    return [f"holiday: write {', '.join(miss)} (see the Holiday section)"] if miss else [], ""


# ---------- choosing ----------

def slot(day, today, published, per_day):
    """The first chapter that goes live on a date, when the next one is due tomorrow (or today, when the date is today)."""
    return published + max(0, (day - today).days - 1) * per_day + 1


def live_on(n, today, published, per_day):
    return today + dt.timedelta(1 + max(0, n - published - 1) // per_day)


def choose(proj, holiday, day, today, level=2, chapter=None, count=1, published=None, per_day=1, idea=""):
    """-> (what is stored, notes for the author)."""
    ch = proj["chapters"]
    written = align_check.numbered(bible_check.chapter_files(ch))[0] if ch and ch.is_dir() else {}
    nxt, notes = max(written, default=0) + 1, []
    first = chapter or nxt
    if day and published is not None:
        want = slot(day, today, published, per_day)
        if not chapter and want >= nxt:
            first = want
        real = live_on(first, today, published, per_day)
        if day == today and first == published + 1:
            notes.append(f"节日就是今天：第 {first} 章今天写完、今天发才赶得上，拖到明天就过节了")
        elif want < nxt and first >= nxt:
            notes.append(f"来不及按顺序发：节日当天轮到第 {want} 章，那章已经写好了。第 {first} 章照现在的速度要到 {real} 才发，晚了 {(real - day).days} 天。"
                         "想赶上就多发几章把存稿提前放出去，或者选第 3 档番外，发布时插到前面")
        else:
            notes.append(f"第 {first} 章按现在的速度在 {real} 前后发布，节日是 {day}")
    elif day:
        notes.append("还不知道你已经发到第几章，没法算这章哪天发。告诉我一声，或者加 --published 章数")
    if first in written:
        raise ValueError(f"第 {first} 章已经写好了，季节模式只管新写的章。想给它加节日，用 auto --chapter {first} --ask \"……\"")
    if first < nxt:
        raise ValueError(f"第 {first} 章不在接着写的位置上，下一章是第 {nxt} 章")
    if first > nxt:
        notes.append(f"节日章排在第 {first} 章，前面还有 {first - nxt} 章正常的要写")
    s = {k: holiday[k] for k in ("key", "zh", "en", "core", "elsewhere")}
    return {**s, "date": str(day) if day else "", "level": level, "chapters": list(range(first, first + count)), "idea": idea}, notes


def list_lines(today):
    out = [f"特殊季节模式：选一个节日（今天 {today}，从近到远）", "", "| 编号 | 节日 | 英文 | 日期 | 还有几天 | 类别 |", "| ---: | :--- | :--- | :--- | ---: | :--- |"]
    for i, (h, day) in enumerate(calendar(today), 1):
        about = "约 " if day and h["key"].startswith("eid") else ""
        out.append(f"| {i} | {h['zh']} | {h['en']} | {about}{day or '—'} | {(day - today).days if day else '—'} | {h['group']} |")
    return out + ["", "回编号就行，也可以自己说一个（书里自创的节日也可以）。默认融入主线；想只当背景说“点缀”，想写独立小故事说“番外”。",
                  "开斋节、宰牲节各地看月亮定日子，可能差一天。"]


def chosen_lines(proj, s, notes, begun=False):
    n, last = s["chapters"][0], s["chapters"][-1]
    cmd = f"python3 {shlex.quote(str(Path(__file__).resolve().parent / 'webnovel.py'))}"
    book = shlex.quote(str(proj["root"]))
    out = [f"季节模式已开：{s['zh']}，第 {s['level']} 档“{LEVELS[s['level']]}”，用在第 {n}{f'–{last}' if last > n else ''} 章，写完自动关闭"]
    out += [f"  - {x}" for x in notes]
    written = align_check.numbered(bible_check.chapter_files(proj["chapters"]))[0] if proj["chapters"] and proj["chapters"].is_dir() else {}
    nxt = max(written, default=0) + 1
    if n - nxt > FAR:
        return out + [f"现在只是预约：照常一章一章写，写到第 {n} 章会自动用上，不要为了赶到那里一口气连写。",
                      f"快到第 {n} 章时再挑点子：{cmd} season {book} --status",
                      f"想现在就写成下一章：重新选一次，加 --chapter {nxt}"]
    if s["idea"]:
        out.append(f"  - 点子：{s['idea']}")
    else:
        out += ["DO NOW:",
                f"  Read the outline of Chapter {n} ({proj['outline']}), the notes and the waiting list in the tracking folder, and the last two chapters.",
                f"  Then give the author three different ideas in plain Chinese, two sentences each: what the day ({s['en']}) does to somebody in this book, and which open "
                "thread it moves. The day is about " + s["core"] + f". If the book's world has no such day, use its own, for example {s['elsewhere']}.",
                "  Say so when the story's calendar is far from that date; then a side story (--level 3) is the honest choice.",
                f"  Record the one the author picks: {cmd} season {book} --idea \"...\""]
    if s["level"] == 3:
        out.append(f"  Side story: add a sheet \"### Ch.{n} 番外\" (goal, obstacle, turn, payoff, ending) to the outline and move the main-plot sheets from Ch.{n} on by {len(s['chapters'])}.")
    if begun:
        out += [f"第 {n} 章已经写到一半。要让它按节日重新定方案：", f"  {cmd} auto {book} --stop", f"  {cmd} auto {book}"]
    else:
        out.append(f"开始写：{cmd} auto {book} --chapters {last - nxt + 1}")
    return out


def begun(proj, n):
    """True when the plan of a chapter was already asked for."""
    f = proj["root"] / "_auto" / f"ch{n:03d}" / "run.json"
    return f.is_file() and json.loads(f.read_text(encoding="utf-8"))["stage"] not in ("start", "done")


def main():
    try:
        return command()
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2


def command():
    ap = argparse.ArgumentParser(description="季节模式：选一个节日，下一章围绕它写")
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--pick", help="number from the list, key or name")
    ap.add_argument("--custom", help="a day of your own, or one that only exists in the book")
    ap.add_argument("--date", type=dt.date.fromisoformat, help="with --custom: YYYY-MM-DD")
    ap.add_argument("--level", type=int, choices=(1, 2, 3), help="1 background, 2 main plot (default), 3 side story")
    ap.add_argument("--chapter", type=int, help="which chapter (default: the next one, or the one that goes live on the day)")
    ap.add_argument("--count", type=int, default=1, help="how many chapters in a row (default 1)")
    ap.add_argument("--idea", help="the idea the author chose")
    ap.add_argument("--published", type=int, help="chapters already live (default: \"published\" in book_config.json)")
    ap.add_argument("--per-day", type=int, help="chapters released per day (default: from book_config.json, else 1)")
    ap.add_argument("--off", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--remind", action="store_true", help="tell once about a big holiday within two weeks")
    a = ap.parse_args()
    if not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    import webnovel  # noqa: E402
    proj, today = webnovel.resolve_project(a.book_dir), dt.date.today()
    data = load(proj)
    now = data.get("now")
    if a.remind:
        print("\n".join(reminder(proj, today)))
        return 0
    if a.off:
        save(proj, {**data, "now": None})
        print("季节模式已关闭。" if now else "季节模式本来就没开。")
        if now and begun(proj, now["chapters"][0]):
            print(f"第 {now['chapters'][0]} 章已经按节日定了方案。要去掉，先跑 auto <书> --stop，再跑 auto <书>，会重新定。")
        return 0
    if a.status:
        print("\n".join(chosen_lines(proj, now, [], begun(proj, now["chapters"][0]))) if now else "季节模式没开。")
        return 0
    if not (a.pick or a.custom or a.idea or a.level):
        print("\n".join(list_lines(today) + ([f"现在开着：{now['zh']}，第 {now['chapters'][0]} 章"] if now else [])))
        return 0
    if proj["mode"] == "translate":
        print("翻译模式不能用季节模式：译文要跟着原文走，不能加原文没有的剧情。", file=sys.stderr)
        return 2
    if a.pick and a.custom:
        print("--pick 和 --custom 只能用一个：列表里有的用 --pick，自己起的用 --custom。", file=sys.stderr)
        return 2
    if (a.published or 0) < 0 or a.count < 1 or (a.per_day is not None and a.per_day < 1):
        print("--published 不能是负数，--count 和 --per-day 至少是 1。", file=sys.stderr)
        return 2
    if a.pick or a.custom:
        if a.custom:
            holiday = {"key": "custom", "zh": a.custom, "en": a.custom, "core": "what this day makes people want, fear or admit", "elsewhere": a.custom}
            day = a.date
        else:
            holiday, day = find(a.pick, today) or (None, None)
        if not holiday:
            like = similar(a.pick, today)
            print(f"没找到“{a.pick}”，或者有几个都像。" + (f"你是不是想说：{'、'.join(like)}？" if like else "") + "不带选项跑一次看列表，用编号选；列表里没有的用 --custom。", file=sys.stderr)
            return 2
        published = a.published if a.published is not None else proj.get("published")
        try:
            now, notes = choose(proj, holiday, day, today, a.level or 2, a.chapter, max(1, a.count), published, max(1, a.per_day or proj.get("chapters_per_day") or 1), a.idea or "")
        except ValueError as e:
            print(e, file=sys.stderr)
            return 2
    elif not now:
        print("还没选节日。先不带选项跑一次看列表，再用 --pick。", file=sys.stderr)
        return 2
    else:
        now, notes = {**now, "level": a.level or now["level"], "idea": a.idea or now["idea"]}, []
    save(proj, {**data, "now": now})
    print("\n".join(chosen_lines(proj, now, notes, begun(proj, now["chapters"][0]))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
