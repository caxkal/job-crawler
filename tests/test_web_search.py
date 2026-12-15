import json
import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from config.search_config import LINKEDIN_SEARCH_URL
from models.job_models import JobListing, Salary
from web.server import _search_keywords, stream_search


class WebSearchTests(unittest.TestCase):
    def test_level_search_phrases(self):
        cases = [
            ("Software Engineer", "Principal", "Principal Software Engineer"),
            ("Software Engineer", "Staff Engineer", "Staff Software Engineer"),
            ("Software Engineer", "Senior", "Senior Software Engineer"),
            ("Software Engineer", "Manager", "Software Engineering Manager"),
            ("staff software engineer", "Staff Engineer", "staff software engineer"),
            ("Software Engineering Manager", "Manager", "Software Engineering Manager"),
        ]
        for keywords, level, expected in cases:
            with self.subTest(keywords=keywords, level=level):
                self.assertEqual(_search_keywords(keywords, level), expected)

    def test_search_uses_selected_level_and_query(self):
        job = JobListing(
            job_id="1", title="Staff Software Engineer", company="Example",
            location="Berlin", level="Staff Engineer", description="",
            date_posted=datetime(2026, 1, 1), job_url="https://example.com",
            salary=Salary(min_salary=50000, max_salary=70000),
        )
        seen = {}

        class FakeScraper:
            def __init__(self, config):
                self.config = config
                seen["levels"] = config["levels"]
                self.on_match = lambda listing: None

            def get_listing_details(self, url):
                return None, None, None

            def search_jobs(self, keywords):
                seen["keywords"] = keywords
                if job.is_matching(self.config):
                    self.on_match(job)

        events = []
        with TemporaryDirectory() as directory, patch("web.server.DATABASE_FILE", Path(directory) / "jobs.sqlite3"), patch("web.server.LinkedInJobsScraper", FakeScraper):
            stream_search({"keywords": "Software Engineer", "locations": ["Berlin"],
                           "levels": ["Staff Engineer"], "min_salary_eur": 100000}, events.append)

        self.assertEqual(seen, {"levels": ["Staff Engineer"], "keywords": "Staff Software Engineer"})
        self.assertEqual([event["type"] for event in events], ["job", "done"])
        self.assertEqual(events[-1]["keywords"], "Staff Software Engineer")

    def test_linkedin_url_does_not_restrict_experience_level(self):
        self.assertNotIn("f_E", parse_qs(urlparse(LINKEDIN_SEARCH_URL).query))

    def test_persists_jobs_and_identifies_new_listings_across_searches(self):
        job = JobListing(
            job_id="old-slug", title="Staff Engineer", company="Example",
            location="Berlin", level="Staff Engineer", description="Python and Kubernetes",
            date_posted=datetime(2026, 1, 1),
            job_url="https://www.linkedin.com/jobs/view/staff-engineer-123/?trackingId=first",
            salary=Salary(min_salary=80000, max_salary=120000),
            logo_url="https://media.licdn.com/logo.png",
        )
        duplicate = deepcopy(job)
        duplicate.job_url = "https://de.linkedin.com/jobs/view/another-title-123?trackingId=second"
        fresh = deepcopy(job)
        fresh.title = "Staff Platform Engineer"
        fresh.job_url = "https://www.linkedin.com/jobs/view/staff-engineer-456/"
        listings = [job, duplicate]

        class FakeScraper:
            def __init__(self, config):
                self.on_match = lambda listing: None

            def get_listing_details(self, url):
                return None, None, None

            def search_jobs(self, keywords):
                for listing in listings:
                    self.on_match(listing)

        with TemporaryDirectory() as directory:
            database_file = Path(directory) / "results" / "jobs.sqlite3"
            with patch("web.server.DATABASE_FILE", database_file), patch("web.server.LinkedInJobsScraper", FakeScraper):
                first = []
                stream_search({"levels": ["Staff Engineer"]}, first.append)
                self.assertEqual(len(first), 2)
                self.assertTrue(first[0]["job"]["is_new"])
                self.assertEqual(first[-1]["total"], 1)

                duplicate.title = "Updated Staff Engineer"
                duplicate.description = "No description available"
                duplicate.logo_url = None
                listings[:] = [duplicate, fresh]
                second = []
                stream_search({"levels": ["Staff Engineer"]}, second.append)
                self.assertFalse(second[0]["job"]["is_new"])
                self.assertTrue(second[1]["job"]["is_new"])
                self.assertEqual(second[-1]["total"], 2)

            with closing(sqlite3.connect(database_file)) as database:
                rows = database.execute("SELECT listing_key, job_json, first_seen, last_seen FROM jobs ORDER BY listing_key").fetchall()
            self.assertEqual([row[0] for row in rows], ["linkedin:123", "linkedin:456"])
            self.assertEqual(json.loads(rows[0][1])["title"], "Updated Staff Engineer")
            self.assertEqual(json.loads(rows[0][1])["salary"]["max_salary"], 120000)
            self.assertEqual(json.loads(rows[0][1])["skills"], ["Python", "Kubernetes"])
            self.assertEqual(json.loads(rows[0][1])["logo_url"], "https://media.licdn.com/logo.png")
            self.assertTrue(rows[0][2])
            self.assertTrue(rows[0][3])

    def test_reposts_keep_original_dates_and_distinct_locations(self):
        original = JobListing(
            job_id="123", title="Staff Engineer", company="Example",
            location="Berlin", level="Staff Engineer", description="",
            date_posted=datetime(2026, 1, 1),
            job_url="https://www.linkedin.com/jobs/view/staff-engineer-123/",
            salary=Salary(min_salary=80000, max_salary=120000),
        )
        repost = deepcopy(original)
        repost.job_url = "https://www.linkedin.com/jobs/view/staff-engineer-456/"
        repost.title = " STAFF  ENGINEER "
        repost.company = "example"
        repost.date_posted = datetime(2026, 3, 1)
        elsewhere = deepcopy(repost)
        elsewhere.location = "Munich"
        elsewhere.job_url = "https://www.linkedin.com/jobs/view/staff-engineer-789/"
        listings = [original]

        class FakeScraper:
            def __init__(self, config):
                self.on_match = lambda listing: None

            def get_listing_details(self, url):
                return None, None, None

            def search_jobs(self, keywords):
                for listing in listings:
                    self.on_match(listing)

        with TemporaryDirectory() as directory:
            database_file = Path(directory) / "jobs.sqlite3"
            with patch("web.server.DATABASE_FILE", database_file), patch("web.server.LinkedInJobsScraper", FakeScraper):
                stream_search({"levels": ["Staff Engineer"]}, lambda event: None)
                with closing(sqlite3.connect(database_file)) as database, database:
                    database.execute("UPDATE jobs SET first_seen = '2026-01-02 12:00:00'")
                original.date_posted = datetime(2026, 2, 1)
                listings[:] = [original, repost, elsewhere]
                events = []
                stream_search({"levels": ["Staff Engineer"]}, events.append)
                same, similar, different = [event["job"] for event in events if event["type"] == "job"]
                self.assertFalse(same["is_new"])
                self.assertFalse(same["is_similar"])
                self.assertEqual(same["original_posted"][:10], "2026-01-01")
                self.assertEqual(same["date_posted"][:10], "2026-02-01")
                self.assertFalse(similar["is_new"])
                self.assertTrue(similar["is_similar"])
                self.assertEqual(similar["original_posted"][:10], "2026-01-01")
                self.assertEqual(similar["first_seen"][:10], "2026-01-02")
                self.assertEqual(similar["date_posted"][:10], "2026-03-01")
                self.assertTrue(different["is_new"])

                listings[:] = [repost]
                again = []
                stream_search({"levels": ["Staff Engineer"]}, again.append)
                self.assertTrue(again[0]["job"]["is_similar"])
                self.assertEqual(again[0]["job"]["original_posted"][:10], "2026-01-01")

    def test_existing_database_is_upgraded_without_losing_posted_date(self):
        job = JobListing(
            job_id="123", title="Staff Engineer", company="Example", location="Berlin",
            level="Staff Engineer", description="", date_posted=datetime(2026, 1, 1),
            job_url="https://www.linkedin.com/jobs/view/staff-engineer-123/",
            salary=Salary(min_salary=80000, max_salary=120000),
        )

        class FakeScraper:
            def __init__(self, config):
                self.on_match = lambda listing: None

            def get_listing_details(self, url):
                return None, None, None

            def search_jobs(self, keywords):
                self.on_match(job)

        with TemporaryDirectory() as directory:
            database_file = Path(directory) / "jobs.sqlite3"
            with closing(sqlite3.connect(database_file)) as database, database:
                database.execute("CREATE TABLE jobs (listing_key TEXT PRIMARY KEY, job_json TEXT NOT NULL, first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
                database.execute("INSERT INTO jobs (listing_key, job_json) VALUES (?, ?)",
                                 ("linkedin:123", json.dumps(job.to_dict())))
            job.date_posted = datetime(2026, 2, 1)
            events = []
            with patch("web.server.DATABASE_FILE", database_file), patch("web.server.LinkedInJobsScraper", FakeScraper):
                stream_search({"levels": ["Staff Engineer"]}, events.append)
            self.assertEqual(events[0]["job"]["original_posted"][:10], "2026-01-01")
            self.assertEqual(events[0]["job"]["date_posted"][:10], "2026-02-01")


if __name__ == "__main__":
    unittest.main()