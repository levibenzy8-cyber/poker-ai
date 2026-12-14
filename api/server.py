"""FastAPI backend for the Poker Probability Coach.

Run:  uvicorn api.server:app --reload
Then open http://127.0.0.1:8000

Everything the web page shows comes from the same engine and solver code
as the rest of the project. The server only translates between JSON and
Python.
"""

from __future__ import annotations

import random
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from bot.agents import CFRAgent
from engine.cards import FULL_DECK, card_str, parse_cards
from engine.equity import equity
from engine.evaluator import PAIR, category, evaluate, hand_name
from engine.odds import (
    advise, describe_outs, hit_probability, improving_cards, outs_vs, pot_odds,
    rule_of_2_and_4,
)
from solver.exploitability import exploitability
from solver.kuhn import KuhnCFR, KuhnGame
from solver.leduc import RANK_NAMES, LeducGame, contributions, rank
from solver.tree import build_tree, expected_value

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="Poker Probability Coach")


# ---------------------------------------------------------------- equity lab

class EquityRequest(BaseModel):
    hero: list[str]
    villain: list[str] | None = None      # None = a random unknown hand
    board: list[str] = Field(default_factory=list)
    iterations: int = Field(default=20_000, ge=1_000, le=200_000)


def _parse(cards: list[str]) -> list[int]:
    try:
        return parse_cards(cards)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/equity")
def api_equity(req: EquityRequest):
    hero, board = _parse(req.hero), _parse(req.board)
    villain = _parse(req.villain) if req.villain else None
    if len(hero) != 2 or (villain is not None and len(villain) != 2):
        raise HTTPException(400, "each hand needs exactly 2 cards")
    try:
        r = equity([hero, villain], board=board, iterations=req.iterations, seed=1)
    except ValueError as e:
        raise HTTPException(400, str(e))

    out = {
        "equity": r.equity, "win": r.win, "tie": r.tie, "trials": r.trials,
        "method": r.method, "std_error": r.std_error,
    }
    if len(board) >= 3:
        out["hero_hand"] = hand_name(evaluate(hero + board))
        if villain:
            out["villain_hand"] = hand_name(evaluate(villain + board))
    if len(board) in (3, 4):
        groups = improving_cards(hero, board)
        out["improving"] = {k: describe_outs(v) for k, v in groups.items()}
        to_come = 5 - len(board)
        unseen = 52 - 2 - len(board) - (2 if villain else 0)
        if villain:
            outs = outs_vs(hero, villain, board)
            n = len(outs)
            out["outs"] = {
                "cards": describe_outs(outs), "count": n,
                "behind": evaluate(hero + board) < evaluate(villain + board),
                "rule": rule_of_2_and_4(n, to_come),
                "exact_next_card": n / unseen,
                "exact_by_river": hit_probability(n, unseen, to_come),
            }
    return out


# ---------------------------------------------------------- decision trainer

@app.get("/api/trainer/spot")
def api_trainer_spot(seed: int | None = None):
    """A face-up spot on the flop or turn: is calling the bet +EV?"""
    rng = random.Random(seed)
    for _ in range(200):
        deck = FULL_DECK[:]
        rng.shuffle(deck)
        street = rng.choice([3, 3, 4])
        hero, villain, board = deck[:2], deck[2:4], deck[4 : 4 + street]
        # Interesting spots only: villain has a made hand (pair or better),
        # hero is behind but has real outs.
        if category(evaluate(villain + board)) < PAIR or evaluate(hero + board) >= evaluate(villain + board):
            continue
        n_outs = len(outs_vs(hero, villain, board))
        if not 4 <= n_outs <= 17:
            continue
        r = equity([hero, villain], board=board)
        pot = rng.choice([40, 60, 80, 100, 120, 150, 200])
        bet = round(pot * rng.choice([0.25, 0.33, 0.5, 0.66, 0.75, 1.0]))
        pot_now = pot + bet
        a = advise(r.equity[0], pot_now, bet)
        return {
            "hero": [card_str(c) for c in hero],
            "villain": [card_str(c) for c in villain],
            "board": [card_str(c) for c in board],
            "street": "flop" if street == 3 else "turn",
            "pot_before_bet": pot, "bet": bet, "pot": pot_now, "to_call": bet,
            "hero_hand": hand_name(evaluate(hero + board)),
            "villain_hand": hand_name(evaluate(villain + board)),
            "answer": {
                "equity": r.equity[0], "pot_odds": a.pot_odds, "ev_call": a.ev["call"],
                "best": a.best, "outs": n_outs, "explanation": a.explanation,
                "rule_estimate": rule_of_2_and_4(n_outs, 5 - street),
            },
        }
    raise HTTPException(500, "couldn't find a spot, try again")


# ----------------------------------------------------------- play vs the bot

_GAME = LeducGame()
_BOT = CFRAgent()
_TABLES: dict[str, dict] = {}


