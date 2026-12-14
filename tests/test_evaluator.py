import random

import pytest

from engine.cards import Deck, card_str, make_card, parse_cards
from engine.evaluator import (
    FLUSH, FULL_HOUSE, HIGH_CARD, PAIR, QUADS, STRAIGHT, STRAIGHT_FLUSH,
    TRIPS, TWO_PAIR, category, evaluate, hand_name,
)
from tests.reference_evaluator import reference_evaluate


def score(text):
    return evaluate(parse_cards(text))


# ---------- cards ----------

def test_card_encoding():
    assert make_card("2c") == 0
    assert make_card("As") == 51
    assert make_card("Td") == 8 * 4 + 1
    assert make_card("10d") == make_card("Td")
    assert card_str(51) == "As"


def test_parse_rejects_duplicates_and_junk():
    with pytest.raises(ValueError):
        parse_cards("AsAs")
    with pytest.raises(ValueError):
        parse_cards("Xx")


def test_deck_deals_without_repeats():
    deck = Deck(exclude=parse_cards("AsKs"), rng=random.Random(0))
    assert len(deck) == 50
    deck.shuffle()
    dealt = deck.deal(50)
    assert len(set(dealt)) == 50
    assert make_card("As") not in dealt


# ---------- every category ----------

@pytest.mark.parametrize("hand, expected", [
    ("2c 5d 9h Jc Ks 3d 7h", HIGH_CARD),
    ("Ac Ad 9h Jc Ks 3d 7h", PAIR),
    ("Ac Ad 9h 9c Ks 3d 7h", TWO_PAIR),
    ("Ac Ad Ah 9c Ks 3d 7h", TRIPS),
    ("5c 6d 7h 8c 9s Kd 2h", STRAIGHT),
    ("2h 5h 9h Jh Kh 3d 7c", FLUSH),
    ("Ac Ad Ah 9c 9s 3d 7h", FULL_HOUSE),
    ("Ac Ad Ah As 9s 3d 7h", QUADS),
    ("5h 6h 7h 8h 9h Kd 2c", STRAIGHT_FLUSH),
])
def test_categories(hand, expected):
    assert category(score(hand)) == expected


def test_wheel_is_a_five_high_straight():
    wheel = score("Ac 2d 3h 4c 5s Kd Kh")
    six_high = score("2d 3h 4c 5s 6c Kd Kh")
    assert category(wheel) == STRAIGHT
    assert hand_name(wheel) == "Straight, 5 high"
    assert six_high > wheel


def test_steel_wheel_straight_flush():
    assert hand_name(score("Ah 2h 3h 4h 5h Kd Kc")) == "Straight Flush, 5 high"


def test_royal_flush_name():
    assert hand_name(score("Ts Js Qs Ks As 2d 3c")) == "Royal Flush"


def test_no_wraparound_straight():
    # Q-K-A-2-3 is NOT a straight
    assert category(score("Qc Kd Ah 2c 3s 8d 9h")) == HIGH_CARD


# ---------- tricky tiebreakers ----------

def test_kicker_decides_pairs():
    assert score("Ac Ad Kh 9c 7s 3d 2h") > score("Ac Ad Qh 9c 7s 3d 2h")


def test_three_pairs_uses_best_two_plus_best_kicker():
    # pairs of K, 9, 4 plus a Q: best hand is K-K-9-9-Q
    s = score("Kc Kd 9h 9c 4s 4d Qh")
    assert category(s) == TWO_PAIR
    assert s == score("Kc Kd 9h 9c Qh 3s 2d")


def test_two_trips_make_a_full_house():
    s = score("Kc Kd Kh 9c 9s 9d 2h")
    assert hand_name(s) == "Full House, Ks full of 9s"


def test_trips_plus_two_pairs_uses_higher_pair():
    assert hand_name(score("5c 5d 5h Kc Ks 9d 9h")) == "Full House, 5s full of Ks"


def test_flush_compares_all_five_cards():
    a = score("Ah Kh 9h 7h 3h 2c 2d")
    b = score("Ah Kh 9h 7h 2h 3c 3d")
    assert a > b  # fifth card 3 beats 2


def test_quads_kicker():
    assert score("9c 9d 9h 9s Ac 2d 3h") > score("9c 9d 9h 9s Kc Qd Jh")


def test_board_plays_is_a_tie():
    board = "Ts Js Qs Ks As"
    assert score("2c 3d " + board) == score("4h 5h " + board)


def test_six_card_straight_takes_the_top():
    assert hand_name(score("4c 5d 6h 7c 8s 9d 2h")) == "Straight, 9 high"


def test_five_and_six_card_hands_work():
    assert category(score("Ac Ad Kh Kc 7s")) == TWO_PAIR
    assert category(score("Ac Ad Ah Kc 7s 7d")) == FULL_HOUSE


# ---------- fuzz test against the slow reference evaluator ----------

def test_matches_reference_on_20000_random_pairs():
    """Random 7-card hands: the fast and slow evaluators must agree on
    which hand wins (or that it's a tie) every single time."""
    rng = random.Random(42)
    for _ in range(20_000):
        cards = rng.sample(range(52), 14)
        a, b = cards[:7], cards[7:]
        fast = (evaluate(a) > evaluate(b)) - (evaluate(a) < evaluate(b))
        ra, rb = reference_evaluate(a), reference_evaluate(b)
        slow = (ra > rb) - (ra < rb)
        assert fast == slow, f"{a} vs {b}"
        assert category(evaluate(a)) == ra[0]
