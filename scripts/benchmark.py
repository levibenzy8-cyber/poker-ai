"""How fast is the evaluator? Run: python -m scripts.benchmark"""

import random
import time

from engine.evaluator import evaluate

N = 300_000
rng = random.Random(0)
hands = [rng.sample(range(52), 7) for _ in range(N)]

start = time.perf_counter()
for h in hands:
    evaluate(h)
elapsed = time.perf_counter() - start
print(f"{N:,} seven-card hands in {elapsed:.2f}s = {N / elapsed:,.0f} hands/sec")
