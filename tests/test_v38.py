"""Tests for v3.8: comparison with similar books, and rules recalibrated on charting chapters."""

import csv
import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import peers  # noqa: E402
import qa_check  # noqa: E402
import title_check  # noqa: E402
import webnovel  # noqa: E402


def cli(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, encoding="utf-8")


class Sample(unittest.TestCase):
    def test_tables_match_their_description(self):
        books, catalogs, chapters, about = peers.load()
        self.assertEqual((len(books), len(catalogs), len(chapters)), (about["books"], about["catalogs"], about["chapters"]))
        self.assertEqual(len({b["title"] for b in books}), len(books))
        self.assertTrue(all(b["power_stones"] and b["synopsis_words"] for b in books))
        self.assertTrue(all(c["first_paid_chapter"] <= c["chapters"] for c in catalogs))

    def test_no_chapter_text_is_stored(self):
        for f in (ROOT / "references/peers").glob("*.csv"):
            with f.open(encoding="utf-8", newline="") as fh:
                self.assertLess(max(len(cell) for row in csv.reader(fh) for cell in row), 130, f.name)


class Measure(unittest.TestCase):
    def test_structure(self):
        m = peers.measure('# One\n\nHe had $40 left.\n\n"Go," she said.\n\n[System bound.]')
        self.assertEqual((m["words"], m["paragraphs"], m["panels"], m["dialogue_percent"]), (9, 3, 1, 33))
        self.assertEqual((m["first_money_at"], m["first_system_at"]), (0, 7))

    def test_a_phone_notice_is_not_the_system(self):
        text = "[Order canceled.]\n\nHe swore.\n\n[Welcome, Host.]"
        self.assertEqual(peers.measure(text)["first_system_at"], 0)
        self.assertEqual(peers.measure(text, strict=True)["first_system_at"], 4)

    def test_position_runs_across_chapters(self):
        a, b = {"words": 900, "first_system_at": None}, {"words": 800, "first_system_at": 50}
        self.assertEqual(peers.since_page_one([a, b], "first_system_at"), 950)
        self.assertIsNone(peers.since_page_one([a], "first_system_at"))


class Titles(unittest.TestCase):
    def test_no_charting_title_is_marked_down_for_length(self):
        for b in peers.load()[0]:
            self.assertEqual(title_check.score_book_title(b["title"])["parts"]["length_mobile"], 25, b["title"])

    def test_overlong_title_still_is(self):
        self.assertEqual(title_check.score_book_title("System " * 12)["parts"]["length_mobile"], 10)


