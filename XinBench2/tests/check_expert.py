"""Independent 07-expert audit. Solve from public prompt tables first.
Run python3 -IBS tests/check_expert.py. No generators, scorer, model or submission inputs.
"""

import sys
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, permutations, product
from math import ceil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from independent import ROOT, exact, frozen, load, matrix, require


def table(prompt):
    return matrix(
        [
            ln
            for ln in prompt.splitlines()
            if ln[:1].isdigit() and "," in ln and all(c in "0123456789,-" for c in ln)
        ]
    )


def interleave(t):
    require(len(t) == 12 and all(len(l) == 8 for l in t), "two 6x8 maps")
    # Rotating each row to the left means column j receives the entry at j+s.
    scores = Counter()
    candidates = {}
    for shifts in permutations(range(1, 8), 5):
        if sum(4 - abs(4 - s) for s in shifts) > 12:
            continue

        def loads(rows, shifts=shifts):
            shifted = [row[s:] + row[:s] for row, s in zip(rows, (0, *shifts))]
            v = [sum(col) for col in zip(*shifted)]
            require(sum(v) == sum(map(sum, rows)), "nonconserving shift")
            return v

        a, b = loads(t[:6]), loads(t[6:])
        metric = (
            max(a + b),
            sum(sorted(a)[-2:] + sorted(b)[-2:]),
            max(abs(x - y) for x, y in zip(a, b)),
        )
        candidates[shifts] = (metric, a, b)
        scores[metric] += 1
    plan = min(candidates, key=lambda k: (candidates[k][0], k))
    best, A, B = candidates[plan]
    counts = [
        sum(w for k, w in scores.items() if k[:i] == best[:i]) for i in range(1, 4)
    ]
    print(
        "INTERLEAVE feasible",
        len(candidates),
        "surviving objective prefixes",
        counts,
        "winner loads",
        A,
        B,
    )
    return [
        len(candidates),
        *plan,
        *best,
        scores[best],
        A.index(max(A)),
        B.index(max(B)),
    ]


def assign(t):
    require(
        len(t) == 32
        and [r[0] for r in t[:24]] == list(range(24))
        and all(len(v) == 6 for v in t[24:]),
        "assignment dimensions",
    )

    # Compute violation in percentage points using rational ratios with the positive part taken before ceiling.
    def price(req, macro):
        return sum(
            ceil(max(F(0), (F(actual, target) - 1) * side))
            for actual, target, side in zip(macro, req, [-100] * 3 + [100] * 3)
        )

    fee = [[price(row, m[1:]) for m in t[:24]] for row in t[24:]]
    # Hall condition: for each client subset S, the |S|-th cheapest distinct reachable macro is necessary.
    # The maximum of those requirements is also sufficient for an injective bipartite assignment.
    threshold = -1
    for width in range(1, 9):
        for subset in combinations(range(8), width):
            ordered = sorted(map(min, zip(*(fee[i] for i in subset))))
            if ordered[width - 1] > threshold:
                threshold = ordered[width - 1]
                witness = subset
    cheaper = [m for m in range(24) if min(fee[i][m] for i in witness) < threshold]
    require(len(cheaper) < len(witness), "Hall witness")
    # Branch and bound over clients. All admissible macro IDs in each domain.
    domains = [[m for m, cost in enumerate(row) if cost <= threshold] for row in fee]
    order = sorted(range(8), key=lambda i: len(domains[i]))
    total, count, allocation = 10**9, 0, None

    def search(todo, used, bill, path):
        nonlocal total, count, allocation
        if not todo:
            vector = tuple(path)
            if bill < total:
                total, count, allocation = bill, 1, vector
            elif bill == total:
                count += 1
                allocation = min(vector, allocation)
            return
        available = {i: [m for m in domains[i] if m not in used] for i in todo}
        if not all(available.values()):
            return
        bound = sum(min(fee[i][m] for m in opts) for i, opts in available.items())
        if bill + bound > total:
            return
        i = todo[0]
        for m in sorted(available[i], key=lambda m: fee[i][m]):
            path[i] = m
            search(todo[1:], used | {m}, bill + fee[i][m], path)

    search(order, set(), 0, [-1] * 8)
    prices = [fee[i][m] for i, m in enumerate(allocation)]
    require(
        len(set(allocation)) == 8 and sum(prices) == total and max(prices) == threshold,
        "assignment trace",
    )
    print(
        "ASSIGN Hall witness",
        witness,
        "reachable below optimum",
        cheaper,
        "selected costs",
        prices,
        "optimal allocations",
        count,
    )
    return [*allocation, threshold, total, count]


