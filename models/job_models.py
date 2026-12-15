"""
Data Models for Job Board Crawler
Provides common data structures for all job boards
"""

from dataclasses import dataclass, asdict, field
from typing import Optional, List
from datetime import datetime
import json
import re


@dataclass
class Salary:
    """Salary information for a job"""
    min_salary: float = 0.0
    max_salary: Optional[float] = None
    currency: str = "EUR"
    is_estimated: bool = False
    sources: list = field(default_factory=list)

    def __post_init__(self):
        if self.min_salary > 0 and self.max_salary is not None and self.max_salary < self.min_salary:
            self.min_salary, self.max_salary = self.max_salary, self.min_salary

    @property
    def average(self) -> float:
        """Calculate average salary"""
        if self.max_salary is not None:
            return (self.min_salary + self.max_salary) / 2
        return self.min_salary

    @property
    def meets_minimum(self, min_salary: float) -> bool:
        """Check if salary meets minimum requirement"""
        return self.min_salary >= min_salary

    def format_display(self) -> str:
        """Format for display: 'min-max' or just 'min' or just 'min+'"""
        if self.max_salary is not None and self.min_salary > 0:
            return f"€{self.min_salary:,.0f} - €{self.max_salary:,.0f}"
        elif self.min_salary > 0:
            return f"€{self.min_salary:,.0f}+"
        else:
            return "Not specified"


@dataclass
class JobListing:
    """Job Listing from any job board"""
    job_id: str
    title: str
    company: str
    location: str
    level: str  # e.g., "Principal", "Manager", "Senior"
    description: str
    date_posted: datetime
    job_url: str
    company_url: Optional[str] = None
    salary: Optional[Salary] = None
    is_remote: bool = False
    is_hybrid: bool = False
    applicants_count: Optional[int] = None
    logo_url: Optional[str] = None
    skills: List[str] = field(default_factory=list)
    
    def is_matching(self, search_config: dict) -> bool:
        """Check if job matches search criteria"""

        # Check location
        location_match = self.is_remote or any(
            loc.lower() in self.location.lower()
            for loc in search_config.get("locations", [])
        )
        if not location_match:
            return False

        # Check level
        level_match = any(
            level.lower() in self.level.lower()
            for level in search_config.get("levels", [])
        )
        if not level_match:
            return False

        # Check salary: only filter if salary is provided AND meets minimum threshold
        # Jobs without salary info or with 0 min_salary are included (we can't verify)
        min_salary = search_config.get("min_salary_eur")
        
        # Skip filtering if no salary data available
        if not self.salary or not self.salary.min_salary or self.salary.min_salary == 0:
            return True

        return self.salary.min_salary >= min_salary
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        data = asdict(self)
        data["date_posted"] = self.date_posted.isoformat()
        if self.salary:
            data["salary"] = asdict(self.salary)
        return data
    
    def to_json(self) -> str:
        """Convert to JSON"""
        return json.dumps(self.to_dict(), indent=2)


@dataclass
class JobSearchResult:
    """Search result container"""
    jobs: List[JobListing]
    total_found: int
    total_matching: int
    search_criteria: dict
    timestamp: datetime
    
    def to_json(self, filepath: str = None) -> str:
        """Convert to JSON and optionally save"""
        data = {
            "search_criteria": self.search_criteria,
            "timestamp": self.timestamp.isoformat(),
            "total_found": self.total_found,
            "total_matching": self.total_matching,
            "jobs": [job.to_dict() for job in self.jobs]
        }
        
        json_str = json.dumps(data, indent=2)
        
        if filepath:
            with open(filepath, 'w') as f:
                f.write(json_str)
        
        return json_str
