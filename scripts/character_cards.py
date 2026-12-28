#!/usr/bin/env python3
"""Automatic Character Card Extractor & Syncer.

Usage:
  python3 scripts/character_cards.py <book_dir_or_chapters> [--bible 设定/] [--cards-dir 设定/角色] [--min-mentions 3] [--write] [--json]

Design principles:
  1. Living-person evidence required: only extracts names with explicit dialogue attribution
     ("..." Omar said), person honorifics (Mrs. Novak, Mr. Baxter, Dr. Weiss), or repeated human
     agency verbs (nodded, smiled, sighed, handed, looked at...) — never brands/places (Timex, Larch Street).
  2. Alias & existing-card deduplication: merges bare surnames into titled names (Novak -> Mrs. Novak),
     checks existing card filenames, headers, and card body text (so Edmund won't duplicate Ned's card),
     and NEVER overwrites existing character cards.
  3. Evidence-only draft cards: fills verified facts (inferred gender/pronouns, first appearance,
     chapter list, 2-3 verbatim dialogue/action samples) and marks role/motivation as TBD draft.
"""

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import bible_check  # noqa: E402
import qa_check  # noqa: E402
import voice_check  # noqa: E402

HONORIFIC_RE = re.compile(r"\b(Mr\.|Mrs\.|Ms\.|Dr\.|Officer|Detective|Nurse|Coach|Aunt|Uncle|Grandpa|Grandma)\s+([A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,}(?:\s+[A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,})?)\b")
FEMALE_TITLES = {"Mrs.", "Ms.", "Nurse", "Aunt", "Grandma"}
MALE_TITLES = {"Mr.", "Uncle", "Grandpa"}
BARE_TITLES = set("Captain Officer Detective Nurse Coach Doctor Professor Sergeant Lieutenant Colonel General Major Commander Chief Boss Judge President Chairman Chairwoman Director Manager "
                  "Mom Mother Dad Father Grandma Grandpa Aunt Uncle Sister Brother Alpha Luna Beta King Queen Prince Princess Duke Duchess Emperor Master".split())  # a title alone names nobody

HUMAN_VERB_RE = re.compile(
    r"\b([A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,}(?:\s+[A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,})?)\s+"
    r"(?:said|asked|replied|told|whispered|muttered|shouted|snapped|called|sighed|laughed|smiled|"
    r"nodded|shrugged|frowned|stared|glanced|looked|walked|sat|stood|leaned|turned|handed|slid|"
    r"pulled|took| shook|wiped|froze|hesitated|grinned|scowled|blinked|waved)\b"
)
NON_PERSON_SUFFIX = re.compile(
    r"\s+(?:Street|St\.|Avenue|Ave\.|Boulevard|Blvd|Road|Rd\.|Lane|Drive|Park|Plaza|Square|Bridge|"
    r"Hospital|Center|Station|Hotel|Airport|Bank|Fleet|Vendors|Association|App|Airlines|Motors|"
    r"Operations|Hub|University|College|School|Department|Corp|Inc|LLC|Logistics|Freight|Capital|Partners|Holdings|Group|Estate|Tower|Foundation|Development|Clinic|Hall|Auditorium)\b"
)


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def chapter_label(fname: str, idx: int) -> str:
    m = re.search(r"(\d+)", fname)
    return f"Ch.{int(m.group(1))}" if m else f"Ch.{idx}"


def existing_character_index(bible_path: Path, cards_dir: Path):
    """Return (known_tokens_lower, full_card_corpus_lower) to prevent duplicate/alias cards."""
    tokens = set()
    corpus_parts = []

    if bible_path and bible_path.exists():
        btxt = bible_check.load_bible_text(bible_path)
        corpus_parts.append(btxt)
        for name in bible_check.bible_names(btxt):
            tokens.add(name.lower())
            for part in name.split():
                if len(part) >= 3:
                    tokens.add(part.lower())

    if cards_dir and cards_dir.exists():
        for f in cards_dir.glob("*.md"):
            if f.name.startswith("_"):
                continue
            txt = f.read_text(encoding="utf-8")
            corpus_parts.append(txt)
            stem = re.sub(r"^(?:Mr\.|Mrs\.|Ms\.|Dr\.)\s+", "", f.stem).strip()
            tokens.add(f.stem.lower())
            tokens.add(stem.lower())
            for part in re.split(r"[\s_()（）/-]+", stem):
                if len(part) >= 3:
                    tokens.add(part.lower())

    return tokens, "\n".join(corpus_parts).lower()


