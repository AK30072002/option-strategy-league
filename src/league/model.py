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
FACTS = ("with 15m trend", "with 1h trend", "straight", "lively", "volume", "order book", "order flow", "open interest", "news", "above average price", "market with it", "early", "late", "costs", "others agree", "others disagree", "short candles", "long candles")
OWN = ("with 15m trend", "straight", "lively", "volume", "order book", "open interest", "others agree")       # facts that each strategy may weigh in its own way
KEYS = [k for k, r in RULES.items() if not r.control]
SIZE = 1 + len(GROUPS) + len(FACTS) + len(KEYS) * (1 + len(OWN))
PRIOR = 12.0                  # as if so many results of zero had been seen before the first one
FORGET = 0.97                 # yesterday counts a little more than the day before
LEARNED = 600                 # finished signals before it trades on its own judgement
CAREFUL = 0.6                 # how much a doubtful expectation is lowered
PAIR = 40.0                   # as if a pair of strategies had been seen so often with nothing special about it
DAY = 500.0                   # the models of the single markets: one day never counts more than so many separate signals, however many there were
DAYS = 5                      # and they want to have seen so many days on which their own markets were open
BAR = 0.08                    # it follows a signal only if it expects at least this much of the risk after costs


def clip(x: float, a: float = -1.0, b: float = 1.0) -> float:
    return float(min(max(x, a), b))


def situation(m: Market, side: int, a: Around, stop: float, points: float, agree: int = 0, against: int = 0, speed: int = 0) -> list[float]:
    """The facts of this moment as numbers between -1 and 1, seen from the side of the trade."""
    lively = m.f5.now.atr / max(np.mean([b.range for b in list(m.f5.bars)[-200:]]), 1e-9)
    d, moved = m.oi_change(30), m.moved(30)
    gone = m.since_open / 60
    return [round(clip(x), 3) for x in (
        side * trend(m), side * trend(m, "f60"), 2 * side * m.straight(60), lively - 1, (m.rvol - 1) / 2, side * m.book_mean(120), 2 * side * m.flow(10),
        np.sign(moved) * side * 50 * d, side * m.mood(60), side * (m.price - m.vwap) / (3 * m.atr), side * a.breadth, gone < 1.5, 4 <= gone <= 6.5 if m.group in ("index", "stock") else 0.0,
        points / stop, agree / 4, against / 4, speed == 1, speed == 2)]


