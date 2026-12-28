#!/usr/bin/env python3
"""人物卡和伏笔表: bring in a book that already exists, or set up the cast of a new one.

  python3 scripts/import_book.py <file or folder> --channel ml|fl [--title "..."] [--dir where]   # an existing book
  python3 scripts/import_book.py <book_dir>                  # the next step; run it again until STATE: DONE
  python3 scripts/import_book.py <book_dir> --yes            # the author agreed to the number of agents
  python3 scripts/import_book.py <book_dir> --confirm        # the author agreed to the result: write it into the book
  python3 scripts/import_book.py <book_dir> --setup [--idea "..."]   # a new book: cards and foreshadowing before Chapter 1

A source is never changed: its text is copied into a new book folder. One file with many chapters (.txt .md .docx) is cut at
its chapter headings. Agents read the chapters in parts; every card, thread and event needs a quote that is really in the
chapter, or it is dropped. Nothing is written into the settings before --confirm, and what the author wrote is never replaced.
"""

import argparse
import hashlib
import json
import re
import shlex
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import align_check  # noqa: E402
import bible_check  # noqa: E402
import init_book  # noqa: E402
import qa_check  # noqa: E402
import story_graph  # noqa: E402
import thrills  # noqa: E402
from auto_packs import fill  # noqa: E402
from auto_write import dump, items_of, load_json, number, obj, objects, text_of, write  # noqa: E402

PART = 10            # chapters one agent reads
PART_SIZE = 30000    # English words, or half as many again Chinese characters, one agent reads
ASK_ABOVE = 4        # with more reading agents than this, the author has to agree first
TRIES = 3
KINDS = (".txt", ".md", ".docx")
WAIT, OK, STOP = "STATE: WAIT", "STATE: CONFIRM", "STATE: BLOCKED"


# ---------- reading files and cutting them into chapters ----------

def load_text(f):
    if f.suffix.lower() == ".docx":
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        try:
            with zipfile.ZipFile(f) as z:
                body = ElementTree.fromstring(z.read("word/document.xml"))
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
            raise ValueError(f"打不开 {f.name}，不是正常的 Word 文件。用 Word 另存为 .docx 或 .txt 再试") from e
        lines = ("".join(t.text or "" if t.tag == w + "t" else "\n" if t.tag == w + "br" else "\t" if t.tag == w + "tab" else "" for t in p.iter()) for p in body.iter(w + "p"))
        return "\n\n".join(lines)
    raw = f.read_bytes()
    for enc in ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            pass
    raise ValueError(f"读不懂 {f.name} 的文字编码。另存为 UTF-8 的 .txt 再试")


ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
WORDS = "|".join([*TENS, *sorted(ONES, key=len, reverse=True)])
HEADING = re.compile(
    rf"^\s*#{{0,4}}\s*[*_]*(?:(?:chapter|chap\.?|ch\.?|episode)\s*(?P<n>\d+|(?:{WORDS})(?:[- ](?:{WORDS}))?\b|[IVXLC]+\b)(?=\s*$|\s*[*_:：.\-–—|]|\s+(?-i:[A-Z0-9\"“'‘(]))"
    r"|第\s*(?P<zh>\d+|[零〇一二两三四五六七八九十百千]+)\s*[章回节話话](?=\s|$|[:：.\-–—·、《“【(（]|[\u4e00-\u9fff]{1,30}\s*$)"
    r"|(?P<pre>prologue|楔子|序章)(?=\s*$|\s*[:：\-–—])|(?P<post>epilogue|尾声|终章)(?=\s*$|\s*[:：\-–—])).*$", re.I)


VOLUME = re.compile(r"^\s*[#*_ ]*(?:(?:volume|vol\.?|book|part|arc)\s+(?:\d+|[IVXLC]+|" + WORDS + r")(?:\s*[:：\-–—].*)?|第\s*[\d零〇一二两三四五六七八九十百]+\s*[卷部](?:[\s:：·].*)?)[*_ ]*$", re.I)


SIDE = re.compile(r"^\s*(?:#{1,4}\s*)?[*_]*(?:side story|bonus chapter|extra chapter|番外)(?:\s*[\dIVX]*\s*[*_]*\s*$|\s*[\dIVX]*\s*[:：\-–—].*$)", re.I)


