"""Paper accounts. Every strategy has three, one for each kind of market: NIFTY and stocks, commodities, crypto. Each starts with ₹50,000.
Each kind of market also has its own model with its own ₹50,000. The first model, one for everything, goes on for comparison."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from math import floor

from .options import Choice, Contract, Quote, charge, walk

CAPITAL = 50_000.0
RISK = 2_500.0                # at most this much planned loss in one trade
TOGETHER = 5_000.0            # and this much in all open trades
DAY_LOSS = 5_000.0            # no new trade today after this loss
OPEN = 3
LEAST = 1_000.0               # with less than this left under a limit there is no trade: one with a few rupees at risk shows nothing
POOL = {"index": "india", "stock": "india", "mcx": "commodity", "crypto": "crypto"}
POOLS = ("india", "commodity", "crypto")
LOCK_FROM, LOCK_KEEP = 1.0, 2 / 3          # the premium lock: once the gain was as large as the planned loss, two thirds of the best gain are kept
MODEL = "model"
OWN = {f"model {p}": p for p in POOLS}            # since 31 December 2026: a model for each kind of market. The first one goes on unchanged beside them
EXTRA = {"model trend": "india"}                 # since 2 January 2027, only to see whether the market condition decides: takes any idea, but only while the market and NIFTY have left their usual range that way
# The owner's setup of 2 January 2027 (setup.py): few trades, each kind of market with its own ₹50,000, and NIFTY calls or puts held over the night. Beside each a twin that buys the same, but leaves the stop where it was
BEST = {"best index": "india", "best stock": "india", "best mcx": "commodity", "best crypto": "crypto", "night": "india", "night puts": "india"}
TWIN = {f"{k} fixed": p for k, p in BEST.items() if not k.startswith("night")}
CHOOSERS = (MODEL, *OWN, *EXTRA)                 # these pick from the signals of the ideas
MODELS = (*CHOOSERS, *BEST, *TWIN)


@dataclass(slots=True)
class Position:
    id: int
    who: str                  # the strategy, or "model"
    pool: str
    rule: str                 # the strategy whose signal it follows
    market: str
    group: str
    side: int
    contract: Contract
    lots: int
    pay: float
    paid: float               # rupees for the options, without charges
    fee: float
    spot: float
    stop: float               # price of the market where it is closed
    target: float
    until: float
    ts: float
    risk: float
    why: str
    signal: int               # number of the followed signal
    guess: float | None = None          # what the model expected
    closing: str = ""         # it should be closed, but nobody has bought yet
    since: float = 0.0
    last: float = 0.0         # what the option could be sold for
    exit: str = "plain"       # the way out (variants.EXITS)
    far: float = 0.0          # distance of a stop that follows the price
    lock: bool = False        # no fixed target: the premium decides (locked)
    top: float = 0.0          # the best price at which it could have been sold so far
    step: float = 0.0         # the owner's stop (climbed): steps of ₹2
    rise: float = 0.0         # it begins to climb after this gain of the option
    floor: float = 0.0        # where it stands now, as a price of the option; 0 while it does not climb
    night: bool = False       # may be held over the night


@dataclass(slots=True)
class Trade:
    id: int
    who: str
    pool: str
    rule: str
    market: str
    group: str
    side: int
    contract: str
    lots: int
    ts_in: float
    ts_out: float
    spot_in: float
    spot_out: float
    pay: float
    got: float
    costs: float
    net: float
    risk: float
    reason: str
    why: str
    signal: int
    guess: float | None = None

    @property
    def r(self) -> float:
        return self.net / self.risk


@dataclass(slots=True)
class Account:
    who: str
    pool: str
    cash: float = CAPITAL
    done: float = 0.0         # result of all closed trades
    trades: int = 0
    won: int = 0
    costs: float = 0.0
    day: float = 0.0          # result of the trades closed today
    open: list[Position] = field(default_factory=list)

    @property
    def value(self) -> float:
        """Cash and what the open options could be sold for now."""
        return self.cash + sum(p.last * p.contract.worth * p.lots for p in self.open)

    def why_not(self, market: str) -> str:
        """Empty if a new trade in this market is allowed."""
        if any(p.market == market for p in self.open):
            return "already in this market"
        if len(self.open) >= OPEN:
            return f"{OPEN} trades are open"
        if self.day <= LEAST - DAY_LOSS:
            return "the loss limit of the day is reached"
        if sum(p.risk for p in self.open) > TOGETHER - LEAST:
            return "enough risk is open"
        return "" if self.cash > 2_000 else "too little money is left"

    def room(self) -> float:
        return min(RISK, TOGETHER - sum(p.risk for p in self.open), DAY_LOSS + min(self.day, 0.0))

    def buy(self, p: Position) -> None:
        self.cash -= p.paid + p.fee
        self.open.append(p)

    def sell(self, p: Position, price: float, spot: float, now: float, reason: str) -> Trade:
        c = p.contract
        fee = charge(c, price, p.lots, spot, False)
        got = price * c.worth * p.lots
        net = got - p.paid - p.fee - fee
        self.cash += got - fee
        self.open.remove(p)
        self.done, self.day, self.trades, self.won, self.costs = self.done + net, self.day + net, self.trades + 1, self.won + int(net > 0), self.costs + p.fee + fee
        return Trade(p.id, p.who, p.pool, p.rule, p.market, p.group, p.side, c.symbol, p.lots, p.ts, now, p.spot, spot, p.pay, price, p.fee + fee, net, p.risk, reason, p.why, p.signal, p.guess)


def opened(id_: int, who: str, pool: str, rule: str, market: str, group: str, side: int, ch: Choice, spot: float, stop: float, target: float, minutes: float, now: float, why: str,
           signal: int, guess: float | None = None) -> Position:
    c = ch.contract
    return Position(id_, who, pool, rule, market, group, side, c, ch.lots, ch.pay, ch.pay * c.worth * ch.lots, charge(c, ch.pay, ch.lots, spot, True), spot, spot - side * stop,
                    spot + side * target, now + minutes * 60, now, ch.loss, why, signal, guess, last=ch.pay)


def locked(p) -> bool:
    """Watches what the option could be sold for, not the market: after a gain of one planned loss it is sold as soon as a third of the best gain is gone."""
    p.top = max(p.top, p.last)
    best = p.top - p.pay
    return best * p.contract.worth * p.lots >= LOCK_FROM * p.risk and p.last <= p.pay + LOCK_KEEP * best


def climbed(p: Position) -> bool:
    """The owner's stop. Once the option is far enough ahead it moves to the buying price plus one step, so that the trade cannot end in a loss any more.
    From then on it goes up by one step whenever the price has gone up by one step."""
    p.top = max(p.top, p.last)
    gain = p.top - p.pay
    if p.step and gain >= p.rise - 1e-9:
        c = p.contract
        first = max(p.step, (p.fee + charge(c, p.pay + p.step, p.lots, p.spot, False)) / (c.worth * p.lots))        # the charges are covered too
        p.floor = max(p.floor, p.pay + first + floor((gain - p.rise) / p.step + 1e-9) * p.step)
    return p.floor > 0 and p.last <= p.floor


def selling(p: Position, q: Quote | None, now: float) -> float | None:
    """The price at which the options can be sold now. If nobody buys for ten minutes, a fifth below the last price."""
    if q is not None and q.bids and now - q.ts < 120:
        got = walk(q.bids, p.lots)
        if got is not None:
            return got
        if sum(n for _, n in q.bids) >= 0.2 * p.lots:                 # the rest goes 3% below the lowest price that waits
            n = sum(x for _, x in q.bids)
            return (sum(a * b for a, b in q.bids) + (p.lots - n) * q.bids[-1][0] * 0.97) / p.lots
    if p.since and now - p.since > 600:
        return 0.8 * (q.last if q is not None and q.last else p.last)
    return None


def pack(a: Account) -> dict:
    return asdict(a)


def unpack(d: dict) -> Account:
    ps = [Position(**{**p, "contract": Contract(**p["contract"])}) for p in d["open"]]
    return Account(**{**d, "open": ps})
