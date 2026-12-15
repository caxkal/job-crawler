"""
Abstract Base Class for Job Board Scrapers
Provides a common interface for scraping different job boards
"""

from abc import ABC, abstractmethod
import logging
import threading
from typing import Callable, List, Optional

from models.job_models import JobListing

logger = logging.getLogger(__name__)


def find_company_logo_url(soup) -> Optional[str]:
    """Return the first https image whose alt text or class mentions 'logo' (the company logo on a detail page)"""
    for img in soup.find_all('img'):
        marker = f"{img.get('alt') or ''} {' '.join(img.get('class') or [])}"
        src = img.get('src') or ''
        if 'logo' in marker.lower() and src.startswith('https://'):
            return src.split('?')[0]
    return None


class JobBoardScraper(ABC):
    """
    Abstract base class for job board scrapers.
    
    Subclasses must implement the search_jobs method to handle
    scraping from specific job boards (LinkedIn, Indeed, Stack Overflow, etc.)
    """
    
    def __init__(self, config: dict):
        """
        Initialize scraper with configuration
        
        Args:
            config: Search configuration dictionary
        """
        self.config = config
        self.jobs: List[JobListing] = []
        self.board_name = self.__class__.__name__
        self.stop_event = threading.Event()
        self.on_match: Optional[Callable[[JobListing], None]] = None
    
    @abstractmethod
    def search_jobs(self, keywords: str = "Software Engineer") -> List[JobListing]:
        """
        Search for jobs on the job board
        
        Args:
            keywords: Job search keywords
            
        Returns:
            List of JobListing objects
            
        Raises:
            NotImplementedError: Must be implemented by subclass
        """
        pass
    
    @abstractmethod
    def _parse_job_card(self, card) -> Optional[JobListing]:
        """
        Parse a single job listing from board-specific format
        
        Args:
            card: Job listing element (HTML node, dict, etc. depending on source)
            
        Returns:
            JobListing object or None if parsing fails
            
        Raises:
            NotImplementedError: Must be implemented by subclass
        """
        pass
    
    def get_listing_details(self, url: str):
        """Return (salary, description, logo_url) for a listing; boards without detail lookup return nothing"""
        return None, None, None

    def level_from_title(self, title: str) -> str:
        """Map a job title to the level names used in SEARCH_CONFIG"""
        text = title.lower()
        if 'principal' in text:
            return 'Principal'
        if any(word in text for word in ('manager', 'lead', 'leitung', 'head of')):
            return 'Manager'
        if 'staff' in text:
            return 'Staff Engineer'
        if 'senior' in text:
            return 'Senior'
        return 'Not Specified'

    def _accept(self, job: JobListing):
        """Store a matching job and notify the on_match callback"""
        self.jobs.append(job)
        if self.on_match:
            self.on_match(job)

    def get_filtered_jobs(self) -> List[JobListing]:
        """Get all jobs that match the search criteria"""
        return [job for job in self.jobs if job.is_matching(self.config)]
    
    def get_all_jobs(self) -> List[JobListing]:
        """Get all scraped jobs (before filtering)"""
        return self.jobs
    
    def clear_jobs(self):
        """Clear the jobs list"""
        self.jobs = []
    
    def add_job(self, job: JobListing):
        """Add a job to the jobs list"""
        if job:
            self.jobs.append(job)
    
    def __repr__(self) -> str:
        return f"{self.board_name}(jobs={len(self.jobs)})"
