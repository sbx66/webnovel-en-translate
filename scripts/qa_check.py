#!/usr/bin/env python3
"""Webnovel v2.0 QA checker for English chapters.

Usage:
  python3 scripts/qa_check.py chapter.md
  python3 scripts/qa_check.py chapters/ --glossary 设定/术语表.md
  python3 scripts/qa_check.py chapters/ --glossary glossary.json --json
  python3 scripts/qa_check.py chapter.md --strict   # exit 1 if any chapter fails

Checks: word count (1,200-1,800) + cumulative milestone tracker, CJK / full-width
residue, dash density (>3 per 1k words), AI buzzwords, contrast framing,
trailing -ing clauses, literal mistranslation traps, sentence-length stdev,
fake-punchy narration fragment runs (excluding dialogue), filter words, text walls,
colon-dialogue, punctuation outside quotes, 3+ untagged dialogue paragraphs,
he/she mixing in short paragraphs, custom glossary (.json or .md banned terms).
"""

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

WC_MIN, WC_MAX = 1200, 1800
AI_PASS, AI_EDIT = 25, 35
DASH_FREE_PER_K = 3.0  # <= 3 dashes per 1,000 words allowed without penalty

AI_WORDS = [
    "delve", "delves", "delved", "tapestry", "testament", "underscore", "underscores",
    "underscored", "showcase", "showcases", "showcased", "pivotal", "vibrant", "foster",
    "fostered", "garner", "garnered", "intricate", "interplay", "opulence", "palpable",
    "breathtaking", "ethereal", "myriad", "beacon", "symphony", "unwavering", "resonate",
    "resonated", "realm of", "serves as", "stands as", "boasts", "in order to",
    "due to the fact that", "it is important to note", "a sense of", "couldn't help but",
]
CONTRAST = [
    r"\bnot just\b[^.!?]{0,80}\bbut\b",
    r"\bnot merely\b[^.!?]{0,80}\bbut\b",
    r"\b(?:wasn't|isn't|weren't|aren't)\b[^.!?]{1,60}[.;,]\s*(?:it|this|that|he|she|they) (?:was|is|were|are)\b",
]
TRAILING_ING = r",\s+(?:highlighting|symbolizing|showcasing|ensuring|reflecting|underscoring|emphasizing|signaling|marking|reminding)\b"
FILTER = r"\b(?:he|she|they|i|we)\s+(?:felt|realized|noticed|saw|heard|wondered)\b"
TRAPS = {
    r"\bintegrals?\b": "积分 -> Points",
    r"\bcopy\b(?!\s+(?:of|that|this|the))": "副本 -> Dungeon / Instance (if game context)",
    r"\bworkdesk\b": "工作台 -> Crafting Bench",
    r"\breturn cash\b": "返现 -> Cashback / Rebate",
    r"\bkrypton gold\b": "氪金 -> Top-up / Pay-to-Win",
    r"\bexplode rate\b": "爆率 -> Drop Rate",
    r"\bgolden finger\b": "金手指 -> Cheat (consider)",
    r"\bthe host\b": "宿主 -> use character's name / 'you' (except inside system panel)",
    r"\bbrush new\b": "刷新 -> Refresh / Respawn",
}
CJK = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+")


def load_glossary(path: Path):
    """Load glossary from .json (exact-case terms) or .md (extract '不用/别写' banned terms)."""
    exact_terms = []
    banned_terms = []
    if path.suffix.lower() == ".json":
        g = json.loads(path.read_text(encoding="utf-8"))
        exact_terms = list(g.keys()) if isinstance(g, dict) else list(g)
    else:
        text = path.read_text(encoding="utf-8")
        # Extract English terms following 不用 / 混成 / 别写 in markdown tables/notes
        # Common everyday words that appear in "except for ..." notes (e.g. face, phone screen)
        ignore_common = {"face", "screen", "level", "rank", "trip", "gig", "blocked", "host"}
        for line in text.splitlines():
            if not line.strip().startswith("|"):
                continue
            for m in re.finditer(r"(?:不用|混成|不写)([^|。；\n（）()]+)", line):
                chunk = m.group(1)
                for term in re.findall(r"[A-Za-z][A-Za-z0-9\- ]{1,30}", chunk):
                    t = term.strip()
                    if len(t) >= 3 and t.lower() not in ("the", "and", "for", "not") and t.lower() not in ignore_common:
                        banned_terms.append(t)
        banned_terms = sorted(set(banned_terms), key=str.lower)
    return exact_terms, banned_terms


def split_paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip() and not p.strip().startswith("#")]


