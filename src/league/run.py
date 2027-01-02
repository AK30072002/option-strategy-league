"""Runs the test in parts, because a computer of GitHub stops after six hours. What must be remembered travels through the branch `results`."""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import lzma
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from datetime import time as clock
from pathlib import Path

from . import report
from .accounts import POOLS
from .clock import IST, at, hours, is_open, is_open_day, ist, session
from .data import Crypto, India, Refused, nearest, sold, token
from .engine import Engine
from .feed import Feed, now_held
from .model import KEYS
from .news import News
from .split import split

log = logging.getLogger("league")
OUT = Path("out")                      # the working copy of the branch `results`
PARTS = (clock(2, 55), clock(8, 25), clock(12, 20), clock(17, 40), clock(22, 0))      # a part ends at these times
OI_EVERY = 15.0               # seconds between two looks at the open interest by strike
SAVE = 900.0                            # the report is sent this often,
DEEP = 7200.0                          # and all that must be remembered this often, because it is large
HOUR = 3600.0                          # combinations of four to six are counted this often


def git(*a: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True, cwd=cwd).stdout.strip()


def part_end(now: float) -> float:
    d = ist(now).date()
    ends = [at(d + timedelta(days=i), t) for i in (0, 1) for t in PARTS]
    return next(x for x in ends if x > now + 1200)


def load(e: Engine, out: Path) -> bool:
    f = out / "state.json.xz"
    if f.exists():
        d = json.loads(lzma.decompress(f.read_bytes()))
        e.unpack(d)
        if d["version"] < 5:
            split(e, d, out)
    old = out / "trades.csv"
    if old.exists():                                       # one file for each month since 31 December, or it would grow too large
        (out / "trades").mkdir(exist_ok=True)
        old.replace(out / "trades" / "2026-12.csv")
    return f.exists()


def save(e: Engine, out: Path, now: float, state: dict[str, str], last: str, running: bool = True, deep: bool = True) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "README.md").write_text(report.front(e, now, state, last, running), encoding="utf-8")
    for pool, name in report.PAGES.items():
        (out / name).write_text(report.page(e, now, pool), encoding="utf-8")
    if e.maps:
        (out / "levels.md").write_text(report.levels_page(e, now), encoding="utf-8")
    if not deep:
        return
    raw = lzma.compress(json.dumps(e.pack(), separators=(",", ":"), default=lambda o: o.item()).encode(), preset=1)
    tmp = out / "state.tmp"
    tmp.write_bytes(raw)
    tmp.replace(out / "state.json.xz")


def push(out: Path, now: float, tries: int = 4) -> bool:
    """One commit that replaces the one before, so the branch stays small."""
    try:
        git("add", "-A", cwd=out)
        c = git("commit-tree", git("write-tree", cwd=out), "-m", f"Results {ist(now):%d %b %H:%M}", cwd=out)
    except subprocess.CalledProcessError as x:
        log.warning("the results could not be packed: %s", (x.stderr or "")[-200:])
        return False
    for n in range(tries):
        try:
            git("push", "-q", "-f", "origin", f"{c}:refs/heads/results", cwd=out)
            return True
        except subprocess.CalledProcessError as x:
            log.warning("the results could not be sent: %s", (x.stderr or "")[-200:])
            time.sleep(4 * 2 ** n)
    return False


