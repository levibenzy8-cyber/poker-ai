"""Play agents against each other in Leduc and measure who wins.

Two ways to get the answer, and they must agree:

1. SIMULATE: deal N random hands, switching seats every hand (seat matters:
   player 1 is at a disadvantage), and average the chips won. Report a 95%
   confidence interval: mean ± 1.96 × (std dev / sqrt(N)).

2. EXACT: walk the whole game tree, weighting every outcome by its
   probability. No randomness, no error bars. Possible only because Leduc
   is small, and a great way to check the simulator.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from bot.agents import Agent
from solver.leduc import LeducGame
from solver.tree import CHANCE, TERMINAL, Node, build_tree

_ROOT: Node | None = None


def leduc_tree() -> Node:
    global _ROOT
    if _ROOT is None:
        _ROOT = build_tree(LeducGame())
    return _ROOT


def _sample(probs: list[float], rng: random.Random) -> int:
    x, total = rng.random(), 0.0
    for i, p in enumerate(probs):
        total += p
        if x < total:
            return i
    return len(probs) - 1


def play_hand(seat0: Agent, seat1: Agent, rng: random.Random) -> float:
    """Play one hand by walking the tree. Returns chips won by seat 0."""
    node = leduc_tree()
    seats = (seat0, seat1)
    while node.kind != TERMINAL:
        if node.kind == CHANCE:
            node = node.children[_sample(node.probs, rng)]
        else:
            agent = seats[node.player]
            node = node.children[_sample(agent.strategy(node.infoset, node.actions), rng)]
    return node.utility


@dataclass
class MatchResult:
    hero: str
    villain: str
    hands: int
    mean: float          # chips per hand for hero
    ci95: float          # half-width of the 95% confidence interval
    exact: float         # exact expected chips per hand

    @property
    def per100(self) -> float:
        return 100 * self.mean


def simulate(hero: Agent, villain: Agent, hands: int = 100_000, seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    total = total_sq = 0.0
    for i in range(hands):
        if i % 2 == 0:
            x = play_hand(hero, villain, rng)
        else:
            x = -play_hand(villain, hero, rng)
        total += x
        total_sq += x * x
    mean = total / hands
    sd = math.sqrt(max(total_sq / hands - mean * mean, 0.0))
    return mean, 1.96 * sd / math.sqrt(hands)


def exact_value(seat0: Agent, seat1: Agent, node: Node | None = None) -> float:
    """Exact expected chips for seat 0."""
    node = node or leduc_tree()
    if node.kind == TERMINAL:
        return node.utility
    if node.kind == CHANCE:
        return sum(p * exact_value(seat0, seat1, c) for p, c in zip(node.probs, node.children))
    agent = seat0 if node.player == 0 else seat1
    probs = agent.strategy(node.infoset, node.actions)
    return sum(p * exact_value(seat0, seat1, c) for p, c in zip(probs, node.children) if p > 0)


def exact_match(hero: Agent, villain: Agent) -> float:
    """Exact chips per hand for hero, averaged over both seats."""
    return (exact_value(hero, villain) - exact_value(villain, hero)) / 2


def match(hero: Agent, villain: Agent, hands: int = 100_000, seed: int = 0) -> MatchResult:
    mean, ci = simulate(hero, villain, hands, seed)
    return MatchResult(hero.name, villain.name, hands, mean, ci, exact_match(hero, villain))
