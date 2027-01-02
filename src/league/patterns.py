"""More strategies, added on 31 December 2026: chart patterns drawn with lines, two related markets against each other, setups of the ICT school,
the opening trap, buyers and sellers in a hurry, and the day on which options end. The same kind of fixed rules as in strategies.py.

A pattern is looked for once after each finished candle and then kept; between two candles only the price can set it off."""
from __future__ import annotations

import numpy as np

from .clock import new_york
from .strategies import Signal, broke, fresh, rule, signal, trend, turned


def kept(f, name: str, find):
    """What was found after the last finished candle of this length."""
    if name not in f.kept:
        f.kept[name] = find()
    return f.kept[name]


def swings(v: list[float], k: int = 2) -> list[int]:
    """Places that stand out above their neighbours on both sides."""
    return [i for i in range(k, len(v) - k) if v[i] > max(v[i - k:i]) and v[i] >= max(v[i + 1:i + k + 1])]


def tops(b, side: int) -> list[float]:
    """Seen from the side of the trade: the ends in our direction."""
    return [side * (x.h if side > 0 else x.l) for x in b]


def feet(b, side: int) -> list[float]:
    """And the ends on the other side."""
    return [side * (x.l if side > 0 else x.h) for x in b]


# -- lines ------------------------------------------------------------------------------------------------------------------------------
def line(m, over: int) -> tuple[float, int, float] | None:
    """A falling line over the highs (over = 1) or a rising line under the lows (-1) of the last sixty 5-minute candles that no candle has crossed:
    where it is now, how often it was touched, and the last swing on the other side."""
    def find():
        b, a = m.f5.tail(60), m.atr
        if len(b) < 60:
            return None
        v, best = tops(b, over), None
        s = swings(v)
        for x, i in enumerate(s):
            for j in s[x + 1:]:
                slope = (v[j] - v[i]) / (j - i)
                if j - i < 8 or slope > -0.02 * a or any(v[n] > v[i] + slope * (n - i) + 0.2 * a for n in range(i, 60)):
                    continue
                touch = [n for n in s if n >= i and abs(v[n] - v[i] - slope * (n - i)) <= 0.25 * a]
                if best is None or (len(touch), j) > best[:2]:
                    best = (len(touch), j, v[i] + slope * (60 - i))
        if best is None:
            return None
        return over * best[2], best[0], over * min(feet(b, over)[best[1]:])
    return kept(m.f5, f"line{over}", find)


@rule("trendline", "Trend line break", "A line over falling highs (or under rising lows) was touched at least three times; price breaks it with volume", "web_lines", a_day=2)
def trendline(m, a):
    for side in (1, -1):
        x = line(m, side)
        if x and x[1] >= 3 and broke(m, x[0], side) and m.rvol >= 1.1:
            return signal(m, side, min(side * (m.price - x[2]), 2.5 * m.atr), 2, 180, f"broke a {'falling' if side > 0 else 'rising'} line touched {x[1]} times")


@rule("third_touch", "Third touch of the trend line", "In a trend price comes back to the line under its lows (or over its highs) for the third time and turns there", "web_lines", a_day=2)
def third_touch(m, a):
    q = m.f5.bars[-1]
    for side in (1, -1):
        x = line(m, -side)
        if x is None or trend(m, "f15") == -side:
            continue
        gap = side * ((q.l if side > 0 else q.h) - x[0])
        if x[1] >= 2 and -0.2 * m.atr <= gap <= 0.3 * m.atr and side * (q.c - x[0]) > 0 and turned(m, side):
            return signal(m, side, side * (m.price - x[0]) + 0.7 * m.atr, 2, 180, f"turned at a trend line touched {x[1]} times before")


def funnel(m) -> tuple[float, float, float, float, float] | None:
    """Two lines that run together over forty 5-minute candles: upper and lower line now, their slopes in usual candles, and the width at the start."""
    def find():
        b, a = m.f5.tail(40), m.atr
        if len(b) < 40:
            return None
        ends = []
        for over in (1, -1):
            v = tops(b, over)
            s = [i for i in swings(v) if i >= 4]
            if len(s) < 2 or s[-1] - s[0] < 10:
                return None
            i = max(s[:-1], key=lambda n: v[n])
            j = s[-1]
            if j - i < 8:
                return None
            slope = (v[j] - v[i]) / (j - i)
            if any(v[n] > v[i] + slope * (n - i) + 0.35 * a for n in range(i, 40)):
                return None
            ends.append((over * (v[i] + slope * (40 - i)), over * slope, i, lambda n, v=v, i=i, slope=slope, over=over: over * (v[i] + slope * (n - i))))
        start = max(ends[0][2], ends[1][2])
        wide, now = ends[0][3](start) - ends[1][3](start), ends[0][0] - ends[1][0]
        if wide < 2.5 * a or not 0.3 * a < now < 0.65 * wide:
            return None
        return ends[0][0], ends[1][0], ends[0][1] / a, ends[1][1] / a, wide
    return kept(m.f5, "funnel", find)


