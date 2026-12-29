"""One step every few seconds: read the prices once, ask every strategy, buy and sell on paper, and let the model choose for its own account."""
from __future__ import annotations

import logging
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date

import numpy as np

from .accounts import MODEL, POOL, Account, Position, Trade, opened, pack, selling, unpack
from .clock import close_all, is_open, ist, may_enter
from .market import Bar, Market
from .model import BAR, Model, label, situation
from .options import Contract, Quote, choose
from .strategies import RULES, Around, Signal

log = logging.getLogger("league")
# What a trade costs there and back, in points of the market and as a share of its price, until the first real quotes of that market are known.
COSTS = {"index": 0.0003, "stock": 0.0014, "mcx": 0.0010, "crypto": 0.0008}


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


class Engine:
    def __init__(self, clock: Callable[[], float]):
        self.clock = clock
        self.markets: dict[str, Market] = {}
        self.of: dict[str, object] = {}                      # market -> its source
        self.accounts = {(k, p): Account(k, p) for k, r in RULES.items() for p in ("india", "world") if any(POOL[g] == p for g in r.groups)}
        self.accounts[MODEL, "all"] = Account(MODEL, "all")
        self.model = Model()
        self.following: list[Followed] = []
        self.finished: list[Followed] = []                   # of today
        self.trades: list[Trade] = []                        # of today; older ones are in the files of their day
        self.points: dict[str, float] = {}                   # costs seen lately, as a share of the price
        self.fired: dict[tuple[str, str], list[float]] = {}
        self.recent: deque[tuple[float, str, int, str]] = deque(maxlen=4000)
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

    # -- markets ------------------------------------------------------------------------------------------
    def add(self, source, key: str, group: str, name: str, history: list[Bar]) -> None:
        m = Market(key, group, name)
        for b in history:
            m.minute(b)
        if history:
            m.ts = history[-1].t + 60
        self.markets[key], self.of[key] = m, source

    def around(self, m: Market) -> Around:
        lead = self.markets.get("NIFTY" if m.group == "stock" else "BTC") if m.group in ("stock", "crypto") else None
        return Around(lead if lead is not None and lead.day is not None else None, self.breadth)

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

    # -- one step --------------------------------------------------------------------------------------------
    def step(self, now: float, got: dict[str, dict]) -> None:
        self.update(now, got)
        fresh = [self.markets[k] for k in got if k in self.markets]
        self._follow(now)
        self._sell(now)
        signals = [x for m in fresh if m.ready and may_enter(m.group, now) for x in self._ask(m, now)]
        if signals:
            self._buy(now, signals)

    def _ask(self, m: Market, now: float) -> list[tuple[Followed, Signal]]:
        out, a = [], self.around(m)
        for k, r in RULES.items():
            if m.group not in r.groups or self.errors[k] > 50:
                continue
            had = self.fired.get((k, m.key), ())
            if had and (now - had[-1] < r.rest * 60 or sum(t >= m.day.open_at for t in had) >= r.a_day):
                continue
            try:
                s = r.look(m, a)
                if s is None:
                    continue
                points = self.points.get(m.key, COSTS[m.group]) * m.price
                x = situation(m, s.side, a, s.stop, points)
            except Exception as e:  # noqa: BLE001 a fault in one strategy must not stop the others
                self._wrong(k, e)
                continue
            self.fired[k, m.key] = [*had, now][-8:]
            end = close_all(m.group, now)
            until = min(now + s.minutes * 60, end) if end else now + s.minutes * 60
            f = Followed(self.next, k, m.key, m.group, s.side, now, m.price, s.stop, s.target, until, points, x, label(x))
            self.next += 1
            self.following.append(f)
            self.recent.append((now, m.key, s.side, k))
            out.append((f, s))
        return out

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

    def _sell(self, now: float) -> None:
        held = self._open()
        if not held:
            return
        self._refresh([p for _, p in held], now, 4.5)
        for _, p in held:
            m, q = self.markets.get(p.market), self.quotes.get(p.contract.key)
            if q and q.bids and now - q.ts < 120:
                p.last = q.bid
            if not p.closing:
                end, seen = close_all(p.group, now), m is not None and now - m.ts < 300
                if seen and p.side * (m.price - p.stop) <= 0:
                    p.closing = "stop"
                elif seen and p.side * (m.price - p.target) >= 0:
                    p.closing = "target"
                elif now >= p.until or now >= p.contract.expiry - 5400:
                    p.closing = "time is up"
                elif end and (now >= end or p.ts < end - 86400):
                    p.closing = "end of the day"
                if p.closing:
                    p.since = now
        ends = [(a, p) for a, p in held if p.closing]
        self._refresh([p for _, p in ends], now, 1.0)        # the price after the decision counts, not the one before
        for a, p in ends:
            got, m = selling(p, self.quotes.get(p.contract.key), now), self.markets.get(p.market)
            if got is not None:
                self.trades.append(a.sell(p, got, m.price if m else p.spot, now, p.closing))

    def _refresh(self, ps: list[Position], now: float, old: float) -> None:
        ps = [p for p in ps if is_open(p.group, now) and not ((q := self.quotes.get(p.contract.key)) and now - q.ts < old)]
        self._quote([p.contract for p in ps], {p.contract.key: p.market for p in ps})

    def _quote(self, cs: list[Contract], market: dict[str, str]) -> None:
        by: dict[int, tuple[object, dict[str, Contract]]] = {}
        for c in cs:
            s = self.of.get(market[c.key])
            if s is not None:
                by.setdefault(id(s), (s, {}))[1][c.key] = c
        for s, x in by.values():
            try:
                self.quotes |= s.quotes(list(x.values()))
            except Exception as e:  # noqa: BLE001 no answer: the old quotes stay, and after two minutes they are too old to trade on
                self._wrong("option prices", e)

    # -- buying ---------------------------------------------------------------------------------------------------
    def _buy(self, now: float, signals: list[tuple[Followed, Signal]]) -> None:
        # each strategy: its own signals, the one with the smallest costs first
        want: dict[tuple[str, str], list[tuple[Followed, Signal]]] = {}
        for f, s in sorted(signals, key=lambda x: (round(x[0].points / x[0].stop, 4), -x[0].x[4], x[0].market)):
            a = self.accounts[f.rule, POOL[f.group]]
            no = a.why_not(f.market)
            if no:
                self.said[no] += 1
            else:
                want.setdefault((f.rule, POOL[f.group]), []).append((f, s))
        jobs = [(a, f, s, None) for a, x in want.items() for f, s in x[:3]]
        jobs += [((MODEL, "all"), f, s, g) for f, s, g in self._choose(now, signals)]
        if not jobs:
            return
        cs: dict[tuple[str, int], list[Contract]] = {}
        for _, f, s, _ in jobs:
            if (f.market, f.side) not in cs:
                try:
                    cs[f.market, f.side] = self.of[f.market].contracts(f.market, f.side, self.markets[f.market].price, s.minutes, now)
                except Exception as e:  # noqa: BLE001
                    self._wrong("option list", e)
                    cs[f.market, f.side] = []
        self._quote([c for x in cs.values() for c in x], {c.key: k for (k, _), x in cs.items() for c in x})
        for who, f, s, guess in jobs:
            a, m = self.accounts[who], self.markets[f.market]
            if a.why_not(f.market):
                continue
            rows = [(c, q) for c in cs[f.market, f.side] if (q := self.quotes.get(c.key)) and self.clock() - q.ts < 30]
            minutes = max(1.0, (f.until - now) / 60)
            risk = a.room() if guess is None or self.model.ready else a.room() / 2
            got = choose(f.group, rows, m.price, f.side, f.stop, f.target, minutes, now, a.cash, risk)
            if isinstance(got, str):
                self.said[got] += 1
                continue
            old, share = self.points.get(f.market), got.points / m.price
            self.points[f.market] = share if old is None else old + (share - old) * 0.3
            a.buy(opened(self.next, a.who, a.pool, f.rule, f.market, f.group, f.side, got, m.price, f.stop, f.target, minutes, now, s.why, f.id, guess))
            self.next += 1

    def _choose(self, now: float, signals: list[tuple[Followed, Signal]]) -> list[tuple[Followed, Signal, float]]:
        """The model's own pick. Until it has learned enough it follows only what several strategies say at the same time, with half the risk."""
        a, out = self.accounts[MODEL, "all"], []
        for f, s in signals:
            if RULES[f.rule].control or a.why_not(f.market):
                continue
            if self.model.ready:
                e = self.model.score(f.rule, f.group, f.x)
                if e >= BAR:
                    out.append((f, s, e))
            else:
                others = {k for t, mk, side, k in self.recent if mk == f.market and side == f.side and now - t < 900 and not RULES[k].control}
                if len(others) >= 2 and f.points / f.stop < 0.35:
                    out.append((f, s, 0.0))
        best: dict[str, tuple[Followed, Signal, float]] = {}
        for x in sorted(out, key=lambda x: (-round(x[2], 6), x[0].id)):
            best.setdefault(x[0].market, x)
        return list(best.values())[:3]

    # -- the end of a day --------------------------------------------------------------------------------------------
    def end_day(self) -> dict:
        """Results of the day; then the model learns from them. Where an account really held the option, its result counts, not the estimate."""
        real: dict[int, list[float]] = {}
        money: dict[str, float] = {}
        for t in self.trades:
            if t.who != MODEL:
                real.setdefault(t.signal, []).append(max(-1.5, min(3.0, t.r)))
                money[t.who] = money.get(t.who, 0.0) + t.net
        rows = [dict(rule=f.rule, group=f.group, side=f.side, ts=f.ts, x=f.x, r=float(np.mean(real[f.id])) if f.id in real else f.r) for f in self.finished]
        for f, r in zip(self.finished, rows):
            for box in (self.total.setdefault(f.rule, [0, 0.0, 0]), self.table.setdefault(f.rule, {}).setdefault(f"{f.group}: {f.say}", [0, 0.0, 0])):
                box[0], box[1], box[2] = box[0] + 1, box[1] + r["r"], box[2] + int(r["r"] > 0)
        before = dict(self.model.weight)
        self.model.learn(rows, money)
        mine = [t for t in self.trades if t.who == MODEL]
        line = dict(day=str(self.day), signals=len(rows), trades=len(self.trades) - len(mine), money={k: round(v, 2) for k, v in money.items()}, model=round(sum(t.net for t in mine), 2), model_trades=len(mine),
                    value=round(self.accounts[MODEL, "all"].value, 2), weight={k: round(v, 3) for k, v in self.model.weight.items()}, before={k: round(v, 3) for k, v in before.items()})
        self.history.append(line)
        return line

    def new_day(self, now: float) -> None:
        self.day = ist(now).date()
        self.trades, self.finished, self.said = [], [], Counter()
        for a in self.accounts.values():
            a.day = 0.0
        self.fired = {k: v for k, v in self.fired.items() if now - v[-1] < 2 * 86400}

    # -- remembering ------------------------------------------------------------------------------------------------
    def pack(self) -> dict:
        return dict(version=1, day=str(self.day), began=self.began, next=self.next, accounts=[pack(a) for a in self.accounts.values()], model=self.model.pack(),
                    following=[asdict(f) for f in self.following], finished=[asdict(f) for f in self.finished], trades=[asdict(t) for t in self.trades], points=self.points,
                    fired=[[*k, v] for k, v in self.fired.items()], history=self.history, table=self.table, total=self.total, said=dict(self.said))

    def unpack(self, d: dict) -> None:
        self.day, self.began, self.next = date.fromisoformat(d["day"]), d["began"], d["next"]
        for x in d["accounts"]:
            a = unpack(x)
            if (a.who, a.pool) in self.accounts:
                self.accounts[a.who, a.pool] = a
        self.model = Model.unpack(d["model"])
        self.following, self.finished = [Followed(**f) for f in d["following"]], [Followed(**f) for f in d["finished"]]
        self.trades, self.points = [Trade(**t) for t in d["trades"]], d["points"]
        self.fired = {(a, b): v for a, b, v in d["fired"]}
        self.history, self.table, self.total, self.said = d["history"], d["table"], d["total"], Counter(d["said"])
