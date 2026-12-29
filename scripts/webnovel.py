#!/usr/bin/env python3
"""Webnovel EN Unified CLI & Interactive Menu:
  menu (default), auto, thrills, submit, init, doctor, check, golden3, analyze, cards, titles, context, dashboard, contract,
  continuity, payouts, impact, data, peers, compare.

Usage:
  python3 scripts/webnovel.py [menu] [book_dir] [--choice 1..9] [--list]
  python3 scripts/webnovel.py auto <book_dir> [--chapters 3 | --until-words 12000 [--submit] | --chapter 5 [--fix 1,3] [--ask "..."]] [--quick] [--solo] [--status]
  python3 scripts/webnovel.py thrills <book_dir> [--template] [--json]
  python3 scripts/webnovel.py submit <book_dir>
  python3 scripts/webnovel.py init "Book Title" --channel ml [--mode original|translate] [--dir PATH | --bind PATH]
  python3 scripts/webnovel.py doctor <book_dir> [--json]
  python3 scripts/webnovel.py check <book_dir> [--published 0] [--paywall 35] [--strict] [--json]
  python3 scripts/webnovel.py golden3 <book_dir> [--channel ml|fl] [--json]
  python3 scripts/webnovel.py analyze <book_dir> [--range 1-14] [--window 4] [--out report.md] [--json]
  python3 scripts/webnovel.py cards <book_dir> [--min-mentions 3] [--write] [--json]
  python3 scripts/webnovel.py titles <book_dir> [--book-title "My Title"] [--json]
  python3 scripts/webnovel.py context <book_dir> --chapter 16 [--out task_ch16.md]
  python3 scripts/webnovel.py dashboard <book_dir> [--out dashboard.html]
  python3 scripts/webnovel.py contract <book_dir> [--out contract_audit.md]
  continuity, payouts, impact, data, peers, compare: see `webnovel.py <command> --help`

Supports both standard English scaffolds (chapters/, story-bible.md, outline.md, glossary.json)
and Chinese/hybrid project folders (正文/, 设定/, 大纲/, 设定/术语表.md) automatically.
"""

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

VERSION = "4.7"
# MGS (minimum guarantee) counts words per DAY; words_per_chapter is the per-chapter quality range
MGS_DAILY_WORDS = 1500
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import align_check  # noqa: E402
import bible_check  # noqa: E402
import character_cards  # noqa: E402
import continuity  # noqa: E402
import init_book  # noqa: E402
import payouts  # noqa: E402
import qa_check  # noqa: E402
import schedule  # noqa: E402
import story_graph  # noqa: E402
import title_check  # noqa: E402
import voice_check  # noqa: E402


def resolve_project(book_dir: Path):
    """Resolve config and directory paths for either English or Chinese project layouts."""
    root = book_dir.resolve()
    cfg_path = root / "book_config.json"
    cfg = {}
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    detected = init_book.detect_existing_paths(root)
    paths_cfg = cfg.get("paths", {})

    def pick(key):
        rel = paths_cfg.get(key) or detected.get(key)
        return (root / rel) if rel else None

    narrator = cfg.get("narrator") or "Narrator (I)"
    if narrator == "Narrator (I)":
        narrator = detect_narrator(pick("cards")) or narrator

    return {
        "root": root,
        "config_path": cfg_path if cfg_path.exists() else None,
        "title": cfg.get("title", root.name),
        "mode": cfg.get("mode", "translate" if pick("source_zh") and pick("source_zh").exists() else "original"),
        "channel": str(cfg.get("channel", "ML")).upper(),
        "published": cfg.get("published"),
        "paywall": cfg.get("paywall"),
        "chapters_per_day": max(1, int(cfg.get("chapters_per_day", 1))),
        "words_per_chapter": tuple(cfg.get("words_per_chapter", [qa_check.WC_MIN, qa_check.WC_MAX])),  # what a finished chapter is held to
        "words_to_write": tuple(cfg.get("words_per_chapter", qa_check.WC_IDEAL)),                       # what a new one aims for
        "narrator": narrator,
        "chapters": pick("chapters"),
        "bible": pick("bible"),
        "cards": pick("cards"),
        "glossary": pick("glossary"),
        "outline": pick("outline"),
        "source_zh": pick("source_zh"),
        "tracking": pick("tracking"),
    }


def point_of_view(proj):
    """For writers and editors. "Narrator (I)" is only the label voice_check uses when no name is set."""
    name = proj["narrator"]
    if name and name != "Narrator (I)":
        return f"first person, told by {name}"
    return "not set for this book; follow the style notes and the earlier chapters"


def detect_narrator(cards_dir):
    """First name of the card marked as first-person narrator (第一人称 / 叙述者 / first-person / narrator)."""
    if not cards_dir or not cards_dir.is_dir():
        return None
    for f in sorted(cards_dir.glob("*.md"), key=qa_check.natural_key):
        if f.name.startswith("_") or not re.match(r"[A-Z]", f.stem):
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            if re.match(r"^\W*(?:角色定位|定位|角色功能|身份|role|pov)\W*[:：]", line, re.I) and re.search(
                    r"第一人称|叙述者|first[- ]person|\bnarrator\b", line, re.I):
                return re.sub(r"^(?:Mr|Mrs|Ms|Dr)\.\s+", "", f.stem).split()[0]
    return None


def outline_range(proj, chapter_no):
    """English word range written in the chapter's own outline, or None."""
    if proj.get("outline") and proj["outline"].exists():
        return qa_check.parse_word_target(find_chapter_outline(proj["outline"], chapter_no))
    return None


def chapter_range(proj, chapter_no):
    """Word range a finished chapter is checked against: its own outline first, then the book's setting."""
    return outline_range(proj, chapter_no) or proj["words_per_chapter"]


def writing_range(proj, chapter_no):
    """Word range a new draft aims for. Without a setting of the author's own it is higher than what a check insists on."""
    return outline_range(proj, chapter_no) or proj["words_to_write"]


def thread_texts(proj):
    """Outline files plus the tracking folder's own foreshadowing table."""
    notes = [f.read_text(encoding="utf-8") for f in continuity.note_files(proj) if re.search(r"伏笔|foreshadow", f.name, re.I)]
    return [*story_graph.load_texts(proj["outline"]), *notes]


def run_doctor(proj):
    """Structural health check on a Webnovel project folder."""
    issues, info = [], {}
    ch_dir = proj["chapters"]
    if not ch_dir or not ch_dir.exists():
        issues.append("Missing chapters directory (expected 'chapters/' or '正文/')")
        ch_files = []
    else:
        ch_files = bible_check.chapter_files(ch_dir)
    info["chapter_files"] = len(ch_files)

    nums = []
    for f in ch_files:
        n = align_check.chapter_no(f)
        if n is not None:
            nums.append(n)
    if nums:
        dups = sorted({n for n in nums if nums.count(n) > 1})
        if dups:
            issues.append(f"Duplicate chapter numbers: {dups}")
        lo, hi = min(nums), max(nums)
        gaps = sorted(set(range(lo, hi + 1)) - set(nums))
        if gaps:
            issues.append(f"Missing chapter numbers in sequence ({lo}..{hi}): {gaps[:15]}")
        info["chapter_range"] = [lo, hi]

    bible = proj["bible"]
    if not bible or not bible.exists():
        issues.append("Missing Story Bible (expected 'story-bible.md' or '设定/')")
        info["known_characters"] = 0
    else:
        names = bible_check.bible_names(bible_check.load_bible_text(bible))
        info["known_characters"] = len(names)
        if not names:
            issues.append(f"Story Bible ({bible.name}) has 0 recorded characters in GENDER LOCK / character cards")

    gl = proj["glossary"]
    if gl and gl.exists():
        try:
            exact, banned = qa_check.load_glossary(gl)
            info["glossary"] = {"file": str(gl.relative_to(proj["root"])), "exact": len(exact), "banned": len(banned)}
        except Exception as e:
            issues.append(f"Glossary parse error ({gl.name}): {e}")
    else:
        info["glossary"] = None

    return {"healthy": len(issues) == 0, "title": proj["title"], "channel": proj["channel"],
            "mode": proj["mode"], "info": info, "issues": issues}


