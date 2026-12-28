#!/usr/bin/env python3
"""投稿包: everything the author pastes into Inkstone, checked against WebNovel's published rules.

  python3 scripts/webnovel.py submit <book_dir>

Reads the chapters and pitch-pack.md. While something is missing or breaks a rule it says exactly what to write and where;
when everything is there it builds 投稿包/ (or submission/) with
  正文/001 Title.txt ...    one plain-text file per chapter, ready to paste
  建书和申请表.md            title, tags, synopsis, the three long boxes of the contract form, cover prompt
  清单.md                    what is fine, what the author still has to do

It never logs in, uploads or submits anything. The limits come from the Writers Academy; see references/official-rules.md.
"""

import argparse
import difflib
import json
import re
import shlex
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import align_check  # noqa: E402
import bible_check  # noqa: E402
import format_inkstone  # noqa: E402
import init_book  # noqa: E402
import qa_check  # noqa: E402
import thrills  # noqa: E402
import title_check  # noqa: E402

SCREENING, APPLY = 4000, 12000   # words: first screening, contract application
SYNOPSIS = (1000, 1500)          # characters
BOX = 3500                       # characters in each long box of the application form
MAX_PEOPLE = 4

SECTIONS = {
    "title": r"^title|书名", "tags": r"^tags|标签", "synopsis": r"^synopsis|简介", "logline": r"^logline|一句话", "world": r"^world|世界|设定",
    "people": r"^main character|主要人物|主要角色", "outline": r"^story outline|故事大纲|大纲", "wow": r"^wow|卖点", "cover": r"^cover|封面",
}
HOW = {
    "title": "the English title on the first line (or set \"title\" in book_config.json)",
    "tags": "5-8 tags, separated by commas, the ones readers of this genre search for",
    "synopsis": f"{SYNOPSIS[0]:,}-{SYNOPSIS[1]:,} characters. The first two lines: one person in one concrete mess. Then what changes, what can be lost, and a question. "
                "No ending, no list of names, no praise for the book. Female-lead books say who the love interest is",
    "logline": "one sentence: who, what they want, what is in the way, what makes this book different",
    "world": "two to four lines: only the setting and the rules of the system or magic that drive the conflict, with their cost and limits",
    "people": f"at most {MAX_PEOPLE} people, one line each, starting with `- **Real Name** - `: who they are, what they want, their weak spot, how they stand to the lead. No MC / ML / FL",
    "outline": "for the editor, so spoilers belong here: the plot in order, arc by arc, to the ending you have in mind. Third person, present tense, no dialogue. Not a copy of the synopsis",
    "wow": "one to three lines: what this book does that others of its kind do not. Concrete, no \"good grammar\" or \"interesting plot\"",
    "cover": "an image prompt: 3:4, one focus, dark or light by genre, empty space on top for the title, no text in the picture",
}
HYPE = r"\b(?:epic|thrilling|unforgettable|must[- ]read|breathtaking|captivating|heart[- ]?pounding|rollercoaster|page[- ]turner|tapestry|delve\w*)\b"
PLACEHOLDER = r"\b(?:MC|ML|FL)\b"


def read(p):
    return p.read_text(encoding="utf-8")


def pitch_file(root):
    return next((root / n for n in ("pitch-pack.md", "投稿资料.md") if (root / n).is_file()), root / "pitch-pack.md")


def load_pitch(path):
    """{section: text} from the pitch pack. Headings may be English or Chinese; text in brackets behind them is ignored."""
    out, key = {}, None
    for line in read(path).splitlines() if path.is_file() else []:
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            title = re.sub(r"[(（].*$", "", m.group(1)).strip()
            key = next((k for k, pat in SECTIONS.items() if re.search(pat, title, re.I)), None)
        elif key:
            out[key] = out.get(key, "") + line + "\n"
    return {k: re.sub(r"<!--.*?-->", "", v, flags=re.S).strip() for k, v in out.items()}