def split_sentences(text):
    body = re.sub(r"^#.*$", "", text, flags=re.M)
    parts = re.split(r"(?<=[.!?])[\"”']?\s+", body)
    return [s.strip() for s in parts if re.search(r"[A-Za-z]", s)]


def words(s):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", s)


def line_of(text, idx):
    return text.count("\n", 0, idx) + 1


def find_all(pattern, text, flags=re.I):
    return [(line_of(text, m.start()), m.group(0)) for m in re.finditer(pattern, text, flags)]


def is_dialogue_sentence(s: str) -> bool:
    st = s.strip()
    return st.startswith(('"', "“", "'", "‘", "[")) or st.endswith(('"', "”", "]"))


def check(text, exact_terms=None, banned_terms=None):
    r = {"issues": {}}
    body = re.sub(r"^#.*$", "", text, flags=re.M)
    wc = len(words(body))
    r["word_count"] = wc
    r["word_count_status"] = "OK" if WC_MIN <= wc <= WC_MAX else ("SHORT" if wc < WC_MIN else "LONG (consider splitting)")

    iss = r["issues"]
    iss["cjk_fullwidth"] = [(line_of(text, m.start()), m.group(0)) for m in CJK.finditer(text)][:20]
    all_dashes = find_all(r"[—–]", text, 0)
    per_k = max(wc, 1) / 1000
    dash_density = round(len(all_dashes) / per_k, 2)
    r["dash_per_1k"] = dash_density
    # Only flag dashes as an issue when density exceeds DASH_FREE_PER_K
    iss["dashes"] = all_dashes if dash_density > DASH_FREE_PER_K else []

    ai_hits = []
    for w in AI_WORDS:
        ai_hits += find_all(r"\b" + re.escape(w) + r"\b", text)
    iss["ai_words"] = sorted(ai_hits)

    contrast = []
    for p in CONTRAST:
        contrast += find_all(p, text)
    iss["contrast_framing"] = contrast
    iss["trailing_ing"] = find_all(TRAILING_ING, text)
    iss["filter_words"] = find_all(FILTER, text)

    traps = []
    for p, hint in TRAPS.items():
        for ln, m in find_all(p, text):
            # Allow 'the Host' inside bracketed system panels [...]
            if p == r"\bthe host\b":
                line_txt = text.splitlines()[ln - 1]
                if "[" in line_txt and "]" in line_txt:
                    continue
            traps.append((ln, f"{m} ({hint})"))
    iss["mistranslation_traps"] = traps

    iss["colon_dialogue"] = find_all(r":[ \t]*[\"“]", text, 0)
    iss["punct_outside_quotes"] = find_all(r"[\"”][,.](?!\.)", text, 0)

    paras = split_paragraphs(text)
    walls, untagged_runs, pronoun_mix = [], [], []
    run = 0
    tag_re = re.compile(r"\b(said|asked|replied|whispered|muttered|shouted|called|answered|added)\b", re.I)
    for p in paras:
        n = len(words(p))
        if n > 80:
            walls.append((line_of(text, text.find(p[:40])), f"{n} words"))
        is_dialogue = p.lstrip().startswith(('"', "“"))
        has_action = len(words(re.sub(r"[\"“][^\"”]*[\"”]", "", p))) >= 3
        if is_dialogue and not tag_re.search(p) and not has_action:
            run += 1
            if run == 3:
                untagged_runs.append((line_of(text, text.find(p[:30])), "3+ untagged dialogue paragraphs"))
        else:
            run = 0
        if n <= 40 and re.search(r"\bhe\b", p, re.I) and re.search(r"\bshe\b", p, re.I):
            pronoun_mix.append((line_of(text, text.find(p[:30])), "he/she in one short paragraph - verify"))
    iss["text_walls"] = walls
    iss["untagged_dialogue_runs"] = untagged_runs
    iss["pronoun_mix"] = pronoun_mix

    sents = split_sentences(text)
    lens = [len(words(s)) for s in sents if words(s)]
    stdev = statistics.pstdev(lens) if len(lens) > 1 else 0.0
    r["sentence_count"] = len(lens)
    r["sentence_len_mean"] = round(statistics.mean(lens), 1) if lens else 0
    r["sentence_len_stdev"] = round(stdev, 2)

    # Only count narration sentences (skip dialogue & system panels) for fake-punchy runs
    frag_runs, k = [], 0
    for s in sents:
        n = len(words(s))
        if n == 0 or is_dialogue_sentence(s):
            k = 0
            continue
        k = k + 1 if n <= 4 else 0
        if k == 4:
            frag_runs.append((line_of(text, text.find(s[:20])), "4+ narration fragments in a row"))
    iss["fake_punchy_runs"] = frag_runs

    gl = []
    if exact_terms:
        for term in exact_terms:
            for m in re.finditer(r"\b" + re.escape(term) + r"\b", text, re.I):
                if m.group(0) != term:
                    gl.append((line_of(text, m.start()), f"{m.group(0)} -> {term}"))
    iss["glossary_case"] = gl

    gl_banned = []
    if banned_terms:
        for term in banned_terms:
            for m in re.finditer(r"\b" + re.escape(term) + r"\b", text, re.I):
                gl_banned.append((line_of(text, m.start()), f"banned by glossary: {m.group(0)}"))
    iss["glossary_banned"] = gl_banned

    score = 0
    score += min(25, len(iss["ai_words"]) / per_k * 4)
    excess_dashes = max(0.0, dash_density - DASH_FREE_PER_K)
    score += min(15, excess_dashes * 3)
    score += min(12, len(iss["contrast_framing"]) * 4)
    score += min(8, len(iss["trailing_ing"]) * 4)
    score += min(10, len(iss["filter_words"]) / per_k * 2)
    score += min(8, len(iss["fake_punchy_runs"]) * 4)
    score += min(6, len(iss["text_walls"]) * 2)
    if lens and stdev < 4.5:
        score += 16 * (4.5 - stdev) / 4.5
    r["ai_score"] = int(round(min(100, score)))
    r["ai_verdict"] = "PASS" if r["ai_score"] <= AI_PASS else ("EDIT" if r["ai_score"] <= AI_EDIT else "REWRITE")

    hard_fail = bool(iss["cjk_fullwidth"] or iss["mistranslation_traps"])
    r["pass"] = r["word_count_status"] == "OK" and r["ai_score"] <= AI_PASS and not hard_fail
    return r


