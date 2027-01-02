import gzip
import json
import lzma
from collections import defaultdict
from datetime import date, datetime, timedelta

import numpy as np
import pytest
from sim import Sim

from league import data, report
from league.accounts import CAPITAL, MODEL, MODELS, Account, opened, selling
from league.clock import IST, at, close_all, is_open, may_enter, new_york, session
from league.engine import Engine, Followed
from league.market import Bar, Frame, Market, volume_by_price
from league.model import FACTS, KEYS, Model
from league.news import News, tone
from league.options import Choice, Contract, Quote, charge, choose, walk
from league.run import close_day, load, part_end, save
from league.strategies import RULES

DAY = date(2026, 12, 30)


def ts(d, h, m=0):
    return datetime(d.year, d.month, d.day, h, m, tzinfo=IST).timestamp()


def days(n, last=DAY):
    out, d = [], last
    while len(out) < n:
        if d.weekday() < 5 and d != date(2026, 12, 25):
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


def walk_prices(seed, group, start, size, n=9):
    """A made market with trends and quiet times. The same seed gives the same prices."""
    r, out, p = np.random.default_rng(seed), [], start
    if group == "crypto":
        t0, times = ts(DAY, 5, 30) - n * 86400, None
        times = [t0 + 60 * i for i in range(int((ts(DAY, 23, 0) - t0) // 60))]
    else:
        a, b = ((9, 0), (23, 30)) if group == "mcx" else ((9, 15), (15, 30))
        times = [t for d in days(n) for t in range(int(ts(d, *a)), int(ts(d, *b)), 60)]
    push, oi = 0.0, 1e6
    for i, t in enumerate(times):
        if i % 45 == 0:
            push = float(r.normal(0, 0.35))
        x = p * (1 + r.normal(push, 1.0, 4).cumsum() * size / 2)
        o, c, v = p, float(x[-1]), float(r.gamma(3, 100) * (1 + 2 * abs(push)))
        oi *= 1 + float(r.normal(0, 0.0004))
        out.append(Bar(float(t), o, max(o, *x), min(o, *x), c, v, v * float(np.clip(0.5 + (c - o) / (8 * size * p), 0, 1)), oi))
        p = c
    return out


GROUPS = {"NIFTY": "index", "RELIANCE": "stock", "TCS": "stock", "CRUDEOIL": "mcx", "BTC": "crypto", "ETH": "crypto"}
START = {"NIFTY": (25000, 2.2e-4), "RELIANCE": (1230, 4e-4), "TCS": (3100, 4e-4), "CRUDEOIL": (7500, 4e-4), "BTC": (49000, 3.5e-4), "ETH": (1540, 5e-4)}


def world(seed=1):
    bars = {k: walk_prices(seed + i, g, *START[k]) for i, (k, g) in enumerate(GROUPS.items())}
    sim = Sim(GROUPS, bars, dict(NIFTY=50, RELIANCE=10, TCS=25, CRUDEOIL=50, BTC=200, ETH=10), dict(NIFTY=65, RELIANCE=500, TCS=175, CRUDEOIL=10, BTC=0.001, ETH=0.01))
    return sim, bars


def play(sim, bars, e, a, b):
    by = defaultdict(dict)
    for k, x in bars.items():
        for m in x:
            if a <= m.t < b:
                by[m.t][k] = m
    for t in sorted(by):
        for now, got in sim.looks(by[t], t):
            e.step(now, {k: v for k, v in got.items() if is_open(GROUPS[k], now)})


def begin(sim, bars, a):
    sim.now = a
    e = Engine(lambda: sim.now)
    for k, x in bars.items():
        e.add(sim, k, GROUPS[k], k, [m for m in x if m.t < a])
    return e


@pytest.fixture(scope="module")
def played():
    sim, bars = world()
    e = begin(sim, bars, ts(DAY, 5, 30))
    play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 23, 0))
    return sim, bars, e


# -- time and candles ---------------------------------------------------------------------------------------------------
def test_market_hours():
    assert is_open("stock", ts(DAY, 9, 15)) and not is_open("stock", ts(DAY, 15, 30)) and not is_open("index", ts(date(2027, 1, 26), 11))
    assert is_open("mcx", ts(DAY, 22)) and is_open("crypto", ts(date(2027, 1, 3), 3)) and not is_open("mcx", ts(date(2027, 1, 3), 11))
    assert not may_enter("stock", ts(DAY, 9, 16)) and may_enter("stock", ts(DAY, 9, 20)) and not may_enter("stock", ts(DAY, 14, 55))
    assert session("crypto", ts(DAY, 3))[0] == DAY - timedelta(days=1) and session("crypto", ts(DAY, 6))[1] == ts(DAY, 5, 30)
    assert close_all("mcx", ts(DAY, 12)) == ts(DAY, 23, 20) and close_all("crypto", ts(DAY, 12)) is None
    assert (new_york(ts(DAY, 21)).hour, new_york(ts(DAY, 21)).minute) == (10, 30) and new_york(datetime(2027, 7, 1, 20, 0, tzinfo=IST).timestamp()).hour == 10


def test_a_part_ends_before_github_stops_it():
    t = ts(DAY, 0)
    for i in range(0, 86400, 300):
        assert 1200 < part_end(t + i) - (t + i) <= 5.6 * 3600 + 1200


def test_live_values_equal_finished_ones():
    """Whatever the forming candle did in between, the finished values do not depend on how often we looked."""
    bars = walk_prices(5, "stock", 500, 5e-4, 4)
    a, b = Market("A", "stock"), Market("A", "stock")
    for x in bars:
        a.minute(x)
        for part in (Bar(x.t, x.o, x.o, x.o, x.o, 0), Bar(x.t, x.o, x.h, x.o, x.h, x.v / 2), x):
            b.minute(part)
    for f in ("f1", "f5", "f15", "f60"):
        p, q = getattr(a, f), getattr(b, f)
        assert p.last == q.last and p.now == q.now and list(p.bars)[-1] == list(q.bars)[-1]
    assert a.vwap == pytest.approx(b.vwap) and a.day.v == pytest.approx(b.day.v) and a.prev.value == b.prev.value


def test_frames_follow_the_market_open():
    m = Market("A", "stock")
    for x in walk_prices(3, "stock", 500, 5e-4, 2):
        m.minute(x)
    assert all((b.t - ts(datetime.fromtimestamp(b.t, IST).date(), 9, 15)) % 900 == 0 for b in m.f15.bars) and len(m.f15.bars) == 49
    b = m.f15.bars[-1]
    ms = [x for x in m.day.minutes if b.t <= x.t < b.t + 900]
    assert (b.o, b.h, b.l, b.c) == (ms[0].o, max(x.h for x in ms), min(x.l for x in ms), ms[-1].c) and b.v == pytest.approx(sum(x.v for x in ms))
    m.ts = m.day.open_at + 3600 * 6
    assert m.first(15) == (max(x.h for x in m.day.minutes[:15]), min(x.l for x in m.day.minutes[:15]))


def test_averages():
    f, xs = Frame(1), [100.0, 101, 103, 102, 105, 104, 108]
    for i, x in enumerate([*xs, 0]):
        f.add(Bar(60 * i, x, x, x, x), 60 * i)
    e = xs[0]
    for x in xs[1:]:
        e += (x - e) * 2 / 10
    assert f.last.e9 == pytest.approx(e) and f.last.rsi2 > 50


def test_volume_by_price():
    bars = [Bar(i, 100, 100.1, 99.9, 100, 10) for i in range(100)] + [Bar(100 + i, 100 + i / 10, 100.1 + i / 10, 100 + i / 10, 100.1 + i / 10, 1) for i in range(30)] + [Bar(200 + i, 103, 103.1, 102.9, 103, 6) for i in range(60)]
    zones, value = volume_by_price([*bars, Bar(900, 104, 104, 104, 104, 1)])
    assert len(zones) == 2 and [z[2] for z in zones] == [True, False] and zones[0][0] < 100 < zones[0][1] and zones[1][0] < 103 < zones[1][1]
    assert value[0] < 100 < value[2] and zones[0][0] <= value[1] <= zones[0][1]


# -- options and accounts -------------------------------------------------------------------------------------------------
def test_charges():
    c = Contract("x", "NIFTY", True, 25000, 0, "nse", 65, 65)
    assert charge(c, 100, 1, 25000, True) == pytest.approx((20 + 0.0003613 * 6500) * 1.18 + 0.00003 * 6500)
    assert charge(c, 100, 1, 25000, False) == pytest.approx((20 + 0.0003613 * 6500) * 1.18 + 0.0015 * 6500)
    d = Contract("C-BTC", "C-BTC", True, 50000, 0, "delta", 0.085, 1, 0.001)
    assert charge(d, 500, 10, 50000, True) == pytest.approx(0.0001 * 50000 * 0.001 * 10 * 1.18 * 85)
    assert charge(d, 1, 10, 50000, True) == pytest.approx(0.035 * 0.001 * 10 * 1.18 * 85)


def test_the_order_book_is_walked():
    rows = [(10.0, 5.0), (10.5, 5.0)]
    assert walk(rows, 5) == 10 and walk(rows, 10) == 10.25 and walk(rows, 11) is None


def test_choice_keeps_the_loss_inside_the_limit():
    now, spot = ts(DAY, 11), 25000.0
    sim, _ = world()
    sim.now, sim.price = now, {"NIFTY": spot}
    cs = sim.contracts("NIFTY", 1, spot, 120, now)
    q = sim.quotes(cs)
    got = choose("index", [(c, q[c.key]) for c in cs], spot, 1, 40, 80, 120, now, 50_000, 2_500)
    assert isinstance(got, Choice) and got.contract.call and got.lots >= 1 and got.loss <= 2_500 and got.gain > got.loss * 0.6 and got.pay * got.contract.worth * got.lots <= 50_000
    assert choose("index", [(c, q[c.key]) for c in cs], spot, 1, 40, 80, 120, now, 1_000, 2_500) == "one lot is too large for the account"
    wide = {k: Quote(x.ts, [(x.bid * 0.9, 100)], [(x.ask * 1.1, 100)]) for k, x in q.items()}
    assert "gap" in choose("index", [(c, wide[c.key]) for c in cs], spot, 1, 40, 80, 120, now, 50_000, 2_500)
    assert choose("index", [], spot, 1, 40, 80, 120, now, 50_000, 2_500) == "no option with a buyer and a seller"
    # 31 December 2026: Bitcoin options were bought with 1 lot, because the best seller had only one
    c = Contract("C-BTC-51000-010127", "C-BTC-51000-010127", True, 51000.0, now + 86400, "delta", 0.085, 1.0, 0.001)
    row = lambda *asks: [(c, Quote(now, [(590.0, 500)], list(asks)))]  # noqa: E731
    assert choose("crypto", row((599.0, 1)), 50900.0, 1, 200, 400, 120, now, 50_000, 2_500) == "too few lots are offered"
    assert choose("crypto", row((599.0, 1), (700.0, 5000)), 50900.0, 1, 200, 400, 120, now, 50_000, 2_500) == "too few lots are offered"       # the others want far more
    got = choose("crypto", row((599.0, 1), (600.0, 5000)), 50900.0, 1, 200, 400, 120, now, 50_000, 2_500)
    assert got.lots > 100 and 1_500 < got.loss <= 2_500 and 599.9 < got.pay < 600


def test_money_is_never_lost_or_made_from_nothing(played):
    _, _, e = played
    assert e.trades and not e.errors
    for a in e.accounts.values():
        ts_ = [t for t in e.trades if (t.who, t.pool) == (a.who, a.pool)]
        assert a.done == pytest.approx(sum(t.net for t in ts_)) and a.trades == len(ts_)
        assert a.cash == pytest.approx(CAPITAL + a.done - sum(p.paid + p.fee for p in a.open)) and a.cash >= 0
        assert len(a.open) <= 3 and len({p.market for p in a.open}) == len(a.open)
    for t in e.trades:
        assert t.risk <= 2_500 and t.net <= 0 or t.got > t.pay
        assert t.net >= -(t.pay * 1e9)
    assert not any(t.group in ("index", "stock") and t.ts_out > ts(DAY, 15, 25) for t in e.trades)              # nothing overnight
    assert not any(p.group in ("index", "stock") for a in e.accounts.values() for p in a.open)
    assert all((t.pool == "india") == (t.group in ("index", "stock")) for t in e.trades if t.who not in MODELS)


def test_no_buyer():
    c = Contract("k", "k", True, 100, 1e12, "nse", 10, 10)
    p = opened(1, "x", "india", "x", "M", "stock", 1, Choice(c, 2, 5.0, 100, 200, 1, .5, .2), 100, 1, 2, 60, 0, "", 1)
    assert selling(p, Quote(0, [(4, 1), (3, 5)]), 1) == 3.5 and selling(p, None, 1) is None
    p.since = 1
    assert selling(p, None, 300) is None and selling(p, None, 700) == pytest.approx(4.0)
    assert selling(p, Quote(0, [(4, 1)]), 1) == pytest.approx((4 + 4 * 0.97) / 2)


def test_day_limit():
    a = Account("x", "india")
    a.day = -5_000
    assert "limit" in a.why_not("M")
    a.day = -4_981                     # on 31 December this account still bought 1 lot with 19 rupees at risk
    assert "limit" in a.why_not("M")
    a.day = -3_900
    assert a.why_not("M") == "" and a.room() == 1_100
    a.day = 0
    a.open = [opened(1, "x", "india", "x", "A", "stock", 1, Choice(Contract("k", "k", True, 100, 1e12, "nse", 10, 10), 2, 5.0, risk, 200, 1, .5, .2), 100, 1, 2, 60, 0, "", 1) for risk in (2_400, 1_700)]
    assert "enough risk" in a.why_not("M")


# -- fixed rules -----------------------------------------------------------------------------------------------------------
def test_same_prices_same_decisions(played):
    sim, bars = world()
    e = begin(sim, bars, ts(DAY, 5, 30))
    play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 23, 0))
    assert [f.__repr__() for f in e.finished] == [f.__repr__() for f in played[2].finished] and [t.net for t in e.trades] == [t.net for t in played[2].trades]


