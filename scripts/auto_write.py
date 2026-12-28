#!/usr/bin/env python3
"""Automatic writing loop: plan -> draft -> four blind reviewers -> revise -> blind comparison -> a new reader -> report.

  python3 scripts/webnovel.py auto <book_dir>                        # write the next chapter
  python3 scripts/webnovel.py auto <book_dir> --chapters 3           # write the next three
  python3 scripts/webnovel.py auto <book_dir> --until-words 12000 --submit   # keep going, then build the submission pack
  python3 scripts/webnovel.py auto <book_dir> --chapter 5            # review and revise a chapter that already exists
  python3 scripts/webnovel.py auto <book_dir> --chapter 5 --fix 2,4 --ask "..."   # carry out the author's decisions
  python3 scripts/webnovel.py auto <book_dir> --status               # where it is; --stop puts it down, a plain run picks it up

The script never calls a model. It prints one step, the agent does it and runs the same command again. Answers are checked
before they count: a quote must exist in the chapter, a factual error needs a quote from both sides, a matter of taste
needs two independent readers, and a changed place goes back to the old text when blind readers like that better.
Working files live in <book>/_auto/. An interrupted run continues where it stopped.
"""

import argparse
import difflib
import hashlib
import json
import random
import re
import shlex
import shutil
import sys
import time
import traceback
import uuid
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import align_check  # noqa: E402
import auto_packs as packs  # noqa: E402
import bible_check  # noqa: E402
import blind_compare  # noqa: E402
import character_cards  # noqa: E402
import continuity  # noqa: E402
import format_inkstone  # noqa: E402
import payouts  # noqa: E402
import qa_check  # noqa: E402
import revision_impact  # noqa: E402
import season  # noqa: E402
import story_graph  # noqa: E402
import thrills  # noqa: E402

MAX_ROUNDS = 2        # reviewers' round, then at most one more after the new reader
NEW_SCENE = 80        # words that the edits of one round added: from here on it is a new scene, and somebody has to check it
MAX_TRIES = 3         # failed attempts at the same step before a person has to look
COLD_WORDS = 30000    # how much a new reader is asked to read
STEPS = ("plan", "draft", "review", "revise", "compare", "newreader", "close")
REVIEWERS = {"reader": "读者", "story": "剧情", "facts": "事实", "english": "英文"}
TIER = {"reader": "mid", "story": "mid", "facts": "light", "english": "mid"}
WHO = {**REVIEWERS, "script": "脚本", "author": "作者", "new1": "新读者1", "new2": "新读者2", "new3": "新读者3"}

FAMILY = {
    "no_payoff": "payoff", "too_easy": "payoff", "no_stakes": "stakes", "no_change": "stakes", "weak_hook": "hook", "tidy_ending": "hook",
    "slow": "pace", "info_dump": "pace", "stop_here": "pace", "confusing": "clear", "logic_gap": "logic", "out_of_character": "person",
    "unmotivated": "person", "unlikeable": "person", "false_note": "person", "voice_same": "talk", "exposition_dialogue": "talk",
    "unnatural": "talk", "over_explained": "tell", "preachy": "tell", "cliche_body": "tell", "repetition": "repeat", "seen_before": "fresh",
}
NO_QUOTE_NEEDED = {"no_payoff", "no_stakes", "no_change", "weak_hook", "tidy_ending", "voice_same", "too_easy"}
LANGUAGE = {"grammar", "wrong_word", "typo", "format", "pronoun_unclear"}
SOLVED = ("strength", "talk", "trick", "money", "helper", "gift", "nobody")
SURE = ("fact", "language", "script", "author")  # fixed in both versions, so a rollback never brings the error back


# ---------- files ----------