def print_report(name, r):
    print(f"\n=== {name} ===")
    print(
        f"Words: {r['word_count']} [{r['word_count_status']}]  |  "
        f"AI score: {r['ai_score']}/100 [{r['ai_verdict']}]  |  Dashes/1k: {r['dash_per_1k']}"
    )
    print(f"Sentences: {r['sentence_count']}  mean {r['sentence_len_mean']}  stdev {r['sentence_len_stdev']} (<4.5 = too uniform)")
    for key, hits in r["issues"].items():
        if hits:
            print(f"- {key}: {len(hits)}")
            for ln, what in hits[:8]:
                print(f"    L{ln}: {what}")
    print("RESULT:", "PASS" if r["pass"] else "NEEDS WORK")


def milestone_note(total_words: int, n_chapters: int) -> str:
    notes = []
    if total_words >= 20000:
        notes.append("Reached 20,000+ words (ideal Inkstone contract application window -> run 100-pt evaluation)")
    elif total_words >= 12000:
        notes.append("Reached 12,000+ words (contract button unlocked; recommend 20k-30k before applying)")
    elif total_words >= 4000:
        notes.append("Reached 4,000+ words (Vetting milestone -> polish cover, synopsis, and Ch.1-3)")
    else:
        notes.append(f"{4000 - total_words} words until 4,000-word Vetting milestone")
    return f"Total: {total_words:,} words across {n_chapters} chapter(s) | " + "; ".join(notes)


def main():
    ap = argparse.ArgumentParser(description="Webnovel v2.0 QA checker")
    ap.add_argument("path", type=Path, help="chapter file or directory")
    ap.add_argument("--glossary", type=Path, help="glossary.json or markdown glossary (e.g. 设定/术语表.md)")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any file fails")
    a = ap.parse_args()

    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    if a.path.is_dir():
        files = sorted(
            p for p in a.path.glob("*")
            if p.is_file() and p.suffix in (".md", ".txt") and not p.name.startswith("_")
        )
    else:
        files = [a.path]

    exact_terms, banned_terms = ([], [])
    if a.glossary and a.glossary.exists():
        exact_terms, banned_terms = load_glossary(a.glossary)

    results = {}
    for f in files:
        results[str(f)] = check(f.read_text(encoding="utf-8"), exact_terms, banned_terms)

    total_wc = sum(r["word_count"] for r in results.values())
    if a.json:
        print(json.dumps({"total_words": total_wc, "chapters": results}, ensure_ascii=False, indent=2))
    else:
        for name, r in results.items():
            print_report(name, r)
        if len(files) > 1:
            print("\n" + "=" * 60)
            print(milestone_note(total_wc, len(files)))
    if a.strict and not all(r["pass"] for r in results.values()):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
