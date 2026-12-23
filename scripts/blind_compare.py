#!/usr/bin/env python3
"""Blind comparison of two drafts of the same chapter.

  python3 scripts/blind_compare.py make old.md new.md --out compare_ch5/
      -> read_1.md, read_2.md (same two drafts, opposite order) and key.json (do not open before voting)
  python3 scripts/blind_compare.py reveal compare_ch5/ --votes 1=A 2=B
      -> which draft each reader really picked

Give read_1.md and read_2.md to two separate readers (or two fresh AI sessions). A preference counts only when it
survives swapping the order; picking "A" both times is a preference for reading order, not for a draft.
"""

import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_check  # noqa: E402

INSTRUCTIONS = """# Reader sheet {n}

You are a paying Webnovel reader on a phone. Below are two versions of the same chapter. You are not told which is
newer. Read both to the end before answering. Length alone is not quality.

Answer in this form:
- Pick: A, B or = (no real difference)
- Where I would have stopped reading A: (quote the line, or "nowhere")
- Where I would have stopped reading B: (quote the line, or "nowhere")
- Best line or moment in A / in B: (quote)
- Does the ending of A make me open the next chapter? Of B?
- The one change that would help the version I picked:
"""


def clean(text):
    """Same layout for both drafts, no titles, so formatting cannot give the answer away."""
    text = text.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return "\n\n".join(re.sub(r"\s*\n\s*", " ", p) for p in qa_check.split_paragraphs(text))


def make(old, new, out, seed=None):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty")
    a, b = clean(old.read_text(encoding="utf-8")), clean(new.read_text(encoding="utf-8"))
    if a == b:
        raise ValueError("the two drafts are identical")
    out.mkdir(parents=True, exist_ok=True)
    first = random.Random(seed).choice(["old", "new"])
    second = "new" if first == "old" else "old"
    text, key = {"old": a, "new": b}, {}
    for n, (x, y) in enumerate(((first, second), (second, first)), 1):
        key[str(n)] = {"A": x, "B": y}
        (out / f"read_{n}.md").write_text(
            INSTRUCTIONS.format(n=n) + f"\n---\n\n# Version A\n\n{text[x]}\n\n---\n\n# Version B\n\n{text[y]}\n", encoding="utf-8")
    (out / "key.json").write_text(json.dumps({"sheets": key, "old": str(old), "new": str(new)}, ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8")
    return key


def reveal(key, votes):
    """votes: [(sheet, 'A' | 'B' | '=')] -> counts and a cautious verdict."""
    picked, per_sheet = {"old": 0, "new": 0, "=": 0}, {}
    for sheet, v in votes:
        who = "=" if v == "=" else key[sheet][v]
        picked[who] += 1
        per_sheet.setdefault(sheet, []).append(who)
    if set(per_sheet) != {"1", "2"}:
        verdict = "INCOMPLETE: get at least one vote on each sheet"
    else:
        lead = {s: max(("old", "new"), key=v.count) if v.count("old") != v.count("new") else "=" for s, v in per_sheet.items()}
        if lead["1"] == lead["2"] != "=":
            verdict = f"{lead['1'].upper()} preferred in both reading orders"
        else:
            verdict = "NO CLEAR DIFFERENCE: the preference did not survive swapping the order"
    return {"picked": picked, "verdict": verdict, "votes": len(votes)}


def main():
    ap = argparse.ArgumentParser(description="Blind A/B comparison of two chapter drafts")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="write two reader sheets in opposite order")
    m.add_argument("old", type=Path)
    m.add_argument("new", type=Path)
    m.add_argument("--out", type=Path, required=True, help="new or empty folder for the sheets")
    v = sub.add_parser("reveal", help="turn votes into a result")
    v.add_argument("folder", type=Path)
    v.add_argument("--votes", nargs="+", required=True, metavar="SHEET=PICK", help="e.g. 1=A 2=B 2==")
    a = ap.parse_args()
    if a.cmd == "make":
        for p in (a.old, a.new):
            if not p.is_file():
                print(f"Not found: {p}", file=sys.stderr)
                return 2
        try:
            make(a.old, a.new, a.out)
        except (FileExistsError, ValueError) as e:
            print(f"Stopped: {e}", file=sys.stderr)
            return 1
        print(f"Wrote {a.out / 'read_1.md'} and {a.out / 'read_2.md'}")
        print("Give each sheet to a separate reader, and keep key.json closed until both have answered.")
        return 0
    kf = a.folder / "key.json"
    if not kf.is_file():
        print(f"Not found: {kf}", file=sys.stderr)
        return 2
    votes = []
    for s in a.votes:
        g = re.fullmatch(r"([12])=([ABab=])", s)
        if not g:
            print(f"Bad vote '{s}': use 1=A, 2=B or 1==", file=sys.stderr)
            return 2
        votes.append((g.group(1), g.group(2).upper()))
    r = reveal(json.loads(kf.read_text(encoding="utf-8"))["sheets"], votes)
    print(f"Votes: {r['votes']} | old {r['picked']['old']} | new {r['picked']['new']} | no difference {r['picked']['=']}")
    print(f"Result: {r['verdict']}")
    if r["votes"] < 6:
        print("Few votes: treat this as a hint, and read the quoted lines before deciding.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