@rule("triangle", "Triangle", "Lower highs and higher lows run together; price leaves the triangle on one side. The target is its height", "web_patterns", a_day=2)
def triangle(m, a):
    x = funnel(m)
    if x is None or x[2] > 0.02 or x[3] < -0.02:
        return None
    for side, level in ((1, x[0]), (-1, x[1])):
        if broke(m, level, side):
            s = signal(m, side, min(max(x[0] - x[1], m.atr), 2 * m.atr) + 0.2 * m.atr, 2, 180, "left a triangle")
            if s:
                s.target = max(x[4], 1.5 * s.stop)
                return s


@rule("wedge", "Wedge", "Both lines rise and run together: price is tired and breaks down (or both fall, and it breaks up)", "web_patterns", a_day=2)
def wedge(m, a):
    x = funnel(m)
    if x is None:
        return None
    side = -1 if x[2] > 0.03 and x[3] > 0.03 else 1 if x[2] < -0.03 and x[3] < -0.03 else 0
    if side and broke(m, x[0] if side > 0 else x[1], side):
        s = signal(m, side, min(x[0] - x[1], 2 * m.atr) + 0.3 * m.atr, 2, 180, f"broke out of a {'falling' if side > 0 else 'rising'} wedge")
        if s:
            s.target = max(x[4], 1.5 * s.stop)
            return s


@rule("head_shoulders", "Head and shoulders", "Three highs, the middle one the highest (or three lows upside down); price breaks the line under them. The target is the height of the head", "web_patterns", a_day=2)
def head_shoulders(m, a):
    def find():
        b, u = m.f15.tail(44), m.atr15
        if len(b) < 44:
            return None
        for side in (1, -1):                                  # 1: three lows, the middle one the lowest
            v, w = [-x for x in feet(b, side)], tops(b, side)
            s = swings(v)[-7:]
            for x in range(len(s) - 1, 1, -1):
                for y in range(x - 1, 0, -1):
                    for z in range(y - 1, -1, -1):
                        r, h, l = s[x], s[y], s[z]  # noqa: E741
                        if v[h] < max(v[r], v[l]) + 0.4 * u or not 3 <= r - h <= 18 or not 3 <= h - l <= 18 or abs(v[r] - v[l]) > 0.6 * (v[h] - min(v[r], v[l])):
                            continue
                        p, q = max(range(l, h), key=lambda n: w[n]), max(range(h, r + 1), key=lambda n: w[n])
                        slope = (w[q] - w[p]) / max(1, q - p)
                        neck, high = w[q] + slope * (len(b) - q), w[q] + v[h]
                        if high >= 2 * u and abs(slope) < 0.15 * u and all(x.c * side <= w[q] + slope * (n - q) + 0.1 * u for n, x in enumerate(b[r:], r)):
                            return side, side * neck, high, neck + v[r]
        return None
    x = kept(m.f15, "head", find)
    if x and broke(m, x[1], x[0], 1.0):
        s = signal(m, x[0], min(x[3] + 0.1 * m.atr15, 0.6 * x[2], 2 * m.atr15), 2, 240, f"broke the neckline of {'an upside-down ' if x[0] > 0 else ''}head and shoulders")
        if s:
            s.target = max(x[2], 1.5 * s.stop)
            return s


