"""Tests for v4.0: payoff ledger, new quality checks, submission pack, menu, contract checklist, documents. Everything is invented."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_agents import ROOT, Agents, Book, aw, call, chapter, run, tasks_in  # noqa: E402
import continuity  # noqa: E402
import qa_check  # noqa: E402
import submit_pack  # noqa: E402
import thrills  # noqa: E402
import webnovel  # noqa: E402
from story_text import story  # noqa: E402


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), *map(str, args)], capture_output=True, text=True)


def wrap(kind="windfall", size="small", hook="physical", opened=(), paid=(), pressed=(), before="broke", after="paid"):
    return {"payoff": {"type": kind, "size": size, "what": "money lands"}, "hook": {"type": hook, "question": "who?"},
            "change": {"before": before, "after": after},
            "expectations": {"opened": [{"what": w, "type": "truth", "by": by} for w, by in opened], "paid": list(paid), "pressed": list(pressed)}}


class Ledger(unittest.TestCase):
    def setUp(self):
        self.data = {"expectations": [], "chapters": []}

    def feed(self, *wraps):
        for n, w in enumerate(wraps, 1):
            thrills.update(self.data, n, w)

    def tips(self, n):
        return "\n".join(thrills.review(self.data, n)["tips"])

    def test_opened_pressed_paid(self):
        self.feed(wrap(opened=[("who wrote the ticket", 4), ("will Dale pay", None)]), wrap(pressed=["E1"]), wrap(paid=["E1", "E99"]))
        first, second = self.data["expectations"]
        self.assertEqual((first["planted"], first["pressed"], first["paid"], first["by"]), (1, [2], 3, 4))
        self.assertEqual(second["by"], 1 + thrills.DEFAULT_WAIT)
        self.assertEqual([e["id"] for e in thrills.open_items(self.data)], ["E2"])

    def test_writing_a_chapter_again_counts_once(self):
        self.feed(wrap(opened=[("who", 5)]), wrap(paid=["E1"], opened=[("where", 9)]))
        thrills.update(self.data, 2, wrap(opened=[("when", 9)]))
        self.assertEqual([c["n"] for c in self.data["chapters"]], [1, 2])
        self.assertEqual([(e["what"], e["paid"]) for e in self.data["expectations"]], [("who", None), ("when", None)])

    def test_the_file_survives_a_round_trip(self):
        self.feed(wrap(opened=[("who | what", 5)], before="nine dollars"), wrap("my own type", "big", "emotional", pressed=["E1"]))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "tracking/thrills.md")
            thrills.save(p, self.data)
            again = thrills.load(p)
            self.assertIn("| 1 | 到账 | 小 |", p.read_text(encoding="utf-8"))
        self.assertEqual(again["chapters"], self.data["chapters"])
        self.assertEqual(again["expectations"][0]["what"], "who ／ what")
        self.assertEqual(again["expectations"][0]["pressed"], [2])

    def test_reminders(self):
        self.feed(*[wrap(size="none", before="same", after="same")] * 3)
        self.assertIn("已经连着 3 章没有兑现爽点", self.tips(4))
        self.assertIn("最近 3 章结尾都是“动作”类", self.tips(4))
        self.assertIn("章前后局面没变", self.tips(4))
        self.assertIn("要埋一个新的期待", self.tips(4))
        self.setUp()
        self.feed(wrap(opened=[("who", 2)]), wrap(), wrap())
        self.assertIn("最近 3 章都是“到账”", self.tips(4))
        self.assertIn("E1（who）最晚该在第 2 章兑现，已经超了 2 章", self.tips(4))

    def test_what_is_blocked_and_what_comes_next(self):
        self.feed(wrap(opened=[("late", 9), ("soon", 3)]), wrap())
        self.assertEqual(thrills.blocked_types(self.data, 3), ("windfall", "physical"))
        plan = thrills.schedule(self.data, 3)
        self.assertEqual([(s["chapter"], s["do"], s["what"]) for s in plan[:3]], [(3, "pay", "soon"), (4, "press", "late"), (5, "pay", "late")])
        self.assertEqual(plan[-1]["do"], "plant")

    def test_command(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("| 编号 | 读者在等什么 |", cli("thrills", d, "--template").stdout)
            Path(d, "chapters").mkdir()
            self.assertIn("爽点台账还是空的", cli("thrills", d).stdout)
            self.feed(wrap(opened=[("who", 4)]))
            thrills.save(Path(d, "tracking/thrills.md"), self.data)
            self.assertIn("E1 who（第 1 章埋下", cli("thrills", d).stdout)
            self.assertEqual(json.loads(cli("thrills", d, "--json").stdout)["next_chapter"], 2)


class NewChecks(unittest.TestCase):
    """Hints for the author. None of them may fail a chapter."""

    def hits(self, extra, key):
        r = qa_check.check(f"# Chapter 1: Rent\n\n{extra}\n\n" + story(7, 1300))
        self.assertTrue(r["pass"], key)
        return r["issues"][key]

    def test_body_reactions_only_as_a_habit(self):
        one = "His stomach dropped."
        many = "His stomach dropped. Her chest tightened. His jaw clenched. A chill ran down his back. She let out a breath. His knuckles went white. His throat closed."
        self.assertFalse(self.hits(one, "body_reactions"))
        self.assertGreaterEqual(len(self.hits(many, "body_reactions")), 5)

    def test_smells(self):
        text = "\n\n".join(["He sold the van."] * 1 + ["The scent of rain came in.", "It reeked of oil.", "There was a whiff of smoke."])
        self.assertEqual(len([m for _, m in self.hits(text, "smell_imagery") if m.lower() in ("scent", "reeked", "whiff")]), 3)

    def test_the_narrator_explains(self):
        self.assertTrue(self.hits("Maybe that was the point. It was never about the money.", "explains_theme"))
        self.assertFalse(self.hits('"It was never about the money," Dale said.', "explains_theme"), "a character may say it")

    def test_dialogue(self):
        self.assertTrue(self.hits('"As you know, the system pays ten to one," Ravi said.', "recites_setting"))
        self.assertFalse(self.hits("As you know, rent is due on Friday.", "recites_setting"))
        talk = "\n\n".join(f'"Listen, Felix, {w}." Then Felix left with Felix Junior and Felix.' for w in ("sit down", "eat", "wait here", "call her", "go home", "lock up"))
        r = qa_check.check("# Chapter 1: Rent\n\n" + talk)
        self.assertGreaterEqual(len(r["issues"]["names_in_dialogue"]), 5)

    def test_phrases_that_come_back_every_chapter(self):
        texts = [(n, f"He set the kettle down {n} times. Owen rubbed the scar on his thumb. Then he left.") for n in range(1, 5)]
        found = qa_check.overused_phrases(texts)
        self.assertTrue(any("scar on his thumb" in p for p, _, _ in found), found)
        self.assertFalse(qa_check.overused_phrases(texts[:2]), "two chapters are not a habit")


PITCH = {
    "Title candidates": "Refund King",
    "Tags": "system, urban, wealth, face-slapping, mechanic",
    "Synopsis": ("Owen Cole has nine dollars, a frozen paycheck and four days before the landlord changes the locks. Then he buys a stranger a bowl of soup, "
                 "and ten times the price lands in his account. ") + "Every kind thing he pays for comes back tenfold, but only when somebody else gets the benefit, and the count is watched. " * 7
                 + "Who set the rules, and what happens on the day Owen has nobody left to spend it on?",
    "Logline": "A fired boat mechanic gets paid back tenfold for whatever he does for other people and has to learn who is counting.",
    "World Background": "Present-day city. The refund pays ten times what Owen spends on others, never on himself, and stops at midnight.",
    "Main Characters": "- **Owen Cole** - a fired boat mechanic who wants the rent paid; too proud to ask for help\n- **Tess Novak** - his half-sister, a ferry deckhand who hides her bills\n"
                       "- **Dale Mercer** - the manager who froze his pay and notices the money first",
    "Story Outline": "Owen loses his job and finds the refund on the same morning. He pays Tess's clinic bill and wins the first round against Dale. " * 6
                     + "In the last arc he meets the second user, learns that the count is a debt, and gives the refund up to clear Tess's name.",
    "Wow Factor": "The lead can only get rich by being useful to somebody else, so every win changes a relationship.",
    "Cover prompt": "3:4 book cover, a mechanic in the rain holding a glowing receipt, dark blue, empty space on top, no text",
}


def pitch_text(**changes):
    return "# Pitch Pack: Refund King\n\n" + "\n\n".join(f"## {k}\n{v}" for k, v in {**PITCH, **changes}.items()) + "\n"


class Submission(Book):
    def setUp(self):
        super().setUp()
        for n in (1, 2, 3):
            (self.book / f"chapters/ch{n}.md").write_text(chapter(n), encoding="utf-8")

    def pack(self, text=None):
        if text:
            (self.book / "pitch-pack.md").write_text(text, encoding="utf-8")
        return cli("submit", self.book).stdout

    def test_an_empty_form_says_what_to_write(self):
        out = self.pack()
        self.assertIn("STATE: WAIT", out)
        for k in ("synopsis", "logline", "people", "outline", "wow", "cover", "tags"):
            self.assertIn(f"  - {k}: empty", out)
        self.assertFalse((self.book / "submission").exists())

    def test_a_finished_pack(self):
        out = self.pack(pitch_text())
        self.assertIn("STATE: DONE", out, out)
        self.assertIn("没有上传任何东西", out)
        texts = sorted((self.book / "submission/正文").glob("*.txt"))
        self.assertEqual([t.name[:3] for t in texts], ["001", "002", "003"])
        self.assertNotIn("#", texts[0].read_text(encoding="utf-8").splitlines()[0])
        form, check = self.read("submission/建书和申请表.md"), self.read("submission/清单.md")
        self.assertNotIn("**Owen Cole**", form, "the form shows Markdown marks as they are")
        self.assertIn("Owen Cole", form)
        self.assertIn("Logline: A fired boat mechanic", form)
        self.assertRegex(check, r"3 章，[\d,]+ 词")
        self.assertIn("几乎全由 AI 生成、很少人工修改的书不予签约", check)
        self.assertIn("前三章还没有让新读者试读过", check)

        (self.book / "chapters/ch3.md").unlink()
        self.pack()
        self.assertEqual(len(list((self.book / "submission/正文").glob("*.txt"))), 2, "a chapter that is gone must leave the pack too")

    def test_rules_of_the_form(self):
        def said(**changes):
            return self.pack(pitch_text(**changes))
        self.assertIn("characters now", said(Synopsis="Too short."))
        self.assertIn('opens with "In a world"', said(Synopsis="In a world of refunds, " + PITCH["Synopsis"]))
        self.assertIn("empty praise: thrilling", said(Synopsis=PITCH["Synopsis"][:1100] + " A thrilling ride."))
        self.assertIn("uses MC instead of a name", said(Logline="The MC gets rich."))
        self.assertIn("5 people", said(**{"Main Characters": "\n".join(f"- **{n} Cole** - a mechanic" for n in ("Owen", "Tess", "Dale", "Ravi", "Omar"))}))
        self.assertIn("contains dialogue", said(**{"Story Outline": PITCH["Story Outline"] + ' "You will never see that money," Dale says.'}))
        self.assertIn("repeats the synopsis", said(**{"Story Outline": PITCH["Synopsis"]}))
        self.assertIn("has Chinese characters in it", said(Tags="系统, urban"))
        self.assertIn("share one box", said(**{"World Background": "The refund stops at midnight and starts again. " * 80}))
        self.assertFalse((self.book / "submission").exists())

    def test_a_broken_chapter_stops_it(self):
        p = self.book / "chapters/ch2.md"
        p.write_text(p.read_text(encoding="utf-8") + "\n他走了。\n", encoding="utf-8")
        out = self.pack(pitch_text())
        self.assertIn("Ch.2: Chinese characters", out)
        self.assertIn("--chapter 2", out)
        p.unlink()
        self.assertIn("Ch.2: this chapter is missing", self.pack())

    def test_until_words_and_submit_in_one_go(self):
        (self.book / "pitch-pack.md").write_text(pitch_text(), encoding="utf-8")
        _, text = run(self.book, Agents(clean=True), "--until-words", "5000", "--submit")
        self.assertEqual(sorted(f.name for f in (self.book / "chapters").glob("ch*.md")), ["ch1.md", "ch2.md", "ch3.md", "ch4.md"])
        self.assertIn("投稿包做好了", text)
        self.assertTrue((self.book / "submission/清单.md").is_file())

    def test_title_from_the_form_when_the_book_has_a_chinese_name(self):
        for line, want in (("1. **Refund King** (92/100)", "Refund King"), ("- Refund King - 9", "Refund King"), ("Refund King", "Refund King")):
            self.assertEqual(submit_pack.book_title({"title": "返现之王"}, {"title": line}), want)


class Menu(Book):
    def test_two_starts_and_then_continues_the_loop(self):
        out = cli("menu", self.book, "--choice", "2").stdout
        self.assertRegex(out, r"(?s)Interactive Feature Menu.*step 1/7 plan", "the menu comes before what it started")
        Agents().do(tasks_in(out)[0])
        self.assertIn("step 2/7 draft", cli("menu", self.book, "--choice", "2").stdout)

    def test_every_command_is_listed(self):
        out = cli("--help").stdout
        for c in webnovel.OWN_SCRIPT:
            self.assertRegex(out, rf"(?m)^\s+{c}\s")
        self.assertIn("[2] Auto-Write the Next Chapter", cli("menu", self.book, "--list").stdout)

    def test_contract_lists_reasons_and_gives_no_verdict(self):
        for n in (1, 2, 3):
            (self.book / f"chapters/ch{n}.md").write_text(chapter(n), encoding="utf-8")
        out = cli("contract", self.book)
        text = self.read("contract_audit.md") if (self.book / "contract_audit.md").is_file() else out.stdout
        for want in ("Suspected AI", "12,000", "Not a verdict", "Golden Three Chapters", "webnovel.py submit"):
            self.assertIn(want, text)
        self.assertNotRegex(text, r"(?i)offer letter|\bsign(?:ed)?: yes|/100\s*->|total score|100-pt")


class CutOff(Book):
    def last_step(self, **options):
        """Run one chapter and return (state just before the last call, folder with that state)."""
        (self.book / "chapters/ch1.md").write_text(chapter(1), encoding="utf-8")
        agents, keep = Agents(**options), Path(self.tmp.name, "before")
        text, _ = call(self.book, "--chapter", "1")
        for _ in range(30):
            for t in tasks_in(text):
                agents.do(t)
            shutil.rmtree(keep, ignore_errors=True)
            shutil.copytree(self.book / "_auto", keep)
            text, _ = call(self.book)
            if "STATE: DONE" in text:
                return keep
        raise AssertionError(text)

    def test_the_last_step_can_be_repeated(self):
        """The computer may stop after the new text went into the book and before the state was saved."""
        keep = self.last_step()
        watch = ("chapters/ch1.md", "tracking/thrills.md", "tracking/auto-notes.md", "_auto/ch001/report.md")
        first = {f: self.read(f) for f in watch}
        backups = sorted((self.book / "chapters/_old").glob("*"))
        self.assertEqual(len(backups), 1)
        original = backups[0].read_text(encoding="utf-8")
        self.assertEqual(original, chapter(1))
        state = json.loads((keep / "ch001/run.json").read_text(encoding="utf-8"))
        state["backup"] = str(backups[0])
        (keep / "ch001/run.json").write_text(json.dumps(state), encoding="utf-8")
        shutil.rmtree(self.book / "_auto")
        shutil.copytree(keep, self.book / "_auto")
        self.assertIn("STATE: DONE", call(self.book)[0])
        self.assertEqual({f: self.read(f) for f in watch}, first)
        self.assertEqual(sorted((self.book / "chapters/_old").glob("*")), backups)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), original)


LAYOUT = """# Chapter 1: The Panel

