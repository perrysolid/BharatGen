"""Teach S Twin how Patram misreads doctors' handwriting. No GPU, about a minute.

  python scripts/train_handwriting.py

Uses only the training part of the public dataset. Settings are chosen by hiding a fifth of the medicine names at a time, so the
model is always judged on names it has not seen. The test words are scored separately, by benchmark_handwriting.py.
"""
import json
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from benchmark_handwriting import lexicon                  # noqa: E402
from stwin.handwriting import closest, flat                # noqa: E402
from stwin.learned import FILE, clean, features, likely, rank      # noqa: E402


def costs(words, strength):
    """Count the letters Patram swaps, drops and adds, and turn common mistakes into cheap ones."""
    seen, total = Counter(), Counter()
    for r, truth in words:
        for read in clean(r):
            for op, i, j, k, l in SequenceMatcher(None, read, truth, autojunk=False).get_opcodes():
                a, b = read[i:j], truth[k:l]
                for n in range(max(len(a), len(b))):
                    x, y = a[n] if n < len(a) else "_", b[n] if n < len(b) else "_"
                    total[y] += 1
                    if x != y and "?" not in x + y:
                        seen[x + y] += 1
    return {p: round(max(.15, 1 - strength * math.log1p(n) / math.log1p(total[p[1]] + 5)), 3) for p, n in seen.items() if n > 1}


def fit(words, names, strength, pull, rng):
    cost, groups = costs(words, strength), []
    for r, truth in words:
        w, l = clean(r)
        if len(w) < 2 and len(l.replace("?", "")) < 3:
            continue
        near = [n for n in likely(w, l, tuple(names))[:25] if n != truth]                      # the names most easily confused with it
        far = [n for n in rng.choice(names, 25) if n != truth]
        groups.append(np.array([features(w, l, n, cost) for n in [truth, *near, *far]]))

    def loss(v):
        total, slope = pull * v @ v, 2 * pull * v
        for g in groups:
            s = g @ v
            p = np.exp(s - s.max())
            p /= p.sum()
            total, slope = total - math.log(p[0] + 1e-12), slope + p @ g - g[0]
        return total, slope
    v = minimize(loss, np.zeros(groups[0].shape[1]), jac=True, method="L-BFGS-B").x
    return dict(weights=[round(float(x), 4) for x in v], cost=cost)


def hidden(words, names, folds, f, strength, pull):
    """Train without a fifth of the names, then score on them: [right first, right in three]."""
    m = fit([w for w in words if folds[w[1]] != f], names, strength, pull, np.random.default_rng(f))
    got = [(rank(r, names, 3, m), t) for r, t in words if folds[t] == f]
    return sum(g[:1] == [t] for g, t in got), sum(t in g for g, t in got)


def main():
    raw = json.loads((ROOT / "eval" / "readings" / "handwriting_train_bf16.json").read_text())
    words = [(r, flat(r["truth"])) for r in raw.values()]
    known = sorted({t for _, t in words})
    names, folds = lexicon(known), {t: i % 5 for i, t in enumerate(np.random.default_rng(7).permutation(known))}
    before = [sum(t in closest(r, names, n) for r, t in words) for n in (1, 3)]
    print(f"{len(words)} training words, {len(names)} names to choose from\nBefore: right first {before[0]}, in three {before[1]}")
    settings = [(strength, pull) for strength in (0.0, .5, .9) for pull in (.1, 1.0)]
    with ProcessPoolExecutor() as pool:
        jobs = {s: [pool.submit(hidden, words, names, folds, f, *s) for f in range(5)] for s in settings}
        scores = {s: [sum(x) for x in zip(*(j.result() for j in js))] for s, js in jobs.items()}
    for (strength, pull), (first, three) in scores.items():
        print(f"  letter mistakes {strength}, pull {pull}: right first {first}, in three {three}")
    (strength, pull), (first, three) = max(scores.items(), key=lambda x: x[1][::-1])
    m = fit(words, names, strength, pull, np.random.default_rng(0))
    FILE.write_text(json.dumps(dict(**m, chosen=dict(letter_mistakes=strength, pull=pull), words=len(words), names=len(names),
                                    unseen_names=dict(first=first, three=three), before=dict(first=before[0], three=before[1])), indent=1))
    print(f"Chosen: letter mistakes {strength}, pull {pull}. On names it had not seen: right first {first}, in three {three}. Saved {FILE.name}")


if __name__ == "__main__":
    main()
