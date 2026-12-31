#!/usr/bin/env python3
"""After editing a chapter, find what still uses the old version of a fact.

  python3 scripts/revision_impact.py <book_dir> --chapter 18                 # newest backup of Ch.18 vs the current text
  python3 scripts/revision_impact.py <book_dir> --chapter 18 --old old.md    # a backup you name
  python3 scripts/revision_impact.py <book_dir> --old 正文/_旧版/全书备份_X/   # every chapter in a full backup

Compares amounts, clock times, names and quoted lines, then looks for the old ones in the other chapters, the
continuity notes, the outline and the settings. Backups are looked up in _旧版/, _old/, _backup/ or backups/.

Everything it prints is a place to look, not an error: another chapter may use the same amount for its own reasons.
Never writes to the book.
"""

import argparse
import difflib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_check  # noqa: E402
import bible_check  # noqa: E402
import continuity  # noqa: E402
import qa_check  # noqa: E402

BACKUP_DIRS = ("_旧版", "_old", "_backup", "_backups", "backups", "旧版")
NUM_WORD = (r"(?:(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
            r"eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|and|a)[\s-]+)")
MONEY_DIGITS = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)(?:\s*(thousand|million|billion|k|m)\b)?", re.I)
MONEY_WORDS = re.compile(r"\b(" + NUM_WORD + r"+)(?:dollars?|bucks?|grand)\b", re.I)
CLOCK = re.compile(r"(?<![\d:$])([01]?\d|2[0-3]):([0-5]\d)(?!\d)(?:\s*([ap])\.?m\b\.?)?", re.I)
TOKEN = re.compile(r"\$?\d[\d,]*(?:[.:]\d+)*|[A-Za-zÀ-ỹ]+(?:['’][A-Za-z]+)?|[^\sA-Za-z0-9]")
ROUND_MONEY = 1000  # smaller amounts are searched only where they belong to this chapter, or when one was swapped for another


def moneys(text):
    """{value: text as written}."""
    out = {}
    for m in MONEY_DIGITS.finditer(text):
        v = float(m.group(1).rstrip(",").replace(",", "")) * {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9}.get(
            (m.group(2) or "").lower(), 1)
        out.setdefault(round(v, 2), m.group(0).strip().rstrip(","))
    for m in MONEY_WORDS.finditer(text):
        vals = align_check.target_numbers(m.group(1) + (" thousand" if m.group(0).lower().rstrip().endswith("grand") else ""))
        if vals:
            out.setdefault(round(max(vals), 2), m.group(0).strip())
    return out


def clocks(text):
    """{(hour on a 12-hour dial, minute): text as written}, so 15:05 in the notes equals 3:05 PM in the chapter."""
    return {(int(m.group(1)) % 12, int(m.group(2))): m.group(0).strip() for m in reversed(list(CLOCK.finditer(text)))}


def names(text):
    """{name: count} for capitalised words that also appear away from the start of a sentence."""
    out = {}
    body = re.sub(r"^#.*$", "", text, flags=re.M)
    for m in re.finditer(r"(?<=[a-z,;] )([A-ZÀ-Ỹ][a-zà-ỹ]{2,}(?: [A-ZÀ-Ỹ][a-zà-ỹ]{2,})*)", body):
        for w in sorted({m.group(1), *m.group(1).split()}):  # a fixed order, so the same text always gives the same report
            if w not in bible_check.NOT_NAMES or " " in w:
                out[w] = out.get(w, 0) + 1
    return out


def _is_fact(tok):
    return bool(re.search(r"\d", tok)) or (tok[:1].isupper() and len(tok) >= 3 and tok not in bible_check.NOT_NAMES)