def test_a_restart_changes_nothing_that_is_remembered(played, tmp_path):
    """The program moves to another computer at noon: accounts, open trades and followed signals go on. Finished candles are read again."""
    sim, bars = world()
    noon = ts(DAY, 12, 20)
    e = begin(sim, bars, ts(DAY, 5, 30))
    play(sim, bars, e, ts(DAY, 5, 30), noon)
    save(e, tmp_path, noon, {"India": "ok"}, "29 Jan 2027")
    n = begin(sim, bars, noon)
    assert load(n, tmp_path)
    assert n.pack() == json.loads(json.dumps(e.pack(), default=lambda o: o.item()))
    play(sim, bars, e, noon, ts(DAY, 23, 0))
    play(sim, bars, n, noon, ts(DAY, 23, 0))
    assert len(n.trades) >= 0.9 * len(e.trades) and not n.errors
    for a in n.accounts.values():
        assert a.cash == pytest.approx(CAPITAL + a.done - sum(p.paid + p.fee for p in a.open))


def test_no_strategy_sees_the_future():
    """Cutting off everything after a moment does not change any signal before it."""
    sim, bars = world(7)
    a, cut = ts(DAY, 5, 30), ts(DAY, 13)
    e = begin(sim, bars, a)
    play(sim, bars, e, a, ts(DAY, 18))
    sim2, _ = world(7)
    short = {k: [m for m in x if m.t < cut] for k, x in bars.items()}
    f = begin(sim2, short, a)
    play(sim2, short, f, a, cut)
    mine = lambda e: sorted((x.ts, x.rule, x.market, x.side, x.stop) for x in [*e.finished, *e.following] if x.ts < cut)  # noqa: E731
    assert mine(e) == mine(f) and len(mine(e)) > 30


def test_most_strategies_find_something():
    seen = set()
    for seed in (1, 20, 40):
        sim, bars = world(seed)
        e = begin(sim, bars, ts(DAY, 5, 30))
        play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 22))
        seen |= {f.rule for f in [*e.finished, *e.following]}
        assert not e.errors, e.last_error
    assert len(seen) >= 24, sorted(set(RULES) - seen)


def test_the_leader_of_the_morning_is_bought_only_at_a_quarter_past_eleven():
    from types import SimpleNamespace as S

    from league.engine import FIRST, SECOND
    from league.strategies import Around
    look, top = RULES["leader_1115"].look, Around(leaders=frozenset({"A"}))
    m = lambda since, price, key="A": S(key=key, since_open=since, price=price, vwap=101.0, atr=0.3, atr15=0.6, day=S(o=100.0))  # noqa: E731
    s = look(m(121, 102.0), top)
    assert s.side == 1 and s.stop == pytest.approx(0.9) and s.target == pytest.approx(2.7) and s.minutes == 239
    assert look(m(119, 102.0), top) is None and look(m(126, 102.0), top) is None                     # only then
    assert look(m(121, 102.0, "B"), top) is None and look(m(121, 99.0), top) is None                 # only leaders that are up
    assert "leader_1115" in SECOND and "leader_1115" not in FIRST                                    # the model does not follow it yet
    e = Engine(lambda: 1000.0)
    e.markets = {f"S{i}": S(key=f"S{i}", group="stock", price=100.0 + i / 100, vwap=100.0, ts=1000.0, f1=S(live=True), day=S(o=100.0)) for i in range(120)}
    e.update(1000.0, {})
    assert e.leaders == {"S115", "S116", "S117", "S118", "S119"}
    e.markets.pop("S0"), [e.markets.pop(f"S{i}") for i in range(1, 30)]
    e.update(1000.0, {})
    assert not e.leaders                                                                             # most stocks are missing: no list


def test_a_watched_idea_cannot_touch_the_models(monkeypatch):
    """With an idea that speaks often: it trades in its own account, but the models end the day exactly as if it did not exist."""
    from league import engine
    some = frozenset({"pin_bar", "stoch", "engulfing"})

    def day():
        sim, bars = world(20)
        e = begin(sim, bars, ts(DAY, 5, 30))
        play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 23, 0))
        e.end_day()
        return e
    monkeypatch.setattr(engine, "WATCHED", engine.WATCHED | some)
    a = day()
    asked = engine.ASK
    monkeypatch.setattr(engine, "ASK", {g: [x for x in v if x[0] not in some] for g, v in asked.items()})
    b = day()
    assert {f.rule for f in a.finished} & some and not {f.rule for f in b.finished} & some and any(t.who in some for t in a.trades)
    assert not any(set(f.mates) & some for f in a.finished if f.rule not in some)
    mine = lambda e: [(t.who, t.rule, t.contract, t.ts_in, round(t.net, 2)) for t in e.trades if t.who in engine.MODELS]  # noqa: E731
    assert mine(a) == mine(b) and a.model.weight == b.model.weight and (a.model.a == b.model.a).all()
    assert all(a.brains[k].weight == b.brains[k].weight and (a.brains[k].a == b.brains[k].a).all() for k in a.brains)


def test_the_usual_range_of_the_day():
    i = data.India.__new__(data.India)
    i.markets, i.past = {"NIFTY": dict(chart="NSE_INDEX|Nifty 50", group="index")}, data.Limit((1000, 1))
    rows = []
    for n, d in enumerate(days(18, date(2026, 12, 31))):                      # a day further back was wilder; today must not count
        size = 0.5 if d == date(2026, 12, 31) else 0.02 if n < 3 else 0.004
        rows += [[f"{d}T{9 + (15 + q) // 60:02d}:{(15 + q) % 60:02d}:00+05:30", 100.0, 101, 99, 100 * (1 + size * (q + 15) / 375 * (1 if n % 2 else -1)), 0, 0] for q in range(0, 375, 15)]
    asked = []
    i._get = lambda url, *a: (asked.append(url), json.dumps(dict(data=dict(candles=rows[::-1]))))[1]
    x, y = i.way("NIFTY", ts(date(2026, 12, 31), 10))
    assert "/minutes/15/2026-12-30/" in asked[0] and len(x) == len(y) == 26 and y[0] == 0
    assert y[25] == pytest.approx(0.004, abs=1e-6) and np.interp(187.5, x, y) == pytest.approx(0.002, abs=1e-6)
    rows[:] = rows[-9 * 25:]
    assert i.way("NIFTY", ts(date(2026, 12, 31), 10)) is None                  # too few days
    m = rising()
    assert m.outside == 0 and m.way is None                                   # nothing known, nothing said
    m.way = (np.array([0.0, 375.0]), np.array([0.0, 0.01]))
    wide, top, low = 0.01 * m.since_open / 375, max(m.day.o, m.prev.c), min(m.day.o, m.prev.c)
    for price, want in ((top * (1 + wide) + 1, 1), (top * (1 + wide) - 1, 0), (low * (1 - wide) + 1, 0), (low * (1 - wide) - 1, -1)):
        m.price = price
        m.memo.clear()
        assert m.outside == want


# -- the owner's setup ----------------------------------------------------------------------------------------------------
def test_levels_are_drawn_from_finished_days_only():
    from league.levels import draw, habit, strong, turns
    assert turns([1, 2, 3, 9, 3, 2, 1], [1, 1, 1, 1, 1, 1, 1], 3) == [(3, 9)] and turns([5] * 7, [3, 3, 3, 1, 3, 3, 3], 3) == [(3, 1)]
    d0 = date(2026, 1, 1)
    d = [(d0 + timedelta(days=i), 110.0 if i % 20 == 10 else 105.0 + i * 1e-4, 95.0 if i % 20 == 0 else 100.0 - i * 1e-4, 102.0) for i in range(200)]
    size, x = draw(d, [])
    assert 4.9 < size < 8 and max(x, key=lambda y: y[1])[1] >= 9
    top = next(y for y in x if y[0] == 110.0)
    assert top[1] == top[2] == 10 and strong(x) and strong([[1, 1, 2], [2, 0, 9], [3, 1, 3]]) == [[3, 1, 3]]       # a day candle and three altogether
    assert draw(d[:19], []) is None
    hours = [(d[190][0], k, 120.0 if k == 8 else 101.0 - k / 100, 99.0) for k in range(20)]
    more = [y for y in draw(d, hours)[1] if y[0] > 115]
    assert more and more[0][1] == 0                                              # an hour alone makes no strong level
    rows = [{i: (100.0, 100.0 + (i + 1) / 10) for i in range(25)} for _ in range(12)]
    way, left = habit(rows, 25)
    assert way[1][0] == 0 and way[1][25] == pytest.approx(0.025) and left[1][0] == pytest.approx(0.025) and left[1][25] == 0 and len(way[0]) == len(left[0]) == 26
    assert habit(rows[:9], 25) is None
    round_ = [{i: (100.0, 100.0 + (i % 2)) for i in range(96)} for _ in range(12)]
    assert habit(round_, 96, 32)[1][1][5] == pytest.approx(0.0, abs=1e-9) and len(habit(round_, 96, 32)[1][1]) == 97


