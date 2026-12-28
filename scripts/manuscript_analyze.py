#!/usr/bin/env python3
"""Webnovel Golden Three Funnel Auditor & Multi-Chapter Binge-Read Analyzer.

Usage:
  python3 scripts/manuscript_analyze.py <book_dir> [--range 1-14] [--window 4] [--out report.md] [--json]
  python3 scripts/manuscript_analyze.py <book_dir> --golden3 [--json]

What it does:
  1. Golden Three Continuous Funnel Audit (0-100): evaluates Ch.1-3 as a single
     Add-to-Library conversion funnel (Ch.1 first-300w grip, premise/cheat & cost
     activation in Ch.1-2, Ch.1->2->3 hook handoffs, 3-chapter dopamine & mobile pacing,
     and Ch.3 Threshold-of-No-Return cliffhanger).
  2. Multi-Chapter Binge-Read Telemetry (Ch.1..N): maps retention/dopamine curves,
     pinpoints exact Drop-Off Risk chapters (missing hook, low payoff, low dialogue,
     chapter bloat, AI tells), tracks recent hook/trope fatigue, surfaces unpaid
     foreshadowing & terminal state at Ch.N, and partitions Ch.1..N into ready-to-run
     Subagent Map-Reduce reading windows for deep developmental diagnosis + next-arc planning.
"""

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import bible_check  # noqa: E402
import qa_check  # noqa: E402
import story_graph  # noqa: E402
import thrills  # noqa: E402

PREMISE_ML = re.compile(
    r"\[[^\]]{3,}\]|\b(?:system|rebate|multiplier|10,?000x|1,?000x|quest|level(?:ed)? up|"
    r"awakened|mana|qi|spell|nightmare|reborn|reincarnat\w*|cheat|tier|pending)\b",
    re.I,
)
PREMISE_FL = re.compile(
    r"\b(?:reject(?:ed)?|mate|alpha|luna|lycan|divorc(?:e|ed)|contract|reborn|heiress|"
    r"betray(?:ed)?|engagement|fianc[ée]e?|marri(?:ed|age)|marry|ex-husband|pregnan\w*|billionaire|ceo|duke|villainess)\b",
    re.I,
)
CONSTRAINT_RE = re.compile(
    r"\b(?:locked|capped|limit\w*|penalty|fine|debt|evict\w*|overdue|rent|banned|deactivat\w*|"
    r"cost|price|rule|cannot|can['’]t|must|deadline|hours left|blood|curse\w*|flaw|tax\w*)\b",
    re.I,
)
# What qa_check guesses from the last words, in the names of the seven endings used everywhere else
SEVEN = {"danger": "threat", "reveal": "reveal", "question": "question", "arrival": "reveal", "system": "payoff", "emotion": "aftertaste"}
OPEN_END = 10 ** 6


def parse_range(spec: str):
    if not spec:
        return None
    m = re.match(r"^\s*(\d+)\s*(?:([-:.~–—－～到至]+)\s*(\d+)?)?\s*$", spec)
    if not m:
        raise ValueError(f"看不懂章节范围 --range {spec}。写成 1-14（第 1 到 14 章）、5（只看第 5 章）或 5-（第 5 章到最后）")
    lo = int(m.group(1))
    hi = int(m.group(3)) if m.group(3) else OPEN_END if m.group(2) else lo
    return (min(lo, hi), max(lo, hi))


def first_n_words(text: str, n: int = 300) -> str:
    body = re.sub(r"^#.*$", "", text, flags=re.M).strip()
    return " ".join(body.split()[:n])


def last_n_words(text: str, n: int = 100) -> str:
    body = re.sub(r"^#.*$", "", text, flags=re.M).strip()
    return " ".join(body.split()[-n:])


def content_tokens(s: str):
    return {w.lower() for w in qa_check.words(s) if len(w) >= 4 and w.lower() not in qa_check.STOPWORDS}