def infer_gender(name: str, sentences):
    for t in FEMALE_TITLES:
        if name.startswith(t + " "):
            return "she"
    for t in MALE_TITLES:
        if name.startswith(t + " "):
            return "he"
    he_c, she_c = 0, 0
    pat = re.compile(r"\b" + re.escape(name.split()[-1]) + r"\b")
    for s in sentences:
        if '"' in s or "“" in s or not pat.search(s):
            continue
        has_he = bool(bible_check.PRON["he"].search(s))
        has_she = bool(bible_check.PRON["she"].search(s))
        if has_he and not has_she:
            he_c += 1
        elif has_she and not has_he:
            she_c += 1
    # In a first-person book the "he" next to a name is often somebody else: without a clear majority the card says TBD
    if she_c >= 3 * max(he_c, 1) or (she_c and not he_c and she_c >= 2):
        return "she"
    if he_c >= 3 * max(she_c, 1) or (he_c and not she_c and he_c >= 2):
        return "he"
    return None


def pronoun_after_name(variants, bodies):
    """(he, she): how often the pronoun that follows the name as the subject is he or she. A lead's own "he" stays out of it."""
    name = r"(?:" + "|".join(re.escape(v) for v in sorted(variants, key=len, reverse=True)) + r")(?![\w’'])"
    starts = re.compile(r"^\W*" + name)
    tag = re.compile(r'""\W*(?:' + name + r"\s+\w+|" + voice_check.TAG + r"\s+" + name + r")(.*)")
    own = re.compile(r"\b(?:(he|his|himself)|(she|herself|her(?=\s+(?!(?:to|for|with|and|at|in|on|as|from|the|a|if|when|like|then|back|up|down)\b)[a-z])))\b", re.I)
    count = [0, 0]
    for body in bodies:
        for para in qa_check.split_paragraphs(body):
            sents = re.split(r"(?<=[.!?])\s+|(?<=\"\")\s+(?=[A-Z][a-z]+ [a-z]+ed\b)", voice_check.QUOTE.sub('""', para))
            for s, after in zip(sents, [*sents[1:], ""]):
                m, t = starts.match(s), tag.search(s)
                rest = t.group(1) if t else s[m.end():] if m else None
                if rest is None:
                    continue
                p = own.search(rest) or re.match(r"\W*(?:(He|His)|(She|Her))\b", after)
                if p:
                    count[0 if p.group(1) else 1] += 1
    return tuple(count)


def gender_of(canon, variants, sentences, bodies):
    titles = {v.split()[0] for v in variants if " " in v}
    if bool(titles & FEMALE_TITLES) != bool(titles & MALE_TITLES):
        return "she" if titles & FEMALE_TITLES else "he"
    he, she = pronoun_after_name(variants, bodies)
    if max(he, she) >= 2 and max(he, she) >= 2 * min(he, she) and he != she:
        return "he" if he > she else "she"
    return infer_gender(canon, sentences) if he + she == 0 else None


