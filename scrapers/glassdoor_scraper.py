"""
Glassdoor Jobs Scraper
Scrapes job listings from Glassdoor (https://www.glassdoor.com/Job)
"""

import requests
from bs4 import BeautifulSoup
import logging
from datetime import datetime
from typing import List, Optional
import re
import time

from .job_board_scraper import JobBoardScraper
from models.job_models import JobListing, Salary

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GlassdoorScraper(JobBoardScraper):
    """Scraper for Glassdoor job listings"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        super().__init__(self.config)
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        self.session = requests.Session()
        self.jobs: List[JobListing] = []
        self.base_url = "https://www.glassdoor.com/Job"
    
    def search_jobs(self, keywords: str = "Software Engineer") -> List[JobListing]:
        """
        Search for jobs on Glassdoor
        
        Args:
            keywords: Job search keywords
            
        Returns:
            List of JobListing objects matching criteria
        """
        logger.info(f"Starting Glassdoor search for: {keywords}")
        
        try:
            # Glassdoor search URL
            url = f"{self.base_url}/jobs?keyword={keywords.replace(' ', '+')}"
            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
        except Exception as e:
            logger.error(f"Failed to fetch Glassdoor page: {e}")
            return self.jobs
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Find job listings - Glassdoor uses job container divs
        job_cards = soup.find_all(['div', 'li'], class_=re.compile('JobCard|job-card|Job'))
        
        logger.info(f"Found {len(job_cards)} job cards")
        
        for card in job_cards:
            try:
                job = self._parse_job_card(card)
                if job and self._matches_criteria(job):
                    self.jobs.append(job)
            except Exception as e:
                logger.debug(f"Error parsing job card: {e}")
                continue
        
        logger.info(f"Found {len(self.jobs)} matching jobs on Glassdoor")
        return self.jobs
    
    def _parse_job_card(self, card) -> Optional[JobListing]:
        """Parse a single job card from Glassdoor"""
        
        try:
            # Extract job title
            title_elem = card.find(['a', 'h2', 'h3'], class_=re.compile('title|jobTitle'))
            title = title_elem.get_text(strip=True) if title_elem else None
            if not title:
                return None
            
            # Extract company name
            company_elem = card.find(['a', 'span'], class_=re.compile('company|employer'))
            company = company_elem.get_text(strip=True) if company_elem else "Unknown"
            
            # Extract job URL
            link_elem = card.find('a', href=re.compile(r'/job.*'))
            job_url = link_elem.get('href') if link_elem else None
            if job_url and not job_url.startswith('http'):
                job_url = "https://www.glassdoor.com" + job_url
            
            if not job_url:
                return None
            
            # Extract job ID from URL
            job_id = self._extract_job_id(job_url)
            
            # Extract location
            location_elem = card.find(['span', 'div'], class_=re.compile('location|workplace'))
            location = location_elem.get_text(strip=True) if location_elem else "Unknown"
            
            # Check if remote
            is_remote = 'remote' in location.lower() or 'work from home' in location.lower()
            is_hybrid = 'hybrid' in location.lower()
            
            # Extract level from title or metadata
            level = self._extract_level(title)
            
            # Extract salary if available
            salary = self._extract_salary(card)
            
            # Extract description
            description = self._extract_description(card)
            
            # Get posted date
            date_posted = self._parse_date(card)
            
            job = JobListing(
                job_id=job_id,
                title=title,
                company=company,
                location=location,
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
        """Extract job ID from Glassdoor URL"""
        try:
            match = re.search(r'/job/(\d+)', url)
            if match:
                return match.group(1)
            return url.split('/')[-1].split('?')[0]
        except:
            return str(hash(url))
    
    def _extract_level(self, title: str, description: str = "") -> str:
        """Extract job level from title or description"""
        level_keywords = ['principal', 'manager', 'director', 'senior', 'lead', 'staff', 'junior', 'executive']
        combined = f"{title} {description}".lower()
        for level in level_keywords:
            if level in combined:
                return level.capitalize()
        return "Other"
    
    def _extract_salary(self, card) -> Optional[Salary]:
        """Extract salary information from job card"""
        try:
            salary_elem = card.find(['span', 'div'], class_=re.compile('salary|pay'))
            if not salary_elem:
                return None
            
            text = salary_elem.get_text(strip=True)
            
            # Look for salary range pattern: $XX,XXX - $XX,XXX
            match = re.search(r'\$?([\d,\.]+)\s*-?\s*\$?([\d,\.]+)', text)
            if match:
                try:
                    min_sal = float(match.group(1).replace(',', '').replace('K', '000'))
                    max_sal = float(match.group(2).replace(',', '').replace('K', '000'))
                    
                    # Glassdoor typically uses USD
                    currency = "USD" if "$" in text else "EUR"
                    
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
            desc_elem = card.find(['p', 'div'], class_=re.compile('description|summary|excerpt'))
            if desc_elem:
                return desc_elem.get_text(strip=True)[:500]
        except:
            pass
        
        return ""
    
    def _parse_date(self, card) -> datetime:
        """Parse posted date from card"""
        try:
            date_elem = card.find(['span', 'div'], class_=re.compile('date|posted|ago'))
            if date_elem:
                text = date_elem.get_text(strip=True).lower()
                if 'today' in text:
                    return datetime.now()
                elif 'yesterday' in text:
                    from datetime import timedelta
                    return datetime.now() - timedelta(days=1)
                elif 'day' in text:
                    try:
                        days = int(re.search(r'(\d+)', text).group(1))
                        from datetime import timedelta
                        return datetime.now() - timedelta(days=days)
                    except:
                        pass
        except:
            pass
        
        return datetime.now()
    
    def _matches_criteria(self, job: JobListing) -> bool:
        """Check if job matches search criteria"""
        if not self.config:
            return True
        
        return job.is_matching(self.config)
