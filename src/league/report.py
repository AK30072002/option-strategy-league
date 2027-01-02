"""The report in plain words: who earned what, in which situation, and what the model learned."""
from __future__ import annotations

from collections import Counter
from math import comb

import numpy as np

from . import variants
from .accounts import BEST, CAPITAL, EXTRA, MODEL, MODELS, OWN, POOL, POOLS, TWIN, Trade
from .clock import ist
from .combos import LEAST, NAMED, NAMES, hurdle
from .engine import DEAR, FIRST, SECOND, TASTE, Engine
from .market import SPEEDS
from .levels import strong
from .model import BAR, DAYS, KEYS
from .setup import A_DAY, FRAME, NEED, NIGHT, NIGHT_PUT
from .strategies import RULES


def rs(x: float, sign: bool = True) -> str:
    x = round(x)
    return ("+" if x > 0 and sign else "−" if x < 0 else "") + f"₹{abs(x):,}"


def table(head: list[str], rows: list[list], left: tuple[int, ...] = (0,)) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" if i in left else "---:" for i in range(len(head))) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows])


PAGES = {"india": "nifty-and-stocks.md", "commodity": "commodities.md", "crypto": "crypto.md"}
KIND = {"india": "NIFTY, indices and stocks", "commodity": "Commodities", "crypto": "Crypto"}
SINGLE = {"NIFTY": "NIFTY 50", "BANKNIFTY": "Bank NIFTY", "FINNIFTY": "NIFTY Financial Services", "MIDCPNIFTY": "NIFTY Midcap Select", "SENSEX": "SENSEX", "stocks": "All stocks", "GOLDM": "Gold", "SILVERM": "Silver",
          "CRUDEOIL": "Crude oil", "NATURALGAS": "Natural gas", "BTC": "Bitcoin", "ETH": "Ethereum"}
INSIDE = {"india": ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "SENSEX", "stocks"), "commodity": ("GOLDM", "SILVERM", "CRUDEOIL", "NATURALGAS"), "crypto": ("BTC", "ETH")}
CANDLE = {0: "usual", 1: "short", 2: "long"}
FEW = 5                       # trades before an idea is called the best or the worst of a market


SETUPS = {"best index": "Few best trades: NIFTY and indices", "best stock": "Few best trades: stocks", "best mcx": "Few best trades: commodities", "best crypto": "Few best trades: crypto", NIGHT: "NIFTY calls over the night", NIGHT_PUT: "NIFTY puts over the night"}


def title(k: str) -> str:
    if k == "setup" or k in BEST or k in TWIN:
        return "Level broken, outside the usual range" if k == "setup" else SETUPS[k.removesuffix(" fixed")] + (", stop left where it was" if k in TWIN else "")
    return RULES[k].name if k in RULES else f"Model for {KIND[OWN[k]]}" if k in OWN else "Only with the day's direction" if k in EXTRA else "The first model"


def share(won: float, n: float) -> str:
    return f"{won / n:.0%}" if n else "–"


def _sums(e: Engine, pool: str = "") -> list[dict]:
    """The result of each idea, in all markets or in one kind of market."""
    out, today, per = [], Counter(), e.so_far()
    for t in e.trades:
        if not pool or POOL[t.group] == pool:
            today[t.who] += t.net
    for k, r in RULES.items():
        a = {p: e.accounts[k, p] for p in POOLS if (k, p) in e.accounts and pool in ("", p)}
        if not a:
            continue
        x = [per[m][k] for p in a for m in INSIDE[p] if k in per.get(m, {})]
        n = sum(v[0] for v in x)
        out.append(dict(key=k, by=a, total=sum(v.done for v in a.values()), trades=sum(v.trades for v in a.values()), won=sum(v.won for v in a.values()), costs=sum(v.costs for v in a.values()),
                        today=today[k], signals=n, mean=sum(v[1] for v in x) / n if n else None, control=r.control, inside={m: per.get(m, {}).get(k) for p in a for m in INSIDE[p]}))
    return sorted(out, key=lambda x: (-round(x["total"], 2), x["key"]))


def _trades(ts: list[Trade]) -> str:
    rows = [[f"{ist(t.ts_in):%d %b %H:%M}", f"{ist(t.ts_out):%H:%M}", title(t.rule), t.contract, t.lots, f"{t.pay:g} → {t.got:.2f}", t.reason, rs(t.net), t.why] for t in ts]
    head = ["In", "Out", "Idea", "Contract", "Lots", "Option price", "Closed by", "Result", "Why"]
    return table(head, rows, (0, 1, 2, 3, 6, 8))