def one_person(merged, bodies):
    """Put 'Petra', 'Dr. Lunde' and 'Petra Lunde' together under the full name, when the text itself uses the full name."""
    text = " ".join(bodies)
    firsts = {k.split()[-1] if HONORIFIC_RE.match(k) else k for k in merged if len(k.split()) == 1 or HONORIFIC_RE.match(k)}
    full, seen = {}, {}
    for f in firsts:
        found = {}
        for last in re.findall(r"\b" + re.escape(f) + r" ([A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,})(?![\w’'-])", text):
            if last not in bible_check.NOT_NAMES and last not in voice_check.NOT_SPEAKER and not NON_PERSON_SUFFIX.match(" " + last):
                found[last] = found.get(last, 0) + 1
        if len(found) == 1:
            full[f] = f"{f} {next(iter(found))}"
            seen[f] = found[next(iter(found))]
    full.update({k.split()[0]: k for k in merged if len(k.split()) == 2 and not HONORIFIC_RE.match(k)})
    # "Petra Lunde" and a headline "Petra Lunde Wins": the pair that is used more is the name, and a surname starts no name
    worth = {f: seen.get(f, 1) for f in full}
    full = {f: n for f, n in full.items() if worth[f] > worth.get(n.split()[1], 0)
            and not any(m.split()[1] == f and worth[g] >= worth[f] for g, m in full.items() if g != f)}
    out = {}
    for key, variants in merged.items():
        title, bare = (key.split()[0], key.split(None, 1)[1]) if HONORIFIC_RE.match(key) else ("", key)
        target = full.get(bare) or (bare if bare in full.values() else None)
        if not target:
            same = [n for n in full.values() if n.split()[1] == bare]
            if len(same) > 1 and title in FEMALE_TITLES | MALE_TITLES:
                want = "she" if title in FEMALE_TITLES else "he"
                same = [n for n in same if gender_of(n, {n, n.split()[0]}, [], bodies) == want]
            target = same[0] if len(same) == 1 else key
        out.setdefault(target, set()).update(variants | {key} | ({target, target.split()[0]} if target != key and target in full.values() else set()))
    return out


def discover_characters(chapters, bible_path=None, cards_dir=None, min_mentions=3, narrator=None):
    """Scan chapters for unrecorded living characters with verified dialogue/action evidence."""
    known_tokens, corpus_low = existing_character_index(bible_path, cards_dir)
    if narrator:
        for p in narrator.split():
            known_tokens.add(p.lower())

    # Collect person evidence
    titled_map = {}  # surname_lower -> full titled name (e.g. 'novak' -> 'Mrs. Novak')
    dialogue_quotes = {}  # canon_name -> [(ch_label, quote)]
    action_hits = {}      # canon_name -> count
    non_person_hits = {}  # token -> count of Street/Bank/Fleet suffixes

    parsed_chapters = []
    all_sentences = []
    for idx, (fname, raw_text) in enumerate(chapters, 1):
        clabel = chapter_label(fname, idx)
        body = re.sub(r"^#.*$", "", raw_text, flags=re.M)
        body = re.sub(r"\[[^\]]*\]", " ", body)
        parsed_chapters.append((clabel, fname, body))
        all_sentences.extend(re.split(r"(?<=[.!?])[\"”]?\s+", body))

        for m in re.finditer(r"\b([A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]{2,})" + NON_PERSON_SUFFIX.pattern, body):
            non_person_hits[m.group(1)] = non_person_hits.get(m.group(1), 0) + 1

        for m in HONORIFIC_RE.finditer(body):
            full = f"{m.group(1)} {m.group(2)}"
            surname = m.group(2).split()[-1]
            if surname not in bible_check.NOT_NAMES:
                titled_map[surname.lower()] = full
                action_hits[full] = action_hits.get(full, 0) + 1

        for para in qa_check.split_paragraphs(body):
            qs = voice_check.QUOTE.findall(para)
            if qs:
                who = voice_check.explicit_speaker(para, narrator or "Narrator (I)")
                if who and who != (narrator or "Narrator (I)"):
                    dialogue_quotes.setdefault(who, []).extend((clabel, q.strip()) for q in qs)

        for m in HUMAN_VERB_RE.finditer(body):
            cand = m.group(1).strip()
            first = cand.split()[0]
            if first in bible_check.NOT_NAMES or first in voice_check.NOT_SPEAKER:
                continue
            action_hits[cand] = action_hits.get(cand, 0) + 1

    # Merge bare names into titled names (e.g. 'Novak' -> 'Mrs. Novak') and filter
    candidates = set(dialogue_quotes.keys()) | set(action_hits.keys())
    merged = {}
    for c in candidates:
        parts = c.split()
        if any(p in bible_check.NOT_NAMES or p in voice_check.NOT_SPEAKER for p in parts) or c in BARE_TITLES:
            continue
        # Reject tokens predominantly used with Street/Fleet/Bank/etc.
        if len(parts) == 1 and non_person_hits.get(c, 0) >= 2 and c not in dialogue_quotes:
            continue
        canon = titled_map.get(c.lower(), c)
        merged.setdefault(canon, set()).add(c)

    # Collapse FirstName into "FirstName LastName" if both were discovered
    full_names = [k for k in merged if " " in k and not k.startswith(("Mr.", "Mrs.", "Ms.", "Dr."))]
    for fn in full_names:
        first = fn.split()[0]
        if first in merged and first != fn:
            merged[fn] |= merged.pop(first)

    bodies = [b for _, _, b in parsed_chapters]
    merged = one_person(merged, bodies)

    discovered = []
    for canon, variants in sorted(merged.items()):
        check_parts = {canon.lower()} | {p.lower() for v in variants for p in re.split(r"[\s.]+", v) if len(p) >= 3 and p not in ("Mr", "Mrs", "Ms", "Dr")}
        # Skip if already recorded in existing cards / Story Bible (including alias mentions in card bodies)
        if check_parts & known_tokens:
            continue
        if any(re.search(r"\b" + re.escape(cp) + r"\b", corpus_low) for cp in check_parts if len(cp) >= 4):
            continue

        quotes = []
        act_count = 0
        for v in variants:
            quotes.extend(dialogue_quotes.get(v, []))
            act_count += action_hits.get(v, 0)

        # Require real person evidence: at least 1 explicit dialogue line OR honorific OR >=2 human-verb actions
        is_titled = bool(HONORIFIC_RE.match(canon))
        if not quotes and not is_titled and act_count < 2:
            continue

        # Count total mentions & chapters across parsed_chapters
        var_pat = re.compile(r"\b(?:" + "|".join(re.escape(v) for v in sorted(variants, key=len, reverse=True)) + r")\b")
        total_mentions = 0
        ch_seen = []
        action_samples = []
        for clabel, _, body in parsed_chapters:
            ms = var_pat.findall(body)
            if ms:
                total_mentions += len(ms)
                ch_seen.append(clabel)
                if len(action_samples) < 2:
                    for sent in re.split(r"(?<=[.!?])\s+", body):
                        if var_pat.search(sent) and 5 <= len(sent.split()) <= 28:
                            action_samples.append((clabel, sent.strip().replace("\n", " ")))
                            break

        if total_mentions < min_mentions:
            continue

        gender = gender_of(canon, variants, all_sentences, bodies)
        seen_q = []
        for cl, q in quotes:
            if q not in [x[1] for x in seen_q] and 2 <= len(q.split()) <= 30:
                seen_q.append((cl, q))
            if len(seen_q) >= 3:
                break

        discovered.append({
            "name": canon,
            "variants": sorted(variants),
            "gender": gender,  # 'he', 'she', or None
            "mentions": total_mentions,
            "dialogue_lines": len(quotes),
            "first_chapter": ch_seen[0] if ch_seen else "Ch.1",
            "chapters": ch_seen,
            "quotes": seen_q,
            "action_samples": action_samples[:2],
        })

    discovered.sort(key=lambda x: (-x["mentions"], x["name"]))
    return discovered


