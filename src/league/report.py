"""The report in plain words: who earned what, in which situation, and what the model learned."""
from __future__ import annotations

from collections import Counter
from math import comb

import numpy as np

from . import variants
from .accounts import BETTER, CAPITAL, MODEL, MODELS, Trade
from .clock import ist
from .combos import LEAST, NAMED, hurdle
from .engine import DEAR, Engine
from .market import SPEEDS
from .model import BAR, DAYS, KEYS
from .strategies import RULES


def rs(x: float, sign: bool = True) -> str:
    x = round(x)
    return ("+" if x > 0 and sign else "−" if x < 0 else "") + f"₹{abs(x):,}"


def table(head: list[str], rows: list[list], left: tuple[int, ...] = (0,)) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" if i in left else "---:" for i in range(len(head))) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows])


def title(k: str) -> str:
    return RULES[k].name if k in RULES else "The improved model" if k == BETTER else "The first model"


def _sums(e: Engine) -> list[dict]:
    out = []
    today = Counter()
    for t in e.trades:
        today[t.who] += t.net
    for k, r in RULES.items():
        a, b = e.accounts.get((k, "india")), e.accounts.get((k, "world"))
        n = e.total.get(k, [0, 0.0, 0])
        out.append(dict(key=k, india=a, world=b, total=sum(x.done for x in (a, b) if x), trades=sum(x.trades for x in (a, b) if x), won=sum(x.won for x in (a, b) if x), costs=sum(x.costs for x in (a, b) if x),
                        today=today[k], signals=n[0], mean=n[1] / n[0] if n[0] else None, control=r.control))
    return sorted(out, key=lambda x: (-round(x["total"], 2), x["key"]))


def _trades(ts: list[Trade]) -> str:
    rows = [[f"{ist(t.ts_in):%d %b %H:%M}", f"{ist(t.ts_out):%H:%M}", title(t.rule), t.contract, t.lots, f"{t.pay:g} → {t.got:.2f}", t.reason, rs(t.net), t.why] for t in ts]
    head = ["In", "Out", "Strategy", "Contract", "Lots", "Option price", "Closed by", "Result", "Why"]
    return table(head, rows, (0, 1, 2, 3, 6, 8))


def situations(e: Engine, least: int = 15) -> tuple[list, list]:
    """The best and the worst pairs of strategy and situation, with enough signals to look at."""
    rows = [(k, s, n, total / n, won / n) for k, x in e.table.items() if k in KEYS for s, (n, total, won) in x.items() if n >= least]
    rows.sort(key=lambda r: (-round(r[3], 4), r[0], r[1]))
    return [r for r in rows if r[3] > 0][:12], [r for r in rows[::-1] if r[3] < 0][:8]


WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def _what(k: str) -> str:
    k = k.split("|")[1]
    return variants.title(k) if "~" in k else " + ".join(title(x) for x in k.split("+"))


def _place(k: str) -> str:
    return "India" if k.startswith("india") else "World"


def _best(e: Engine, kind: str | int, n: int) -> str:
    """The best of one kind. While few have twenty trades, five are enough to be shown."""
    c = e.combos
    least = LEAST if c.count(kind, LEAST) >= n or kind in (4, 5, 6) else 5
    x, bar = c.best(n, kind, least), hurdle(c.count("", least))
    if not x:
        return "Not enough closed trades yet."
    return table(["Strategy" if kind == "form" else "Combination", "Money", "Result", "Trades", "Won", "Average", "Certainty", "More than luck?"],
                 [[_what(k), _place(k), rs(p.done), p.trades, f"{p.won / p.trades:.0%}", f"{p.mean:+.2f}", f"{p.sure:.1f} of {bar:.1f}", "yes, so far" if p.sure > bar and p.trades >= LEAST else "not shown"] for k, p in x], (0, 1, 7))


