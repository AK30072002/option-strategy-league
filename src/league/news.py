"""Headlines as a number: +1 good, -1 bad, for the markets they speak about. A fixed word list, so the same headline always gets the same tone."""
from __future__ import annotations

import html
import re
from collections.abc import Callable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from defusedxml import ElementTree

from .clock import IST
from .data import fetch

FEEDS = {
    "NSE": "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml", "NSE results": "https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml",
    "Cointelegraph": "https://cointelegraph.com/rss", "Decrypt": "https://decrypt.co/feed", "Investing.com commodities": "https://www.investing.com/rss/news_11.rss",
    "investingLive": "https://investinglive.com/feed/news/", "CNBC economy": "https://www.cnbc.com/id/20910258/device/rss/rss.html", "US central bank": "https://www.federalreserve.gov/feeds/press_all.xml",
    "BBC business": "https://feeds.bbci.co.uk/news/business/rss.xml",
}
ABOUT = {
    "BTC": r"bitcoin|\bbtc\b|crypto (?:market|price|sell|rally|etf)|spot etf", "ETH": r"ethereum|\bether\b|\beth\b|crypto (?:market|price|sell|rally|etf)",
    "CRUDEOIL": r"crude|\boil\b|brent|\bwti\b|opec", "NATURALGAS": r"natural gas|\blng\b|gas (?:price|storage|futures)", "GOLDM": r"\bgold\b|bullion|safe.haven",
    "SILVERM": r"\bsilver\b|bullion", "NIFTY": r"\bnifty\b|sensex|indian (?:shares|stocks|markets)|\brbi\b|repo rate|foreign investors",
}
UP = r"surge|soar|jump|rall(?:y|ies)|gain|climb|record high|rebound|inflow|approv|upgrade|beats?\b|\bwins?\b|bags|order (?:win|worth)|buyback|bonus|profit (?:rises|up|jumps)|outperform|draw(?:down)?\b|cuts? output|supply disruption|rate cut|dovish"
DOWN = r"slump|plunge|crash|tumble|slide|slip|\bfalls?\b|drops?\b|sell.?off|outflow|hack|exploit|\bban\b|lawsuit|fraud|probe|penalt|downgrade|miss(?:es)?\b|loss\b|default|resign|raid|inventory build|stockpiles rise|oversupply|rate hike|hawkish"
SMALL = re.compile(r"\b(?:ltd|limited|industries|company|corporation|corp|india|the|co|and|of|products|services|laboratories|enterprises)\b\.?|[^a-z0-9& ]", re.I)


def tone(title: str) -> int:
    t = title.lower()
    return bool(re.search(UP, t)) - bool(re.search(DOWN, t))


class News:
    """Finds what each headline is about. Stocks are found by the name of the company."""

    def __init__(self, names: dict[str, str], get: Callable = fetch):
        self._get, self.seen, self.wrong = get, set(), []
        self.stocks = []
        for k, n in names.items():
            short = re.sub(r"\s+", " ", SMALL.sub(" ", n)).strip()
            if len(short) >= 4:
                self.stocks.append((k, re.compile(rf"\b{re.escape(short)}\b", re.I)))

    def about(self, title: str) -> list[str]:
        t = title.lower()
        clean = re.sub(r"\s+", " ", SMALL.sub(" ", title))
        return [k for k, rx in ABOUT.items() if re.search(rx, t)] + [k for k, rx in self.stocks if rx.search(clean)][:2]

    def read(self, now: float) -> list[tuple[str, int, str]]:
        """New headlines: market, tone, title. Only what is younger than half an hour counts."""
        out, self.wrong = [], []
        for name, url in FEEDS.items():
            try:
                for n in ElementTree.fromstring(self._get(url, None, 1, 12)).iter("item"):
                    say = " ".join(x for x in (n.findtext("title"), n.findtext("description") if name.startswith("NSE") else "") if x)
                    title = re.sub(r"\s+", " ", re.sub(r"[<>`|\[\]]", " ", html.unescape(re.sub(r"<[^>]+>", " ", say)))).strip()[:160]
                    if not title or title in self.seen:
                        continue
                    self.seen.add(title)
                    when = _when(n.findtext("pubDate") or "")
                    if when is None or not -600 < now - when < 1800:
                        continue
                    s = tone(title)
                    if s:
                        out += [(k, s, title) for k in self.about(title)]
            except Exception as x:  # noqa: BLE001 a page that does not answer or is cut off must never stop the run
                self.wrong.append(f"{name}: {type(x).__name__}")
        if len(self.seen) > 20000:
            self.seen = set()
        return out


def _when(raw: str) -> float | None:
    raw = raw.strip()
    try:
        d = parsedate_to_datetime(raw)
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except (TypeError, ValueError, IndexError):
        pass
    try:
        return datetime.strptime(raw, "%d-%b-%Y %H:%M:%S").replace(tzinfo=IST).timestamp()
    except ValueError:
        return None
