"""The strategies. Each one is a fixed rule: the same prices always give the same answer. No chance, no AI, no hidden settings.

A strategy looks at one market and answers with a side, a stop, a target and how long it may take, or with nothing. It never sees the results
of the others. The ideas come from public places (docs/SOURCES.md); the exact rules are our own reading of them and stay as they are for the whole test."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha1
from math import floor, log10

from .clock import new_york
from .market import Market

ALL = ("index", "stock", "mcx", "crypto")


@dataclass(slots=True)
class Signal:
    side: int                 # 1 buys a call, -1 buys a put
    stop: float               # distance from the price of now
    target: float
    minutes: float            # the trade is closed after this at the latest
    why: str


@dataclass(slots=True)
class Around:
    """What a strategy may know about other markets."""
    lead: Market | None = None          # NIFTY for Indian stocks, Bitcoin for Ethereum
    mate: Market | None = None          # the market that usually moves with this one: NIFTY and Bank NIFTY, gold and silver, Bitcoin and Ethereum
    breadth: float = 0.0                # +1 all stocks above their average price of the day, -1 all below
    leaders: frozenset[str] = frozenset()       # the five stocks that are up most since the open
    together: float = 0.0               # of the thirty largest stocks, the share that went the same way in the 5-minute candle that has just ended; negative if down


@dataclass(frozen=True, slots=True)
class Rule:
    key: str
    name: str
    idea: str
    source: str
    groups: tuple[str, ...]
    look: Callable[[Market, Around], Signal | None]
    rest: int = 60                       # minutes until the same market may signal again
    a_day: int = 3                       # signals per market and day
    control: bool = False
    speeds: int = 3                      # 1: only with the usual candles, because time or orders decide, not candles
    lock: bool = False                   # its own way out is the premium lock (accounts.locked), not a fixed target


RULES: dict[str, Rule] = {}


def rule(key: str, name: str, idea: str, source: str, groups: tuple[str, ...] = ALL, **k):
    def keep(f):
        RULES[key] = Rule(key, name, idea, source, groups, f, **k)
        return f
    return keep


def signal(m: Market, side: int, stop: float, times: float, minutes: float, why: str) -> Signal | None:
    """The stop is kept between 0.8 and 5 usual 5-minute candles: nearer is noise, further is not worth an option."""
    stop = max(stop, 0.8 * m.atr)
    if stop > 5 * m.atr or stop <= 0:
        return None
    return Signal(side, stop, stop * times, minutes, why)


def broke(m: Market, level: float, side: int, far: float = 0.6) -> bool:
    """Price goes through the level now: the last finished 5-minute candle closed on the other side, and it is not far gone yet."""
    d = side * (m.price - level)
    return 0 < d <= far * m.atr and side * (m.f5.bars[-1].c - level) <= 0


def trend(m: Market, frame: str = "f15") -> int:
    """Up if the 9 average is above the 21 average and price is above the 21 average, down the other way round."""
    s = getattr(m, frame).now
    return 1 if s.e9 > s.e21 and m.price > s.e21 else -1 if s.e9 < s.e21 and m.price < s.e21 else 0


def turned(m: Market, side: int) -> bool:
    """The forming 5-minute candle goes beyond the end of the last finished one, in our direction."""
    b = m.f5.bars[-1]
    return m.price > b.h if side > 0 else m.price < b.l


# -- breakouts ----------------------------------------------------------------------------------------------------------------------
@rule("orb15", "Opening range breakout, 15 minutes", "Price leaves the range of the first 15 minutes with more volume than usual", "algotest,tv_buying", a_day=2)
def orb15(m, a):
    r = m.first(15)
    if r is None or m.since_open > 180 or not 0.4 * m.atr15 <= r[0] - r[1] <= 3 * m.atr15 or m.rvol < 1.2:
        return None
    for side, level in ((1, r[0]), (-1, r[1])):
        if broke(m, level, side):
            return signal(m, side, min(r[0] - r[1], 1.5 * m.atr15) + abs(m.price - level), 2, 180, f"left the range of the first 15 minutes with {m.rvol:.1f} times the usual volume")


@rule("orb_retest", "Opening range: breakout, then retest", "After the breakout of the first 30 minutes price comes back to the edge, holds it and turns", "tv_ideas", a_day=2)
def orb_retest(m, a):
    r = m.first(30)
    if r is None or not 45 <= m.since_open <= 300:
        return None
    b = m.f5.tail(10)
    for side, level in ((1, r[0]), (-1, r[1])):
        out = any(side * (x.c - level) > 0.5 * m.atr for x in b[:-1])
        back = abs((b[-1].l if side > 0 else b[-1].h) - level) <= 0.25 * m.atr and side * (b[-1].c - level) > 0
        if out and back and turned(m, side):
            return signal(m, side, side * (m.price - level) + 0.6 * m.atr, 2, 180, "broke out of the first 30 minutes, came back to the edge and held it")


@rule("pdh_pdl", "Break of yesterday's high or low", "Price goes beyond yesterday's high or low with volume", "tv_howto", a_day=2)
def pdh_pdl(m, a):
    if m.since_open < 15 or m.rvol < 1.3:
        return None
    for side, level in ((1, m.prev.h), (-1, m.prev.l)):
        if broke(m, level, side) and side * (m.price - m.vwap) > 0:
            return signal(m, side, 1.2 * m.atr15, 2, 240, f"broke yesterday's {'high' if side > 0 else 'low'} with {m.rvol:.1f} times the usual volume")


@rule("donchian", "Turtle breakout, 20 candles of 15 minutes", "The highest or lowest price of the last 20 candles is broken; the stop is far, the target further", "turtle", rest=180, a_day=2)
def donchian(m, a):
    f = m.f15
    if len(f.bars) < 21:
        return None
    for side, level in ((1, f.high(20)), (-1, f.low(20))):
        if side * (m.price - level) > 0 and side * (f.bars[-1].c - level) <= 0 and side * (m.price - level) < 0.4 * m.atr15:
            return signal(m, side, 1.5 * m.atr15, 3, 360, f"{'highest' if side > 0 else 'lowest'} price of 20 candles of 15 minutes")


@rule("squeeze", "Squeeze: quiet, then a burst", "The Bollinger bands were inside the Keltner channel for at least six candles; now price bursts out", "squeeze", a_day=2)
def squeeze(m, a):
    f = m.f5
    if len(f.bars) < 40:
        return None
    c = f.closes(28)
    tight = 0
    for i in range(len(c) - 1, 19, -1):
        w = c[i - 19:i + 1]
        if 2 * w.std() < 1.5 * m.atr:
            tight += 1
        else:
            break
    if tight < 6:
        return None
    w = c[-20:]
    for side in (1, -1):
        if broke(m, w.mean() + side * 2 * w.std(), side, 1.0) and side * f.now.macd > 0 and m.rvol >= 1.1:
            return signal(m, side, 1.5 * m.atr, 2.5, 150, f"{tight} quiet candles, then a burst")


@rule("inside_bar", "Inside candle breakout, 15 minutes", "A 15-minute candle lies fully inside the one before; price leaves the larger candle", "power_stocks", a_day=2)
def inside_bar(m, a):
    b = m.f15.bars
    if len(b) < 2 or not (b[-1].h <= b[-2].h and b[-1].l >= b[-2].l) or not 0.5 * m.atr15 <= b[-2].range <= 2 * m.atr15:
        return None
    for side, level in ((1, b[-2].h), (-1, b[-2].l)):
        if 0 < side * (m.price - level) < 0.4 * m.atr15 and trend(m, "f60") != -side:
            return signal(m, side, min(b[-2].range, 1.2 * m.atr15), 2, 180, "left the candle that held the inside candle")


@rule("cpr", "Narrow central pivot range", "Yesterday's pivots lie close together, which often comes before a day with a trend; price leaves them", "cpr", a_day=2)
def cpr(m, a):
    y = m.prev
    p, bc = (y.h + y.l + y.c) / 3, (y.h + y.l) / 2
    lo, hi = min(bc, 2 * p - bc), max(bc, 2 * p - bc)
    if hi - lo > 0.10 * m.usual_range() or m.since_open < 10:
        return None
    for side, level in ((1, hi), (-1, lo)):
        if broke(m, level, side) and side * (m.price - m.vwap) > 0:
            return signal(m, side, max(hi - lo, 1.2 * m.atr) + 0.3 * m.atr, 2.5, 240, "left a narrow central pivot range")


@rule("session_open", "London and New York open", "Price leaves the range of the hour before the large session opens", "gs_reel", ("mcx", "crypto"), a_day=2)
def session_open(m, a):
    ny = new_york(m.ts)
    if ny.weekday() > 4:
        return None
    for name, h, mi in (("London", 3, 0), ("New York", 9, 30)):
        start = ny.replace(hour=h, minute=mi, second=0, microsecond=0).timestamp()
        if 0 <= m.ts - start <= 5400:
            r = m.span(start - 3600, start)
            if r is None or r[0] - r[1] > 3 * m.atr15:
                return None
            for side, level in ((1, r[0]), (-1, r[1])):
                if broke(m, level, side) and m.rvol >= 1.0:
                    return signal(m, side, min(max(r[0] - r[1], m.atr15), 1.5 * m.atr15), 2, 180, f"left the range of the hour before {name} opened")


@rule("eia", "US oil and gas stock report", "On Wednesday (crude) and Thursday (gas) at 10:30 New York time: ignore the first half minute, then follow the way out of the 15 minutes before", "eia", ("mcx",), a_day=1, speeds=1)
def eia(m, a):
    ny = new_york(m.ts)
    if not (("CRUDE" in m.key and ny.weekday() == 2) or ("NAT" in m.key and ny.weekday() == 3)):
        return None
    start = ny.replace(hour=10, minute=30, second=0, microsecond=0).timestamp()
    r = m.span(start - 900, start) if 30 <= m.ts - start <= 2700 else None
    if r is None:
        return None
    for side, level in ((1, r[0]), (-1, r[1])):
        if side * (m.price - level) > 0.1 * m.atr:
            return signal(m, side, max(min(r[0] - r[1], 2 * m.atr15), 1.5 * m.atr), 2, 90, "left the range from before the stock report")


@rule("gap_go", "Gap and go", "The market opened well away from yesterday's close and goes on the same way after 15 minutes", "tv_ideas", ("index", "stock"), a_day=1)
def gap_go(m, a):
    r, gap = m.first(15), m.day.o / m.prev.c - 1
    if r is None or m.since_open > 90 or abs(gap) < 0.25 * m.usual_range() / m.price:
        return None
    side = 1 if gap > 0 else -1
    level = r[0] if side > 0 else r[1]
    if broke(m, level, side) and side * (m.price - m.vwap) > 0 and side * (r[1 if side > 0 else 0] - m.prev.c) > 0:
        return signal(m, side, min(r[0] - r[1], 1.5 * m.atr15), 2, 180, f"opened {gap:+.1%} away and went on")


# -- with the trend -----------------------------------------------------------------------------------------------------------------
@rule("vwap_pullback", "Pullback to the day's average price", "In a trend price comes back to the average price of the day and turns there", "univest,tv_buying")
def vwap_pullback(m, a):
    side, b, v = trend(m), m.f5.bars[-1], m.vwap
    if side == 0 or m.since_open < 30 or trend(m, "f5") == -side:
        return None
    if abs((b.l if side > 0 else b.h) - v) <= 0.3 * m.atr and side * (b.c - v) > 0 and turned(m, side):
        return signal(m, side, side * (m.price - v) + 0.7 * m.atr, 2, 180, "came back to the day's average price and turned in the direction of the trend")


@rule("ema_cross", "9 and 26 average cross", "The 9 average crosses the 26 average on finished 5-minute candles", "marketcalls", a_day=2, rest=120)
def ema_cross(m, a):
    x, y = m.f5.before, m.f5.last
    if x.e9 is None or m.f5.live is None or m.ts - m.f5.live.t > 60:
        return None
    side = 1 if x.e9 <= x.e26 and y.e9 > y.e26 else -1 if x.e9 >= x.e26 and y.e9 < y.e26 else 0
    if side and side * (m.price - y.e26) > 0:
        return signal(m, side, 1.8 * m.atr, 2, 240, "the 9 average crossed the 26 average")


@rule("nine_ema_pivot", "9 average and the day's pivot", "A 5-minute candle closes beyond the 9 average and beyond the pivot of the day", "raj_pandya", a_day=2)
def nine_ema_pivot(m, a):
    y, b, f = m.prev, m.f5.bars, m.f5
    p = (y.h + y.l + y.c) / 3
    if len(b) < 3 or f.live is None or m.ts - f.live.t > 60 or m.since_open < 10:
        return None
    x, z = b[-2], b[-1]
    for side in (1, -1):
        new = side * (z.c - p) > 0 and side * (z.c - f.last.e9) > 0 and not (side * (x.c - p) > 0 and side * (x.c - f.before.e9) > 0)
        if new and side * z.body > 0 and side * (f.last.rsi - 50) > 0:
            return signal(m, side, side * (m.price - (z.l if side > 0 else z.h)) + 0.2 * m.atr, 2, 180, "closed beyond the 9 average and the day's pivot")


@rule("supertrend", "Supertrend 10, 3", "The supertrend of 5 minutes turns in the direction of the supertrend of 15 minutes", "tv_buying", a_day=2)
def supertrend(m, a):
    x, y = m.f5.before, m.f5.last
    if m.f5.live is None or m.ts - m.f5.live.t > 60 or x.side == y.side or y.side != m.f15.last.side:
        return None
    return signal(m, y.side, min(abs(m.price - (y.sl if y.side > 0 else y.su)), 2.5 * m.atr), 2, 240, "the supertrend of 5 minutes turned the way of 15 minutes")


@rule("macd_200", "MACD with the 200 average", "MACD crosses its signal line on 5 minutes, and price is on the same side of the 200 average", "tv_buying", a_day=2, rest=120)
def macd_200(m, a):
    x, y = m.f5.before, m.f5.last
    if x.sig is None or m.f5.live is None or m.ts - m.f5.live.t > 60 or y.n < 200:
        return None
    side = 1 if x.macd <= 0 < y.macd else -1 if x.macd >= 0 > y.macd else 0
    if side and side * (m.price - y.e200) > 0 and side * (y.e12 - y.e26) < 0:
        return signal(m, side, 1.8 * m.atr, 2, 240, "MACD turned on the right side of the 200 average")


@rule("straight_line", "Clean momentum", "More than a third of the ground of the last hour was progress in one direction, and price makes a new extreme", "own_nifty", rest=90, a_day=2)
def straight_line(m, a):
    s = m.straight(60)
    side = 1 if s > 0 else -1
    if abs(s) < 0.33 or side * (m.price - m.vwap) <= 0:
        return None
    if broke(m, m.f5.high(6) if side > 0 else m.f5.low(6), side, 0.5):
        return signal(m, side, 1.2 * m.atr15, 2, 180, f"{abs(s):.0%} of the last hour's ground was progress")


@rule("rel_strength", "Strongest against the market", "The market's leader or laggard since the open, going on in a trend", "own_nifty", ("stock", "crypto"), a_day=1)
def rel_strength(m, a):
    if a.lead is None or a.lead.day is None or m.since_open < 45 or m.key == a.lead.key:
        return None
    mine, his = m.price / m.day.o - 1, a.lead.price / a.lead.day.o - 1
    gap = (mine - his) / max(m.usual_range() / m.price, 1e-6)
    side = 1 if gap > 0 else -1
    if abs(gap) < 0.6 or side * mine <= 0 or side * his < -0.001 or m.rvol < 1.2:
        return None
    if broke(m, m.f5.high(9) if side > 0 else m.f5.low(9), side, 0.5):
        return signal(m, side, 1.2 * m.atr15, 2, 180, f"{mine - his:+.1%} against {a.lead.name} since the open")


@rule("last_half_hour", "Last half hour follows the first", "Research: the first half hour of an index often points the way of the last one", "gao", ("index",), a_day=1, speeds=1)
def last_half_hour(m, a):
    if not 335 <= m.since_open <= 343 or len(m.day.minutes) < 200:
        return None
    r = m.day.minutes[29].c / m.prev.c - 1
    side = 1 if r > 0 else -1
    if abs(r) >= 0.003 and side * (m.price - m.vwap) > 0:
        return signal(m, side, 1.2 * m.atr15, 2, 30, f"the first half hour moved {r:+.1%}")


# -- turning points -----------------------------------------------------------------------------------------------------------------
@rule("five_ema", "5 average: alert candle", "Sell: a 5-minute candle floats fully above the 5 average and its low breaks. Buy: the same upside down on 15 minutes. Target three stops", "power_stocks", rest=45)
def five_ema(m, a):
    b = m.f5.bars[-1]
    if b.l > m.f5.last.e5 and m.price < b.l and m.price > b.l - 0.5 * m.atr:
        return signal(m, -1, b.h - m.price, 3, 150, "the low of a candle floating above the 5 average broke")
    b = m.f15.bars[-1]
    if b.h < m.f15.last.e5 and m.price > b.h and m.price < b.h + 0.5 * m.atr:
        return signal(m, 1, m.price - b.l, 3, 240, "the high of a candle floating below the 5 average broke")


@rule("rsi2", "Connors RSI 2", "In a trend a very low or high RSI of two candles shows a short dip; buy when price turns back", "connors")
def rsi2(m, a):
    y = m.f5.last
    if y.n < 200:
        return None
    side = 1 if m.price > y.e200 and y.rsi2 < 8 else -1 if m.price < y.e200 and y.rsi2 > 92 else 0
    if side and trend(m, "f60") != -side and turned(m, side):
        return signal(m, side, 1.5 * m.atr, 1.5, 90, f"RSI 2 was at {y.rsi2:.0f} inside a trend and price turned")


@rule("sweep", "Stop hunt and return", "Price takes out a high or low that many can see and closes back inside; the trade goes the other way", "reels_smc")
def sweep(m, a):
    b, seen = m.f5.bars[-1], []
    if len(m.f5.bars) < 40:
        return None
    seen += [(m.prev.h, -1, "yesterday's high"), (m.prev.l, 1, "yesterday's low")]
    hi, lo = m.f5.high(36, 3), m.f5.low(36, 3)
    touched = lambda x, k: sum(abs(getattr(c, k) - x) < 0.25 * m.atr for c in m.f5.tail(39)[:-3]) >= 2  # noqa: E731
    if touched(hi, "h"):
        seen.append((hi, -1, "a high touched twice"))
    if touched(lo, "l"):
        seen.append((lo, 1, "a low touched twice"))
    for level, side, name in seen:
        far = b.l if side > 0 else b.h
        if side * (level - far) > 0.1 * m.atr and side * (b.c - level) > 0 and turned(m, side):
            return signal(m, side, side * (m.price - far) + 0.2 * m.atr, 2, 180, f"took out {name} and came back")


@rule("fvg", "Fair value gap", "A strong move left a gap between three candles; price comes back into it for the first time and turns with the trend", "reels_smc", rest=45)
def fvg(m, a):
    b, side = m.f5.tail(24), trend(m)
    if side == 0 or len(b) < 24:
        return None
    for i in range(len(b) - 3, 2, -1):
        x, y, z = b[i - 1], b[i], b[i + 1]
        lo, hi = (x.h, z.l) if side > 0 else (z.h, x.l)
        if hi - lo < 0.3 * m.atr or side * y.body < m.atr:
            continue
        near = hi if side > 0 else lo
        later = b[i + 2:-1]
        if any((q.l <= near) if side > 0 else (q.h >= near) for q in later):
            continue                                                      # not the first return
        q = b[-1]
        if i + 1 < len(b) - 1 and lo <= (q.l if side > 0 else q.h) <= hi and turned(m, side):
            return signal(m, side, side * (m.price - (lo if side > 0 else hi)) + 0.3 * m.atr, 2, 180, "first return into a gap left by a strong move")
        return None


@rule("order_block", "Order block", "The last candle against a strong move that broke the structure; price comes back to it for the first time and turns", "reels_smc", rest=45)
def order_block(m, a):
    b = m.f15.tail(30)
    if len(b) < 30:
        return None
    for i in range(len(b) - 4, 8, -1):
        for side in (1, -1):
            x = b[i]
            if side * x.body >= 0:
                continue
            go = b[i + 1:i + 4]
            push = side * (go[-1].c - x.c)
            edge = max(q.h for q in b[i - 8:i + 1]) if side > 0 else min(q.l for q in b[i - 8:i + 1])
            if push < 1.5 * m.atr15 or side * (go[-1].c - edge) <= 0:
                continue
            near, far = (x.h, x.l) if side > 0 else (x.l, x.h)
            if any(side * ((q.l if side > 0 else q.h) - near) <= 0 for q in b[i + 4:]):
                return None                                                # used already
            q = m.f5.bars[-1]
            touch = q.l if side > 0 else q.h
            if side * (touch - near) <= 0 and side * (touch - far) > 0 and turned(m, side) and side * (m.price - far) > 0:
                return signal(m, side, side * (m.price - far) + 0.2 * m.atr, 2, 240, "first return to an order block of 15 minutes")
            return None


@rule("value_area", "Back into yesterday's value area", "The market opened outside the area where 70% of yesterday's volume traded, comes back in and stays: it often crosses the area", "reels_profile", a_day=1)
def value_area(m, a):
    v, b = m.prev.value, m.f15.bars
    if v is None or not 30 <= m.since_open <= 300 or len(b) < 2:
        return None
    lo, _, hi = v
    side = 1 if m.day.o < lo else -1 if m.day.o > hi else 0
    if not side or hi - lo < 1.5 * m.atr15:
        return None
    edge, other = (lo, hi) if side > 0 else (hi, lo)
    if all(side * (x.c - edge) > 0 for x in (b[-1], b[-2])) and side * (m.price - edge) < 0.4 * (hi - lo) and b[-2].t >= m.day.open_at:
        s = signal(m, side, side * (m.price - edge) + 0.8 * m.atr, 2, 300, "opened outside yesterday's value area and is back inside")
        if s and side * (other - m.price) > 1.2 * s.stop:
            s.target = side * (other - m.price)
            return s


@rule("busy_price", "Yesterday's busy price", "Price returns to a price where much was traded yesterday and closes back out of it, in yesterday's direction", "reel_volume", a_day=2)
def busy_price(m, a):
    y = m.prev
    if not y.zones or m.since_open < 10:
        return None
    way, b = 1 if y.c > y.o else -1, m.f5.bars
    for lo, hi, _ in y.zones:
        edge = hi if way > 0 else lo
        q, before = b[-1], b[-2]
        touch = min(q.l, before.l) if way > 0 else max(q.h, before.h)
        if way * (touch - edge) <= 0 and way * (touch - (lo if way > 0 else hi)) > -0.5 * m.atr and way * (q.c - edge) > 0 and turned(m, way) and way * (y.c - edge) > 0:
            return signal(m, way, way * (m.price - touch) + 0.1 * m.atr, 2, 240, "came back to a price where much was traded yesterday and turned")


# -- orders, open interest, news -----------------------------------------------------------------------------------------------------
@rule("order_flow", "Order flow breakout", "Buyers or sellers in a hurry clearly lead for five minutes and price leaves the range of the last half hour", "reels_flow", rest=45)
def order_flow(m, a):
    f, side = m.flow(5), 1 if m.flow(5) > 0 else -1
    if abs(f) < (0.25 if m.group == "crypto" else 0.35) or m.rvol < 1.2:
        return None
    if broke(m, m.f5.high(6) if side > 0 else m.f5.low(6), side, 0.5):
        return signal(m, side, 1.5 * m.atr, 2, 90, f"{f:+.0%} of the volume of five minutes was {'buyers' if side > 0 else 'sellers'} in a hurry")


@rule("absorption", "Absorption", "Many orders in a hurry on one side, but price does not move: the other side takes them all, and price turns", "reels_flow", rest=45)
def absorption(m, a):
    f = m.flow(10)
    side = -1 if f > 0 else 1
    if abs(f) < 0.25 or m.rvol < 1.3 or abs(m.moved(10)) > 0.3 * m.atr:
        return None
    if turned(m, side):
        return signal(m, side, 1.5 * m.atr, 2, 90, f"{f:+.0%} of ten minutes' volume pushed one way and price did not follow")


@rule("book", "Pressure in the order book", "Waiting orders lean clearly to one side for three minutes, and price is on the same side of the day's average", "reels_flow", rest=60, speeds=1)
def book(m, a):
    x = m.book_mean(180)
    side = 1 if x > 0 else -1
    if abs(x) < 0.35 or side * (m.price - m.vwap) <= 0 or side * m.book < 0.35:
        return None
    if broke(m, m.f5.bars[-1].h if side > 0 else m.f5.bars[-1].l, side, 0.5) or turned(m, side):
        return signal(m, side, 1.5 * m.atr, 2, 60, f"waiting orders leaned {x:+.0%} for three minutes")


@rule("oi_buildup", "Fresh positions", "Price and open interest rise together (buyers) or price falls while open interest rises (sellers)", "oi", a_day=2)
def oi_buildup(m, a):
    d, p = m.oi_change(30), m.moved(30)
    side = 1 if p > 0 else -1
    if d < (0.004 if m.group == "crypto" else 0.01) or abs(p) < m.atr15 or m.rvol < 1.2 or side * (m.price - m.vwap) <= 0:
        return None
    if turned(m, side):
        return signal(m, side, 1.2 * m.atr15, 2, 180, f"open interest {d:+.1%} in half an hour while price moved")


@rule("oi_covering", "Positions closed in a hurry", "Price moves fast while open interest falls: those on the wrong side are leaving", "oi", a_day=2)
def oi_covering(m, a):
    d, p = m.oi_change(15), m.moved(15)
    side = 1 if p > 0 else -1
    if d > (-0.004 if m.group == "crypto" else -0.01) or abs(p) < m.atr15 or m.rvol < 1.3:
        return None
    if turned(m, side):
        return signal(m, side, 1.2 * m.atr15, 1.5, 60, f"open interest {d:+.1%} in 15 minutes while price moved fast")


@rule("oi_wall", "Break of the option wall", "Price goes through the strike with the most open calls (or puts), where sellers of options have to give way", "oi", ("index", "crypto"), a_day=2)
def oi_wall(m, a):
    if m.walls is None:
        return None
    call, put, dc, dp = m.walls
    for side, level, change in ((1, call, dc), (-1, put, dp)):
        if broke(m, level, side, 0.8) and change <= 0:
            return signal(m, side, 1.2 * m.atr15, 2, 180, f"went through {level:g}, the strike with the most open {'calls' if side > 0 else 'puts'}")


@rule("news", "Fresh news", "A headline of the last half hour, a jump in volume, and price goes the way of the headline", "news", a_day=1, speeds=1)
def news(m, a):
    side = m.mood(30)
    if not side or m.rvol < 1.5 or side * m.moved(10) < 0.7 * m.atr:
        return None
    if turned(m, side):
        return signal(m, side, 1.2 * m.atr15, 2, 120, m.news[-1][2][:80])


# -- second collection: what is shown most often in videos, reels and script libraries ------------------------------------------------
def fresh(m: Market, f) -> bool:
    """The first minute after a candle of this length was finished."""
    return f.live is not None and m.ts - f.live.t <= 60


def new_york_open(m: Market) -> float:
    """The moment that counts as the opening: the market's own in India, New York's for commodities and crypto."""
    return m.day.open_at if m.group in ("index", "stock") else new_york(m.ts).replace(hour=9, minute=30, second=0, microsecond=0).timestamp()


@rule("engulfing", "Engulfing candle at a level", "A 5-minute candle swallows the one before right at a price that many watch: yesterday's high or low, the day's average, the 21 average", "tv_engulf", a_day=2)
def engulfing(m, a):
    if not fresh(m, m.f5) or len(m.f5.bars) < 3:
        return None
    x, z = m.f5.bars[-2], m.f5.bars[-1]
    side = 1 if z.body > 0 else -1
    if side * x.body >= 0 or abs(z.body) < 0.7 * m.atr or side * (z.c - x.o) <= 0 or side * (z.o - x.c) > 0.1 * m.atr:
        return None
    far = min(x.l, z.l) if side > 0 else max(x.h, z.h)
    if any(abs(far - v) <= 0.3 * m.atr for v in (m.prev.h, m.prev.l, m.vwap, m.f15.last.e21)):
        return signal(m, side, side * (m.price - far) + 0.1 * m.atr, 2, 150, "a candle swallowed the one before at a price that many watch")


@rule("pin_bar", "Hammer and shooting star", "A 15-minute candle with a long tail at the end of a move; price leaves it on the other side", "tv_hammer", a_day=2)
def pin_bar(m, a):
    if len(m.f15.bars) < 13:
        return None
    q = m.f15.bars[-1]
    if q.range < 0.8 * m.atr15:
        return None
    for side in (1, -1):
        tail = min(q.o, q.c) - q.l if side > 0 else q.h - max(q.o, q.c)
        edge, far = (q.h, q.l) if side > 0 else (q.l, q.h)
        if tail >= 2 * abs(q.body) and tail >= 0.6 * q.range and 0 < side * (m.price - edge) < 0.5 * m.atr and (far <= m.f15.low(12) if side > 0 else far >= m.f15.high(12)):
            return signal(m, side, side * (m.price - far), 2, 180, "left a candle with a long tail")


@rule("three_candles", "Three soldiers, three crows", "Three strong 5-minute candles in a row out of a quiet time", "common", a_day=2)
def three_candles(m, a):
    if not fresh(m, m.f5) or len(m.f5.bars) < 12 or m.rvol < 1.2:
        return None
    b = [m.f5.bars[-i] for i in (3, 2, 1)]
    side = 1 if b[0].body > 0 else -1
    if any(side * x.body < 0.6 * m.atr or (x.h - x.c if side > 0 else x.c - x.l) > 0.3 * x.range for x in b):
        return None
    if m.f5.high(6, 3) - m.f5.low(6, 3) < 3 * m.atr:
        return signal(m, side, 1.8 * m.atr, 2, 150, "three strong candles in a row out of a quiet time")


@rule("star", "Morning star, evening star", "Large candle, small candle, large candle the other way, on 15 minutes at the end of a move", "common", a_day=2)
def star(m, a):
    if not fresh(m, m.f15) or len(m.f15.bars) < 16:
        return None
    x, y, z = (m.f15.bars[-i] for i in (3, 2, 1))
    side = 1 if z.body > 0 else -1
    if side * x.body > -0.8 * m.atr15 or abs(y.body) > 0.35 * abs(x.body) or side * (z.c - (x.o + x.c) / 2) <= 0:
        return None
    far = min(x.l, y.l, z.l) if side > 0 else max(x.h, y.h, z.h)
    if (far <= m.f15.low(15)) if side > 0 else (far >= m.f15.high(15)):
        return signal(m, side, side * (m.price - far), 2, 180, "large candle, small candle, large candle the other way")


@rule("heikin", "Heikin Ashi turn", "The averaged 15-minute candles change their colour after at least three of the other one, with a clean new candle", "tv_heikin", a_day=2)
def heikin(m, a):
    if not fresh(m, m.f15) or len(m.f15.bars) < 30:
        return None
    b = m.f15.tail(30)
    o, c, out = b[0].o, (b[0].o + b[0].h + b[0].l + b[0].c) / 4, []
    for x in b[1:]:
        o, c = (o + c) / 2, (x.o + x.h + x.l + x.c) / 4
        out.append((o, max(x.h, o, c), min(x.l, o, c), c))
    side = 1 if out[-1][3] > out[-1][0] else -1
    if any(side * (q[3] - q[0]) >= 0 for q in out[-4:-1]) or trend(m, "f60") == -side:
        return None
    o, h, lo, c = out[-1]
    if (o - lo if side > 0 else h - o) <= 0.1 * (h - lo):
        return signal(m, side, 1.2 * m.atr15, 2, 240, "the averaged candles changed their colour")


@rule("ohl", "Open is the low, open is the high", "After 15 minutes the first price is still the lowest (or highest) of the day, and price goes on", "ohl", ("index", "stock"), a_day=1)
def ohl(m, a):
    if not 15 <= m.since_open <= 75:
        return None
    r, d = m.first(15), m.day
    side = 1 if d.o - d.l <= 2e-4 * d.o else -1 if d.h - d.o <= 2e-4 * d.o else 0
    if r and side and broke(m, r[0] if side > 0 else r[1], side):
        return signal(m, side, min(side * (m.price - d.o), 1.5 * m.atr15), 2, 180, f"the first price is still the {'lowest' if side > 0 else 'highest'} of the day")


@rule("first_candle", "One candle: break, return, go", "High and low of the first 5-minute candle; price closes outside, comes back to the edge and turns. Target three stops", "tv_one_candle", a_day=2)
def first_candle(m, a):
    start = new_york_open(m)
    if not 900 <= m.ts - start <= 6000 or new_york(m.ts).weekday() > 4:
        return None
    r, b = m.span(start, start + 300), m.f5.bars
    if r is None or r[0] - r[1] > 4 * m.atr:
        return None
    q = b[-1]
    since = [x for x in list(b)[-20:-1] if x.t >= start + 300]
    for side, level in ((1, r[0]), (-1, r[1])):
        if any(side * (x.c - level) > 0.2 * m.atr for x in since) and abs((q.l if side > 0 else q.h) - level) <= 0.2 * m.atr and side * (q.c - level) > 0 and turned(m, side):
            return signal(m, side, side * (m.price - (q.l if side > 0 else q.h)) + 0.4 * m.atr, 3, 150, "came back to the edge of the first 5-minute candle and turned")


@rule("nine_twenty", "9:20 breakout", "Price leaves the first 5-minute candle of the day within the first hour", "tv_five", ("index", "stock"), a_day=2)
def nine_twenty(m, a):
    r = m.first(5) if 5 <= m.since_open <= 60 else None
    if r is None or r[0] - r[1] > 4 * m.atr:
        return None
    for side, level in ((1, r[0]), (-1, r[1])):
        if broke(m, level, side):
            return signal(m, side, r[0] - r[1] + 0.2 * m.atr, 2, 120, "left the first 5-minute candle of the day")


@rule("gap_fill", "Gap fill", "The market opened well away from yesterday's close, turns after the first minutes and goes back to it", "icfm_gap", ("index", "stock"), a_day=1)
def gap_fill(m, a):
    gap = m.day.o - m.prev.c
    r = m.first(10) if 10 <= m.since_open <= 150 else None
    if r is None or abs(gap) < 0.25 * m.usual_range():
        return None
    side = -1 if gap > 0 else 1
    level, way = r[0] if side > 0 else r[1], side * (m.prev.c - m.price)
    if broke(m, level, side):
        s = signal(m, side, min(r[0] - r[1], 1.5 * m.atr15), 2, 240, "opened far from yesterday's close and is on the way back")
        if s and way > 1.2 * s.stop:
            s.target = way
            return s


@rule("camarilla", "Camarilla breakout, H4 and L4", "Price goes through the outer Camarilla line of the day on the right side of the 21 average", "camarilla", a_day=2)
def camarilla(m, a):
    y = m.prev
    for side in (1, -1):
        if broke(m, y.c + side * 0.55 * (y.h - y.l), side) and side * (m.price - m.f15.last.e21) > 0:
            return signal(m, side, 1.2 * m.atr15, 2, 240, f"went through the Camarilla line {'H4' if side > 0 else 'L4'}")


@rule("camarilla_fade", "Camarilla reversal, H3 and L3", "In a market without a trend price touches the inner Camarilla line and turns back", "camarilla", a_day=2)
def camarilla_fade(m, a):
    if abs(m.straight(60)) > 0.3 or m.since_open < 15:
        return None
    y, q = m.prev, m.f5.bars[-1]
    w = 1.1 * (y.h - y.l)
    for side in (1, -1):
        level = y.c - side * w / 4
        if side * ((q.l if side > 0 else q.h) - level) <= 0 < side * (q.c - level) and turned(m, side):
            return signal(m, side, side * (m.price - level) + 0.6 * w / 4, 1.5, 180, f"touched the Camarilla line {'L3' if side > 0 else 'H3'} and turned back")


@rule("nr7", "Narrowest day of seven", "Yesterday had the smallest range of seven days; price leaves the first half hour. Target three stops", "common", a_day=2)
def nr7(m, a):
    x = list(m.ranges)[-7:]
    r = m.first(30) if len(x) == 7 and x[-1] == min(x) and m.since_open < 300 else None
    if r is None:
        return None
    for side, level in ((1, r[0]), (-1, r[1])):
        if broke(m, level, side):
            return signal(m, side, min(r[0] - r[1], 1.5 * m.atr15), 3, 300, "yesterday was the quietest day of seven and price left the first half hour")


@rule("fib", "Golden zone, 50 to 61.8 percent", "A clear move gives back half to two thirds and turns there in its old direction", "tv_fib", a_day=2)
def fib(m, a):
    b = m.f15.tail(24)
    if len(b) < 24:
        return None
    hi, lo = max(range(24), key=lambda i: b[i].h), min(range(24), key=lambda i: b[i].l)
    top, low, q = b[hi].h, b[lo].l, m.f5.bars[-1]
    side, size = 1 if lo < hi else -1, top - low
    if size < 3 * m.atr15 or trend(m, "f60") == -side:
        return None
    back = (top - q.l) / size if side > 0 else (q.h - low) / size
    if 0.48 <= back <= 0.68 and turned(m, side):
        end = top if side > 0 else low
        s = signal(m, side, side * (m.price - (end - side * 0.8 * size)), 2, 240, f"gave back {back:.0%} of the move and turned")
        if s and side * (end - m.price) > 1.2 * s.stop:
            s.target = side * (end - m.price)
            return s


@rule("vwap_band", "Far from the day's average price", "Price went two standard deviations away from the average price of the day, comes back inside and goes home", "tv_vwap_band", a_day=2)
def vwap_band(m, a):
    if m.since_open < 60:
        return None
    v, sd, q = m.vwap, m.vwap_sd, m.f5.bars[-1]
    for side in (1, -1):
        line, far = v - side * 2 * sd, q.l if side > 0 else q.h
        if side * (far - line) < 0 < side * (q.c - line) and turned(m, side):
            s = signal(m, side, side * (m.price - far) + 0.2 * m.atr, 2, 180, "came back from two standard deviations away")
            if s and side * (v - m.price) > 1.2 * s.stop:
                s.target = side * (v - m.price)
                return s


@rule("bb_reversal", "Bollinger band reversal", "A 15-minute candle closed outside the band, the next one inside again, in a market without a trend; target is the middle", "tv_built", a_day=2)
def bb_reversal(m, a):
    if not fresh(m, m.f15) or len(m.f15.bars) < 25 or abs(m.straight(120)) > 0.25:
        return None
    c = m.f15.closes(21)
    x, y = c[:-1], c[1:]
    for side in (1, -1):
        if side * (x[-1] - (x.mean() - side * 2 * x.std())) < 0 < side * (y[-1] - (y.mean() - side * 2 * y.std())):
            far = min(m.f15.bars[-1].l, m.f15.bars[-2].l) if side > 0 else max(m.f15.bars[-1].h, m.f15.bars[-2].h)
            s = signal(m, side, side * (m.price - far) + 0.1 * m.atr, 2, 240, "closed outside the Bollinger band and is back inside")
            if s and side * (y.mean() - m.price) > 1.2 * s.stop:
                s.target = side * (y.mean() - m.price)
                return s


@rule("rsi_div", "RSI divergence", "Price makes a new low, the RSI does not (or the other way round), and price turns", "tv_div", a_day=2)
def rsi_div(m, a):
    if len(m.f5.bars) < 32 or len(m.f5.rsis) < 32:
        return None
    b, r = m.f5.tail(30), list(m.f5.rsis)[-30:]
    for side in (1, -1):
        if not turned(m, side):
            continue
        v = [side * (x.l if side > 0 else x.h) for x in b]
        i = min(range(24), key=lambda k: v[k])
        j = min(range(26, 30), key=lambda k: v[k])
        strong = lambda k: side * (r[k] - 50)  # noqa: E731
        if v[j] < v[i] and strong(i) < -15 and strong(j) > strong(i) + 4:
            return signal(m, side, side * m.price - v[j] + 0.1 * m.atr, 2, 180, "a new extreme in price, but not in the RSI")


@rule("double_bottom", "Double bottom, double top", "Two lows at the same price (W) or two highs (M) on 15 minutes; price breaks the line between them", "tv_patterns", a_day=2)
def double_bottom(m, a):
    b = m.f15.tail(30)
    if len(b) < 30:
        return None
    for side in (1, -1):
        v = [side * (x.l if side > 0 else x.h) for x in b]
        i, j = min(range(22), key=lambda k: v[k]), min(range(23, 30), key=lambda k: v[k])
        if j - i < 5 or abs(v[i] - v[j]) > 0.4 * m.atr15:
            continue
        neck = max(x.h for x in b[i:j + 1]) if side > 0 else min(x.l for x in b[i:j + 1])
        high = side * neck - (v[i] + v[j]) / 2
        if high >= 1.5 * m.atr15 and broke(m, neck, side):
            s = signal(m, side, min(0.5 * high, 1.5 * m.atr15), 2, 240, f"broke the line of a double {'bottom' if side > 0 else 'top'}")
            if s:
                s.target = max(high, 1.5 * s.stop)
                return s


@rule("ichimoku", "Ichimoku cross and cloud", "The fast line crosses the slow line on 15 minutes and price is beyond the cloud", "tv_ichimoku", a_day=2)
def ichimoku(m, a):
    f = m.f15
    if not fresh(m, f) or len(f.bars) < 80:
        return None
    mid = lambda n, skip=0: (f.high(n, skip) + f.low(n, skip)) / 2  # noqa: E731
    was, now = mid(9, 1) - mid(26, 1), mid(9) - mid(26)
    side = 1 if was <= 0 < now else -1 if was >= 0 > now else 0
    if side and all(side * (m.price - x) > 0 for x in ((mid(9, 26) + mid(26, 26)) / 2, mid(52, 26))):
        return signal(m, side, 1.5 * m.atr15, 2, 300, "the fast line crossed the slow line beyond the cloud")


@rule("psar", "Parabolic SAR", "The parabolic stop of 15 minutes jumps to the other side, on the right side of the 200 average of 5 minutes", "tv_built", a_day=2)
def psar(m, a):
    x, y = m.f15.before, m.f15.last
    if not fresh(m, m.f15) or x.way == y.way or y.way * (m.price - m.f5.last.e200) <= 0:
        return None
    return signal(m, y.way, min(abs(m.price - y.sar), 1.8 * m.atr15), 2, 300, "the parabolic stop jumped to the other side")


@rule("adx_di", "ADX and directional movement", "The buyers' line crosses the sellers' line on 15 minutes while the ADX is above 20 and rises", "tv_adx", a_day=2)
def adx_di(m, a):
    x, y = m.f15.before, m.f15.last
    if not fresh(m, m.f15) or y.adx < 20 or y.adx <= x.adx:
        return None
    side = 1 if x.dmp <= x.dmm and y.dmp > y.dmm else -1 if x.dmp >= x.dmm and y.dmp < y.dmm else 0
    if side:
        return signal(m, side, 1.3 * m.atr15, 2, 240, f"directional lines crossed with an ADX of {y.adx:.0f}")


@rule("stoch", "Stochastic turn in a trend", "The stochastic of 14 candles leaves its extreme in the direction of the trend of 15 minutes and one hour", "common", a_day=2)
def stoch(m, a):
    f, side = m.f5, trend(m)
    if not side or not fresh(m, f) or len(f.bars) < 20 or trend(m, "f60") != side:
        return None
    at = lambda skip: (f.bars[-1 - skip].c - f.low(14, skip)) / max(f.high(14, skip) - f.low(14, skip), 1e-9)  # noqa: E731
    was, now = at(1), at(0)
    if (was < 0.2 <= now) if side > 0 else (was > 0.8 >= now):
        return signal(m, side, 1.6 * m.atr, 2, 180, "the stochastic left its extreme in the direction of the trend")


@rule("ema_pullback", "Pullback to the 21 average", "The 9, 21 and 50 averages lie in order; price dips to the 21 average and turns", "algoram", a_day=2)
def ema_pullback(m, a):
    y, q = m.f5.last, m.f5.bars[-1]
    side = 1 if y.e9 > y.e21 > y.e50 else -1 if y.e9 < y.e21 < y.e50 else 0
    if not side or abs(y.e21 - y.e50) < 0.4 * m.atr:
        return None
    if side * ((q.l if side > 0 else q.h) - y.e21) <= 0.1 * m.atr and side * (q.c - y.e21) > 0 and turned(m, side):
        return signal(m, side, side * (m.price - y.e21) + 0.8 * m.atr, 2, 180, "dipped to the 21 average with all averages in order")


@rule("keltner", "Keltner channel breakout", "Price leaves the channel of two usual 15-minute candles around the 21 average, in the direction of the hour", "tv_built", a_day=2)
def keltner(m, a):
    y, q = m.f15.last, m.f15.bars[-1]
    for side in (1, -1):
        line = y.e21 + side * 2 * m.atr15
        if 0 < side * (m.price - line) < 0.4 * m.atr15 and side * (q.c - line) <= 0 and trend(m, "f60") == side:
            return signal(m, side, 1.2 * m.atr15, 2, 240, "left the Keltner channel")


@rule("golden_cross", "50 and 200 average cross", "The 50 average crosses the 200 average on 5-minute candles", "ma_cross", a_day=1)
def golden_cross(m, a):
    x, y = m.f5.before, m.f5.last
    if y.n < 210 or not fresh(m, m.f5):
        return None
    side = 1 if x.e50 <= x.e200 and y.e50 > y.e200 else -1 if x.e50 >= x.e200 and y.e50 < y.e200 else 0
    if side and side * (m.price - y.e50) > 0:
        return signal(m, side, 1.5 * m.atr15, 2.5, 360, "the 50 average crossed the 200 average")


@rule("round_number", "Round number", "Price goes through a round number that everybody sees, with buyers (or sellers) in a hurry", "common", a_day=2)
def round_number(m, a):
    want = 0.02 * m.price
    ten = 10 ** floor(log10(want))
    step = min((ten, 2 * ten, 5 * ten, 10 * ten), key=lambda s: (abs(log10(s / want)), s))
    level, f = round(m.price / step) * step, m.flow(5)
    side = 1 if f > 0 else -1
    if abs(f) >= 0.15 and m.rvol >= 1.1 and broke(m, level, side):
        return signal(m, side, 1.6 * m.atr, 2, 150, f"went through {level:g}")


@rule("asia_sweep", "London takes the Asian range", "In the early hours of London price takes out the high or low of the Asian morning and comes back inside", "gs_reel", ("mcx", "crypto"), a_day=1)
def asia_sweep(m, a):
    ny = new_york(m.ts)
    start = ny.replace(hour=2, minute=0, second=0, microsecond=0).timestamp()
    r = m.span(max(m.day.open_at, start - 7 * 3600), start) if 0 <= m.ts - start <= 4 * 3600 and ny.weekday() < 5 else None
    if r is None:
        return None
    q = m.f5.bars[-1]
    for side, level in ((1, r[1]), (-1, r[0])):
        far = q.l if side > 0 else q.h
        if side * (far - level) < -0.1 * m.atr and side * (q.c - level) > 0 and turned(m, side):
            return signal(m, side, side * (m.price - far) + 0.2 * m.atr, 2.5, 240, "took out the Asian range and came back")


@rule("choch", "Change of character", "After falling highs and lows price breaks the last high (or the other way round): the structure turns", "reels_smc", a_day=2)
def choch(m, a):
    b = m.f5.tail(40)
    if len(b) < 40:
        return None
    hi, lo = [], []
    for i in range(37, 1, -1):
        x = b[i]
        if len(hi) < 2 and x.h > b[i - 1].h and x.h >= b[i + 1].h and x.h > b[i - 2].h and x.h >= b[i + 2].h:
            hi.append(x.h)
        if len(lo) < 2 and x.l < b[i - 1].l and x.l <= b[i + 1].l and x.l < b[i - 2].l and x.l <= b[i + 2].l:
            lo.append(x.l)
        if len(hi) == len(lo) == 2:
            break
    if len(hi) < 2 or len(lo) < 2:
        return None
    if hi[0] < hi[1] and lo[0] < lo[1] and broke(m, hi[0], 1):
        return signal(m, 1, min(m.price - lo[0], 2.5 * m.atr), 2, 180, "broke the last high after falling highs and lows")
    if hi[0] > hi[1] and lo[0] > lo[1] and broke(m, lo[0], -1):
        return signal(m, -1, min(hi[0] - m.price, 2.5 * m.atr), 2, 180, "broke the last low after rising highs and lows")


@rule("outside_bar", "Outside candle", "A 15-minute candle is larger than the one before on both sides; price goes on in the direction it closed", "tv_built", a_day=2)
def outside_bar(m, a):
    b = m.f15.bars
    if len(b) < 2 or not (b[-1].h > b[-2].h and b[-1].l < b[-2].l) or b[-1].range < m.atr15:
        return None
    side = 1 if b[-1].body > 0 else -1
    if 0 < side * (m.price - (b[-1].h if side > 0 else b[-1].l)) < 0.4 * m.atr15 and trend(m, "f60") != -side:
        return signal(m, side, min(b[-1].range, 1.3 * m.atr15), 2, 180, "went on beyond an outside candle")


@rule("lunch", "Breakout after lunch", "Price leaves the quiet range of 12:00 to 13:30 in the last two hours", "icfm_lunch", ("index", "stock"), a_day=1)
def lunch(m, a):
    r = m.span(m.day.open_at + 165 * 60, m.day.open_at + 255 * 60) if 255 <= m.since_open <= 330 else None
    if r is None or r[0] - r[1] > 3 * m.atr15 or m.rvol < 1.1:
        return None
    for side, level in ((1, r[0]), (-1, r[1])):
        if broke(m, level, side):
            return signal(m, side, min(r[0] - r[1], 1.2 * m.atr15), 2, 100, "left the range of the lunch hours")


@rule("climax", "Volume climax", "A huge 5-minute candle with three times the usual volume at a new extreme; price then gives back half of it", "common", a_day=2)
def climax(m, a):
    b = m.f5.bars
    if len(b) < 40:
        return None
    z = b[-1]
    if z.range < 2.2 * m.atr or z.v < 3 * sum(b[-i].v for i in range(2, 22)) / 20:
        return None
    side = -1 if z.body > 0 else 1
    far = z.l if side > 0 else z.h
    if (far <= m.f5.low(36) if side > 0 else far >= m.f5.high(36)) and side * (m.price - (z.h + z.l) / 2) > 0:
        return signal(m, side, side * (m.price - far), 1.5, 150, "gave back half of a huge candle with very high volume")


@rule("flag", "Flag", "A strong move, a short rest that gives back little, and price leaves the rest in the old direction", "tv_patterns", a_day=2)
def flag(m, a):
    b = m.f5.tail(14)
    if len(b) < 14:
        return None
    for n in (4, 6, 8):
        rest, pole = b[-n:], b[-n - 5:-n]
        move = pole[-1].c - pole[0].o
        side, hi, lo = 1 if move > 0 else -1, max(x.h for x in rest), min(x.l for x in rest)
        end = max(x.h for x in pole) if side > 0 else min(x.l for x in pole)
        if abs(move) < 3 * m.atr or hi - lo > 0.5 * abs(move) or side * (end - (lo if side > 0 else hi)) > 0.5 * abs(move):
            continue
        if broke(m, hi if side > 0 else lo, side):
            return signal(m, side, hi - lo + 0.1 * m.atr, 2, 150, "left a short rest after a strong move")


@rule("vwap_reclaim", "Day's average price won back", "After fifty minutes on one side price goes through the average price of the day with volume", "banknifty_vwap", a_day=2)
def vwap_reclaim(m, a):
    if m.since_open < 60 or m.rvol < 1.3:
        return None
    v = m.vwap
    side = 1 if m.price > v else -1
    if broke(m, v, side) and all(side * (m.f5.bars[-i].c - v) < 0 for i in range(1, 11)):
        return signal(m, side, 1.6 * m.atr, 2, 180, "won back the day's average price with volume")


# -- third collection: from Instagram, 29 December 2026 ------------------------------------------------------------------------------
@rule("box", "Box theory", "Yesterday's high and low are a box: buy where price turns near the bottom, sell where it turns near the top, nothing in the middle", "ig_box", a_day=2)
def box(m, a):
    y, q = m.prev, m.f5.bars[-1]
    size = y.h - y.l
    if size < 4 * m.atr or m.since_open < 5:
        return None
    for side, edge in ((1, y.l), (-1, y.h)):
        far = q.l if side > 0 else q.h
        if -0.05 * size <= side * (far - edge) <= 0.12 * size and side * (q.c - edge) > 0 and turned(m, side):
            s = signal(m, side, max(side * (m.price - edge), 0.0) + 0.06 * size, 2, 300, f"turned near the {'bottom' if side > 0 else 'top'} of yesterday's box")
            if s:
                s.target = max(side * ((y.h + y.l) / 2 - m.price), 1.5 * s.stop)
                return s


@rule("daily_half", "Half of yesterday's candle", "Price takes out yesterday's high or low, stays back inside for three candles, and goes to the middle of yesterday's range", "ig_half", a_day=1)
def daily_half(m, a):
    y, b = m.prev, m.f5.tail(12)
    if len(b) < 12:
        return None
    for side, edge in ((1, y.l), (-1, y.h)):
        took = any(side * ((x.l if side > 0 else x.h) - edge) < 0 for x in b[:-3])
        if took and all(side * (x.c - edge) > 0 for x in b[-3:]) and side * ((y.h + y.l) / 2 - m.price) > 0 and turned(m, side):
            far = min(x.l for x in b) if side > 0 else max(x.h for x in b)
            s, way = signal(m, side, side * (m.price - far) + 0.1 * m.atr, 2, 300, "took out yesterday's edge and stayed back inside"), side * ((y.h + y.l) / 2 - m.price)
            if s and way > 1.2 * s.stop:
                s.target = way
                return s


@rule("move_poc", "Busiest price of the last move", "Volume by price over the last strong move; price comes back to the busiest price of that move and turns", "ig_frvp", a_day=2)
def move_poc(m, a):
    b = m.f15.tail(24)
    if len(b) < 24:
        return None
    hi, lo = max(range(24), key=lambda i: b[i].h), min(range(24), key=lambda i: b[i].l)
    side, size, q = 1 if lo < hi else -1, b[hi].h - b[lo].l, m.f5.bars[-1]
    if size < 3 * m.atr15 or not turned(m, side) or abs(hi - lo) < 2:
        return None
    start, end = b[min(hi, lo)].t, b[max(hi, lo)].t + m.f15.minutes * 60
    bins, low = [0.0] * 24, b[lo].l
    for x in m.f5.bars:
        if start <= x.t < end:
            i, j = int((x.l - low) / size * 23.99), int((x.h - low) / size * 23.99)
            i, j = max(0, min(i, 23)), max(0, min(j, 23))
            for n in range(i, j + 1):
                bins[n] += x.v / (j - i + 1)
    poc = low + (max(range(24), key=lambda n: bins[n]) + 0.5) / 24 * size
    if abs((q.l if side > 0 else q.h) - poc) <= 0.35 * m.atr and side * (q.c - poc) > 0:
        return signal(m, side, side * (m.price - poc) + 0.8 * m.atr, 2, 180, "came back to the busiest price of the last strong move and turned")


@rule("pivot_vwap", "Pivot break on the right side of the average", "Above the day's average price only up, below only down; enter when price crosses the next pivot, target the pivot after that", "ig_pivot", a_day=2)
def pivot_vwap(m, a):
    y = m.prev
    p = (y.h + y.l + y.c) / 3
    lines = sorted((p, 2 * p - y.l, 2 * p - y.h, p + y.h - y.l, p - y.h + y.l))
    side = 1 if m.price > m.vwap else -1
    for i, level in enumerate(lines):
        if broke(m, level, side) and 0 <= i + side < 5:
            s = signal(m, side, max(side * (m.price - m.vwap), m.atr) if abs(m.price - m.vwap) < 2.5 * m.atr else 1.5 * m.atr, 2, 240, "crossed a pivot on the right side of the day's average price")
            if s:
                s.target = max(min(side * (lines[i + side] - m.price), 3 * s.stop), 1.5 * s.stop)
                return s


@rule("breadth_break", "Market breadth, then breakout", "Most stocks go the same way, this one is already one to four percent up (or down), and it leaves its first 15 minutes", "ig_breadth", ("stock",), a_day=1)
def breadth_break(m, a):
    r = m.first(15) if m.since_open <= 150 else None
    side = 1 if a.breadth > 0.25 else -1 if a.breadth < -0.25 else 0
    if r is None or not side or not 0.01 <= side * (m.price / m.prev.c - 1) <= 0.04 or m.rvol < 1.1:
        return None
    if broke(m, r[0] if side > 0 else r[1], side):
        return signal(m, side, min(r[0] - r[1], 1.3 * m.atr15), 2, 240, f"{side * (m.price / m.prev.c - 1):.1%} on its way, and most stocks go the same way")


@rule("ema_rest", "Rest on the 9 and 21 averages", "Price rests for at least three small candles on the right side of both averages, then leaves the rest", "ig_ema_rest", a_day=2)
def ema_rest(m, a):
    y, b = m.f5.last, [m.f5.bars[-i] for i in (1, 2, 3)]
    side = 1 if y.e9 > y.e21 else -1
    hi, lo = max(x.h for x in b), min(x.l for x in b)
    if hi - lo > 1.8 * m.atr or any(side * (x.c - y.e9) < 0 for x in b) or side * ((lo if side > 0 else hi) - y.e21) < -0.2 * m.atr or abs(y.e9 - y.e21) < 0.2 * m.atr:
        return None
    if broke(m, hi if side > 0 else lo, side):
        return signal(m, side, hi - lo + 0.1 * m.atr, 2, 150, "left a short rest on the 9 and 21 averages")


@rule("first_gap", "First candle with a gap", "Price leaves the first 5-minute candle with a gap between three candles, returns into the gap, and a candle swallows the one before. Target three stops", "ig_first", a_day=1)
def first_gap(m, a):
    start = new_york_open(m)
    if not 900 <= m.ts - start <= 7200 or not fresh(m, m.f5) or new_york(m.ts).weekday() > 4:
        return None
    r, b = m.span(start, start + 300), [x for x in m.f5.tail(26) if x.t >= start]
    if r is None or len(b) < 5:
        return None
    x, z = b[-2], b[-1]
    side = 1 if z.body > 0 else -1
    edge = r[0] if side > 0 else r[1]
    if side * x.body >= 0 or side * (z.c - x.o) <= 0:
        return None
    for i in range(1, len(b) - 2):
        lo, hi = (b[i - 1].h, b[i + 1].l) if side > 0 else (b[i + 1].h, b[i - 1].l)
        if hi - lo > 0.1 * m.atr and side * (b[i].c - edge) > 0 and lo <= (min(x.l, z.l) if side > 0 else max(x.h, z.h)) <= hi:
            far = min(x.l, z.l) if side > 0 else max(x.h, z.h)
            return signal(m, side, side * (m.price - far) + 0.1 * m.atr, 3, 150, "came back into the gap after leaving the first candle, and turned")


@rule("lower_high", "Yesterday's lower high", "Yesterday's high was below the high of the day before: price often visits yesterday's low (and the other way round)", "ig_hougaard", a_day=1)
def lower_high(m, a):
    y, z, r = m.prev, m.prev2, m.first(15)
    if z is None or r is None or m.since_open > 240:
        return None
    side = -1 if y.h < z.h and not y.l > z.l else 1 if y.l > z.l and not y.h < z.h else 0
    goal = y.l if side < 0 else y.h
    way = side * (goal - m.price)
    if side and way > 0 and broke(m, r[0] if side > 0 else r[1], side):
        s = signal(m, side, min(r[0] - r[1], 1.3 * m.atr15), 2, 300, f"on the way to yesterday's {'high' if side > 0 else 'low'}")
        if s and way > 1.1 * s.stop:
            s.target = way
            return s


@rule("chain_side", "Heavier side of the option chain", "Open puts at the price and three strikes above against open calls at the price and three strikes below: the trade goes with those who sold more. Not on the day the options end", "ig_chain", ("index", "crypto"), a_day=2, speeds=1)
def chain_side(m, a):
    if m.chain is None or m.chain[2] - m.ts < 15 * 3600:
        return None
    puts, calls, _ = m.chain
    side = 1 if puts >= 1.5 * calls > 0 else -1 if calls >= 1.5 * puts > 0 else 0
    if side and side * (m.price - m.vwap) > 0 and turned(m, side):
        return signal(m, side, 1.2 * m.atr15, 1.5, 180, f"{puts:,.0f} open puts against {calls:,.0f} open calls close to the price")


@rule("four_agree", "Averages, ADX, RSI and volume together", "The 9 average is beyond the 21 average, the ADX is above 25, the RSI beyond 55 (or below 45) and volume is high, for the first time", "ig_four", a_day=2, rest=120)
def four_agree(m, a):
    x, y = m.f5.before, m.f5.last
    if not fresh(m, m.f5) or x.e9 is None or m.rvol < 1.2:
        return None
    say = lambda s: 1 if s.e9 > s.e21 and s.adx > 25 and s.rsi > 55 else -1 if s.e9 < s.e21 and s.adx > 25 and s.rsi < 45 else 0  # noqa: E731
    side = say(y)
    if side and say(x) != side and side * (m.price - m.vwap) > 0:
        return signal(m, side, 1.6 * m.atr, 2, 180, f"averages, ADX {y.adx:.0f}, RSI {y.rsi:.0f} and volume agree")


@rule("sweep_shift", "Daily candle: sweep, shift, gap", "Price takes out yesterday's high or low, turns with a strong move that leaves a gap, and returns into that gap", "ig_daily", a_day=1)
def sweep_shift(m, a):
    b = m.f5.tail(18)
    if len(b) < 18:
        return None
    for side, edge in ((1, m.prev.l), (-1, m.prev.h)):
        i = next((n for n in range(len(b) - 4, -1, -1) if side * ((b[n].l if side > 0 else b[n].h) - edge) < 0), None)
        if i is None or not turned(m, side):
            continue
        for n in range(i + 1, len(b) - 2):
            lo, hi = (b[n - 1].h, b[n + 1].l) if side > 0 else (b[n + 1].h, b[n - 1].l)
            q = b[-1]
            if hi - lo > 0.15 * m.atr and side * (b[n].c - edge) > 0 and lo <= (q.l if side > 0 else q.h) <= hi:
                far = min(x.l for x in b[i:]) if side > 0 else max(x.h for x in b[i:])
                return signal(m, side, min(side * (m.price - far) + 0.1 * m.atr, 3 * m.atr), 2.5, 240, "took out yesterday's edge, turned with a gap and came back into it")


@rule("supertrend_touch", "Supertrend touch with the 200 average", "Price is on the right side of the 200 average, comes back to the supertrend line and turns there", "ig_supertrend", a_day=2)
def supertrend_touch(m, a):
    y, q = m.f5.last, m.f5.bars[-1]
    if y.n < 200 or not y.side or y.side * (m.price - y.e200) <= 0:
        return None
    side, line = y.side, y.sl if y.side > 0 else y.su
    if side * ((q.l if side > 0 else q.h) - line) <= 0.35 * m.atr and side * (q.c - line) > 0 and turned(m, side):
        return signal(m, side, side * (m.price - line) + 0.4 * m.atr, 2, 180, "came back to the supertrend line and turned")


@rule("bos_return", "Break of structure, then return", "Price closed beyond the last high (or low) in a trend; do not follow the break, wait for the return to that level", "ig_bos", a_day=2)
def bos_return(m, a):
    b, side, q = m.f5.tail(40), trend(m), m.f5.bars[-1]
    if len(b) < 40 or not side or not turned(m, side):
        return None
    v = [side * (x.h if side > 0 else x.l) for x in b]
    for i in range(33, 2, -1):
        if v[i] > max(v[i - 2], v[i - 1]) and v[i] >= max(v[i + 1], v[i + 2]):
            level = side * v[i]
            out = next((n for n in range(i + 3, 39) if side * (b[n].c - level) > 0.2 * m.atr), None)
            if out is None:
                return None
            back = side * ((q.l if side > 0 else q.h) - level)
            if abs(back) <= 0.25 * m.atr and side * (q.c - level) > 0:
                return signal(m, side, side * (m.price - level) + 0.7 * m.atr, 2, 180, "came back to the level it had broken")
            return None


@rule("line_volume", "Line touched often: where is the volume?", "A price is touched at least three times. If most of the volume has moved up to just below it, follow the break. If the volume stayed far away, the break is fake: go back to where the volume is", "ig_line_volume", a_day=2)
def line_volume(m, a):
    b = m.f5.tail(43)
    if len(b) < 43:
        return None
    for side in (1, -1):
        v, w = [side * (x.h if side > 0 else x.l) for x in b[:-3]], [side * (x.l if side > 0 else x.h) for x in b[:-3]]
        level, touches = max(v), []
        for i, x in enumerate(v):                              # separate touches: price went away by a candle's size in between
            if x >= level - 0.35 * m.atr and (not touches or (i - touches[-1] >= 3 and level - min(w[touches[-1]:i + 1]) >= m.atr)):
                touches.append(i)
        if len(touches) < 3:
            continue
        part = b[touches[0]:]
        far = min(side * (x.l if side > 0 else x.h) for x in part)
        size = level - far
        if size < 2 * m.atr:
            continue
        bins = [0.0] * 12                                      # volume by price, 0 is the far end and 11 is right at the line
        for x in part:
            i, j = sorted((int((side * x.l - far) / size * 11.99), int((side * x.h - far) / size * 11.99)))
            i, j = max(0, min(i, 11)), max(0, min(j, 11))
            for n in range(i, j + 1):
                bins[n] += x.v / (j - i + 1)
        if not sum(bins):
            continue
        near, busiest = sum(bins[8:]) / sum(bins), max(range(12), key=lambda n: bins[n])
        if near >= 0.4 and busiest >= 8 and broke(m, side * level, side):
            return signal(m, side, 1.5 * m.atr, 2, 180, f"broke a line touched {len(touches)} times, {near:.0%} of the volume was right in front of it")
        beyond = max(side * (x.h if side > 0 else x.l) for x in (*b[-3:], m.f5.live or b[-1])) - level
        if near <= 0.3 and busiest <= 5 and 0.05 * m.atr < beyond <= 1.5 * m.atr and side * m.price < level and turned(m, -side):
            s = signal(m, -side, level + beyond - side * m.price + 0.1 * m.atr, 2, 180, f"fake break of a line touched {len(touches)} times, only {near:.0%} of the volume was in front of it")
            if s:
                s.target = max(min(side * m.price - far - (busiest + 0.5) / 12 * size, 3 * s.stop), 1.5 * s.stop)
                return s


@rule("wall_turn", "Turn at the option wall", "The strike with the most open calls is a ceiling, the one with the most open puts a floor: price touches it, sellers of options do not leave, and price turns", "ig_wall", ("index", "crypto"), a_day=2)
def wall_turn(m, a):
    if m.walls is None:
        return None
    call, put, dc, dp = m.walls
    q = m.f5.bars[-1]
    for side, level, change, other in ((-1, call, dc, put), (1, put, dp, call)):
        gap = side * ((q.l if side > 0 else q.h) - level)
        if change >= 0 and -0.3 * m.atr <= gap <= 0.5 * m.atr and side * (q.c - level) > 0 and turned(m, side):
            s = signal(m, side, side * (m.price - level) + 0.8 * m.atr, 2, 180, f"turned at {level:g}, the strike with the most open {'puts' if side > 0 else 'calls'}")
            if s:
                s.target = max(min(side * (other - m.price), 3 * s.stop), 1.5 * s.stop)
                return s


# -- the yardstick --------------------------------------------------------------------------------------------------------------------
@rule("coin", "Coin flip (yardstick, not an idea)", "Buys at fixed times on a side fixed by the calendar. A real idea has to beat it", "own", rest=60, a_day=3, control=True, speeds=1)
def coin(m, a):
    slot = int(m.ts // 3600)
    h = int(sha1(f"{m.key}{slot}".encode()).hexdigest()[:8], 16)
    if (m.group == "stock" and h % 12) or int(m.ts % 3600 // 60) != 5 + h // 16 % 50:
        return None
    return signal(m, 1 if h // 1024 % 2 else -1, 1.2 * m.atr15, 2, 180, "no reason: this one shows what luck alone does")


from . import patterns  # noqa: E402,F401  the ideas of the second search, kept in their own file
