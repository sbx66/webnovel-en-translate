#!/usr/bin/env python3
"""Webnovel QA checker for English chapters.

Usage:
  python3 scripts/qa_check.py chapter.md
  python3 scripts/qa_check.py chapters/ --glossary 设定/术语表.md --channel ml
  python3 scripts/qa_check.py chapters/ --glossary glossary.json --json
  python3 scripts/qa_check.py chapter.md --strict   # exit 1 if any chapter fails

Checks: word count (floor 1,200, aim 1,500-2,000) + cumulative milestone tracker, CJK / full-width
residue, dash density (>3 per 1k words), AI buzzwords, contrast framing,
trailing -ing clauses, literal mistranslation traps, sentence-length stdev,
fake-punchy narration fragment runs (excluding dialogue), filter words, text walls,
colon-dialogue, punctuation outside quotes, 3+ untagged dialogue paragraphs,
he/she mixing in short paragraphs, custom glossary (.json or .md banned terms),
volume report across a directory (trends, length spread, repeated hook types),
book_config.json word range & channel (ML/FL), mirrored sentences, announced insight,
emotion labeling, dash sandwiches, metronome rhythm, connector-led sentences,
tricolon overuse, AI-overused names, flat chapter endings, repeated 4-word phrases,
-ly adverb density, dialogue ratio, MATTR lexical diversity, body reactions and
smells standing in for feelings, narration that explains its own theme, dialogue that
recites the setting or keeps using names, unified chapter-end hook classifier,
channel-aware 0-100 reader-appeal score, leftover prompt/assistant text (hard fail).
"""

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

WC_MIN, WC_MAX = 1200, 2000  # a finished chapter below the first number fails; above the second it gets a remark
WC_IDEAL = (1500, 2000)      # what a new chapter aims for: ideal by WebNovel's own guide, and one chapter a day then covers MGS
AI_PASS, AI_EDIT = 25, 35
DASH_FREE_PER_K = 3.0  # <= 3 dashes per 1,000 words allowed without penalty
DASH_MIN_COUNT = 3     # never flag fewer than 3 dashes (short texts inflate density)

REPEAT_FAIL = 0.10     # 10%+ of the chapter in word-for-word repetition is a hard fail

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
AI_NAMES = r"\b(?:Elara|Lyra|Maren|Calder|Voss|Holloway|Hale|Pell|Okafor|Ironhaven|Ravensmoor|Ravensbridge|Northern Reaches)\b"
# Assistant text pasted with the chapter. Openers count only at the start of a line; the phrases
# count only outside quotes and [panels], so a waiter may say "Certainly!" and an AI character may talk.
LEFTOVER_LINE = (
    r"^[ \t>*_]*(?:(?:certainly|sure|of course|absolutely)[!,.]\s+(?:here|below|i(?:'|’)?(?:ll|ve)?\b|let me)[^\n]{0,60}|"
    r"here(?:'s|’s| is) (?:the|your) (?:next |full |revised |translated |rewritten )*(?:chapter|translation|draft)\b|"
    r"\W{0,2}word count\W{0,3}:)"
)
LEFTOVER_PHRASE = r"\b(?:as an AI\b|as a (?:large )?language model|I cannot fulfill|I can(?:'|’)t assist with)"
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
    r"\b\d[\d,]*\s+integrals?\b|\b(?:earn(?:ed)?|gain(?:ed)?|spen[dt]|deduct(?:ed)?|redeem(?:ed)?|exchange(?:d)?)\s+(?:\w+\s+){0,2}integrals?\b(?!\s+(?:part|role|to|piece|component|member))": "积分 -> Points",
    r"\bcopy\s+(?:dungeon|boss|instance)\b": "副本 -> Dungeon / Instance",
    r"\bkrypton gold\b": "氪金 -> Top-up / Pay-to-Win",
    r"\bexplode rate\b": "爆率 -> Drop Rate",
    r"\bbrush new\b": "刷新 -> Refresh / Respawn",
}
_HOST_VERB = (r"(?:has|have|is|will|must|may|can|cannot|gains?|gained|receives?|received|earns?|earned|obtains?|obtained|"
              r"please|does|level|status|attributes?|points)")
