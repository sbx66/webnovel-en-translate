"""Tests for v4.2: curly quotes, ambiguous words, accents, endings, and female-lead books. Everything is invented."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import auto_packs  # noqa: E402
import bible_check  # noqa: E402
import peers  # noqa: E402
import qa_check  # noqa: E402
import thrills  # noqa: E402
import voice_check  # noqa: E402
from story_text import story  # noqa: E402

TELLS = ("It wasn't a job. It was a cage. He couldn't help but smile. That's the real secret. Some things couldn't be fixed. "
         "Mia's stomach dropped. She couldn't help but feel lost.")


def curly(text):
    return re.sub(r"(?<=\w)'(?=\w)", "’", text)


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


class Quotes(unittest.TestCase):
    def test_curly_apostrophes_change_nothing(self):
        self.assertNotEqual(TELLS, curly(TELLS))
        self.assertEqual(qa_check.check(TELLS), qa_check.check(curly(TELLS)))

    def test_glossary_terms_in_either_style(self):
        for term in ("Dragon's Rest", "Dragon’s Rest"):
            self.assertEqual(qa_check.check("He reached Dragon’s Rest.", [term])["issues"]["glossary_case"], [])

    def test_contractions_in_voices(self):
        self.assertEqual(len(voice_check.CONTRACTION.findall("I don’t. I don't.")), 2)


class Ambiguous(unittest.TestCase):
    def test_ordinary_english_does_not_fail_a_chapter(self):
        for line in ("He cleared the copy from his desk.", "The golden finger of dawn touched the roof.", "She had to return cash to the register."):
            r = qa_check.check(story(5, 1400) + "\n\n" + line)
            self.assertTrue(r["pass"], line)
            self.assertTrue(r["issues"]["check_terms"], line)
            self.assertTrue(any("literal" in x for x in r["review"]))

    def test_certain_ones_still_fail(self):
        for line in ("They entered the copy dungeon.", "You have earned 500 integral."):
            self.assertFalse(qa_check.check(story(5, 1400) + "\n\n" + line)["pass"], line)


class Endings(unittest.TestCase):
    def test_one_word_is_not_a_danger(self):
        for t in ("He liked the red car behind him.", "What a great day!", "Nothing had been wrong all week, and the blood drive went fine.", "He was dead tired."):
            self.assertEqual(qa_check.hook_type([t]), "unclear", t)

    def test_real_dangers_are_still_seen(self):
        for t in ("A voice came from behind her.", "Behind him, something breathed.", "Something was wrong.", "There was blood on the key."):
            self.assertEqual(qa_check.hook_type([t]), "danger", t)


class Accents(unittest.TestCase):
    def test_words_stay_whole(self):
        self.assertEqual(qa_check.words("José’s café"), ["José's", "café"])

    def test_names_are_found(self):
        r = bible_check.check("", [("ch1.md", "Then José ran. Then José sat. Then José left.")])
        self.assertEqual(r["unrecorded_names"][0][0], "José")
        self.assertEqual(voice_check.explicit_speaker('"Go," José said.'), "José")


def rows(*kinds):
    return {"expectations": [], "chapters": [
        {"n": n, "type": k, "size": "small" if k else "none", "what": "x", "before": "a", "after": "b", "hook": "", "form": "", "question": ""} for n, k in enumerate(kinds, 1)]}


class FemaleLead(unittest.TestCase):
    def tips(self, *kinds, channel="FL"):
        return "\n".join(thrills.review(rows(*kinds), len(kinds) + 1, channel)["tips"])

    def issues(self, text, channel="FL"):
        return qa_check.check(text, channel=channel)["issues"]

    def test_titles_are_not_payoffs(self):
        r = qa_check.check("The Alpha and the Luna read the contract. The mate of the Lycan was an heiress.", channel="FL")
        self.assertEqual(r["appeal"]["payoff_per_1k"], 0)
        self.assertGreater(qa_check.check("He knelt. She turned him down.", channel="FL")["appeal"]["payoff_per_1k"], 0)

    def test_stock_lines_count_only_as_a_habit(self):
        many = "His eyes darkened. He smirked. Sparks shot up her arm. His husky voice dropped."
        self.assertEqual(len(self.issues(many)["fl_stock_lines"]), 4)
        self.assertEqual(self.issues("He smirked.")["fl_stock_lines"], [])
        self.assertEqual(self.issues(many, "ML")["fl_stock_lines"], [])

    def test_forgiveness_and_force_are_pointed_out_not_failed(self):
        r = qa_check.check(story(7, 1400) + "\n\nHe pinned her against the wall, ignoring her protests.\n\nShe'd already forgiven him.", channel="FL")
        self.assertTrue(r["pass"])
        self.assertEqual((len(r["issues"]["fl_force"]), len(r["issues"]["fl_forgiveness"])), (2, 1))

    def test_ledger_watches_the_relationship(self):
        self.assertIn("感情线已经", self.tips("truth", "windfall", "face_slap", "revenge"))
        self.assertNotIn("感情线", self.tips("truth", "windfall", "face_slap", "revenge", channel="ML"))
        self.assertNotIn("感情线", self.tips("truth", "windfall", "face_slap", "closer"))
        self.assertIn("她自己动手", self.tips("chosen", "closer", "regret", "closer", "chosen"))

    def test_forgiving_for_free(self):
        self.assertIn("原谅得太快", self.tips("walk_away", "regret", "closer"))
        self.assertNotIn("原谅得太快", self.tips("walk_away", "regret", "grovel", "closer"))

    def test_task_sheets_differ_by_channel(self):
        for sheet in (auto_packs.DRAFT_CHANNEL, auto_packs.STORY_CHANNEL):
            self.assertEqual(sheet["ML"], "")
            self.assertTrue(sheet["FL"].endswith("\n"))

    def test_a_new_book_from_outline_to_writing_task(self):
        from auto_agents import Agents, make_book, run
        with tempfile.TemporaryDirectory() as d:
            book = make_book(Path(d))
            cfg = book / "book_config.json"
            cfg.write_text(cfg.read_text(encoding="utf-8").replace('"ML"', '"FL"'), encoding="utf-8")
            a = Agents()
            text = run(book, a)
            self.assertIn("STATE: DONE", text if isinstance(text, str) else text[0])
            self.assertIn("something between the two leads changes", a.tasks["plan"][0][1])
            self.assertIn("grovel", a.tasks["plan"][0][1])
            self.assertIn("When she says no, he stops", a.tasks["draft"][0][1])
            self.assertIn("Did anything change between the two leads", a.tasks["story"][0][1])

    def test_init_gives_only_these_books_a_relationship_table(self):
        with tempfile.TemporaryDirectory() as d:
            for ch in ("fl", "ml"):
                cli("init", f"Book {ch}", "--channel", ch, "--dir", d)
                self.assertEqual("## Relationship line" in Path(d, f"book-{ch}/outline.md").read_text(encoding="utf-8"), ch == "fl")

    def test_male_sample_gives_no_verdict_on_these_books(self):
        with tempfile.TemporaryDirectory() as d:
            for n in (1, 2, 3):
                Path(d, f"ch{n}.md").write_text(story(n, 1400), encoding="utf-8")
            fl, ml = ("\n".join(peers.report_lines(peers.analyze(Path(d), Path(d), channel=c))) for c in ("FL", "ML"))
        self.assertIn("自带样本全是男频", fl)
        self.assertNotIn("【标签】", fl)
        self.assertNotIn("系统第一次露面", fl)
        self.assertIn("样本：", fl)
        self.assertNotIn("自带样本全是男频", ml)
        self.assertIn("【标签】", ml)


if __name__ == "__main__":
    unittest.main()