def run_check(proj, published=None, paywall=None):
    """Unified full-project quality gate."""
    published = proj["published"] if published is None else published
    doc = run_doctor(proj)
    ch_dir = proj["chapters"]
    ch_files = bible_check.chapter_files(ch_dir) if (ch_dir and ch_dir.exists()) else []

    exact, banned = ([], [])
    if proj["glossary"] and proj["glossary"].exists():
        exact, banned = qa_check.load_glossary(proj["glossary"])

    qa_results = {}
    dups = qa_check.duplicate_chapters([(f.name, f.read_text(encoding="utf-8")) for f in ch_files])
    allow_host = qa_check.host_allowed(proj["glossary"])
    numbered = []
    for i, f in enumerate(ch_files, 1):
        n, text = align_check.chapter_no(f) or i, f.read_text(encoding="utf-8")
        numbered.append((n, text))
        qa_results[f.name] = qa_check.check(text, exact, banned, chapter_range(proj, n), proj["channel"], allow_host)
    cont_res = continuity.check(proj, numbered) if ch_files else None
    pay_res = payouts.trace(numbered)

    total_words = sum(r["word_count"] for r in qa_results.values())
    avg_ai = round(sum(r["ai_score"] for r in qa_results.values()) / max(len(qa_results), 1), 1)
    avg_appeal = round(sum(r["appeal"]["score"] for r in qa_results.values()) / max(len(qa_results), 1), 1)
    qa_pass_count = sum(1 for r in qa_results.values() if r["pass"])

    bible_res = None
    graph_res = None
    if proj["bible"] and proj["bible"].exists() and ch_files:
        btxt = bible_check.load_bible_text(proj["bible"])
        ch_pairs = [(f.name, f.read_text(encoding="utf-8")) for f in ch_files]
        bible_res = bible_check.check(btxt, ch_pairs)
        otxts = thread_texts(proj)
        graph_res = story_graph.analyze(btxt, ch_pairs, otxts, proj["channel"])

    voice_res = voice_check.check([f.read_text(encoding="utf-8") for f in ch_files], 5, proj["narrator"]) if ch_files else None
    cards_res = (
        character_cards.sync_cards(ch_dir, proj["bible"], proj["cards"], 3, proj["narrator"], write=False)
        if (ch_dir and ch_dir.exists() and ch_files) else None
    )

    align_res = None
    if proj["source_zh"] and proj["source_zh"].is_dir() and ch_dir and ch_dir.is_dir():
        gl_map = align_check.load_glossary(proj["glossary"]) if (proj["glossary"] and proj["glossary"].suffix == ".json") else {}
        matched = align_check.pairs(proj["source_zh"], ch_dir)
        if matched:
            align_res = {f"{s.name}->{t.name}": align_check.check(s.read_text(encoding="utf-8"), t.read_text(encoding="utf-8"), gl_map)
                         for s, t in matched}

    sched_res = schedule.plan([r["word_count"] for r in qa_results.values()], min(published or 0, len(ch_files)), MGS_DAILY_WORDS, proj["chapters_per_day"], paywall) if ch_files else None
    titles_res = title_check.check_chapter_titles(ch_files) if ch_files else None
    book_title_res = (
        title_check.score_book_title(proj["title"], proj["channel"])
        if re.search(r"[A-Za-z]", proj["title"]) and not re.search(r"[\u4e00-\u9fff]", proj["title"])
        else None
    )

    all_pass = (
        doc["healthy"]
        and qa_pass_count == len(qa_results)
        and not dups
        and not (cont_res and cont_res["ledger_errors"])
        and not pay_res["errors"]
        and (not bible_res or not (bible_res["dead_reappearances"] or bible_res["gender_mismatches"]))
        and (not align_res or all(v["pass"] for v in align_res.values()))
    )
    return {
        "pass": all_pass,
        "title": proj["title"],
        "channel": proj["channel"],
        "mode": proj["mode"],
        "chapters_count": len(ch_files),
        "total_words": total_words,
        "avg_ai_score": avg_ai,
        "avg_reader_appeal": avg_appeal,
        "qa_passed_chapters": qa_pass_count,
        "doctor": doc,
        "qa": qa_results,
        "words_per_chapter": list(proj["words_per_chapter"]),
        "chapters_per_day": proj["chapters_per_day"],
        "duplicate_chapters": dups,
        "continuity": cont_res,
        "payouts": pay_res,
        "book_title": book_title_res,
        "chapter_titles": titles_res,
        "bible": bible_res,
        "story_graph": graph_res,
        "voice": voice_res,
        "character_cards": cards_res,
        "align": align_res,
        "schedule": sched_res,
        "published_known": published is not None,
    }


def find_chapter_outline(outline_path: Path, chapter_no: int) -> str:
    """Extract beat sheet / detailed outline for Chapter N from outline.md or 大纲/ folder."""
    if not outline_path or not outline_path.exists():
        return "(No outline file found for this chapter — draft a 4-line Beat Sheet first.)"
    if outline_path.is_dir():
        for p in sorted(outline_path.glob("*.md"), key=qa_check.natural_key):
            m = re.search(r"(\d+)", p.stem)
            if m and ("细纲" in p.stem or "ch" in p.stem.lower()) and int(m.group(1)) == chapter_no:
                return p.read_text(encoding="utf-8").strip()
        # Fallback: look for chapter mention in volume outlines
        snippets = []
        for p in sorted(outline_path.glob("*.md"), key=qa_check.natural_key):
            for line in p.read_text(encoding="utf-8").splitlines():
                if re.search(rf"第\s*0*{chapter_no}\s*章|\bCh(?:apter)?\.?\s*0*{chapter_no}\b", line, re.I):
                    snippets.append(f"[{p.name}] {line.strip()}")
        return "\n".join(snippets[:10]) if snippets else "(No dedicated chapter outline found in folder.)"

    text = outline_path.read_text(encoding="utf-8")
    pat = re.compile(rf"(^###?\s*(?:Ch(?:apter)?\.?\s*0*{chapter_no}|第\s*0*{chapter_no}\s*章)\b.*?)(?=^##|\Z)", re.I | re.M | re.S)
    m = pat.search(text)
    return m.group(1).strip() if m else "(No Beat Sheet section for this chapter in outline.md yet.)"


def find_source_chapter(source_dir, chapter_no: int):
    """Return the Chinese source file for Chapter N, or None."""
    if not source_dir or not source_dir.is_dir():
        return None
    for p in sorted(source_dir.glob("*"), key=qa_check.natural_key):
        if p.suffix in (".md", ".txt") and not p.name.startswith("_") and align_check.chapter_no(p) == chapter_no:
            return p
    return None


def short_name(fname):
    n = align_check.chapter_no(Path(fname))
    return f"Ch.{n}" if n else fname


