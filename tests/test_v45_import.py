"""Tests for v4.5: bringing in an existing book, cast and foreshadowing of a new one, cards that keep up. Everything is invented."""

import argparse
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import bible_check  # noqa: E402
import import_book as ib  # noqa: E402
import story_graph  # noqa: E402
import webnovel  # noqa: E402
from auto_agents import Agents, Book, call, chapter, run  # noqa: E402


def body(n):
    return (f"Mara Quill unlocked the ferry office on morning number {n} and counted the tickets twice before the kettle boiled.\n\n"
            f"\"You kept key number {n},\" said Joss Hale. He did not come in. She put it on the desk between them and waited.")


def book_text(count, head="Chapter {n}: Tide {n}", first=1):
    return "\n\n".join(head.format(n=n) + "\n\n" + body(n) for n in range(first, first + count))


def go(path, *args):
    ap = argparse.Namespace(path=Path(path), channel=None, title=None, dir=None, setup=False, idea=None, yes=False, confirm=False, again=False, solo=False)
    for a in args:
        k, _, v = a.partition("=")
        setattr(ap, k, Path(v) if k == "dir" else v or True)
    lines, code = ib.begin(ap)
    return "\n".join(lines), code


def person(n, name="Mara Quill", **more):
    return {"name": name, "aliases": ["Mara"], "gender": "she", "role": "售票员", "wants": "保住渡口", "hides": "钥匙", "voice": "话少", "relation": "主角", "state": "在办公室", "chapter": n,
            "quote": f"unlocked the ferry office on morning number {n}", **more}


def reading(part):
    a, b = part[0], part[-1]
    return {"characters": [person(a), person(a, "Joss Hale", aliases=[], gender="he", quote=f"key number {a},\" said Joss Hale", unsure=["hides"])],
            "threads": [{"what": f"钥匙开什么{a}", "chapter": a, "quote": f"You kept key number {a}"}], "answers": [{"what": "开船舱", "chapter": b, "quote": "She put it on the desk between them"}],
            "events": [{"time": "早上", "what": "开门", "chapter": a, "quote": "counted the tickets twice before"}], "money": [], "secrets": [{"what": "钥匙", "who": "乔斯", "chapter": a, "quote": "He did not come in"}],
            "good": [{"why": "安静", "chapter": a, "quote": "He did not come in"}], "weak": [{"why": "慢", "fix": "删", "chapter": a, "quote": "before the kettle boiled"}], "clashes": [],
            "places": [{"name": "Gull Pier", "what": "码头", "chapter": a, "quote": "unlocked the ferry office"}], "chapters": [{"n": n, "summary": f"第{n}天开门"} for n in part]}


def merged(book):
    parts = json.loads((book / "_import/state.json").read_text(encoding="utf-8"))["parts"]
    k = range(1, len(parts) + 1)
    keep = lambda i, name, g: {**{x: v for x, v in person(1, name, gender=g).items() if x not in ("chapter", "quote")}, "from": [f"{p}.c{i}" for p in k]}  # noqa: E731
    return {"characters": [keep(1, "Mara Quill", "she"), {**keep(2, "Joss Hale", "he"), "unsure": ["hides"], "aliases": []}],
            "threads": [{"from": ["1.t1"], "answered_by": [], "what": "钥匙开什么", "priority": "P1", "by": parts[-1][-1] + 5, "forgotten": True}] +
                       [{"from": [f"{p}.t1"], "answered_by": [f"{p}.a1"], "what": f"小钥匙{p}", "priority": "P3"} for p in k if p > 1],
            "skip": [], "clashes": [], "questions": ["钥匙是谁给的？"],
            "report": {"about": "渡口的故事", "good": [{"from": "1.g1", "why": "安静"}], "weak": [{"from": "1.w1", "why": "慢", "fix": "删"}], "routes": [{"name": "开舱", "what": "打开它"}]}}


def answer(book):
    for k, part in enumerate(json.loads((book / "_import/state.json").read_text(encoding="utf-8"))["parts"], 1):
        (book / f"_import/read_{k:02d}.json").write_text(json.dumps(reading(part), ensure_ascii=False), encoding="utf-8")