def heading_no(m):
    """Number of a heading; 0 for a prologue, None for an epilogue."""
    if m["pre"]:
        return 0
    if m["post"]:
        return None
    s = (m["n"] or m["zh"]).lower()
    if s.isdigit():
        return int(s)
    if m["zh"]:
        return align_check.cn_to_int(s)
    if re.fullmatch(r"[ivxlc]+", s):
        v = [{"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}[c] for c in s]
        return sum(-a if a < b else a for a, b in zip(v, [*v[1:], 0]))
    return sum(TENS.get(w, ONES.get(w, 0)) for w in re.split(r"[- ]", s))


def size(text):
    """English words plus Chinese characters."""
    return len(qa_check.words(text)) + align_check.cjk_len(text)


def cut(text):
    """-> (what stands before the first chapter, [(number or None, heading, body)]). Entries of a table of contents go to the front part."""
    marks, lines, side = [], text.split("\n"), set()
    for i, line in enumerate(lines):
        m = HEADING.match(line) if len(line) <= 120 else None
        if m:
            marks.append((i, heading_no(m)))
        elif len(line) <= 120 and SIDE.match(line) and not (i and lines[i - 1].strip()):
            side.add(len(marks))
            marks.append((i, None))
    if len(side) == len(marks):
        return text, []
    parts = [(n, lines[i].strip().strip("#*_ ").strip(), "\n".join(lines[i + 1:end]).strip("\n"))
             for (i, n), end in zip(marks, [*(i for i, _ in marks[1:]), len(lines)])]
    front, out = ["\n".join(lines[:marks[0][0]])], []
    front += [f"\n番外（不算正文章节，原来排在{parts[k - 1][1] if k else '最前面'} 之后）：{parts[k][1]}\n\n{parts[k][2]}" for k in sorted(side)]  # a side story has no place in the count
    parts = [p for k, p in enumerate(parts) if k not in side]
    later = [p[0] for p in parts]
    for k, p in enumerate(parts):
        head, _, tail = p[2].rstrip().rpartition("\n")
        if k + 1 < len(parts) and len(tail) <= 60 and VOLUME.match(tail):  # the title of the next volume is not the end of this chapter
            front.append(f"{tail.strip()}（在 {parts[k + 1][1]} 之前）")
            p = (*p[:2], head.rstrip())
        if size(p[2]) < 20 and p[0] in later[k + 1:]:
            front.append(p[1] + "\n" + p[2])
        else:
            out.append(p)
    return "\n".join(front).strip(), out


def renumber(parts):
    """Chapters in reading order with one number each. Returns ([(n, heading, body)], notes for the author)."""
    notes, known = [], [n for n, _, _ in parts if n is not None]
    if any(b <= a for a, b in zip(known, known[1:])):
        notes.append("原稿的章号有重复或者每一卷重新数，已经按先后顺序重新编号")
        first = 0 if parts[0][0] == 0 else 1
        return [(k, h, b) for k, (_, h, b) in enumerate(parts, first)], notes
    out, last = [], 0
    for n, h, b in parts:
        last = last + 1 if n is None else n
        out.append((last, h, b))
    have = {n for n, _, _ in out}
    gap = [n for n in range(min(have), max(have)) if n not in have]
    if gap:
        notes.append(f"原稿里没有第 {'、'.join(map(str, gap[:20]))} 章")
    return out, notes


def collect(source):
    """Chapters of a file or a flat folder. -> (parts, [(name, text)] that are no chapters, notes)"""
    if source.is_file() and source.suffix.lower() not in KINDS:
        raise ValueError(f"只认得 .txt、.md 和 .docx，{source.name} 请先另存成其中一种")
    files = [source] if source.is_file() else sorted((f for f in source.iterdir() if f.is_file() and f.suffix.lower() in KINDS and f.name[0] not in "._~"), key=qa_check.natural_key)
    if not files:
        raise ValueError(f"{source} 里没有 .txt、.md 或 .docx 文件")
    texts = {f: load_text(f) for f in files}
    cuts = {f: cut(t) for f, t in texts.items()}
    if any(len(c[1]) > 1 for c in cuts.values()) or (source.is_file() and cuts[source][1]):
        parts, other = [], []
        for f in files:
            front, got = cuts[f]
            parts += got
            if front.strip():
                other.append((f"{f.stem}{'（正文之前）' if got else ''}", front))
        parts, notes = renumber(parts)
        return parts, other, notes
    if source.is_file():
        raise ValueError(f"在 {source.name} 里没找到章节标题，不知道从哪里分章。每章开头单独写一行“Chapter 1”或“第1章”再试；如果它就是一章，把它放进一个文件夹，改名 ch1.txt")
    by_no, twice = align_check.numbered([Path(f) for f in files])
    if twice:
        raise ValueError("有的章有两份文件，不知道哪份算数：" + "；".join(f"第 {n} 章 {'、'.join(x.name for x in fs)}" for n, fs in twice.items()))
    parts = []
    for n, f in by_no.items():
        got = cuts[f][1]
        parts.append((n, *(got[0][1:] if got and not cuts[f][0].strip() else (f"第{n}章" if align_check.cjk_len(texts[f]) > size(texts[f]) / 2 else f"Chapter {n}", texts[f].strip()))))
    used = set(by_no.values())
    parts, notes = renumber(parts)
    return parts, [(f.stem, texts[f]) for f in files if f not in used and f.with_suffix(".md") not in used], notes


def spaced(body):
    """Paragraphs with an empty line between them, however the source was typed."""
    body = "\n".join(x.rstrip() for x in body.split("\n")).strip()
    return body if "\n\n" in body else re.sub(r"\n+", "\n\n", body)


# ---------- the book folder ----------

def free(folder):
    k, base = 2, folder
    while folder.exists() and any(folder.iterdir()):
        folder, k = base.with_name(f"{base.name}-{k}"), k + 1
    return folder


def chapters_of(proj):
    """{number: file} of what has to be read: the Chinese source when nothing else is there."""
    for key in ("chapters", "source_zh"):
        d = proj.get(key)
        got = align_check.numbered(bible_check.chapter_files(d))[0] if d and d.is_dir() else {}
        if got:
            return got
    return {}


def bring_in(source, a):
    """Copy the source into a book folder. -> (book folder, notes)"""
    source, notes = source.resolve(), []
    where = (a.dir or source.parent).resolve()
    layout = source.is_dir() and any((source / d).is_dir() for d in ("chapters", "正文", "source_zh", "原文"))
    if layout:
        book = free(where / f"{source.name}-整理")
        shutil.copytree(source, book, ignore=shutil.ignore_patterns(".git", "_auto", "_import", "__pycache__"))
        title, extra = a.title or source.name, ["--bind", str(book)]
        zh = not any((source / d).is_dir() and bible_check.chapter_files(source / d) for d in ("chapters", "正文"))
        parts, other = [], []
    else:
        parts, other, notes = collect(source)
        title = a.title or (source.stem if source.is_file() else source.name)
        zh = sum(align_check.cjk_len(b) for _, _, b in parts) > sum(len(qa_check.words(b)) for _, _, b in parts)
        book = free(where / init_book.slug(title))
        extra = ["--dir", str(book.parent), "--folder", book.name]
    cmd = [sys.executable, str(SCRIPT_DIR / "init_book.py"), title, "--channel", a.channel.lower(), "--mode", "translate" if zh else "original", *extra]
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise ValueError(done.stderr.strip() or "没能建好书的文件夹")
    folder = book / ("source_zh" if zh else "chapters")
    cfg = book / "book_config.json"
    if not layout and not zh and cfg.is_file():  # finished chapters are held to the normal minimum, not to the ideal of a new book
        d = json.loads(cfg.read_text(encoding="utf-8"))
        d.pop("words_per_chapter", None)
        cfg.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    for n, head, body in parts:
        write(folder / f"ch{n:03d}.md", f"# {head}\n\n{spaced(body)}\n")
    for name, text in other:
        safe = re.sub(r"[^\w（）-]+", "_", name)
        write(book / "_import" / "other" / f"{safe}.md", text)
    gl = book / "glossary.json"
    if not zh and gl.is_file() and sum(bool(re.search(r"\[[^\]\n]*\bHost\b", b)) for _, _, b in parts) >= 3:
        d = json.loads(gl.read_text(encoding="utf-8"))  # the panels of this book say Host all along; that is the author's word, not a slip
        gl.write_text(json.dumps({**d, "宿主": "Host"}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        notes.append("系统面板一直把主角叫 Host，已记进术语表，不当错误报")
    if parts:
        total = sum(size(b) for _, _, b in parts)
        notes.insert(0, f"分成 {len(parts)} 章，共 {total:,} {'字' if zh else '词'}；原稿没有动，这是复制出来的一份")
        if other:
            notes.append(f"{len(other)} 份不是正文的内容（简介、设定之类）放在 _import/other/，会一起读")
    else:
        notes.insert(0, "整个文件夹复制了一份，原来的没有动")
    return book, notes


# ---------- task sheets ----------

READ = """# Read a Part of a Novel and Write Down What Is There

You read Ch.<<first>>-<<last>> of a novel that somebody has already written. Read every file in full, in this order:
<<files>>

Write down only what is on the page. Do not guess what comes later, do not improve anything, and do not use other books you know.
Every item needs `chapter` and `quote`: 5 to 25 words (Chinese: 6 to 40 characters) copied exactly from that chapter. A script looks each quote
up; what it cannot find is thrown away. Your explanations are in Chinese; names stay as the book writes them.

Save only this JSON to:
<<out>>

{
  "characters": [{"name": "full name as in the book", "aliases": ["other names and titles used for the same person"], "gender": "he | she | they | unknown",
    "first_person": false, "role": "中文：身份", "wants": "中文：想要什么", "hides": "中文：隐瞒或害怕什么", "voice": "中文：怎么说话，附一句原话",
    "relation": "中文：和主角的关系", "state": "中文：这一段结束时的处境", "unsure": ["fields you concluded and did not read"], "chapter": 1, "quote": "a line that shows who this is"}],
  "threads": [{"what": "中文：留给读者的悬念或伏笔", "chapter": 1, "quote": "where it is planted"}],
  "answers": [{"what": "中文：揭开了什么（也包括更早埋下的）", "chapter": 3, "quote": "where it is answered"}],
  "events": [{"time": "中文：故事里的时间", "what": "中文：关键事件", "chapter": 1, "quote": ""}],
  "money": [{"what": "中文：谁花了或收了多少，剩多少", "chapter": 1, "quote": ""}],
  "secrets": [{"what": "中文：秘密", "who": "中文：谁知道，从哪一章起", "chapter": 1, "quote": ""}],
  "good": [{"why": "中文：为什么好看", "chapter": 1, "quote": ""}],
  "weak": [{"why": "中文：为什么可能掉读者", "fix": "中文：怎么改", "chapter": 1, "quote": ""}],
  "clashes": [{"what": "中文：前后矛盾在哪", "chapter": 1, "quote": "", "chapter_2": 2, "quote_2": "the line that contradicts it"}],
  "places": [{"name": "ship, firm, place or thing with a name of its own that comes back", "what": "中文：是什么", "chapter": 1, "quote": ""}],
  "chapters": [{"n": 1, "summary": "中文一两句：发生了什么，结尾停在哪"}]
}

- Characters: everyone with a name who speaks or matters. One entry per person, also when the book uses several names. Not ships, firms or places.
- A gender comes from the pronouns in the text. When you cannot tell, write unknown.
- Threads: a question a reader would remember. Ordinary description is not a thread.
- `good` and `weak`: at most three each. `chapters`: one entry for each of these chapters: <<numbers>>.
- Lists you do not need stay empty. Inside the JSON write ' instead of ".
"""

MERGE = """# Put the Notes of <<count>> Readers Together

Each reader read one part of the same novel and did not see the others. Their notes, checked against the text, are here:
<<findings>>
<<own>>
Join what belongs together. You add no facts: everything comes from these notes, referred to by `id`.

Save only this JSON to:
<<out>>

{
  "characters": [{"from": ["1.c1", "2.c4"], "name": "<<name>>", "name_zh": "Chinese name, only for a Chinese book", "aliases": [], "gender": "he | she | they | unknown",
    "first_person": false, "role": "中文", "wants": "中文", "hides": "中文", "voice": "中文", "relation": "中文", "state": "中文：最后的处境", "unsure": ["fields that are a guess"]}],
  "threads": [{"from": ["1.t1"], "answered_by": ["2.a3"], "what": "中文", "priority": "P1 main | P2 arc | P3 detail", "by": 30, "forgotten": false}],
  "skip": ["ids of characters and threads that do not deserve an entry, such as a waiter with one line"],
  "clashes": [{"from": ["1.x1"], "what": "中文：哪里前后矛盾"}],
  "questions": ["中文：只有作者能回答的问题，最多五个，最要紧的在前"],
  "report": {
    "about": "中文两三句：这本书讲什么，写到哪了",
    "good": [{"from": "1.g1", "why": "中文"}],
    "weak": [{"from": "2.w1", "why": "中文", "fix": "中文"}],
    "routes": [{"name": "中文：一条路线", "what": "中文两三句：接下来三到五章怎么走，先兑现哪个悬念"}]
  }
}

- Every character id (…c…) and every thread id (…t…) stands in exactly one `from`, or in `skip`.
- The same person under two names is one character. Two readers who disagree about a person (gender, role, relation): do not choose, ask in `questions`.
- `answered_by`: ids of answers that settle the thread; empty when it is open. A thread nobody touched for a long time and nothing answers is `forgotten`.
- `by`: for an open thread, the latest chapter after Ch.<<last>> it should be settled in. It is a suggestion.
- When two notes contradict each other and no reader could see both, add the clash with both ids.
- Two or three routes. Inside the JSON write ' instead of ".
"""

SETUP = """# Cast and Foreshadowing of a New Book

Book: <<title>> (<<channel>>). <<idea>>
Read what the author has already written, and keep it: <<files>>
Guides, if you need them: <<guides>>

Save only this JSON to:
<<out>>

{
  "characters": [{"name": "English full name", "aliases": [], "gender": "he | she | they", "first_person": false, "role": "中文：身份", "wants": "中文：现在想要什么",
    "hides": "中文：隐瞒或害怕什么", "voice": "中文：怎么说话，附一句英文样例", "relation": "中文：和主角的关系", "state": "中文：开篇时的处境"}],
  "threads": [{"what": "中文：读者会看到什么线索", "truth": "中文：真相是什么", "planted": 1, "by": 12, "priority": "P1 | P2 | P3"}],
  "questions": ["中文：拿不准、要作者决定的，最多三个"]
}

- Three to six characters: the lead, whoever stands in the way, an ally or love interest. Everyone wants something of their own, and nobody is only good or only bad.
- They must sound different from each other: length of sentences, what they avoid, one habit. No catchphrases.
- Three to five threads: one main one that carries the first arc, the others smaller and settled earlier. Each `truth` is decided now, so that no clue has to be taken back.
- One thread is something shady a rival does early on, in front of the reader, and later falls over.
- `planted` and `by` are chapter numbers. Spread the `by` numbers; at least one is settled within the first ten chapters.
- Names fit the place and time. Not the names machines like (Elara, Lyra, Voss, Thorne, Sarah Chen). First names start with different letters; in an Eastern setting English readers also mix up Lin and Ling, Chen and Cheng, Wan and Wang.
- Inside the JSON write ' instead of ".
"""


# ---------- quotes ----------

def bare(s):
    return re.sub(r"[\W_]+", "", qa_check.straight(str(s or "")).lower())


class Pages:
    """Looks quotes up in the chapters."""

    def __init__(self, files):
        self.files, self.text = files, {}

    def find(self, quote, n=None, only=None):
        """The chapter a quote is in: the named one first. None when it is nowhere."""
        q = bare(quote)
        if len(q) < (4 if align_check.cjk_len(str(quote)) else 10):
            return None
        for k in ([n] if n in self.files else []) + [k for k in (only or self.files) if k != n]:
            if k not in self.text:
                self.text[k] = bare(load_text(self.files[k]))
            if q in self.text[k]:
                return k
        return None


LISTS = {"characters": "c", "threads": "t", "answers": "a", "events": "e", "money": "m", "secrets": "s", "good": "g", "weak": "w", "clashes": "x", "places": "p"}


def check_part(data, part, pages, k):
    """-> (findings with ids and checked quotes, problems)."""
    out, bad = {}, []
    for key, letter in LISTS.items():
        out[key] = []
        for i, it in enumerate(objects(data.get(key)), 1):
            at = pages.find(it.get("quote"), number(it.get("chapter")), part)
            if at is None:
                bad.append(f"{key} {i} ({text_of(it.get('name') or it.get('what') or it.get('why'))[:40]}): the quote is not in Ch.{part[0]}-{part[-1]}; copy a line exactly, or delete the entry")
                continue
            it = {**it, "id": f"{k}.{letter}{i}", "chapter": at}
            if key == "clashes":
                two = pages.find(it.get("quote_2"), number(it.get("chapter_2")), part)
                if two is None:
                    bad.append(f"clashes {i}: quote_2 is not in these chapters")
                    continue
                it["chapter_2"] = two
            if key == "characters" and not text_of(it.get("name")):
                bad.append(f"characters {i}: name is empty")
                continue
            out[key].append(it)
    said = {number(c.get("n")): text_of(c.get("summary")) for c in objects(data.get("chapters"))}
    out["chapters"] = [{"n": n, "summary": said[n]} for n in part if said.get(n)]
    lack = [n for n in part if not said.get(n)]
    if lack:
        bad.append(f"chapters: a summary is missing for Ch.{', '.join(map(str, lack))}")
    if not out["characters"]:
        bad.append("characters is empty")
    return out, bad


PRONOUN = {"he": "he", "him": "he", "male": "he", "男": "he", "she": "she", "her": "she", "female": "she", "女": "she", "they": "they"}


def person(c):
    name = re.sub(r"[\\/:*?\"<>|\[\]]", "", text_of(c.get("name"))).strip()
    return {**{k: text_of(c.get(k)) for k in ("name_zh", "role", "wants", "hides", "voice", "relation", "state")}, "name": name,
            "aliases": [text_of(x) for x in items_of(c.get("aliases")) if text_of(x) and text_of(x) != name], "first_person": c.get("first_person") is True,
            "gender": PRONOUN.get(re.split(r"\W", text_of(c.get("gender")).lower())[0], "unknown"), "unsure": [text_of(x) for x in items_of(c.get("unsure"))]}


def grade(v):
    m = re.search(r"P[123]", text_of(v).upper())
    return m.group(0) if m else "P2"


def check_merge(data, found, last):
    """-> (the result, problems). found: {id: finding}."""
    bad, used, people, threads = [], [], [], []
    skip = [text_of(x) for x in items_of(data.get("skip"))]

    def ids(v, letters, where):
        got = [text_of(x) for x in items_of(v)]
        wrong = [x for x in got if x not in found or x.split(".")[1][0] not in letters]
        if wrong:
            bad.append(f"{where}: no such id {', '.join(wrong)}")
        return [x for x in got if x not in wrong]
    for i, c in enumerate(objects(data.get("characters")), 1):
        src, p = ids(c.get("from"), "c", f"characters {i}"), person(c)
        if not src or not re.search(r"[A-Za-z]", p["name"]):
            bad.append(f"characters {i}: needs `from` and a name in Latin letters")
            continue
        used += src
        seen = {(found[x]["chapter"], found[x]["quote"]) for x in src}
        people.append({**p, "first": min(n for n, _ in seen), "quotes": [{"chapter": n, "quote": q} for n, q in sorted(seen)][:4]})
    for i, t in enumerate(objects(data.get("threads")), 1):
        src, ans = ids(t.get("from"), "t", f"threads {i}"), ids(t.get("answered_by"), "a", f"threads {i}")
        if not src or not text_of(t.get("what")):
            bad.append(f"threads {i}: needs `from` and `what`")
            continue
        used += src
        a = min(src, key=lambda x: found[x]["chapter"])
        end = max(ans, key=lambda x: found[x]["chapter"]) if ans else None
        by = number(t.get("by"))
        if not ans and (not by or by <= last):
            bad.append(f"threads {i}: open, so `by` has to be a chapter after Ch.{last}")
            by = last + 10
        threads.append({"what": text_of(t["what"]), "priority": grade(t.get("priority")), "planted": found[a]["chapter"], "quote": found[a]["quote"], "forgotten": t.get("forgotten") is True and not ans,
                        "answered": found[end]["chapter"] if end else None, "answer_quote": found[end]["quote"] if end else "", "by": None if ans else by})
    lost = [x for x in found if x.split(".")[1][0] in "ct" and x not in used and x not in skip]
    if lost:
        bad.append(f"not in any `from` and not in `skip`: {', '.join(lost)}")
    twice = sorted({x for x in used if used.count(x) > 1})
    if twice:
        bad.append(f"used more than once: {', '.join(twice)}")
    clashes = [{"what": text_of(c.get("what")), "lines": [{"chapter": n, "quote": q} for x in ids(c.get("from"), "".join(LISTS.values()), f"clashes {i}")
                                                       for n, q in ((found[x]["chapter"], found[x]["quote"]), (found[x].get("chapter_2"), found[x].get("quote_2"))) if n]}
               for i, c in enumerate(objects(data.get("clashes")), 1)]
    rep = obj(data.get("report"))

    def notes(key, letter):
        return [{"why": text_of(x.get("why")), "fix": text_of(x.get("fix")), **{k: found[i][k] for k in ("chapter", "quote")}}
                for n, x in enumerate(objects(rep.get(key)), 1) for i in ids(x.get("from"), letter, f"report.{key} {n}")[:1]]
    result = {"characters": people, "threads": threads, "clashes": clashes, "questions": [text_of(q) for q in items_of(data.get("questions"))][:5],
              "report": {"about": text_of(rep.get("about")), "good": notes("good", "g"), "weak": notes("weak", "w"),
                         "routes": [{"name": text_of(r.get("name")), "what": text_of(r.get("what"))} for r in objects(rep.get("routes"))][:3]}}
    if not result["report"]["about"] or not result["report"]["routes"]:
        bad.append("report: about and routes are needed")
    return result, bad, lost


def check_setup(data):
    people, bad = [person(c) for c in objects(data.get("characters"))], []
    if len(people) < 3:
        bad.append("characters: at least three")
    for p in people:
        lack = [k for k in ("role", "wants", "hides", "voice", "relation") if not p[k]]
        if not re.match(r"[A-Z]", p["name"]) or p["gender"] == "unknown" or lack:
            bad.append(f"characters {p['name'] or '?'}: {', '.join([*lack, *(['gender'] if p['gender'] == 'unknown' else [])]) or 'an English name'} is missing")
    threads = []
    for i, t in enumerate(objects(data.get("threads")), 1):
        a, b = number(t.get("planted")), number(t.get("by"))
        if not (text_of(t.get("what")) and text_of(t.get("truth")) and a and b and b > a):
            bad.append(f"threads {i}: needs what, truth, planted, and a later chapter in by")
            continue
        threads.append({"what": text_of(t["what"]), "truth": text_of(t["truth"]), "priority": grade(t.get("priority")), "planted": a, "by": b, "answered": None, "quote": "", "forgotten": False})
    if len(threads) < 3:
        bad.append("threads: at least three")
    return {"characters": people, "threads": threads, "clashes": [], "questions": [text_of(q) for q in items_of(data.get("questions"))][:3], "report": {}}, bad


# ---------- writing into the book ----------

def cell(v):
    return re.sub(r"\s+", " ", str(v or "")).replace("|", "/").strip() or "-"


def add_rows(text, words, title, header, rows):
    """Append rows to the first table with this ID column under a heading that has one of the words; make the section when there is none."""
    if not rows:
        return text
    body, lines, at, inside = ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows], text.rstrip("\n").split("\n"), None, False
    for i, line in enumerate(lines):
        if line.startswith("#"):
            inside = any(w in line.lower() for w in words) and "archiv" not in line.lower()
        elif inside and line.lstrip().startswith("|"):
            width = len(line.strip().strip("|").split("|"))
            if width == len(header):
                at = i
        if at is not None and i > at:
            break
    if at is not None:
        lines[at + 1:at + 1] = body
    else:
        lines += ["", f"## {title}", "| " + " | ".join(header) + " |", "|" + " :--- |" * len(header), *body]
    return "\n".join(lines) + "\n"


def same_person(p, known):
    """The name in the book this person already has there, or None."""
    mine = [set(x.lower().split()) for x in (p["name"], *p["aliases"]) if x]
    for k in known:
        words = set(re.sub(r"^(?:mr|mrs|ms|dr)\.\s+", "", k.lower()).split())
        if words and any(words == m or (words < m and m == mine[0]) or mine[0] < words for m in mine):
            return k
    return None


GENDER = {"he": ("Male", "he/him", "男"), "she": ("Female", "she/her", "女"), "they": ("Nonbinary", "they/them", "其他")}


def card(p, zh, origin):
    """A character card. A guess carries a mark, so nobody takes it for a fact."""
    def v(key):
        return (p[key] + ((" （待确认）" if zh else " (unconfirmed)") if key in p["unsure"] else "")) if p[key] else ("（待补充）" if zh else "(TBD)")
    g = GENDER.get(p["gender"], ("TBD", "TBD", "待确认"))
    lead = ("第一人称叙述者，" if zh else "first-person narrator; ") if p["first_person"] else ""
    also = ([p["name_zh"]] if p["name_zh"] else []) + p["aliases"]
    quotes = [f"- [Ch.{q['chapter']}] \"{q['quote']}\"" for q in p.get("quotes", [])]
    rows = ([("姓名", p["name"]), ("别名", "、".join(also)), ("性别", g[2]), ("代词", g[1] if g[1] != "TBD" else "待确认"), ("角色功能", lead + v("role")), ("与主角关系", v("relation")), ("想要什么", v("wants")),
             ("隐瞒什么", v("hides")), ("说话口气", v("voice")), ("目前处境", v("state")), ("来源", origin)] if zh else
            [("Name", p["name"]), ("Also called", ", ".join(also)), ("Gender", g[0]), ("Pronouns", g[1]), ("Role / Faction", lead + v("role")), ("Relationship to Lead", v("relation")), ("Wants", v("wants")),
             ("Hides", v("hides")), ("Voice", v("voice")), ("Where they stand", v("state")), ("Source", origin)])
    out = [f"{a}：{b}" if zh else f"- **{a}**: {b}" for a, b in rows if b]
    if quotes:
        out += ["", "## 原文" if zh else "## Quotes", *quotes]
    return ("" if zh else f"# Character Card: {p['name']}\n\n") + "\n".join(out) + "\n"


BLANK = r"(?:\(TBD\)|TBD|（待补充）|待补充|待确认)?"


def fill_blanks(text, p):
    """Put answers where a card of the author's (or a draft) was left open. Nothing that is filled in changes."""
    g = GENDER.get(p["gender"])
    want = [(r"Gender", g and g[0]), (r"性别", g and g[2]), (r"Pronouns|代词", g and g[1]), (r"Role / Faction|Role|角色功能", p["role"]), (r"Relationship to Lead|与主角关系", p["relation"]),
            (r"Motivation & Relationship to Lead", "；".join(x for x in (p["wants"], p["relation"]) if x)), (r"Wants|想要什么|动机", p["wants"]), (r"Hides|隐瞒什么", p["hides"]), (r"Voice|高辨识标签与说话口气|说话口气", p["voice"])]
    for label, value in want:
        if value:
            text = re.sub(rf"^(\W*(?:{label})\W*?[:：]\**[ \t]*){BLANK}[ \t]*$", lambda m, v=value: (m.group(1) if m.group(1)[-1] in " ：" else m.group(1) + " ") + v, text, flags=re.M)
    return text


def put_into_book(proj, r, origin, parts=()):
    """Write the agreed result. Returns lines about what was done."""
    zh, root, out = thrills.is_zh(proj), proj["root"], []
    b, cards = proj["bible"], proj["cards"]
    btext = bible_check.load_bible_text(b) if b and b.exists() else ""
    in_bible, in_cards = set(bible_check.bible_names(btext)), {f.stem for f in cards.glob("*.md") if not f.name.startswith("_")} if cards.is_dir() else set()
    made, filled, new = [], [], []
    for p in r["characters"]:
        have = same_person(p, sorted(in_cards))
        if have:
            f = cards / f"{have}.md"
            before = f.read_text(encoding="utf-8")
            after = fill_blanks(before, p)
            if after != before:
                write(f, after)
                filled.append(have)
        else:
            write(cards / f"{p['name']}.md", card(p, zh, origin))
            in_cards.add(p["name"])
            made.append(p["name"])
        if not same_person(p, sorted(in_bible)):
            new.append(p)
    target = b if b.suffix == ".md" else b / "导入整理.md"
    text = target.read_text(encoding="utf-8") if target.is_file() else ""
    locks = [(p["name"], *GENDER[p["gender"]][:2], p["role"]) for p in new if p["gender"] in GENDER]
    text = add_rows(text, ("gender lock", "性别"), "GENDER LOCK", ("Character", "Gender", "Pronouns", "Notes"), locks)
    text = add_rows(text, ("characters & voice", "人物档案"), "Characters & Voice", ("Name", "Role / Stance", "Motivation", "Voice fingerprint", "Relationships", "Status & Source"),
                    [(p["name"], p["role"], "；".join(x for x in (p["wants"], f"隐瞒：{p['hides']}" + ("（待确认）" if "hides" in p["unsure"] else "") if p["hides"] else "") if x), p["voice"], p["relation"], p["state"]) for p in new])
    places = {}
    for x in (x for f in parts for x in f["places"]):
        if text_of(x.get("name")) and not re.search(rf"^\|\s*{re.escape(cell(text_of(x['name'])))}\s*\|", btext, re.M):
            places.setdefault(text_of(x["name"]), (text_of(x["name"]), "-", text_of(x.get("what")), f"Ch.{x['chapter']}"))
    text = add_rows(text, ("locations", "地点"), "Locations & Factions", ("Name", "Type", "Notes", "Source"), list(places.values()))
    import webnovel  # noqa: E402
    known = story_graph.parse_foreshadowing([btext, *webnovel.thread_texts(proj)])
    ids, old, rows = {t["id"] for t in known}, {bare(t["setup"]) for t in known}, []
    k = 1
    for t in r["threads"]:
        setup = t["what"] + (f"（真相：{t['truth']}）" if t.get("truth") else "")
        if bare(cell(setup)) in old:
            continue
        while f"F-{k:02d}" in ids:
            k += 1
        ids.add(f"F-{k:02d}")
        status = f"Resolved (Ch.{t['answered']})" if t["answered"] else "Planned"
        rows.append((f"F-{k:02d}", t["priority"], setup, f"Ch.{t['planted']}", f"Ch.{t['answered'] or t['by']}", status))
    text = add_rows(text, ("foreshadowing", "伏笔"), "Foreshadowing (P1 main / P2 arc / P3 detail)", ("ID", "Priority", "Setup", "Planted", "Payoff target", "Status"), rows)
    write(target, text)
    if parts:
        log = [x for f in parts for x in f["chapters"]]
        lines = ["# 导入整理" if zh else "# Notes from the import", ""]
        for title, key in (("谁知道什么", "secrets"), ("钱", "money")):
            got = [f"- Ch.{x['chapter']}：{text_of(x.get('what'))}" + (f"（知道的人：{text_of(x['who'])}）" if x.get("who") else "") for f in parts for x in f[key]]
            if got:
                lines += [f"## {title}", *got, ""]
        when = {}
        for f in parts:
            for e in f["events"]:
                when.setdefault(e["chapter"], []).append("：".join(x for x in (text_of(e.get("time")), text_of(e.get("what"))) if x))
        for x in log:
            lines += [f"## 第{x['n']}章" if zh else f"## Ch.{x['n']}", f"- 概要：{x['summary']}", *[f"- {e}" for e in when.get(x["n"], [])], ""]
        write(thrills.tracking_dir(proj) / ("导入整理.md" if zh else "import-notes.md"), "\n".join(lines))
    gl, terms = proj["glossary"], {p["name_zh"]: p["name"] for p in r["characters"] if p["name_zh"]}
    if terms and gl and gl.suffix == ".json" and gl.is_file():
        now = json.loads(gl.read_text(encoding="utf-8"))
        if isinstance(now, dict) and all(isinstance(v, str) for v in now.values()):
            write(gl, json.dumps({**terms, **now}, ensure_ascii=False, indent=2) + "\n")
    rel = lambda f: f.relative_to(root) if f.is_relative_to(root) else f  # noqa: E731
    out.append(f"人物卡：新建 {len(made)} 张" + (f"（{'、'.join(made)}）" if made else "") + (f"，补全 {len(filled)} 张（{'、'.join(filled)}）" if filled else "") + f"，在 {rel(cards)}/")
    out.append(f"伏笔：新记 {len(rows)} 条，在 {rel(target)}")
    if parts:
        out.append(f"每章概要、时间线、钱、谁知道什么：{rel(thrills.tracking_dir(proj))}/")
    return out


def preview(r, title, counts=""):
    """What the author reads before saying yes."""
    out = [f"# {title}：请你看一遍", "", *([counts, ""] if counts else [])]
    rep = r["report"]
    if rep:
        out += ["## 这本书", "", rep["about"], ""]
    out += [f"## 人物（{len(r['characters'])}）", ""]
    for p in r["characters"]:
        def say(k):
            return p[k] + ("（猜的，待确认）" if k in p["unsure"] else "")
        out.append(f"- **{p['name']}**" + (f"（{p['name_zh']}）" if p["name_zh"] else "") + f"，{GENDER[p['gender']][2] if p['gender'] in GENDER else '性别没看出来'}：{say('role')}")
        out += [f"  - {a}：{say(k)}" for a, k in (("想要", "wants"), ("隐瞒", "hides"), ("说话", "voice"), ("和主角", "relation"), ("目前", "state")) if p[k]]
    open_, done = [t for t in r["threads"] if not t["answered"]], [t for t in r["threads"] if t["answered"]]
    out += ["", f"## 还没揭开的伏笔（{len(open_)}）", ""]
    for t in open_:
        out.append(f"- [{t['priority']}] {t['what']}（第 {t['planted']} 章埋，建议第 {t['by']} 章前揭开）" + ("**，看起来忘了收**" if t["forgotten"] else ""))
        out += [f"  - 真相：{t['truth']}"] if t.get("truth") else [f"  > {t['quote']}"]
    if done:
        out += ["", f"## 已经揭开的伏笔（{len(done)}）", "", *[f"- {t['what']}（第 {t['planted']} 章 → 第 {t['answered']} 章）" for t in done]]
    if r["clashes"]:
        out += ["", "## 前后矛盾", ""]
        for c in r["clashes"]:
            out += [f"- {c['what']}", *[f"  > 第 {x['chapter']} 章：{x['quote']}" for x in c["lines"]]]
    for name, key in (("好看的地方", "good"), ("可能掉读者的地方", "weak")):
        if rep.get(key):
            out += ["", f"## {name}", ""]
            for x in rep[key]:
                out += [f"- 第 {x['chapter']} 章：{x['why']}" + (f" 建议：{x['fix']}" if x["fix"] else ""), f"  > {x['quote']}"]
    if rep.get("routes"):
        out += ["", "## 接下来可以怎么写", "", *[f"{i}. **{x['name']}**：{x['what']}" for i, x in enumerate(rep["routes"], 1)]]
    if r["questions"]:
        out += ["", "## 要问你的", "", *[f"{i}. {q}" for i, q in enumerate(r["questions"], 1)]]
    return "\n".join([*out, "", "> 是 AI 读出来的，会有看漏看错的地方。看好不好看只是意见，不是读者数据。"]) + "\n"


# ---------- the steps ----------

class Import:
    def __init__(self, book, a):
        import webnovel  # noqa: E402
        self.proj, self.a = webnovel.resolve_project(book), a
        self.dir = self.proj["root"] / "_import"
        self.f = self.dir / "state.json"
        self.s = json.loads(self.f.read_text(encoding="utf-8")) if self.f.is_file() else {}
        self.cmd = f"python3 {shlex.quote(str(SCRIPT_DIR / 'webnovel.py'))} import {shlex.quote(str(self.proj['root']))}"

    def save(self):
        dump(self.f, self.s)

    def tried(self, key, f):
        """How many different answers of this file were wrong."""
        t, now = self.s.setdefault("tries", {}).setdefault(key, []), hashlib.sha1(f.read_bytes()).hexdigest()[:12]
        if now not in t:
            t.append(now)
        self.save()
        return len(t)

    def wait(self, say, do, state=WAIT, again=True):
        return [f"告诉用户：{say}", "DO NOW:", *[f"  {x}" for x in do], *(["THEN RUN AGAIN:", f"  {self.cmd}"] if again else []), state], int(state == STOP)

    def parts(self):
        files, out, load = chapters_of(self.proj), [], 0
        for n, f in files.items():
            k = size(load_text(f))
            if not out or len(out[-1]) >= PART or load + k > PART_SIZE * (1.5 if self.proj["mode"] == "translate" else 1):
                out.append([])
                load = 0
            out[-1].append(n)
            load += k
        return out

    def step(self):
        a, s = self.a, self.s
        if s.get("stage") == "done" and not (a.setup or a.again):
            return [f"这本书已经整理过了，结果在 {self.dir / 'preview.md'}。后来又加了章，想重新读一遍：{self.cmd} --again", "STATE: DONE"], 0
        if a.again and s:
            k = 1
            while (old := self.dir.with_name(f"_import_{k}")).exists():
                k += 1
            other = self.dir / "other"
            shutil.copytree(self.dir, old)
            for f in [x for x in self.dir.iterdir() if x != other]:
                f.unlink()
            self.s = s = {}
        if a.setup and s.get("kind") != "setup":
            if s and s.get("stage") != "done":
                raise ValueError("旧书还没整理完，先做完再说")
            if chapters_of(self.proj):
                raise ValueError(f"这本书已经有正文了，人物和伏笔要从正文里读出来：{self.cmd}")
            self.s = s = {"kind": "setup", "idea": a.idea or ""}
        if not s.get("kind"):
            s["kind"] = "import"
        s["solo"] = s.get("solo") or a.solo
        self.save()
        return self.setup() if s["kind"] == "setup" else self.read()

    # -- a new book --

    def setup(self):
        s, p, out, task = self.s, self.proj, self.dir / "setup.json", self.dir / "setup.md"
        if self.a.idea and self.a.idea != s["idea"]:
            s["idea"] = self.a.idea
            task.unlink(missing_ok=True)
            self.save()
        if not task.is_file():
            refs = SCRIPT_DIR.parent / "references"
            guides = [refs / x for x in ("channels.md", "outline-guide.md", *(("female-lead.md",) if p["channel"] == "FL" else ()))]
            write(task, fill(SETUP, title=p["title"], channel="female lead" if p["channel"] == "FL" else "male lead", idea=f"The author's idea: {s['idea']}" if s["idea"] else "The author gave no idea beyond the files.",
                             files=", ".join(str(f) for f in (p["bible"], p["outline"]) if f and f.exists()) or "nothing yet", guides=", ".join(map(str, guides)), out=out))
        if not out.is_file():
            return self.wait("正在定人物和伏笔", [f'Open "{task}" and do what it says (you, or a fresh agent on your strongest model).'])
        try:
            r, bad = check_setup(load_json(out))
        except ValueError as e:
            r, bad = None, [str(e)]
        if bad:
            return self.wait("人物和伏笔还差一点，正在补", [f"Fix {out}:", *[f"- {b}" for b in bad]]) if self.tried("setup", out) < TRIES else self.wait(
                "人物和伏笔填了三次还不对，需要看一下", [f"{out}:", *[f"- {b}" for b in bad]], STOP)
        return self.agree(r, "新书的人物和伏笔", "", "为新书设定，正文还没写", out)

    # -- an existing book --

    def read(self):
        s, p = self.s, self.proj
        files, parts = chapters_of(p), s.get("parts")
        if not files:
            raise ValueError(f"{p['root']} 里没有正文。新书定人物和伏笔用 --setup；旧书给我文件或文件夹")
        if not parts:
            parts = s["parts"] = self.parts()
            self.save()
        if len(parts) > ASK_ABOVE and not (s.get("agreed") or self.a.yes):
            self.save()
            return self.wait(f"这本书有 {len(files)} 章，要开 {len(parts)} 个智能体分段读，再开 1 个汇总，一共 {len(parts) + 1} 个。会花不少额度，要继续吗？",
                             ["Ask the author and wait for the answer. When they agree:", f"  {self.cmd} --yes"], OK, again=False)
        s["agreed"] = True
        pages, got, todo, bad = Pages(files), [], [], []
        for k, part in enumerate(parts, 1):
            task, out = self.dir / f"read_{k:02d}.md", self.dir / f"read_{k:02d}.json"
            if not task.is_file():
                write(task, fill(READ, first=part[0], last=part[-1], files="\n".join(f"- {files[n]}" for n in part), numbers=", ".join(map(str, part)), out=out))
            if not out.is_file():
                todo.append(task)
                continue
            try:
                f, wrong = check_part(load_json(out), part, pages, k)
            except ValueError as e:
                f, wrong = None, [str(e)]
            if wrong and self.tried(out.name, out) < TRIES:
                bad.append((out, wrong))
            elif f:
                got.append(f)
                s.setdefault("lost", {})[str(k)] = len(wrong)
            else:
                return self.wait(f"第 {part[0]}–{part[-1]} 章的阅读笔记三次都读不出来", [f"{out}: {wrong[0]}", "Delete that file and run the command again to have the part read by a fresh agent."], STOP)
        self.save()
        if todo or bad:
            do = []
            if todo:
                do += (["This host has no separate agents. Do these one after another:"] if s["solo"] else
                       [f"Start {'these ' + str(len(todo)) + ' agents at the same time' if len(todo) > 1 else 'one agent'}, each with a fresh context, unless they are already at work. Give each one its line and nothing else:"])
                do += [f'  [mid model] Read "{t}" and do exactly what it says.' for t in todo]
            for out, wrong in bad:
                do += [f"Fix {out} (ask the agent that wrote it):", *[f"  - {w}" for w in wrong[:12]]]
            return self.wait(f"正在读这本书：{len(files)} 章分成 {len(parts)} 段，读完了 {len(got)} 段", do)
        return self.merge(got, max(files))

    def merge(self, got, last):
        s, zh = self.s, self.proj["mode"] == "translate"
        task, out, notes = self.dir / "merge.md", self.dir / "merge.json", self.dir / "findings.json"
        found = {x["id"]: x for f in got for key in LISTS for x in f[key]}
        dump(notes, got)
        if not task.is_file():
            own = [f for f in (self.proj["bible"], self.proj["cards"], self.proj["outline"], self.dir / "other") if f and f.exists() and (f.is_file() or any(f.glob("*.md")))]
            write(task, fill(MERGE, count=len(got), findings=notes, last=last, out=out, name="English name for the translation; a proposal unless the author has fixed one" if zh else "full name as in the book",
                             own="The author's own notes. Where they say something, they are right:\n" + "\n".join(f"- {f}" for f in own) if own else ""))
        if not out.is_file():
            return self.wait("读完了，正在把几段笔记合成一份", ["Start one agent with a fresh context and give it only this line:", f'  [strongest model] Read "{task}" and do exactly what it says.'] if not s["solo"] else [f'Open "{task}" and do what it says.'])
        try:
            r, bad, left = check_merge(load_json(out), found, last)
        except ValueError as e:
            r, bad, left = None, [str(e)], []
        if bad and (r is None or self.tried("merge", out) < TRIES):
            if r is None and self.tried("merge", out) >= TRIES:
                return self.wait("汇总三次都读不出来，需要看一下", [f"{out}: {bad[0]}", "Delete it and run the command again."], STOP)
            return self.wait("汇总还差几处，正在补", [f"Fix {out}:", *[f"- {b}" for b in bad[:15]]])
        r["characters"] += [{**person(found[i]), "first": found[i]["chapter"], "quotes": [{k: found[i][k] for k in ("chapter", "quote")}]} for i in left if ".c" in i and re.search(r"[A-Za-z]", found[i]["name"])]
        gone = sum(s.get("lost", {}).values())
        counts = f"读了第 {min(n for p in s['parts'] for n in p)}–{last} 章，{len(got)} 个智能体分段读。" + (f"有 {gone} 条笔记在原文里找不到出处，已经扔掉。" if gone else "每一条都能在原文里找到出处。")
        return self.agree(r, "旧书整理", counts, f"Ch.1-{last}", out, got)

    def agree(self, r, title, counts, origin, out, parts=()):
        s, page = self.s, self.dir / "preview.md"
        shown = hashlib.sha1(json.dumps(r, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        write(page, preview(r, title, counts))
        if not self.a.confirm or s.get("shown") != shown:  # what gets written is always what the author has seen
            changed = bool(self.a.confirm)
            s["shown"] = shown
            self.save()
            return self.wait(("内容在你看过之后又改了，请再看一遍" if changed else "整理好了，请你看一遍") + "。现在还没有写进设定",
                             [f"Read {page} and tell the author in plain words: the people, the open threads, what clashes, what to improve, and every question in it.",
                              f"Corrections: change {out}, run {self.cmd} again, and show what changed.", f"Only after the author says yes: {self.cmd} --confirm"], OK, again=False)
        lines = put_into_book(self.proj, r, origin, parts)
        s["stage"] = "done"
        self.save()
        go = f"python3 {shlex.quote(str(SCRIPT_DIR / 'webnovel.py'))} auto {shlex.quote(str(self.proj['root']))} --chapters 1"
        return ["告诉用户：写进书里了。你自己写过的内容一个字没改", *[f"  - {x}" for x in lines],
                *(["接下来：把用户选的路线写成大纲里后面几章的细纲（“### Ch.N”），再写下一章"] if parts else ["接下来：补好大纲，写第 1 章"]), f"  {go}", "STATE: DONE"], 0


def begin(a):
    """-> (lines, exit code)"""
    src = a.path
    if not src.exists():
        raise ValueError(f"找不到 {src}")
    head, book = [], src
    if not (src.is_dir() and ((src / "book_config.json").is_file() or (src / "_import" / "state.json").is_file())):
        if a.setup:
            raise ValueError(f"{src} 还不是一本书，先跑 init 建好文件夹")
        if not a.channel:
            raise ValueError("要写明男频还是女频：--channel ml 或 fl。自己先读开头两章判断，拿不准就问用户一句")
        book, notes = bring_in(src, a)
        head = [f"书放在：{book}", *[f"  - {x}" for x in notes]]
    lines, code = Import(book, a).step()
    return ["=== IMPORT ===" if not a.setup else "=== SETUP ===", *head, *lines], code


def main():
    ap = argparse.ArgumentParser(description="人物卡和伏笔表：导入旧书，或者给新书定人物和伏笔")
    ap.add_argument("path", type=Path, help="a file or folder with an existing book, or a book folder made by this tool")
    ap.add_argument("--channel", choices=["ml", "fl", "ML", "FL"])
    ap.add_argument("--title")
    ap.add_argument("--dir", type=Path, help="where the new book folder goes (default: next to the source)")
    ap.add_argument("--setup", action="store_true", help="a new book: cast and foreshadowing before Chapter 1")
    ap.add_argument("--idea", help="with --setup: the author's idea")
    ap.add_argument("--yes", action="store_true", help="the author agreed to the number of agents")
    ap.add_argument("--confirm", action="store_true", help="the author agreed to the result; write it into the book")
    ap.add_argument("--again", action="store_true", help="read the whole book once more")
    ap.add_argument("--solo", action="store_true", help="this host has no separate agents")
    a = ap.parse_args()
    try:
        lines, code = begin(a)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
