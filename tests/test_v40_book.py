"""Tests for v4.0: several chapters, existing books, Chinese folder names, translation. Everything is invented."""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_agents import PLAN, Agents, Book, aw, call, chapter, make_book, run, tasks_in  # noqa: E402
import thrills  # noqa: E402


class ManyChapters(Book):
    def test_goals(self):
        steps, text = run(self.book, Agents(), "--chapters", "2")
        self.assertEqual(steps.count("plan"), 2)
        self.assertIn("第 1、2 章", text)
        again = call(self.book)[0]
        self.assertIn("STATE: DONE", again)
        self.assertNotIn("step 1/7", again, "running it once more must not start another chapter")
        self.assertFalse((self.book / "_auto/ch003").exists())
        steps, _ = run(self.book, Agents(clean=True), "--until-words", "3500")
        self.assertEqual(steps.count("plan"), 1)
        self.assertTrue((self.book / "chapters/ch3.md").exists())

    def test_an_unfinished_run_comes_first(self):
        call(self.book, "--chapters", "2")
        text, code = call(self.book, "--chapters", "5")
        self.assertEqual(code, 1)
        self.assertIn("还有没做完的", text)
        self.assertEqual(call(self.book, "--chapters", "2")[1], 0, "repeating the same goal is fine")
        call(self.book, "--stop")
        self.assertEqual(call(self.book, "--chapters", "5")[1], 0)

    def test_the_third_same_ending_is_refused(self):
        run(self.book, Agents(close=lambda t: {**Agents().close(t), "hook": {"type": "narrative", "question": "谁", "quote": "Who was the other one?"}}), "--chapters", "2")
        a = Agents(plan=lambda t: PLAN)
        for t in tasks_in(call(self.book, "--chapters", "1")[0]):
            a.do(t)
        self.assertIn("a narrative ending would be the third in a row", call(self.book)[0])

    def test_an_overdue_promise_has_to_be_faced(self):
        run(self.book, Agents(clean=True))
        p = self.book / "tracking/thrills.md"
        p.write_text(re.sub(r"\| 5 \|$", "| 1 |", p.read_text(encoding="utf-8"), flags=re.M), encoding="utf-8")
        a = Agents()
        for t in tasks_in(call(self.book, "--chapters", "1")[0]):
            a.do(t)
        self.assertIn("E1 (另一个用户是谁1) is overdue", call(self.book)[0])


class ExistingChapters(Book):
    def put(self, *numbers):
        for n in numbers:
            (self.book / f"chapters/ch{n}.md").write_text(chapter(n), encoding="utf-8")

    def test_reviewing_keeps_a_backup(self):
        self.put(1, 2)
        before = self.read("chapters/ch1.md")
        steps, _ = run(self.book, Agents(), "--chapter", "1")
        self.assertEqual(steps[0], "review")
        self.assertNotEqual(self.read("chapters/ch1.md"), before)
        backup = list((self.book / "chapters/_old").glob("ch1_*.md"))
        self.assertEqual([b.read_text(encoding="utf-8") for b in backup], [before])
        self.assertIn("旧稿备份", self.read("_auto/ch001/report.md"))

    def test_a_chapter_without_problems_is_not_touched(self):
        self.put(1)
        f = self.book / "chapters/ch1.md"
        f.write_text(f.read_text(encoding="utf-8") + "\n\n", encoding="utf-8")
        before = f.read_bytes()
        run(self.book, Agents(clean=True), "--chapter", "1")
        self.assertEqual(f.read_bytes(), before)
        self.assertFalse((self.book / "chapters/_old").exists())

    def test_the_author_decides_by_number(self):
        run(self.book, Agents())
        report = self.read("_auto/ch001/report.md")
        self.assertRegex(report, r"1\. 剧情：结尾和开头一样[\s\S]*2\. 读者：不像人话")
        steps, _ = run(self.book, Agents(), "--chapter", "1", "--fix", "2", "--ask", "Make Dale meaner")
        self.assertEqual(steps, ["revise", "close", "STATE: DONE"], "no vote on what the author asked for")
        self.assertIn("Make Dale meaner", self.read("_auto/ch001/round1/revise.md"))
        self.assertIn("1. 剧情：结尾和开头一样", self.read("_auto/ch001/report.md"), "what was not chosen stays open")
        self.assertNotIn("读者：不像人话", self.read("_auto/ch001/report.md"))
        with self.assertRaises(ValueError):
            call(self.book, "--chapter", "1", "--fix", "9")

    def test_an_old_book_gets_a_ledger_first(self):
        self.put(1, 2, 3)
        steps, _ = run(self.book, Agents(clean=True))
        self.assertEqual(steps[:2], ["plan", "plan"])
        self.assertIn("戴尔什么时候倒霉", self.read("_auto/ch004/1_plan.md"))
        self.assertEqual(len(thrills.load(self.book / "tracking/thrills.md")["chapters"]), 4)

    def test_later_chapters_that_still_use_an_old_fact_are_listed(self):
        self.put(1, 2)
        f = self.book / "chapters/ch1.md"
        paras = f.read_text(encoding="utf-8").split("\n\n")
        paras[6] = "Owen signed for $52,300 at the depot counter and kept the pen."
        f.write_text("\n\n".join(paras), encoding="utf-8")
        g = self.book / "chapters/ch2.md"
        g.write_text(g.read_text(encoding="utf-8").replace("\n\n", "\n\nThe $52,300 was still in the drawer when Tess opened it.\n\n", 2), encoding="utf-8")
        run(self.book, Agents(clean=True, revise=lambda t: "=== REPLACE P6 | fixes: I1\nwhy: 金额改了\n---\nOwen signed for $41,000 at the depot counter and kept the pen."),
            "--chapter", "1", "--ask", "Change the sum")
        self.assertIn("还在用“$52,300”", self.read("_auto/ch001/report.md"))


