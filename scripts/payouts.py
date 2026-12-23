#!/usr/bin/env python3
"""Read the system's money straight from the panels: spend x multiplier = pending -> delivered.

  python3 scripts/payouts.py <book_dir or chapters_dir> [--json] [--strict]

Understands panels such as
  [Tip: $20.00. Source: own money.]
  [Tier: Silver (1,000x). Pending: $20,000.00.]
  [Funds delivered.]
  [Pending: $60,318.00. Delivered on deposit.]

Reports FAIL when spend x multiplier is not the pending amount, and REVIEW for money that never arrives, a pending
amount that changes on the way, or two panel wordings for the same thing. It only covers the system's money: rent,
lunches and other everyday spending never appear in a panel, so keep those in the notes. Never writes to the book.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_check  # noqa: E402
import bible_check  # noqa: E402

PANEL = re.compile(r"\[([^\[\]\n]{2,400})\](?!\()")
AMOUNT = r"\$\s?(\d[\d,]*(?:\.\d+)?)"
SPEND = re.compile(r"^(Tip|Amount|Spent|Spend|Spending|Purchase|Expense|Cost)\s*:\s*" + AMOUNT, re.I)
# Must open the panel or a sentence in it; "$12.50 × 10,000" is the sum being done, not its result.
# "Payout" is left out on purpose: delivery and job panels use it for ordinary pay.
PENDING = re.compile(r"(?:^|[.;]\s*)((?:Total |Current )?(?:Pending|Rebate|Cashback|Return))\s*:\s*" + AMOUNT + r"(?![\d.,]*\s*[x×*]\s*\d)", re.I)
TIER = re.compile(r"\bTier\s*:\s*([A-Z][\w' -]*?)\s*(?:\(\s*([\d,]+)\s*[x×]\s*\)|[.\]]|$)", re.I)
TIER_LINE = re.compile(r"^([A-Z][\w' ]+?)\s*(?:[—–-]\s*|\()\s*([\d,]+)\s*[x×]", re.I)
TIMES = re.compile(AMOUNT + r"\s*[x×*]\s*([\d,]+)", re.I)
MULTIPLIER = re.compile(r"\b(?:Multiplier|Rate)\s*:\s*([\d,]+)\s*[x×]?", re.I)
DELIVERED = re.compile(r"\b(?:funds|money|payment|cash|rebate|cashback|reward)s?\s+(?:have been |has been |was |were )?(?:delivered|received|credited|deposited|transferred|arrived)\b", re.I)
DELIVERED_ON = re.compile(r"\b(?:delivered|released|payable)\s+(?:on|upon)\s+\w+", re.I)
SOURCE = re.compile(r"\bSource\s*:\s*(.+?)\.?$", re.I)
OPEN_LIMIT = 3  # chapters a payout may stay pending before it is worth asking


def num(s):
    return round(float(s.replace(",", "")), 2)


def money(v):
    return f"${v:,.2f}"


def read_panels(chapters):
    """[(chapter, line number, panel text)] in reading order."""
    out = []
    for n, text in chapters:
        for i, line in enumerate(text.splitlines(), 1):
            if not line.lstrip().startswith("#"):
                out += [(n, i, m.group(1).strip()) for m in PANEL.finditer(line)]
    return out


def _tier_rates(panels):
    rates = {}
    for _, _, p in panels:
        for pat in (TIER, TIER_LINE):
            m = pat.search(p)
            if m and m.group(2):
                rates.setdefault(m.group(1).strip().lower(), int(m.group(2).replace(",", "")))
    return rates


def trace(chapters):
    """Follow every payout through the panels. chapters: [(number, text)] in reading order."""
    panels = read_panels(chapters)
    rates = _tier_rates(panels)
    rows, problems, words = [], [], {}
    spend = rate = tier = None
    last_source = None
    waiting = None  # the delivery whose Source panel has not been seen yet

    def note(kind, ch, line, msg):
        problems.append({"level": kind, "chapter": ch, "line": line, "message": msg})

    def wording(concept, label, ch):
        words.setdefault(concept, {}).setdefault(label, []).append(ch)

    def settle(ch, line):
        """A plain 'Funds delivered': confirm a payout handed over as a check or pay the oldest open one."""
        unconfirmed = [r for r in rows if r["status"] == "on hand"]
        still_open = [r for r in rows if r["status"] == "pending"]
        if still_open:
            r = still_open[0]
        elif unconfirmed:
            r = unconfirmed[-1]
        else:
            note("REVIEW", ch, line, "funds are delivered, but no payout is pending")
            return None
        r.update(status="delivered", delivered=ch)
        return r

    for ch, line, p in panels:
        s = SPEND.search(p)
        if s:
            if spend and spend["pending"] is None and spend["rate"]:
                note("REVIEW", spend["chapter"], spend["line"], f"{money(spend['spend'])} was returned, but no pending amount is shown")
            spend = {"chapter": ch, "line": line, "spend": num(s.group(2)), "rate": None, "tier": None, "pending": None}
            rate = tier = None
            wording("spend", s.group(1).title(), ch)
        t = TIER.search(p)
        if t:
            tier = t.group(1).strip()
            rate = int(t.group(2).replace(",", "")) if t.group(2) else rates.get(tier.lower(), rate)
        x = TIMES.search(p)
        if x:
            rate = int(x.group(2).replace(",", ""))
            if spend and spend["pending"] is None and num(x.group(1)) != spend["spend"]:
                note("FAIL", ch, line, f"the panel multiplies ${x.group(1)}, but the spend was {money(spend['spend'])}")
        m = MULTIPLIER.search(p)
        if m:
            rate = int(m.group(1).replace(",", ""))
        if spend and spend["pending"] is None:
            spend.update(rate=rate, tier=tier)
        src = SOURCE.search(p)
        if src and not s and not PENDING.search(p):
            last_source = (ch, line, src.group(1).strip())
            if waiting and waiting["source"] is None:
                waiting["source"] = last_source[2]
                waiting = None
        q = PENDING.search(p)
        if q:
            value = num(q.group(2))
            wording("pending", q.group(1).capitalize(), ch)
            if spend and spend["pending"] is None:
                spend["pending"] = value
                row = {"chapter": ch, "line": line, "spend": spend["spend"], "tier": spend["tier"], "rate": spend["rate"],
                       "pending": value, "paid": value, "status": "pending", "delivered": None, "source": None}
                rows.append(row)
                if spend["rate"]:
                    want = round(spend["spend"] * spend["rate"], 2)
                    if abs(want - value) >= 0.01:
                        note("FAIL", ch, line, f"{money(spend['spend'])} x {spend['rate']:,} = {money(want)}, but the panel says {money(value)}")
                else:
                    note("REVIEW", ch, line, f"no multiplier found for {money(spend['spend'])} -> {money(value)}")
            else:  # the same payout shown again, e.g. on the bank check
                still_open = [r for r in rows if r["status"] == "pending"]
                same = next((r for r in still_open if abs(r["paid"] - value) < 0.01), None)
                row = same or (min(still_open, key=lambda r: abs(r["paid"] - value)) if still_open else None)
                if row is None:
                    if not any(abs(r["paid"] - value) < 0.01 for r in rows):
                        note("REVIEW", ch, line, f"{money(value)} is pending, but no spend led to it")
                elif not same:
                    gap = round(abs(value - row["paid"]), 2)
                    if not any(row["chapter"] <= n <= ch and gap in align_check.target_numbers(PANEL.sub(" ", x)) for n, x in chapters):
                        note("REVIEW", ch, line, f"pending {money(row['paid'])} from Ch.{row['chapter']} is now {money(value)}, "
                                                 f"and the text never mentions the {money(gap)} difference")
                    row["paid"] = value
                if row is not None and DELIVERED_ON.search(p):
                    row.update(status="on hand", delivered=ch)
                    if last_source and last_source[0] == ch:
                        row["source"] = last_source[2]
                    else:
                        waiting = row
            continue
        if DELIVERED.search(p):
            waiting = settle(ch, line)
            if waiting and waiting["source"]:
                waiting = None
            wording("delivered", re.sub(r"\s+", " ", DELIVERED.search(p).group(0)).capitalize(), ch)

    latest = max((n for n, _ in chapters), default=0)
    for r in rows:
        if r["status"] == "pending" and latest - r["chapter"] >= OPEN_LIMIT:
            note("REVIEW", r["chapter"], r["line"], f"{money(r['paid'])} is still pending {latest - r['chapter']} chapters later")
    for concept, labels in words.items():
        if len(labels) > 1:
            shown = "; ".join(f"\"{k}\" in Ch.{', '.join(map(str, sorted(set(v))))}" for k, v in labels.items())
            note("REVIEW", 0, 0, f"{len(labels)} wordings for the {concept} panel: {shown}")
    arrived = [r for r in rows if r["status"] != "pending"]
    return {
        "payouts": rows,
        "total_spent": round(sum(r["spend"] for r in rows), 2),
        "total_delivered": round(sum(r["paid"] for r in arrived), 2),
        "total_pending": round(sum(r["paid"] for r in rows if r["status"] == "pending"), 2),
        "problems": problems,
        "errors": [p for p in problems if p["level"] == "FAIL"],
    }


def before(chapters, number):
    """State of the system's money at the start of Chapter `number`, one line, or '' when the book has no payout panels."""
    t = trace([(n, x) for n, x in chapters if n < number])
    if not t["payouts"]:
        return ""
    open_rows = [f"{money(r['paid'])} from Ch.{r['chapter']}" for r in t["payouts"] if r["status"] == "pending"]
    last = t["payouts"][-1]
    return (f"System payouts so far: {len(t['payouts'])}, {money(t['total_delivered'])} delivered; "
            + ("still pending: " + ", ".join(open_rows) if open_rows else "nothing pending")
            + f". Last one: {money(last['spend'])} x {last['rate'] or '?'} in Ch.{last['chapter']}.")


