"""The strategies. Each one is a fixed rule: the same prices always give the same answer. No chance, no AI, no hidden settings.

A strategy looks at one market and answers with a side, a stop, a target and how long it may take, or with nothing. It never sees the results
of the others. The ideas come from public places (docs/SOURCES.md); the exact rules are our own reading of them and stay as they are all month."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha1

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
    breadth: float = 0.0                # +1 all stocks above their average price of the day, -1 all below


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
    b = list(m.f5.bars)[-10:]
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


@rule("eia", "US oil and gas stock report", "On Wednesday (crude) and Thursday (gas) at 10:30 New York time: ignore the first half minute, then follow the way out of the 15 minutes before", "eia", ("mcx",), a_day=1)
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


@rule("last_half_hour", "Last half hour follows the first", "Research: the first half hour of an index often points the way of the last one", "gao", ("index",), a_day=1)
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
    touched = lambda x, k: sum(abs(getattr(c, k) - x) < 0.25 * m.atr for c in list(m.f5.bars)[-39:-3]) >= 2  # noqa: E731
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
    b, side = list(m.f5.bars)[-24:], trend(m)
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
    b = list(m.f15.bars)[-30:]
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


@rule("book", "Pressure in the order book", "Waiting orders lean clearly to one side for three minutes, and price is on the same side of the day's average", "reels_flow", rest=60)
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


@rule("news", "Fresh news", "A headline of the last half hour, a jump in volume, and price goes the way of the headline", "news", a_day=1)
def news(m, a):
    side = m.mood(30)
    if not side or m.rvol < 1.5 or side * m.moved(10) < 0.7 * m.atr:
        return None
    if turned(m, side):
        return signal(m, side, 1.2 * m.atr15, 2, 120, m.news[-1][2][:80])


# -- the yardstick --------------------------------------------------------------------------------------------------------------------
@rule("coin", "Coin flip (yardstick, not an idea)", "Buys at fixed times on a side fixed by the calendar. A real idea has to beat it", "own", rest=60, a_day=3, control=True)
def coin(m, a):
    slot = int(m.ts // 3600)
    h = int(sha1(f"{m.key}{slot}".encode()).hexdigest()[:8], 16)
    if (m.group == "stock" and h % 12) or int(m.ts % 3600 // 60) != 5 + h // 16 % 50:
        return None
    return signal(m, 1 if h // 1024 % 2 else -1, 1.2 * m.atr15, 2, 180, "no reason: this one shows what luck alone does")


