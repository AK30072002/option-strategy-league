"""The owner's setup of 2 January 2027: few trades, and only when everything fits.

1. A strong level of support or resistance breaks (levels.py: three years of day candles, then 4 hours and 1 hour).
2. The market has left its usual range for this time of the day in the same direction, and so has the market that leads it. That is when sudden moves go on.
3. There is room to the next level. Entry, stop and target are fixed before the buy.
4. The more signs agree (size of the candle, time of the day with India VIX, volume, orders, open interest, the other markets), the more lots: twice as many if it is clear.
5. Once the option is well ahead, the stop goes to the buying price plus ₹2, and then up by ₹2 whenever the price has gone up by ₹2 (accounts.climbed).

And one trade that may be held over the night: NIFTY calls, if the day ends strong.

The numbers were chosen on old prices (docs/CHANGES.md). Each kind of market has its own account. No model learns from these trades."""
from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import time

import numpy as np

from .accounts import BEST, DAY_LOSS, LEAST, RISK, TWIN, Position, opened
from .clock import at, close_all, is_open_day, ist, next_morning
from .levels import strong
from .options import choose

log = logging.getLogger("league")
WHO = {"index": "best index", "stock": "best stock", "mcx": "best mcx", "crypto": "best crypto"}
NIGHT = "night"
FIRST, LAST = 3, {"index": 66, "stock": 66, "mcx": 160, "crypto": 10 ** 6}      # 5-minute candles of the day: not in the first quarter of an hour, not at the end
ROOM, FAR = 1.5, 6.0          # the next level must be at least so many stops away; the target is there, or at most six stops away
DEAR = {"index": 0.20, "stock": 0.10, "mcx": 0.10, "crypto": 0.10}        # costs at most this part of the stop. On old prices only NIFTY could carry more
AHEAD = 1.5                   # the stop begins to climb after a gain of so many planned losses. Earlier cut off too many good trades
A_DAY = 2                     # trades of one account in a day
STEP, CHEAP = 2.0, 100.0      # ₹2; for options that cost less than ₹100, and for dollars, 2 percent of the price
LONGEST = 480.0               # minutes, where trading never stops
MORE = 2                      # so many of the live signs must agree, besides the candle and the time, for twice as many lots


@dataclass(slots=True)
class Plan:
    market: str
    group: str
    side: int
    price: float              # of the market
    level: float
    touches: int
    stop: float               # distances
    target: float
    signs: dict[str, bool] = field(default_factory=dict)
    lead: str = ""

    @property
    def clear(self) -> bool:
        """Everything agrees: twice as many lots."""
        live = sum(v for k, v in self.signs.items() if k not in ("strong candle", "time of the day"))
        return bool(self.signs.get("strong candle") and self.signs.get("time of the day") and live >= MORE)

    @property
    def count(self) -> int:
        return sum(self.signs.values())

    def say(self) -> str:
        yes = [k for k, v in self.signs.items() if v]
        return f"broke the {'resistance' if self.side > 0 else 'support'} {self.level:g} ({self.touches} turns), outside the usual range, next level {self.target / self.stop:.1f} stops away; signs: {', '.join(yes) or 'none'}"


def today(m) -> list:
    """The finished 5-minute candles of this day, if the last one has just ended."""
    f = m.f5
    if f.live is None or not f.bars or m.day is None or m.prev is None or m.ts - f.live.t > 60 or f.live.t - f.bars[-1].t != 300:
        return []
    return [b for b in f.bars if b.t >= m.day.open_at]


def broken(m) -> list[tuple[int, list[float]]]:
    """The strong levels that the candle that has just ended broke for the first time today: side and level."""
    b = today(m)
    k = np.array([round((x.t - m.day.open_at) / 300) for x in b]) if b else np.array([])
    if not len(k) or not FIRST <= k[-1] <= LAST[m.group]:
        return []
    c = np.array([x.c for x in b])
    before, out = np.r_[m.prev.c, c[:-1]], []
    for x in strong(m.levels):
        for side in (1, -1):
            hit = (side * (before - x[0]) <= 0) & (side * (c - x[0]) > 0) & (k >= FIRST)
            if hit[-1] and hit.sum() == 1:
                out.append((side, x))
    return out


def left(m, vix: float) -> float:
    """How far this market usually still goes from now on, in points. India VIX makes it more or less."""
    if m.left is None:
        return 0.0
    return float(np.interp(m.since_open, *m.left)) * m.price * (min(1.6, max(0.6, vix)) if m.group in ("index", "stock") else 1.0)