def print_blockers(r):
    """Print every finding that decides, or should inform, the overall result."""
    for name, q in r["qa"].items():
        if q["pass"]:
            continue
        why = []
        if q["word_count_status"] == "SHORT":
            why.append(f"{q['word_count']}w is under the {q['word_target'][0]:,} minimum")
        if q["repeated_share"] >= qa_check.REPEAT_FAIL:
            why.append(f"{q['repeated_share']:.0%} repeated text")
        why += [f"{k}: {q['issues'][k][0][1]}" for k in ("cjk_fullwidth", "mistranslation_traps", "prompt_leftover") if q["issues"][k]]
        print(f"  [FAIL] {name}: {'; '.join(why)}")
    items = list(r["qa"].items())
    for label, test in (("over the word target", lambda q: q["word_count_status"] == "LONG"),
                        (f"AI-tell signals above {qa_check.AI_PASS}", lambda q: q["ai_score"] > qa_check.AI_PASS),
                        ("maybe a literal translation, look at it", lambda q: q["issues"]["check_terms"]),
                        ("she forgives him: has he paid for it on the page?", lambda q: q["issues"]["fl_forgiveness"]),
                        ("a scene with force: it must not read as romance", lambda q: q["issues"]["fl_force"]),
                        ("ending closes the scene", lambda q: q["hook_type"] == "none"),
                        ("read the ending yourself; no hook word, which is common on the charts too", lambda q: q["hook_type"] == "unclear"),
                        ("no blank lines between paragraphs", lambda q: q["issues"]["missing_blank_lines"])):
        hit = [n for n, q in items if test(q)]
        if hit:
            print(f"  [REVIEW] {label}: " + ", ".join(short_name(n) for n in hit[:20]))
    for d in r["duplicate_chapters"]:
        print(f"  [FAIL] {d['file']}: {d['overlap']:.0%} of the text already appeared in {d['same_as']}")
    if r["align"] is not None:
        bad = {k: v for k, v in r["align"].items() if not v["pass"]}
        print(f"Translation alignment: {len(r['align']) - len(bad)}/{len(r['align'])} chapters OK")
        for name, v in bad.items():
            parts = []
            if v["missing_numbers"]:
                parts.append("numbers missing: " + ", ".join(v["missing_numbers"][:8]))
            if v["missing_glossary_terms"]:
                parts.append("terms missing: " + ", ".join(v["missing_glossary_terms"][:8]))
            if v["ratio_status"] != "OK":
                parts.append(f"length {v['ratio']}: {v['ratio_status']}")
            print(f"  [FAIL] {name}: {'; '.join(parts)}")
    elif r["mode"] == "translate" and r["chapters_count"]:
        print("Translation alignment: NOT CHECKED (no Chinese source file matches a chapter number)")
    if r["continuity"]:
        print("\n".join(continuity.report_lines(r["continuity"], bool(r["payouts"]["payouts"]))))
    for line in payouts.report_lines(r["payouts"], table=False):
        print(line)
    b = r["bible"]
    if b:
        for g in b["gender_mismatches"]:
            print(f"  [FAIL] {g['character']} is locked as {g['locked']}, but {g['against']} sentence(s) disagree and only {g['matching']} agree")
        for d in b["dead_reappearances"][:5]:
            print(f"  [FAIL] {d['file']}: dead character {d['character']} appears")
        if b["pronoun_conflicts"]:
            print(f"Pronoun conflicts to review: {len(b['pronoun_conflicts'])}")
            for c in b["pronoun_conflicts"][:3]:
                print(f"  [REVIEW] {c['file']}: {c['character']} is {c['locked']} -> {c['sentence'][:90]}")
        if b["unrecorded_names"]:
            print("Names not in the Story Bible: " + ", ".join(w for w, _, _ in b["unrecorded_names"][:8]))
    for t in (r["story_graph"] or {}).get("overdue_foreshadowing", [])[:5]:
        print(f"  [REVIEW] overdue foreshadowing {t['id']} (target {t['target_raw']}): {t['setup']}")


def select_active_cards(cards_dir: Path, reference_text: str, narrator: str = None):
    """Load only character cards mentioned in Chapter N's outline or neighbor ending."""
    if not cards_dir or not cards_dir.exists():
        return []
    selected = []
    for f in sorted(cards_dir.glob("*.md"), key=qa_check.natural_key):
        if f.name.startswith("_"):
            continue
        txt = f.read_text(encoding="utf-8").strip()
        stem_clean = re.sub(r"^(?:Mr\.|Mrs\.|Ms\.|Dr\.)\s+", "", f.stem).strip()
        tokens = [t for t in [f.stem, stem_clean, *stem_clean.split()] if len(t) >= 3]
        is_lead = narrator and any(narrator.lower() == t.lower() for t in tokens)
        if is_lead or any(re.search(r"\b" + re.escape(t) + r"\b", reference_text, re.I) for t in tokens):
            selected.append((f.stem, txt))
    return selected[:10]


# From reading charting openings (references/chart-craft.md). Original drafting only: a translation keeps its plot.
OPENING_TARGETS = {
    1: ["- Opening: the first line is something already happening, no weather or world history. Give the exact amount they have, the gap, and the date it is due.",
        "- Earn it: one decent or gutsy act before (or while) the cheat arrives."],
    2: ["- Cheat: panels of 1-3 lines, one idea each; follow the rule with a worked sum, including a losing one. Doubt it, verify it, then enjoy it."],
    3: ["- Library Decision: finish one full loop of what this book is about, then leave one thing undone. It does not have to be a new threat."],
    4: ["- Optional: one short scene away from the lead (rival, ex, family) showing the effect of Ch.1-3."],
}


def opening_targets(n, text):
    """The targets of an early chapter; advice about a system only when the settings or the outline have one."""
    filled = "\n".join(ln for ln in text.splitlines() if not re.match(r"\s*#|\s*[-*]?\s*System panel format:", ln))
    filled = re.sub(r"\b(?:no|not a|without(?: a| any)?)\s+(?:\w+\s+)?(?:system|cheat|panel)s?\b|(?:没有?|无|不用|不是)(?:任何)?(?:系统|面板|金手指)", "", filled, flags=re.I)
    has_system = re.search(r"\b(?:system|cheats?|rebates?|cashback|panels?)\b|系统|面板|金手指|返现", filled, re.I)
    return [x for x in OPENING_TARGETS.get(n, []) if has_system or not filled.strip() or not re.search(r"\bcheat\b", x, re.I)]


