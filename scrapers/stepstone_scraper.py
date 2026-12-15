"""
StepStone Jobs Scraper
Scrapes job listings from StepStone (https://www.stepstone.de)
"""

import logging
import re
from datetime import datetime
from typing import List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from .job_board_scraper import JobBoardScraper, find_company_logo_url
from models.job_models import JobListing, Salary

logger = logging.getLogger(__name__)


class StepStoneScraper(JobBoardScraper):
    """Scraper for StepStone job listings"""

    BASE_URL = "https://www.stepstone.de"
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
        """Search StepStone for each configured location"""
        logger.info(f"Starting StepStone search for: {keywords}")

        for location in self.config.get('locations', ['Berlin']):
            if self.stop_event.is_set():
                break
            try:
                self._search_location(keywords, location)
            except Exception as e:
                logger.error(f"Error searching StepStone for {location}: {e}")
                continue

            if self.stop_event.wait(3):
                break

        logger.info(f"Found {len(self.jobs)} total jobs on StepStone")
        return self.jobs

    def _search_location(self, keywords: str, location: str):
        url = self._search_url(keywords, location)
        logger.info(f"Searching StepStone {location}...")

        response = self.session.get(url, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')
        cards = soup.select('article[data-at="job-item"]')
        logger.info(f"Found {len(cards)} StepStone job cards in {location}")

        for card in cards:
            if self.stop_event.is_set():
                break
            try:
                job = self._parse_job_card(card, location)
                if job and self._matches_criteria(job):
                    self._accept(job)
            except Exception as e:
                logger.debug(f"Error parsing StepStone job card: {e}")

    def _search_url(self, keywords: str, location: str) -> str:
        place = 'deutschland' if location.lower() == 'remote' else self._slugify(location)
        return f"{self.BASE_URL}/jobs/{self._slugify(keywords)}/in-{place}"

    @staticmethod
    def _slugify(text: str) -> str:
        text = text.lower().translate(str.maketrans({'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss'}))
        return re.sub(r'[^a-z0-9]+', '-', text).strip('-')

    def _parse_job_card(self, card, location: str) -> Optional[JobListing]:
        """Parse a single StepStone job card"""
        title_elem = card.select_one('[data-at="job-item-title"]') or card.find(['h2', 'h3'])
        title = title_elem.get_text(strip=True) if title_elem else None
        if not title:
            return None

        link_elem = card.select_one('a[href*="stellenangebote--"]') or card.find('a', href=True)
        if not link_elem:
            return None
        job_url = urljoin(self.BASE_URL, link_elem['href'])
        id_match = re.search(r'--(\d+)', job_url)
        job_id = id_match.group(1) if id_match else job_url.rstrip('/').split('/')[-1]

        company_elem = card.select_one('[data-at="job-item-company-name"]')
        company = company_elem.get_text(strip=True) if company_elem else "Unknown"

        location_elem = card.select_one('[data-at="job-item-location"]')
        if location_elem:
            card_location = location_elem.get_text(strip=True)
        else:
            card_location = "" if location.lower() == 'remote' else location

        card_text = card.get_text(' ', strip=True).lower()
        is_remote = 'remote' in card_text or 'homeoffice' in card_text or 'home office' in card_text
        is_hybrid = 'hybrid' in card_text

        salary_elem = card.select_one('[data-at="job-item-salary-info"]')
        salary = self._parse_salary(salary_elem.get_text(' ', strip=True)) if salary_elem else None

        desc_elem = card.select_one('[data-at="job-item-description"]')
        description = desc_elem.get_text(' ', strip=True)[:500] if desc_elem else ""

        return JobListing(
            job_id=job_id,
            title=title,
            company=company,
            location=card_location,
            level=self.level_from_title(title),
            description=description,
            date_posted=self._parse_date(card),
            job_url=job_url,
            salary=salary,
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
    def _parse_date(card) -> datetime:
        time_elem = card.find('time')
        if time_elem and time_elem.get('datetime'):
            try:
                return datetime.fromisoformat(time_elem['datetime'].replace('Z', '+00:00')).replace(tzinfo=None)
            except ValueError:
                pass
        return datetime.now()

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
