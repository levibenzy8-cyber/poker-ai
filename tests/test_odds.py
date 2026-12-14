import pytest

from engine.cards import parse_cards as p
from engine.equity import equity
from engine.odds import (
    advise, ev_call, ev_raise, hit_probability, improving_cards, outs_vs,
    pot_odds, rule_of_2_and_4, rule_vs_exact_table,
)


def test_pot_odds_worked_example():
    # pot 100, villain bets 50 -> pot 150, call 50
    assert pot_odds(150, 50) == pytest.approx(0.25)


def test_half_pot_and_pot_sized_bets():
    assert pot_odds(150, 50) == pytest.approx(1 / 4)    # half pot bet
    assert pot_odds(200, 100) == pytest.approx(1 / 3)   # pot sized bet


def test_ev_call_is_zero_at_break_even():
    assert ev_call(0.25, 150, 50) == pytest.approx(0.0)
    assert ev_call(0.35, 150, 50) == pytest.approx(20.0)
    assert ev_call(0.20, 150, 50) == pytest.approx(-10.0)


def test_flush_draw_hit_probability():
    assert hit_probability(9, 47, 2) == pytest.approx(1 - (38 / 47) * (37 / 46))
    assert hit_probability(9, 46, 1) == pytest.approx(9 / 46)


def test_rule_of_4_overestimates_big_draws():
    # 15 outs: rule says 60%, truth is 54.1%
    assert rule_of_2_and_4(15, 2) == pytest.approx(0.60)
    assert hit_probability(15, 47, 2) == pytest.approx(0.5412, abs=1e-4)
    # 8 outs: rule says 32%, truth 31.5%  (close)
    assert abs(rule_of_2_and_4(8, 2) - hit_probability(8, 47, 2)) < 0.01


def test_rule_table_shape():
    t = rule_vs_exact_table(20)
    assert len(t) == 20 and t[8][0] == 9


def test_outs_vs_overpair():
    # AhKh vs QsQd on 7h 2h 9c 3d: 9 hearts + 3 aces + 3 kings = 15 outs
    outs = outs_vs(p("AhKh"), p("QsQd"), p("7h 2h 9c 3d"))
    assert len(outs) == 15


def test_outs_match_equity_on_turn():
    hero, villain, board = p("AhKh"), p("QsQd"), p("7h 2h 9c 3d")
    outs = outs_vs(hero, villain, board)
    assert equity([hero, villain], board=board).equity[0] == pytest.approx(len(outs) / 44)


def test_improving_cards_flush_draw():
    groups = improving_cards(p("AhKh"), p("7h 2h 9c"))
    assert len(groups["Flush"]) == 9
    assert len(groups["Pair"]) == 6  # 3 aces + 3 kings


def test_ev_raise_pure_bluff_needs_fold_equity():
    # 0% equity, pot 150, raise to 150 (call 50 + 100 more)
    assert ev_raise(0.0, 150, 50, 150, fold_equity=0.0) == pytest.approx(-150)
    # break-even fold equity: f*150 = (1-f)*150 -> f = 50%
    assert ev_raise(0.0, 150, 50, 150, fold_equity=0.5) == pytest.approx(0.0)


def test_ev_raise_semi_bluff_beats_call():
    a = advise(0.35, 150, 50, raise_to=150, fold_equity=0.4)
    assert a.ev["raise"] > a.ev["call"] > 0
    assert a.best == "raise"
    assert "Pot odds" in a.explanation


def test_advise_fold_when_behind_the_price():
    a = advise(0.15, 150, 50)
    assert a.best == "fold"
