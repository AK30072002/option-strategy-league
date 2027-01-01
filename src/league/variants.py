"""The strategies in all their forms: idea × candle speed × way out × confirmation. Each form is a strategy with its own paper money.

- Speed: the usual candles (5, 15, 60 minutes), short ones (3, 10, 30) or long ones (10, 30, 120).
- Way out: "plain" (the stop and target of the idea), "quick" (a near target of 0.7 stops: wins often, wins little), "run" (no target; the stop follows the price)
  or "lock" (no target; once the option gained as much as was at risk, two thirds of its best gain are kept. Since 1 January 2027).
- Confirmation: every signal, or only those where at least two of three agree: the trend of the larger candles, high volume, and orders on the same side."""
from __future__ import annotations

from dataclasses import dataclass

from .market import SPEEDS
from .options import Contract
from .strategies import RULES

EXITS = ("plain", "quick", "run", "lock")
QUICK = 0.7


@dataclass(slots=True)
class Own:
    """The paper trade of one signal with one way out. All strategies and combinations that follow this signal share it."""
    id: str                   # number of the signal, and the first letter of the way out unless it is the plain one
    exit: str
    market: str
    group: str
    side: int
    contract: Contract
    lots: int
    pay: float
    paid: float               # with charges
    fee: float
    risk: float
    spot: float
    stop: float               # price of the market
    target: float
    far: float                # distance of a stop that follows the price, 0 for a fixed one
    until: float
    ts: float
    closing: str = ""
    since: float = 0.0
    last: float = 0.0
    lock: bool = False        # the premium decides, not a fixed target
    top: float = 0.0

    def move(self, price: float) -> None:
        if self.far:
            self.stop = max(self.stop, price - self.far) if self.side > 0 else min(self.stop, price + self.far)


def own_id(signal: int, exit: str) -> str:
    return str(signal) if exit == "plain" else f"{signal}{exit[0]}"


def confirmed(x: list[float]) -> bool:
    """x: the facts of the moment (model.FACTS)."""
    return (x[1] > 0) + (x[4] >= 0.25) + (x[5] > 0.1 or x[6] > 0.2) >= 2


def forms(rule: str, speed: int, exit: str, sure: bool) -> list[str]:
    """The strategies that take this trade."""
    k = f"{rule}~{SPEEDS[speed] or 'usual'}~{exit}"
    return [k, k + "~confirmed"] if sure else [k]


ALL = [f for r in RULES.values() if not r.control for s in range(r.speeds) for x in EXITS for f in forms(r.key, s, x, True)]


def title(k: str) -> str:
    rule, speed, exit, *sure = k.split("~")
    more = [w for w in ({"fast": "short candles", "slow": "long candles"}.get(speed), {"quick": "near target", "run": "stop follows", "lock": "premium lock"}.get(exit), "confirmed" if sure else None) if w]
    return RULES[rule].name + (f" ({', '.join(more)})" if more else "")
