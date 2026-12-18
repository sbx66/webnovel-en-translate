#!/usr/bin/env python3
"""Source/translation alignment check for Translate mode.

Usage:
  python3 scripts/align_check.py source_zh/ch12.md chapters/ch12.md [--glossary glossary.json] [--json]
  python3 scripts/align_check.py source_zh/ chapters/ [--glossary glossary.json]   # pairs files by chapter number

Checks that the English translation keeps the facts of the Chinese source:
  1. Numbers: every number in the source (Arabic or Chinese numerals such as 五百 / 三万 / 1.5万)
     should appear in the translation (as digits, or as an English number word for 0-20).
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

CN_DIGIT = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
CN_UNIT = {"十": 10, "百": 100, "千": 1000}
CN_BIG = {"万": 10_000, "亿": 100_000_000}
EN_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
            "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]
# Common idioms / fixed phrases whose numerals are not facts
CN_IDIOM = re.compile(r"一(?:下|些|点|样|起|直|定|切|边|旦|般|时|向|阵|声|眼|口气|会儿|瞬|脸|身|把|个人)|"
                      r"三心二意|一心一意|七上八下|乱七八糟|十分|万一|千万|万分|一五一十|九死一生|千辛万苦|"
                      r"四面八方|五颜六色|七嘴八舌|一模一样|独一无二|万万|百分百|第一时间|一言不发")


def cn_to_int(s):
    """Convert a Chinese numeral string (e.g. 三千五百, 两万, 十二) to int; None if not parseable."""
    if not s:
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
            total += section * CN_BIG[ch]
            section, num = 0, 0
        else:
            return None
    return total + section + num


def source_numbers(zh):
    text = CN_IDIOM.sub(" ", zh)
    nums = []
    # Arabic with optional 万/亿 suffix: 1.5万, 3000, 10,000
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*([万亿])?", text):
        v = float(m.group(1).replace(",", ""))
        if m.group(2):
            v *= CN_BIG[m.group(2)]
        nums.append((m.group(0), v))
    # Chinese numerals (need a unit or 2+ chars to avoid stray 一)
    for m in re.finditer(r"[零〇一二两三四五六七八九十百千万亿]{2,}|[十百千万亿]", text):
        v = cn_to_int(m.group(0))
        if v is not None and v > 0:
            nums.append((m.group(0), float(v)))
    return nums


def target_numbers(en):
    vals = set()
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(k|K|million|billion|thousand)?\b", en):
        v = float(m.group(1).replace(",", ""))
        mult = {"k": 1e3, "K": 1e3, "thousand": 1e3, "million": 1e6, "billion": 1e9}.get(m.group(2) or "", 1)
        vals.add(v * mult)
    low = en.lower()
    for i, w in enumerate(EN_WORDS):
        if re.search(r"\b" + w + r"\b", low):
            vals.add(float(i))
    for w, v in (("hundred", 100), ("thousand", 1000), ("million", 1e6), ("dozen", 12), ("half", 0.5)):
        if re.search(r"\b" + w + r"\b", low):
            vals.add(float(v))
    return vals


def load_glossary(path):
    if not path:
        return {}
    g = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(g, dict):
        return {}
    return {k: v for k, v in g.items() if re.search(r"[一-鿿]", k) and isinstance(v, str)}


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
    ep = [p for p in re.split(r"\n\s*\n", re.sub(r"^#.*$", "", en, flags=re.M)) if en_words(p)]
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
    m = re.search(r"(\d+)", p.stem)
    return int(m.group(1)) if m else None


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