def swaps(old, new):
    """Short edits that trade one fact for another: [(old phrase, new phrase, new sentence)]."""
    out = []
    a, b = qa_check.split_paragraphs(old), qa_check.split_paragraphs(new)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "replace":
            continue
        for p in a[i1:i2]:
            q = max(b[j1:j2], key=lambda x: difflib.SequenceMatcher(None, p.split(), x.split(), autojunk=False).ratio())
            if difflib.SequenceMatcher(None, p.split(), q.split(), autojunk=False).ratio() < 0.6:
                continue
            ta, tb = TOKEN.findall(p), TOKEN.findall(q)
            for t, x1, x2, y1, y2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
                x, y = ta[x1:x2], tb[y1:y2]
                if t != "replace" or len(x) > 5 or len(y) > 5:
                    continue
                if any(_is_fact(w) for w in x) and any(_is_fact(w) for w in y):
                    out.append((" ".join(x), " ".join(y), q))
    return list(dict.fromkeys(out))


def quotes_lost(old, new):
    """Dialogue of 4+ words that was in the old text and is gone from the new one."""
    said = [q for p in qa_check.split_paragraphs(old) for q in re.findall(r"[\"“]([^\"”\n]+)[\"”]", p) if len(q.split()) >= 4]
    toks = continuity._plain(new).split()
    return [q for q in dict.fromkeys(said) if not continuity._said_in(continuity._plain(q), toks)]


def compare(old, new):
    """What the edit changed. Lists hold (kind, key, text as written); a swap also carries its replacement."""
    changed = {"swapped": [], "removed": [], "added": []}
    swapped_keys = set()
    for x, y, sent in swaps(old, new):
        keys = ([("money", k) for k in moneys(x)] + [("time", k) for k in clocks(x)]) or [
            ("name", w) for w in re.findall(r"[A-ZÀ-Ỹ][\wà-ỹ]{2,}", x) if _is_fact(w)] or [("number", x)]
        for kind, key in keys:
            if (kind, key) not in swapped_keys:
                swapped_keys.add((kind, key))
                changed["swapped"].append({"kind": kind, "key": key, "old": x, "new": y, "sentence": sent[:160]})
    for kind, read in (("money", moneys), ("time", clocks), ("name", names)):
        a, b = read(old), read(new)
        for k in a:
            gone = k not in b if kind != "name" else k.lower() not in new.lower()
            if gone and (kind, k) not in swapped_keys:
                changed["removed"].append({"kind": kind, "key": k, "old": a[k] if kind != "name" else k})
        for k in b:
            if k not in a and (kind != "name" or k.lower() not in old.lower()):
                changed["added"].append({"kind": kind, "key": k, "new": b[k] if kind != "name" else k})
    traded = " | ".join(s["new"] for s in changed["swapped"])
    changed["added"] = [x for x in changed["added"] if not has(traded, x["kind"], x["key"])]
    for k in ("removed", "added"):  # "Harbor Bridge" already says "Harbor"
        full = [x["key"] for x in changed[k] if x["kind"] == "name" and " " in x["key"]]
        changed[k] = [x for x in changed[k] if x["kind"] != "name" or " " in x["key"] or not any(x["key"] in f.split() for f in full)]
    # a swapped fact that survives elsewhere in the chapter was changed in one place only
    for s in changed["swapped"]:
        s["still_in_chapter"] = has(new, s["kind"], s["key"])
    changed["lines"] = quotes_lost(old, new)
    return changed


def has(text, kind, key):
    if kind == "money":
        return key in moneys(text)
    if kind == "time":
        return key in clocks(text)
    return bool(re.search(r"(?<!\w)" + re.escape(str(key)) + r"(?!\w)", text))


def places(proj, number, chapters):
    """Everything the old fact could survive in: [(label, belongs to this chapter?, text)], one entry per paragraph or line."""
    out = []
    for n, text in chapters:
        if n != number:
            out += [(f"Ch.{n}", False, p) for p in qa_check.split_paragraphs(text)]
    for s in continuity.load_sections(proj):
        for ln in s["body"].splitlines():
            if ln.strip():
                # a bullet may name its own chapter inside a section about several
                about = continuity.refs(ln) or s["chapters"]
                out.append((f"notes {s['file']} [{s['title'][:28]}]", number in about, ln.strip()))
    for key, label in (("outline", "outline"), ("bible", "settings")):
        root = proj.get(key)
        if not root or not root.exists():
            continue
        for f in [root] if root.is_file() else sorted(root.rglob("*.md"), key=qa_check.natural_key):
            if f.name.startswith("_"):
                continue
            section = continuity.refs(f.name)
            for ln in f.read_text(encoding="utf-8").splitlines():
                if ln.startswith("#"):
                    section = continuity.refs(ln) or section
                elif ln.strip():
                    out.append((f"{label} {f.name}", number in (continuity.refs(ln) or section), ln.strip()))
    return out


