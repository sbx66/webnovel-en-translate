"""Tests for the holiday mode. Everything is invented."""

import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import season  # noqa: E402
import webnovel  # noqa: E402
from auto_agents import PLAN, Agents, Book, call, chapter, run, tasks_in  # noqa: E402

D = dt.date
TODAY = D(2026, 12, 1)
GOOD = {"date": "Dec 24, the rent was due on the 20th", "drives": "the bank is closed", "without": "he could simply pay", "after": "he owes Tess a gift"}


def with_day(day):
    return lambda text: {**json.loads(json.dumps(PLAN)), "holiday": day}


class Dates(unittest.TestCase):
    def test_known_dates(self):
        want = {"easter": D(2027, 3, 28), "thanksgiving": D(2027, 11, 25), "black_friday": D(2027, 11, 26), "mothers_day": D(2027, 5, 9),
                "memorial_day": D(2027, 5, 31), "us_labor_day": D(2027, 9, 6), "fathers_day": D(2027, 6, 20), "mardi_gras": D(2027, 2, 9),
                "lunar_new_year": D(2027, 2, 6), "mid_autumn": D(2027, 9, 15), "diwali": D(2027, 10, 29), "christmas": D(2027, 12, 25)}
        got = {h["key"]: season.when(h["rule"], 2027) for h in season.HOLIDAYS}
        self.assertEqual({k: got[k] for k in want}, want)

    def test_every_table_covers_ten_years(self):
        for name, t in season.TABLES.items():
            self.assertEqual(sorted(t), list(range(2026, 2036)), name)

    def test_last_weekday_in_december(self):
        self.assertEqual(season.weekday(2026, 12, 3, -1), D(2026, 12, 31))

    def test_nearest_first_and_unknown_last(self):
        rows = season.calendar(D(2026, 12, 25))
        self.assertEqual(rows[0][0]["key"], "christmas")
        days = [d for _, d in rows]
        self.assertEqual([d for d in days if d], sorted(d for d in days if d))
        self.assertIsNone(days[-1])
        self.assertIsNone(season.upcoming(next(h for h in season.HOLIDAYS if h["key"] == "diwali"), D(2040, 1, 1)))

    def test_find(self):
        for want, key in (("圣诞", "christmas"), ("Christmas", "christmas"), ("1", "hanukkah"), ("新年", "new_year"), ("美国劳动节", "us_labor_day")):
            self.assertEqual(season.find(want, TODAY)[0]["key"], key, want)
        for want in ("劳动节", "999", "0", "没有这个节", ""):
            self.assertIsNone(season.find(want, TODAY), want)


