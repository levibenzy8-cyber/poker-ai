"""Monte Carlo error shrinks like 1/sqrt(N). Run: python -m scripts.mc_convergence

For AA vs KK we know the exact answer (81.26%, from full enumeration of all
1,712,304 boards). We run Monte Carlo at different N, 30 times each, and
measure the typical error. Every 100x more samples should cut the error 10x.
"""

import math
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from engine.cards import parse_cards as p
from engine.equity import equity

EXACT = 0.812602  # AsAh vs KdKc, exact enumeration
SIZES = [100, 300, 1_000, 3_000, 10_000, 30_000]
REPEATS = 30

hands = [p("AsAh"), p("KdKc")]
rows = []
for n in SIZES:
    errors = [equity(hands, iterations=n, seed=1000 * n + k).equity[0] - EXACT for k in range(REPEATS)]
    rms = math.sqrt(statistics.fmean(e * e for e in errors))
    theory = math.sqrt(EXACT * (1 - EXACT) / n)  # binomial standard error
    rows.append((n, rms, theory))
    print(f"N = {n:>6,}: measured RMS error {rms * 100:.3f} pts, theory {theory * 100:.3f} pts")

fig, ax = plt.subplots(figsize=(7, 4.5))
ax.loglog([r[0] for r in rows], [r[1] * 100 for r in rows], "o-", label="measured (30 runs each)")
ax.loglog([r[0] for r in rows], [r[2] * 100 for r in rows], "--", label=r"theory: $\sqrt{p(1-p)/N}$")
ax.set_xlabel("Monte Carlo samples N")
ax.set_ylabel("typical error (percentage points)")
ax.set_title("AA vs KK: Monte Carlo error falls like 1/√N")
ax.grid(True, which="both", alpha=0.3)
ax.legend()
fig.tight_layout()
fig.savefig("results/mc_convergence.png", dpi=150)
print("saved results/mc_convergence.png")