# Inside a [system panel] or beside the system itself, "host" is a literal 宿主
TRAPS[rf"\[(?:[^\]\n]*[\s:!.,])?host(?:'s|’s)?[,:]?\s+{_HOST_VERB}\b[^\]\n]*\]"] = "宿主 -> use the name or 'you'"
TRAPS[r"\b(?:congratulations(?: to)?,? (?:the )?host|dear host|bound to (?:the|its|a) (?:new )?host)\b"] = "宿主 -> use the name or 'you'"
# Ambiguous: often a literal translation, but also ordinary English ("cleared the copy from his desk"). Shown for review only.
MAYBE_TRAPS = {
    r"\b(?:enter(?:s|ed|ing)?|clear(?:s|ed|ing)?|raid(?:s|ed|ing)?)\s+(?:the\s+|a\s+|this\s+)?copy\b(?!\s+(?:dungeon|boss|instance)\b)|\bcopy clear\b": "副本 -> Dungeon / Instance",
    r"\bworkdesk\b": "工作台 -> Crafting Bench",
    r"\breturn cash\b": "返现 -> Cashback / Rebate",
    r"\bgolden finger\b": "金手指 -> Cheat",
}
# Ambiguous: 宿主 mistranslation, or simply a party host. Shown for review, never an automatic fail.
AMBIGUOUS_HOST = r"\bthe host\b(?!\s+(?:of|family|city|country|nation|club|team|said|smiled|nodded))"
# Ordinary closing beats: the scene is over, so money or a stray "wrong" nearby is not a hook
CALM_ENDING = (
    r"\b(?:went (?:home|to (?:bed|sleep))|fell asleep|drifted off|slept (?:well|soundly|like)|called it a (?:day|night)|"
    r"turned (?:off|out) the lights?|the day was over|all was well|everything was (?:fine|okay|all right)|"
    r"(?:was|felt) (?:(?:actually|quite|very|finally|perfectly|really|simply) )*(?:content|satisfied|happy|relieved|at peace))\b"
)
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
# Things that happen between people. Titles and set dressing (alpha, luna, mate, contract, heiress) are not payoffs:
# a werewolf book says "Alpha" on every page.
PAYOFF_FL = (
    r"\b(?:reject(?:s|ed)?|divorced|divorce papers|signed the papers|unclasped|took off (?:her|the|my) ring|walked out|"
    r"on (?:his|her) knees|begged|begging|froze|jealous\w*|kissed|confess(?:ed|ion)|proposed|chose (?:her|him|me)|"
    r"never (?:come|came|coming) back|too late|(?:stepped|stood|moved) (?:in front of|between)|shielded (?:her|me)|"
    r"defended (?:her|me)|believed (?:her|me)|claimed (?:her|me)|marked (?:her|me)|turned (?:him|her) down|"
    r"she'?s (?:with me|my (?:wife|mate|fianc[ée]e))|i'?m (?:pregnant|leaving you|not your))\b"
)
# Stock lines about the hero that every romance serial already has. One is genre, a handful reads as machine-made.
_HE = r"(?:his|her|my)"
FL_STOCK = (
    rf"\b{_HE} (?:eyes|gaze) (?:darkened|blazed|smou?ldered|flashed|glinted|turned (?:cold|icy|dark)|went (?:cold|dark))\b|"
    r"\b(?:obsidian|onyx|sapphire|emerald|smou?ldering|chiseled|sculpted|piercing) (?:[a-z]+ )?(?:eyes|gaze|jaw|jawline|features|face)\b|"
    r"\bsmirk(?:s|ed|ing)?\b|\bchuckled darkly\b|\bdark chuckle\b|\b(?:husky|velvety|gravelly) voice\b|\blow growl\b|"
    r"\b(?:sparks|electricity|a jolt|tingles) (?:[a-z]+ )?(?:shot|ran|raced|flew|crackled|danced|spread)\b|"
    r"\btucked (?:a|the) (?:[a-z]+ )?strand\b|\btowered over (?:her|me)\b|\blike a predator\b|\btime (?:seemed to )?(?:stopped|stop|stood still)\b|"
    r"\b(?:masculine|intoxicating|commanding|domineering|icy) (?:scent|presence|aura)\b"
)
# Two things female-lead readers write angry reviews about. A script cannot judge either, so it only points.
FL_FORGIVE = r"\b(?:she|I)(?: had|'d)?(?: already| finally)? forg(?:ave|iven) him\b|\bI forgive you\b"
FL_FORCE = (
    r"\bignor(?:ed|ing) (?:her|my) (?:protests?|struggles?|pleas?|refusal)\b|\bdespite (?:her|my) (?:protests?|struggles?|resistance)\b|"
    r"\b(?:she|I) (?:tried|struggled) to (?:pull|push|break|wriggle) (?:him |his hands? )?(?:away|free|off)\b|"
    r"\bforced (?:a kiss|himself on|(?:his )?(?:lips|mouth|tongue))\b|\bpinned (?:her|me) (?:down|to|against)\b"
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
# Habits of a rejected 24-chapter book that no older check saw. Limits sit at what about 95% of 105 chapters of six well-known
# translated web novels stay under: they flag a habit, not one use of it.
# name: (pattern in narration, per 1,000 words, at least this often, what to do)
HABITS = {
    "imagined comparisons": (r"\blike (?:he|she|it|they|I|you|we|somebody|someone|something|(?:a|an|the) \w+(?: \w+)?(?: who| that)?|people)\s(?:\w+ ){0,3}?"
                             r"(?:was|were|had|might|would|could|did|owed|got)\b|\bthe way (?:you|people|somebody|someone|a \w+) ", 1.0, 2,
                             "keep the best one, say the others plainly"),
    "looked at": (r"\b(?:look(?:ed|s)?|star(?:ed|es)|glanc(?:ed|es)) (?:(?:back|down|up|over) )?at\b", 3.8, 5, "cut the look; go to what is seen, said or done"),
    "Not X. fragments": (r"(?:^|(?<=[.!?] ))Not [^.!?\n]{2,50}[.!?]", 0.5, 2, "say what it is"),
    "silence as a reaction": (r"\b(?:didn't|did not|doesn't) (?:say|answer|look|move|ask|turn|touch|sit|smile|laugh|blink|stop|reach|take|wait|argue|explain|finish)\b|\bsaid nothing\b", 1.3, 3, "let the person do or say something only they would"),
    "the room freezes or explodes": (r"\b(?:room|hall|hallway|crowd|auditorium|classroom|office|car|table|place|floor|lobby|kitchen|line|store|diner|dorm|everyone|everybody|nobody|no one|the whole \w+)\b"
                                     r"[^.!?\n\"]{0,25}\b(?:went|fell|was|were|got|had gone|turned)\s+(?:\w+ )?(?:quiet|silent|still)\b|\b(?:exploded|erupted|blew up|went wild)\b|"
                                     r"\b(?:nobody|no one) (?:spoke|moved|breathed|said (?:a word|anything))\b|\b(?:froze|frozen|went (?:very |completely |perfectly )?(?:still|rigid|pale|white|blank))\b|"
                                     r"\bstopped (?:dead|mid-\w+)\b", 1.0, 2, "one named person does one particular thing"),
    "for a long moment": (r"\bfor (?:a|one|two|three|several)\s+(?:\w+ )?(?:long )?(?:seconds?|moment|beat|while|time|minute)\b", 1.9, 3, "cut the pause or fill it with what happens"),
    "his voice was low": (r"\bvoice (?:was |went |dropped |came out )?(?:\w+ )?(?:low|quiet|soft|flat|even|level|barely|cracked|shaking|hoarse)\b|\b(?:his|her|my|their) voice (?:dropped|shook|trembled|cracked)\b",
                          0.9, 2, "let the words carry the tone"),
    # Four manuscripts by one author (87 chapters) used the next five 5 to 25 times as often as those 105 chapters
    "small business with objects": (r"\b(?:folded|unfolded|refolded|tapped|slid|tucked|smoothed|straightened|wiped|flipped|nudged|unscrewed|capped|uncapped|peeled) (?:\w+ )?"
                                    r"(?:it|them|this|that|the|his|her|my|a|an|one|both|two|each)\b|\b(?:set|put|laid) (?:it|them|(?:the|his|her|my) \w+) (?:back )?(?:down|aside)\b|"
                                    r"\bturned (?:it|them|the \w+) over\b", 1.2, 3, "cut it unless the thing changes what happens next"),
    "fingers and thumbs": (r"\b(?:thumbs?|fingers?|fingertips?|knuckles?|(?:both|two) hands)\b", 2.0, 4, "leave the hands alone; say what the person wants or does"),
    "stopped or paused": (r"\b(?:stopped|paused)\b(?! (?:\w+ )?(?:him|her|it|them|me|us)\b)", 1.5, 3, "cut the pause and go on"),
    "somebody, nobody": (r"\b(?:somebody|nobody)\b", 1.5, 3, "say who, or leave the bystanders out"),
    "exact small numbers": (r"\b(?:eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|(?:twenty|thirty|forty|fifty)-\w+|forty)\b", 1.8, 4,
                            "keep the ones the story needs; for the rest say a few, or nothing"),
}
CHOPPED = (33, 30)  # percent of narration sentences with five words or fewer; at least this many. No chapter of the 105 is above 31
PUNCH = (22, 4)     # percent of longer narration paragraphs that close on a line of five words or fewer; at least this many
EMOTION_LABEL = (
    r"\b(?:a mix(?:ture)? of [a-z]+ and [a-z]+|mixed emotions|complex emotions|complicated feelings|"
    r"(?:felt|feeling) both [a-z]+ and [a-z]+|a (?:flicker|hint|glint|flash|trace) of [a-z]+ (?:in|crossed|flashed)|"
    r"a wave of [a-z]+ (?:washed|swept|crashed)|the air (?:was )?(?:thick|heavy) with [a-z]+|"
    r"emotions? (?:swirled|churned|warred)|couldn'?t help but feel)\b"
)
# Stock body reactions, smells and spelled-out themes. In a 2026 comparison of about 61,600 stories (StoryScope,
# arXiv 2604.03136) AI fiction used body sensations for feelings in 81% of stories against 38% for people, smells in
# 82% against 57%, and had the narrator explain the theme in 77% against 52%. One is fine; a habit is the problem.
_BODY = r"(?:chest|throat|stomach|gut|jaw|breath|pulse|heart|shoulders|lungs|belly|spine|skin|knees)"
BODY_REACTION = (
    r"\b(?:his|her|my|their|your|[A-Z][a-z]+'s) " + _BODY + r" (?:[a-z]+ )?(?:tighten|clench|hitch|dropp?|churn|twist|knot|hammer|pound|"
    r"rac(?:e|ing)|skipp|caught|catch|sank|sink|tens(?:e|ing)|stutter|lurch|flutter|crawl|prickl|buckl|ach(?:e|ing)|thud|seiz|constrict|squeez|flipp)\w*|"
    r"\b(?:knot|lump|weight|chill|shiver|pit) (?:[a-z]+ )?(?:form|settl|ran|run|crept|creep|lodg|rose|coil)\w* (?:in|down|up|through|on|at)\b|"
    r"\blet out (?:a|the) (?:[a-z]+ )?breath\b|\bbreath (?:he|she|I|they) (?:hadn'?t|didn'?t)\b|\bblood (?:ran|went|turned) cold\b|"
    r"\bknuckles (?:went |turned |were |gone )?whit\w+|\bswallowed hard\b|\bcold sweat\b"
)
SMELL = r"\b(?:smell\w*|scent\w*|reek\w*|stench|stink\w*|stank|odou?rs?|aromas?|whiff)\b"
THEME_LINE = (
    r"\b(?:(?:maybe|perhaps) (?:that|this) was (?:the point|what|why|all|enough)|that was the thing about|"
    r"(?:it|this|that) (?:was|had) never (?:been )?(?:really |just |only )?about\b|some things (?:were|are|couldn'?t|can'?t|don'?t)\b|"
    r"(?:he|she|I|they) (?:had )?(?:finally |slowly |only now )?(?:learned|understood|realized) (?:then |now )?that (?:[a-z]+ ){0,3}"
    r"(?:power|love|trust|money|family|strength|kindness|life|people|courage|freedom|revenge)\b|"
    r"and (?:somehow,? |for now,? )?that was enough)"
)
EXPOSITION = (r"\b(?:as (?:you|we) (?:all )?(?:already )?know|as you(?:'re| are) (?:well |all )?aware|you know as well as I do that|"
              r"let me remind you|I don'?t (?:have|need) to tell you that)\b")
CONNECTOR_START = (
    r"(?:^|(?<=[.!?]\s))(?:Then|Immediately|Subsequently|Afterwards|Following that|At the same time|Meanwhile|"
    r"However|Thus|Therefore|Consequently|Moreover|Furthermore|Next|Soon after|Without hesitation),"
)
# Three matched adjectives / abstractions. Lists of things (rice, beans, and pork) are ordinary English,
# so a match needs a linking verb in front or an abstract / adjectival ending on two of the three words.
_ABSTRACT = r"[A-Za-z]{2,}(?:ness|tion|sion|ity|ment|ance|ence|ful|less|ous|ive|able|ible|al|ic|ing|ed|ly|age|ty)"
TRICOLON = (
    r"\b(?:(?:was|were|is|are|be|been|felt|looked|seemed|sounded|became|grew)\s+(?:so |all |both )?[a-z]{3,}, [a-z]{3,},? and [a-z]{3,}"
    + rf"|{_ABSTRACT}, {_ABSTRACT},? and [A-Za-z]{{3,}}|{_ABSTRACT}, [A-Za-z]{{3,}},? and {_ABSTRACT}"
    + rf"|[A-Za-z]{{3,}}, {_ABSTRACT},? and {_ABSTRACT})\b"
)
UPPER, LOWER = "A-ZÀ-ÖØ-Þ", "a-zß-öø-ÿ"  # letters for names: José, Élodie, Zoë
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


def needs_blank_lines(text):
    """True when a draft puts one paragraph per line with no blank lines between them.

    Hard-wrapped prose also has single newlines, but its lines rarely stop at the end of a sentence.
    """
    body = re.sub(r"^#.*$", "", text, flags=re.M)
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    chunks = [c for c in re.split(r"\n\s*\n", body) if c.strip()]
    if len(lines) < 6 or len(chunks) * 4 > len(lines):
        return False
    return sum(bool(re.search(r"[.!?…:—\]*\"”'’)]$", ln)) for ln in lines) >= 0.8 * len(lines)


def normalize_paragraphs(text):
    """Put a blank line between paragraphs when the draft has none; otherwise return the text unchanged."""
    if not needs_blank_lines(text):
        return text
    return "\n\n".join(ln.strip() for ln in text.splitlines() if ln.strip()) + "\n"


def split_paragraphs(text):
    text = re.sub(r"^#.*$", "\n", normalize_paragraphs(text), flags=re.M)
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def host_allowed(path):
    """True when the project's glossary maps 宿主 to Host, i.e. the author uses it in panels on purpose."""
    if not path or not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        g = json.loads(text)
        return isinstance(g, dict) and str(g.get("宿主", "")).strip().lower() in ("host", "the host")
    return bool(re.search(r"^\|\s*[*`]*宿主[^|]*\|\s*[*`]*(?:the )?Host\b", text, re.M | re.I))


def parse_word_target(outline):
    """Read an English word target from a chapter outline: '1,500–1,900 英文词', '约 2,000 英文词', 'Word target: 1500-1900'.

    Chinese character targets such as '8000 字' describe a Chinese draft and are ignored.
    """
    m = re.search(r"(?:字数目标|目标字数|word (?:target|count|range))\W{0,6}(?:约|about|~)?\s*(\d[\d,]*)\s*(?:(?:[–—~-]|至|到|to)\s*(\d[\d,]*))?"
                  r"\s*(英文词|个?英文单词|词|words?\b|w\b)?", outline or "", re.I)
    if not m or not (m.group(3) or re.match(r"word", m.group(0), re.I)):
        return None
    lo = int(m.group(1).replace(",", ""))
    if m.group(2):
        hi = int(m.group(2).replace(",", ""))
        return (min(lo, hi), max(lo, hi))
    return (round(lo * 0.8), round(lo * 1.2))


def split_sentences(text):
    body = re.sub(r"^#.*$", "", text, flags=re.M)
    parts = re.split(r"(?<=[.!?])[\"”']?\s+", body)
    return [s.strip() for s in parts if re.search(r"[A-Za-z]", s)]


def straight(text):
    """Curly apostrophes as straight ones, so a rule for "wasn't" also sees "wasn’t". The length never changes."""
    return text.replace("’", "'").replace("‘", "'")


def words(s):
    return re.findall(rf"[{UPPER}{LOWER}0-9][{UPPER}{LOWER}0-9'-]*", straight(s))


def line_of(text, idx):
    return text.count("\n", 0, idx) + 1


def find_all(pattern, text, flags=re.I):
    return [(line_of(text, m.start()), m.group(0)) for m in re.finditer(pattern, text, flags)]


def mask_quotes(text):
    """Blank out quoted speech and [panels], keeping every offset and newline."""
    return re.sub(r"[\"“][^\"”\n]*[\"”]|\[[^\]\n]*\]", lambda m: " " * len(m.group(0)), text)


def sentence_spans(text):
    """Yield (sentence, offset, is_dialogue); every sentence inside a multi-sentence quote is dialogue."""
    masked = mask_quotes(text)
    pos, out = 0, []
    for s in split_sentences(text):
        at = text.find(s, pos)
        if at < 0:
            at = pos
        pos = at + len(s)
        first = re.search(r"[A-Za-z]", s)
        k = at + (first.start() if first else 0)
        out.append((s, at, is_dialogue_sentence(s) or (k < len(masked) and masked[k] == " ")))
    return out


def repeated_passages(paras):
    """Return (share of 8-word runs that already appeared, [(count, paragraph preview)]). Panels are exempt.

    Runs, not whole paragraphs, so a pasted passage with a name or number swapped still counts.
    """
    seen, runs, total, dup = {}, set(), 0, 0
    toks_all = [w.lower() for p in paras for w in words(mask_panels(p))]
    for i in range(len(toks_all) - 7):
        g = tuple(toks_all[i:i + 8])
        total += 1
        dup += g in runs
        runs.add(g)
    for p in paras:
        toks = [w.lower() for w in words(p)]
        if len(toks) < 8 or p.startswith("["):
            continue
        key = " ".join(toks)
        if key in seen:
            seen[key][0] += 1
        else:
            seen[key] = [1, p[:60]]
    hits = [(c, prev) for c, prev in seen.values() if c > 1]
    return round(dup / total, 2) if total >= 100 else 0.0, sorted(hits, key=lambda x: -x[0])


DUP_CHAPTER = 0.30  # share of 8-word runs a chapter may share with an earlier one


def duplicate_chapters(named_texts, threshold=DUP_CHAPTER):
    """Find chapters that reuse an earlier chapter's prose. named_texts: [(name, text)] in reading order."""
    seen, out = {}, []
    for name, text in named_texts:
        toks = [w.lower() for w in words(mask_panels(re.sub(r"^#.*$", "", text, flags=re.M)))]
        runs = {tuple(toks[i:i + 8]) for i in range(len(toks) - 7)}
        if len(runs) >= 30:
            shared = {}
            for g in runs:
                for other in seen.get(g, ()):
                    shared[other] = shared.get(other, 0) + 1
            if shared:
                other, n = max(shared.items(), key=lambda kv: kv[1])
                if n / len(runs) >= threshold:
                    out.append({"file": name, "same_as": other, "overlap": round(n / len(runs), 2)})
        for g in runs:
            seen.setdefault(g, []).append(name)
    return out


def said(text):
    """Every quoted line with its offset."""
    return [(m.start(1), m.group(1)) for m in re.finditer(r"[\"“]([^\"”\n]+)[\"”]", text)]


def names_as_address(text):
    """Lines where a speaker calls the other person by name. People who are already talking rarely do."""
    known = set(re.findall(rf"(?<=[{LOWER},;] )([{UPPER}][{LOWER}]{{2,}})\b", mask_quotes(text)))
    return [(line_of(text, at), m.group(1)) for at, q in said(text)
            for m in re.finditer(rf"(?:^|, )([{UPPER}][{LOWER}]{{2,}})(?=[,.!?]|$)", q) if m.group(1) in known]


def overused_phrases(texts, sizes=(3, 4, 5), min_chapters=3, min_total=4, limit=12):
    """Phrases that keep coming back from chapter to chapter. texts: [(number, text)], usually the last five or six.

    Returns [(phrase, total uses, chapters)]. A single chapter never shows this habit; a reader who binges does see it.
    """
    small = STOPWORDS | {"my", "me", "him", "them", "its", "our", "your"}
    whole = mask_panels("\n".join(t for _, t in texts))  # words written small somewhere are no names
    lower, upper = set(re.findall(r"\b[a-z]+\b", whole)), {w.lower() for w in re.findall(r"(?<=[a-z,] )[A-Z][a-z]+\b", whole)}
    names = upper - lower
    seen = {}
    for n, text in texts:
        for s in split_sentences(mask_panels(text)):
            t = [w.lower().replace("’", "'") for w in words(s)]
            for k in sizes:
                for i in range(len(t) - k + 1):
                    g = tuple(t[i:i + k])
                    if sum(w in small for w in g) >= k - 1 or any(c.isdigit() for w in g for c in w) or any(re.sub(r"'s$", "", w) in names for w in g):
                        continue
                    seen.setdefault(g, {})[n] = seen.get(g, {}).get(n, 0) + 1
    hits = [(" ".join(g), sum(d.values()), sorted(d)) for g, d in seen.items() if len(d) >= min_chapters and sum(d.values()) >= min_total]
    out = []
    for h in sorted(hits, key=lambda h: (-h[1], -len(h[0]))):
        if not any(f" {h[0]} " in f" {o[0]} " or f" {o[0]} " in f" {h[0]} " for o in out):
            longer = [x for x in hits if f" {h[0]} " in f" {x[0]} " and x[1] >= 0.8 * h[1]]
            out.append(max(longer, key=lambda x: len(x[0])) if longer else h)
    return out[:limit]


def mask_panels(text):
    return re.sub(r"\[[^\]\n]*\]", " ", text)


def is_dialogue_sentence(s: str) -> bool:
    st = s.strip()
    return st.startswith(('"', "“", "'", "‘", "[")) or st.endswith(('"', "”", "]"))


# Hook Classifier: aligned with reader_appeal ending check & restrained modern serial hooks
_WHOM = r"(?:him|her|them|me|us|you)"
_LURKER = r"(?:someone|somebody|something|voice|footsteps?|steps|shadow|figure|hand|breath\w*|growl\w*|laugh\w*|whisper\w*|click\w*|creak\w*)"
# Everyday uses of the danger words, taken out before the ending is classified
HARMLESS = (r"\b(?:nothing|anything|not|never|[a-z]+n't)\b[^.!?]{0,20}\bwrong\b|\bblood (?:drive|pressure|test|type|sugar|bank|orange)\w*|"
            r"\bdead (?:tired|end|serious|weight|battery)\b|\bkill(?:ed|ing)? (?:time|the (?:lights?|engine|mood))\b|\bglue gun\b|\bbutter knife\b")
HOOK_TYPES = [
    ("system", r"\[[^\]]+\]\s*$|\b\d{1,2}:\d{2}:\d{2}\W*$"),
    ("question", r"\?[\"”']?\s*$|\bwho are you\b"),
    ("danger", rf"\b(?:blood|dead|kill\w*|gun|knife|scream\w*|attack\w*|{_LURKER} [^.!?]{{0,40}}\bbehind {_WHOM}|behind {_WHOM},? [^.!?]{{0,20}}\b{_LURKER}|"
               r"vanished|impossible|wrong|trap|siren\w*|arrest\w*|evict\w*|deactivat\w*|banned)\b"),
    ("reveal", r"\b(?:it was (?:him|her)|the truth|secret|recogni[sz]ed|identity|"
               r"on the back|handwriting|found our|meant one (?:guy|man|woman|person)|"
               r"owes me|apology,? in writing|screenshotted|hit send)\b"),
    ("arrival", r"\b(?:phone (?:rang|buzzed|vibrated)|let it ring|swiped to answer|knock(?:ed|ing)?|"
                r"door(?:bell)? (?:rang|opened|creaked)|typed:|on my way|footsteps)\b"),
    ("emotion", r"\b(?:kiss(?:ed)?|in tears|heart (?:stopped|dropped|sank|skipped|pounded)|i love you|marry me|pregnant|betray(?:ed)?|divorce|reject(?:ed)?|accepted)\b"),
]


def hook_type(paras):
    """Classify the chapter-end hook across the final 60 words / final 3 short paragraphs.

    'none' means the scene visibly closes; 'unclear' means a script cannot tell and someone should read the ending.
    """
    if not paras:
        return "none"
    paras = [re.sub(HARMLESS, " ", straight(p), flags=re.I) for p in paras[-3:]]
    tail = " ".join(" ".join(paras[-3:]).split()[-65:]).strip()
    closing = paras[-1].strip()
    final = (split_sentences(closing) or [""])[-1]
    if (re.search(CALM_ENDING, final, re.I) and not re.search(r"[?!\]][\"”']?\s*$", final)
            and not any(re.search(pat, final, re.I) for _, pat in HOOK_TYPES)):
        return "none"
    # A panel followed only by a beat of reaction ("[Reward: ...]" / "...") still ends on the panel
    for k in (2, 3):
        if len(paras) >= k and re.fullmatch(r"\[[^\]]+\]", paras[-k].strip()) and len(words(" ".join(paras[-k + 1:]))) <= 6:
            return "system"
    for name, pat in HOOK_TYPES[:2]:  # a system panel or a question at the very end is the clearest signal
        if re.search(pat, tail, re.I):
            return name
    # A large figure closing one of the last lines: "in letters as big as the screen allowed: $50,000."
    for s in [x for p in paras[-3:] for x in split_sentences(p)]:
        if (re.search(r"\$\s?(?:\d{1,3}(?:,\d{3})+|\d{4,})(?:\.\d\d)?[.!]?[\"”*\]]*$", s)
                and not re.search(r"\b(?:paid|pays?|spent|cost|bought|owed?)\b", s, re.I)):
            return "reveal"
    for name, pat in HOOK_TYPES:
        if re.search(pat, tail, re.I):
            return name
    # Money is a hook only when the very last sentence reveals it and nobody is simply paying a bill
    if re.search(r"\$\s?\d", final) and not re.search(r"\b(?:paid|pays?|spent|cost|bought|tipped|handed)\b", final, re.I):
        return "reveal"
    # Restrained proper-name / sharp punchline drop on final short paragraph (e.g. "Dale Mercer.")
    last_p = paras[-1].strip()
    last_words = words(last_p)
    if 1 <= len(last_words) <= 5 and re.match(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\.?$", last_p):
        return "reveal"
    # No keyword matched. Quiet hooks ("Omar: what key") are real, so leave the call to a reader
    return "unclear"


def unit(habit):
    return "" if habit in HABITS else "%"


def limit_of(habit):
    return HABITS[habit][1] if habit in HABITS else (PUNCH if habit.startswith("punch") else CHOPPED)[0]


def fix_of(habit):
    return HABITS[habit][3] if habit in HABITS else ("cut the closing line where the paragraph has already said it" if habit.startswith("punch")
                                                     else "join them: most sentences run 8 to 20 words")


def habit_rates(text):
    """{habit: (count, rate, over the limit, hits)}: per 1,000 words; percent for punchline paragraphs and chopped sentences."""
    text = straight(text)
    n, narration, out = max(1, len(words(text))), mask_quotes(text), {}
    for name, (pattern, limit, least, _fix) in HABITS.items():
        hits = find_all(pattern, narration, re.M if name.startswith("Not") else re.I | re.M)
        rate = 1000 * len(hits) / n
        out[name] = (len(hits), round(rate, 1), len(hits) >= least and rate > limit, hits)
    long_ones, hits = 0, []
    for p in split_paragraphs(text):
        s = [x for x in split_sentences(p) if words(x)]
        if '"' in p or p.startswith(("[", "#", "【")) or len(s) < 3:
            continue
        long_ones += 1
        if len(words(s[-1])) <= 5:
            hits.append((line_of(text, text.find(p)), s[-1].strip()))
    share = 100 * len(hits) / long_ones if long_ones else 0
    out["punchline paragraphs"] = (len(hits), round(share), len(hits) >= PUNCH[1] and share > PUNCH[0], hits)
    plain = [(at, s) for s, at, talk in sentence_spans(text) if not talk and words(s)]
    hits = [(line_of(text, at), s.strip()) for at, s in plain if len(words(s)) <= 5]
    share = 100 * len(hits) / len(plain) if plain else 0
    out["chopped sentences"] = (len(hits), round(share), len(hits) >= CHOPPED[1] and share > CHOPPED[0], hits)
    return out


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


def check(text, exact_terms=None, banned_terms=None, wc_range=None, channel="ML", allow_host=False):
    wc_min, wc_max = wc_range or (WC_MIN, WC_MAX)
    channel = (channel or "ML").upper()
    text = straight(text)
    exact_terms, banned_terms = ([straight(t) for t in terms or []] for terms in (exact_terms, banned_terms))
    r = {"issues": {}, "channel": channel}
    body = re.sub(r"^#.*$", "", text, flags=re.M)
    wc = len(words(body))
    r["word_count"] = wc
    r["word_count_status"] = "OK" if wc_min <= wc <= wc_max else ("SHORT" if wc < wc_min else "LONG")
    r["word_target"] = [wc_min, wc_max]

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
    iss["prompt_leftover"] = sorted(
        [(ln, m.strip()) for ln, m in find_all(LEFTOVER_LINE, text, re.I | re.M)] + find_all(LEFTOVER_PHRASE, mask_quotes(text)))

    traps = []
    for p, hint in TRAPS.items():
        if allow_host and "宿主" in hint:
            continue
        for ln, m in find_all(p, text):
            traps.append((ln, f"{m} ({hint})"))
    iss["mistranslation_traps"] = traps
    iss["check_terms"] = [(ln, f"{m} (if this is {hint})") for p, hint in MAYBE_TRAPS.items() for ln, m in find_all(p, text)]
    iss["check_host"] = [(ln, f"{m}: if this is 宿主, use the name or 'you'") for ln, m in find_all(AMBIGUOUS_HOST, text)] if not allow_host else []

    narration = mask_quotes(text)
    body_hits = find_all(BODY_REACTION, narration)
    iss["body_reactions"] = body_hits if len(body_hits) > max(2, 2 * per_k) else []
    smells = find_all(SMELL, narration)
    iss["smell_imagery"] = smells if len(smells) > 2 else []
    iss["explains_theme"] = find_all(THEME_LINE, narration)
    fl = channel == "FL"
    stock = find_all(FL_STOCK, narration) if fl else []
    iss["fl_stock_lines"] = stock if len(stock) > max(2, 2 * per_k) else []
    iss["fl_forgiveness"] = find_all(FL_FORGIVE, text) if fl else []
    iss["fl_force"] = find_all(FL_FORCE, narration) if fl else []
    habits = {k: v for k, v in habit_rates(text).items() if v[2]}
    iss["style_habits"] = [(v[3][0][0], f"{k} x{v[0]} ({fix_of(k)}): "
                            + " / ".join(f"line {ln} {h.strip()}" for ln, h in v[3][:6])) for k, v in habits.items()]
    quotes = said(text)
    iss["recites_setting"] = [(line_of(text, at), m.group(0)) for at, q in quotes for m in re.finditer(EXPOSITION, q, re.I)]
    called = names_as_address(text)
    iss["names_in_dialogue"] = called if len(called) >= 5 and len(called) > 0.2 * len(quotes) else []

    iss["colon_dialogue"] = find_all(r":[ \t]*[\"“]", text, 0)
    iss["punct_outside_quotes"] = find_all(r"[\"”][,.](?!\.)", text, 0)

    paras = split_paragraphs(text)
    iss["missing_blank_lines"] = ([(0, "paragraphs are separated by single line breaks; add a blank line between them for mobile")]
                                  if needs_blank_lines(text) else [])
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

    frag_runs, metro, k, k2 = [], [], 0, 0
    for sent, at, spoken in sentence_spans(text):
        n = len(words(sent))
        if n == 0 or spoken:
            k = k2 = 0
            continue
        k = k + 1 if n <= 4 else 0
        k2 = k2 + 1 if 15 <= n <= 25 else 0
        if k == 4:
            frag_runs.append((line_of(text, at), "4+ narration fragments in a row"))
        if k2 == 6:
            metro.append((line_of(text, at), "6+ narration sentences in a row at 15-25 words"))
    iss["fake_punchy_runs"] = frag_runs
    iss["metronome_rhythm"] = metro

    r["repeated_share"], rep = repeated_passages(paras)
    iss["repeated_passages"] = [(0, f"x{c}: {prev}") for c, prev in rep]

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
    r["appeal"] = reader_appeal(paras, wc, r["dialogue_ratio"], walls, iss["flat_ending"], ht, channel, r["sensory_channels"], r["repeated_share"])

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
    score += min(8, len(iss["body_reactions"]) * 1.5)
    score += min(6, len(iss["explains_theme"]) * 3)
    score += min(6, len(iss["recites_setting"]) * 3)
    score += 3 if iss["smell_imagery"] else 0
    score += min(6, len(iss["fl_stock_lines"]))
    score += 3 if iss["names_in_dialogue"] else 0
    score += min(8, len(iss["metronome_rhythm"]) * 4)
    score += min(24, len(iss["style_habits"]) * 8)
    score += 4 if iss["connector_overuse"] else 0
    score += 4 if iss["tricolon_overuse"] else 0
    score += 5 if iss["low_lexical_diversity"] else 0
    score += min(40, r["repeated_share"] * 80)
    if lens and stdev < 4.5:
        score += 16 * (4.5 - stdev) / 4.5
    r["ai_score"] = int(round(min(100, score)))
    r["ai_verdict"] = "PASS" if r["ai_score"] <= AI_PASS else ("EDIT" if r["ai_score"] <= AI_EDIT else "REWRITE")

    hard_fail = bool(iss["cjk_fullwidth"] or iss["mistranslation_traps"] or iss["prompt_leftover"]
                     or r["repeated_share"] >= REPEAT_FAIL)
    # Pass / fail covers facts a script can be sure of. The two scores are pointers for a reader: on a real
    # serial they could not tell early drafts from the final text, so they never decide the result.
    r["pass"] = r["word_count_status"] != "SHORT" and not hard_fail
    r["review"] = []
    if r["word_count_status"] == "LONG":
        r["review"].append(f"{wc}w is over the {wc_min:,}-{wc_max:,} target")
    if r["ai_score"] > AI_PASS:
        r["review"].append(f"AI-tell signals {r['ai_score']}/100")
    if iss["check_terms"]:
        r["review"].append("possible literal translations: " + ", ".join(sorted({m for _, m in iss["check_terms"]})[:4]))
    if iss["fl_forgiveness"]:
        r["review"].append(f"line {iss['fl_forgiveness'][0][0]}: she forgives him; has he paid for it on the page yet?")
    if iss["fl_force"]:
        r["review"].append(f"line {iss['fl_force'][0][0]}: a scene with force; make sure the book does not present it as romance")
    if ht == "none":
        r["review"].append("the ending closes the scene; check for a hook")
    elif ht == "unclear":
        r["review"].append("read the ending: no hook word found, which is common (19 of 24 charting chapters)")
    return r


def reader_appeal(paras, wc, dialogue_ratio, walls, flat_ending, ht="none", channel="ML", sensory=None, repeated=0.0):
    """Heuristic 0-100 reader-appeal score for mobile serial readers (channel-aware ML/FL)."""
    notes, pts = [], {}
    first = " ".join(paras[:2])[:400] if paras else ""
    weak_open = re.search(r"\b(?:woke up|opened (?:his|her|their) eyes|the sun|the sky|it was a (?:beautiful|normal|quiet))\b", first, re.I)
    strong_open = re.search(r"[\"“]|\$|\d|!|\?|\b(?:dead|died|fired|evict|debt|broke|late|blood|betray|divorce|reborn|reject|mate|system)", first, re.I)
    pts["opening"] = 20 if strong_open and not weak_open else (10 if strong_open or not weak_open else 4)
    if pts["opening"] < 20:
        notes.append("Opening: start on conflict, a line of dialogue or a hard number, not waking up / scenery")

    # Unified ending hook check: consistent with hook_type(paras)
    if flat_ending:
        pts["ending"] = 0
        notes.append("Ending: flat summary line; cut it and end on an open threat, reveal or question")
    elif ht == "unclear":
        # Not a fault: by the same test 19 of 24 charting chapters had no hook word (references/peers/signals.csv)
        pts["ending"] = 25
        notes.append("Ending: no obvious hook word; read it and name its type (next step, payoff, aftertaste, threat, question, reveal, twist)")
    elif ht != "none":
        pts["ending"] = 25
    else:
        pts["ending"] = 10
        notes.append("Ending: no clear cliffhanger in the last 60 words")

    payoff_pat = PAYOFF_COMMON + "|" + (PAYOFF_FL if channel == "FL" else PAYOFF_ML)
    hits = len(re.findall(payoff_pat, " ".join(paras), re.I))
    per_k = round(hits / max(wc / 1000, 0.2), 2)
    # Charting chapters: median 5.3 per 1k in system books, 1.3 in books without a system (no female-lead sample yet)
    goal = 3 if any(p.startswith("[") for p in paras) else 1
    pts["payoff"] = 20 if per_k >= goal else (12 if per_k >= goal / 3 else 4)
    if pts["payoff"] < 20:
        notes.append(f"Payoff ({channel}): {per_k:.1f} payoff beats per 1k words; aim for {goal}+ (reward, reaction, status/emotional flip)")

    # Male-lead band from 24 charting chapters (0-70%, median 18%). Female-lead books were not sampled, so theirs is unchanged.
    lo, hi, lo2, hi2 = (0.25, 0.6, 0.15, 0.7) if channel == "FL" else (0.10, 0.7, 0.03, 0.8)
    pts["dialogue"] = 15 if lo <= dialogue_ratio <= hi else (8 if lo2 <= dialogue_ratio <= hi2 else 3)
    if pts["dialogue"] < 15:
        notes.append(f"Dialogue: {dialogue_ratio:.0%} of words; {lo:.0%}-{hi:.0%} is the usual range")

    avg_para = wc / max(len(paras), 1)
    pts["mobile"] = 20 - min(12, len(walls) * 4) - (8 if avg_para > 45 else 0)
    pts["mobile"] = max(0, pts["mobile"])
    if pts["mobile"] < 20:
        notes.append(f"Mobile: avg paragraph {avg_para:.0f} words; keep most under 40 and split walls")
    if wc >= 800 and sensory is not None and len(sensory) <= 1:
        notes.append("Grounding: the scenes have almost nothing to see or handle; one object or sound somebody uses is enough. "
                     "Do not add smells or body sensations to fill this")

    total = sum(pts.values())
    if repeated >= REPEAT_FAIL:
        total = round(total * (1 - repeated))
        notes.insert(0, f"Repetition: {repeated:.0%} of the chapter is repeated word for word; score reduced")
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
    for note in r["review"]:
        print(f"  [REVIEW] {note}")
    print("RESULT:", "PASS (no hard errors; scores are hints only)" if r["pass"] else "NEEDS WORK")


def milestone_note(total_words: int, n_chapters: int) -> str:
    notes = []
    if total_words >= 12000:
        notes.append("Reached 12,000+ words (the official minimum to apply -> run `webnovel.py contract` and `webnovel.py submit`)")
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


def volume_report(results, dups=()):
    """Cross-chapter view: trends, length spread, repeated hook types."""
    names = list(results)
    rows = [results[n] for n in names]
    print("\n" + "=" * 60)
    print("VOLUME REPORT")
    print(f"{'chapter':<28}{'words':>7}{'AI':>5}{'appeal':>8}  hook")
    for n, r in zip(names, rows):
        print(f"{Path(n).name[:27]:<28}{r['word_count']:>7}{r['ai_score']:>5}{r['appeal']['score']:>8}  {r['hook_type']}")
    wcs = [r["word_count"] for r in rows]
    notes = [f"DUPLICATE: {Path(d['file']).name} shares {d['overlap']:.0%} of its text with {Path(d['same_as']).name}" for d in dups]
    if len(wcs) > 2:
        mean = statistics.mean(wcs)
        cv = statistics.pstdev(wcs) / mean if mean else 0
        if cv > 0.25:
            notes.append(f"Chapter length swings a lot (CV {cv:.0%}); keep chapters near the same length")
    for i in range(len(rows) - 2):
        t = rows[i]["hook_type"]
        if t not in ("none", "unclear") and t == rows[i + 1]["hook_type"] == rows[i + 2]["hook_type"]:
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
        notes.append(f"Ending closes the scene ({len(no_hook)}): {', '.join(no_hook[:8])}")
    unclear = [Path(n).name for n, r in zip(names, rows) if r["hook_type"] == "unclear"]
    if unclear:
        notes.append(f"Read these endings yourself, no obvious hook word ({len(unclear)}): {', '.join(unclear[:8])}")
    for n in notes or ["No cross-chapter problems found"]:
        print(f"  * {n}")


def main():
    ap = argparse.ArgumentParser(description="Webnovel QA checker")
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

    if not a.glossary:  # pick up the book's own glossary when it sits in the usual place
        root = (a.path if a.path.is_dir() else a.path.parent).resolve().parent
        a.glossary = next((g for g in (root / "glossary.json", root / "设定" / "术语表.md", root / "GLOSSARY.md") if g.exists()), None)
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

    results, texts = {}, []
    for f in files:
        txt = f.read_text(encoding="utf-8")
        texts.append((str(f), txt))
        results[str(f)] = check(txt, exact_terms, banned_terms, wc_range, channel, host_allowed(a.glossary))
    dups = duplicate_chapters(texts)

    total_wc = sum(r["word_count"] for r in results.values())
    if a.json:
        print(json.dumps({"total_words": total_wc, "channel": channel, "duplicate_chapters": dups, "chapters": results}, ensure_ascii=False, indent=2))
    else:
        for name, r in results.items():
            print_report(name, r)
        if len(files) > 1:
            print("\n" + "=" * 60)
            print(milestone_note(total_wc, len(files)))
            volume_report(results, dups)
    if a.strict and (dups or not all(r["pass"] for r in results.values())):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