def audit_golden_three(ch_triples, channel="ML"):
    """Evaluate Chapters 1-3 as a continuous Webnovel Add-to-Library conversion funnel.
    ch_triples: list of (ch_num, filename, text, qa_result) for the first up-to-3 chapters.
    """
    channel = (channel or "ML").upper()
    if len(ch_triples) < 3:
        return {
            "available": False,
            "chapters_found": len(ch_triples),
            "score": 0,
            "verdict": "INCOMPLETE (need at least 3 chapters)",
            "parts": {},
            "notes": [f"Only {len(ch_triples)} chapter(s) found; need Chapters 1-3 for Golden Three funnel audit."],
        }

    (_, f1, t1, q1), (_, f2, t2, q2), (_, f3, t3, q3) = ch_triples[:3]
    pts, notes = {}, []

    # 1. Ch.1 First-300-Words Grip (20 pts)
    open300 = first_n_words(t1, 300)
    p1_paras = qa_check.split_paragraphs(t1)
    open_wall = any(len(qa_check.words(p)) > 80 for p in p1_paras[:2])
    has_num_or_money = bool(re.search(r"\$\s?\d|\b\d+\b", open300))
    has_dlg = bool(re.search(r"[\"“]", open300))
    has_conflict = bool(re.search(
        r"\b(?:dead|died|fired|evict\w*|debt|broke|late|fine|cancel\w*|ticket|blood|betray\w*|"
        r"divorc\w*|reject\w*|slap\w*|stole|docked|rent|kill\w*|scream\w*|humiliat\w*)\b", open300, re.I
    ))
    weak_open = bool(re.search(r"\b(?:woke up|alarm clock|sunlight streamed|it was a normal)\b", open300, re.I))
    signals = sum([has_num_or_money, has_dlg, has_conflict])
    g1 = 20 if (signals >= 2 and not weak_open and not open_wall) else (13 if signals >= 1 and not open_wall else 6)
    pts["ch1_first_300w"] = g1
    if g1 < 20:
        notes.append(f"Ch.1 ({f1}) first 300w: anchor immediately with conflict + dialogue/exact number (avoid >80w exposition or waking-up openers)")

    # 2. Premise / Cheat Activation + Cost/Constraint within Ch.1-2 (20 pts)
    ch12_text = t1 + "\n" + t2
    prem_re = PREMISE_FL if channel == "FL" else PREMISE_ML
    has_premise = bool(prem_re.search(ch12_text))
    has_constraint = bool(CONSTRAINT_RE.search(ch12_text + "\n" + t3))
    g2 = (13 if has_premise else 3) + (7 if has_constraint else 0)
    pts["premise_and_stakes"] = g2
    if not has_premise:
        notes.append(f"Ch.1-2: core {channel} premise/cheat/rupture signal not clearly detected; don't hide the main hook past Chapter 2")
    if not has_constraint:
        notes.append("Ch.1-3: add a clear rule limit, cost, deadline or enemy counter-pressure so the hook feels high-stakes")

    # 3. Cross-Chapter Hook Handoffs Ch.1->2 & Ch.2->3 (20 pts)
    hooks = [q1["hook_type"], q2["hook_type"], q3["hook_type"]]
    h_score = 0
    unread = [f for f, q in ((f1, q1), (f2, q2), (f3, q3)) if q["hook_type"] == "unclear"]
    if unread:
        notes.append(f"Read these endings yourself (no hook word, common on the charts too): {', '.join(unread)}")
    if q1["hook_type"] != "none":
        h_score += 5
    else:
        notes.append(f"Ch.1 ({f1}) ending lacks a sharp cliffhanger into Ch.2")
    if q2["hook_type"] != "none":
        h_score += 5
    else:
        notes.append(f"Ch.2 ({f2}) ending lacks a sharp cliffhanger into Ch.3")

    # Momentum pickup at start of Ch.2 and Ch.3
    for src_t, dst_f, dst_t in ((t1, f2, t2), (t2, f3, t3)):
        overlap = content_tokens(last_n_words(src_t, 90)) & content_tokens(first_n_words(dst_t, 140))
        fast_pickup = bool(re.search(r"[\"“]|\$|\d|\b(?:phone|door|account|bank|morning|next|ring|ran|stared)\b", first_n_words(dst_t, 120), re.I))
        if overlap or fast_pickup:
            h_score += 3
        else:
            notes.append(f"{dst_f} opening feels disconnected from previous chapter's cliffhanger")

    if len(set(h for h in hooks if h not in ("none", "unclear"))) >= 2:
        h_score += 4
    elif hooks[0] == hooks[1] == hooks[2] and hooks[0] not in ("none", "unclear"):
        notes.append(f"All 3 opening chapters end on the same hook type ('{SEVEN.get(hooks[0], hooks[0])}'); vary cliffhanger types")
    pts["handoff_continuity"] = min(20, h_score)

    # 4. First Dopamine Delivery & Mobile Pacing across Ch.1-3 (20 pts)
    total_3w = q1["word_count"] + q2["word_count"] + q3["word_count"]
    avg_ai = (q1["ai_score"] + q2["ai_score"] + q3["ai_score"]) / 3
    avg_dlg = (q1["dialogue_ratio"] + q2["dialogue_ratio"] + q3["dialogue_ratio"]) / 3
    p_score = 0
    if 3200 <= total_3w <= 6200:  # six charting books: 3,286 to 6,167
        p_score += 6
    else:
        notes.append(f"Ch.1-3 combined length is {total_3w:,}w (six charting books ran 3,300-6,200w)")
    if avg_ai <= 25:
        p_score += 5
    else:
        notes.append(f"Ch.1-3 average AI-tell score is {avg_ai:.0f}/100 (over 25: look at the flagged lines)")
    dlg_goal = 0.18 if channel == "FL" else 0.10
    if avg_dlg >= dlg_goal:
        p_score += 4
    else:
        notes.append(f"Ch.1-3 dialogue ratio averages {avg_dlg:.0%} (aim for {dlg_goal:.0%} or more so mobile pages breathe)")
    if any(q["appeal"]["parts"]["payoff"] == 20 for q in (q1, q2, q3)):
        p_score += 5
    else:
        notes.append("Ch.1-3 payoff density is light; deliver at least one unmistakable reward/catharsis beat before Ch.3 ends")
    pts["dopamine_and_pacing"] = p_score

    # 5. Ch.3 Add-to-Library Threshold Cliffhanger (20 pts)
    c3_score = 0
    if not q3["issues"]["flat_ending"] and q3["hook_type"] != "none":
        c3_score += 12
    else:
        notes.append(f"CRITICAL: Ch.3 ({f3}) ends flat or without a cliffhanger — readers finish Ch.3 and leave without clicking 'Add to Library'!")
    if q3["appeal"]["score"] >= 85:
        c3_score += 8
    elif q3["appeal"]["score"] >= 75:
        c3_score += 5
    else:
        notes.append(f"Ch.3 reader appeal is {q3['appeal']['score']}/100 (target >= 85 on the Library conversion chapter)")
    pts["ch3_library_threshold"] = c3_score

    total = sum(pts.values())
    dups = qa_check.duplicate_chapters([(f1, t1), (f2, t2), (f3, t3)])
    pasted = [f for f, q in ((f1, q1), (f2, q2), (f3, q3)) if q["repeated_share"] >= qa_check.REPEAT_FAIL]
    for d in dups:
        notes.insert(0, f"DUPLICATE: {d['file']} shares {d['overlap']:.0%} of its text with {d['same_as']}")
    for f in pasted:
        notes.insert(0, f"REPETITION: {f} repeats its own text word for word")
    if dups or pasted:
        total = min(total, 40)
    notes.append("Four real manuscripts scored 91 to 100 here and three of them were rejected: a high score only means nothing is missing. "
                 "What wears a reader out shows over many chapters: webnovel.py editor <book>")
    verdict = "REPEATED TEXT (Rewrite First)" if dups or pasted else "CHECKLIST STRONG" if total >= 85 else ("CHECKLIST GAPS" if total >= 70 else "CHECKLIST WEAK")
    return {
        "available": True,
        "channel": channel,
        "chapters": [f1, f2, f3],
        "hooks": [SEVEN.get(h, h) for h in hooks],
        "total_words_ch1_3": total_3w,
        "score": total,
        "verdict": verdict,
        "parts": pts,
        "notes": notes,
    }


