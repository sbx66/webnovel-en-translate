"""Tests for v4.0: the automatic writing loop. All agents and all text are invented."""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_agents import PLAN, Agents, Book, aw, call, chapter, make_book, run, tasks_in, words_of  # noqa: E402

PARAS = ['"You owe me for the kettle," Dale said.', "Owen counted nine dollars on the hood of the van, twice, and it stayed nine.",
         "The crew stopped loading to watch him do it.", "Nobody laughed until Dale did.", "Then the panel opened over the windshield."]


def issue(who, code, at, severity="major", **more):
    return {"who": who, "code": code, "family": aw.FAMILY.get(code, code), "severity": severity, "at": at, "quote": "", "problem": "p", "fix": "f", **more}


class Quotes(unittest.TestCase):
    def test_real_quotes_are_found(self):
        self.assertEqual(aw.locate("counted nine dollars on the hood", PARAS), 2)
        self.assertEqual(aw.locate("“You owe me for the kettle,” Dale said", PARAS), 1)
        self.assertEqual(aw.locate("'You owe me for the kettle,' Dale said.", PARAS), 1, "JSON answers use ' for speech")
        self.assertEqual(aw.locate("Owen counted nine dollars ... and it stayed nine", PARAS), 2)
        self.assertEqual(aw.locate("The crew stopped loading to watch him do this.", PARAS), 3, "one wrong word")
        self.assertEqual(aw.locate("to watch him do it. Nobody laughed until Dale did", PARAS), 3, "runs over a paragraph break")

    def test_invented_quotes_are_not(self):
        for q in ("Owen threw the kettle through the window of the van", "", "   ", "the", "He was nine and nobody owed him a van or a kettle"):
            self.assertIsNone(aw.locate(q, PARAS), q)


class Merging(unittest.TestCase):
    def kinds(self, issues, **kw):
        must, left = aw.merge(issues, **kw)
        return [m["kind"] for m in must], len(left)

    def test_two_voices_make_a_fix_and_one_does_not(self):
        self.assertEqual(self.kinds([issue("reader", "slow", 5), issue("story", "info_dump", 7)]), (["agreed"], 0))
        self.assertEqual(self.kinds([issue("reader", "slow", 5)]), ([], 1))
        self.assertEqual(self.kinds([issue("reader", "slow", 5), issue("reader", "slow", 6)]), ([], 2), "the same voice twice is one voice")

    def test_different_places_or_problems_stay_apart(self):
        self.assertEqual(self.kinds([issue("reader", "slow", 5), issue("story", "info_dump", 40)]), ([], 2))
        self.assertEqual(self.kinds([issue("reader", "slow", 5), issue("story", "too_easy", 9)]), ([], 2))
        self.assertEqual(self.kinds([issue("reader", "slow", 5), issue("story", "too_easy", 6)]), ([], 2))
        self.assertEqual(self.kinds([issue("reader", "slow", 5), issue("story", "too_easy", 5)]), (["agreed"], 0), "two people trip over the same paragraph")

    def test_a_problem_of_the_whole_chapter_joins_one_with_a_place(self):
        self.assertEqual(self.kinds([issue("reader", "weak_hook", 60), issue("story", "tidy_ending", None)]), (["agreed"], 0))

    def test_script_findings_only_count_with_a_person(self):
        self.assertEqual(self.kinds([issue("script", "cliche_body", 5)]), ([], 0))
        self.assertEqual(self.kinds([issue("script", "cliche_body", 5), issue("english", "cliche_body", 5)]), (["agreed"], 0))

    def test_errors_need_nobody_else(self):
        got, left = self.kinds([issue("facts", "money", 3, "hard", kind="fact"), issue("english", "grammar", 9, "minor", replacement="x"),
                                issue("english", "grammar", 12, "minor")])
        self.assertEqual((got, left), (["fact", "language"], 1), "a language error without a correction is an opinion")

    def test_wording_is_tried_without_asking_the_author(self):
        self.assertEqual(self.kinds([issue("english", "unnatural", 9, "minor", replacement="x"), issue("english", "repetition", 30, "minor")]), (["wording"], 1))
        self.assertEqual(self.kinds([issue("english", "unnatural", 9, "minor", replacement="x"), issue("reader", "confusing", 9)]), (["agreed"], 0))

    def test_quick_mode_takes_single_major_issues(self):
        self.assertEqual(self.kinds([issue("reader", "slow", 5), issue("reader", "confusing", 30, "minor")], everyone=True), (["agreed"], 1))