def look(m, lead: int, lead_name: str, vix: float, others: float) -> tuple[Plan | None, str]:
    """A plan for this market, or in a few words why there is none. Without a broken level both are empty."""
    hits = broken(m)
    if not hits or m.size <= 0:
        return None, ""
    b = m.f5.bars[-1]
    rows = list(m.f5.bars)[-15:-1]
    usual = sum(x.range for x in rows) / len(rows) if len(rows) >= 14 else 0.0
    if usual <= 0 or m.edges is None:
        return None, ""
    up, down = m.edges
    out = 1 if b.c > up else -1 if b.c < down else 0
    best, no = None, ""
    for side, x in hits:
        what = f"{'resistance' if side > 0 else 'support'} {x[0]:g} broke, but "
        if out != side:
            no = no or what + "the market is inside its usual range"
            continue
        if lead != side:
            no = what + f"{lead_name} does not go along"
            continue
        if m.mood(120) * side < 0:
            no = what + "the news says the opposite"
            continue
        stop = min(max(side * (b.c - x[0]) + 0.5 * usual, 1.5 * usual), 5 * usual)
        ahead = [d for y in strong(m.levels) if (d := side * (y[0] - b.c)) > 0.5 * usual]
        room = (min(ahead) - 0.1 * usual) / stop if ahead else 99.0
        if room <= ROOM:
            no = what + "the next level is too close"
            continue
        p = Plan(m.key, m.group, side, m.price, x[0], int(x[2]), stop, min(room, FAR) * stop, lead=lead_name)
        p.signs = {"strong candle": abs(b.body) > usual, "time of the day": left(m, vix) > stop, "volume": m.rvol >= 1.5, "order flow": side * m.flow(10) >= 0.1, "new positions": m.oi_change(30) >= 0.002,
                   "order book": side * m.book_mean(60) >= 0.1, "other markets": side * others >= 0.25}
        if best is None or (p.count, p.touches) > (best.count, best.touches):
            best = p
    return best, "" if best else no


