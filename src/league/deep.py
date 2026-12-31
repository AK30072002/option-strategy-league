"""Combinations of four, five and six strategies. With 77 ideas there are more than 250 million of them, far too many for an account each.
So they are counted from the list of signals: a combination that was never seen, or only a few times, is skipped, because it proves nothing.

Runs in its own process beside the prices: python -m league.deep IN OUT, both JSON."""
from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

import numpy as np

from .accounts import POOL, POOLS
from .combos import LEAST, Purse
from .split import kind

KEEP = 30_000                 # at most so many of each size are carried on, the most frequent first,
ROOM = 600_000_000            # and only as many as fit into so many bytes: after months the list of signals is long
SIZES = (4, 5, 6)


def play(rows: list[list]) -> Purse:
    """The account of one combination: its trades one after the other, with the same limits as everywhere."""
    p, day, out = Purse(), None, []
    for r in rows:                                   # signal, market, in, out, planned loss, paid, result, day
        out = [x for x in out if x[0] > r[2] or p.close(x[1], x[2], x[3])]
        if r[7] != day:
            day, p.day = r[7], 0.0
        if p.may(r[1], r[4], r[5]):
            p.open.append([r[0], r[1], r[4], r[5]])
            out.append((r[3], r[0], r[6], r[6] / r[4]))
            out.sort()
    for x in out:
        p.close(x[1], x[2], x[3])
    return p


def search(rows: list[list], names: list[str], must: list[str], least: int = LEAST, seconds: float = 600.0) -> dict:
    """rows: [signal, market, in, out, planned loss, paid, result, day, idea, others that agreed]. Finds all combinations that traded often enough."""
    began, out, seen = time.monotonic(), {}, {n: 0 for n in SIZES}
    rows = sorted(rows, key=lambda r: (r[2], r[0]))
    n, at = len(rows), {k: i for i, k in enumerate(names)}
    if not n:
        return dict(best=out, seen=seen, full=True)
    has, last = np.zeros((len(names), n), bool), np.zeros((len(names), n), bool)
    for j, r in enumerate(rows):
        last[at[r[8]], j] = True
        for k in (r[8], *r[9]):
            has[at[k], j] = True
    has, last, full = np.packbits(has, axis=1), np.packbits(last, axis=1), True
    many = np.array([int(np.bitwise_count(x).sum()) for x in has])
    level = [((i,), has[i]) for i in range(len(names)) if many[i] >= least]

    def result(s: tuple[int, ...], bits: np.ndarray) -> None:
        mine = np.zeros_like(bits)
        for i in s:
            mine |= last[i]
        js = np.flatnonzero(np.unpackbits(bits & mine, count=n))
        if len(js) >= least or "+".join(sorted(names[i] for i in s)) in must:
            p = play([rows[j] for j in js])
            if p.trades:
                seen[len(s)] += 1
                out["+".join(sorted(names[i] for i in s))] = [round(p.done, 2), p.trades, p.won, round(p.r, 4), round(p.rr, 4)]
    late = lambda: time.monotonic() - began > seconds                 # noqa: E731
    keep = max(500, min(KEEP, ROOM // has.shape[1]))
    for size in range(2, 7):
        new, low = [], least
        for a, (s, bits) in enumerate(level):
            count = np.bitwise_count(has[s[-1] + 1:] & bits).sum(axis=1)
            new += [(int(count[i]), (*s, s[-1] + 1 + int(i)), a) for i in np.flatnonzero(count >= low)]
            if len(new) > 4 * keep:                                   # only the most frequent ones go on
                new.sort(key=lambda x: (-x[0], x[1]))
                new, full = new[:keep], False
                low = new[-1][0]
            if late():
                break
        if len(new) > keep:
            new.sort(key=lambda x: (-x[0], x[1]))
            new, full = new[:keep], False
        level = [(s, level[a][1] & has[s[-1]]) for _, s, a in new]
        if size in SIZES:
            for s, bits in level:
                if late():
                    break
                result(s, bits)
        if late():
            full = False
            break
    for k in must:                                                    # the named ones are always counted
        s = tuple(sorted(at[x] for x in k.split("+") if x in at))
        if k not in out and len(s) in SIZES:
            bits = has[s[0]].copy()
            for i in s[1:]:
                bits &= has[i]
            result(s, bits)
    return dict(best=out, seen=seen, full=full)


def main() -> None:
    with open(sys.argv[1], encoding="utf-8") as f:
        d = json.load(f)
    old = Path(d["old"])
    lines = gzip.decompress(old.read_bytes()).splitlines() if old.exists() else []
    rows: dict[str, list[list]] = {p: [] for p in POOLS}
    for x in (*map(json.loads, lines), *d["today"]):
        rows[POOL[kind(x[1])]].append(x[:-1])
    r = {pool: search(rows[pool], d["names"], d["must"].get(pool, [])) for pool in POOLS}
    with open(sys.argv[2] + ".tmp", "w", encoding="utf-8") as f:
        json.dump(r, f)
    import os
    os.replace(sys.argv[2] + ".tmp", sys.argv[2])


if __name__ == "__main__":
    main()
