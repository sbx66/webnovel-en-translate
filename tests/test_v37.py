"""Tests for v3.7: author-backend numbers. All figures are invented."""

import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reader_data as rd  # noqa: E402

TODAY = dt.date(2026, 6, 1)


def chapter_table(rates, start=5000, head="章节,读者数"):
    n, lines = start, [head, f"1,{start}"]
    for i, r in enumerate(rates, 2):
        n = round(n * r)
        lines.append(f"{i},{n}")
    return rd.parse_table("\n".join(lines))


def status(t, **kw):
    return {s["from"]: s["status"] for s in rd.chapter_steps(t, TODAY, **kw)["steps"]}


def day_table(cols, rows, start=dt.date(2026, 5, 1)):
    return rd.parse_table("\n".join([",".join(["日期", *cols])] + [
        ",".join(map(str, [start + dt.timedelta(i), *r])) for i, r in enumerate(rows)]))


class Reading(unittest.TestCase):
    def test_numbers_people_actually_paste(self):
        for s, want in (("1,234", 1234), ("1.2K", 1200), ("3.4万", 34000), ("56%", 0.56), ("$12.50", 12.5), ("-", None), ("", None)):
            self.assertEqual(rd.number(s) if want is None else round(rd.number(s), 4), want, s)

    def test_layouts(self):
        want = {1: {"readers": 1200.0}, 2: {"readers": 900.0}}
        for text in ('章节,读者数\n第1章,"1,200"\n第2章,900', "Chapter\tUnique Readers\nChapter 1: Rain\t1200\nChapter 2\t900",
                     "| 章节 | 读者数（人） |\n|---|---:|\n| 第一章 | 1.2K |\n| 第二章 | 900 |"):
            self.assertEqual(rd.parse_table(text)["rows"], want, text)

    def test_unknown_columns_and_rows_are_named_and_totals_are_not(self):
        t = rd.parse_table("章节,读者数,神秘列\n1,500,a\n2,400,b\n番外,3,c\n合计,900,d")
        self.assertEqual(t["unknown"], ["神秘列"])
        self.assertEqual(len(t["rows"]), 2)
        self.assertEqual(len(t["notes"]), 1)
        self.assertIn("番外", t["notes"][0])

    def test_not_a_table(self):
        self.assertEqual(rd.blocks("just some notes, nothing else\nmore"), [])


class Chapters(unittest.TestCase):
    def test_one_bad_chapter_is_found(self):
        s = status(chapter_table([.6, .85, .90, .93, .94, .95, .75, .95, .96, .96, .96, .96, .96]))
        self.assertEqual([n for n, v in s.items() if v == "drop"], [7])
        self.assertEqual(s[1], "first")

    def test_normal_early_losses_are_not_a_problem(self):
        self.assertNotIn("drop", status(chapter_table([.6, .8, .87, .91, .94, .95, .96, .96, .96, .96, .96])).values())

    def test_newest_chapters_are_left_out(self):
        s = status(chapter_table([.7] + [.95] * 8 + [.5, .4, .3]))
        self.assertEqual([s[n] for n in (10, 11, 12)], ["fresh"] * 3)
        self.assertNotIn("drop", s.values())

    def test_release_dates_decide_what_is_new(self):
        rows = "\n".join(f"{n},{1000 - n * 20},2026-05-{n:02d}" for n in range(1, 10)) + "\n10,300,2026-05-30"
        s = status(rd.parse_table("章节,读者数,发布日期\n" + rows))
        self.assertEqual((s[9], s[8]), ("fresh", "ok"))

    def test_small_numbers_are_not_judged(self):
        s = status(chapter_table([.8, .9, .9, .9, .5, .9, .9, .9, .9, .9], start=90))
        self.assertEqual(set(s.values()) - {"first", "fresh"}, {"few"})

    def test_paywall_is_not_a_writing_problem(self):
        t = chapter_table([.7, .9, .93, .95, .95, .30, .95, .95, .95, .95, .95])
        self.assertEqual(status(t)[6], "drop")
        self.assertEqual(status(t, paywall=7)[6], "paywall")

    def test_gap_in_the_table_is_not_a_drop(self):
        r = rd.chapter_steps(rd.parse_table("章节,读者数\n1,900\n2,800\n5,400\n6,390\n7,380\n8,370"), TODAY)
        self.assertEqual(r["missing"], [3, 4])
        self.assertNotIn((2, 5), [(s["from"], s["to"]) for s in r["steps"]])