def close_day(e: Engine, out: Path, now: float) -> None:
    """At midnight in India: the page of the day, the list of trades, and the lesson for the model."""
    try:
        line = e.end_day()
    except Exception as x:  # noqa: BLE001 the test goes on without this lesson
        e._wrong("the end of the day", x)
        e.new_day(now)
        return
    (out / "days").mkdir(parents=True, exist_ok=True)
    (out / "days" / f"{line['day']}.md").write_text(report.day_page(e, line), encoding="utf-8")
    (out / "trades").mkdir(exist_ok=True)
    f = out / "trades" / f"{line['day'][:7]}.csv"
    f.write_text((f.read_text(encoding="utf-8") if f.exists() else report.HEAD) + report.rows(e.trades), encoding="utf-8")
    (out / "strategies.csv").write_text(report.small_rows(e, "form"), encoding="utf-8")
    (out / "combinations.csv").write_text(report.small_rows(e, "combination"), encoding="utf-8")
    (out / "signals").mkdir(exist_ok=True)
    (out / "signals" / f"{line['day']}.csv.gz").write_bytes(gzip.compress(report.signal_rows(e).encode(), 9, mtime=0))
    with (out / "together.jsonl.gz").open("ab") as g:              # gzip files may simply follow each other
        g.write(gzip.compress("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in e.deeps).encode(), 9, mtime=0))
    log.info("day %s: %s signals, model %s", line["day"], line["signals"], line["model"])
    e.new_day(now)


class Runner:
    def __init__(self, out: Path, until: float, last: float, send: bool):
        self.out, self.until, self.last, self.send = out, until, last, send
        self.e = Engine(time.time)
        self.sources: list = []
        self.state: dict[str, str] = {"Open interest by strike": "not read yet"}
        self.news = News({})
        self.heard: list[tuple[str, int, str]] = []
        self.lock = threading.Lock()
        self.chains: dict[str, list[tuple[float, ...]]] = {}
        self.strikes: dict[str, tuple] = {}            # open calls and puts by strike, as read last
        self.strikes_at = self.stocks_at = 0.0
        self.asked: dict[str, float] = {}              # when the habits and levels of a market were asked for
        self.drawn: dict[str, tuple] = {}              # new levels of support and resistance, on their way to the engine
        self.oi_read: dict[str, str] = {}              # when that was, for the report
        self.next: dict[str, float] = {}
        self.lost: dict[str, float] = {}
        self.missing: list[tuple] = []                 # markets whose history could not be read yet
        self.retry = 0.0
        self.count: subprocess.Popen | None = None     # the search for combinations of four to six
        self.counted = time.time() - HOUR + 600
        self.deep = time.time()
        self.stop = False
        self.feed = Feed(out) if send else None        # what the models hold, for the private order program

    # -- the start ----------------------------------------------------------------------------------
    def prepare(self, only: str = "") -> None:
        now = time.time()
        print("Carrying on" if load(self.e, self.out) else "Beginning", flush=True)
        c = Crypto()
        c.load(now)
        self.sources.append(c)
        self._read([(c, k, x) for k, x in c.markets.items()] + self._india(now))
        self.retry = time.time() + 300
        print(f"{len(self.e.markets)} markets ready after {time.time() - now:.0f} seconds; {self.state}", flush=True)

    def _india(self, now: float) -> list[tuple]:
        if not token():
            self.state["India"] = "waits for the secret UPSTOX_ACCESS_TOKEN"
            return []
        i = India(token())
        try:
            i.load(now)
            i.quotes(next(iter(i.markets.values()))["options"][:1])
        except (Refused, ConnectionError, KeyError, ValueError, StopIteration) as x:
            self.state["India"] = f"not reached: {x}"
            log.warning("India: %s", x)
            return []
        want = [k for k, x in i.markets.items() if self._soon(x["group"], now)]
        self.sources.append(i)
        self.news = News({k: x["name"] for k, x in i.markets.items() if x["group"] == "stock"})
        self.state["India"] = f"{len(i.markets)} markets with options" + ("" if want else ", closed now")
        return [(i, k, i.markets[k]) for k in want]

    def _read(self, jobs: list[tuple]) -> None:
        """The old candles of these markets. What cannot be read is tried again later."""
        def one(j):
            s, k, x = j
            try:
                return j, s.history(k, time.time())
            except Exception as err:  # noqa: BLE001
                return j, err
        self.missing = []
        with ThreadPoolExecutor(8) as pool:
            for (s, k, x), h in pool.map(one, jobs):
                if isinstance(h, Exception) or not h:
                    self.missing.append((s, k, x))
                else:
                    self.e.add(s, k, x["group"], x["name"], h)
        self.state.pop("Without history", None)
        if self.missing:
            log.warning("no history: %s", ", ".join(k for _, k, _ in self.missing[:20]))
            self.state["Without history"] = f"{len(self.missing)} markets"

    def again(self, now: float) -> None:
        """Every ten minutes a second try for what did not answer at the start."""
        self.retry = now + 600
        jobs = self.missing + (self._india(now) if token() and not any(isinstance(s, India) for s in self.sources) else [])
        if jobs:
            self._read(jobs)

    def _soon(self, group: str, now: float) -> bool:
        """Is this group open at some time of this part?"""
        d = ist(now).date()
        return any(is_open_day(group, x) and at(x, hours(group, x)[0]) < self.until and at(x, hours(group, x)[3]) > now for x in (d, d + timedelta(days=1)))

    # -- beside the prices ------------------------------------------------------------------------------
    def _habits(self) -> None:
        """Beside the prices. Once in each part: how far each market usually is from its open, and how far it still goes, at each time of the day. Once a day: support and resistance. NIFTY first."""
        vix = 0.0
        while time.time() < self.until:
            for s in list(self.sources):
                for k, x in sorted(s.markets.items(), key=lambda p: (p[1]["group"] == "stock", p[0] != "NIFTY", p[0])):
                    m, now = self.e.markets.get(k), time.time()
                    if m is None or not (m.way is None or self.stale(k, now)) or now - self.asked.get(k, 0.0) < 1800:
                        continue
                    self.asked[k] = now
                    try:
                        if m.way is None and (h := s.habit(k, now)):
                            m.way, m.left = h
                        if self.stale(k, now) and (got := s.levels(k, now)):
                            with self.lock:
                                self.drawn[k] = got
                    except Exception as err:  # noqa: BLE001
                        log.warning("habits of %s: %s: %s", k, type(err).__name__, str(err)[:100])
                if isinstance(s, India):
                    try:
                        if not vix and time.time() - self.asked.get("India VIX", 0.0) >= 1800:
                            self.asked["India VIX"] = time.time()
                            vix = s.fear(time.time()) or 0.0
                    except Exception as err:  # noqa: BLE001
                        log.warning("India VIX: %s: %s", type(err).__name__, str(err)[:100])
                    if vix and s.vix:
                        self.e.vix = s.vix / vix
                        self.state["India VIX"] = f"{s.vix:.2f}, in the last twenty days {vix:.2f}"
            time.sleep(30)

    def stale(self, key: str, now: float) -> bool:
        """Support and resistance of this market are not those of today."""
        x, m = self.e.maps.get(key), self.e.markets[key]
        return key not in self.drawn and (not x or x[0] != str(session(m.group, now)[0]))

    def _beside(self) -> None:
        """News and option chains are read in a second thread, so that a slow page never holds up the prices."""
        while time.time() < self.until:
            now = time.time()
            try:
                got = self.news.read(now)
                with self.lock:
                    self.heard += got
                for s in list(self.sources):
                    for k, x in s.markets.items():
                        m = self.e.markets.get(k)
                        if x["group"] in ("index", "crypto") and m is not None and m.price and is_open(x["group"], now):
                            near = nearest(s.chain(k, m.price, now), m.price)
                            if near:
                                with self.lock:
                                    self.chains.setdefault(k, []).append((now, *near))
                                    self.chains[k] = self.chains[k][-30:]
            except Exception as x:  # noqa: BLE001
                log.warning("news or option chains: %s: %s", type(x).__name__, str(x)[:100])
            time.sleep(max(20.0, 75 - (time.time() - now)))

    def _watch_strikes(self) -> None:
        """The open interest by strike, in a thread of its own. The exchange gives new numbers only every one to three minutes; we ask every 15 seconds, so that we lose as little
        time as possible: for indices, commodities, Bitcoin and Ether, and for those stocks that begin to move. All the other stocks follow every three minutes."""
        while time.time() < self.until and not self.stop:
            now = time.time()
            try:
                self.read_strikes(now)
            except Exception as x:  # noqa: BLE001
                log.warning("open interest by strike: %s: %s", type(x).__name__, str(x)[:100])
            time.sleep(max(3.0, OI_EVERY - (time.time() - now)))

    def read_strikes(self, now: float) -> None:
        def keep(k: str, x) -> None:
            if x:
                with self.lock:
                    self.strikes[k] = (time.time(), *x)
        for s in list(self.sources):
            on = {k: m for k, x in s.markets.items() if (m := self.e.markets.get(k)) is not None and m.price and is_open(x["group"], now)}
            if not isinstance(s, India):
                for k, m in on.items():
                    keep(k, x := sold(s.chain(k, m.price, now), now + 5 * 3600))
                    self.oi_read[k] = f"{k} {ist(now):%H:%M:%S}" if x else f"{k} without an answer at {ist(now):%H:%M:%S}"
                self._say_strikes()
                continue
            if not on:
                continue
            used, want = s.live.used(), {}
            if used < 0.85 or now - self.strikes_at >= 75:                      # the prices come first: close to the limit of the broker we ask less
                want = {k: m.price for k, m in on.items() if m.group != "stock"}
                run = sorted(((abs(m.moved(3)) / m.atr, k) for k, m in on.items() if m.group == "stock" and m.atr > 0), reverse=True)
                want |= {k: on[k].price for v, k in run[:12] if v >= 0.4}
                self.strikes_at = now
            if now - self.stocks_at >= (175 if used < 0.7 else 290):
                want |= {k: m.price for k, m in on.items()}
                self.stocks_at = now
            for k, x in (s.open_strikes(want, now) if want else {}).items():
                keep(k, x)
            self.oi_read["India"] = f"India {ist(now):%H:%M:%S} with {s.live.used():.0%} of the allowed questions used"
            self._say_strikes()

    def _say_strikes(self) -> None:
        self.state["Open interest by strike"] = "last read " + ", ".join(self.oi_read[k] for k in sorted(self.oi_read))

    def _take(self, now: float) -> None:
        with self.lock:
            heard, self.heard = self.heard, []
            strikes, self.strikes = self.strikes, {}
            chains = {k: list(v) for k, v in self.chains.items()}
            drawn, self.drawn = self.drawn, {}
        for k, x in drawn.items():
            self.e.draw(k, x)
        for k, tone, title in heard:
            if k in self.e.markets:
                m = self.e.markets[k]
                m.news = [*m.news[-20:], (now, tone, title)]
        for k, x in strikes.items():
            self.e.sold(x[0], k, x[1], x[2])
        for k, v in chains.items():
            old = next((x for x in v if x[0] >= now - 1000), v[-1])
            _, call, put, a, b, puts, calls, end, pain = v[-1]
            m = self.e.markets[k]
            m.walls = (call, put, a - old[3] if old[1] == call else 0.0, b - old[4] if old[2] == put else 0.0) if now - v[-1][0] < 900 else None
            m.chain, m.pain = ((puts, calls, end), pain) if now - v[-1][0] < 900 else (None, None)

    # -- the prices ----------------------------------------------------------------------------------------
    def look(self, now: float) -> None:
        got: dict[str, dict] = {}
        for s in self.sources:
            name = type(s).__name__
            if now < self.next.get(name, 0):
                continue
            keys = [k for k in s.markets if k in self.e.markets and is_open(s.markets[k]["group"], now)]
            if not keys:
                if name == "India":
                    self.state["India"] = f"{len(s.markets)} markets with options, closed now"
                self.next[name] = now + 5
                continue
            try:
                got |= s.poll(now, keys)
                self.next[name], self.lost[name] = now + s.every, 0
                self.state["India" if name == "India" else "Crypto"] = s.state
            except (Refused, ConnectionError, KeyError, ValueError, TypeError, IndexError) as x:
                self.lost[name] = self.lost.get(name, 0) + 1
                self.next[name] = now + min(60.0, 5 * self.lost[name])
                self.state["India" if name == "India" else "Crypto"] = f"no answer ({x})"
                if self.lost[name] in (1, 5, 50):
                    log.warning("%s: %s: %s", name, type(x).__name__, x)
        if got or self.e.following or any(a.open for a in self.e.accounts.values()):
            self._take(now)
            self.e.step(time.time(), got)

    def run(self) -> None:
        threading.Thread(target=self._beside, daemon=True).start()
        threading.Thread(target=self._watch_strikes, daemon=True).start()
        threading.Thread(target=self._habits, daemon=True).start()
        saved, slow = time.time() - SAVE + 90, 0.0
        while (now := time.time()) < self.until and not self.stop:
            if ist(now).date() != self.e.day:
                close_day(self.e, self.out, now)
                saved = self.deep = 0.0
            try:
                if now >= self.retry:
                    self.again(now)
                self.look(now)
                if self.feed is not None:
                    self.feed.offer(now_held(self.e))
                self.together(now)
            except Exception as x:  # noqa: BLE001 one bad moment must not end the part
                self.e._wrong("step", x)
                if self.e.errors["step"] > 200:
                    raise
            slow = max(slow, time.time() - now)
            if now - saved >= SAVE:
                saved = now
                self.keep(now)
                log.info("%s; slowest step %.1f s; %s signals open, %s trades today", self.state, slow, len(self.e.following), len(self.e.trades))
                slow = 0.0
            time.sleep(max(0.05, 1.0 - (time.time() - now)))
        self.keep(time.time(), True)

    def together(self, now: float) -> None:
        """Counts the combinations of four, five and six in a second process, once an hour."""
        a, b = Path(tempfile.gettempdir()) / "league-in.json", Path(tempfile.gettempdir()) / "league-out.json"
        c = self.e.combos
        if self.count is not None:
            if self.count.poll() is None:
                return
            if self.count.returncode == 0 and b.exists():
                d = json.loads(b.read_text())
                c.deep = {f"{pool}|{k}": v for pool, x in d.items() for k, v in x["best"].items()}
                c.full = all(x["full"] for x in d.values())
            else:
                self.e._wrong("combinations of four to six", RuntimeError(f"ended with {self.count.returncode}"))
            self.count = None
        elif now - self.counted >= HOUR:
            self.counted, old = now, self.out / "together.jsonl.gz"
            must = {p: [k.split("|")[1] for k in c.named if k.startswith(p + "|") and k.count("+") > 2] for p in POOLS}
            b.unlink(missing_ok=True)
            a.write_text(json.dumps(dict(names=KEYS, must=must, old=str(old), today=self.e.deeps)))          # the long list is read there, not here beside the prices
            self.count = subprocess.Popen([sys.executable, "-m", "league.deep", str(a), str(b)])

    def keep(self, now: float, deep: bool = False) -> None:
        deep = deep or now - self.deep >= DEEP
        save(self.e, self.out, now, self.state, f"{ist(self.last):%d %b %Y}", now < self.last, deep)
        self.deep = now if deep else self.deep
        if self.send:
            push(self.out, now)


def main() -> None:
    p = argparse.ArgumentParser(prog="league", description="Fixed-rule option strategies on one live data flow, with paper money")
    p.add_argument("--last", default="2027-06-29", help="last day, in India")
    p.add_argument("--minutes", type=float, default=0, help="only so many minutes, for a rehearsal")
    p.add_argument("--out", default=str(OUT))
    p.add_argument("--send", action="store_true", help="send the results to the branch `results`")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S", stream=sys.stdout)
    last, now = datetime.fromisoformat(a.last).replace(hour=23, minute=59, tzinfo=IST).timestamp(), time.time()
    again = lambda x: Path(os.environ["GITHUB_OUTPUT"]).open("a").write(f"again={x}\n") if os.environ.get("GITHUB_OUTPUT") else None  # noqa: E731
    if now >= last:
        print("The test is over.")
        return
    if not a.minutes:
        again("yes")
    until = min(last, now + a.minutes * 60 if a.minutes else part_end(now))
    r = Runner(Path(a.out), until, last, a.send)
    def stop(*_) -> None:
        r.stop = True
    for s in (signal.SIGINT, signal.SIGTERM):           # a part that is ended by hand still saves what it knows
        signal.signal(s, stop)
    r.prepare()
    r.run()
    if a.minutes:
        bad = {k: n for k, n in r.e.errors.items()}
        print(f"State: {r.state}; faults: {bad or 'none'} {r.e.last_error}; signals {r.e.next - 1}; prices: " + ", ".join(f"{k} {m.price:g} rvol {m.rvol:.1f} flow {m.flow(10):+.2f} book {m.book:+.2f} oi {m.oi:g} walls {m.walls}" for k, m in list(r.e.markets.items())[:8]))
        if bad:
            sys.exit(1)
    elif time.time() >= last - 60:
        again("no")


if __name__ == "__main__":
    main()
