"""Tests for v4.4: what a first-time user ran into. Everything is invented."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import bible_check  # noqa: E402
import manuscript_analyze as ma  # noqa: E402
import season  # noqa: E402
import story_graph  # noqa: E402
import thrills  # noqa: E402
import webnovel  # noqa: E402
from auto_agents import Agents, Book, aw, call, chapter, run, tasks_in  # noqa: E402

TABLE = """
## Characters & Voice
| Name | Role / Stance | Motivation | Voice fingerprint | Relationships | Status & Source |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Dale Mercer | boss | money | Clipped, never says please | - | - |

## Locations & Factions
| Name | Type | Notes | Source |
| :--- | :--- | :--- | :--- |
| Constance | tug | old | Ch.1 |

## Foreshadowing
| ID | Priority | Setup | Planted | Payoff target | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `F-01` | P1 | who sent the first refund |  Ch.1 | Ch.2 | Planned |
| F-02 | P1 | the second user | Ch.1 | Ch.20 | Planned |
"""


def cli(*args):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


class Settles(Agents):
    ids = ["F-01"]

    def close(self, text):
        return {**super().close(text), "settled": self.ids}


class Threads(Book):
    def setUp(self):
        super().setUp()
        self.bible = self.book / "story-bible.md"
        self.bible.write_text(self.bible.read_text(encoding="utf-8") + TABLE, encoding="utf-8")

    def test_an_answered_thread_is_closed_in_the_authors_table(self):
        before = self.bible.read_text(encoding="utf-8")
        a = Settles()
        self.assertIn("STATE: DONE", run(self.book, a)[1])
        self.assertIn("F-02: the second user", a.tasks["close"][0][1])
        self.assertEqual(self.bible.read_text(encoding="utf-8"), before.replace("Ch.2 | Planned |", "Ch.2 | Resolved (Ch.1) |"))
        self.assertIn("标成已回收：F-01", self.read("_auto/ch001/report.md"))

    def test_an_unknown_id_is_sent_back(self):
        a = Settles()
        a.ids = ["F-77"]
        with self.assertRaises(AssertionError) as e:
            run(self.book, a)
        self.assertIn("only IDs from the author's foreshadowing table (F-01, F-02)", str(e.exception))

    def test_written_again_without_the_answer_it_is_open_again(self):
        text = TABLE.replace("Ch.2 | Planned |", "Ch.2 | Resolved (Ch.3) |")
        self.assertEqual(story_graph.settle_rows(text, 3, set()), (TABLE, ["F-01"]))
        self.assertEqual(story_graph.settle_rows(text, 4, set()), (text, []))
        zh = "## 伏笔\n| 编号 | 伏笔 | 埋在第几章 | 预计第几章收 | 状态 |\n|---|---|---|---|---|\n| 1 | 谁 | 1 | 2 | 未回收 |\n"
        done, ids = story_graph.settle_rows(zh, 2, {"1"}, zh=True)
        self.assertEqual(ids, ["1"])
        self.assertTrue(story_graph.parse_foreshadowing([done])[0]["resolved"])

    def test_the_task_book_separates_due_from_later(self):
        pack = webnovel.build_context_pack(webnovel.resolve_project(self.book), 1)
        due, later = pack.split("**Overdue, or due by Ch.3:**")[1].split("**Open, not due yet")
        self.assertIn("F-01", due)
        self.assertNotIn("F-02", due)
        self.assertIn("F-02", later)

    def test_the_english_editor_gets_the_voices_of_the_table(self):
        a = Agents()
        run(self.book, a)
        self.assertIn("Dale Mercer: Clipped, never says please", a.tasks["english"][0][1])

    def test_ships_in_the_settings_are_not_missing_people(self):
        r = bible_check.check(TABLE, [("a", "The Constance, the Constance, the Constance met the Tollefson, the Tollefson, the Tollefson.")])
        self.assertEqual([w for w, _, _ in r["unrecorded_names"]], ["Tollefson"])


class Loop(Book):
    def test_a_long_paragraph_is_named(self):
        wall = " ".join(["Owen carried the box down one more flight of wet stairs and counted."] * 8)
        (self.book / "chapters/ch1.md").write_text(chapter(1).replace("\n\n", f"\n\n{wall}\n\n", 1), encoding="utf-8")
        call(self.book, "--chapter", 1)
        text = (self.book / "chapters/ch1.md").read_text(encoding="utf-8")
        ch = aw.Chapter(webnovel.resolve_project(self.book), json.loads(self.read("_auto/state.json")), 1)
        spots = [x for x in ch.script_votes(text, aw.split_heading(text)[1]) if "一整屏" in x["problem"]]
        self.assertEqual([(x["at"], x["problem"].split("：")[-1]) for x in spots], [(1, "104 词")])

    def test_a_new_scene_is_checked_again(self):
        scene = "She pulled the cord and the engine caught and Owen held the rope with both hands while the boat turned slowly. " * 5

        class Adds(Agents):
            def revise(self, text):
                return super().revise(text) + f"\n=== AFTER P3 | fixes: I1\nwhy: 加一场\n---\n{scene}"
        a = Adds()
        try:
            run(self.book, a)
        except AssertionError as e:
            self.fail(str(e)[:1500])
        self.assertTrue(any("words of new action" in t for _, t in a.tasks.get("recheck", [])), {k: len(v) for k, v in a.tasks.items()})

    def test_a_note_about_a_deleted_line_is_dropped(self):
        a = Agents()
        real = aw.season.used_in
        gone = {"who": "english", "code": "x", "family": "x", "severity": "minor", "quote": "This sentence was deleted long before the end.", "at": 3, "problem": "旧句子", "fix": ""}

        def plant(proj, n):
            plant.chapter.run.setdefault("left", []).append(gone)
            return real(proj, n)
        finish = aw.Chapter.finish

        def spy(self, *args):
            plant.chapter = self
            return finish(self, *args)
        aw.season.used_in, aw.Chapter.finish = plant, spy
        try:
            run(self.book, a)
        finally:
            aw.season.used_in, aw.Chapter.finish = real, finish
        text = self.read("_auto/ch001/report.md")
        self.assertNotIn("旧句子", text)
        self.assertIn("另有 1 条说的句子后来已经改掉", text)

    def test_after_a_fix_the_report_points_to_the_full_one(self):
        season.save(webnovel.resolve_project(self.book), {"now": {**{k: "x" for k in ("key", "core", "elsewhere")}, "zh": "圣诞节", "en": "Christmas", "date": "", "level": 1, "chapters": [1], "idea": ""}})
        a = Agents(plan=lambda t: {**json.loads(json.dumps(aw_plan())), "holiday": {"date": "Dec 24"}})
        run(self.book, a)
        self.assertIn("节日章：圣诞节（点缀）。季节模式已自动关闭", self.read("_auto/ch001/report.md"))
        run(self.book, Agents(), "--chapter", 1, "--ask", "结尾短一点")
        text = self.read("_auto/ch001/report.md")
        self.assertIn("节日章：圣诞节（点缀）", text)
        old = re.search(r"上一份交稿页（有新读者的意见）：(.+)", text).group(1)
        self.assertIn("没看过这本书的新读者怎么说", Path(old).read_text(encoding="utf-8"))


def aw_plan():
    from auto_agents import PLAN
    return PLAN


class Tools(Book):
    def test_analyze_explains_a_wrong_range(self):
        for bad in (["--range", "abc"], ["--window", "0"], ["--window", "-1"]):
            code, out = cli("analyze", self.book, *bad)
            self.assertEqual(code, 2, bad)
            self.assertNotIn("Traceback", out)
        self.assertEqual([ma.parse_range(x) for x in ("1-14", "14–1", "5", "2到4", "1:3", None)], [(1, 14), (1, 14), (5, 5), (2, 4), (1, 3), None])
        self.assertEqual(ma.parse_range("3-")[0], 3)
        self.assertGreater(ma.parse_range("3-")[1], 1000)

    def test_analyze_uses_the_seven_endings_and_the_ledger(self):
        run(self.book, Agents())
        proj = webnovel.resolve_project(self.book)
        r = ma.analyze_project(proj)
        self.assertTrue(set(r["next_arc_seeds"]["recommended_next_hook_types"]) <= set(thrills.FORMS))
        self.assertTrue({c["hook_type"] for c in r["chapters"]} <= {*thrills.FORMS, "none", "unclear"})
        led = thrills.load(thrills.ledger_path(proj))
        led["chapters"][0]["form"] = "aftertaste"
        thrills.save(thrills.ledger_path(proj), led)
        self.assertEqual(ma.analyze_project(proj)["chapters"][0]["hook_type"], "aftertaste")

    def test_the_schedule_keeps_every_deadline(self):
        item = lambda i, by: {"id": i, "what": i, "type": "", "planted": 1, "by": by, "paid": None}  # noqa: E731
        data = {"chapters": [{"n": 2, "size": "big"}], "expectations": [item("E3", 4), item("E5", 4), item("E2", 5)]}
        plan = {s["id"]: s["chapter"] for s in thrills.schedule(data, 3) if s["do"] == "pay"}
        self.assertEqual(plan, {"E3": 3, "E5": 4, "E2": 5})

    def test_chinese_titles_have_their_own_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            for t in ("离婚之后", "重生：旧港", "My System Novel", "！！"):
                self.assertEqual(cli("init", t, "--channel", "fl", "--dir", tmp)[0], 0, t)
            self.assertEqual({p.name for p in Path(tmp).iterdir()}, {"离婚之后", "重生-旧港", "my-system-novel", "new-book"})
            self.assertEqual(cli("check", Path(tmp) / "离婚之后")[0], 0)

    def test_no_system_advice_in_a_book_without_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            cli("init", "Harbor", "--channel", "fl", "--dir", tmp)
            pack = webnovel.build_context_pack(webnovel.resolve_project(Path(tmp) / "harbor"), 2)
            self.assertNotIn("Cheat:", pack)
            self.assertNotIn("\nglossary.json\n", pack)
        for text in ("- System panel format: none, there is no system\nA harbor. No magic, no system.", "现代港口，没有系统"):
            self.assertEqual(webnovel.opening_targets(2, text), [], text)
        self.assertIn("Cheat:", webnovel.build_context_pack(webnovel.resolve_project(self.book), 2))

    def test_both_menus_have_the_same_numbers(self):
        skill = dict(re.findall(r"^  \[(\w)\] \S+ (\S+)", (ROOT / "SKILL.md").read_text(encoding="utf-8"), re.M))
        self.assertEqual(set(skill), {k for k, _, _ in webnovel.MENU_ITEMS})
        for key, label, _ in webnovel.MENU_ITEMS:
            self.assertTrue(set(skill[key]) & set(label.split()[0]), (key, label, skill[key]))
        self.assertIn("选一个节日", cli("menu", self.book, "--choice", "s")[1])


class Holidays(Book):
    TODAY = date(2026, 12, 1)

    def test_other_names(self):
        for want, key in (("xmas", "christmas"), ("平安夜", "christmas_eve"), ("Christmas Eve", "christmas_eve"), ("过年", "lunar_new_year"), ("国庆", "national_day_cn"),
                          ("中秋", "mid_autumn"), ("July 4th", "independence_day"), ("Christmas", "christmas")):
            self.assertEqual((season.find(want, self.TODAY) or [{"key": None}])[0]["key"], key, want)
        self.assertIsNone(season.find("Chrismas", self.TODAY))
        self.assertIn("圣诞节", season.similar("Chrismas", self.TODAY))
        self.assertIn("你是不是想说：", cli("season", self.book, "--pick", "Chrismas")[1])

    def test_every_name_means_one_day(self):
        names = [(x, h["key"]) for h in season.HOLIDAYS for x in set(season._names(h))]
        self.assertEqual(len({n for n, _ in names}), len(names))

    def test_wrong_numbers_and_two_choices(self):
        self.assertEqual(cli("season", self.book, "--pick", "Christmas", "--published", "-3")[0], 2)
        self.assertEqual(cli("season", self.book, "--pick", "Christmas", "--custom", "Founders")[0], 2)

    def test_reminders_come_as_one_line(self):
        lines = season.reminder(webnovel.resolve_project(self.book), date(2026, 12, 20))
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].count("启用特殊季节模式"), 1)
        self.assertIn("跨年夜", lines[0])


if __name__ == "__main__":
    unittest.main()
