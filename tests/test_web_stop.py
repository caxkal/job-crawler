import json
import threading
import unittest
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import requests

from models.job_models import JobListing, Salary
from web.server import Handler, SEARCH_LOCK


class StopSearchTests(unittest.TestCase):
    def test_stop_during_slow_enrichment_keeps_results_and_releases_lock(self):
        blocked = threading.Event()
        release = threading.Event()
        jobs = [
            JobListing(str(index), f"Senior Engineer {index}", "Example", "Berlin", "Senior", "",
                       datetime(2026, 1, 1), f"https://example.com/{index}", salary=Salary(100000, 120000))
            for index in (1, 2)
        ]

        class FakeScraper:
            def __init__(self, config):
                self.on_match = lambda job: None

            def search_jobs(self, keywords):
                for job in jobs:
                    self.on_match(job)

            def get_listing_details(self, url):
                if url.endswith('/2'):
                    blocked.set()
                    release.wait(5)
                return None, None, None

        with TemporaryDirectory() as directory, patch('web.server.DATABASE_FILE', Path(directory) / 'jobs.sqlite3'), patch('web.server.LinkedInJobsScraper', FakeScraper):
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            base_url = f'http://127.0.0.1:{server.server_port}'
            search_id = 'a' * 32
            try:
                with requests.post(base_url + '/api/search', json={'search_id': search_id, 'levels': ['Senior']}, stream=True, timeout=3) as response:
                    lines = response.iter_lines(chunk_size=1)
                    self.assertEqual(json.loads(next(lines))['type'], 'started')
                    self.assertEqual(json.loads(next(lines))['job']['title'], 'Senior Engineer 1')
                    self.assertTrue(blocked.wait(3))
                    stopped = requests.post(base_url + '/api/search/stop', json={'search_id': search_id}, timeout=3)
                    self.assertTrue(stopped.json()['stopping'])
                    event = json.loads(next(lines))
                    self.assertEqual((event['type'], event['total']), ('stopped', 1))
                    self.assertTrue(SEARCH_LOCK.acquire(timeout=2))
                    SEARCH_LOCK.release()
            finally:
                release.set()
                server.shutdown()
                server.server_close()
                worker.join(timeout=3)

    def test_queued_search_can_be_stopped(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base_url = f'http://127.0.0.1:{server.server_port}'
        search_id = 'b' * 32
        SEARCH_LOCK.acquire()
        try:
            with requests.post(base_url + '/api/search', json={'search_id': search_id}, stream=True, timeout=3) as response:
                lines = response.iter_lines(chunk_size=1)
                self.assertEqual(json.loads(next(lines))['type'], 'started')
                self.assertTrue(requests.post(base_url + '/api/search/stop', json={'search_id': search_id}, timeout=3).json()['stopping'])
                self.assertEqual(json.loads(next(lines))['type'], 'stopped')
        finally:
            SEARCH_LOCK.release()
            server.shutdown()
            server.server_close()
            worker.join(timeout=3)


if __name__ == '__main__':
    unittest.main()