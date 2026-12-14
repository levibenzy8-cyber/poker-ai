# poker-ai

A poker AI built from first principles: a hand evaluator and equity engine,
an EV advisor, a game-theory solver (Counterfactual Regret Minimization), a
bot, and a web app that teaches the math.

**Research question:** How fast does CFR converge to an unexploitable strategy
as the game grows (Kuhn → Leduc), and how much does CFR+ speed that up?

*(Write the hypothesis here in your own words.)*

> Learning tool only. Nothing here is for playing real-money online poker,
> which those sites' rules forbid.

## Setup

```bash
cd ~/code/poker-ai
python3 -m venv .venv          # private Python just for this project
source .venv/bin/activate      # use it in this terminal
pip install -r requirements.txt
pytest                          # fast tests (about 5 seconds)
```

| Package | Why it's here |
|---|---|
| pytest | runs the tests in `tests/` |
| matplotlib | draws the charts in `results/` |
| fastapi, uvicorn | the web server for the Coach app (Level 5) |
| httpx | lets the tests call the web API without a browser |

---

## Level 1: hand evaluator + equity engine

| File | What it does |
|---|---|
| `engine/cards.py` | A card is an int 0–51 (`rank * 4 + suit`). `As` = 51. |
| `engine/evaluator.py` | Scores the best 5-card hand out of 5–7 cards as one integer. Bigger = better. |
| `engine/equity.py` | Equity by exact enumeration (flop/turn, or preflop if you wait) or Monte Carlo. |
| `tests/reference_evaluator.py` | A slow, obviously-correct evaluator. The fast one must agree with it on 20,000 random matchups. |

**How a hand becomes one number.** The score is 6 hex digits:
category, then 5 tiebreak ranks. Kings full of fives = `0x6B3000`.
Any full house (`6.....`) beats any flush (`5.....`), the same way
600,000 > 599,999.

### Results (all reproducible)

| Matchup | This engine | Method |
|---|---|---|
| A♠A♥ vs K♦K♣ preflop | **81.06% win, 0.38% tie → 81.26% equity** | exact, all 1,712,304 boards |
| A♥K♣ vs Q♠Q♦ preflop | **42.66% win, 0.34% tie → 42.84% equity** | exact, all 1,712,304 boards |
| A♥K♥ vs Q♠Q♦ on 7♥2♥9♣ | **54.14%** (536 of 990 runouts) | exact |
| 4♥3♥ vs A♠K♠ on A♥K♥8♣ (flush draw) | **34.04%** (337 of 990) | exact |

So "AA vs KK ≈ 82%" checks out: it's 81.3% for these suits.

**Speed:** ~330,000 seven-card hands/sec in pure Python on the build machine
(`python -m scripts.benchmark` to measure yours). Exact preflop enumeration
takes ~24 s.

**Monte Carlo error falls like 1/√N** (`python -m scripts.mc_convergence`):

| Samples N | Measured error | Theory √(p(1−p)/N) |
|---|---|---|
| 100 | 4.18 pts | 3.90 pts |
| 1,000 | 1.50 pts | 1.23 pts |
| 10,000 | 0.33 pts | 0.39 pts |
| 30,000 | 0.25 pts | 0.23 pts |

100× more samples buys 10× more accuracy. That's why fast evaluators matter.

![Monte Carlo convergence](results/mc_convergence.png)
