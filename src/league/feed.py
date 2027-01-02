"""What the models hold at this moment, in one small file for a program that wants to do the same: branch `signals`, file `now.json`.

It is a state, not a list of messages: a trade stands under `open` as long as the model holds it. So nothing is lost if a reader misses a version.
It is sent within seconds after a change, and every two minutes as a sign of life. Nothing here can place an order."""
from __future__ import annotations

import json
import logging
import subprocess
import threading
import time
from pathlib import Path

from .accounts import MODEL, OWN, Position
from .engine import Engine
from .options import YEAR, implied, price

log = logging.getLogger("league")
MODELS = (MODEL, *OWN)            # the account that only tries out a market condition is not offered to the order program
BEAT = 120.0


def option_stop(p: Position) -> float:
    """What the option should be worth when the market reaches the stop. Meant for an emergency stop at the exchange."""
    c, left = p.contract, (p.contract.expiry - p.ts) / YEAR
    iv = implied(p.pay, p.spot, c.strike, left, c.call)
    return round(price(p.stop, c.strike, left, iv, c.call), 4) if iv else round(0.6 * p.pay, 4)


def line(p: Position) -> dict:
    c = p.contract
    return dict(id=p.id, model=p.who, rule=p.rule, why=p.why, market=p.market, group=p.group, side=p.side, key=c.key, symbol=c.symbol, venue=c.venue, lots=p.lots, unit=c.unit, worth=c.worth, expiry=c.expiry, ts=round(p.ts, 3), pay=p.pay,
                risk=round(p.risk, 2), spot=p.spot, stop=round(p.stop, 6), target=round(p.target, 6), follows=bool(p.far), until=round(p.until), option_stop=option_stop(p), closing=p.closing)


def now_held(e: Engine) -> dict:
    return dict(open=[line(p) for w in MODELS for p in e.accounts[w, "all"].open],
                closed=[dict(id=t.id, model=t.who, symbol=t.contract, ts=round(t.ts_out, 3), got=t.got, reason=t.reason) for t in e.trades if t.who in MODELS][-40:])


class Feed:
    """Sends in its own thread, so that the prices never wait for it."""

    def __init__(self, repo: Path):
        self.repo, self.data, self.sent, self.at, self.new = repo, None, None, 0.0, threading.Event()
        self.number, self.slowest = 0, 0.0
        threading.Thread(target=self._run, daemon=True).start()

    def offer(self, data: dict) -> None:
        self.data = data
        # a stop that follows the price moves all the time; that alone is no reason to send
        seen = json.dumps([[(x["id"], x["closing"]) for x in data["open"]], [x["id"] for x in data["closed"]]])
        if seen != self.sent or time.time() - self.at > BEAT:
            self.sent, self.at = seen, time.time()
            self.new.set()

    def _run(self) -> None:
        while True:
            self.new.wait()
            self.new.clear()
            began = time.time()
            try:
                self.send(began)
            except Exception as x:  # noqa: BLE001 the test goes on without the feed; the next beat tries again
                log.warning("the signals could not be sent: %s", (getattr(x, "stderr", "") or str(x))[-200:])
                self.at = min(self.at, time.time() - BEAT + 10)
            self.slowest = max(self.slowest, time.time() - began)

    def send(self, now: float) -> None:
        self.number += 1
        text = json.dumps(dict(v=1, made=round(now, 3), number=self.number, **self.data), separators=(",", ":"))
        git = lambda *a, i=None: subprocess.run(["git", *a], input=i, check=True, capture_output=True, text=True, cwd=self.repo, timeout=60).stdout.strip()  # noqa: E731
        blob = git("hash-object", "-w", "--stdin", i=text)
        commit = git("commit-tree", git("mktree", i=f"100644 blob {blob}\tnow.json\n"), "-m", "Signals")
        git("push", "-q", "-f", "origin", f"{commit}:refs/heads/signals")
