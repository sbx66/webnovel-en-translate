#!/usr/bin/env python3
"""Continuity notes, money ledger and who-knows-what checks.

Usage:
  python3 scripts/continuity.py <book_dir>                 # check notes, ledger and knowledge table
  python3 scripts/continuity.py <book_dir> --chapter 18    # evidence sheet: money lines + who knows what, for a careful reader
  python3 scripts/continuity.py <book_dir> --template      # print the two tables to paste into your notes

Reads 追踪/ or tracking/ (any .md files), plus the ledger sections of a single-file story-bible.md. Never writes to the book.

What a script can be sure of is reported as FAIL (ledger arithmetic). Everything else is REVIEW: a person or
an AI reader has to look, because notes are free text.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_check  # noqa: E402
import bible_check  # noqa: E402
import qa_check  # noqa: E402
import voice_check  # noqa: E402

MONEY = re.compile(r"[-−–]?\s?\$\s?\d[\d,]*(?:\.\d+)?")
STANDING = re.compile(r"钱|资金|账|资产|知道|知情|线索|约束|规则|限制|ledger|money|asset|knows?\b|knowledge|rules?\b|constraint", re.I)
CHAPTER_REF = re.compile(r"第\s*0*(\d+)\s*(?:[-–—~至]\s*0*(\d+)\s*)?章|\bCh(?:apters?)?\.?\s*0*(\d+)(?:\s*[-–—~]\s*0*(\d+))?", re.I)
CURRENT_CHAPTER = re.compile(r"(?:当前章|当前章节|current chapter)\s*[:：]\s*(?:第\s*|Ch(?:apter)?\.?\s*)?0*(\d+)", re.I)

TEMPLATE = """## Money Ledger / 账本
| Chapter | Account | Change | Balance | Source |
| :--- | :--- | ---: | ---: | :--- |
| Ch.1 | Cash | +12.50 | 12.50 | start |
| Ch.1 | Cash | -12.50 | 0.00 | medicine for Tess |

