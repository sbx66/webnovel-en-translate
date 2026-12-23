"""Regression tests for the unified CLI and story tools.

Covers: title_check, story_graph, webnovel unified CLI (doctor/check/titles/context/dashboard/contract),
first-person voice_check, directory-mode bible_check, FL channel payoff, MATTR, restrained hooks,
and format_inkstone --keep-italic / Delta false-positive fix.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import bible_check  # noqa: E402
import character_cards  # noqa: E402
import format_inkstone  # noqa: E402
import manuscript_analyze  # noqa: E402
import qa_check  # noqa: E402
import story_graph  # noqa: E402
import title_check  # noqa: E402
import voice_check  # noqa: E402
from story_text import story  # noqa: E402

CLEAN = (ROOT / "tests" / "clean_chapter.md").read_text(encoding="utf-8")


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "webnovel.py"), *map(str, args)],
        capture_output=True, text=True,
    )


class TitleCheckTests(unittest.TestCase):
    def test_strong_ml_and_fl_book_titles(self):
        ml = title_check.score_book_title("10,000x Tip Rebate: Every Dollar Comes Back", "ML")
        fl = title_check.score_book_title("Rejected by the Alpha, Claimed by the Lycan King", "FL")
        self.assertGreaterEqual(ml["score"], 85)
        self.assertEqual(ml["verdict"], "STRONG")
        self.assertGreaterEqual(fl["score"], 85)
        self.assertTrue(fl["mobile_42_preview"].endswith("…"))

    def test_ai_cliche_book_title_penalized(self):
        bad = title_check.score_book_title("Echoes of Destiny: Shadows of the Awakening", "ML")
        self.assertEqual(bad["parts"]["specificity"], 0)
        self.assertEqual(bad["verdict"], "REWORK")

    def test_title_case_rules(self):
        self.assertEqual(title_check.check_title_case("Eleven Dollars and Thirty-Eight Cents"), [])
        issues = title_check.check_title_case("Return Of The broken King")
        self.assertTrue(any("Of" in x for x in issues))
        self.assertTrue(any("broken" in x for x in issues))

    def test_chapter_title_cliches_spoilers_and_streaks(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            samples = [
                ("ch1.md", "# Chapter 1: A New Beginning\n\nBody."),
                ("ch2.md", "# Chapter 2: Kyle Gets Fired\n\nBody."),
                ("ch3.md", "# Chapter 3: The Car\n\nBody."),
                ("ch4.md", "# Chapter 4: The Shop\n\nBody."),
                ("ch5.md", "# Chapter 5: The Deal\n\nBody."),
                ("ch6.md", "# Chapter 6: The Office\n\nBody."),
            ]
            files = []
            for name, content in samples:
                f = p / name
                f.write_text(content, encoding="utf-8")
                files.append(f)
            r = title_check.check_chapter_titles(files)
            self.assertFalse(r["pass"])
            joined = "\n".join(r["issues"])
            self.assertIn("AI cliché", joined)
            self.assertIn("spoiler", joined)
            self.assertIn("Monotonous 'The + Noun'", joined)


class StoryGraphTests(unittest.TestCase):
    BIBLE_WITH_THREADS = """# Story Bible
## GENDER LOCK
| Character | Gender | Pronouns | Notes |
| :--- | :--- | :--- | :--- |
| Nate | Male | he/him | lead |
| Dev | Male | he/him | singer |

## Foreshadowing
| ID | Priority | Setup | Planted | Payoff target | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| F-01 | P1 | Missing ledger | [Ch.1] | Ch.2 | Open |
| F-02 | P2 | Rooftop key | [Ch.2] | Ch.5 | Open |
| F-03 | P2 | Paid off hook | [Ch.1] | Ch.2 | Resolved |
"""

    def test_overdue_due_soon_and_cooling(self):
        flat = "It was a quiet afternoon in the room. Nothing much happened at the table."
        chapters = [
            ("ch1.md", flat + " Nate Dev."),
            ("ch2.md", flat + " Nate Dev."),
            ("ch3.md", flat + " Nate."),
            ("ch4.md", flat + " Nate."),
        ]
        r = story_graph.analyze(self.BIBLE_WITH_THREADS, chapters)
        self.assertEqual([t["id"] for t in r["overdue_foreshadowing"]], ["F-01"])
        self.assertEqual([t["id"] for t in r["due_soon_foreshadowing"]], ["F-02"])
        self.assertTrue(r["dry_streaks"])

    def test_chinese_volume_outline_foreshadowing_and_dormancy(self):
        bible_only_chars = """# Story Bible
