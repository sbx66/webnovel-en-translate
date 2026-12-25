"""Regression tests for scripts/qa_check.py.

Run from the skill directory:
  python3 -m unittest discover tests
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import qa_check  # noqa: E402
from story_text import story  # noqa: E402

SAMPLE = (ROOT / "tests" / "sample_chapter.md").read_text(encoding="utf-8")
CLEAN = (ROOT / "tests" / "clean_chapter.md").read_text(encoding="utf-8")


class SampleChapter(unittest.TestCase):
    """The deliberately bad sample must trip every planted check."""

    @classmethod
    def setUpClass(cls):
        cls.r = qa_check.check(SAMPLE)

    def test_planted_issues_detected(self):
        for key in (
            "cjk_fullwidth", "ai_words", "contrast_framing", "trailing_ing",
            "filter_words", "mistranslation_traps", "colon_dialogue",
            "punct_outside_quotes", "untagged_dialogue_runs", "pronoun_mix",
            "fake_punchy_runs",
        ):
            with self.subTest(key=key):
                self.assertTrue(self.r["issues"][key], f"{key} not detected")

    def test_traps_found(self):
        hits = " ".join(m for _, m in self.r["issues"]["mistranslation_traps"])
        self.assertIn("integral", hits)
        self.assertIn("copy", hits)

    def test_verdict(self):
        self.assertEqual(self.r["ai_verdict"], "REWRITE")
        self.assertFalse(self.r["pass"])


class CleanChapter(unittest.TestCase):
    """The clean sample must have zero issues (word count aside)."""

    def test_no_issues(self):
        r = qa_check.check(CLEAN)
        flagged = {k: v for k, v in r["issues"].items() if v}
        self.assertEqual(flagged, {})
        self.assertEqual(r["ai_verdict"], "PASS")

    def test_passes_when_long_enough(self):
        r = qa_check.check(CLEAN + "\n" + story(1, 1100, '"Who sent you?"'))
        self.assertEqual(r["word_count_status"], "OK")
        self.assertTrue(r["pass"])


class FalsePositives(unittest.TestCase):
    def issues(self, text, key):
        return qa_check.check(text)["issues"][key]

    def test_single_dash_in_short_text_not_flagged(self):
        self.assertEqual(self.issues("He waited—then left. " * 1 + "Words here. " * 20, "dashes"), [])

    def test_everyday_copy_and_host(self):
        text = "She made a copy of the key. The host of the party waved. I copy that."
        self.assertEqual(self.issues(text, "mistranslation_traps"), [])

    def test_game_copy_flagged(self):
        self.assertTrue(self.issues("They cleared the copy dungeon in an hour.", "mistranslation_traps"))
        self.assertTrue(self.issues("They cleared the copy in an hour.", "check_terms"))


class Glossary(unittest.TestCase):
    def test_bie_xie_is_parsed(self):
        with tempfile.TemporaryDirectory() as d:
            g = Path(d) / "g.md"
            g.write_text("| 积分 | Points | 别写 Integral |\n| 灵气 | Qi | 禁用 Spirit Energy |\n", encoding="utf-8")
            _, banned = qa_check.load_glossary(g)
        self.assertIn("Integral", banned)
        self.assertIn("Spirit Energy", banned)

    def test_missing_glossary_errors(self):
        p = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "qa_check.py"),
             str(ROOT / "tests" / "clean_chapter.md"), "--glossary", "/nonexistent/g.md"],
            capture_output=True, text=True,
        )
        self.assertEqual(p.returncode, 2)
        self.assertIn("Glossary not found", p.stderr)


class Patterns2026(unittest.TestCase):
    def issues(self, text, key):
        return qa_check.check(text)["issues"][key]

    def test_countdown_negation(self):
        self.assertTrue(self.issues("Not anger. Not fear. Just silence.", "contrast_framing"))

    def test_self_answer(self):
        self.assertTrue(self.issues("He opened the door. The worst part? He knew her.", "contrast_framing"))

    def test_not_because(self):
        self.assertTrue(self.issues("He stayed not because he cared, but because he was broke.", "contrast_framing"))

    def test_ai_names(self):
        self.assertTrue(self.issues("Elara walked into Ironhaven.", "ai_names"))

    def test_prompt_leftover_hard_fails(self):
        r = qa_check.check("Certainly! Here is the next chapter.\n\nOwen ran.")
        self.assertTrue(r["issues"]["prompt_leftover"])
        self.assertFalse(r["pass"])

    def test_clean_dialogue_question_ok(self):
        self.assertEqual(self.issues('"The car?" Tess asked. "Gone."', "contrast_framing"), [])


class NewChecks(unittest.TestCase):
    def test_flat_ending(self):
        r = qa_check.check("Owen ran home.\n\nLittle did he know, everything would change.")
        self.assertTrue(r["issues"]["flat_ending"])
        self.assertEqual(r["appeal"]["parts"]["ending"], 0)

    def test_repeated_phrase(self):
        r = qa_check.check("His heart pounded like drums. " * 3)
        self.assertTrue(r["issues"]["repeated_phrases"])

    def test_dialogue_ratio(self):
        r = qa_check.check('"Go home now," Tess said.')
        self.assertGreater(r["dialogue_ratio"], 0.5)

    def test_appeal_hook_vs_flat(self):
        hook = qa_check.check(CLEAN)["appeal"]["score"]
        flat = qa_check.check("It was a beautiful morning. The sun rose.\n\nHe drifted off to sleep.")["appeal"]["score"]
        self.assertGreater(hook, flat)


import bible_check  # noqa: E402

BIBLE = """# Story Bible
## GENDER LOCK
| Character | Gender | Pronouns | Notes |
| :--- | :--- | :--- | :--- |
| Owen Ruiz | Male | he/him | lead |
| Tess | Female | she/her | kiosk owner |
"""


class BibleCheck(unittest.TestCase):
    def test_parses_genders(self):
        n = bible_check.bible_names(BIBLE)
        self.assertEqual(n["Tess"], "she")
        self.assertEqual(n["Owen Ruiz"], "he")

    def test_unrecorded_and_conflict(self):
        ch = "Then Marco waved. Then Marco left. Later Marco came back. Tess picked up his bag and shrugged."
        r = bible_check.check(BIBLE, [("ch1.md", ch)])
        self.assertIn("Marco", [w for w, _, _ in r["unrecorded_names"]])
        self.assertTrue(r["pronoun_conflicts"])
        self.assertIn("Owen Ruiz", r["unused_bible_characters"])

    def test_clean_sample_no_conflict(self):
        r = bible_check.check(BIBLE, [("clean", CLEAN)])
        self.assertEqual(r["pronoun_conflicts"], [])


class FourLayer(unittest.TestCase):
    def issues(self, text, key):
        return qa_check.check(text)["issues"][key]

    def test_mirrored(self):
        self.assertTrue(self.issues("One builds a business. The other builds a graveyard.", "mirrored_sentences"))

    def test_announced_insight(self):
        self.assertTrue(self.issues("He signed. That's the real unlock.", "announced_insight"))

    def test_emotion_labeling(self):
        self.assertTrue(self.issues("She felt a mix of anger and grief.", "emotion_labeling"))
        self.assertTrue(self.issues("A flicker of doubt crossed his face.", "emotion_labeling"))

    def test_physical_action_not_labeling(self):
        text = "She set the cup down. It clicked on the table. She looked at the door and said nothing."
        self.assertEqual(self.issues(text, "emotion_labeling"), [])

    def test_dash_sandwich(self):
        self.assertTrue(self.issues("The man—tall, quiet, patient—waited.", "dash_sandwich"))

    def test_metronome(self):
        sent = "He walked down the long hallway toward the office where the manager had been waiting for him all day. "
        self.assertTrue(self.issues(sent * 6, "metronome_rhythm"))
        self.assertEqual(self.issues(sent * 5 + "He stopped. " + sent, "metronome_rhythm"), [])

    def test_connector_overuse(self):
        text = "Then, he ran. Immediately, she followed. Subsequently, they hid. Meanwhile, the car burned."
        self.assertTrue(self.issues(text, "connector_overuse"))


if __name__ == "__main__":
    unittest.main()