def book_title(proj, pitch):
    """The English title: the project's own, else the first candidate in the pitch pack."""
    if not re.search(r"[\u4e00-\u9fff]", proj["title"]):
        return proj["title"]
    first = next((ln for ln in pitch.get("title", "").splitlines() if re.search(r"[A-Za-z]{2}", ln)), "")
    return re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*|\*\*|\s*[-–—(（|:：]?\s*\d+(?:\.\d+)?\s*(?:/\s*\d+)?\s*[)）|]?\s*$", "", first).strip(" *|")


def people(text):
    """Names at the start of each entry of the character section."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^\s*(?:[-*•]|\d+[.)])?\s*(?:#+\s*)?\*{0,2}([A-Z][\w'’.-]*(?:\s+[A-Z][\w'’.-]*){0,3})\*{0,2}\s*(?:\([^)]*\))?\s*(?:[-–—:：]|$)", line)
        if m:
            out.append(m.group(1))
    return out


def outline_box(p):
    """The form has one box for logline, setting and plot."""
    return "\n\n".join(x for x in (p.get("logline") and "Logline: " + p["logline"], p.get("world") and "Setting and rules:\n" + p["world"],
                                   p.get("outline") and "Plot:\n" + p["outline"]) if x)


def overlap(a, b):
    """Share of b's five-word runs that also stand in a."""
    def runs(t):
        w = [x.lower() for x in qa_check.words(t)]
        return {tuple(w[i:i + 5]) for i in range(len(w) - 4)}
    x, y = runs(a), runs(b)
    return len(x & y) / len(y) if y else 0.0


def check_pitch(p, title):
    """What still has to be written or changed: [(section, what is wrong)]."""
    bad = [(k, "empty") for k in SECTIONS if not p.get(k) and k != "title"]
    if not title:
        bad.append(("title", "no English title"))
    syn = p.get("synopsis", "")
    if syn:
        n = len(syn)
        if not SYNOPSIS[0] <= n <= SYNOPSIS[1]:
            bad.append(("synopsis", f"{n:,} characters now"))
        if re.match(r"\W*in a world\b", syn, re.I):
            bad.append(("synopsis", "opens with \"In a world\"; open on a person in trouble"))
        hype = sorted({m.group(0).lower() for m in re.finditer(HYPE, syn, re.I)})
        if hype:
            bad.append(("synopsis", "empty praise: " + ", ".join(hype)))
        if p.get("outline") and max(overlap(syn, p["outline"]), overlap(p["outline"], syn)) > 0.3:
            bad.append(("outline", "repeats the synopsis; editors reject that"))
    box = outline_box(p)
    if len(box) > BOX:
        bad.append(("outline", f"logline, setting and plot share one box of {BOX:,} characters; they have {len(box):,}"))
    if re.search(r"[\"“][^\"”\n]{12,}[\"”]", p.get("outline", "")):
        bad.append(("outline", "contains dialogue"))
    if 0 < len(p.get("outline", "")) < 600:
        bad.append(("outline", f"only {len(p['outline'])} characters; the editor has to see where the story goes"))
    who = people(p.get("people", ""))
    if p.get("people") and not who:
        bad.append(("people", "no names found"))
    if len(who) > MAX_PEOPLE:
        bad.append(("people", f"{len(who)} people: {', '.join(who)}"))
    for k in ("people", "wow"):
        if len(p.get(k, "")) > BOX:
            bad.append((k, f"{len(p[k]):,} characters, the box holds {BOX:,}"))
    for k in ("logline", "world", "outline", "people", "wow"):
        found = sorted(set(re.findall(PLACEHOLDER, p.get(k, ""))))
        if found:
            bad.append((k, f"uses {', '.join(found)} instead of a name"))
    for k in ("synopsis", "logline", "world", "outline", "people", "wow", "tags", "cover"):
        if re.search(r"[\u4e00-\u9fff]", p.get(k, "")):
            bad.append((k, "has Chinese characters in it"))
    return bad