## GENDER LOCK
| Character | Gender | Pronouns | Notes |
| :--- | :--- | :--- | :--- |
| Nate | Male | he/him | lead |
| Dev | Male | he/him | singer |
"""
        outline = """## 本卷伏笔
| 编号 | 伏笔 | 埋在第几章 | 预计第几章收 |
|---|---|---|---|
| F001 | 母亲旧名片 | 第1章 | 第2卷 |
| F002 | 假账线索 | 第1章 | 第13章 |
"""
        chapters = [(f"ch{i}.md", f"Nate worked hard in chapter {i}." + (" Dev sang." if i <= 2 else ""))
                    for i in range(1, 14)]
        r = story_graph.analyze(bible_only_chars, chapters, [outline])
        # Volume-level '第2卷' must not false-trigger overdue at Ch.13
        self.assertEqual(r["overdue_foreshadowing"], [])
        self.assertEqual([t["id"] for t in r["due_soon_foreshadowing"]], ["F002"])
        self.assertEqual(r["dormant_characters"][0]["character"], "Dev")


class CoreUpgradesV3Tests(unittest.TestCase):
    def test_restrained_hooks_align_with_appeal(self):
        ch = '"We have a problem," Nate said, counting $50.\n\nAnd Queens Operations meant one guy.\n\nKyle Brandt.'
        r = qa_check.check(ch)
        self.assertEqual(r["hook_type"], "reveal")
        self.assertEqual(r["appeal"]["parts"]["ending"], 25)

    def test_fl_channel_payoff_and_mattr(self):
        fl_scene = (
            '"I reject you as my mate," Alpha Kane said.\n\n'
            'Luna unclasped the bracelet, signed the divorce papers, and walked out while he froze in regret.'
        )
        r_fl = qa_check.check(fl_scene, channel="FL")
        self.assertEqual(r_fl["channel"], "FL")
        self.assertEqual(r_fl["appeal"]["parts"]["payoff"], 20)

        repetitive = ("The dark shadow moved across the dark room toward the dark door. " * 45)
        r_rep = qa_check.check(repetitive)
        self.assertTrue(r_rep["issues"]["low_lexical_diversity"])

    def test_voice_first_person_and_no_fake_speakers(self):
        text = "\n\n".join([
            '"Get out of my kitchen," Mrs. Tran said.',
            '"On my way," I said.',
            'My hands were cold. "Still raining."',
            'Never mind the noise. "Sure," I told her.',
        ] * 3)
        r = voice_check.check([text], min_lines=3, narrator="Nate")
        self.assertIn("Nate", r["profiles"])
        self.assertIn("Mrs. Tran", r["profiles"])
        self.assertNotIn("My", r["profiles"])
        self.assertNotIn("Never", r["too_few_lines"])

    def test_bible_directory_cards_and_dead_character(self):
        with tempfile.TemporaryDirectory() as d:
            bdir = Path(d, "设定")
            (bdir / "角色").mkdir(parents=True)
            (bdir / "角色" / "Arthur.md").write_text("姓名：Arthur Pendelton\n性别：男\n状态：已死亡\n", encoding="utf-8")
            (bdir / "角色" / "Ivy.md").write_text("姓名：Ivy Lam\n性别：女\n", encoding="utf-8")
            btxt = bible_check.load_bible_text(bdir)
            r = bible_check.check(btxt, [("ch5.md", "Ivy opened the cart. Arthur walked down the street.")])
            self.assertEqual(r["dead_reappearances"][0]["character"], "Arthur Pendelton")

    def test_format_inkstone_keep_italic_and_delta_word_ok(self):
        src = "# Ch 1\n\nHe flew Delta Airlines. *Your mother was a regular.*\n"
        kept = format_inkstone.fmt(src, keep_italic=True)
        stripped = format_inkstone.fmt(src, keep_italic=False)
        self.assertIn("*Your mother was a regular.*", kept)
        self.assertNotIn("*Your mother", stripped)
        self.assertEqual(format_inkstone.warnings(kept), [])


class UnifiedCliTests(unittest.TestCase):
    def test_end_to_end_cli_pipeline_and_bind(self):
        with tempfile.TemporaryDirectory() as d:
            p = run_cli("init", "Infinite Tip System", "--channel", "ml", "--dir", d)
            self.assertEqual(p.returncode, 0, p.stderr)
            book = Path(d, "infinite-tip-system")
            body = CLEAN.split("\n", 1)[1]
            (book / "chapters" / "ch1.md").write_text("# Chapter 1: Eleven Dollars\n\n" + "\n\n".join([body] * 7), encoding="utf-8")
            (book / "story-bible.md").write_text(
                "# Story Bible\n## GENDER LOCK\n| Character | Gender | Pronouns | Notes |\n|---|---|---|---|\n"
                "| Nate Ruiz | M | he/him | lead |\n| Ivy | F | she/her | lead |\n",
                encoding="utf-8",
            )

            self.assertEqual(run_cli("doctor", book).returncode, 0)
            chk = run_cli("check", book)
            self.assertEqual(chk.returncode, 0, chk.stderr)
            self.assertIn("Quality Gate", chk.stdout)

            tit = run_cli("titles", book)
            self.assertEqual(tit.returncode, 0)
            self.assertIn("STRONG", tit.stdout)

            ctx = run_cli("context", book, "--chapter", "2")
            self.assertEqual(ctx.returncode, 0)
            self.assertIn("Neighbor Ch.1", ctx.stdout)

            dash = book / "dashboard.html"
            self.assertEqual(run_cli("dashboard", book, "--out", dash).returncode, 0)
            self.assertTrue(dash.exists() and "<svg" in dash.read_text(encoding="utf-8"))

            con = run_cli("contract", book)
            self.assertEqual(con.returncode, 0)
            self.assertIn("Golden Three Chapters", con.stdout)

            # Interactive menu: default no-subcommand & --choice dispatch
            menu_list = run_cli(book, "--list")
            self.assertEqual(menu_list.returncode, 0, menu_list.stderr)
            self.assertIn("Interactive Feature Menu", menu_list.stdout)
            self.assertIn("[3] Golden Three Funnel Audit", menu_list.stdout)

            menu_pick = run_cli(book, "--choice", "6")
            self.assertEqual(menu_pick.returncode, 0, menu_pick.stderr)
            self.assertIn("Book Title Audit", menu_pick.stdout)


class CharacterCardsTests(unittest.TestCase):
    def test_auto_discovers_living_characters_skips_brands_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ch_dir = root / "chapters"
            cards_dir = root / "characters"
            ch_dir.mkdir()
            cards_dir.mkdir()
            # Existing handwritten card mentioning alias 'Nathaniel'
            handwritten = "# Character Card: Nate\n- **Name**: Nate (Nathaniel)\n- **Role**: Handwritten Lead\n"
            (cards_dir / "Nate.md").write_text(handwritten, encoding="utf-8")

            sample = (
                '# Chapter 1: Prince Street\n\n'
                '"Those are your drivers," Mrs. Tran said. She wiped the counter. Tran sighed.\n\n'
                'Casio calculators sat on Prince Street. Casio was cheap. Casio worked. Velo Fleet drove past Velo Fleet.\n\n'
                '"Everybody got one," Jae said. He folded the paper. Jae nodded at Nate. Nathaniel nodded back.\n\n'
                'Mrs. Tran shook her head. "Come back tomorrow," Mrs. Tran told Jae.\n'
            )
            (ch_dir / "ch1.md").write_text(sample, encoding="utf-8")

            r = character_cards.sync_cards(ch_dir, None, cards_dir, min_mentions=3, narrator="Nate", write=True)
            found_names = [c["name"] for c in r["characters"]]
            self.assertIn("Mrs. Tran", found_names)
            self.assertIn("Jae", found_names)
            # Merged 'Tran' into 'Mrs. Tran', skipped 'Casio', 'Prince', 'Velo', and alias 'Nathaniel'
            self.assertNotIn("Tran", found_names)
            self.assertNotIn("Casio", found_names)
            self.assertNotIn("Prince", found_names)
            self.assertNotIn("Nathaniel", found_names)
            self.assertTrue((cards_dir / "Mrs. Tran.md").exists())
            self.assertTrue((cards_dir / "Jae.md").exists())
            # Never overwrite existing handwritten card
            self.assertEqual((cards_dir / "Nate.md").read_text(encoding="utf-8"), handwritten)
            # Running a second time finds 0 missing cards
            r2 = character_cards.sync_cards(ch_dir, None, cards_dir, min_mentions=3, narrator="Nate", write=False)
            self.assertEqual(r2["discovered_count"], 0)


class GoldenThreeAndAnalyzeTests(unittest.TestCase):
    def test_golden_three_strong_vs_weak_funnel(self):
        body = CLEAN.split("\n", 1)[1]
        strong_c1 = "# Ch 1\n\n" + body + "\n\n" + story(1, 1100, "[Tip Jar System bound.]")
        strong_c2 = '# Ch 2\n\n"$113,800 hit my account," Nate said, staring at the locked tier penalty.\n\n' + story(2, 1250, "Who sent the threat?")
        strong_c3 = '# Ch 3\n\n"Pay the rent fine," Nate told him.\n\n' + story(3, 1250, "Kyle Brandt deactivated his account.")
        triples_strong = [
            (1, "ch1.md", strong_c1, qa_check.check(strong_c1)),
            (2, "ch2.md", strong_c2, qa_check.check(strong_c2)),
            (3, "ch3.md", strong_c3, qa_check.check(strong_c3)),
        ]
        g_strong = manuscript_analyze.audit_golden_three(triples_strong, "ML")
        self.assertGreaterEqual(g_strong["score"], 85)
        self.assertEqual(g_strong["verdict"], "CHECKLIST STRONG")

        flat = "# Ch\n\nHe woke up and looked at the sunny sky. Nothing happened all afternoon.\n\nHe drifted off to sleep."
        triples_weak = [(i, f"ch{i}.md", flat, qa_check.check(flat)) for i in (1, 2, 3)]
        g_weak = manuscript_analyze.audit_golden_three(triples_weak, "ML")
        self.assertLess(g_weak["score"], 50)
        self.assertEqual(g_weak["verdict"], "CHECKLIST WEAK")

    def test_analyze_range_and_subagent_windows(self):
        with tempfile.TemporaryDirectory() as d:
            run_cli("init", "Binge Test Novel", "--channel", "ml", "--dir", d)
            book = Path(d, "binge-test-novel")
            body = CLEAN.split("\n", 1)[1]
            for i in range(1, 9):
                (book / "chapters" / f"ch{i}.md").write_text(f"# Chapter {i}: Run {i}\n\n" + "\n\n".join([body] * 6), encoding="utf-8")

            g3_run = run_cli("golden3", book)
            self.assertEqual(g3_run.returncode, 0, g3_run.stderr)
            self.assertIn("Golden Three Continuous Funnel", g3_run.stdout)

            ana_run = run_cli("analyze", book, "--range", "1-7", "--window", "4", "--json")
            self.assertEqual(ana_run.returncode, 0, ana_run.stderr)
            data = json.loads(ana_run.stdout)
            self.assertEqual(data["analyzed_chapters"], 7)
            self.assertEqual(data["range"], "Ch.1-Ch.7")
            self.assertEqual(len(data["subagent_windows"]), 2)
            self.assertEqual(data["subagent_windows"][0]["chapter_range"], "Ch.1-Ch.3")
            self.assertEqual(data["subagent_windows"][1]["chapter_range"], "Ch.4-Ch.7")
            self.assertEqual(data["next_arc_seeds"]["next_chapter"], 8)


if __name__ == "__main__":
    unittest.main()
