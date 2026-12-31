"""Combinations of two to six strategies (four to six are counted in deep.py) and the strategies in all their forms, each with its own paper money: ₹50,000 for each kind of market (NIFTY and stocks, commodities, crypto).

A combination gives a signal when all its strategies want the same side of the same market within 15 minutes. The last one to speak gives the entry,
the stop and the target. The trade is a real option of that moment, bought at the asking price and sold at the bid, with all charges.

There are millions of combinations. Some of them will look wonderful by luck alone, so two things are written down before the first of them trades:
- A result counts as more than luck only if it is further from zero than the best of so many worthless combinations would be (`hurdle`).
- On the evening of 12 January the best ten of each kind of market are named. From then on they are counted anew, on days that had no part in choosing them."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from math import log, sqrt

from .accounts import CAPITAL, DAY_LOSS, OPEN, POOLS, TOGETHER

WINDOW = 900.0                # seconds within which all must have spoken
NAMED = date(2027, 1, 12)
NAMES = 10                    # so many strategies and so many combinations for each kind of market
LEAST = 20                    # trades before a combination is looked at


@dataclass(slots=True)
class Purse:
    """A small account. The trades themselves are kept once for all combinations."""
    done: float = 0.0
    trades: int = 0
    won: int = 0
    r: float = 0.0            # sum of the results in units of the planned loss, and of their squares
    rr: float = 0.0
    day: float = 0.0
    open: list[list] = field(default_factory=list)          # [signal, market, planned loss, paid]

    def may(self, market: str, risk: float, paid: float) -> bool:
        held = sum(x[2] for x in self.open)
        return (len(self.open) < OPEN and all(x[1] != market for x in self.open) and held + risk <= TOGETHER and risk <= DAY_LOSS + min(self.day, 0.0)
                and paid <= CAPITAL + self.done - sum(x[3] for x in self.open))

    def close(self, signal: int, net: float, r: float) -> None:
        self.open = [x for x in self.open if x[0] != signal]
        self.done, self.day, self.trades, self.won, self.r, self.rr = self.done + net, self.day + net, self.trades + 1, self.won + int(net > 0), self.r + r, self.rr + r * r

    @property
    def mean(self) -> float:
        return self.r / self.trades if self.trades else 0.0

    @property
    def sure(self) -> float:
        """How many of its own standard errors the average lies above zero."""
        if self.trades < 2:
            return 0.0
        sd = sqrt(max((self.rr - self.r ** 2 / self.trades) / (self.trades - 1), 1e-6))
        return self.mean / max(sd, 0.3) * sqrt(self.trades)


def names(rule: str, mates: list[str]) -> list[str]:
    """All pairs and triples that this signal completes."""
    return ["+".join(sorted((rule, *x))) for n in (1, 2) for x in combinations(sorted(mates), n)]


def hurdle(n: int) -> float:
    """What the luckiest of n worthless combinations reaches in `sure`, roughly."""
    return max(2.0, sqrt(2 * log(max(n, 2))))


class Combos:
    """All small accounts: pairs and triples of ideas ("a+b"), and the strategies in all their forms ("a~fast~quick")."""

    def __init__(self) -> None:
        self.purses: dict[str, Purse] = {}                 # "india|a+b"
        self.holders: dict[str, list[str]] = {}             # trade -> purses that hold it
        self.deep: dict[str, list[float]] = {}               # four to six together: result, trades, won, sum of r, sum of squares
        self.seen: dict[str, int] = {}                       # how many of each size have traded often enough to be counted
        self.full = True
        self.today: dict[str, list[float]] = {}             # result and trades of today
        self.named: dict[str, list[float]] = {}             # those of 12 January: result, trades, won, sum of r, sum of squares at that moment

    def buy(self, trade: str, pool: str, keys: list[str], market: str, risk: float, paid: float) -> int:
        got = []
        for k in keys:
            k = f"{pool}|{k}"
            p = self.purses.get(k)
            if p is None:
                p = self.purses[k] = Purse()
            if p.may(market, risk, paid):
                p.open.append([trade, market, round(risk, 2), round(paid, 2)])
                got.append(k)
        if got:
            self.holders[trade] = got
        return len(got)

    def close(self, trade: str, net: float, risk: float) -> None:
        for k in self.holders.pop(trade, ()):
            self.purses[k].close(trade, net, net / risk)
            t = self.today.setdefault(k, [0.0, 0])
            t[0], t[1] = t[0] + net, t[1] + 1

    def new_day(self, day: date) -> None:
        """`day` is the day that ends now."""
        if day >= NAMED and not self.named:
            for pool in POOLS:
                for kind in ("form", "combination"):
                    self.named |= {k: [p.done, p.trades, p.won, p.r, p.rr] for k, p in self.best(NAMES, kind, pool=pool)}
        for p in self.purses.values():
            p.day = 0.0
        self.today = {}

    def every(self, kind: str | int = "", pool: str = ""):
        """All results, or those of one kind of market: of one size of combination (2 to 6), of the "form"s of single strategies, of every "combination", or all."""
        for k, p in self.purses.items():
            if pool and not k.startswith(pool + "|"):
                continue
            size = k.count("+") + 1
            if not kind or kind == size > 1 or (kind == "form" and size == 1) or (kind == "combination" and size > 1):
                yield k, p
        for k, x in self.deep.items():
            if (not pool or k.startswith(pool + "|")) and (not kind or kind == "combination" or kind == k.count("+") + 1):
                yield k, Purse(*x)

    def best(self, n: int, kind: str | int = "", least: int = LEAST, pool: str = "") -> list[tuple[str, Purse]]:
        x = [(k, p) for k, p in self.every(kind, pool) if p.trades >= least]
        return sorted(x, key=lambda kp: (-round(kp[1].sure, 6), kp[0]))[:n]

    def count(self, kind: str | int = "", least: int = 1, pool: str = "") -> int:
        return sum(p.trades >= least for _, p in self.every(kind, pool))

    def since(self, k: str) -> Purse:
        """The result of a named one after it was named."""
        p, x = self.purses.get(k) or Purse(*self.deep.get(k, self.named[k])), self.named[k]
        return Purse(p.done - x[0], p.trades - int(x[1]), p.won - int(x[2]), p.r - x[3], p.rr - x[4])

    def pack(self) -> dict:
        return dict(purses={k: [round(p.done, 2), p.trades, p.won, round(p.r, 4), round(p.rr, 4), round(p.day, 2), p.open] for k, p in self.purses.items()}, today=self.today, named=self.named, deep=self.deep, seen=self.seen, full=self.full)

    @classmethod
    def unpack(cls, d: dict) -> "Combos":
        c = cls()
        c.purses = {k: Purse(*v) for k, v in d["purses"].items()}
        c.deep, c.seen, c.full = d.get("deep", {}), d.get("seen", {}), d.get("full", True)
        for k, p in c.purses.items():
            for x in p.open:
                x[0] = str(x[0])
                c.holders.setdefault(x[0], []).append(k)
        c.today, c.named = d["today"], d["named"]
        return c
