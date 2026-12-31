"""Used once, on 31 December 2026: until then commodities and crypto shared one account for each strategy, and one model stood for all markets.

Every trade so far is put to its own kind of market, nothing is thrown away: the lists of trades and signals say in which market each one was."""
from __future__ import annotations

import csv
import gzip
import logging
from collections import defaultdict
from pathlib import Path

from .accounts import CAPITAL, MODELS, OWN, POOL, unpack
from .data import COINS, GOODS
from .engine import Engine
from .model import DAY, Model, clip

log = logging.getLogger("league")


def kind(market: str) -> str:
    """The group of a market, from its name alone."""
    from .data import INDICES
    return "crypto" if market in COINS else "mcx" if market in GOODS else "index" if market in INDICES else "stock"


def split(e: Engine, d: dict, out: Path) -> None:
    f = out / "trades.csv"
    past = [r for r in csv.DictReader(f.open(encoding="utf-8")) if r["who"] not in ("model", "model 2")] if f.exists() else []
    signals = {p.name[:10]: list(csv.DictReader(gzip.decompress(p.read_bytes()).decode().splitlines())) for p in sorted((out / "signals").glob("*.csv.gz"))} if (out / "signals").exists() else {}
    old = {(a.who, a.pool): a for a in map(unpack, d["accounts"])}
    for t in e.trades:
        t.pool = POOL[t.group] if t.pool == "world" else t.pool
    # the accounts of the strategies
    mine: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)
    for r in past:
        mine[r["who"], POOL[r["group"]]].append((float(r["result"]), float(r["costs"])))
    today: dict[tuple[str, str], float] = defaultdict(float)
    for t in e.trades:
        if t.who not in MODELS:
            mine[t.who, POOL[t.group]].append((t.net, t.costs))
            today[t.who, POOL[t.group]] += t.net
    for (who, pool), a in e.accounts.items():
        was = old.get((who, "world"))
        if who in MODELS or pool == "india" or was is None:
            continue
        x = mine[who, pool]
        a.done, a.trades, a.won, a.costs, a.day = sum(n for n, _ in x), len(x), sum(n > 0 for n, _ in x), sum(c for _, c in x), today[who, pool]
        a.open = [p for p in was.open if POOL[p.group] == pool]
        for p in a.open:
            p.pool = pool
        a.cash = CAPITAL + a.done - sum(p.paid + p.fee for p in a.open)
    a, b = sum(x.done for (w, p), x in e.accounts.items() if w not in MODELS), sum(x.done for (w, p), x in old.items() if w not in ("model", "model 2"))
    log.info("split: all strategies together %.0f before and %.0f after", b, a)
    # the improved model had not traded yet. What it knows comes to 94% from Indian stocks, so it becomes the model of NIFTY and stocks. The other two begin anew
    if (new := old.get(("model 2", "all"))) is not None:
        new.who = "model india"
        for p in new.open:
            p.who = new.who
        e.accounts["model india", "all"] = new
        for t in e.trades:
            t.who = new.who if t.who == "model 2" else t.who
    brain = Model.unpack(d["better"]) if "better" in d else e.model.calmer(DAY)
    brain.days = sum(any(POOL[kind(r["market"])] == "india" for r in x) for x in signals.values())
    brain.weight = dict.fromkeys(brain.weight, 1.0)
    e.brains["model india"] = brain
    # each single market, and the days so far
    for x in signals.values():
        for r in x:
            if r["candles"] == "usual" and r["result_own_target"]:
                v = clip(float(r["result_own_target"]) / float(r["planned_loss"]), -1.5, 3.0)
                e.count(r["market"], kind(r["market"]), r["strategy"], [1, v, int(v > 0), 0, 0, 0.0, 0.0])
    for r in past:
        e.count(r["market"], r["group"], r["who"], [0, 0.0, 0, 1, int(float(r["result"]) > 0), float(r["result"]), float(r["costs"])])
    for line in e.history:
        line["markets"] = {}
        for who, pool in OWN.items():
            x, money = [r for r in past if r["time_out"][:10] == line["day"] and POOL[r["group"]] == pool], defaultdict(float)
            for r in x:
                money[r["who"]] += float(r["result"])
            before = {k: round(v, 3) for k, v in e.brains[who].weight.items()}
            e.brains[who].reward(money)
            line["markets"][pool] = dict(signals=sum(POOL[kind(r["market"])] == pool for r in signals.get(line["day"], [])), trades=len(x), won=sum(float(r["result"]) > 0 for r in x), money={k: round(v, 2) for k, v in money.items()},
                                         model=0.0, model_trades=0, value=CAPITAL, before=before, weight={k: round(v, 3) for k, v in e.brains[who].weight.items()})
    # the forms and combinations: those of India go on. The shared ones of commodities and crypto cannot be taken apart afterwards, so these begin anew
    c = e.combos
    c.purses = {k: p for k, p in c.purses.items() if not k.startswith("world|")}
    c.holders = {t: left for t, ks in c.holders.items() if (left := [k for k in ks if not k.startswith("world|")])}
    c.deep = {k: v for k, v in c.deep.items() if not k.startswith("world|")}
    c.today = {k: v for k, v in c.today.items() if not k.startswith("world|")}
