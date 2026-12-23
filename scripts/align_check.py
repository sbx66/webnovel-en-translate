#!/usr/bin/env python3
"""Source/translation alignment check for Translate mode.

Usage:
  python3 scripts/align_check.py source_zh/ch12.md chapters/ch12.md [--glossary glossary.json] [--json]
  python3 scripts/align_check.py source_zh/ chapters/ [--glossary glossary.json]   # pairs files by chapter number

Checks that the English translation keeps the facts of the Chinese source:
  1. Numbers: every number in the source (Arabic or Chinese numerals such as 五百 / 三万 / 1.5万)
     should appear in the translation (as digits or number words such as twenty-five).
  2. Glossary terms: glossary.json maps Chinese -> English ({"积分": "Points"}); any Chinese key
     found in the source must have its English value in the translation.
  3. Length ratio: English words per Chinese character, overall and per paragraph block.
     Normal range ~0.45-0.85 after de-padding; far below means likely omissions.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_check  # noqa: E402

CN_DIGIT = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
CN_UNIT = {"十": 10, "百": 100, "千": 1000}
CN_BIG = {"万": 10_000, "亿": 100_000_000}
# Common idioms / fixed phrases whose numerals are not facts
CN_IDIOM = re.compile(r"一(?:下|些|点|样|起|直|定|切|边|旦|般|时|向|阵|声|眼|口气|会儿|瞬|脸|身|把|个人)|"
                      r"三心二意|一心一意|七上八下|乱七八糟|十分(?!之|钟)|万一|千万(?=别|不|要|记|小心)|万分|一五一十|九死一生|千辛万苦|"
                      r"四面八方|五颜六色|七嘴八舌|一模一样|独一无二|万万(?=不|没)|百分百|第一时间|一言不发|"
                      r"三三两两|五湖四海|千千万万|成千上万|十全十美|百分之(?=[零〇一二两三四五六七八九十百])")

EN_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
EN_TENS = {w: (i + 2) * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
EN_SCALES = {"thousand": 1e3, "grand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
EN_ORDINALS = {
    "first": "one", "second": "two", "third": "three", "fourth": "four", "fifth": "five", "sixth": "six",
    "seventh": "seven", "eighth": "eight", "ninth": "nine", "tenth": "ten", "eleventh": "eleven",
    "twelfth": "twelve", "thirteenth": "thirteen", "fourteenth": "fourteen", "fifteenth": "fifteen",
    "sixteenth": "sixteen", "seventeenth": "seventeen", "eighteenth": "eighteen", "nineteenth": "nineteen",
    "twentieth": "twenty", "thirtieth": "thirty", "fortieth": "forty", "fiftieth": "fifty", "sixtieth": "sixty",
    "seventieth": "seventy", "eightieth": "eighty", "ninetieth": "ninety", "hundredth": "hundred",
    "thousandth": "thousand", "millionth": "million",
}
SUFFIX = {"k": 1e3, "m": 1e6, "b": 1e9, **EN_SCALES}


def cn_to_int(s):
    """Convert a Chinese numeral string to int; None if it is not one exact number.

    Handles 三千五百, 两万, 十二, colloquial 三千五 (3500) / 一百二 (120) / 两万五 (25000),
    一百零二 (102) and digit strings such as 二〇二四. Approximations like 三四 return None.
    """
    if not s:
        return None
    if all(ch in CN_DIGIT for ch in s):
        if len(s) == 1:
            return CN_DIGIT[s]
        if len(s) >= 4 or "零" in s or "〇" in s:
            return int("".join(str(CN_DIGIT[ch]) for ch in s))
        return None
    if re.search(r"[一二两三四五六七八九]{2}", s):
        return None
    total, section, num = 0, 0, 0
    for ch in s:
        if ch in CN_DIGIT:
            num = CN_DIGIT[ch]
        elif ch in CN_UNIT:
            section += (num or 1) * CN_UNIT[ch]
            num = 0
        elif ch in CN_BIG:
            section += num
            if ch == "亿":
                total = (total + section) * CN_BIG[ch]
            else:
                total += section * CN_BIG[ch]
            section, num = 0, 0
        else:
            return None
    # A trailing digit straight after 百/千/万/亿 means the next unit down: 三千五 = 3500
    if num and len(s) >= 2 and s[-2] in "百千万亿":
        num *= {"百": 10, "千": 100, "万": 1000, "亿": 10_000_000}[s[-2]]
    return total + section + num


def source_numbers(zh):
    text = CN_IDIOM.sub(" ", zh)
    nums = []
    # Arabic with optional 千/万/亿 suffix: 1.5万, 3000, 10,000
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*([百千万亿]+)?", text):
        v = float(m.group(1).replace(",", ""))
        for unit in m.group(2) or "":
            v *= {**CN_UNIT, **CN_BIG}[unit]
        nums.append((m.group(0).strip(), v))
    # Chinese numerals: 2+ characters, or 十 alone. 几百 / 数千 / 十几 are approximate, so skip them.
    for m in re.finditer(r"(?<![\d几数.])(?<!\d )[零〇一二两三四五六七八九十百千万亿]+(?!几)", text):
        raw = m.group(0)
        if len(raw) == 1 and raw != "十":
            continue
        v = cn_to_int(raw) if re.search(r"[零〇一二两三四五六七八九十]", raw) else None
        if v:
            nums.append((raw, float(v)))
    return nums


def _word_numbers(en):
    """Values of number words, including compounds: twenty-five, three hundred and five, 3 hundred thousand."""
    vals = set()
    toks = re.findall(r"\d[\d,]*(?:\.\d+)?|[a-z]+|[^\sa-z\d-]", en.lower())
    toks = [EN_ORDINALS.get(t, t) for t in toks]
    i = 0
    while i < len(toks):
        total, cur, last, used, only_digits = 0.0, 0.0, None, 0, False
        j = i
        while j < len(toks):
            t = toks[j]
            if t in EN_UNITS and (last in (None, "scale", "hundred") or (last == "tens" and 0 < EN_UNITS[t] < 10)):
                cur += EN_UNITS[t]
                last = "unit"
            elif t in EN_TENS and last in (None, "scale", "hundred"):
                cur += EN_TENS[t]
                last = "tens"
            elif re.match(r"\d", t) and last is None:
                cur, last, only_digits = float(t.replace(",", "")), "digits", True
            elif t in ("hundred", "dozen") and last in (None, "unit", "tens", "digits"):
                cur = (cur or 1) * (100 if t == "hundred" else 12)
                last, only_digits = "hundred", False
            elif t in EN_SCALES and last is not None or (t in EN_SCALES and t != "grand"):
                total += (cur or 1) * EN_SCALES[t]
                cur, last, only_digits = 0.0, "scale", False
            elif (t == "and" and last in ("hundred", "scale") and j + 1 < len(toks)
                  and (toks[j + 1] in EN_UNITS or toks[j + 1] in EN_TENS)):
                j += 1
                continue
            else:
                break
            j += 1
            used = j
        if used:
            if not only_digits:
                vals.add(total + cur)
            # Spoken years: twenty twenty-four, nineteen ninety-nine
            if 10 <= cur <= 99 and not total and used < len(toks) and toks[used] in EN_TENS:
                low = EN_TENS[toks[used]]
                nxt = toks[used + 1] if used + 1 < len(toks) else ""
                vals.add(cur * 100 + low + (EN_UNITS.get(nxt, 0) if EN_UNITS.get(nxt, 10) < 10 else 0))
            i = used
        else:
            i += 1
    return vals


def target_numbers(en):
    vals = set()
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)(?:\s*(thousand|million|billion|trillion|grand|k|m|b)\b)?", en, re.I):
        v = float(m.group(1).rstrip(",").replace(",", ""))
        vals.add(round(v * SUFFIX.get((m.group(2) or "").lower(), 1), 4))
    vals |= _word_numbers(en)
    if re.search(r"\bhalf\b", en, re.I):
        vals.add(0.5)
    return vals


def glossary_pairs(path):
    """Return {Chinese: English} from glossary.json or a markdown table (first Chinese cell -> next English cell)."""
    if not path or not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        g = json.loads(text)
        if not isinstance(g, dict):
            return {}
        return {k: v for k, v in g.items() if re.search(r"[\u4e00-\u9fff]", k) and isinstance(v, str)}
    out = {}
    for line in text.splitlines():
        cells = [re.sub(r"[*`]", "", c).strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|") or len(cells) < 2:
            continue
        zh, en = cells[0], cells[1]
        if re.search(r"[\u4e00-\u9fff]", en) and not re.search(r"[\u4e00-\u9fff]", zh):
            zh, en = en, zh
        if re.search(r"[\u4e00-\u9fff]", zh) and re.match(r"[A-Za-z]", en):
            for key in re.split(r"\s*[/、]\s*", re.sub(r"[（(].*?[）)]", "", zh)):
                if key:
                    out.setdefault(key, en)
    return out


def load_glossary(path):
    return glossary_pairs(path) if path and path.suffix.lower() == ".json" else {}


def cjk_len(s):
    return len(re.findall(r"[一-鿿]", s))


def en_words(s):
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", s))


def check(zh, en, glossary=None):
    glossary = glossary or {}
    tvals = target_numbers(en)
    missing_nums = []
    seen = set()
    for raw, v in source_numbers(zh):
        if v in seen:
            continue
        seen.add(v)
        if v not in tvals:
            missing_nums.append(raw)
    missing_terms = [f"{k} -> {v}" for k, v in glossary.items()
                     if k in zh and not re.search(r"\b" + re.escape(v) + r"\b", en, re.I)]
    zc, ew = cjk_len(zh), en_words(en)
    ratio = round(ew / zc, 2) if zc else 0.0
    # Block ratio: split both into 4 equal blocks by paragraph order to find a gap
    zp = [p for p in re.split(r"\n\s*\n", zh) if cjk_len(p)]
    ep = [p for p in qa_check.split_paragraphs(en) if en_words(p)]
    blocks = []
    if len(zp) >= 4 and len(ep) >= 4 and ratio:
        for i in range(4):
            zs = sum(cjk_len(p) for p in zp[i * len(zp) // 4:(i + 1) * len(zp) // 4])
            es = sum(en_words(p) for p in ep[i * len(ep) // 4:(i + 1) * len(ep) // 4])
            br = es / zs if zs else 0
            if br < ratio * 0.5:
                blocks.append(f"block {i + 1}/4: ratio {br:.2f} vs chapter {ratio} (possible omission)")
    status = "OK"
    if ratio and ratio < 0.35:
        status = "TOO SHORT (likely omissions)"
    elif ratio > 1.1:
        status = "TOO LONG (padding?)"
    return {"zh_chars": zc, "en_words": ew, "ratio": ratio, "ratio_status": status,
            "missing_numbers": missing_nums, "missing_glossary_terms": missing_terms, "block_gaps": blocks,
            "pass": not missing_nums and not missing_terms and status == "OK"}


def chapter_no(p):
    """Chapter number in a file name. A number marked as the chapter wins: 'vol1_ch12', '卷二 第12章', '第十二章 3个人'."""
    m = re.search(r"第\s*(\d+)\s*[章回]|(?<![A-Za-z])(?:chapter|chap|ch|c)\.?[\s_-]*(\d+)", p.stem, re.I)
    if m:
        return int(m.group(1) or m.group(2))
    m = re.search(r"第([零〇一二两三四五六七八九十百千]+)[章回]", p.stem)
    if m:
        return cn_to_int(m.group(1))
    m = re.search(r"(\d+)", p.stem)
    return int(m.group(1)) if m else None


def numbered(files):
    """({chapter number: file}, {number: [files]} for numbers used twice).

    Files without a number (notes, a cover text) only count when no file has one. A .txt next to an .md of the same name is an export.
    """
    files = [f for f in files if not (f.suffix == ".txt" and f.with_suffix(".md") in files)]
    found = [(chapter_no(f), f) for f in files]
    if not any(n is not None for n, _ in found):
        return dict(enumerate(files, 1)), {}
    out = {}
    for n, f in found:
        if n is not None:
            out.setdefault(n, []).append(f)
    return {n: fs[-1] for n, fs in sorted(out.items())}, {n: fs for n, fs in sorted(out.items()) if len(fs) > 1}


def pairs(src, dst):
    if src.is_file():
        return [(src, dst)]
    tgt = {chapter_no(p): p for p in dst.glob("*") if p.suffix in (".md", ".txt") and chapter_no(p) is not None}
    out = []
    for p in sorted(src.glob("*"), key=lambda x: (chapter_no(x) or 0, x.name)):
        n = chapter_no(p)
        if p.suffix in (".md", ".txt") and n in tgt:
            out.append((p, tgt[n]))
    return out


def main():
    ap = argparse.ArgumentParser(description="Chinese source vs English translation alignment check")
    ap.add_argument("source", type=Path)
    ap.add_argument("translation", type=Path)
    ap.add_argument("--glossary", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for p in (a.source, a.translation, a.glossary):
        if p and not p.exists():
            print(f"Not found: {p}", file=sys.stderr)
            return 2
    gl = load_glossary(a.glossary)
    results = {}
    for s, t in pairs(a.source, a.translation):
        results[f"{s.name} -> {t.name}"] = check(s.read_text(encoding="utf-8"), t.read_text(encoding="utf-8"), gl)
    if not results:
        print("No matching chapter pairs (files need the same chapter number in their names).", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0
    for name, r in results.items():
        print(f"\n=== {name} ===")
        print(f"ZH chars: {r['zh_chars']}  EN words: {r['en_words']}  ratio: {r['ratio']} [{r['ratio_status']}]")
        if r["missing_numbers"]:
            print(f"- numbers not found in translation: {', '.join(r['missing_numbers'])}")
        if r["missing_glossary_terms"]:
            print(f"- glossary terms missing: {'; '.join(r['missing_glossary_terms'])}")
        for b in r["block_gaps"]:
            print(f"- {b}")
        print("RESULT:", "PASS" if r["pass"] else "CHECK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