def small(e: Engine) -> list[str]:
    """The strategies in all their forms, the combinations, and the test against luck."""
    c, ideas = e.combos, len(KEYS)
    forms = [p for _, p in c.every("form") if p.trades]
    out = [f"## All {len(variants.ALL):,} strategies", "",
           f"Each of the {ideas} ideas runs with usual, short and long candles, with three ways out (its own target; a near target that wins often but little; a stop that follows the price), "
           "and once more only when at least two of these agree: larger trend, high volume, orders on the same side. Each has ₹50,000 for India and ₹50,000 for commodities and crypto.", "",
           f"{len(forms):,} accounts have closed a trade: {sum(p.done > 0 for p in forms):,} are ahead, {sum(p.done < 0 for p in forms):,} behind.", "", _best(e, "form", 15), ""]
    ways = [(x, [p for k, p in c.every("form") if k.split("~")[2] == x]) for x in variants.EXITS]
    rows = [[{"plain": "own target", "quick": "near target", "run": "stop follows the price"}[x], f"{sum(p.trades for p in ps):,}", f"{sum(p.won for p in ps) / max(1, sum(p.trades for p in ps)):.0%}", f"{sum(p.r for p in ps) / max(1, sum(p.trades for p in ps)):+.3f}"] for x, ps in ways]
    if forms:
        out += ["All strategies by their way out:", "", table(["Way out", "Trades", "Won", "Average"], rows), "", "A high share of won trades is not the same as a gain: the average decides.", ""]
    out += ["## Combinations of two to six strategies", "",
            f"From {ideas} ideas {sum(comb(ideas, n) for n in range(2, 7)):,} combinations are possible. One buys when all its strategies want the same side of the same market within 15 minutes, with its own ₹50,000 and ₹50,000. "
            f"Pairs and triples are followed live. Those of four, five and six are counted from the list of signals every hour, if they have traded at least {LEAST} times"
            + ("." if c.full else "; there are so many that only the most frequent ones of each size are counted."), "",
            f"With a closed trade: {c.count(2):,} pairs, {c.count(3):,} triples. With at least {LEAST} trades: " + ", ".join(f"{c.count(n, LEAST):,} of {WORDS[n]}" for n in WORDS) + ".", ""]
    for n in WORDS:
        x = _best(e, n, 8)
        if x.startswith("|"):
            out += [f"**The best of {WORDS[n]}**", "", x, ""]
    out += ["*Average*: in units of the planned loss, after costs. *Certainty*: how clearly the average lies above zero. The number after \"of\" is what the luckiest of so many worthless strategies would reach. Below it, a result is no better than luck.", ""]
    if c.named:
        now = {k: c.since(k) for k in c.named}
        out += [f"## The real test: named on {NAMED:%d %B}", "", "The best twenty strategies and the best twenty combinations were chosen by their results until then. Only the days after that count here.", "",
                table(["Name", "Money", "Before", "Since then", "Trades", "Won", "Average"],
                      [[_what(k), _place(k), rs(c.named[k][0]), rs(p.done), p.trades, f"{p.won / p.trades:.0%}" if p.trades else "–", f"{p.mean:+.2f}" if p.trades else "–"] for k, p in now.items()], (0, 1)), "",
                f"All together since then: {rs(sum(p.done for p in now.values()))} in {sum(p.trades for p in now.values())} trades.", ""]
    else:
        out += [f"On the evening of {NAMED:%d %B} the best twenty strategies and the best twenty combinations are named. From then on they are counted anew. Only that shows whether one is good or was lucky.", ""]
    out += ["All of them, once a day: [strategies.csv](strategies.csv) and [combinations.csv](combinations.csv). Every signal with its three results: folder [signals](signals).", ""]
    return out


def small_rows(e: Engine, kind: str) -> str:
    """The list of all forms, or of all combinations with at least five trades."""
    out = [("strategy,candles,way_out,confirmed" if kind == "form" else "combination,strategies") + ",money,result,trades,won,average,certainty\n"]
    for k, p in sorted(e.combos.every(kind), key=lambda x: (-round(x[1].done, 2), x[0])):
        if p.trades >= (1 if kind == "form" else 5):
            pool, name = k.split("|")
            a = name.split("~")
            head = f"{a[0]},{a[1]},{a[2]},{'yes' if len(a) > 3 else 'no'}" if kind == "form" else f"{name},{name.count('+') + 1}"
            out.append(f"{head},{pool},{p.done:.2f},{p.trades},{p.won},{p.mean:.4f},{p.sure:.3f}\n")
    return "".join(out)


def signal_rows(e: Engine) -> str:
    out = ["id,strategy,candles,confirmed,market,side,contract,lots,time,option_price,planned_loss,result_own_target,result_near_target,result_following_stop,agreed\n"]
    for x in e.log.values():
        n = x[-1]
        out.append(f"{x[0]},{x[1]},{SPEEDS[x[2]] or 'usual'},{'yes' if x[3] else 'no'},{x[4]},{'call' if x[5] > 0 else 'put'},{x[6]},{x[7]},{ist(x[8]):%Y-%m-%d %H:%M:%S},{x[9]:.2f},{x[10]:.2f},{n.get('plain', '')},{n.get('quick', '')},{n.get('run', '')},{' '.join(x[-2])}\n")
    return "".join(out)


