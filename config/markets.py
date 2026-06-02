"""Market configuration: ENTSO-E bidding zones, currency, TSO, market operators."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class MarketConfig:
    code: str                     # internal short code
    name: str                     # human-readable
    entsoe_area: str              # ENTSO-E bidding zone code
    currency: str                 # ISO 4217
    timezone: str                 # IANA timezone
    tso: str                      # transmission system operator
    market_operator: str          # day-ahead exchange
    country_iso2: str             # ISO 3166-1 alpha-2


MARKETS: Dict[str, MarketConfig] = {
    "DE": MarketConfig(
        code="DE",
        name="Germany",
        entsoe_area="DE_LU",
        currency="EUR",
        timezone="Europe/Berlin",
        tso="50Hertz / Amprion / TenneT / TransnetBW",
        market_operator="EPEX SPOT",
        country_iso2="DE",
    ),
    "AT": MarketConfig(
        code="AT",
        name="Austria",
        entsoe_area="AT",
        currency="EUR",
        timezone="Europe/Vienna",
        tso="Austrian Power Grid (APG)",
        market_operator="EXAA",
        country_iso2="AT",
    ),
    "BE": MarketConfig(
        code="BE",
        name="Belgium",
        entsoe_area="BE",
        currency="EUR",
        timezone="Europe/Brussels",
        tso="Elia",
        market_operator="EPEX SPOT",
        country_iso2="BE",
    ),
    "ES": MarketConfig(
        code="ES",
        name="Spain",
        entsoe_area="ES",
        currency="EUR",
        timezone="Europe/Madrid",
        tso="Red Eléctrica de España (REE)",
        market_operator="OMIE",
        country_iso2="ES",
    ),
    "UK": MarketConfig(
        code="UK",
        name="United Kingdom",
        entsoe_area="GB",
        currency="GBP",
        timezone="Europe/London",
        tso="National Grid ESO",
        market_operator="Elexon / N2EX",
        country_iso2="GB",
    ),
}


def get_market(code: str) -> MarketConfig:
    if code not in MARKETS:
        raise KeyError(f"Unknown market code: {code}. Available: {list(MARKETS)}")
    return MARKETS[code]


def all_market_codes() -> List[str]:
    return list(MARKETS.keys())


# Approximate FX rates to EUR (in production: pull from ECB daily)
FX_TO_EUR = {
    "EUR": 1.0,
    "GBP": 1.17,   # illustrative
    "USD": 0.92,
}


def convert_to_eur(value: float, from_currency: str) -> float:
    rate = FX_TO_EUR.get(from_currency, 1.0)
    return value * rate
