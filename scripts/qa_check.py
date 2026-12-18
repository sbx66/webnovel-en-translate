#!/usr/bin/env python3
"""Webnovel v2.0 QA checker for English chapters.

Usage:
  python3 scripts/qa_check.py chapter.md
  python3 scripts/qa_check.py chapters/ --glossary glossary.json --json
  python3 scripts/qa_check.py chapter.md --strict   # exit 1 if any chapter fails

Checks: word count (1,200-1,800), CJK / full-width residue, dashes, AI buzzwords,
contrast framing (not just...but / wasn't...it was), trailing -ing clauses,
literal mistranslation traps, sentence-length stdev, fake-punchy fragment runs,
filter words, text walls, colon-dialogue, punctuation outside quotes,
3+ untagged dialogue paragraphs in a row, he/she mixing in short paragraphs,
custom glossary capitalisation. Outputs a 0-100 AI-smell score.
"""

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

WC_MIN, WC_MAX = 1200, 1800
AI_PASS, AI_EDIT = 25, 35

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
    r"\bthe host\b": "宿主 -> use the character's name / 'you'",
    r"\bbrush new\b": "刷新 -> Refresh / Respawn",
}
CJK = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+")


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


def check(text, glossary=None):
    r = {"issues": {}}
    wc = len(words(re.sub(r"^#.*$", "", text, flags=re.M)))
    r["word_count"] = wc
    r["word_count_status"] = "OK" if WC_MIN <= wc <= WC_MAX else ("SHORT" if wc < WC_MIN else "LONG (consider splitting)")

    iss = r["issues"]
    iss["cjk_fullwidth"] = [(line_of(text, m.start()), m.group(0)) for m in CJK.finditer(text)][:20]
    iss["dashes"] = find_all(r"[—–]", text, 0)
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
        traps += [(ln, f"{m} ({hint})") for ln, m in find_all(p, text)]
    iss["mistranslation_traps"] = traps
    iss["colon_dialogue"] = find_all(r":\s*[\"“]", text, 0)
    iss["punct_outside_quotes"] = find_all(r"[\"”][,.](?!\.)", text, 0)

    paras = split_paragraphs(text)
    walls, untagged_runs, pronoun_mix = [], [], []
    run = 0
    tag_re = re.compile(r"\b(said|asked|replied|whispered|muttered|shouted|called|answered|added)\b", re.I)
    for p in paras:
        n = len(words(p))
        if n > 80:
            walls.append((line_of(text, text.find(p[:40])), f"{n} words"))
        is_dialogue = p.lstrip().startswith(("\"", "“"))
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
    frag_runs, k = [], 0
    for s, n in zip(sents, lens):
        k = k + 1 if n <= 4 else 0
        if k == 4:
            frag_runs.append((line_of(text, text.find(s[:20])), "4+ fragments in a row"))
    iss["fake_punchy_runs"] = frag_runs

    gl = []
    if glossary:
        for term in glossary:
            for m in re.finditer(r"\b" + re.escape(term) + r"\b", text, re.I):
                if m.group(0) != term:
                    gl.append((line_of(text, m.start()), f"{m.group(0)} -> {term}"))
    iss["glossary_case"] = gl

    per_k = max(wc, 1) / 1000
    score = 0
    score += min(25, len(iss["ai_words"]) / per_k * 4)
    score += min(15, len(iss["dashes"]) / per_k * 3)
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
    print(f"Words: {r['word_count']} [{r['word_count_status']}]  |  AI score: {r['ai_score']}/100 [{r['ai_verdict']}]")
    print(f"Sentences: {r['sentence_count']}  mean {r['sentence_len_mean']}  stdev {r['sentence_len_stdev']} (<4.5 = too uniform)")
    for key, hits in r["issues"].items():
        if hits:
            print(f"- {key}: {len(hits)}")
            for ln, what in hits[:8]:
                print(f"    L{ln}: {what}")
    print("RESULT:", "PASS" if r["pass"] else "NEEDS WORK")


def main():
    ap = argparse.ArgumentParser(description="Webnovel v2.0 QA checker")
    ap.add_argument("path", type=Path, help="chapter file or directory")
    ap.add_argument("--glossary", type=Path, help="glossary.json (list of terms, or {term: note})")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any file fails")
    a = ap.parse_args()

    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    files = sorted(p for p in a.path.rglob("*") if p.suffix in (".md", ".txt")) if a.path.is_dir() else [a.path]
    glossary = None
    if a.glossary:
        g = json.loads(a.glossary.read_text(encoding="utf-8"))
        glossary = list(g.keys()) if isinstance(g, dict) else list(g)

    results = {}
    for f in files:
        results[str(f)] = check(f.read_text(encoding="utf-8"), glossary)

    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for name, r in results.items():
            print_report(name, r)
    if a.strict and not all(r["pass"] for r in results.values()):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
