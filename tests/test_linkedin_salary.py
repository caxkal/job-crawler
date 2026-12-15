import unittest
from datetime import datetime
from unittest.mock import Mock, patch

import requests
from bs4 import BeautifulSoup

from models.job_models import JobListing
from scrapers.linkedin_jobs_scraper import LinkedInJobsScraper
from scrapers.skill_extractor import extract_skills
from web.server import _enrich_salary


class LinkedInSalaryTests(unittest.TestCase):
    def setUp(self):
        self.scraper = LinkedInJobsScraper()
        self.url = "https://www.linkedin.com/jobs/view/teamlead-software-at-robert-walters-4498135349/?trackingId=example"

    def test_salary_formats(self):
        cases = [
            ("€80,000.00/yr - €100,000.00/yr", (80000, 100000, "EUR")),
            ("80.000 - 100.000 EUR", (80000, 100000, "EUR")),
            ("$120k - $150k", (120000, 150000, "USD")),
            ("€5,000/month", None),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                card = BeautifulSoup(f'<div class="compensation__salary">{text}</div>', 'html.parser')
                salary = self.scraper._extract_salary(card)
                actual = (salary.min_salary, salary.max_salary, salary.currency) if salary else None
                self.assertEqual(actual, expected)
                if salary:
                    self.assertFalse(salary.is_estimated)

    def test_listing_salary_is_preferred_to_estimates(self):
        response = Mock(status_code=200, content='<div class="compensation__salary">€80,000.00/yr - €100,000.00/yr</div>'.encode())
        self.scraper.session.get = Mock(return_value=response)
        job = JobListing("1", "Teamlead Software", "Robert Walters", "Berlin", "Manager", "",
                         datetime(2026, 1, 1), self.url)

        with patch('web.server.estimate_salary') as estimate:
            _enrich_salary(job, self.scraper)

        estimate.assert_not_called()
        self.assertEqual((job.salary.min_salary, job.salary.max_salary), (80000, 100000))
        self.scraper.session.get.assert_called_once_with(
            'https://www.linkedin.com/jobs/view/teamlead-software-at-robert-walters-4498135349/', timeout=10)

    def test_unrelated_salary_is_not_used(self):
        response = Mock(status_code=200, content=b'<div class="job-search-card__salary-info">$150,000</div>')
        self.scraper.session.get = Mock(return_value=response)
        self.assertIsNone(self.scraper.get_listing_salary(self.url))

    def test_rate_limit_stops_further_detail_requests(self):
        response = Mock(status_code=429)
        response.raise_for_status.side_effect = requests.HTTPError('429')
        self.scraper.session.get = Mock(return_value=response)
        self.assertIsNone(self.scraper.get_listing_salary(self.url))
        self.assertIsNone(self.scraper.get_listing_salary(self.url))
        self.scraper.session.get.assert_called_once()

    def test_other_hosts_are_not_requested(self):
        self.scraper.session.get = Mock()
        self.assertIsNone(self.scraper.get_listing_salary('https://example.com/jobs/view/123'))
        self.assertIsNone(self.scraper.get_listing_salary('https://notlinkedin.com/jobs/view/123'))
        self.scraper.session.get.assert_not_called()

    def test_regional_linkedin_domain_is_supported(self):
        response = Mock(status_code=200, content=b'<div class="compensation__salary">EUR 100,000</div>')
        self.scraper.session.get = Mock(return_value=response)
        salary = self.scraper.get_listing_salary('https://de.linkedin.com/jobs/view/example-123')
        self.assertEqual(salary.min_salary, 100000)
        self.scraper.session.get.assert_called_once_with('https://www.linkedin.com/jobs/view/example-123', timeout=10)

    def test_details_enrich_skills_and_salary_in_one_request(self):
        response = Mock(status_code=200, content=(
            '<div class="compensation__salary">EUR 100,000 - EUR 120,000</div>'
            '<div class="show-more-less-html__markup">Python, JavaScript, Kubernetes, AWS and leadership.</div>'
            '<img class="sub-nav-cta__image" data-delayed-url="https://media.licdn.com/logo.png">'
        ).encode())
        self.scraper.session.get = Mock(return_value=response)
        job = JobListing("1", "Engineer", "Example", "Berlin", "Senior", "",
                         datetime(2026, 1, 1), self.url)
        with patch('web.server.estimate_salary') as estimate:
            _enrich_salary(job, self.scraper)
        self.assertEqual(job.skills, ["Python", "JavaScript", "AWS", "Kubernetes", "Leadership"])
        self.assertEqual(job.salary.max_salary, 120000)
        self.assertEqual(job.logo_url, 'https://media.licdn.com/logo.png')
        self.scraper.session.get.assert_called_once()
        estimate.assert_not_called()

    def test_skill_boundaries_and_deduplication(self):
        self.assertEqual(extract_skills('JavaScript, React.js, Python, python and C++.'),
                         ['Python', 'JavaScript', 'C++', 'React'])
        self.assertEqual(extract_skills('Go to the office; unrelated database.'), [])

    def test_logo_is_taken_from_linkedin_card(self):
        card = BeautifulSoup('''<div class="base-card">
            <h3 class="base-search-card__title">Staff Engineer</h3>
            <h4 class="base-search-card__subtitle">Example</h4>
            <a class="base-card__full-link" href="https://www.linkedin.com/jobs/view/job-123"></a>
            <img class="artdeco-entity-image" data-delayed-url="https://media.licdn.com/logo.png">
        </div>''', 'html.parser')
        self.assertEqual(self.scraper._parse_job_card(card, 'Berlin').logo_url, 'https://media.licdn.com/logo.png')
        card.img['data-delayed-url'] = 'https://notlinkedin.com/logo.png'
        self.assertIsNone(self.scraper._parse_job_card(card, 'Berlin').logo_url)


if __name__ == '__main__':
    unittest.main()