def signals():
    with (ROOT / "references/peers/signals.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


class Calibration(unittest.TestCase):
    """Chapters that readers voted onto the charts must not be marked down for being what they are."""

    def appeal(self, paras, dialogue, hook="unclear", channel="ML"):
        return qa_check.reader_appeal(paras, 1000, dialogue, [], [], hook, channel)["parts"]

    def test_most_charting_chapters_get_full_dialogue_marks(self):
        shares = [int(r["dialogue_word_percent"]) / 100 for r in signals() if r["on_chart"] == "1"]
        full = [self.appeal(["He ran."], s)["dialogue"] == 15 for s in shares]
        self.assertGreaterEqual(sum(full), 22)
        self.assertEqual(self.appeal(["He ran."], 0.18, channel="FL")["dialogue"], 8)

    def test_ai_signal_line_does_not_hit_charting_chapters(self):
        for r in signals():
            self.assertEqual(int(r["ai_score"]) > qa_check.AI_PASS, r["on_chart"] == "0", (r["title"], r["chapter"]))

    def test_quiet_ending_is_not_a_fault(self):
        self.assertEqual(self.appeal(["He ran."], 0.3)["ending"], 25)
        self.assertEqual(self.appeal(["He ran."], 0.3, hook="none")["ending"], 10)

    def test_payoff_goal_depends_on_the_kind_of_book(self):
        plain, panel = ["He owed $40.", "He ran."], ["[Quest accepted.]", "He ran."]
        self.assertEqual(self.appeal(plain, 0.3)["payoff"], 20)
        self.assertEqual(self.appeal(panel, 0.3)["payoff"], 12)

    def test_panel_and_timer_endings(self):
        self.assertEqual(qa_check.hook_type(["He sat.", "[Reward: One Bent Spoon]", "He blinked."]), "system")
        self.assertEqual(qa_check.hook_type(["He sat.", "He pressed accept.", "TIMER STARTED: 23:59:58"]), "system")
        self.assertEqual(qa_check.hook_type(["[Balance: $4]", "He put the phone away and walked back to the kitchen.", "The soup was fine."]), "unclear")

    def test_notes_agree_with_the_table(self):
        seen = [r["ending"] for r in signals() if r["on_chart"] == "1" and r["ending"]]
        text = (ROOT / "references/chart-craft.md").read_text(encoding="utf-8")
        self.assertEqual(len(seen), 21)
        for word, key in (("下一步", "next_step"), ("收获", "payoff"), ("余味", "aftertaste")):
            self.assertRegex(text, rf"\*\*{word}\*\*[^|]*\| {seen.count(key)} \|")


class Book(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.book = Path(self.tmp.name) / "我的书_WebNovel"
        for d in ("正文", "设定"):
            (self.book / d).mkdir(parents=True)
        (self.book / "设定/题材定位.md").write_text("- 书名：Last Bus Driver: I Get 100x Fares!（暂定）\n", encoding="utf-8")
        for n in (1, 2, 3):
            body = "\n\n".join(['The bus was late again and "nobody" on it had the fare.'] * 260)
            (self.book / f"正文/第00{n}章_Late Fare.md").write_text(f"# Late Fare\n\n{body}", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_peers(self, *args):
        p = cli(ROOT / "scripts/webnovel.py", "peers", self.book, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def test_report_names_the_differences_and_changes_nothing(self):
        before = {p: p.read_bytes() for p in self.book.rglob("*") if p.is_file()}
        out = self.run_peers("--paywall", "120")
        for want in ("每章词数偏高", "带对话的段落 %偏高", "收费章位置和同类差得多", "Last Bus Driver: I Get 100x Fares!", "不一样不等于错"):
            self.assertIn(want, out)
        self.assertNotIn("我的书_WebNovel 个", out)
        self.assertEqual(before, {p: p.read_bytes() for p in self.book.rglob("*") if p.is_file()})

    def test_task_book_carries_the_opening_rules(self):
        def pack(n):
            return webnovel.build_context_pack(webnovel.resolve_project(self.book), n)
        self.assertIn("Comment Lines", pack(9))
        self.assertIn("- Cheat:", pack(2))
        self.assertNotIn("- Cheat:", pack(9))
        proj = {**webnovel.resolve_project(self.book), "mode": "translate"}
        self.assertNotIn("- Cheat:", webnovel.build_context_pack(proj, 2))

    def test_folder_name_is_not_a_title(self):
        (self.book / "设定/题材定位.md").unlink()
        self.assertIn("没有拿到你的英文书名", self.run_peers())

    def test_own_sample_replaces_a_table(self):
        own = self.book / "对标/同类书"
        own.mkdir(parents=True)
        rows = cli(ROOT / "scripts/peers.py", "--measure", *sorted((self.book / "正文").glob("*.md")), "--title", "Bus Book").stdout
        (own / "chapters.csv").write_text(rows, encoding="utf-8")
        r = json.loads(self.run_peers("--json"))
        self.assertEqual(r["about"]["own_tables"], ["chapters.csv"])
        self.assertEqual({x["where"] for x in r["opening"]}, {"inside"})
        self.assertEqual(r["measured"], 1)

    def test_old_sample_is_flagged(self):
        r = json.loads(self.run_peers("--json"))
        day = dt.date.fromisoformat(r["about"]["date"])
        self.assertNotIn("[!]", "\n".join(peers.report_lines(r, day + dt.timedelta(30))))
        self.assertIn("[!] 样本已经 200 天", "\n".join(peers.report_lines(r, day + dt.timedelta(200))))


if __name__ == "__main__":
    unittest.main()