@rule("cup", "Cup and handle", "A long rounded dip back to the old high, a small rest, and price leaves the high behind (or the same upside down)", "web_patterns", a_day=1)
def cup(m, a):
    def find():
        b, u = m.f15.tail(56), m.atr15
        if len(b) < 56:
            return None
        for side in (1, -1):
            v, w = tops(b, side), feet(b, side)
            j = max(range(42, 53), key=lambda n: v[n])
            i = max(range(0, j - 14), key=lambda n: v[n])
            low = min(range(i, j), key=lambda n: w[n])
            rim, deep = max(v[i], v[j]), min(v[i], v[j]) - w[low]
            if abs(v[i] - v[j]) > 0.6 * u or deep < 3 * u or not 0.25 <= (low - i) / (j - i) <= 0.75 or max(v[i:]) > rim or rim - min(w[j:]) > 0.45 * deep:
                continue
            return side, side * rim, deep, rim - min(w[j:])
        return None
    x = kept(m.f15, "cup", find)
    if x and broke(m, x[1], x[0], 1.0):
        s = signal(m, x[0], min(max(x[3], 0.8 * m.atr15), 2 * m.atr15), 2, 240, "left a cup with handle")
        if s:
            s.target = max(min(x[2], 4 * s.stop), 1.5 * s.stop)
            return s


@rule("vcp", "Narrower and narrower", "Three rests under the same high, each much smaller than the one before, with falling volume; then price breaks out with volume", "web_vcp", a_day=1)
def vcp(m, a):
    def find():
        b, u = m.f15.tail(36), m.atr15
        if len(b) < 36:
            return None
        parts = b[:16], b[16:28], b[28:]
        size = [max(x.h for x in p) - min(x.l for x in p) for p in parts]
        vol = [sum(x.v for x in p) / len(p) for p in parts]
        if size[0] < 1.35 * size[1] or size[1] < 1.35 * size[2] or vol[2] > vol[0] or size[0] < 3 * u:
            return None
        for side in (1, -1):
            edge = [max(tops(p, side)) for p in parts]
            if max(edge) - edge[2] <= 0.6 * u and max(edge) - edge[1] <= 0.6 * u and side * (m.f15.last.e50 - b[-1].c) < 0:
                return side, side * max(edge), size[2]
        return None
    x = kept(m.f15, "vcp", find)
    if x and broke(m, x[1], x[0], 1.0) and m.rvol >= 1.1:
        return signal(m, x[0], min(x[2], 2 * m.atr15), 2.5, 240, "broke out after three rests, each smaller than the one before")


# -- the ICT school -----------------------------------------------------------------------------------------------------------------------
@rule("crt", "Candle range: sweep and other side", "One hour sets a range, the next takes out one end and closes back inside, the third often goes to the other end", "web_crt", a_day=2)
def crt(m, a):
    def find():
        f = m.f60
        if len(f.bars) < 3 or f.live is None:
            return None
        x, y = f.bars[-2], f.bars[-1]
        if y.t - x.t > f.minutes * 60 or f.live.t - y.t > f.minutes * 60 or x.range < 0.8 * f.last.atr:
            return None
        for side in (1, -1):
            edge, other = (x.l, x.h) if side > 0 else (x.h, x.l)
            far, near = (y.l, y.h) if side > 0 else (y.h, y.l)
            if side * (far - edge) < 0 < side * (y.c - edge) and side * (near - other) <= 0:
                return side, far, other
        return None
    x = kept(m.f60, "crt", find)
    if x and turned(m, x[0]):
        side, far, other = x
        s = signal(m, side, side * (m.price - far) + 0.1 * m.atr, 2, 180, "the last hour took out one end of the hour before and closed back inside")
        if s and side * (other - m.price) > 1.2 * s.stop:
            s.target = side * (other - m.price)
            return s


@rule("silver_bullet", "Silver bullet hours", "Only 3 to 4, 10 to 11 AM and 2 to 3 PM New York time: price takes out a high or low, turns so fast that it leaves a gap, and goes on", "web_bullet", ("mcx", "crypto"), a_day=2)
def silver_bullet(m, a):
    ny = new_york(m.ts)
    if ny.hour not in (3, 10, 14) or ny.weekday() > 4 or not fresh(m, m.f5):
        return None
    start = ny.replace(minute=0, second=0, microsecond=0).timestamp()
    b = m.f5.tail(40)
    if len(b) < 40 or b[-1].t < start:
        return None
    x, y, z = b[-3:]
    for side in (1, -1):
        gap = z.l - x.h if side > 0 else x.l - z.h
        if gap < 0.1 * m.atr or side * y.body < 0.8 * m.atr:
            continue
        w = feet(b, side)
        i = next((n for n in range(39, 24, -1) if b[n].t >= start - 300 and w[n] < min(w[n - 20:n])), None)
        if i is not None:
            return signal(m, side, side * m.price - min(w[i:]) + 0.1 * m.atr, 2, 150, "took out an old end in the silver bullet hour and turned with a gap")


