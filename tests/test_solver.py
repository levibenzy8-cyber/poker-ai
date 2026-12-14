import pytest

from solver.cfr import CFRSolver
from solver.exploitability import best_response_value, exploitability
from solver.kuhn import KuhnCFR, KuhnGame
from solver.leduc import LeducGame, contributions, showdown_winner
from solver.tree import build_tree, count_nodes, expected_value


@pytest.fixture(scope="module")
def kuhn_root():
    return build_tree(KuhnGame())


@pytest.fixture(scope="module")
def leduc_root():
    return build_tree(LeducGame())


def uniform(root):
    policy = {}
    stack = [root]
    while stack:
        n = stack.pop()
        if n.kind == 2:
            policy[n.infoset] = [1 / len(n.children)] * len(n.children)
        stack.extend(n.children)
    return policy


# ---------- Kuhn ----------

def test_kuhn_tree_size(kuhn_root):
    c = count_nodes(kuhn_root)
    assert c["infosets"] == 12 and c["decision"] == 24 and c["terminal"] == 30


def test_standalone_kuhn_cfr_finds_minus_one_eighteenth(kuhn_root):
    solver = KuhnCFR()
    solver.train(20_000)
    policy = solver.average_policy()
    assert expected_value(kuhn_root, policy) == pytest.approx(-1 / 18, abs=2e-3)
    assert exploitability(kuhn_root, policy) < 2e-3


def test_kuhn_equilibrium_shape():
    """Known family of equilibria: P1 bluffs J with alpha, bets K with 3*alpha,
    never bets Q; P2 with Q calls a bet 1/3 of the time; P1 with Q calls
    a check-raise alpha + 1/3 of the time."""
    solver = KuhnCFR()
    solver.train(50_000)
    p = solver.average_policy()
    alpha = p["J"][1]
    assert 0 <= alpha <= 1 / 3 + 0.01
    assert p["K"][1] == pytest.approx(3 * alpha, abs=0.03)
    assert p["Q"][1] < 0.02
    assert p["Qb"][1] == pytest.approx(1 / 3, abs=0.03)
    assert p["Qpb"][1] == pytest.approx(alpha + 1 / 3, abs=0.03)
    assert p["Kb"][1] > 0.99 and p["Jb"][1] < 0.01  # always call with K, fold J


def test_uniform_random_kuhn_is_exploitable(kuhn_root):
    pol = uniform(kuhn_root)
    # a best responder beats a coin-flipping player-2 by 0.5 per hand
    assert best_response_value(kuhn_root, pol, 0) == pytest.approx(0.5)
    assert exploitability(kuhn_root, pol) == pytest.approx(0.458333, abs=1e-6)


def test_generic_cfr_plus_on_kuhn(kuhn_root):
    s = CFRSolver(kuhn_root, plus=True)
    s.iterate(1_000)
    pol = s.average_policy()
    assert expected_value(kuhn_root, pol) == pytest.approx(-1 / 18, abs=1e-3)
    assert exploitability(kuhn_root, pol) < 2e-4


# ---------- Leduc ----------

def test_leduc_tree_size(leduc_root):
    assert count_nodes(leduc_root)["infosets"] == 288


def test_leduc_pot_math():
    assert contributions(("rc",)) == [3, 3]
    assert contributions(("rrc",)) == [5, 5]
    assert contributions(("rc", "rrc")) == [11, 11]
    assert contributions(("crr",)) == [5, 3]   # check, bet to 3, raise to 5


def test_leduc_showdown():
    J1, J2, Q1, Q2, K1, K2 = range(6)
    assert showdown_winner((J1, K1), J2) == 0   # pair beats high card
    assert showdown_winner((Q1, K1), J1) == 1   # K high beats Q high
    assert showdown_winner((K1, K2), J1) == -1  # same rank splits


def test_leduc_uniform_matches_openspiel(leduc_root):
    # OpenSpiel's exploitability for the uniform random Leduc policy is
    # 2.373611 (nash_conv 4.747222 / 2). Same game, same number.
    assert exploitability(leduc_root, uniform(leduc_root)) == pytest.approx(2.373611, abs=1e-5)


def test_leduc_cfr_matches_openspiel_first_iterations(leduc_root):
    # OpenSpiel CFRSolver (alternating updates) exploitability after 10 iterations.
    s = CFRSolver(leduc_root)
    s.iterate(10)
    assert exploitability(leduc_root, s.average_policy()) == pytest.approx(0.88858, abs=1e-4)


def test_leduc_cfr_plus_converges(leduc_root):
    s = CFRSolver(leduc_root, plus=True)
    s.iterate(150)
    pol = s.average_policy()
    assert exploitability(leduc_root, pol) < 0.01
    # game value for player 1 is about -0.0856
    assert expected_value(leduc_root, pol) == pytest.approx(-0.0856, abs=0.003)