def impact(proj, number, old, new, chapters):
    """Join the edit with every place that still carries the old fact."""
    c = compare(old, new)
    spots = places(proj, number, chapters)
    hits = []
    for how in ("swapped", "removed"):
        for f in c[how]:
            if f["kind"] == "number":
                continue
            for i, (label, own, text) in enumerate(spots):
                in_story = label.startswith("Ch.")
                # a name or small sum leaving this chapter says nothing about other chapters, only about notes on this one
                if not own and not (how == "swapped" or (f["kind"] == "money" and f["key"] >= ROUND_MONEY)):
                    continue
                if not own and f["kind"] == "time" and in_story:
                    continue
                if has(text, f["kind"], f["key"]):
                    newer = label.startswith("notes") and own and "new" in f and any(
                        o and lb.split(" [")[0] == label.split(" [")[0] and mentions_new(t, f) for lb, o, t in spots[i + 1:])
                    hits.append({"fact": f["old"], "kind": f["kind"], "now": f.get("new"), "where": label, "own": own, "newer_note": newer,
                                 "text": snippet(text, f["kind"], f["key"])})
    notes = [(label, text) for label, own, text in spots if not label.startswith("Ch.")]
    for q in c["lines"]:
        plain = continuity._plain(q)
        for label, text in notes:
            quoted = [continuity._plain(x) for x in re.findall(r"[「“\"]([^」”\"\n]{8,200})[」”\"]", text)]
            if any(len(x.split()) >= 4 and (f" {x} " in f" {plain} " or f" {plain} " in f" {x} ") for x in quoted):
                hits.append({"fact": q, "kind": "line", "now": None, "where": label, "own": True, "text": text[:140]})
    order = {"line": 0, "time": 1, "money": 2, "name": 3}
    seen, unique = set(), []
    for h in sorted(hits, key=lambda h: (not h["own"], order[h["kind"]])):
        k = (h["fact"], h["where"], h["text"])
        if k not in seen:
            seen.add(k)
            unique.append(h)
    c["still_used"] = unique
    return c


def mentions_new(text, fact):
    """True when a line states the replacement of a swapped fact."""
    if fact["kind"] in ("money", "time"):
        read = moneys if fact["kind"] == "money" else clocks
        return bool(set(read(fact["new"])) & set(read(text)))
    return any(has(text, "name", w) for w in re.findall(r"[A-ZÀ-Ỹ][\wà-ỹ]{2,}", fact["new"]))


def snippet(text, kind, key, width=70):
    shown = {"money": moneys, "time": clocks}[kind](text)[key] if kind in ("money", "time") else str(key)
    i = max(text.find(shown), 0)
    a, b = max(0, i - width), min(len(text), i + len(shown) + width)
    return ("…" if a else "") + text[a:b].replace("\n", " ") + ("…" if b < len(text) else "")


def find_backup(chapters_dir, number, current):
    """Newest backup of a chapter that differs from the current text: a date in the path wins over the file time."""
    found = []
    for base in (chapters_dir, chapters_dir.parent):
        for d in BACKUP_DIRS:
            if (base / d).is_dir():
                found += [p for p in (base / d).rglob("*") if p.suffix in (".md", ".txt") and align_check.chapter_no(p) == number]

    def age(p):
        dates = re.findall(r"20\d{6}", str(p.relative_to(chapters_dir.parent)))
        mtime = p.stat().st_mtime
        return (dates[-1] if dates else time.strftime("%Y%m%d", time.localtime(mtime)), mtime)

    for p in sorted(set(found), key=age, reverse=True):
        if p.read_text(encoding="utf-8").split() != current.split():
            return p
    return None


