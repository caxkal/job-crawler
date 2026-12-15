#!/usr/bin/env python3
"""
Job Board Crawler - Main Runner
Searches multiple job boards for jobs matching specific criteria and exports results
"""

import logging
import argparse
from datetime import datetime
from pathlib import Path

from config.search_config import SEARCH_CONFIG
from config.user_config import MIN_SALARY_EUR
SEARCH_CONFIG['min_salary_eur'] = MIN_SALARY_EUR
from scrapers.linkedin_jobs_scraper import LinkedInJobsScraper
from scrapers.startupmap_scraper import StartupMapScraper
from scrapers.glassdoor_scraper import GlassdoorScraper
from scrapers.indeed_scraper import IndeedScraper
from scrapers.stepstone_scraper import StepStoneScraper
from scrapers.xing_scraper import XingScraper
from scrapers.stackoverflow_scraper import StackOverflowScraper
from scrapers.job_board_scraper import JobBoardScraper
from models.job_models import JobListing
from filters.job_filter import JobFilter, JobReporter

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Registry of available job board scrapers
SCRAPERS = {
    'linkedin': LinkedInJobsScraper,
    'startupmap': StartupMapScraper,
    'glassdoor': GlassdoorScraper,
    'indeed': IndeedScraper,
    'stepstone': StepStoneScraper,
    'xing': XingScraper,
    'stackoverflow': StackOverflowScraper,
}


def get_scraper(board, config):
    """Get scraper instance for specified job board."""

    scraper_class = SCRAPERS.get(board.lower())
    if not scraper_class:
        supported = ', '.join(SCRAPERS.keys())
        raise ValueError(f"Unknown job board '{board}'. Supported: {supported}")

    return scraper_class(config=config)


def main(args):
    """Main entry point for job crawler.

    Searches job boards, filters results, generates stats, and exports to JSON/CSV.
    Returns exit code (0=success, 1=no jobs/error).
    """

    logger.info("Starting Job Board Crawler")
    logger.info("Search Configuration:")
    logger.info(f"  Locations: {SEARCH_CONFIG['locations']}")
    logger.info(f"  Levels: {SEARCH_CONFIG['levels']}")
    logger.info(f"  Job Boards: {', '.join(args.boards)}")
    
    all_jobs: list[JobListing] = []
    
    # Step 1: Scrape job boards
    logger.info("\n=== STEP 1: Scraping Job Boards ===")
    for board in args.boards:
        try:
            logger.info(f"\nScraping {board}...")
            scraper = get_scraper(board, config=SEARCH_CONFIG)
            board_jobs = scraper.search_jobs(keywords=args.keywords)
            all_jobs.extend(board_jobs)
            logger.info(f"  {board}: {len(board_jobs)} jobs found")
        except Exception as e:
            logger.error(f"Failed to scrape {board}: {e}")
            continue
    
    logger.info(f"\nTotal jobs scraped: {len(all_jobs)}")
    
    if len(all_jobs) == 0:
        logger.warning("No jobs found. Exiting.")
        return 1
    
    # Step 2: Filter jobs
    logger.info("\n=== STEP 2: Filtering Jobs ===")
    job_filter = JobFilter(search_config=SEARCH_CONFIG)
    
    # Deduplicate
    all_jobs = job_filter.deduplicate_jobs(all_jobs)
    
    # Filter by criteria
    filtered_jobs = job_filter.filter_jobs(all_jobs)
    logger.info(f"Jobs matching criteria: {len(filtered_jobs)}")
    
    # Sort jobs
    filtered_jobs = job_filter.sort_jobs(filtered_jobs, sort_by=args.sort_by)
    logger.info(f"Jobs sorted by: {args.sort_by}")
    
    # Step 3: Get statistics
    logger.info("\n=== STEP 3: Statistics ===")
    stats = job_filter.get_statistics(filtered_jobs)
    
    # Step 4: Generate reports
    logger.info("\n=== STEP 4: Generating Reports ===")
    
    # Print summary
    JobReporter.print_summary(filtered_jobs, stats)
    
    # Print detailed listings
    JobReporter.print_detailed(filtered_jobs, limit=args.limit)
    
    # Step 5: Export results
    logger.info("\n=== STEP 5: Exporting Results ===")
    
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Export to JSON
    json_file = output_dir / f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    job_filter.export_to_json(filtered_jobs, str(json_file))
    
    # Export to CSV
    csv_file = output_dir / f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    job_filter.export_to_csv(filtered_jobs, str(csv_file))
    
    logger.info(f"\nResults exported to:")
    logger.info(f"  JSON: {json_file}")
    logger.info(f"  CSV: {csv_file}")
    
    logger.info("\nDone! ✓")
    
    return 0


def parse_arguments():
    """Parse CLI arguments and return parsed values."""
    
    parser = argparse.ArgumentParser(
        description='Job Board Crawler - Find jobs matching your criteria across multiple job boards',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --boards linkedin indeed
  python main.py --keywords "Principal Engineer" --sort-by salary
  python main.py --boards linkedin glassdoor stackoverflow --sort-by salary --limit 20
  python main.py --output-dir ./results

Supported Job Boards:
  linkedin - LinkedIn
  startupmap - StartupMap (https://startupmap.one/jobs)
  glassdoor - Glassdoor
  indeed - Indeed
  stepstone - StepStone (https://www.stepstone.de)
  xing - Xing (https://www.xing.com/jobs)
  stackoverflow - Stack Overflow Jobs
        """
    )
    
    parser.add_argument(
        '--boards',
        nargs='+',
        default=['linkedin'],
        help='Job boards to search (default: linkedin). Available: linkedin, startupmap, glassdoor, indeed, stepstone, xing, stackoverflow'
    )
    
    parser.add_argument(
        '--keywords',
        default='Staff Engineer',
        help='Job search keywords (default: Staff Engineer)'
    )
    
    parser.add_argument(
        '--sort-by',
        choices=['date', 'salary', 'level', 'company'],
        default='date',
        help='Sort results by (default: date)'
    )
    
    parser.add_argument(
        '--limit',
        type=int,
        default=10,
        help='Number of detailed listings to show (default: 10)'
    )
    
    parser.add_argument(
        '--output-dir',
        default='results',
        help='Output directory for exported files (default: results)'
    )
    
    return parser.parse_args()


if __name__ == '__main__':
    args = parse_arguments()
    exit_code = main(args)
    exit(exit_code)