def chapters_of(proj):
    """({number: file}, {number: [files]} for numbers used twice)."""
    d = proj["chapters"]
    return align_check.numbered(bible_check.chapter_files(d) if d and d.is_dir() else [])


def check_chapters(proj, files):
    """(total words, [chapters that must not go out like this], [weaker remarks])."""
    import webnovel  # noqa: E402
    gl = proj["glossary"]
    exact, banned = qa_check.load_glossary(gl) if gl and gl.exists() else ([], [])
    total, stop, note = 0, [], []
    for n, f in sorted(files.items()):
        q = qa_check.check(read(f), exact, banned, webnovel.chapter_range(proj, n), proj["channel"], qa_check.host_allowed(gl))
        total += q["word_count"]
        why = [label for key, label in (("cjk_fullwidth", "Chinese characters"), ("prompt_leftover", "leftover assistant text"), ("mistranslation_traps", "wrong terms")) if q["issues"][key]]
        if q["repeated_share"] >= qa_check.REPEAT_FAIL:
            why.append("repeats itself word for word")
        if why:
            stop.append((n, ", ".join(why)))
        if not 1000 <= q["word_count"]:
            note.append(f"第 {n} 章只有 {q['word_count']} 词，官方建议每章 1,000-2,000 词")
    for d in qa_check.duplicate_chapters([(f"Ch.{n}", read(f)) for n, f in sorted(files.items())]):
        stop.append((int(re.sub(r"\D", "", d["file"])), f"{d['overlap']:.0%} of it already stands in {d['same_as']}"))
    gaps = [n for n in range(1, max(files, default=0) + 1) if n not in files]
    if gaps:
        stop.append((gaps[0], "this chapter is missing"))
    return total, stop, note


def reader_lines(proj, files):
    """What the simulated new readers said about the opening."""
    f = proj["root"] / "_auto" / "readers.json"
    rows = [r for r in json.loads(read(f)) if r["chapter"] <= 3] if f.is_file() else []
    if not rows:
        return ["- [ ] 前三章还没有让新读者试读过，跑 `webnovel.py auto <书> --chapter 1 --chapters 3`"]
    last = [r for r in rows if r["chapter"] == max(x["chapter"] for x in rows)]
    yes = sum(r["next"] == "yes" for r in last)
    return [f"- [{'x' if yes * 2 > len(last) else ' '}] 模拟新读者从头读到第 {last[0]['chapter']} 章：{len(last)} 个里 {yes} 个会点下一章"]


def author_share(proj, files):
    """(chapters written by the automatic loop, chapters where the author decided something, percent of their words that are not the loop's)."""
    made = asked = words = own = 0
    for n, f in files.items():
        runs = [d for d in (proj["root"] / "_auto").glob(f"ch{n:03d}*") if (d / "run.json").is_file() and (d / "final.md").is_file()]
        if not any(json.loads(read(d / "run.json")).get("mode") == "write" for d in runs):
            continue
        made += 1
        asked += any((d / "author.json").is_file() and any(json.loads(read(d / "author.json")).values()) for d in runs)
        now = qa_check.words(read(f))
        kept = max(sum(b.size for b in difflib.SequenceMatcher(None, qa_check.words(read(d / "final.md")), now, autojunk=False).get_matching_blocks()) for d in runs)
        words, own = words + len(now), own + len(now) - kept
    return made, asked, round(100 * own / words) if words else 0


