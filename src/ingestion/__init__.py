"""Ingestion layer — pulls raw data from ENTSO-E, RSS, or mock sources."""
from src.ingestion.base import BaseIngestor, BaseNewsIngestor
from src.ingestion.entsoe import ENTSOEIngestor
from src.ingestion.mock import MockIngestor, MockNewsIngestor
from src.ingestion.news import RSSNewsIngestor

__all__ = [
    "BaseIngestor",
    "BaseNewsIngestor",
    "ENTSOEIngestor",
    "MockIngestor",
    "MockNewsIngestor",
    "RSSNewsIngestor",
]
