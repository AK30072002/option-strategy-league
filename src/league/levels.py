"""Support and resistance, and what a market usually does at each time of the day.

The levels are drawn the way the owner asked for: first the turning points of the day candles of three years, then those of the 4-hour and the 1-hour candles.
Turning points that lie close together are one level. Only finished days count, so a level never knows today."""
from __future__ import annotations

from datetime import date

import numpy as np

CLOSE = 0.35                  # turning points within this part of a usual day are one level
YEARS, QUARTER, MONTH = 750, 90, 30          # so many trading days back for day, 4-hour and 1-hour candles


def turns(high: list[float], low: list[float], k: int) -> list[tuple[int, float]]:
    """Candles that are higher (lower) than the k candles on both sides."""
    out = []
    for i in range(k, len(high) - k):
        if high[i] == max(high[i - k:i + k + 1]) and high[i] > high[i - 1]:
            out.append((i, high[i]))
        if low[i] == min(low[i - k:i + k + 1]) and low[i] < low[i - 1]:
            out.append((i, low[i]))
    return out


def draw(days: list[tuple[date, float, float, float]], hours: list[tuple[date, int, float, float]]) -> tuple[float, list[list[float]]] | None:
    """Usual size of a day, and the levels: price, how many day candles turned there, how many candles of all kinds.

    days: day, high, low, close. hours: day, number of the hour in the day, high, low. Both without today, oldest first."""
    if len(days) < 20:
        return None
    n, at = len(days), {d[0]: i for i, d in enumerate(days)}
    size = [max(h - l, abs(h - days[i - 1][3]), abs(l - days[i - 1][3])) for i, (_, h, l, _) in enumerate(days) if i]
    usual = sum(size[-14:]) / 14
    found = [(p, 3) for i, p in turns([d[1] for d in days], [d[2] for d in days], 3) if n - i <= YEARS]
    four: dict[tuple[date, int], list[float]] = {}
    for d, k, h, l in hours:
        x = four.setdefault((d, k // 4), [h, l])
        x[0], x[1] = max(x[0], h), min(x[1], l)
    for weight, back, rows in ((2, QUARTER, [(d, *x) for (d, _), x in four.items()]), (1, MONTH, [(d, h, l) for d, _, h, l in hours])):
        found += [(p, weight) for i, p in turns([r[1] for r in rows], [r[2] for r in rows], 4) if rows[i][0] in at and n - at[rows[i][0]] <= back]
    found.sort()
    out, i = [], 0
    while i < len(found):
        j = i
        while j + 1 < len(found) and found[j + 1][0] - found[i][0] <= CLOSE * usual:
            j += 1
        x = found[i:j + 1]
        out.append([round(sum(p * w for p, w in x) / sum(w for _, w in x), 4), sum(w == 3 for _, w in x), len(x)])
        i = j + 1
    return usual, out


def strong(levels: list[list[float]]) -> list[list[float]]:
    """A level counts if at least one day candle turned there, and three candles altogether."""
    return [x for x in levels if x[1] >= 1 and x[2] >= 3]


def habit(days: list[dict[int, tuple[float, float]]], slots: int, ahead: int | None = None) -> tuple[tuple[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]] | None:
    """From quarter-hour candles (number in the day -> open, close) of the last days, oldest first: how far this market usually is from its open at each time,
    and how far it usually still goes from then on, to its close or over the next `ahead` quarters of an hour."""
    full = [x for x in days if 0 in x and len(x) >= 0.8 * slots]
    if len(full) < 10:
        return None
    way = [[abs(x[i][1] / x[0][0] - 1) if i in x else np.nan for i in range(slots)] for x in full[-14:]]
    left = []
    for n, x in enumerate(days):
        if 0 not in x or len(x) < 0.8 * slots:
            continue
        here = [x[0][0], *(x[i][1] if i in x else np.nan for i in range(slots))]
        if ahead is None:
            left.append([abs(x[max(x)][1] / p - 1) for p in here])
        elif n + 1 < len(days):
            y = [*here, *(days[n + 1][i][1] if i in days[n + 1] else np.nan for i in range(slots))]
            left.append([abs(y[i + ahead] / p - 1) for i, p in enumerate(here)])
    at = np.arange(slots + 1) * 15.0
    with np.errstate(all="ignore"):
        return (at, np.r_[0.0, np.nanmean(way, axis=0)]), (at, np.nan_to_num(np.nanmean(left[-20:], axis=0)))