def situations(e: Engine, pool: str, least: int = 15) -> tuple[list, list]:
    """The best and the worst pairs of strategy and situation in one kind of market, with enough signals to look at."""
    rows = [(k, s, n, total / n, won / n) for k, x in e.table.items() if k in KEYS for s, (n, total, won) in x.items() if n >= least and POOL[s.split(":")[0]] == pool]
    rows.sort(key=lambda r: (-round(r[3], 4), r[0], r[1]))
    return [r for r in rows if r[3] > 0][:10], [r for r in rows[::-1] if r[3] < 0][:8]


WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def _what(k: str) -> str:
    k = k.split("|")[1]
    return variants.title(k) if "~" in k else " + ".join(title(x) for x in k.split("+"))


def _place(k: str) -> str:
    return KIND[k.split("|")[0]]


def _best(e: Engine, kind: str | int, n: int, pool: str) -> str:
    """The best of one kind. While few have twenty trades, five are enough to be shown."""
    c = e.combos
    least = LEAST if c.count(kind, LEAST, pool) >= n or kind in (4, 5, 6) else 5
    x, bar = c.best(n, kind, least, pool), hurdle(c.count("", least, pool))
    if not x:
        return "Not enough closed trades yet."
    return table(["Strategy" if kind == "form" else "Combination", "Result", "Trades", "Won", "Average", "Certainty", "More than luck?"],
                 [[_what(k), rs(p.done), p.trades, f"{p.won / p.trades:.0%}", f"{p.mean:+.2f}", f"{p.sure:.1f} of {bar:.1f}", "yes, so far" if p.sure > bar and p.trades >= LEAST else "not shown"] for k, p in x], (0, 6))


def small(e: Engine, pool: str) -> list[str]:
    """The strategies in all their forms and the combinations, in one kind of market."""
    c, forms = e.combos, [p for _, p in e.combos.every("form", pool) if p.trades]
    out = [f"## All {len(variants.ALL):,} strategies in this market", "", f"{len(forms):,} have closed a trade here: {sum(p.done > 0 for p in forms):,} are ahead, {sum(p.done < 0 for p in forms):,} behind.", "", _best(e, "form", 12, pool), ""]
    ways = [(x, [p for k, p in c.every("form", pool) if k.split("~")[2] == x]) for x in variants.EXITS]
    if forms:
        out += ["By their way out:", "", table(["Way out", "Trades", "Won", "Average"], [[{"plain": "own target", "quick": "near target", "run": "stop follows the price", "lock": "premium lock"}[x], f"{(n := sum(p.trades for p in ps)):,}", share(sum(p.won for p in ps), n), f"{sum(p.r for p in ps) / max(1, n):+.3f}"] for x, ps in ways]), ""]
    out += ["## Combinations in this market", "", f"With a closed trade: {c.count(2, 1, pool):,} pairs, {c.count(3, 1, pool):,} triples. With at least {LEAST} trades: " + ", ".join(f"{c.count(n, LEAST, pool):,} of {WORDS[n]}" for n in WORDS) + ".", ""]
    for n in WORDS:
        x = _best(e, n, 6, pool)
        if x.startswith("|"):
            out += [f"**The best of {WORDS[n]}**", "", x, ""]
    return out


def _named(e: Engine) -> list[str]:
    c = e.combos
    if not c.named:
        return [f"On the evening of {NAMED:%d %B} the best {NAMES} strategies and the best {NAMES} combinations of each kind of market are named. From then on they are counted anew. Only that shows whether one is good or was lucky.", ""]
    now = {k: c.since(k) for k in c.named}
    return [f"## The real test: named on {NAMED:%d %B}", "", "The best strategies and combinations of each kind of market were chosen by their results until then. Only the days after that count here.", "",
            table(["Name", "Market", "Before", "Since then", "Trades", "Won", "Average"], [[_what(k), _place(k), rs(c.named[k][0]), rs(p.done), p.trades, share(p.won, p.trades), f"{p.mean:+.2f}" if p.trades else "–"] for k, p in now.items()], (0, 1)), "",
            f"All together since then: {rs(sum(p.done for p in now.values()))} in {sum(p.trades for p in now.values())} trades.", ""]


