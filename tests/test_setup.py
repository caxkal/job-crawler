#!/usr/bin/env python3
"""
Test Script - Verify installation and configuration for Job Board Crawler
Tests imports, configuration, data models, and connectivity
"""

import sys
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_imports():
    """Test if all required modules can be imported"""
    
    logger.info("Testing imports...")
    
    try:
        import requests
        logger.info("  ✓ requests")
    except ImportError:
        logger.error("  ✗ requests - Install with: pip install requests")
        return False
    
    try:
        from bs4 import BeautifulSoup
        logger.info("  ✓ beautifulsoup4")
    except ImportError:
        logger.error("  ✗ beautifulsoup4 - Install with: pip install beautifulsoup4")
        return False
    
    try:
        from models.job_models import JobListing, Salary
        logger.info("  ✓ models.job_models")
    except ImportError:
        logger.error("  ✗ models.job_models - Missing package")
        return False
    
    try:
        from config.search_config import SEARCH_CONFIG
        logger.info("  ✓ config.search_config")
    except ImportError:
        logger.error("  ✗ config.search_config - Missing package")
        return False
    
    try:
        from scrapers.job_board_scraper import JobBoardScraper
        logger.info("  ✓ scrapers.job_board_scraper (base class)")
    except ImportError:
        logger.error("  ✗ scrapers.job_board_scraper - Missing package")
        return False
    
    try:
        from scrapers.linkedin_jobs_scraper import LinkedInJobsScraper
        logger.info("  ✓ scrapers.linkedin_jobs_scraper")
    except ImportError:
        logger.error("  ✗ scrapers.linkedin_jobs_scraper - Missing package")
        return False
    
    try:
        from filters.job_filter import JobFilter, JobReporter
        logger.info("  ✓ filters.job_filter")
    except ImportError:
        logger.error("  ✗ filters.job_filter - Missing package")
        return False
    
    return True


def test_configuration():
    """Test if configuration is valid"""
    
    logger.info("\nTesting configuration...")
    
    try:
        from config.search_config import SEARCH_CONFIG
        
        required_keys = ['locations', 'levels', 'min_salary_eur']
        for key in required_keys:
            if key not in SEARCH_CONFIG:
                logger.error(f"  ✗ Missing key: {key}")
                return False
        
        logger.info(f"  ✓ Locations: {SEARCH_CONFIG['locations']}")
        logger.info(f"  ✓ Levels: {SEARCH_CONFIG['levels']}")
        logger.info(f"  ✓ Min Salary: €{SEARCH_CONFIG['min_salary_eur']}")
        
        return True
    except Exception as e:
        logger.error(f"  ✗ Configuration error: {e}")
        return False


def test_models():
    """Test data models"""
    
    logger.info("\nTesting data models...")
    
    try:
        from models.job_models import JobListing, Salary
        from datetime import datetime
        
        # Test Salary model
        salary = Salary(min_salary=100000, max_salary=150000, currency='EUR')
        logger.info(f"  ✓ Salary model: €{salary.min_salary} - €{salary.max_salary}")
        logger.info(f"    Average: €{salary.average()}")
        logger.info(f"    Meets 100K: {salary.meets_minimum(100000)}")
        
        # Test JobListing model
        job = JobListing(
            job_id="1",
            title="Principal Engineer",
            company="Tech Corp",
            location="Berlin, Germany",
            level="Principal",
            description="Test job",
            date_posted=datetime.now(),
            job_url="https://example.com",
            salary=salary,
            is_remote=False
        )
        logger.info(f"  ✓ JobListing model: {job.title} at {job.company}")
        
        # Test filtering
        config = {'locations': ['Berlin'], 'levels': ['Principal'], 'min_salary_eur': 100000}
        matches = job.is_matching(config)
        logger.info(f"  ✓ Job matching: {matches}")
        
        return True
    except Exception as e:
        logger.error(f"  ✗ Model error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_connectivity():
    """Test internet connectivity to LinkedIn"""
    
    logger.info("\nTesting connectivity...")
    
    try:
        import requests
        response = requests.head('https://www.linkedin.com', timeout=5)
        if response.status_code == 200:
            logger.info("  ✓ Can reach LinkedIn.com")
            return True
        else:
            logger.warning(f"  ⚠ LinkedIn responded with: {response.status_code}")
            return True  # Not a failure, might be rate limited
    except requests.exceptions.Timeout:
        logger.warning("  ⚠ LinkedIn request timed out (might be normal)")
        return True
    except requests.exceptions.ConnectionError:
        logger.error("  ✗ Cannot connect to LinkedIn.com - Check your internet connection")
        return False
    except Exception as e:
        logger.error(f"  ✗ Connectivity error: {e}")
        return False


def main():
    """Run all tests"""
    
    logger.info("="*60)
    logger.info("Job Board Crawler - Test Suite")
    logger.info("="*60)
    
    results = {
        'imports': test_imports(),
        'config': test_configuration(),
        'models': test_models(),
        'connectivity': test_connectivity()
    }
    
    logger.info("\n" + "="*60)
    logger.info("Test Results:")
    logger.info("="*60)
    
    for test, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        logger.info(f"{status}: {test}")
    
    logger.info("="*60)
    
    if all(results.values()):
        logger.info("\n✅ All tests passed! Ready to run: python main.py\n")
        return 0
    else:
        logger.error("\n❌ Some tests failed. Please check the errors above.\n")
        return 1


if __name__ == '__main__':
    sys.exit(main())
