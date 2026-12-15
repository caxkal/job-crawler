"""
Search Configuration for Job Board Crawler
User is looking for: Berlin/Remote + Principal/Manager level + 100K+ EUR salary
Can be used across multiple job boards (LinkedIn, Indeed, Stack Overflow, etc.)
"""

SEARCH_CONFIG = {
    # Locations - Berlin area or fully remote
    "locations": ["Berlin", "Remote"],
    
    # Position levels - Principal or Manager or Staff
    "levels": ["Principal", "Manager", "Staff Engineer"],
    
    # Minimum salary in EUR (optional - None means no filter)
    "min_salary_eur": None,
    
    # Job categories (software engineering focus)
    "job_categories": ["Staff Engineer", "Engineering Manager", "Principal Engineer", "Senior Engineer"],
    
    # Additional filters
    "experience_level": ["Senior", "Executive", "Director"],
    "contract_type": ["Full-time"],
    
    # Output format
    "output_format": "json",  # or "csv"
    "output_file": "jobs_results.json"
}

# LinkedIn-specific configuration
LINKEDIN_SEARCH_URL = "https://www.linkedin.com/jobs/search/?keywords={keywords}&location={location}&geoId=&f_TPR=r2592000&f_JT=F"

LINKEDIN_JOB_BOARD_PARAMS = {
    # f_E=2,3 means Senior/Executive level (adjust as needed)
    "experience_levels": {
        "internship": 1,
        "entry_level": 2,
        "mid_level": 3,
        "senior": 4,
        "executive": 5
    },
    
    # Job types
    "job_types": {
        "full_time": "F",
        "part_time": "P",
        "contract": "C",
        "temporary": "T",
        "volunteer": "V",
        "internship": "I"
    },
    
    # Search within days
    "date_posted": {
        "past_24_hours": 1,
        "past_week": 7,
        "past_month": 30
    }
}

# Indeed-specific configuration (placeholder for future implementation)
INDEED_JOB_BOARD_PARAMS = {
    "base_url": "https://de.indeed.com/jobs",
    "experience_levels": {
        "entry_level": "entry_level",
        "mid_level": "mid_level",
        "senior": "senior"
    }
}

# Stack Overflow Jobs configuration (placeholder for future implementation)
STACKOVERFLOW_JOB_BOARD_PARAMS = {
    "base_url": "https://stackoverflow.com/jobs",
    "experience_levels": {
        "junior": "junior",
        "mid_level": "mid",
        "senior": "senior"
    }
}