def front(e: Engine, now: float, state: dict[str, str], last_day: str, running: bool = True) -> str:
    m, new, x, held = e.accounts[MODEL, "all"], e.accounts[BETTER, "all"], _sums(e), sum(len(a.open) for a in e.accounts.values())
    coin = next((r for r in x if r["control"]), None)
    real = [r for r in x if not r["control"]]
    out = ["# Option strategy league: one month on live prices with paper money", "",
           f"Written {ist(now):%d %b %Y %H:%M}, India time. Began {ist(e.began):%d %b %H:%M}, runs until {last_day}. **Paper money only. Options are only bought, never sold short.**", "",
           f"- **The improved model, since 31 December: {rs(new.value, False)}** of {rs(CAPITAL, False)} ({rs(new.value - CAPITAL)}), {new.trades} closed trades, {new.won} won, {len(new.open)} open.",
           f"- The first model, unchanged for comparison: {rs(m.value, False)} of {rs(CAPITAL, False)} ({rs(m.value - CAPITAL)}), {m.trades} closed trades, {m.won} won, {len(m.open)} open.",
           f"- {sum(r['total'] > 0 for r in real)} of {len(real)} ideas are ahead. Together they closed {sum(r['trades'] for r in real)} trades, {held} positions are open now. In all forms they make {len(variants.ALL):,} strategies, see below.",
           f"- Yardstick: the coin flip made {rs(coin['total'])} in {coin['trades']} trades. A strategy that is not clearly better than this has shown nothing." if coin else "",
           f"- Learned so far: {e.model.seen:,} finished signals on {e.model.days} days. " + (f"The improved model follows a signal if it expects at least {BAR:.0%} of the risk after costs." if e.better.ready else f"Until it has seen {DAYS} days, the improved model follows only what at least two strategies say within 15 minutes, with half the risk."),
           f"- Since 31 December nobody but the first model buys when the costs eat more than {DEAR:.0%} of the stop. Why, and what else was changed: [CHANGES.md](../../blob/main/docs/CHANGES.md).",
           "- Data: " + "; ".join(f"{k}: {v}" for k, v in state.items()) + ".", ""]
    if not running:
        out.insert(3, "**The month is over.**\n")
    out += ["## The ideas", "", "With usual candles and their own target. Each has ₹50,000 for Indian stocks and indices and ₹50,000 for commodities and crypto. All results after costs, closed trades.", "",
            table(["", "Strategy", "Stocks, indices", "Commodities, crypto", "Together", "Today", "Trades", "Won", "Costs", "All signals", "Average signal", "Model's weight"],
                  [[i, title(r["key"]), rs(r["india"].done) if r["india"] else "–", rs(r["world"].done) if r["world"] else "–", f"**{rs(r['total'])}**", rs(r["today"]), r["trades"], f"{r['won'] / r['trades']:.0%}" if r["trades"] else "–",
                    rs(r["costs"], False), r["signals"], f"{r['mean']:+.2f}" if r["mean"] is not None else "–", f"{e.model.weight[r['key']]:.2f}" if r["key"] in e.model.weight else "–"] for i, r in enumerate(x, 1)], (1,)), "",
            "*All signals*: every signal of the finished days is followed to its end, also when the account had no room for it. *Average signal*: in units of the money at risk, after costs. *Weight*: rises after a day with profit, falls after a day with loss; 1 is the middle.", ""]
    good, bad = situations(e)
    out += ["## Which strategy wins in which situation", ""]
    if good or bad:
        say = lambda rows: table(["Strategy", "Market and situation", "Signals", "Won", "Average"], [[title(k), s, n, f"{w:.0%}", f"{r:+.2f}"] for k, s, n, r, w in rows], (0, 1))  # noqa: E731
        out += [say(good), "", "And where they lose most:", "", say(bad), "", "With so many pairs, some look good by luck alone. A pair with fewer than 50 signals proves nothing.", ""]
    else:
        out += ["Not enough finished signals yet. This table fills after each day.", ""]
    out += small(e)
    up, down = e.better.lessons()
    if e.model.days and (up or down):
        out += ["## What the model has learned", "", "What the improved model has learned about a signal, whatever the strategy. Better: " + ", ".join(f"{k} ({v:+.2f})" for k, v in up[:5]) + ". Worse: " + ", ".join(f"{k} ({v:+.2f})" for k, v in down[:5]) + ".", ""]
    if e.history:
        out += ["## Day by day", "", table(["Day", "Signals", "Trades", "All strategies", "Best", "Worst", "Improved model", "First model"], [_day(h) for h in reversed(e.history)], (0, 4, 5)), "", "One page for each day: folder [days](days).", ""]
    mine, rest = {k: [t for t in e.trades if t.who == k] for k in MODELS}, [t for t in e.trades if t.who not in MODELS]
    out += [f"## Today, {e.day:%d %B}", ""]
    for k, a in ((BETTER, new), (MODEL, m)):
        if mine[k] or a.open:
            out += [f"**{title(k)}**", ""]
        if mine[k]:
            out += [_trades(mine[k][::-1][:25]), ""]
        if a.open:
            out += ["Open: " + "; ".join(f"{p.contract.symbol} ({title(p.rule)}, since {ist(p.ts):%H:%M}, {rs((p.last - p.pay) * p.contract.worth * p.lots)})" for p in a.open) + ".", ""]
    if rest:
        out += [f"**The strategies' trades** ({len(rest)} closed today, the latest 40)", "", _trades(rest[::-1][:40]), ""]
    if not any(mine.values()) and not rest:
        out += ["No closed trades yet.", ""]
    if e.said:
        out += ["Why signals were not bought today: " + ", ".join(f"{k} ({n})" for k, n in e.said.most_common(6)) + ".", ""]
    if e.errors:
        out += [f"Faults: {sum(e.errors.values())}, the last one: {e.last_error}", ""]
    return "\n".join([*(l for l in out if l is not None), "---", "The rules of every strategy and where the ideas come from: [docs](../../tree/main/docs). One month cannot prove a strategy: with so many of them, the best one is partly the luckiest one. This is not financial advice.", ""])


