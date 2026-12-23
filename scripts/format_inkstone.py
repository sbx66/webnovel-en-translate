#!/usr/bin/env python3
"""Convert finished chapters into paste-ready plain text for Inkstone.

Usage:
  python3 scripts/format_inkstone.py chapters/ch12.md            # -> chapters/inkstone/ch12.txt
  python3 scripts/format_inkstone.py chapters/ --out ready/       # whole folder
  python3 scripts/format_inkstone.py ch12.md --keep-italic        # preserve *italic* inner thoughts/notes
  python3 scripts/format_inkstone.py ch12.md --stdout             # print instead of writing
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_check  # noqa: E402

# Avoid matching everyday English words like 'Delta Airlines'; only flag structural prompt/workflow leakage
LEFTOVER = re.compile(
    r"\b(?:story bible(?: delta)?|chapter state delta|beat sheet\s*:|part [123]\s*:)\b",
    re.I,
)
BREAK = "* * *"  # scene break; without a mark two scenes run together on the page


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def fmt(text, keep_italic=False):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text).replace("\u00a0", " ")
    text = qa_check.normalize_paragraphs(text)
    title = None
    m = re.search(r"^#{1,6}\s*(.+)$", text, re.M)
    if m:
        title = m.group(1).strip()
        text = text[:m.start()] + text[m.end():]
    text = re.sub(r"^#{1,6}\s*(.+)$", r"\n\1\n", text, flags=re.M)  # a heading inside the chapter is part of the story
    text = re.sub(r"^\s*(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$", f"\n{BREAK}\n", text, flags=re.M)
    text = re.sub(r"\[([^\]]+)\]\((?:https?://|\.?/)[^)]*\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), text)
    if not keep_italic:
        text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    text = re.sub(r"\.{3,}", "…", text)
    paras = []
    for block in re.split(r"\n\s*\n", text):
        cur = []
        for raw in block.split("\n"):
            ln = re.sub(r"^\s*>\s?", "", raw).strip()
            if not ln:
                continue
            if (ln.startswith("[") and ln.endswith("]")) or ln == BREAK or re.match(r"(?:[-•]|\d+[.)])\s", ln):
                if cur:
                    paras.append(" ".join(cur))
                    cur = []
                paras.append(ln)
            else:
                cur.append(ln)
                if raw.endswith(("  ", "\\")):  # Markdown for "new line here": letters, verses, chat messages
                    paras.append(" ".join(cur).rstrip("\\"))
                    cur = []
        if cur:
            paras.append(" ".join(cur))
    paras = [re.sub(r" {2,}", " ", p).strip() for p in paras]
    while paras and paras[-1] == BREAK:
        paras.pop()
    while paras and paras[0] == BREAK:
        paras.pop(0)
    out = ([title, ""] if title else []) + ["\n\n".join(paras)]
    return "\n".join(out).strip() + "\n"


def warnings(text):
    w = []
    if re.search(r"[\u4e00-\u9fff]", text):
        w.append("CJK characters left in text")
    m = (re.search(qa_check.LEFTOVER_LINE, text, re.I | re.M)
         or re.search(qa_check.LEFTOVER_PHRASE, qa_check.mask_quotes(text), re.I) or LEFTOVER.search(text))
    if m:
        w.append(f"possible leftover AI/notes text: '{m.group(0)}'")
    return w


def main():
    ap = argparse.ArgumentParser(description="Format chapters for pasting into Inkstone")
    ap.add_argument("path", type=Path)
    ap.add_argument("--out", type=Path, help="output folder (default: <chapters>/inkstone/)")
    ap.add_argument("--keep-italic", action="store_true", help="preserve *italic* inner thoughts / notes")
    ap.add_argument("--stdout", action="store_true")
    a = ap.parse_args()
    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    files = [a.path] if a.path.is_file() else sorted(
        (p for p in a.path.glob("*") if p.is_file() and p.suffix in (".md", ".txt") and not p.name.startswith("_")),
        key=natural_key,
    )
    out_dir = a.out or ((a.path if a.path.is_dir() else a.path.parent) / "inkstone")
    bad = 0
    for f in files:
        res = fmt(f.read_text(encoding="utf-8"), keep_italic=a.keep_italic)
        for w in warnings(res):
            print(f"WARNING {f.name}: {w}", file=sys.stderr)
            bad += 1
        if a.stdout:
            print(res)
            continue
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / (f.stem + ".txt")
        dest.write_text(res, encoding="utf-8")
        print(f"{f.name} -> {dest}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
