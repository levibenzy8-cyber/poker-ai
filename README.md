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

---

## Level 2: outs, pot odds and the EV advisor

`engine/odds.py` turns equity into a decision.

**The one formula to know.** Pot is $100, villain bets $50. The pot is now
$150 and calling costs $50.

- Pot odds = 50 / (150 + 50) = **25%**. Call only with more than 25% equity.
- With a flush draw (35%): EV(call) = 0.35 × 200 − 50 = **+$20**.
- With 20% equity: EV(call) = 0.20 × 200 − 50 = **−$10**. Fold.

**Semi-bluff raise** (raise to $150; villain folds 40% of the time):
EV = 0.40 × 150 + 0.60 × (0.35 × 400 − 150) = **+$54**, beating the call.
Fold equity is why aggressive draws make money.

### Does the "rule of 2 and 4" work?

Outs × 4 ≈ % to hit by the river (from the flop); outs × 2 ≈ % on the next card.

| Outs | Rule of 4 | Exact (flop → river) | Rule of 2 | Exact (turn → river) |
|---|---|---|---|---|
| 4 (gutshot) | 16% | 16.5% | 8% | 8.7% |
| 8 (open-ender) | 32% | 31.5% | 16% | 17.4% |
| 9 (flush draw) | 36% | 35.0% | 18% | 19.6% |
| 12 | 48% | 45.0% | 24% | 26.1% |
| 15 (flush + straight draw) | 60% | **54.1%** | 30% | 32.6% |
| 20 | 80% | **67.5%** | 40% | 43.5% |

**Finding:** the rule of 4 is within 1 point up to 9 outs, then **overestimates**
big draws (it ignores that you can hit on both cards, so it double counts).
The rule of 2 always **underestimates** slightly (x/46 is a bit more than 2x%).
Exact formula: 1 − C(unseen − outs, k) / C(unseen, k).

`outs_vs(hero, villain, board)` counts real outs against a known hand, and the
tests check that outs / 44 equals the exact equity on the turn
(A♥K♥ vs Q♠Q♦ on 7♥2♥9♣3♦: 15 outs, 15/44 = 34.1%).

---

## Level 3: CFR solver (Kuhn → Leduc)

| File | What it does |
|---|---|
| `solver/kuhn.py` | Kuhn poker + vanilla CFR in ~100 lines. **The one to know cold.** |
| `solver/leduc.py` | Leduc Hold'em rules (6 cards, 2 betting rounds, a public card). |
| `solver/tree.py` | Expands any game into a tree once, so solvers don't recompute rules. |
| `solver/cfr.py` | Generic CFR and CFR+ (regret matching+, linear averaging). |
| `solver/exploitability.py` | Best response → exploitability, our "distance from Nash" meter. |

**Regret matching with numbers.** At some decision, suppose my total regrets
are pass = +2, bet = +6. I play pass 2/8 = 25%, bet 6/8 = 75%. If both were
negative, I'd play 50/50. That's the entire learning rule.

### Results (`python -m scripts.solve`)

**Kuhn (12 information sets).** CFR finds player 1's value **−0.05556 =
−1/18**, matching Kuhn's 1950 solution, and the strategy has the textbook
shape: bluff a Jack α ≈ 22% of the time, bet a King 3α ≈ 66%, never bet a
Queen, call with a Queen 1/3 of the time.

**Leduc (288 information sets, 3,780 decision nodes).**

| Iterations | CFR exploitability | CFR+ exploitability |
|---|---|---|
| 10 | 0.889 | 0.616 |
| 100 | 0.0957 | 0.0134 |
| 1,000 | 0.0118 | 0.00026 |
| 2,000 | 0.0074 | **0.00008** |

Value for player 1 at equilibrium: **−0.0856 chips per hand** (going first
is a disadvantage here too).

**Finding:** CFR+ beats CFR's 2,000-iteration accuracy in about 200
iterations, and after 2,000 iterations it's **~90× less exploitable**. Vanilla
CFR's error falls roughly like 1/T on this chart; CFR+ falls much faster.
Each Leduc iteration costs ~180× a Kuhn iteration (≈13 ms vs 0.07 ms in pure Python).

**Verified against Google DeepMind's OpenSpiel library:** the uniform random
policy's exploitability (2.373611) and vanilla CFR's exploitability after
10, 100, 300 and 1,000 iterations match OpenSpiel to 5 decimal places
(tests lock in the first two).

![Exploitability vs iterations](results/exploitability.png)

