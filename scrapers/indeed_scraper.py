"""
Indeed Jobs Scraper
Scrapes job listings from Indeed (https://www.indeed.com)
"""

import requests
from bs4 import BeautifulSoup
import logging
from datetime import datetime
from typing import List, Optional
import re
import time

from .job_board_scraper import JobBoardScraper, find_company_logo_url
from models.job_models import JobListing, Salary

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IndeedScraper(JobBoardScraper):
    """Scraper for Indeed job listings"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        super().__init__(self.config)
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        self.session = requests.Session()
        self.jobs: List[JobListing] = []
        self.base_url = "https://de.indeed.com"
    
    def search_jobs(self, keywords: str = "Software Engineer") -> List[JobListing]:
        """
        Search for jobs on Indeed
        
        Args:
            keywords: Job search keywords
            
        Returns:
            List of JobListing objects matching criteria
        """
        logger.info(f"Starting Indeed search for: {keywords}")
        
        # Search for each location
        locations = self.config.get('locations', ['remote'])
        for location in locations:
            try:
                self._search_location(keywords, location)
            except Exception as e:
                logger.error(f"Error searching {location}: {e}")
                continue
            
            if self.stop_event.wait(2):
                break
        
        logger.info(f"Found {len(self.jobs)} total jobs on Indeed")
        return self.jobs
    
    def _search_location(self, keywords: str, location: str):
        """Search jobs for a specific location on Indeed"""
        
        try:
            url = f"{self.base_url}/jobs?q={keywords.replace(' ', '+')}&l={location.replace(' ', '+')}"
            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
        except Exception as e:
            logger.error(f"Failed to fetch Indeed page for {location}: {e}")
            return
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Find job listings - Indeed uses specific selectors
        job_cards = soup.find_all('div', class_=re.compile('job-.*|jobsearch-.*'))
        
        logger.info(f"Found {len(job_cards)} job cards in {location}")
        
        for card in job_cards:
            try:
                job = self._parse_job_card(card, location)
                if job and self._matches_criteria(job):
                    self._accept(job)
            except Exception as e:
                logger.debug(f"Error parsing job card: {e}")
                continue
    
    def _parse_job_card(self, card, location: str = "") -> Optional[JobListing]:
        """Parse a single job card from Indeed"""
        
        try:
            # Extract job title
            title_elem = card.find(['h2', 'a'], class_=re.compile('jobTitle|title'))
            if not title_elem:
                title_elem = card.find('a', {'data-jk': True})
            
            title = title_elem.get_text(strip=True) if title_elem else None
            if not title:
                return None
            
            # Extract company name
            company_elem = card.find(['span', 'div'], class_=re.compile('company|employer'))
            company = company_elem.get_text(strip=True) if company_elem else "Unknown"
            
            # Extract job URL
            link_elem = card.find('a', class_=re.compile('jobTitle'))
            if not link_elem:
                link_elem = card.find('a', {'data-jk': True})
            
            job_url = link_elem.get('href') if link_elem else None
            if job_url:
                if not job_url.startswith('http'):
                    job_url = self.base_url + job_url
            else:
                return None
            
            # Extract job ID from URL or data attribute
            job_id = card.get('data-jk') or self._extract_job_id(job_url)
            
            # Extract location
            location_elem = card.find(['span', 'div'], class_=re.compile('location|workLocations'))
            card_location = location_elem.get_text(strip=True) if location_elem else ("" if location.lower() == 'remote' else location)
            
            # Check if remote
            is_remote = 'remote' in card_location.lower()
            is_hybrid = 'hybrid' in card_location.lower()
            
            # Extract level from title
            level = self._extract_level(title)
            
            # Extract salary if available
            salary = self._extract_salary(card)
            
            # Extract description/summary
            description = self._extract_description(card)
            
            # Get posted date
            date_posted = self._parse_date(card)
            
            job = JobListing(
                job_id=job_id,
                title=title,
                company=company,
                location=card_location,
                level=level,
                description=description,
                date_posted=date_posted,
                job_url=job_url,
                salary=salary,
                is_remote=is_remote,
                is_hybrid=is_hybrid
            )
            
            return job
        except Exception as e:
            logger.debug(f"Error parsing job card: {e}")
            return None
    
    def _extract_job_id(self, url: str) -> str:
        """Extract job ID from Indeed URL"""
        try:
            match = re.search(r'jk=([^&]+)', url)
            if match:
                return match.group(1)
            return url.split('/')[-1].split('?')[0]
        except:
            return str(hash(url))
    
    def _extract_level(self, title: str, description: str = "") -> str:
        """Extract job level from title"""
        return self.level_from_title(title)
    
    def _extract_salary(self, card) -> Optional[Salary]:
        """Extract salary information from job card"""
        try:
            salary_elem = card.find(['span', 'div'], class_=re.compile('salary|salaryText'))
            if not salary_elem:
                return None
            
            text = salary_elem.get_text(strip=True)
            
            # Look for salary patterns
            match = re.search(r'\$?([\d,\.]+)\s*-\s*\$?([\d,\.]+)', text)
            if match:
                try:
                    min_sal = float(match.group(1).replace(',', '').replace('K', '000'))
                    max_sal = float(match.group(2).replace(',', '').replace('K', '000'))
                    
                    # Indeed typically uses USD but check for EUR indicators
                    currency = "EUR" if "€" in text or "eur" in text.lower() else "USD"
                    
                    return Salary(
                        min_salary=min_sal,
                        max_salary=max_sal,
                        currency=currency,
                        is_estimated=True
                    )
                except:
                    pass
        except:
            pass
        
        return None
    
    def _extract_description(self, card) -> str:
        """Extract job description from card"""
        try:
            # Indeed job cards have a snippet class for summary
            desc_elem = card.find(['div', 'p'], class_=re.compile('snippet|summary'))
            if desc_elem:
                return desc_elem.get_text(strip=True)[:500]
        except:
            pass
        
        return ""
    
    def _parse_date(self, card) -> datetime:
        """Parse posted date from card"""
        try:
            date_elem = card.find(['span', 'div'], class_=re.compile('date|posted'))
            if date_elem:
                text = date_elem.get_text(strip=True).lower()
                if 'today' in text:
                    return datetime.now()
                elif 'yesterday' in text:
                    from datetime import timedelta
                    return datetime.now() - timedelta(days=1)
                elif 'day' in text or 'hour' in text:
                    try:
                        num = int(re.search(r'(\d+)', text).group(1))
                        from datetime import timedelta
                        if 'day' in text:
                            return datetime.now() - timedelta(days=num)
                        elif 'hour' in text:
                            return datetime.now() - timedelta(hours=num)
                    except:
                        pass
        except:
            pass
        
        return datetime.now()
    
    def get_listing_details(self, url: str):
        """Return (salary, description, logo_url) from the detail page; only the company logo is used"""
        if self.stop_event.is_set():
            return None, None, None
        try:
            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
        except requests.RequestException:
            return None, None, None
        return None, None, find_company_logo_url(BeautifulSoup(response.content, 'html.parser'))

    def _matches_criteria(self, job: JobListing) -> bool:
        """Check if job matches search criteria"""
        if not self.config:
            return True
        
        return job.is_matching(self.config)
