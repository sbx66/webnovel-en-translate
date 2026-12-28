"""Tests for v4.6: what a real rejection showed. The books here are invented."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import editor_check as ec  # noqa: E402
import qa_check  # noqa: E402
import webnovel  # noqa: E402
from auto_agents import Agents, Book, call, chapter, run, tasks_in  # noqa: E402

TITLE = "Ferry Clerk: Every Coin I Give Returns 5,000x!"
PEERS = ([{"title": f"{i}: 5,000x Gains"} for i in range(3)] + [{"title": "Quiet Harbor"}], [], [{"chapter": 1, "first_system_at": x} for x in (90, 200, None)], {})


def page(n, panel="", late=False):
    walk = " ".join(f"Mara counted plank {i} of the pier and wrote it down." for i in range(30 if late else 2))
    return f"# Chapter {n}: Tide {n}\n\n{walk}\n\nThe lamp on pier {n} went out before anyone spoke.\n\nShe opened her green ledger again.\n\n{panel}\n\nJoss number {n} waited by the rope."


class Scan(unittest.TestCase):
    def texts(self, paid, last=9, **more):
        return [(n, page(n, "[System: 2 coins × 5,000]" if n in paid else "[Tier 5,000x. Locked.]", **more)) for n in range(1, last + 1)]

    def what(self, texts, title=TITLE):
        return {r["reason"]: r["what"] for r in ec.scan(texts, title, PEERS)}

    def test_the_promise_of_the_title(self):
        self.assertIn("第 1、9 章；第 2–8 章都没有", self.what(self.texts({1, 9}))["pace"])
        self.assertIn("一次也没", self.what(self.texts(set()))["pace"])
        self.assertNotIn("pace", self.what(self.texts({1, 5, 9})))
        self.assertNotIn("pace", self.what(self.texts(set()), "Quiet Harbor"))

    def test_a_rule_is_not_a_payment(self):
        texts = [(n, page(n, "[Rule: get 10x to 5,000x back.]\n\n[Up to 5,000x!]")) for n in range(1, 7)]
        self.assertIn("一次也没", self.what(texts)["pace"])

    def test_the_payouts_dry_up(self):
        money = {1: "[Ding! $500 has been wired.]", 2: "[Cashback: +$90,000 credited.]", 4: "[Cashback: +$20 credited.]"}
        texts = [(n, page(n, money.get(n, "[Pending: $99,000 not credited yet.]") + "\n\n[2 × 5,000]")) for n in range(1, 9)]
        self.assertIn("第 2 章到顶（$90,000），后面 6 章里最多的一章只有 $20", self.what(texts)["pace"])
        self.assertNotIn("pace", self.what(texts[:5]))

    def test_endings_on_a_phone_or_a_panel(self):
        texts = [(n, page(n) + ("\n\nHer phone buzzed." if n % 2 else "")) for n in range(1, 9)]
        self.assertIn("8 章里有 4 章靠手机或系统面板收尾（第 1、3、5、7 章）", " ".join(r["what"] for r in ec.scan(texts, "Quiet Harbor", PEERS)))
        self.assertEqual([ec.ending("A.\n\n**[Reward: $5]**"), ec.ending("Joss shut the door.")], ["panel", ""])

    def test_a_weak_front(self):
        stock = "\n\nThe room went silent. Joss froze. Her voice was low. The crowd erupted."
        texts = [(n, page(n, late=True) + (stock if n <= 10 else "")) for n in range(1, 21)]
        self.assertIn("前 10 章的套路写法", " ".join(r["what"] for r in ec.scan(texts, "Quiet Harbor", PEERS)))
        self.assertNotIn("前 10 章的套路写法", " ".join(r["what"] for r in ec.scan(texts[10:] + texts[:10], "Quiet Harbor", PEERS)))

    def test_the_system_comes_late(self):
        self.assertIn("第 90–200 词", self.what(self.texts({1}, late=True))["opening"])
        self.assertNotIn("opening", self.what(self.texts({1})))
        self.assertNotIn("opening", self.what(self.texts({1}, late=True), "Quiet Harbor"))

    def test_crowded_title_and_worn_phrases(self):
        got = self.what(self.texts({1}))
        self.assertIn("已有 3 本", got["market"])
        self.assertIn("green ledger", got["formula"])
        self.assertNotIn("market", self.what(self.texts({1}), "Ferry Clerk 77x"))


class FourthBook(unittest.TestCase):
    """A clean book that was rejected all the same: what only shows over many chapters."""

    def said(self, texts, title="Quiet Harbor"):
        return " ".join(r["what"] for r in ec.scan(texts, title, PEERS))

    def test_the_multiplier_peaks_too_early(self):
        texts = [(n, page(n, f"[Rebate! {m}x!]")) for n, m in enumerate((20, 900, 40, 30, 10, 50, 60, 20), 1)]
        self.assertIn("第 2 章就给了（900 倍），后面 6 章里最多只有 60 倍", self.said(texts))
        self.assertNotIn("最高倍数", self.said(texts[:-1] + [(8, page(8, "[Rebate! 800x!]"))]))

    def test_no_step_up_for_too_long(self):
        up = {1: 1, 2: 2, 3: 3, 10: 4}
        texts = [(n, page(n, f"[Realm: Tide Gathering, Layer {up[n]}.]" if n in up else "[Realm: Tide Gathering, Layer 9]")) for n in range(1, 12)]
        self.assertEqual(ec.steps_up(texts), [1, 2, 3, 10])
        self.assertIn("第 4–9 章一次也没有", self.said(texts, "Immortal Ferryman"))
        self.assertNotIn("升级", self.said(texts))

    def test_names_that_look_alike(self):
        body = "\n\n".join(f'"Row {i}," said {w}. {w} nodded.' for i in range(6) for w in ("Lin", "Ling", "Mara", "Joss"))
        self.assertEqual(ec.look_alike([("Ch.1", body)]), [("Lin", "Ling")])

    def test_what_settles_the_chapters(self):
        def rows(*by):
            return " ".join(x["what"] for x in ec.solved([{"n": n, "by": b} for n, b in enumerate(by, 1)]))
        self.assertIn("6 章里有 2 章的难关是别人出手或系统正好送来的（第 1、4 章）", rows("helper", "talk", "trick", "gift", "strength", "nobody"))
        self.assertIn("都靠“讲道理、吓唬”过关（第 1、2、3 章）", rows("talk", "talk", "talk", "trick", "strength", "money"))
        self.assertEqual(rows("", "", "talk", "helper"), "")

    def test_names_are_no_worn_phrases(self):
        texts = [(n, f"Then Mara Voll said yes. She put the green lamp down. Old rope {n}.") for n in range(1, 6)]
        found = [w for w, _, _ in qa_check.overused_phrases(texts)]
        self.assertTrue(any("green lamp" in w for w in found))
        self.assertFalse([w for w in found if "mara" in w or "voll" in w])


class Habits(unittest.TestCase):
    PLAIN = "Mara carried the crate down to the ferry and tied it beside the others. The rope was wet. She had to do the knot twice before the captain waved her off."

    def found(self, text):
        return " ".join(x for _, x in qa_check.check(text)["issues"]["style_habits"])

    def test_habits_are_named_with_lines(self):
        worn = [self.PLAIN + " It held.", "Joss looked at the crate. Joss looked at Mara as she wrote the number down.", "He took the pen like it owed him money. He gave it back like she had bitten him.",
                "Not a thief. Not a clerk. He did not answer."]
        got = self.found("\n\n".join(worn * 6))
        for x in ("punchline paragraphs x12", "looked at x12", "imagined comparisons x12", "Not X. fragments x12", "silence as a reaction x6", "line 3 "):
            self.assertIn(x, got)

    def test_one_use_and_dialogue_are_fine(self):
        text = "\n\n".join([self.PLAIN] * 8 + ["He took the pen like it owed him money.", *['"Not a thief. Not a clerk. He looked at me like I was dirt," she said.'] * 5])
        self.assertEqual(self.found(text), "")

    def test_looking_as_often_as_popular_web_novels_do_is_fine(self):
        look = "Joss looked at the crate and carried it down to the ferry before the rain came in over the hills again."
        text = "\n\n".join(([self.PLAIN] * 9 + [look]) * 6)
        self.assertNotIn("looked at", self.found(text))

    def test_a_new_book_plans_its_first_thirty_chapters(self):
        import auto_packs
        for x in ("wants one plain thing", "one public defeat", "web-serials.md"):
            self.assertIn(x, auto_packs.SETUP)

    def test_a_new_book_limits_its_system_and_varies_its_opponents(self):
        import auto_packs
        for x in ("A system has a limit", "next three opponents", "academies.md"):
            self.assertIn(x, auto_packs.SETUP)

    def test_the_writer_is_told(self):
        import auto_packs
        self.assertIn("autopilot", auto_packs.DRAFT)


class SideStory(unittest.TestCase):
    def test_a_side_story_is_not_part_of_the_chapter_before(self):
        import import_book
        body = "Mara counted the planks of the pier one more time before she went home. " * 3
        text = f"Chapter 1: Rope\n\n{body}\n\n## Side Story: The Lamp\n\nJoss lit a lamp.\n\nChapter 2: Tide\n\n{body}\n\nThe side story: nobody asked."
        front, parts = import_book.cut(text)
        self.assertEqual([p[0] for p in parts], [1, 2])
        self.assertNotIn("lamp", parts[0][2])
        self.assertIn("Joss lit a lamp.", front)
        self.assertIn("nobody asked", parts[1][2])


class Reading(Book):
    def setUp(self):
        super().setUp()
        for n in range(1, 7):
            (self.book / f"chapters/ch{n}.md").write_text(page(n), encoding="utf-8")
        self.out = self.book / "_editor/read.json"

    def answer(self, **more):
        q = lambda n: {"chapter": n, "quote": f"The lamp on pier {n} went out before anyone spoke."}  # noqa: E731
        d = {"promise": "变富", "chapters": [{"n": n, "shape": "数木板", "wins": "rival" if n == 2 else "lead", "gain": "", "promise": n == 1, "by": "helper"} for n in range(1, 7)],
             "same": [{"what": "灯灭", "chapters": [1, 2, 3], "quotes": [q(1), q(2)], "fix": "留一次"}], "voices": [{"who": ["Mara", "Joss"], "why": "一样", "fix": "改", **q(3)}],
             "findings": [{"reason": "pace", "why": "慢", "fix": "删", **q(4)}], "keep": [{"why": "安静", **q(5)}], "stop": {"chapter": 2, "why": "没事发生"}, **more}
        self.out.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    def go(self, **more):
        lines, code = ec.step(self.book, TITLE, **more)
        return "\n".join(lines), code

    def test_from_task_to_report(self):
        self.assertIn("read.md", self.go()[0])
        self.answer()
        text, code = self.go()
        self.assertEqual((code, "STATE: DONE" in text), (0, True))
        page_ = self.read("编辑视角.md")
        for x in ("第 2 章放下", "灯灭（第 1、2、3 章）", "Mara、Joss：一样", "对手赢的：第 2 章", "| 6 | 数木板 | 主角 | 别人出手 |", "6 章里有 6 章的难关是别人出手", "不预测能不能签约"):
            self.assertIn(x, page_)
        self.assertEqual(ec.load_shapes(self.book)[6], "数木板")
        (self.book / "chapters/ch6.md").write_text(page(6) + " New.", encoding="utf-8")
        self.assertIn("STATE: WAIT", self.go()[0], "a changed book is read again")
        self.assertTrue((self.book / "_editor/old_read.json").is_file())

    def test_invented_quotes_go_back(self):
        self.go()
        bad = [{"reason": "pace", "why": "x", "fix": "", "chapter": 1, "quote": "The mayor burned the ferry down himself"}]
        self.answer(findings=bad)
        self.assertIn("findings 1: the quote is not in the book", self.go()[0])
        for i in range(ec.TRIES - 1):
            self.answer(findings=bad, promise=str(i))
            text = self.go()[0]
        self.assertIn("STATE: DONE", text)
        self.assertNotIn("mayor", self.read("编辑视角.md"))

    def test_scan_only_and_too_short(self):
        self.assertFalse(self.go(only_scan=True)[0].count("STATE"))
        self.assertFalse(self.out.parent.exists())
        for n in range(3, 7):
            (self.book / f"chapters/ch{n}.md").unlink()
        with self.assertRaisesRegex(ValueError, "三章"):
            self.go()


class Host(unittest.TestCase):
    def test_the_author_s_own_word_is_kept_on_import(self):
        import test_v45_import as imp
        for panels, kept in ((3, True), (1, False)):
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "ferry.md"
                f.write_text("\n\n".join(imp.book_text(1, first=n) + ("\n\n[Host may now see the tide.]" if n <= panels else "") for n in range(1, 5)), encoding="utf-8")
                imp.go(f, "channel=ml", f"dir={tmp}")
                words = json.loads(next(Path(tmp).glob("*/glossary.json")).read_text(encoding="utf-8"))
                self.assertEqual(words.get("宿主") == "Host", kept)


class Writing(Book):
    def test_the_lead_is_not_helped_out_every_time(self):
        class Helped(Agents):
            def plan(self, text):
                return {**super().plan(text), "solved_by": "helper" if self.number(text) == 1 or not self.fixed else "strength"}
            fixed = False
        a = Helped(clean=True)
        run(self.book, a)
        text = call(self.book, "--chapters", "1")[0]
        a.do(tasks_in(text)[0])
        self.assertIn("already helped out", call(self.book)[0])
        self.assertIn("What settled the last chapters: helper.", self.read("_auto/ch002/1_plan.md"))
        a.fixed = True
        a.do(self.book / "_auto/ch002/1_plan.md")
        self.assertIn("step 2/7 draft", call(self.book)[0])

    def test_something_out_of_the_ordinary_starts_the_chapter(self):
        class Usual(Agents):
            usual = True
            def plan(self, text):
                return {**super().plan(text), **({"trigger": ""} if self.usual else {})}
        a = Usual(clean=True)
        a.do(tasks_in(call(self.book)[0])[0])
        self.assertIn("trigger: missing", call(self.book)[0])
        a.usual = False
        a.do(self.book / "_auto/ch001/1_plan.md")
        self.assertIn("step 2/7 draft", call(self.book)[0])
        self.assertIn("What is different today: the card is refunded", self.read("_auto/ch001/2_draft.md"))

    def test_the_next_plan_knows_the_skeletons(self):
        class Shapes(Agents):
            def close(self, text):
                return {**super().close(text), "shape": "收到钱，被人盯上"}
        a = Shapes()
        run(self.book, a)
        run(self.book, a, "--chapters", 1)
        plan = a.tasks["plan"][-1][1]
        self.assertIn("- Ch.1: 收到钱，被人盯上", plan)
        self.assertNotIn("The title promises", plan)
        self.assertEqual(sorted(ec.load_shapes(self.book)), [1, 2])

    def test_the_author_s_own_writing_reaches_the_writer(self):
        mine = "我最烦有人说随便。随便是什么意思？面都凉了。\n" * 12
        for where, text in (("样章.md", mine), ("notes.txt", mine)):
            f = self.book / where
            f.write_text(text, encoding="utf-8")
            a = Agents()
            if where == "notes.txt":
                (self.book / "样章.md").unlink()
                b = webnovel.resolve_project(self.book)["bible"]
                b = b if b.is_file() else b / "style.md"
                b.write_text((b.read_text(encoding="utf-8") if b.exists() else "") + "\n## SampleChapter\nnotes.txt\n\n## Next\nx\n", encoding="utf-8")
            run(self.book, a, *(() if where == "样章.md" else ("--chapters", 1)))
            self.assertIn("面都凉了", a.tasks["draft"][-1][1])

    def test_without_a_sample_the_author_hears_about_it(self):
        a = Agents()
        run(self.book, a)
        self.assertIn("样章.md", self.read("_auto/ch001/report.md"))
        self.assertNotIn("How the author writes", a.tasks["draft"][-1][1])
        self.assertNotIn("<<", a.tasks["draft"][-1][1].split("## How")[0])

    def test_a_number_in_the_title_is_a_promise(self):
        import auto_write
        cfg = self.book / "book_config.json"
        d = json.loads(cfg.read_text(encoding="utf-8"))
        cfg.write_text(json.dumps({**d, "title": TITLE}), encoding="utf-8")
        (self.book / "chapters/ch1.md").write_text(chapter(1), encoding="utf-8")
        c = auto_write.Chapter.__new__(auto_write.Chapter)
        c.proj, c.n, c.root = webnovel.resolve_project(self.book), 2, self.book / "_auto"
        c.files = {1: self.book / "chapters/ch1.md"}
        self.assertIn("No chapter has paid it out yet", "\n".join(c.whole_book()))


if __name__ == "__main__":
    unittest.main()
