"""Invented agents for the automatic writing loop: they read a task file, find where the answer goes, and write one."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import auto_write as aw  # noqa: E402
from story_text import story  # noqa: E402

BIBLE = """# Story Bible

## GENDER LOCK
| Character | Gender | Pronouns | Notes |
| :--- | :--- | :--- | :--- |
| Owen Cole | male | he/him | lead |
| Tess Novak | female | she/her | half-sister |
| Dale Mercer | male | he/him | manager |

## World & System Rules
The system pays back ten times what Owen spends on other people. It never pays for himself.
"""
OUTLINE = "# Outline\n\n## Logline\nA fired boat mechanic gets paid back tenfold for whatever he does for other people. SECRET-OUTLINE.\n\n## Beat Sheets\n" + "\n".join(
    f"### Ch.{i}\n- Goal: Owen wants to pay the rent before Friday and keep Tess from finding out\n"
    f"- Obstacle: Dale froze his last paycheck and laughs at him in front of the crew\n- Ending: Dale calls\n" for i in range(1, 9))
ENDING = '"There are two of you," the panel said. Who was the other one?'
PLAN = {
    "title": "Ten Times the Rent", "opening": "Dale counts Owen's drops out loud in front of the crew",
    "payoffs": [{"id": "A", "type": "windfall", "what": "The refund lands while Dale is watching", "answers": "new", "witness": "the crew", "next_want": "to see Dale beg"},
                {"id": "B", "type": "face_slap", "what": "Dale's boss signs for the order", "answers": "new", "witness": "crew", "next_want": "revenge"},
                {"id": "C", "type": "rescue", "what": "Owen pays Tess's clinic bill", "answers": "new", "witness": "Tess", "next_want": "her trust"}],
    "pick": "A", "why": "最想看", "before": "Owen has nine dollars and no job", "after": "Owen has the rent but Dale saw the balance",
    "trigger": "the card is refunded for the first time", "new_risk": "Dale wants a cut", "only_lead": "Owen pays Dale's fine for him", "solved_by": "trick", "scenes": ["Dale fires Owen", "Owen buys Tess soup", "The refund lands"],
    "endings": [{"id": "1", "type": "emotional", "what": "Tess finds the notice", "question": "Will she leave?"},
                {"id": "2", "type": "physical", "what": "Dale blocks the van", "question": "Will he get out?"},
                {"id": "3", "type": "narrative", "what": "The panel shows a second user", "question": "Who is it?"}],
    "end_pick": "3", "wants": "先埋着"}


SCAFFOLD = tempfile.TemporaryDirectory()


def make_book(tmp, channel="ml"):
    """A new book from the real scaffold; the scaffold itself is built once per test run."""
    made = Path(SCAFFOLD.name) / channel / "refund-king"
    if not made.exists():
        subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), "init", "Refund King", "--channel", channel, "--dir", str(made.parent)],
                       check=True, capture_output=True)
    book = Path(tmp).resolve() / "refund-king"
    shutil.copytree(made, book)
    (book / "story-bible.md").write_text(BIBLE, encoding="utf-8")
    (book / "outline.md").write_text(OUTLINE, encoding="utf-8")
    config = book / "book_config.json"
    config.write_text(json.dumps({**json.loads(config.read_text(encoding="utf-8")), "words_per_chapter": [1200, 1800]}), encoding="utf-8")
    return book


def chapter(n, seed=1, ending=ENDING):
    return f"# Chapter {n}: Ten Times the Rent {n}\n\n" + story(seed * 100 + n, 1300, ending=ending)


def words_of(paragraph, count=7):
    """The first words of a paragraph, the way a reviewer would quote them."""
    return " ".join(re.sub(r'["“”]', "", paragraph).split()[:count])


class Agents:
    """Options: clean (no issues), prefer 'new' | 'old' | '=' | 'A' or {place: ...}, leave (how many new readers walk away),
    or any answer as name=function(text)."""

    def __init__(self, **options):
        self.options, self.log, self.tasks = options, [], {}

    def do(self, task):
        text = Path(task).read_text(encoding="utf-8")
        out = Path(re.search(r"to:\n(/[^\n]+)", text).group(1))
        name = {"read": "newreader", "read_1": "vote", "read_2": "vote", "ledger_task": "ledger"}.get(Path(task).stem, re.sub(r"^(?:\d_|pack_)", "", Path(task).stem))
        self.log.append(name)
        self.tasks.setdefault(name, []).append((str(task), text))
        answer = (self.options.get(name) or getattr(self, name))(text)
        out.write_text(answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def number(text):
        return int(re.search(r"Chapter (\d+)", text).group(1))

    @staticmethod
    def paras(text):
        """Paragraphs long enough to quote, from the chapter inside a review task."""
        body = text.split("## The chapter\n\n", 1)[1].split("\n\n## ", 1)[0]
        return [p for p in body.split("\n\n")[1:] if len(p.split()) > 8]

    def plan(self, text):
        p, n = json.loads(json.dumps(PLAN)), self.number(text)
        if n % 2 == 0:
            p.update(pick="C", end_pick="1", solved_by="talk")
        return p

    def draft(self, text):
        return chapter(self.number(text))

    def reader(self, text):
        ps = self.paras(text)
        return {"lead_wants": "交房租", "next": "maybe", "issues": [] if self.options.get("clean") else [
            {"severity": "major", "code": "slow", "quote": words_of(ps[5]), "problem": "这里拖", "fix": "删掉"},
            {"severity": "minor", "code": "false_note", "quote": words_of(ps[20]), "problem": "不像人话", "fix": "改短"}]}

    def story(self, text):
        ps = self.paras(text)
        return {"issues": [] if self.options.get("clean") else [
            {"severity": "major", "code": "info_dump", "quote": words_of(ps[6]), "problem": "停下来讲设定", "fix": "删掉"},
            {"severity": "major", "code": "no_change", "quote": "", "problem": "结尾和开头一样", "fix": "让戴尔拿走一样东西"}]}

    def facts(self, text):
        ps = self.paras(text)
        return "```json\n" + json.dumps({"issues": [] if self.options.get("clean") else [
            {"severity": "hard", "code": "money", "quote": words_of(ps[9]), "against": "pays back ten times what Owen spends", "source": "settings", "problem": "倍数不对", "fix": "改成十倍"},
            {"severity": "hard", "code": "time", "quote": words_of(ps[10]), "against": "this line exists nowhere at all in the book", "source": "Ch.9", "problem": "编的", "fix": "编的"}]},
            ensure_ascii=False) + "\n```"

    def english(self, text):
        ps = self.paras(text)
        return {"issues": [] if self.options.get("clean") else [
            {"severity": "minor", "code": "grammar", "quote": words_of(ps[12]), "replacement": "fixed words here", "problem": "语法", "fix": "改"},
            {"severity": "minor", "code": "unnatural", "quote": "words that are not in the chapter at all", "problem": "编的", "fix": "编的"}]}

    def recheck(self, text):
        return {"issues": []}

    def revise(self, text):
        out, used = [], set()
        for i, place in re.findall(r"^(I\d+) \[[^\]]+\] (\S.*)$", text, re.M):
            m = re.match(r"P(\d+)", place)
            if not m or m.group(1) in used:
                out.append(f"=== SKIP {i}\nwhy: 不用改")
                continue
            used.add(m.group(1))
            thing = ["ladder", "kettle", "crate", "radio", "bucket", "stapler"][len(used) % 6]
            out.append(f"=== REPLACE P{m.group(1)} | fixes: {i}\nwhy: 改紧\n---\nDale took the {thing} and did not give it back, whatever number {i} said.")
        return "\n".join(out)

    def vote(self, text):
        picks = []
        for n, body in re.findall(r"^>>>>> PLACE (\d+)\n(.*?)^<<<<< END OF PLACE", text, re.M | re.S):
            a, b = body.split("[Version A]")[1].split("[Version B]")
            new = "A" if a.count("did not give it back") > b.count("did not give it back") else "B"
            want = self.options.get("prefer", "new")
            want = want.get(int(n), "new") if isinstance(want, dict) else want
            picks.append({"place": int(n), "pick": {"new": new, "old": "AB".replace(new, "")}.get(want, want), "why": "更紧。"})
        return {"picks": picks}

    def newreader(self, text):
        last = text.split("====================")[1].strip().split("\n\n")[-6]
        gone = self.options.get("leave", 0) > 0
        if gone:
            self.options["leave"] -= 1
        return {"knew_before": "", "about": "一个修船工", "stop": {"quote": words_of(last), "why": "看不下去"} if gone else {}, "kick": {"quote": words_of(last), "why": "爽"},
                "wants": [{"want": "看戴尔求饶", "why": "他太坏"}], "tired_of": ["搬箱子"], "confusing": [], "next": "no" if gone else "yes",
                "next_why": "想知道另一个人是谁", "tell_author": "快一点"}

    def close(self, text):
        n = self.number(text)
        final = Path(re.search(r"The text is final: (/.+)", text).group(1)).read_text(encoding="utf-8")
        waiting = re.findall(r"^  - (E\d+):", text, re.M)
        return {"summary": "欧文拿到了房租", "change": {"before": "没钱", "after": "有钱但被盯上"},
                "payoff": {"type": "windfall" if n % 2 else "rescue", "size": "medium", "what": "到账", "quote": words_of(aw.split_heading(final)[1][7])},
                "hook": {"type": "narrative" if n % 2 else "emotional", "question": "另一个人是谁", "quote": "Who was the other one?"},
                "expectations": {"paid": waiting[:1] if n > 1 else [], "pressed": waiting[1:2], "opened": [{"what": f"另一个用户是谁{n}", "type": "truth", "by": n + 4}]},
                "state": ["周五早上"], "money": ["欧文剩 900 美元"], "knows": ["戴尔看到了余额"], "planted": [], "new_names": []}

    def ledger(self, text):
        ns = [aw.align_check.chapter_no(Path(x)) for x in re.findall(r"^- (/.+\.md)$", text, re.M)]
        return {"chapters": [{"n": n, "type": "windfall", "size": "small", "what": "到账", "before": "没钱", "after": "有钱", "hook": "physical", "question": "谁"} for n in ns],
                "waiting": [{"what": "戴尔什么时候倒霉", "type": "revenge", "planted": ns[0], "by": ns[-1] + 6}]}


def call(book, *args):
    ap = argparse.ArgumentParser()
    aw.add_arguments(ap)
    lines, code = aw.drive(book, ap.parse_args([str(book), *map(str, args)]))
    return "\n".join(lines), code


def tasks_in(text):
    return re.findall(r'(?:Open|Read) "([^"]+)"', text) + re.findall(r"^    - (/.+\.md)$", text, re.M)


def run(book, agents, *args, limit=80):
    """Run until the loop stops. Returns (steps seen, last output)."""
    steps, text, before = [], "", []
    for i in range(limit):
        text, _ = call(book, *(args if i == 0 else ()))
        before = [text, *before[:2]]
        if len(before) == 3 and len(set(before)) == 1:
            raise AssertionError(f"the loop is stuck on:\n{text}")
        m = re.search(r"step \d/\d (\w+)", text)
        steps.append(m.group(1) if m else text.splitlines()[-1])
        if "STATE: WAIT" not in text:
            return steps, text
        for t in tasks_in(text):
            agents.do(t)
    raise AssertionError(f"no end after {limit} steps:\n{text}")


class Book(unittest.TestCase):
    channel = "ml"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = make_book(self.tmp.name, self.channel)

    def read(self, rel):
        return (self.book / rel).read_text(encoding="utf-8")

    def state(self, n=1):
        return json.loads(self.read(f"_auto/ch{n:03d}/run.json"))