class Days(unittest.TestCase):
    def test_week_against_week(self):
        t = day_table(["曝光", "点击", "收藏"], [(4000, 120, 12 + i % 2)for i in range(7)] + [(4000, 200, 13 - i % 2) for i in range(7)])
        w = rd.day_report(t, TODAY)["week"]
        self.assertEqual({c["field"]: c["trend"] for c in w["counts"]}, {"impressions": "same", "clicks": "up", "collections": "same"})
        self.assertEqual({x["name"]: x["trend"] for x in w["rates"]}["点击率"], "up")

    def test_small_wobble_is_noise(self):
        t = day_table(["收藏"], [(v,) for v in (2, 1, 3, 2, 1, 2, 2, 3, 2, 1, 3, 2, 3, 3)])
        self.assertEqual(rd.day_report(t, TODAY)["week"]["counts"][0]["trend"], "same")

    def test_running_totals_become_daily(self):
        r = rd.day_report(day_table(["收藏"], [(100 + 10 * i,) for i in range(15)]), TODAY)
        self.assertEqual(r["totals"], ["collections"])
        self.assertEqual((r["week"]["counts"][0]["old"], r["week"]["counts"][0]["new"]), (10, 10))

    def test_unfinished_day_is_left_out(self):
        t = day_table(["点击"], [(100 + i % 3,) for i in range(14)] + [(3,)])
        w = rd.day_report(t, dt.date(2026, 5, 15))["week"]
        self.assertEqual((w["new"][1], w["counts"][0]["trend"]), ("2026-05-14", "same"))

    def test_too_few_days(self):
        self.assertIsNone(rd.day_report(day_table(["点击"], [(9,)] * 6), TODAY)["week"])

    def test_before_and_after_use_equal_periods(self):
        t = day_table(["点击"], [(100 + i % 2,) for i in range(10)] + [(180 - i % 2,) for i in range(8)])
        c = rd.day_report(t, TODAY, dt.date(2026, 5, 11))["change"]
        self.assertEqual((c["old"], c["new"]), (["2026-05-03", "2026-05-10"], ["2026-05-11", "2026-05-18"]))
        self.assertEqual(c["counts"][0]["trend"], "up")


class Command(unittest.TestCase):
    def run_cli(self, book, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), "data", str(book), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_reads_the_folder_and_quotes_the_chapter(self):
        with tempfile.TemporaryDirectory() as d:
            book = Path(d)
            (book / "正文").mkdir()
            empty = self.run_cli(book)
            self.assertEqual(empty.returncode, 0, empty.stderr)
            self.assertIn("还没有读者数据", empty.stdout)
            (book / "数据").mkdir()
            (book / "正文/第007章_X.md").write_text("# X\n\nHe slept well.\n\nNothing else happened.", encoding="utf-8")
            (book / "正文/第008章_Y.md").write_text("# Y\n\nMorning came.\n\nHe woke.", encoding="utf-8")
            n, rows = 5000, ["章节,读者数", "1,5000"]
            for i, r in enumerate([.6, .85, .90, .93, .94, .95, .75, .95, .96, .96, .96, .96, .96], 2):
                n = round(n * r)
                rows.append(f"{i},{n}")
            table = book / "数据/章节数据.csv"
            table.write_bytes("\n".join(rows).encode("gb18030"))  # as Excel saves it
            before = table.read_bytes(), sorted(book.rglob("*"))
            out = self.run_cli(book)
            self.assertEqual(out.returncode, 0, out.stderr)
            for want in ("先看第 7 章", "Nothing else happened.", "Morning came.", "前 3 章合计"):
                self.assertIn(want, out.stdout)
            self.assertEqual(json.loads(self.run_cli(book, "--json").stdout)["chapter"]["metric"], "readers")
            self.assertEqual(before, (table.read_bytes(), sorted(book.rglob("*"))))

    def test_template_can_be_read_back(self):
        out = self.run_cli(ROOT, "--template").stdout
        filled = out.replace("1,,,,", "1,500,,,").replace("2,,,,", "2,400,,,").replace("2026-03-01,,", "2026-03-01,900,30")
        kinds = [t["kind"] for t in map(rd.parse_table, rd.blocks(filled)) if t]
        self.assertEqual(kinds, ["chapter", "day"])


if __name__ == "__main__":
    unittest.main()