def report_lines(t, table=True):
    if not t["payouts"]:
        return []
    out = [f"System payouts (from panels): {len(t['payouts'])} | delivered {money(t['total_delivered'])} | pending {money(t['total_pending'])}"]
    if table:
        out += ["", f"{'Ch':>4}  {'spend':>12}  {'x':>7}  {'pending':>14}  {'arrives':>14}  source"]
        for r in t["payouts"]:
            when = "not yet" if r["status"] == "pending" else f"Ch.{r['delivered']}" + (" (on hand)" if r["status"] == "on hand" else "")
            out.append(f"{r['chapter']:>4}  {money(r['spend']):>12}  {(format(r['rate'], ',') if r['rate'] else '?'):>7}  "
                       f"{money(r['paid']):>14}  {when:>14}  {(r['source'] or '')[:60]}")
        out.append("")
    for p in t["problems"]:
        where = f"Ch.{p['chapter']} L{p['line']}: " if p["chapter"] else ""
        out.append(f"  [{p['level']}] {where}{p['message']}")
    return out


def load_chapters(path):
    return [(align_check.chapter_no(f) or i, f.read_text(encoding="utf-8")) for i, f in enumerate(bible_check.chapter_files(path), 1)]


def main():
    ap = argparse.ArgumentParser(description="Trace system payouts through the panels")
    ap.add_argument("path", type=Path, help="book folder or chapters folder")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 when the arithmetic is wrong")
    a = ap.parse_args()
    if not a.path.exists():
        print(f"Not found: {a.path}", file=sys.stderr)
        return 2
    folder = next((a.path / d for d in ("正文", "chapters") if (a.path / d).is_dir()), a.path)
    t = trace(load_chapters(folder))
    if a.json:
        print(json.dumps(t, ensure_ascii=False, indent=2))
    else:
        print("\n".join(report_lines(t) or ["No payout panels found (looked for lines such as [Tip: $20.00.] and [Pending: $20,000.00.])"]))
    return 1 if a.strict and t["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
