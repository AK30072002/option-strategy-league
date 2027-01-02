"""One market as every strategy sees it: finished candles, the candle that is still forming, the day's levels, volume, order book, open interest and news.

Nothing here knows the future. Values of a forming candle change until it is finished, as on a live chart."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from .clock import session

KEEP = 420


def once(f):
    """The answer is kept until the next price: many strategies ask the same."""
    name = f.__name__

    def ask(self, *a):
        k = (name, *a)
        if k not in self.memo:
            self.memo[k] = f(self, *a)
        return self.memo[k]
    ask.__doc__ = f.__doc__
    return ask


def _ema(old: float | None, x: float, n: int) -> float:
    return x if old is None else old + (x - old) * 2 / (n + 1)


@dataclass(slots=True)
class Bar:
    t: float
    o: float
    h: float
    l: float  # noqa: E741
    c: float
    v: float = 0.0
    buy: float = 0.0          # part of the volume where the buyer was in a hurry (measured for crypto, estimated for India)
    oi: float = 0.0

    @property
    def body(self) -> float:
        return self.c - self.o

    @property
    def range(self) -> float:
        return self.h - self.l


@dataclass(slots=True)
class State:
    """Indicators after the last finished candle. `step` gives them with one more candle and leaves this one unchanged."""
    n: int = 0
    pc: float | None = None
    e5: float | None = None
    e9: float | None = None
    e15: float | None = None
    e21: float | None = None
    e26: float | None = None
    e12: float | None = None
    e50: float | None = None
    e200: float | None = None
    sig: float | None = None
    atr: float = 0.0
    up14: float = 0.0
    dn14: float = 0.0
    up2: float = 0.0
    dn2: float = 0.0
    su: float = 0.0           # supertrend: upper and lower line and the side
    sl: float = 0.0
    side: int = 0
    ph: float = 0.0           # high and low of the last candle
    pl: float = 0.0
    dmp: float = 0.0          # directional movement and its strength (ADX)
    dmm: float = 0.0
    adx: float = 0.0
    sar: float = 0.0          # parabolic stop: the line, the furthest price, the speed and the side
    far: float = 0.0
    speed: float = 0.02
    way: int = 1

    def step(self, b: Bar) -> "State":
        s, c, first = State(self.n + 1, b.c), b.c, self.pc is None
        s.e5, s.e9, s.e12, s.e15, s.e21, s.e26, s.e50, s.e200 = (_ema(x, c, n) for x, n in ((self.e5, 5), (self.e9, 9), (self.e12, 12), (self.e15, 15), (self.e21, 21), (self.e26, 26), (self.e50, 50), (self.e200, 200)))
        s.sig = _ema(self.sig, s.e12 - s.e26, 9)
        tr = b.h - b.l if first else max(b.h - b.l, abs(b.h - self.pc), abs(b.l - self.pc))
        k = min(s.n, 14)
        s.atr = self.atr + (tr - self.atr) / k
        d = 0.0 if first else c - self.pc
        s.up14, s.dn14 = self.up14 + (max(d, 0) - self.up14) / k, self.dn14 + (max(-d, 0) - self.dn14) / k
        up, down = (0.0, 0.0) if first else (b.h - self.ph, self.pl - b.l)
        s.dmp = self.dmp + ((up if up > down and up > 0 else 0.0) - self.dmp) / k
        s.dmm = self.dmm + ((down if down > up and down > 0 else 0.0) - self.dmm) / k
        s.adx = self.adx + ((100 * abs(s.dmp - s.dmm) / (s.dmp + s.dmm) if s.dmp + s.dmm else 0.0) - self.adx) / k
        s.ph, s.pl = b.h, b.l
        if first:
            s.sar, s.far = b.l, b.h
        else:
            x = self.sar + self.speed * (self.far - self.sar)
            x = min(x, self.pl) if self.way > 0 else max(x, self.ph)
            if (b.l < x) if self.way > 0 else (b.h > x):
                s.way, s.sar, s.far = -self.way, self.far, b.l if self.way > 0 else b.h
            else:
                new = max(self.far, b.h) if self.way > 0 else min(self.far, b.l)
                s.way, s.sar, s.far, s.speed = self.way, x, new, min(0.2, self.speed + 0.02) if new != self.far else self.speed
        k = min(s.n, 2)
        s.up2, s.dn2 = self.up2 + (max(d, 0) - self.up2) / k, self.dn2 + (max(-d, 0) - self.dn2) / k
        mid = (b.h + b.l) / 2
        u, lo = mid + 3 * s.atr, mid - 3 * s.atr
        s.su = u if first or u < self.su or self.pc > self.su else self.su
        s.sl = lo if first or lo > self.sl or self.pc < self.sl else self.sl
        s.side = (1 if c >= mid else -1) if first else 1 if c > (self.su if self.side < 0 else s.su) else -1 if c < (self.sl if self.side > 0 else s.sl) else self.side
        return s

    @property
    def macd(self) -> float:
        return self.e12 - self.e26 - self.sig

    @property
    def rsi(self) -> float:
        return 50.0 if self.up14 + self.dn14 == 0 else 100 * self.up14 / (self.up14 + self.dn14)

    @property
    def rsi2(self) -> float:
        return 50.0 if self.up2 + self.dn2 == 0 else 100 * self.up2 / (self.up2 + self.dn2)


class Frame:
    """Candles of one length. `bars` are finished, `live` is forming, `last` and `now` are the indicators without and with it."""

    def __init__(self, minutes: int):
        self.minutes = minutes
        self.bars: deque[Bar] = deque(maxlen=KEEP)
        self.last = State()
        self.before = State()                # the indicators one candle earlier, to see a crossing
        self.live: Bar | None = None
        self._now: State | None = None
        self.rsis: deque[float] = deque(maxlen=60)
        self._tails: dict[int, list[Bar]] = {}
        self.kept: dict[str, object] = {}    # patterns found after the last finished candle

    def add(self, m: Bar, start: float) -> bool:
        """Takes one finished minute or the forming one again. True if a candle was finished by this."""
        done = False
        if self.live is not None and start > self.live.t:
            self._finish()
            done = True
        if self.live is None:
            self.live = Bar(start, m.o, m.h, m.l, m.c, 0.0, 0.0, m.oi)
        b = self.live
        b.h, b.l, b.c, b.oi = max(b.h, m.h), min(b.l, m.l), m.c, m.oi or b.oi
        self._now = None
        return done

    def _finish(self) -> None:
        self.before, self.last = self.last, self.last.step(self.live)
        self.bars.append(self.live)
        self.rsis.append(self.last.rsi)
        self.live = self._now = None
        self._tails.clear()
        self.kept.clear()

    def tail(self, n: int) -> list[Bar]:
        """The last n finished candles."""
        if n not in self._tails:
            self._tails[n] = [self.bars[i] for i in range(max(-n, -len(self.bars)), 0)]
        return self._tails[n]

    @property
    def now(self) -> State:
        if self._now is None:
            self._now = self.last.step(self.live) if self.live else self.last
        return self._now

    def closes(self, n: int) -> np.ndarray:
        b = self.bars
        return np.array([b[i].c for i in range(max(0, len(b) - n), len(b))])

    def high(self, n: int, skip: int = 0) -> float:
        b, e = self.bars, len(self.bars) - skip
        return max((b[i].h for i in range(max(0, e - n), e)), default=float("inf"))

    def low(self, n: int, skip: int = 0) -> float:
        b, e = self.bars, len(self.bars) - skip
        return min((b[i].l for i in range(max(0, e - n), e)), default=float("-inf"))


@dataclass(slots=True)
class Day:
    """What is known about one market day."""
    day: object
    open_at: float
    o: float
    h: float
    l: float  # noqa: E741
    c: float
    pv: float = 0.0           # for the average price of the day
    v: float = 0.0
    w: float = 0.0
    ppv: float = 0.0          # and for how far prices usually are from it
    minutes: list[Bar] = field(default_factory=list)
    zones: list[tuple[float, float, bool]] | None = None
    value: tuple[float, float, float] | None = None

    @property
    def vwap(self) -> float:
        return self.pv / self.w if self.w else self.c


STEP = 2e-4


def volume_by_price(ms: list[Bar]) -> tuple[list[tuple[float, float, bool]], tuple[float, float, float] | None]:
    """Busy prices of a day (low, high, busiest) and its value area (low, busiest price, high: 70% of the volume)."""
    if len(ms) < 60:
        return [], None
    h, l, v = (np.array([getattr(m, k) for m in ms]) for k in "hlv")  # noqa: E741
    if v.sum() <= 0:
        return [], None
    lo, s = float(l.min()), float(l.min()) * STEP
    n = int((float(h.max()) - lo) / s) + 1
    if n < 8:
        return [], None
    if n > 4000:
        s *= n / 4000
        n = int((float(h.max()) - lo) / s) + 1
    a, b = ((l - lo) / s).astype(int), np.minimum(((h - lo) / s).astype(int), n - 1)
    q, w = np.zeros(n + 1), v / (b - a + 1)
    np.add.at(q, a, w)
    np.add.at(q, b + 1, -w)
    k = np.exp(-0.5 * (np.arange(-6, 7) / 2) ** 2)
    x = np.convolve(np.pad(np.cumsum(q)[:n], 6), k / k.sum(), "valid")
    best, out, wide = int(np.argmax(x)), [], max(4, n // 60)
    for i in range(n):
        if i != best:
            if not (0 < i < n - 1 and x[i] >= x[i - 1] and x[i] > x[i + 1] and x[i] >= x.mean()):
                continue
            dips = []
            for side in (x[:i][::-1], x[i + 1:]):
                j = int(np.argmax(side > x[i])) if (side > x[i]).any() else len(side)
                dips.append(float(side[:j].min()) if j else float(x[i]))
            if 1 - max(dips) / x[i] < 0.30:
                continue
        a_ = b_ = i
        while a_ > 0 and x[a_ - 1] >= 0.7 * x[i] and i - a_ < wide:
            a_ -= 1
        while b_ < n - 1 and x[b_ + 1] >= 0.7 * x[i] and b_ - i < wide:
            b_ += 1
        out.append((lo + a_ * s, lo + (b_ + 1) * s, i == best))
    lo_, hi_, got, all_ = best, best, x[best], x.sum()
    while got < 0.7 * all_ and (lo_ > 0 or hi_ < n - 1):
        down, up = x[lo_ - 1] if lo_ > 0 else -1.0, x[hi_ + 1] if hi_ < n - 1 else -1.0
        if up >= down:
            hi_, got = hi_ + 1, got + up
        else:
            lo_, got = lo_ - 1, got + down
    return out, (lo + lo_ * s, lo + (best + 0.5) * s, lo + (hi_ + 1) * s)


class Market:
    def __init__(self, key: str, group: str, name: str = ""):
        self.key, self.group, self.name = key, group, name or key
        self.memo: dict = {}
        self._ts = 0.0
        self.f1, self.f5, self.f15, self.f60 = Frame(1), Frame(5), Frame(15), Frame(60)
        self.f3, self.f10, self.f30, self.f120 = Frame(3), Frame(10), Frame(30), Frame(120)
        self.frames = (self.f3, self.f5, self.f10, self.f15, self.f30, self.f60, self.f120)
        self.prev2: Day | None = None                        # the day before yesterday
        self.speeds = (self, View(self, 0.6, self.f3, self.f10, self.f30), View(self, 2.0, self.f10, self.f30, self.f120))
        self.day: Day | None = None
        self.prev: Day | None = None
        self.ranges: deque[float] = deque(maxlen=10)          # high to low of the last days, as a share
        self.usual: dict[int, deque[float]] = {}              # volume by quarter of an hour since the open, over the last days
        self.way: tuple[np.ndarray, np.ndarray] | None = None # minutes since the open, and how far from its open this market usually is by then (average share, last 14 days)
        self.left: tuple[np.ndarray, np.ndarray] | None = None          # the same times, and how far it usually still goes from then on
        self.levels: list[list[float]] = []                   # support and resistance: price, day candles that turned there, candles of all kinds (levels.py)
        self.size = 0.0                                       # the usual size of a day, in points
        self.price = 0.0
        self.book = 0.0              # waiting orders: +1 all buyers, -1 all sellers
        self.books: deque[tuple[float, float]] = deque(maxlen=400)
        self.oi = 0.0
        self.walls: tuple[float, float, float, float] | None = None     # busiest call strike and put strike by open interest, and how it changed in 15 minutes
        self.chain: tuple[float, float, float] | None = None            # open puts and calls close to the price, and when these options end
        self.pain: float | None = None       # the strike where all open options of the next date together pay the least
        self.strikes: deque[tuple[float, dict[float, float], dict[float, float]]] = deque(maxlen=48)      # when, open calls and open puts by strike
        self.hours: deque[tuple[float, dict[float, float], dict[float, float]]] = deque(maxlen=8)         # the same once an hour, for markets that never close
        self.begun: tuple[dict[float, float], dict[float, float]] | None = None                          # and as it was this morning
        self.news: list[tuple[float, int, str]] = []         # when first seen, tone, headline
        self.tape_at = 0.0

    # -- data in ------------------------------------------------------------------------------------
    def minute(self, b: Bar) -> bool:
        """A finished minute, or the forming one as it stands now. Gives True when a new minute began."""
        self.memo.clear()
        d, open_at = session(self.group, b.t)
        fresh = self.f1.live is None or b.t > self.f1.live.t
        if not fresh and b.t < self.f1.live.t:
            return False
        if self.day is None or d != self.day.day:
            self._new_day(d, open_at, b)
        if fresh and self.f1.live is not None:
            self._end_minute(self.f1.live)
        if fresh:
            self.f1.add(b, b.t)
        live = self.f1.live
        live.o, live.h, live.l, live.c, live.v, live.buy, live.oi = b.o, b.h, b.l, b.c, b.v, b.buy, b.oi or live.oi
        self.f1._now = None
        for f in self.frames:
            step = f.minutes * 60
            f.add(b, open_at + (b.t - open_at) // step * step)
        x = self.day
        x.h, x.l, x.c = max(x.h, b.h), min(x.l, b.l), b.c
        self.price, self.oi = b.c, b.oi or self.oi
        return fresh

    def _end_minute(self, m: Bar) -> None:
        d, open_at = session(self.group, m.t)
        x = self.day if self.day and self.day.day == d else self.prev
        if x is not None and x.day == d:
            w = m.v or 1e-9
            p = (m.h + m.l + m.c) / 3
            x.pv, x.ppv, x.w, x.v = x.pv + p * w, x.ppv + p * p * w, x.w + w, x.v + m.v
            x.minutes.append(m)
        for f in self.frames:
            step = f.minutes * 60
            at = open_at + (m.t - open_at) // step * step
            for b in ((f.live,) if f.live else ()) + ((f.bars[-1],) if f.bars else ()):
                if b.t == at:
                    b.v, b.buy = b.v + m.v, b.buy + m.buy
                    break

    def _new_day(self, d, open_at: float, b: Bar) -> None:
        if self.f1.live is not None:
            self._end_minute(self.f1.live)
            self.f1._finish()
            for f in self.frames:
                if f.live:
                    f._finish()
        x = self.day
        if x is not None and len(x.minutes) >= 60:
            x.zones, x.value = volume_by_price(x.minutes)
            self.ranges.append(x.h / x.l - 1)
            q: dict[int, float] = {}
            for m in x.minutes:
                i = int((m.t - x.open_at) // 900)
                q[i] = q.get(i, 0.0) + m.v
            for i, v in q.items():
                self.usual.setdefault(i, deque(maxlen=10)).append(v)
            x.minutes = []
            self.prev2, self.prev = self.prev, x
        self.day = Day(d, open_at, b.o, b.h, b.l, b.c)

    # -- what the strategies ask ---------------------------------------------------------------------
    @property
    def ts(self) -> float:
        return self._ts

    @ts.setter
    def ts(self, now: float) -> None:
        self._ts = now
        self.memo.clear()

    @property
    def ready(self) -> bool:
        return self.prev is not None and self.f5.last.n >= 60 and self.f15.last.n >= 25 and self.f5.last.atr > 0

    @property
    def atr(self) -> float:
        """The usual size of a 5-minute candle."""
        return self.f5.last.atr

    @property
    def atr15(self) -> float:
        return self.f15.last.atr

    @property
    @once
    def vwap(self) -> float:
        d, m = self.day, self.f1.live
        w = m.v or 1e-9
        return (d.pv + (m.h + m.l + m.c) / 3 * w) / (d.w + w)

    @property
    @once
    def vwap_sd(self) -> float:
        """How far prices usually were from the day's average price (one standard deviation)."""
        d = self.day
        return max(d.ppv / d.w - (d.pv / d.w) ** 2, 0.0) ** 0.5 if d.w else 0.0

    @property
    def since_open(self) -> float:
        """Minutes since the market opened."""
        return (self.ts - self.day.open_at) / 60

    @property
    @once
    def edges(self) -> tuple[float, float] | None:
        """The usual range at this time of the day: the higher (lower) of today's open and yesterday's close, plus (minus) the average distance from the open at this time over the last 14 days.
        After Zarattini, Aziz and Barbon, "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)", 2024."""
        d, p = self.day, self.prev
        if self.way is None or d is None or p is None or self.since_open < 5:
            return None
        x = float(np.interp(self.since_open, *self.way))
        return max(d.o, p.c) * (1 + x), min(d.o, p.c) * (1 - x)

    @property
    @once
    def outside(self) -> int:
        """Has the market left that range? 1 above it, -1 below it, 0 inside it or not known."""
        e = self.edges
        return 0 if e is None else 1 if self.price > e[0] else -1 if self.price < e[1] else 0

    @once
    def first(self, minutes: int) -> tuple[float, float] | None:
        """High and low of the first minutes of the day, once they are over."""
        if self.since_open < minutes:
            return None
        x = [m for m in self.day.minutes[:minutes] if m.t < self.day.open_at + minutes * 60]
        return (max(m.h for m in x), min(m.l for m in x)) if len(x) >= minutes * 0.6 else None

    def span(self, a: float, b: float) -> tuple[float, float] | None:
        """High and low between two moments of today."""
        x = [m for m in self.day.minutes if a <= m.t < b]
        return (max(m.h for m in x), min(m.l for m in x)) if len(x) >= (b - a) / 60 * 0.6 else None

    @property
    @once
    def rvol(self) -> float:
        """Volume of the last 15 minutes against the same time on other days."""
        ms, i = self.day.minutes[-15:], int(max(0.0, self.ts - self.day.open_at) // 900)
        want = [sum(self.usual[j]) / len(self.usual[j]) for j in (i, i - 1) if self.usual.get(j)]
        got = sum(m.v for m in ms) + (self.f1.live.v if self.f1.live else 0)
        return got / (sum(want) / len(want)) if want and sum(want) > 0 and len(ms) >= 10 else 1.0

    @once
    def flow(self, minutes: int) -> float:
        """Buyers in a hurry minus sellers in a hurry over the last minutes, as a share of the volume."""
        b = self.f1.bars
        ms = [b[i] for i in range(max(0, len(b) - minutes), len(b))] + ([self.f1.live] if self.f1.live else [])
        v = sum(m.v for m in ms)
        return (2 * sum(m.buy for m in ms) - v) / v if v > 0 else 0.0

    def moved(self, minutes: int) -> float:
        b = self.f1.bars
        return self.price - b[-minutes].c if len(b) >= minutes else 0.0

    @once
    def oi_change(self, minutes: int) -> float:
        """Change of open interest over the last minutes, as a share."""
        b = self.f1.bars
        if len(b) < minutes or not self.oi:
            return 0.0
        a = b[-minutes].oi
        return self.oi / a - 1 if a else 0.0

    @once
    def straight(self, minutes: int = 60) -> float:
        """How much of the ground price covered was progress: 1 is a straight line, near 0 is to and fro. The sign is the direction."""
        b = self.f1.bars
        if len(b) < minutes:
            return 0.0
        c = [b[i].c for i in range(len(b) - minutes, len(b))] + [self.price]
        ground = sum(abs(y - x) for x, y in zip(c, c[1:]))
        return (c[-1] - c[0]) / ground if ground else 0.0

    @once
    def book_mean(self, seconds: float) -> float:
        x = [v for t, v in self.books if t >= self.ts - seconds]
        return float(np.mean(x)) if x and self.books[0][0] <= self.ts - 0.8 * seconds else 0.0

    def usual_range(self) -> float:
        return sum(self.ranges) / len(self.ranges) * self.price if self.ranges else 0.0

    def mood(self, minutes: float = 60) -> int:
        """Tone of the news first seen in the last minutes."""
        return int(np.sign(sum(s for t, s, _ in self.news if 0 <= self.ts - t <= minutes * 60)))


class View:
    """The same market seen with shorter or longer candles. Everything that is counted in minutes is stretched with them."""
    __slots__ = ("m", "k", "f5", "f15", "f60")

    def __init__(self, m: Market, k: float, a: Frame, b: Frame, c: Frame):
        self.m, self.k, self.f5, self.f15, self.f60 = m, k, a, b, c

    def __getattr__(self, name: str):
        return getattr(self.m, name)

    @property
    def ready(self) -> bool:
        return self.m.ready and self.f5.last.n >= 60 and self.f15.last.n >= 25 and self.f60.last.n >= 9 and self.f5.last.atr > 0

    @property
    def atr(self) -> float:
        return self.f5.last.atr

    @property
    def atr15(self) -> float:
        return self.f15.last.atr

    def first(self, minutes: int):
        return self.m.first(round(minutes * self.k))

    def flow(self, minutes: int) -> float:
        return self.m.flow(round(minutes * self.k))

    def moved(self, minutes: int) -> float:
        return self.m.moved(round(minutes * self.k))

    def oi_change(self, minutes: int) -> float:
        return self.m.oi_change(round(minutes * self.k))

    def straight(self, minutes: int = 60) -> float:
        return self.m.straight(round(minutes * self.k))


SPEEDS = ("", "fast", "slow")          # candles of 5, 15 and 60 minutes; of 3, 10 and 30; of 10, 30 and 120
