"""Tests for the strong rework of one chapter. The text here is invented."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import deai  # noqa: E402
import qa_check  # noqa: E402

GOOD = "The ferry was late because the pilot had been arguing with Mara Quill about the price of rope since noon. "
WORN = ("Joss folded the ticket. He tapped the rail. Nobody laughed. He slid the coin over with his thumb. She stopped. Fourteen gulls sat there.\n\n"
        "Then Mara Quill paused and set the lamp down. Somebody coughed. Eleven steps. He didn't look up.")
HEAD = "# Chapter 1: The Late Ferry\n\n"
FACTS = "The fare was $1,200 and Mara Quill wanted it by 3:05.\n\n[Balance: 40 coins. Rank 2.]\n\n"
OLD = HEAD + FACTS + "\n\n".join([WORN] * 8) + "\n\nThe rope snapped."
NEW = HEAD + FACTS + "\n\n".join([GOOD * 3] * 5) + "\n\nThe rope snapped."


class Habits(unittest.TestCase):
    def over(self, text):
        return {k for k, v in qa_check.habit_rates(text).items() if v[2]}

    def test_the_six_new_ones(self):
        self.assertTrue({"small business with objects", "fingers and thumbs", "stopped or paused", "somebody, nobody", "exact small numbers", "chopped sentences"} <= self.over(OLD))
        self.assertEqual(self.over(NEW), set())

    def test_stopping_somebody_is_an_act(self):
        self.assertEqual(self.over(HEAD + ("She stopped him at the gate because the pass had expired in the spring. " * 2 + GOOD + "\n\n") * 6), set())

    def test_speech_does_not_count(self):
        self.assertEqual(self.over(HEAD + (GOOD * 4 + '\n\n"Nobody stopped. Eleven thumbs. Somebody folded it," she said.\n\n') * 6), set())


class Rework(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = Path(tmp.name) / "one.md"
        self.f.write_text(OLD, encoding="utf-8")
        self.d = self.f.parent / "_deai/one"

    def go(self, answer=None, n=1, **more):
        if answer:
            (self.d / f"out{n}.md").write_text(answer, encoding="utf-8")
        return "\n".join(deai.step(self.f, **more))

    def test_from_the_marks_to_the_new_chapter(self):
        self.assertIn("STATE: WAIT", self.go())
        task = (self.d / "round1.md").read_text(encoding="utf-8")
        self.assertIn("**small business with objects**", task)
        self.assertNotIn("<<out>>", task)
        self.assertIn("STATE: DONE", self.go(NEW))
        self.assertEqual(self.f.read_text(encoding="utf-8"), OLD, "nothing is put in place before the author agrees")
        page = (self.d / "报告.md").read_text(encoding="utf-8")
        for x in ("摆弄小东西", "| 好了 |", "没核对", "照实填", "fourteen"):
            self.assertIn(x, page)
        self.assertIn("STATE: APPLIED", self.go(apply=True))
        self.assertEqual(self.f.read_text(encoding="utf-8"), NEW)
        self.assertEqual([p.read_text(encoding="utf-8") for p in (self.f.parent / "_old").glob("*.md")], [OLD])
        self.assertIn("没有明显用滥", self.go())

    def test_lost_facts_go_back_and_the_original_is_safe(self):
        self.go()
        bad = NEW.replace("$1,200", "$1,300").replace("Rank 2", "Rank 3").replace("Mara Quill", "Dora Finch")
        text = self.go(bad)
        for x in ("figures are gone: $1,200", "$1,300", "panels changed", "names are gone", "new names: Dora"):
            self.assertIn(x, text)
        self.go(bad)
        self.assertIn("STATE: BLOCKED", self.go(bad))
        self.assertEqual(self.f.read_text(encoding="utf-8"), OLD)
        self.assertIn("length:", "\n".join(deai.broken(OLD, HEAD + FACTS)))

    def test_no_gain_ends_the_rounds(self):
        self.go()
        self.assertIn("第 2 轮", self.go(OLD))
        text = self.go(OLD, n=2)
        self.assertIn("STATE: DONE", text)
        self.assertIn("还偏多", text)

    def test_a_chapter_changed_meanwhile_is_not_overwritten(self):
        self.go()
        self.go(NEW)
        self.f.write_text(OLD + " More.", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "没有覆盖"):
            self.go(apply=True)
        self.assertIn("STATE: WAIT", self.go(restart=True))


if __name__ == "__main__":
    unittest.main()
