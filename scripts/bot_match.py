"""CFR bot vs. baseline bots: 100,000 simulated hands each + exact values.

Run: python -m scripts.bot_match           (about 10 seconds)

Outputs results/bot_results.csv and results/bot_winrates.png
"""

import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from bot.agents import BASELINES, BestResponseAgent, CFRAgent
from bot.match import exact_match, match

HANDS = 100_000

cfr = CFRAgent()
rows = []
print(f"{'opponent':<22}{'CFR bot, simulated':>26}{'CFR exact':>12}{'best possible':>16}")
for k, villain in enumerate(BASELINES):
    r = match(cfr, villain, HANDS, seed=k + 1)
    ceiling = exact_match(BestResponseAgent(villain), villain)
    rows.append((villain.name, r.per100, 100 * r.ci95, 100 * r.exact, 100 * ceiling))
    print(f"{villain.name:<22}{r.per100:>+14.1f} ± {100 * r.ci95:4.1f} /100"
          f"{100 * r.exact:>+12.1f}{100 * ceiling:>+16.1f}")

with open("results/bot_results.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["opponent", "cfr_sim_per100", "ci95_per100", "cfr_exact_per100", "best_response_per100"])
    for row in rows:
        w.writerow([row[0]] + [f"{x:.2f}" for x in row[1:]])

fig, ax = plt.subplots(figsize=(8, 4.5))
names = [r[0] for r in rows]
x = range(len(rows))
ax.bar([i - 0.2 for i in x], [r[1] for r in rows], 0.4, yerr=[r[2] for r in rows],
       capsize=4, label="CFR bot (100k hands, 95% CI)")
ax.bar([i + 0.2 for i in x], [r[4] for r in rows], 0.4, label="best response (ceiling)", alpha=0.6)
ax.set_xticks(list(x), names)
ax.set_ylabel("chips won per 100 hands (ante = 1)")
ax.set_title("Leduc: the equilibrium bot never loses, but leaves money on the table")
ax.axhline(0, color="black", lw=0.8)
ax.legend()
fig.tight_layout()
fig.savefig("results/bot_winrates.png", dpi=150)
print("\nsaved results/bot_results.csv and results/bot_winrates.png")
