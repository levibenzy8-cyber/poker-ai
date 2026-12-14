"""Outs, pot odds and EV: the decision math.

Everything here is a few lines of arithmetic, on purpose. The point is to be
able to do each formula in your head at the table (or in an interview).

Worked example used throughout (also in the README):
    Pot is $100. Villain bets $50. Pot is now $150 and it costs you $50.
    Pot odds = 50 / (150 + 50) = 25%  -> you need more than 25% equity to call.
    With a flush draw on the flop (9 outs) you have ~35% by the river.
    EV(call) = 0.35 * 200 - 50 = +$20  -> call.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from engine.cards import FULL_DECK, card_str
from engine.evaluator import category, evaluate


# ---------- outs ----------

def outs_vs(hero: list[int], villain: list[int], board: list[int]) -> list[int]:
    """Next cards that put hero AHEAD (strictly) of villain.

    Only defined on the flop or turn (3 or 4 board cards). If hero is
    already ahead, this lists cards that keep hero ahead.
    """
    if len(board) not in (3, 4):
        raise ValueError("outs need a flop or turn")
    used = set(hero + villain + board)
    outs = []
    for c in FULL_DECK:
        if c in used:
            continue
        if evaluate(hero + board + [c]) > evaluate(villain + board + [c]):
            outs.append(c)
    return outs


def improving_cards(hero: list[int], board: list[int]) -> dict[str, list[int]]:
    """Group next cards by the hand category they improve hero to.

    Example: Ah Kh on 7h 2h 9c -> {'Flush': [9 cards], 'Pair': [6 cards]}.
    Doesn't look at an opponent, so these are 'raw' outs. A card that only
    pairs the board (e.g. a 7 on a 7-high board) is skipped below a straight:
    it improves everyone's hand equally, so it isn't really an out.
    """
    from engine.evaluator import CATEGORY_NAMES, STRAIGHT

    board_ranks = {c >> 2 for c in board}

    used = set(hero + board)
    now = category(evaluate(hero + board))
    groups: dict[str, list[int]] = {}
    for c in FULL_DECK:
        if c in used:
            continue
        new = category(evaluate(hero + board + [c]))
        if new > now and (new >= STRAIGHT or (c >> 2) not in board_ranks):
            groups.setdefault(CATEGORY_NAMES[new], []).append(c)
    return groups


# ---------- probability of hitting ----------

def hit_probability(outs: int, unseen: int, cards_to_come: int) -> float:
    """Exact chance at least one out comes.

    Easier to count the opposite: P(miss every card) =
        C(unseen - outs, k) / C(unseen, k)
    Flop, 9 outs, 47 unseen, 2 cards: 1 - (38/47)(37/46) = 34.97%
    """
    return 1 - math.comb(unseen - outs, cards_to_come) / math.comb(unseen, cards_to_come)


def rule_of_2_and_4(outs: int, cards_to_come: int) -> float:
    """Mental shortcut: outs x 4% with two cards to come, outs x 2% with one."""
    return min(1.0, outs * (0.04 if cards_to_come == 2 else 0.02))


def rule_vs_exact_table(max_outs: int = 20) -> list[tuple[int, float, float, float, float]]:
    """(outs, rule-of-4, exact flop->river, rule-of-2, exact turn->river) per outs count."""
    return [
        (n, rule_of_2_and_4(n, 2), hit_probability(n, 47, 2),
         rule_of_2_and_4(n, 1), hit_probability(n, 46, 1))
        for n in range(1, max_outs + 1)
    ]


# ---------- pot odds and EV ----------

def pot_odds(pot: float, to_call: float) -> float:
    """Equity needed to break even on a call.

    pot = everything in the middle INCLUDING the villain's bet.
    You risk `to_call` to win `pot`, so you need to_call / (pot + to_call).
    """
    return to_call / (pot + to_call)


def ev_call(equity: float, pot: float, to_call: float) -> float:
    """EV of calling, measured against folding (folding = $0 from here on).

    Win: you collect the whole final pot (pot + your call).
    Either way, you've paid `to_call`.
        EV = equity * (pot + to_call) - to_call
    """
    return equity * (pot + to_call) - to_call


def ev_raise(equity: float, pot: float, to_call: float, raise_to: float, fold_equity: float) -> float:
    """EV of raising, with a simple model.

    You put in `raise_to` chips total for this decision (it must exceed to_call).
    - Villain folds with probability `fold_equity`: you win `pot` right away.
    - Otherwise villain calls the extra (raise_to - to_call), no more betting,
      and you get your equity share of the final pot:
            final pot = pot + raise_to + (raise_to - to_call)
            EV if called = equity * final pot - raise_to
    Simplification: no re-raises and no later streets. Good enough to see
    why fold equity makes semi-bluffs profitable.
    """
    if raise_to <= to_call:
        raise ValueError("raise_to must be more than to_call")
    final_pot = pot + raise_to + (raise_to - to_call)
    ev_if_called = equity * final_pot - raise_to
    return fold_equity * pot + (1 - fold_equity) * ev_if_called


@dataclass
class Advice:
    equity: float
    pot: float
    to_call: float
    pot_odds: float
    ev: dict[str, float]
    best: str
    explanation: str


def advise(equity: float, pot: float, to_call: float,
           raise_to: float | None = None, fold_equity: float = 0.0) -> Advice:
    """EV of fold / call / (raise) and a plain-English explanation of each number."""
    odds = pot_odds(pot, to_call)
    ev = {"fold": 0.0, "call": ev_call(equity, pot, to_call)}
    if raise_to is not None:
        ev["raise"] = ev_raise(equity, pot, to_call, raise_to, fold_equity)
    best = max(ev, key=ev.get)

    lines = [
        f"Pot is ${pot:g} and it costs ${to_call:g} to call.",
        f"Pot odds: {to_call:g} / ({pot:g} + {to_call:g}) = {odds:.1%}. "
        f"You need more than {odds:.1%} equity to call.",
        f"Your equity is {equity:.1%}, which is "
        + ("MORE" if equity > odds else "LESS")
        + " than you need.",
        f"EV(call) = {equity:.3f} x {pot + to_call:g} - {to_call:g} = {ev['call']:+.2f}",
        "EV(fold) = 0 (you lose nothing more, but win nothing).",
    ]
    if raise_to is not None:
        final_pot = pot + 2 * raise_to - to_call
        lines.append(
            f"EV(raise to {raise_to:g}) = {fold_equity:.0%} x {pot:g}"
            f" + {1 - fold_equity:.0%} x ({equity:.3f} x {final_pot:g} - {raise_to:g})"
            f" = {ev['raise']:+.2f}"
        )
    lines.append(f"Best: {best.upper()} ({ev[best]:+.2f} per decision).")
    return Advice(equity, pot, to_call, odds, ev, best, "\n".join(lines))


def describe_outs(cards: list[int]) -> str:
    return " ".join(card_str(c) for c in cards)
