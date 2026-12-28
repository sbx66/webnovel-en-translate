"""Tests for v4.6: the author decides, and the reasons in a rejection letter are looked at before applying."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import editor_check  # noqa: E402
import submit_pack  # noqa: E402
import webnovel  # noqa: E402
from auto_agents import Agents, Book, call, run  # noqa: E402


class Author(Book):
    def until_asked(self, agents, *args):
        text = call(self.book, *args)[0]
        while "author.json" not in text:
            for t in __import__("auto_agents").tasks_in(text):
                agents.do(t)
            text = call(self.book)[0]
        return text

    def answer(self, **said):
        (self.book / "_auto/ch001/author.json").write_text(json.dumps({"pick": "", "does": "", "real": "", **said}, ensure_ascii=False), encoding="utf-8")

    def test_the_author_is_asked_and_heard(self):
        agents = Agents(clean=True)
        text = self.until_asked(agents, "--with-me", "--chapters", "1")
        self.assertIn("Do not answer for the author", text)
        self.assertIn("Owen pays Tess's clinic bill", text)
        self.assertNotIn("draft", agents.log)
        self.answer(pick="Z")
        self.assertIn("author.json", call(self.book)[0])
        self.answer(pick="C", does="他把罚单撕了，说：下次写大点", real="修车铺老板只收硬币")
        self.assertIn("The author chose payoff C", call(self.book)[0])
        f = self.book / "_auto/ch001/plan.json"
        f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "pick": "C"}), encoding="utf-8")
        steps, last = run(self.book, agents)
        self.assertIn("STATE: DONE", last)
        sheet = agents.tasks["draft"][0][1]
        self.assertIn("下次写大点", sheet)
        self.assertIn("只收硬币", sheet)
        self.assertIn("Owen pays Dale's fine", sheet)
        proj = webnovel.resolve_project(self.book)
        files = submit_pack.chapters_of(proj)[0]
        self.assertEqual(submit_pack.author_share(proj, files), (1, 1, 0))
        p = files[1]
        p.write_text(p.read_text(encoding="utf-8") + "\n\n" + "zig zag " * 700, encoding="utf-8")
        self.assertGreater(submit_pack.author_share(proj, files)[2], 40)

    def test_nobody_is_asked_without_the_option(self):
        agents = Agents(clean=True)
        self.assertIn("STATE: DONE", run(self.book, agents, "--chapters", "1")[1])
        self.assertNotIn("The author decided", agents.tasks["draft"][0][1])
        self.assertIn("--with-me", self.read("_auto/ch001/report.md"))
        call(self.book, "--with-me", "--status")
        self.assertTrue(json.loads(self.read("_auto/author.json"))["with_me"])
        call(self.book, "--alone", "--status")
        self.assertFalse(json.loads(self.read("_auto/author.json"))["with_me"])


class SameIdea(unittest.TestCase):
    def test_titles_that_sell_the_same_thing(self):
        mine = "Ferry Clerk: Every Coin I Give Returns 5,000x!"
        self.assertEqual(editor_check.same_idea(mine, ["Harbor Cook: 5,000x Soup", "Every Coin I Give Returns Double", "Quiet Tide", mine]),
                         ["Harbor Cook: 5,000x Soup", "Every Coin I Give Returns Double"])


if __name__ == "__main__":
    unittest.main()