def test_the_sources_read_the_candles_for_the_levels():
    i = data.India.__new__(data.India)
    i.markets, i.past = {"NIFTY": dict(chart="NSE_INDEX|Nifty 50", group="index")}, data.Limit((1000, 1))
    asked, now = [], ts(DAY, 10)
    def get(url, *a):
        asked.append(url)
        if "/days/1/" in url:
            rows = [[f"{d}T00:00:00+05:30", 100, 110 if n % 9 == 4 else 105, 95 if n % 9 == 0 else 99, 102, 0, 0] for n, d in enumerate(days(60))]        # the last one is today and must not count
            rows[-1][2] = 500
            if "VIX" in url:
                rows = [[r[0], 12, 13, 11, 12.5 if r[0] < "2026-12-30" else 99, 0, 0] for r in rows]
        else:
            rows = [[f"{d}T{9 + h:02d}:15:00+05:30", 100, 104 + h, 99, 102, 0, 0] for d in days(30) for h in range(7)]
        return json.dumps(dict(data=dict(candles=rows[::-1])))
    i._get = get
    size, x = i.levels("NIFTY", now)
    assert "/days/1/2026-12-29/" in asked[0] and "/hours/1/2026-12-29/" in asked[1] and max(y[0] for y in x) < 120 and size < 20
    assert i.fear(now) == pytest.approx(12.5)
    c = data.Crypto.__new__(data.Crypto)
    def klines(url, *a):
        unit, since = url.split("interval=")[1].split("&")[0], int(url.split("startTime=")[1]) / 1000
        step = {"1d": 86400, "1h": 3600, "15m": 900}[unit]
        t, out = int(-(-since // step)) * step, []
        while t < now and len(out) < 1000:
            out.append([t * 1000, "100", "110" if t // step % 9 == 4 else "105", "95" if t // step % 9 == 0 else "99", "102", "1", (t + step) * 1000 - 1])
            t += step
        return json.dumps(out)
    c._get = klines
    size, x = c.levels("BTC", now)
    assert size > 0 and max(y[1] for y in x) > 30
    way, left = c.habit("BTC", now)
    assert len(way[0]) == 97 and way[1][50] == pytest.approx(0.02)


def test_the_stop_climbs_in_steps_once_the_option_is_ahead():
    from league.accounts import climbed
    c = Contract("k", "NIFTY 25000 CE", True, 25000, 2e9, "nse", 65.0, 65.0)
    a = Account("best index", "india")
    p = opened(1, "best index", "india", "setup", "NIFTY", "index", 1, Choice(c, 2, 150.0, 2600.0, 9000.0, 4.0, 0.5, 0.13), 25000.0, 40.0, 120.0, 200, 0.0, "", 0)
    p.step, p.rise = 2.0, 30.0                                                    # one and a half planned losses of 20 rupees a piece
    a.buy(p)
    for last, floor in ((150, 0), (179.9, 0), (140, 0), (180, 152), (181.9, 152), (182, 154), (190, 162), (170, 162)):
        p.last = last
        hit = climbed(p)
        assert p.floor == pytest.approx(floor) and not hit, (last, p.floor)
    p.last = 162.0
    assert climbed(p)
    t = a.sell(p, 162.0, 25020.0, 60.0, "stop that climbed")
    assert t.net > 0
    q = opened(2, "best stock", "india", "setup", "X", "stock", 1, Choice(c, 1, 1.0, 30.0, 90.0, 4.0, 0.5, 0.13), 100.0, 1.0, 3.0, 200, 0.0, "", 0)
    q.step, q.rise, q.last = 0.02, 0.5, 1.6
    climbed(q)
    assert (q.floor - q.pay) * 65 >= q.fee + charge(c, q.pay, 1, 100.0, False)     # a very cheap option: the first step covers the charges


def broke(jump=60.0, out=True, level=None, extra=(), volume=2500.0):
    """NIFTY at 11:45 AM of a quiet day. The 15-minute candle that has just ended broke a level."""
    m = Market("NIFTY", "index")
    t0, p = date(2026, 12, 31), 25000.0
    for d in days(4, t0):
        for i in range(375 if d < t0 else 151):
            w, late = 4 * np.sin(i / 9), d == t0 and i >= 135
            x = p + 4 + jump * min(15, i - 134) / 15 if late else p + w
            v = volume if late else 1000.0
            m.minute(Bar(ts(d, 9, 15) + i * 60, x, x + 2, x - 2, x, v, 0.6 * v, 1e6))
    m.ts = ts(t0, 11, 45) + 20
    m.way = (np.array([0.0, 375.0]), np.array([0.0005, 0.0005] if out else [0.05, 0.05]))
    m.left, m.size = (np.array([0.0, 375.0]), np.array([0.01, 0.0])), 200.0
    m.levels = [[level or 25030.0, 3, 6], *extra]
    return m


def test_a_plan_needs_the_candle_the_level_the_range_the_volume_and_room():
    from league import setup
    from league.setup import broken, look
    m = broke()
    b = m.f15.bars[-1]
    assert broken(m) == [(1, [25030.0, 3, 6])] and b.t == ts(date(2026, 12, 31), 11, 30) and setup.volume(m, b) == pytest.approx(2.5)
    p, no = look(m, 1, "NIFTY", 1.0, 0.5)
    usual = np.mean([b.range for b in list(m.f15.bars)[-15:-1]])
    assert not no and p.side == 1 and 1.5 * usual <= p.stop <= 5 * usual and p.target == pytest.approx(6 * p.stop)
    assert p.signs["strong candle"] and p.signs["time of the day"] and p.signs["order flow"] and p.signs["other markets"] and p.signs["high volume"] and not p.signs["new positions"] and p.clear
    some = look(broke(volume=1500.0), 1, "NIFTY", 1.0, 0.5)[0]
    assert some is not None and not some.signs["high volume"] and not some.clear
    assert "the volume is too low (0.5 times" in look(broke(volume=500.0), 1, "NIFTY", 1.0, 0.5)[1]
    assert not look(m, 1, "NIFTY", 1.0, 0.0)[0].signs["other markets"]
    assert look(m, 0, "NIFTY", 1.0, 0.5) == (None, "resistance 25030 broke, but NIFTY does not go along")
    assert "inside its usual range" in look(broke(out=False), 1, "NIFTY", 1.0, 0.5)[1]
    near = broke(extra=([b.c + 1.2 * p.stop, 1, 3],))
    assert "too close" in look(near, 1, "NIFTY", 1.0, 0.5)[1]
    far = broke(extra=([b.c + 3 * p.stop, 1, 3],))
    assert look(far, 1, "NIFTY", 1.0, 0.5)[0].target == pytest.approx(3 * p.stop - 0.1 * usual)
    weak = broke()
    weak.levels = [[25030.0, 1, 2]]
    assert look(weak, 1, "NIFTY", 1.0, 0.5) == (None, "")
    m.news = [(m.ts - 600, -1, "war")]
    m.memo.clear()
    assert "news" in look(m, 1, "NIFTY", 1.0, 0.5)[1]
    late = broke()
    late.ts += 60
    assert broken(late) == []                                                     # only the minute after the candle
    assert broken(broke(level=25001.0)) == []                                     # crossed before today: no longer news
    early = Market("NIFTY", "index")                                              # the candle from 9:15 to 9:30 is too early, the next one is not
    for d in days(4, date(2026, 12, 31)):
        for i in range(375 if d < date(2026, 12, 31) else 31):
            x = 25000.0 if d < date(2026, 12, 31) else 25050.0
            early.minute(Bar(ts(d, 9, 15) + i * 60, x, x + 2, x - 2, x, 1000.0, 500.0, 1e6))
        early.ts = ts(d, 9, 30) + 5
    early.levels = [[25030.0, 3, 6]]
    early.ts = ts(date(2026, 12, 31), 9, 45) + 5
    assert broken(early) == []                                                    # it opened above the level: nothing breaks at 9:45
    assert setup.FRAME == {"index": 15, "stock": 15, "mcx": 15, "crypto": 30}


def test_the_setup_buys_climbs_and_leaves_the_rest_alone(monkeypatch):
    from league import setup
    monkeypatch.setattr(setup, "NEED", dict.fromkeys(setup.NEED, 0.5))
    monkeypatch.setattr(setup, "DEAR", dict.fromkeys(setup.DEAR, 0.6))
    from league.accounts import BEST, TWIN
    from league.levels import strong
    def run(known):
        sim, bars = world(20)
        e = begin(sim, bars, ts(DAY, 5, 30))
        for k, m in e.markets.items():
            if known:
                x = [b for b in bars[k] if b.t < ts(DAY, 9, 15)]
                m.levels = [[float(np.round(p, 2)), 2, 5] for p in np.linspace(min(b.l for b in x), max(b.h for b in x), 12)]
                m.size = (max(b.h for b in x) - min(b.l for b in x)) / 4
                m.way = m.left = (np.array([0.0, 1440.0]), np.array([0.001, 0.003]))
                e.maps[k] = [str(session(GROUPS[k], ts(DAY, 9, 20))[0]), m.size, m.levels, m.price]
        play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 23, 0))
        return e
    a, b = run(True), run(False)
    assert not a.errors and not b.errors, a.last_error
    mine = [t for t in a.trades if t.who in BEST]
    assert len(mine) >= 2 and not [t for t in b.trades if t.who in BEST or t.who in TWIN]
    for who in BEST:
        assert sum(t.who == who for t in mine) + len(a.accounts[who, "all"].open) <= 2
        assert a.accounts[who, "all"].cash == pytest.approx(CAPITAL + sum(t.net for t in mine if t.who == who) - sum(p.paid + p.fee for p in a.accounts[who, "all"].open))
    for t in mine:
        w = next((x for x in a.trades if x.who == f"{t.who} fixed" and x.ts_in == t.ts_in), None)
        assert t.risk <= 5000.01 and (w is None or (w.contract == t.contract and w.lots == t.lots and w.ts_out >= t.ts_out))
    new = {*BEST, *TWIN}
    rest = lambda e: [(t.who, t.rule, t.contract, t.ts_in, round(t.net, 2)) for t in e.trades if t.who not in {*new, "model trend", "usual_range"}]  # noqa: E731
    assert rest(a) == rest(b)
    from league import feed
    assert not {x["model"] for x in [*feed.now_held(a)["closed"], *feed.now_held(a)["open"]]} & new
    c = Engine(lambda: ts(DAY, 23))
    c.unpack(json.loads(json.dumps(a.pack(), default=lambda o: o.item())))
    assert c.maps.keys() == a.maps.keys() and c.setup.notes == [list(n) for n in a.setup.notes] and all(c.accounts[w, "all"].cash == pytest.approx(a.accounts[w, "all"].cash) for w in new)
    say = report.front(a, ts(DAY, 23), {}, "x")
    assert "Your setup: few best trades" in say and "Few best trades: crypto" in say and "Your setup" in report.page(a, ts(DAY, 23), "crypto") and "over the night" not in report.page(a, ts(DAY, 23), "crypto")
    assert "| NIFTY 50 |" in report.levels_page(a, ts(DAY, 23)) and "Stocks (2)" in report.levels_page(c, ts(DAY, 23))
    old = a.pack()
    del old["maps"], old["setup"]
    old["accounts"] = [x for x in old["accounts"] if x["who"] not in new]
    d = Engine(lambda: ts(DAY, 23))
    d.unpack(json.loads(json.dumps(old, default=lambda o: o.item())))             # the state of the running test, from before the setup
    assert d.accounts["best index", "all"].cash == CAPITAL and not d.maps
    a.end_day()
    b.end_day()
    assert all(a.brains[k].weight == b.brains[k].weight for k in a.brains) and strong(a.markets["NIFTY"].levels)


def test_nifty_options_are_held_over_the_night_and_sold_in_the_morning():
    from league.clock import next_morning
    assert next_morning("index", ts(date(2027, 1, 1), 15, 12), 5) == ts(date(2027, 1, 4), 9, 20) and next_morning("index", ts(date(2027, 1, 25), 15, 12), 5) == ts(date(2027, 1, 27), 9, 20)
    def run(way, tone=0, step=0.9, back=0.0):
        bars, p = {"NIFTY": []}, 25000.0
        for d in [*days(5, DAY), date(2026, 12, 31)]:
            for i in range(375):
                p += (step if i < 340 else back) if d == DAY else 0.05 * np.sin(i)
                bars["NIFTY"].append(Bar(ts(d, 9, 15) + 60 * i, p, p + 1.5, p - 1.5, p, 1000.0, 500.0, 1e6))
        sim = Sim({"NIFTY": "index"}, bars, {"NIFTY": 50}, {"NIFTY": 65})
        sim.now = ts(DAY, 9)
        e = Engine(lambda: sim.now)
        e.add(sim, "NIFTY", "index", "NIFTY", [b for b in bars["NIFTY"] if b.t < ts(DAY, 9)])
        m = e.markets["NIFTY"]
        m.way, m.left, m.size, m.levels = (np.array([0.0, 375.0]), np.array([0.0, way])), (np.array([0.0, 375.0]), np.array([0.01, 0.0])), 220.0, []
        if tone:
            m.news = [(ts(DAY, 13), tone, "x")]
        for b in bars["NIFTY"]:
            if b.t >= ts(DAY, 15) or ts(DAY, 9) <= b.t < ts(DAY, 15):
                for now, got in sim.looks({"NIFTY": b}, b.t):
                    e.step(now, got)
        return e
    for step, who, other, side in ((0.9, "night", "night puts", 1), (-0.9, "night puts", "night", -1)):
        e = run(0.005, step=step, back=step)
        assert not e.errors, e.last_error
        x = [t for t in e.trades if t.who.startswith("night")]
        assert len(x) == 1 and x[0].who == who and x[0].side == side and x[0].contract.endswith("CE" if side > 0 else "PE"), e.setup.notes
        assert ts(DAY, 15, 10) <= x[0].ts_in < ts(DAY, 15, 18) and ts(date(2026, 12, 31), 9, 20) <= x[0].ts_out < ts(date(2026, 12, 31), 9, 21) and x[0].risk <= 5000.01
        assert not [t for t in e.trades if not t.who.startswith("night") and t.ts_out > ts(DAY, 15, 30) and t.ts_in < ts(DAY, 15, 30)]           # nothing else is held
    night = lambda e: [t for t in e.trades if t.who.startswith("night")]  # noqa: E731
    assert not night(run(0.05)) and not night(run(0.005, -1)) and not night(run(0.005, 1, -0.9, -0.9)) and not night(run(0.005, step=0.9, back=-4.0))


def test_out_of_the_usual_range_is_bought_only_at_the_half_hour():
    from league.patterns import usual_range
    from league.strategies import Around
    m = rising()
    at, top = lambda minute, sec=20: m.day.open_at + minute * 60 + sec, lambda: max(m.day.o, m.prev.c)  # noqa: E731
    m.way = (np.array([0.0, 375.0]), np.array([0.002, 0.002]))
    m.ts, m.price = at(150), top() * 1.002 + 0.5 * m.atr
    s = usual_range(m, Around())
    assert s.side == 1 and s.stop == pytest.approx(3 * m.atr) and s.target == pytest.approx(3 * s.stop) and s.minutes == pytest.approx(359 - m.since_open)
    for minute, good in ((149, False), (151, True), (152, False), (165, False), (29, False), (300, True), (330, False)):
        m.ts = at(minute)
        assert (usual_range(m, Around()) is not None) == good, minute
    m.ts, m.price = at(150), top() * 1.002 - 1
    assert usual_range(m, Around()) is None                                    # inside
    m.ts, m.price = at(150), top() * 1.002 + 5.5 * m.atr
    assert usual_range(m, Around()).stop > 3 * m.atr                           # further out: the stop stays at the edge
    m.ts, m.price = at(150), min(m.day.o, m.prev.c) * 0.998 - m.atr
    s = usual_range(m, Around())
    assert s.side == -1 and s.stop > 0
    m.ts, m.way = at(150), None
    assert usual_range(m, Around()) is None
    b = rising("BANKNIFTY")
    b.way = (np.array([0.0, 375.0]), np.array([0.0, 0.0]))
    b.ts, b.price = at(150), b.price + 20 * b.atr
    assert b.outside == 1 and usual_range(b, Around()) is None                 # only NIFTY: elsewhere it showed nothing


def test_nearly_all_stocks_go_one_way():
    from league.engine import LARGE
    from league.patterns import one_way
    from league.strategies import Around
    e, d = Engine(lambda: ts(DAY, 10, 30) + 10), DAY
    for n, k in enumerate(LARGE):
        m = Market(k, "stock")
        for i in range(76):                                                    # 9:15 to 10:30, and the first look at the candle of 10:30
            p = 100 + (0.1 if n < 27 else -0.1) * (i % 5) * (1 if i >= 70 else -1)
            m.minute(Bar(ts(d, 9, 15) + i * 60, p, p + 0.05, p - 0.05, p, 1000.0, 500.0))
        m.ts = ts(d, 10, 30) + 8
        e.markets[k] = m
    e.update(ts(d, 10, 30) + 10, {})
    assert e.together == pytest.approx(27 / 30) and e.around(e.markets["TCS"]).together == e.together
    for m in e.markets.values():
        m.ts = ts(d, 10, 31) + 30
    e.update(ts(d, 10, 31) + 30, {})
    assert e.together == 0                                                     # only right after the candle
    for k in LARGE[:12]:
        del e.markets[k]
    e.update(ts(d, 10, 30) + 10, {})
    assert e.together == 0                                                     # too few stocks known
    m = rising()                                                               # half past eleven, a little above its open
    m.ts = m.f5.live.t + 20
    s = one_way(m, Around(together=0.9))
    assert (m.price > m.day.o) == (s is not None)
    side = 1 if m.price > m.day.o else -1
    s = one_way(m, Around(together=0.9 * side))
    assert s.side == side and 1.5 * m.atr <= s.stop <= 5 * m.atr and s.target == pytest.approx(3 * s.stop) and s.minutes == pytest.approx(359 - m.since_open)
    assert one_way(m, Around(together=0.84 * side)) is None and one_way(m, Around(together=-0.9 * side)) is None
    m.ts = m.f5.live.t + 90
    assert one_way(m, Around(together=0.9 * side)) is None
    b = rising("BANKNIFTY")
    b.ts = b.f5.live.t + 20
    assert one_way(b, Around(together=0.9 * side)) is None


def test_the_account_for_the_market_condition(monkeypatch):
    """It takes only what goes with the day, and nothing else in the program notices it."""
    from league import engine, feed, report
    from league.accounts import EXTRA

    def day(known):
        sim, bars = world(20)
        e = begin(sim, bars, ts(DAY, 5, 30))
        for k in ("NIFTY", "RELIANCE", "TCS"):
            e.markets[k].way = (np.array([0.0, 375.0]), np.array([0.0, 0.002])) if known else None
        play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 23, 0))
        return e
    a, b = day(True), day(False)
    assert not a.errors and not b.errors
    mine = [t for t in a.trades if t.who == "model trend"]
    by = {f.id: f for f in [*a.finished, *a.following]}
    assert len(mine) >= 2 and not [t for t in b.trades if t.who == "model trend"] and list(EXTRA) == ["model trend"]
    for t in mine:
        f = by[t.signal]
        assert f.out == f.lead == 1 and f.speed == 2 and f.points <= 0.2 * f.stop and t.group in ("index", "stock") and f.rule not in engine.WATCHED
    assert {f.out for f in a.finished if f.group == "stock"} == {-1, 0, 1} and not any(f.out or f.lead for f in b.finished)
    rest = lambda e: [(t.who, t.rule, t.contract, t.ts_in, round(t.net, 2)) for t in e.trades if t.who not in ("model trend", "usual_range")]  # noqa: E731
    assert rest(a) == rest(b)
    assert "model trend" not in {x["model"] for x in feed.now_held(a)["closed"]} and "model trend" not in feed.MODELS
    say = report.page(a, ts(DAY, 23), "india")
    assert "Only with the day's direction" in say and "Only with the day's direction" in report.front(a, ts(DAY, 23), {}, "x") and "Only with the day's direction" not in report.page(a, ts(DAY, 23), "crypto")
    head, *lines = report.signal_rows(a).splitlines()
    assert head.split(",")[-3:] == ["market_outside", "nifty_outside", "agreed"] and all(len(x.split(",")) == len(head.split(",")) for x in lines)
    old = next(iter(a.log))
    a.log[old] = a.log[old][:11] + a.log[old][13:]                             # a line from before 2 January
    assert len(report.signal_rows(a).splitlines()[1].split(",")) == len(head.split(","))
    c = Engine(lambda: ts(DAY, 23))
    c.unpack(json.loads(json.dumps(a.pack())))
    assert c.accounts["model trend", "all"].cash == pytest.approx(a.accounts["model trend", "all"].cash) and len(c.log) == len(a.log)
    a.end_day()
    b.end_day()
    assert all(a.brains[k].weight == b.brains[k].weight for k in a.brains) and a.model.weight == b.model.weight


