"""Regression tests for v3.4: every case reproduces a wrong result an earlier version gave."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import align_check  # noqa: E402
import bible_check  # noqa: E402
import format_inkstone  # noqa: E402
import manuscript_analyze  # noqa: E402
import qa_check  # noqa: E402
import schedule  # noqa: E402
import story_graph  # noqa: E402
import webnovel  # noqa: E402
from story_text import story  # noqa: E402


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "webnovel.py"), *map(str, args)],
                          capture_output=True, text=True)


class AlignNumbers(unittest.TestCase):
    def test_correct_translations_are_not_reported(self):
        for zh, en in [("二十五块", "twenty-five bucks"), ("5000块", "five thousand dollars"),
                       ("百分之三十", "thirty percent"), ("二〇二四年", "in 2024"), ("二〇二四年", "twenty twenty-four"),
                       ("一百二", "one hundred and twenty"), ("三千五", "3,500"), ("两万五", "$25K"),
                       ("一百零二", "102"), ("三百五十万", "3.5 million"), ("第二十一章", "the twenty-first"),
                       ("一亿三千万", "130 million"), ("几百人", "a crowd"), ("三四个人", "a few men")]:
            self.assertEqual(align_check.check(zh, en)["missing_numbers"], [], (zh, en))

    def test_wrong_numbers_are_still_reported(self):
        for zh, en in [("二十五", "twenty-six"), ("三千五", "3,005"), ("一百二", "102"),
                       ("两百五十斤", "275 pounds"), ("500积分", "3,500 points")]:
            self.assertTrue(align_check.check(zh, en)["missing_numbers"], (zh, en))

    def test_chinese_numbered_file_name(self):
        self.assertEqual(align_check.chapter_no(Path("第十二章 开局.md")), 12)


class FalseFails(unittest.TestCase):
    def hard(self, text):
        i = qa_check.check(text)["issues"]
        return i["mistranslation_traps"] + i["prompt_leftover"]

    def test_normal_english_is_allowed(self):
        for t in ['"Certainly!" the waiter said.', "The key was integral to the plan.",
                  "The host poured wine. Owen asked the host for a table.",
                  '"I am speaking as an AI," the robot said.']:
            self.assertEqual(self.hard(t), [], t)
        self.assertEqual(format_inkstone.warnings('"Certainly!" the waiter said.'), [])

    def test_real_leftovers_and_mistranslations_still_fail(self):
        for t in ["Certainly! Here is the next chapter.", "As an AI, I wrote this.", "You have earned 500 integral.",
                  "Word count: 1,500", "[Congratulations! The host has gained 500 points.]", "[Host: please choose a reward]"]:
            self.assertTrue(self.hard(t), t)

    def test_dialogue_is_not_narration_fragments(self):
        spoken = '"Go. Run. Now. Move. Left. Hurry," Tess said.'
        self.assertEqual(qa_check.check(spoken)["issues"]["fake_punchy_runs"], [])
        self.assertTrue(qa_check.check("He ran. He fell. He rose. He bled.")["issues"]["fake_punchy_runs"])

    def test_lists_of_things_are_not_tricolons(self):
        nouns = "He bought rice, beans, and pork. She packed forks, plates, and cups. They sold shoes, hats, and belts."
        self.assertEqual(qa_check.check(nouns)["issues"]["tricolon_overuse"], [])
        adj = "He was brave, loyal, and kind. It felt cold, quiet, and endless. She was tired, hungry, and alone."
        self.assertTrue(qa_check.check(adj)["issues"]["tricolon_overuse"])


class Hooks(unittest.TestCase):
    def hook(self, *paras):
        return qa_check.hook_type(list(paras))

    def test_calm_endings_are_not_hooks(self):
        self.assertEqual(self.hook("He paid the $5 bill and went home.", "He turned off the light and slept well."), "none")
        self.assertEqual(self.hook("There was nothing wrong with the day. He was actually quite content."), "none")
        self.assertEqual(self.hook("He loved the soup with all his heart."), "unclear")

    def test_real_hooks_survive(self):
        self.assertEqual(self.hook("He went home.", "The door was open. Blood on the floor."), "danger")
        self.assertEqual(self.hook("He went to bed to find her dead."), "danger")
        self.assertEqual(self.hook("He checked the balance.", "It showed $1,138,000."), "reveal")
        self.assertEqual(self.hook("Who sent you?"), "question")


class Repetition(unittest.TestCase):
    def test_pasted_passage_fails_even_with_names_swapped(self):
        part = story(1, 200)
        pasted = "\n\n".join(re.sub("receipt|kettle", w, part) for w in ("cup", "box", "pan", "hat", "map", "key"))
        r, clean = qa_check.check(pasted), qa_check.check(story(2, 1300))
        self.assertGreater(r["repeated_share"], 0.5)
        self.assertFalse(r["pass"])
        self.assertGreater(r["ai_score"], qa_check.AI_PASS)
        self.assertLess(r["appeal"]["score"], 55)
        self.assertTrue(clean["pass"], clean["issues"])

    def test_duplicate_chapters_cannot_be_golden(self):
        t = story(1, 1300, "Who sent you?")
        g = manuscript_analyze.audit_golden_three([(i, f"ch{i}.md", t, qa_check.check(t)) for i in (1, 2, 3)])
        self.assertLessEqual(g["score"], 40)
        self.assertIn("REPEATED", g["verdict"])
        self.assertEqual(qa_check.duplicate_chapters([(str(i), story(i)) for i in range(8)]), [])


class StoryAndSchedule(unittest.TestCase):
    def test_negated_status_is_open(self):
        for s in ("not resolved", "Unresolved", "not yet resolved", "未回收", "部分回收", "Open", "to be resolved"):
            self.assertFalse(story_graph.is_resolved(s), s)
        for s in ("Resolved", "Closed Ch.5", "paid off", "已回收"):
            self.assertTrue(story_graph.is_resolved(s), s)

    def test_mgs_floor_is_per_day(self):
        self.assertEqual(schedule.plan([1300, 1300], 0, 1500, 1)["chapters_below_daily_floor"], [1, 2])
        self.assertEqual(schedule.plan([1300, 1300], 0, 1500, 2)["days_below_daily_floor"], [])
        self.assertEqual(schedule.plan([600, 600], 0, 1500, 2)["days_below_daily_floor"], [[1, 2, 1200]])

    def test_only_a_consistent_mismatch_blocks(self):
        bible = "## GENDER LOCK\n| Character | Gender | Pronouns |\n|---|---|---|\n| Owen | F | she/her |\n"
        wrong = bible_check.check(bible, [("c", "Owen took his cup. Owen lost his job. Owen shut his eyes.")])
        self.assertEqual(wrong["gender_mismatches"][0]["character"], "Owen")
        fine = bible_check.check(bible, [("c", "Owen gave him the cup. Owen took her coat.")])
        self.assertEqual((len(fine["pronoun_conflicts"]), fine["gender_mismatches"]), (1, []))


class TranslateProject(unittest.TestCase):
    def make(self, d):
        root = Path(d)
        for n in ("chapters", "source_zh"):
            (root / n).mkdir()
        (root / "book_config.json").write_text(json.dumps({"title": "Lost and Found", "mode": "translate", "channel": "ML"}), encoding="utf-8")
        (root / "glossary.json").write_text(json.dumps({"积分": "Points", "灵气": "Qi"}, ensure_ascii=False), encoding="utf-8")
        (root / "story-bible.md").write_text(
            "# Story Bible\n## GENDER LOCK\n| Character | Gender | Pronouns | Notes |\n|---|---|---|---|\n| Owen | F | she/her | lead |\n", encoding="utf-8")
        (root / "source_zh" / "ch1.md").write_text("他花了五百积分。" * 100, encoding="utf-8")
        (root / "source_zh" / "ch2.md").write_text("欧文拿到二十五积分。", encoding="utf-8")
        text = "# Chapter 1: Rent\n\n" + story(1, 1250) + "\nOwen lost his job. Owen shut his eyes. Owen took his cup.\n\nWho sent you?\n"
        (root / "chapters" / "ch1.md").write_text(text, encoding="utf-8")
        return root

    def test_check_prints_why_it_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d)
            out = cli("check", root)
            self.assertEqual(out.returncode, 0, out.stderr)
            for want in ("Translation alignment: 0/1", "五百", "积分 -> Points", "Owen is locked as she", "NEEDS ATTENTION"):
                self.assertIn(want, out.stdout)
            self.assertEqual(cli("check", root, "--strict").returncode, 1)

    def test_context_has_source_terms_and_numbers(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d)
            out = cli("context", root, "--chapter", 2).stdout
            for want in ("欧文拿到二十五积分。", "积分 -> Points", "二十五", "## 7. Chinese Source", "## 8. Neighbor"):
                self.assertIn(want, out)
            self.assertNotIn("灵气 ->", out)
            self.assertIn("MISSING: no Chinese source", cli("context", root, "--chapter", 9).stdout)

    def test_markdown_glossary_pairs(self):
        with tempfile.TemporaryDirectory() as d:
            g = Path(d, "术语表.md")
            g.write_text("| 中文 | English |\n|---|---|\n| 积分 | **Points** |\n", encoding="utf-8")
            self.assertEqual(align_check.glossary_pairs(g).get("积分"), "Points")


class Version(unittest.TestCase):
    def test_one_version_everywhere(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"v(\d+\.\d+)", skill)), {webnovel.VERSION})
        self.assertIn(f"**v{webnovel.VERSION}**", (ROOT / "README.md").read_text(encoding="utf-8"))
        for f in (ROOT / "scripts").glob("*.py"):
            self.assertNotRegex(f.read_text(encoding="utf-8"), r"v[234]\.\d", f.name)


if __name__ == "__main__":
    unittest.main()
