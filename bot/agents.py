"""Leduc agents: the CFR bot and simple baseline bots to test it against.

Every agent is just a function from (infoset, legal actions) to action
probabilities. That one shape lets us:
  - simulate hands (sample an action from the probabilities), and
  - compute the EXACT expected result of a matchup by walking the game tree,
    then check the simulation against it.

Infoset format (see solver/leduc.py): 'K|Q:rc/r' = I hold K, board is Q,
round 1 went bet-call, in round 2 the opponent bet.
"""

from __future__ import annotations

import json
from pathlib import Path

STRATEGY_FILE = Path(__file__).resolve().parent.parent / "results" / "leduc_strategy.json"


def _parse(infoset: str) -> tuple[str, str, str]:
    """'K|Q:rc/r' -> ('K', 'Q', 'r')  (my card, board, this round's betting)."""
    cards, history = infoset.split(":")
    mine, board = cards.split("|")
    return mine, board, history.split("/")[-1]


def _probs(actions: list[str], choice: str) -> list[float]:
    return [1.0 if a == choice else 0.0 for a in actions]


class Agent:
    name = "agent"

    def strategy(self, infoset: str, actions: list[str]) -> list[float]:
        raise NotImplementedError


class RandomAgent(Agent):
    name = "Random"

    def strategy(self, infoset, actions):
        return [1 / len(actions)] * len(actions)


class CallingStation(Agent):
    """Never folds, never raises: always check or call."""
    name = "Calling station"

    def strategy(self, infoset, actions):
        return _probs(actions, "c")


class Maniac(Agent):
    """Bets and raises whenever allowed, otherwise calls."""
    name = "Maniac"

    def strategy(self, infoset, actions):
        return _probs(actions, "r" if "r" in actions else "c")


class TightAgent(Agent):
    """A sensible human-style rule bot.

    Round 1: raise with K, call with Q, with J check and fold to a bet.
    Round 2: raise with a pair (my card = board), call with K, otherwise
    check and fold to a bet.
    """
    name = "Tight (rule-based)"

    def strategy(self, infoset, actions):
        mine, board, _ = _parse(infoset)
        if board:  # round 2
            strong, ok = mine == board, mine == "K"
        else:
            strong, ok = mine == "K", mine == "Q"
        if strong:
            choice = "r" if "r" in actions else "c"
        elif ok:
            choice = "c"
        else:
            choice = "f" if "f" in actions else "c"
        return _probs(actions, choice)


class CFRAgent(Agent):
    """Plays the CFR+ average strategy (a near-Nash equilibrium)."""
    name = "CFR bot"

    def __init__(self, policy: dict[str, list[float]] | None = None):
        if policy is None:
            policy = json.loads(STRATEGY_FILE.read_text())["policy"]
        self.policy = policy

    def strategy(self, infoset, actions):
        return self.policy[infoset]


class BestResponseAgent(Agent):
    """The perfect counter-strategy to ONE specific opponent.

    It reads the opponent's whole strategy, then at every decision picks the
    action with the highest expected value against it. Nobody can win more
    against that opponent, so it's the ceiling for "how exploitable is this
    bot?" Not a fair player: it needs to know the opponent's strategy.
    """

    def __init__(self, opponent: Agent):
        from bot.match import leduc_tree
        from solver.exploitability import best_response

        self.name = f"Best response to {opponent.name}"
        root = leduc_tree()
        opponent_policy = policy_of(opponent, root)
        self.choice: dict[str, int] = {}
        for seat in (0, 1):
            _, chosen = best_response(root, opponent_policy, seat)
            self.choice.update(chosen)

    def strategy(self, infoset, actions):
        return [1.0 if i == self.choice[infoset] else 0.0 for i in range(len(actions))]


def policy_of(agent: Agent, root) -> dict[str, list[float]]:
    """Ask an agent for its probabilities at every infoset in the tree."""
    policy, stack = {}, [root]
    while stack:
        node = stack.pop()
        if node.kind == 2 and node.infoset not in policy:
            policy[node.infoset] = agent.strategy(node.infoset, node.actions)
        stack.extend(node.children)
    return policy


BASELINES = [RandomAgent(), CallingStation(), Maniac(), TightAgent()]
