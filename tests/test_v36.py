import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import payouts  # noqa: E402
import revision_impact as ri  # noqa: E402


def msgs(t, level=None):
    return [p["message"] for p in t["problems"] if level in (None, p["level"])]


class Payouts(unittest.TestCase):
    def test_follows_money_across_chapters(self):
        t = payouts.trace([
            (1, "[Tip: $20.00. Source: own money.]\n\n[Tier: Mid (1,000x). Pending: $20,000.00.]"),
            (2, "[Funds delivered.]\n\n[Source: Lottery ticket.]"),
        ])
        self.assertEqual(t["problems"], [])
        self.assertEqual((t["total_delivered"], t["total_pending"]), (20000.0, 0))
        self.assertEqual((t["payouts"][0]["delivered"], t["payouts"][0]["source"]), (2, "Lottery ticket"))

    def test_wrong_multiplication_fails(self):
        t = payouts.trace([(1, "[Tip: $20.00.]\n[Tier: Mid (1,000x). Pending: $2,000.00.]")])
        self.assertEqual(len(t["errors"]), 1)
        self.assertIn("$20,000.00", t["errors"][0]["message"])

    def test_sum_in_progress_is_not_the_result(self):
        t = payouts.trace([(1, "[Amount: $12.50]\n[Current tip return: $12.50 × 10,000]\n[Total pending: $125,000.00]")])
        self.assertEqual(t["errors"], [])
        self.assertEqual(t["payouts"][0]["pending"], 125000.0)

    def test_job_payout_panel_is_not_system_money(self):
        t = payouts.trace([(1, "[New Order: Diner. Payout: $6.80. Customer Tip: $0.00]")])
        self.assertEqual((t["payouts"], t["problems"]), ([], []))

    def test_changed_pending_needs_the_difference_in_text(self):
        one = (1, "[Tip: $60.00.]\n[Tier: Mid (1,000x). Pending: $60,000.00.]")
        shown = "[Pending: $60,318.00. Delivered on deposit.]"
        silent = payouts.trace([one, (2, shown)])
        self.assertTrue(any("$318.00" in m for m in msgs(silent, "REVIEW")))
        told = payouts.trace([one, (2, "It came with $318 in interest.\n\n" + shown)])
        self.assertEqual(told["problems"], [])

    def test_money_that_never_arrives(self):
        chapters = [(1, "[Tip: $5.00.]\n[Tier: Low (10x). Pending: $50.00.]")]
        self.assertEqual(payouts.trace(chapters + [(2, "x")])["problems"], [])
        self.assertTrue(any("still pending" in m for m in msgs(payouts.trace(chapters + [(4, "x")]))))

    def test_two_wordings_are_listed(self):
        t = payouts.trace([(1, "[Tip: $1.00.]\n[Tier: Low (10x). Total pending: $10.00.]\n[Funds delivered.]"),
                           (2, "[Tip: $1.00.]\n[Tier: Low (10x). Pending: $10.00.]\n[Funds delivered.]")])
        self.assertTrue(any("wordings for the pending panel" in m for m in msgs(t)))

    def test_state_before_a_chapter(self):
        chapters = [(1, "[Tip: $5.00.]\n[Tier: Low (10x). Pending: $50.00.]"), (2, "[Funds delivered.]")]
        self.assertIn("still pending: $50.00 from Ch.1", payouts.before(chapters, 2))
        self.assertIn("nothing pending", payouts.before(chapters, 3))
        self.assertEqual(payouts.before([(1, "No panels.")], 2), "")


class Compare(unittest.TestCase):
    def test_clock_formats_match(self):
        self.assertEqual(set(ri.clocks("15:05")), set(ri.clocks("3:05 PM")))
        self.assertNotEqual(set(ri.clocks("3:25 PM")), set(ri.clocks("3:05 PM")))

    def test_money_words_and_digits_match(self):
        self.assertEqual(set(ri.moneys("forty dollars")), set(ri.moneys("$40")))
        self.assertEqual(set(ri.moneys("$1.5 million")), {1500000.0})

    def test_swap_is_reported_as_a_pair(self):
        c = ri.compare("He parked the red Civic by the bay door and waited for us.",
                       "He parked the red Accord by the bay door and waited for us.")
        self.assertEqual([(s["old"], s["new"]) for s in c["swapped"]], [("Civic", "Accord")])
        self.assertEqual((c["removed"], c["added"]), ([], []))

    def test_swap_missed_in_one_spot(self):
        c = ri.compare("The photo said 3:05 PM on both of the phones.\n\nIt was 3:05 PM.",
                       "The photo said 3:25 PM on both of the phones.\n\nIt was 3:05 PM.")
        self.assertTrue(c["swapped"][0]["still_in_chapter"])


class Impact(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.book = Path(self.tmp.name)
        for d in ("正文/_旧版/全书备份_20260101", "正文/_旧版/全书备份_20260201", "追踪", "大纲"):
            (self.book / d).mkdir(parents=True)
        self.write("正文/第001章_One.md", "# One\n\nThe photo said 3:25 PM on both of the phones.\n\nHe owed $900 now, and he knew it.")
        self.write("正文/第002章_Two.md", "# Two\n\nRent was $2,750 and nobody had it.")
        self.write("正文/_旧版/全书备份_20260101/第001章_One.md", "# One\n\nSomething much older.")
        self.write("正文/_旧版/全书备份_20260201/第001章_One.md",
                   "# One\n\nThe photo said 3:05 PM on both of the phones.\n\nHe owed $2,750 now, and he knew it.\n\n"
                   "\"What do you think that thing is worth?\"")
        self.write("追踪/连续性手记.md", "## 第1章\n- 15:05 双屏截图。欠 $2,750。\n- 结尾：「What do you think that thing is worth?」\n- 主角：「I」\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        (self.book / rel).write_text(text, encoding="utf-8")

    def run_cli(self, *args):
        p = subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), "impact", str(self.book), *args],
                           capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def test_finds_stale_notes_from_newest_backup(self):
        before = {p: p.read_bytes() for p in self.book.rglob("*") if p.is_file()}
        code, out = self.run_cli("--chapter", "1", "--json")
        self.assertEqual(code, 0, out)
        r = json.loads(out)[0]
        self.assertIn("20260201", r["old_file"])
        own = {(h["kind"], h["fact"]) for h in r["still_used"] if h["own"]}
        self.assertIn(("line", "What do you think that thing is worth?"), own)
        self.assertTrue({"time", "money"} <= {k for k, _ in own})
        self.assertEqual(sum(k == "line" for k, _ in own), 1)  # a one-word quote such as 「I」 is not a match
        self.assertTrue(any(h["where"] == "Ch.2" and not h["own"] for h in r["still_used"]))
        self.assertEqual(before, {p: p.read_bytes() for p in self.book.rglob("*") if p.is_file()})

    def test_later_note_with_new_value_is_marked(self):
        with (self.book / "追踪/连续性手记.md").open("a", encoding="utf-8") as f:
            f.write("\n## 第1章 修订\n- 截图改为 15:25。\n")
        _, out = self.run_cli("--chapter", "1")
        self.assertIn("a later note already has the new version", out)

    def test_whole_backup_folder(self):
        code, out = self.run_cli("--old", "正文/_旧版/全书备份_20260201")
        self.assertEqual(code, 0, out)
        self.assertIn("=== Ch.1", out)
        self.assertNotIn("=== Ch.2", out)

    def test_no_backup_says_so(self):
        code, out = self.run_cli("--chapter", "2")
        self.assertEqual(code, 1)
        self.assertIn("No older copy of Ch.2", out)


if __name__ == "__main__":
    unittest.main()
