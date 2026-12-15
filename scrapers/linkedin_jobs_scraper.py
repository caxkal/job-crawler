"""
LinkedIn Jobs Scraper
Scrapes job listings from LinkedIn with specific filters for location, level, and salary
"""

import requests
from bs4 import BeautifulSoup
import logging
from datetime import datetime
from typing import Callable, List, Optional
from urllib.parse import urlparse
import re
import threading

from .job_board_scraper import JobBoardScraper
from models.job_models import JobListing, Salary
from config.search_config import SEARCH_CONFIG, LINKEDIN_SEARCH_URL

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LinkedInJobsScraper(JobBoardScraper):
    """Scraper for LinkedIn job listings"""
    
    def __init__(self, config: dict = None):
        self.config = config or SEARCH_CONFIG
        super().__init__(self.config)
        
        # Realistic LinkedIn headers - more realistic browser-like values
        # Note: LinkedIn is aggressive about bot detection, these are our best-effort match
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'linkedin.com',
            'Sec-Fetch-U.SLR': 'en-US,en;q=0.9',
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.jobs: List[JobListing] = []
        self.on_match: Optional[Callable[[JobListing], None]] = None  # called with each matching JobListing
        self._salary_lookup_rate_limited = False
        self.stop_event = threading.Event()
    
    def search_jobs(self, keywords: str = "Software Engineer") -> List[JobListing]:
        """
        Search for jobs on LinkedIn
        
        Args:
            keywords: Job search keywords
            
        Returns:
            List of JobListing objects matching criteria
        """
        logger.info(f"Starting LinkedIn search for: {keywords}")
        logger.info(f"Locations: {self.config['locations']}")
        logger.info(f"Levels: {self.config['levels']}")
        logger.info(f"Min Salary: {self.config['min_salary_eur']} EUR")
        
        # Search for each location
        for location in self.config['locations']:
            if self.stop_event.is_set():
                break
            try:
                self._search_location(keywords, location)
            except Exception as e:
                logger.error(f"Error searching {location}: {e}")
                continue
            
            # Respect LinkedIn rate limits - wait 30-45 seconds between locations
            # LinkedIn blocks after ~2 requests with 429 (Too Many Requests)
            if self.stop_event.wait(45):
                break
        
        logger.info(f"Found {len(self.jobs)} total jobs")
        return self.jobs
    
    def _search_location(self, keywords: str, location: str):
        """Search jobs for a specific location"""
        
        # Build search URL
        url = LINKEDIN_SEARCH_URL.format(
            keywords=keywords.replace(" ", "%20"),
            location=location.replace(" ", "%20")
        )
        
        logger.info(f"Searching {location}...")
        
        try:
            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
        except Exception as e:
            logger.error(f"Failed to fetch LinkedIn page for {location}: {e}")
            return
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Find job listings - LinkedIn uses various selectors
        job_cards = soup.find_all('div', class_=re.compile('base-card'))
        
        logger.info(f"Found {len(job_cards)} job cards in {location}")
        
        for idx, card in enumerate(job_cards):
            if self.stop_event.is_set():
                break
            try:
                job = self._parse_job_card(card, location)
                if job:
                    if self._matches_criteria(job):
                        self.jobs.append(job)
                        if self.on_match:
                            self.on_match(job)
                        logger.debug(f"Card {idx}: ✓ MATCHED - {job.title}")
                    else:
                        logger.debug(f"Card {idx}: ✗ FILTERED - {job.title} (Level: {job.level})")
                else:
                    logger.debug(f"Card {idx}: ✗ PARSE FAILED - could not extract job data")
            except Exception as e:
                logger.debug(f"Card {idx}: ✗ EXCEPTION - {e}")
                continue
    
    def _parse_job_card(self, card, location: str) -> Optional[JobListing]:
        """Parse a single job card"""
        
        try:
            # Extract job title
            title_elem = card.find('h3', class_='base-search-card__title')
            title = title_elem.get_text(strip=True) if title_elem else None
            if not title:
                return None
            
            # Extract company name
            company_elem = card.find('h4', class_='base-search-card__subtitle')
            company = company_elem.get_text(strip=True) if company_elem else "Unknown"

            logo_elem = card.select_one('img.artdeco-entity-image, img.base-search-card__logo')
            logo_url = self._logo_url(logo_elem)
            
            # Extract job URL
            link_elem = card.find('a', class_='base-card__full-link')
            job_url = link_elem.get('href') if link_elem else None
            if not job_url:
                return None
            
            # Extract job ID from URL
            job_id = self._extract_job_id(job_url)
            
            # Extract location info
            location_elem = card.find('span', class_='job-search-card__location')
            card_location = location_elem.get_text(strip=True) if location_elem else location
            
            # Check if remote
            is_remote = 'remote' in card_location.lower()
            is_hybrid = 'hybrid' in card_location.lower()
            
            # Extract posted date
            date_elem = card.find('time')
            date_posted = self._parse_date(date_elem) if date_elem else datetime.now()
            
            # Extract salary if available
            salary = self._extract_salary(card)
            
            # Extract job description/details
            description = self._extract_description(card)
            
            job = JobListing(
                job_id=job_id,
                title=title,
                company=company,
                location=card_location,
                level=self._extract_level(title, card),
                description=description,
                date_posted=date_posted,
                job_url=job_url,
                salary=salary,
                is_remote=is_remote,
                is_hybrid=is_hybrid,
                logo_url=logo_url,
            )
            
            return job
            
        except Exception as e:
            logger.debug(f"Error parsing job card: {e}")
            return None
    
    def _extract_job_id(self, url: str) -> str:
        """Extract job ID from LinkedIn URL"""
        match = re.search(r'currentJobId=(\d+)', url)
        if match:
            return match.group(1)
        return url.split('/')[-1]
    
    def _extract_level(self, title: str, card) -> str:
        """Extract position level from title and card"""
        
        title_lower = title.lower()
        
        # Check for Principal
        if 'principal' in title_lower:
            return 'Principal'
        
        # Check for Manager
        if 'manager' in title_lower or 'lead' in title_lower:
            return 'Manager'
        
        # Check for Staff/Senior
        if 'staff' in title_lower:
            return 'Staff Engineer'
        
        if 'senior' in title_lower:
            return 'Senior'
        
        # Check card content for level badges
        level_indicators = card.find_all(re.compile('span|div'), class_=re.compile('level|seniority'))
        for indicator in level_indicators:
            text = indicator.get_text(strip=True).lower()
            if any(level in text for level in ['principal', 'manager', 'staff', 'senior']):
                return indicator.get_text(strip=True)
        
        return 'Not Specified'
    
    def get_listing_salary(self, url: str) -> Optional[Salary]:
        return self.get_listing_details(url)[0]

    def _logo_url(self, image):
        if image:
            candidate = image.get('data-delayed-url') or image.get('data-src') or image.get('src')
            if candidate and urlparse(candidate).scheme == 'https' and (urlparse(candidate).hostname or '').endswith('.licdn.com'):
                return candidate
        return None

    def get_listing_details(self, url: str):
        parsed = urlparse(url)
        host = parsed.hostname or ''
        if (self._salary_lookup_rate_limited or not (host == 'linkedin.com' or host.endswith('.linkedin.com'))
                or not re.fullmatch(r'/jobs/view/(?:[\w-]*-)?\d+/?', parsed.path)):
            return None, None, None
        try:
            response = self.session.get(f'https://www.linkedin.com{parsed.path}', timeout=10)
            if response.status_code == 429:
                self._salary_lookup_rate_limited = True
            response.raise_for_status()
        except requests.RequestException as error:
            logger.warning('LinkedIn listing lookup failed: %s', error)
            return None, None, None
        soup = BeautifulSoup(response.content, 'html.parser')
        salary_elem = soup.select_one('.compensation__salary')
        description_elem = soup.select_one('.show-more-less-html__markup')
        logo_elem = soup.select_one('img.sub-nav-cta__image, img.topcard__org-logo, .topcard__org-logo img, img.top-card-layout__entity-image')
        return (self._extract_salary(salary_elem.parent) if salary_elem else None,
            description_elem.get_text(' ', strip=True) if description_elem else None,
            self._logo_url(logo_elem))

    def _extract_salary(self, card) -> Optional[Salary]:
        """Extract an annual salary from a LinkedIn salary element."""
        salary_elem = card.select_one('.compensation__salary, .job-search-card__salary-info')
        if not salary_elem:
            salary_elem = card.find(re.compile('span|div'), string=re.compile(r'€|EUR|\$|USD|£|GBP'))
        if not salary_elem:
            return None

        salary_text = salary_elem.get_text(' ', strip=True)
        if re.search(r'(?:/|\bper\s+|\bpro\s+)(?:mo(?:nth)?|month|hr|hour|week|day|monat|stunde)\b', salary_text, re.I):
            return None

        currency = r'(?:€|\$|£|EUR|USD|GBP)'
        amount = r'\d[\d.,]*(?:\s*[kK])?'
        period = r'(?:\s*/\s*(?:yr|year|annum))?'
        pattern = rf'(?P<prefix>{currency})?\s*(?P<low>{amount})\s*(?P<suffix>{currency})?{period}'
        pattern += rf'(?:\s*(?:-|–|—|\bto\b|\bbis\b)\s*(?P<high_prefix>{currency})?\s*(?P<high>{amount})\s*(?P<high_suffix>{currency})?{period})?'
        match = re.search(pattern, salary_text, re.I)
        if not match:
            return None
        symbols = [match.group(name) for name in ('prefix', 'suffix', 'high_prefix', 'high_suffix') if match.group(name)]
        currency_map = {'€': 'EUR', '$': 'USD', '£': 'GBP', 'EUR': 'EUR', 'USD': 'USD', 'GBP': 'GBP'}
        currencies = {currency_map[symbol.upper()] for symbol in symbols}
        if len(currencies) != 1:
            return None

        def parse_amount(raw):
            raw = raw.strip().lower().replace(' ', '')
            multiplier = 1000 if raw.endswith('k') else 1
            raw = raw.removesuffix('k')
            if ',' in raw and '.' in raw:
                decimal = ',' if raw.rfind(',') > raw.rfind('.') else '.'
                raw = raw.replace('.' if decimal == ',' else ',', '').replace(decimal, '.')
            elif re.fullmatch(r'\d{1,3}([.,]\d{3})+', raw):
                raw = re.sub(r'[.,]', '', raw)
            else:
                raw = raw.replace(',', '.')
            return float(raw) * multiplier

        try:
            return Salary(min_salary=parse_amount(match.group('low')),
                          max_salary=parse_amount(match.group('high')) if match.group('high') else None,
                          currency=currencies.pop())
        except ValueError:
            return None
    
    def _extract_description(self, card) -> str:
        """Extract job description snippet from card"""
        desc_elem = card.find(re.compile('p|div'), class_=re.compile('description|summary'))
        if desc_elem:
            return desc_elem.get_text(strip=True)
        return "No description available"
    
    def _parse_date(self, date_elem) -> datetime:
        """Parse posted date"""
        try:
            datetime_str = date_elem.get('datetime')
            if datetime_str:
                return datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
        except:
            pass
        return datetime.now()
    
    def _matches_criteria(self, job: JobListing) -> bool:
        """Check if job matches search criteria"""
        return job.is_matching(self.config)
    
    def get_filtered_jobs(self) -> List[JobListing]:
        """Get all jobs that match the search criteria"""
        return [job for job in self.jobs if self._matches_criteria(job)]


if __name__ == "__main__":
    scraper = LinkedInJobsScraper()
    jobs = scraper.search_jobs("Software Engineer")
    
    filtered_jobs = scraper.get_filtered_jobs()
    logger.info(f"\nFound {len(filtered_jobs)} matching jobs!")
    
    for job in filtered_jobs[:5]:  # Show first 5
        logger.info(f"\n{job.title} at {job.company}")
        logger.info(f"  Location: {job.location}")
        logger.info(f"  Level: {job.level}")
        if job.salary:
            logger.info(f"  Salary: {job.salary.min_salary} - {job.salary.max_salary} {job.salary.currency}")
