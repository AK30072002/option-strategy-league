"""The one data flow. Prices of India come from Upstox (needs the read-only Analytics Token), Bitcoin and Ether from Binance's and Delta Exchange India's public pages.

Everything is asked for every few seconds. All strategies read the same answer."""
from __future__ import annotations

import gzip
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote as q_

from .clock import IST, close_all, is_open, ist
from .levels import draw, habit
from .market import Bar
from .options import Contract, Quote

log = logging.getLogger("league")
UPSTOX = "https://api.upstox.com"
LISTS = "https://assets.upstox.com/market-quote/instruments/exchange/{}.json.gz"
DELTA = "https://api.india.delta.exchange"
BINANCE = "https://data-api.binance.vision"
VIX = "NSE_INDEX|India VIX"
INDICES = {"NIFTY": "NIFTY 50", "BANKNIFTY": "Bank NIFTY", "FINNIFTY": "NIFTY Financial Services", "MIDCPNIFTY": "NIFTY Midcap Select", "SENSEX": "SENSEX"}
# market, its name, the future whose chart is used, and the option families that move with it (mini contracts fit a small account)
GOODS = {"CRUDEOIL": ("Crude oil", ("CRUDEOIL", "CRUDEOILM")), "NATURALGAS": ("Natural gas", ("NATURALGAS", "NATGASMINI")), "GOLDM": ("Gold mini", ("GOLDM",)), "SILVERM": ("Silver mini", ("SILVERM",))}
COINS = {"BTC": ("Bitcoin", 0.001), "ETH": ("Ethereum", 0.01)}


class Refused(Exception):
    """The source does not accept us (token, limits)."""


def fetch(url: str, headers: dict | None = None, tries: int = 3, timeout: float = 12) -> bytes:
    for n in range(tries):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "option-strategy-league (paper trading)", "Accept": "application/json", "Accept-Encoding": "gzip", **(headers or {})})
            with urllib.request.urlopen(r, timeout=timeout) as f:
                raw = f.read()
                return gzip.decompress(raw) if f.headers.get("Content-Encoding") == "gzip" else raw
        except urllib.error.HTTPError as x:
            if x.code in (401, 403, 451):
                raise Refused(f"answer {x.code}") from None
            if n == tries - 1:
                raise ConnectionError(f"answer {x.code}") from None
            time.sleep(3 * (n + 1) if x.code == 429 else 0.7 * 2 ** n)
        except (OSError, ValueError) as x:
            if n == tries - 1:
                raise ConnectionError(type(x).__name__) from None
            time.sleep(0.7 * 2 ** n)
    raise AssertionError


