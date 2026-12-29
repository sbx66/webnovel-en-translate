#!/usr/bin/env python3
"""Build paste-ready exports for web AI (ChatGPT / Gemini / DeepSeek / Kimi).

Outputs:
  exports/system-prompt.md   - SKILL.md without front matter (use as system / custom instructions)
  exports/knowledge-pack.md  - all references merged into one file (upload as knowledge)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDER = [
    "official-rules.md", "after-contract.md", "auto-write.md", "payoff-engine.md", "chart-craft.md", "web-serials.md", "academies.md", "channels.md", "female-lead.md", "de-ai-rules.md", "dialogue.md",
    "examples.md", "glossary.md", "localization.md", "opening-templates.md", "golden-three-benchmarks.md",
    "outline-guide.md", "title-naming-guide.md", "deconstruct.md", "cover-guide.md", "pitch-templates.md",
    "webnovel-review.md", "manuscript-analysis.md", "story-bible.md",
]


def main():
    out = ROOT / "exports"
    out.mkdir(exist_ok=True)
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    skill = re.sub(r"^---\n.*?\n---\n", "", skill, count=1, flags=re.S)
    skill = re.sub(r"\]\(\./references/([\w.-]+)\)", r"](knowledge-pack.md#\1)", skill)
    (out / "system-prompt.md").write_text(
        "<!-- Paste into system prompt / custom instructions. Upload knowledge-pack.md as a file. -->\n" + skill,
        encoding="utf-8",
    )

    refs = ROOT / "references"
    names = ORDER + sorted(p.name for p in refs.glob("*.md") if p.name not in ORDER)
    parts = ["# Webnovel EN Knowledge Pack\n"]
    for n in names:
        p = refs / n
        if p.exists():
            parts.append(f"\n\n<!-- ===== {n} ===== -->\n<a id=\"{n}\"></a>\n\n" + p.read_text(encoding="utf-8"))
    (out / "knowledge-pack.md").write_text("".join(parts), encoding="utf-8")

    for f in ("system-prompt.md", "knowledge-pack.md"):
        print(f"exports/{f}: {(out / f).stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
