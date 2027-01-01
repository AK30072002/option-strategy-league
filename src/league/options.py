"""Buying options on paper: which contract, how many, at which price, and what it costs. Only buying, so a trade can never lose more than was paid."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import erf, log, sqrt

YEAR = 365 * 86400.0
INR = 85.0                    # Delta Exchange India converts at a fixed rate
GST = 0.18
WIDEST = {"index": 0.03, "stock": 0.06, "mcx": 0.06, "crypto": 0.08}          # largest gap between buyer and seller, as a share of the option price


@dataclass(frozen=True, slots=True)
class Contract:
    key: str
    symbol: str
    call: bool
    strike: float
    expiry: float
    venue: str                # nse, bse, mcx or delta
    worth: float              # rupees that one lot gains when the option gains 1
    unit: float = 1.0         # the order book counts pieces; this many are one lot
    coin: float = 0.0         # Bitcoin or Ether per lot, for Delta's fee


@dataclass(slots=True)
class Quote:
    ts: float
    bids: list[tuple[float, float]] = field(default_factory=list)      # price, lots; best first
    asks: list[tuple[float, float]] = field(default_factory=list)
    last: float = 0.0
    oi: float = 0.0

    @property
    def bid(self) -> float:
        return self.bids[0][0] if self.bids else 0.0

    @property
    def ask(self) -> float:
        return self.asks[0][0] if self.asks else 0.0

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2


NEAR = 0.03                   # only sellers up to this share above the best price are bought from
ENOUGH = 0.5                  # and if they offer less than this part of what the account wants, there is no trade: a tiny one shows nothing


def walk(rows: list[tuple[float, float]], lots: float) -> float | None:
    """The average price for so many lots, taking what waits in the order book from the best price on. None if too little waits."""
    left, paid = lots, 0.0
    for p, q in rows:
        n = min(left, q)
        paid, left = paid + n * p, left - n
        if left <= 1e-9:
            return paid / lots
    return None


def _n(x: float) -> float:
    return 0.5 * (1 + erf(x / sqrt(2)))


def price(s: float, k: float, t: float, vol: float, call: bool) -> float:
    if t <= 0 or vol <= 0:
        return max(0.0, s - k if call else k - s)
    q = vol * sqrt(t)
    d = log(s / k) / q + q / 2
    return s * _n(d) - k * _n(d - q) if call else k * _n(q - d) - s * _n(-d)


def delta(s: float, k: float, t: float, vol: float, call: bool) -> float:
    q = vol * sqrt(max(t, 1e-9))
    d = _n(log(s / k) / q + q / 2)
    return d if call else d - 1


def implied(p: float, s: float, k: float, t: float, call: bool) -> float | None:
    if t <= 0 or p <= max(0.0, s - k if call else k - s) + 1e-9 or price(s, k, t, 5.0, call) < p:
        return None
    lo, hi = 0.01, 5.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if price(s, k, t, m, call) < p else (lo, m)
    return (lo + hi) / 2


# Charges in January 2027 (BSE asks 0.0355% instead of 0.0325% for SENSEX options since 1 January 2027): brokerage per order; then shares of the option money: tax on the sale, stamp on the buy, exchange, SEBI and others.
RATES = {"nse": (20.0, 0.0015, 0.00003, 0.0003553, 0.000006), "bse": (20.0, 0.0015, 0.00003, 0.000355, 0.000006), "mcx": (20.0, 0.0005, 0.00003, 0.000418, 0.000001)}


def charge(c: Contract, premium: float, lots: float, spot: float, buy: bool) -> float:
    """Rupees for one order."""
    if c.venue == "delta":
        return min(0.0001 * spot, 0.035 * premium) * c.coin * lots * (1 + GST) * INR
    brokerage, tax, stamp, exchange, rest = RATES[c.venue]
    money = premium * c.worth * lots
    return (brokerage + (exchange + rest) * money) * (1 + GST) + (stamp if buy else tax) * money


@dataclass(slots=True)
class Choice:
    contract: Contract
    lots: int
    pay: float                # average price of the buy
    loss: float               # rupees lost if the stop is hit half way through the time, all costs included
    gain: float               # rupees won if the target is hit then
    points: float             # costs there and back, in points of the market
    delta: float
    iv: float


def choose(group: str, rows: list[tuple[Contract, Quote]], spot: float, side: int, stop: float, target: float, minutes: float, now: float,
           cash: float, risk: float) -> Choice | str:
    """The contract with the best gain for its loss that fits the money. Otherwise the reason why there is none."""
    best, why = None, "no option with a buyer and a seller"
    for c, q in rows:
        left = c.expiry - now
        if c.call is not (side > 0) or not 0 < q.bid < q.ask or left < minutes * 60 + 7200:
            continue
        if q.ask - q.bid > WIDEST[group] * q.mid:
            why = "the gap between buyer and seller is too wide" if best is None else why
            continue
        iv = implied(q.mid, spot, c.strike, left / YEAR, c.call)
        if iv is None:
            continue
        d = delta(spot, c.strike, left / YEAR, iv, c.call)
        if not 0.25 <= abs(d) <= 0.80:
            continue
        half, later = (q.ask - q.bid) / 2, (left - minutes * 30) / YEAR
        at_stop = max(0.0, price(spot - side * stop, c.strike, later, iv, c.call) - half)
        at_target = max(0.0, price(spot + side * target, c.strike, later, iv, c.call) - half)
        one = (q.ask - at_stop) * c.worth
        if one <= 0:
            continue
        asks = [r for r in q.asks if r[0] <= q.ask * (1 + NEAR)]
        want, there = int(min(risk / (one + 0.02 * q.ask * c.worth), 0.9 * cash / (q.ask * c.worth))), sum(x for _, x in asks)
        if want >= 1 and there < ENOUGH * want:
            why = "too few lots are offered" if best is None else why
            continue
        lots = int(min(want, there))
        while lots >= 1:
            pay = walk(asks, lots)
            fee = charge(c, pay, lots, spot, True)
            loss = (pay - at_stop) * c.worth * lots + fee + charge(c, at_stop, lots, spot, False)
            if loss <= risk and pay * c.worth * lots + fee <= cash:
                break
            lots = min(lots - 1, int(lots * 0.9))
        if lots < 1:
            why = "one lot is too large for the account" if best is None else why
            continue
        gain = (at_target - pay) * c.worth * lots - fee - charge(c, at_target, lots, spot, False)
        points = ((q.ask - q.bid) * c.worth * lots + fee + charge(c, q.bid, lots, spot, False)) / (abs(d) * c.worth * lots)
        if gain < 0.6 * loss:
            why = "the costs are too large for this target" if best is None else why
            continue
        got = Choice(c, lots, pay, loss, gain, points, d, iv)
        if best is None or (round(gain / loss, 6), c.key) > (round(best.gain / best.loss, 6), best.contract.key):
            best = got
    return best or why