{one}

***

[Spent: $20.00. Source: own money.]
[Tier: Low Tide (10x). Pending: $200.00.]

## Later that night

> Rent is due Friday.

{two}

---

- one kettle
- one ladder

He read it twice.  
He folded it.

{three}
"""


class Layout(Book):
    """Scene breaks, panels, headings inside a chapter and lists belong to the author. A revision must not lose them."""

    def chapter_text(self):
        a, b, c = (story(s, 450).strip() for s in (31, 32, 33))
        return LAYOUT.format(one=a, two=b, three=c + "\n\nWho was the other one?")

    def test_nothing_is_lost_in_a_revision(self):
        before = self.chapter_text()
        (self.book / "chapters/ch1.md").write_text(before, encoding="utf-8")
        steps, _ = run(self.book, Agents(), "--chapter", "1")
        self.assertIn("compare", steps)
        after = self.read("chapters/ch1.md")
        self.assertIn("did not give it back", after)
        for kept in ("# Chapter 1: The Panel\n", "\n***\n", "[Spent: $20.00. Source: own money.]\n[Tier: Low Tide", "\n## Later that night\n", "\n> Rent is due Friday.\n",
                     "\n---\n", "\n- one kettle\n- one ladder\n", "He read it twice.  \nHe folded it."):
            self.assertIn(kept, before)
            self.assertIn(kept, after)
        shown = self.read("_auto/ch001/reader_copy.md")
        self.assertRegex(shown, r"(?s)Chapter 1: The Panel.*\n\* \* \*\n.*\nLater that night\n")

    def test_every_text_comes_back_as_it_was(self):
        for text in (self.chapter_text(), "No heading here.\n\nSecond.\n", "<!-- draft 3 -->\n\n# Chapter 4: Late\n\nOne.\n\nTwo.\n", "# Only a heading\n"):
            self.assertEqual(aw.join(*aw.split_heading(text)).split(), text.split())

    def test_words_above_the_heading_of_a_draft(self):
        a = Agents(draft=lambda t: "<!-- first try -->\n\n" + chapter(1))
        run(self.book, a)
        text = self.read("chapters/ch1.md")
        self.assertTrue(text.startswith("# Chapter 1: Ten Times the Rent 1\n"))
        self.assertEqual(text.count("# Chapter 1"), 1)

    def test_export_for_inkstone(self):
        out = submit_pack.format_inkstone.fmt(self.chapter_text())
        self.assertTrue(out.startswith("Chapter 1: The Panel\n\n"))
        self.assertEqual(out.count("\n\n* * *\n\n"), 2, "without a mark two scenes run together")
        for line in ("Later that night", "Rent is due Friday.", "- one kettle", "- one ladder", "He read it twice.", "He folded it.", "[Spent: $20.00. Source: own money.]"):
            self.assertIn(f"\n\n{line}\n\n", out)
        self.assertNotIn("#", out)
        self.assertEqual(submit_pack.format_inkstone.fmt("# One\n\n***\n\nHe ran.\n\n***\n"), "One\n\nHe ran.\n")


class WhichChapter(Book):
    def test_numbers_in_file_names(self):
        for name, n in (("ch12", 12), ("Chapter 7 - 3 Coins", 7), ("vol1_ch12", 12), ("v2c08", 8), ("卷二 第12章 3个人", 12), ("第十二章 开局3", 12), ("012 The Rent", 12), ("notes", None)):
            self.assertEqual(aw.align_check.chapter_no(Path(name + ".md")), n, name)

    def test_loose_files_do_not_count(self):
        for name in ("ch1.md", "ch2.md", "ch2.txt", "cover notes.md"):
            (self.book / "chapters" / name).write_text(chapter(1 if "1" in name else 2), encoding="utf-8")
        self.assertEqual({n: f.name for n, f in aw.numbered_files(webnovel.resolve_project(self.book)).items()}, {1: "ch1.md", 2: "ch2.md"})

    def test_two_files_for_one_chapter_stop_everything(self):
        for name in ("ch1.md", "ch1 new version.md"):
            (self.book / "chapters" / name).write_text(chapter(1), encoding="utf-8")
        text, code = call(self.book, "--chapter", "1")
        self.assertEqual(code, 1)
        self.assertIn("第 1 章有 2 份文件", text)
        self.assertIn("STATE: BLOCKED", text)
        self.assertIn("two files have this number", cli("submit", self.book).stdout)
        (self.book / "chapters/_old").mkdir()
        (self.book / "chapters/ch1.md").rename(self.book / "chapters/_old/ch1.md")
        self.assertIn("STATE: WAIT", call(self.book, "--chapter", "1")[0])


class AuthorAtWork(Book):
    """The author may touch the same chapter while the agents are busy with it."""

    def until_close(self, *args):
        agents = Agents()
        text, _ = call(self.book, *args)
        while "step 7/7 close" not in text:
            for t in tasks_in(text):
                agents.do(t)
            text, _ = call(self.book)
        for t in tasks_in(text):
            agents.do(t)

    def test_a_chapter_edited_meanwhile_is_not_overwritten(self):
        f = self.book / "chapters/ch1.md"
        f.write_text(chapter(1), encoding="utf-8")
        self.until_close("--chapter", "1")
        mine = chapter(1) + "\nMy own new last line.\n"
        f.write_text(mine, encoding="utf-8")
        for _ in range(2):
            text, code = call(self.book)
            self.assertEqual((code, f.read_text(encoding="utf-8")), (1, mine))
            self.assertIn("书里的 ch1.md 在这期间被改过", text)
            self.assertIn("STATE: BLOCKED", text)
        f.write_text(self.read("_auto/ch001/final.md"), encoding="utf-8")
        self.assertIn("STATE: DONE", call(self.book)[0])

    def test_a_chapter_written_by_hand_meanwhile(self):
        self.until_close()
        f = self.book / "chapters/ch1 mine.md"
        f.write_text("# Chapter 1: Mine\n\nI wrote this.\n", encoding="utf-8")
        self.assertIn("STATE: BLOCKED", call(self.book)[0])
        self.assertEqual([x.name for x in (self.book / "chapters").glob("*.md")], ["ch1 mine.md"])

    def test_writing_again_under_a_new_title_leaves_one_file(self):
        old = self.book / "chapters/01_An_Old_Title.md"
        old.write_text(chapter(1, seed=5), encoding="utf-8")
        run(self.book, Agents(clean=True), "--chapter", "1", "--rewrite")
        self.assertEqual([x.name for x in (self.book / "chapters").glob("*.md")], ["01_Ten_Times_the_Rent_1.md"])
        self.assertEqual([x.read_text(encoding="utf-8") for x in (self.book / "chapters/_old").glob("01_An_Old_Title_*.md")], [chapter(1, seed=5)])


class Helpers(unittest.TestCase):
    def test_only_the_changed_sentences_are_shown(self):
        self.assertEqual(aw.changed_part("He sat. He ate. He left.", "He sat. He slept. He left."), ("He ate.", "He slept."))
        self.assertEqual(aw.changed_part('"Sit," she said. He sat.', '"Sit," she said.'), ("He sat.", ""))
        self.assertEqual(aw.changed_part("One line.", "One line."), ("", ""))

    def test_hints_from_the_task_sheet_are_not_shown(self):
        self.assertEqual(aw.text_of("中文一句：欧文拿到了房租"), "欧文拿到了房租")
        self.assertEqual(aw.text_of("  中文两句: 他走了。\n门开着。"), "他走了。 门开着。")
        self.assertEqual(aw.text_of("中文名还没定"), "中文名还没定")
        self.assertEqual([aw.text_of(x) for x in (None, [], {})], ["", "", ""])

    def test_empty_templates_are_not_content(self):
        self.assertFalse(continuity.has_content("| 章 | 金额 |\n|---|---|\n"))
        self.assertFalse(continuity.has_content("| 章 | 金额 |\n|---|---|\n|  |  |\n"))
        self.assertTrue(continuity.has_content("| 章 | 金额 |\n|---|---|\n| 1 | $9 |\n"))
        self.assertTrue(continuity.has_content("Owen has nine dollars."))

    def test_point_of_view(self):
        self.assertEqual(webnovel.point_of_view({"narrator": "Owen"}), "first person, told by Owen")
        for unset in (None, "Narrator (I)"):
            self.assertTrue(webnovel.point_of_view({"narrator": unset}).startswith("not set"))


class Documents(unittest.TestCase):
    LINK = re.compile(r"\]\((?!https?:|#|mailto:)([^)\s#]+)(?:#[^)]*)?\)")

    def text(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_links(self):
        files = [ROOT / "SKILL.md", ROOT / "README.md", ROOT / "README.en.md", *(ROOT / "references").glob("*.md")]
        broken = [f"{f.name}: {m}" for f in files for m in self.LINK.findall(f.read_text(encoding="utf-8")) if not (f.parent / m).exists()]
        self.assertEqual(broken, [])

    def test_everything_is_reachable(self):
        skill, readme = self.text("SKILL.md"), self.text("README.md")
        for f in (ROOT / "references").glob("*.md"):
            self.assertIn(f"references/{f.name}", skill)
            self.assertIn(f"── {f.name}", readme)
        for f in (ROOT / "scripts").glob("*.py"):
            self.assertIn(f"── {f.name}", readme)

    def test_commands_in_the_guides_exist(self):
        known = set(re.findall(r'"([a-z0-9]+)"', re.search(r"known_cmds = \{(.+?)\}", self.text("scripts/webnovel.py")).group(1))) | set(webnovel.OWN_SCRIPT)
        for rel in ("SKILL.md", "README.md", "README.en.md", *(f"references/{f.name}" for f in (ROOT / "references").glob("*.md"))):
            used = set(re.findall(r"webnovel\.py ([a-z][a-z0-9]+)\b", self.text(rel)))
            self.assertLessEqual(used, known, rel)
        options = set(re.findall(r'add_argument\("(--[a-z-]+)"', self.text("scripts/auto_write.py")))
        for rel in ("SKILL.md", "README.md", "README.en.md", "references/auto-write.md"):
            for line in re.findall(r"webnovel\.py auto [^\n`]+", self.text(rel)):
                self.assertLessEqual(set(re.findall(r"(--[a-z-]+)", line)), options, line)

    def test_nothing_promises_a_verdict_or_a_missing_rule(self):
        for f in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
            text = f.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"没查到.{0,20}公开条款|模拟 ?OFFER|OFFER LETTER", f.name)
        self.assertIn("969358232751636480", self.text("references/official-rules.md"))

    def test_skill_file_stays_short(self):
        skill = self.text("SKILL.md")
        self.assertLess(len(skill.splitlines()), 200)
        head = re.search(r"^description: >-\n((?:  .*\n)+)", skill, re.M).group(1)
        self.assertLess(len(" ".join(x.strip() for x in head.splitlines())), 1024)


if __name__ == "__main__":
    unittest.main()
