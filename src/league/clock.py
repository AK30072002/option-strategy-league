"""Market hours in India time. Four groups: `index` and `stock` (NSE, BSE), `mcx` (commodities), `crypto`."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
# No equity options on these days (NSE circulars for 2026 and 2027).
HOLIDAYS = frozenset(date.fromisoformat(d) for d in (
    "2026-12-25", "2027-01-26", "2027-03-10", "2027-03-22", "2027-03-26", "2027-04-14", "2027-04-15", "2027-04-19", "2027-05-17", "2027-06-16", "2027-10-29"))
# MCX: closed all day only on these, on the others it opens in the evening.
MCX_SHUT = frozenset(date.fromisoformat(d) for d in ("2026-12-25", "2027-01-26", "2027-03-26"))
OPENS = {"index": time(9, 15), "stock": time(9, 15), "mcx": time(9, 0), "crypto": time(5, 30)}
LAST_ENTRY = {"index": time(15, 0), "stock": time(14, 50), "mcx": time(22, 45), "crypto": None}
CLOSE_ALL = {"index": time(15, 20), "stock": time(15, 15), "mcx": time(23, 20), "crypto": None}
CLOSES = {"index": time(15, 30), "stock": time(15, 30), "mcx": time(23, 30), "crypto": None}


def ist(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, IST)


def at(d: date, t: time) -> float:
    return datetime.combine(d, t, IST).timestamp()


def is_open_day(group: str, d: date) -> bool:
    if group == "crypto":
        return True
    if d.weekday() > 4:
        return False
    return d not in (MCX_SHUT if group == "mcx" else HOLIDAYS)


def session(group: str, ts: float) -> tuple[date, float]:
    """The market day this moment belongs to, and when it opened. The crypto day begins at 5:30 AM in India, midnight in London."""
    d = ist(ts).date()
    if group == "crypto" and ts < at(d, OPENS["crypto"]):
        d -= timedelta(days=1)
    return d, at(d, OPENS[group])


def is_open(group: str, ts: float) -> bool:
    if group == "crypto":
        return True
    d = ist(ts).date()
    return is_open_day(group, d) and at(d, OPENS[group]) <= ts < at(d, CLOSES[group])


def may_enter(group: str, ts: float) -> bool:
    if group == "crypto":
        return True
    d = ist(ts).date()
    return is_open(group, ts) and at(d, OPENS[group]) + 180 <= ts < at(d, LAST_ENTRY[group])


def close_all(group: str, ts: float) -> float | None:
    """When every trade of this group is closed today. No Indian trade is held overnight."""
    return None if group == "crypto" else at(ist(ts).date(), CLOSE_ALL[group])


def new_york(ts: float) -> datetime:
    """New York time, with the summer rule of the United States (second Sunday in March to first Sunday in November)."""
    u = datetime.fromtimestamp(ts, timezone.utc)
    first = lambda m: date(u.year, m, 1) + timedelta(days=(6 - date(u.year, m, 1).weekday()) % 7)  # noqa: E731
    summer = first(3) + timedelta(days=7) <= u.date() < first(11)
    return u.astimezone(timezone(timedelta(hours=-4 if summer else -5)))