def render_card(item, use_zh=True) -> str:
    g = item["gender"]
    if use_zh:
        g_str = "女" if g == "she" else ("男" if g == "he" else "待确认")
        p_str = "she/her" if g == "she" else ("he/him" if g == "he" else "待确认")
        samples = [f'- [{cl}] "{q}"' for cl, q in item["quotes"]] or [f"- [{cl}] {s}" for cl, s in item["action_samples"]]
        sample_block = "\n".join(samples) if samples else "- （暂无台词样本）"
        return (
            f"姓名：{item['name']}\n"
            f"性别：{g_str}\n"
            f"代词：{p_str}\n"
            f"状态：自动提取待确认\n"
            f"首次出场：{item['first_chapter']}（共在 {len(item['chapters'])} 章出现 {item['mentions']} 次：{', '.join(item['chapters'][:10])}）\n"
            f"角色功能：（待补充）\n"
            f"与主角关系：（待补充）\n"
            f"高辨识标签与说话口气：（待补充）\n"
            f"原文台词/动作样本：\n{sample_block}\n"
        )
    g_str = "Female" if g == "she" else ("Male" if g == "he" else "TBD")
    p_str = "she/her" if g == "she" else ("he/him" if g == "he" else "TBD")
    samples = [f'- [{cl}] "{q}"' for cl, q in item["quotes"]] or [f"- [{cl}] {s}" for cl, s in item["action_samples"]]
    sample_block = "\n".join(samples) if samples else "- (No quoted lines yet)"
    return (
        f"# Character Card: {item['name']}\n\n"
        f"- **Name**: {item['name']}\n"
        f"- **Gender**: {g_str}\n"
        f"- **Pronouns**: {p_str}\n"
        f"- **Status**: Auto-draft (verify)\n"
        f"- **First Appearance**: {item['first_chapter']} ({item['mentions']} mentions across {', '.join(item['chapters'][:10])})\n"
        f"- **Role / Faction**: (TBD)\n"
        f"- **Motivation & Relationship to Lead**: (TBD)\n"
        f"- **Voice & Dialogue Samples**:\n{sample_block}\n"
    )