def partition_windows(ch_records, window_size=4):
    """Partition chapters into Subagent Map-Reduce reading windows (Window 1 always isolates Ch.1-3 if present)."""
    if not ch_records:
        return []
    windows = []
    idx = 0
    if len(ch_records) >= 3 and [c["num"] for c in ch_records[:3]] == [1, 2, 3]:
        w1 = ch_records[:3]
        windows.append({
            "window_id": 1,
            "role": "Golden Three Funnel Reviewer (Ch.1-3 Add-to-Library Conversion)",
            "chapter_range": f"Ch.{w1[0]['num']}-Ch.{w1[-1]['num']}",
            "words": sum(c["words"] for c in w1),
            "files": [c["file"] for c in w1],
            "focus": "Check 8-second opening grip, cheat/premise clarity, Ch.1->2->3 cliffhanger handoffs, and whether Ch.3 forces an Add-to-Library click.",
        })
        idx = 3

    wid = len(windows) + 1
    while idx < len(ch_records):
        chunk = ch_records[idx:idx + window_size]
        # Merge a trailing 1-chapter orphan into the current window
        if idx + window_size < len(ch_records) and len(ch_records) - (idx + window_size) == 1:
            chunk = ch_records[idx:]
            idx = len(ch_records)
        else:
            idx += window_size
        is_last = (idx >= len(ch_records))
        role = ("Current Momentum & Next-Arc Launch Reviewer" if is_last
                else f"Mid-Book Retention & Pacing Reviewer (Window {wid})")
        windows.append({
            "window_id": wid,
            "role": role,
            "chapter_range": f"Ch.{chunk[0]['num']}-Ch.{chunk[-1]['num']}",
            "words": sum(c["words"] for c in chunk),
            "files": [c["file"] for c in chunk],
            "focus": (
                "Identify exact scroll-stop/boring paragraphs, emotional/payoff satisfaction, character voice standouts, "
                + ("and what readers are starving for entering the next chapter." if is_last else "and any mid-arc sag.")
            ),
        })
        wid += 1
    return windows