@rule("inverse_gap", "Gap that failed", "A gap left by a fall is closed by a strong candle through it: it now holds from below. Price returns to it once and goes on (or upside down)", "web_ifvg", rest=45, a_day=2)
def inverse_gap(m, a):
    def find():
        b, u = m.f5.tail(36), m.atr
        if len(b) < 36:
            return None
        for side in (1, -1):
            v, w = tops(b, side), feet(b, side)
            for i in range(33, 12, -1):                        # the gap: candle i went against us and left the space between its neighbours open
                hi, lo = w[i - 1], v[i + 1]
                if hi - lo < 0.25 * u or -side * b[i].body < 0.8 * u or min(w[i:i + 4]) > min(w[:i]):
                    continue
                n = next((n for n in range(i + 2, 36) if side * b[n].c > hi), None)
                if n is None or side * b[n].body < 0.6 * u or n > 34 or any(w[k] <= hi for k in range(n + 1, 35)):
                    continue
                if lo - 0.1 * u <= w[35] <= hi and side * b[35].c > lo:
                    return side, side * lo
        return None
    x = kept(m.f5, "inverse", find)
    if x and turned(m, x[0]):
        return signal(m, x[0], x[0] * (m.price - x[1]) + 0.3 * m.atr, 2, 180, "first return to a gap that was broken the other way")


@rule("breaker", "Breaker block", "The last rise before a fall was broken from below: that candle now holds. Price returns to it once and goes on (or upside down)", "web_ifvg", rest=45, a_day=2)
def breaker(m, a):
    def find():
        b, u = m.f15.tail(36), m.atr15
        if len(b) < 36:
            return None
        for side in (1, -1):
            v, w = tops(b, side), feet(b, side)
            for i in range(28, 9, -1):
                if side * b[i].body <= 0.2 * u or min(w[i + 1:i + 5]) >= min(w[i - 8:i + 1]):
                    continue
                if v[i] - min(w[i + 1:i + 5]) < 1.5 * u:
                    continue
                n = next((n for n in range(i + 2, 35) if side * b[n].c > v[i] + 0.1 * u), None)
                if n is None:
                    continue
                if all(w[k] > v[i] for k in range(n + 1, 35)):
                    return side, side * v[i], side * w[i]
                break
        return None
    x = kept(m.f15, "breaker", find)
    if x is None:
        return None
    side, near, far = x
    q = m.f5.bars[-1]
    if side * ((q.l if side > 0 else q.h) - near) <= 0.1 * m.atr and side * (q.c - far) > 0 and turned(m, side):
        return signal(m, side, min(side * (m.price - far) + 0.2 * m.atr, 3 * m.atr), 2, 240, "first return to a breaker block of 15 minutes")


# -- two related markets --------------------------------------------------------------------------------------------------------------------
def mate(m, a):
    """The related market seen with the same candles, if both really move together: NIFTY and Bank NIFTY, gold and silver, Bitcoin and Ethereum."""
    o = a.mate
    if o is None or not o.ready or abs(o.ts - m.ts) > 90:
        return None
    o = next((v for v in o.speeds if v.f5.minutes == m.f5.minutes), None)
    if o is None or len(o.f5.bars) < 62 or len(m.f5.bars) < 62 or o.f5.bars[-1].t != m.f5.bars[-1].t:
        return None

    def same():
        x, y = (np.diff(np.log(z.f5.closes(61))) for z in (m, o))
        return float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 and y.std() > 0 else 0.0
    return o if kept(m.f5, "same", same) >= 0.5 else None


@rule("smt", "Two markets disagree", "Two markets that move together: one makes a new low, the other does not follow, and price turns (or the same at a high)", "web_smt", ("index", "mcx", "crypto"), a_day=2)
def smt(m, a):
    o = mate(m, a)
    if o is None:
        return None
    b, c = m.f5.tail(34), o.f5.tail(34)
    for side in (1, -1):
        if not turned(m, side):
            continue
        v, w = feet(b, side), feet(c, side)
        new = min(v[-4:])
        if new < min(v[:26]) - 0.05 * m.atr and min(w[-4:]) > min(w[:26]) + 0.15 * o.atr:
            return signal(m, side, side * m.price - new + 0.1 * m.atr, 2, 180, f"a new {'low' if side > 0 else 'high'} that {o.name} did not make")


