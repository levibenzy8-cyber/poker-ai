"""Kuhn poker and vanilla CFR, written out in full (the interview version).

THE GAME
  Deck: J, Q, K. Each player antes 1 chip and gets one card.
  Player 1 acts first: pass (check) or bet 1.
    - pass, pass       -> showdown for the 2-chip pot (win/lose 1)
    - pass, bet, pass  -> player 1 folds, loses 1
    - pass, bet, bet   -> showdown for 4 chips (win/lose 2)
    - bet, pass        -> player 2 folds, player 1 wins 1
    - bet, bet         -> showdown, win/lose 2
  'p' = pass (check or fold), 'b' = bet (bet or call).

THE KNOWN ANSWER (Kuhn, 1950)
  Player 1's value at equilibrium is -1/18 = -0.0556 chips per hand: going
  first is a disadvantage. Player 1 bets a Jack (bluff) with some
  probability alpha in [0, 1/3], always checks a Queen, and bets a King
  with probability 3 * alpha.

CFR IN ONE PARAGRAPH
  Play the game against yourself over and over. At every decision point
  (an "information set": my card + what's happened so far), ask "how much
  better would I have done if I'd ALWAYS taken action a here?" That gap is
  the REGRET for a. Next time, play each action in proportion to its positive
  regret ("regret matching"). The strategy played on any single iteration
  bounces around, but the AVERAGE strategy over all iterations converges to
  a Nash equilibrium.
"""

from __future__ import annotations


PASS, BET = 0, 1
ACTIONS = "pb"
CARD_NAMES = "JQK"


class InfoSet:
    """Everything CFR remembers about one decision point, e.g. 'Kpb'."""

    def __init__(self):
        self.regret_sum = [0.0, 0.0]    # total regret for pass, bet
        self.strategy_sum = [0.0, 0.0]  # running sum of strategies (for the average)

    def current_strategy(self, my_reach: float) -> list[float]:
        """Regret matching: play each action in proportion to its positive regret."""
        positive = [max(r, 0.0) for r in self.regret_sum]
        total = sum(positive)
        if total > 0:
            strategy = [x / total for x in positive]
        else:
            strategy = [0.5, 0.5]       # no positive regret yet: play uniformly
        # Weight by how often *I* reach here, so the average is a proper average.
        for a in range(2):
            self.strategy_sum[a] += my_reach * strategy[a]
        return strategy

    def average_strategy(self) -> list[float]:
        total = sum(self.strategy_sum)
        if total > 0:
            return [x / total for x in self.strategy_sum]
        return [0.5, 0.5]


def terminal_payoff(cards: tuple[int, int], history: str) -> float | None:
    """Payoff to the player about to act, or None if the hand isn't over.

    Returning it from the point of view of the player to act (not player 1)
    is the classic trick that makes the recursion short: my value is minus
    your value.
    """
    n = len(history)
    if n < 2:
        return None
    me = n % 2
    i_have_higher = cards[me] > cards[1 - me]
    if history[-1] == "p":
        if history == "pp":
            return 1.0 if i_have_higher else -1.0   # showdown, pot of 2
        return 1.0                                   # the other player just folded
    if history[-2:] == "bb":
        return 2.0 if i_have_higher else -2.0        # showdown, pot of 4
    return None


class KuhnCFR:
    def __init__(self):
        self.infosets: dict[str, InfoSet] = {}

    def cfr(self, cards: tuple[int, int], history: str, reach_p1: float, reach_p2: float) -> float:
        """Returns the expected value for the player about to act."""
        payoff = terminal_payoff(cards, history)
        if payoff is not None:
            return payoff

        me = len(history) % 2
        key = CARD_NAMES[cards[me]] + history          # e.g. 'Qpb'
        node = self.infosets.setdefault(key, InfoSet())
        my_reach = reach_p1 if me == 0 else reach_p2
        strategy = node.current_strategy(my_reach)

        action_values = [0.0, 0.0]
        node_value = 0.0
        for a in range(2):
            next_history = history + ACTIONS[a]
            if me == 0:
                action_values[a] = -self.cfr(cards, next_history, reach_p1 * strategy[a], reach_p2)
            else:
                action_values[a] = -self.cfr(cards, next_history, reach_p1, reach_p2 * strategy[a])
            node_value += strategy[a] * action_values[a]

        # Regret = how much better action a was than what I actually did,
        # weighted by how likely the OPPONENT (and chance) were to bring us here.
        opponent_reach = reach_p2 if me == 0 else reach_p1
        for a in range(2):
            node.regret_sum[a] += opponent_reach * (action_values[a] - node_value)
        return node_value

    def train(self, iterations: int, seed: int = 0, every: int = 0, callback=None) -> float:
        """Run CFR. Each iteration walks all 6 possible deals (no sampling).

        Returns the average game value for player 1 over training.
        """
        deals = [(a, b) for a in range(3) for b in range(3) if a != b]
        total = 0.0
        for t in range(1, iterations + 1):
            for cards in deals:
                total += self.cfr(cards, "", 1.0, 1.0) / len(deals)
            if callback and every and t % every == 0:
                callback(t, self)
        return total / iterations

    def average_policy(self) -> dict[str, list[float]]:
        return {k: node.average_strategy() for k, node in sorted(self.infosets.items())}


def print_strategy(policy: dict[str, list[float]]) -> None:
    print(f"{'info set':<10}{'pass':>8}{'bet':>8}")
    for key, (p, b) in policy.items():
        print(f"{key:<10}{p:>8.3f}{b:>8.3f}")


# ---------- the same game through the generic Game interface ----------
# The standalone code above is the one to learn. KuhnGame below describes
# the same rules in the format the generic tools (solver/cfr.py,
# solver/exploitability.py) understand, so we can measure exploitability
# and cross-check both solvers.

class KuhnGame:
    name = "Kuhn"

    def initial_state(self):
        return ((), "")

    def is_chance(self, state) -> bool:
        return len(state[0]) < 2

    def chance_outcomes(self, state):
        deals = [(a, b) for a in range(3) for b in range(3) if a != b]
        return [(d, 1 / 6) for d in deals]

    def next_state(self, state, action):
        cards, history = state
        if not cards:
            return (action, "")
        return (cards, history + action)

    def is_terminal(self, state) -> bool:
        cards, h = state
        return len(cards) == 2 and h in ("pp", "bp", "bb", "pbp", "pbb")

    def utility(self, state) -> float:
        """Payoff to player 1 (index 0)."""
        cards, h = state
        p1_higher = cards[0] > cards[1]
        if h == "bp":
            return 1.0
        if h == "pbp":
            return -1.0
        stake = 1.0 if h == "pp" else 2.0
        return stake if p1_higher else -stake

    def player(self, state) -> int:
        return len(state[1]) % 2

    def actions(self, state):
        return ["p", "b"]

    def infoset(self, state) -> str:
        cards, h = state
        return CARD_NAMES[cards[len(h) % 2]] + h


if __name__ == "__main__":
    solver = KuhnCFR()
    value = solver.train(100_000)
    print(f"average value for player 1 during training: {value:+.4f}  (theory: -1/18 = {-1 / 18:+.4f})")
    print_strategy(solver.average_policy())