**Bug worth knowing about (found while building).** The first version
updated regrets *during* the tree walk. In Leduc the same information set
appears at several nodes (one per opponent card and board), so later nodes
saw a different strategy than earlier ones. Kuhn still looked fine, but Leduc
converged ~10× slower than it should. The fix: collect regret changes during
the walk and apply them after, so one iteration = one fixed strategy.
Comparing against OpenSpiel is what caught it.

---

## Level 4: the bot

| File | What it does |
|---|---|
| `bot/agents.py` | CFR bot (plays the solved Leduc strategy) + 4 baselines + a best-response "cheater" |
| `bot/match.py` | Simulates hands (switching seats every hand) **and** computes the exact expected result |
| `scripts/bot_match.py` | 100,000 hands per matchup → `results/bot_results.csv`, chart |

Every agent is one function: (information set, legal actions) → probabilities.
That lets the same agent be simulated *and* evaluated exactly on the tree,
so the simulator is checked against the truth.

### Results (`python -m scripts.bot_match`, chips per 100 hands, ante = 1)

| Opponent | CFR bot, 100k hands (95% CI) | CFR bot, exact | Best response (ceiling) |
|---|---|---|---|
| Random | +71.9 ± 2.7 | +70.7 | +237.4 |
| Calling station | +64.4 ± 2.3 | +63.3 | +146.7 |
| Maniac (always raises) | +32.3 ± 4.2 | +33.5 | +236.7 |
| Tight rule-based bot | −0.3 ± 1.8 | **+0.2** | +66.7 |

**Findings:**
1. Every simulated win rate lands inside its confidence interval around the
   exact value, so the simulator is right.
2. The equilibrium bot **never loses** in expectation, but it barely beats the
   tight bot (+0.2 per 100) and leaves most of the money on the table against
   weak players: a best response wins 3–7× more. Nash play is *defensive*.
   Winning big means modeling and exploiting the opponent, at the risk of
   being exploited back. That tradeoff is the core of real poker AI (and of
   market making).
3. Sanity check: the best response wins exactly the opponent's
   exploitability (e.g. 2.367 chips/hand vs the Maniac), and nobody can beat
   the CFR bot by more than 0.00008 chips/hand.

![Bot win rates](results/bot_winrates.png)

*Not done yet (roadmap): an abstracted Limit Hold'em bot. Leduc is solved
exactly here; real Hold'em needs card abstraction, which is the experiment
in the research question.*

---

## Level 5: Poker Probability Coach (web app)

```bash
uvicorn api.server:app --reload     # then open http://127.0.0.1:8000
```

A dark poker-table web app that teaches the math, powered by the same
engine and solver code. `api/server.py` is a thin FastAPI layer;
`web/` is plain HTML, CSS and JavaScript (no build step, no Node).

| Tab | What you do | Powered by |
|---|---|---|
| **Hand Lab** | Pick any cards → live equity, outs, rule-of-4 vs exact | `engine/equity.py`, `engine/odds.py` |
| **Decision Trainer** | Face-up spot: estimate your equity, call or fold, see the EV math | `advise()` |
| **Drills** | 60-second rapid-fire pot odds / outs / EV quiz with a best score | same formulas, in JS |
| **Play the Bot** | Heads-up Leduc vs the CFR+ bot; after each hand see what equilibrium would have done | `bot/agents.py` |
| **Solver** | Drag a slider from 1 to 50,000 iterations and watch CFR learn Kuhn | `solver/kuhn.py` |

![Hand Lab](docs/screenshots/lab.png)
![Decision Trainer](docs/screenshots/trainer.png)
![Play the Bot](docs/screenshots/play.png)
![Solver](docs/screenshots/solver.png)

---

## Project map

```
engine/   cards.py · evaluator.py · equity.py · odds.py
solver/   kuhn.py · leduc.py · tree.py · cfr.py · exploitability.py
bot/      agents.py · match.py
api/      server.py
web/      index.html · styles.css · app.js
scripts/  benchmark · mc_convergence · solve · bot_match
tests/    72 fast tests (+1 slow exact-preflop test: pytest -m slow)
results/  charts, CSVs, the solved Leduc strategy
```

## What's next
- Abstracted Limit Hold'em: bucket hands by equity, solve with CFR+, measure
  exploitability vs number of buckets (the research question's second half).
- Speed: rewrite the evaluator hot loop with a lookup table or in C++, and
  report the speedup.
- Coach: track accuracy over sessions to measure whether people improve.

## How this was built
Claude (an AI assistant) wrote the first version of the code. I studied it,
rebuilt key functions from scratch and extended it, and I can explain and
change every part. The study plan is in `STUDY_PLAN.md`.
