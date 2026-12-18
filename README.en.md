<div align="center">

# 📖 webnovel-en-translate

**An Agent Skill for writing and translating English web novels for Webnovel / Inkstone**

Chinese → English translation · Original English writing · Male Lead / Female Lead channels

From the first outline to the contract application, with built-in QA and review tools

<br>

![version](https://img.shields.io/badge/version-2.3-4F46E5?style=for-the-badge)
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
| 🔍 **QA suite** | 0–100 AI-tell score, 0–100 reader-appeal score, volume report, translation alignment, story-bible consistency, character voice check |
| 📚 **Continuity** | A Story Bible with pronoun locks, style fingerprint, ledger and foreshadowing, updated after every chapter and compressed every 10 chapters |
| 📝 **Review** | Six-viewpoint review per chapter (GO / revise / rewrite) and a 100-point Inkstone contract assessment at Ch.3, 4k and 20k words |
| 📈 **Publishing** | Paste-ready text for Inkstone, buffer and daily-update tracking, synopsis, titles, contract form, cover prompts, reader-comment analysis |

## Quick start

```bash
# Install (Claude Code shown; for Gemini CLI use ~/.gemini/config/skills/)
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.claude/skills/webnovel-en-translate
cd ~/.claude/skills/webnovel-en-translate

# Start a book
python3 scripts/init_book.py "My System Novel" --mode original --channel ml --dir ~/Desktop
```

Then ask your agent:

> 💬 Use webnovel-en-translate to write Chapter 1 of a male-lead urban system novel. Start with a beat sheet.

Check what it wrote:

```bash
python3 scripts/qa_check.py ~/Desktop/my-system-novel/chapters/
```

No dependencies: every script uses only the Python standard library.

## Scripts

| Script | What it checks or does | When |
| :--- | :--- | :--- |
| `init_book.py` | Book scaffold: story bible, outline, pitch pack, glossary, config | New book |
| `qa_check.py` | AI tells, reader appeal, pacing, formatting; volume report for a folder | Every chapter |
| `align_check.py` | Numbers, glossary terms and omissions between Chinese source and English draft | Every translated chapter |
| `bible_check.py` | Unrecorded names, pronouns that contradict the gender lock | Every chapter |
| `voice_check.py` | Characters whose dialogue sounds the same | Every 10 chapters |
| `format_inkstone.py` | Strips Markdown and normalizes quotes for pasting into Inkstone | Before publishing |
| `schedule.py` | Buffer days, daily word floor, contract milestones, paywall countdown | Daily |
| `build_exports.py` | Bundles the skill for ChatGPT / Gemini / DeepSeek / Kimi web apps | Web chat use |

Run the tests with `python3 -m unittest discover tests`.

## Scores

**AI-tell score** (lower is better): ≤ 25 pass · 26–35 edit · > 35 rewrite.
It works in four layers (words, sentence skeleton, rhythm, POV) and looks for patterns such as *"It's not X, it's Y"*, *"One builds a business. The other builds a graveyard."*, *"That's the real unlock."*, emotion labels like *"a mix of anger and grief"*, metronome rhythm (every sentence 15–25 words), stock words (*delve, tapestry, quietly*), overused AI names (*Elara, Lyra, Voss*) and leftover assistant text.

**Reader-appeal score** (higher is better):

| Part | Points | Full marks when |
| :--- | :---: | :--- |
| Opening hook | 20 | Conflict, dialogue or a hard number in the first two paragraphs |
| Ending hook | 25 | The last 60 words land on a threat, reveal, question or system prompt |
| Payoff density | 20 | 3+ payoff beats per 1,000 words (rewards, reactions, status flips) |
| Dialogue balance | 15 | 25–60% of words in dialogue |
| Mobile readability | 20 | Short paragraphs, no walls of text |

A ≥ 85 (first three chapters and the paywall chapter) · B ≥ 70 (daily chapters) · C ≥ 55 · D < 55.

> [!NOTE]
> Both scores are heuristics for finding problems fast. The six-viewpoint review has the final say.

## FAQ

**Does Webnovel ban AI-assisted writing?**
As of December 2026 we found no public Webnovel / Inkstone rule on author AI use; check Inkstone announcements. The practical risk is readers calling a book "AI-written" in comments, which is why every chapter goes through QA.

**When can I apply for a contract?**
The button unlocks at 12,000 words. Applying at 20,000–30,000 words gives a better chance.

## License

[MIT](LICENSE) · If this skill helps you, a ⭐ is appreciated.