def rising(key="NIFTY", jump=0.0):
    """Three quiet days that rise a little, and at half past eleven of the third one perhaps a jump within three minutes."""
    m, p, r = Market(key, "index"), 25000.0, np.random.default_rng(5)
    for d in (date(2026, 12, 29), date(2026, 12, 30), date(2026, 12, 31)):
        for i in range(375 if d < date(2026, 12, 31) else 138):
            x = p + 0.08 + float(r.normal(0, 1.5)) + (jump / 3 if d == date(2026, 12, 31) and i >= 135 else 0)
            m.minute(Bar(ts(d, 9, 15) + i * 60, p, max(p, x) + 0.8, min(p, x) - 0.8, x, 1000.0, 500.0))
            p = x
    m.ts = ts(date(2026, 12, 31), 11, 32) + 30
    return m


def test_a_sudden_move_is_bought_only_if_the_way_is_free():
    from league.patterns import sellers_ahead, sudden_move, zone_ahead
    from league.strategies import Around
    m, quiet = rising(jump=36), rising()
    step = lambda k, v: {float(x): v for x in range(24000, 26100, 50)} | k  # noqa: E731
    p, none = m.price, step({}, 100.0)
    far, close = float(round(p / 50) * 50 + 250), float(round((p + 20) / 50) * 50 + 0)
    close = close if close >= p else close + 50
    for x in (m, quiet):
        x.strikes.append((x.ts - 300, step({far: 800.0}, 100.0), none))
        x.strikes.append((x.ts - 20, step({far: 900.0}, 100.0), none))
        x.begun = (step({far: 700.0}, 100.0), none)
    assert zone_ahead(m, 1) > 1 and sudden_move(quiet, Around()) is None
    s = sudden_move(m, Around())
    assert s.side == 1 and s.stop == pytest.approx(1.5 * m.atr) and s.minutes == 120 and f"most open calls at {far:g}" in s.why and "calls +" in s.why and "does not agree" in s.why
    old = m.strikes[-1]
    if abs(close - p) <= 3 * m.atr:                                      # a strike with many calls, or many new ones, close in front of price
        m.strikes[-1] = (old[0], step({close: 2000.0}, 100.0), none)
        assert sudden_move(m, Around()) is None
        m.strikes[-1] = (old[0], step({far: 900.0, close: 500.0}, 100.0), none)
        assert sellers_ahead(m, 1)[1] <= 3 and sudden_move(m, Around()) is None
    m.strikes[-1] = old
    assert sudden_move(m, Around()) is not None
    m.f5.kept["zones1"] = [(p + 0.5 * m.atr, p + 2 * m.atr)]              # an open gap zone half a candle away
    assert zone_ahead(m, 1) == pytest.approx(0.5) and sudden_move(m, Around()) is None
    m.f5.kept.clear()
    m.strikes.clear()
    assert sudden_move(m, Around()) is None                              # without open interest we do not guess


def test_gap_zones_are_found_and_forgotten_once_price_closed_beyond():
    from league.patterns import zone_ahead
    m = rising()
    t = m.f5.bars[-1].t
    m.f5.bars.extend([Bar(t + 300, 25200, 25205, 25190, 25192), Bar(t + 600, 25190, 25190, 25120, 25122), Bar(t + 900, 25120, 25130, 25100, 25105)])
    m.f5._tails.clear(), m.f5.kept.clear()
    m.price = 25105.0
    assert zone_ahead(m, 1) == pytest.approx((25130 - 25105) / m.atr)                 # the gap from 25130 to 25190 is in the way up
    m.f5.bars.append(Bar(t + 1200, 25105, 25230, 25100, 25225))
    m.f5._tails.clear(), m.f5.kept.clear()
    assert zone_ahead(m, 1) > 20                                                      # closed beyond it: no longer in the way


def test_the_premium_lock_keeps_two_thirds_of_a_good_gain():
    from league.accounts import locked
    c = Contract("k", "k", True, 100, 1e12, "nse", 10, 10)
    p = opened(1, "x", "india", "x", "M", "index", 1, Choice(c, 2, 100.0, 400, 800, 1, .5, .2), 100, 1, 2, 60, 0, "", 1)       # 20 pieces, ₹400 at risk: 20 points
    for price, end in ((95, False), (115, False), (101, False), (119, False), (100, False), (121, False), (115, False), (114, True)):
        p.last = price
        assert locked(p) is end, price
    assert p.top == 121
    p.last = 160
    assert not locked(p) and p.top == 160
    p.last = 141
    assert not locked(p)
    p.last = 139.9
    assert locked(p)


def test_an_idea_with_the_premium_lock_has_no_fixed_target(monkeypatch):
    from dataclasses import replace
    for k in ("pin_bar", "orb15", "vwap_pullback", "ema_rest", "engulfing"):
        monkeypatch.setitem(RULES, k, replace(RULES[k], lock=True))
    found = []
    for seed in (20, 40):
        sim, bars = world(seed)
        e = begin(sim, bars, ts(DAY, 5, 30))
        play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 23, 0))
        assert not e.errors, e.last_error
        mine = [t for t in e.trades if RULES[t.rule].lock and t.who == t.rule]
        assert mine and not any(t.reason == "target" for t in mine)
        assert not any(t.reason == "premium lock" for t in e.trades if t.who != t.rule)                # the models keep their own way out
        found += [t for t in mine if t.reason == "premium lock"]
    assert found and all(t.net > 0 for t in found)