def sync_cards(chapters_path: Path, bible_path: Path = None, cards_dir: Path = None,
               min_mentions: int = 3, narrator: str = None, write: bool = False):
    ch_files = bible_check.chapter_files(chapters_path)
    chapters = [(f.name, f.read_text(encoding="utf-8")) for f in ch_files]

    if cards_dir is None:
        if bible_path and bible_path.is_dir():
            cards_dir = bible_path / "角色"
        else:
            cards_dir = chapters_path.parent / "characters"

    use_zh = any(k in str(cards_dir) for k in ("设定", "角色"))
    found = discover_characters(chapters, bible_path, cards_dir, min_mentions, narrator)

    written = []
    if write and found:
        cards_dir.mkdir(parents=True, exist_ok=True)
        for item in found:
            safe_name = re.sub(r"[/\\:*?\"<>|]", "_", item["name"]).strip()
            dest = cards_dir / f"{safe_name}.md"
            if dest.exists():
                continue
            dest.write_text(render_card(item, use_zh=use_zh), encoding="utf-8")
            written.append(str(dest))

    return {
        "cards_dir": str(cards_dir),
        "language": "zh" if use_zh else "en",
        "discovered_count": len(found),
        "written_count": len(written),
        "written_files": written,
        "characters": found,
    }


def main():
    ap = argparse.ArgumentParser(description="Auto-discover & generate draft character cards")
    ap.add_argument("chapters", type=Path, help="chapters directory or file")
    ap.add_argument("--bible", type=Path, default=None, help="story-bible.md or 设定/ folder")
    ap.add_argument("--cards-dir", type=Path, default=None, help="target folder for character cards")
    ap.add_argument("--min-mentions", type=int, default=3, help="minimum mentions to create a card (default: 3)")
    ap.add_argument("--narrator", default=None, help="first-person protagonist name to exclude from new cards")
    ap.add_argument("--write", action="store_true", help="write new .md cards to disk (default: dry-run preview)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if not a.chapters.exists():
        print(f"Not found: {a.chapters}", file=sys.stderr)
        return 2

    r = sync_cards(a.chapters, a.bible, a.cards_dir, a.min_mentions, a.narrator, a.write)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0

    mode_str = "WROTE" if a.write else "PREVIEW (pass --write to create files)"
    print(f"=== Character Cards [{mode_str}] -> {r['cards_dir']} ===")
    if not r["characters"]:
        have = [f for f in Path(r["cards_dir"]).glob("*.md") if not f.name.startswith("_")] if Path(r["cards_dir"]).is_dir() else []
        print(f"Nothing to add: everyone with {a.min_mentions}+ mentions is in the Story Bible or has a card ({len(have)} card file(s)).")
        return 0
    for c in r["characters"]:
        p = "she/her" if c["gender"] == "she" else ("he/him" if c["gender"] == "he" else "TBD")
        sample = f'"{c["quotes"][0][1]}"' if c["quotes"] else (c["action_samples"][0][1] if c["action_samples"] else "-")
        print(f"  + {c['name']:<18} | {p:<7} | {c['mentions']:>3} mentions ({c['dialogue_lines']} lines) | "
              f"first: {c['first_chapter']:<5} | {sample[:65]}")
    if a.write:
        print(f"\nCreated {r['written_count']} new draft card(s) in {r['cards_dir']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