def review(t):
    require(
        len(t) == 30 and all(len(r) == 6 and 0 <= r[5] <= r[4] <= r[3] for r in t),
        "review dimensions",
    )
    labels = [1, 2, 3, 4, 6]

    def simulate(rows, policy):
        threshold = dict(zip(labels, policy[:5]))
        reviewed = miss = critical = 0
        for p, c, d, n, e, m in rows:
            if threshold[p] > c - policy[5] * d:
                reviewed += n
            else:
                miss += e
                critical += m
        return reviewed, miss, critical, 2 * reviewed + 9 * miss + 21 * critical

    # Labels 1,3,4,6 filter the true class. Predicted class 2 remains an explicit decision variable.
    opts = []
    for policy in product(*([range(7)] * 5), range(4)):
        r, _e, m, c = simulate(t[:15], policy)
        if r <= 55:
            opts.append((c, m, r, sum(policy), policy))
    c, m, r, _, best = min(opts)
    replay = simulate(t[15:], best)
    print(
        "REVIEW feasible",
        len(opts),
        "best (C,M,R) ties",
        sum(p[:3] == (c, m, r) for p in opts),
        "replay (R,E,M,C)",
        replay,
    )
    return [*best, c, m, r, *replay]


def monitor(t):
    require(len(t) == 36 and all(len(r) == 6 for r in t), "monitor dimensions")
    channels = list(combinations(range(4), 2))
    names = [
        (i, j)
        for i, j in combinations(range(6), 2)
        if not set(channels[i]) & set(channels[j])
    ]
    require(names == [(0, 5), (1, 4), (2, 3)], "disjoint bank-group pairs")
    plans = {}
    for (i, j), b, c in product(names, range(0, 41, 2), range(0, 41, 2)):
        errors = [max(row[i] + b, row[j] + c) - max(row) for row in t]
        loss = [max(e, -3 * e) for e in errors]
        groups = [sum(loss[6 * g : 6 * g + 6]) for g in range(6)]
        score = max(groups), max(loss), sum(groups), sum(e < 0 for e in errors)
        plans[i, j, b, c] = score, errors
    winner = min(plans, key=lambda p: (plans[p][0], p[2] + p[3], p))
    objective, errors = plans[winner]
    ties = [sum(o[:k] == objective[:k] for o, _ in plans.values()) for k in range(1, 5)]
    extreme = max(map(abs, errors))
    rows = [i for i, e in enumerate(errors) if abs(e) == extreme]
    print(
        "MONITOR feasible",
        len(plans),
        "surviving objective prefixes",
        ties,
        "largest absolute errors",
        rows,
    )
    return [*winner, *objective, ties[-1], min(rows)]


def main():
    solve = {
        "INTERLEAVE": interleave,
        "ASSIGN": assign,
        "REVIEW": review,
        "MONITOR": monitor,
    }
    public = load(ROOT / "data/07-expert/questions.json")
    proposals = {
        r["id"][4:]: solve[r["id"].split("-")[-1]](table(r["prompt"])) for r in public
    }
    for k, v in proposals.items():
        print("public-only solution", k, v, flush=True)
    cases = frozen("07-expert")
    require(cases.keys() == proposals.keys(), "case ids")
    for k, v in proposals.items():
        exact(cases[k], v)
    print("OK 4/4 exact answers. No model results read.")


if __name__ == "__main__":
    main()