class ActRequest(BaseModel):
    table_id: str
    action: str


def _table_view(t: dict) -> dict:
    cards, board, history = t["state"]
    me = t["human_seat"]
    done = _GAME.is_terminal(t["state"])
    put = contributions(history)
    view = {
        "table_id": t["id"], "hand_number": t["hands"], "your_seat": me,
        "your_card": RANK_NAMES[rank(cards[me])],
        "board": RANK_NAMES[rank(board)] if board is not None else None,
        "pot": put[0] + put[1], "you_put": put[me], "bot_put": put[1 - me],
        "history": list(history), "log": t["log"], "done": done,
        "session_total": t["total"],
        "legal": [] if done else _GAME.actions(t["state"]),
        "round": len(history),
    }
    if done:
        view["bot_card"] = RANK_NAMES[rank(cards[1 - me])]
        view["result"] = t["last_result"]
    return view


def _advance(t: dict) -> None:
    """Deal chance cards and play bot moves until it's the human's turn or the hand ends."""
    while True:
        s = t["state"]
        if _GAME.is_terminal(s):
            if t.get("last_result") is None:
                u = _GAME.utility(s)
                t["last_result"] = u if t["human_seat"] == 0 else -u
                t["total"] += t["last_result"]
            return
        if _GAME.is_chance(s):
            outcomes = _GAME.chance_outcomes(s)
            choice = t["rng"].choice(outcomes)[0]
            t["state"] = _GAME.next_state(s, choice)
            if len(s[0]) == 2:
                t["log"].append({"who": "dealer", "text": f"Board: {RANK_NAMES[rank(choice)]}"})
            continue
        if _GAME.player(s) == t["human_seat"]:
            return
        infoset = _GAME.infoset(s)
        actions = _GAME.actions(s)
        probs = _BOT.strategy(infoset, actions)
        idx = t["rng"].choices(range(len(actions)), weights=probs)[0]
        t["log"].append({
            "who": "bot", "action": actions[idx],
            "text": _action_text(actions[idx], s),
            "probs": dict(zip(actions, [round(p, 3) for p in probs])),
        })
        t["state"] = _GAME.next_state(s, actions[idx])


def _action_text(a: str, state) -> str:
    facing = state[2][-1].endswith("r")
    return {"f": "folds", "c": "calls" if facing else "checks", "r": "raises" if facing else "bets"}[a]


def _new_hand(t: dict) -> None:
    t["hands"] += 1
    t["human_seat"] = (t["hands"] + 1) % 2   # alternate who acts first
    t["state"] = _GAME.initial_state()
    t["log"] = []
    t["last_result"] = None
    _advance(t)


@app.post("/api/leduc/new")
def api_leduc_new(table_id: str | None = None):
    t = _TABLES.get(table_id or "")
    if t is None:
        if len(_TABLES) > 500:
            _TABLES.clear()
        t = {"id": uuid.uuid4().hex[:12], "rng": random.Random(), "hands": 0, "total": 0.0}
        _TABLES[t["id"]] = t
    _new_hand(t)
    return _table_view(t)


@app.post("/api/leduc/act")
def api_leduc_act(req: ActRequest):
    t = _TABLES.get(req.table_id)
    if t is None:
        raise HTTPException(404, "table not found, start a new hand")
    s = t["state"]
    if _GAME.is_terminal(s) or _GAME.player(s) != t["human_seat"]:
        raise HTTPException(400, "not your turn")
    if req.action not in _GAME.actions(s):
        raise HTTPException(400, f"illegal action {req.action!r}")
    # What would the equilibrium have done here? Shown after the hand.
    infoset = _GAME.infoset(s)
    probs = _BOT.strategy(infoset, _GAME.actions(s))
    t["log"].append({
        "who": "you", "action": req.action, "text": _action_text(req.action, s),
        "gto": dict(zip(_GAME.actions(s), [round(p, 3) for p in probs])),
    })
    t["state"] = _GAME.next_state(s, req.action)
    _advance(t)
    return _table_view(t)


# ------------------------------------------------------------ Kuhn solver lab

_KUHN_ROOT = build_tree(KuhnGame())


@app.get("/api/kuhn")
def api_kuhn(iterations: int = 1000):
    iterations = max(1, min(iterations, 50_000))
    solver = KuhnCFR()
    solver.train(iterations)
    policy = solver.average_policy()
    return {
        "iterations": iterations,
        "policy": policy,
        "value": expected_value(_KUHN_ROOT, policy),
        "exploitability": exploitability(_KUHN_ROOT, policy),
        "theory_value": -1 / 18,
    }


@app.get("/api/pot-odds")
def api_pot_odds(pot: float, bet: float):
    return {"pot_odds": pot_odds(pot + bet, bet)}


# ------------------------------------------------------------- static files

app.mount("/results", StaticFiles(directory=ROOT / "results"), name="results")
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html")