def small_rows(e: Engine, kind: str) -> str:
    """The list of all forms, or of all combinations with at least five trades."""
    out = [("strategy,candles,way_out,confirmed" if kind == "form" else "combination,strategies") + ",market,result,trades,won,average,certainty\n"]
    for k, p in sorted(e.combos.every(kind), key=lambda x: (-round(x[1].done, 2), x[0])):
        if p.trades >= (1 if kind == "form" else 5):
            pool, name = k.split("|")
            a = name.split("~")
            head = f"{a[0]},{a[1]},{a[2]},{'yes' if len(a) > 3 else 'no'}" if kind == "form" else f"{name},{name.count('+') + 1}"
            out.append(f"{head},{pool},{p.done:.2f},{p.trades},{p.won},{p.mean:.4f},{p.sure:.3f}\n")
    return "".join(out)


def signal_rows(e: Engine) -> str:
    out = ["id,strategy,candles,confirmed,market,side,contract,lots,time,option_price,planned_loss,result_own_target,result_near_target,result_following_stop,result_premium_lock,market_outside,nifty_outside,agreed\n"]
    for x in e.log.values():
        n = x[-1]
        out.append(f"{x[0]},{x[1]},{SPEEDS[x[2]] or 'usual'},{'yes' if x[3] else 'no'},{x[4]},{'call' if x[5] > 0 else 'put'},{x[6]},{x[7]},{ist(x[8]):%Y-%m-%d %H:%M:%S},{x[9]:.2f},{x[10]:.2f},{n.get('plain', '')},{n.get('quick', '')},{n.get('run', '')},{n.get('lock', '')},{','.join(map(str, x[11:13])) if len(x) > 13 else ','},{' '.join(x[-2])}\n")
    return "".join(out)


def _extremes(rows: dict[str, list[float]], least: int = FEW) -> tuple[str, str]:
    """The idea that earned most and the one that lost most in one market, with a few trades at least."""
    x = sorted(((v[5], k) for k, v in rows.items() if k in KEYS and v[3] >= least), reverse=True)
    say = lambda p: f"{title(p[1])} {rs(p[0])} ({rows[p[1]][3]} trades)"  # noqa: E731
    return (say(x[0]) if x and x[0][0] > 0 else "–", say(x[-1]) if x and x[-1][0] < 0 else "–")


