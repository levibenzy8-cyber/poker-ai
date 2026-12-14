"""A slow but obviously-correct evaluator, used only to check the fast one.

It tries every 5-card subset (21 of them for 7 cards) and classifies each
5-card hand the most direct way possible. If the fast evaluator and this one
ever disagree on which of two hands is better, the test fails.
"""

from collections import Counter
from itertools import combinations


def _five(cards):
    ranks = sorted((c // 4 for c in cards), reverse=True)
    suits = {c % 4 for c in cards}
    counts = Counter(ranks)
    # sort by (count, rank) so e.g. full house K-K-K-5-5 -> [K, 5]
    groups = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    shape = [n for _, n in groups]
    order = [r for r, _ in groups]
    unique = sorted(set(ranks), reverse=True)
    straight_top = None
    if len(unique) == 5:
        if unique[0] - unique[4] == 4:
            straight_top = unique[0]
        elif unique == [12, 3, 2, 1, 0]:
            straight_top = 3
    flush = len(suits) == 1
    if straight_top is not None and flush:
        return (8, [straight_top])
    if shape == [4, 1]:
        return (7, order)
    if shape == [3, 2]:
        return (6, order)
    if flush:
        return (5, ranks)
    if straight_top is not None:
        return (4, [straight_top])
    if shape == [3, 1, 1]:
        return (3, order)
    if shape == [2, 2, 1]:
        return (2, order)
    if shape == [2, 1, 1, 1]:
        return (1, order)
    return (0, ranks)


def reference_evaluate(cards):
    return max(_five(list(combo)) for combo in combinations(cards, 5))