def analyze_project(proj, range_spec=None, window_size=4):
    """Run full binge-read telemetry + subagent windowing + next-chapters prescription data."""
    import webnovel  # noqa: E402  (webnovel does not import this module, so there is no cycle)
    ch_dir = proj["chapters"]
    all_files = bible_check.chapter_files(ch_dir) if (ch_dir and ch_dir.exists()) else []
    bounds = parse_range(range_spec) if range_spec else None

    exact, banned = ([], [])
    if proj["glossary"] and proj["glossary"].exists():
        exact, banned = qa_check.load_glossary(proj["glossary"])

    selected = []
    for idx, f in enumerate(all_files, 1):
        cnum = story_graph.chapter_num(f.name, idx)
        if bounds and not (bounds[0] <= cnum <= bounds[1]):
            continue
        txt = f.read_text(encoding="utf-8")
        qr = qa_check.check(txt, exact, banned, webnovel.chapter_range(proj, cnum), proj["channel"], qa_check.host_allowed(proj["glossary"]))
        selected.append((cnum, f, txt, qr))

    g3_candidates = [x for x in selected if x[0] in (1, 2, 3)]
    g3 = audit_golden_three([(n, f.name, t, q) for n, f, t, q in g3_candidates], proj["channel"])

    dup_of = {d["file"]: d for d in qa_check.duplicate_chapters([(f.name, t) for _, f, t, _ in selected])}
    ledger = thrills.load(thrills.ledger_path(proj)) if proj["chapters"] and proj["chapters"].exists() else {"chapters": []}
    noted = {c["n"]: c["form"] for c in ledger["chapters"] if c.get("form")}  # what was read on the page beats a guess by keywords
    ch_records = []
    drop_risks = []
    for cnum, f, txt, qr in selected:
        risks = []
        if f.name in dup_of:
            risks.append(f"duplicate_of({dup_of[f.name]['same_as']})")
        if qr["repeated_share"] >= qa_check.REPEAT_FAIL:
            risks.append(f"repeated_text({qr['repeated_share']:.0%})")
        if qr["word_count_status"] == "SHORT":
            risks.append(f"short({qr['word_count']}w)")
        if qr["hook_type"] == "none":
            risks.append("no_end_hook")
        if qr["issues"]["flat_ending"]:
            risks.append("flat_summary_ending")
        if qr["appeal"]["parts"]["payoff"] < 20:  # the same goal as qa_check: 3 with system panels, 1 without
            risks.append(f"low_payoff({qr['appeal']['payoff_per_1k']}/1k)")
        if qr["dialogue_ratio"] < (0.25 if proj["channel"] == "FL" else 0.10):
            risks.append(f"low_dialogue({qr['dialogue_ratio']:.0%})")
        if qr["word_count"] > max(qr["word_target"][1] * 1.2, 2200):
            risks.append(f"long({qr['word_count']}w)")
        if qr["ai_score"] > 25:
            risks.append(f"ai_tells({qr['ai_score']})")

        rec = {
            "num": cnum,
            "file": f.name,
            "path": str(f),
            "words": qr["word_count"],
            "ai_score": qr["ai_score"],
            "appeal": qr["appeal"]["score"],
            "grade": qr["appeal"]["grade"],
            "payoff_per_1k": qr["appeal"]["payoff_per_1k"],
            "dialogue_ratio": qr["dialogue_ratio"],
            "hook_type": noted.get(cnum) or SEVEN.get(qr["hook_type"], qr["hook_type"]),
            "risks": risks,
            "ending": "\n".join(qa_check.split_paragraphs(txt)[-3:])[-500:],
        }
        ch_records.append(rec)
        if len(risks) >= 2 or f.name in dup_of or qr["repeated_share"] >= qa_check.REPEAT_FAIL or "flat_summary_ending" in risks or qr["appeal"]["score"] < 70:
            drop_risks.append({"chapter": cnum, "file": f.name, "appeal": qr["appeal"]["score"], "risks": risks})

    btxt = bible_check.load_bible_text(proj["bible"]) if (proj["bible"] and proj["bible"].exists()) else ""
    otxts = webnovel.thread_texts(proj)
    sg = story_graph.analyze(btxt, [(f.name, t) for _, f, t, _ in selected], otxts, proj["channel"]) if selected else {}

    # Terminal momentum & Next-Arc guidance (for Ch. N+1 .. N+3)
    last_num = ch_records[-1]["num"] if ch_records else 0
    recent_hooks = [c["hook_type"] for c in ch_records[-3:]]
    suggested_next_hooks = [h for h in thrills.FORMS if h not in recent_hooks[-2:]][:3]
    recent_appeals = [c["appeal"] for c in ch_records[-3:]]
    early_appeals = [c["appeal"] for c in ch_records[:-3]] or recent_appeals
    momentum_delta = round(statistics.mean(recent_appeals) - statistics.mean(early_appeals), 1) if recent_appeals else 0.0

    last_tail = ""
    active_end_cast = []
    if selected:
        _, _, last_txt, _ = selected[-1]
        last_paras = qa_check.split_paragraphs(last_txt)
        last_tail = "\n\n".join(last_paras[-3:])
        known = bible_check.bible_names(btxt)
        for name in sorted(known):
            tok = name.split()[0]
            if len(tok) >= 3 and re.search(r"\b" + re.escape(tok) + r"\b", last_txt):
                active_end_cast.append(name)

    windows = partition_windows(ch_records, window_size)

    return {
        "title": proj["title"],
        "channel": proj["channel"],
        "mode": proj["mode"],
        "analyzed_chapters": len(ch_records),
        "range": f"Ch.{ch_records[0]['num']}-Ch.{last_num}" if ch_records else "none",
        "total_words": sum(c["words"] for c in ch_records),
        "avg_ai_score": round(statistics.mean(c["ai_score"] for c in ch_records), 1) if ch_records else 0,
        "avg_appeal": round(statistics.mean(c["appeal"] for c in ch_records), 1) if ch_records else 0,
        "momentum_delta": momentum_delta,
        "golden_three": g3,
        "chapters": ch_records,
        "drop_off_risks": drop_risks,
        "story_graph": {
            "overdue_foreshadowing": sg.get("overdue_foreshadowing", []),
            "due_soon_foreshadowing": sg.get("due_soon_foreshadowing", []),
            "dry_streaks": sg.get("dry_streaks", []),
            "dormant_characters": sg.get("dormant_characters", []),
        },
        "next_arc_seeds": {
            "next_chapter": last_num + 1,
            "recent_hooks": recent_hooks,
            "recommended_next_hook_types": suggested_next_hooks,
            "active_cast_in_latest_chapter": active_end_cast[:12],
            "latest_chapter_ending": last_tail,
        },
        "subagent_windows": windows,
    }


