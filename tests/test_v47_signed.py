"""Tests for v4.7: what to do after the contract. The book is invented."""

import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import signed  # noqa: E402
from auto_agents import Book  # noqa: E402

D = dt.date


def said(**more):
    return {"signed": "2026-12-29", "premium": None, "paywall": None, "tiers": [], "published": 20, "per_day": 1, **more}


def words(n, each=1600):
    return {i: each for i in range(1, n + 1)}


class Dates(unittest.TestCase):
    def test_the_example_on_the_official_page(self):
        self.assertEqual(signed.money_days(D(2026, 3, 15)), (D(2026, 4, 1), D(2026, 7, 31), D(2026, 6, 30)))
        self.assertEqual(signed.money_days(D(2026, 11, 30))[:2], (D(2026, 12, 1), D(2027, 3, 31)))

    def test_stages(self):
        p = D(2026, 11, 20)
        for today, name in ((D(2026, 11, 1), "waiting"), (p, "first"), (D(2026, 12, 1), "guarantee"), (D(2027, 3, 31), "guarantee"), (D(2027, 4, 1), "classic")):
            self.assertEqual(signed.stage(p, today)[0], name)
        self.assertEqual(signed.stage(None, p)[0], "signed")


class Page(unittest.TestCase):
    today = D(2026, 12, 10)

    def page(self, s, w, **more):
        return signed.page("Rent", s, w, more.pop("today", self.today), **more)

    def test_signed_and_not_locked_yet(self):
        text = self.page(said(tiers=[2, 10], paywall=31), words(30))
        for x in ("别停更", "至少要有 17 章存稿", "还差 7 章", "第 31 章还没写", "重读第 30 章的结尾"):
            self.assertIn(x, text)
        self.assertNotIn("## 日子", text)
        self.assertIn("加 `--published N`", self.page(said(published=None), words(30)))

    def test_the_pace_before_the_day(self):
        text = self.page(said(tiers=[10], paywall=25, premium=D(2026, 12, 17)), words(30))
        self.assertIn("平均每天要写 2.0 章", text)

    def test_a_guarantee_month(self):
        s = said(premium=D(2026, 11, 20))
        rows = {n: {"published": D(2026, 12, n - 10)} for n in range(11, 20) if n != 14}
        text = self.page(s, {**words(25), 13: 900}, data={"rows": rows, "report": {"chapter": None, "day": None}})
        self.assertIn("保底第 1 个月", text)
        self.assertIn("12/3（900 词）、12/4（0 词）", text)
        self.assertNotIn("12/5", text)
        self.assertIn("到月底还有 22 天（含今天），要 33,000 词，存稿只有 8,000 词", text)
        self.assertIn("还没有数据", text)

    def test_an_old_table_does_not_make_missed_days(self):
        rows = {n: {"published": D(2026, 12, n)} for n in range(1, 5)}
        text = self.page(said(premium=D(2026, 11, 20)), words(60), data={"rows": rows, "report": {"chapter": None, "day": None}})
        self.assertNotIn("没发满", text)

    def test_the_end_of_the_month_closes_the_tiers(self):
        s = said(premium=D(2026, 11, 20))
        self.assertIn("赶在 2026-12-28 之前", self.page(s, words(60), today=D(2026, 12, 28)))
        self.assertIn("多半改不了", self.page(s, words(60), today=D(2026, 12, 29)))
        self.assertNotIn("特权档位，赶在", self.page(s, words(60)))

    def test_before_the_book_is_locked_only_the_day_itself_matters(self):
        self.assertNotIn("要改下个月的特权档位", self.page(said(premium=D(2027, 1, 14)), words(60), today=D(2026, 12, 29)))
        self.assertIn("换一天", self.page(said(premium=D(2027, 1, 29)), words(60), today=D(2026, 12, 29)))

    def test_mass_release_keeps_a_week(self):
        self.assertEqual(signed.release(12, 3, 1), (True, 9.0, 5))
        self.assertIn("加更 3 章可以", self.page(said(), words(32), extra=3))
        self.assertIn("最多加 1 章", self.page(said(), words(28), extra=3))
        self.assertIn("先把存稿补过 7 天", self.page(said(), words(22), extra=3))

    def test_runs(self):
        self.assertEqual(signed.runs([5, 4, 9, 6]), "4–6、9")


class Command(Book):
    def go(self, *args):
        return "\n".join(signed.command([str(self.book), *args]))

    def chapters(self, n):
        for i in range(1, n + 1):
            (self.book / f"chapters/ch{i:03d}.md").write_text(f"# Chapter {i}: Rent {i}\n\n" + "The bus was late again. " * 320, encoding="utf-8")

    def test_what_was_said_is_kept(self):
        self.chapters(6)
        self.go("--published", "3", "--premium", "2027-01-14", "--paywall", "5", "--tiers", "5，2")
        text = self.go()
        self.assertIn("2027-02-01 到 2027-05-31", text)
        self.assertIn("最大的特权档 5 章", text)
        self.assertEqual(self.read("签约后/计划.md").strip(), text.rsplit("\n存在：", 1)[0].strip())
        self.assertNotIn("## 日子", self.go("--premium", "none"))

    def test_task_sheets(self):
        self.chapters(6)
        f = self.book / "said.txt"
        f.write_text("Ch.3: too slow <<title>>", encoding="utf-8")
        self.assertIn("自己发", self.go("--comments", str(f), "--published", "3"))
        self.assertIn("Count people, not comments", self.read("签约后/评论任务.md"))
        self.go("--notes", "2")
        task = self.read("签约后/作者的话任务.md")
        self.assertIn("ch004.md", task)
        self.assertIn("ch005.md", task)
        self.assertNotIn("ch006.md", task)
        self.assertNotIn("<<", task)

    def test_wrong_input_is_explained(self):
        self.chapters(3)
        for args, want in ((["--premium", "14 Jan"], "2027-01-14"), (["--tiers", "two"], "2,5,10"), (["--published", "9"], "只到第 3 章"), (["--paywall", "0"], "1 以上"),
                           (["--comments", "/nowhere.txt"], "没找到评论"), (["--notes", "2", "--published", "3"], "没有还没发的章节")):
            with self.assertRaisesRegex(ValueError, want):
                self.go(*args)


if __name__ == "__main__":
    unittest.main()
