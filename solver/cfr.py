"""Generic CFR and CFR+ on a game tree (used for Leduc; works on Kuhn too).

Same idea as solver/kuhn.py, with two upgrades:

1. ALTERNATING UPDATES: each iteration walks the tree twice, once updating
   player 0's regrets and once updating player 1's.

2. CFR+ (Tammelin 2014), two small changes that converge much faster:
   - Regret matching+: after each update, clip negative regret to 0. An
     action that was bad for a long time can come back quickly once it
     starts being good, instead of digging out of a deep hole.
   - Linear averaging: iteration t counts t times in the average strategy,
     so the bad early iterations fade out.
"""

from __future__ import annotations

from solver.tree import CHANCE, TERMINAL, Node


class CFRSolver:
    def __init__(self, root: Node, plus: bool = False):
        self.root = root
        self.plus = plus
        self.regrets: dict[str, list[float]] = {}
        self.strategy_sums: dict[str, list[float]] = {}
        self.iteration = 0

    def _strategy(self, infoset: str, n_actions: int) -> list[float]:
        regrets = self.regrets.get(infoset)
        if regrets is None:
            regrets = self.regrets[infoset] = [0.0] * n_actions
            self.strategy_sums[infoset] = [0.0] * n_actions
        positive = [r if r > 0 else 0.0 for r in regrets]
        total = sum(positive)
        if total > 0:
            return [r / total for r in positive]
        return [1.0 / n_actions] * n_actions

    def _walk(self, node: Node, updating: int, reach_me: float, reach_others: float) -> float:
        """Expected value for `updating` player. reach_others includes chance."""
        if node.kind == TERMINAL:
            return node.utility if updating == 0 else -node.utility
        if node.kind == CHANCE:
            return sum(
                p * self._walk(child, updating, reach_me, reach_others * p)
                for p, child in zip(node.probs, node.children)
            )

        n = len(node.children)
        strategy = self._strategy(node.infoset, n)

        if node.player != updating:
            # Opponent's node: just average over their current strategy.
            # (No shortcut for s == 0: we still walk there so that every node
            # of every infoset is visited on every iteration.)
            return sum(
                s * self._walk(child, updating, reach_me, reach_others * s)
                for s, child in zip(strategy, node.children)
            )

        action_values = [
            self._walk(child, updating, reach_me * s, reach_others)
            for s, child in zip(strategy, node.children)
        ]
        value = sum(s * v for s, v in zip(strategy, action_values))

        # Don't change regrets yet: the same infoset shows up again at other
        # nodes (other opponent cards) in this same walk, and they must all
        # see the same strategy. Collect the changes and apply them after.
        delta = self._pending.setdefault(node.infoset, [0.0] * n)
        for a in range(n):
            delta[a] += reach_others * (action_values[a] - value)

        # My own reach is the same at every node of an infoset (it only
        # depends on MY actions), so record it once per iteration.
        self._my_reach[node.infoset] = (reach_me, strategy)
        return value

    def iterate(self, n: int = 1) -> None:
        for _ in range(n):
            self.iteration += 1
            for player in (0, 1):
                self._pending: dict[str, list[float]] = {}
                self._my_reach: dict[str, tuple[float, list[float]]] = {}
                self._walk(self.root, player, 1.0, 1.0)
                weight = self.iteration if self.plus else 1  # linear averaging for CFR+
                for infoset, (reach, strategy) in self._my_reach.items():
                    sums = self.strategy_sums[infoset]
                    for a, prob in enumerate(strategy):
                        sums[a] += weight * reach * prob
                for infoset, delta in self._pending.items():
                    regrets = self.regrets[infoset]
                    for a, d in enumerate(delta):
                        regrets[a] += d
                        if self.plus and regrets[a] < 0:
                            regrets[a] = 0.0  # regret matching+

    def average_policy(self) -> dict[str, list[float]]:
        policy = {}
        for infoset, sums in self.strategy_sums.items():
            total = sum(sums)
            policy[infoset] = [s / total for s in sums] if total > 0 else [1 / len(sums)] * len(sums)
        return policy