@rule("pair_break", "Two markets break out together", "Two markets that move together leave the range of their last hour in the same minutes", "web_smt", ("index", "mcx", "crypto"), a_day=2)
def pair_break(m, a):
    o = mate(m, a)
    if o is None or m.rvol < 1.1:
        return None
    for side in (1, -1):
        level = m.f5.high(12) if side > 0 else m.f5.low(12)
        other = o.f5.high(12, 1) if side > 0 else o.f5.low(12, 1)
        if broke(m, level, side) and side * (o.price - other) > 0:
            return signal(m, side, 1.6 * m.atr, 2, 150, f"left the range of the last hour together with {o.name}")


# -- averages ---------------------------------------------------------------------------------------------------------------------------------
@rule("ema_9_15", "9 and 15 averages at an angle", "Both averages rise steeply; a candle dips to them and closes strong; buy above that candle (or upside down). Target two stops", "web_915", a_day=2)
def ema_9_15(m, a):
    x, y, q = m.f5.before, m.f5.last, m.f5.bars[-1]
    if x.e15 is None or y.n < 30:
        return None
    side = 1 if y.e9 > y.e15 else -1
    if side * (y.e15 - x.e15) < 0.1 * m.atr or not turned(m, side):
        return None
    dip = side * ((q.l if side > 0 else q.h) - y.e9)
    tail = side * ((min(q.o, q.c) if side > 0 else max(q.o, q.c)) - (q.l if side > 0 else q.h))
    if dip <= 0.1 * m.atr and side * (q.c - y.e9) > 0 and (side * q.body >= 0.6 * q.range or tail >= 0.5 * q.range):
        return signal(m, side, side * (m.price - (q.l if side > 0 else q.h)) + 0.1 * m.atr, 2, 150, "dipped to the steep 9 and 15 averages and closed strong")


# -- the opening ------------------------------------------------------------------------------------------------------------------------------
@rule("initial_balance", "First hour breakout", "The first hour was narrow; price leaves it on the right side of the day's average price. The target is the size of that hour", "web_ib", a_day=1)
def initial_balance(m, a):
    r = m.first(60)
    if r is None or m.since_open > 330 or not 0 < r[0] - r[1] < 0.75 * m.usual_range():
        return None
    for side, level in ((1, r[0]), (-1, r[1])):
        if broke(m, level, side) and side * (m.price - m.vwap) > 0:
            size = r[0] - r[1]
            s = signal(m, side, min(0.5 * size, 2 * m.atr15), 2, 240, "left the range of the first hour")
            if s:
                s.target = max(size, 1.5 * s.stop)
                return s


@rule("orb_fail", "Opening trap", "Price leaves the range of the first 15 minutes, does not get far and comes back inside: those who followed are caught. The trade goes to the other side", "web_ib", a_day=1)
def orb_fail(m, a):
    r = m.first(15)
    if r is None or not 25 <= m.since_open <= 180 or r[0] - r[1] < 1.2 * m.atr:
        return None
    b = m.f5.tail(8)
    for side, level, other in ((1, r[1], r[0]), (-1, r[0], r[1])):
        n = [i for i, x in enumerate(b[:-1]) if side * (x.c - level) < -0.1 * m.atr]
        if n and side * (b[-1].c - level) > 0 and turned(m, side):
            far = min(feet(b[n[0]:], side))
            s = signal(m, side, side * m.price - far + 0.1 * m.atr, 2, 180, "left the first 15 minutes, failed and came back")
            if s and side * (other - m.price) > 1.2 * s.stop:
                s.target = side * (other - m.price)
                return s


# -- buyers and sellers -------------------------------------------------------------------------------------------------------------------------
@rule("delta_div", "Order flow does not confirm", "Price makes a new low, but fewer sellers were in a hurry than at the last one (or the same at a high), and price turns", "web_cvd", a_day=2)
def delta_div(m, a):
    def find():
        b = m.f5.tail(30)
        total = sum(x.v for x in b)
        if len(b) < 30 or total <= 0:
            return ()
        run = np.cumsum([2 * x.buy - x.v for x in b])
        out = []
        for side in (1, -1):
            v = feet(b, side)
            i, j = min(range(24), key=lambda n: v[n]), min(range(26, 30), key=lambda n: v[n])
            if v[j] < v[i] and side * (run[j] - run[i]) > 0.03 * total:
                out.append((side, v[j]))
        return tuple(out)
    for side, far in kept(m.f5, "delta", find):
        if turned(m, side):
            return signal(m, side, side * m.price - far + 0.1 * m.atr, 2, 180, f"a new {'low' if side > 0 else 'high'}, but fewer {'sellers' if side > 0 else 'buyers'} in a hurry")