def columns(rules: list[str], facts: list[str]) -> list[str]:
    """The name of each number in the model, so that what it has learned survives when strategies are added."""
    return ["", *GROUPS, *(f"fact {k}" for k in facts), *(f"{k}{o}" for k in rules for o in ("", *(f" {x}" for x in OWN)))]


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
    """With a `cap` one day never counts more than so many separate signals: when the whole market falls, thousands of puts win for one and the same reason."""

    def __init__(self, cap: float = 0.0) -> None:
        self.cap = cap
        self.a = np.eye(SIZE) * PRIOR
        self.b = np.zeros(SIZE)
        self.seen = 0
        self.days = 0
        self.weight = {k: 1.0 for k in KEYS}
        self.exits: dict[str, list[float]] = {}              # idea and way out: sum of the results, and how often
        self.pairs: dict[str, list[float]] = {}              # two strategies together: sum of what they earned beyond the expectation, and how often
        self._solve()

    def _solve(self) -> None:
        self.inverse = np.linalg.inv(self.a)
        self.w = self.inverse @ self.b

    @property
    def ready(self) -> bool:
        return self.days >= DAYS if self.cap else self.seen >= LEARNED

    def expect(self, rule: str, group: str, x: list[float]) -> tuple[float, float]:
        """What this signal should earn on average, in units of the risk, and how unsure that is."""
        f = features(rule, group, x)
        return float(f @ self.w), float(np.sqrt(max(f @ self.inverse @ f, 0.0)))

    def together(self, rule: str, mates: list[str]) -> float:
        """What the pairs that this signal completes earned beyond the expectation, on average."""
        x = [self.pairs.get("+".join(sorted((rule, k))), (0.0, 0.0)) for k in mates]
        return sum(s / (n + PAIR) for s, n in x) / len(x) if x else 0.0

    def way_out(self, rule: str) -> str:
        """The way out that did best for this idea so far; the plain one unless another is clearly better."""
        x = {k: self.exits.get(f"{rule} {k}", (0.0, 0.0)) for k in ("plain", "quick", "run")}
        mean = {k: s / (n + PAIR) for k, (s, n) in x.items()}
        best = max(mean, key=lambda k: (round(mean[k], 6), k == "plain"))
        return best if mean[best] > mean["plain"] + 0.05 else "plain"

    def score(self, rule: str, group: str, x: list[float], mates: list[str] = ()) -> float:
        """Expectation, a little lowered where little is known, times the strategy's weight if it is a gain."""
        e, unsure = self.expect(rule, group, x)
        e += self.together(rule, mates)
        s = e - CAREFUL * unsure
        return s * clip(self.weight[rule], 0.3, 2.0) if s > 0 else s

    def learn(self, results: list[dict], money: dict[str, float]) -> None:
        """Once after each day. `results` are finished signals (rule, group, side, ts, x, r); `money` is the day's result of each strategy in rupees."""
        rows = [r for r in results if r["rule"] in self.weight]
        if self.cap and not rows:                         # its markets were closed: such a day does not count
            return
        self.a = PRIOR * np.eye(SIZE) + FORGET * (self.a - PRIOR * np.eye(SIZE))
        self.b *= FORGET
        crowd = Counter((r["rule"], r["group"], r["side"], int(r["ts"] // 1800)) for r in rows)      # many stocks at once are one event, not many
        if rows:
            w = np.array([crowd[r["rule"], r["group"], r["side"], int(r["ts"] // 1800)] ** -0.5 for r in rows])
            w *= min(1.0, self.cap / w.sum()) if self.cap else 1.0
            y = np.array([clip(r["r"], -1.5, 3.0) for r in rows])
            parts = [slice(i, i + 4000) for i in range(0, len(rows), 4000)]
            table = lambda p: np.array([features(r["rule"], r["group"], r["x"]) for r in rows[p]])  # noqa: E731
            for p in parts:
                f = table(p)
                self.a += f.T @ (f * w[p, None])
                self.b += f.T @ (w[p] * y[p])
            self._solve()
            expected = np.concatenate([table(p) @ self.w for p in parts])
            self.exits = {k: [s * FORGET, n * FORGET] for k, (s, n) in self.exits.items()}
            for r, u in zip(rows, w):
                for k, v in (r.get("ways") or {}).items():
                    p = self.exits.setdefault(f"{r['rule']} {k}", [0.0, 0.0])
                    p[0], p[1] = p[0] + float(u) * clip(v, -1.5, 3.0), p[1] + float(u)
            self.pairs = {k: [s * FORGET, n * FORGET] for k, (s, n) in self.pairs.items()}
            for r, d, u in zip(rows, y - expected, w):
                for k in r.get("mates") or ():
                    p = self.pairs.setdefault("+".join(sorted((r["rule"], k))), [0.0, 0.0])
                    p[0], p[1] = p[0] + float(u * d), p[1] + float(u)
        self.reward(money)
        self.seen += len(rows)
        self.days += 1
        self._solve()

    def reward(self, money: dict[str, float]) -> None:
        for k in self.weight:
            if k in money:
                self.weight[k] *= float(np.exp(0.3 * clip(money[k] / 2500)))
        mean = sum(self.weight.values()) / len(self.weight)
        self.weight = {k: float(clip(v / mean, 0.05, 10)) for k, v in self.weight.items()}

    def calmer(self, cap: float) -> "Model":
        """The same knowledge, as if no day had counted more than `cap`. Good for the start, when one single day has taught nearly everything."""
        m, eye = Model(cap), PRIOR * np.eye(SIZE)
        s = min(1.0, cap / max(float(self.a[0, 0]) - PRIOR, 1e-9))
        m.a, m.b, m.seen, m.days, m.weight = eye + s * (self.a - eye), s * self.b, self.seen, self.days, dict(self.weight)
        m.pairs, m.exits = {k: [s * v for v in x] for k, x in self.pairs.items()}, {k: [s * v for v in x] for k, x in self.exits.items()}
        m._solve()
        return m

    def lessons(self, n: int = 6) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
        """What it has learned about the facts that count for all strategies: the best and the worst."""
        i = 1 + len(GROUPS)
        x = sorted(zip(FACTS, self.w[i:i + len(FACTS)]), key=lambda p: -p[1])
        return [p for p in x if p[1] > 0.005][:n], [p for p in x[::-1] if p[1] < -0.005][:n]

    def pack(self) -> dict:
        return dict(cap=self.cap, rules=KEYS, facts=list(FACTS), a=[[round(v, 5) for v in r] for r in self.a.tolist()], b=[round(v, 5) for v in self.b.tolist()], seen=self.seen, days=self.days, weight=self.weight, pairs={k: [round(v, 4) for v in x] for k, x in self.pairs.items()}, exits={k: [round(v, 4) for v in x] for k, x in self.exits.items()})

    @classmethod
    def unpack(cls, d: dict) -> "Model":
        m = cls(d.get("cap", 0.0))
        m.seen, m.days, m.weight = d["seen"], d["days"], m.weight | {k: float(v) for k, v in d["weight"].items() if k in m.weight}
        a, b, m.pairs, m.exits = np.array(d["a"]), np.array(d["b"]), d.get("pairs", {}), d.get("exits", {})
        if d["rules"] == KEYS and d["facts"] == list(FACTS):
            m.a, m.b = a, b
        elif d["seen"]:                                   # strategies were added: what is known keeps its place
            new = {k: i for i, k in enumerate(columns(KEYS, list(FACTS)))}
            old = columns(d["rules"], d["facts"])
            i = [n for n, k in enumerate(old) if k in new]
            j = [new[old[n]] for n in i]
            m.a[np.ix_(j, j)], m.b[j] = a[np.ix_(i, i)], b[i]
        m._solve()
        return m