def test_open_interest_by_strike_is_remembered_from_the_morning(tmp_path):
    sim, bars = world()
    e = begin(sim, bars, ts(DAY, 10))
    a, b = {24900.0: 5.0, 25000.0: 9.0, 25100.0: 7.0}, {24900.0: 4.0, 25000.0: 3.0, 25100.0: 2.0}
    e.sold(ts(DAY, 9, 20), "NIFTY", a, b)
    assert e.markets["NIFTY"].begun is None                               # too early: the open is not over
    e.sold(ts(DAY, 9, 31), "NIFTY", a, b)
    e.sold(ts(DAY, 9, 36), "NIFTY", {**a, 25100.0: 70.0}, b)
    m = e.markets["NIFTY"]
    assert m.begun == (a, b) and m.strikes[-1][1][25100.0] == 70 and len(m.strikes) == 3
    n = begin(sim, bars, ts(DAY, 12))
    n.unpack(json.loads(json.dumps(e.pack(), default=lambda o: o.item())))
    n.sold(ts(DAY, 12, 5), "NIFTY", {**a, 25100.0: 90.0}, b)
    assert n.markets["NIFTY"].begun == (a, b)                             # also after the program has moved
    n.sold(ts(DAY + timedelta(days=1), 9, 31), "NIFTY", {**a, 25100.0: 1.0}, b)
    assert n.markets["NIFTY"].begun[0][25100.0] == 1                       # a new day begins anew
    for h in range(0, 9):
        e.sold(ts(DAY, 8) + h * 3600, "BTC", {1.0: h, 2.0: h + 1, 3.0: h}, {1.0: 1.0, 2.0: 1.0, 3.0: 1.0})
    assert e.markets["BTC"].begun[0][1.0] == 2                             # six hours before


