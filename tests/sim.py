"""A stand-in for the live data flow: one-minute candles are played as four looks, and options are priced with the usual formula."""
from __future__ import annotations

from league.clock import close_all
from league.market import Bar
from league.options import Contract, Quote, price

VOL = {"index": 0.13, "stock": 0.26, "crypto": 0.5, "mcx": 0.35}


class Sim:
    def __init__(self, groups: dict[str, str], bars: dict[str, list[Bar]], step: dict[str, float], lot: dict[str, float], spread: float = 0.008):
        self.groups, self.bars, self.gap, self.lot, self.spread = groups, bars, step, lot, spread
        self.price: dict[str, float] = {}
        self.now = 0.0

    def looks(self, at: dict[str, Bar], t: float):
        """Four moments of this minute. The nearer end of the candle comes first."""
        for i in range(4):
            out = {}
            for k, b in at.items():
                up = abs(b.h - b.o) < abs(b.o - b.l)
                path = [b.o, b.h if up else b.l, b.l if up else b.h, b.c]
                seen = path[:i + 1]
                self.price[k] = path[i]
                out[k] = dict(bars=[Bar(b.t, b.o, max(seen), min(seen), path[i], b.v * (i + 1) / 4, b.buy * (i + 1) / 4, b.oi)], book=max(-1.0, min(1.0, (b.c - b.o) / max(b.h - b.l, 1e-9))) * 0.6)
            self.now = t + 14 * i + 5
            yield self.now, out

    def contracts(self, key, side, spot, minutes, now):
        g, s = self.groups[key], self.gap[key]
        end = max(now + minutes * 60, close_all(g, now) or now) + 5 * 86400
        end = end // 86400 * 86400 + 36000
        mid = round(spot / s) * s
        return [Contract(f"{key}|{mid + i * s * side:g}|{'C' if side > 0 else 'P'}|{end:.0f}", f"{key} {mid + i * s * side:g} {'CE' if side > 0 else 'PE'}", side > 0, mid + i * s * side, end,
                         "delta" if g == "crypto" else "mcx" if g == "mcx" else "nse", self.lot[key] * (85 if g == "crypto" else 1), 1.0, self.lot[key]) for i in range(-1, 5)]

    def quotes(self, cs):
        out = {}
        for c in cs:
            k = c.key.split("|")[0]
            p = price(self.price[k], c.strike, (c.expiry - self.now) / (365 * 86400), VOL[self.groups[k]], c.call)
            h = max(0.05, p * self.spread / 2)
            out[c.key] = Quote(self.now, [(max(0.05, p - h), 500.0)] if p > 0.1 else [], [(p + h, 500.0)], p, 1000.0)
        return out
