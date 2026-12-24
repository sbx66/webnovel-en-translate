"""Tests for align_check, format_inkstone, schedule, voice_check, init_book, build_exports
and the qa_check volume report / book_config support.

Run from the skill directory:
  python3 -m unittest discover tests
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import align_check  # noqa: E402
import format_inkstone  # noqa: E402
import qa_check  # noqa: E402
import schedule  # noqa: E402
import voice_check  # noqa: E402

CLEAN = (ROOT / "tests" / "clean_chapter.md").read_text(encoding="utf-8")


def run(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)],
                          capture_output=True, text=True)


class AlignCheck(unittest.TestCase):
    ZH = "林凡获得了500积分和三千五百金币。他一下子愣住了。第十二层的BOSS还有两万血。"

    def test_cn_numerals(self):
        self.assertEqual(align_check.cn_to_int("三千五百"), 3500)
        self.assertEqual(align_check.cn_to_int("两万"), 20000)
        self.assertEqual(align_check.cn_to_int("十二"), 12)

    def test_faithful_translation_passes(self):
        en = "Lin Fan earned 500 Points and 3,500 gold. He froze. The floor-12 boss still had 20,000 HP."
        self.assertTrue(align_check.check(self.ZH, en, {"积分": "Points"})["pass"])

    def test_wrong_number_and_missing_term(self):
        r = align_check.check(self.ZH, "Lin Fan got 50 credits, 3,500 gold. Floor twelve. 20,000 HP. He froze.",
                              {"积分": "Points"})
        self.assertIn("500", r["missing_numbers"])
        self.assertTrue(r["missing_glossary_terms"])

    def test_idiom_numbers_ignored(self):
        r = align_check.check("他一心一意地等着，七上八下。", "He waited, heart pounding.")
        self.assertEqual(r["missing_numbers"], [])

    def test_folder_pairs_by_chapter_number(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d, "zh"), Path(d, "en")
            src.mkdir(), dst.mkdir()
            (src / "第12章.md").write_text(self.ZH, encoding="utf-8")
            (dst / "ch12.md").write_text("500 Points 3,500 12 20,000", encoding="utf-8")
            self.assertEqual(len(align_check.pairs(src, dst)), 1)


class FormatInkstone(unittest.TestCase):
    def test_markdown_and_quotes(self):
        out = format_inkstone.fmt("# Chapter 3: Run\n\nHe said, “**Go**...”\nnow.\n\n[Quest updated.]\n---\n")
        self.assertTrue(out.startswith("Chapter 3: Run\n\n"))
        self.assertIn('He said, "Go…" now.', out)
        self.assertIn("\n\n[Quest updated.]", out)
        self.assertNotIn("**", out)
        self.assertNotIn("---", out)

    def test_warns_on_leftovers(self):
        self.assertTrue(format_inkstone.warnings("Certainly! Here is the next chapter."))
        self.assertTrue(format_inkstone.warnings("他说"))
        self.assertEqual(format_inkstone.warnings(format_inkstone.fmt(CLEAN)), [])


class Schedule(unittest.TestCase):
    def test_buffer_and_risk(self):
        r = schedule.plan([1600] * 10, published=8)
        self.assertEqual(r["buffer_chapters"], 2)
        self.assertEqual(r["risk"], "HIGH")
        self.assertEqual(r["chapters_below_daily_floor"], [])

    def test_milestones_and_paywall(self):
        r = schedule.plan([1500] * 20, published=2, paywall=40)
        first = r["milestones"][0]
        self.assertEqual(first["milestone"], 4000)
        self.assertTrue(first["already_in_buffer"])
        self.assertFalse(r["paywall"]["written"])
        self.assertEqual(r["paywall"]["chapters_to_go"], 38)

    def test_short_chapter_flagged(self):
        self.assertEqual(schedule.plan([1600, 900], published=2)["chapters_below_daily_floor"], [2])


class VoiceCheck(unittest.TestCase):
    def test_attribution(self):
        self.assertEqual(voice_check.speaker_of('"Go," Tess said.'), "Tess")
        self.assertEqual(voice_check.speaker_of('"Go," said Owen.'), "Owen")
        self.assertIsNone(voice_check.speaker_of('"Go," he said.'))

    def test_similar_voices_flagged(self):
        a = "\n\n".join(f'"I need the money by Friday, okay." Ana said.' for _ in range(6))
        b = "\n\n".join(f'"I need the money by Friday, okay." Bea said.' for _ in range(6))
        c = "\n\n".join(f'"Hell no! Why?" Cal shouted.' for _ in range(6))
        r = voice_check.check([a, b, c])
        pairs = [s["pair"] for s in r["too_similar"]]
        self.assertIn(["Ana", "Bea"], pairs)
        self.assertNotIn(["Ana", "Cal"], pairs)


class QaVolume(unittest.TestCase):
    def test_hook_type(self):
        self.assertEqual(qa_check.check(CLEAN)["hook_type"], "system")
        self.assertEqual(qa_check.check("He ran.\n\nWho are you?")["hook_type"], "question")

    def test_book_config_range_and_volume_report(self):
        with tempfile.TemporaryDirectory() as d:
            book = Path(d)
            (book / "book_config.json").write_text(json.dumps({"words_per_chapter": [100, 300]}), encoding="utf-8")
            ch = book / "chapters"
            ch.mkdir()
            for n in (1, 2, 10):
                (ch / f"ch{n}.md").write_text(CLEAN, encoding="utf-8")
            self.assertEqual(qa_check.find_book_config(ch)[:2], (100, 300))
            p = run("qa_check.py", ch)
            self.assertIn("Using word range 100-300", p.stdout)
            self.assertIn("VOLUME REPORT", p.stdout)
            self.assertIn("RESULT: PASS", p.stdout)
            self.assertLess(p.stdout.index("ch2.md"), p.stdout.index("ch10.md"))
            self.assertIn("Same hook type 'system' 3 chapters in a row", p.stdout)

    def test_cjk_keyed_glossary(self):
        with tempfile.TemporaryDirectory() as d:
            g = Path(d, "g.json")
            g.write_text(json.dumps({"积分": "Points"}, ensure_ascii=False), encoding="utf-8")
            exact, _ = qa_check.load_glossary(g)
        self.assertEqual(exact, ["Points"])


class InitAndExport(unittest.TestCase):
    def test_init_book_scaffold_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p = run("init_book.py", "My Test Book", "--mode", "translate", "--channel", "fl", "--dir", d)
            self.assertEqual(p.returncode, 0, p.stderr)
            root = Path(d, "my-test-book")
            for f in ("story-bible.md", "outline.md", "pitch-pack.md", "glossary.json", "book_config.json"):
                self.assertTrue((root / f).exists(), f)
            self.assertTrue((root / "source_zh").is_dir())
            cfg = json.loads((root / "book_config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["channel"], "FL")
            self.assertEqual(run("init_book.py", "My Test Book", "--channel", "fl", "--dir", d).returncode, 1)

    def test_build_exports_includes_all_references(self):
        p = run("build_exports.py")
        self.assertEqual(p.returncode, 0, p.stderr)
        pack = (ROOT / "exports" / "knowledge-pack.md").read_text(encoding="utf-8")
        for ref in (ROOT / "references").glob("*.md"):
            self.assertIn(f'<a id="{ref.name}"></a>', pack)
        prompt = (ROOT / "exports" / "system-prompt.md").read_text(encoding="utf-8")
        self.assertNotIn("./references/", prompt)


if __name__ == "__main__":
    unittest.main()