class Edits(unittest.TestCase):
    MUST = [{"id": "I1"}, {"id": "I2"}]

    def parse(self, raw):
        return aw.parse_edits(raw, PARAS, self.MUST)

    def test_all_four_kinds(self):
        edits, skipped, bad = self.parse("=== REPLACE P2-P3 | fixes: I1\nwhy: 快一点\n---\n[P2] Owen had nine dollars.\n\nThe crew watched.\n=== AFTER P5 | fixes: I1\nwhy: x\n---\n"
                                         "It said ten.\n=== DELETE P4 | fixes: I1\nwhy: x\n=== SKIP I2\nwhy: 不对")
        self.assertEqual((bad, skipped), ([], {"I2": "不对"}))
        self.assertEqual(aw.apply_edits(PARAS, edits), [PARAS[0], "Owen had nine dollars.", "The crew watched.", PARAS[4], "It said ten."])

    def test_what_a_reader_is_shown(self):
        edits = [{"op": "REPLACE", "from": 2, "to": 3, "fixes": ["I1"], "text": "New two.\n\nNew three."}, {"op": "AFTER", "from": 3, "to": 3, "fixes": ["I2"], "text": "Added."},
                 {"op": "DELETE", "from": 5, "to": 5, "fixes": ["I3"], "text": ""}, {"op": "REPLACE", "from": 1, "to": 1, "fixes": ["I4"], "text": "Fixed one."}]
        self.assertEqual(aw.places(PARAS, edits, sure={3}), [
            ("text", ["Fixed one."], ["Fixed one."], []), ("place", PARAS[1:3], ["New two.", "New three.", "Added."], [0, 1]),
            ("text", [PARAS[3]], [PARAS[3]], []), ("place", [PARAS[4]], [], [2])])
        self.assertEqual(aw.apply_edits(PARAS, edits), ["Fixed one.", "New two.", "New three.", "Added.", PARAS[3]])

    def test_every_place_is_decided_on_its_own(self):
        edits = [{"fixes": ["I1"]}, {"fixes": ["I1", "I2"]}, {"fixes": ["I3"]}]
        spots = {"1": [0], "2": [1], "3": [2]}
        lost, tie, won = ("old", False), ("=", True), ("new", True)
        self.assertEqual(aw.judge(spots, {"1": ["old", "old"], "2": ["new", "="], "3": ["new", "new"]}, edits, {"I1", "I2", "I3"}), {"1": lost, "2": won, "3": won})
        self.assertEqual(aw.judge(spots, {"1": ["old", "old"], "2": ["=", "="], "3": ["=", "="]}, edits, {"I1", "I2", "I3"}), {"1": lost, "2": ("=", False), "3": tie}, "half a fix goes back too")
        self.assertEqual(aw.judge(spots, {"1": ["old", "new"], "2": ["=", "="], "3": ["=", "old"]}, edits, {"I1", "I2", "I3"}), {"1": tie, "2": tie, "3": lost})
        self.assertEqual(aw.judge(spots, {"1": ["="], "2": ["="], "3": ["=", "="]}, edits, {"I2"}), {"1": ("=", False), "2": tie, "3": ("=", False)}, "wording has to win")

    def test_mistakes_are_named(self):
        for raw, part in (("just some text", "no edits found"), ("=== REPLACE P9 | fixes: I1, I2\nwhy: x\n---\nNew.", "between P1 and P5"),
                          ("=== REPLACE P1 | fixes: I1\nwhy: x\n---\nNew.", "nothing was done about I2"), ("=== DELETE P1 | fixes: I7\nwhy: x", "no item I7"),
                          ("=== REPLACE P1-P2 | fixes: I1\nwhy: x\n---\nA.\n=== DELETE P2 | fixes: I2\nwhy: x", "overlaps"),
                          ("=== REPLACE P1 | fixes: I1, I2\nwhy: x", "new text is missing"), ("=== SKIP I1\n=== SKIP I2\nwhy: x", "say why")):
            self.assertIn(part, " ".join(self.parse(raw)[2]), raw)

    def test_a_rewrite_is_refused(self):
        paras = [f"Paragraph number {i}." for i in range(1, 31)]
        bad = aw.parse_edits("=== REPLACE P1-P20 | fixes: I1, I2\nwhy: x\n---\nNew.", paras, self.MUST)[2]
        self.assertIn("that is a rewrite", " ".join(bad))


