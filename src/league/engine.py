"""One step every few seconds: read the prices once, ask every strategy, buy and sell on paper, and let the model choose for its own account."""
from __future__ import annotations

import logging
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date

import numpy as np

from .accounts import CAPITAL, CHOOSERS, EXTRA, MODEL, MODELS, OWN, POOL, POOLS, RISK, Account, Position, Trade, climbed, locked, opened, pack, selling, unpack
from .clock import close_all, is_open, ist, may_enter, session
from .combos import WINDOW, Combos, names
from .market import Bar, Market
from .model import BAR, DAY, FACTS, Model, label, situation
from .options import Choice, Contract, Quote, charge, choose
from .setup import Setup
from .strategies import RULES, Around, Signal
from .variants import EXITS, QUICK, Own, confirmed, forms, own_id

log = logging.getLogger("league")
# What a trade costs there and back, in points of the market and as a share of its price, until the first real quotes of that market are known.
ASK = {g: [(k, r, n, f"{k}@{n}" if n else k) for k, r in RULES.items() if g in r.groups for n in range(r.speeds)] for g in POOL}
DEAR = 0.20                       # since 31 December 2026: nobody but the first model buys when the costs eat more than this part of the stop
AGAIN = 7 * 3600.0                # and in markets that are open all day long a strategy may speak again after seven hours, not only the next day
PACE = (1.0, 0.6, 2.0)            # how much longer or shorter a trade may last with short and long candles
COSTS = {"index": 0.0003, "stock": 0.0014, "mcx": 0.0010, "crypto": 0.0008}

# markets that usually move together
MATE = {"NIFTY": "BANKNIFTY", "BANKNIFTY": "NIFTY", "FINNIFTY": "BANKNIFTY", "MIDCPNIFTY": "NIFTY", "SENSEX": "BANKNIFTY", "GOLDM": "SILVERM", "SILVERM": "GOLDM", "BTC": "ETH", "ETH": "BTC"}


@dataclass(frozen=True, slots=True)
class Taste:
    """What the model of one kind of market looks at. Everything else it leaves alone."""
    candles: tuple[int, ...] = (2,)      # 0 usual, 1 short, 2 long
    dear: float = DEAR                   # costs at most this part of the stop
    ideas: frozenset[str] | None = None  # only these, or all
    trend: bool = False                  # only with the trend of the last hours
    mates: int = 1                       # so many other ideas must agree while the model is still learning
    outside: bool = False                # no learning: any signal, if the market itself and NIFTY have left their usual range that way


# Chosen on old prices, for each kind of market on its own (docs/CHANGES.md).
# NIFTY and stocks: all ideas but the 21 of the second search. On old prices those did not make the model better, so they first have to show something live.
SECOND = frozenset(k for k, r in RULES.items() if r.look.__module__.endswith(".patterns"))
# Only watched: these run with their own accounts. No model buys them, learns from them, or counts them as another voice.
WATCHED = frozenset({"leader_1115", "sudden_move", "box_gap", "usual_range", "one_way"})
LARGE = ("HDFCBANK", "ICICIBANK", "RELIANCE", "INFY", "BHARTIARTL", "LT", "ITC", "TCS", "AXISBANK", "SBIN", "KOTAKBANK", "M&M", "BAJFINANCE", "HINDUNILVR", "SUNPHARMA", "MARUTI", "NTPC", "HCLTECH", "TITAN", "ULTRACEMCO",
         "TATASTEEL", "POWERGRID", "ASIANPAINT", "ONGC", "GRASIM", "HINDALCO", "TECHM", "CIPLA", "COALINDIA", "JSWSTEEL")
FIRST = frozenset(k for k, r in RULES.items() if k not in SECOND and not r.control and {"index", "stock"} & set(r.groups))
# Commodities: the ideas that spoke often enough from September to December 2026, without the fifteen that did worst.
METALS_AND_ENERGY = frozenset("""
    asia_sweep bb_reversal bos_return camarilla choch cpr daily_half donchian double_bottom ema_pullback ema_rest engulfing fib first_candle first_gap flag four_agree
    golden_cross heikin ichimoku inside_bar keltner macd_200 move_poc nine_ema_pivot nr7 oi_buildup orb15 orb_retest order_block outside_bar pdh_pdl pin_bar pivot_vwap
    psar rsi2 squeeze star stoch straight_line supertrend_touch sweep_shift three_candles vwap_pullback""".split())
