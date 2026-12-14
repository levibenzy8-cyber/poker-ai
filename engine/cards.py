"""Cards and decks.

A card is stored as one small integer from 0 to 51:

    card = rank * 4 + suit

    rank: 0 = '2', 1 = '3', ..., 8 = 'T', 9 = 'J', 10 = 'Q', 11 = 'K', 12 = 'A'
    suit: 0 = clubs, 1 = diamonds, 2 = hearts, 3 = spades

Example: the ace of spades is 12 * 4 + 3 = 51, the two of clubs is 0.

Why integers instead of a Card class? The evaluator looks at millions of
cards, and pulling a rank out of an int (card // 4) is much faster than
reading an attribute off an object. We still print them as "As", "Td", ...
"""

from __future__ import annotations

import random

RANKS = "23456789TJQKA"
SUITS = "cdhs"
SUIT_SYMBOLS = {"c": "♣", "d": "♦", "h": "♥", "s": "♠"}

FULL_DECK = list(range(52))


def make_card(text: str) -> int:
    """'As' -> 51, 'Td' -> 33. Accepts '10' for ten and any letter case."""
    text = text.strip()
    if text[:2] == "10":
        text = "T" + text[2:]
    if len(text) != 2:
        raise ValueError(f"bad card {text!r}: use rank + suit, like 'As' or 'Td'")
    rank_char, suit_char = text[0].upper(), text[1].lower()
    if rank_char not in RANKS or suit_char not in SUITS:
        raise ValueError(f"bad card {text!r}")
    return RANKS.index(rank_char) * 4 + SUITS.index(suit_char)


def parse_cards(text: str | list[str]) -> list[int]:
    """'As Kd' or 'AsKd' or ['As', 'Kd'] -> [51, 45]."""
    if isinstance(text, list):
        return [make_card(t) for t in text]
    text = text.replace(" ", "").replace(",", "")
    if len(text) % 2:
        raise ValueError(f"can't split {text!r} into 2-character cards")
    cards = [make_card(text[i : i + 2]) for i in range(0, len(text), 2)]
    if len(set(cards)) != len(cards):
        raise ValueError(f"duplicate card in {text!r}")
    return cards


def rank_of(card: int) -> int:
    return card // 4


def suit_of(card: int) -> int:
    return card % 4


def card_str(card: int) -> str:
    return RANKS[card // 4] + SUITS[card % 4]


def cards_str(cards: list[int]) -> str:
    return " ".join(card_str(c) for c in cards)


class Deck:
    """A deck you can shuffle and deal from, minus any cards already in use."""

    def __init__(self, exclude: list[int] | None = None, rng: random.Random | None = None):
        used = set(exclude or [])
        self.cards = [c for c in FULL_DECK if c not in used]
        self.rng = rng or random.Random()

    def shuffle(self) -> None:
        self.rng.shuffle(self.cards)

    def deal(self, n: int) -> list[int]:
        if n > len(self.cards):
            raise ValueError(f"only {len(self.cards)} cards left, asked for {n}")
        dealt, self.cards = self.cards[:n], self.cards[n:]
        return dealt

    def __len__(self) -> int:
        return len(self.cards)
