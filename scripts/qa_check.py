#!/usr/bin/env python3
"""Webnovel v3.0 QA checker for English chapters.

Usage:
  python3 scripts/qa_check.py chapter.md
  python3 scripts/qa_check.py chapters/ --glossary 设定/术语表.md --channel ml
  python3 scripts/qa_check.py chapters/ --glossary glossary.json --json
  python3 scripts/qa_check.py chapter.md --strict   # exit 1 if any chapter fails

Checks: word count (1,200-1,800) + cumulative milestone tracker, CJK / full-width
residue, dash density (>3 per 1k words), AI buzzwords, contrast framing,
trailing -ing clauses, literal mistranslation traps, sentence-length stdev,
fake-punchy narration fragment runs (excluding dialogue), filter words, text walls,
colon-dialogue, punctuation outside quotes, 3+ untagged dialogue paragraphs,
he/she mixing in short paragraphs, custom glossary (.json or .md banned terms),
volume report across a directory (trends, length spread, repeated hook types),
book_config.json word range & channel (ML/FL), mirrored sentences, announced insight,
emotion labeling, dash sandwiches, metronome rhythm, connector-led sentences,
tricolon overuse, AI-overused names, flat chapter endings, repeated 4-word phrases,
-ly adverb density, dialogue ratio, MATTR lexical diversity, sensory grounding,
unified chapter-end hook classifier, channel-aware 0-100 reader-appeal score,
leftover prompt/assistant text (hard fail).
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
DASH_MIN_COUNT = 3     # never flag fewer than 3 dashes (short texts inflate density)

AI_WORDS = [
    "delve", "delves", "delved", "tapestry", "testament", "underscore", "underscores",
    "underscored", "showcase", "showcases", "showcased", "pivotal", "vibrant", "foster",
    "fostered", "garner", "garnered", "intricate", "interplay", "opulence", "palpable",
    "breathtaking", "ethereal", "myriad", "beacon", "symphony", "unwavering", "resonate",
    "resonated", "realm of", "serves as", "stands as", "boasts", "in order to",
    "due to the fact that", "it is important to note", "a sense of", "couldn't help but",
    # 2026 additions (fiction-specific)
    "quietly", "fundamentally", "remarkably", "plainly", "at its core", "speaks to",
    "let that sink in", "jaw worked", "said thickly", "wet laugh", "with two fingers",
]
AI_NAMES = r"\b(?:Elara|Lyra|Maren|Calder|Voss|Holloway|Ironhaven|Ravensmoor|Ravensbridge|Northern Reaches)\b"
LEFTOVER = r"\b(?:as an AI|language model|I cannot fulfill|here is the (?:next )?chapter|certainly!|word count:)"
CONTRAST = [
    r"\bnot just\b[^.!?]{0,80}\bbut\b",
    r"\bnot merely\b[^.!?]{0,80}\bbut\b",
    r"\bnot because\b[^.!?]{0,80}\bbut because\b",
    r"\bNot [^.!?]{1,40}\.\s+Not [^.!?]{1,40}\.\s+(?:Just|Only) ",
    r"(?:^|[.!?]\s+)The [A-Za-z ]{2,25}\?\s+[A-Z][^.!?]{0,30}\.",
    r"\b(?:wasn't|isn't|weren't|aren't)\b[^.!?]{1,60}[.;,]\s*(?:it|this|that|he|she|they) (?:was|is|were|are)\b",
]
TRAILING_ING = r",\s+(?:highlighting|symbolizing|showcasing|ensuring|reflecting|underscoring|emphasizing|signaling|marking|reminding)\b"
FILTER = r"\b(?:he|she|they|i|we)\s+(?:felt|realized|noticed|saw|heard|wondered)\b"
TRAPS = {
    r"\bintegrals?\b": "积分 -> Points",
    r"\b(?:enter(?:s|ed|ing)?|clear(?:s|ed|ing)?|raid(?:s|ed|ing)?)\s+(?:the\s+|a\s+|this\s+)?copy\b|\bcopy\s+(?:dungeon|boss|clear|instance)\b": "副本 -> Dungeon / Instance",
    r"\bworkdesk\b": "工作台 -> Crafting Bench",
    r"\breturn cash\b": "返现 -> Cashback / Rebate",
    r"\bkrypton gold\b": "氪金 -> Top-up / Pay-to-Win",
    r"\bexplode rate\b": "爆率 -> Drop Rate",
    r"\bgolden finger\b": "金手指 -> Cheat (consider)",
    r"\bthe host\b(?!\s+(?:of|family|city|country|nation|club|team|said|smiled|nodded))": "宿主 -> use character's name / 'you' (except inside system panel)",
    r"\bbrush new\b": "刷新 -> Refresh / Respawn",
}
FLAT_ENDING = (
    r"\b(?:little did (?:he|she|they) know|only time would tell|for now,? (?:at least|that was enough)|"
    r"tomorrow was another day|a new chapter (?:of|in) (?:his|her|their) life|the journey had (?:just )?begun|"
    r"(?:he|she|they) drifted off to sleep|as the sun (?:set|sank)|whatever (?:came|happened) next)\b"
)
STOPWORDS = set("the a an and or but of to in on at for with he she they it his her their was were is are i you we "
                "that this had have be been not as from by said".split())
LY_OK = set("only family early reply supply belly holy ugly silly rally jelly lonely lovely friendly likely daily "
            "elderly italy july emily lily kelly molly sally billy ally apply".split())

# Channel-aware payoff signals (ML: progression/money/status; FL: emotional tension/groveling/reversal)
PAYOFF_COMMON = (
    r"\[[^\]]{3,}\]|\$\s?[\d,]+|\b\d[\d,]*(?:x| points| gold| credits| coins| levels?)\b|"
    r"\b(?:apolog(?:y|ized|ize)|knelt|kneel|regret(?:ted)?|jaws? dropped|stunned|speechless|"
    r"pale|trembl(?:ed|ing)|slapped|exposed|revenge)\b"
)
PAYOFF_ML = (
    r"\b(?:level(?:ed)? up|reward|unlocked|promoted|bought the|deposited|landed|hit (?:my|his) account|"
    r"paid in full|breakthrough|rank(?:ed)? up|surged|crushed|fired|banned|delisted)\b"
)
PAYOFF_FL = (
    r"\b(?:reject(?:ed)?|divorc(?:e|ed)|signed the papers|unclasped|walked out|on (?:his|her) knees|"
    r"beg(?:ged|ging)?|mate|alpha|luna|lycan|contract|heiress|froze|obsess(?:ed|ion)?|jealous|"
    r"chose (?:her|him)|never come back|too late)\b"
)

SENSORY = {
    "visual": re.compile(r"\b(?:bright|dark|glow\w*|flash\w*|shadow\w*|neon|red|gold|silver|blue|white|black|stared|glanced)\b", re.I),
    "auditory": re.compile(r"\b(?:hiss\w*|buzz\w*|ring\w*|rang|click\w*|hum\w*|squeak\w*|slam\w*|whisper\w*|yell\w*|rasped|echo\w*|loud|quiet)\b", re.I),
    "tactile": re.compile(r"\b(?:cold|wet|warm|hot|damp|rough|sharp|heavy|tight|ache\w*|burn\w*|sweat\w*|shiver\w*|numb|soaked)\b", re.I),
    "olfactory_gustatory": re.compile(r"\b(?:smell\w*|scent\w*|reek\w*|stink|stench|steam\w*|bitter|sweet|sour|salty|coffee|tea|grease|smoke)\b", re.I),
}

# --- Layer 2-4 fingerprints (sentence skeleton, rhythm, POV) ---
MIRRORED = r"\bOne [^.!?\n]{2,50}[.!?]\s+The other [^.!?\n]{2,50}[.!?]"
ANNOUNCED = (
    r"\b(?:that'?s the real (?:unlock|secret|answer|problem|kicker)|what happened next would change everything|"
    r"and (?:that|it) changed everything|that was the moment (?:everything|it all) changed|here'?s the (?:thing|kicker)|"
    r"the truth was simple|nothing would ever be the same|in that moment,? (?:he|she|they|I) (?:understood|knew))\b"
)
EMOTION_LABEL = (
    r"\b(?:a mix(?:ture)? of [a-z]+ and [a-z]+|mixed emotions|complex emotions|complicated feelings|"
    r"(?:felt|feeling) both [a-z]+ and [a-z]+|a (?:flicker|hint|glint|flash|trace) of [a-z]+ (?:in|crossed|flashed)|"
    r"a wave of [a-z]+ (?:washed|swept|crashed)|the air (?:was )?(?:thick|heavy) with [a-z]+|"
    r"emotions? (?:swirled|churned|warred)|couldn'?t help but feel)\b"
)
CONNECTOR_START = (
    r"(?:^|(?<=[.!?]\s))(?:Then|Immediately|Subsequently|Afterwards|Following that|At the same time|Meanwhile|"
    r"However|Thus|Therefore|Consequently|Moreover|Furthermore|Next|Soon after|Without hesitation),"
)
TRICOLON = r"\b[A-Za-z]{3,}, [A-Za-z]{3,},? and [A-Za-z]{3,}\b"
CJK = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+")


def load_glossary(path: Path):
    """Load glossary from .json (exact-case terms) or .md (extract 不用/不写/别写/别用/禁用/混成 banned terms)."""
    exact_terms = []
    banned_terms = []
    if path.suffix.lower() == ".json":
        g = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(g, dict):
            exact_terms = [v if re.search(r"[\u4e00-\u9fff]", k) else k for k, v in g.items()
                           if isinstance(v, str) or not re.search(r"[\u4e00-\u9fff]", k)]
        else:
            exact_terms = list(g)
    else:
        text = path.read_text(encoding="utf-8")
        ignore_common = {"face", "screen", "level", "rank", "trip", "gig", "blocked", "host"}
        for line in text.splitlines():
            if not line.strip().startswith("|"):
                continue
            for m in re.finditer(r"(?:不用|混成|不写|别写|别用|禁用)([^|。；\n（）()]+)", line):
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


# Unified v3.0 Hook Classifier: aligned with reader_appeal ending check & restrained modern serial hooks
HOOK_TYPES = [
    ("system", r"\[[^\]]+\]\s*$"),
    ("question", r"\?[\"”']?\s*$|\bwho are you\b"),
    ("danger", r"\b(?:blood|dead|kill\w*|gun|knife|scream\w*|attack\w*|behind (?:him|her|them)|"
               r"vanished|impossible|wrong|trap|siren\w*|arrest\w*|evict\w*|deactivat\w*|banned)\b"),
    ("reveal", r"\b(?:it was (?:him|her)|the truth|secret|recogni[sz]ed|identity|actually|"
               r"on the back|handwriting|found our|meant one (?:guy|man|woman|person)|"
               r"regular|owes me|apology,? in writing|screenshotted|hit send)\b|"
               r"\$\s?\d[\d,]*(?:\.\d{2})?\b"),
    ("arrival", r"\b(?:phone (?:rang|buzzed|vibrated)|let it ring|swiped to answer|knock(?:ed|ing)?|"
                r"door(?:bell)? (?:rang|opened|creaked)|typed:|on my way|footsteps)\b"),
    ("emotion", r"\b(?:kiss(?:ed)?|tears?|heart|love|betray(?:ed)?|divorce|reject(?:ed)?|accepted)\b"),
]


def hook_type(paras):
    """Classify the chapter-end hook across the final 60 words / final 3 short paragraphs."""
    if not paras:
        return "none"
    tail = " ".join(" ".join(paras[-3:]).split()[-65:]).strip()
    for name, pat in HOOK_TYPES:
        if re.search(pat, tail, re.I):
            return name
    # Restrained proper-name / sharp punchline drop on final short paragraph (e.g. "Kyle Brandt.")
    last_p = paras[-1].strip()
    last_words = words(last_p)
    if 1 <= len(last_words) <= 5 and re.match(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\.?$", last_p):
        return "reveal"
    if last_p.endswith(("!", '!"', "!”")):
        return "danger"
    return "none"


def compute_mattr(toks, window=100):
    """Moving-Average Type-Token Ratio (length-invariant lexical diversity, 0.0-1.0)."""
    if not toks:
        return 0.0
    if len(toks) <= window:
        return round(len(set(toks)) / len(toks), 3)
    uniq = {}
    for t in toks[:window]:
        uniq[t] = uniq.get(t, 0) + 1
    ratios = [len(uniq) / window]
    for i in range(window, len(toks)):
        out_t, in_t = toks[i - window], toks[i]
        uniq[out_t] -= 1
        if uniq[out_t] == 0:
            del uniq[out_t]
        uniq[in_t] = uniq.get(in_t, 0) + 1
        ratios.append(len(uniq) / window)
    return round(sum(ratios) / len(ratios), 3)


def check(text, exact_terms=None, banned_terms=None, wc_range=None, channel="ML"):
    wc_min, wc_max = wc_range or (WC_MIN, WC_MAX)
    channel = (channel or "ML").upper()
    r = {"issues": {}, "channel": channel}
    body = re.sub(r"^#.*$", "", text, flags=re.M)
    wc = len(words(body))
    r["word_count"] = wc
    r["word_count_status"] = "OK" if wc_min <= wc <= wc_max else ("SHORT" if wc < wc_min else "LONG (consider splitting)")

    iss = r["issues"]
    iss["cjk_fullwidth"] = [(line_of(text, m.start()), m.group(0)) for m in CJK.finditer(text)][:20]
    all_dashes = find_all(r"[—–]", text, 0)
    per_k = max(wc, 1) / 1000
    dash_density = round(len(all_dashes) / per_k, 2)
    r["dash_per_1k"] = dash_density
    dash_flagged = dash_density > DASH_FREE_PER_K and len(all_dashes) >= DASH_MIN_COUNT
    iss["dashes"] = all_dashes if dash_flagged else []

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
    iss["mirrored_sentences"] = find_all(MIRRORED, text, 0)
    iss["announced_insight"] = find_all(ANNOUNCED, text)
    iss["emotion_labeling"] = find_all(EMOTION_LABEL, text)
    iss["dash_sandwich"] = find_all(r"—[^—\n]{1,60}—", text, 0)
    conn = find_all(CONNECTOR_START, body, re.M)
    r["connector_starts_per_1k"] = round(len(conn) / per_k, 1)
    iss["connector_overuse"] = conn if r["connector_starts_per_1k"] > 6 and len(conn) >= 3 else []
    tri = find_all(TRICOLON, text, 0)
    iss["tricolon_overuse"] = tri if len(tri) / per_k > 4 and len(tri) >= 3 else []
    iss["ai_names"] = find_all(AI_NAMES, text, 0)
    iss["prompt_leftover"] = find_all(LEFTOVER, text)

    traps = []
    for p, hint in TRAPS.items():
        for ln, m in find_all(p, text):
            if p.startswith(r"\bthe host\b"):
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

    metro, k = [], 0
    for s_ in sents:
        n = len(words(s_))
        if is_dialogue_sentence(s_):
            k = 0
            continue
        k = k + 1 if 15 <= n <= 25 else 0
        if k == 6:
            metro.append((line_of(text, text.find(s_[:20])), "6+ narration sentences in a row at 15-25 words"))
    iss["metronome_rhythm"] = metro

    last = paras[-1] if paras else ""
    off = text.rfind(last) if last else 0
    iss["flat_ending"] = [(line_of(text, off), m.group(0)) for m in re.finditer(FLAT_ENDING, last, re.I)]

    toks = [w.lower() for w in words(body)]
    r["mattr"] = compute_mattr(toks, 100)
    iss["low_lexical_diversity"] = (
        [(0, f"MATTR {r['mattr']} (<0.62: repetitive vocabulary cycling)")]
        if wc >= 400 and r["mattr"] < 0.62 else []
    )
    r["sensory_channels"] = [ch_name for ch_name, pat in SENSORY.items() if pat.search(body)]

    grams = {}
    for i in range(len(toks) - 3):
        g = toks[i:i + 4]
        if sum(t in STOPWORDS for t in g) >= 3:
            continue
        key = " ".join(g)
        grams[key] = grams.get(key, 0) + 1
    iss["repeated_phrases"] = [(0, f"x{c}: {g}") for g, c in sorted(grams.items(), key=lambda x: -x[1]) if c >= 3][:10]

    narr = re.sub(r"[\"“][^\"”]*[\"”]", " ", body)
    ly = [w for w in words(narr) if w.lower().endswith("ly") and len(w) > 4 and w.lower() not in LY_OK]
    r["adverb_ly_per_1k"] = round(len(ly) / per_k, 1)
    iss["adverb_heavy"] = (
        [(0, f"{r['adverb_ly_per_1k']} -ly adverbs per 1k words (>15)")]
        if r["adverb_ly_per_1k"] > 15 and wc >= 300 else []
    )

    dlg_words = sum(len(words(m)) for m in re.findall(r"[\"“]([^\"”]*)[\"”]", body))
    r["dialogue_ratio"] = round(dlg_words / max(wc, 1), 2)

    ht = "none" if iss["flat_ending"] else hook_type(paras)
    r["hook_type"] = ht
    r["appeal"] = reader_appeal(paras, wc, r["dialogue_ratio"], walls, iss["flat_ending"], ht, channel, r["sensory_channels"])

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
    excess_dashes = max(0.0, dash_density - DASH_FREE_PER_K) if dash_flagged else 0.0
    score += min(15, excess_dashes * 3)
    score += min(12, len(iss["contrast_framing"]) * 4)
    score += min(8, len(iss["trailing_ing"]) * 4)
    score += min(10, len(iss["filter_words"]) / per_k * 2)
    score += min(8, len(iss["fake_punchy_runs"]) * 4)
    score += min(6, len(iss["text_walls"]) * 2)
    score += 6 if iss["ai_names"] else 0
    score += min(8, len(iss["repeated_phrases"]) * 2)
    score += 4 if iss["adverb_heavy"] else 0
    score += min(8, len(iss["mirrored_sentences"]) * 4)
    score += min(8, len(iss["announced_insight"]) * 4)
    score += min(10, len(iss["emotion_labeling"]) * 3)
    score += min(6, len(iss["dash_sandwich"]) * 3)
    score += min(8, len(iss["metronome_rhythm"]) * 4)
    score += 4 if iss["connector_overuse"] else 0
    score += 4 if iss["tricolon_overuse"] else 0
    score += 5 if iss["low_lexical_diversity"] else 0
    if lens and stdev < 4.5:
        score += 16 * (4.5 - stdev) / 4.5
    r["ai_score"] = int(round(min(100, score)))
    r["ai_verdict"] = "PASS" if r["ai_score"] <= AI_PASS else ("EDIT" if r["ai_score"] <= AI_EDIT else "REWRITE")

    hard_fail = bool(iss["cjk_fullwidth"] or iss["mistranslation_traps"] or iss["prompt_leftover"])
    r["pass"] = r["word_count_status"] == "OK" and r["ai_score"] <= AI_PASS and not hard_fail
    return r


def reader_appeal(paras, wc, dialogue_ratio, walls, flat_ending, ht="none", channel="ML", sensory=None):
    """Heuristic 0-100 reader-appeal score for mobile serial readers (channel-aware ML/FL)."""
    notes, pts = [], {}
    first = " ".join(paras[:2])[:400] if paras else ""
    weak_open = re.search(r"\b(?:woke up|opened (?:his|her|their) eyes|the sun|the sky|it was a (?:beautiful|normal|quiet))\b", first, re.I)
    strong_open = re.search(r"[\"“]|\$|\d|!|\?|\b(?:dead|died|fired|evict|debt|broke|late|blood|betray|divorce|reborn|reject|mate|system)", first, re.I)
    pts["opening"] = 20 if strong_open and not weak_open else (10 if strong_open or not weak_open else 4)
    if pts["opening"] < 20:
        notes.append("Opening: start on conflict, a line of dialogue or a hard number, not waking up / scenery")

    # Unified ending hook check: consistent with hook_type(paras)
    tail = " ".join(" ".join(paras[-3:]).split()[-65:]) if paras else ""
    legacy_end = re.search(r"\b(?:then|suddenly|no one|nobody)\b", tail.strip(), re.I)
    if flat_ending:
        pts["ending"] = 0
        notes.append("Ending: flat summary line; cut it and end on an open threat, reveal or question")
    elif ht != "none" or legacy_end:
        pts["ending"] = 25
    else:
        pts["ending"] = 10
        notes.append("Ending: no clear cliffhanger in the last 60 words")

    payoff_pat = PAYOFF_COMMON + "|" + (PAYOFF_FL if channel == "FL" else PAYOFF_ML)
    hits = len(re.findall(payoff_pat, " ".join(paras), re.I))
    per_k = round(hits / max(wc / 1000, 0.2), 2)
    pts["payoff"] = 20 if per_k >= 3 else (12 if per_k >= 1 else 4)
    if pts["payoff"] < 20:
        notes.append(f"Payoff ({channel}): {per_k:.1f} payoff beats per 1k words; aim for 3+ (reward, reaction, status/emotional flip)")

    pts["dialogue"] = 15 if 0.25 <= dialogue_ratio <= 0.6 else (8 if 0.15 <= dialogue_ratio <= 0.7 else 3)
    if pts["dialogue"] < 15:
        notes.append(f"Dialogue: {dialogue_ratio:.0%} of words; 25-60% keeps mobile readers scrolling")

    avg_para = wc / max(len(paras), 1)
    pts["mobile"] = 20 - min(12, len(walls) * 4) - (8 if avg_para > 45 else 0)
    pts["mobile"] = max(0, pts["mobile"])
    if pts["mobile"] < 20:
        notes.append(f"Mobile: avg paragraph {avg_para:.0f} words; keep most under 40 and split walls")
    if wc >= 800 and sensory is not None and len(sensory) <= 1:
        notes.append("Sensory grounding: add non-visual details (sound, touch, temperature, smell) to avoid flat AI staging")

    total = sum(pts.values())
    grade = "A" if total >= 85 else "B" if total >= 70 else "C" if total >= 55 else "D"
    return {"score": total, "grade": grade, "parts": pts, "payoff_per_1k": per_k, "notes": notes}


def print_report(name, r):
    print(f"\n=== {name} ===")
    print(
        f"Words: {r['word_count']} [{r['word_count_status']}]  |  "
        f"AI score: {r['ai_score']}/100 [{r['ai_verdict']}]  |  Dashes/1k: {r['dash_per_1k']}  |  MATTR: {r['mattr']}"
    )
    print(f"Sentences: {r['sentence_count']}  mean {r['sentence_len_mean']}  stdev {r['sentence_len_stdev']} (<4.5 = too uniform)")
    print(f"Dialogue ratio: {r['dialogue_ratio']:.0%}  |  -ly adverbs/1k: {r['adverb_ly_per_1k']}  |  Hook: {r['hook_type']}")
    ap = r["appeal"]
    print(f"Reader appeal ({r['channel']}): {ap['score']}/100 [{ap['grade']}]  " + "  ".join(f"{k} {v}" for k, v in ap["parts"].items()))
    for n in ap["notes"]:
        print(f"    * {n}")
    for key, hits in r["issues"].items():
        if hits:
            print(f"- {key}: {len(hits)}")
            for ln, what in hits[:8]:
                print(f"    L{ln}: {what}" if ln else f"    {what}")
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


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def find_book_config(path):
    """Look for book_config.json in the path, its parent and grandparent.
    Returns (wc_min, wc_max, config_path, channel) or None.
    """
    start = path if path.is_dir() else path.parent
    for d in (start, start.parent, start.parent.parent):
        c = d / "book_config.json"
        if c.exists():
            try:
                cfg = json.loads(c.read_text(encoding="utf-8"))
                lo, hi = cfg.get("words_per_chapter", [WC_MIN, WC_MAX])
                ch = str(cfg.get("channel", "ML")).upper()
                return int(lo), int(hi), c, ch
            except (ValueError, TypeError):
                return None
    return None


def volume_report(results):
    """Cross-chapter view: trends, length spread, repeated hook types."""
    names = list(results)
    rows = [results[n] for n in names]
    print("\n" + "=" * 60)
    print("VOLUME REPORT")
    print(f"{'chapter':<28}{'words':>7}{'AI':>5}{'appeal':>8}  hook")
    for n, r in zip(names, rows):
        print(f"{Path(n).name[:27]:<28}{r['word_count']:>7}{r['ai_score']:>5}{r['appeal']['score']:>8}  {r['hook_type']}")
    wcs = [r["word_count"] for r in rows]
    notes = []
    if len(wcs) > 2:
        mean = statistics.mean(wcs)
        cv = statistics.pstdev(wcs) / mean if mean else 0
        if cv > 0.25:
            notes.append(f"Chapter length swings a lot (CV {cv:.0%}); keep chapters near the same length")
    for i in range(len(rows) - 2):
        t = rows[i]["hook_type"]
        if t != "none" and t == rows[i + 1]["hook_type"] == rows[i + 2]["hook_type"]:
            notes.append(f"Same hook type '{t}' 3 chapters in a row from {Path(names[i]).name}; rotate hook types")
            break
    for key, label, worse in (("ai_score", "AI score", 1), ("appeal", "Reader appeal", -1)):
        vals = [r[key]["score"] if key == "appeal" else r[key] for r in rows]
        if len(vals) >= 4:
            half = len(vals) // 2
            a, b = statistics.mean(vals[:half]), statistics.mean(vals[half:])
            if (b - a) * worse >= 8:
                notes.append(f"{label} trending worse: {a:.0f} -> {b:.0f} (first vs second half)")
    no_hook = [Path(n).name for n, r in zip(names, rows) if r["hook_type"] == "none"]
    if no_hook:
        notes.append(f"No clear chapter-end hook ({len(no_hook)}): {', '.join(no_hook[:8])}")
    for n in notes or ["No cross-chapter problems found"]:
        print(f"  * {n}")


def main():
    ap = argparse.ArgumentParser(description="Webnovel v3.0 QA checker")
    ap.add_argument("path", type=Path, help="chapter file or directory")
    ap.add_argument("--glossary", type=Path, help="glossary.json or markdown glossary (e.g. 设定/术语表.md)")
    ap.add_argument("--channel", choices=["ml", "fl", "ML", "FL"], default=None, help="channel override (ML or FL)")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any file fails")
    a = ap.parse_args()

    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    if a.path.is_dir():
        files = sorted(
            (p for p in a.path.glob("*")
             if p.is_file() and p.suffix in (".md", ".txt") and not p.name.startswith("_")),
            key=natural_key,
        )
    else:
        files = [a.path]

    exact_terms, banned_terms = ([], [])
    if a.glossary:
        if not a.glossary.exists():
            print(f"Glossary not found: {a.glossary}", file=sys.stderr)
            return 2
        exact_terms, banned_terms = load_glossary(a.glossary)

    cfg = find_book_config(a.path)
    wc_range = cfg[:2] if cfg else None
    channel = (a.channel or (cfg[3] if cfg else "ML")).upper()
    if cfg and not a.json:
        print(f"Using word range {cfg[0]}-{cfg[1]} (channel {channel}) from {cfg[2]}")

    results = {}
    for f in files:
        results[str(f)] = check(f.read_text(encoding="utf-8"), exact_terms, banned_terms, wc_range, channel)

    total_wc = sum(r["word_count"] for r in results.values())
    if a.json:
        print(json.dumps({"total_words": total_wc, "channel": channel, "chapters": results}, ensure_ascii=False, indent=2))
    else:
        for name, r in results.items():
            print_report(name, r)
        if len(files) > 1:
            print("\n" + "=" * 60)
            print(milestone_note(total_wc, len(files)))
            volume_report(results)
    if a.strict and not all(r["pass"] for r in results.values()):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
