<div align="center">

# 📖 webnovel-en-translate

**An Agent Skill for writing and translating English web novels for Webnovel / Inkstone**

Automatic writing loop · Chinese → English translation · Original English writing · Male Lead / Female Lead channels

One sentence writes a chapter: plan the payoff, draft, four reviewers at once, revise, a new reader who knows nothing, and a submission pack at the end

<br>

![version](https://img.shields.io/badge/version-4.7-4F46E5?style=for-the-badge)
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
| 🤖 **Automatic loop** (`auto`) | Three payoff ideas, pick one → draft → reader, story, facts and English reviewers work at the same time and never see each other's notes → only what has evidence is changed → two blind readers compare every changed place, and what is not better goes back → a new reader who gets nothing but the text says where they would leave and what they want next → report. Resumes where it stopped |
| 🎯 **Payoff ledger** (`thrills`) | What readers are waiting for, what is overdue, which item to pay in the next five chapters; payoff libraries for both channels |
| ✍️ **Two modes** | `Translate`: trim filler and localize, then translate for meaning in two passes. `Original`: write a beat sheet, then draft natively in English (new books default to 1,500–2,000 words) |
| 📥 **Bring in an existing book** | `webnovel.py import` cuts one .txt/.md/.docx into chapters, has agents read it in parts, and builds character cards, a foreshadowing table, chapter summaries and a review; every entry is checked against the text and nothing is written before you agree. `--setup` does the cast and foreshadowing of a new book |
| 🎄 **Holiday mode** | `webnovel.py season` lists about 40 holidays by date; the next chapter grows out of the one you pick (background, main plot or side story), checked against the story's own calendar and your release schedule |
| 🎯 **Two channels** | `ML` (Male Lead: system, progression, urban power fantasy) and `FL` (Female Lead: romance, CEO, rebirth), each with its own tropes, pacing and red lines |
| 🔍 **QA suite** | 0–100 AI-tell score (with MATTR & sensory grounding), channel-aware 0–100 reader-appeal score, book & chapter title linter, translation alignment, story-bible & voice check, blind A/B comparison of drafts (`compare`) |
| 📚 **Continuity & Graph** | Auto-extracted draft character cards (`webnovel.py cards`), on-demand per-chapter card injection in `context`, foreshadowing debt & pacing-cooling tracker (`story_graph.py`), continuity notes fed into the next chapter, money-ledger and who-knows-what checks (`continuity`), system payouts traced from the panels (`payouts`), leftovers of the old version after an edit (`impact`) |
| 📝 **Review & Binge Audit** | **Golden Three opening checklist** (`golden3`), **1..N Binge-Read Subagent Map-Reduce Analyzer & Next-Arc Engine** (`analyze`), contract risk checklist against the published rejection reasons (`contract`, no invented score), visual `dashboard.html` |
| 📈 **Publishing** | Submission pack (`submit`): synopsis and form boxes checked against the published limits, chapters as paste-ready text, nothing is ever uploaded; buffer and daily-update tracking, synopsis, titles, contract form, cover prompts, reader-comment analysis, author-backend numbers explained in plain Chinese (`data`) |

## Quick start

```bash
# Install (Claude Code shown; for Gemini CLI use ~/.gemini/config/skills/)
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.claude/skills/webnovel-en-translate
cd ~/.claude/skills/webnovel-en-translate

# Update later: run `git pull` in this folder

# Start a book
python3 scripts/init_book.py "My System Novel" --mode original --channel ml --dir ~/Desktop
```

Then ask your agent (either open the **0–9 interactive feature menu** by simply naming the skill, or jump straight to a task):

> 💬 Open `webnovel-en-translate` *(shows project progress + numbered menu `[1]..[9]`)*
>
> 💬 Or direct: "Write the next chapter automatically." · "Keep going to 12,000 words, then build the submission pack." · "Review Chapter 5 and fix what is wrong."

Check what it wrote (or launch the interactive terminal menu with `webnovel.py`):

```bash
python3 scripts/webnovel.py ~/Desktop/my-system-novel          # 0-9 interactive menu
python3 scripts/webnovel.py auto ~/Desktop/my-system-novel --chapters 1  # one step at a time; run the command it prints until STATE: DONE
python3 scripts/webnovel.py context ~/Desktop/my-system-novel --chapter 1
python3 scripts/webnovel.py check ~/Desktop/my-system-novel
python3 scripts/webnovel.py titles ~/Desktop/my-system-novel --book-title "My System Novel"
python3 scripts/webnovel.py dashboard ~/Desktop/my-system-novel
```

No dependencies: every script uses only the Python standard library.

## The automatic loop

```bash
python3 scripts/webnovel.py auto BOOK --chapters 1                  # the next chapter
python3 scripts/webnovel.py auto BOOK --chapters 3                  # the next three
python3 scripts/webnovel.py auto BOOK --until-words 12000 --submit  # keep going, then build the submission pack
python3 scripts/webnovel.py auto BOOK --chapter 5                   # review and revise an existing chapter
python3 scripts/webnovel.py auto BOOK --chapter 5 --fix 1,3         # carry out decisions from the report
```

- The script never calls a model and never goes online. It prints one step, your agent does it, and the same command checks the answer.
- A quote that is not in the chapter voids the comment. A factual error needs a quote from both sides. A matter of taste needs two readers; what only one reviewer noticed is left for you to decide.
- At most two rounds. The old version is backed up.
- About 13 model tasks for Chapters 1–3, 11 for later ones, 6 with `--quick`. Use `--solo` if your tool cannot start separate agents.
- In a trial on one sample chapter (2026-12-23, two rounds) all three new readers would open the next chapter, eight places were changed, and one more was put back because the blind readers preferred the original. Simulated readers are kinder than real ones: use what they point at, not their yes.

## Scripts

| Script | What it checks or does | When |
| :--- | :--- | :--- |
| **`webnovel.py`** | **Unified CLI & 0–9 Interactive Menu (`auto`, `import`, `editor`, `season`, `thrills`, `submit`, `menu`, `init`, `doctor`, `check`, `golden3`, `analyze`, `cards`, `titles`, `context`, `dashboard`, `contract`, `continuity`, `payouts`, `impact`, `data`, `peers`, `compare`)** | **Primary entry point** |
| **`auto_write.py`** | **The loop: orders the steps, checks every quote, merges the reviews, runs the blind comparison, rolls back, writes the report** | **Every chapter** |
| **`season.py`** | **Holiday mode: lists holidays by date, checks the release schedule, and the next chapter grows out of the one you pick** | **Two weeks before a holiday** |
| **`thrills.py`** | **Payoff ledger and a plan for the next five chapters** | **Before planning a chapter** |
| **`submit_pack.py`** | **Checks synopsis and application form, builds the pack** | **Before applying** |
| `manuscript_analyze.py` | **Golden Three Add-to-Library funnel (0–100) + 1..N binge-read drop-off radar & subagent window planner** | **Ch.1–3 & arc reviews** |
| **`signed.py`** | **After the contract: premium, guarantee and Win-win dates, stock for privilege tiers and mass releases, where readers leave, task sheets for sorting comments and drafting author's notes. Never posts anything** | Once a week after signing |
| **`deai.py`** | **Reworks one chapter until worn-out habits are back to what published web novels do: marks each place, checks that figures, panels and names survive, counts again, at most three rounds. Better prose, not detector evasion** | A chapter reads machine-made |
| **`editor_check.py`** | **Reads up to 30 chapters in a row against the reasons in a real rejection letter: broken title promise, repeated scenes, voices that sound alike. Quotes, no score** | **Before applying, after a rejection** |
| **`import_book.py`** | **Existing book: cards, foreshadowing, summaries, review. New book (`--setup`): cast and foreshadowing** | **Old or new book** |
| `init_book.py` | Book scaffold or `--bind` existing English/Chinese project folder | New or existing book |
| `qa_check.py` | AI tells, channel-aware reader appeal, MATTR, unified hooks, volume report | Every chapter |
| `character_cards.py` | Auto-discovers unrecorded living characters & writes draft `.md` cards with dialogue samples | New recurring cast |
| `title_check.py` | Book title checks (42-char mobile preview; the score is a hint and did not track votes on 60 charting books) & chapter title cliché/spoiler/Title Case linter | Naming & every chapter |
| `story_graph.py` | Overdue/due-soon foreshadowing debt, 3-chapter dry-streak cooling, dormant characters | Every chapter / arc |
| `align_check.py` | Numbers, glossary terms and omissions between Chinese source and English draft | Every translated chapter |
| `bible_check.py` | Unrecorded names, gender-lock conflicts, dead-character reappearances (file or folder) | Every chapter |
| `continuity.py` | Ledger arithmetic, secrets spoken too early, notes that no longer match the text, one-chapter evidence sheet | Every chapter |
| `payouts.py` | Reads system panels: spend × multiplier = pending → delivered; wrong sums fail, money that never arrives is listed | Every chapter of a system novel |
| `revision_impact.py` | Compares an edited chapter with its backup, then lists notes, outline and chapters that still use the old amount, time, name or line | After editing an old chapter |
| `reader_data.py` | Author-backend tables: where readers leave compared with neighbouring chapters, week over week, before and after a change (report is in Chinese) | Weekly, from two weeks after launch |
| [`web-serials.md`](references/web-serials.md) | What 105 chapters of six well-known translated web novels do in their first 30 chapters |
| [`after-contract.md`](references/after-contract.md) | After signing: going premium, privilege tiers, keeping readers, answering comments, finding new readers; each rule with its source and age |
| [`academies.md`](references/academies.md) | What the author guides of Wattpad, GoodNovel and MegaNovel teach: goal and stakes, building a face-slap arc, where to cut a chapter, applying elsewhere |
| [`chart-craft.md`](references/chart-craft.md) | Craft notes from reading six charting male-lead books: openings, introducing the system, seven chapter endings, lines readers comment on. Feeds the chapter brief (notes are in Chinese) | Outlining and drafting Ch.1–10 |
| `peers.py` | Compares opening length, first system scene, paywall chapter, pace, titles and tags with a dated sample of charting male-lead books (measurements only, no text; report is in Chinese) | New book, after Ch.3, choosing the paywall |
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
| Ending hook | 25 | The scene is left open; an ending the script cannot classify is not marked down, a person reads it |
| Payoff density | 20 | 3+ payoff beats per 1,000 words in chapters with system panels, 1+ in others. In female-lead books only events between people count, not words such as Alpha or mate |
| Dialogue balance | 15 | 10–70% of words in dialogue (male lead), 25–60% (female lead) |
| Mobile readability | 20 | Short paragraphs, no walls of text |

A ≥ 85 · B ≥ 70 · C ≥ 55 · D < 55.

> [!NOTE]
> Both scores are heuristics for finding problems fast. Independent reviewers, blind comparison and real readers have the final say.

## FAQ

**Does Webnovel ban AI-assisted writing?**
Not entirely. A WebNovel editor said on 2026-09-20 that AI may help with grammar, ideas and plot directions, but **a book that is almost entirely AI-generated with little human editing will not be signed** ([interview](https://inkstone.webnovel.com/academy/article/969358232751636480)). "Suspected AI" is also a listed reason for rejection ([source](https://inkstone.webnovel.com/academy/article/769937348758011904)). Earlier versions of this page said no public rule existed; that was wrong. Treat what the loop writes as a draft: read all of it, rewrite what is not yours, and answer the form truthfully. This skill removes writing that readers dislike; it does not help to get past detectors.

**Can it submit for me?**
It takes you to a ready pack. Logging in, the human check and the final click are yours. An agent with a browser can fill in the fields and stop before the submit button.

**When can I apply for a contract?**
The official minimum is 12,000 words. An update at least every two days is expected while the application is open, so a few chapters in reserve help.

## License

[MIT](LICENSE) · If this skill helps you, a ⭐ is appreciated.