def report(number, old_path, c, limit=12):
    out = [f"=== Ch.{number}: compared with {old_path.parent.name}/{old_path.name} ==="]
    if not any(c[k] for k in ("swapped", "removed", "added", "lines")):
        return out + ["No amount, time, name or dialogue changed."]
    if c["swapped"]:
        out.append("Changed facts:")
        for s in c["swapped"][:limit]:
            out.append(f"  {s['old']} -> {s['new']}" + ("   [REVIEW] the old one is still in this chapter too" if s["still_in_chapter"] else ""))
    for key, label in (("removed", "No longer in the chapter"), ("added", "New in the chapter")):
        items = [x.get("old") or x.get("new") for x in c[key]]
        if items:
            out.append(f"{label}: " + ", ".join(items[:20]) + (f" … +{len(items) - 20}" if len(items) > 20 else ""))
    if c["lines"]:
        out.append(f"Dialogue cut or reworded: {len(c['lines'])} line(s)")
    own = [h for h in c["still_used"] if h["own"]]
    rest = [h for h in c["still_used"] if not h["own"]]
    for title, group in ((f"Notes and outline for Ch.{number} still say the old version:", own),
                         ("Elsewhere in the book (may be unrelated, read before changing):", rest)):
        if group:
            out.append(title)
            for h in group[:limit]:
                now = f" (now {h['now']})" if h["now"] else ""
                now += "  - a later note already has the new version" if h.get("newer_note") else ""
                out.append(f"  [REVIEW] {h['where']} | {h['fact'][:60]}{now}\n           {h['text']}")
            if len(group) > limit:
                out.append(f"  … {len(group) - limit} more; use --json for all")
    if not own and not rest:
        out.append("Nothing else still uses the old facts.")
    return out


def main():
    ap = argparse.ArgumentParser(description="Find leftovers of the old version after editing a chapter")
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--chapter", type=int, help="chapter that was edited")
    ap.add_argument("--old", type=Path, help="old chapter file, or a folder holding a full backup")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(a.book_dir)
    ch_dir = proj["chapters"]
    if not ch_dir or not ch_dir.is_dir():
        print("No chapters folder found.", file=sys.stderr)
        return 2
    files = {align_check.chapter_no(f) or i: f for i, f in enumerate(bible_check.chapter_files(ch_dir), 1)}
    chapters = [(n, f.read_text(encoding="utf-8")) for n, f in sorted(files.items())]
    now = dict(chapters)
    old = a.old if a.old is None or a.old.exists() else a.book_dir / a.old
    if old is not None and not old.exists():
        print(f"Not found: {a.old}", file=sys.stderr)
        return 2
    if old is None and a.chapter is None:
        ap.error("give --chapter N, or --old with a backup folder")

    jobs = []
    if old is not None and old.is_dir():
        for f in bible_check.chapter_files(old):
            n = align_check.chapter_no(f)
            if n in now and a.chapter in (None, n) and f.read_text(encoding="utf-8").split() != now[n].split():
                jobs.append((n, f))
    else:
        n = a.chapter or align_check.chapter_no(old)
        if n not in now:
            print(f"Chapter {n} not found in {ch_dir}", file=sys.stderr)
            return 2
        old = old or find_backup(ch_dir, n, now[n])
        if old is None:
            print(f"No older copy of Ch.{n} found in {', '.join(BACKUP_DIRS[:3])}/. Pass one with --old.", file=sys.stderr)
            return 1
        jobs.append((n, old))
    results = [(n, f, impact(proj, n, f.read_text(encoding="utf-8"), now[n], chapters)) for n, f in jobs]
    if a.json:
        print(json.dumps([{"chapter": n, "old_file": str(f), **c} for n, f, c in results], ensure_ascii=False, indent=2))
        return 0
    print("\n\n".join("\n".join(report(n, f, c)) for n, f, c in results) or "Every chapter matches the backup.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