def number(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


class Limit:
    """Never more than so many requests in a time."""

    def __init__(self, *limits: tuple[int, float]):
        self.limits, self.calls, self.lock = limits, deque(), threading.Lock()

    def wait(self) -> None:
        while True:
            with self.lock:
                t = time.monotonic()
                while self.calls and self.calls[0] < t - max(w for _, w in self.limits):
                    self.calls.popleft()
                need = 0.0
                for n, w in self.limits:
                    x = [c for c in self.calls if c > t - w]
                    if len(x) >= n:
                        need = max(need, x[-n] + w - t)
                if need <= 0:
                    self.calls.append(t)
                    return
            time.sleep(min(need, 1.0) + 0.005)

    def used(self) -> float:
        """How much of the longest limit is used up: 1 is all of it."""
        n, w = self.limits[-1]
        with self.lock:
            t = time.monotonic()
            return sum(c > t - w for c in self.calls) / n


class India:
    """Indices, all stocks with options, and commodities."""

    every = 5.0

    def __init__(self, token: str, get=fetch):
        self.token, self._get = token, get
        self.live, self.past = Limit((8, 1), (250, 60), (1850, 1800)), Limit((8, 1), (400, 60), (1800, 1800))
        self.markets: dict[str, dict] = {}           # key -> group, name, chart, volume, future, options
        self.build: dict[str, Bar] = {}
        self.seen: dict[str, float] = {}             # volume of the day at the last look
        self.oi: dict[str, float] = {}
        self._oi_at = 0.0
        self.vix = 0.0                               # India VIX now
        self.state = "not started"

    # -- what exists ----------------------------------------------------------------------------------
    def load(self, now: float) -> dict[str, dict]:
        rows = {x: json.loads(gzip.decompress(self._get(LISTS.format(x), None, 4, 60))) for x in ("NSE", "BSE", "MCX")}
        out: dict[str, dict] = {}
        fo = [r for x in ("NSE", "BSE") for r in rows[x] if r.get("segment") in ("NSE_FO", "BSE_FO")]
        opts, futs = {}, {}
        for r in fo:
            (futs if r["instrument_type"] == "FUT" else opts).setdefault(r["underlying_symbol"], []).append(r)
        for u, rs in sorted(opts.items()):
            index = rs[0].get("underlying_type") == "INDEX"
            f = [r for r in futs.get(u, []) if r["expiry"] / 1000 > now + 86400]
            if "TEST" in u or (index and u not in INDICES) or not f:
                continue
            f = min(f, key=lambda r: r["expiry"])
            spot = rs[0]["underlying_key"]
            out[u] = dict(group="index" if index else "stock", name=INDICES.get(u) or f.get("name", u).title().replace(" Limited", "").replace(" Ltd", ""), chart=spot, volume=f["instrument_key"] if index else spot,
                          future=f["instrument_key"], options=[self._contract(r, "bse" if r["segment"] == "BSE_FO" else "nse") for r in rs])
        goods = [r for r in rows["MCX"] if r.get("segment") == "MCX_FO"]
        for u, (name, families) in GOODS.items():
            rs = [r for r in goods if r["underlying_symbol"] == u and r["instrument_type"] in ("CE", "PE") and r["expiry"] / 1000 > now + 2 * 86400]
            if not rs:
                continue
            first = min(rs, key=lambda r: r["expiry"])
            end = first["expiry"]
            out[u] = dict(group="mcx", name=name, chart=first["underlying_key"], volume=first["underlying_key"], future=first["underlying_key"],
                          options=[self._contract(r, "mcx") for r in goods if r["underlying_symbol"] in families and r["instrument_type"] in ("CE", "PE") and abs(r["expiry"] - end) < 3 * 86400_000])
        self.markets = out
        return out

    @staticmethod
    def _contract(r: dict, venue: str) -> Contract:
        d = datetime.fromtimestamp(r["expiry"] / 1000, IST).replace(hour=23 if venue == "mcx" else 15, minute=0 if venue == "mcx" else 30, second=0, microsecond=0)
        lot = float(r["qty_multiplier"] if venue == "mcx" else r["lot_size"])
        return Contract(r["instrument_key"], r["trading_symbol"], r["instrument_type"] == "CE", float(r["strike_price"]), d.timestamp(), venue, lot, 1.0 if venue == "mcx" else lot)

    # -- history (public, without the token) ---------------------------------------------------------------
    def _candles(self, key: str, now: float, days: int) -> dict[int, list]:
        k, today, got = q_(key, safe=""), ist(now).date(), {}
        for url in (f"{UPSTOX}/v3/historical-candle/{k}/minutes/1/{today - timedelta(days=1)}/{today - timedelta(days=days)}", f"{UPSTOX}/v3/historical-candle/intraday/{k}/minutes/1"):
            self.past.wait()
            for r in (json.loads(self._get(url)).get("data") or {}).get("candles") or []:
                t = int(datetime.fromisoformat(r[0]).timestamp())
                if t + 60 <= now and None not in r[1:5]:
                    got[t] = r
        return got

    def history(self, key: str, now: float, days: int = 9) -> list[Bar]:
        x = self.markets[key]
        a = self._candles(x["chart"], now, days)
        b = a if x["volume"] == x["chart"] else self._candles(x["volume"], now, days)
        c = b if x["future"] == x["volume"] else self._candles(x["future"], now, days)
        out = []
        for t in sorted(a):
            if is_open(x["group"], t):
                r, v, oi = a[t], number((b.get(t) or [0] * 7)[5]), number((c.get(t) or [0] * 7)[6])
                out.append(Bar(t, *(float(z) for z in r[1:5]), v, v / 2, oi))
        return out

    def _rows(self, key: str, unit: str, first, last) -> list[tuple[datetime, float, float, float, float]]:
        """Candles of one kind, oldest first."""
        self.past.wait()
        rows = (json.loads(self._get(f"{UPSTOX}/v3/historical-candle/{q_(key, safe='')}/{unit}/{last}/{first}")).get("data") or {}).get("candles") or []
        return sorted((datetime.fromisoformat(r[0]), *(float(x) for x in r[1:5])) for r in rows if None not in r[1:5])

    def habit(self, key: str, now: float):
        """How far this market usually is from its open, and how far it usually still goes, at each quarter of an hour (levels.habit). The last four weeks, without today."""
        x, today, by = self.markets[key], ist(now).date(), {}
        slots, open_at = (58, 540) if x["group"] == "mcx" else (25, 555)
        for t, o, _, _, c in self._rows(x["chart"], "minutes/15", today - timedelta(days=28), today - timedelta(days=1)):
            i = (t.hour * 60 + t.minute - open_at) // 15
            if t.date() < today and 0 <= i < slots:
                by.setdefault(t.date(), {})[i] = (o, c)
        return habit([by[d] for d in sorted(by)], slots)

    def way(self, key: str, now: float):
        h = self.habit(key, now)
        return h[0] if h else None

    def levels(self, key: str, now: float) -> tuple[float, list[list[float]]] | None:
        """Support and resistance from the day candles of three years (a commodity: as long as this contract is traded) and the hours of the last three months."""
        x, today = self.markets[key], ist(now).date()
        last, open_at = today - timedelta(days=1), 540 if x["group"] == "mcx" else 555
        days = [(t.date(), h, l, c) for t, _, h, l, c in self._rows(x["chart"], "days/1", today - timedelta(days=1130), last) if t.date() < today]
        hours = [(t.date(), (t.hour * 60 + t.minute - open_at) // 60, h, l) for t, _, h, l, _ in self._rows(x["chart"], "hours/1", today - timedelta(days=88), last) if t.date() < today]
        return draw(days, hours)

    def fear(self, now: float) -> float | None:
        """India VIX of the last twenty days, in the mean."""
        today = ist(now).date()
        x = [c for t, _, _, _, c in self._rows(VIX, "days/1", today - timedelta(days=40), today - timedelta(days=1)) if t.date() < today][-20:]
        return sum(x) / len(x) if len(x) >= 10 else None

    # -- live ---------------------------------------------------------------------------------------------------
    def _quotes(self, keys: list[str]) -> dict[str, dict]:
        head = {"Authorization": f"Bearer {self.token}"}
        parts = [keys[i:i + 250] for i in range(0, len(keys), 250)]

        def ask(p):
            self.live.wait()
            return json.loads(self._get(f"{UPSTOX}/v2/market-quote/quotes?instrument_key={q_(','.join(p), safe='')}", head)).get("data") or {}
        with ThreadPoolExecutor(4) as pool:
            return {v["instrument_token"]: v for d in pool.map(ask, parts) for v in d.values()}

    def poll(self, now: float, keys: list[str]) -> dict[str, dict]:
        """For each market the minute that is forming, the waiting orders and the open interest."""
        more = now - self._oi_at >= 30                # open interest of the stock futures changes slowly
        want = sorted({self.markets[k][x] for k in keys for x in ("chart", "volume", "future")[:3 if more else 2]} | {VIX})
        got, out = self._quotes(want), {}
        self._oi_at = now if more else self._oi_at
        self.vix = number((got.get(VIX) or {}).get("last_price")) or self.vix
        t = now // 60 * 60
        for k in keys:
            x = self.markets[k]
            a, b, c = got.get(x["chart"]), got.get(x["volume"]), got.get(x["future"])
            if not a or not a.get("last_price"):
                continue
            p, total = float(a["last_price"]), number((b or {}).get("volume"))
            new = max(0.0, total - self.seen[k]) if k in self.seen else 0.0
            if total:
                self.seen[k] = total
            if c and c.get("oi"):
                self.oi[k] = number(c["oi"])
            book = (b or {}).get("depth") or {}
            bid, ask = (next((number(r["price"]) for r in book.get(s) or [] if r.get("price")), 0.0) for s in ("buy", "sell"))
            last = number((b or a)["last_price"])
            share = 0.5 if not bid or not ask or ask <= bid else 1.0 if last >= ask else 0.0 if last <= bid else 0.5
            m = self.build.get(k)
            if m is None or m.t != t:
                m = self.build[k] = Bar(t, p, p, p, p)
            m.h, m.l, m.c, m.v, m.buy, m.oi = max(m.h, p), min(m.l, p), p, m.v + new, m.buy + new * share, self.oi.get(k, 0.0)
            buy, sell = number((b or {}).get("total_buy_quantity")), number((b or {}).get("total_sell_quantity"))
            out[k] = dict(bars=[Bar(m.t, m.o, m.h, m.l, m.c, m.v, m.buy, m.oi)], book=(buy - sell) / (buy + sell) if buy + sell else 0.0)
        self.state = f"connected, {len(out)} of {len(keys)} markets"
        return out

    def contracts(self, key: str, side: int, spot: float, minutes: float, now: float) -> list[Contract]:
        """Strikes from a little in the money to out of the money, of the nearest end dates that leave enough time."""
        x, call = self.markets[key], side > 0
        early = max(now + minutes * 60, (close_all(x["group"], now) or now)) + (20 if x["group"] != "mcx" else 40) * 3600
        ends = sorted({c.expiry for c in x["options"] if c.expiry > early})[:1]
        rows = [c for c in x["options"] if c.expiry in ends and c.call is call]
        out = []
        for worth in sorted({c.worth for c in rows}):
            near = sorted((c for c in rows if c.worth == worth), key=lambda c: (abs(c.strike - spot), c.key))[:1]
            if near:
                ks = sorted({c.strike for c in rows if c.worth == worth}, reverse=not call)
                i = ks.index(near[0].strike)
                keep = set(ks[max(0, i - 1):i + 5])
                out += [c for c in rows if c.worth == worth and c.strike in keep]
        return out

    def quotes(self, cs: list[Contract]) -> dict[str, Quote]:
        now, out = time.time(), {}
        got = self._quotes([c.key for c in cs]) if cs else {}
        for c in cs:
            q = got.get(c.key)
            if q:
                d = q.get("depth") or {}
                rows = lambda s, d=d, c=c: [(number(r["price"]), number(r["quantity"]) / c.unit) for r in d.get(s) or [] if r.get("price") and r.get("quantity")]  # noqa: E731
                out[c.key] = Quote(now, rows("buy"), rows("sell"), number(q.get("last_price")), number(q.get("oi")))
        return out

    def open_strikes(self, prices: dict[str, float], now: float) -> dict[str, tuple[dict[float, float], dict[float, float]]]:
        """Open calls and puts by strike, of the nearest end date: thirty strikes around the price of an index, ten for stocks and commodities. About 18 questions for all stocks."""
        want: dict[str, list[Contract]] = {}
        for k, spot in prices.items():
            x = [c for c in self.markets[k]["options"] if c.symbol.split(" ")[0] == k] or self.markets[k]["options"]
            end = min((c.expiry for c in x if c.expiry > now + 3600), default=None)
            x = [c for c in x if c.expiry == end]
            near = set(sorted({c.strike for c in x}, key=lambda s: abs(s - spot))[:30 if self.markets[k]["group"] == "index" else 10])
            want[k] = [c for c in x if c.strike in near]
        every, out = [c for x in want.values() for c in x], {}
        q: dict[str, Quote] = {}
        for i in range(0, len(every), 250):                       # one after the other, so that the prices never have to wait
            q |= self.quotes(every[i:i + 250])
        for k, x in want.items():
            out[k] = sold([(c, q[c.key]) for c in x if c.key in q])
        return {k: v for k, v in out.items() if v}

    def chain(self, key: str, spot: float, now: float) -> list[tuple[Contract, Quote]]:
        """Open interest around the price of an index, nearest end date."""
        x = self.markets[key]
        end = min((c.expiry for c in x["options"] if c.expiry > now + 3600), default=None)
        near = sorted((c for c in x["options"] if c.expiry == end), key=lambda c: (abs(c.strike - spot), c.key))[:60]
        q = self.quotes(near)
        return [(c, q[c.key]) for c in near if c.key in q]


class Crypto:
    """Bitcoin and Ether: candles with the share of buyers in a hurry from Binance, waiting orders, open interest and options from Delta Exchange India."""

    every = 5.0

    def __init__(self, get=fetch):
        self._get = get
        self.markets = {k: dict(group="crypto", name=n) for k, (n, _) in COINS.items()}
        self.state = "not started"
        self._chains: dict[str, tuple[float, list[tuple[Contract, Quote]]]] = {}

    def load(self, now: float) -> dict[str, dict]:
        return self.markets

    def _klines(self, key: str, more: str) -> list[Bar]:
        rows = json.loads(self._get(f"{BINANCE}/api/v3/klines?symbol={key}USDT&interval=1m{more}"))
        return [Bar(r[0] / 1000, *(float(x) for x in r[1:5]), float(r[5]), float(r[9])) for r in rows]

    def history(self, key: str, now: float, days: int = 9) -> list[Bar]:
        out: dict[float, Bar] = {}
        a = int(now - days * 86400) * 1000
        while a < now * 1000:
            rows = self._klines(key, f"&limit=1000&startTime={a}")
            if not rows:
                break
            out |= {b.t: b for b in rows if b.t + 60 <= now}
            a = int(rows[-1].t * 1000) + 60_000
        oi = json.loads(self._get(f"{DELTA}/v2/history/candles?resolution=1m&symbol=OI:{key}USD&start={int(now) - 86400}&end={int(now)}")).get("result") or []
        for r in oi:
            if int(r["time"]) in out:
                out[int(r["time"])].oi = number(r["close"])
        return [out[t] for t in sorted(out)]

    def _past(self, key: str, unit: str, since: float, now: float) -> list[list]:
        """Finished candles of any length since then, oldest first."""
        out: dict[int, list] = {}
        a = int(since) * 1000
        while a < now * 1000:
            rows = json.loads(self._get(f"{BINANCE}/api/v3/klines?symbol={key}USDT&interval={unit}&limit=1000&startTime={a}"))
            if not rows:
                break
            out |= {r[0]: r for r in rows if r[6] < now * 1000}
            a = int(rows[-1][0]) + 1
        return [out[t] for t in sorted(out)]

    def habit(self, key: str, now: float):
        """As for India. The day begins at midnight in London; how far it usually goes is measured over the next eight hours."""
        by: dict[date, dict[int, tuple[float, float]]] = {}
        today = datetime.fromtimestamp(now, timezone.utc).date()
        for r in self._past(key, "15m", now // 86400 * 86400 - 21 * 86400, now):
            t = datetime.fromtimestamp(r[0] / 1000, timezone.utc)
            if t.date() < today:
                by.setdefault(t.date(), {})[(t.hour * 60 + t.minute) // 15] = (float(r[1]), float(r[4]))
        return habit([by[d] for d in sorted(by)], 96, 32)

    def levels(self, key: str, now: float) -> tuple[float, list[list[float]]] | None:
        today = now // 86400 * 86400
        when = lambda r: datetime.fromtimestamp(r[0] / 1000, timezone.utc)  # noqa: E731
        days = [(when(r).date(), float(r[2]), float(r[3]), float(r[4])) for r in self._past(key, "1d", today - 1130 * 86400, now) if r[0] / 1000 < today]
        hours = [(when(r).date(), when(r).hour, float(r[2]), float(r[3])) for r in self._past(key, "1h", today - 90 * 86400, now) if r[0] / 1000 < today]
        return draw(days, hours)

    def poll(self, now: float, keys: list[str]) -> dict[str, dict]:
        def one(k):
            bars = self._klines(k, "&limit=3")
            book = json.loads(self._get(f"{DELTA}/v2/l2orderbook/{k}USD?depth=50")).get("result") or {}
            tick = json.loads(self._get(f"{DELTA}/v2/tickers/{k}USD")).get("result") or {}
            mid = bars[-1].c
            buy, sell = (sum(number(r["size"]) for r in (book.get(s) or [])[:50] if abs(number(r["price"]) / mid - 1) < 0.003) for s in ("buy", "sell"))
            for b in bars:
                b.oi = number(tick.get("oi"))
            return k, dict(bars=bars, book=(buy - sell) / (buy + sell) if buy + sell else 0.0)
        out = {}
        with ThreadPoolExecutor(4) as pool:
            for f in [pool.submit(one, k) for k in keys]:
                k, v = f.result()
                out[k] = v
        self.state = f"connected, {len(out)} of {len(keys)} markets"
        return out

    def _read(self, r: dict, now: float) -> tuple[Contract, Quote] | None:
        p, q = r["symbol"].split("-"), r.get("quotes") or {}
        if len(p) != 4 or p[0] not in "CP" or p[1] not in COINS:
            return None
        size = COINS[p[1]][1]
        end = datetime.strptime(p[3], "%d%m%y").replace(hour=12, tzinfo=timezone.utc).timestamp()
        c = Contract(r["symbol"], r["symbol"], p[0] == "C", float(p[2]), end, "delta", size * 85.0, 1.0, size)
        rows = lambda a, b: [(number(q.get(a)), number(q.get(b)))] if number(q.get(a)) and number(q.get(b)) else []  # noqa: E731
        return c, Quote(now, rows("best_bid", "bid_size"), rows("best_ask", "ask_size"), number(r.get("mark_price")), number(r.get("oi_contracts") or r.get("oi")))

    def chain(self, key: str, spot: float = 0.0, now: float | None = None, old: float = 15.0) -> list[tuple[Contract, Quote]]:
        now = now or time.time()
        had = self._chains.get(key)
        if had and now - had[0] < old:
            return had[1]
        rows = json.loads(self._get(f"{DELTA}/v2/tickers?contract_types=call_options,put_options&underlying_asset_symbols={key}")).get("result") or []
        got = [x for r in rows if (x := self._read(r, now))]
        self._chains[key] = (now, got)
        return got

    def contracts(self, key: str, side: int, spot: float, minutes: float, now: float) -> list[Contract]:
        rows = [c for c, _ in self.chain(key, spot, now, 60) if c.call is (side > 0) and c.expiry > now + minutes * 60 + 3 * 3600 and abs(c.strike / spot - 1) < 0.05]
        ends = sorted({c.expiry for c in rows})[:3]
        return [c for c in rows if c.expiry in ends]

    def quotes(self, cs: list[Contract]) -> dict[str, Quote]:
        now, out = time.time(), {}
        for k in sorted({c.key.split("-")[1] for c in cs}):
            got = {c.key: q for c, q in self.chain(k, 0, now, 4)}
            out |= {c.key: got[c.key] for c in cs if c.key in got}

        def deep(key: str) -> tuple[str, Quote | None]:
            """The list above names only the best buyer and seller, often with one single lot. Here are those who wait behind them too."""
            try:
                r = json.loads(self._get(f"{DELTA}/v2/l2orderbook/{key}?depth=20")).get("result") or {}
            except (ConnectionError, ValueError, KeyError, Refused):
                return key, None
            rows = lambda s: [(number(x["price"]), number(x["size"])) for x in r.get(s) or [] if number(x["price"]) and number(x["size"])]  # noqa: E731
            return key, Quote(time.time(), sorted(rows("buy"), reverse=True), sorted(rows("sell")), out[key].last, out[key].oi)
        with ThreadPoolExecutor(8) as pool:                                # only where the gap leaves a chance to trade at all
            for key, q in pool.map(deep, [k for k, q in out.items() if q.bid and q.ask and q.ask - q.bid <= 0.25 * q.mid]):
                if q is not None and q.bids and q.asks:
                    out[key] = q
        return out


def token() -> str:
    return (os.environ.get("UPSTOX_ACCESS_TOKEN") or os.environ.get("UPSTOX_ANALYTICS_TOKEN") or "").strip()


def sold(rows: list[tuple[Contract, Quote]], after: float = 0.0) -> tuple[dict[float, float], dict[float, float]] | None:
    """Open calls and open puts by strike, for the nearest end date after this moment."""
    end = min((c.expiry for c, _ in rows if c.expiry > after), default=None)
    calls, puts = ({c.strike: q.oi for c, q in rows if c.expiry == end and c.call is side and q.oi} for side in (True, False))
    return (calls, puts) if len(calls) >= 3 and len(puts) >= 3 else None


def nearest(rows: list[tuple[Contract, Quote]], spot: float) -> tuple[float, ...] | None:
    """The strike above price with the most open calls and the one below with the most open puts, and both amounts.
    Then the open puts at the price and three strikes above, the open calls at the price and three strikes below, when these options end, and the strike at which all of them together would pay the least (max pain)."""
    end = min((c.expiry for c, _ in rows), default=None)
    calls = [(q.oi, c.strike) for c, q in rows if c.expiry == end and c.call and spot * 0.999 <= c.strike <= spot * 1.05 and q.oi]
    puts = [(q.oi, c.strike) for c, q in rows if c.expiry == end and not c.call and spot * 0.95 <= c.strike <= spot * 1.001 and q.oi]
    if not calls or not puts:
        return None
    a, b = max(calls), max(puts)
    ks = sorted({c.strike for c, _ in rows if c.expiry == end})
    i = min(range(len(ks)), key=lambda j: abs(ks[j] - spot))
    up, down = set(ks[i:i + 4]), set(ks[max(0, i - 3):i + 1])
    mine = [(c.strike, c.call, q.oi) for c, q in rows if c.expiry == end and q.oi]
    pain = min(ks, key=lambda k: sum(oi * max(0.0, (k - s) if call else (s - k)) for s, call, oi in mine))
    return (a[1], b[1], a[0], b[0], sum(q.oi for c, q in rows if c.expiry == end and not c.call and c.strike in up),
            sum(q.oi for c, q in rows if c.expiry == end and c.call and c.strike in down), end, pain)