def build_context_pack(proj, chapter_no: int) -> str:
    """Compile a token-budgeted Context Task-Book for writing or translating Chapter N."""
    ch_files = bible_check.chapter_files(proj["chapters"]) if (proj["chapters"] and proj["chapters"].exists()) else []
    by_num = {}
    for idx, f in enumerate(ch_files, 1):
        by_num[story_graph.chapter_num(f.name, idx)] = f

    btxt = bible_check.load_bible_text(proj["bible"]) if (proj["bible"] and proj["bible"].exists()) else ""
    otxts = thread_texts(proj)
    threads = story_graph.parse_foreshadowing([btxt, *otxts])
    open_threads = [t for t in threads if not t["resolved"]]
    due = [t for t in open_threads if t["target_min"] is not None and t["target_min"] <= chapter_no + 2]

    # Extract Style Preset section if present
    style_m = re.search(r"(^##+\s*(?:Style Preset|作者文风).*?)(?=^##[^#]|\Z)", btxt, re.I | re.M | re.S)
    style_block = style_m.group(1).strip() if style_m else "Default Webnovel mobile pacing: 1-3 sentences/paragraph, active verbs, zero AI buzzwords."

    # Glossary digest
    gl_summary = "None configured."
    if proj["glossary"] and proj["glossary"].exists():
        exact, banned = qa_check.load_glossary(proj["glossary"])
        parts = []
        if exact:
            parts.append("Locked terms: " + ", ".join(exact[:30]))
        if banned:
            parts.append("Banned terms (DO NOT USE): " + ", ".join(banned[:30]))
        gl_summary = "\n".join(parts) or "No locked or banned terms yet."

    # Translate mode: this chapter's Chinese source plus the locked zh -> en terms it uses
    src_file = find_source_chapter(proj["source_zh"], chapter_no)
    src_text = src_file.read_text(encoding="utf-8").strip() if src_file else ""
    pairs = align_check.glossary_pairs(proj["glossary"])
    used = {zh: en for zh, en in pairs.items() if zh in src_text}
    if used:
        gl_summary += "\nTerms in this chapter (Chinese -> required English):\n" + "\n".join(f"- {zh} -> {en}" for zh, en in used.items())

    # Neighbor context: ending of Chapter N-1 (and N-2 hook)
    neighbor = []
    for prev_n in (chapter_no - 2, chapter_no - 1):
        if prev_n in by_num:
            ptxt = by_num[prev_n].read_text(encoding="utf-8")
            paras = qa_check.split_paragraphs(ptxt)
            tail = "\n\n".join(paras[-3:] if prev_n == chapter_no - 1 else paras[-1:])
            ht = qa_check.hook_type(paras)
            neighbor.append(f"#### Neighbor Ch.{prev_n} ({by_num[prev_n].name}) — Ending Hook: `{ht}`\n{tail}")

    ch_outline = find_chapter_outline(proj["outline"], chapter_no)
    neighbor_str = "\n\n".join(neighbor)
    active_cards = select_active_cards(proj["cards"], "\n".join([ch_outline, neighbor_str, src_text, *used.values()]), proj["narrator"])

    lo, hi = writing_range(proj, chapter_no)
    notes = continuity.notes_for_chapter(proj, chapter_no, ch_outline)
    lines = [
        f"# Writing Task-Book: {proj['title']} — Chapter {chapter_no}",
        "",
        "## 1. Hard Targets",
        f"- Mode: `{proj['mode']}` | Channel: `{proj['channel']}` | Word Range: `{lo}–{hi}` English words",
        f"- Point of view: {point_of_view(proj)}",
        "- Before you finish: check every amount and every 'who knows what' below against your draft.",
        "- Ending Rule: stop on one of seven: next step (a concrete decision or bet), payoff (a reward or rule just revealed), aftertaste (one line that shifts a relationship), threat, question, reveal, twist. Not the previous chapter's type, and not danger every time.",
        "- Comment Lines: plant 2-3 lines readers will want to comment on (an exact reward or price, a reversal, a loophole closed, an unexpected kindness or comeback), one of them in the last 10%.",
        "- Objection: name the obvious 'why don't they just...' and close it in two or three sentences.",
        *(opening_targets(chapter_no, "\n".join([btxt, *otxts])) if proj["mode"] != "translate" else []),
        "",
        "## 2. Style & Glossary Lock",
        style_block,
        "",
        gl_summary,
        "",
        f"## 3. Active Cast Cards for Chapter {chapter_no} ({len(active_cards)} loaded on-demand)",
    ]
    if active_cards:
        for cname, cbody in active_cards:
            lines.append(f"### {cname}\n{cbody}\n")
    else:
        lines.append("(No matching character cards found in cards folder.)")

    lines += [
        "",
        f"## 4. Chapter {chapter_no} Outline / Beat Sheet",
        ch_outline,
        "",
        "## 5. Foreshadowing & Open Loops",
    ]
    if due:
        lines.append(f"**Overdue, or due by Ch.{chapter_no + 2}:**")
        for t in due:
            lines.append(f"- `{t['id']}` ({t['priority']}, target {t['target_raw']}): {t['setup']}")
    later = [t for t in open_threads if t not in due][:12]
    if later:
        lines += ["", "**Open, not due yet (keep alive, do not settle):**"]
        for t in later:
            lines.append(f"- `{t['id']}` ({t['priority']}, target {t['target_raw']}): {t['setup']}")
    if not open_threads:
        lines.append("- No open foreshadowing threads recorded yet.")

    lines += ["", f"## 6. Continuity Notes (state before Chapter {chapter_no})", ""]
    paid = payouts.before([(n, f.read_text(encoding="utf-8")) for n, f in sorted(by_num.items())], chapter_no)
    if paid:
        lines += [paid, ""]
    lines.append(notes or "(No notes found. Keep them in 追踪/ or tracking/, or in the story bible's ledger and delta sections.)")

    sec = 7
    if proj["mode"] == "translate" or src_text:
        lines += ["", f"## {sec}. Chinese Source for Chapter {chapter_no}", ""]
        sec += 1
        if src_text:
            nums = list(dict.fromkeys(raw for raw, _ in align_check.source_numbers(src_text)))
            if nums:
                lines += ["Numbers that must survive translation: " + ", ".join(nums[:40]), ""]
            lines += [f"Source file: {src_file.name}", "", src_text]
        else:
            where = proj["source_zh"] or "source_zh/"
            lines.append(f"(MISSING: no Chinese source for Chapter {chapter_no} in {where}. Add it before translating.)")

    lines += ["", f"## {sec}. Neighbor Chapter Continuity (Pick up cleanly without recapping)", ""]
    lines.append(neighbor_str if neighbor else "(No preceding chapter files found.)")
    return "\n".join(lines) + "\n"


def svg_sparkline(values, max_y, color, threshold=None):
    if not values:
        return "<p>No chapter data yet.</p>"
    w, h, pad = 560, 140, 24
    n = len(values)
    step = (w - 2 * pad) / max(n - 1, 1)
    pts = []
    for i, v in enumerate(values):
        x = round(pad + i * step, 1)
        y = round(h - pad - (min(v, max_y) / max(max_y, 1)) * (h - 2 * pad), 1)
        pts.append((x, y, v))
    poly = " ".join(f"{x},{y}" for x, y, _ in pts)
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{color}"><title>Ch.{i+1}: {v}</title></circle>'
                   for i, (x, y, v) in enumerate(pts))
    th_line = ""
    if threshold is not None:
        ty = round(h - pad - (threshold / max_y) * (h - 2 * pad), 1)
        th_line = f'<line x1="{pad}" y1="{ty}" x2="{w-pad}" y2="{ty}" stroke="#94a3b8" stroke-dasharray="4 4" stroke-width="1"/>'
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img">'
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="8" fill="#0f172a"/>'
            f'{th_line}<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{poly}"/>{dots}</svg>')


