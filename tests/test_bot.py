import pytest

from bot.agents import BASELINES, BestResponseAgent, CallingStation, CFRAgent, Maniac, TightAgent, policy_of
from bot.match import exact_match, leduc_tree, simulate
from solver.exploitability import exploitability


@pytest.fixture(scope="module")
def cfr():
    return CFRAgent()


def test_cfr_bot_never_loses_to_a_baseline(cfr):
    for villain in BASELINES:
        assert exact_match(cfr, villain) > -1e-3


def test_mirror_match_is_zero(cfr):
    assert exact_match(cfr, cfr) == pytest.approx(0.0, abs=1e-9)


def test_simulation_agrees_with_exact(cfr):
    villain = CallingStation()
    mean, ci = simulate(cfr, villain, hands=40_000, seed=11)
    # 95% CI should usually contain the truth; allow a little slack (1.5x)
    assert abs(mean - exact_match(cfr, villain)) < 1.5 * ci


def test_best_response_wins_exactly_the_exploitability():
    villain = Maniac()
    br = BestResponseAgent(villain)
    expl = exploitability(leduc_tree(), policy_of(villain, leduc_tree()))
    assert exact_match(br, villain) == pytest.approx(expl, abs=1e-9)


def test_tight_agent_rules():
    t = TightAgent()
    assert t.strategy("K|:", ["c", "r"]) == [0.0, 1.0]          # raise a K
    assert t.strategy("J|:r", ["f", "c", "r"]) == [1.0, 0.0, 0.0]  # fold J to a bet
    assert t.strategy("J|J:rc/", ["c", "r"]) == [0.0, 1.0]      # raise a pair