def render_markdown_report(r) -> str:
    lines = [
        f"# Manuscript Binge-Read Telemetry: {r['title']} ({r['range']})",
        "",
        f"- **Channel / Mode**: `{r['channel']}` / `{r['mode']}`",
        f"- **Scope**: `{r['analyzed_chapters']}` chapters (`{r['total_words']:,}` words)",
        f"- **Avg AI-Tell Score**: `{r['avg_ai_score']}/100` | **Avg Reader Appeal**: `{r['avg_appeal']}/100` | **Recent Momentum Delta**: `{r['momentum_delta']:+}`",
        "",
    ]

    g3 = r["golden_three"]
    lines.append("## 1. Golden Three Continuous Funnel (Ch.1–3 Add-to-Library Audit)")
    if g3["available"]:
        lines.append(f"- **Funnel Score**: **{g3['score']}/100 [{g3['verdict']}]** (`{g3['total_words_ch1_3']:,}` words, hooks: `{' -> '.join(g3['hooks'])}`)")
        lines.append("- **Breakdown**: " + " · ".join(f"`{k}` {v}/20" for k, v in g3["parts"].items()))
        for n in g3["notes"]:
            lines.append(f"  - ⚠️ {n}")
        if not g3["notes"]:
            lines.append("  - ✅ All 5 checklist items passed. This is a structure check, not reader data.")
    else:
        lines.append(f"- {g3['notes'][0]}")

    lines += [
        "",
        "## 2. Chapter-by-Chapter Retention & Dopamine Heartbeat",
        "| Ch | File | Words | AI | Appeal | Payoff/1k | Dialogue | End Hook | Risk Flags |",
        "|---:|:-----|------:|---:|-------:|----------:|---------:|:---------|:-----------|",
    ]
    for c in r["chapters"]:
        rf = ", ".join(c["risks"]) if c["risks"] else "OK"
        lines.append(
            f"| {c['num']} | {c['file'][:34]} | {c['words']} | {c['ai_score']} | "
            f"{c['appeal']} ({c['grade']}) | {c['payoff_per_1k']} | {c['dialogue_ratio']:.0%} | `{c['hook_type']}` | {rf} |"
        )

    lines.append("\nScores and flags point at places to read. They are not reader data and do not predict retention.")
    unread = [c for c in r["chapters"] if c["hook_type"] in ("unclear", "none")]
    if unread:
        lines.append("\n**Endings to read yourself** (no obvious hook word; decide whether each one makes you open the next chapter):")
        for c in unread:
            quoted = c["ending"].replace("\n", "\n> ")
            lines.append(f"\nCh.{c['num']}\n> {quoted}")

    lines.append("\n## 3. Drop-Off Risk Zones & Pacing Alerts")
    if r["drop_off_risks"]:
        for d in r["drop_off_risks"]:
            lines.append(f"- **Ch.{d['chapter']} ({d['file']})** [Appeal {d['appeal']}]: {', '.join(d['risks'])}")
    else:
        lines.append("- No severe multi-risk drop-off chapters detected.")
    sg = r["story_graph"]
    for st in sg["dry_streaks"]:
        lines.append(f"- **Pacing Cooling Streak (3+ flat chapters)**: {' -> '.join(st)}")
    for t in sg["overdue_foreshadowing"]:
        lines.append(f"- **Overdue Foreshadowing `{t['id']}`** (target {t['target_raw']}): {t['setup']}")
    for t in sg["due_soon_foreshadowing"]:
        lines.append(f"- **Due-Soon Catalyst `{t['id']}`** (target {t['target_raw']}): {t['setup']}")
    for dc in sg["dormant_characters"]:
        lines.append(f"- **Dormant Ally/Rival**: `{dc['character']}` (last seen Ch.{dc['last_seen_chapter']}, absent {dc['absent_chapters']} ch)")

    na = r["next_arc_seeds"]
    lines += [
        "",
        f"## 4. Next-Arc Launchpad (Entering Ch.{na['next_chapter']}–Ch.{na['next_chapter'] + 2})",
        f"- **Recent 3 Ending Hooks**: `{' -> '.join(na['recent_hooks'])}` -> **Rotate Next To**: `{', '.join(na['recommended_next_hook_types'])}`",
        f"- **Active Cast on Stage**: {', '.join(na['active_cast_in_latest_chapter']) or 'None detected'}",
        "- **Terminal Scene Snapshot**:",
        "```text",
        na["latest_chapter_ending"][:900] if na["latest_chapter_ending"] else "(none)",
        "```",
        "",
        "## 5. Subagent Map-Reduce Binge-Read Plan (Dispatch Parallel `research` Subagents)",
    ]
    for w in r["subagent_windows"]:
        lines.append(f"- **Window {w['window_id']} — {w['chapter_range']}** (`{w['words']:,}`w) · *{w['role']}*")
        lines.append(f"  - Files: `{', '.join(w['files'])}`")
        lines.append(f"  - Subagent Task: {w['focus']}")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Golden Three Funnel Auditor & Multi-Chapter Binge-Read Analyzer")
    ap.add_argument("book_dir", type=Path, help="book project directory or chapters directory")
    ap.add_argument("--range", dest="ch_range", default=None, help="chapter range to analyze, e.g. '1-14'")
    ap.add_argument("--window", type=int, default=4, help="chapters per subagent reading window (default: 4)")
    ap.add_argument("--golden3", action="store_true", help="only run the Ch.1-3 Golden Three Funnel audit")
    ap.add_argument("--channel", choices=["ml", "fl", "ML", "FL"], default=None)
    ap.add_argument("--out", type=Path, default=None, help="write Markdown report to file")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.window < 1:
        print("--window 要写 1 以上的数字（每个窗口读几章，默认 4）", file=sys.stderr)
        return 2
    try:
        parse_range(a.ch_range)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    if not a.book_dir.exists():
        print(f"Not found: {a.book_dir}", file=sys.stderr)
        return 2

    import webnovel  # noqa: E402
    if (a.book_dir / "chapters").is_dir() or (a.book_dir / "正文").is_dir() or (a.book_dir / "book_config.json").exists():
        proj = webnovel.resolve_project(a.book_dir)
    else:
        proj = {
            "root": a.book_dir.resolve(),
            "title": a.book_dir.resolve().name,
            "mode": "original",
            "channel": "ML",
            "words_per_chapter": (qa_check.WC_MIN, qa_check.WC_MAX),
            "chapters": a.book_dir.resolve(),
            "bible": None,
            "glossary": None,
            "outline": None,
        }
    if a.channel:
        proj["channel"] = a.channel.upper()

    if a.golden3:
        r = analyze_project(proj, "1-3", a.window)["golden_three"]
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
            return 0
        print(f"=== Golden Three Continuous Funnel [{r.get('channel', proj['channel'])}] ===")
        if not r["available"]:
            print(" ", r["notes"][0])
            return 1
        print(f"Chapters: {', '.join(r['chapters'])} ({r['total_words_ch1_3']:,} words)")
        print(f"Score:    {r['score']}/100 [{r['verdict']}]  |  Hooks: {' -> '.join(r['hooks'])}")
        print("Parts:    " + ", ".join(f"{k} {v}/20" for k, v in r["parts"].items()))
        for n in r["notes"] or ["All 5 checklist items passed. This is a structure check, not reader data."]:
            print(f"  * {n}")
        return 0

    r = analyze_project(proj, a.ch_range, a.window)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    md = render_markdown_report(r)
    if a.out:
        a.out.write_text(md, encoding="utf-8")
        print(f"Wrote manuscript analysis report -> {a.out}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
