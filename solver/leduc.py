"""Leduc Hold'em: the next step up from Kuhn.

RULES
  Deck: J J Q Q K K (6 cards, two of each rank).
  Each player antes 1 and gets one private card.
  Round 1: betting, bet size 2. Then one public card is dealt (the board).
  Round 2: betting, bet size 4.
  At most 2 bets per round (a bet and one raise). Player 1 acts first in
  both rounds.
  Showdown: if your card pairs the board you win; otherwise higher card
  wins; same rank = split.

ACTIONS
  'c' = check or call, 'r' = bet or raise, 'f' = fold (only when facing a bet).

SIZE
  Kuhn has 12 information sets and 24 decision nodes; Leduc has 288
  information sets (24x more) and 3,780 decision nodes. Small enough to solve exactly, big enough
  that you can watch CFR+ beat vanilla CFR.

STATE
  (cards, board, history)
    cards   = (p1 card, p2 card) as ids 0..5 (rank = id // 2: 0=J, 1=Q, 2=K)
    board   = card id or None
    history = tuple of round strings, e.g. ('rc', 'cr')
"""

from __future__ import annotations

RANK_NAMES = "JQK"
BET_SIZE = (2, 4)
MAX_RAISES = 2
ANTE = 1


def rank(card: int) -> int:
    return card // 2


def round_over(h: str) -> bool:
    """A round ends with a check/call that answers something: 'cc', 'rc', 'crc', 'rrc', 'crrc'."""
    return len(h) >= 2 and h[-1] == "c"


def contributions(history: tuple[str, ...]) -> list[int]:
    """Chips each player has put in, e.g. ('rc',) -> [3, 3]."""
    put = [ANTE, ANTE]
    for rnd, h in enumerate(history):
        for i, a in enumerate(h):
            me = i % 2
            if a == "c":
                put[me] = put[1 - me]
            elif a == "r":
                put[me] = put[1 - me] + BET_SIZE[rnd]
    return put


def showdown_winner(cards: tuple[int, int], board: int) -> int:
    """0 or 1 for the winner, -1 for a split."""
    a, b, x = rank(cards[0]), rank(cards[1]), rank(board)
    if a == x:
        return 0
    if b == x:
        return 1
    if a == b:
        return -1
    return 0 if a > b else 1


class LeducGame:
    name = "Leduc"

    def initial_state(self):
        return ((), None, ("",))

    def is_chance(self, state) -> bool:
        cards, board, history = state
        if len(cards) < 2:
            return True
        return board is None and len(history) == 1 and round_over(history[0])

    def chance_outcomes(self, state):
        cards, board, history = state
        if len(cards) < 2:
            deals = [(a, b) for a in range(6) for b in range(6) if a != b]
            return [(d, 1 / 30) for d in deals]
        left = [c for c in range(6) if c not in cards]
        return [(c, 1 / 4) for c in left]

    def next_state(self, state, action):
        cards, board, history = state
        if len(cards) < 2:
            return (action, None, ("",))
        if self.is_chance(state):
            return (cards, action, history + ("",))
        return (cards, board, history[:-1] + (history[-1] + action,))

    def is_terminal(self, state) -> bool:
        cards, board, history = state
        if len(cards) < 2:
            return False
        if history[-1].endswith("f"):
            return True
        return len(history) == 2 and round_over(history[1])

    def utility(self, state) -> float:
        cards, board, history = state
        put = contributions(history)
        h = history[-1]
        if h.endswith("f"):
            folder = (len(h) - 1) % 2
            return -put[0] if folder == 0 else put[1]
        w = showdown_winner(cards, board)
        if w == -1:
            return 0.0
        return put[1] if w == 0 else -put[0]

    def player(self, state) -> int:
        return len(state[2][-1]) % 2

    def actions(self, state):
        h = state[2][-1]
        facing_bet = h.endswith("r")
        if facing_bet:
            return ["f", "c", "r"] if h.count("r") < MAX_RAISES else ["f", "c"]
        return ["c", "r"]

    def infoset(self, state) -> str:
        """What the player to act knows: own card, board (if any), all betting.
        e.g. 'K|Q:rc/r' = I hold a K, board is a Q, round 1 went bet-call,
        round 2 opponent bet."""
        cards, board, history = state
        me = len(history[-1]) % 2
        b = RANK_NAMES[rank(board)] if board is not None else ""
        return f"{RANK_NAMES[rank(cards[me])]}|{b}:{'/'.join(history)}"
