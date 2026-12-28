"""Tests for v4.6: what went wrong when the tools met two real manuscripts. All text here is invented."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import character_cards  # noqa: E402
import payouts  # noqa: E402
import title_check  # noqa: E402
import voice_check  # noqa: E402

SCENE = """# Chapter 1: Pier

Joss looked at Petra Lunde. He had never seen a ferry captain in a hat like that, and he said so to his brother.

"You're late," Petra said, tying her scarf.

Petra crossed the deck. She did not hurry. He watched her go.

Joss followed. He nearly fell.

Petra Lunde laughed at him. "I told you," Petra said, folding her map.

"Captain Lunde is right," said Joss, holding his hat.

"Ms. Lunde to you," Petra said. "I said no, and I meant it."

"Dr. Lunde, if we are counting," the mate said.
"""


class People(unittest.TestCase):
    def cards(self, text=SCENE, **kw):
        return {c["name"]: c for c in character_cards.discover_characters([("ch1.md", text)], min_mentions=2, **kw)}

    def test_a_woman_next_to_a_male_lead_stays_a_woman(self):
        got = self.cards(SCENE.replace("Ms. Lunde to you", "Lunde to you"))
        self.assertEqual((got["Petra Lunde"]["gender"], got["Joss"]["gender"]), ("she", "he"))

    def test_one_card_for_one_person(self):
        self.assertEqual(sorted(self.cards()), ["Joss", "Petra Lunde"])

    def test_a_family_shares_a_name(self):
        text = SCENE + "\n\nMr. Lunde waved. Mr. Lunde sat.\n\nAnders Lunde nodded. He sat down with his pipe.\n\nAnders shrugged. He lit his pipe.\n\nAnders smiled. He was done."
        got = self.cards(text)
        self.assertIn("Mr. Lunde", got["Anders Lunde"]["variants"])
        self.assertNotIn("Mr. Lunde", got["Petra Lunde"]["variants"])

    def test_words_inside_quotes_name_no_speaker(self):
        self.assertNotIn("Narrator (I)", voice_check.collect([SCENE]))
        self.assertEqual(voice_check.explicit_speaker('"Fine," I said.'), "Narrator (I)")


class Money(unittest.TestCase):
    BOOK = [(1, "[Affection: 15]\n\n[Investment Confirmed: $200.00 | Target: Petra]\n\n[Affection +5 → 20]\n\n[Multiplier Upgraded: 20x → 50x!]\n\n"
                "[Ding! $10,000.00 has been wired to your account. Source: Dividend.]\n\nAvailable Balance: $10,400.00."),
            (2, "[Investment Confirmed: $10.00 | Target: Petra]\n\n[Cashback Triggered: 50x → +$500.00 credited to your account.]\n\n[Affection -3 → 17]\n\nAvailable Balance: $10,850.00.")]

    def test_money_paid_at_once(self):
        r = payouts.trace(self.BOOK)
        self.assertEqual([(p["spend"], p["rate"], p["paid"], p["delivered"]) for p in r["payouts"]], [(200, 50, 10000, 1), (10, 50, 500, 2)])
        self.assertEqual(r["problems"], [])

    def broken(self, old, new):
        return " ".join(p["message"] for p in payouts.trace([(n, t.replace(old, new)) for n, t in self.BOOK])["problems"])

    def test_wrong_numbers_are_found(self):
        self.assertIn("$10.00 x 50 = $500.00", self.broken("+$500.00", "+$5,000.00"))
        self.assertIn("it was 21 before", self.broken("-3 → 17", "-3 → 18"))
        self.assertIn("is only $10,900.00", self.broken("$10,850.00", "$11,850.00"))


class Titles(unittest.TestCase):
    def test_a_new_sentence_starts_with_a_capital(self):
        self.assertEqual(title_check.check_title_case("She Said No. So I Paid in Secret"), [])
        self.assertEqual(title_check.check_title_case("A Pier? The Ferry Is Mine! And Now?"), [])
        self.assertTrue(title_check.check_title_case("She Went On Stage"))


if __name__ == "__main__":
    unittest.main()
