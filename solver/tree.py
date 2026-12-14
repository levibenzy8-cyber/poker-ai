"""Turn any game (Kuhn, Leduc, ...) into a static tree, once.

Walking the rules over and over (recomputing pots, legal actions, ...) is
slow in Python. So we expand the whole game a single time into Node objects,
and CFR / best response just walk these nodes.

Every game class provides:
    initial_state(), is_chance(s), chance_outcomes(s) -> [(outcome, prob)],
    is_terminal(s), utility(s) (payoff to player 0), player(s),
    actions(s), infoset(s) -> str, next_state(s, action)
"""

from __future__ import annotations

TERMINAL, CHANCE, DECISION = 0, 1, 2


class Node:
    __slots__ = ("kind", "children", "probs", "utility", "player", "infoset", "actions", "depth")

    def __init__(self, kind: int):
        self.kind = kind
        self.children: list[Node] = []
        self.probs: list[float] = []     # chance nodes only
        self.utility = 0.0               # terminal nodes only (payoff to player 0)
        self.player = -1                 # decision nodes only
        self.infoset = ""                # decision nodes only
        self.actions: list[str] = []
        self.depth = 0


def build_tree(game, state=None, depth: int = 0) -> Node:
    if state is None:
        state = game.initial_state()
    if game.is_terminal(state):
        node = Node(TERMINAL)
        node.utility = game.utility(state)
    elif game.is_chance(state):
        node = Node(CHANCE)
        for outcome, p in game.chance_outcomes(state):
            node.children.append(build_tree(game, game.next_state(state, outcome), depth + 1))
            node.probs.append(p)
    else:
        node = Node(DECISION)
        node.player = game.player(state)
        node.infoset = game.infoset(state)
        node.actions = list(game.actions(state))
        for a in node.actions:
            node.children.append(build_tree(game, game.next_state(state, a), depth + 1))
    node.depth = depth
    return node


def count_nodes(node: Node) -> dict[str, int]:
    counts = {"terminal": 0, "chance": 0, "decision": 0}
    infosets = set()
    stack = [node]
    while stack:
        n = stack.pop()
        counts[("terminal", "chance", "decision")[n.kind]] += 1
        if n.kind == DECISION:
            infosets.add(n.infoset)
        stack.extend(n.children)
    counts["infosets"] = len(infosets)
    return counts


def expected_value(node: Node, policy: dict[str, list[float]]) -> float:
    """Value to player 0 when both players follow `policy`."""
    if node.kind == TERMINAL:
        return node.utility
    if node.kind == CHANCE:
        return sum(p * expected_value(c, policy) for p, c in zip(node.probs, node.children))
    strategy = policy[node.infoset]
    return sum(s * expected_value(c, policy) for s, c in zip(strategy, node.children) if s > 0)