class Cutting(unittest.TestCase):
    def heads(self, text):
        return [(n, h) for n, h, _ in ib.renumber(ib.cut(text)[1])[0]]

    def test_headings(self):
        for head in ("Chapter {n}", "CHAPTER {n}: Tide", "## Ch. {n} - Tide", "**Chapter {n}**", "Episode {n}", "第{n}章 潮水", "第 {n} 章"):
            self.assertEqual([n for n, _ in self.heads(book_text(3, head))], [1, 2, 3], head)
        words = "\n\n".join(f"{h}\n\n{body(1)}" for h in ("Prologue", "Chapter One", "Chapter Twenty-One: X", "Chapter XXII", "Epilogue"))
        self.assertEqual([n for n, _ in self.heads(words)], [0, 1, 21, 22, 23])
        self.assertEqual([n for n, _ in self.heads(book_text(2).replace("Chapter 1: Tide 1", "第十二章 潮").replace("Chapter 2: Tide 2", "第十三章 潮"))], [12, 13])

    def test_a_sentence_is_no_heading(self):
        text = book_text(2).replace("She put it", "\n\nChapter 9 was the one she liked best.\n\nShe put it", 1)
        self.assertEqual([n for n, _ in self.heads(text)], [1, 2])

    def test_contents_and_blurb_stay_out_and_no_word_is_lost(self):
        text = "A blurb.\n\nContents\nChapter 1: Tide 1\nChapter 2: Tide 2\n\n" + book_text(2)
        front, parts = ib.cut(text)
        self.assertEqual(len(parts), 2)
        self.assertIn("A blurb", front)
        self.assertEqual(sorted((front + " " + " ".join(h + " " + b for _, h, b in parts)).split()), sorted(text.split()))

    def test_a_volume_title_is_not_the_end_of_a_chapter(self):
        for title in ("第二卷 潮落", "Volume 2: Ebb", "**Part Two**"):
            front, parts = ib.cut(book_text(2).replace("Chapter 2", title + "\n\nChapter 2"))
            self.assertTrue(parts[0][2].endswith("waited."), title)
            self.assertIn(title, front)
        self.assertTrue(ib.cut(book_text(2).replace("Chapter 2", "Part of her wanted it.\n\nChapter 2"))[1][0][2].endswith("wanted it."))

    def test_volumes_that_count_anew(self):
        parts, notes = ib.renumber(ib.cut(book_text(2) + "\n\n" + book_text(2))[1])
        self.assertEqual([n for n, _, _ in parts], [1, 2, 3, 4])
        self.assertIn("重新编号", notes[0])
        self.assertIn("没有第 3 章", ib.renumber([(2, "", ""), (4, "", "")])[1][0])

    def test_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            xml = "".join(f"<w:p><w:r><w:t>{x.replace('&', '&amp;')}</w:t></w:r></w:p>" for x in book_text(2).split("\n\n"))
            with zipfile.ZipFile(tmp / "a.docx", "w") as z:
                z.writestr("word/document.xml", f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{xml}</w:body></w:document>')
            self.assertEqual(len(ib.collect(tmp / "a.docx")[0]), 2)
            (tmp / "b.txt").write_bytes("第一章 潮\r\n\r\n她打开了渡口的门，数了两遍票，水还没有烧开，他站在外面没有进来。".encode("gb18030"))
            self.assertIn("她打开了", ib.collect(tmp / "b.txt")[0][0][2])
            (tmp / "c.docx").write_text("no", encoding="utf-8")
            (tmp / "d.txt").write_text("no headings here", encoding="utf-8")
            (tmp / "e.pdf").write_text("x", encoding="utf-8")
            for bad in ("c.docx", "d.txt", "e.pdf"):
                with self.assertRaises(ValueError, msg=bad):
                    ib.collect(tmp / bad)


class Old(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.tmp = Path(self.t.name).resolve()

    def source(self, count, name="old.txt", **more):
        f = self.tmp / name
        f.write_text(book_text(count, **more), encoding="utf-8")
        return f

    def test_from_one_file_to_the_next_chapter(self):
        src = self.source(12)
        before = src.read_bytes()
        text, code = go(src, "channel=ml", "title=Ferry Key")
        book = self.tmp / "ferry-key"
        self.assertEqual((code, len(list((book / "chapters").glob("ch*.md")))), (0, 12))
        self.assertEqual(len(re.findall(r'Read "', text)), 2)
        answer(book)
        self.assertIn("合成一份", go(book)[0])
        (book / "_import/merge.json").write_text(json.dumps(merged(book), ensure_ascii=False), encoding="utf-8")
        bible = (book / "story-bible.md").read_text(encoding="utf-8")
        text = go(book)[0]
        self.assertIn(ib.OK, text)
        self.assertEqual((book / "story-bible.md").read_text(encoding="utf-8"), bible, "nothing is written before the author agrees")
        page = (book / "_import/preview.md").read_text(encoding="utf-8")
        for x in ("Mara Quill", "看起来忘了收", "猜的，待确认", "钥匙是谁给的", "开舱", "小钥匙2（第 11 章 → 第 12 章）"):
            self.assertIn(x, page)
        self.assertIn("STATE: DONE", go(book, "confirm")[0])
        proj = webnovel.resolve_project(book)
        self.assertEqual(bible_check.bible_names(bible_check.load_bible_text(proj["bible"])), {"Mara Quill": "she", "Joss Hale": "he"})
        threads = story_graph.parse_foreshadowing([proj["bible"].read_text(encoding="utf-8")])
        self.assertEqual([(t["id"], t["resolved"], t["target_max"]) for t in threads], [("F-01", False, 17), ("F-02", True, 12)])
        card = (book / "characters/Joss Hale.md").read_text(encoding="utf-8")
        self.assertIn("钥匙 (unconfirmed)", card)
        self.assertIn('[Ch.11] "key number 11', card)
        self.assertIn("第5天开门", (book / "tracking/import-notes.md").read_text(encoding="utf-8"))
        self.assertIn("| Gull Pier |", proj["bible"].read_text(encoding="utf-8"))
        self.assertIn("第5天开门", webnovel.build_context_pack(proj, 6))
        self.assertTrue(webnovel.run_check(proj)["doctor"]["healthy"])
        self.assertEqual(src.read_bytes(), before)
        self.assertIn("已经整理过了", go(book)[0])
        self.assertIn('read_01.md', go(book, "again")[0])
        self.assertTrue((self.tmp / "ferry-key/_import_1/preview.md").is_file())

    def test_many_chapters_need_a_yes(self):
        text = go(self.source(45), "channel=ml")[0]
        book = self.tmp / "old"
        self.assertIn("一共 6 个", text)
        self.assertIn(ib.OK, text)
        self.assertFalse(list((book / "_import").glob("read_*.md")))
        self.assertIn(ib.OK, go(book)[0])
        self.assertEqual(len(re.findall(r'Read "', go(book, "yes")[0])), 5)
        self.assertEqual(len(re.findall(r'Read "', go(book)[0])), 5)

    def test_invented_lines_are_sent_back_and_then_dropped(self):
        go(self.source(3), "channel=ml")
        book = self.tmp / "old"
        out = book / "_import/read_01.json"
        data = reading([1, 2, 3])
        data["threads"].append({"what": "编的", "chapter": 2, "quote": "The mayor sank the ferry himself"})
        data["characters"][0]["chapter"] = 3  # the line is in Ch.1: a wrong number is put right
        for i in range(ib.TRIES):
            data["money"] = [{"what": str(i), "chapter": 1, "quote": "counted the tickets twice"}]
            out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            text = go(book)[0]
            self.assertIn("threads 2 (编的)" if i < ib.TRIES - 1 else "合成一份", text)
        found = json.loads((book / "_import/findings.json").read_text(encoding="utf-8"))[0]
        self.assertEqual((len(found["threads"]), found["characters"][0]["chapter"]), (1, 1))

    def test_nobody_gets_lost_in_the_merge(self):
        go(self.source(3), "channel=ml")
        book = self.tmp / "old"
        answer(book)
        go(book)
        m = merged(book)
        m["characters"].pop()
        m["threads"][0]["from"] = ["1.t9"]
        (book / "_import/merge.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        text = go(book)[0]
        self.assertIn("no such id 1.t9", text)
        self.assertRegex(text, r"not in `skip`: 1\.c2, 1\.t1")

    def test_a_change_after_the_preview_has_to_be_seen(self):
        go(self.source(3), "channel=ml")
        book = self.tmp / "old"
        answer(book)
        go(book)
        m, f = merged(book), book / "_import/merge.json"
        f.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        go(book)
        m["characters"][0]["role"] = "船长"
        f.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        self.assertIn("请再看一遍", go(book, "confirm")[0])
        self.assertFalse(list((book / "characters").glob("*.md")))
        self.assertIn("STATE: DONE", go(book, "confirm")[0])

    def test_the_authors_own_settings_stay(self):
        src = self.tmp / "mine"
        (src / "chapters").mkdir(parents=True)
        (src / "characters").mkdir()
        for n in (1, 2, 3):
            (src / f"chapters/ch{n}.md").write_text(f"# Chapter {n}\n\n{body(n)}\n", encoding="utf-8")
        mine = "# Character Card: Joss\n\n- **Name**: Joss\n- **Gender**: TBD\n- **Role / Faction**: smuggler, do not change\n- **Voice**: (TBD)\n"
        (src / "characters/Joss.md").write_text(mine, encoding="utf-8")
        own = "# Bible\n\n## Foreshadowing\n| ID | Priority | Setup | Planted | Payoff target | Status |\n|---|---|---|---|---|---|\n| F-01 | P1 | the author's own | Ch.1 | Ch.9 | Planned |\n\n## Last words\nKeep me.\n"
        (src / "story-bible.md").write_text(own, encoding="utf-8")
        go(src, "channel=fl")
        book = self.tmp / "mine-整理"
        answer(book)
        go(book)
        (book / "_import/merge.json").write_text(json.dumps(merged(book), ensure_ascii=False), encoding="utf-8")
        go(book)
        go(book, "confirm")
        self.assertEqual((book / "characters/Joss.md").read_text(encoding="utf-8"), mine.replace("Gender**: TBD", "Gender**: Male").replace("(TBD)", "话少"))
        self.assertFalse((book / "characters/Joss Hale.md").exists())
        text = (book / "story-bible.md").read_text(encoding="utf-8")
        self.assertTrue(all(x in text for x in own.splitlines()))
        self.assertLess(text.index("| F-02 |"), text.index("## Last words"))
        self.assertEqual((src / "story-bible.md").read_text(encoding="utf-8"), own)

    def test_a_chinese_book(self):
        f = self.tmp / "旧书.txt"
        f.write_text("\n".join(f"第{n}章 潮水\n林晚打开渡口的门，把票数了{n}遍，水还没有烧开。\n顾行站在门外，没有进来，他说钥匙还在你那里。" for n in (1, 2)), encoding="utf-8")
        go(f, "channel=fl")
        book = self.tmp / "旧书"
        self.assertEqual(webnovel.resolve_project(book)["mode"], "translate")
        self.assertEqual(len(list((book / "source_zh").glob("ch*.md"))), 2)
        d = {k: [] for k in ib.LISTS}
        d.update(characters=[person(1, "林晚", quote="林晚打开渡口的门")], threads=[{"what": "钥匙", "chapter": 1, "quote": "钥匙还在你那里"}], chapters=[{"n": n, "summary": "开门"} for n in (1, 2)])
        (book / "_import/read_01.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        go(book)
        m = {**merged(book), "characters": [{**person(1, "Lin Wan"), "name_zh": "林晚", "from": ["1.c1"]}]}
        m["report"].update(good=[], weak=[])
        (book / "_import/merge.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        self.assertIn(ib.OK, go(book)[0])
        go(book, "confirm")
        self.assertEqual(json.loads((book / "glossary.json").read_text(encoding="utf-8"))["林晚"], "Lin Wan")

    def test_wrong_input_is_explained(self):
        with self.assertRaisesRegex(ValueError, "男频还是女频"):
            go(self.source(2))
        with self.assertRaisesRegex(ValueError, "找不到"):
            go(self.tmp / "nothing.txt")


class New(Book):
    def plan(self, **more):
        p = lambda name, g: {k: v for k, v in person(1, name, gender=g).items() if k not in ("chapter", "quote")}  # noqa: E731
        t = lambda i: {"what": f"线索{i}", "truth": f"真相{i}", "planted": i, "by": i + 6, "priority": "P2"}  # noqa: E731
        return {"characters": [p("Ada Birch", "she"), p("Colm Reyes", "he"), p("Nell Foss", "she")], "threads": [t(1), t(2), t(3)], "questions": [], **more}

    def test_cast_and_foreshadowing_before_chapter_one(self):
        out = self.book / "_import/setup.json"
        self.assertIn("setup.md", go(self.book, "setup", "idea=a clock that runs backwards")[0])
        self.assertIn("a clock that runs backwards", self.read("_import/setup.md"))
        out.write_text(json.dumps(self.plan(threads=[{"what": "x", "planted": 5, "by": 2}]), ensure_ascii=False), encoding="utf-8")
        self.assertIn("threads: at least three", go(self.book, "setup")[0])
        out.write_text(json.dumps(self.plan(), ensure_ascii=False), encoding="utf-8")
        self.assertIn(ib.OK, go(self.book)[0])
        self.assertIn("STATE: DONE", go(self.book, "confirm")[0])
        self.assertTrue((self.book / "characters/Ada Birch.md").is_file())
        self.assertIn("线索1（真相：真相1）", self.read("story-bible.md"))
        self.assertIn("step 1/7 plan", call(self.book)[0])

    def test_not_for_a_book_that_has_chapters(self):
        (self.book / "chapters/ch1.md").write_text(chapter(1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "已经有正文"):
            go(self.book, "setup")


class Cards(Book):
    def test_a_card_keeps_up_with_the_chapters(self):
        f = self.book / "characters/Owen Cole.md"
        card = "# Character Card: Owen Cole\n\n- **Name**: Owen Cole\n- **Role**: mine\n\n## My notes\nKeep.\n"
        f.write_text(card, encoding="utf-8")

        class Tells(Agents):
            said = "有了房租"

            def close(self, text):
                d = super().close(text)
                return {**d, "cards": [{"name": "Owen Cole", "change": self.said, "quote": d["payoff"]["quote"]}]}
        a = Tells()
        run(self.book, a)
        self.assertIn("These have a card: Owen Cole", a.tasks["close"][0][1])
        self.assertEqual(f.read_text(encoding="utf-8"), card + "\n## Changes\n- Ch.1: 有了房租\n")
        self.assertIn("Owen Cole：有了房租", self.read("_auto/ch001/report.md"))
        a.said = "还欠着房租"
        run(self.book, a, "--chapter", 1, "--rewrite")
        self.assertEqual(f.read_text(encoding="utf-8"), card + "\n## Changes\n- Ch.1: 还欠着房租\n")
        run(self.book, a, "--chapters", 1)
        self.assertEqual(f.read_text(encoding="utf-8"), card + "\n## Changes\n- Ch.1: 还欠着房租\n- Ch.2: 还欠着房租\n")

    def test_the_script_does_not_guess_wildly(self):
        import character_cards
        text = "Captain nodded. Captain nodded. Captain said so. " + "Paige nodded. " * 3 + "Paige looked at him and he left. "
        found = {c["name"]: c["gender"] for c in character_cards.discover_characters([("ch1.md", text)])}
        self.assertNotIn("Captain", found)
        self.assertIsNone(found["Paige"])


if __name__ == "__main__":
    unittest.main()
