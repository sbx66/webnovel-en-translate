<div align="center">

# 📖 webnovel-en-translate

**An Agent Skill for writing and translating English web novels for Webnovel / Inkstone**

Chinese → English translation · Original English writing · Male Lead / Female Lead channels

From the first outline to the contract application, with built-in QA and review tools

<br>

![version](https://img.shields.io/badge/version-3.3-4F46E5?style=for-the-badge)
![python](https://img.shields.io/badge/python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![deps](https://img.shields.io/badge/dependencies-none-22C55E?style=for-the-badge)
[![Tests](https://img.shields.io/github/actions/workflow/status/sbx66/webnovel-en-translate/test.yml?branch=main&style=for-the-badge&label=tests)](https://github.com/sbx66/webnovel-en-translate/actions/workflows/test.yml)
![license](https://img.shields.io/badge/license-MIT-64748B?style=for-the-badge)

<br>

[简体中文](README.md) · **English**

</div>

<br>

> [!NOTE]
> The skill's instructions and reference files are written in Chinese; the AI reads them for you. The chapters it writes, and the QA scripts, are in English. You can talk to the AI in English.

## What it does

| Area | What you get |
| :--- | :--- |
| ✍️ **Two modes** | `Translate`: trim filler and localize, then translate for meaning in two passes. `Original`: write a beat sheet, then draft 1,200–1,800 words natively in English |
| 🎯 **Two channels** | `ML` (Male Lead: system, progression, urban power fantasy) and `FL` (Female Lead: romance, CEO, rebirth), each with its own tropes, pacing and red lines |
| 🔍 **QA suite** | 0–100 AI-tell score (with MATTR & sensory grounding), channel-aware 0–100 reader-appeal score, book & chapter title linter, translation alignment, story-bible & voice check, blind A/B comparison of drafts (`compare`) |
| 📚 **Continuity & Graph** | Auto-extracted draft character cards (`webnovel.py cards`), on-demand per-chapter card injection in `context`, foreshadowing debt & pacing-cooling tracker (`story_graph.py`), continuity notes fed into the next chapter, money-ledger and who-knows-what checks (`continuity`), system payouts traced from the panels (`payouts`), leftovers of the old version after an edit (`impact`) |
| 📝 **Review & Binge Audit** | **Golden Three opening checklist** (`golden3`), **1..N Binge-Read Subagent Map-Reduce Analyzer & Next-Arc Engine** (`analyze`), 100-pt contract audit, visual `dashboard.html` |
| 📈 **Publishing** | Paste-ready text for Inkstone, buffer and daily-update tracking, synopsis, titles, contract form, cover prompts, reader-comment analysis, author-backend numbers explained in plain Chinese (`data`) |

## Quick start

```bash
# Install (Claude Code shown; for Gemini CLI use ~/.gemini/config/skills/)
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.claude/skills/webnovel-en-translate
cd ~/.claude/skills/webnovel-en-translate

# Start a book
python3 scripts/init_book.py "My System Novel" --mode original --channel ml --dir ~/Desktop
```

Then ask your agent (either open the **1–9 interactive feature menu** by simply naming the skill, or jump straight to a task):

> 💬 Open `webnovel-en-translate` *(shows project progress + numbered menu `[1]..[9]`)*
>
> 💬 Or direct: Use `webnovel-en-translate` to write Chapter 1 of a male-lead urban system novel. Start with a beat sheet.

Check what it wrote (or launch the interactive terminal menu with `webnovel.py`):

```bash
python3 scripts/webnovel.py ~/Desktop/my-system-novel          # 1-9 interactive menu
python3 scripts/webnovel.py context ~/Desktop/my-system-novel --chapter 1
python3 scripts/webnovel.py check ~/Desktop/my-system-novel
python3 scripts/webnovel.py titles ~/Desktop/my-system-novel --book-title "My System Novel"
python3 scripts/webnovel.py dashboard ~/Desktop/my-system-novel
```

No dependencies: every script uses only the Python standard library.

## Scripts

| Script | What it checks or does | When |
| :--- | :--- | :--- |
| **`webnovel.py`** | **Unified CLI & 1–9 Interactive Menu (`menu`, `init`, `doctor`, `check`, `golden3`, `analyze`, `cards`, `titles`, `context`, `dashboard`, `contract`, `continuity`, `payouts`, `impact`, `data`, `compare`)** | **Primary entry point** |
| `manuscript_analyze.py` | **Golden Three Add-to-Library funnel (0–100) + 1..N binge-read drop-off radar & subagent window planner** | **Ch.1–3 & arc reviews** |
| `init_book.py` | Book scaffold or `--bind` existing English/Chinese project folder | New or existing book |
| `qa_check.py` | AI tells, channel-aware reader appeal, MATTR, unified hooks, volume report | Every chapter |
| `character_cards.py` | Auto-discovers unrecorded living characters & writes draft `.md` cards with dialogue samples | New recurring cast |
| `title_check.py` | Book title 0–100 scorer (42-char mobile preview) & chapter title cliché/spoiler/Title Case linter | Naming & every chapter |
| `story_graph.py` | Overdue/due-soon foreshadowing debt, 3-chapter dry-streak cooling, dormant characters | Every chapter / arc |
| `align_check.py` | Numbers, glossary terms and omissions between Chinese source and English draft | Every translated chapter |
| `bible_check.py` | Unrecorded names, gender-lock conflicts, dead-character reappearances (file or folder) | Every chapter |
| `continuity.py` | Ledger arithmetic, secrets spoken too early, notes that no longer match the text, one-chapter evidence sheet | Every chapter |
| `payouts.py` | Reads system panels: spend × multiplier = pending → delivered; wrong sums fail, money that never arrives is listed | Every chapter of a system novel |
| `revision_impact.py` | Compares an edited chapter with its backup, then lists notes, outline and chapters that still use the old amount, time, name or line | After editing an old chapter |
| `reader_data.py` | Author-backend tables: where readers leave compared with neighbouring chapters, week over week, before and after a change (report is in Chinese) | Weekly, from two weeks after launch |
| `blind_compare.py` | Two anonymous reader sheets in opposite order, then a cautious verdict | After a big rewrite |
| `voice_check.py` | Character dialogue distinctiveness (supports 1st-person `--narrator` & titles) | Every 10 chapters |
| `format_inkstone.py` | Strips Markdown (with optional `--keep-italic`) for pasting into Inkstone | Before publishing |
| `schedule.py` | Buffer days, daily word floor, contract milestones, paywall countdown | Daily |
| `build_exports.py` | Bundles the skill for ChatGPT / Gemini / DeepSeek / Kimi web apps | Web chat use |

Run the tests with `python3 -m unittest discover tests`.

## Scores

**Scores are hints. They never decide pass or fail.** On a real 19-chapter serial, 16 earlier drafts scored no differently from the final text. Only hard errors fail a chapter (leftover Chinese or assistant text, literal mistranslations, repeated passages, too short, ledger or alignment errors).

**AI-tell score** (lower is better): ≤ 25 few signals · 26–35 look at the flagged lines · > 35 reread the chapter.
It works in four layers (words, sentence skeleton, rhythm, POV) and looks for patterns such as *"It's not X, it's Y"*, *"One builds a business. The other builds a graveyard."*, *"That's the real unlock."*, emotion labels like *"a mix of anger and grief"*, metronome rhythm (every sentence 15–25 words), stock words (*delve, tapestry, quietly*), overused AI names (*Elara, Lyra, Voss*) and leftover assistant text.

**Reader-appeal score** (higher is better):

| Part | Points | Full marks when |
| :--- | :---: | :--- |
| Opening hook | 20 | Conflict, dialogue or a hard number in the first two paragraphs |
| Ending hook | 25 | The last 60 words land on a threat, reveal, question or system prompt |
| Payoff density | 20 | 3+ payoff beats per 1,000 words (rewards, reactions, status flips) |
| Dialogue balance | 15 | 25–60% of words in dialogue |
| Mobile readability | 20 | Short paragraphs, no walls of text |

A ≥ 85 · B ≥ 70 · C ≥ 55 · D < 55.

> [!NOTE]
> Both scores are heuristics for finding problems fast. The six-viewpoint review has the final say.

## FAQ

**Does Webnovel ban AI-assisted writing?**
As of December 2026 we found no public Webnovel / Inkstone rule on author AI use; check Inkstone announcements. The practical risk is readers calling a book "AI-written" in comments, which is why every chapter goes through QA.

**When can I apply for a contract?**
The button unlocks at 12,000 words. Applying at 20,000–30,000 words gives a better chance.

## License

[MIT](LICENSE) · If this skill helps you, a ⭐ is appreciated.