class Setup:
    """Looks at each market once after every 5-minute candle, buys, and writes down why not."""

    def __init__(self, e):
        self.e = e
        self.done: dict[str, float] = {}             # market -> the candle it has looked at
        self.notes: list[list] = []                  # the latest breaks of a strong level: when, market, side, what came of it
        self.why: Counter = Counter()                # today
        self.night = ""                              # the day for which the evening was looked at

    def note(self, now: float, market: str, side: int, text: str) -> None:
        self.notes = [*self.notes[-39:], [round(now), market, side, text]]

    def others(self, m) -> float:
        """Do the other markets go the same way? India: most stocks. Crypto, metals: the twin market."""
        e = self.e
        if m.group in ("index", "stock"):
            return e.together if abs(e.together) >= 0.7 else e.breadth
        mate = e.around(m).mate
        return 0.0 if mate is None or mate.day is None or e.clock() - mate.ts > 300 else float(np.sign(mate.price - mate.vwap)) * 0.5

    def lead(self, m) -> tuple[int, str]:
        e = self.e
        if m.group in ("index", "stock"):
            return e.nifty, "NIFTY"
        if m.group == "crypto" and m.key != "BTC" and "BTC" in e.markets:
            return e.markets["BTC"].outside, "Bitcoin"
        return m.outside, m.name

    def trades(self, who: str) -> int:
        """Trades that this account began today."""
        day = self.e.day
        return sum(t.who == who and ist(t.ts_in).date() == day for t in self.e.trades) + sum(ist(p.ts).date() == day for p in self.e.accounts[who, "all"].open)

    def may(self, who: str) -> str:
        a = self.e.accounts[who, "all"]
        if a.open:
            return "a trade is open"
        if self.trades(who) >= A_DAY:
            return f"{A_DAY} trades today are enough"
        if a.day <= LEAST - DAY_LOSS:
            return "the loss limit of the day is reached"
        return "" if a.cash > 2_000 else "too little money is left"

    def step(self, now: float, fresh: list) -> None:
        plans: dict[str, list[Plan]] = {}
        for m in fresh:
            f = m.f5
            if not m.levels or not f.bars or f.live is None or self.done.get(m.key) == f.bars[-1].t:
                continue
            self.done[m.key] = f.bars[-1].t
            lead, name = self.lead(m)
            p, no = look(m, lead, name, self.e.vix, self.others(m))
            if p is not None:
                plans.setdefault(WHO[m.group], []).append(p)
            elif no:
                self.why[no.split("but ")[-1]] += 1
                if m.group != "stock" or "inside" not in no:
                    self.note(now, m.key, 1 if no.startswith("res") else -1, no)
        for who, ps in plans.items():
            for p in sorted(ps, key=lambda p: (-p.count, -p.touches, p.market)):
                no = self.may(who) or self.buy(who, p, now)
                self.note(now, p.market, p.side, p.say() + (f". Not bought: {no}" if no else f". Bought{', twice as many lots' if p.clear else ''}"))
                if no:
                    self.why[no] += 1
        self.evening(now)

    # -- buying --------------------------------------------------------------------------------------------
    def choice(self, m, side: int, stop: float, target: float, minutes: float, now: float, cash: float, risk: float, later: float = 0.0):
        """The option for this plan. Its target price follows from its delta: what it is worth when the market is at the target."""
        e = self.e
        cs = e.of[m.key].contracts(m.key, side, m.price, later or minutes, now)
        e._quote({c.key: (c, m.key) for c in cs})
        rows = [(c, q) for c in cs if (q := e.quotes.get(c.key)) and e.clock() - q.ts < 30]
        got = choose(m.group, rows, m.price, side, stop, target, minutes, now, cash, risk)
        if not isinstance(got, str) and got.points > DEAR[m.group] * stop:
            return f"the costs would eat more than {DEAR[m.group]:.0%} of the stop"
        return got

    def buy(self, who: str, p: Plan, now: float) -> str:
        e, m, a = self.e, self.e.markets[p.market], self.e.accounts[who, "all"]
        end = close_all(m.group, now)
        minutes = (end - now) / 60 if end else LONGEST
        risk = min(RISK * (2 if p.clear else 1), DAY_LOSS + min(a.day, 0.0))
        got = self.choice(m, p.side, p.stop, p.target, minutes, now, a.cash, risk)
        if isinstance(got, str):
            return got
        x = opened(e.next, who, BEST[who], "setup", m.key, m.group, p.side, got, m.price, p.stop, p.target, minutes, now, p.say(), 0)
        x.step = STEP if got.contract.venue != "delta" and got.pay >= CHEAP else 0.02 * got.pay
        x.rise = AHEAD * got.loss / (got.contract.worth * got.lots)
        a.buy(x)
        twin = f"{who} fixed"
        e.accounts[twin, "all"].buy(replace(x, id=e.next + 1, who=twin, step=0.0, rise=0.0))
        e.next += 2
        return ""

    # -- over the night ---------------------------------------------------------------------------------------
    def evening(self, now: float) -> None:
        """Between 3:10 and 3:18 PM, once: NIFTY above its usual range and close to the high of the day, and no bad news. On old prices only the calls were worth it."""
        day = ist(now).date()
        m = self.e.markets.get("NIFTY")
        if self.night == str(day) or m is None or m.day is None or not is_open_day("index", day) or not at(day, time(15, 10)) <= now < at(day, time(15, 18)) or now - m.ts > 60 or m.size <= 0 or m.edges is None:
            return
        self.night = str(day)
        high = (m.price - m.day.l) / max(m.day.h - m.day.l, 1e-9)
        a = self.e.accounts[NIGHT, "all"]
        no = ("" if m.outside == 1 else "NIFTY is not above its usual range") or ("" if high > 0.8 else "NIFTY has come back from the high of the day") or ("" if m.price > m.vwap else "NIFTY is below the day's average price") or ("the news is bad" if m.mood(240) < 0 else "") or ("a trade is open" if a.open else "") or ("" if a.cash > 2_000 else "too little money is left")
        if not no:
            until = next_morning("index", now, 5)
            stop, target, minutes = 0.6 * m.size, 1.5 * m.size, (until - now) / 60
            got = self.choice(m, 1, stop, target, minutes, now, a.cash, 2 * RISK, minutes + 2 * 1440)     # one lot of NIFTY needs so much room for a night; valid for some days more
            if isinstance(got, str):
                no = got
            else:
                x: Position = opened(self.e.next, NIGHT, BEST[NIGHT], NIGHT, m.key, m.group, 1, got, m.price, stop, target, minutes, now, f"closed the day {m.price / m.day.o - 1:+.2%} up, above its usual range and close to the high", 0)
                x.night = True
                a.buy(x)
                self.e.next += 1
        self.note(now, "NIFTY", 1, "over the night: " + (f"not held, {no}" if no else "calls are held until 9:20 AM of the next day"))

    # -- remembering ------------------------------------------------------------------------------------------
    def pack(self) -> dict:
        return dict(notes=self.notes, why=dict(self.why), night=self.night, done=self.done)

    def unpack(self, d: dict) -> None:
        self.notes, self.why, self.night, self.done = d.get("notes", []), Counter(d.get("why", {})), d.get("night", ""), d.get("done", {})


assert set(WHO.values()) | {NIGHT} == set(BEST) and set(TWIN) == {f"{k} fixed" for k in WHO.values()}
