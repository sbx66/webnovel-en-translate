"""Build long, non-repeating chapter text for tests (pasting one sample N times now fails QA on purpose)."""

import random

NAMES = ["Tess", "Ravi", "Felix", "Mrs. Novak", "Omar", "Dale"]
THINGS = ["receipt", "helmet", "ladder", "kettle", "ledger", "scooter", "lantern", "crate", "stapler", "blanket",
          "radio", "wrench", "suitcase", "bucket", "clipboard", "mattress", "toaster", "umbrella", "printer", "bicycle"]
PLACES = ["loading dock", "laundromat", "stairwell", "corner store", "parking lot", "kitchen", "bus shelter",
          "pawn shop", "rooftop", "basement", "garage", "alley", "lobby", "diner", "clinic"]
VERBS = ["dragged", "kicked", "folded", "counted", "dropped", "hid", "sold", "washed", "borrowed", "repaired",
         "mailed", "stacked", "weighed", "traded", "painted"]
SPEECH = ["You owe me for the {t}", "Nobody leaves the {p} until I see that {t}", "I sold my {t} for less than this",
          "Did you check behind the {p}", "Bring the {t} back by {n}", "That {t} was never yours",
          "They closed the {p} at {n}", "Pay {n} bucks or walk", "My cousin runs the {p}", "Forget the {t}"]
NARRATION = ["He {v} the {t} near the {p}.", "Cold air came off the {p}, and the {t} rattled.",
             "Owen {v} {n} coins, then {v2} the {t} because nobody at the {p} would take it for free.",
             "A bus went by.", "The {t} smelled of diesel.", "His account showed ${n}.",
             "Somebody had {v} a {t} across the {p} during the night, and the manager wanted a name.",
             "{who} laughed.", "Rain ran down the {p} wall.", "It took {n} minutes to find the {t}."]


def story(seed, min_words=1300, ending=None):
    rng = random.Random(seed)

    def fill(s):
        return s.format(t=rng.choice(THINGS), p=rng.choice(PLACES), n=rng.randint(3, 999),
                        v=rng.choice(VERBS), v2=rng.choice(VERBS), who=rng.choice(NAMES))

    paras = []
    while sum(len(p.split()) for p in paras) < min_words:
        paras.append(f'"{fill(rng.choice(SPEECH))}," {rng.choice(NAMES)} said. ' + fill(rng.choice(NARRATION)))
        paras.append(" ".join(fill(s) for s in rng.sample(NARRATION, 3)))
    if ending:
        paras.append(ending)
    return "\n\n".join(paras) + "\n"