@rule("thin_zone", "Fast lane between busy prices", "Yesterday little was traded between two busy prices; price leaves one of them and often runs quickly to the next", "web_lvn", a_day=2)
def thin_zone(m, a):
    z = sorted(m.prev.zones or ())
    for x, y in zip(z, z[1:]):
        far = y[0] - x[1]
        if far < 2.5 * m.atr:
            continue
        for side, level in ((1, x[1]), (-1, y[0])):
            if broke(m, level, side) and side * (m.price - m.vwap) > 0:
                s = signal(m, side, 1.5 * m.atr, 2, 150, "left a busy price of yesterday into prices where little was traded")
                if s and far - side * (m.price - level) > 1.2 * s.stop:
                    s.target = min(far - side * (m.price - level), 4 * s.stop)
                    return s


@rule("flush", "Flush and turn", "Price runs fast, many positions are closed by force at the same time, then it turns: nobody is left to push it further", "web_flush", ("index", "stock", "crypto"), a_day=2)
def flush(m, a):
    b = m.f5.tail(24)
    if len(b) < 24 or m.oi_change(30) > (-0.004 if m.group == "crypto" else -0.01):
        return None
    for side in (1, -1):
        v = feet(b, side)
        far = min(v[-4:])
        push = max(tops(b[-9:], side)) - far
        loud = max(x.v for x in b[-4:]) >= 2 * sum(x.v for x in b[:-4]) / 20
        if far <= min(v) and push >= 3.5 * m.atr and loud and turned(m, side) and side * m.price - far < 0.5 * push:
            return signal(m, side, side * m.price - far + 0.1 * m.atr, 2, 120, f"fast run, open interest {m.oi_change(30):+.1%}, then a turn")


# -- the day options end ------------------------------------------------------------------------------------------------------------------------
@rule("expiry_break", "Expiry day, last hours", "On the day options end, price leaves the range of the last hour and a half in the afternoon while sellers of options give up. We buy the options of the next date", "web_expiry", ("index", "crypto"), a_day=1, speeds=1)
def expiry_break(m, a):
    if m.chain is None or not 45 * 60 <= m.chain[2] - m.ts <= 2.5 * 3600:
        return None
    for side in (1, -1):
        level = m.f5.high(18) if side > 0 else m.f5.low(18)
        left = m.walls is None or m.walls[2 if side > 0 else 3] <= 0
        if broke(m, level, side, 0.8) and m.rvol >= 1.1 and left:
            return signal(m, side, 1.1 * m.atr15, 3, 90, "left its range in the last hours before options end")


@rule("max_pain", "Pull of max pain", "On the day options end, price often drifts to the strike where all options together pay the least", "web_expiry", ("index", "crypto"), a_day=1, speeds=1)
def max_pain(m, a):
    if m.chain is None or m.pain is None or not 3600 <= m.chain[2] - m.ts <= 5 * 3600:
        return None
    way = m.pain - m.price
    side = 1 if way > 0 else -1
    if 1.5 * m.atr15 <= abs(way) <= 0.02 * m.price and side * m.moved(30) > 0 and turned(m, side):
        s = signal(m, side, 1.1 * m.atr15, 2, min(240, (m.chain[2] - m.ts) / 60 - 15), f"max pain is at {m.pain:g}")
        if s and abs(way) > 1.2 * s.stop:
            s.target = min(abs(way), 4 * s.stop)
            return s


# -- added on 1 January 2027 ------------------------------------------------------------------------------------------------------------------
@rule("leader_1115", "Leader at 11:15", "Two hours after the open the noise of the morning is over: buy calls on the five stocks that are up most since the open, never puts", "kiru_1115", ("stock",), a_day=1, speeds=1)
def leader_1115(m, a):
    if not 120 <= m.since_open < 125 or m.key not in a.leaders or m.price <= max(m.day.o, m.vwap):
        return None
    return signal(m, 1, min(m.price - m.day.o, 1.5 * m.atr15), 3, 360 - m.since_open, f"{m.price / m.day.o - 1:+.1%} since the open, one of the five strongest stocks at 11:15")