class Mode(Book):
    def proj(self):
        return webnovel.resolve_project(self.book)

    def pick(self, name="Christmas", **more):
        holiday, day = season.find(name, TODAY)
        now, notes = season.choose(self.proj(), holiday, day, TODAY, **more)
        season.save(self.proj(), {**season.load(self.proj()), "now": now})
        return now, "\n".join(notes)

    def put(self, count):
        for n in range(1, count + 1):
            (self.book / f"chapters/ch{n}.md").write_text(chapter(n), encoding="utf-8")

    def test_release_date(self):
        self.put(3)
        now, notes = self.pick(published=3)  # 24 days left, one a day: Ch.27 goes live on Dec 25
        self.assertEqual(now["chapters"], [27])
        self.assertEqual(season.live_on(27, TODAY, 3, 1), D(2026, 12, 25))
        self.assertIn("前面还有 23 章", notes)
        self.put(30)
        now, notes = self.pick(published=3)
        self.assertEqual(now["chapters"], [31])
        self.assertIn("晚了 4 天", notes)
        self.assertIn("还不知道你已经发到第几章", self.pick()[1])
        with self.assertRaises(ValueError):
            self.pick(chapter=2)

    def test_a_far_day_is_only_booked(self):
        now, notes = self.pick(published=0)
        text = "\n".join(season.chosen_lines(self.proj(), now, [notes]))
        self.assertIn("现在只是预约", text)
        self.assertNotIn("--chapters", text)
        now, _ = self.pick(chapter=1, published=0)
        self.assertIn("--chapters 1", "\n".join(season.chosen_lines(self.proj(), now, [])))

    def test_slot_and_live_on_agree(self):
        for per_day in (1, 2, 3):
            for left in range(1, 20):
                day = TODAY + dt.timedelta(left)
                self.assertEqual(season.live_on(season.slot(day, TODAY, 5, per_day), TODAY, 5, per_day), day)

    def test_a_holiday_chapter_from_plan_to_report(self):
        self.pick(idea="The clinic closes at noon")
        a = Agents(plan=with_day(GOOD))
        self.assertIn("STATE: DONE", run(self.book, a)[1])
        self.assertIn("The clinic closes at noon", a.tasks["plan"][0][1])
        self.assertIn("the longest night", a.tasks["plan"][0][1])
        self.assertIn("The holiday is Christmas", a.tasks["draft"][0][1])
        self.assertIn("Take the holiday out", a.tasks["story"][0][1])
        for who in ("newreader", "vote", "reader"):
            self.assertFalse(any("holiday" in t.lower() for _, t in a.tasks.get(who, [])), who)
        self.assertIn("节日章：圣诞节（融入主线）", self.read("_auto/ch001/report.md"))
        self.assertIsNone(season.load(self.proj())["now"])
        b = Agents()
        self.assertIn("STATE: DONE", run(self.book, b, "--chapters", 1)[1])
        self.assertNotIn("Holiday", b.tasks["plan"][0][1])

    def test_a_plan_without_the_day_is_sent_back(self):
        self.pick()
        a = Agents()
        text = call(self.book)[0]
        a.do(self.book / "_auto/ch001/1_plan.md")
        text = call(self.book)[0]
        self.assertIn("holiday: write date, drives, without, after", text)

    def test_wrong_time_of_year_stops_and_a_side_story_goes_on(self):
        self.pick()
        call(self.book)
        Agents(plan=with_day({"date": "does not fit: it is July in the story"})).do(self.book / "_auto/ch001/1_plan.md")
        text, code = call(self.book)
        self.assertEqual(code, 1)
        self.assertIn("it is July in the story", text)
        self.pick(level=3)
        call(self.book, "--stop")
        text = call(self.book)[0]
        self.assertIn("still the main plot", text)
        outline = self.book / "outline.md"
        outline.write_text(outline.read_text(encoding="utf-8").replace("### Ch.1\n", "### Ch.1 番外\n"), encoding="utf-8")
        a = Agents(plan=with_day({**GOOD, "date": "outside the calendar"}))
        self.assertIn("STATE: DONE", run(self.book, a)[1])
        self.assertIn("A side story", a.tasks["plan"][0][1])
        b = Agents()
        run(self.book, b, "--chapters", 1)
        self.assertIn("The main story starts here", b.tasks["plan"][0][1])

    def test_choosing_in_the_middle_begins_the_plan_anew(self):
        call(self.book)
        self.pick()
        self.assertTrue(season.begun(self.proj(), 1))
        call(self.book, "--stop")
        self.assertIn("从头做", call(self.book)[0])
        self.assertIn("## Holiday: Christmas", self.read("_auto/ch001/1_plan.md"))

    def test_chosen_too_late_it_waits_for_the_next_chapter(self):
        for asked in (1, 3):  # while the plan is made, while the chapter is reviewed
            with self.subTest(asked=asked):
                self.tearDown()
                self.setUp()
                a = Agents()
                for _ in range(asked - 1):
                    for t in tasks_in(call(self.book)[0]):
                        a.do(t)
                call(self.book)
                self.pick()
                text = run(self.book, a)[1]
                self.assertIn("STATE: DONE", text)
                self.assertIn("顺延到第 2 章", text)
                self.assertNotIn("节日章：", self.read("_auto/ch001/report.md"))
                self.assertEqual(season.load(self.proj())["now"]["chapters"], [2])

    def test_a_chapter_written_by_hand_ends_the_mode(self):
        self.pick()
        self.put(1)
        self.assertIn("季节模式已关闭", call(self.book, "--chapters", 1)[0])
        self.assertIsNone(season.load(self.proj())["now"])

    def test_on_the_day_itself(self):
        holiday, _ = season.find("Christmas", TODAY)
        day = D(2026, 12, 25)
        self.assertIn("节日就是今天", season.choose(self.proj(), holiday, day, day, published=0)[1][0])

    def test_a_broken_record_is_explained(self):
        season.save(self.proj(), {})
        season.path(self.proj()).write_text("{bad", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "重新选一次节日"):
            season.load(self.proj())

    def test_holidays_are_not_people_and_dont_is_not_a_don(self):
        import bible_check
        import title_check
        self.assertEqual(bible_check.check("", [("a", "By Christmas or Christmas or Christmas.")])["unrecorded_names"], [])
        self.assertEqual(title_check.score_book_title("Don't Look at Me", "FL")["parts"]["genre_hook"], 10)
        self.assertEqual(title_check.score_book_title("Married to the Don", "FL")["parts"]["genre_hook"], 30)

    def test_two_chapters(self):
        self.pick(count=2)
        self.assertTrue(season.finish(self.proj(), 1))
        self.assertTrue(season.active(self.proj(), 2))
        season.finish(self.proj(), 2)
        self.assertIsNone(season.load(self.proj())["now"])

    def test_reminder_once(self):
        self.assertEqual(season.reminder(self.proj(), D(2026, 12, 10)), [])
        first = season.reminder(self.proj(), D(2026, 12, 11))
        self.assertEqual(len(first), 1)
        self.assertIn("还有 14 天就是圣诞节", first[0])
        self.assertEqual(season.reminder(self.proj(), D(2026, 12, 12)), [])
        self.assertIn("跨年夜", season.reminder(self.proj(), D(2026, 12, 20))[0])

    def test_command_line(self):
        import subprocess

        def cli(*args):
            r = subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), "season", str(self.book), *args], capture_output=True, text=True, encoding="utf-8")
            return r.returncode, r.stdout + r.stderr
        self.assertIn("| 1 |", cli()[1])
        self.assertEqual(cli("--idea", "x")[0], 2)
        self.assertEqual(cli("--pick", "劳动节")[0], 2)
        self.assertIn("three different ideas", cli("--pick", "Halloween", "--level", "1")[1])
        code, out = cli("--idea", "The mask stays on")
        self.assertEqual(code, 0)
        self.assertIn("第 1 档“点缀”", out)
        self.assertIn("The mask stays on", out)
        self.assertIn("开山节", cli("--custom", "开山节")[1])
        self.assertIn("已关闭", cli("--off")[1])
        cfg = self.book / "book_config.json"
        cfg.write_text(cfg.read_text(encoding="utf-8").replace('"original"', '"translate"'), encoding="utf-8")
        self.assertEqual(cli("--pick", "Christmas")[0], 2)


if __name__ == "__main__":
    unittest.main()