class OneChapter(Book):
    def test_from_nothing_to_a_report(self):
        steps, text = run(self.book, Agents())
        self.assertEqual(steps, ["plan", "draft", "draft", "review", "revise", "compare", "newreader", "close", "STATE: DONE"])
        final, report = self.read("chapters/ch1.md"), self.read("_auto/ch001/report.md")
        self.assertTrue(final.startswith("# Chapter 1: Ten Times the Rent 1\n"))
        self.assertEqual(final.count("did not give it back"), 3)
        self.assertIn("3 个会点下一章", report)
        self.assertIn("要求 1：看戴尔求饶", report)
        self.assertIn("有 2 条意见引用对不上原文", report)
        self.assertIn("让戴尔拿走一样东西（只有一个人提，没动）", report)
        self.assertIn("## Ch.1", self.read("tracking/auto-notes.md"))
        self.assertIn("| 1 | 到账 | 中 |", self.read("tracking/thrills.md"))
        self.assertIn("report.md", text)

    def test_an_edit_the_readers_like_less_is_taken_back_but_errors_stay_fixed(self):
        run(self.book, Agents(prefer="old"))
        report = self.read("_auto/ch001/report.md")
        self.assertEqual(self.read("chapters/ch1.md").count("did not give it back"), 2, "the fact and the grammar fix")
        self.assertIn("改过，但盲比的读者更喜欢原文（更紧），已经退回", report)
        self.assertIn("1 处更喜欢原文；退回 1 处", report)

    def test_a_tie_keeps_the_edit(self):
        for prefer in ("A", "="):  # "A" on both sheets is a liking for the first text, not for a version
            with self.subTest(prefer), tempfile.TemporaryDirectory() as tmp:
                self.book = make_book(tmp)
                run(self.book, Agents(prefer=prefer))
                self.assertEqual(self.read("chapters/ch1.md").count("did not give it back"), 3)
                self.assertIn("1 处看不出明显差别", self.read("_auto/ch001/report.md"))

    def test_an_item_fixed_in_one_place_and_not_in_another(self):
        said = lambda who, at: lambda t: {"next": "yes", "issues": [{"severity": "major", "code": "slow", "quote": words_of(Agents.paras(t)[i]), "problem": f"{who}{i}", "fix": "f"} for i in at]}
        two = lambda t: "\n".join(f"=== REPLACE P{p} | fixes: I1\nwhy: x\n---\nDale did not give it back, not even part {p}." for p in re.findall(r"^I1 \[[^\]]+\] P(\d+)-P(\d+)", t, re.M)[0])
        a = Agents(clean=True, reader=said("r", [4]), story=said("s", [6]), revise=two, prefer={1: "new", 2: "old"})
        run(self.book, a)
        left = self.state()["left"]
        self.assertEqual([(x["who"], x["problem"]) for x in left], [("剧情", "s6")], "only the half that was taken back is still open")

    def test_places_are_judged_one_by_one(self):
        two = {"reader": [("slow", 4), ("false_note", 24)], "story": [("info_dump", 4), ("out_of_character", 24)]}
        say = lambda who: lambda t: {"issues": [{"severity": "major", "code": c, "quote": words_of(Agents.paras(t)[i]), "problem": "p", "fix": "f"} for c, i in two[who]], "next": "yes"}
        a = Agents(clean=True, reader=say("reader"), story=say("story"), prefer={1: "old"})
        run(self.book, a)
        text = self.read("chapters/ch1.md")
        self.assertEqual((text.count("whatever number I1 said"), text.count("whatever number I2 said")), (0, 1))
        self.assertIn("1 处更喜欢新的，1 处更喜欢原文；退回 1 处", self.read("_auto/ch001/report.md"))
        sheets = [t for _, t in a.tasks["vote"]]
        self.assertEqual([t.count(">>>>> PLACE") for t in sheets], [2, 2])
        self.assertEqual([len(t.split()) for t in sheets][0], [len(t.split()) for t in sheets][1], "same text, opposite order")
        self.assertLess(len(sheets[0].split()), 1.4 * len(text.split()), "the chapter is printed once")

    def test_better_wording_has_to_win_and_never_reaches_the_author(self):
        said = lambda t: {"issues": [{"severity": "minor", "code": "unnatural", "quote": words_of(Agents.paras(t)[8]), "replacement": "x", "problem": "别扭", "fix": "改"}]}
        for prefer, kept in (("new", 1), ("=", 0), ("old", 0)):
            with self.subTest(prefer), tempfile.TemporaryDirectory() as tmp:
                self.book = make_book(tmp)
                run(self.book, Agents(clean=True, english=said, prefer=prefer))
                self.assertEqual(self.read("chapters/ch1.md").count("did not give it back"), kept)
                self.assertIn("## 需要你决定的\n\n- 没有", self.read("_auto/ch001/report.md"))

    def test_a_clean_draft_skips_the_revision(self):
        steps, _ = run(self.book, Agents(clean=True))
        self.assertEqual(steps, ["plan", "draft", "draft", "review", "newreader", "close", "STATE: DONE"])
        self.assertIn("没有改动", self.read("_auto/ch001/report.md"))

    def test_readers_who_leave_cause_one_more_round_and_only_one(self):
        steps, _ = run(self.book, Agents(clean=True, leave=99))
        self.assertEqual(steps[3:], ["review", "newreader", "revise", "compare", "newreader", "close", "STATE: DONE"])
        self.assertIn("建议你亲自看一遍", self.read("_auto/ch001/report.md"))

    def test_a_weak_spot_is_not_a_lost_reader(self):
        a = Agents(clean=True, newreader=lambda t: {**Agents.newreader(Agents(leave=1), t), "next": "yes"})
        self.assertEqual(run(self.book, a)[0].count("newreader"), 1)

    def test_new_readers_who_stumble_over_the_same_line_get_it_fixed(self):
        def stumble(t, count=[0]):
            count[0] += 1
            story = t.split("====================")[1].strip().split("\n\n")
            at = story[-9] if count[0] <= 2 else story[-14]  # two of three meet at one line
            return {**Agents.newreader(Agents(), t), "confusing": [{"quote": words_of(at), "what": "读了两遍"}], "slowest": {"quote": words_of(story[-20 - 5 * count[0]]), "why": "慢"}}
        steps, _ = run(self.book, Agents(clean=True, newreader=stumble))
        self.assertEqual(steps[3:], ["review", "newreader", "revise", "compare", "close", "STATE: DONE"], "nobody wanted to leave, so nobody has to read it again")
        report = self.read("_auto/ch001/report.md")
        self.assertEqual(report.count("读了两遍（这段后来改过）"), 2)
        self.assertEqual(report.count("最容易走神的地方"), 3)
        self.assertIn("## 需要你决定的\n\n- 没有", report, "a single stumble is shown, not asked about")

    def test_only_the_broken_answer_is_asked_for_again(self):
        a = Agents(story=lambda t: "I liked it a lot!")
        while "story" not in a.log:
            for t in tasks_in(call(self.book)[0]):
                a.do(t)
        text, _ = call(self.book)
        self.assertEqual(tasks_in(text), [])
        self.assertIn("review_story.json: there is no JSON object", text)

    def test_agents_at_work_are_not_started_twice(self):
        a = Agents()
        while "Start these 4 agents" not in (text := call(self.book)[0]):
            for t in tasks_in(text):
                a.do(t)
        text = call(self.book)[0]
        self.assertNotIn("Start these", text)
        self.assertIn("If the agent is at work, wait for it", text)
        self.assertEqual(len(tasks_in(text)), 4)

    def test_a_repaired_answer_goes_on(self):
        a = Agents(story=lambda t: "I liked it a lot!")
        while "story" not in a.log:
            for t in tasks_in(call(self.book)[0]):
                a.do(t)
        (self.book / "_auto/ch001/round1/review_story.json").write_text('Sure! {"issues": [],}\n', encoding="utf-8")
        self.assertIn("step 4/7 revise", call(self.book)[0])

    def test_asking_twice_changes_nothing(self):
        a = Agents()
        for t in tasks_in(call(self.book)[0]):
            a.do(t)
        first = call(self.book)
        self.assertEqual(first, call(self.book))
        self.assertIn("step 2/7 draft", first[0])

    def test_a_bad_draft_is_sent_back_and_then_a_person_is_called(self):
        a = Agents(draft=lambda t: "# Chapter 1: Short\n\nOwen left.\n")
        for t in tasks_in(call(self.book)[0]):
            a.do(t)
        for t in tasks_in(call(self.book)[0]):
            a.do(t)
        draft = self.book / "_auto/ch001/draft.md"
        for i in range(1, 3):
            text, code = call(self.book)
            self.assertEqual((code, call(self.book)[1]), (0, 0), "the same draft again is the same attempt")
            self.assertIn("at least 1200 are needed", text)
            draft.write_text(f"# Chapter 1: Short\n\nOwen left {i} times.\n", encoding="utf-8")
        text, code = call(self.book)
        self.assertEqual(code, 1)
        self.assertIn("STATE: BLOCKED", text)
        self.assertFalse((self.book / "chapters/ch1.md").exists())
        draft.write_text(chapter(1), encoding="utf-8")
        call(self.book)
        self.assertIn("step 3/7 review", call(self.book)[0], "goes on once it is repaired")

    def test_a_plan_without_a_choice_is_sent_back(self):
        weak = {**PLAN, "payoffs": PLAN["payoffs"][:1], "after": PLAN["before"], "end_pick": "9"}
        a = Agents(plan=lambda t: weak)
        for t in tasks_in(call(self.book)[0]):
            a.do(t)
        text, _ = call(self.book)
        for part in ("three different options", "the situation has to change", "end_pick"):
            self.assertIn(part, text)

    def test_missing_settings_are_asked_for_first(self):
        (self.book / "outline.md").write_text("# Outline\n\n### Ch.1\n- Goal:\n- Obstacle:\n- Twist:\n- Hook:\n", encoding="utf-8")
        (self.book / "story-bible.md").write_text("# Story Bible\n", encoding="utf-8")
        text, _ = call(self.book)
        self.assertIn("not ready for Chapter 1", text)
        self.assertIn("characters in", text)
        self.assertIn("a beat sheet for each of Ch.1-5", text)

    def test_quick_and_solo(self):
        a = Agents()
        self.assertEqual(run(self.book, a, "--quick")[0], ["plan", "draft", "draft", "review", "revise", "newreader", "close", "STATE: DONE"])
        self.assertEqual((a.log.count("newreader"), "story" in a.log), (1, False))
        with tempfile.TemporaryDirectory() as tmp:
            self.book = make_book(tmp)
            self.assertEqual(run(self.book, Agents(), "--solo")[0][-1], "STATE: DONE")
            self.assertIn("不算真正互相看不到", self.read("_auto/ch001/report.md"))