def build_dashboard_html(report) -> str:
    qa_items = list(report["qa"].items())
    ai_vals = [r["ai_score"] for _, r in qa_items]
    ap_vals = [r["appeal"]["score"] for _, r in qa_items]
    wc_vals = [r["word_count"] for _, r in qa_items]

    rows_html = []
    for fname, r in qa_items:
        badge = "#22c55e" if r["pass"] else "#f59e0b"
        rows_html.append(
            f"<tr><td>{html.escape(fname)}</td><td>{r['word_count']}</td>"
            f"<td>{r['ai_score']} ({r['ai_verdict']})</td>"
            f"<td>{r['appeal']['score']} ({r['appeal']['grade']})</td>"
            f"<td><code>{r['hook_type']}</code></td>"
            f"<td><span style='color:{badge};font-weight:600'>{'PASS' if r['pass'] else 'CHECK'}</span></td></tr>"
        )

    fg = report["story_graph"] or {}
    overdue_html = "".join(
        f"<li><b>{html.escape(t['id'])}</b> (target {html.escape(t['target_raw'])}): {html.escape(t['setup'])}</li>"
        for t in fg.get("overdue_foreshadowing", [])
    ) or "<li>None — zero overdue hooks!</li>"

    voices = (report["voice"] or {}).get("profiles", {})
    v_rows = "".join(
        f"<tr><td>{html.escape(k)}</td><td>{p['lines']}</td><td>{p['avg_words']}</td>"
        f"<td>{p['contractions_per_100w']}</td><td>{html.escape(', '.join(p['signature_words']))}</td></tr>"
        for k, p in sorted(voices.items(), key=lambda kv: -kv[1]["lines"])[:12]
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(report['title'])} — Webnovel v{VERSION} Dashboard</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background:#020617; color:#e2e8f0; margin:0; padding:28px; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; }}
  .cards {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:14px; margin:18px 0 24px; }}
  .card {{ background:#0f172a; border:1px solid #1e293b; border-radius:10px; padding:16px; }}
  .card .k {{ color:#94a3b8; font-size:12px; text-transform:uppercase; }}
  .card .v {{ font-size:26px; font-weight:700; margin-top:4px; }}
  .grid2 {{ display:grid; grid-template-columns: 1fr 1fr; gap:18px; margin-bottom:22px; }}
  .panel {{ background:#0f172a; border:1px solid #1e293b; border-radius:10px; padding:18px; margin-bottom:18px; }}
  h1 {{ margin:0 0 4px; font-size:24px; }}
  h2 {{ margin:0 0 12px; font-size:16px; color:#cbd5e1; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid #1e293b; }}
  th {{ color:#94a3b8; font-weight:600; }}
  code {{ background:#1e293b; padding:2px 6px; border-radius:4px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{html.escape(report['title'])} <span style="font-size:13px;color:#38bdf8;font-weight:500">[{report['channel']} · {report['mode']}]</span></h1>
  <div style="color:#94a3b8;font-size:13px">Webnovel EN v{VERSION} Quality & Continuity Dashboard</div>
  <div class="cards">
    <div class="card"><div class="k">Chapters</div><div class="v">{report['chapters_count']}</div></div>
    <div class="card"><div class="k">Total Words</div><div class="v">{report['total_words']:,}</div></div>
    <div class="card"><div class="k">Avg AI-Tell Score</div><div class="v" style="color:#38bdf8">{report['avg_ai_score']}/100</div></div>
    <div class="card"><div class="k">Avg Reader Appeal</div><div class="v" style="color:#22c55e">{report['avg_reader_appeal']}/100</div></div>
    <div class="card"><div class="k">Open Foreshadowing</div><div class="v">{fg.get('foreshadowing_open', 0)}</div></div>
  </div>
  <div class="grid2">
    <div class="panel"><h2>AI-Tell Score Trend (target &le; 25)</h2>{svg_sparkline(ai_vals, 100, '#38bdf8', 25)}</div>
    <div class="panel"><h2>Reader Appeal Trend (target &ge; 70)</h2>{svg_sparkline(ap_vals, 100, '#22c55e', 70)}</div>
  </div>
  <div class="panel"><h2>Word Count per Chapter (chapter target {report['words_per_chapter'][0]:,}-{report['words_per_chapter'][1]:,}, {proj_range_str(wc_vals)})</h2>{svg_sparkline(wc_vals, max(wc_vals + [2200]), '#a78bfa', report['words_per_chapter'][0])}</div>
  <div class="panel"><h2>Chapter Quality Matrix</h2>
    <table><thead><tr><th>Chapter</th><th>Words</th><th>AI Score</th><th>Reader Appeal</th><th>End Hook</th><th>Status</th></tr></thead>
    <tbody>{''.join(rows_html)}</tbody></table>
  </div>
  <div class="grid2">
    <div class="panel"><h2>Overdue Foreshadowing Hooks</h2><ul>{overdue_html}</ul></div>
    <div class="panel"><h2>Character Voice Fingerprints</h2>
      <table><thead><tr><th>Character</th><th>Lines</th><th>Avg W</th><th>Contr%</th><th>Signature</th></tr></thead>
      <tbody>{v_rows}</tbody></table>
    </div>
  </div>
</div>
</body></html>
"""


def proj_range_str(wc_vals):
    return f"avg {int(sum(wc_vals)/len(wc_vals))}w" if wc_vals else "no chapters yet"


def build_contract_audit(report) -> str:
    """Contract risk checklist: WebNovel's published rejection reasons, each with what the scripts can say about it.

    No score and no guessed verdict: WebNovel signs roughly one book in ten and does not publish how editors decide.
    """
    qa_items = list(report["qa"].items())
    first3 = qa_items[:3]
    tw = report["total_words"]
    window = "READY to apply (12,000 words is the official minimum)" if tw >= 12000 else f"NOT YET ({12000 - tw:,} words to the 12,000 minimum)"
    sg = report["story_graph"] or {}
    sc = report["schedule"] or {}

    def flagged(key):
        return [f for f, r in qa_items if r["issues"].get(key)]
    weak = [f for f, r in first3 if r["hook_type"] in ("none", "unclear")]
    lines = [
        f"# Contract Risk Checklist: {report['title']}",
        "",
        f"- **Channel / Mode**: `{report['channel']}` / `{report['mode']}`",
        f"- **Written Volume**: `{report['chapters_count']}` chapters, `{tw:,}` words -> **{window}**",
        "- **Not a verdict**: WebNovel signs about one book in ten. The lines below show where to look, not what the editor will say.",
        "- **High scores prove nothing**: three books rejected in 2026-12 for their opening, their pace and suspected AI had 91, 100 and 100/100 in the opening checklist. Read it in one go: `webnovel.py editor <book>`",
        "- **A letter that says \"reapplying for a contract is no longer possible\" is final**: do not send that book again, also not under a new title",
        "",
        "## 1. The opening does not grab (Golden Three Chapters)",
    ]
    for fname, r in first3:
        lines.append(
            f"- **{fname}**: `{r['word_count']}`w | Appeal `{r['appeal']['score']}/100 [{r['appeal']['grade']}]` | "
            f"Dialogue `{r['dialogue_ratio']:.0%}` | Hook `{r['hook_type']}`"
        )
    lines += [
        f"- Endings to look at: `{weak or 'None'}`",
        "- [ ] Somebody who knows nothing about the book read Ch.1-3 from the start and wants Ch.4 (`webnovel.py auto <book> --chapter 1 --chapters 3` asks simulated readers; a real one is better)",
        "",
        "## 2. Pace of the first 10-30 chapters",
        f"- **Foreshadowing Health**: `{sg.get('foreshadowing_open', 0)}` open, `{len(sg.get('overdue_foreshadowing', []))}` overdue, `{len(sg.get('dry_streaks', []))}` pacing dry streaks",
        "- [ ] No three chapters in a row without a payoff (`webnovel.py thrills <book>`)",
        "",
        "## 3. Commercial potential",
        "- [ ] Genre and selling point fit in one sentence, and readers of that genre know the setup",
        f"- [ ] `{report['channel']}` is the right channel for this lead (a wrong one is a listed reason for rejection)",
        "",
        "## 4. Suspected AI",
        f"- **Lines that read like AI**: avg `{report['avg_ai_score']}/100` (a hint for the author, not a detector)",
        "- [ ] The author has read every chapter from start to end and rewritten what is not theirs. WebNovel does not sign books that are almost entirely AI-generated with little human editing",
        "- [ ] The application form says the truth about AI",
        "",
        "## 5. Language",
        f"- [{'x' if first3 and all(r['pass'] for _, r in first3) else ' '}] Ch.1-3 have no hard errors",
        f"- Chinese characters left over: `{flagged('cjk_fullwidth') or 'None'}` | leftover assistant text: `{flagged('prompt_leftover') or 'None'}`",
        "",
        "## 6. Rules and form",
        f"- [{'x' if tw >= 12000 else ' '}] Minimum 12,000 words reached",
        f"- [{' ' if report['duplicate_chapters'] else 'x'}] No chapter repeats another chapter's text: `{[d['file'] for d in report['duplicate_chapters']] or 'None'}`",
        "- [ ] No fan fiction, real people, minors in sexual content or other red lines",
        "- [ ] Synopsis, outline box, characters and cover: `webnovel.py submit <book>` checks and packs them",
        "",
        "## After applying",
        f"- **Buffer**: `{sc.get('buffer_chapters', 0)}` chapters (`{sc.get('buffer_days', 0)}` days{'' if report['published_known'] else ', assuming nothing is live yet'}); an update at least every two days is expected while the application is open, and `>= 30` chapters help before Premium Privilege",
        f"- **MGS daily words** ({report['chapters_per_day']} chapter(s)/day, 1,500 words a day needed after the paywall): "
        + (f"short on Ch. `{sc['chapters_below_daily_floor']}`" if sc.get("chapters_below_daily_floor") else "`OK`"),
        "",
        "Sources and dates: references/official-rules.md",
    ]
    return "\n".join(lines) + "\n"


MENU_ITEMS = [
    # the same numbers as the menu in SKILL.md, section 一
    ("1", "开新书 / 导入旧书 New book", "建好书的文件夹；旧书用 import，会读旧章、整理人物卡和伏笔"),
    ("2", "自动写下一章 Write the next chapter", "定爽点、写、四人审、改、新读者试读；上次没做完就接着做"),
    ("3", "黄金三章检查 First three chapters", "对照开篇清单看第 1-3 章"),
    ("4", "整本连读 Read the whole book", "逐章曲线、可能掉读者的地方、接下来怎么写"),
    ("5", "去 AI 味 + 全面检查 De-AI and full check", "AI 味、设定、伏笔、声线、存稿一次查完"),
    ("6", "书名和章节标题 Titles", "手机上显示多少字、剧透、套话"),
    ("7", "角色卡 Character cards", "找出还没记下来的角色"),
    ("8", "投稿 Contract risks", "对照官方拒签原因；打投稿包用 submit"),
    ("9", "数据和看板 Dashboard", "生成 dashboard.html；后台数据用 data，存稿用 schedule.py，排版用 format_inkstone.py"),
    ("0", "签约后 After the contract", "上架、保底的日子，存稿够不够，读者在哪走掉，怎么留人拉人"),
    ("s", "特殊季节模式 Holiday chapter", "列出节日，让下一章围绕它写"),
]


# Commands that live in their own script and take their own options
OWN_SCRIPT = {"auto": "auto_write.py", "thrills": "thrills.py", "submit": "submit_pack.py", "season": "season.py", "import": "import_book.py", "editor": "editor_check.py", "deai": "deai.py", "signed": "signed.py"}


def auto_running(book_dir):
    """True while an automatic writing run is unfinished."""
    f = book_dir / "_auto" / "state.json"
    return f.is_file() and json.loads(f.read_text(encoding="utf-8")).get("active", False)


def run_menu(book_dir: Path, choice: str = None, list_only: bool = False) -> int:
    has_book = book_dir.exists() and (
        (book_dir / "chapters").is_dir() or (book_dir / "正文").is_dir() or (book_dir / "book_config.json").exists()
    )
    next_ch = 1
    print("============================================================")
    print(f"  Webnovel EN v{VERSION} — Interactive Feature Menu")
    print("============================================================")
    if has_book:
        proj = resolve_project(book_dir)
        ch_files = bible_check.chapter_files(proj["chapters"]) if (proj["chapters"] and proj["chapters"].exists()) else []
        tw = sum(len(qa_check.words(re.sub(r"^#.*$", "", f.read_text(encoding="utf-8"), flags=re.M))) for f in ch_files)
        next_ch = len(ch_files) + 1
        print(f"  Active Project: {proj['title']} [{proj['channel']} · {proj['mode']}]")
        print(f"  Progress:       {len(ch_files)} chapter(s), {tw:,} words (next: Ch.{next_ch})")
    else:
        print(f"  Directory:      {book_dir} (no book detected yet — pick [1] to create/bind)")
    print("------------------------------------------------------------")
    for key, label, desc in MENU_ITEMS:
        print(f"  [{key}] {label} - {desc}")
    print("============================================================")

    if list_only or (choice is None and not sys.stdin.isatty()):
        return 0

    sel = choice
    if sel is None:
        try:
            sel = input("输入编号 [0-9 或 s，q 退出]: ").strip()
        except EOFError:
            return 0
    if not sel or sel.lower() in ("q", "quit", "exit"):
        return 0

    sys.stdout.flush()  # the command below writes to the same place; the menu has to come first
    self_cmd = [sys.executable, str(Path(__file__).resolve())]
    if sel == "1":
        title = input("Book title: ").strip() if choice is None else "New Webnovel"
        ch = (input("Channel [ml/fl] (default ml): ").strip() or "ml").lower() if choice is None else "ml"
        return subprocess.call([*self_cmd, "init", title, "--channel", ch, "--dir", str(book_dir)])
    if not has_book:
        print(f"No Webnovel project found in {book_dir}. Run 'webnovel.py init' or pass a valid book folder.", file=sys.stderr)
        return 2

    dispatch = {
        "2": ["auto", str(book_dir), *([] if auto_running(book_dir) else ["--chapters", "1"])],
        "3": ["golden3", str(book_dir)],
        "4": ["analyze", str(book_dir)],
        "5": ["check", str(book_dir)],
        "6": ["titles", str(book_dir)],
        "7": ["cards", str(book_dir)],
        "8": ["contract", str(book_dir)],
        "9": ["dashboard", str(book_dir)],
        "0": ["signed", str(book_dir)],
        "s": ["season", str(book_dir)],
    }
    sel = sel.lower()
    if sel not in dispatch:
        print(f"没有这个选项：{sel}（可以选 0-9 或 s）", file=sys.stderr)
        return 2
    return subprocess.call([*self_cmd, *dispatch[sel]])


def main():
    known_cmds = {"menu", "init", "doctor", "check", "context", "dashboard", "contract", "titles", "cards", "golden3", "analyze", "continuity", "compare", "payouts", "impact", "data", "peers", "-h", "--help"}
    argv = sys.argv[1:]
    if argv and argv[0] in OWN_SCRIPT:
        return subprocess.call([sys.executable, str(SCRIPT_DIR / OWN_SCRIPT[argv[0]]), *argv[1:]])
    if not argv or (argv[0] not in known_cmds):
        argv = ["menu", *argv]

    ap = argparse.ArgumentParser(description=f"Webnovel EN v{VERSION} Unified CLI & Interactive Menu")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_menu = sub.add_parser("menu", help="launch interactive numbered feature selector (default)")
    p_menu.add_argument("book_dir", type=Path, nargs="?", default=Path.cwd())
    p_menu.add_argument("--choice", default=None, help="directly run menu option 0-9 or s")
    p_menu.add_argument("--list", action="store_true", help="print feature menu and exit")

    sub.add_parser("auto", help="write, review, revise and test-read chapters automatically (auto --help for options)")
    sub.add_parser("thrills", help="ledger of what readers are waiting for and what each chapter paid (爽点台账)")
    sub.add_parser("submit", help="build the submission pack: Inkstone text, synopsis, application form, checklist")

    sub.add_parser("season", help="holiday mode: pick a holiday and the next chapter grows out of it (季节模式)")

    sub.add_parser("import", help="bring in an existing book (cards, foreshadowing, review), or --setup for a new one (导入旧书 / 新书人物和伏笔)")

    sub.add_parser("editor", help="read up to 30 chapters in a row the way an editor does, against the reasons in real rejection letters (编辑视角)")

    sub.add_parser("signed", help="after the contract: premium and guarantee dates, stock, where readers leave, comments and author's notes (签约后)")
    sub.add_parser("deai", help="rework one chapter until worn-out AI habits are gone; facts stay, at most three rounds (强力去 AI 味)")

    p_init = sub.add_parser("init", help="create new book scaffold or bind existing project")
    p_init.add_argument("title")
    p_init.add_argument("--mode", choices=["translate", "original"], default="original")
    p_init.add_argument("--channel", choices=["ml", "fl"], required=True)
    p_init.add_argument("--dir", type=Path, default=None)
    p_init.add_argument("--bind", type=Path, default=None)
    p_init.add_argument("--narrator", default=None)

    p_doc = sub.add_parser("doctor", help="check project folder structure, numbering gaps & config health")
    p_doc.add_argument("book_dir", type=Path)
    p_doc.add_argument("--json", action="store_true")

    p_chk = sub.add_parser("check", help="run full quality gate (QA + Bible + StoryGraph + Voice + Schedule)")
    p_chk.add_argument("book_dir", type=Path)
    p_chk.add_argument("--published", type=int, default=None, help="chapters already live (or set \"published\" in book_config.json)")
    p_chk.add_argument("--paywall", type=int, default=None)
    p_chk.add_argument("--strict", action="store_true")
    p_chk.add_argument("--json", action="store_true")

    p_ctx = sub.add_parser("context", help="build token-budgeted writing/translation task-book for Chapter N")
    p_ctx.add_argument("book_dir", type=Path)
    p_ctx.add_argument("--chapter", type=int, required=True)
    p_ctx.add_argument("--out", type=Path, default=None)

    p_dash = sub.add_parser("dashboard", help="generate standalone HTML visual dashboard")
    p_dash.add_argument("book_dir", type=Path)
    p_dash.add_argument("--out", type=Path, default=None)

    p_con = sub.add_parser("contract", help="contract risk checklist against the published rejection reasons")
    p_con.add_argument("book_dir", type=Path)
    p_con.add_argument("--out", type=Path, default=None)

    p_tit = sub.add_parser("titles", help="score book title & audit all chapter titles for clichés/spoilers/Title Case")
    p_tit.add_argument("book_dir", type=Path)
    p_tit.add_argument("--book-title", default=None, help="override English book title to score")
    p_tit.add_argument("--json", action="store_true")

    p_crd = sub.add_parser("cards", help="discover unrecorded characters & auto-create draft character cards")
    p_crd.add_argument("book_dir", type=Path)
    p_crd.add_argument("--min-mentions", type=int, default=3)
    p_crd.add_argument("--write", action="store_true", help="write new .md cards into characters/ or 设定/角色/")
    p_crd.add_argument("--json", action="store_true")

    p_g3 = sub.add_parser("golden3", help="audit Ch.1-3 as a continuous Webnovel Add-to-Library conversion funnel")
    p_g3.add_argument("book_dir", type=Path)
    p_g3.add_argument("--channel", choices=["ml", "fl", "ML", "FL"], default=None)
    p_g3.add_argument("--json", action="store_true")

    p_ana = sub.add_parser("analyze", help="multi-chapter binge-read telemetry, drop-off radar & subagent window planner")
    p_ana.add_argument("book_dir", type=Path)
    p_ana.add_argument("--range", dest="ch_range", default=None, help="chapter range, e.g. '1-14'")
    p_ana.add_argument("--window", type=int, default=4, help="chapters per subagent window")
    p_ana.add_argument("--channel", choices=["ml", "fl", "ML", "FL"], default=None)
    p_ana.add_argument("--out", type=Path, default=None)
    p_ana.add_argument("--json", action="store_true")

    p_cont = sub.add_parser("continuity", help="check notes, money ledger & who knows what; --chapter N prints an evidence sheet")
    p_cont.add_argument("book_dir", type=Path)
    p_cont.add_argument("--chapter", type=int, default=None)
    p_cont.add_argument("--template", action="store_true")
    p_cont.add_argument("--strict", action="store_true")
    p_cont.add_argument("--json", action="store_true")

    p_pay = sub.add_parser("payouts", help="trace every system payout through the panels: spend x multiplier = pending -> delivered")
    p_pay.add_argument("book_dir", type=Path)
    p_pay.add_argument("--strict", action="store_true")
    p_pay.add_argument("--json", action="store_true")

    p_imp = sub.add_parser("impact", help="after editing a chapter, find notes, outline & chapters that still use the old facts")
    p_imp.add_argument("book_dir", type=Path)
    p_imp.add_argument("--chapter", type=int, default=None)
    p_imp.add_argument("--old", default=None, help="old chapter file or full-backup folder (default: newest backup in _旧版/)")
    p_imp.add_argument("--json", action="store_true")

    p_dat = sub.add_parser("data", help="author-backend numbers: where readers leave, this week vs last, before & after a change")
    p_dat.add_argument("book_dir", type=Path)
    p_dat.add_argument("--file", default=None, help="one table to read instead of the 数据/ or data/ folder")
    p_dat.add_argument("--since", default=None, help="date of a change (YYYY-MM-DD), to compare before and after")
    p_dat.add_argument("--paywall", type=int, default=None)
    p_dat.add_argument("--template", action="store_true")
    p_dat.add_argument("--json", action="store_true")

    p_peer = sub.add_parser("peers", help="compare opening, pace, paywall & titles with similar books on Webnovel")
    p_peer.add_argument("book_dir", type=Path)
    p_peer.add_argument("--book-title", default=None)
    p_peer.add_argument("--per-day", type=int, default=None)
    p_peer.add_argument("--paywall", type=int, default=None)
    p_peer.add_argument("--json", action="store_true")

    p_cmp = sub.add_parser("compare", help="blind comparison of two drafts of one chapter")
    p_cmp.add_argument("old", type=Path)
    p_cmp.add_argument("new", type=Path)
    p_cmp.add_argument("--out", type=Path, required=True)

    a = ap.parse_args(argv)

    if a.cmd == "menu":
        return run_menu(a.book_dir, a.choice, a.list)

    if a.cmd == "init":
        cmd = [sys.executable, str(SCRIPT_DIR / "init_book.py"), a.title, "--mode", a.mode, "--channel", a.channel]
        if a.dir:
            cmd += ["--dir", str(a.dir)]
        if a.bind:
            cmd += ["--bind", str(a.bind)]
        if a.narrator:
            cmd += ["--narrator", a.narrator]
        return subprocess.call(cmd)

    if a.cmd == "compare":
        return subprocess.call([sys.executable, str(SCRIPT_DIR / "blind_compare.py"), "make", str(a.old), str(a.new), "--out", str(a.out)])

    if not a.book_dir.exists():
        print(f"Not found: {a.book_dir}", file=sys.stderr)
        return 2
    proj = resolve_project(a.book_dir)

    if a.cmd == "doctor":
        r = run_doctor(proj)
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        else:
            print(f"Doctor: {r['title']} [{r['channel']} · {r['mode']}] -> {'HEALTHY' if r['healthy'] else 'ISSUES FOUND'}")
            print(f"  Chapters: {r['info'].get('chapter_files', 0)} | Characters in Bible: {r['info'].get('known_characters', 0)}")
            for iss in r["issues"]:
                print(f"  [!] {iss}")
        return 0 if r["healthy"] else 1

    if a.cmd == "check":
        r = run_check(proj, a.published, a.paywall)
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        else:
            print(f"=== Webnovel v{VERSION} Quality Gate: {r['title']} [{r['channel']} · {r['mode']}] ===")
            print(f"Chapters: {r['chapters_count']} ({r['qa_passed_chapters']} QA PASS) | Words: {r['total_words']:,}")
            print(f"Signals (hints, not a verdict; good numbers do not mean a contract): AI-tell {r['avg_ai_score']}/100 | Reader appeal {r['avg_reader_appeal']}/100")
            if not r["doctor"]["healthy"]:
                print("Doctor issues: " + "; ".join(r["doctor"]["issues"]))
            if r["story_graph"]:
                sg = r["story_graph"]
                print(f"Foreshadowing: {sg['foreshadowing_open']} open, {len(sg['overdue_foreshadowing'])} overdue, "
                      f"{len(sg['due_soon_foreshadowing'])} due soon | Dry streaks: {len(sg['dry_streaks'])}")
            if r["voice"]:
                print(f"Voices profiled: {len(r['voice']['profiles'])} | Near-identical pairs: {len(r['voice']['too_similar'])}")
            if r["chapter_titles"]:
                ct = r["chapter_titles"]
                print(f"Chapter titles: {ct['clean_titles']}/{ct['chapters_checked']} clean")
            if r["character_cards"] and r["character_cards"]["discovered_count"]:
                cc = r["character_cards"]
                names_preview = ", ".join(c["name"] for c in cc["characters"][:6])
                print(f"Missing character cards: {cc['discovered_count']} ({names_preview}) -> run 'webnovel.py cards --write'")
            print_blockers(r)
            if r["schedule"]:
                sc = r["schedule"]
                if r["published_known"]:
                    print(f"Buffer: {sc['buffer_days']} days (risk {sc['risk']})")
                else:
                    print("Buffer: not calculated; pass --published N (0 if nothing is live yet)")
            print("OVERALL:", "PASS (no hard errors; go through the [REVIEW] lines)" if r["pass"] else "NEEDS ATTENTION")
        return 0 if (r["pass"] or not a.strict) else 1

    if a.cmd == "context":
        pack = build_context_pack(proj, a.chapter)
        if a.out:
            a.out.write_text(pack, encoding="utf-8")
            print(f"Wrote context task-book -> {a.out}")
        else:
            print(pack)
        return 0

    if a.cmd == "dashboard":
        r = run_check(proj)
        dest = a.out or (proj["root"] / "dashboard.html")
        dest.write_text(build_dashboard_html(r), encoding="utf-8")
        print(f"Generated visual dashboard -> {dest}")
        return 0

    if a.cmd == "contract":
        r = run_check(proj)
        audit = build_contract_audit(r)
        if a.out:
            a.out.write_text(audit, encoding="utf-8")
            print(f"Wrote contract risk checklist -> {a.out}")
        else:
            print(audit)
        return 0

    if a.cmd == "titles":
        cmd = [sys.executable, str(SCRIPT_DIR / "title_check.py")]
        if proj["chapters"] and proj["chapters"].exists():
            cmd.append(str(proj["chapters"]))
        bt = a.book_title or (proj["title"] if not re.search(r"[\u4e00-\u9fff]", proj["title"]) else None)
        if bt:
            cmd += ["--book-title", bt]
        cmd += ["--channel", proj["channel"]]
        if a.json:
            cmd.append("--json")
        return subprocess.call(cmd)

    if a.cmd == "golden3":
        cmd = [sys.executable, str(SCRIPT_DIR / "manuscript_analyze.py"), str(a.book_dir), "--golden3"]
        if a.channel:
            cmd += ["--channel", a.channel]
        if a.json:
            cmd.append("--json")
        return subprocess.call(cmd)

    if a.cmd == "continuity":
        cmd = [sys.executable, str(SCRIPT_DIR / "continuity.py"), str(a.book_dir)]
        if a.chapter:
            cmd += ["--chapter", str(a.chapter)]
        cmd += [f for f, on in (("--template", a.template), ("--strict", a.strict), ("--json", a.json)) if on]
        return subprocess.call(cmd)

    if a.cmd == "payouts":
        return subprocess.call([sys.executable, str(SCRIPT_DIR / "payouts.py"), str(proj["chapters"]),
                                *[f for f, on in (("--strict", a.strict), ("--json", a.json)) if on]])

    if a.cmd == "impact":
        cmd = [sys.executable, str(SCRIPT_DIR / "revision_impact.py"), str(a.book_dir)]
        if a.chapter:
            cmd += ["--chapter", str(a.chapter)]
        if a.old:
            cmd += ["--old", a.old]
        return subprocess.call(cmd + (["--json"] if a.json else []))

    if a.cmd == "peers":
        cmd = [sys.executable, str(SCRIPT_DIR / "peers.py"), str(a.book_dir)]
        for flag, v in (("--book-title", a.book_title), ("--per-day", a.per_day), ("--paywall", a.paywall)):
            if v:
                cmd += [flag, str(v)]
        return subprocess.call(cmd + (["--json"] if a.json else []))

    if a.cmd == "data":
        cmd = [sys.executable, str(SCRIPT_DIR / "reader_data.py"), str(a.book_dir)]
        for flag, v in (("--file", a.file), ("--since", a.since), ("--paywall", a.paywall)):
            if v:
                cmd += [flag, str(v)]
        return subprocess.call(cmd + [f for f, on in (("--template", a.template), ("--json", a.json)) if on])

    if a.cmd == "analyze":
        cmd = [sys.executable, str(SCRIPT_DIR / "manuscript_analyze.py"), str(a.book_dir), "--window", str(a.window)]
        if a.ch_range:
            cmd += ["--range", a.ch_range]
        if a.channel:
            cmd += ["--channel", a.channel]
        if a.out:
            cmd += ["--out", str(a.out)]
        if a.json:
            cmd.append("--json")
        return subprocess.call(cmd)

    if a.cmd == "cards":
        if not proj["chapters"] or not proj["chapters"].exists():
            print("Missing chapters directory.", file=sys.stderr)
            return 2
        cmd = [sys.executable, str(SCRIPT_DIR / "character_cards.py"), str(proj["chapters"]),
               "--min-mentions", str(a.min_mentions)]
        if proj["bible"] and proj["bible"].exists():
            cmd += ["--bible", str(proj["bible"])]
        if proj["cards"]:
            cmd += ["--cards-dir", str(proj["cards"])]
        if proj["narrator"] and proj["narrator"] != "Narrator (I)":
            cmd += ["--narrator", proj["narrator"]]
        if a.write:
            cmd.append("--write")
        if a.json:
            cmd.append("--json")
        return subprocess.call(cmd)

    return 0


if __name__ == "__main__":
    sys.exit(main())
