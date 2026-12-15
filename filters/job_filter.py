"""
Job Filter and Processor
Handles filtering, sorting, and processing of job listings
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime
from models.job_models import JobListing, JobSearchResult

logger = logging.getLogger(__name__)


class JobFilter:
    """Filter and process job listings"""
    
    def __init__(self, search_config: dict):
        self.search_config = search_config
    
    def filter_jobs(self, jobs: List[JobListing]) -> List[JobListing]:
        """Apply all filters to jobs"""
        
        filtered = []
        
        for job in jobs:
            if self._matches_all_criteria(job):
                filtered.append(job)
        
        return filtered
    
    def _matches_all_criteria(self, job: JobListing) -> bool:
        """Check if job matches all search criteria"""
        
        # Check location
        if not self._location_matches(job):
            return False
        
        # Check level
        if not self._level_matches(job):
            return False
        
        # Check salary
        if not self._salary_matches(job):
            return False
        
        return True
    
    def _location_matches(self, job: JobListing) -> bool:
        """Check if job location matches criteria"""
        
        locations = self.search_config.get('locations', [])
        
        # If remote is allowed and job is remote
        if 'Remote' in locations and job.is_remote:
            return True
        
        # Check for location matches
        for loc in locations:
            if loc.lower() in job.location.lower():
                return True
        
        return False
    
    def _level_matches(self, job: JobListing) -> bool:
        """Check if job level matches criteria"""
        
        levels = self.search_config.get('levels', [])
        job_level = job.level.lower()
        
        for level in levels:
            if level.lower() in job_level:
                return True
        
        return False
    
    def _salary_matches(self, job: JobListing) -> bool:
        """Check if job salary matches criteria"""
        
        # Delegates to JobListing.is_matching() for consistent salary filtering
        # This ensures the same logic applies whether filtering at model or filter layer
        
        # If no minimum salary requirement
        min_salary = self.search_config.get('min_salary_eur')
        if not min_salary:
            return True
        
        # Skip filtering if no salary data available
        if not job.salary or job.salary.min_salary == 0:
            return True
        
        return job.salary.min_salary >= min_salary
    
    def sort_jobs(self, jobs: List[JobListing], sort_by: str = 'date') -> List[JobListing]:
        """Sort jobs by specified criteria"""
        
        if sort_by == 'date':
            return sorted(jobs, key=lambda x: x.date_posted, reverse=True)
        
        elif sort_by == 'salary':
            # Jobs without salary info are pushed to the end when sorting descending
            return sorted(
                jobs,
                key=lambda x: x.salary.average() if (x.salary and x.salary.min_salary is not None and x.salary.min_salary > 0) else float('inf'),
                reverse=True
            )
        
        elif sort_by == 'level':
            level_priority = {'Principal': 1, 'Staff Engineer': 2, 'Manager': 3, 'Senior': 4}
            return sorted(
                jobs,
                key=lambda x: level_priority.get(x.level, 99)
            )
        
        elif sort_by == 'company':
            return sorted(jobs, key=lambda x: x.company)
        
        else:
            return jobs
    
    def deduplicate_jobs(self, jobs: List[JobListing]) -> List[JobListing]:
        """Remove duplicate job listings"""
        
        seen_urls = set()
        unique_jobs = []
        
        for job in jobs:
            if job.job_url not in seen_urls:
                seen_urls.add(job.job_url)
                unique_jobs.append(job)
        
        logger.info(f"Deduplicated: {len(jobs)} -> {len(unique_jobs)} jobs")
        return unique_jobs
    
    def get_statistics(self, jobs: List[JobListing]) -> Dict:
        """Get statistics about filtered jobs"""
        
        if not jobs:
            return {
                'total_jobs': 0,
                'total_salary_info': 0,
                'avg_salary': None,
                'salary_range': None,
                'by_level': {},
                'by_location': {},
                'by_company': {},
                'remote_count': 0,
                'hybrid_count': 0
            }
        
        # Salary statistics
        salaries = [job.salary.average() for job in jobs if job.salary and job.salary.min_salary > 0]
        
        # By level
        by_level = {}
        for job in jobs:
            by_level[job.level] = by_level.get(job.level, 0) + 1
        
        # By location
        by_location = {}
        for job in jobs:
            location = job.location.split(',')[0].strip()
            by_location[location] = by_location.get(location, 0) + 1
        
        # By company
        by_company = {}
        for job in jobs:
            by_company[job.company] = by_company.get(job.company, 0) + 1
        
        # Sort companies by count
        top_companies = sorted(by_company.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return {
            'total_jobs': len(jobs),
            'total_salary_info': len(salaries),
            'avg_salary': sum(salaries) / len(salaries) if salaries else None,
            'salary_range': (min(salaries), max(salaries)) if salaries else None,
            'by_level': by_level,
            'by_location': by_location,
            'by_company': dict(top_companies),
            'remote_count': sum(1 for job in jobs if job.is_remote),
            'hybrid_count': sum(1 for job in jobs if job.is_hybrid),
            'onsite_count': sum(1 for job in jobs if not job.is_remote and not job.is_hybrid)
        }
    
    def export_to_json(self, jobs: List[JobListing], filepath: str):
        """Export jobs to JSON file"""
        
        result = JobSearchResult(
            jobs=jobs,
            total_found=len(jobs),
            total_matching=len(jobs),
            search_criteria=self.search_config,
            timestamp=datetime.now()
        )
        
        result.to_json(filepath)
        logger.info(f"Exported {len(jobs)} jobs to {filepath}")
    
    def export_to_csv(self, jobs: List[JobListing], filepath: str):
        """Export jobs to CSV file"""
        
        import csv
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'job_id', 'title', 'company', 'location', 'level',
                'date_posted', 'is_remote', 'is_hybrid',
                'min_salary', 'max_salary', 'salary_currency',
                'job_url'
            ]
            
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for job in jobs:
                row = {
                    'job_id': job.job_id,
                    'title': job.title,
                    'company': job.company,
                    'location': job.location,
                    'level': job.level,
                    'date_posted': job.date_posted.isoformat(),
                    'is_remote': job.is_remote,
                    'is_hybrid': job.is_hybrid,
                    'min_salary': '' if not job.salary or job.salary.min_salary <= 0 else str(job.salary.min_salary),
                    'max_salary': '' if not job.salary or job.salary.max_salary is None else str(job.salary.max_salary),
                    'salary_currency': '' if not job.salary else job.salary.currency,
                    'job_url': job.job_url
                }
                writer.writerow(row)
        
        logger.info(f"Exported {len(jobs)} jobs to {filepath}")


class JobReporter:
    """Generate reports for filtered jobs"""
    
    @staticmethod
    def print_summary(jobs: List[JobListing], stats: Dict):
        """Print summary report"""
        
        print("\n" + "="*80)
        print("JOB BOARD CRAWLER - SEARCH RESULTS SUMMARY")
        print("="*80)
        print(f"\nTotal Jobs Found: {stats['total_jobs']}")
        print(f"Jobs with Salary Info: {stats['total_salary_info']}")
        
        if stats['avg_salary']:
            print(f"Average Salary: €{stats['avg_salary']:,.0f}")
        
        if stats['salary_range']:
            min_sal, max_sal = stats['salary_range']
            print(f"Salary Range: €{min_sal:,.0f} - €{max_sal:,.0f}")
        
        print(f"\nWork Arrangement:")
        print(f"  Remote: {stats['remote_count']}")
        print(f"  Hybrid: {stats['hybrid_count']}")
        print(f"  On-site: {stats['onsite_count']}")
        
        print(f"\nBy Position Level:")
        for level, count in sorted(stats['by_level'].items(), key=lambda x: x[1], reverse=True):
            print(f"  {level}: {count}")
        
        print(f"\nTop Companies Hiring:")
        for company, count in sorted(stats['by_company'].items(), key=lambda x: x[1], reverse=True)[:5]:
            print(f"  {company}: {count} positions")
        
        print("\n" + "="*80)
    
    @staticmethod
    def print_detailed(jobs: List[JobListing], limit: int = 10):
        """Print detailed job listings"""
        
        print("\n" + "="*80)
        print(f"TOP {min(limit, len(jobs))} POSITIONS")
        print("="*80)
        
        for idx, job in enumerate(jobs[:limit], 1):
            print(f"\n{idx}. {job.title}")
            print(f"   Company: {job.company}")
            print(f"   Location: {job.location}")
            print(f"   Level: {job.level}")
            print(f"   Posted: {job.date_posted.strftime('%Y-%m-%d')}")
            
            if job.salary and job.salary.min_salary > 0:
                if job.salary.max_salary is not None:
                    print(f"   Salary: €{job.salary.min_salary:,.0f} - €{job.salary.max_salary:,.0f}")
                else:
                    print(f"   Salary: €{job.salary.min_salary:,.0f}+")
            else:
                print(f"   Salary: Not specified")
            
            if job.is_remote:
                print(f"   Work: Remote")
            elif job.is_hybrid:
                print(f"   Work: Hybrid")
            else:
                print(f"   Work: On-site")
            
            print(f"   Link: {job.job_url}")
        
        print("\n" + "="*80)
