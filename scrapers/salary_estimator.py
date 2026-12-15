"""Salary estimates from Glassdoor, Levels.fyi and Kununu snippets found via web search (ddgs)."""

import logging
import re
import time
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from ddgs import DDGS

logger = logging.getLogger(__name__)

MAX_SOURCES = 3
PLAUSIBLE_MIN = 30_000
PLAUSIBLE_MAX = 400_000
QUERY_DELAY = 1.0  # seconds between searches
CURRENCY = r"€|EUR|\$|USD|CHF|£|GBP"
AMOUNT_RE = re.compile(rf"({CURRENCY})\s?(\d[\d.,’']*\s?[kK]?)|(\d[\d.,’']*\s?[kK]?)\s?({CURRENCY})")
# Approximate conversion rates; update when needed.
EUR_PER_UNIT = {"€": 1.0, "EUR": 1.0, "$": 0.92, "USD": 0.92, "CHF": 1.05, "£": 1.17, "GBP": 1.17}

# Cache keyed by (title, company); only non-empty results are stored.
_CACHE: Dict[Tuple[str, str], List[dict]] = {}


def _to_amount(raw: str, rate: float) -> Optional[float]:
    raw = raw.replace(" ", "").replace("’", "").replace("'", "").strip(".,").lower()
    multiplier = 1
    if raw.endswith("k"):
        raw, multiplier = raw[:-1], 1000
    # "85.000" and "85,000" are both thousands separators here
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", raw):
        raw = re.sub(r"[.,]", "", raw)
    else:
        raw = raw.replace(",", ".")
    try:
        value = float(raw) * multiplier * rate
    except ValueError:
        return None
    return value if PLAUSIBLE_MIN <= value <= PLAUSIBLE_MAX else None


def extract_range(text: str) -> Optional[Tuple[float, float]]:
    """Return an approximate (low, high) EUR range from amounts in text."""
    values = []
    for match in AMOUNT_RE.finditer(text):
        if match.group(1):
            currency, raw = match.group(1), match.group(2)
        else:
            raw, currency = match.group(3), match.group(4)
        value = _to_amount(raw, EUR_PER_UNIT[currency])
        if value is not None:
            values.append(value)
    if len(values) < 2:
        return None
    values.sort()
    n = len(values)
    return values[int(0.25 * (n - 1))], values[round(0.75 * (n - 1))]


def estimate_salary(title: str, company: str) -> List[dict]:
    """Return one EUR salary range per source for a job title at a company (may be empty)."""
    key = (title.lower(), company.lower())
    if key in _CACHE:
        return _CACHE[key]

    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(f"{title} {company} salary", max_results=10))
    except Exception as e:
        logger.warning("Salary search failed for %s: %s", key, e)
        return []
    time.sleep(QUERY_DELAY)

    results: Dict[str, dict] = {}
    for hit in hits:
        url = hit.get("href", "")
        host = urlparse(url).netloc.removeprefix("www.")
        if not host or host in results:
            continue
        bounds = extract_range(f"{hit.get('title', '')} {hit.get('body', '')}")
        if bounds:
            results[host] = {"source": host, "min": round(bounds[0]), "max": round(bounds[1]), "url": url}
        if len(results) == MAX_SOURCES:
            break

    estimates = list(results.values())
    if estimates:
        _CACHE[key] = estimates
    return estimates
