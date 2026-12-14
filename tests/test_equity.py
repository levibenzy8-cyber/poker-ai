import math

import pytest

from engine.cards import parse_cards as p
from engine.equity import equity


def test_flop_is_exact_and_sums_to_one():
    r = equity([p("AhKh"), p("QsQd")], board=p("7h 2h 9c"))
    assert r.method == "exact"
    assert r.trials == math.comb(45, 2) == 990
    assert sum(r.equity) == pytest.approx(1.0)


def test_nut_flush_draw_vs_overpair_on_flop():
    # AhKh on 7h-2h-9c vs QQ: 9 flush outs + 6 overcard outs (A, K)
    # Exact answer from enumeration: 536 / 990 boards = 54.14%
    r = equity([p("AhKh"), p("QsQd")], board=p("7h 2h 9c"))
    assert r.equity[0] == pytest.approx(536 / 990, abs=1e-9)


def test_pure_flush_draw_hits_about_35_percent():
    # 4h3h on Ah-Kh-8c vs AsKs (top two pair), 45 unseen cards, 990 runouts.
    # Rule of 4 says 9 outs x 4 = 36%. Exact breakdown of our 337 wins:
    #   322 boards with a heart (360 heart boards, minus 38 where the
    #       board pairs and AsKs makes a full house)
    #     9 wheels (a 5 and a 2 come, A-2-3-4-5)
    #     6 runouts of 4-4 or 3-3 (trips beat two pair)
    # 337 / 990 = 34.04%
    r = equity([p("4h3h"), p("AsKs")], board=p("Ah Kh 8c"))
    assert r.equity[0] == pytest.approx(337 / 990)


def test_one_card_to_come():
    r = equity([p("AhKh"), p("QsQd")], board=p("7h 2h 9c 3d"))
    assert r.trials == 44
    # outs: 9 hearts + 3 aces + 3 kings = 15 -> 15/44
    assert r.equity[0] == pytest.approx(15 / 44)


def test_river_is_decided():
    r = equity([p("AhAd"), p("KsKd")], board=p("2c 7h 9s Jd 3c"))
    assert r.equity == [1.0, 0.0]


def test_exact_tie_on_board():
    r = equity([p("2c3d"), p("4c5d")], board=p("Ts Js Qs Ks As"))
    assert r.equity == [0.5, 0.5]
    assert r.tie == [1.0, 1.0]


def test_monte_carlo_aa_vs_kk_close_to_82():
    r = equity([p("AsAh"), p("KdKc")], iterations=40_000, seed=7)
    assert r.method == "monte carlo"
    # exact value (see README) is 81.26%; allow 4 standard errors
    assert abs(r.equity[0] - 0.8126) < 4 * r.std_error[0]


def test_monte_carlo_ak_vs_qq_coin_flip():
    r = equity([p("AhKc"), p("QsQd")], iterations=40_000, seed=3)
    assert abs(r.equity[0] - 0.4284) < 4 * r.std_error[0]


def test_vs_random_hand():
    # AA vs one random hand is about 85%
    r = equity([p("AsAh"), None], iterations=20_000, seed=1)
    assert 0.83 < r.equity[0] < 0.87


def test_three_way_sums_to_one():
    r = equity([p("AsAh"), p("KdKc"), p("7h8h")], iterations=10_000, seed=5)
    assert sum(r.equity) == pytest.approx(1.0)


def test_duplicate_card_rejected():
    with pytest.raises(ValueError):
        equity([p("AsAh"), p("AsKd")])


@pytest.mark.slow
def test_exact_preflop_aa_vs_kk():
    r = equity([p("AsAh"), p("KdKc")], method="exact")
    assert r.trials == 1_712_304
    assert r.win[0] == pytest.approx(0.8106, abs=1e-4)