def rejection_lines(proj, files, title):
    """The reasons in real rejection letters that can be looked at before applying."""
    import editor_check  # noqa: E402
    made, asked, own = author_share(proj, files)
    out = []
    if made:
        out.append(f"- [ ] 疑似 AI：{made} 章是自动写的，其中 {asked} 章你拿过主意，你亲手改过的约占 {own}% 的词。官方没给合格线，只说几乎全由 AI 写、很少人工改的不签。这几个数只给你自己看，填表时照实说")
    page = proj["root"] / "编辑视角.md"
    fresh = page.is_file() and page.stat().st_mtime >= max(f.stat().st_mtime for f in files.values())
    out.append(f"- [{'x' if fresh else ' '}] 开头、节奏、人物：" + ("`编辑视角.md` 是最新的，里面的问题改完再交" if fresh else "没有最新的 `编辑视角.md`，先跑 `webnovel.py editor <书>`"))
    twins = editor_check.same_idea(title, editor_check.siblings(proj["root"]))
    out.append(f"- [{' ' if twins else 'x'}] 市场：" + ("和你自己的书撞点子：" + "；".join(twins) + "。编辑会一起看到，别同时交" if twins else "旁边文件夹里没有撞点子的书（只比书名）"))
    return out


def build(proj, files, pitch, total, note):
    """Write the folder and return its path."""
    root, zh = proj["root"], thrills.is_zh(proj)
    out = root / ("投稿包" if zh else "submission")
    text_dir = out / "正文"
    text_dir.mkdir(parents=True, exist_ok=True)
    for old in text_dir.glob("*.txt"):
        old.unlink()
    for n, f in sorted(files.items()):
        body = format_inkstone.fmt(read(f))
        title = re.sub(r"[/\\:*?\"<>|]", "", body.split("\n", 1)[0]).strip()
        (text_dir / f"{n:03d} {title[:60]}.txt".replace(" .txt", ".txt")).write_text(body, encoding="utf-8")

    title = book_title(proj, pitch)
    score = title_check.score_book_title(title, proj["channel"])
    box = outline_box(pitch)

    def field(name, body, limit=None):
        body = re.sub(r"\*\*|^#+\s*|`", "", body, flags=re.M)  # the form shows Markdown marks as they are
        size = f"（{len(body):,} 字符" + (f"，上限 {limit:,}）" if limit else "）")
        return [f"## {name}{size}", "", "```text", body, "```", ""]

    form = ["# 建书和申请表", "", "> 按 Inkstone 页面从上往下复制。这些是草稿：先用你自己的话改一遍再贴，官方编辑说能认出没改过的 AI 文案。", "",
            *field("书名", title), *field("标签", pitch["tags"]), *field("简介 Synopsis", pitch["synopsis"], SYNOPSIS[1]),
            "# 签约申请表（满 12,000 词再填）", "", "- Email：你自己填", "",
            *field("Story outline", box, BOX), *field("Main character", pitch["people"], BOX), *field("Book's wow-factor", pitch["wow"], BOX),
            "- Release frequency / Estimated length / 是否发过别的平台：照实选", "", *field("封面提示词", pitch["cover"])]
    (out / "建书和申请表.md").write_text("\n".join(form), encoding="utf-8")

    cover = next((p.name for p in sorted(root.glob("*")) if re.match(r"(cover|封面)", p.name, re.I) and p.suffix.lower() in (".png", ".jpg", ".jpeg")), None)
    words = f"{len(files)} 章，{total:,} 词"
    if total >= APPLY:
        now = f"{words}，够申请签约了"
    elif total >= SCREENING:
        now = f"{words}，够初筛；离申请签约还差 {APPLY - total:,} 词"
    else:
        now = f"{words}，可以先建书发章；到 {SCREENING:,} 词进初筛，到 {APPLY:,} 词才能申请签约"
    check = ["# 投稿清单", "", f"**现在：{now}。**", "", "## 已经查过", "",
             "- [x] 每章没有中文残留、AI 对话残留、大段重复，章号连续",
             f"- [x] 简介 {len(pitch['synopsis']):,} 字符（官方要求 {SYNOPSIS[0]:,}-{SYNOPSIS[1]:,}，不算摘录）",
             f"- [x] 申请表三栏都没超过 {BOX:,} 字符，人物 {len(people(pitch['people']))} 个（最多 {MAX_PEOPLE} 个），没用 MC/ML/FL 代称"]
    check += [f"- 书名打分 {score['score']}/100，只当参考：拿 60 本上榜书对过，这个分跟收藏和票数没关系", *reader_lines(proj, files),
              f"- [{'x' if cover else ' '}] 封面图" + (f"：{cover}" if cover else "：还没有，用申请表最后那段提示词生成，3:4 竖图，600×800"), *[f"- [ ] {x}" for x in note], "",
              "## 照着真拒签信查一遍", "", "拒签信写过“不能再申请签约”，第一次申请就可能是最后一次。", "", *rejection_lines(proj, files, title), "",
              "## 只能你自己做", "",
              "- [ ] **从头到尾读一遍，把不像你写的地方改掉。** 官方编辑公开说过：几乎全由 AI 生成、很少人工修改的书不予签约。表里问到 AI 就照实填",
              "- [ ] 登录 Inkstone，建书，按 `建书和申请表.md` 填，传封面",
              "- [ ] 一章一章贴 `正文/` 里的文件（第一行是章节标题）",
              "- [ ] 申请签约后至少每两天更新一次，等结果期间别断更",
              "- [ ] 被拒了先看信里有没有“不能再申请”（reapplying … no longer possible）。没有才改完再交，最多 3 次，不要原样重交", "",
              "规则出处和日期见 skill 里的 `references/official-rules.md`，以 Inkstone 页面上的最新说明为准。"]
    (out / "清单.md").write_text("\n".join(check) + "\n", encoding="utf-8")
    return out, now


