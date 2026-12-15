"""
Xing Jobs Scraper
Scrapes job listings from Xing (https://www.xing.com/jobs)
"""

import logging
import re
from datetime import datetime, timedelta
from typing import List, Optional
from urllib.parse import quote_plus, urljoin

import requests
from bs4 import BeautifulSoup

from .job_board_scraper import JobBoardScraper, find_company_logo_url
from models.job_models import JobListing, Salary

logger = logging.getLogger(__name__)

JOB_PATH_RE = re.compile(r'^/jobs/[a-z0-9-]+-(\d+)/?$')


class XingScraper(JobBoardScraper):
    """Scraper for Xing job listings"""

    BASE_URL = "https://www.xing.com"
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'de-DE,de;q=0.9,en;q=0.5',
    }

    def __init__(self, config: dict = None):
        self.config = config or {}
        super().__init__(self.config)
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def search_jobs(self, keywords: str = "Software Engineer") -> List[JobListing]:
        """Search Xing for each configured location"""
        logger.info(f"Starting Xing search for: {keywords}")

        for location in self.config.get('locations', ['Berlin']):
            if self.stop_event.is_set():
                break
            try:
                self._search_location(keywords, location)
            except Exception as e:
                logger.error(f"Error searching Xing for {location}: {e}")
                continue

            if self.stop_event.wait(3):
                break

        logger.info(f"Found {len(self.jobs)} total jobs on Xing")
        return self.jobs

    def _search_location(self, keywords: str, location: str):
        url = self._search_url(keywords, location)
        logger.info(f"Searching Xing {location}...")

        response = self.session.get(url, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')
        cards = self._find_cards(soup)
        logger.info(f"Found {len(cards)} Xing job cards in {location}")

        for card, job_id, link in cards:
            if self.stop_event.is_set():
                break
            try:
                job = self._parse_job_card(card, job_id, link, location)
                if job and self._matches_criteria(job):
                    self._accept(job)
            except Exception as e:
                logger.debug(f"Error parsing Xing job card: {e}")

    def _search_url(self, keywords: str, location: str) -> str:
        url = f"{self.BASE_URL}/jobs/search?keywords={quote_plus(keywords)}"
        if location.lower() != 'remote':
            url += f"&location={quote_plus(location)}"
        return url

    def _find_cards(self, soup: BeautifulSoup) -> list:
        """Return (card, job_id, link) for each job link, climbing to the single-job container"""
        cards, seen = [], set()
        job_links = [a for a in soup.find_all('a', href=True) if JOB_PATH_RE.match(a['href'].split('?')[0])]
        for link in job_links:
            job_id = JOB_PATH_RE.match(link['href'].split('?')[0]).group(1)
            if job_id in seen:
                continue
            seen.add(job_id)
            card = link
            while card.parent is not None and card.parent.name not in ('body', 'main') and \
                    len(card.parent.find_all('a', href=JOB_PATH_RE)) <= 1:
                card = card.parent
            cards.append((card, job_id, link))
        return cards

    NOISE_RE = re.compile(r'^\+ \d+ weitere|^(Vollzeit|Teilzeit|Freelance|Praktikum|Werkstudent)|'
                          r'^(Zur Arbeitgeber|Job merken|Easy apply|Save job|Visit employer|Dringend gesucht|Urgently)', re.I)

    def _parse_job_card(self, card, job_id: str, link, location: str) -> Optional[JobListing]:
        """Parse a single Xing job card"""
        heading = card.find(['h1', 'h2', 'h3'])
        title = (heading.get_text(' ', strip=True) if heading else '') or link.get_text(' ', strip=True)
        if not title:
            return None
        job_url = urljoin(self.BASE_URL, link['href'].split('?')[0])

        lines = [line.strip() for line in card.get_text('\n', strip=True).split('\n') if line.strip()]
        title_index = next((i for i, line in enumerate(lines) if line == title), None)
        rest = lines[title_index + 1:] if title_index is not None else lines
        rest = [line for line in rest if not self.NOISE_RE.search(line)]

        company = rest[0] if rest else "Unknown"
        card_location = ""
        if len(rest) > 1 and not re.search(r'^(Vor |Gestern|Heute|Posted)', rest[1]):
            card_location = rest[1]
        elif location.lower() != 'remote':
            card_location = location
        description = ' '.join(rest[2:])[:500]

        card_text = ' '.join(lines).lower()
        is_remote = 'remote' in card_text or 'homeoffice' in card_text or 'home office' in card_text
        is_hybrid = 'hybrid' in card_text

        return JobListing(
            job_id=job_id,
            title=title,
            company=company,
            location=card_location,
            level=self.level_from_title(title),
            description=description,
            date_posted=self._parse_date(card_text),
            job_url=job_url,
            salary=self._parse_salary(card_text),
            is_remote=is_remote,
            is_hybrid=is_hybrid,
        )

    @staticmethod
    def _parse_salary(text: str) -> Optional[Salary]:
        """Parse an annual EUR salary; hourly and monthly amounts are skipped"""
        if re.search(r'stunde|std\.?|monat|hour|month', text, re.I):
            return None

        values = []
        for raw in re.findall(r'\d[\d.,]*\s*[kK]?', text):
            multiplier = 1000 if raw.strip().lower().endswith('k') else 1
            digits = re.sub(r'\D', '', raw)
            if digits:
                values.append(int(digits) * multiplier)
        values = [v for v in values if v >= 1000]
        if not values:
            return None

        return Salary(
            min_salary=float(min(values)),
            max_salary=float(max(values)) if len(values) > 1 else None,
            currency="EUR",
        )

    @staticmethod
    def _parse_date(card_text: str) -> datetime:
        """Convert 'Posted 3 days ago' / 'Vor 3 Tagen' style text to a date; defaults to now"""
        now = datetime.now()
        if re.search(r'posted yesterday|gestern', card_text):
            return now - timedelta(days=1)
        match = re.search(r'(?:posted|vor) (\d+) (hour|day|week|month|stunde|tag|woche|monat)', card_text)
        if match:
            amount = int(match.group(1))
            unit = match.group(2)
            if unit in ('hour', 'stunde'):
                return now - timedelta(hours=amount)
            if unit in ('day', 'tag'):
                return now - timedelta(days=amount)
            if unit in ('week', 'woche'):
                return now - timedelta(weeks=amount)
            return now - timedelta(days=30 * amount)
        return now

    def get_listing_details(self, url: str):
        """Return (salary, description, logo_url) from the detail page; only the company logo is used"""
        if self.stop_event.is_set():
            return None, None, None
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
        except requests.RequestException:
            return None, None, None
        return None, None, find_company_logo_url(BeautifulSoup(response.content, 'html.parser'))

    def _matches_criteria(self, job: JobListing) -> bool:
        """Check if job matches search criteria"""
        if not self.config:
            return True
        return job.is_matching(self.config)
