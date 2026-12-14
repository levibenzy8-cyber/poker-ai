"""Equity: what share of the pot each player wins on average.

Two ways to get it:

1. EXACT ENUMERATION: deal every possible remaining board, score every
   hand, and count. On the flop there are only C(45, 2) = 990 possible
   turn+river pairs, so this is instant. Preflop heads-up there are
   C(48, 5) = 1,712,304 boards, which takes a while in pure Python.

2. MONTE CARLO: deal N random boards and average. The answer is not exact,
   but its error shrinks like 1 / sqrt(N):
       N = 10,000   -> standard error ~ 0.4 percentage points
       N = 1,000,000 -> standard error ~ 0.04 points (100x the work for 10x
                        the accuracy)

"Equity" counts ties fairly: if 2 players split the pot, each gets 0.5.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from itertools import combinations

from engine.cards import FULL_DECK, cards_str
from engine.evaluator import evaluate

# Use exact enumeration when there are at most this many boards to check.
EXACT_LIMIT = 50_000


@dataclass
class EquityResult:
    equity: list[float]          # share of the pot per player, sums to 1
    win: list[float]             # fraction of boards each player wins outright
    tie: list[float]             # fraction of boards each player splits
    trials: int                  # boards checked
    method: str                  # "exact" or "monte carlo"
    std_error: list[float] = field(default_factory=list)  # 0 for exact

    def __str__(self) -> str:
        lines = [f"{self.method}, {self.trials:,} boards"]
        for i, eq in enumerate(self.equity):
            se = f" ± {1.96 * self.std_error[i] * 100:.2f}" if self.std_error and self.std_error[i] else ""
            lines.append(
                f"  player {i + 1}: equity {eq * 100:.2f}%{se}"
                f"  (win {self.win[i] * 100:.2f}%, tie {self.tie[i] * 100:.2f}%)"
            )
        return "\n".join(lines)


def _score_board(hands: list[list[int]], board: list[int], share: list[float],
                 wins: list[int], ties: list[int]) -> list[float]:
    """Score one complete board. Adds to share/wins/ties; returns this board's shares."""
    scores = [evaluate(h + board) for h in hands]
    best = max(scores)
    winners = [i for i, s in enumerate(scores) if s == best]
    portion = 1.0 / len(winners)
    result = [0.0] * len(hands)
    for i in winners:
        share[i] += portion
        result[i] = portion
        if len(winners) == 1:
            wins[i] += 1
        else:
            ties[i] += 1
    return result


def equity(
    hands: list[list[int] | None],
    board: list[int] | None = None,
    dead: list[int] | None = None,
    iterations: int = 100_000,
    method: str = "auto",
    seed: int | None = None,
) -> EquityResult:
    """Equity of each hand.

    hands: one 2-card list per player. Use None for "a random unknown hand"
           (then Monte Carlo is always used).
    board: 0, 3, 4 or 5 community cards already dealt.
    dead:  cards known to be out of the deck (folded, burned, etc.).
    method: "auto" (exact if cheap enough), "exact", or "monte carlo".
    """
    board = list(board or [])
    dead = list(dead or [])
    known = [c for h in hands if h for c in h]
    used = known + board + dead
    if len(set(used)) != len(used):
        raise ValueError(f"a card appears twice: {cards_str(used)}")
    if len(board) not in (0, 3, 4, 5):
        raise ValueError("board must have 0, 3, 4 or 5 cards")
    if len(hands) < 2:
        raise ValueError("need at least 2 players")

    remaining = [c for c in FULL_DECK if c not in set(used)]
    to_come = 5 - len(board)
    has_random_hand = any(h is None for h in hands)
    n_boards = math.comb(len(remaining), to_come)

    if method == "auto":
        method = "exact" if (not has_random_hand and n_boards <= EXACT_LIMIT) else "monte carlo"
    if method == "exact" and has_random_hand:
        raise ValueError("exact enumeration needs every hand known")

    n_players = len(hands)
    share = [0.0] * n_players
    wins = [0] * n_players
    ties = [0] * n_players

    if method == "exact":
        for runout in combinations(remaining, to_come):
            _score_board(hands, board + list(runout), share, wins, ties)
        n = n_boards
        std_error = [0.0] * n_players
    else:
        rng = random.Random(seed)
        n_random = sum(1 for h in hands if h is None)
        need = to_come + 2 * n_random
        sum_sq = [0.0] * n_players  # for the standard error
        for _ in range(iterations):
            drawn = rng.sample(remaining, need)
            filled, k = [], to_come
            for h in hands:
                if h is None:
                    filled.append(drawn[k : k + 2])
                    k += 2
                else:
                    filled.append(h)
            result = _score_board(filled, board + drawn[:to_come], share, wins, ties)
            for i, r in enumerate(result):
                sum_sq[i] += r * r
        n = iterations
        std_error = []
        for i in range(n_players):
            mean = share[i] / n
            variance = sum_sq[i] / n - mean * mean
            std_error.append(math.sqrt(max(variance, 0.0) / n))

    return EquityResult(
        equity=[s / n for s in share],
        win=[w / n for w in wins],
        tie=[t / n for t in ties],
        trials=n,
        method=method,
        std_error=std_error,
    )
