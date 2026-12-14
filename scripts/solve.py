"""Run CFR and CFR+ on Kuhn and Leduc, plot exploitability, save the Leduc strategy.

Run: python -m scripts.solve            (about 1 minute)
     python -m scripts.solve --quick    (fewer iterations, ~10 seconds)

Outputs:
  results/exploitability.png       exploitability vs. iterations, log-log
  results/convergence.csv          the numbers behind the chart
  results/leduc_strategy.json      CFR+ average strategy (used by the bot)
"""

import argparse
import csv
import json
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solver.cfr import CFRSolver
from solver.exploitability import exploitability
from solver.kuhn import KuhnGame
from solver.leduc import LeducGame
from solver.tree import build_tree, count_nodes, expected_value


def checkpoints(limit):
    points, x = [], 1
    while x <= limit:
        points += [p for p in (x, 2 * x, 5 * x) if p <= limit]
        x *= 10
    return points


def run(game, iterations):
    root = build_tree(game)
    info = count_nodes(root)
    print(f"\n{game.name}: {info['infosets']} infosets, {info['decision']} decision nodes")
    curves = {}
    for plus in (False, True):
        label = "CFR+" if plus else "CFR"
        solver = CFRSolver(root, plus=plus)
        start, curve = time.perf_counter(), []
        for t in checkpoints(iterations):
            solver.iterate(t - solver.iteration)
            policy = solver.average_policy()
            curve.append((t, exploitability(root, policy)))
        policy = solver.average_policy()
        print(f"  {label:<5} {iterations:>6,} iterations in {time.perf_counter() - start:5.1f}s: "
              f"exploitability {curve[-1][1]:.6f}, value for player 1 {expected_value(root, policy):+.5f}")
        curves[label] = curve
    return root, solver, curves


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    kuhn_iters, leduc_iters = (1_000, 200) if args.quick else (10_000, 2_000)

    results = {}
    for game, iters in ((KuhnGame(), kuhn_iters), (LeducGame(), leduc_iters)):
        root, last_solver, curves = run(game, iters)
        results[game.name] = curves
        if game.name == "Leduc":
            with open("results/leduc_strategy.json", "w") as f:
                json.dump({"iterations": iters, "algorithm": "CFR+",
                           "policy": last_solver.average_policy()}, f, indent=0, sort_keys=True)

    with open("results/convergence.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["game", "algorithm", "iteration", "exploitability"])
        for game, curves in results.items():
            for algo, curve in curves.items():
                for t, e in curve:
                    w.writerow([game, algo, t, f"{e:.8f}"])

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    for ax, (game, curves) in zip(axes, results.items()):
        for algo, curve in curves.items():
            ax.loglog([t for t, _ in curve], [e for _, e in curve], "o-", ms=3, label=algo)
        ax.set_title(f"{game} poker")
        ax.set_xlabel("iterations")
        ax.set_ylabel("exploitability (chips per hand)")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
    fig.suptitle("CFR vs CFR+: distance from Nash equilibrium")
    fig.tight_layout()
    fig.savefig("results/exploitability.png", dpi=150)
    print("\nsaved results/exploitability.png, results/convergence.csv, results/leduc_strategy.json")


if __name__ == "__main__":
    main()