class Blindness(Book):
    def test_who_sees_what(self):
        a = Agents()
        run(self.book, a, "--chapters", "2")
        plan_words = ("The refund lands while Dale is watching", "Dale's boss signs", "her trust")
        for name in ("reader", "story", "facts", "english", "vote", "newreader"):
            for path, text in a.tasks[name]:
                for secret in plan_words:
                    self.assertNotIn(secret, text, name)
                self.assertNotIn("这里拖", text, f"{name} sees another review")
        self.assertIn("SECRET-OUTLINE", a.tasks["plan"][0][1] + self.read("outline.md"))

    def test_the_new_reader_gets_the_book_and_nothing_else(self):
        a = Agents()
        run(self.book, a, "--chapters", "2")
        self.assertEqual(len(a.tasks["newreader"]), 6, "three new readers for each of the first three chapters")
        path, text = a.tasks["newreader"][-1]
        folder = Path(path).parent.name
        self.assertTrue(re.fullmatch(r"[0-9a-f]{8}", folder), folder)
        for secret in ("Refund King", "SECRET-OUTLINE", "half-sister", "Goal:", "review", "revis", "draft", " AI ", "outline", "GENDER"):
            self.assertNotIn(secret, text.split("====================")[0] + text.split("====================")[2], secret)
        self.assertIn("Chapter 1: Ten Times the Rent 1", text)
        self.assertIn("Chapter 2: Ten Times the Rent 2", text)
        final = self.read("chapters/ch2.md").split("\n\n")
        self.assertIn(final[3].replace("’", "'"), text, "reads the final text, not the draft")
        self.assertEqual(len({t.split("====================")[0] for _, t in a.tasks["newreader"][-3:]}), 3, "three different reading habits")

    def test_the_title_can_be_kept_out_of_the_path(self):
        a = Agents(clean=True)
        for _ in range(4):
            for t in tasks_in(call(self.book)[0]):
                a.do(t)
        text, _ = call(self.book)
        self.assertIn("The folder name gives the title away", text)
        with tempfile.TemporaryDirectory() as desk:
            text, _ = call(self.book, "--desk", desk)
            self.assertNotIn("gives the title away", text)
            tasks = tasks_in(text)
            self.assertEqual({str(Path(t).parents[1]) for t in tasks}, {str(Path(desk).resolve())})
            self.assertEqual([p.name for p in (self.book / "_auto").iterdir() if re.fullmatch(r"[0-9a-f]{8}", p.name)], [])
            self.assertEqual(run(self.book, a)[0], ["newreader", "close", "STATE: DONE"])
        self.assertIn("Chapter 1", self.read("_auto/ch001/reader_copy.md"))

    def test_requests_reach_the_next_plan(self):
        a = Agents()
        run(self.book, a, "--chapters", "2")
        self.assertIn("想看：看戴尔求饶", a.tasks["plan"][1][1])
        self.assertIn("看腻了：搬箱子", a.tasks["plan"][1][1])

    def test_a_long_book_is_read_from_a_later_chapter(self):
        for n in range(1, 31):
            (self.book / f"chapters/ch{n}.md").write_text(chapter(n, seed=5), encoding="utf-8")
        ch = aw.Chapter(__import__("webnovel").resolve_project(self.book), {"cmd": ""}, 30)
        first, text = ch.reading_copy(chapter(30))
        self.assertGreater(first, 1)
        self.assertLessEqual(len(text.split()), aw.COLD_WORDS * 1.05)
        self.assertEqual(re.findall(r"^Chapter (\d+)", text, re.M), [str(k) for k in range(first, 31)], "no gaps")


if __name__ == "__main__":
    unittest.main()