def falls_and_rests(gap=True, leg=450.0, side=1):
    """15-minute candles like in the owner's chart: a strong fall, a box of three hours, a breakout that leaves a gap."""
    m = Market("NIFTY", "index")
    for d in (date(2026, 12, 28), date(2026, 12, 29)):
        for i in range(375):
            m.minute(Bar(ts(d, 9, 15) + i * 60, 25000, 25004, 24996, 25000 + (i % 2) * 2, 100))
    d, p = date(2026, 12, 30), 25000 + side * leg
    walk = list(np.linspace(p, 25000, 120)) + [25000 + side * (10 if (i // 15) % 2 else -10) for i in range(195)]
    walk += list(np.linspace(25010 if side > 0 else 24990, 25000 + side * 110, 15)) + [25000 + side * (115 if gap else -12)] * 15
    for i, x in enumerate(walk):
        m.minute(Bar(ts(d, 9, 15) + i * 60, x, x + 4, x - 4, x, 100))
    m.ts = ts(d, 9, 15) + len(walk) * 60
    m.minute(Bar(m.ts, x, x + 1, x - 1, x, 10))
    return m


def test_fall_box_gap_is_bought_on_the_first_return():
    from league.patterns import box_gap
    from league.strategies import Around
    for side in (1, -1):
        m = falls_and_rests(side=side)
        m.f15.last.atr = 30.0
        m.f5.last.atr = 30.0
        m.f15.kept.clear()
        assert box_gap(m, Around()) is None                                  # price is still beyond the gap
        found = m.f15.kept["box_gap"]
        assert len(found) == 1 and found[0][0] == side and found[0][3] >= 8 and found[0][4] > 4
        m.price = found[0][1] - side * 5
        zones = m.f15.kept
        zones[f"zones{side}"] = []                                           # no gap in the way: the target is two stops
        s = box_gap(m, Around())
        assert s.side == side and s.stop == pytest.approx(side * (m.price - found[0][2]) + 3) and s.target == 2 * s.stop and "first return" in s.why
        far = m.price + side * 150
        zones[f"zones{side}"] = [(far, far + 9) if side > 0 else (far - 9, far)]
        assert box_gap(m, Around()).target == pytest.approx(150)             # the next gap is the target
        near = m.price + side * 60
        zones[f"zones{side}"] = [(near, near + 9) if side > 0 else (near - 9, near)]
        assert box_gap(m, Around()) is None                                  # not worth the stop
        m.price = found[0][2]
        assert box_gap(m, Around()) is None                                  # already through the box
    for x in (falls_and_rests(gap=False), falls_and_rests(leg=60.0)):
        x.f15.last.atr = 30.0
        x.f15.kept.clear()
        box_gap(x, Around())
        assert not x.f15.kept["box_gap"]


def test_every_signal_is_also_sold_by_the_premium_lock(played):
    from league.variants import EXITS, own_id, title
    sim, bars, e = played
    w = [x for x in e.ways.values() if len(x) == len(EXITS)]
    assert len(EXITS) == 4 and len(w) > 30 and any(x["lock"] != x["plain"] for x in w)
    assert own_id(7, "lock") == "7l" and "premium lock" in title("pin_bar~usual~lock")
    assert any(k.split("~")[2] == "lock" and p.trades for k, p in e.combos.every("form"))
    for m in (e.model, *e.brains.values()):
        m.exits = {"pin_bar lock": [90.0, 30.0], "pin_bar plain": [0.0, 30.0]}
        assert m.way_out("pin_bar") == "plain"                                # the models do not choose it
        m.exits = {}


def test_every_rule_has_a_name_and_a_source():
    text = open("docs/SOURCES.md", encoding="utf-8").read()
    for r in RULES.values():
        assert r.name in text and r.idea in text
    assert sum(r.control for r in RULES.values()) == 1 and len(KEYS) == len(RULES) - 1


# -- the model ----------------------------------------------------------------------------------------------------------------
def lessons(n, good="with 15m trend", seed=3):
    r, out = np.random.default_rng(seed), []
    for i in range(n):
        x = [0.0] * len(FACTS)
        x[FACTS.index(good)] = float(r.choice([-1, 1]))
        x[FACTS.index("volume")] = float(r.uniform(-1, 1))
        out.append(dict(rule=KEYS[i % 5], group="stock", side=1, ts=i * 2000.0, x=x, r=0.5 * x[FACTS.index(good)] + float(r.normal(0, 1)) - 0.1))
    return out


def test_the_model_learns_which_situation_pays():
    m = Model()
    for i in range(5):
        m.learn(lessons(400, seed=i), {KEYS[0]: 2000.0, KEYS[1]: -2000.0})
    with_, against = ([1.0 if k == "with 15m trend" else 0.0 for k in FACTS], [-1.0 if k == "with 15m trend" else 0.0 for k in FACTS])
    assert m.ready and m.score(KEYS[2], "stock", with_) > 0.15 and m.score(KEYS[2], "stock", against) < -0.3
    assert m.weight[KEYS[0]] > 1 > m.weight[KEYS[1]] and m.score(KEYS[0], "stock", with_) > m.score(KEYS[1], "stock", with_)
    assert m.lessons()[0][0][0] == "with 15m trend"


def test_the_model_is_repeatable_and_survives_a_restart():
    a, b = Model(), Model()
    for m in (a, b):
        m.learn(lessons(300), {})
    c = Model.unpack(json.loads(json.dumps(a.pack())))
    x = lessons(1)[0]["x"]
    assert a.expect(KEYS[1], "stock", x) == b.expect(KEYS[1], "stock", x) and c.expect(KEYS[1], "stock", x) == pytest.approx(a.expect(KEYS[1], "stock", x), abs=1e-4)


def test_without_knowledge_it_does_not_trade_on_its_own_judgement():
    m = Model()
    assert not m.ready and m.score(KEYS[0], "stock", [0.0] * len(FACTS)) <= 0


def test_the_end_of_a_day(played, tmp_path):
    sim, bars = world()
    e = begin(sim, bars, ts(DAY, 5, 30))
    play(sim, bars, e, ts(DAY, 5, 30), ts(DAY, 23, 0))
    n, before = len(e.trades), dict(e.model.weight)
    save(e, tmp_path, sim.now, {"India": "ok"}, "29 Jan 2027")
    close_day(e, tmp_path, ts(DAY + timedelta(days=1), 0))
    page, csv = (tmp_path / "days" / "2026-12-30.md").read_text(), (tmp_path / "trades" / "2026-12.csv").read_text()
    assert csv.count("\n") == n + 1 and "Weight before" in page and e.model.weight != before and e.model.days == 1 and e.model.seen > 50
    assert not e.trades and not e.finished and all(a.day == 0 for a in e.accounts.values()) and e.day == DAY + timedelta(days=1)
    front = report.front(e, sim.now, {"India": "ok"}, "29 Jan 2027")
    assert "Day by day" in front and "Three kinds of market, kept apart" in front and "The first model" in front and "Coin flip" in front and "None" not in front
    assert e.history[-1]["money"] and sum(e.history[-1]["money"].values()) == pytest.approx(sum(a.done for a in e.accounts.values() if a.who not in MODELS), abs=0.5)


# -- the data flow ----------------------------------------------------------------------------------------------------------------
def listing():
    end = int(ts(date(2027, 1, 5), 23, 59) * 1000)
    late = int(ts(date(2027, 1, 25), 23, 59) * 1000)
    base = dict(tick_size=5.0, qty_multiplier=1.0)
    nse = [dict(base, segment="NSE_FO", instrument_type=t, underlying_symbol="NIFTY", underlying_type="INDEX", underlying_key="NSE_INDEX|Nifty 50", instrument_key=f"NSE_FO|{t}{k}", trading_symbol=f"NIFTY {k} {t}", strike_price=float(k), lot_size=65, expiry=end)
           for k in range(24800, 25250, 50) for t in ("CE", "PE")]
    nse += [dict(base, segment="NSE_FO", instrument_type=t, underlying_symbol="TCS", underlying_type="EQUITY", underlying_key="NSE_EQ|TCS", instrument_key=f"NSE_FO|T{t}{k}", trading_symbol=f"TCS {k} {t}", strike_price=float(k), lot_size=175, expiry=late) for k in range(3000, 3200, 20) for t in ("CE", "PE")]
    nse += [dict(base, segment="NSE_FO", instrument_type="FUT", underlying_symbol=u, name=n, instrument_key=f"NSE_FO|F{u}", expiry=late, lot_size=1, trading_symbol=u) for u, n in (("NIFTY", "NIFTY"), ("TCS", "TATA CONSULTANCY SERV LT"))]
    nse += [dict(base, segment="NSE_FO", instrument_type="CE", underlying_symbol="011NSETEST", underlying_type="EQUITY", underlying_key="x", instrument_key="x", strike_price=1.0, lot_size=1, expiry=late, trading_symbol="x")]
    mcx = [dict(segment="MCX_FO", instrument_type=t, underlying_symbol=u, underlying_key=f"MCX_FO|{u}F", instrument_key=f"MCX_FO|{u}{t}{k}", trading_symbol=f"{u} {k} {t}", strike_price=float(k), lot_size=q, qty_multiplier=float(q), expiry=int(ts(date(2027, 1, 15), 23, 59) * 1000))
           for u, q in (("CRUDEOIL", 100), ("CRUDEOILM", 10)) for k in range(7300, 7700, 50) for t in ("CE", "PE")]
    return {"NSE": nse, "BSE": [], "MCX": mcx}


def test_open_interest_is_read_first_where_something_happens(tmp_path, monkeypatch):
    from types import SimpleNamespace as S

    from league.run import Runner
    lists, asked = listing(), []

    def get(url, headers=None, tries=3, timeout=12):
        for x, rows in lists.items():
            if url.endswith(f"/{x}.json.gz"):
                return gzip.compress(json.dumps(rows).encode())
        from urllib.parse import unquote
        keys = unquote(url.split("instrument_key=")[1]).split(",")
        asked.append(keys)
        return json.dumps(dict(data={k: dict(instrument_token=k, last_price=50.0, oi=1000.0, depth={}) for k in keys})).encode()
    now = ts(date(2026, 12, 30), 11)
    i = data.India("secret", get)
    i.load(now)
    r = Runner(tmp_path, now + 9999, now + 9999, False)
    r.sources = [i]
    market = lambda g, p, run: S(group=g, price=p, atr=1.0, moved=lambda n: run)  # noqa: E731
    r.e.markets = {"NIFTY": market("index", 25010.0, 0.1), "TCS": market("stock", 3105.0, 0.1), "CRUDEOIL": market("mcx", 7480.0, 0.0)}
    r.read_strikes(now)
    assert set(r.strikes) == {"NIFTY", "TCS", "CRUDEOIL"} and any("|T" in k for x in asked for k in x)       # the first time everything
    r.strikes.clear(), asked.clear()
    r.read_strikes(now + 15)
    assert set(r.strikes) == {"NIFTY", "CRUDEOIL"} and not any("FO|T" in k for x in asked for k in x)       # a quiet stock can wait
    r.e.markets["TCS"] = market("stock", 3105.0, -0.5)
    r.strikes.clear()
    r.read_strikes(now + 30)
    assert set(r.strikes) == {"NIFTY", "TCS", "CRUDEOIL"}                                                   # now it begins to move
    monkeypatch.setattr(i.live, "used", lambda: 0.9)
    r.strikes.clear(), asked.clear()
    r.read_strikes(now + 45)
    assert not asked and not r.strikes                                                                       # close to the limit the prices come first
    r.read_strikes(now + 106)
    assert set(r.strikes) == {"NIFTY", "TCS", "CRUDEOIL"} and "used" in r.state["Open interest by strike"]


def test_the_limit_knows_how_much_of_it_is_used():
    x = data.Limit((100, 1), (10, 60))
    assert x.used() == 0
    for _ in range(4):
        x.wait()
    assert x.used() == pytest.approx(0.4)


def test_india_reads_prices_and_finds_options():
    lists, volume = listing(), {"n": 1000}

    def get(url, headers=None, tries=3, timeout=12):
        for x, rows in lists.items():
            if url.endswith(f"/{x}.json.gz"):
                return gzip.compress(json.dumps(rows).encode())
        assert headers["Authorization"] == "Bearer secret"
        from urllib.parse import unquote
        keys = unquote(url.split("instrument_key=")[1]).split(",")
        price = {"NSE_INDEX|Nifty 50": 25010.0, "NSE_EQ|TCS": 3105.0, "MCX_FO|CRUDEOILF": 7480.0}
        return json.dumps(dict(data={k: dict(instrument_token=k, last_price=price.get(k, 50.0), volume=volume["n"], oi=5e6, total_buy_quantity=300, total_sell_quantity=100,
                                             depth=dict(buy=[dict(price=49.9, quantity=650)], sell=[dict(price=50.0, quantity=1300), dict(price=0, quantity=0)])) for k in keys})).encode()
    i, now = data.India("secret", get), ts(DAY, 11)
    ms = i.load(now)
    assert sorted(ms) == ["CRUDEOIL", "NIFTY", "TCS"] and ms["NIFTY"]["volume"] == "NSE_FO|FNIFTY" and ms["CRUDEOIL"]["chart"] == "MCX_FO|CRUDEOILF"
    i.poll(now, list(ms))
    volume["n"] = 1600
    got = i.poll(now + 5, list(ms))
    assert got["TCS"]["bars"][0].v == 600 and got["TCS"]["book"] == 0.5 and got["TCS"]["bars"][0].oi == 5e6 and got["NIFTY"]["bars"][0].c == 25010
    cs = i.contracts("CRUDEOIL", 1, 7480, 120, now)
    assert {c.worth for c in cs} == {100.0, 10.0} and all(c.call for c in cs) and min(c.strike for c in cs) == 7450
    cs = i.contracts("NIFTY", -1, 25010, 120, now)
    q = i.quotes(cs)[cs[0].key]
    assert max(c.strike for c in cs) == 25050 and q.bids == [(49.9, 10.0)] and q.asks == [(50.0, 20.0)] and cs[0].expiry == ts(date(2027, 1, 5), 15, 30)
    x = i.open_strikes({"TCS": 3105.0, "CRUDEOIL": 7480.0}, now)                       # the open interest by strike, only of the big contract itself
    assert set(x) == {"TCS", "CRUDEOIL"} and len(x["TCS"][0]) == len(x["TCS"][1]) == 10 and set(x["CRUDEOIL"][0].values()) == {5e6}
    assert "secret" not in repr(i.state)


def test_crypto_reads_candles_and_options():
    now = ts(DAY, 11)

    def get(url, headers=None, tries=3, timeout=12):
        if "klines" in url:
            t = int(now // 60 * 60000)
            return json.dumps([[t - 60000 * k, "49000", "49100", "48900", "49050", "12", 0, 0, 0, "9", 0, 0] for k in (2, 1, 0)]).encode()
        if "l2orderbook/C-" in url:
            return json.dumps(dict(result=dict(buy=[dict(price="795", size=50)], sell=[dict(price="806", size=400), dict(price="805", size=1)]))).encode()
        if "l2orderbook" in url:
            return json.dumps(dict(result=dict(buy=[dict(price="49040", size=300)], sell=[dict(price="49060", size=100), dict(price="60000", size=9999)]))).encode()
        if "contract_types" in url:
            return json.dumps(dict(result=[dict(symbol=f"{s}-BTC-{k}-020127", oi_contracts="100", mark_price="800", quotes=dict(best_bid="795", bid_size="50", best_ask="805", ask_size="60")) for s in "CP" for k in (48000, 49000, 50000)])).encode()
        return json.dumps(dict(result=dict(oi="1067"))).encode()
    c = data.Crypto(get)
    got = c.poll(now, ["BTC"])["BTC"]
    assert len(got["bars"]) == 3 and got["bars"][0].buy == 9 and got["book"] == 0.5 and got["bars"][-1].oi == 1067
    cs = c.contracts("BTC", 1, 49050, 120, now)
    assert [x.strike for x in cs] == [48000, 49000, 50000] and cs[0].expiry == ts(date(2027, 1, 2), 17, 30) and cs[0].worth == pytest.approx(0.085)
    q = c.quotes(cs)[cs[0].key]
    assert q.asks == [(805, 1), (806, 400)] and q.bids == [(795, 50)] and q.oi == 100                                  # everyone who waits, not only the best one
    assert data.nearest(c.chain("BTC", 49050, now), 49050)[:6] == (50000, 49000, 100, 100, 200, 200)


def test_news():
    assert tone("Oil prices surge as OPEC cuts output") == 1 and tone("Bitcoin slumps after hack") == -1 and tone("Board meeting on Friday") == 0
    now = ts(DAY, 11)
    when = datetime.fromtimestamp(now - 60).astimezone(IST).strftime("%a, %d %b %Y %H:%M:%S +0530")
    xml = f"<rss><channel><item><title>Reliance Industries bags order worth 900 crore</title><pubDate>{when}</pubDate></item></channel></rss>".encode()
    n = News({"RELIANCE": "Reliance Industries Ltd", "TCS": "Tata Consultancy Services"}, lambda url, *a: xml if "announcements" in url else b"<rss><chan")
    got = n.read(now)
    assert got == [("RELIANCE", 1, "Reliance Industries bags order worth 900 crore")] and n.read(now) == [] and any("ParseError" in w for w in n.wrong)      # a page that is cut off stops nothing


def test_no_way_to_place_an_order():
    import pathlib
    text = "".join(p.read_text() for p in pathlib.Path("src").rglob("*.py")).lower()
    assert "/order" not in text and "place_order" not in text and at(DAY, datetime.min.time()) > 0


def test_what_did_not_answer_at_the_start_is_tried_again(tmp_path, monkeypatch):
    from league import run
    from league.data import Crypto
    calls = {"n": 0}
    good = walk_prices(5, "crypto", 48000, 3.5e-4, 3)

    def history(self, k, now, days=9):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise ConnectionError("no answer")
        return list(good)
    monkeypatch.setattr(Crypto, "history", history)
    monkeypatch.delenv("UPSTOX_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("UPSTOX_ANALYTICS_TOKEN", raising=False)
    r = run.Runner(tmp_path, 9e12, 9e12, False)
    r.prepare()
    assert not r.e.markets and r.state["Without history"] == "2 markets"
    r.again(0.0)
    assert set(r.e.markets) == {"BTC", "ETH"} and "Without history" not in r.state and not r.missing


def test_commodity_hours_on_holidays():
    new_year, holi, normal = date(2027, 1, 1), date(2027, 3, 22), date(2027, 1, 4)
    assert is_open("mcx", ts(new_year, 16, 59)) and not is_open("mcx", ts(new_year, 17)) and close_all("mcx", ts(new_year, 12)) == ts(new_year, 16, 50) and not may_enter("mcx", ts(new_year, 16, 20))
    assert not is_open("mcx", ts(holi, 16, 59)) and is_open("mcx", ts(holi, 17)) and may_enter("mcx", ts(holi, 17, 5)) and session("mcx", ts(holi, 18))[1] == ts(holi, 17)
    assert is_open("mcx", ts(normal, 9)) and is_open("mcx", ts(normal, 23, 29)) and close_all("mcx", ts(normal, 12)) == ts(normal, 23, 20)
    assert is_open("stock", ts(new_year, 10)) and not is_open("stock", ts(holi, 10)) and not is_open("mcx", ts(date(2027, 3, 26), 18))


def test_the_count_of_large_combinations_keeps_within_its_room(monkeypatch):
    """After months the list is long. Then only the most frequent ones are carried on, and never more than fit."""
    import random

    from league import deep
    random.seed(4)
    names = [f"s{i}" for i in range(16)]
    rows = [[i, f"M{i % 9}", 100.0 * i, 100.0 * i + 50, 1000.0, 5000.0, random.uniform(-1000, 1500), i // 40, names[i % 16], random.sample([n for n in names if n != names[i % 16]], 7)] for i in range(1500)]
    everything = deep.search(rows, names, [])
    monkeypatch.setattr(deep, "ROOM", 600 * 188)
    some = deep.search(rows, names, ["s0+s1+s2+s3"])
    assert everything["full"] and not some["full"] and 0 < len(some["best"]) < len(everything["best"]) and "s0+s1+s2+s3" in some["best"]
    assert all(v == everything["best"][k] for k, v in some["best"].items())


def test_a_fault_at_midnight_does_not_end_the_month(tmp_path, monkeypatch):
    from league import run
    e = Engine(lambda: ts(DAY, 23, 59))
    monkeypatch.setattr(e, "end_day", lambda: 1 / 0)
    run.close_day(e, tmp_path, ts(DAY, 23, 59) + 120)
    assert e.errors["the end of the day"] == 1 and e.day > DAY


def test_forms_and_combinations_share_the_same_trades(played):
    from league.variants import ALL
    e = played[-1]
    assert len(ALL) == len(set(ALL)) >= 1000
    signals, kinds = {f.id: f for f in (*e.finished, *e.following)}, set()
    for k, p in e.combos.purses.items():
        assert "coin" not in k and len(p.open) <= 3 and p.won <= p.trades
        kinds.add(k.count("+") + 1 if "~" not in k else k.split("~")[2])
    assert {2, 3, "plain", "quick", "run", "lock"} <= kinds
    assert set(e.combos.holders) <= set(e.own)
    for t, ks in e.combos.holders.items():
        f = signals[int(t.rstrip("qrl"))]
        for k in ks:
            name = k.split("|")[1]
            assert any(x[0] == t for x in e.combos.purses[k].open)
            if "~" in name:
                assert name.split("~")[0] == f.rule and name.split("~")[1] == ("usual", "fast", "slow")[f.speed] and name.split("~")[2][0] == (t[-1] if t[-1] in "qrl" else "p")
            else:
                want = set(name.split("+"))
                assert f.rule in want and want <= {f.rule, *f.mates} and not f.speed


def test_every_way_out_ends(played):
    e = played[-1]
    four = [x[-1] for x in e.log.values() if len(x[-1]) == 4]
    assert len(four) > 30
    won = {k: np.mean([x[k] > 0 for x in four]) for k in ("plain", "quick", "run", "lock")}
    assert won["quick"] > won["plain"]                         # a near target wins more often; that says nothing about the gain
    for o in e.own.values():
        assert (o.far > 0) == (o.exit == "run") and o.risk <= 2500.01


def test_a_combination_needs_the_same_side_and_time(played):
    e = played[-1]
    all_ = {f.id: f for f in (*e.finished, *e.following)}
    for f in all_.values():
        for k in f.mates:
            assert any(g.rule == k and g.market == f.market and g.side == f.side and 0 <= f.ts - g.ts <= 900 for g in all_.values())


def test_luck_among_many():
    from league.combos import Purse, hurdle
    r = np.random.default_rng(1)
    best = []
    for _ in range(20):
        top = 0.0
        for _ in range(2000):
            p = Purse()
            for x in r.normal(0, 1, 30):
                p.close(0, float(x) * 2500, float(x))
            top = max(top, p.sure)
        best.append(top)
    assert hurdle(2000) > np.median(best) - 0.3           # worthless combinations do not pass as good ones
    p = Purse()
    for x in r.normal(0.9, 1, 60):
        p.close(0, float(x) * 2500, float(x))
    assert p.sure > hurdle(2000)


def test_the_best_of_each_market_are_named_once_and_counted_anew():
    from league.combos import NAMED, Combos
    c = Combos()
    for i in range(30):
        for n in range(25):
            c.buy(str(i * 100 + n), "india" if i % 2 else "crypto", [f"orb15+x{i}"], "NIFTY", 2000.0, 10000.0)
            c.close(str(i * 100 + n), 100.0 * i - 500 + n, 2000.0)
    c.new_day(NAMED - timedelta(days=1))
    assert not c.named
    c.new_day(NAMED)
    assert len(c.named) == 20 and sum(k.startswith("crypto|") for k in c.named) == 10 and all(c.since(k).trades == 0 for k in c.named)
    k = next(iter(c.named))
    c.buy("99999", "india", [k.split("|")[1]], "NIFTY", 2000.0, 10000.0)
    c.close("99999", -700.0, 2000.0)
    assert round(c.since(k).done) == -700 and c.since(k).trades == 1
    was = dict(c.named)
    c.new_day(NAMED + timedelta(days=1))
    assert c.named == was
    d = Combos.unpack(json.loads(json.dumps(c.pack())))
    assert d.pack() == json.loads(json.dumps(c.pack()))


def test_the_model_learns_pairs():
    m = Model()
    x = [0.0] * 18
    rows = [dict(rule="orb15", group="index", side=1, ts=i * 1900.0, x=x, mates=["squeeze"] if i % 2 else ["news"], r=0.8 if i % 2 else -0.8) for i in range(400)]
    m.learn(rows, {})
    assert m.score("orb15", "index", x, ["squeeze"]) > 0.1 > m.score("orb15", "index", x, ["news"])
    assert Model.unpack(json.loads(json.dumps(m.pack()))).pack() == m.pack()


def test_four_to_six_together_equal_a_plain_count():
    from itertools import combinations

    from league.deep import play, search
    r = np.random.default_rng(4)
    names = [f"i{n}" for n in range(9)]
    rows = []
    for n in range(500):
        k = [names[i] for i in r.permutation(9)[:int(r.integers(4, 8))]]
        t = n * 1500.0
        rows.append([n, f"m{n % 7}", t, t + float(r.integers(600, 20000)), 2400.0, 12000.0, float(r.normal(0, 2000)), str(int(t // 86400)), k[0], k[1:]])
    got = search(rows, names, [], 20)
    assert got["full"] and set(k.count("+") + 1 for k in got["best"]) >= {4, 5}
    for size in (4, 5, 6):
        for c in combinations(names, size):
            mine = [x for x in rows if x[8] in c and set(c) <= {x[8], *x[9]}]
            if len(mine) >= 20:
                p = play(mine)
                assert got["best"]["+".join(sorted(c))][:3] == [round(p.done, 2), p.trades, p.won]
            else:
                assert "+".join(sorted(c)) not in got["best"]
    assert "+".join(sorted(names[:6])) in search(rows, names, ["+".join(sorted(names[:6]))], 20)["best"] or not any(set(names[:6]) <= {x[8], *x[9]} for x in rows)


def test_knowledge_survives_new_strategies():
    from league.model import FACTS, KEYS, OWN, columns
    m = Model()
    x = [0.0] * len(FACTS)
    m.learn([dict(rule=KEYS[2], group="index", side=1, ts=i * 1900.0, x=x, r=0.9) for i in range(300)], {KEYS[2]: 2500.0})
    d = json.loads(json.dumps(m.pack()))
    gone = [columns(KEYS, list(FACTS)).index(k) for k in (KEYS[-1], *(f"{KEYS[-1]} {o}" for o in OWN))]          # as if the last idea had not existed yet
    keep = [i for i in range(len(d["b"])) if i not in gone]
    d.update(rules=KEYS[:-1], a=[[d["a"][i][j] for j in keep] for i in keep], b=[d["b"][i] for i in keep])
    n = Model.unpack(d)
    assert abs(n.expect(KEYS[2], "index", x)[0] - m.expect(KEYS[2], "index", x)[0]) < 1e-3 and n.weight[KEYS[2]] > 1


def test_short_and_long_candles_are_the_same_prices():
    from league.market import Market
    m = Market("BTC", "crypto")
    for b in walk_prices(3, "crypto", 48000, 3.5e-4, 4):
        m.minute(b)
    m.ts = m.f1.live.t + 59
    fast, slow = m.speeds[1], m.speeds[2]
    assert fast.price == slow.price == m.price and fast.vwap == m.vwap
    assert fast.f5.minutes == 3 and slow.f60.minutes == 120 and fast.atr < m.atr < slow.atr
    one = [b for b in m.f1.bars if m.f10.bars[-1].t <= b.t < m.f10.bars[-1].t + 600]
    assert max(b.h for b in one) == m.f10.bars[-1].h and abs(sum(b.v for b in one) - m.f10.bars[-1].v) < 1e-6


def test_each_kind_of_market_has_its_own_model(played):
    from league.accounts import EXTRA, MODEL, OWN, POOL
    from league.engine import DEAR, TASTE
    e = played[-1]
    signals = {f.id: f for f in (*e.finished, *e.following)}
    assert sorted(OWN.values()) == ["commodity", "crypto", "india"] and (MODEL, "all") in e.accounts and not e.model.cap
    for who, pool in OWN.items():
        for t in [t for t in e.trades if t.who == who] + e.accounts[who, "all"].open:
            f = signals.get(t.signal)
            assert POOL[t.group] == pool and (f is None or f.speed in TASTE[who].candles) and t.risk <= 1250.01      # half size until it has seen five days
        assert e.brains[who].cap
    for (who, pool), a in e.accounts.items():
        assert who in MODELS or all(POOL[p.group] == pool for p in a.open)
    assert DEAR == 0.20
    for who, like in TASTE.items():                                                               # every idea of a list exists and may trade in that market
        groups = [g for g, p in POOL.items() if p == (OWN | EXTRA)[who]]
        assert all(k in RULES and not RULES[k].control and set(groups) & set(RULES[k].groups) for k in like.ideas or ())
        for t in [t for t in e.trades if t.who == who]:
            assert not like.ideas or t.rule in like.ideas


def test_a_model_learns_only_from_its_own_market():
    from league.model import DAY as CAP
    e = Engine(lambda: ts(DAY, 12))
    x = [0.0] * len(FACTS)
    def signal(i, rule, market, group, r):
        return Followed(i, rule, market, group, 1, ts(DAY, 10, i % 60), 100, 1, 2, 0, 0.1, x, "no trend", r, 0)
    good, bad = KEYS[0], KEYS[1]
    e.finished = [signal(i, good, "GOLDM", "mcx", 1.0) for i in range(60)] + [signal(i + 100, good, "BTC", "crypto", -1.0) for i in range(60)] + [signal(i + 200, bad, "BTC", "crypto", 1.0) for i in range(60)]
    line = e.end_day()
    gold, coin, india = (e.brains[f"model {p}"] for p in ("commodity", "crypto", "india"))
    assert gold.expect(good, "mcx", x)[0] > 0.1 > 0 > coin.expect(good, "crypto", x)[0] and coin.expect(bad, "crypto", x)[0] > 0.1
    assert (gold.days, coin.days, india.days, gold.seen, coin.seen) == (1, 1, 0, 60, 120) and gold.cap == CAP       # closed markets: the day does not count
    assert line["markets"]["commodity"]["signals"] == 60 and e.per["GOLDM"][good][:3] == [60, 60.0, 60] and e.per["BTC"][good][1] == -60


def test_the_old_shared_accounts_are_taken_apart(played, tmp_path):
    """31 December 2026: until then commodities and crypto had one account for each strategy."""
    from league.accounts import OWN
    e = played[-1]
    d = json.loads(json.dumps(e.pack(), default=lambda o: o.item()))
    d["version"], d["better"] = 4, d["brains"]["model india"]
    del d["brains"], d["per"]
    world_, keep_ = {}, []
    for a in d["accounts"]:
        if a["who"] in OWN:
            continue
        if a["pool"] in ("commodity", "crypto"):
            w = world_.setdefault(a["who"], dict(who=a["who"], pool="world", cash=50_000.0, done=0.0, trades=0, won=0, costs=0.0, day=0.0, open=[]))
            for k in ("done", "trades", "won", "costs", "day"):
                w[k] += a[k]
            w["cash"] += a["cash"] - 50_000
            w["open"] += [p | {"pool": "world"} for p in a["open"]]
        else:
            keep_.append(a)
    d["accounts"] = [*keep_, *world_.values()]
    for t in d["trades"]:
        t["pool"] = "world" if t["pool"] in ("commodity", "crypto") else t["pool"]
    (tmp_path / "state.json.xz").write_bytes(lzma.compress(json.dumps(d).encode()))
    n = Engine(e.clock)
    assert load(n, tmp_path)
    for k, a in n.accounts.items():
        if k[0] not in OWN:
            b = e.accounts[k]
            assert (a.trades, a.won, len(a.open)) == (b.trades, b.won, len(b.open)) and a.done == pytest.approx(b.done) and a.cash == pytest.approx(b.cash) and a.day == pytest.approx(b.day)
    assert not any(k.startswith("world") for k in n.combos.purses) and all(not n.brains[w].seen for w in ("model commodity", "model crypto"))
    assert "Gold" in report.page(n, e.clock(), "commodity") and "None" not in report.page(n, e.clock(), "commodity")


def test_one_day_cannot_dominate_the_improved_model():
    from league.model import DAY, FACTS, KEYS
    x = [0.0] * len(FACTS)
    x[10] = 1.0                                                                                   # "market with it"
    fall = [dict(rule=KEYS[i % len(KEYS)], group="stock", side=-1, ts=i * 1900.0, x=x, r=1.5) for i in range(12000)]
    usual = [dict(rule=KEYS[i % len(KEYS)], group="stock", side=1 if i % 2 else -1, ts=i * 1900.0, x=x, r=-0.4) for i in range(1000)]
    first, new = Model(), Model(DAY)
    for m in (first, new):
        m.learn(fall, {})
        for _ in range(4):
            m.learn(usual, {})
    assert first.ready and new.ready
    assert first.expect(KEYS[0], "stock", x)[0] > 0.5 > 0.1 > new.expect(KEYS[0], "stock", x)[0]
    calm = first.calmer(DAY)
    assert calm.cap == DAY and calm.days == first.days and abs(calm.a[0, 0] - 12 - DAY) < 1e-6
    assert Model.unpack(json.loads(json.dumps(new.pack()))).cap == DAY


def test_in_markets_open_all_day_a_strategy_speaks_again_in_the_evening():
    from league.engine import AGAIN
    sim, bars = world()
    e = begin(sim, bars, ts(DAY, 5, 30))
    seen = []
    keep = e._ask
    e._ask = lambda m, now: seen.append((m.key, now)) or keep(m, now)
    m = e.markets["BTC"]
    now = ts(DAY, 20, 0)
    r = next(r for r in RULES.values() if "crypto" in r.groups and r.a_day == 2 and not r.control)
    for old, may in ((6 * 3600, False), (AGAIN + 60, True)):
        e.fired[r.key, "BTC"] = [now - old - 60, now - old]
        since = max(m.day.open_at, now - AGAIN)
        assert (sum(t >= since for t in e.fired[r.key, "BTC"]) < r.a_day) is may


# -- the two ideas of 31 December ------------------------------------------------------------------------------------------------
def fake(bars, **k):
    """A market with these finished 5-minute candles and a usual candle size of 10."""
    from types import SimpleNamespace as N
    m = N(atr=10.0, atr15=17.0, walls=None, group="index", **k)
    m.f5 = N(bars=bars[:-1], live=bars[-1], tail=lambda n: bars[:-1][-n:])
    m.price = bars[-1].c
    return m


def touched(low, last, near):
    """Price touches 1000 four times and comes back to `low`. `near`: the volume is right below the line, otherwise at the lows."""
    path = [low, 975, 990, 998] * 1
    out, t = [], 0
    for n in range(11):
        for c in (path if n % 2 == 0 else path[::-1]):
            o = out[-1].c if out else low
            hi, lo = max(o, c) + 1.5, min(o, c) - 1.5
            out.append(Bar(float(t), o, min(hi, 1000.0), lo, c, 500.0 if (c > 985) == near else 20.0))
            t += 300
    for o, h, lo, c in last:
        out.append(Bar(float(t), o, h, lo, c, 50.0))
        t += 300
    return out


def test_volume_under_the_line_decides_break_or_fake():
    from league.strategies import RULES
    look = RULES["line_volume"].look
    real = look(fake(touched(960, [(996, 999, 992, 998), (998, 999, 993, 997), (997, 999, 994, 999), (999, 1004, 998, 1003)], True)), None)
    assert real.side == 1 and "broke a line" in real.why
    assert look(fake(touched(960, [(996, 999, 992, 998), (998, 999, 993, 997), (997, 999, 994, 999), (999, 1004, 998, 1003)], False)), None) is None      # no volume there: do not follow the break
    false = look(fake(touched(960, [(996, 999, 992, 998), (998, 1005, 996, 1003), (1003, 1004, 995, 997), (997, 998, 988, 990)], False)), None)
    assert false.side == -1 and "fake break" in false.why and false.stop >= 1005 - 990 and false.target >= 1.5 * false.stop
    down = [Bar(b.t, 2000 - b.o, 2000 - b.l, 2000 - b.h, 2000 - b.c, b.v) for b in touched(960, [(996, 999, 992, 998), (998, 999, 993, 997), (997, 999, 994, 999), (999, 1004, 998, 1003)], True)]
    assert look(fake(down), None).side == -1                                                                                                         # the same upside down


def test_price_turns_at_the_option_wall():
    from league.strategies import RULES
    look = RULES["wall_turn"].look
    up = [Bar(300.0 * i, 990, 999, 985, 992, 1) for i in range(5)]
    m = fake([*up, Bar(1500.0, 992, 998, 988, 990, 1), Bar(1800.0, 990, 991, 984, 985, 1)])
    assert look(m, None) is None
    m.walls = (1000.0, 900.0, 5.0, 5.0)
    s = look(m, None)
    assert s.side == -1 and s.stop >= 15 and 1.5 * s.stop <= s.target <= 3 * s.stop
    m.walls = (1000.0, 900.0, -5.0, 5.0)              # those who sold calls are leaving: the ceiling is not safe
    assert look(m, None) is None


# -- the 21 ideas of the second search --------------------------------------------------------------------------------------------------
NEW21 = [k for k, r in RULES.items() if r.look.__module__ == "league.patterns"]


def walk_through(sim_bars, groups, mates, only):
    """Every idea is asked once a minute, without waiting times: (idea, market, minute, side)."""
    from league.strategies import Around
    out, ms = [], {k: Market(k, g) for k, g in groups.items()}
    end = ts(DAY, 17, 30)
    for t in sorted({t for x in sim_bars.values() for t in x}):
        for k, m in ms.items():
            if (b := sim_bars[k].get(t)) is not None:
                m.minute(b)
                m.ts = t + 55
                m.walls, m.chain, m.pain = (0.0, 0.0, 0.0, 0.0), (1.0, 1.0, end), m.day.o
        for k, m in ms.items():
            if m.ts != t + 55 or not m.ready or t < ts(DAY, 5, 30) - 2 * 86400:
                continue
            a = Around(None, ms.get(mates.get(k)))
            for r in only:
                if m.group in RULES[r].groups:
                    s = RULES[r].look(m, a)
                    if s:
                        assert s.stop > 0 and s.target >= 1.2 * s.stop - 1e-9 and s.minutes >= 20, (r, s)
                        out.append((r, k, t, s.side))
    return out


def test_new_ideas_upside_down_give_the_opposite_signal():
    """If all prices are turned upside down, buyers become sellers and every signal must become its opposite."""
    _, bars = world(5)
    groups = {"NIFTY": "index", "BTC": "crypto", "ETH": "crypto"}
    x = {"NIFTY": bars["NIFTY"], "BTC": bars["BTC"], "ETH": [Bar(b.t, *(1600 + (p - 49000) * 0.04 + 6 * np.sin(b.t / 5000) for p in (b.o, b.h, b.l, b.c)), b.v, b.buy, b.oi) for b in bars["BTC"]]}
    up = {k: {b.t: b for b in v} for k, v in x.items()}
    mid = {k: v[0].o for k, v in x.items()}
    down = {k: {b.t: Bar(b.t, 2 * mid[k] - b.o, 2 * mid[k] - b.l, 2 * mid[k] - b.h, 2 * mid[k] - b.c, b.v, b.v - b.buy, b.oi) for b in v} for k, v in x.items()}
    only = [k for k in NEW21 if k not in ("thin_zone", "initial_balance", "vcp")]          # these three measure in percent or steps of the price
    a, b = (walk_through(z, groups, {"BTC": "ETH", "ETH": "BTC"}, only) for z in (up, down))
    assert len(a) > 200 and len({r for r, *_ in a}) >= 10
    same = set(a) & {(r, k, t, -side) for r, k, t, side in b}
    assert len(same) >= 0.98 * max(len(a), len(b)), sorted(set(a) - same)[:5]


def candles(path, minutes=5, vol=100.0):
    out, last = [], path[0]
    for i, c in enumerate(path):
        out.append(Bar(300.0 * i * minutes / 5, last, max(last, c) + 1, min(last, c) - 1, c, vol, vol / 2))
        last = c
    return out


def seen_by(rule, bars, price, frame="f5", **k):
    """The idea sees these finished candles, and price is here now."""
    from types import SimpleNamespace as N
    f = lambda b: N(bars=b, live=Bar(1e9, b[-1].c, max(price, b[-1].c), min(price, b[-1].c), price), kept={}, tail=lambda n, b=b: b[-n:], last=N(e50=k.pop("e50", 0.0)), minutes=5)  # noqa: E731
    m = N(atr=10.0, atr15=10.0, price=price, rvol=1.5, ts=0.0, **k)
    m.f5 = m.f15 = f(bars)
    return RULES[rule].look(m, None)


def zigzag(*points):
    """From point to point in even steps: (candle, price), (candle, price), ..."""
    out = []
    for (i, a), (j, b) in zip(points, points[1:]):
        out += [a + (b - a) * n / (j - i) for n in range(j - i)]
    return [*out, points[-1][1]]


def test_shapes_are_recognised():
    falling = zigzag((0, 940), (8, 1000), (16, 950), (24, 990), (32, 942), (40, 980), (50, 935), (59, 966))                     # highs 1000, 990, 980: the line is now at 970
    assert seen_by("trendline", candles(falling), 974).side == 1
    assert seen_by("trendline", candles(falling), 966) is None and seen_by("trendline", candles(falling), 985) is None              # not yet, and too late
    tri = zigzag((0, 960), (6, 1040), (13, 962), (20, 1025), (27, 976), (33, 1012), (39, 1000))
    up, down = seen_by("triangle", candles(tri), 1008), seen_by("triangle", candles(tri), 984)
    assert up.side == 1 and down.side == -1 and up.target > 40
    assert seen_by("wedge", candles(tri), 1008) is None
    tired = zigzag((0, 940), (6, 1010), (13, 952), (20, 1022), (27, 988), (33, 1031), (39, 1026))
    assert seen_by("wedge", candles(tired), 1017).side == -1 and seen_by("triangle", candles(tired), 1017) is None
    hs = zigzag((0, 940), (8, 1020), (14, 982), (20, 1050), (27, 980), (34, 1022), (43, 986))
    s = seen_by("head_shoulders", candles(hs), 976)
    assert s.side == -1 and 60 <= s.target <= 80 and seen_by("head_shoulders", candles(hs), 990) is None
    dip = zigzag((0, 1000), (12, 960), (24, 935), (36, 962), (46, 1000), (51, 984), (55, 997))
    s = seen_by("cup", candles(dip), 1006)
    assert s.side == 1 and s.target >= 1.5 * s.stop and seen_by("cup", candles(dip), 998) is None


def test_two_markets_that_disagree():
    from types import SimpleNamespace as N
    n = [4 * np.sin(i / 2.3) + 2 * np.cos(i * 1.7) for i in range(70)]
    a, b = [1000 + x for x in n], [500 + x / 2 for x in n]
    a[-4:], b[-4:] = [985, 975, 982, 984], [498.5, 498.2, 498.4, 498.6]                   # the first makes a clear new low, the second does not
    def market(path, price, atr, name):
        x = candles(path)
        f = N(bars=x, kept={}, tail=lambda n: x[-n:], closes=lambda n: np.array([y.c for y in x[-n:]]), minutes=5)
        m = N(name=name, atr=atr, atr15=atr, price=price, ts=0.0, ready=True, f5=f)
        m.speeds = (m,)
        return m
    one, two = market(a, 990, 10.0, "Gold"), market(b, 499, 5.0, "Silver")
    s = RULES["smt"].look(one, N(mate=two))
    assert s is not None and s.side == 1 and "Silver" in s.why
    assert RULES["smt"].look(one, N(mate=None)) is None


def test_the_day_options_end():
    from types import SimpleNamespace as N
    x = [Bar(300.0 * i, 9990, 9999, 9985, 9992, 1) for i in range(30)]
    m = N(atr=10.0, atr15=17.0, price=10003.0, ts=0.0, rvol=1.5, walls=(10000.0, 9900.0, -5.0, 0.0), chain=(1.0, 1.0, 2 * 3600.0), pain=10060.0, moved=lambda n: 5.0)
    m.f5 = N(bars=x, high=lambda n: 9999.0, low=lambda n: 9985.0)
    assert RULES["expiry_break"].look(m, None).side == 1
    s = RULES["max_pain"].look(m, None)
    assert s.side == 1 and s.target == pytest.approx(57) and s.minutes <= 105
    m.walls = (10000.0, 9900.0, 5.0, 0.0)             # sellers of calls are not leaving
    assert RULES["expiry_break"].look(m, None) is None
    m.chain = (1.0, 1.0, 30 * 3600.0)                 # options end tomorrow
    assert RULES["max_pain"].look(m, None) is None and RULES["expiry_break"].look(m, None) is None


def test_max_pain():
    q = lambda oi: Quote(0, [(1, 1)], [(2, 1)], 1.5, oi)  # noqa: E731
    c = lambda k, call: Contract(f"{k}{call}", "x", call, float(k), 1e6, "nse", 1, 1)  # noqa: E731
    rows = [(c(1000, False), q(100)), (c(1010, False), q(500)), (c(1010, True), q(400)), (c(1020, True), q(600)), (c(1020, False), q(10)), (c(1000, True), q(5))]
    assert data.nearest(rows, 1011.0)[-1] == 1010


# -- the feed for the private order program ------------------------------------------------------------------------------------------
def test_the_feed_shows_what_the_models_hold(played, tmp_path):
    import subprocess

    from league.accounts import opened
    from league.feed import Feed, now_held
    from league.options import Choice, Contract
    e = Engine(lambda: ts(DAY, 12))
    c = Contract("NSE_FO|1", "NIFTY 25000 CE", True, 25000.0, ts(DAY, 15, 30) + 6 * 86400, "nse", 65.0, 65.0)
    p = opened(7, "model india", "all", "orb15", "NIFTY", "index", 1, Choice(c, 1, 150.0, 1200.0, 2400.0, 5.0, 0.5, 0.13), 25000.0, 40.0, 80.0, 60, ts(DAY, 12), "why", 3)
    e.accounts["model india", "all"].buy(p)
    held = now_held(e)
    x = held["open"][0]
    assert (x["id"], x["model"], x["key"], x["lots"], x["unit"], x["stop"], x["target"]) == (7, "model india", "NSE_FO|1", 1, 65.0, 24960.0, 25080.0) and 100 < x["option_stop"] < 150
    git = lambda *a, cwd: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout  # noqa: E731
    git("init", "-q", "--bare", "far", cwd=tmp_path)
    git("init", "-q", "near", cwd=tmp_path)
    for a in (("config", "user.name", "t"), ("config", "user.email", "t@t"), ("remote", "add", "origin", str(tmp_path / "far"))):
        git(*a, cwd=tmp_path / "near")
    f = Feed(tmp_path / "near")
    f.data = held
    f.send(1000.0)
    got = json.loads(git("show", "signals:now.json", cwd=tmp_path / "far"))
    assert got["open"] == json.loads(json.dumps(held["open"])) and got["made"] == 1000.0 and got["v"] == 1
    f.at, f.sent = 0.0, None
    f.offer(held)
    sent = f.sent
    p.stop += 1                                        # a stop that moves is no reason to send
    f.offer(now_held(e))
    assert f.sent == sent
    e.accounts["model india", "all"].sell(p, 160.0, 25010.0, ts(DAY, 13), "target")
    f.offer(now_held(e))
    assert f.sent != sent and not now_held(e)["open"]