class ChineseFolders(unittest.TestCase):
    def test_names_and_places_follow_the_book(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp).resolve() / "返利"
            (book / "设定/角色").mkdir(parents=True)
            (book / "正文").mkdir()
            (book / "大纲").mkdir()
            (book / "追踪").mkdir()
            (book / "设定/角色/Owen Cole.md").write_text("# Owen Cole\n- 性别：男 he/him\n- 声线: short, dry\n", encoding="utf-8")
            (book / "设定/角色/Tess Novak.md").write_text("# Tess Novak\n- 性别：女 she/her\n", encoding="utf-8")
            for n in (12, 13):
                (book / f"大纲/细纲_第{n:03d}章.md").write_text(f"# 第{n}章细纲\n欧文要在周五之前交上房租，戴尔当着全队的面扣了他的工资，系统到账，戴尔打来电话。\n", encoding="utf-8")
            (book / "正文/第012章_The Kettle.md").write_text(chapter(12).replace("# Chapter 12: Ten Times the Rent 12", "# Chapter 12: The Kettle"), encoding="utf-8")
            (book / "book_config.json").write_text(json.dumps({"title": "Refund King", "mode": "original", "channel": "ML", "words_per_chapter": [1200, 1800]}), encoding="utf-8")
            a = Agents(clean=True)
            run(book, a)
            self.assertTrue((book / "正文/第013章_Ten Times the Rent 13.md").is_file(), sorted(p.name for p in (book / "正文").iterdir()))
            self.assertIn("## 第13章", (book / "追踪/自动写作手记.md").read_text(encoding="utf-8"))
            self.assertTrue((book / "追踪/爽点台账.md").is_file())
            self.assertIn("声线: short, dry", a.tasks["english"][0][1])
            run(book, Agents(), "--chapter", "12")
            self.assertEqual(len(list((book / "正文/_旧版").glob("第012章_The Kettle_*.md"))), 1)

    def test_file_and_heading_styles(self):
        with tempfile.TemporaryDirectory() as tmp:
            for old, head, want_name, want_head in (
                    ("ch9.md", "# Chapter 9: Rain", "ch10.md", "# Chapter 10: Soup"), ("chapter-009-rain-check.md", "# Rain", "chapter-010-Hot-Soup.md", "# Hot Soup"),
                    ("09.md", "# 9. Rain", "10.md", "# 10. Hot Soup"), ("Ch09_Rain_Check.md", "## Chapter 9 - Rain", "Ch10_Hot_Soup.md", "## Chapter 10 - Hot Soup")):
                f = Path(tmp) / old
                f.write_text(head + "\n\nText.\n", encoding="utf-8")
                title = "Soup" if old == "ch9.md" else "Hot Soup"
                self.assertEqual((aw.file_name({9: f}, 10, title), aw.heading_for({9: f}, 10, title)), (want_name, want_head))


class Translating(unittest.TestCase):
    def test_source_goes_to_the_translator_and_the_fact_checker(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = make_book(tmp)
            cfg = json.loads((book / "book_config.json").read_text(encoding="utf-8"))
            (book / "book_config.json").write_text(json.dumps({**cfg, "mode": "translate"}), encoding="utf-8")
            (book / "source_zh").mkdir()
            self.assertIn("the Chinese source of Chapter 1", call(book)[0])
            source = "第1章 房租\n\n欧文数了数，还剩九块钱。" + "戴尔站在车边笑，说工资要到周五才发。全队的人都停下来看着他，没有人说话。" * 45
            (book / "source_zh/ch1.md").write_text(source, encoding="utf-8")
            a = Agents(clean=True, draft=lambda t: chapter(1).replace("\n\n", "\n\nOwen counted what was left. Nine dollars.\n\n", 1))
            steps, _ = run(book, a)
            self.assertEqual(steps[0], "draft", "the source is the plan")
            self.assertEqual(sorted(set(a.log)), ["close", "draft", "english", "facts", "newreader", "reader"])
            self.assertIn("欧文数了数", a.tasks["facts"][0][1])
            self.assertIn("mistranslation", a.tasks["facts"][0][1])
            self.assertNotIn("欧文", a.tasks["newreader"][0][1])


if __name__ == "__main__":
    unittest.main()