def read(p):
    return p.read_text(encoding="utf-8-sig")


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def dump(p, obj):
    write(p, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def load_json(path):
    """An agent's JSON answer. Code fences, text around it and trailing commas are tolerated."""
    raw = read(path)
    m = re.search(r"```(?:json)?\s*\n(.*?)```", raw, re.S)
    raw = m.group(1) if m else raw
    a, b = raw.find("{"), raw.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("there is no JSON object in the file")
    body = raw[a:b + 1]
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        try:
            data = json.loads(re.sub(r",(\s*[}\]])", r"\1", body))
        except json.JSONDecodeError as e:
            raise ValueError(f"the JSON is broken at line {e.lineno}: {e.msg} (write ' instead of \" inside strings)") from e
    if not isinstance(data, dict):
        raise ValueError("the answer must be one JSON object")
    return data


def text_of(v):
    """One line of text from an answer; the hint "中文一句：" from the task sheet is sometimes copied along and goes."""
    return re.sub(r"^中文(?:[一两二三几]+句)?\s*[:：]\s*", "", re.sub(r"\s+", " ", str(v)).strip()) if v not in (None, [], {}) else ""


def mark(paragraph):
    """Short fingerprint of a paragraph, to see later whether it was changed."""
    return hashlib.sha1(paragraph.encode("utf-8")).hexdigest()[:12]


def items_of(v):
    """The entries of a list. A single value where a list was asked for counts as a list of one."""
    return [x for x in v if x] if isinstance(v, list) else [v] if v else []


def objects(v):
    """The entries of a list that are JSON objects. Agents sometimes write plain strings where an object was asked for."""
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def obj(v):
    return v if isinstance(v, dict) else {}


def number(v):
    """The first number in 14, "14", "Ch.14" or "14-16"; None when there is none."""
    m = re.search(r"\d+", str(v if v is not None else ""))
    return int(m.group(0)) if m else None


def picked(plan, key, pick):
    """The option of a plan that was chosen, or {}."""
    want = text_of(plan.get(pick)).lower()
    return next((x for x in objects(plan.get(key)) if want and text_of(x.get("id")).lower() == want), {})


# ---------- quotes, paragraphs, edits ----------

def split_heading(text):
    """(heading line or '', [paragraphs]). Nothing is dropped: a heading further down is a paragraph of its own."""
    text = qa_check.normalize_paragraphs(text)
    m = re.match(r"\s*(#{1,6}[^\n]*)(?:\n|\Z)", text)
    body = re.sub(r"^(#{1,6}\s.*)$", r"\n\1\n", text[m.end():] if m else text, flags=re.M)
    return (m.group(1).strip() if m else ""), [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]


def join(heading, paras):
    return (heading + "\n\n" if heading else "") + "\n\n".join(paras) + "\n"


def no_marks(paras):
    """A heading inside the chapter shown as a plain line."""
    return [re.sub(r"^#{1,6}\s+", "", p) for p in paras]


def plain(paras):
    """Paragraphs the way reviewers see them: one line each, straight quotes."""
    return blind_compare.clean("\n\n".join(no_marks(paras)))


def count_words(paras):
    return sum(len(qa_check.words(p)) for p in paras)


def locate(quote, paras):
    """1-based number of the paragraph a quote comes from, or None. Small slips are fine, invented lines are not."""
    parts = [continuity._plain(x) for x in re.split(r"…|\.{3}", quote or "")]
    plain = max(parts, key=len, default="")
    q = plain.split()
    if not q:
        return None
    toks = [continuity._plain(p).split() for p in paras]
    hits = [i for i, t in enumerate(toks, 1) if f" {plain} " in f" {' '.join(t)} "]
    if len(q) < 3:
        return hits[0] if len(hits) == 1 else None
    if hits:
        return hits[0]
    for span in (1, 2, 3):
        for i in range(len(toks) - span + 1):
            if continuity._said_in(plain, sum(toks[i:i + span], []), gap=2):
                return i + 1
    if len(q) >= 6:  # one or two wrong words in a longer quote
        best, at = 0, None
        for i, t in enumerate(toks, 1):
            k = sum(b.size for b in difflib.SequenceMatcher(None, q, t, autojunk=False).get_matching_blocks() if b.size >= 2)
            if k > best:
                best, at = k, i
        if best >= 0.8 * len(q):
            return at
    return None


EDIT_HEAD = re.compile(r"^===\s*(REPLACE|AFTER|DELETE|SKIP)\b\s*(.*?)\s*$", re.I)


def parse_edits(raw, paras, must):
    """Read the writer's edit list. Returns (edits, skipped {issue: why}, problems)."""
    blocks, cur = [], None
    for line in raw.splitlines():
        m = EDIT_HEAD.match(line)
        if m:
            cur = {"op": m.group(1).upper(), "head": m.group(2), "why": "", "body": [], "in_text": False}
            blocks.append(cur)
        elif cur is None or line.strip().startswith("```"):
            continue
        elif not cur["in_text"] and re.match(r"^\s*why\s*[:：]", line, re.I):
            cur["why"] = re.split(r"[:：]", line, maxsplit=1)[1].strip()
        elif not cur["in_text"] and re.match(r"^\s*-{3,}\s*$", line):
            cur["in_text"] = True
        elif cur["in_text"]:
            cur["body"].append(line)
    ids = {m["id"] for m in must}
    edits, skipped, bad, taken = [], {}, [], set()
    if not blocks:
        return [], {}, ["no edits found; every edit starts with a line such as === REPLACE P12-P14 | fixes: I1"]
    for b in blocks:
        label = f"{b['op']} {b['head']}"
        fixes = re.findall(r"\bI\d+\b", b["head"])
        unknown = [i for i in fixes if i not in ids]
        if unknown:
            bad.append(f"{label}: there is no item {', '.join(unknown)}")
        if b["op"] == "SKIP":
            if not b["why"]:
                bad.append(f"{label}: say why it is skipped")
            skipped.update({i: b["why"] for i in fixes})
            continue
        nums = [int(x) for x in re.findall(r"\bP(\d+)\b", b["head"].split("|")[0])]
        text = re.sub(r"^\s*\[?P\d+\]?\s+", "", "\n".join(b["body"]).strip(), flags=re.M)
        lo, hi = (min(nums), max(nums)) if nums else (None, None)
        floor = 0 if b["op"] == "AFTER" else 1
        if lo is None or lo < floor or hi > len(paras) or (b["op"] == "AFTER" and lo != hi):
            bad.append(f"{label}: paragraph numbers must be between P{floor} and P{len(paras)}")
            continue
        if not fixes:
            bad.append(f"{label}: name the item it fixes (fixes: I…)")
        if b["op"] in ("REPLACE", "AFTER") and not text:
            bad.append(f"{label}: the new text is missing (it goes under a --- line)")
        span = set(range(lo, hi + 1)) if b["op"] != "AFTER" else set()
        if span & taken:
            bad.append(f"{label}: overlaps another edit; merge them into one")
        taken |= span
        edits.append({"op": b["op"], "from": lo, "to": hi, "fixes": fixes, "why": b["why"], "text": text})
    for e in edits:
        if e["op"] == "AFTER" and e["from"] in taken and e["from"] + 1 in taken and any(
                x["op"] != "AFTER" and x["from"] <= e["from"] < x["to"] for x in edits):
            bad.append(f"AFTER P{e['from']}: that paragraph is inside a replaced block; put the text in that edit")
    left = [m["id"] for m in must if m["id"] not in {i for e in edits for i in e["fixes"]} and m["id"] not in skipped]
    if left:
        bad.append(f"nothing was done about {', '.join(left)}; fix it or write === SKIP with a reason")
    if len(paras) >= 20 and len(taken) > len(paras) / 2:
        bad.append(f"{len(taken)} of {len(paras)} paragraphs would be replaced; that is a rewrite. Touch only the places the items name")
    return edits, skipped, bad


def places(paras, edits, sure=()):
    """The edited chapter in reading order: [("text" | "place", old paragraphs, new paragraphs, [edit numbers])].

    A place is a spot where a reader can be shown both versions. Edits next to each other form one place; edits whose
    number is in `sure` are not up for discussion and count as plain text.
    """
    units, blocks, after = [], {}, {}
    for k, e in enumerate(edits):
        if e["op"] == "AFTER":
            after.setdefault(e["from"], []).append(k)
        else:
            blocks[e["from"]] = k

    def put(k):
        e = edits[k]
        new = [p.strip() for p in re.split(r"\n\s*\n", e["text"]) if p.strip()]
        old = paras[e["from"] - 1:e["to"]] if e["op"] != "AFTER" else []
        units.append((new, new, None) if k in sure else (old, new, k))

    for k in after.get(0, []):
        put(k)
    i = 1
    while i <= len(paras):
        end = i
        if i in blocks:
            put(blocks[i])
            end = edits[blocks[i]]["to"]
        else:
            units.append(([paras[i - 1]], [paras[i - 1]], None))
        for spot in range(i, end + 1):
            for k in after.get(spot, []):
                put(k)
        i = end + 1
    out = []
    for old, new, k in units:
        what = "text" if k is None else "place"
        if not out or out[-1][0] != what:
            out.append((what, [], [], []))
        out[-1][1].extend(old)
        out[-1][2].extend(new)
        if k is not None:
            out[-1][3].append(k)
    return out


def changed_part(old, new):
    """The sentences that differ, so that a small change in a long paragraph can be seen."""
    a, b = (re.split(r"(?<=[.!?…][\"'”’*])\s+|(?<=[.!?…])\s+", t) if t else [] for t in (old, new))
    while a and b and a[0] == b[0]:
        a, b = a[1:], b[1:]
    while a and b and a[-1] == b[-1]:
        a, b = a[:-1], b[:-1]
    return " ".join(a), " ".join(b)


def apply_edits(paras, edits):
    return [p for _, _, new, _ in places(paras, edits) for p in new]


def judge(spots, votes, edits, strong):
    """Decide place by place. spots: {place: [edit numbers]}, votes: {place: ["new" | "old" | "="]}.

    The old text comes back where it got more votes. On a tie the edit stays only if it answers an item in `strong` (a
    complaint of two readers) and no other place that fixes the same item was turned down; mere wording has to win.
    Returns {place: ("new" | "old" | "=", keep the edit?)}.
    """
    ids = {n: {i for k in ks for i in edits[k]["fixes"]} for n, ks in spots.items()}
    lead = {n: votes.get(n, []).count("new") - votes.get(n, []).count("old") for n in spots}
    lost = {i for n in spots if lead[n] < 0 for i in ids[n]}
    return {n: ("new" if lead[n] > 0 else "old" if lead[n] < 0 else "=", lead[n] > 0 or (lead[n] == 0 and bool(ids[n] & strong) and not ids[n] & lost)) for n in spots}


# ---------- merging the reviews ----------

def same_problem(a, b):
    """Two readers mean the same thing: the same kind of problem close by, or any problem in the same paragraph."""
    if a["family"] == b["family"]:
        return a["at"] is None or b["at"] is None or abs(a["at"] - b["at"]) <= 3
    return a["at"] is not None and a["at"] == b["at"]


def group_issues(issues):
    groups = []
    for it in sorted(issues, key=lambda x: (x["at"] is None, x["at"] or 0)):
        for g in groups:
            spots = [x["at"] for x in g + [it] if x["at"]]
            if any(same_problem(it, o) for o in g) and (not spots or max(spots) - min(spots) <= 5):
                g.append(it)
                break
        else:
            groups.append([it])
    return groups


def merge(issues, everyone=False):
    """Split checked issues into what gets fixed now and what is left for the author.

    Fixed now: proven facts, language errors with a correction, script failures, the author's own requests, and any spot
    where two independent voices agree. Better wording from the English editor is tried too, but it has to win the blind
    comparison: an author who is not a native speaker cannot decide that. everyone=True also takes single major issues.
    """
    rank = {"hard": 0, "major": 1, "minor": 2}
    must, rest = [], []
    for it in issues:
        kind = it.get("kind")
        if not kind and it["code"] in LANGUAGE and it.get("replacement"):
            kind = "language"
        if kind:
            must.append({"kind": kind, "items": [it]})
        else:
            rest.append(it)
    left = []
    for g in group_issues(rest):
        voices = {x["who"] for x in g}
        if len(voices) >= 2:
            must.append({"kind": "agreed", "items": g})
        elif everyone and any(x["severity"] in ("hard", "major") for x in g) and voices != {"script"}:
            must.append({"kind": "agreed", "items": g})
        elif voices == {"english"} and all(x.get("replacement") for x in g):
            must += [{"kind": "wording", "items": [x]} for x in g]
        elif voices != {"script"}:
            left += g
    order = {"author": 0, "script": 1, "fact": 2, "agreed": 3, "language": 4, "wording": 5}
    must.sort(key=lambda m: (order[m["kind"]], min(rank[x["severity"]] for x in m["items"]), min(x["at"] or 999 for x in m["items"])))
    for i, m in enumerate(must, 1):
        m["id"] = f"I{i}"
    left.sort(key=lambda x: (rank[x["severity"]], x["at"] or 999))
    return must, left


# ---------- naming ----------

def numbered_files(proj):
    d = proj["chapters"]
    return align_check.numbered(bible_check.chapter_files(d) if d and d.is_dir() else [])[0]


def on_disk(files, n):
    """[file name, fingerprint] of a chapter in the book right now, or None."""
    return [files[n].name, mark(read(files[n]))] if n in files else None


def used_twice(proj):
    """Lines about chapter numbers that two files claim. Guessing which one counts could overwrite the wrong text."""
    d = proj["chapters"]
    twice = align_check.numbered(bible_check.chapter_files(d) if d and d.is_dir() else [])[1]
    old = d / ("_旧版" if thrills.is_zh(proj) else "_old") if twice else None
    return [f"第 {n} 章有 {len(fs)} 份文件：{'、'.join(f.name for f in fs)}。不要的那份移进 {old} 再继续" for n, fs in twice.items()]


def clean_title(title):
    return re.sub(r"^\s*(?:#+\s*)?(?:(?:chapter|ch\.?)\s*\d+|第\s*\d+\s*章)\s*[:：.\-–—]*\s*", "", title or "", flags=re.I).strip()


def file_name(files, n, title):
    """Name a new chapter the way the folder already names its chapters."""
    earlier = [k for k in files if k < n] or list(files)
    if not earlier:
        return f"ch{n}.md"
    last = files[max(earlier)]
    m = re.match(r"^(\D*?)(\d+)(\s*[章回])?([\s_.:\-–—]*)(.*)$", last.stem)
    if not m:
        return f"ch{n}.md"
    pre, num, unit, sep, old = m.groups()
    name = pre + str(n).zfill(len(num) if num.startswith("0") else 0) + (unit or "")
    if old and title:
        named = [f.stem for k, f in files.items()]
        gap = "_" if any(re.search(r"[A-Za-z]_[A-Za-z]", s) for s in named) else "-" if any(re.search(r"[a-z]-[a-z]", s) for s in named) else " "
        name += (sep or "_") + re.sub(r"\s+", gap, re.sub(r"[^\w\s'’-]", "", title).strip())
    return name + last.suffix


def heading_for(files, n, title):
    """Heading line in the style of the previous chapter."""
    earlier = [k for k in files if k < n]
    if earlier:
        k = max(earlier)
        head, _ = split_heading(read(files[k]))
        m = re.match(r"^(#+\s*)(\D*?)0*(\d+)(\s*[章回])?(\s*[:：.\-–—]\s*|\s+|$)(.*)$", head)
        if m and int(m.group(3)) == k:
            return f"{m.group(1)}{m.group(2)}{n}{m.group(4) or ''}{m.group(5) or ': '}{title}".rstrip(" :：")
        if head:
            return f"# {title}" if title else f"# Chapter {n}"
    return f"# Chapter {n}: {title}" if title else f"# Chapter {n}"


def has_content(sheet):
    """True when a beat sheet says something beyond its empty labels."""
    if not sheet or sheet.startswith("(No"):
        return False
    body = re.sub(r"^#.*$|^\s*[-*]?\s*[^:：\n]{1,20}[:：]\s*$", "", sheet, flags=re.M)
    return len(re.findall(r"[A-Za-z]{2,}", body)) + len(re.findall(r"[\u4e00-\u9fff]", body)) / 2 >= 12


# ---------- one chapter ----------

class Chapter:
    """State machine for one chapter. Every method named do_* returns the next stage, 'wait' or 'blocked'."""

    def __init__(self, proj, state, n):
        import webnovel  # noqa: E402  (webnovel.py starts this script, so import late)
        self.web, self.proj, self.state, self.n = webnovel, proj, state, n
        self.root = proj["root"] / "_auto"
        self.dir = self.root / f"ch{n:03d}"
        self.files = numbered_files(proj)
        self.out = []
        f = self.dir / "run.json"
        mode = "write" if state.get("mode", "write") == "write" else "review"  # nothing that exists is written anew because a folder is gone
        self.run = json.loads(read(f)) if f.is_file() else {"chapter": n, "mode": mode, "stage": "start", "round": 1, "tries": {}, "notes": []}
        self.zh = thrills.is_zh(proj)
        self.channel = proj["channel"] if proj["channel"] in ("ML", "FL") else "ML"
        self.paywall = proj.get("paywall")

    # -- helpers --

    def save(self):
        dump(self.dir / "run.json", self.run)

    def advance(self):
        while self.run["stage"] != "done":
            res = getattr(self, "do_" + self.run["stage"])()
            if res not in ("wait", "blocked"):
                self.run["stage"] = res
            self.save()
            if res in ("wait", "blocked"):
                return res
        return "done"

    @property
    def rdir(self):
        return self.dir / f"round{self.run['round']}"

    def ask(self, step, say, do):
        rnd = f" · round {self.run['round']}" if step in ("review", "revise", "compare") and self.run["round"] > 1 else ""
        self.out += [f"=== AUTO · Ch.{self.n} · step {STEPS.index(step) + 1}/{len(STEPS)} {step}{rnd} ===", f"告诉用户：{say}", "DO NOW:"]
        self.out += ["  " + x for x in do]
        self.out += ["THEN RUN AGAIN:", f"  {self.state['cmd']}"]
        return "wait"

    def block(self, why):
        self.run["blocked"] = why
        self.out += [f"=== AUTO · Ch.{self.n} · STOPPED ===", "告诉用户：第 %d 章停在这里，需要你看一下。" % self.n, *[f"  - {x}" for x in why],
                     "After it is fixed, run again:", f"  {self.state['cmd']}"]
        return "blocked"

    def tried(self, step, content):
        """Count failed attempts; running the command twice on the same file is one attempt."""
        mark = hashlib.sha1(content.encode("utf-8")).hexdigest()
        t = self.run["tries"].setdefault(f"{step}{self.run['round']}", {"n": 0, "seen": ""})
        if t["seen"] != mark:
            t.update(n=t["n"] + 1, seen=mark)
        return t["n"]

    def agents(self, jobs):
        """Lines that start agents. jobs: [(tier, task file, answer file)]."""
        asked, names = self.run.setdefault("asked", []), [str(p) for _, p, _ in jobs]
        again = all(x in asked for x in names)
        asked += [x for x in names if x not in asked]
        if self.state.get("solo"):
            return ["This host has no separate agents. Do these one after another, each in a fresh chat if you can. For each: open only",
                    "that file, answer it, and do not look back at the plan or at the other answers."] + [f'  - {p}' for _, p, _ in jobs]
        if again:
            together = "Still missing. If the agent is at work, wait for it. If it ended without saving its file, start a fresh one."
        else:
            together = f"Start these {len(jobs)} agents at the same time, each with a fresh context." if len(jobs) > 1 else "Start one agent with a fresh context."
        return [together + " Give each one its line and nothing else: no hints, no opinions, no other files.",
                *[f'  [{tier} model] Read "{p}" and do exactly what it says.' for tier, p, _ in jobs],
                "(light = haiku / flash / mini, mid = sonnet / pro)"]

    def collect(self, jobs, check=None):
        """Read the answers. Returns ({name: data}, [jobs still open], [problems])."""
        done, todo, bad = {}, [], []
        for name, tier, task, out in jobs:
            if not out.is_file():
                todo.append((tier, task, out))
                continue
            try:
                data = load_json(out)
                if check:
                    check(name, data)
                done[name] = data
            except ValueError as e:
                bad.append(f"{out.name}: {e}. Ask that agent to save it again: {out}")
        return done, todo, bad

    def earlier(self, count):
        return [(k, read(self.files[k])) for k in sorted(self.files) if k < self.n][-count:]

    def festive(self):
        """True when this chapter was planned as the holiday chapter; a holiday chosen after that waits for the next one."""
        s = season.active(self.proj, self.n)
        return bool(s) and self.run.get("holiday_key") == s["key"]

    def outline(self):
        return self.web.find_chapter_outline(self.proj["outline"], self.n)

    def plain_chapter(self, text):
        head, paras = split_heading(text)
        return (head.lstrip("# ") + "\n\n" if head else "") + plain(paras)

    def before_block(self, label):
        prev = self.earlier(1)
        if not prev:
            return ""
        return f"## {label}\n\n{self.plain_chapter(prev[0][1])}\n\n"

    def settings_digest(self, budget=9000):
        """World and system rules, without character cards (those come separately)."""
        b = self.proj.get("bible")
        if not b or not b.exists():
            return "(no settings file)"
        parts, used = [], 0
        if b.is_file():
            blocks = [(t, x) for t, x in continuity.split_sections(read(b)) if re.search(r"gender|character|world|system|rule|location|faction|代词|角色|人物|规则|世界|设定", t, re.I)]
        else:
            blocks = [(p.stem, read(p)) for p in sorted(b.rglob("*.md"), key=qa_check.natural_key)
                      if not p.name.startswith("_") and "角色" not in p.parts and "characters" not in p.parts and p.stem != "术语表"]
        for t, x in blocks:
            if not continuity.has_content(x):
                continue
            if used + len(x) > budget:
                parts.append(f"### {t}\n(left out to save space)")
                continue
            used += len(x)
            parts.append(f"### {t}\n{x.strip()}")
        return "\n\n".join(parts) or "(the settings are empty)"

    def voice_sample(self, limit=6000):
        """Something the author wrote: 样章.md in the book folder, or the SampleChapter part of the settings (text, or the path of a file)."""
        f, b = self.proj["root"] / "样章.md", self.proj.get("bible")
        text = read(f) if f.is_file() else ""
        for x in [] if text.strip() or not b or not b.exists() else [b] if b.is_file() else sorted(b.rglob("*.md")):
            m = re.search(r"^#{1,4}[ \t]*SampleChapter[^\n]*\n(.*?)(?=^#{1,4}[ \t]+(?!chapter|第)|\Z)", read(x), re.M | re.S | re.I)
            if m:
                text = re.sub(r"^\(Paste one chapter[^\n]*$", "", m.group(1), flags=re.M)
                break
        text = text.strip()
        if text and "\n" not in text and len(text) < 300 and re.search(r"\.(?:md|txt)$", text):
            f = self.proj["root"] / text.strip("`\"' ")
            text = read(f).strip() if f.is_file() else ""
        if len(text) < 200:  # too short to show how somebody writes
            return ""
        return text if len(text) <= limit else text[:limit].rsplit("\n", 1)[0]

    def story_so_far(self):
        rows = [c for c in self.ledger()["chapters"] if c["n"] < self.n]
        out = []
        for c in rows[-60:]:
            got = f"{thrills.SIZES[c['size']]}·{thrills.payoff_label(c['type'])}：{c['what']}" if c["size"] != "none" else "没有爽点"
            out.append(f"- Ch.{c['n']}: {got}" + (f"；{c['before']} → {c['after']}" if c["after"] else ""))
        return "\n".join(out)

    def ledger(self):
        return thrills.load(thrills.ledger_path(self.proj))

    def checks(self, text):
        """The full rule check of a chapter, with the book's own word range, glossary and channel."""
        gl = self.proj["glossary"]
        exact, banned = qa_check.load_glossary(gl) if gl and gl.exists() else ([], [])
        return qa_check.check(text, exact, banned, self.web.chapter_range(self.proj, self.n), self.channel, qa_check.host_allowed(gl))

    def hard_errors(self, text, draft=False):
        """What a script can be sure of. Each entry is an instruction to the writer. Only a new draft is held to the range it was
        asked for: a finished chapter that is long is the author's choice, and cutting it is not a repair."""
        q, bad = self.checks(text), []
        lo, hi = self.web.writing_range(self.proj, self.n) if draft else q["word_target"]
        if q["word_count"] < lo:
            bad.append(f"{q['word_count']} words, at least {lo} are needed. Let the payoff or an exchange play out; do not pad.")
        elif draft and q["word_count"] > hi * 1.3:
            bad.append(f"{q['word_count']} words, the target is {lo}-{hi}. Cut what the chapter can live without.")
        for key, what in (("cjk_fullwidth", "Chinese characters or full-width marks"), ("mistranslation_traps", "wrong term"), ("prompt_leftover", "leftover assistant text")):
            bad += [f"line {ln}: {what}: {x}" for ln, x in q["issues"][key][:5]]
        if q["repeated_share"] >= qa_check.REPEAT_FAIL:
            bad.append(f"{q['repeated_share']:.0%} of the text repeats itself word for word: " + "; ".join(x for _, x in q["issues"]["repeated_passages"][:3]))
        others = [(f"Ch.{k}", read(f)) for k, f in sorted(self.files.items()) if k != self.n]
        for d in qa_check.duplicate_chapters([*others, ("this chapter", text)]):
            if d["file"] == "this chapter":
                bad.append(f"{d['overlap']:.0%} of the text already appeared in {d['same_as']}")
        before = [(k, read(f)) for k, f in sorted(self.files.items()) if k < self.n]
        bad += [f"system panel, line {e['line']}: {e['message']}" for e in payouts.trace([*before, (self.n, text)])["errors"] if e["chapter"] == self.n]
        src = self.web.find_source_chapter(self.proj["source_zh"], self.n)
        if self.proj["mode"] == "translate" and src:
            r = align_check.check(read(src), text, align_check.load_glossary(self.proj["glossary"]))
            if r["missing_numbers"]:
                bad.append("numbers from the source are missing: " + ", ".join(r["missing_numbers"][:10]))
            if r["missing_glossary_terms"]:
                bad.append("required terms are missing: " + ", ".join(r["missing_glossary_terms"][:10]))
            if r["ratio_status"].startswith("TOO SHORT"):
                bad.append(f"the translation is too short for its source (ratio {r['ratio']}); something was left out")
        return bad

    # -- 1 plan --

    def do_start(self):
        found = self.run["found"] = on_disk(self.files, self.n)
        if self.run["mode"] != "write" and not found:
            return self.block([f"书里找不到第 {self.n} 章，可能被改名或移走了。放回 {self.proj['chapters']} 再跑一次；不审它了就跑 --stop"])
        if self.run["mode"] == "write" and found and not self.state.get("rewrite"):
            return self.block([f"书里已经有第 {self.n} 章（{found[0]}），不去盖掉它。先跑 --stop，再选一条：",
                               "接着往后写：--chapters 1", f"审一遍这一章：--chapter {self.n}", f"重写这一章：--chapter {self.n} --rewrite"])
        if self.run["mode"] != "write":
            text = qa_check.normalize_paragraphs(read(self.files[self.n]))
            self.run["old_file"] = str(self.files[self.n])
            write(self.rdir / "base.md", text)
            return "revise" if self.run["mode"] == "fix" else "review"
        missing = self.missing_setup()
        if missing:
            return self.ask("plan", f"第 {self.n} 章开写前，先把缺的设定和细纲补上", packs.fill(
                packs.SETUP, n=self.n, channel=self.channel, missing="\n".join(f"  - {x}" for x in missing)).splitlines())
        gap = [k for k in sorted(self.files) if k < self.n][-6:]
        have = {c["n"] for c in self.ledger()["chapters"]}
        gap = [k for k in gap if k not in have]
        if gap and self.proj["mode"] != "translate":
            res = self.seed_ledger(gap)
            if res:
                return res
        return "plan"

    def missing_setup(self):
        p, miss = self.proj, []
        if self.n > 1 and self.n - 1 not in self.files:
            miss.append(f"Chapter {self.n - 1} is not in {p['chapters']}; chapters are written in order")
        if p["mode"] == "translate":
            if not self.web.find_source_chapter(p["source_zh"], self.n):
                miss.append(f"the Chinese source of Chapter {self.n} (put it in {p['source_zh'] or p['root'] / 'source_zh'})")
            return miss
        b, cards = p["bible"], p["cards"]
        names = set(bible_check.bible_names(bible_check.load_bible_text(b))) if b and b.exists() else set()
        names |= {f.stem for f in cards.glob("*.md") if re.match(r"[A-Z]", f.stem)} if cards and cards.is_dir() else set()
        if len(names) < 2:
            miss.append(f"characters in {b}: the lead, the person standing in the way, and one ally or love interest. For each: he or she, "
                        "what they want now, what they hide or fear, how they talk. Also the rules of the system or world."
                        + (f" The quick way, with foreshadowing: python3 {shlex.quote(str(SCRIPT_DIR / 'webnovel.py'))} import {shlex.quote(str(p['root']))}" + (" --setup" if self.n == 1 else "")))
        side = season.active(p, self.n).get("level") == 3
        if side and has_content(self.outline()) and not re.search(r"番外|side story", self.outline(), re.I):
            miss.append(f"the side story in {p['outline']}: the sheet for Ch.{self.n} is still the main plot. Move the main-plot sheets from Ch.{self.n} on by one, "
                        f"then write \"### Ch.{self.n} 番外\" (goal, obstacle, turn, payoff, ending).")
        if not has_content(self.outline()):
            arcs = "the logline, the first two arcs, a rough ending, then " if self.n <= 3 else ""
            miss.append(f"outline in {p['outline']}: {arcs}a beat sheet for each of Ch.{self.n}-{self.n + 4} under a heading like \"### Ch.{self.n}\" "
                        "(goal, obstacle, turn, payoff, ending). Keep the direction the author already set."
                        + (f" The routes in {p['root'] / '_import' / 'preview.md'} are a start; use the one the author chose." if (p["root"] / "_import" / "preview.md").is_file() else "")
                        + (packs.FL_SETUP if self.channel == "FL" and self.n <= 3 else ""))
        return miss

    def seed_ledger(self, gap):
        """Chapters the ledger does not know yet, from before this tool or written by hand since, are read and written down first."""
        out, task, data = self.root / "ledger_answer.json", self.root / "ledger_task.md", self.ledger()
        if out.is_file():
            seed, rows, why = {}, {}, ""
            try:
                seed = load_json(out)
                rows = {number(c.get("n")): c for c in objects(seed.get("chapters")) if number(c.get("n")) in gap}
                if len(rows) < len(gap):
                    why = f"\"chapters\" needs one object for each of these chapters, with its number in \"n\": {[k for k in gap if k not in rows]}"
            except ValueError as e:
                why = str(e)
            if why and self.tried("ledger", read(out)) < MAX_TRIES:
                return self.ask("plan", "台账没填对，正在重填", [f"{out}: {why}. Fix that file."])
            if why:
                self.run["notes"].append(f"第 {'、'.join(str(k) for k in gap if k not in rows)} 章没能补进爽点台账，下次再补")
            for n, c in sorted(rows.items()):
                hook = obj(c.get("hook")) or {"type": c.get("hook"), "form": c.get("form"), "question": c.get("question")}
                thrills.update(data, n, {"payoff": c, "change": c, "hook": hook, "expectations": {"paid": c.get("paid"), "pressed": c.get("pressed")}})
            for w in items_of(seed.get("waiting")):
                w = w if isinstance(w, dict) else {"what": w}
                thrills.add_item(data, text_of(w.get("what")), w.get("type"), number(w.get("planted")) or gap[-1], number(w.get("by")))
            thrills.save(thrills.ledger_path(self.proj), data)
            out.rename(self.root / f"ledger_answer_ch{self.n:03d}.json")
            return None
        known = "\n".join(f"- {e['id']}: {e['what']}（第 {e['planted']} 章埋下）" for e in thrills.open_items(data))
        write(task, packs.fill(packs.LEDGER_SEED, files="\n".join(f"- {self.files[k]}" for k in gap), outline=self.proj["outline"], out=out,
                               first=gap[0], by=gap[-1] + 6, types=", ".join(thrills.PAYOFFS), forms=" | ".join(thrills.FORMS),
                               known=packs.fill(packs.KNOWN, items=known) if known else "", ids=', "paid": [], "pressed": []' if known else "",
                               how_many="only what is new, at most eight" if known else "three to eight"))
        say = f"第 {'、'.join(map(str, gap))} 章还没记进爽点台账，先让一个智能体补上" if data["chapters"] else "这本书还没有爽点台账，先让一个智能体读最近几章，记下读者在等什么"
        return self.ask("plan", say, self.agents([("mid", task, out)]))

    def brief(self):
        r = thrills.review(self.ledger(), self.n, self.channel)
        wait = [f"- {e['id']} {e['what']}（第 {e['planted']} 章埋下，最晚第 {thrills.deadline(e)} 章）" for e in r["open"]]
        out = ["# Context", "", "## A. What readers are waiting for", *(wait or ["- nothing yet: this chapter has to plant the first thing"]), *[f"- 提醒：{t}" for t in r["tips"]]]
        last = self.last_requests()
        out += ["", "## B. What new readers asked for last time", *(last or ["- nothing yet"])]
        recent = [f"- Ch.{c['n']}: payoff {thrills.payoff_label(c['type']) or '-'} ({c['size']}), ending {'/'.join(x for x in (c['hook'], c['form']) if x) or '-'}" for c in r["recent"]]
        out += ["", "## C. The last chapters (do not repeat their pattern)", *(recent or ["- none"])]
        out += self.whole_book()
        rules = [packs.POSITION[k] for k, on in (
            ("first", self.n == 1), ("three", self.n <= 3), ("three_fl", self.n <= 3 and self.channel == "FL"), ("fl", self.channel == "FL" and self.proj["mode"] != "translate"), ("ten", self.n <= 10), ("later", self.n > 10),
            ("before_wall", self.paywall and self.n == self.paywall - 1), ("wall", self.paywall and self.n == self.paywall)) if on]
        out += ["", "## D. What this position in the book needs", *[f"- {x}" for x in rules]]
        so_far = self.story_so_far()
        if so_far:
            out += ["", "## E. Story so far, one line per chapter", so_far]
        world = self.settings_digest(6000) if self.proj["mode"] != "translate" else ""
        if world:
            out += ["", "## F. Settings", world]
        return "\n".join(out) + "\n\n" + self.web.build_context_pack(self.proj, self.n)

    def shapes(self, last=12):
        """["- Ch.3: skeleton"] of the chapters before this one."""
        import editor_check  # noqa: E402  (it imports this file)
        return [f"- Ch.{n}: {x}" for n, x in sorted(editor_check.load_shapes(self.proj["root"]).items()) if n < self.n and x][-last:]

    def whole_book(self):
        """What only shows when many chapters are read in a row; single-chapter reviews miss it."""
        import editor_check  # noqa: E402
        out, rows = [], self.shapes()
        if rows:
            out += ["", "Skeletons of these chapters. A reader who binges sees them side by side: do not use one that is already there twice.", *rows]
        recent = [(k, editor_check.ending(read(f))) for k, f in sorted(self.files.items()) if self.n - 5 <= k < self.n]
        lazy = [k for k, e in recent if e]
        if len(lazy) >= 2:
            out += ["", f"Ch.{', '.join(map(str, lazy))} ended on a phone or a system panel. End this one on something a person does in the scene."]
        solved = [x for x in self.solved_before() if x]
        if solved:
            out += ["", f"What settled the last chapters: {', '.join(solved)}. Not the same a third time; helper or gift at most once in three chapters."]
        big, paid = editor_check.promise_chapters(self.proj["title"], [(k, read(f)) for k, f in sorted(self.files.items()) if k < self.n])
        if big and self.n > 1:
            out += ["", f"The title promises {big:,}x. " + (f"It was last paid out in Ch.{paid[-1]}." if paid else "No chapter has paid it out yet.")
                    + f" After {editor_check.GAP} chapters without it, readers who came for the title feel cheated: plan when it comes next, and what it changes."]
        return out

    def last_requests(self):
        f = self.root / "readers.json"
        if not f.is_file():
            return []
        rows = [x for x in json.loads(read(f)) if x["chapter"] < self.n]
        rows = [x for x in rows if x["chapter"] == max(y["chapter"] for y in rows)] if rows else []
        out = [f"- 想看：{w}" for x in rows for w in x["wants"]] + [f"- 看腻了：{t}" for x in rows for t in x["tired_of"]]
        return list(dict.fromkeys(out + [f"- 对作者说：{x['tell_author']}" for x in rows if x["tell_author"]]))

    def do_plan(self):
        task, out = self.dir / "1_plan.md", self.dir / "plan.json"
        if not task.is_file():
            self.run["holiday_key"] = season.active(self.proj, self.n).get("key") if self.proj["mode"] != "translate" else None
            self.run["outline"] = mark(self.outline() + season.stamp(self.proj, self.n))
            pay, end = thrills.blocked_types(self.ledger(), self.n)
            limits = "".join(f"\n{x}\n" for x in (
                pay and f"Not allowed this time: payoff type {pay} (the last {thrills.SAME_LIMIT - 1} chapters used it).",
                end and f"Not allowed this time: ending {'form' if end in thrills.FORMS else 'type'} {end} (the last {thrills.SAME_LIMIT - 1} chapters used it).") if x)
            types = "\n".join(f"- {k}: {v[1]}" for k, v in thrills.PAYOFFS.items() if self.channel in v[2])
            forms = "\n".join(f"- {k} ({v[2]}): {v[1]}" for k, v in thrills.FORMS.items())
            brief = "\n\n".join(x for x in (season.plan_rules(self.proj, self.n) if self.proj["mode"] != "translate" else "", self.brief()) if x)
            write(task, f"# Context for Chapter {self.n}\n\n{brief}" if self.proj["mode"] == "translate"
                  else packs.fill(packs.PLAN, n=self.n, out=out, limits=limits, types="\n" + types, forms="\n" + forms, brief=brief))
        if self.proj["mode"] == "translate":
            return "draft"
        if not out.is_file():
            return self.ask("plan", f"第 {self.n} 章：正在定爽点，先出三个方案挑最强的", [
                f'Open "{task}" and do what it says (you, or a fresh agent on your strongest model).'])
        try:
            plan = load_json(out)
            holiday, misfit = season.check_plan(self.proj, self.n, plan) if self.festive() else ([], "")
            if misfit:
                return self.block([f"这个节日和故事里的时间对不上：{misfit}", "改成不影响主线的番外：webnovel.py season <书> --level 3", "换一个节日：webnovel.py season <书>",
                                   "不要节日了：webnovel.py season <书> --off", "选好以后先跑 auto <书> --stop，再跑 auto <书>，这一章会重新定方案"])
            bad = self.check_plan(plan) + holiday
        except ValueError as e:
            bad = [str(e)]
        if bad and self.tried("plan", read(out)) < MAX_TRIES:
            return self.ask("plan", "方案还差一点，正在补", [f"Fix {out}:", *[f"- {b}" for b in bad]])
        if with_author(self.root):
            res = self.ask_author(plan, out)
            if res:
                return res
        self.run["notes"] += [f"计划没通过检查，按现状继续：{b}" for b in bad]
        return "draft"

    def said(self):
        """What the author answered for this chapter, or {}."""
        f = self.dir / "author.json"
        try:
            got = load_json(f) if f.is_file() else None
        except ValueError:
            return None
        return {k: text_of(got.get(k)) for k in ("pick", "does", "real", "more")} if isinstance(got, dict) else None

    def ask_author(self, plan, out):
        """Stop once before writing, so that the author makes the decisions the chapter turns on."""
        pays, said = objects(plan.get("payoffs")), self.said()
        ids = [text_of(x.get("id")) for x in pays]
        if said is None or (said["pick"] and said["pick"] not in ids):
            return self.ask("plan", f"第 {self.n} 章的方案好了，有三件事要你来定", packs.fill(
                packs.QUESTIONS, options="; ".join(f"{text_of(x.get('id'))} = {text_of(x.get('what'))}" for x in pays), pick=text_of(plan.get("pick")),
                ids=" | ".join(ids), out=self.dir / "author.json").splitlines())
        if said["pick"] and said["pick"] != text_of(plan.get("pick")):
            return self.ask("plan", f"按你选的 {said['pick']} 改方案", [f"The author chose payoff {said['pick']}. In {out} set \"pick\" to it and rewrite after, new_risk, only_lead, scenes and endings to fit. Keep the three payoffs."])
        return None

    def check_plan(self, p):
        bad, pays, ends = [], objects(p.get("payoffs")), objects(p.get("endings"))
        pay, end = picked(p, "payoffs", "pick"), picked(p, "endings", "end_pick")
        bad += [f"{k}: write each one as an object with the fields of the task ({fields}), not as plain text" for k, got, fields in (
            ("payoffs", pays, "id, type, what, answers, witness, next_want"), ("endings", ends, "id, type, form, what, question"))
            if p.get(k) and len(got) < len(p[k] if isinstance(p[k], list) else [p[k]])]
        if len([x for x in pays if text_of(x.get("what"))]) < 3 or len({text_of(x.get("what")).lower() for x in pays}) < 3:
            bad.append("payoffs: three different options are needed")
        elif len({thrills.payoff_key(x.get("type")) for x in pays}) < 2:
            bad.append("payoffs: all options have the same type; make at least one really different")
        if not pay:
            bad.append("pick: name the id of one of the payoffs")
        if len([x for x in ends if text_of(x.get("what")) and text_of(x.get("question"))]) < 3:
            bad.append("endings: three candidates are needed, each with what happens and the question it leaves")
        elif len({thrills.ending_of(x.get("type"), x.get("form"))[0] for x in ends}) < 2:
            bad.append("endings: use at least two different types")
        if not end:
            bad.append("end_pick: name the id of one of the endings")
        no_pay, no_end = thrills.blocked_types(self.ledger(), self.n)
        if pay and no_pay and thrills.payoff_key(pay.get("type")) == no_pay:
            bad.append(f"pick: {no_pay} would be the third in a row; choose another type")
        if end and no_end in thrills.ending_of(end.get("type"), end.get("form")):
            bad.append(f"end_pick: a {no_end} ending would be the third in a row; choose another {'form' if no_end in thrills.FORMS else 'type'}")
        a, b = text_of(p.get("before")), text_of(p.get("after"))
        if not a or not b or difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() > 0.9:
            bad.append("before / after: the situation has to change; say how it is at the start and at the end")
        for k in ("title", "opening", "trigger", "new_risk", "only_lead"):
            if not text_of(p.get(k)):
                bad.append(f"{k}: missing")
        how, before = text_of(p.get("solved_by")).lower(), self.solved_before()
        if how not in SOLVED:
            bad.append("solved_by: one of " + ", ".join(SOLVED))
        elif how in ("helper", "gift") and any(x in ("helper", "gift") for x in before[-2:]):
            bad.append("solved_by: the lead was already helped out in one of the last two chapters; let the lead's own choice settle this one")
        elif how != "nobody" and before[-2:] == [how, how]:
            bad.append(f"solved_by: {how} would be the third in a row; let the lead win, or lose, in another way")
        if len(items_of(p.get("scenes"))) < 3:
            bad.append("scenes: write at least three lines")
        said = json.dumps([p.get(k) for k in ("payoffs", "why", "scenes", "wants", "new_risk")], ensure_ascii=False)
        late = [e for e in thrills.open_items(self.ledger(), self.n) if thrills.deadline(e) < self.n and not re.search(rf"\b{re.escape(e['id'])}\b", said)]
        bad += [f"{e['id']} ({e['what']}) is overdue: pay it, press it in a scene, or say in `why` why it still waits (use the ID)" for e in late[:3]]
        if self.last_requests() and not text_of(p.get("wants")):
            bad.append("wants: say which reader request this chapter moves on, or why it waits")
        return bad

    def solved_before(self):
        """What settled the last chapters, from their plans: ["talk", "gift"]."""
        out = []
        for k in range(max(1, self.n - 2), self.n):
            try:
                out.append(text_of(obj(load_json(self.root / f"ch{k:03d}" / "plan.json")).get("solved_by")).lower())
            except (OSError, ValueError):
                out.append("")
        return out

    # -- 2 draft --

    def plan(self):
        f = self.dir / "plan.json"
        try:
            return load_json(f) if f.is_file() else {}
        except ValueError:
            return {}

    def do_draft(self):
        task, out = self.dir / "2_draft.md", self.dir / "draft.md"
        p = self.plan()
        if not task.is_file():
            lo, hi = self.web.writing_range(self.proj, self.n)
            worn = qa_check.overused_phrases(self.earlier(5))
            used = "- Worn out in the last chapters, find another way: " + "; ".join(f'"{w}" x{c}' for w, c, _ in worn) + "\n" if worn else ""
            common = {"n": self.n, "plan_file": self.dir / "1_plan.md", "lo": lo, "hi": hi, "overused": used, "out": out}
            if self.proj["mode"] == "translate":
                write(task, packs.fill(packs.DRAFT_TRANSLATE, **common))
            else:
                pay, end = picked(p, "payoffs", "pick"), picked(p, "endings", "end_pick")
                shape = ", ".join(x for x in thrills.ending_of(end.get("type"), end.get("form")) if x)
                plan = [f"- Opening: {text_of(p.get('opening'))}", f"- At the start: {text_of(p.get('before'))}",
                        f"- What is different today: {text_of(p.get('trigger'))}", "- Scenes:",
                        *[f"  {i}. {text_of(s)}" for i, s in enumerate(items_of(p.get("scenes")), 1)],
                        f"- Payoff ({pay.get('type', '')}): {text_of(pay.get('what'))}", f"- Who sees it: {text_of(pay.get('witness'))}",
                        f"- What the reader wants next: {text_of(pay.get('next_want'))}", f"- At the end: {text_of(p.get('after'))}", f"- New risk: {text_of(p.get('new_risk'))}",
                        f"- What only this lead would do: {text_of(p.get('only_lead'))}", f"- What settles it: {text_of(p.get('solved_by'))}",
                        f"- Ending ({shape}): {text_of(end.get('what'))}", f"- The question it leaves: {text_of(end.get('question'))}"]
                said = self.said() or {}
                lines = [f"- {label}: {said[k]}" for k, label in (("does", "What the lead does or says at the key moment"), ("real", "Something the author has seen or lived through; use it"), ("more", "Also")) if said.get(k)]
                if self.n <= 3 and not with_author(self.root):
                    self.run["notes"].append("这一章的主意全是 AI 拿的。官方不签几乎全由 AI 写的书；想自己定关键处，说“关键处问我”（--with-me）")
                sample = self.voice_sample()
                if not sample:
                    self.run["notes"].append("还没有作者自己写的样章。在书的文件夹里放一个 样章.md（自己写的几百到三千字，中文英文都行），写出来会更像作者本人")
                write(task, packs.fill(packs.DRAFT, author=packs.fill(packs.AUTHOR, said="\n".join(lines)) if lines else "", voice=packs.fill(packs.VOICE, sample=sample) if sample else "", channel_rules=packs.DRAFT_CHANNEL[self.channel] + (season.draft_rules(self.proj, self.n) if self.festive() else ""), plan="\n".join(plan), title=clean_title(text_of(p.get("title"))), **common))
        if not out.is_file():
            return self.ask("draft", f"第 {self.n} 章：开始写正文", [f'Open "{task}" and do what it says (you, or a fresh agent on your strongest model).'])
        text = qa_check.normalize_paragraphs(read(out))
        bad = self.hard_errors(text, draft=True)
        if bad:
            if self.tried("draft", text) >= MAX_TRIES:
                return self.block([f"初稿改了 {MAX_TRIES} 次还有硬错误：{b}" for b in bad] + [f"稿子在 {out}，改好再跑", f"想整章重来：先跑 --stop，再跑 --chapter {self.n} --rewrite"])
            return self.ask("draft", "初稿有硬错误，先修掉再送审", [f"Fix {out}:", *[f"- {b}" for b in bad]])
        habits = self.habits(text)
        seen = self.run.get("polished") or []  # fingerprints of the drafts already sent back; a second pass only when the first one changed something
        seen, now = seen if isinstance(seen, list) else [""] * 2, hashlib.sha256(text.encode()).hexdigest()[:12]
        if habits and (not seen or len(seen) == 1 and seen[0] != now and len(self.checks(text)["issues"]["style_habits"]) >= 3):
            self.run["polished"] = [*seen, now]
            return self.ask("draft", "初稿写完了，送审前先把几处套话改掉", [
                f"A script found habits that readers get tired of. Look at each one in {out}: change what deserves it, leave what works.", *[f"- {h}" for h in habits]])
        head, paras = split_heading(text)
        k = next((i for i, x in enumerate(paras[:3]) if re.match(r"#{1,3}\s", x)), None)
        if not head and k is not None:  # something stands above the heading
            head = paras.pop(k)
        title = clean_title(head.lstrip("# ")) or clean_title(text_of(p.get("title")))
        self.run["title"] = title
        write(self.rdir / "base.md", join(heading_for(self.files, self.n, title), paras))
        return "review"

    def habits(self, text):
        """Worn-out writing habits a script can point at. Hints for one pass by the writer, never a reason to stop."""
        iss = self.checks(text)["issues"]
        out = []
        for key, hint in (("explains_theme", "the narrator explains what it meant; cut it"), ("fl_stock_lines", "stock lines about the hero; give him one habit or choice of his own instead"),
                          ("fl_forgiveness", "she forgives him; make sure he has paid for it on the page, or hold it back"),
                          ("fl_force", "a scene with force; it must not read as romance, and her no has to count"),
                          ("check_terms", "maybe a literal translation; change it only if it is one"), ("body_reactions", "feelings done with body parts; use an action, a plain sentence, or nothing"),
                          ("smell_imagery", "many smells; keep one at most"), ("recites_setting", "somebody says what both already know"),
                          ("names_in_dialogue", "people keep calling each other by name"), ("announced_insight", "announces that something matters"), ("style_habits", "a habit used far more often than in ordinary fiction"),
                          ("emotion_labeling", "stock emotion phrase"), ("contrast_framing", "not X but Y"), ("flat_ending", "the last line closes the scene")):
            if iss[key]:
                out.append(f"{hint}: " + "; ".join(f"line {ln} \"{x.strip()}\"" for ln, x in iss[key][:6]))
        return out + [f"\"{w}\" was used {c} times in the last chapters and is here again" for w, c, _ in qa_check.overused_phrases(self.earlier(5))
                      if re.search(rf"\b{re.escape(w)}\b", text, re.I)][:5]

    # -- 3 review --

    def base(self):
        return split_heading(read(self.rdir / "base.md"))

    def evidence(self, text):
        prev = self.earlier(2)
        outline = self.outline()
        notes = continuity.notes_for_chapter(self.proj, self.n, outline) or ("(none: no notes were kept)" if prev else "(none: this is the first chapter)")
        paid = payouts.before(self.earlier(10 ** 6), self.n)
        suspects = []
        b = self.proj["bible"]
        if b and b.exists():
            r = bible_check.check(bible_check.load_bible_text(b), [(f"Ch.{self.n}", text)])
            suspects += [f"- {g['character']} is locked as {g['locked']}, but {g['against']} sentences seem to disagree" for g in r["gender_mismatches"]]
            suspects += [f"- {d['character']} is marked dead in the settings and appears here" for d in r["dead_reappearances"]]
        cards = self.web.select_active_cards(self.proj["cards"], text, self.proj["narrator"])
        inside = lambda t: re.sub(r"^#{1,5} ", "#### ", t, flags=re.M)  # noqa: E731  (headings of a part must not look like the next part)
        parts = [("Suspicions from a script (confirm with quotes or ignore)", "\n".join(suspects)), ("Notes before this chapter", inside("\n\n".join(x for x in (paid, notes) if x))),
                 ("Characters", "\n\n".join(f"#### {c}\n{inside(t)}" for c, t in cards)), ("Settings", inside(self.settings_digest())), ("Story so far", self.story_so_far())]
        src = self.web.find_source_chapter(self.proj["source_zh"], self.n)
        if self.proj["mode"] == "translate" and src:
            parts.insert(0, ("Chinese source of this chapter", read(src)))
        parts += [(f"Chapter {k} (full text)", self.plain_chapter(t)) for k, t in prev]
        return "\n\n".join(f"### {t}\n\n{x}" for t, x in parts if x)

    def sources(self, text):
        """Everything a contradiction may be quoted from: [(label, text)]."""
        p = self.proj
        out = [(f"Ch.{k}", read(f)) for k, f in sorted(self.files.items(), reverse=True) if k < self.n]
        out += [(f"notes {f.name}", read(f)) for f in continuity.note_files(p)]
        for key in ("bible", "cards", "outline"):
            root = p.get(key)
            if root and root.exists():
                out += [(f.name, read(f)) for f in ([root] if root.is_file() else sorted(root.rglob("*.md")))]
        src = self.web.find_source_chapter(p["source_zh"], self.n)
        if src:
            out.append(("source", read(src)))
        paid = payouts.before(self.earlier(10 ** 6), self.n)
        return [*out, ("system payouts", paid), ("this chapter", text)]

    def pack(self, who, text):
        chapter = self.plain_chapter(text)
        out = self.rdir / f"review_{who}.json"
        translate = self.proj["mode"] == "translate"
        if who == "reader":
            body = packs.fill(packs.READER, taste=packs.TASTE[self.channel], before=self.before_block("What you read yesterday"), chapter=chapter, out=out, max=6)
        elif who == "story":
            cast = self.web.select_active_cards(self.proj["cards"], text, self.proj["narrator"])
            cards = "\n\n".join(f"### {c}\n{t}" for c, t in cast) or self.settings_digest(5000)
            body = packs.fill(packs.STORY, channel_rules=packs.STORY_CHANNEL[self.channel] + (season.story_rules(self.proj, self.n) if self.festive() else ""), cast=cards, outline=self.outline(), before=self.before_block("The chapter before it"), chapter=chapter, out=out, max=6)
        elif who == "facts":
            older = [k for k in self.files if k < self.n - 2]
            body = packs.fill(
                packs.FACTS, focus="", evidence=self.evidence(text), chapter=chapter, out=out, max=8,
                older=f" If you need an older chapter, you may open files numbered below {self.n} in {self.proj['chapters']}." if older else "",
                source_zh=" / source" if translate else "", codes=", omission, mistranslation (quote the Chinese in `against`)" if translate else "")
        else:
            cast = self.web.select_active_cards(self.proj["cards"], text, self.proj["narrator"])
            said = {}
            for c, t in cast:
                for ln in t.splitlines():
                    if not ln.lstrip().startswith("#") and re.search(r"(?:voice|说话|口头|语气|声线)[^:：]*[:：]\W*\w", ln, re.I):
                        said.setdefault(c, []).append(ln.strip(" -*"))
            b = self.proj["bible"]
            for c, how in (bible_check.voices(bible_check.load_bible_text(b)) if b and b.exists() else {}).items():
                if c not in said and any(len(w) > 2 and re.search(rf"\b{re.escape(w)}\b", text) for w in c.split()):
                    said[c] = [how]
            voices = "\n".join(f"- {c}: {x}" for c, xs in said.items() for x in xs) or "- (no voice notes)"
            gl = self.proj["glossary"]
            terms = ", ".join((qa_check.load_glossary(gl)[0] if gl and gl.exists() else [])[:40]) or "none"
            pov = self.web.point_of_view(self.proj) if self.proj["narrator"] != "Narrator (I)" else "as the opening of the chapter sets it; stepping out of it is an error"
            body = packs.fill(packs.ENGLISH, pov=pov, terms=terms, voices=voices, chapter=chapter, out=out, max=10)
        write(self.rdir / f"pack_{who}.md", body)

    def panel(self):
        if self.state.get("quick"):
            return ("reader", "facts")
        return ("reader", "facts", "english") if self.proj["mode"] == "translate" else tuple(REVIEWERS)

    def do_review(self):
        text = read(self.rdir / "base.md")
        jobs = []
        for who in self.panel():
            if not (self.rdir / f"pack_{who}.md").is_file():
                self.pack(who, text)
            jobs.append((who, TIER[who], self.rdir / f"pack_{who}.md", self.rdir / f"review_{who}.json"))

        def check(who, data):
            if not isinstance(data.get("issues"), list):
                raise ValueError("\"issues\" must be a list (it may be empty)")
        done, todo, bad = self.collect(jobs, check)
        if (todo or bad) and not (self.state.get("skip_missing") and done):
            first = "写好了" if self.run["mode"] == "write" else "开始审"
            say = f"第 {self.n} 章{first}，{len(jobs)} 个审稿人正在同时看，互相看不到对方的意见" if not done and not bad else "还差几份审稿意见"
            return self.ask("review", say, (self.agents(todo) if todo else []) + bad)
        self.run["reviewers"] = sorted(done, key=list(REVIEWERS).index)
        head, paras = split_heading(text)
        issues, dropped = self.check_issues(done, paras, text)
        issues += self.script_votes(text, paras)
        must, left = merge(issues, everyone=bool(self.state.get("quick")))
        dump(self.rdir / "issues.json", {"must": must, "left": left, "dropped": dropped})
        r = done.get("reader", {})
        self.run["reader"] = {k: r.get(k) for k in ("lead_wants", "best", "drop", "next", "next_why")}
        self.run["dropped"] = len(dropped)
        return "revise" if must else "newreader"

    def check_issues(self, answers, paras, text):
        """Keep what can be found in the chapter; a factual claim also needs its second quote."""
        kept, dropped, src = [], [], None
        for who, data in answers.items():
            for raw in items_of(data.get("issues"))[:12]:
                if not isinstance(raw, dict) or not (text_of(raw.get("problem")) or text_of(raw.get("fix"))):
                    continue
                code = re.sub(r"[^a-z]+", "_", text_of(raw.get("code")).lower()).strip("_") or "other"
                sev = text_of(raw.get("severity")).lower()
                it = {"who": who, "code": code, "family": FAMILY.get(code, code), "severity": sev if sev in ("hard", "major", "minor") else "minor",
                      "quote": text_of(raw.get("quote")), "problem": text_of(raw.get("problem")), "fix": text_of(raw.get("fix"))}
                it["at"] = locate(it["quote"], paras) if it["quote"] else None
                if it["at"] is None and (it["quote"] or code not in NO_QUOTE_NEEDED):
                    dropped.append({**it, "why": "引用在正文里找不到" if it["quote"] else "没有引用原句"})
                    continue
                if text_of(raw.get("replacement")):
                    it["replacement"] = text_of(raw.get("replacement"))
                if who == "facts":
                    src = src or self.sources(text)
                    it["against"], it["source"] = text_of(raw.get("against")), self.find_source(text_of(raw.get("against")), it["at"], src, paras)
                    if not it["source"]:
                        dropped.append({**it, "why": "另一边的引用找不到，不能算矛盾"})
                        continue
                    it.update(kind="fact", severity="hard")
                elif it["severity"] == "hard" and code not in LANGUAGE:
                    it["severity"] = "major"
                kept.append(it)
        return kept, dropped

    @staticmethod
    def find_source(quote, at, sources, paras):
        """Label of the text that holds the second quote, or None. Inside this chapter it must be another paragraph."""
        if re.search(r"[\u4e00-\u9fff]", quote):
            flat = re.sub(r"[^\w\u4e00-\u9fff]", "", quote)
            return next((label for label, t in sources if len(flat) >= 4 and flat in re.sub(r"[^\w\u4e00-\u9fff]", "", t)), None)
        plain = continuity._plain(quote)
        if len(plain.split()) < 3 and not re.search(r"\d", plain):
            return None
        for label, t in sources:
            if label == "this chapter":
                other = locate(quote, [p if i != at else "" for i, p in enumerate(paras, 1)])
                if other:
                    return "this chapter"
            elif continuity._said_in(plain, continuity._plain(t).split(), gap=2):
                return label
        return None

    def script_votes(self, text, paras):
        """Script findings count as one more voice: alone they change nothing, together with a reviewer they do."""
        q = self.checks(text)
        iss, out = q["issues"], []

        def vote(code, at, problem, fix, kind=None):
            it = {"who": "script", "code": code, "family": FAMILY.get(code, code), "severity": "hard" if kind else "minor", "quote": "", "at": at, "problem": problem, "fix": fix}
            out.append({**it, "kind": kind} if kind else it)

        def where(found):
            s = re.sub(r"^x\d+: ", "", found)
            return next((i for i, p in enumerate(paras, 1) if s and s in qa_check.straight(p)), None)

        if self.run["mode"] != "write":
            for b in self.hard_errors(text):
                vote("format", None, f"脚本查出的硬错误：{b}", "改掉这一处", "script")
        if iss["flat_ending"] or q["hook_type"] == "none":
            vote("weak_hook", len(paras), "结尾把这一场收住了，没有留下悬念", "删掉收尾句，停在问题最尖的地方")
        for key, code, problem, fix in (
                ("body_reactions", "cliche_body", "用身体反应代替情绪的句子太多", "换成动作、直说，或者干脆删掉"),
                ("fl_stock_lines", "cliche_body", "写男主的套话太多", "换成他独有的一个习惯或一个选择"),
                ("explains_theme", "over_explained", "旁白在替读者总结意义", "删掉这句"),
                ("recites_setting", "exposition_dialogue", "人物在念双方都知道的设定", "换成争执或只露一半"),
                ("names_in_dialogue", "voice_same", "对话里反复叫对方名字", "删掉大部分称呼")):
            for _, found in iss[key][:4]:
                vote(code, where(found), f"{problem}：{found}", fix)
        if iss["text_walls"]:
            walls = [(i, len(qa_check.words(p))) for i, p in enumerate(paras, 1) if len(qa_check.words(p)) > 80]
            for i, n in sorted(walls, key=lambda w: -w[1])[:4]:
                vote("slow", i, f"段落太长，手机上是一整屏：{n} 词", "拆开")
        return out

    # -- 4 revise --

    def do_revise(self):
        d = self.rdir
        if self.run["mode"] == "fix" and not (d / "issues.json").is_file():
            dump(d / "issues.json", {"must": merge(self.run["requests"])[0], "left": [], "dropped": []})
        merged = json.loads(read(d / "issues.json"))
        must = merged["must"]
        head, paras = self.base()
        task, out = d / "revise.md", d / "edits.txt"
        if not task.is_file():
            write(task, packs.fill(packs.REVISE, n=self.n, round=self.run["round"], out=out, must="\n".join(self.show_must(m) for m in must),
                                   wants="", numbered="\n\n".join(f"[P{i}] {p}" for i, p in enumerate(paras, 1))))
        if not out.is_file():
            return self.ask("revise", f"审完了，有 {len(must)} 处要改，正在改", [f'Open "{task}" and do what it says (you, or a fresh agent on your strongest model).'])
        raw = read(out)
        edits, skipped, bad = parse_edits(raw, paras, must)
        if not bad:
            def same(b):  # an old error does not become a new one because its line or its count moved
                return re.sub(r"^\d+(?: words|%)|line \d+", "", b)
            old = {same(b) for b in self.hard_errors(join(head, paras))}
            bad = [f"after your edits: {b}" for b in self.hard_errors(join(head, apply_edits(paras, edits))) if same(b) not in old]
        if bad:
            if self.tried("revise", raw) >= MAX_TRIES:
                self.run["notes"].append("修改稿三次都没通过检查，这一轮没有改：" + "；".join(bad[:3]))
                return self.settle(paras, [(m["id"], "修改稿没通过检查，没有改", None) for m in must])
            return self.ask("revise", "修改稿有点问题，正在补", [f"Fix {out}:", *[f"- {b}" for b in bad]])
        dump(d / "edits.json", {"edits": edits, "skipped": skipped})
        return "compare" if edits else self.settle(paras)

    def show_must(self, m):
        spots = sorted({x["at"] for x in m["items"] if x["at"]})
        place = (f"P{spots[0]}" + (f"-P{spots[-1]}" if spots[-1] != spots[0] else "")) if spots else "whole chapter"
        label = {"fact": "wrong fact", "language": "language error", "agreed": "two or more readers agree", "script": "rule check", "author": "the author asks for this",
                 "wording": "wording: use the suggestion, find something better, or skip it"}[m["kind"]]
        if m["kind"] == "agreed" and len({x["who"] for x in m["items"]}) == 1:
            label = "a reader would mind"
        lines = [f"{m['id']} [{label}] {place}"]
        for x in m["items"]:
            lines.append(f"  - {WHO.get(x['who'], x['who'])}（{x['code']}）：{x['problem']}" + (f" 建议：{x['fix']}" if x["fix"] else ""))
            if x["quote"]:
                lines.append(f"    text: \"{x['quote']}\"")
            if x.get("replacement"):
                lines.append(f"    corrected: \"{x['replacement']}\"")
            if x.get("against"):
                lines.append(f"    contradicts ({x['source']}): \"{x['against']}\"")
        return "\n".join(lines)

    # -- 5 compare --

    def new_facts(self, old, new):
        """Amounts, times and names that the edits brought in and nothing before this chapter mentions; or a new scene."""
        known = " ".join(t for label, t in self.sources(old) if label != "this chapter")
        return [text_of(x["new"]) for x in revision_impact.compare(old, new)["added"] if not revision_impact.has(known, x["kind"], x["key"])]

    def sheets(self, paras, edits, sure):
        """Two copies of the chapter with both versions of every changed place, in opposite order. Returns the key."""
        d = self.rdir
        if (d / "key.json").is_file():
            return json.loads(read(d / "key.json"))
        key, body, n = {"places": {}, "1": {}, "2": {}}, {"1": [], "2": []}, 0
        for what, old, new, ks in places(paras, edits, sure):
            if what == "text":
                for s in body:
                    body[s].append(plain(new))
                continue
            n += 1
            key["places"][str(n)] = ks
            shown = {k: plain(t) or "(nothing here; the story goes straight on)" for k, t in (("old", old), ("new", new))}
            order = random.sample(["old", "new"], 2)
            for s, (a, b) in (("1", order), ("2", order[::-1])):
                key[s][str(n)] = {"A": a, "B": b}
                body[s].append(f">>>>> PLACE {n}\n\n[Version A]\n\n{shown[a]}\n\n[Version B]\n\n{shown[b]}\n\n<<<<< END OF PLACE {n}")
        for s in body:
            write(d / "compare" / f"read_{s}.md", packs.fill(packs.SHEET, sheet=s, count=f"{n} places" if n > 1 else "one place", out=d / f"vote_{s}.json", text="\n\n".join(body[s])))
        dump(d / "key.json", key)
        return key

    @staticmethod
    def picks(data):
        """{place: (pick, why)} from a comparison reader's answer."""
        return {re.sub(r"\D", "", text_of(x.get("place"))): (text_of(x.get("pick")).upper(), text_of(x.get("why"))) for x in items_of(data.get("picks")) if isinstance(x, dict)}

    def do_compare(self):
        d, (head, paras) = self.rdir, self.base()
        edits = json.loads(read(d / "edits.json"))["edits"]
        kind = {m["id"]: m["kind"] for m in json.loads(read(d / "issues.json"))["must"]}
        sure = {k for k, e in enumerate(edits) if any(kind.get(i) in SURE for i in e["fixes"])}
        full, rnd = join(head, apply_edits(paras, edits)), str(self.run["round"])
        jobs, key = [], None
        if len(sure) < len(edits) and not self.state.get("quick"):
            key = self.sheets(paras, edits, sure)
            jobs += [(f"vote_{s}", "light", d / "compare" / f"read_{s}.md", d / f"vote_{s}.json") for s in ("1", "2")]
        if rnd not in self.run.setdefault("facts", {}):
            self.run["facts"][rnd] = self.new_facts(join(head, paras), full)
            grown = sum(max(0, count_words(e["text"]) - (0 if e["op"] == "AFTER" else count_words(paras[e["from"] - 1:e["to"]]))) for e in edits if e["text"])
            if grown >= NEW_SCENE:
                self.run["facts"][rnd].append(f"about {grown} words of new action (do people, objects and places agree with the paragraphs around them?)")
        fresh = self.run["facts"][rnd]
        if fresh:
            task = d / "pack_recheck.md"
            if not task.is_file():
                changed = "\n".join(f"- {e['text'][:400]}" for e in edits if e["text"])
                focus = ("Check only the passages that were just changed. They brought in something new: " + ", ".join(fresh[:12]) + ".\n\nChanged passages:\n" + changed + "\n")
                write(task, packs.fill(packs.FACTS, focus=focus, evidence=self.evidence(full), chapter=self.plain_chapter(full), out=d / "recheck.json", max=6,
                                       older="", source_zh="", codes=""))
            jobs.append(("recheck", "light", task, d / "recheck.json"))

        def check(name, data):
            if name.startswith("vote"):
                got = self.picks(data)
                open_ = [n for n in key["places"] if got.get(n, ("",))[0] not in ("A", "B", "=")]
                if open_:
                    raise ValueError(f"\"picks\" needs an entry with A, B or = for place {', '.join(open_)}")
        done, todo, bad = self.collect(jobs, check)
        if (todo or bad) and not self.state.get("skip_missing"):
            say = f"改好了，两个不知情的读者正在逐处盲比新旧写法（{len(key['places'])} 处）" if key else "改好了，正在核对新加进来的事实"
            return self.ask("compare", say, (self.agents(todo) if todo else []) + bad)
        back = self.wrong_edits(edits, done.get("recheck"), full)
        if key:
            votes, why = {n: [] for n in key["places"]}, {}
            for s in ("1", "2"):
                for n, (pick, reason) in self.picks(done.get(f"vote_{s}", {})).items():
                    if n in votes:
                        votes[n].append(key[s][n].get(pick, "="))
                        for x, v in key[s][n].items():  # "A" and "B" mean nothing outside the reader's sheet
                            reason = re.sub(rf"(?<![A-Za-z]){x}(?![A-Za-z])", "原文" if v == "old" else "新写法", reason)
                        why.setdefault((n, votes[n][-1]), reason)
            result = judge(key["places"], votes, edits, {i for i, k in kind.items() if k != "wording"})
            got = [v for v, _ in result.values()]
            self.run.setdefault("compared", []).append({**{v: got.count(v) for v in ("new", "=", "old")}, "back": sum(not keep for _, keep in result.values()), "round": self.run["round"]})
            for n, (v, keep) in result.items():
                if not keep:
                    reason = why.get((n, "old"), "")
                    text = "改过，但盲比的读者更喜欢原文" + (f"（{reason.rstrip('。')}）" if reason else "") if v == "old" else "改过，但盲比的读者看不出更好"
                    back.update({k: text + "，已经退回" for k in key["places"][n] if k not in back})
        for k, e in enumerate(edits):
            old = " ".join(paras[e["from"] - 1:e["to"]]) if e["op"] != "AFTER" else ""
            self.run.setdefault("changes", []).append({"round": self.run["round"], "fixes": e["fixes"], "why": e["why"], "old": old, "new": text_of(e["text"]), "back": back.get(k, "")})
        return self.settle(apply_edits(paras, [e for k, e in enumerate(edits) if k not in back]),
                           [(i, why, (edits[k]["from"], edits[k]["to"])) for k, why in back.items() for i in edits[k]["fixes"]])

    def wrong_edits(self, edits, answer, full):
        """{edit number: why} for edits that brought in a proven contradiction."""
        if not answer:
            return {}
        found, _ = self.check_issues({"facts": answer}, split_heading(full)[1], full)
        out = {}
        for k, e in enumerate(edits):
            words = continuity._plain(e["text"]).split()
            hit = next((x for x in found if words and continuity._said_in(continuity._plain(x["quote"]), words, gap=2)), None)
            if hit:
                out[k] = f"改过，但带进了新的矛盾（{hit['problem'].rstrip('。')}），已经退回"
        return out

    def settle(self, paras, lost=()):
        """Fix the text of this round and move on. lost: [(item, why its edit is not in the text, (first, last paragraph) or None)]."""
        head, _ = self.base()
        write(self.dir / "final.md", join(head, paras))
        skipped = json.loads(read(self.rdir / "edits.json"))["skipped"] if (self.rdir / "edits.json").is_file() else {}
        merged = json.loads(read(self.rdir / "issues.json"))
        for m in merged["must"]:
            rows = [(why, span) for i, why, span in lost if i == m["id"]] or [(f"写手没改：{why}", None) for i, why in skipped.items() if i == m["id"]]
            if not rows or m["kind"] == "wording":
                continue
            spans = [span for _, span in rows if span]
            open_ = [x for x in m["items"] if any(a <= (x["at"] or a) <= b for a, b in spans)] or m["items"]  # an item may be fixed in one place and not in another
            merged["left"].append({**open_[0], "why_left": rows[0][0], "who": "、".join(dict.fromkeys(WHO.get(x["who"], x["who"]) for x in open_))})
        self.run["left"] = [*self.run.get("left", []), *merged["left"]]
        return "close" if self.run["mode"] == "fix" else "newreader"

    # -- 6 a reader who knows nothing --

    def final_text(self):
        f = self.dir / "final.md"
        if not f.is_file():
            write(f, read(self.rdir / "base.md"))
            merged = json.loads(read(self.rdir / "issues.json")) if (self.rdir / "issues.json").is_file() else {"left": []}
            self.run["left"] = [*self.run.get("left", []), *merged["left"]]
        return read(f)

    def reading_copy(self, text):
        """(first chapter number, text) for a new reader: from the start of the book, or the latest stretch of a long one."""
        parts = [(k, read(f)) for k, f in sorted(self.files.items()) if k < self.n] + [(self.n, text)]
        size, keep = 0, []
        for k, t in reversed(parts):
            size += len(qa_check.words(t))
            if keep and size > COLD_WORDS:
                break
            keep.append((k, t))
        keep.reverse()
        shown = []
        for k, t in keep:
            head, paras = split_heading(t)
            title = clean_title(head.lstrip("# "))
            shown.append(f"Chapter {k}" + (f": {title}" if title and not re.search(r"[\u4e00-\u9fff]", title) else "") + "\n\n" + format_inkstone.fmt(join("", no_marks(paras))).strip())
        return keep[0][0], "\n\n--------------------\n\n".join(shown)

    def do_newreader(self):
        text = self.final_text()
        if self.state.get("quick") and not self.state.get("last"):
            return "close"
        turn = len(self.run.setdefault("newreaders", []))
        if turn >= 2 or (turn == 1 and not self.run.get("reread")):
            return "close"
        many = turn == 0 and (self.n <= 3 or self.n == self.paywall) and not self.state.get("quick")
        plan = self.run.setdefault("desks", {})
        room = Path(self.state["desk"]) if self.state.get("desk") else self.root
        here = [Path(x) for x in plan.get(str(turn), [])]
        if not here or not any((x / "answer.json").is_file() for x in here) and not all(x.parent == room and (x / "read.md").is_file() for x in here):
            for x in here:  # made for another folder, never answered
                shutil.rmtree(x, ignore_errors=True)
            first, body = self.reading_copy(text)
            if first == 1:
                intro = f"Below {'is the first chapter' if self.n == 1 else f'are the first {self.n} chapters'} of a web novel. You were scrolling, and you tapped on it. You know nothing about it."
            else:
                intro = (f"Below are chapters {first} to {self.n} of a web novel that has been running for a while. You pick it up here. The earlier chapters are "
                         "not included, so an old name you do not know is fine and not worth mentioning.")
            write(self.dir / "reader_copy.md", packs.fill(packs.COLD, intro=intro, habit="", text=body, answer="Answer in this form, right here:"))
            desks = []
            for i in range(3 if many else 1):
                desk = room / uuid.uuid4().hex[:8]
                write(desk / "read.md", packs.fill(packs.COLD, intro=intro, habit=packs.HABITS[i if many else (self.n + turn) % len(packs.HABITS)], text=body,
                                                   answer=f"Save only this JSON to:\n{desk / 'answer.json'}"))
                desks.append(str(desk))
            plan[str(turn)] = desks
        jobs = [(f"new{i}", "mid", Path(desk) / "read.md", Path(desk) / "answer.json") for i, desk in enumerate(plan[str(turn)], 1)]

        def check(who, data):
            if text_of(data.get("next")).lower() not in ("yes", "maybe", "no"):
                raise ValueError("\"next\" must be yes, maybe or no")
        done, todo, bad = self.collect(jobs, check)
        if (todo or bad) and not (self.state.get("skip_missing") and done):
            who = f" {len(jobs)} 个" if len(jobs) > 1 else "一个"
            leak = [] if done or bad or self.state.get("desk") or self.state.get("solo") or not self.path_tells() else [
                "The folder name gives the title away. If this host has a scratch folder that needs no permission and does not name the book,",
                f"run this first and start the agents it prints instead: {self.state['cmd']} --desk <that folder>"]
            return self.ask("newreader", f"请{who}完全没看过这本书的新读者从头读，只给正文，不给简介、设定、大纲和审稿意见", leak + (self.agents(todo) if todo else []) + bad)
        return self.hear(done, text, turn)

    def path_tells(self):
        """True when the path of the book folder contains the title, so that a new reader would know it in advance."""
        flat = re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", str(self.root).lower())
        words = [w for w in re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]{2,}", self.proj["title"].lower()) if len(w) > 2 or re.search(r"[\u4e00-\u9fff]", w)]
        return sum(w in flat for w in words) >= max(1, len(words) / 2)

    def hear(self, done, text, turn):
        """Turn the new readers' answers into requests for later chapters. Where two of them stumble over the same spot, or
        where they would leave, the chapter gets one more revision."""
        head, paras = split_heading(text)
        others = [(k, qa_check.split_paragraphs(read(f))) for k, f in sorted(self.files.items()) if k < self.n]
        rows, issues = [], []
        for who, a in done.items():
            stop = a.get("stop") if isinstance(a.get("stop"), dict) else {}
            quote = text_of(stop.get("quote"))
            at = locate(quote, paras) if quote else None
            chapter = self.n if at else next((k for k, ps in reversed(others) if quote and locate(quote, ps)), None)
            row = {"chapter": self.n, "turn": turn, "who": who, "next": text_of(a.get("next")).lower(), "next_why": text_of(a.get("next_why")), "about": text_of(a.get("about")),
                   "stop": {"quote": quote, "why": text_of(stop.get("why")), "chapter": chapter} if chapter else None,
                   "kick": a.get("kick") if isinstance(a.get("kick"), dict) else None,
                   "wants": [text_of(w.get("want") if isinstance(w, dict) else w) for w in items_of(a.get("wants"))][:3],
                   "tired_of": [text_of(x) for x in items_of(a.get("tired_of"))][:3], "tell_author": text_of(a.get("tell_author")),
                   "confusing": [], "drift": None, "knew": text_of(a.get("knew_before"))}
            drift = a.get("slowest") if isinstance(a.get("slowest"), dict) else {}
            spot = locate(text_of(drift.get("quote")), paras)
            if spot:
                row["drift"] = {"quote": text_of(drift["quote"]), "why": text_of(drift.get("why")), "mark": mark(paras[spot - 1])}
                if spot != at:
                    issues.append({"who": who, "code": "slow", "family": "pace", "severity": "minor", "quote": text_of(drift["quote"]), "at": spot,
                                   "problem": "新读者读到这里最容易走神：" + row["drift"]["why"], "fix": "删短，或者让这里发生点什么"})
            if at:
                issues.append({"who": who, "code": "stop_here", "family": "pace", "severity": "major", "quote": quote, "at": at,
                               "problem": "没看过这本书的读者会在这里走：" + row["stop"]["why"], "fix": row["tell_author"]})
            for c in items_of(a.get("confusing"))[:3]:
                spot = locate(text_of(c.get("quote")), paras) if isinstance(c, dict) else None
                if spot:
                    row["confusing"].append({"quote": text_of(c["quote"]), "what": text_of(c.get("what")), "mark": mark(paras[spot - 1])})
                    issues.append({"who": who, "code": "confusing", "family": "clear", "severity": "minor", "quote": text_of(c["quote"]), "at": spot,
                                   "problem": "新读者没看懂：" + text_of(c.get("what")), "fix": "用一句话说清楚，或者删掉"})
            rows.append(row)
        self.run["newreaders"].append(rows)
        f = self.root / "readers.json"
        dump(f, [x for x in (json.loads(read(f)) if f.is_file() else []) if x["chapter"] != self.n] + rows)
        # "I would stop here" next to "yes, I open the next chapter" is a weak spot, not a lost reader
        gone = [r for r in rows if r["next"] == "no" or (r["next"] == "maybe" and r["stop"] and r["stop"]["chapter"] == self.n)]
        leaving = len(gone) > len(rows) / 2
        if turn == 0 and self.run["round"] < MAX_ROUNDS and self.run["mode"] != "fix" and not self.state.get("quick"):
            left = [x for x in self.run.get("left", []) if "why_left" not in x]
            must, rest = merge(issues + left)
            if leaving and not must:  # one voice only, or they agree on leaving but not on the place
                must, rest = merge(issues + left, everyone=True)
            if must:
                self.run["round"] += 1
                self.run["reread"] = leaving
                write(self.rdir / "base.md", text)
                dump(self.rdir / "issues.json", {"must": must, "left": [], "dropped": []})
                self.run["left"] = [x for x in self.run.get("left", []) if "why_left" in x] + [x for x in rest if not x["who"].startswith("new") or x["severity"] == "major"]
                return "revise"
        self.run["leaving"] = leaving
        return "close"

    # -- 7 close the chapter --

    def do_close(self):
        text = self.final_text()
        old = self.old_text()
        same = old is not None and split_heading(old)[1] == split_heading(text)[1]
        led = self.ledger()
        if same and (self.proj["mode"] == "translate" or any(c["n"] == self.n for c in led["chapters"])):
            return self.finish(text, None, same)
        task, out = self.dir / "3_close.md", self.dir / "close.json"
        if not task.is_file():
            thrills.forget_chapter(led, self.n)
            wait = "\n".join(f"  - {e['id']}: {e['what']}（第 {e['planted']} 章埋下）" for e in thrills.open_items(led, self.n)) or "  - (nothing yet)"
            types = ", ".join(f"{k}（{v[0]}）" for k, v in thrills.PAYOFFS.items() if self.channel in v[2])
            write(task, packs.fill(packs.WRAP, n=self.n, text_file=self.dir / "final.md", out=out, type="one of the types below, or empty", types=types, forms=" | ".join(thrills.FORMS), waiting=wait, by=self.n + 6, shapes="\n".join("  " + x for x in self.shapes()) or "  - none yet", people=", ".join(self.card_files()) or "(nobody; leave the list empty)",
                                   threads="\n".join(f"  - {t['id']}: {t['setup']}" for t in self.threads()) or "  - (the table has no open item)"))
        if not out.is_file():
            return self.ask("close", "定稿了，正在记台账和手记", [f'Open "{task}" and do what it says (you, or an agent on a mid model).'])
        try:
            data = load_json(out)
            bad = self.check_close(data, text)
        except ValueError as e:
            data, bad = {}, [str(e)]
        if bad and self.tried("close", read(out)) < MAX_TRIES:
            return self.ask("close", "台账有几处对不上正文，正在改", [f"Fix {out}:", *[f"- {b}" for b in bad]])
        self.run["notes"] += [f"台账这一项没核对上：{b}" for b in bad]
        return self.finish(text, data, same)

    def old_text(self):
        """The chapter as it was before this run, also when this step was cut off after the new text went into the book."""
        f = self.run.get("backup") or self.run.get("old_file")
        return read(Path(f)) if f and Path(f).is_file() else None

    def check_close(self, w, text):
        _, paras = split_heading(text)
        pay, hook, exp = (obj(w.get(k)) for k in ("payoff", "hook", "expectations"))
        bad = [f"{k}: write it as an object with the fields of the task, not as plain text" for k in ("change", "payoff", "hook", "expectations")
               if w.get(k) and not isinstance(w[k], dict)]
        if not text_of(w.get("summary")):
            bad.append("summary is empty")
        size = thrills.size_key(pay.get("size"))
        if size != "none" and not locate(text_of(pay.get("quote")), paras):
            bad.append("payoff.quote is not in the chapter; copy the line where it lands, or set size to none")
        if size != "none" and thrills.payoff_key(pay.get("type")) not in thrills.PAYOFFS:
            bad.append("payoff.type must be one of the types in the task")
        if thrills.ending_of(hook.get("type"), hook.get("form"))[0] not in thrills.HOOKS:
            bad.append("hook.type must be emotional, physical or narrative")
        if not text_of(hook.get("question")):
            bad.append("hook.question is empty")
        if not locate(text_of(hook.get("quote")), paras[-4:]):
            bad.append("hook.quote is not in the last paragraphs of the chapter")
        table = {t["id"] for t in self.threads()}
        if [i for i in map(text_of, items_of(w.get("settled"))) if i not in table]:
            bad.append("settled: only IDs from the author's foreshadowing table" + (f" ({', '.join(sorted(table))})" if table else "; it has no open item, leave the list empty"))
        people = self.card_files()
        for c in objects(w.get("cards")):
            if text_of(c.get("name")) not in people:
                bad.append(f"cards: {text_of(c.get('name')) or '?'} has no card; use a name from the list or leave the entry out")
            elif not text_of(c.get("change")) or not locate(text_of(c.get("quote")), paras):
                bad.append(f"cards {text_of(c['name'])}: needs `change`, and a `quote` that is in the chapter")
        known = {e["id"] for e in thrills.open_items(self.ledger())} | {e["id"] for e in self.ledger()["expectations"] if e["paid"] == self.n}
        unknown = [i for k in ("paid", "pressed") for i in thrills.ids_of(exp.get(k)) if i not in known]
        if unknown:
            bad.append(f"expectations: there is no open item {', '.join(unknown)}")
        return bad

    def card_files(self):
        """{name: file} of the character cards."""
        d = self.proj["cards"]
        return {f.stem: f for f in sorted(d.glob("*.md")) if not f.name.startswith("_")} if d and d.is_dir() else {}

    def update_cards(self, data):
        """One line per chapter at the end of a card. The rest of the card is the author's and stays."""
        new, _paras = {}, split_heading(self.final_text())[1]
        for c in objects(data.get("cards")):
            if text_of(c.get("change")) and locate(text_of(c.get("quote")), _paras):
                new[text_of(c.get("name"))] = text_of(c["change"])
        for name, f in self.card_files().items():
            before = read(f)
            zh = bool(re.search(r"^(?:姓名|角色名|性别)\s*[:：]", before, re.M))
            title, row = ("## 变化", f"- 第{self.n}章：") if zh else ("## Changes", f"- Ch.{self.n}: ")
            head, sep, tail = before.partition(f"\n{title}\n")
            if not sep and name not in new:
                continue
            mine, rest = re.match(r"((?:[ \t]*\n|- .*(?:\n|\Z))*)(.*)", tail, re.S).groups()
            rows = [x for x in mine.splitlines() if x.strip() and not x.startswith(row)] + ([row + new[name]] if name in new else [])
            after = head.rstrip("\n") + "\n" + (f"\n{title}\n" + "\n".join(rows) + "\n" if rows else "") + (f"\n{rest}" if rest.strip() else "")
            if after != before:
                write(f, after)
        self.run["card_changes"] = [f"{k}：{v}" for k, v in new.items() if k in self.card_files()]

    def threads(self):
        """Rows of the author's foreshadowing table that are open, or that this chapter settled in an earlier version."""
        p = self.proj
        texts = [bible_check.load_bible_text(p["bible"])] if p["bible"] and p["bible"].exists() else []
        texts = [*texts, *self.web.thread_texts(p)]
        again = {i for t in texts for zh in (False, True) for i in story_graph.settle_rows(t, self.n, (), zh)[1]}
        return [t for t in story_graph.parse_foreshadowing(texts) if not t["resolved"] or t["id"] in again]

    def settle_threads(self, data):
        """Mark what this chapter answered in the author's own table. Only the status cell of these rows is touched."""
        if not isinstance(data.get("settled"), list):
            return
        ids, files = {text_of(x) for x in data["settled"]}, []
        for key in ("bible", "outline"):
            root = self.proj.get(key)
            if root and root.exists():
                files += [root] if root.is_file() else sorted(root.rglob("*.md"))
        files += [f for f in continuity.note_files(self.proj) if re.search(r"伏笔|foreshadow", f.name, re.I)]
        touched = []
        for f in dict.fromkeys(files):
            before = read(f)
            after, changed = story_graph.settle_rows(before, self.n, ids, "伏笔" in before)
            if changed:
                write(f, after)
                touched += changed
        done = sorted({i for i in touched if i in ids})
        if done:
            self.run["settled"] = done

    def finish(self, text, data, same):
        """Put the text into the book, update ledger and notes, write the report."""
        p, today = self.proj, time.strftime("%Y%m%d_%H%M%S")
        head, paras = split_heading(text)
        title = clean_title(head.lstrip("# "))
        now, folder = self.files.get(self.n), p["chapters"] / ("_旧版" if self.zh else "_old")
        placed = bool(now) and read(now) == text  # by an earlier try of this step, or by the author
        dest = now if placed else Path(self.run["old_file"]) if self.run.get("old_file") else p["chapters"] / file_name(self.files, self.n, title)
        if not same and not placed and "found" in self.run and on_disk(self.files, self.n) != self.run["found"] and not self.run.get("backup"):
            what = f"书里的 {now.name} 在这期间被改过" if now else f"书里原来的 {self.run['found'][0]} 不见了"
            return self.block([f"{what}。为了不盖掉你的改动，书里的文件我没动，新稿放在 {self.dir / 'final.md'}",
                               f"要用新稿：先把书里那份复制进 {folder}，再把新稿存成 {now or dest}，然后再跑一次",
                               "要用书里那份：跑 --stop 停下；想让新内容也过一遍审，再从头审这一章"])
        old = self.old_text() or (read(now) if now else None)
        if not same and not placed:
            if old is not None and not self.run.get("backup"):
                was = now or dest
                backup = folder / f"{was.stem}_{today}{was.suffix}"
                write(backup, old)
                self.run["backup"] = str(backup)
                self.save()
            if now and now != dest:  # written again under a new title; the old file is in the backup folder
                now.unlink()
            write(dest, text)
        self.run["file"] = str(dest)
        if data is not None:
            led = self.ledger()
            thrills.update(led, self.n, data)
            thrills.save(thrills.ledger_path(p), led)
            self.append_notes(data, title)
            self.settle_threads(data)
            self.update_cards(data)
            if text_of(data.get("shape")):
                import editor_check  # noqa: E402
                editor_check.save_shapes(p["root"], {self.n: text_of(data["shape"])})
        if self.run["mode"] == "write":
            cards = character_cards.sync_cards(p["chapters"], p["bible"], p["cards"], 3, p["narrator"], write=True)
            self.run["new_cards"] = [Path(f).stem for f in cards["written_files"]]
        elif old is not None and not same and any(k > self.n for k in self.files):
            chapters = [(k, read(f)) for k, f in sorted(numbered_files(p).items())]
            hits = revision_impact.impact(p, self.n, old, text, chapters)["still_used"]
            self.run["stale"] = [f"{h['where']}：还在用“{h['fact']}”" + (f"（现在是 {h['now']}）" if h["now"] else "") for h in hits[:10]]
        used = season.finish(p, self.n) if self.run["mode"] == "write" and self.festive() else {}
        if self.run["mode"] == "write" and not used:
            self.out += season.postpone(p, self.n)
        if used:
            self.run["holiday_off"] = not season.load(p).get("now")
        self.run["holiday"] = season.used_in(p, self.n)
        here = [x for x in self.run.get("left", []) if not x.get("quote") or x.get("why_left") or locate(x["quote"], paras)]
        self.run["gone"], self.run["left"] = len(self.run.get("left", [])) - len(here), here
        write(self.dir / "report.md", self.report(data, paras, old))
        self.out += [f"第 {self.n} 章完成（{count_words(paras):,} 词）：{dest}", f"交稿页：{self.dir / 'report.md'}"]
        return "done"

    def append_notes(self, w, title):
        """One section per chapter in the tracking folder; continuity.py and the next brief read it."""
        f = thrills.tracking_dir(self.proj) / ("自动写作手记.md" if self.zh else "auto-notes.md")
        body = read(f) if f.is_file() else "# 自动写作手记\n\n> `webnovel.py auto` 每章写一段，下一章开写前会自动读。\n"
        name = f"## 第{self.n}章" if self.zh else f"## Ch.{self.n}"
        body = re.sub(rf"^{re.escape(name)}\b.*?(?=^## |\Z)", "", body, flags=re.M | re.S).rstrip()
        ch, hook = obj(w.get("change")), obj(w.get("hook"))
        lines = [f"{name} {title}".rstrip(), f"- 概要：{text_of(w.get('summary'))}", f"- 局面：{text_of(ch.get('before'))} → {text_of(ch.get('after'))}"]
        for key, label in (("state", "状态"), ("money", "钱"), ("knows", "谁知道了什么"), ("planted", "伏笔"), ("new_names", "新名字")):
            got = [text_of(x) for x in items_of(w.get(key))]
            if got:
                lines += [f"- {label}：", *[f"  - {x}" for x in got]]
        lines.append(f"- 结尾：{text_of(hook.get('question'))}")
        write(f, body + "\n\n" + "\n".join(lines) + "\n")

    def report(self, w, paras, old):
        run, q = self.run, self.checks(join("", paras))
        now = {mark(p) for p in paras}

        def later(x):
            return "（这段后来改过）" if x.get("mark") and x["mark"] not in now else ""
        left, readers = run.get("left", []), run.get("newreaders") or []
        kept, back = [c for c in run.get("changes", []) if not c["back"]], [c for c in run.get("changes", []) if c["back"]]
        yes = sum(r["next"] == "yes" for r in readers[-1]) if readers else 0
        short = ([f"{len(readers[-1])} 个新读者里 {yes} 个会点下一章" if len(readers[-1]) > 1 else f"新读者{'会' if yes else '不一定会'}点下一章"] if readers else []) + [
            f"改了 {len(kept)} 处" if kept else "没有要改的地方", f"有 {len(left)} 条要你决定" if left else "没有要你决定的"]
        out = [f"# 第 {self.n} 章交稿页", "", f"**{'，'.join(short)}。**", "", f"- 正文：{Path(run['file']).name}（{count_words(paras):,} 词）"] + (
            [f"- 节日章：{run['holiday']}" + ("。季节模式已自动关闭" if run.get("holiday_off") else "")] if run.get("holiday") else [])
        if run["mode"] == "fix":
            before = [d for d in (self.dir.parent / f"{self.dir.name}_{k}" for k in range(99, 0, -1)) if (d / "report.md").is_file()]
            out.append("- 这次只改了你点名的地方，没有重新请新读者试读" + (f"。上一份交稿页（有新读者的意见）：{before[0] / 'report.md'}" if before else ""))
        if run.get("backup"):
            out.append(f"- 旧稿备份：{run['backup']}")
        if w:
            out.append(f"- 这一章：{text_of(w.get('summary'))}")
        if readers:
            rows = readers[-1]
            say = {"yes": "会点下一章", "maybe": "看情况", "no": "不点了"}
            count = "，".join(f"{sum(r['next'] == k for r in rows)} 个{v}" for k, v in say.items() if any(r["next"] == k for r in rows))
            out += ["", "## 没看过这本书的新读者怎么说", "",
                    "只给了正文，没给简介、设定、大纲和审稿意见。" + (f"{len(rows)} 个人里，{count}。" if len(rows) > 1 else "")]
            if len(readers) > 1:
                out.append("第一次读完想走，改过之后换了一个新读者重读，下面是重读的结果。")
            elif run["round"] > 1 and run["mode"] != "fix":
                out.append("两个以上的人卡住的地方已经再改了一次，改过的段落在下面有标注。")
            for r in rows:
                out += ["", f"**{WHO[r['who']] if len(rows) > 1 else '新读者'}：{say[r['next']]}**。{r['next_why']}", "", f"- 看到的故事：{r['about']}"]
                if r["kick"] and text_of(r["kick"].get("quote")):
                    out.append(f"- 最爽的一刻：“{text_of(r['kick']['quote'])}” {text_of(r['kick'].get('why'))}")
                if r["stop"]:
                    out.append(f"- 想放下手机的地方（第 {r['stop']['chapter']} 章）：“{r['stop']['quote']}” {r['stop']['why']}")
                if r["drift"]:
                    out.append(f"- 最容易走神的地方：“{r['drift']['quote']}” {r['drift']['why']}{later(r['drift'])}")
                out += [f"- 要求 {i}：{x}" for i, x in enumerate(r["wants"], 1)]
                if r["tired_of"]:
                    out.append("- 看腻了：" + "；".join(r["tired_of"]))
                out += [f"- 没看懂：“{c['quote']}” {c['what']}{later(c)}" for c in r["confusing"]]
                if r["tell_author"]:
                    out.append(f"- 对作者只说一句：{r['tell_author']}")
                if r["knew"]:
                    out.append(f"- 注意，读之前就知道一点：{r['knew'].rstrip('。')}")
            rules = [f.name for f in (self.proj["root"] / x for x in ("CLAUDE.md", "AGENTS.md", "GEMINI.md")) if f.is_file()]
            note = f"书的文件夹里有 {'、'.join(rules)}，智能体可能会自动读到里面的内容。" if rules else ""
            out.append(f"\n{note}想找真人或者另一个 AI 试读，把这一份发过去：{self.dir / 'reader_copy.md'}")
        out += ["", "## 改了什么", ""]
        for c in kept:
            a, b = (x[:300] + ("…" if len(x) > 300 else "") for x in changed_part(c["old"], c["new"]))
            out.append(f"- {c['why'] or '按审稿意见改'}\n  - 原来：{a or '（新加的）'}\n  - 现在：{b or '（删掉了）'}")
        if not kept:
            out.append("- 没有改动")
        if back:
            out.append(f"- 另有 {len(back)} 处改完又退回了原文，因为盲比的读者没觉得更好，或者带进了新矛盾")
        out += ["", "## 需要你决定的", ""]
        for i, x in enumerate(left, 1):
            who = WHO.get(x["who"], x["who"])
            out.append(f"{i}. {who}：{x['problem']}" + (f" 建议：{x['fix']}" if x.get("fix") else "") + (f"（{x['why_left']}）" if x.get("why_left") else "（只有一个人提，没动）"))
            if x.get("quote"):
                out.append(f"   > {x['quote']}")
        if left:
            out.append("\n想改哪条就回编号，比如“改 1、3”，也可以直接说你想怎么改。")
        else:
            out.append("- 没有")
        if run.get("leaving"):
            out.append("- 新读者读完仍然想走，这一章建议你亲自看一遍")
        if run.get("gone"):
            out.append(f"- 另有 {run['gone']} 条说的句子后来已经改掉，不用再管")
        out += [f"- {x}" for x in run["notes"]]
        led = self.ledger()
        out += ["", "## 爽点账", ""]
        row = next((c for c in led["chapters"] if c["n"] == self.n), None)
        if row:
            out.append("- 这一章：" + (f"{thrills.SIZES[row['size']]}·{thrills.payoff_label(row['type'])}，{row['what']}" if row["size"] != "none" else "没有兑现爽点"))
            out.append(f"- 局面：{row['before']} → {row['after']}")
        if run.get("settled"):
            out.append(f"- 伏笔表里这几条已经揭开，帮你标成已回收：{'、'.join(run['settled'])}")
        r = thrills.review(led, self.n + 1, self.channel)
        out += [f"- 读者还在等：{e['what']}（第 {e['planted']} 章埋下）" for e in r["open"][:6]] + [f"- 提醒：{t}" for t in r["tips"][:5]]
        out += ["", "## 检查结果", ""]
        panel = "、".join(REVIEWERS[x] for x in run.get("reviewers", []))
        if panel:
            out.append(f"- 审稿人：{panel}" + ("（同一个智能体轮流做的，不算真正互相看不到）" if self.state.get("solo") else "，互相看不到对方的意见"))
        if run.get("dropped"):
            out.append(f"- 有 {run['dropped']} 条意见引用对不上原文，已作废")
        for c in run.get("compared", []):
            got = "，".join(f"{c[k]} 处{v}" for k, v in (("new", "更喜欢新的"), ("=", "看不出明显差别"), ("old", "更喜欢原文")) if c[k])
            nth = f"第 {c.get('round', '?')} 轮修改，" if len(run["compared"]) > 1 else ""
            out.append(f"- {nth}两个不知情的读者逐处盲比新旧写法：{got}" + (f"；退回 {c['back']} 处" if c.get("back") else ""))
        lo, hi = q["word_target"]
        out.append("- 硬错误：没有" if q["pass"] else f"- 硬错误：还有（字数 {q['word_count']}，要求 {lo}-{hi}）" if q["word_count_status"] == "SHORT" else "- 硬错误：还有，跑 `webnovel.py check` 看")
        if run.get("card_changes"):
            out += ["- 人物卡更新了："] + [f"  - {x}" for x in run["card_changes"]]
        if run.get("new_cards"):
            out.append("- 新建了角色草稿卡，有空核对一下：" + "、".join(run["new_cards"]))
        if run.get("stale"):
            out += ["- 改了旧章，这些地方可能还在用旧说法："] + [f"  - {x}" for x in run["stale"]]
        if old is not None and self.paywall and self.n >= self.paywall and count_words(split_heading(old)[1]) - count_words(paras) > 100:
            out.append("- 注意：这是付费章，改后少了 100 词以上，Webnovel 后台可能不让保存")
        out += ["", "> 新读者和审稿人都是 AI 模拟的，不等于真实读者。上线后以后台数据和评论为准。"]
        return "\n".join(out) + "\n"


# ---------- the run ----------

def total_words(proj):
    return sum(count_words(split_heading(read(f))[1]) for f in numbered_files(proj).values())


def archive(folder):
    """Keep an older run of the same chapter instead of overwriting it."""
    if folder.exists():
        k = 1
        while folder.with_name(f"{folder.name}_{k}").exists():
            k += 1
        shutil.move(str(folder), str(folder.with_name(f"{folder.name}_{k}")))


def last_run(proj, n, finished=False):
    """What run.json says about the latest run of a chapter, or {}. finished: only a run that reached its report."""
    root = proj["root"] / "_auto"
    older = sorted(root.glob(f"ch{n:03d}_*/run.json"), key=lambda f: number(f.parent.name.split("_")[1]) or 0, reverse=True)
    for f in [root / f"ch{n:03d}" / "run.json", *(older if finished else [])]:
        run = json.loads(read(f)) if f.is_file() else {}
        if run and (not finished or run["stage"] == "done"):
            return run
    return {}


def fits(proj, n, mode, run):
    """True when a run that was cut off can go on: the same kind of work, and the author changed neither the chapter nor its outline."""
    import webnovel  # noqa: E402
    now = on_disk(numbered_files(proj), n)
    if not run or run["stage"] == "done" or run["mode"] != mode or run.get("found", now) != now:
        return False
    return mode != "write" or run.get("outline") in (None, mark(webnovel.find_chapter_outline(proj["outline"], n) + season.stamp(proj, n)))


def open_run(proj, n, mode, again=False, **more):
    """Make the working folder of a chapter ready. What was written before the author stopped is used again; anything else is archived.
    Returns True when a half-done chapter has to begin anew."""
    folder, run = proj["root"] / "_auto" / f"ch{n:03d}", last_run(proj, n)
    if not again and not more and fits(proj, n, mode, run):
        return False
    archive(folder)
    if mode != "write":
        dump(folder / "run.json", {"chapter": n, "mode": mode, "stage": "start", "round": 1, "tries": {}, "notes": [], **more})
    return bool(run) and run["stage"] not in ("start", "done")


def with_author(root):
    """True when the author wants to be asked before each new chapter."""
    f = root / "author.json"
    try:
        return f.is_file() and load_json(f).get("with_me") is True
    except (ValueError, AttributeError):
        return False


def start(proj, a, cmd):
    """Create the goal for a new run."""
    files = numbered_files(proj)
    n = a.chapter or max(files, default=0) + 1
    mode = "write" if n not in files or a.rewrite else "fix" if (a.fix or a.ask) else "review"
    if (a.fix or a.ask) and n not in files:
        raise ValueError(f"--fix and --ask need a chapter that exists; Ch.{n} does not")
    more = {}
    if mode == "fix":
        requests, left = [], last_run(proj, n, finished=True).get("left", [])  # the numbers in the report the author has read
        chosen = [int(x) for x in re.findall(r"\d+", a.fix or "")]
        rest = [x for i, x in enumerate(left, 1) if i not in chosen]
        for i in chosen:
            if not 1 <= i <= len(left):
                raise ValueError(f"there is no open item {i} in the report of Ch.{n} (it has {len(left)})")
            x = {k: v for k, v in left[i - 1].items() if k != "why_left"}
            requests.append({**x, "kind": "author", "who": "author"})
        if a.ask:
            requests.append({"who": "author", "kind": "author", "code": "request", "family": "request", "severity": "hard", "quote": "", "at": None, "problem": a.ask, "fix": ""})
        _, paras = split_heading(read(files[n]))
        for x in requests:
            x["at"] = locate(x["quote"], paras) if x["quote"] else None
        more = {"requests": requests, "left": rest}
    open_run(proj, n, mode, again=a.rewrite, **more)
    return {"active": True, "current": n, "done": [], "until_words": a.until_words, "chapters": None if a.until_words else max(1, a.chapters or 1),
            "quick": a.quick, "solo": a.solo, "desk": None, "submit": bool(a.submit), "mode": mode, "rewrite": bool(a.rewrite), "asked": [a.fix, a.ask], "cmd": cmd}


def next_chapter(proj, state):
    """The next chapter number, or None when the goal is reached."""
    files, n = numbered_files(proj), state["current"] + 1
    if state["mode"] == "fix":
        return None
    if state["until_words"]:
        if total_words(proj) >= state["until_words"]:
            return None
    elif len(state["done"]) >= state["chapters"] or (state["mode"] == "review" and n not in files):
        return None
    if state["mode"] == "write" and not (state.get("rewrite") and state["chapters"]):
        while n in files:  # added by the author in the meantime, or behind the one chapter that was to be written again
            n += 1
    return n


def is_last(proj, state):
    """A guess for a chapter that is not written yet: it counts with the fewest words it may have."""
    import webnovel  # noqa: E402
    files, n = numbered_files(proj), state["current"]
    if state["until_words"]:
        return total_words(proj) + (0 if n in files else webnovel.writing_range(proj, n)[0]) >= state["until_words"]
    return len(state["done"]) + 1 >= state["chapters"] or (state["mode"] == "review" and n + 1 not in files)


def stopped(state):
    """True when the author stopped a run before it was done. (A finished goal has its last chapter in "done".)"""
    return not state["active"] and bool(state.get("stopped") or (state["mode"] != "pack" and state["current"] not in state["done"]))


def drive(book, a):
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(book)
    root = proj["root"] / "_auto"
    f = root / "state.json"
    state = json.loads(read(f)) if f.is_file() else None
    cmd = f"python3 {shlex.quote(str(SCRIPT_DIR / 'webnovel.py'))} auto {shlex.quote(str(proj['root']))}"
    asked = any((a.chapter, a.chapters, a.until_words, a.fix, a.ask, a.rewrite))
    if a.with_me or a.alone:
        dump(root / "author.json", {"with_me": bool(a.with_me)})
    if a.status:
        return status_lines(proj, state), 0
    if a.stop:
        if not state or not state["active"]:
            return ["现在没有正在做的任务，不用停。"], 0
        state.update(active=False, stopped=True)
        dump(f, state)
        return ["已停下。" + ("" if state["mode"] == "pack" else f"第 {state['current']} 章做到一半的东西都留着。") + "想接着做，不加任何选项再跑一次：", f"  {cmd}"], 0
    twice = used_twice(proj)
    if twice:
        return ["=== AUTO · STOPPED ===", "告诉用户：有的章有两份文件，不知道哪份算数，先停下", *[f"  - {x}" for x in twice], "After it is fixed, run again:", f"  {cmd}", "STATE: BLOCKED"], 1
    if state and state["active"] and state["mode"] == "pack" and asked:
        state, a.submit = None, True
    if state and state["active"] and asked and not same_goal(state, a):
        return [f"还有没做完的：第 {state['current']} 章。先接着做完（{cmd}），或者跑 {cmd} --stop 再开新的。", "STATE: BLOCKED"], 1
    out, code = [], 0
    if state and stopped(state) and not asked and not a.submit:
        state.update(active=True, stopped=False)
        n = state["current"]
        if state["mode"] in ("write", "review") and last_run(proj, n).get("stage") != "done" and open_run(proj, n, state["mode"]):
            out.append(f"告诉用户：停下之后，第 {n} 章的细纲或正文改过，这一章从头做。之前做到一半的还留在 _auto/ 里")
    if not (state and state["active"]):
        if state and state["done"] and not asked and not a.submit:
            # a safeguard: one run too many must not spend a dozen tasks on a chapter nobody asked for
            return [status_lines(proj, state)[-1], f"写下一章：{cmd} --chapters 1（或 --until-words 12000 --submit）", "STATE: DONE"], 0
        have = total_words(proj)
        enough = bool(a.until_words and not a.chapter and have >= a.until_words)
        if enough:
            out.append(f"全书已经有 {have:,} 词，到了 {a.until_words:,} 词，没有再写新的。")
            if not a.submit:
                return out + [f"想接着写：{cmd} --chapters 1", "STATE: DONE"], 0
        if not enough and (asked or not a.submit):
            if not proj["chapters"] or not proj["chapters"].is_dir():
                proj["chapters"].mkdir(parents=True)
            state = start(proj, a, cmd)
        else:
            state = {"active": True, "current": 0, "done": [], "until_words": None, "chapters": 0, "quick": False, "solo": a.solo, "submit": True, "mode": "pack", "cmd": cmd}
    state["cmd"], state["skip_missing"] = cmd, a.skip_missing
    state["solo"], state["submit"] = state["solo"] or a.solo, state["submit"] or a.submit
    if a.desk:
        a.desk.mkdir(parents=True, exist_ok=True)
        state["desk"] = str(a.desk.resolve())
    if state["mode"] == "write":
        out += season.settle(proj, numbered_files(proj), state["current"])
    while state["mode"] != "pack":
        state["last"] = is_last(proj, state)
        ch = Chapter(proj, state, state["current"])
        res = ch.advance()
        out += ch.out
        if res != "done":
            dump(f, state)
            return out + [f"STATE: {'BLOCKED' if res == 'blocked' else 'WAIT'}"], int(res == "blocked")
        if state["current"] not in state["done"]:
            state["done"].append(state["current"])
        proj = webnovel.resolve_project(book)
        nxt = next_chapter(proj, state)
        if nxt is None:
            break
        state["current"], state["skip_missing"] = nxt, False
        if nxt not in numbered_files(proj):  # everything that exists has been reviewed; from here on it is new chapters
            state["mode"] = "write"
        open_run(proj, nxt, state["mode"])
        dump(f, state)
    if state["submit"]:
        import submit_pack  # noqa: E402
        lines, ready = submit_pack.step(proj, cmd)
        out += lines
        if not ready:
            state["mode"] = "pack"
            dump(f, state)
            return out + ["STATE: WAIT"], 0
    state["active"] = False
    dump(f, state)
    if state["done"]:
        out.append(f"全部完成：第 {'、'.join(map(str, state['done']))} 章，全书现在 {total_words(proj):,} 词。")
        out += [f"节日提醒（转告用户，只说这一次）：{x}" for x in season.reminder(proj)]
        out.append("把交稿页的重点（新读者的要求、需要决定的几条）用大白话告诉用户，再把正文给他看。")
    return out + ["STATE: DONE"], code


def same_goal(state, a):
    """True when the command repeats the goal that is already running."""
    if a.fix or a.ask or a.rewrite:
        return (state["mode"] in ("fix", "write") and (not a.chapter or a.chapter == state["current"])
                and (not (a.fix or a.ask) or state.get("asked", [a.fix, a.ask]) == [a.fix, a.ask]))
    return ((not a.until_words or a.until_words == state["until_words"]) and (not a.chapters or a.chapters == state["chapters"])
            and (not a.chapter or a.chapter in (state["current"], *state["done"])))


def status_lines(proj, state):
    out = [f"{proj['title']}：{len(numbered_files(proj))} 章，{total_words(proj):,} 词"]
    if not state:
        return out + ["还没有自动写过。"]
    if state["mode"] == "pack":
        return out + ([f"正在做：投稿包。接着做：{state['cmd']}"] if state["active"] else [f"投稿包做到一半停下了。接着做：{state['cmd']}"] if stopped(state) else ["投稿包已经做好。"])
    n = state["current"]
    stage = last_run(proj, n).get("stage", "start")
    names = dict(zip(("start", *STEPS, "done"), ("准备", "定爽点", "写正文", "审稿", "修改", "盲比", "新读者试读", "收尾", "完成")))
    goal = f"写到 {state['until_words']:,} 词" if state["until_words"] else f"{state['chapters']} 章"
    if state["active"] or stopped(state):
        out.append(f"{'正在做' if state['active'] else '停在'}：第 {n} 章，{names.get(stage, stage)}（目标：{goal}，已完成 {len(state['done'])} 章）")
        out.append(f"接着做：{state['cmd']}")
    else:
        out.append("上一次的任务已经做完：第 " + "、".join(map(str, state["done"])) + " 章")
    return out


def add_arguments(ap):
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--chapter", type=int, help="start here; an existing chapter is reviewed and revised")
    ap.add_argument("--chapters", type=int, help="how many chapters (default 1)")
    ap.add_argument("--until-words", type=int, help="keep writing until the book has this many words")
    ap.add_argument("--submit", action="store_true", help="build the submission pack at the end")
    ap.add_argument("--rewrite", action="store_true", help="write a chapter again from the plan, also one that was stopped half-way (the old text is backed up)")
    ap.add_argument("--fix", help="numbers from the last report to act on, e.g. 1,3")
    ap.add_argument("--ask", help="a change the author wants, in their own words")
    ap.add_argument("--with-me", action="store_true", help="ask the author three questions before each new chapter is written; stays on for this book")
    ap.add_argument("--alone", action="store_true", help="stop asking")
    ap.add_argument("--quick", action="store_true", help="two reviewers, no blind comparison, a new reader only at the end")
    ap.add_argument("--solo", action="store_true", help="this host has no separate agents")
    ap.add_argument("--desk", type=Path, help="scratch folder for the new readers' files, so that the path does not tell them the title")
    ap.add_argument("--skip-missing", action="store_true", help="go on with the answers that arrived")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--stop", action="store_true", help="put the work down; without any option the command picks it up again")


def main():
    ap = argparse.ArgumentParser(description="Automatic writing loop: plan, draft, review, revise, compare, new reader, report")
    add_arguments(ap)
    a = ap.parse_args()
    if not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    try:
        lines, code = drive(a.book_dir, a)
    except ValueError as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    except Exception:  # a bug here must not look like lost work
        traceback.print_exc()
        print("STATE: ERROR\nThe script failed. Everything written so far is in _auto/ and the same command continues from this step.\n"
              "告诉用户：脚本出错了，写好的内容都在，没有丢。", file=sys.stderr)
        return 3
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