def _pool_rows(per: dict, pool: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for m in INSIDE[pool]:
        for k, v in per.get(m, {}).items():
            out[k] = [a + b for a, b in zip(out.get(k, [0] * 7), v)]
    return out


def _singles(e: Engine, pools: tuple[str, ...], now: float) -> str:
    per, rows = e.so_far(), []
    for p in pools:
        for m in INSIDE[p]:
            x = {k: v for k, v in per.get(m, {}).items() if k in KEYS}
            n, r, _, trades, won, net, costs = (sum(v[i] for v in x.values()) for i in range(7))
            held = sum((q.group == "stock") if m == "stocks" else q.market == m for (w, _), a in e.accounts.items() if w in KEYS for q in a.open)
            best, worst = _extremes(x, 3)
            rows.append([f"**{SINGLE[m]}**", trades, share(won, trades), rs(net), rs(costs, False), n, f"{r / n:+.2f}" if n else "–", held, best, worst])
    return table(["Market", "Trades", "Won", "Result", "Costs", "Signals", "Average signal", "Open now", "Best idea here", "Worst idea here"], rows, (0, 8, 9))


def _differ(e: Engine) -> list[str]:
    """Ideas that earn in one kind of market and lose in another."""
    per, rows = e.so_far(), []
    x = {p: _pool_rows(per, p) for p in POOLS}
    for k in KEYS:
        v = {p: x[p][k][5] for p in POOLS if k in x[p] and x[p][k][3] >= FEW}
        if len(v) > 1 and max(v.values()) > 0 > min(v.values()):
            rows.append((max(v.values()) - min(v.values()), k, v))
    rows.sort(key=lambda r: (-round(r[0], 2), r[1]))
    if not rows:
        return []
    return ["## Ideas that suit one market and not another", "", f"With at least {FEW} trades in each market shown. This is why each kind of market has its own model and its own ranking.", "",
            table(["Idea", *(KIND[p] for p in POOLS), "Works better in"], [[title(k), *(f"{rs(v[p])} ({x[p][k][3]} trades)" if p in v else "–" for p in POOLS), KIND[max(v, key=lambda p: v[p])]] for _, k, v in rows[:15]], (0, 4)), ""]


def _model_line(e: Engine, who: str) -> str:
    a, brain, pool, like = e.accounts[who, "all"], e.brains[who], OWN[who], TASTE[who]
    know = (f"It follows a signal if it expects at least {BAR:.0%} of the risk after costs." if brain.ready
            else f"It has seen {brain.days} of the {DAYS} market days that it needs. Until then it follows only what at least {WORDS[like.mates + 1]} strategies say within 15 minutes, with half the risk.")
    return (f"**{rs(a.value, False)}** of {rs(CAPITAL, False)} ({rs(a.value - CAPITAL)}), {a.trades} closed trades, {a.won} won, {len(a.open)} open. It learns only from {KIND[pool].replace('Comm', 'comm').replace('Cryp', 'cryp')}. {know} "
            f"It takes only signals of {' and '.join(CANDLE[s] for s in like.candles)} candles{' that go with the trend of the last hours' if like.trend else ''}, and none whose costs eat more than {like.dear:.0%} of the stop."
            + (f" It follows the first {len(FIRST)} ideas for this market. The {len(SECOND)} that came from 31 December on run with their own accounts and first have to show something here." if like.ideas == FIRST else
               f" It follows only these {len(like.ideas)} ideas, chosen for this market on old prices: {', '.join(sorted(title(k) for k in like.ideas))}." if like.ideas else ""))


def _extra_line(e: Engine, who: str) -> str:
    a, n, known = e.accounts[who, "all"], e.nifty, sum(m.way is not None for m in e.markets.values())
    where = "not known yet" if not known or e.markets.get("NIFTY") is None or e.markets["NIFTY"].way is None else {1: "above it", -1: "below it", 0: "inside it"}[n]
    return (f"**{title(who)}** (since 2 January 2027, paper only, beside the model): {rs(a.value, False)} of {rs(CAPITAL, False)} ({rs(a.value - CAPITAL)}), {a.trades} closed trades, {a.won} won, {len(a.open)} open. "
            f"It does not learn. It takes signals of any idea with long candles and costs up to {TASTE[who].dear:.0%} of the stop, but only while the market itself and NIFTY have left their usual range for this time of the day in the direction of the trade. NIFTY now: {where}.")


def _setups(e: Engine, pools: tuple[str, ...]) -> str:
    """The owner's setup, one line for each account."""
    rows = []
    for k, p in BEST.items():
        if p in pools:
            a, twin = e.accounts[k, "all"], e.accounts.get((f"{k} fixed", "all"))
            rows.append([SETUPS[k], f"**{rs(a.value, False)}**", rs(a.value - CAPITAL), a.trades, share(a.won, a.trades), rs(a.done / a.trades) if a.trades else "–", f"{rs(twin.done)} ({share(twin.won, twin.trades)} won)" if twin and twin.trades else "–", len(a.open)])
    return table(["Account", "Now", "Result", "Trades", "Won", "Average trade", "The same trades with a stop that does not climb", "Open"], rows)


def _setup(e: Engine, pool: str) -> list[str]:
    """Everything about the owner's setup in one kind of market."""
    who = [k for k, p in BEST.items() if p == pool]
    g = {"india": "index", "commodity": "mcx", "crypto": "crypto"}[pool]
    need = f"{NEED[g]:g} times the usual volume of this time of the day" + (f" (stocks {NEED['stock']:g} times)" if pool == "india" else "")
    out = ["## Your setup: few best trades", "", _setups(e, (pool,)), "",
           f"**Entry on the {FRAME[g]}-minute candle:** it must close beyond a strong level, with at least {need}. The market and the one that leads it have left their usual range for this time of the day, and there is room to the next level. Order book, buyers and sellers in a hurry and open interest decide together with the volume how many lots. At most {A_DAY} trades a day in each account, twice as many lots when all signs agree. "
           "Once the option is well ahead, the stop goes to the buying price plus ₹2 and climbs in steps of ₹2. Support and resistance: [levels.md](levels.md). Rules and old results: [SETUP.md](../../blob/main/docs/SETUP.md).", ""]
    for k in who:
        out += _holding(e.accounts[k, "all"])
    done = [t for t in e.trades if t.who in who]
    if done:
        out += ["Closed today:", "", _trades(done[::-1]), ""]
    notes = [n for n in e.setup.notes if (m := e.markets.get(n[1])) is not None and POOL[m.group] == pool]
    if notes:
        out += ["The latest strong levels that broke:", "", table(["When", "Market", "Side", "What came of it"], [[f"{ist(t):%d %b %H:%M}", SINGLE.get(k, k), "up" if s > 0 else "down", w] for t, k, s, w in notes[::-1][:12]], (0, 1, 2, 3)), ""]
    return out


def _near(e: Engine, key: str, price: float, n: int = 4) -> tuple[list, list]:
    x = strong(e.maps[key][2]) if key in e.maps else []
    return sorted((l for l in x if l[0] > price), key=lambda l: l[0])[:n], sorted((l for l in x if l[0] <= price), key=lambda l: -l[0])[:n]


def levels_page(e: Engine, now: float) -> str:
    """Support and resistance around the price of now."""
    say = lambda x: f"{x[0]:,.2f} ({x[1]}, {x[2]})".replace(".00 ", " ")  # noqa: E731
    out = ["# Support and resistance", "", f"Written {ist(now):%d %b %Y %H:%M}, India time. [Back to the overview](README.md)", "",
           "Drawn from the day candles of three years, the 4-hour candles of 90 days and the 1-hour candles of 30 days, without today. Commodities: as long as the contract of now is traded. In brackets: how many day candles turned there, and how many candles of all three kinds. "
           "The strongest of the four nearest is printed bold. On old prices a real level was not broken more often or more clearly than an invented one, so a level alone is no reason to buy.", ""]
    rows, stocks = [], []
    for k, x in sorted(e.maps.items(), key=lambda x: (x[0] not in SINGLE, x[0])):
        m = e.markets.get(k)
        x[3] = m.price if m is not None and m.price else x[3]              # a closed market keeps its last price
        up, down = _near(e, k, x[3])
        bold = lambda xs: ", ".join(f"**{say(x)}**" if x[2] == max(y[2] for y in xs) else say(x) for x in xs) or "none"  # noqa: E731
        (rows if k in SINGLE else stocks).append([SINGLE.get(k, k), f"{x[3]:,.2f}", bold(down), bold(up), f"{x[1]:,.2f}"])
    head = ["Market", "Price", "Support, the nearest first", "Resistance, the nearest first", "Usual size of a day"]
    out += [table(head, rows, (0, 2, 3)), ""] if rows else ["No market is loaded now.", ""]
    if stocks:
        out += [f"## Stocks ({len(stocks)})", "", table(head, stocks, (0, 2, 3)), ""]
    return "\n".join(out)


def _holding(a) -> list[str]:
    return ["Open: " + "; ".join(f"{p.contract.symbol} ({title(p.rule)}, since {ist(p.ts):%H:%M}, {rs((p.last - p.pay) * p.contract.worth * p.lots)})" for p in a.open) + ".", ""] if a.open else []


def page(e: Engine, now: float, pool: str) -> str:
    """One kind of market, with everything that belongs to it and nothing else."""
    who = f"model {pool}"
    a, x, brain = e.accounts[who, "all"], _sums(e, pool), e.brains[who]
    coin = next((r for r in x if r["control"]), None)
    real = [r for r in x if not r["control"]]
    shown = ("indices", "stocks") if pool == "india" else INSIDE[pool]
    def inside(r: dict, m: str) -> str:
        v = [y for k, y in r["inside"].items() if y and (k == m or (m == "indices" and k != "stocks"))]
        return rs(sum(y[5] for y in v)) if sum(y[3] for y in v) else "–"
    out = [f"# {KIND[pool]}: results of this market only", "", f"Written {ist(now):%d %b %Y %H:%M}, India time. Paper money only. [Back to the overview](README.md)", "",
           *_setup(e, pool), "## The model of this market", "", _model_line(e, who), "", *_holding(a)]
    for k in (k for k, p in EXTRA.items() if p == pool):
        out += [_extra_line(e, k), "", *_holding(e.accounts[k, "all"])]
    mine = [t for t in e.trades if t.who == who or EXTRA.get(t.who) == pool]
    if mine:
        out += ["Closed today:", "", _trades(mine[::-1][:25]), ""]
    up, down = brain.lessons()
    if brain.days and (up or down):
        out += ["What it has learned so far about a signal here. Better: " + ", ".join(f"{k} ({v:+.2f})" for k, v in up[:5]) + ". Worse: " + ", ".join(f"{k} ({v:+.2f})" for k, v in down[:5]) + ".", ""]
    out += ["## Each market", "", _singles(e, (pool,), now), "",
            "## The ideas, ranked for this market", "", f"With usual candles and their own target, each with its own {rs(CAPITAL, False)} for this market. Results after costs, closed trades. "
            f"{sum(r['total'] > 0 for r in real)} of {len(real)} are ahead." + (f" Yardstick: the coin flip made {rs(coin['total'])} in {coin['trades']} trades here." if coin else ""), "",
            table(["", "Idea", *(SINGLE.get(m, m.capitalize()) for m in shown), "Together", "Today", "Trades", "Won", "Costs", "Signals", "Average signal", "Weight in this model"],
                  [[i, title(r["key"]), *(inside(r, m) for m in shown), f"**{rs(r['total'])}**", rs(r["today"]), r["trades"], share(r["won"], r["trades"]), rs(r["costs"], False), r["signals"], f"{r['mean']:+.2f}" if r["mean"] is not None else "–",
                    f"{brain.weight[r['key']]:.2f}" if r["key"] in brain.weight else "–"] for i, r in enumerate((r for r in x if r["trades"] or r["signals"]), 1)], (1,)), "",
            *(["Nothing to say here yet, neither signal nor trade: " + ", ".join(title(r["key"]) for r in quiet) + ".", ""] if (quiet := [r for r in x if not r["trades"] and not r["signals"]]) else [])]
    good, bad = situations(e, pool)
    say = lambda rows: table(["Idea", "Situation", "Signals", "Won", "Average"], [[title(k), s.split(": ", 1)[1], n, f"{w:.0%}", f"{r:+.2f}"] for k, s, n, r, w in rows], (0, 1))  # noqa: E731
    if good or bad:
        out += ["## Which idea wins in which situation", "", *([say(good), ""] if good else []), *(["Where they lose most:", "", say(bad), ""] if bad else []), "A pair with fewer than 50 signals proves nothing.", ""]
    out += small(e, pool)
    if e.history:
        out += ["## Day by day", "", table(["Day", "Signals", "Trades", "Won", "All ideas", "Best", "Worst", "Model"], [_day(h["markets"][pool] | {"day": h["day"]}) for h in reversed(e.history) if pool in h.get("markets", {})], (0, 5, 6)), ""]
    rest = [t for t in e.trades if t.who not in MODELS and POOL[t.group] == pool]
    if rest:
        out += [f"## Trades closed today ({len(rest)}, the latest 40)", "", _trades(rest[::-1][:40]), ""]
    return "\n".join([*out, "---", WORDING, ""])


WORDING = ("*Average signal* and *Average*: in units of the money at risk, after costs; every signal of the finished days is followed to its end, also when the account had no room for it. *Certainty*: how clearly the average lies above zero. "
           "The number after \"of\" is what the luckiest of so many worthless strategies would reach; below it, a result is no better than luck. *Weight*: rises after a day with profit in this market, falls after a day with loss; 1 is the middle. This is not financial advice.")


def front(e: Engine, now: float, state: dict[str, str], last_day: str, running: bool = True) -> str:
    m, x, held = e.accounts[MODEL, "all"], _sums(e), sum(len(a.open) for (k, _), a in e.accounts.items() if k not in TWIN)
    coin = next((r for r in x if r["control"]), None)
    real = [r for r in x if not r["control"]]
    out = ["# Option strategy league: six months on live prices with paper money", "",
           f"Written {ist(now):%d %b %Y %H:%M}, India time. Began {ist(e.began):%d %b %H:%M}, runs until {last_day}. **Paper money only. Options are only bought, never sold short.**", ""]
    if not running:
        out += ["**The test is over.**", ""]
    per, rows = e.so_far(), []
    for who, pool in OWN.items():
        a, y = e.accounts[who, "all"], {k: v for k, v in _pool_rows(per, pool).items() if k in KEYS}
        trades, won, net = (sum(v[i] for v in y.values()) for i in (3, 4, 5))
        best, worst = _extremes(y)
        rows.append([f"**[{KIND[pool]}]({PAGES[pool]})**", f"**{rs(a.value, False)}**", f"{a.trades} ({a.won} won)", rs(net), f"{trades} ({share(won, trades)} won)", best, worst])
    out += ["## Your setup: few best trades", "", "Since 2 January: support and resistance from three years, entry when a 15-minute candle (crypto: 30 minutes) closes beyond one with enough volume, the right time, more lots when everything agrees, and a stop that climbs in steps of ₹2. Each account began with ₹50,000. "
            "The rules, and how they did on old prices: [SETUP.md](../../blob/main/docs/SETUP.md). The map of levels: [levels.md](levels.md).", "", _setups(e, POOLS), ""]
    out += ["## Three kinds of market, kept apart", "", "Since 31 December each has its own model with its own ₹50,000, its own accounts for every strategy and its own ranking. A model learns only from its own markets. Click on a market for its page.", "",
            table(["Market", "Its own model", "Model's trades", "All ideas together", "Their trades", "Best idea here", "Worst idea here"], rows, (0, 5, 6)), "",
            "## Each single market", "", "Results of all ideas after costs.", "", _singles(e, POOLS, now), "",
            f"- The first model, one for everything, goes on for comparison: {rs(m.value, False)} of {rs(CAPITAL, False)} ({rs(m.value - CAPITAL)}), {m.trades} closed trades, {m.won} won, {len(m.open)} open.",
            *(f"- {title(k)}, a test of the market condition for {KIND[p]}: {rs(e.accounts[k, 'all'].value, False)} of {rs(CAPITAL, False)}, {e.accounts[k, 'all'].trades} closed trades, {e.accounts[k, 'all'].won} won." for k, p in EXTRA.items()),
            f"- {sum(r['total'] > 0 for r in real)} of {len(real)} ideas are ahead over all markets. Together they closed {sum(r['trades'] for r in real)} trades, {held} positions are open now. In all forms they make {len(variants.ALL):,} strategies.",
            f"- Yardstick: the coin flip made {rs(coin['total'])} in {coin['trades']} trades. A strategy that is not clearly better than this has shown nothing." if coin else None,
            f"- Nobody but the first model buys when the costs eat more than {DEAR:.0%} of the stop. All changes and their reasons: [CHANGES.md](../../blob/main/docs/CHANGES.md).",
            "- Income tax on profits is not deducted. It comes into the monthly reports.",
            "- Data: " + "; ".join(f"{k}: {v}" for k, v in state.items()) + ".", ""]
    out += _differ(e)
    out += ["## All ideas over the three markets", "", "With usual candles and their own target. Each has ₹50,000 for each kind of market. All results after costs, closed trades.", "",
            table(["", "Idea", *(KIND[p] for p in POOLS), "Together", "Today", "Trades", "Won", "Costs"],
                  [[i, title(r["key"]), *(rs(r["by"][p].done) if p in r["by"] and r["by"][p].trades else "–" for p in POOLS), f"**{rs(r['total'])}**", rs(r["today"]), r["trades"], share(r["won"], r["trades"]), rs(r["costs"], False)] for i, r in enumerate(x, 1)], (1,)), ""]
    ideas = len(KEYS)
    out += [f"## The {len(variants.ALL):,} strategies and their combinations", "",
            f"Each of the {ideas} ideas runs with usual, short and long candles, with four ways out (its own target; a near target that wins often but little; a stop that follows the price; the premium lock, which keeps two thirds of a good gain), and once more only when at least two of these agree: larger trend, high volume, orders on the same side.", "",
            f"From {ideas} ideas {sum(comb(ideas, n) for n in range(2, 7)):,} combinations of two to six are possible. One buys when all its strategies want the same side of the same market within 15 minutes. Pairs and triples are followed live. "
            f"Those of four, five and six are counted from the list of signals every hour, if they have traded at least {LEAST} times" + ("." if e.combos.full else "; there are so many that only the most frequent ones of each size are counted."), "",
            "The best ones of each market stand on its page. All of them, once a day: [strategies.csv](strategies.csv) and [combinations.csv](combinations.csv). Every signal with its four results: folder [signals](signals).", "", *_named(e)]
    if e.history:
        out += ["## Day by day", "", "Result of all ideas, and in brackets of the market's own model.", "", table(["Day", *(KIND[p] for p in POOLS), "First model"], [[h["day"], *(f"{rs(sum(v for k, v in h['markets'][p]['money'].items() if k in KEYS))} ({rs(h['markets'][p]['model'])})" if h.get("markets") else "–" for p in POOLS), f"{rs(h['model'])} ({h['model_trades']} trades)"] for h in reversed(e.history)]), "",
                "One page for each day: folder [days](days).", ""]
    mine = [t for t in e.trades if t.who == MODEL]
    if mine or m.open:
        out += [f"## The first model today, {e.day:%d %B}", "", *([_trades(mine[::-1][:25]), ""] if mine else []), *_holding(m)]
    if e.said:
        out += ["Why signals were not bought today: " + ", ".join(f"{k} ({n})" for k, n in e.said.most_common(6)) + ".", ""]
    if e.errors:
        out += [f"Faults: {sum(e.errors.values())}, the last one: {e.last_error}", ""]
    return "\n".join([*(l for l in out if l is not None), "---", "The rules of every strategy and where the ideas come from: [docs](../../tree/main/docs). Even six months cannot prove a strategy: with so many of them, the best one is partly the luckiest one. This is not financial advice.", ""])


def _day(h: dict) -> list:
    money = {k: v for k, v in h["money"].items() if k in KEYS}
    a, b = (max(money, key=lambda k: (money[k], k)), min(money, key=lambda k: (money[k], k))) if money else (None, None)
    return [h["day"], h["signals"], h["trades"], share(h["won"], h["trades"]), rs(sum(money.values())), f"{title(a)} {rs(money[a])}" if a else "–", f"{title(b)} {rs(money[b])}" if b else "–", f"{rs(h['model'])} ({h['model_trades']} trades, {rs(h['value'], False)})"]


def day_page(e: Engine, line: dict) -> str:
    """Written once at the end of a day, before the next one begins."""
    out = [f"# {line['day']}", "", f"{line['signals']} signals finished, {line['trades']} trades of the strategies closed. The first model closed {line['model_trades']} ({rs(line['model'])}, account {rs(line['value'], False)}).", ""]
    for who, pool in OWN.items():
        h = line["markets"][pool]
        out += [f"# {KIND[pool]}", "", f"{h['signals']} signals finished, {h['trades']} trades of the ideas closed: {rs(sum(v for k, v in h['money'].items() if k in KEYS))}. The model of this market closed {h['model_trades']} ({rs(h['model'])}, account {rs(h['value'], False)}).", ""]
        count = Counter(t.who for t in e.trades if POOL[t.group] == pool)
        f: dict[str, list[float]] = {}
        say: dict[str, list[float]] = {}
        for x in e.finished:
            if POOL[x.group] == pool:
                f.setdefault(x.rule, []).append(x.r)
                if not RULES[x.rule].control:
                    say.setdefault(x.say, []).append(x.r)
        keys = sorted((k for k in RULES if (k, pool) in e.accounts and (k in f or count[k])), key=lambda k: (-h["money"].get(k, 0.0), k))
        if keys:
            out += [table(["Idea", "Result", "Trades", "Signals", "Average signal", "Weight before", "Weight after"],
                          [[title(k), rs(h["money"].get(k, 0.0)), count[k], len(f.get(k, [])), f"{np.mean(f[k]):+.2f}" if k in f else "–", h["before"].get(k, "–"), h["weight"].get(k, "–")] for k in keys]), ""]
        rows = sorted(((s, len(r), float(np.mean(r))) for s, r in say.items() if len(r) >= 8), key=lambda r: (-round(r[2], 4), r[0]))
        if rows:
            out += ["The day's situations, all ideas together:", "", table(["Situation", "Signals", "Average"], [[s, n, f"{r:+.2f}"] for s, n, r in rows]), ""]
        for head, ts in ((title(who), [t for t in e.trades if t.who == who]), ("All trades of the ideas", [t for t in e.trades if t.who not in MODELS and POOL[t.group] == pool])):
            if ts:
                out += [f"## {head}", "", _trades(ts), ""]
    mine = [t for t in e.trades if t.who in BEST]
    if mine:
        out += ["# Your setup: few best trades", "", _trades(mine), ""]
    ts = [t for t in e.trades if t.who == MODEL]
    return "\n".join(out + ([f"# {title(MODEL)}", "", _trades(ts), ""] if ts else []))


HEAD = "id,who,strategy,market,group,side,contract,lots,time_in,time_out,market_in,market_out,option_in,option_out,costs,result,planned_loss,closed_by,expected_by_model,why\n"


def rows(ts: list[Trade]) -> str:
    q = lambda s: '"' + str(s).replace('"', "'") + '"'  # noqa: E731
    return "".join(f"{t.id},{t.who},{t.rule},{t.market},{t.group},{'call' if t.side > 0 else 'put'},{q(t.contract)},{t.lots},{ist(t.ts_in):%Y-%m-%d %H:%M:%S},{ist(t.ts_out):%Y-%m-%d %H:%M:%S},{t.spot_in:.2f},{t.spot_out:.2f},"
                   f"{t.pay:.2f},{t.got:.2f},{t.costs:.2f},{t.net:.2f},{t.risk:.2f},{t.reason},{'' if t.guess is None else round(t.guess, 3)},{q(t.why)}\n" for t in ts)
