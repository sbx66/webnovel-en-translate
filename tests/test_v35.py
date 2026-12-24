"""Regression tests for v3.5: problems found by running the tools on a real 19-chapter serial."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import blind_compare  # noqa: E402
import continuity  # noqa: E402
import format_inkstone  # noqa: E402
import qa_check  # noqa: E402
import story_graph  # noqa: E402
import webnovel  # noqa: E402
from story_text import story  # noqa: E402


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "webnovel.py"), *map(str, args)],
                          capture_output=True, text=True)


NOTES = """# 连续性手记

## 时间线
- 第1章：周四，雨。

## 钱
- 银行约 $71,300

## 谁知道什么
- Felix：不知道系统

## 第2章
- F007 灯塔的备用钥匙配好
- Tess 说「You promised me a favor. Bring the ladder.」

## 2026-12-22 第5章
- 只剩 $12，结尾：「So where is the other half of it?」

## 连读回改
- 第3章删掉一句

## 第6章
- $48,000 到账。台词「This line was cut from the text.」

## 第7章
- 未来的事
"""


def book(d, config=None):
    root = Path(d)
    for n in ("正文", "设定/角色", "大纲", "追踪"):
        (root / n).mkdir(parents=True)
    (root / "设定/角色/Owen Ruiz.md").write_text("姓名：Owen Ruiz\n性别：男\n角色定位：主角，第一人称叙述者\n", encoding="utf-8")
    (root / "设定/角色/Tess Novak.md").write_text("姓名：Tess Novak\n性别：女\n角色定位：女主角\n", encoding="utf-8")
    (root / "设定/术语表.md").write_text("| 中文 | 正文写法 | 说明 |\n|---|---|---|\n| 宿主 | Host（大写，仅弹窗用） | 叙述不说 host |\n", encoding="utf-8")
    (root / "大纲/细纲_第001章.md").write_text("## 细纲（第 1 章）\n- 字数目标：8000 字\n", encoding="utf-8")
    (root / "大纲/细纲_第007章.md").write_text("## 细纲（第 7 章）\n- 字数目标：1,500–1,900 英文词\n- F007\n", encoding="utf-8")
    (root / "追踪/连续性手记.md").write_text(NOTES, encoding="utf-8")
    (root / "追踪/上下文.md").write_text("## 当前位置\n- 当前章：第2章\n- 余额 $999,999\n", encoding="utf-8")
    if config:
        (root / "book_config.json").write_text(json.dumps(config), encoding="utf-8")
    return root


class NoBlankLines(unittest.TestCase):
    TEXT = "# Chapter 1\n" + story(3, 400, "Who sent you?").replace("\n\n", "\n")

    def test_scored_like_the_same_text_with_blank_lines(self):
        flat = qa_check.check(self.TEXT)
        spaced = qa_check.check("# Chapter 1\n\n" + story(3, 400, "Who sent you?"))
        self.assertEqual(flat["appeal"]["score"], spaced["appeal"]["score"])
        self.assertEqual(flat["hook_type"], "question")
        self.assertTrue(flat["issues"]["missing_blank_lines"])
        self.assertFalse(spaced["issues"]["missing_blank_lines"])

    def test_export_keeps_paragraphs_apart(self):
        self.assertGreater(format_inkstone.fmt(self.TEXT).count("\n\n"), 10)

    def test_hard_wrapped_prose_is_left_alone(self):
        wrapped = "\n".join(["Owen leaned the ladder against a wall that had not", "been painted since the year the ferry stopped and"] * 5)
        self.assertFalse(qa_check.needs_blank_lines(wrapped))


class HooksAndTargets(unittest.TestCase):
    def test_figure_reveal_and_quiet_hooks(self):
        self.assertEqual(qa_check.hook_type(["At the bottom, in letters meant for a birthday card: $31,500.", "I counted the zeros with my thumb."]), "reveal")
        self.assertEqual(qa_check.hook_type(["Me: did they ever give you a key?", "The dots came back.", "Omar: what key"]), "unclear")
        self.assertEqual(qa_check.hook_type(["He turned off the light and slept well."]), "none")
        self.assertNotEqual(qa_check.hook_type(["He paid the landlord $7,400."]), "reveal")

    def test_word_target_from_outline(self):
        t = qa_check.parse_word_target
        self.assertEqual(t("- 字数目标：1,500–1,900 英文词"), (1500, 1900))
        self.assertEqual(t("- 字数目标：约 2,000 英文词"), (1600, 2400))
        self.assertEqual(t("Word target: 1500-1900"), (1500, 1900))
        self.assertIsNone(t("- 字数目标：8000 字"))

    def test_long_chapter_is_a_note_and_short_is_a_fail(self):
        long, short = qa_check.check(story(1, 1300), wc_range=(500, 900)), qa_check.check(story(1, 600))
        self.assertTrue(long["pass"])
        self.assertTrue(any("over" in x for x in long["review"]))
        self.assertFalse(short["pass"])

    def test_scores_never_decide_the_result(self):
        slop = story(1, 1300) + "\n\nA tapestry, a testament, a vibrant, pivotal, crucial landscape. " * 1 + " ".join(
            f"Delve {i} into the tapestry." for i in range(60))
        r = qa_check.check(slop)
        self.assertGreater(r["ai_score"], qa_check.AI_PASS)
        self.assertTrue(r["pass"])
        self.assertTrue(any("AI-tell" in x for x in r["review"]))

    def test_host_follows_the_glossary(self):
        panel = "[The Host has insufficient earned funds.]"
        self.assertTrue(qa_check.check(panel)["issues"]["mistranslation_traps"])
        self.assertEqual(qa_check.check(panel, allow_host=True)["issues"]["mistranslation_traps"], [])
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(qa_check.host_allowed(book(d) / "设定/术语表.md"))


class Notes(unittest.TestCase):
    def test_context_carries_state_lead_card_and_outline_target(self):
        with tempfile.TemporaryDirectory() as d:
            root = book(d)
            (root / "正文/第006章_X.md").write_text("# Six\n\n" + story(6, 300), encoding="utf-8")
            pack = webnovel.build_context_pack(webnovel.resolve_project(root), 7)
        for want in ("1500–1900", "Point of view: first person, told by Owen", "### Owen Ruiz", "只剩 $12", "$48,000 到账", "连读回改",
                     "$71,300", "不知道系统", "F007 灯塔的备用钥匙", "Skipped 上下文.md"):
            self.assertIn(want, pack)
        self.assertNotIn("未来的事", pack)
        self.assertNotIn("$999,999", pack)
        self.assertLess(pack.index("$48,000 到账"), pack.index("只剩 $12"))
        self.assertLess(pack.index("只剩 $12"), pack.index("$71,300"))

    def test_budget_names_what_it_leaves_out(self):
        with tempfile.TemporaryDirectory() as d:
            text = continuity.notes_for_chapter(webnovel.resolve_project(book(d)), 7, budget=60)
        self.assertIn("Left out to save space", text)

    def test_quotes_survive_dialogue_tags_and_cuts_are_reported(self):
        chapters = [(2, '"You promised me a favor," I said. "Bring the ladder."'), (5, '"So where," Omar said, "is the other half of it?"'),
                    (6, "Nothing here.")]
        with tempfile.TemporaryDirectory() as d:
            c = continuity.check(webnovel.resolve_project(book(d)), chapters)
        self.assertEqual([(q["chapter"], q["quote"]) for q in c["quotes_not_in_chapter"]], [(6, "This line was cut from the text.")])
        self.assertEqual(c["stale_cards"][0]["file"], "上下文.md")

    def test_missing_entry_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            c = continuity.check(webnovel.resolve_project(book(d)), [(1, "a"), (4, "b"), (6, "c")])
        self.assertEqual(c["chapters_without_notes"], [4])


class LedgerAndKnowledge(unittest.TestCase):
    def test_ledger_arithmetic(self):
        head = "| 章 | 账户 | 变动 | 余额 |\n|---|---|---|---|\n"
        good = head + "| 1 | Cash | +60 | $60 |\n| 1 | Bank | 0 | 1,000 |\n| 2 | Cash | −12.50 | 47.50 |\n| 2 | Bank | +$500 | 1,500 |\n"
        self.assertEqual(continuity.check_ledger([good]), (4, []))
        n, errors = continuity.check_ledger([good.replace("47.50 |", "57.50 |")])
        self.assertEqual((len(errors), errors[0]["expected"]), (1, 47.5))

    def test_template_is_readable_by_the_checker(self):
        self.assertEqual(continuity.check_ledger([continuity.TEMPLATE]), (2, []))
        self.assertEqual(continuity.check_knowledge([continuity.TEMPLATE], [])[0], 1)

    def test_secret_spoken_too_early(self):
        table = "| 秘密 | 关键词 | 谁知道 |\n|---|---|---|\n| 系统 | the panel, 10x | Owen (第1章)，Tess（第5章） |\n"
        early = '"Is it the panel again?" Tess said.\n\n"Forget the panel," Owen said.\n\n"The panel?" Felix asked.\n\nThe panel blinked.'
        n, hits = continuity.check_knowledge([table], [(3, early), (6, '"Show me the panel," Tess said.')])
        self.assertEqual((n, [(h["chapter"], h["speaker"]) for h in hits]), (1, [(3, "Tess"), (3, "Felix")]))

    def test_ledger_error_fails_the_whole_check(self):
        with tempfile.TemporaryDirectory() as d:
            root = book(d)
            (root / "正文/第001章_X.md").write_text("# One\n\n" + story(1, 1300, "Who sent you?"), encoding="utf-8")
            (root / "追踪/账本.md").write_text("## 账本\n| 章 | 账户 | 变动 | 余额 |\n|---|---|---|---|\n| 1 | A | 0 | 10 |\n| 1 | A | +5 | 20 |\n", encoding="utf-8")
            out = cli("check", root, "--strict")
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("[FAIL] ledger", out.stdout)
        self.assertIn("Buffer: not calculated", out.stdout)

    def test_evidence_sheet(self):
        with tempfile.TemporaryDirectory() as d:
            root = book(d)
            (root / "正文/第006章_X.md").write_text("# Six\n\nThe screen said $48,000. I sat down.\n", encoding="utf-8")
            out = cli("continuity", root, "--chapter", 6).stdout
        for want in ("The screen said $48,000.", "只剩 $12", "This line was cut"):
            self.assertIn(want, out)


class TrackingForeshadowing(unittest.TestCase):
    def test_seven_column_table_and_later_resolution(self):
        outline = "## 本卷伏笔\n| 编号 | 伏笔 | 埋在第几章 | 预计第几章收 |\n|---|---|---|---|\n| F001 | 旧船票 | 第1章 | 第9章 |\n"
        track = ("# 伏笔当前状态\n| ID | 内容 | 埋设章 | 计划回收章 | 状态 | 重要度 | 最近变更章 |\n|---|---|---|---|---|---|---|\n"
                 "| F001 | 旧船票 | 第1章 | — | 已回收 | 高 | 第8章 |\n| F002 | 哥哥是船长 | 第1章 | 第12章 | 已埋 | 高 | 第1章 |\n")
        one, two = story_graph.parse_foreshadowing([outline, track])
        self.assertTrue(one["resolved"])
        self.assertEqual((two["setup"], two["planted"], two["target_max"], two["resolved"]), ("哥哥是船长", 1, 12, False))


class BlindCompare(unittest.TestCase):
    def test_sheets_hide_the_answer_and_swap_the_order(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "old.md").write_text("# Old Title\nHe ran “fast”.\nHe fell.\nHe rose.\nHe bled.\nHe hid.\nHe won.", encoding="utf-8")
            (root / "new.md").write_text("# New Title\n\nShe ran.\n\nShe won.", encoding="utf-8")
            out = root / "cmp"
            self.assertEqual(cli("compare", root / "old.md", root / "new.md", "--out", out).returncode, 0)
            one, two = (out / "read_1.md").read_text(encoding="utf-8"), (out / "read_2.md").read_text(encoding="utf-8")
            key = json.loads((out / "key.json").read_text(encoding="utf-8"))["sheets"]
            self.assertEqual(cli("compare", root / "old.md", root / "new.md", "--out", out).returncode, 1)
        for sheet in (one, two):
            self.assertNotIn("Title", sheet)
            self.assertNotIn("old", sheet.lower().replace("told", ""))
        self.assertEqual(key["1"]["A"], key["2"]["B"])
        self.assertEqual(one.index("He ran") < one.index("She ran"), key["1"]["A"] == "old")

    def test_only_a_choice_that_survives_the_swap_counts(self):
        key = {"1": {"A": "old", "B": "new"}, "2": {"A": "new", "B": "old"}}
        self.assertIn("NEW preferred", blind_compare.reveal(key, [("1", "B"), ("2", "A")])["verdict"])
        self.assertIn("NO CLEAR", blind_compare.reveal(key, [("1", "A"), ("2", "A")])["verdict"])
        self.assertIn("INCOMPLETE", blind_compare.reveal(key, [("1", "A")])["verdict"])


if __name__ == "__main__":
    unittest.main()