def step(proj, cmd):
    """One pass: (lines to print, ready?)."""
    files, twice = chapters_of(proj)
    if not files:
        return ["还没有正文，先写章节。"], False
    path = pitch_file(proj["root"])
    if not path.is_file():
        path.write_text(init_book.PITCH.format(title=proj["title"]), encoding="utf-8")
    total, stop, note = check_chapters(proj, files)
    stop = [(n, "two files have this number: " + ", ".join(f.name for f in fs) + "; move the one that does not count out of the folder") for n, fs in twice.items()] + stop
    pitch = load_pitch(path)
    bad = check_pitch(pitch, book_title(proj, pitch))
    out = ["=== SUBMISSION PACK ==="]
    if stop:
        auto = f"python3 {shlex.quote(str(SCRIPT_DIR / 'webnovel.py'))} auto {shlex.quote(str(proj['root']))}"
        out += ["告诉用户：有几章还不能发，先修掉", "DO NOW:", *[f"  - Ch.{n}: {why}. Fix it, or run: {auto} --chapter {n}" for n, why in stop]]
    if bad:
        todo = {}
        for k, why in bad:
            todo.setdefault(k, []).append(why)
        out += ["告诉用户：正在准备简介和签约申请表", f"DO NOW: fill in {path} (keep its headings, write in plain English).",
                f"  Read the outline ({proj['outline']}), the settings ({proj['bible']}) and Chapter 1 first. Everything has to be true of the book as written."]
        out += [f"  - {k}: {'; '.join(why)}. {HOW[k]}." for k, why in todo.items()]
    if stop or bad:
        return out + ["THEN RUN AGAIN:", f"  {cmd}"], False
    folder, now = build(proj, files, pitch, total, note)
    return [f"投稿包做好了：{folder}", f"现在 {now}。", "先打开 清单.md：里面有几件事只能作者自己做。", "没有上传任何东西。"], True


def main():
    ap = argparse.ArgumentParser(description="Build the Inkstone submission pack")
    ap.add_argument("book_dir", type=Path)
    a = ap.parse_args()
    if not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(a.book_dir)
    cmd = f"python3 {shlex.quote(str(SCRIPT_DIR / 'webnovel.py'))} submit {shlex.quote(str(proj['root']))}"
    lines, ready = step(proj, cmd)
    print("\n".join([*lines, f"STATE: {'DONE' if ready else 'WAIT'}"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
