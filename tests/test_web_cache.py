import json
import sqlite3
import threading
import unittest
from base64 import b64decode
from contextlib import closing
from copy import deepcopy
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.request import urlopen

from models.job_models import JobListing, Salary
from web.job_cache import init_cache, load_logo, load_salary, register_logo, save_salary
from web.server import Handler, stream_search

PNG_IMAGE = b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l7sAAAAASUVORK5CYII=')


class WebCacheTests(unittest.TestCase):
    def test_salary_cache_is_scoped_and_preserves_saved_date(self):
        with closing(sqlite3.connect(':memory:')) as database:
            init_cache(database)
            save_salary(database, 'Example Co', 'Staff Engineer', 'Berlin', Salary(80000, 120000),
                        fetched_at='2026-01-02 12:00:00')
            save_salary(database, 'example co', 'staff engineer', 'BERLIN', Salary(1, 2), overwrite=False)
            salary, saved_at = load_salary(database, ' EXAMPLE  CO ', 'Staff Engineer', 'berlin')
            self.assertEqual((salary.min_salary, salary.max_salary, saved_at), (80000, 120000, '2026-01-02 12:00:00'))
            self.assertIsNone(load_salary(database, 'Example Co', 'Manager', 'Berlin'))
            self.assertIsNone(load_salary(database, 'Example Co', 'Staff Engineer', 'Munich'))
            self.assertIsNone(load_salary(database, 'Unknown', 'Staff Engineer', 'Berlin'))

    def test_search_reuses_company_logo_and_salary_when_live_lookup_fails(self):
        job = JobListing('1', 'Staff Engineer', 'Example Co', 'Berlin', 'Staff Engineer', '',
                         datetime(2026, 1, 1), 'https://www.linkedin.com/jobs/view/job-123/',
                         salary=Salary(80000, 120000), logo_url='https://media.licdn.com/logo.png')
        listings = [job]

        class FakeScraper:
            def __init__(self, config):
                self.on_match = lambda listing: None

            def get_listing_details(self, url):
                return None, None, None

            def search_jobs(self, keywords):
                for listing in listings:
                    self.on_match(listing)

        with TemporaryDirectory() as directory:
            database_file = Path(directory) / 'jobs.sqlite3'
            with patch('web.server.DATABASE_FILE', database_file), patch('web.server.LinkedInJobsScraper', FakeScraper), patch('web.server.estimate_salary', return_value=[]):
                first = []
                stream_search({'levels': ['Staff Engineer']}, first.append)
                self.assertEqual(first[0]['job']['salary_source'], 'live')
                logo_url = first[0]['job']['logo_url']
                self.assertTrue(logo_url.startswith('/api/logo/'))

                repeat = deepcopy(job)
                repeat.salary = None
                repeat.logo_url = None
                repeat.job_url = 'https://www.linkedin.com/jobs/view/job-456/'
                listings[:] = [repeat]
                second = []
                stream_search({'levels': ['Staff Engineer']}, second.append)
                self.assertEqual(second[0]['job']['salary_source'], 'localDB')
                self.assertEqual(second[0]['job']['salary']['max_salary'], 120000)
                self.assertTrue(second[0]['job']['salary_cached_at'])
                self.assertEqual(second[0]['job']['logo_url'], logo_url)

                repeat.salary = Salary(95000, 140000)
                repeat.job_url = 'https://www.linkedin.com/jobs/view/job-999/'
                updated = []
                stream_search({'levels': ['Staff Engineer']}, updated.append)
                self.assertEqual(updated[0]['job']['salary_source'], 'live')
                repeat.salary = None
                repeat.job_url = 'https://www.linkedin.com/jobs/view/job-1000/'
                cached_again = []
                stream_search({'levels': ['Staff Engineer']}, cached_again.append)
                self.assertEqual(cached_again[0]['job']['salary_source'], 'localDB')
                self.assertEqual(cached_again[0]['job']['salary']['max_salary'], 140000)

                repeat.salary = None
                repeat.title = 'Engineering Manager'
                repeat.location = 'Munich'
                repeat.job_url = 'https://www.linkedin.com/jobs/view/job-789/'
                third = []
                stream_search({'levels': ['Manager']}, third.append)
                self.assertIsNone(third[0]['job']['salary'])
                self.assertEqual(third[0]['job']['logo_url'], logo_url)

    def test_logo_is_downloaded_once_and_served_by_http(self):
        with TemporaryDirectory() as directory:
            database_file = Path(directory) / 'jobs.sqlite3'
            with closing(sqlite3.connect(database_file)) as database, database:
                init_cache(database)
                path = register_logo(database, 'Example Co', 'https://media.licdn.com/logo.png')
            response = Mock(status_code=200, headers={'Content-Type': 'image/png'})
            response.iter_content.return_value = [PNG_IMAGE]
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            with patch('web.server.DATABASE_FILE', database_file), patch('web.job_cache.requests.get', return_value=response) as download:
                thread.start()
                try:
                    url = f'http://127.0.0.1:{server.server_port}{path}'
                    with urlopen(url) as first, urlopen(url) as second:
                        self.assertEqual(first.read(), PNG_IMAGE)
                        self.assertEqual(second.read(), PNG_IMAGE)
                        self.assertEqual(first.headers['Content-Type'], 'image/png')
                        self.assertIn('max-age', first.headers['Cache-Control'])
                    download.assert_called_once()
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join()

    def test_existing_job_salaries_seed_cache_with_original_date(self):
        job = JobListing('1', 'Staff Engineer', 'Example Co', 'Berlin', 'Staff Engineer', '',
                         datetime(2026, 1, 1), 'https://www.linkedin.com/jobs/view/job-123/',
                         salary=Salary(80000, 120000))
        original = job.to_dict()
        job.salary = None

        class FakeScraper:
            def __init__(self, config):
                self.on_match = lambda listing: None

            def get_listing_details(self, url):
                return None, None, None

            def search_jobs(self, keywords):
                self.on_match(job)

        with TemporaryDirectory() as directory:
            database_file = Path(directory) / 'jobs.sqlite3'
            with closing(sqlite3.connect(database_file)) as database, database:
                database.execute('CREATE TABLE jobs (listing_key TEXT PRIMARY KEY, job_json TEXT NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, original_posted TEXT)')
                database.execute('INSERT INTO jobs VALUES (?, ?, ?, ?, ?)',
                                 ('linkedin:123', json.dumps(original), '2026-01-02', '2026-02-03', '2026-01-01'))
            events = []
            with patch('web.server.DATABASE_FILE', database_file), patch('web.server.LinkedInJobsScraper', FakeScraper), patch('web.server.estimate_salary', return_value=[]):
                stream_search({'levels': ['Staff Engineer']}, events.append)
            self.assertEqual(events[0]['job']['salary_source'], 'localDB')
            self.assertEqual(events[0]['job']['salary_cached_at'], '2026-02-03')
            self.assertEqual(events[0]['job']['salary']['max_salary'], 120000)

    def test_logo_rejects_untrusted_urls_and_invalid_images(self):
        with closing(sqlite3.connect(':memory:')) as database:
            init_cache(database)
            self.assertIsNone(register_logo(database, 'Example', 'https://notlinkedin.com/logo.png'))
            path = register_logo(database, 'Example', 'https://media.licdn.com/logo.png')
            key = path.rsplit('/', 1)[-1]
            response = Mock(status_code=200, headers={'Content-Type': 'text/html'})
            with patch('web.job_cache.requests.get', return_value=response):
                self.assertIsNone(load_logo(database, key))
            response.close.assert_called_once()
            response = Mock(status_code=200, headers={'Content-Type': 'image/png'})
            response.iter_content.return_value = [b'not an image']
            with patch('web.job_cache.requests.get', return_value=response):
                self.assertIsNone(load_logo(database, key))


if __name__ == '__main__':
    unittest.main()