# -- the owner's own idea: catch the sudden move, mind the gap zones and the open interest in front of it, and do not give the gain back -----------
def zone_ahead(m, side: int, f=None) -> float:
    """How many usual 5-minute candles away is the next gap that a move against us left open (the drawn boxes)? 0: price stands in it. 99: none in the way.
    Looked for in the 5-minute candles, or in those of another length (f)."""
    f = f or m.f5

    def find():
        b, a, out = f.tail(150), m.atr if f is m.f5 else m.atr15, []
        n, c = len(b), [x.c for x in b]
        for i in range(1, n - 1):
            lo, hi = (b[i + 1].h, b[i - 1].l) if side > 0 else (b[i - 1].h, b[i + 1].l)
            if hi - lo > 0.15 * a and not any((x > hi if side > 0 else x < lo) for x in c[i + 2:]):
                out.append((lo, hi))
        return out
    far = [d for lo, hi in kept(f, f"zones{side}", find) if (d := ((lo - m.price) if side > 0 else (m.price - hi)) / m.atr) > -0.3]
    return max(0.0, min(far, default=99.0))


def sellers_ahead(m, side: int) -> tuple[float, float, str] | None:
    """The strikes in front of price where the most calls (or puts, on the way down) are open, and where the most were added today: how far away, in usual 5-minute candles.
    Those who sold them lose money when price gets there, so they defend it. None if we do not know the open interest right now."""
    if not m.strikes or m.ts - m.strikes[-1][0] > 900:
        return None
    _, calls, puts = m.strikes[-1]
    now, old = (calls, (m.begun or (calls, puts))[0]) if side > 0 else (puts, (m.begun or (calls, puts))[1])
    ahead = {k: v for k, v in now.items() if side * (k - m.price) >= -0.1 * m.atr and abs(k / m.price - 1) <= 0.04}
    if not ahead:
        return 99.0, 99.0, "no strike ahead"
    most = max(ahead, key=lambda k: (ahead[k], -abs(k - m.price)))
    added = {k: v - old.get(k, v) for k, v in ahead.items()}
    new = max(added, key=lambda k: (added[k], -abs(k - m.price)))
    far = lambda k: abs(k - m.price) / m.atr  # noqa: E731
    return far(most), far(new) if added[new] > 0 else 99.0, f"most open {'calls' if side > 0 else 'puts'} at {most:g}" + (f", most added today at {new:g}" if added[new] > 0 else "")


def oi_says(m, side: int) -> str:
    """What happened to the open calls and puts close to the price in the last ten minutes. Only written down, so that we can see later whether it helps."""
    now = m.strikes[-1]
    old = next((x for x in m.strikes if now[0] - x[0] <= 660), now)
    if old is now:
        return "OI change not known yet"
    near = sorted(now[1], key=lambda k: abs(k - m.price))[:7]
    c, p = (sum(now[i].get(k, 0.0) - old[i].get(k, 0.0) for k in near if k in old[i]) for i in (1, 2))
    both = sum(now[i].get(k, 0.0) for i in (1, 2) for k in near) or 1.0
    return f"in {(now[0] - old[0]) / 60:.0f} min calls {c / both:+.1%}, puts {p / both:+.1%}, OI {'agrees' if side * (p - c) > 0 else 'does not agree'}"


@rule("sudden_move", "Sudden move with open interest", "Price suddenly runs and leaves the range of the last 15 minutes, with the trend, with no open gap zone and no strike with many or many new open options close in front. No fixed target: once the gain is as large as the risk, two thirds of the best gain are kept",
      "owner_sudden", rest=15, a_day=6, speeds=1, lock=True)
def sudden_move(m, a):
    if m.since_open < (5 if m.group == "crypto" else 20):
        return None
    run, b, s = m.moved(3), m.f1.tail(17), m.f15.last
    side = 1 if run > 0 else -1
    if abs(run) < 0.8 * m.atr or len(b) < 17:
        return None
    if m.price <= max(x.h for x in b[:-2]) if side > 0 else m.price >= min(x.l for x in b[:-2]):
        return None
    if side * (s.e9 - s.e21) <= 0 or side * (m.price - m.vwap) <= 0:
        return None
    zone = zone_ahead(m, side)
    if zone <= 1:
        return None
    wall = sellers_ahead(m, side)
    if wall is None or min(wall[:2]) <= 3:
        return None
    return signal(m, side, 1.5 * m.atr, 2, 120, f"{abs(run) / m.atr:.1f} candles in 3 minutes, " + (f"next gap zone {zone:.1f} candles away, " if zone < 99 else "no gap zone ahead, ") + f"{wall[2]}; {oi_says(m, side)}")


@rule("box_gap", "Fall, box, gap: buy the return", "After a strong fall (or rise) along a line price rests in a narrow box for at least two hours; a strong 15-minute candle breaks out against the fall and leaves a gap. Bought is the first return into that gap. Stop behind the box, target: the next open gap zone",
      "owner_box", rest=60, a_day=2)
