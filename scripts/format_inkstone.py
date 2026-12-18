#!/usr/bin/env python3
"""Convert finished chapters into paste-ready plain text for Inkstone.

Usage:
  python3 scripts/format_inkstone.py chapters/ch12.md            # -> chapters/inkstone/ch12.txt
  python3 scripts/format_inkstone.py chapters/ --out ready/       # whole folder
  python3 scripts/format_inkstone.py ch12.md --stdout             # print instead of writing

What it does:
  - Strips Markdown (headings become the chapter title line, **bold**/*italic*/`code`, links, HR, HTML comments)
  - Straight quotes and apostrophes (Inkstone mobile renders them consistently); ... -> …
  - One blank line between paragraphs; joins hard-wrapped lines inside a paragraph
  - Keeps [System panel] lines on their own line
  - Trims trailing spaces, collapses double spaces, removes zero-width / non-breaking spaces
  - Warns about CJK residue or leftover AI/assistant text
"""

import argparse
import re
import sys
from pathlib import Path

LEFTOVER = re.compile(r"\b(?:as an AI|language model|here is the (?:next )?chapter|certainly!|word count:|"
                      r"story bible|delta|beat sheet)\b", re.I)


def fmt(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"[​‌‍﻿]", "", text).replace(" ", " ")
    title = None
    m = re.search(r"^#{1,6}\s*(.+)$", text, re.M)
    if m:
        title = m.group(1).strip()
    text = re.sub(r"^#{1,6}\s*.+$", "", text, flags=re.M)
    text = re.sub(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$", "\n", text, flags=re.M)
    text = re.sub(r"\[([^\]]+)\]\((?:https?://|\.?/)[^)]*\)", r"\1", text)  # md links, keep [panels]
    text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    text = re.sub(r"\.{3,}", "…", text)
    paras = []
    for block in re.split(r"\n\s*\n", text):
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        cur = []
        for ln in lines:
            if ln.startswith("[") and ln.endswith("]"):
                if cur:
                    paras.append(" ".join(cur))
                    cur = []
                paras.append(ln)
            else:
                cur.append(ln)
        if cur:
            paras.append(" ".join(cur))
    paras = [re.sub(r" {2,}", " ", p).strip() for p in paras]
    out = ([title, ""] if title else []) + ["\n\n".join(paras)]
    return "\n".join(out).strip() + "\n"


def warnings(text):
    w = []
    if re.search(r"[一-鿿]", text):
        w.append("CJK characters left in text")
    m = LEFTOVER.search(text)
    if m:
        w.append(f"possible leftover AI/notes text: '{m.group(0)}'")
    return w


def main():
    ap = argparse.ArgumentParser(description="Format chapters for pasting into Inkstone")
    ap.add_argument("path", type=Path)
    ap.add_argument("--out", type=Path, help="output folder (default: <chapters>/inkstone/)")
    ap.add_argument("--stdout", action="store_true")
    a = ap.parse_args()
    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    files = [a.path] if a.path.is_file() else sorted(
        p for p in a.path.glob("*") if p.suffix in (".md", ".txt") and not p.name.startswith("_"))
    out_dir = a.out or ((a.path if a.path.is_dir() else a.path.parent) / "inkstone")
    bad = 0
    for f in files:
        res = fmt(f.read_text(encoding="utf-8"))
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