## Knowledge / 谁知道什么
Keywords: words that give the secret away when a character says them out loud, separated by commas.
| Secret | Keywords | Who knows (since) |
| :--- | :--- | :--- |
| The system | system, the panel, 100x | Owen (Ch.1), Tess (Ch.40) |
"""


def refs(text):
    """Chapter numbers named in a string: 第4-5章 -> {4, 5}."""
    out = set()
    for a, b, c, d in CHAPTER_REF.findall(text):
        lo, hi = int(a or c), int(b or d or a or c)
        out |= set(range(lo, hi + 1)) if 0 <= hi - lo <= 50 else {lo, hi}
    return out


def split_sections(text):
    """[(heading, body)] for every markdown heading; text before the first heading gets an empty heading."""
    out, head, body = [], "", []
    for line in text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            if head or any(x.strip() for x in body):
                out.append((head, "\n".join(body).strip()))
            head, body = m.group(1).strip(), []
        else:
            body.append(line)
    if head or any(x.strip() for x in body):
        out.append((head, "\n".join(body).strip()))
    return out


THRILL_LEDGERS = ("爽点台账.md", "thrills.md")  # read by thrills.py; not a money ledger and not a note on facts


def note_files(proj):
    t = proj.get("tracking")
    if t and t.is_file():
        return [t]
    if t and t.is_dir():
        return sorted((p for p in t.glob("*.md") if not p.name.startswith("_") and p.name not in THRILL_LEDGERS), key=qa_check.natural_key)
    return []


def load_sections(proj):
    """All continuity sections: [{file, title, body, chapters}] in file order."""
    out = []
    for f in note_files(proj):
        for title, body in split_sections(f.read_text(encoding="utf-8")):
            out.append({"file": f.name, "title": title, "body": body, "chapters": refs(title)})
    bible = proj.get("bible")
    if bible and bible.is_file():
        keep = re.compile(r"ledger|账本|chapter deltas|状态变化|arc summar|knowledge|谁知道|知情", re.I)
        for title, body in split_sections(bible.read_text(encoding="utf-8")):
            if keep.search(title):
                out.append({"file": bible.name, "title": title, "body": body, "chapters": refs(title)})
    return [s for s in out if re.sub(r"[|:\-\s]", "", s["body"])]


def stale_cards(proj, latest):
    """State cards that say 'current chapter: N' but were left behind by the manuscript."""
    out = []
    for f in note_files(proj):
        m = CURRENT_CHAPTER.search(f.read_text(encoding="utf-8"))
        if m and int(m.group(1)) < latest - 1:
            out.append({"file": f.name, "says": int(m.group(1)), "latest": latest})
    return out


def notes_for_chapter(proj, chapter_no, outline="", budget=9000):
    """Notes a writer needs before Chapter N: recent entries first, then standing facts, then lines on due threads.

    Entries are never cut in the middle; what does not fit is named so nobody assumes the list is complete.
    """
    stale = {s["file"] for s in stale_cards(proj, chapter_no - 1)}
    secs = [s for s in load_sections(proj) if s["file"] not in stale]
    recent, standing, older = [], [], []
    started = set()
    for s in secs:
        ch = s["chapters"]
        if ch and max(ch) >= chapter_no:
            continue
        if ch and max(ch) >= chapter_no - 3:
            started.add(s["file"])
        if s["file"] in started:
            recent.append(s)
        elif not ch and STANDING.search(s["title"]):
            standing.append(s)
        else:
            older.append(s)
    ids = set(re.findall(r"\bF-?\d{1,4}\b", outline))
    thread_lines = [f"- [{s['title']}] {ln.strip().lstrip('- ')}" for s in older for ln in s["body"].splitlines()
                    if ids and ids & set(re.findall(r"\bF-?\d{1,4}\b", ln))]
    out, used, skipped = [], 0, []

    def add(title, body):
        nonlocal used
        if used + len(body) > budget and out:
            skipped.append(title)
            return
        used += len(body)
        out.append(f"### {title}\n{body}")

    for s in reversed(recent):  # newest first, so the budget drops the oldest
        add(s["title"] or s["file"], s["body"])
    for s in standing:
        if has_content(s["body"]):
            add(f"{s['title']} (standing note; newer entries above win)", s["body"])
    if thread_lines:
        add("Earlier notes on this chapter's threads", "\n".join(thread_lines[:12]))
    text = "\n\n".join(["(Newest first. When two entries disagree, the upper one wins.)", *out] if out else [])
    if skipped:
        text += "\n\n(Left out to save space: " + "; ".join(skipped[:12]) + ". Open the notes if this chapter needs them.)"
    for s in stale_cards(proj, chapter_no - 1):
        text += f"\n\n(Skipped {s['file']}: it still says current chapter {s['says']}, but Ch.{s['latest']} is written.)"
    return text.strip()


def has_content(body):
    """False for an empty template: nothing at all, or only tables without a filled row."""
    text = [ln for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("|")]
    return bool(text) or any(any(row) for _, rows in _tables(body) for row in rows)


def _tables(text):
    """Yield (header cells, [row cells]) for every markdown table."""
    header, rows = None, []
    for line in [*text.splitlines(), ""]:
        s = line.strip()
        if s.startswith("|"):
            cells = [re.sub(r"[*`]", "", c).strip() for c in s.strip("|").split("|")]
            if set(s) <= set("|:- "):
                continue
            if header is None:
                header = cells
            else:
                rows.append(cells)
        elif header is not None:
            yield header, rows
            header, rows = None, []


def _col(header, pattern):
    return next((i for i, h in enumerate(header) if re.search(pattern, h, re.I)), None)


def _amount(cell):
    c = cell.replace("−", "-").replace("–", "-").replace(",", "").replace("$", "").replace(" ", "")
    m = re.fullmatch(r"([+-]?)(\d+(?:\.\d+)?)", c)
    return None if not m else round(float(m.group(2)) * (-1 if m.group(1) == "-" else 1), 2)


def check_ledger(texts):
    """Check a Chapter | Account | Change | Balance table. Returns (row count, [arithmetic errors])."""
    n, errors, balance = 0, [], {}
    for text in texts:
        for header, rows in _tables(text):
            cc, ac, dc, bc = (_col(header, p) for p in (r"chapter|章", r"account|账户|科目", r"change|变动|变化|收支", r"balance|余额|结余"))
            if None in (dc, bc):
                continue
            for cells in rows:
                if len(cells) <= max(dc, bc):
                    continue
                change, stated = _amount(cells[dc]), _amount(cells[bc])
                acct = cells[ac] if ac is not None else "all"
                where = cells[cc] if cc is not None else f"row {n + 1}"
                if stated is None:
                    continue
                n += 1
                if change is not None and acct in balance:
                    want = round(balance[acct] + change, 2)
                    if abs(want - stated) >= 0.01:
                        errors.append({"chapter": where, "account": acct, "expected": want, "stated": stated,
                                       "message": f"{where} {acct}: {balance[acct]:,.2f} {change:+,.2f} = {want:,.2f}, but the ledger says {stated:,.2f}"})
                balance[acct] = stated
    return n, errors


def check_knowledge(texts, chapters, narrator="Narrator (I)"):
    """Flag a secret's keywords in the mouth of someone who should not know it yet.

    Needs a Secret | Keywords | Who knows (since) table. chapters: [(number, text)].
    """
    secrets = []
    for text in texts:
        for header, rows in _tables(text):
            sc, kc, wc = (_col(header, p) for p in (r"secret|秘密", r"keyword|关键词", r"who knows|knows|知情|知道"))
            if None in (sc, kc, wc):
                continue
            for cells in rows:
                if len(cells) <= max(sc, kc, wc):
                    continue
                keys = [k.strip() for k in re.split(r"[,，、]", cells[kc]) if len(k.strip()) >= 2]
                known = {}
                for part in re.split(r"[,，、;；]\s*", cells[wc]):
                    name = re.match(r"[A-Z][\w.'’ -]*", part.strip())
                    if name:
                        since = refs(part)
                        known[re.sub(r"\s+(?:since\s*)?$", "", name.group(0)).split()[0].lower()] = min(since) if since else 0
                if keys and known:
                    secrets.append((cells[sc], keys, known))
    hits = []
    if not secrets:
        return 0, hits
    speakers = {voice_check.explicit_speaker(p, narrator) for _, t in chapters for p in qa_check.split_paragraphs(t)} - {None}
    for num, text in chapters:
        for para in qa_check.split_paragraphs(text):
            quotes = voice_check.QUOTE.findall(para)
            who = voice_check.speaker_of(para, speakers, narrator) if quotes else None
            if not who:
                continue
            said = " ".join(quotes)
            for secret, keys, known in secrets:
                word = next((k for k in keys if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", said, re.I)), None)
                since = known.get(who.split()[0].lower())
                if word and (since is None or num < since):
                    hits.append({"chapter": num, "speaker": who, "secret": secret, "keyword": word, "line": said[:140],
                                 "since": since})
    return len(secrets), hits


def _plain(s):
    """Lower-case words only. An apostrophe counts inside a word (don't); around one it is a quotation mark."""
    s = s.lower().replace("’", "'").replace("‘", "'")
    return " ".join(re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)*", s))


def _said_in(quote, tokens, gap=6):
    """True when the quote's words appear in order with at most `gap` words slipped in ("So where," Omar said, "is it...")."""
    q = quote.split()
    if not q:
        return True
    for i, t in enumerate(tokens):
        if t != q[0]:
            continue
        pos, ok = i, True
        for w in q[1:]:
            nxt = next((j for j in range(pos + 1, min(pos + 2 + gap, len(tokens))) if tokens[j] == w), None)
            if nxt is None:
                ok = False
                break
            pos = nxt
        if ok:
            return True
    return False


def check_quotes(sections, chapters):
    """English lines the notes quote from a chapter that are no longer in it (edited, cut or moved)."""
    texts = {n: _plain(t).split() for n, t in chapters}
    out = []
    for s in sections:
        if len(s["chapters"]) != 1:
            continue
        n = next(iter(s["chapters"]))
        if n not in texts:
            continue
        for q in re.findall(r"[「“\"]([^」”\"\n]{12,200})[」”\"]", s["body"]):
            if re.search(r"[\u4e00-\u9fff]", q) or len(q.split()) < 4:
                continue
            parts = [_plain(x) for x in re.split(r"…|\.{3}|\s/\s|\s—\s", q)]
            parts = [p for p in parts if len(p.split()) >= 3] or parts  # a sign-off such as "— K.B." is not the line itself
            if all(_said_in(p, texts[n]) for p in parts):
                continue
            moved = [m for m, t in texts.items() if m != n and all(_said_in(p, t) for p in parts)]
            out.append({"chapter": n, "quote": q, "found_in": moved[:3]})
    return out


def check(proj, chapters):
    """chapters: [(number, text)] in order."""
    secs = load_sections(proj)
    files = note_files(proj)
    latest = max((n for n, _ in chapters), default=0)
    noted = set()
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if re.match(r"\s*(?:#|[-*|]|第)", line):
                noted |= refs(line)
    texts = [s["body"] for s in secs]
    rows, errors = check_ledger(texts)
    nsec, leaks = check_knowledge(texts, chapters, proj.get("narrator") or "Narrator (I)")
    return {
        "has_notes": bool(files),
        "note_files": [f.name for f in files],
        "chapters_without_notes": [n for n, _ in chapters if n not in noted] if files else [],
        "stale_cards": stale_cards(proj, latest),
        "ledger_rows": rows,
        "ledger_errors": errors,
        "secrets_tracked": nsec,
        "knowledge_leaks": leaks,
        "quotes_not_in_chapter": check_quotes([s for s in secs if s["file"] in {f.name for f in files}], chapters),
    }


def evidence_sheet(proj, chapters, number):
    """Everything about money and knowledge in Chapter N on one page, for a reader to compare."""
    text = dict(chapters).get(number)
    if text is None:
        return f"Chapter {number} not found.\n"
    lines = [f"# Continuity evidence: Chapter {number}", "",
             "Compare the chapter with the notes. Report only a contradiction you can quote from both sides.", "",
             "## Money in the chapter"]
    money = [s.strip() for p in qa_check.split_paragraphs(text) for s in qa_check.split_sentences(p) if MONEY.search(s)]
    lines += [f"- {s}" for s in money] or ["- none"]
    lines += ["", "## Notes before this chapter", notes_for_chapter(proj, number) or "(no notes found)"]
    own = [s for s in load_sections(proj) if number in s["chapters"]]
    lines += ["", "## Notes written for this chapter"] + ([f"### {s['title']}\n{s['body']}" for s in own] or ["(none yet)"])
    lines += ["", "## Questions",
              "1. Does every amount follow from the last known balance and what was spent or received since?",
              "2. Does anyone act on something they have not been told, seen or worked out?",
              "3. Do the notes for this chapter describe what the text now says, including the ending?"]
    return "\n".join(lines) + "\n"


def report_lines(c, has_payouts=False):
    """Human-readable result lines, shared with webnovel.py check. has_payouts: system money is already read from panels."""
    if not c["has_notes"] and not c["ledger_rows"]:
        return ["Continuity notes: none found (追踪/ or tracking/); money and knowledge are not checked"]
    out = [f"Continuity notes: {len(c['note_files'])} file(s) | ledger rows {c['ledger_rows']} | secrets tracked {c['secrets_tracked']}"]
    if not c["ledger_rows"] or not c["secrets_tracked"]:
        lack = " and ".join(x for x, n in (("everyday money" if has_payouts else "money", c["ledger_rows"]), ("who knows what", c["secrets_tracked"])) if not n)
        out.append(f"  (no table for {lack}, so that is not checked by script; `continuity --template` prints one to paste into your notes)")
    out += [f"  [FAIL] ledger: {e['message']}" for e in c["ledger_errors"][:10]]
    for s in c["stale_cards"]:
        out.append(f"  [REVIEW] {s['file']} still says current chapter {s['says']}; Ch.{s['latest']} is written")
    if c["chapters_without_notes"]:
        out.append("  [REVIEW] no continuity entry for Ch." + ", ".join(map(str, c["chapters_without_notes"][:15])))
    for k in c["knowledge_leaks"][:8]:
        when = f"learns it in Ch.{k['since']}" if k["since"] else "is not listed as knowing"
        out.append(f"  [REVIEW] Ch.{k['chapter']}: {k['speaker']} says \"{k['keyword']}\" ({k['secret']}; {when}): {k['line'][:80]}")
    for q in c["quotes_not_in_chapter"][:8]:
        moved = f"; found in Ch.{', '.join(map(str, q['found_in']))}" if q["found_in"] else ""
        out.append(f"  [REVIEW] notes quote a line that is not in Ch.{q['chapter']}{moved}: \"{q['quote'][:80]}\"")
    return out


def main():
    ap = argparse.ArgumentParser(description="Check continuity notes, money ledger and who knows what")
    ap.add_argument("book_dir", type=Path)
    ap.add_argument("--chapter", type=int, help="print an evidence sheet for one chapter")
    ap.add_argument("--template", action="store_true", help="print the ledger and knowledge tables to paste into your notes")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 on ledger errors")
    a = ap.parse_args()
    if a.template:
        print(TEMPLATE)
        return 0
    if not a.book_dir.is_dir():
        print(f"Not a folder: {a.book_dir}", file=sys.stderr)
        return 2
    import webnovel  # noqa: E402
    proj = webnovel.resolve_project(a.book_dir)
    ch = proj["chapters"]
    files = bible_check.chapter_files(ch) if ch and ch.is_dir() else []
    chapters = [(align_check.chapter_no(f) or i, f.read_text(encoding="utf-8")) for i, f in enumerate(files, 1)]
    if a.chapter:
        print(evidence_sheet(proj, chapters, a.chapter))
        return 0
    c = check(proj, chapters)
    print(json.dumps(c, ensure_ascii=False, indent=2) if a.json else "\n".join(report_lines(c)))
    return 1 if a.strict and c["ledger_errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