# Crypto: all ideas, but only cheap trades: in four old periods that was better than any choice of ideas.
TASTE = {"model india": Taste(ideas=FIRST), "model commodity": Taste((0, 2), 0.10, METALS_AND_ENERGY | {"line_volume"}, True), "model crypto": Taste((0, 2), 0.10), "model trend": Taste(outside=True)}


@dataclass(slots=True)
class Followed:
    """Every signal is followed to its end on the market's price, whether an account took it or not. The model learns from these."""
    id: int
    rule: str
    market: str
    group: str
    side: int
    ts: float
    price: float
    stop: float               # distances
    target: float
    until: float
    points: float             # estimated costs in points of the market
    x: list[float]
    say: str                  # the situation in words
    r: float | None = None
    end: float = 0.0
    mates: list[str] = field(default_factory=list)           # other ideas that wanted the same in the last 15 minutes
    speed: int = 0            # 0 usual candles, 1 short, 2 long
    out: int = 0              # had the market left its usual range then? 1 that way, -1 the other way
    lead: int = 0             # and NIFTY


class Engine:
    def __init__(self, clock: Callable[[], float]):
        self.clock = clock
        self.markets: dict[str, Market] = {}
        self.of: dict[str, object] = {}                      # market -> its source
        self.accounts = {(k, p): Account(k, p) for k, r in RULES.items() for p in POOLS if any(POOL[g] == p for g in r.groups)}
        for who in MODELS:
            self.accounts[who, "all"] = Account(who, "all")
        self.own: dict[str, Own] = {}                        # the trades of the signals themselves, three for each: one for every way out
        self.combos = Combos()
        self.ways: dict[int, dict[str, float]] = {}          # signal -> results of its trades in units of the planned loss
        self.log: dict[int, list] = {}                       # signal -> its line in the list of the day, with the four results in rupees
        self.deeps: list[list] = []                          # signals of today with at least three others: the material for combinations of four to six
        self.model = Model()                                 # the first one, unchanged, to compare
        self.brains = {who: Model(DAY) for who in OWN}       # one for each kind of market. It learns only from the signals of its own markets
        self.per: dict[str, dict[str, list[float]]] = {}     # single market -> strategy -> [signals, sum of results, won signals, trades, won trades, rupees, costs] of the finished days
        self.following: list[Followed] = []
        self.finished: list[Followed] = []                   # of today
        self.trades: list[Trade] = []                        # of today; older ones are in the files of their day
        self.points: dict[str, float] = {}                   # costs seen lately, as a share of the price
        self.fired: dict[tuple[str, str], list[float]] = {}
        self.recent: dict[str, deque[tuple[float, int, str]]] = {}        # market -> when, side, strategy
        self.next = 1
        self.day = ist(clock()).date()
        self.began = clock()
        self.history: list[dict] = []                        # one line for each finished day
        self.table: dict[str, dict[str, list[float]]] = {}   # strategy -> situation -> [signals, sum of results, won]
        self.total: dict[str, list[float]] = {}              # strategy -> [signals, sum of results, won]
        self.errors: Counter = Counter()
        self.said: Counter = Counter()                       # why signals were not bought, today
        self.quotes: dict[str, Quote] = {}
        self.last_error = ""
        self.breadth = 0.0
        self.leaders: frozenset[str] = frozenset()
        self.together = 0.0
        self.vix = 1.0                                       # India VIX now against its mean of twenty days
        self.maps: dict[str, list] = {}                      # market -> day, usual size of a day, its levels of support and resistance (levels.py), price
        self.setup = Setup(self)                             # the owner's setup, with accounts of its own
        self.begun: dict[str, list] = {}                     # market -> day, open calls and puts by strike a quarter of an hour after the open

    # -- markets ------------------------------------------------------------------------------------------
    def add(self, source, key: str, group: str, name: str, history: list[Bar]) -> None:
        m = Market(key, group, name)
        for b in history:
            m.minute(b)
        if history:
            m.ts = history[-1].t + 60
        self.markets[key], self.of[key] = m, source
        self.draw(key)

    def draw(self, key: str, got: tuple[float, list[list[float]]] | None = None) -> None:
        """Puts the levels of today into the market. They are drawn once a day and remembered."""
        m = self.markets.get(key)
        if m is None:
            return
        day = str(session(m.group, self.clock())[0])
        if got is not None:
            self.maps[key] = [day, got[0], got[1], m.price]
        x = self.maps.get(key)
        m.size, m.levels = (x[1], x[2]) if x and x[0] == day else (0.0, [])

    def around(self, m: Market) -> Around:
        lead = self.markets.get("NIFTY" if m.group == "stock" else "BTC") if m.group in ("stock", "crypto") else None
        mate = self.markets.get(MATE.get(m.key, ""))
        return Around(lead if lead is not None and lead.day is not None else None, mate if mate is not None and mate.day is not None else None, self.breadth, self.leaders, self.together)

    def update(self, now: float, got: dict[str, dict]) -> None:
        for k, d in got.items():
            m = self.markets.get(k)
            if m is None:
                continue
            for b in d["bars"]:
                m.minute(b)
            m.ts, m.book = now, d["book"]
            m.books.append((now, m.book))
        x = [np.sign(m.price - m.vwap) for m in self.markets.values() if m.group == "stock" and now - m.ts < 60 and m.f1.live]
        self.breadth = float(np.mean(x)) if len(x) >= 20 else 0.0
        up = sorted(((m.price / m.day.o - 1, m.key) for m in self.markets.values() if m.group == "stock" and now - m.ts < 60 and m.f1.live and m.day is not None and m.day.o > 0), reverse=True)
        self.leaders = frozenset(k for _, k in up[:5]) if len(up) >= 100 else frozenset()
        x = [m.f5 for k in LARGE if (m := self.markets.get(k)) is not None and now - m.ts < 60 and m.f5.live is not None and m.f5.bars]
        x = [np.sign(f.bars[-1].c - f.bars[-1].o) for f in x if f.live.t - f.bars[-1].t == 300 and now - f.live.t <= 60]       # only the minute after a candle has ended
        ups, downs = (sum(v == s for v in x) / len(x) for s in (1, -1)) if len(x) >= 20 else (0.0, 0.0)
        self.together = float(ups if ups >= downs else -downs)

    def sold(self, now: float, key: str, calls: dict[float, float], puts: dict[float, float]) -> None:
        """Open interest by strike. What was added today is counted from the first look a quarter of an hour after the open; where trading never stops, over the last six hours."""
        m = self.markets.get(key)
        if m is None or not calls or not puts or (m.strikes and m.strikes[-1][0] >= now):
            return
        m.strikes.append((now, calls, puts))
        if m.group == "crypto":
            if not m.hours or now - m.hours[-1][0] >= 3600:
                m.hours.append((now, calls, puts))
            old = next((x for x in m.hours if x[0] >= now - 6.5 * 3600), None)
            m.begun = old[1:] if old else None
            return
        d, open_at = session(m.group, now)
        if now >= open_at + 900 and self.begun.get(key, [""])[0] != str(d):
            self.begun[key] = [str(d), [[k, v] for k, v in calls.items()], [[k, v] for k, v in puts.items()]]
        x = self.begun.get(key)
        m.begun = (dict(map(tuple, x[1])), dict(map(tuple, x[2]))) if x and x[0] == str(d) else None

    # -- one step --------------------------------------------------------------------------------------------
    def step(self, now: float, got: dict[str, dict]) -> None:
        self.update(now, got)
        fresh = [self.markets[k] for k in got if k in self.markets]
        self._follow(now)
        ends = self._ends(now)
        signals = [x for m in fresh if m.ready and may_enter(m.group, now) for x in self._ask(m, now)]
        over = self._over(now, got)
        cs = self._contracts(now, signals)
        # one question for all option prices of this moment: what is sold, what may be bought, and twice a minute what is held
        ask = {p.contract.key: (p.contract, p.market) for _, p in ends if is_open(p.group, now)}
        ask |= {o.contract.key: (o.contract, o.market) for o in over if is_open(o.group, now)}
        ask |= {c.key: (c, k) for (k, _), x in cs.items() for c in x}
        for p in (*(p for _, p in self._open()), *self.own.values()):
            if p.contract.key not in ask and is_open(p.group, now) and not ((q := self.quotes.get(p.contract.key)) and now - q.ts < (4 if isinstance(p, Position) and p.step else 9 if isinstance(p, Position) and p.lock else 45)):
                ask[p.contract.key] = (p.contract, p.market)
        self._quote(ask)
        self._sell(now, ends)
        self._settle(now, over)
        if signals:
            self._buy(now, signals, cs)
        try:
            self.setup.step(now, [m for m in fresh if m.ready and may_enter(m.group, now)])
        except Exception as x:  # noqa: BLE001 a fault here must not touch the test of the ideas
            self._wrong("the owner's setup", x)

    def _ask(self, m: Market, now: float) -> list[tuple[Followed, Signal]]:
        out, a = [], self.around(m)
        said = self.recent.setdefault(m.key, deque(maxlen=400))
        ready = [v.ready for v in m.speeds]
        for k, r, speed, key in ASK[m.group]:
            if not ready[speed] or self.errors[k] > 50:
                continue
            v, had = m.speeds[speed], self.fired.get((key, m.key), ())
            since = m.day.open_at if POOL[m.group] == "india" else max(m.day.open_at, now - AGAIN)
            if had and (now - had[-1] < r.rest * 60 * PACE[speed] or sum(t >= since for t in had) >= r.a_day):
                continue
            try:
                s = r.look(v, a)
                if s is None:
                    continue
                s.minutes = max(20.0, s.minutes * PACE[speed])
                points = self.points.get(m.key, COSTS[m.group]) * m.price
                near = {(side, k2) for t, side, k2 in said if now - t <= WINDOW and k2 != k and k2 not in WATCHED and not RULES[k2].control}
                mates = sorted(k2 for side, k2 in near if side == s.side)
                x = situation(v, s.side, a, s.stop, points, len(mates), len(near) - len(mates), speed)
            except Exception as e:  # noqa: BLE001 a fault in one strategy must not stop the others
                self._wrong(k, e)
                continue
            self.fired[key, m.key] = [*had, now][-8:]
            end = close_all(m.group, now)
            until = min(now + s.minutes * 60, end) if end else now + s.minutes * 60
            f = Followed(self.next, k, m.key, m.group, s.side, now, m.price, s.stop, s.target, until, points, x, label(x), mates=[] if r.control else mates, speed=speed, out=s.side * m.outside, lead=s.side * self.nifty)
            self.next += 1
            self.following.append(f)
            if not speed:
                said.append((now, s.side, k))
            out.append((f, s))
        return out

    @property
    def nifty(self) -> int:
        """Has NIFTY left its usual range? Only today counts."""
        n = self.markets.get("NIFTY")
        return n.outside if n is not None and n.day is not None and self.clock() - n.ts < 900 else 0

    def _wrong(self, where: str, x: Exception) -> None:
        self.errors[where] += 1
        self.last_error = f"{ist(self.clock()):%d %b %H:%M} {where}: {type(x).__name__}: {str(x)[:120]}"
        if self.errors[where] <= 3:
            log.exception("fault in %s", where)

    def _follow(self, now: float) -> None:
        left = []
        for f in self.following:
            m = self.markets.get(f.market)
            if m is None or now - m.ts > 900:
                if now < f.until + 6 * 3600:
                    left.append(f)                           # no prices now, for example while the program was moving; longer than that it is dropped
                continue
            d = f.side * (m.price - f.price)
            if d <= -f.stop or d >= f.target or now >= f.until:
                f.r, f.end = (max(min(d, f.target), -1.25 * f.stop) - f.points) / f.stop, now
                self.finished.append(f)
            else:
                left.append(f)
        self.following = left

    # -- selling ------------------------------------------------------------------------------------------------
    def _open(self) -> list[tuple[Account, Position]]:
        return [(a, p) for a in self.accounts.values() for p in a.open]

    def _ends(self, now: float) -> list[tuple[Account, Position]]:
        """All trades that have to be closed now."""
        out, ended = [], {}
        for a, p in self._open():
            if not p.closing:
                m = self.markets.get(p.market)
                if p.group not in ended:
                    ended[p.group] = close_all(p.group, now)
                end, seen = ended[p.group], m is not None and now - m.ts < 300
                if seen and p.side * (m.price - p.stop) <= 0:
                    p.closing = "stop"
                elif p.lock and p.last and locked(p):
                    p.closing = "premium lock"
                elif p.step and p.last and climbed(p):
                    p.closing = "stop that climbed"
                elif seen and not p.far and not p.lock and p.side * (m.price - p.target) >= 0:
                    p.closing = "target"
                elif now >= p.until or now >= p.contract.expiry - 5400:
                    p.closing = "time is up"
                elif end and not p.night and (now >= end or p.ts < end - 86400):
                    p.closing = "end of the day"
                elif seen and p.far:
                    p.stop = max(p.stop, m.price - p.far) if p.side > 0 else min(p.stop, m.price + p.far)
                if p.closing:
                    p.since = now
            if p.closing:
                out.append((a, p))
        return out

    def _over(self, now: float, got: dict[str, dict]) -> list[Own]:
        """The signals' own trades that have to be closed now."""
        out, ended = [], {g: close_all(g, now) for g in POOL}
        for o in self.own.values():
            if not o.closing:
                end = ended[o.group]
                if o.market in got and o.market in self.markets:
                    price = self.markets[o.market].price
                    if o.side * (price - o.stop) <= 0:
                        o.closing = "stop"
                    elif o.lock and o.last and locked(o):
                        o.closing = "premium lock"
                    elif not o.far and not o.lock and o.side * (price - o.target) >= 0:
                        o.closing = "target"
                    else:
                        o.move(price)
                if not o.closing and (now >= o.until or now >= o.contract.expiry - 5400):
                    o.closing = "time is up"
                if not o.closing and end and (now >= end or o.ts < end - 86400):
                    o.closing = "end of the day"
                if o.closing:
                    o.since = now
            if o.closing:
                out.append(o)
        return out

    def _settle(self, now: float, over: list[Own]) -> None:
        for o in over:
            got, m, c = selling(o, self.quotes.get(o.contract.key), now), self.markets.get(o.market), o.contract
            if got is None:
                continue
            del self.own[o.id]
            net = got * c.worth * o.lots - o.paid - charge(c, got, o.lots, m.price if m else o.spot, False)
            signal = int(o.id.rstrip("qrl"))
            self.ways.setdefault(signal, {})[o.exit] = round(net / o.risk, 4)
            self.combos.close(o.id, net, o.risk)
            line = self.log.get(signal)
            if line is not None:
                line[-1][o.exit] = round(net, 2)
                if o.exit == "plain" and not line[2] and len(line[-2]) >= 3:
                    self.deeps.append([signal, o.market, round(o.ts), round(now), round(o.risk, 2), round(o.paid, 2), round(net, 2), str(ist(o.ts).date()), line[1], line[-2], POOL[o.group]])
        for o in self.own.values():
            q = self.quotes.get(o.contract.key)
            if q and q.bids and now - q.ts < 120:
                o.last = q.bid

    def _sell(self, now: float, ends: list[tuple[Account, Position]]) -> None:
        for a, p in ends:
            got, m = selling(p, self.quotes.get(p.contract.key), now), self.markets.get(p.market)
            if got is None:
                continue
            self.trades.append(a.sell(p, got, m.price if m else p.spot, now, p.closing))
        for _, p in self._open():
            q = self.quotes.get(p.contract.key)
            if q and q.bids and now - q.ts < 120:
                p.last = q.bid

    def _quote(self, ask: dict[str, tuple[Contract, str]]) -> None:
        by: dict[int, tuple[object, list[Contract]]] = {}
        for c, market in ask.values():
            s = self.of.get(market)
            if s is not None:
                by.setdefault(id(s), (s, []))[1].append(c)
        for s, x in by.values():
            try:
                self.quotes |= s.quotes(x)
            except Exception as e:  # noqa: BLE001 no answer: the old quotes stay, and after two minutes they are too old to trade on
                self._wrong("option prices", e)

    # -- buying ---------------------------------------------------------------------------------------------------
    def _contracts(self, now: float, signals: list[tuple[Followed, Signal]]) -> dict[tuple[str, int], list[Contract]]:
        cs: dict[tuple[str, int], list[Contract]] = {}
        for f, s in sorted(signals, key=lambda x: (x[0].rule in WATCHED, -x[1].minutes)):              # the longest trade decides which end dates leave enough time
            if (f.market, f.side) not in cs:
                try:
                    cs[f.market, f.side] = self.of[f.market].contracts(f.market, f.side, self.markets[f.market].price, s.minutes, now)
                except Exception as e:  # noqa: BLE001
                    self._wrong("option list", e)
                    cs[f.market, f.side] = []
        return cs

    def _buy(self, now: float, signals: list[tuple[Followed, Signal]], cs: dict[tuple[str, int], list[Contract]]) -> None:
        rows = {k: [(c, q) for c in x if (q := self.quotes.get(c.key)) and self.clock() - q.ts < 30] for k, x in cs.items()}

        def pick(f: Followed, cash: float, risk: float) -> Choice | str:
            return choose(f.group, rows[f.market, f.side], self.markets[f.market].price, f.side, f.stop, f.target, max(1.0, (f.until - now) / 60), now, cash, risk)

        def buy(a: Account, f: Followed, s: Signal, got: Choice, guess: float | None = None) -> None:
            a.buy(opened(self.next, a.who, a.pool, f.rule, f.market, f.group, f.side, got, self.markets[f.market].price, f.stop, f.target, max(1.0, (f.until - now) / 60), now, s.why, f.id, guess))
            a.open[-1].lock = RULES[f.rule].lock and a.who not in MODELS
            self.next += 1

        # every signal gets its own trades with the full ₹2,500 of planned loss, one for each way out. All forms and combinations share them
        for f, s in signals:
            got = pick(f, CAPITAL, RISK)
            if isinstance(got, str):
                continue
            old, share = self.points.get(f.market), got.points / self.markets[f.market].price
            if f.rule not in WATCHED:
                self.points[f.market] = share if old is None else old + (share - old) * 0.3
            c, price, fee = got.contract, self.markets[f.market].price, charge(got.contract, got.pay, got.lots, self.markets[f.market].price, True)
            paid, sure, real = got.pay * c.worth * got.lots + fee, confirmed(f.x), not RULES[f.rule].control
            self.log[f.id] = [f.id, f.rule, f.speed, sure, f.market, f.side, c.symbol, got.lots, round(now), got.pay, round(got.loss, 2), f.out, f.lead, f.mates, {}]
            dear = got.points > DEAR * f.stop                 # still followed to its end, so that it can be checked whether this is right
            for x in EXITS if real else EXITS[:1]:
                o = Own(own_id(f.id, x), x, f.market, f.group, f.side, c, got.lots, got.pay, paid, fee, got.loss, price, price - f.side * f.stop, price + f.side * (QUICK * f.stop if x == "quick" else f.target),
                        f.stop if x == "run" else 0.0, f.until, now, last=got.pay, lock=x == "lock" or (x == "plain" and RULES[f.rule].lock))
                self.own[o.id] = o
                if real and not dear:
                    keys = forms(f.rule, f.speed, x, sure)
                    if x == "plain" and f.mates and not f.speed:
                        keys += names(f.rule, f.mates)
                    self.combos.buy(o.id, POOL[f.group], keys, f.market, o.risk, o.paid)
        # each strategy: its own signals, the one with the smallest costs first
        want: dict[tuple[str, str], list[tuple[Followed, Signal]]] = {}
        for f, s in sorted((x for x in signals if not x[0].speed), key=lambda x: (round(x[0].points / x[0].stop, 4), -x[0].x[4], x[0].market)):
            a = self.accounts[f.rule, POOL[f.group]]
            no = a.why_not(f.market)
            if no:
                self.said[no] += 1
            else:
                want.setdefault((f.rule, POOL[f.group]), []).append((f, s))
        jobs = [(a, f, s, None) for a, x in want.items() for f, s in x[:3]]
        jobs += [((who, "all"), f, s, g) for who in CHOOSERS for f, s, g in self._choose(now, signals, who)]
        for who, f, s, guess in jobs:
            a = self.accounts[who]
            if a.why_not(f.market):
                continue
            brain = self.brains.get(a.who, self.model)
            got = pick(f, a.cash, a.room() if guess is None or brain.ready else a.room() / 2)
            if not isinstance(got, str) and a.who != MODEL and got.points > (most := TASTE[a.who].dear if a.who in TASTE else DEAR) * f.stop:
                got = f"the costs would eat more than {most:.0%} of the stop"
            if isinstance(got, str):
                self.said[got] += 1
            else:
                buy(a, f, s, got, guess)
                if a.who == MODEL and self.model.ready:
                    p = a.open[-1]
                    p.exit = self.model.way_out(f.rule)
                    p.far = f.stop if p.exit == "run" else 0.0
                    p.target = p.spot + p.side * QUICK * f.stop if p.exit == "quick" else p.target

    def _choose(self, now: float, signals: list[tuple[Followed, Signal]], who: str) -> list[tuple[Followed, Signal, float | None]]:
        """A model's own pick. Until it has learned enough it follows only what several strategies say at the same time, with half the risk.
        The model of one kind of market sees only signals of its own markets, with small costs and the candles that suit them."""
        a, out, pool = self.accounts[who, "all"], [], OWN.get(who) or EXTRA.get(who)
        brain, new, like = self.brains.get(who, self.model), pool is not None, TASTE.get(who)
        for f, s in signals:
            if RULES[f.rule].control or f.rule in WATCHED or a.why_not(f.market) or (new and (POOL[f.group] != pool or f.speed not in like.candles or f.points > like.dear * f.stop or (like.ideas is not None and f.rule not in like.ideas) or (like.trend and f.x[1] <= 0))):
                continue
            if new and like.outside:
                if POOL[f.group] == "india" and f.out > 0 and f.lead > 0:
                    out.append((f, s, -f.points / f.stop))      # the cheapest first
                continue
            if brain.ready:
                e = brain.score(f.rule, f.group, f.x, f.mates)
                if e >= BAR:
                    out.append((f, s, e))
            else:
                if len(f.mates) >= (like.mates if new else 1) and (new or not f.speed) and f.points / f.stop < 0.35:
                    out.append((f, s, 0.0))
        best: dict[str, tuple[Followed, Signal, float]] = {}
        for x in sorted(out, key=lambda x: (-round(x[2], 6), x[0].id)):
            best.setdefault(x[0].market, x)
        return [(f, s, None) if new and like.outside else (f, s, e) for f, s, e in list(best.values())[:3]]

    # -- the end of a day --------------------------------------------------------------------------------------------
    def end_day(self) -> dict:
        """Results of the day; then the model learns from them. Where an account really held the option, its result counts, not the estimate."""
        money: dict[str, float] = {}
        by: dict[str, dict[str, float]] = {p: {} for p in POOLS}
        for t in self.trades:
            if t.who not in MODELS:
                for box in (money, by[POOL[t.group]]):
                    box[t.who] = box.get(t.who, 0.0) + t.net
        rows = [dict(rule=f.rule, group=f.group, side=f.side, ts=f.ts, x=f.x, mates=f.mates, speed=f.speed, ways=self.ways.get(f.id), r=max(-1.5, min(3.0, self.ways.get(f.id, {}).get("plain", f.r)))) for f in self.finished]
        for f, r in ((f, r) for f, r in zip(self.finished, rows) if not f.speed):
            for box in (self.total.setdefault(f.rule, [0, 0.0, 0]), self.table.setdefault(f.rule, {}).setdefault(f"{f.group}: {f.say}", [0, 0.0, 0])):
                box[0], box[1], box[2] = box[0] + 1, box[1] + r["r"], box[2] + int(r["r"] > 0)
            self.count(f.market, f.group, f.rule, [1, r["r"], int(r["r"] > 0), 0, 0, 0.0, 0.0])
        for t in self.trades:
            if t.who not in MODELS:
                self.count(t.market, t.group, t.who, [0, 0.0, 0, 1, int(t.net > 0), t.net, t.costs])
        before = dict(self.model.weight)
        known = [r for r in rows if r["rule"] not in WATCHED]
        self.model.learn(known, {k: v for k, v in money.items() if k not in WATCHED})
        markets = {}
        for who, pool in OWN.items():
            old = dict(self.brains[who].weight)
            mine, theirs = [r for r in rows if POOL[r["group"]] == pool], [t for t in self.trades if t.who not in MODELS and POOL[t.group] == pool]
            self.brains[who].learn([r for r in known if POOL[r["group"]] == pool], {k: v for k, v in by[pool].items() if k not in WATCHED})
            own = [t for t in self.trades if t.who == who]
            markets[pool] = dict(signals=len(mine), trades=len(theirs), won=sum(t.net > 0 for t in theirs), money={k: round(v, 2) for k, v in by[pool].items()}, model=round(sum(t.net for t in own), 2), model_trades=len(own),
                                 value=round(self.accounts[who, "all"].value, 2), before={k: round(v, 3) for k, v in old.items()}, weight={k: round(v, 3) for k, v in self.brains[who].weight.items()})
        mine = [t for t in self.trades if t.who == MODEL]
        line = dict(day=str(self.day), signals=len(rows), trades=sum(t.who not in MODELS for t in self.trades), markets=markets, money={k: round(v, 2) for k, v in money.items()}, model=round(sum(t.net for t in mine), 2), model_trades=len(mine),
                    value=round(self.accounts[MODEL, "all"].value, 2), weight={k: round(v, 3) for k, v in self.model.weight.items()}, before={k: round(v, 3) for k, v in before.items()})
        self.history.append(line)
        return line

    def count(self, market: str, group: str, rule: str, more: list[float]) -> None:
        box = self.per.setdefault("stocks" if group == "stock" else market, {}).setdefault(rule, [0, 0.0, 0, 0, 0, 0.0, 0.0])
        for i, v in enumerate(more):
            box[i] += v

    def so_far(self) -> dict[str, dict[str, list[float]]]:
        """The same as `per`, with the trades of today."""
        out = {m: {k: list(v) for k, v in x.items()} for m, x in self.per.items()}
        for t in self.trades:
            if t.who not in MODELS:
                box = out.setdefault("stocks" if t.group == "stock" else t.market, {}).setdefault(t.who, [0, 0.0, 0, 0, 0, 0.0, 0.0])
                box[3], box[4], box[5], box[6] = box[3] + 1, box[4] + int(t.net > 0), box[5] + t.net, box[6] + t.costs
        return out

    def new_day(self, now: float) -> None:
        self.combos.new_day(self.day)
        self.day = ist(now).date()
        left = {f.id for f in self.following}
        left |= {int(k.rstrip("qrl")) for k in self.own}
        self.ways = {k: v for k, v in self.ways.items() if k in left}
        self.log = {k: v for k, v in self.log.items() if k in left}
        self.deeps = []
        self.quotes = {k: q for k, q in self.quotes.items() if now - q.ts < 3600}
        self.trades, self.finished, self.said = [], [], Counter()
        for a in self.accounts.values():
            a.day = 0.0
        self.fired = {k: v for k, v in self.fired.items() if now - v[-1] < 2 * 86400}
        self.setup.why = Counter()

    # -- remembering ------------------------------------------------------------------------------------------------
    def pack(self) -> dict:
        return dict(version=5, day=str(self.day), began=self.began, next=self.next, accounts=[pack(a) for a in self.accounts.values()], model=self.model.pack(), brains={k: m.pack() for k, m in self.brains.items()}, per=self.per, own=[asdict(o) for o in self.own.values()], combos=self.combos.pack(), ways=[[k, v] for k, v in self.ways.items()],
                    log=list(self.log.values()), deeps=self.deeps,
                    following=[asdict(f) for f in self.following], finished=[asdict(f) for f in self.finished], trades=[asdict(t) for t in self.trades], points=self.points,
                    fired=[[*k, v] for k, v in self.fired.items()], history=self.history, table=self.table, total=self.total, said=dict(self.said), begun=self.begun, maps=self.maps, setup=self.setup.pack())

    def unpack(self, d: dict) -> None:
        self.day, self.began, self.next = date.fromisoformat(d["day"]), d["began"], d["next"]
        for x in d["accounts"]:
            a = unpack(x)
            if (a.who, a.pool) in self.accounts:
                self.accounts[a.who, a.pool] = a
        self.model = Model.unpack(d["model"])
        self.brains |= {k: Model.unpack(x) for k, x in d.get("brains", {}).items() if k in self.brains}
        self.per = d.get("per", {})
        if d["version"] > 1:
            self.combos = Combos.unpack(d["combos"])
        if d["version"] == 2:                                # until 29 December 2026, 10 PM: one way out for each signal
            self.ways = {k: {"plain": v} for k, v in d["real"]}
            for p in unpack(d["each"]).open:
                self.own[str(p.signal)] = Own(str(p.signal), "plain", p.market, p.group, p.side, p.contract, p.lots, p.pay, p.paid + p.fee, p.fee, p.risk, p.spot, p.stop, p.target, 0.0, p.until, p.ts, p.closing, p.since, p.last)
        elif d["version"] > 2:
            self.own = {o["id"]: Own(**{**o, "contract": Contract(**o["contract"])}) for o in d["own"]}
            self.ways, self.log, self.deeps = dict(d["ways"]), {x[0]: x for x in d["log"]}, d["deeps"]
        self.following, self.finished = ([Followed(**{**f, "x": f["x"] + [0.0] * (len(FACTS) - len(f["x"]))}) for f in d[k]] for k in ("following", "finished"))
        for f in (*self.finished, *self.following):          # who spoke in the last minutes is known again after a restart
            if self.clock() - f.ts <= WINDOW and not f.speed:
                self.recent.setdefault(f.market, deque(maxlen=400)).append((f.ts, f.side, f.rule))
        self.trades, self.points = [Trade(**t) for t in d["trades"]], d["points"]
        self.fired = {(a, b): v for a, b, v in d["fired"]}
        self.history, self.table, self.total, self.said = d["history"], d["table"], d["total"], Counter(d["said"])
        self.begun = d.get("begun", {})
        self.maps = d.get("maps", {})
        self.setup.unpack(d.get("setup", {}))