def box_gap(m, a):
    def find():
        b, u, out = m.f15.tail(75), m.atr15, []
        if len(b) < 50 or not u > 0:
            return out
        step = min(y.t - x.t for x, y in zip(b, b[1:]))
        for j in range(len(b) - 2, max(len(b) - 14, 40), -1):                         # the breakout candle; the one after it is finished too
            x, y, z = b[j - 1], b[j], b[j + 1]
            if z.t - x.t != 2 * step or m.ts - z.t > 4 * 3600:
                continue                                                                # a night lies between them, or between the gap and now
            for side in (1, -1):
                top, bottom = (z.l, x.h) if side > 0 else (z.h, x.l)
                if side * (top - bottom) < 0.1 * u or side * y.body < 0.8 * u:
                    continue
                hi, lo, n = x.h, x.l, 0
                for q in range(j - 1, j - 31, -1):                                      # the longest quiet stretch before it
                    h, l = max(hi, b[q].h), min(lo, b[q].l)
                    if h - l > 3 * u:
                        break
                    hi, lo, n = h, l, n + 1
                lead = b[max(0, j - n - 30):j - n]
                if n < 8 or not lead or side * (y.c - (hi if side > 0 else lo)) <= 0:
                    continue
                leg = (max(q.h for q in lead) - hi) if side > 0 else (lo - min(q.l for q in lead))
                later = b[j + 2:]
                if leg < 4 * u or any((q.l <= top) if side > 0 else (q.h >= top) for q in later) or max((side * ((q.h if side > 0 else q.l) - top) for q in later), default=0) > 6 * u:
                    continue
                out.append((side, top, lo if side > 0 else hi, n, leg / u))
        return out
    for side, top, edge, n, leg in kept(m.f15, "box_gap", find):
        stop = side * (m.price - edge) + 0.1 * m.atr15
        if side * (m.price - top) <= 0 and 0.4 * m.atr15 < stop <= 8 * m.atr:             # wider than other ideas may have it: behind the whole box
            far = zone_ahead(m, side, m.f15) * m.atr                                    # the next 15-minute gap zone in the way is the target, if it is worth it
            goal = 2 * stop if far >= 99 * m.atr else min(far, 4 * stop)
            if goal < 1.2 * stop:
                return None
            return Signal(side, stop, goal, 240, f"{'fall' if side > 0 else 'rise'} of {leg:.0f} candles, {n} candles in a box, then the first return into the gap of the breakout")


# -- added on 2 January 2027: what funds that follow the day's direction publish ------------------------------------------------------------------
@rule("usual_range", "Out of the usual range", "NIFTY is usually only so far from its open at each time of the day. Every half hour: if it is further away than on the last 14 days and on that side of the day's average price, buy in that direction and hold, if possible until the close",
      "web_noise", ("index",), rest=25, a_day=2, speeds=1)
def usual_range(m, a):
    side, since = m.outside, m.since_open
    if m.key != "NIFTY" or not side or not 30 <= since < 303 or since % 30 >= 2 or side * (m.price - m.vwap) <= 0:
        return None
    edge = m.edges[0 if side > 0 else 1]
    back = side * (m.price - (max if side > 0 else min)(edge, m.vwap))                   # back inside, or through the average price: then the day has changed its mind
    stop = min(max(back, 3 * m.atr), 8 * m.atr)
    return Signal(side, stop, 3 * stop, 359 - since, f"{m.price / m.day.o - 1:+.2%} since the open, more than usual at this time")


@rule("one_way", "Nearly all stocks go one way", "In a 5-minute candle that has just ended, at least 85 percent of the thirty largest stocks went the same way, and NIFTY is on that side of its open: it often goes on",
      "ig_one_way", ("index",), rest=30, speeds=1)
def one_way(m, a):
    side, since = 1 if a.together > 0 else -1, m.since_open
    if m.key != "NIFTY" or abs(a.together) < 0.85 or not 10 <= since <= 336 or not fresh(m, m.f5) or side * (m.price - m.day.o) <= 0:
        return None
    b = m.f5.bars[-1]
    stop = min(max(side * (m.price - (b.l if side > 0 else b.h)), 1.5 * m.atr), 5 * m.atr)
    return Signal(side, stop, 3 * stop, 359 - since, f"{abs(a.together):.0%} of the large stocks went {'up' if side > 0 else 'down'} in the last five minutes")
