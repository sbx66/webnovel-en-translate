"""Tests for v4.1: answers in the wrong shape, stopping and going on, the ledger, chapter length. Everything is invented."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import qa_check  # noqa: E402
import thrills  # noqa: E402
import webnovel  # noqa: E402
from auto_agents import PLAN, Agents, Book, aw, call, chapter, run, tasks_in  # noqa: E402


def row(n, **more):
    return {"n": n, "type": "windfall", "size": "small", "what": "x", "before": "a", "after": "b", "hook": "narrative", "question": "q", **more}


class Loop(Book):
    def put(self, *numbers):
        for n in numbers:
            (self.book / f"chapters/ch{n}.md").write_text(chapter(n), encoding="utf-8")

    def answer(self, agents, *args):
        """One batch of answers, then the command once more."""
        for t in tasks_in(call(self.book, *args)[0]):
            agents.do(t)
        return call(self.book)

    def folders(self):
        return sorted(p.name for p in (self.book / "_auto").iterdir() if p.is_dir())


class WrongShape(Loop):
    def test_a_plan_with_plain_text_is_sent_back(self):
        bad = Agents(plan=lambda t: {**copy.deepcopy(PLAN), "payoffs": ["the refund lands", "Dale is fired", "rent paid"]})
        text, _ = self.answer(bad)
        self.assertIn("STATE: WAIT", text)
        self.assertIn("step 1/7 plan", text)

    def test_a_closing_answer_with_plain_text_is_sent_back(self):
        a, text = Agents(clean=True), call(self.book)[0]
        while "step 7/7 close" not in text:
            for t in tasks_in(text):
                a.do(t)
            text = call(self.book)[0]
        for t in tasks_in(text):
            Agents(close=lambda t: {**Agents().close(t), "payoff": "windfall"}).do(t)
            text = call(self.book)[0]
            self.assertIn("STATE: WAIT", text)
            self.assertIn("payoff: write it as an object", text)
            a.do(t)
        self.assertIn("STATE: DONE", call(self.book)[0])

    def test_ledger_items_may_be_plain_text(self):
        self.put(1, 2, 3)
        text, _ = self.answer(Agents(ledger=lambda t: {"chapters": [row(n) for n in (1, 2, 3)], "waiting": ["Dale gets what he deserves"]}))
        self.assertIn("step 1/7 plan", text)
        self.assertIn("Dale gets what he deserves", self.read("tracking/thrills.md"))

    def test_a_ledger_nobody_can_fill_does_not_stop_the_book(self):
        self.put(1)
        text = call(self.book)[0]
        for k in range(aw.MAX_TRIES):
            (self.book / "_auto/ledger_answer.json").write_text(f"not json {k}", encoding="utf-8")
            text, code = call(self.book)
            self.assertEqual(code, 0)
        self.assertIn("step 1/7 plan", text)
        self.assertNotIn("台账没填对", text)
        self.assertIn("没能补进爽点台账", self.read("_auto/ch002/run.json"))


class GoingOn(Loop):
    def test_review_the_last_chapter_then_write_on(self):
        self.put(1, 2)
        _, text = run(self.book, Agents(clean=True), "--chapter", "2", "--until-words", "3500")
        self.assertIn("STATE: DONE", text)
        self.assertTrue((self.book / "chapters/ch3.md").is_file())

    def test_stop_and_go_on(self):
        self.assertIn("step 2/7 draft", self.answer(Agents())[0])
        call(self.book, "--stop")
        status = call(self.book, "--status")[0]
        self.assertIn("停在：第 1 章，写正文", status)
        self.assertNotIn("已经做完", status)
        self.assertIn("step 2/7 draft", call(self.book)[0])
        self.assertEqual(self.folders(), ["ch001"])

    def test_a_new_goal_keeps_the_half_done_chapter(self):
        self.answer(Agents())
        call(self.book, "--stop")
        self.assertIn("step 2/7 draft", call(self.book, "--chapters", "2")[0])
        self.assertEqual(self.folders(), ["ch001"])

    def test_rewrite_begins_anew_and_keeps_the_old_work(self):
        self.answer(Agents())
        call(self.book, "--stop")
        self.assertIn("step 1/7 plan", call(self.book, "--chapter", "1", "--rewrite")[0])
        self.assertEqual(len(self.folders()), 2)

    def test_a_changed_outline_begins_anew(self):
        self.answer(Agents())
        call(self.book, "--stop")
        p = self.book / "outline.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Ending: Dale calls", "Ending: Dale is at the door", 1), encoding="utf-8")
        text, _ = call(self.book)
        self.assertIn("从头做", text)
        self.assertIn("step 1/7 plan", text)

    def test_work_begun_by_the_version_before_can_go_on(self):
        self.answer(Agents())
        call(self.book, "--stop")
        for f, keys in (("ch001/run.json", ("found", "outline")), ("state.json", ("stopped", "rewrite", "asked"))):
            p = self.book / "_auto" / f
            d = json.loads(p.read_text(encoding="utf-8"))
            p.write_text(json.dumps({k: v for k, v in d.items() if k not in keys}), encoding="utf-8")
        self.assertIn("step 2/7 draft", call(self.book)[0])

    def test_a_chapter_the_author_added_is_not_overwritten(self):
        call(self.book)
        self.put(1)
        own = self.read("chapters/ch1.md")
        (self.book / "_auto/ch001/run.json").unlink()
        text, code = call(self.book)
        self.assertEqual(code, 1)
        self.assertIn("书里已经有第 1 章", text)
        self.assertEqual(self.read("chapters/ch1.md"), own)

    def test_enough_words_already(self):
        self.put(1, 2)
        text, code = call(self.book, "--until-words", "2000")
        self.assertEqual(code, 0)
        self.assertIn("没有再写新的", text)
        self.assertFalse((self.book / "_auto/ch003").exists())


class Ledger(Loop):
    def test_numbers_are_never_used_twice(self):
        self.put(1, 2, 3, 4)
        item = {"type": "", "planted": 1, "pressed": [], "paid": None, "by": 9}
        p = self.book / "tracking/thrills.md"
        thrills.save(p, {"expectations": [{"id": "E1", "what": "who paid", **item}, {"id": "E3", "what": "the key", **item}], "chapters": [row(n) for n in (1, 2, 3)]})
        text, _ = call(self.book)
        self.assertIn("第 4 章还没记进爽点台账", text)
        a = Agents(ledger=lambda t: {"chapters": [row(4)], "waiting": [{"what": "the map", "type": "truth", "planted": 4, "by": 9}, {"what": "Who paid", "planted": 4}]})
        for t in tasks_in(text):
            a.do(t)
        call(self.book)
        self.assertIn("E3: the key", a.tasks["ledger"][0][1])
        self.assertEqual([(e["id"], e["what"]) for e in thrills.load(p)["expectations"]], [("E1", "who paid"), ("E3", "the key"), ("E4", "the map")])

    def test_item_numbers_in_any_shape(self):
        for v in (["E1", "E2"], "E1, E2", ["E1: who paid", {"id": "E2"}]):
            self.assertEqual(thrills.ids_of(v), ["E1", "E2"], v)
        for v in (None, [], "none", "无"):
            self.assertEqual(thrills.ids_of(v), [], v)

    def test_ending_forms(self):
        self.assertEqual(thrills.ending_of("physical", "next_step"), ("physical", "next_step"))
        self.assertEqual(thrills.ending_of("next_step"), ("physical", "next_step"))
        self.assertFalse(thrills.ending_of("next_step | payoff | aftertaste | threat | question")[1], "the copied list is not a choice")

    def test_the_same_form_blocks_and_the_same_kind_does_not(self):
        def blocked(*forms):
            return thrills.blocked_types({"expectations": [], "chapters": [row(n, hook="physical", form=f) for n, f in enumerate(forms, 1)]}, len(forms) + 1)[1]
        self.assertEqual(blocked("threat", "threat"), "threat")
        self.assertIsNone(blocked("next_step", "threat"))
        self.assertEqual(blocked(None, None), "physical", "older ledgers only know the kind")

    def test_forms_survive_the_file(self):
        p = self.book / "tracking/thrills.md"
        thrills.save(p, {"expectations": [], "chapters": [row(1, hook="physical", form="next_step"), row(2, hook="emotional", form=None)]})
        self.assertEqual([(c["hook"], c["form"] or None) for c in thrills.load(p)["chapters"]], [("physical", "next_step"), ("emotional", None)])


class Length(unittest.TestCase):
    def test_without_a_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "正文").mkdir()
            proj = webnovel.resolve_project(Path(tmp))
            self.assertEqual(tuple(webnovel.writing_range(proj, 1)), tuple(qa_check.WC_IDEAL))
            self.assertEqual(webnovel.chapter_range(proj, 1)[0], 1200)

    def test_binding_a_book_leaves_the_length_to_its_author(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "正文").mkdir()
            r = subprocess.run([sys.executable, str(ROOT / "scripts/webnovel.py"), "init", "Lost and Found", "--channel", "ml", "--bind", tmp], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("words_per_chapter", json.loads((Path(tmp) / "book_config.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