def _day(h: dict) -> list:
    money = {k: v for k, v in h["money"].items() if k in KEYS}
    a, b = (max(money, key=lambda k: (money[k], k)), min(money, key=lambda k: (money[k], k))) if money else (None, None)
    return [h["day"], h["signals"], h["trades"], rs(sum(money.values())), f"{title(a)} {rs(money[a])}" if a else "–", f"{title(b)} {rs(money[b])}" if b else "–", f"{rs(h['better'])} ({h['better_trades']})" if "better" in h else "–", f"{rs(h['model'])} ({h['model_trades']})"]


def day_page(e: Engine, line: dict) -> str:
    """Written once at the end of a day, before the next one begins."""
    out = [f"# {line['day']}", "", f"{line['signals']} signals finished, {line['trades']} trades of the strategies closed, the improved model closed {line['better_trades']} ({rs(line['better'])}, account {rs(line['better_value'], False)}), the first model {line['model_trades']} ({rs(line['model'])}, account {rs(line['value'], False)}).", "",
           "## Result of each strategy, and the model's weight before and after", ""]
    count = Counter(t.who for t in e.trades)
    f: dict[str, list[float]] = {}
    for x in e.finished:
        f.setdefault(x.rule, []).append(x.r)
    keys = sorted(RULES, key=lambda k: (-line["money"].get(k, 0.0), k))
    out += [table(["Strategy", "Result", "Trades", "Signals", "Average signal", "Weight before", "Weight after"],
                  [[title(k), rs(line["money"].get(k, 0.0)), count[k], len(f.get(k, [])), f"{np.mean(f[k]):+.2f}" if k in f else "–", line["before"].get(k, "–"), line["weight"].get(k, "–")] for k in keys]), ""]
    say: dict[tuple[str, str], list[float]] = {}
    for x in e.finished:
        if not RULES[x.rule].control:
            say.setdefault((x.group, x.say), []).append(x.r)
    rows = sorted(((g, s, len(r), float(np.mean(r))) for (g, s), r in say.items() if len(r) >= 8), key=lambda r: (-round(r[3], 4), r[0], r[1]))
    if rows:
        out += ["## The day's situations, all strategies together", "", table(["Market", "Situation", "Signals", "Average"], [[g, s, n, f"{r:+.2f}"] for g, s, n, r in rows], (0, 1)), ""]
    for head, ts in ((title(BETTER), [t for t in e.trades if t.who == BETTER]), (title(MODEL), [t for t in e.trades if t.who == MODEL]), ("All trades of the strategies", [t for t in e.trades if t.who not in MODELS])):
        if ts:
            out += [f"## {head}", "", _trades(ts), ""]
    return "\n".join(out)


HEAD = "id,who,strategy,market,group,side,contract,lots,time_in,time_out,market_in,market_out,option_in,option_out,costs,result,planned_loss,closed_by,expected_by_model,why\n"


def rows(ts: list[Trade]) -> str:
    q = lambda s: '"' + str(s).replace('"', "'") + '"'  # noqa: E731
    return "".join(f"{t.id},{t.who},{t.rule},{t.market},{t.group},{'call' if t.side > 0 else 'put'},{q(t.contract)},{t.lots},{ist(t.ts_in):%Y-%m-%d %H:%M:%S},{ist(t.ts_out):%Y-%m-%d %H:%M:%S},{t.spot_in:.2f},{t.spot_out:.2f},"
                   f"{t.pay:.2f},{t.got:.2f},{t.costs:.2f},{t.net:.2f},{t.risk:.2f},{t.reason},{'' if t.guess is None else round(t.guess, 3)},{q(t.why)}\n" for t in ts)
