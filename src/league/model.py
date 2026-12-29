"""The learning model. During the day its weights stand still. After each day it learns from the results of all strategies and changes them.

It is reinforcement learning in its plainest form: the reward is the result of every signal after costs, in units of the money at risk. Because all
strategies run side by side, it sees what each of them would have earned in each situation, also where it did not follow them itself.

1. A table of expectations: which strategy earns how much in which situation (ridge regression, solved exactly).
2. A weight for each strategy, which rises after a day with profit and falls after a day with loss.

Same results in, same weights out. There is no chance in it."""
from __future__ import annotations

from collections import Counter

import numpy as np

from .market import Market
from .strategies import RULES, Around, trend

GROUPS = ("index", "stock", "mcx", "crypto")
FACTS = ("with 15m trend", "with 1h trend", "straight", "lively", "volume", "order book", "order flow", "open interest", "news", "above average price", "market with it", "early", "late", "costs")
OWN = ("with 15m trend", "straight", "lively", "volume", "order book", "open interest")       # facts that each strategy may weigh in its own way
KEYS = [k for k, r in RULES.items() if not r.control]
SIZE = 1 + len(GROUPS) + len(FACTS) + len(KEYS) * (1 + len(OWN))
PRIOR = 12.0                  # as if so many results of zero had been seen before the first one
FORGET = 0.97                 # yesterday counts a little more than the day before
LEARNED = 600                 # finished signals before it trades on its own judgement
CAREFUL = 0.6                 # how much a doubtful expectation is lowered
BAR = 0.08                    # it follows a signal only if it expects at least this much of the risk after costs


def clip(x: float, a: float = -1.0, b: float = 1.0) -> float:
    return float(min(max(x, a), b))


def situation(m: Market, side: int, a: Around, stop: float, points: float) -> list[float]:
    """The facts of this moment as numbers between -1 and 1, seen from the side of the trade."""
    lively = m.f5.now.atr / max(np.mean([b.range for b in list(m.f5.bars)[-200:]]), 1e-9)
    d, moved = m.oi_change(30), m.moved(30)
    gone = m.since_open / 60
    return [round(clip(x), 3) for x in (
        side * trend(m), side * trend(m, "f60"), 2 * side * m.straight(60), lively - 1, (m.rvol - 1) / 2, side * m.book_mean(120), 2 * side * m.flow(10),
        np.sign(moved) * side * 50 * d, side * m.mood(60), side * (m.price - m.vwap) / (3 * m.atr), side * a.breadth, gone < 1.5, 4 <= gone <= 6.5 if m.group in ("index", "stock") else 0.0,
        points / stop)]


def label(x: list[float]) -> str:
    """The situation in words, for the report."""
    t, line, live, vol = x[0], x[2], x[3], x[4]
    way = "with the trend" if t > 0 else "against the trend" if t < 0 else "no trend"
    return f"{way}, {'clean' if abs(line) > 0.4 else 'choppy'}, {'lively' if live > 0.25 else 'quiet' if live < -0.15 else 'normal'}, {'high' if vol > 0.25 else 'low' if vol < -0.2 else 'usual'} volume"


def features(rule: str, group: str, x: list[float]) -> np.ndarray:
    f = np.zeros(SIZE)
    f[0] = 1
    f[1 + GROUPS.index(group)] = 1
    i = 1 + len(GROUPS)
    f[i:i + len(FACTS)] = x
    if rule in KEYS:
        i += len(FACTS) + KEYS.index(rule) * (1 + len(OWN))
        f[i] = 1
        f[i + 1:i + 1 + len(OWN)] = [x[FACTS.index(k)] for k in OWN]
    return f


class Model:
    def __init__(self) -> None:
        self.a = np.eye(SIZE) * PRIOR
        self.b = np.zeros(SIZE)
        self.seen = 0
        self.days = 0
        self.weight = {k: 1.0 for k in KEYS}
        self._solve()

    def _solve(self) -> None:
        self.inverse = np.linalg.inv(self.a)
        self.w = self.inverse @ self.b

    @property
    def ready(self) -> bool:
        return self.seen >= LEARNED

    def expect(self, rule: str, group: str, x: list[float]) -> tuple[float, float]:
        """What this signal should earn on average, in units of the risk, and how unsure that is."""
        f = features(rule, group, x)
        return float(f @ self.w), float(np.sqrt(max(f @ self.inverse @ f, 0.0)))

    def score(self, rule: str, group: str, x: list[float]) -> float:
        """Expectation, a little lowered where little is known, times the strategy's weight if it is a gain."""
        e, unsure = self.expect(rule, group, x)
        s = e - CAREFUL * unsure
        return s * clip(self.weight[rule], 0.3, 2.0) if s > 0 else s

    def learn(self, results: list[dict], money: dict[str, float]) -> None:
        """Once after each day. `results` are finished signals (rule, group, side, ts, x, r); `money` is the day's result of each strategy in rupees."""
        rows = [r for r in results if r["rule"] in self.weight]
        self.a = PRIOR * np.eye(SIZE) + FORGET * (self.a - PRIOR * np.eye(SIZE))
        self.b *= FORGET
        crowd = Counter((r["rule"], r["group"], r["side"], int(r["ts"] // 1800)) for r in rows)      # many stocks at once are one event, not many
        for r in rows:
            f = features(r["rule"], r["group"], r["x"])
            w = crowd[r["rule"], r["group"], r["side"], int(r["ts"] // 1800)] ** -0.5
            self.a += w * np.outer(f, f)
            self.b += w * clip(r["r"], -1.5, 3.0) * f
        for k in self.weight:
            if k in money:
                self.weight[k] *= float(np.exp(0.3 * clip(money[k] / 2500)))
        mean = sum(self.weight.values()) / len(self.weight)
        self.weight = {k: float(clip(v / mean, 0.05, 10)) for k, v in self.weight.items()}
        self.seen += len(rows)
        self.days += 1
        self._solve()

    def lessons(self, n: int = 6) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
        """What it has learned about the facts that count for all strategies: the best and the worst."""
        i = 1 + len(GROUPS)
        x = sorted(zip(FACTS, self.w[i:i + len(FACTS)]), key=lambda p: -p[1])
        return [p for p in x if p[1] > 0.005][:n], [p for p in x[::-1] if p[1] < -0.005][:n]

    def pack(self) -> dict:
        return dict(rules=KEYS, facts=list(FACTS), a=[[round(v, 5) for v in r] for r in self.a.tolist()], b=[round(v, 5) for v in self.b.tolist()], seen=self.seen, days=self.days, weight=self.weight)

    @classmethod
    def unpack(cls, d: dict) -> "Model":
        m = cls()
        if d["rules"] != KEYS or d["facts"] != list(FACTS):
            raise ValueError("the saved model belongs to other strategies")
        m.a, m.b, m.seen, m.days, m.weight = np.array(d["a"]), np.array(d["b"]), d["seen"], d["days"], {k: float(v) for k, v in d["weight"].items()}
        m._solve()
        return m
