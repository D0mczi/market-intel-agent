"""RSS-based news ingestor with a curated set of European energy feeds."""
from __future__ import annotations

import logging
from datetime import datetime, date
from typing import List, Optional

import feedparser
from tenacity import retry, stop_after_attempt, wait_exponential

from config.markets import MARKETS
from src.ingestion.base import BaseNewsIngestor
from src.storage.models import NewsArticle

logger = logging.getLogger(__name__)

# Curated RSS feeds for European energy markets
ENERGY_RSS_FEEDS = [
    "https://www.energymonitor.ai/feed/",
    "https://www.argusmedia.com/en/news-and-insights/news-listing/rss/power",
    "https://www.reuters.com/business/energy/rss",
    "https://www.cleanenergywire.org/rss.xml",
    "https://www.pv-magazine.com/feed/",
]


class RSSNewsIngestor(BaseNewsIngestor):
    """Pulls news from RSS feeds with keyword filtering for European power markets."""

    source_name = "RSS"

    def __init__(self, feeds: Optional[List[str]] = None):
        self.feeds = feeds or ENERGY_RSS_FEEDS
        self.market_keywords = {
            "DE": ["germany", "german", "bnetza", "bundesnetzagentur", "tennet", "50hertz", "amprion"],
            "AT": ["austria", "austrian", "apg", "vienna"],
            "BE": ["belgium", "belgian", "elia"],
            "ES": ["spain", "spanish", "ree", "omie", "iberian"],
            "UK": ["united kingdom", "britain", "british", "uk ", "national grid", "ngeso", "elexon", "n2ex"],
        }
        self.power_keywords = [
            "power", "electricity", "wholesale", "day-ahead", "battery", "bess",
            "renewable", "solar", "wind", "negative price", "price spike", "volatility",
            "flexibility", "grid", "transmission", "tsos",
        ]

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=10))
    def _fetch_feed(self, url: str):
        return feedparser.parse(url)

    def _detect_markets(self, text: str) -> List[str]:
        text_lower = text.lower()
        markets = []
        for code, keywords in self.market_keywords.items():
            if any(kw in text_lower for kw in keywords):
                markets.append(code)
        return markets

    def _is_relevant(self, text: str) -> bool:
        text_lower = text.lower()
        return any(kw in text_lower for kw in self.power_keywords)

    def fetch_news(
        self, markets: List[str], start: date, end: date
    ) -> List[NewsArticle]:
        articles: List[NewsArticle] = []
        for url in self.feeds:
            try:
                feed = self._fetch_feed(url)
            except Exception as e:
                logger.warning("Failed to fetch feed %s: %s", url, e)
                continue
            for entry in feed.entries[:30]:
                title = entry.get("title", "")
                summary = entry.get("summary", "")
                text = f"{title}. {summary}"
                if not self._is_relevant(text):
                    continue
                detected_markets = self._detect_markets(text)
                if not detected_markets:
                    detected_markets = markets
                if not any(m in detected_markets for m in markets):
                    continue
                published = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    try:
                        published = datetime(*entry.published_parsed[:6])
                    except Exception:
                        published = None
                if published and not (start <= published.date() <= end):
                    continue
                articles.append(NewsArticle(
                    headline=title,
                    source=feed.feed.get("title", url),
                    url=entry.get("link"),
                    published_at=published,
                    summary=summary[:500] if summary else None,
                    raw_text=text,
                    markets=detected_markets,
                ))
        return articles
