"""Forward simulation. All metrics are integer research surrogates."""

import itertools as it
from functools import lru_cache

from .data import load


def div(a, b):
    return (a + b - 1) // b


def thermal(p, d):
    if sorted(d) != list(range(6)):
        return
    temps = [0] * 6
    high = temps[:]
    total = 0
    neighbors = [(1, 3), (0, 2, 4), (1, 5), (0, 4), (3, 5, 1), (4, 2)]
    for t in range(12):
        old = temps
        temps = []
        for i, j in enumerate(d):
            a, b = p["current"][j][t % 4]
            q = (a + 2 * b - 9600) // 25 + p["bias"][i]
            h = (
                5 * old[i] + sum(old[k] for k in neighbors[i]) + 3 * q + old[i] // 5
            ) // 10
            temps.append(h)
            high[i] = max(high[i], h)
            total += h * h
    return (max(high), total), tuple(high)


def bump(p, d):
    if len(d) != 10 or min(d) < 2 or max(d) > 5 or sum(d) != 35 or sum(d[::2]) > 18:
        return
    peaks = []
    energy = 0
    for i, (pair, cap) in enumerate(zip(p["current"], p["limit"])):
        if d[2 * i] + d[2 * i + 1] > 8:
            return
        v = []
        for k in range(2):
            n = d[2 * i + k]
            v.append(div(1000 * pair[k], cap[k] * (n - 1)))
            energy += div(pair[k] ** 2, n)
        peaks.append(max(v))
    return (max(peaks), energy), tuple(peaks)


def tsv(p, d):
    if len(d) != 7 or min(d) < 0 or max(d) > 8 or len(set(d)) != 7:
        return
    delay = []
    burden = 0
    for i, j in enumerate(d):
        if i and p["bank"][j] == p["bank"][d[i - 1]]:
            return
        a, b = p["pads"][i]
        c, e = p["spares"][j]
        length = abs(c - a) + abs(b - e)
        if length > 7:
            return
        delay.append(5 * length + p["base"][j] + p["load"][i] // 250)
        burden += p["load"][i] * (length + 1) ** 2
    skew = max(abs(x - y) for x, y in zip(delay, delay[1:]))
    return (max(delay) + 2 * skew, burden), tuple(delay)


def burn(p, d):
    if sorted(d) != [-1, -1, *range(7)] or d[0] == -1 or d[-1] == -1:
        return
    a = b = 0
    cap = 0
    dose = 0
    cert = []
    for t, j in enumerate(d):
        if j == -1:
            if d[t - 1] == -1:
                return
            a, b = 3 * a // 5, 3 * b // 5
        else:
            if t + 1 > p["deadline"][j]:
                return
            (d0, p0), (d1, p1) = p["patterns"][j]
            a, b = (
                (6 * a + b + (d0 + p0 - 5000) // 4) // 10,
                (a + 6 * b + (d1 + p1 - 5000) // 4) // 10,
            )
        cap = max(cap, a, b)
        dose += a * a + b * b + 3 * abs(a - b)
        cert.append(max(a, b))
    return (cap, dose), tuple(cert)


def kelvin(p, d):
    if (
        len(d) != 7
        or min(d[:6]) < 0
        or max(d[:6]) > 7
        or sum(bool(x) for x in d[:6]) != 3
        or abs(d[6]) > 4
    ):
        return
    errors = []
    for mask, current, z in p["probe"]:
        r = sum(d[i] for i in range(6) if mask >> i & 1)
        v = (current * r + 500) // 1000 + d[6]
        errors.append(z - v)
    discard = max(range(len(errors)), key=lambda j: abs(errors[j]))
    retained = errors[:discard] + errors[discard + 1 :]
    return (max(map(abs, retained)), sum(e * e for e in retained)), (discard, *errors)


def decap(p, d):
    if (
        len(d) != 6
        or min(d) < 0
        or max(d) > 4
        or sum(x * y for x, y in zip(d, p["area"])) > 22
    ):
        return
    if any(d[j] + d[j - 1] > 5 for j in range(6)):
        return
    cert = []
    energy = 0
    for j, trace in enumerate(p["trace"]):
        c = 2 * d[j] + d[j - 1] + d[(j + 1) % 6]
        runs = []
        for t, i in enumerate(trace):
            surge = max(0, i - trace[t - 1])
            lag = max(0, trace[t - 1] - trace[t - 2])
            z = div(i * p["impedance"][j], 100) + div(3 * surge + lag, 4 + c)
            runs.append(z)
            energy += z * z
        cert.append(max(runs))
    return (max(cert), energy), tuple(cert)


FUNCTIONS = {
    "THERMAL": thermal,
    "BUMP": bump,
    "TSV": tsv,
    "BURN": burn,
    "KELVIN": kelvin,
    "DECAP": decap,
}
