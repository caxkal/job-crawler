"""Local web frontend for the job crawler. Run with: python3 -m web.server"""

import json
import os
import queue
import re
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import statistics

from config.search_config import SEARCH_CONFIG
from models.job_models import Salary
from scrapers.job_board_scraper import JobBoardScraper
from scrapers.linkedin_jobs_scraper import LinkedInJobsScraper
from scrapers.stepstone_scraper import StepStoneScraper
from scrapers.xing_scraper import XingScraper
from scrapers.salary_estimator import estimate_salary
from scrapers.skill_extractor import extract_skills
from web.job_cache import init_cache, load_logo, load_salary, register_logo, save_salary

INDEX_FILE = Path(__file__).resolve().parent / "index.html"
STYLES_FILE = Path(__file__).resolve().parent / "styles.css"
DATABASE_FILE = ROOT / "results" / "jobs.sqlite3"
HOST = "127.0.0.1"
PORT = 8000
RELOAD_CHILD_ENV = "JOBCRAWLER_RELOAD_CHILD"
WATCH_DIRS = ["web", "scrapers", "config", "models", "filters"]

# LinkedIn rate-limits aggressively, so searches run one at a time.
SEARCH_LOCK = threading.Lock()
SEARCHES_LOCK = threading.Lock()
ACTIVE_SEARCHES = {}
SCRAPER_CLASSES = {"linkedin": LinkedInJobsScraper, "stepstone": StepStoneScraper, "xing": XingScraper}
DEFAULT_BOARDS = ["linkedin", "stepstone", "xing"]


def _enrich_salary(job, scraper: JobBoardScraper) -> None:
    if scraper.stop_event.is_set():
        return
    listing_salary, description, logo_url = scraper.get_listing_details(job.job_url)
    if scraper.stop_event.is_set():
        return
    if description:
        job.description = description
    if logo_url:
        job.logo_url = logo_url
    job.skills = extract_skills(job.description)
    if job.salary is not None:
        return
    job.salary = listing_salary
    if job.salary is not None:
        return
    sources = estimate_salary(job.title, job.company)
    if sources:
        job.salary = Salary(
            min_salary=statistics.median(s["min"] for s in sources),
            max_salary=statistics.median(s["max"] for s in sources),
            is_estimated=True,
            sources=sources,
        )


def _scrape(scrapers: list, keywords: str, out: queue.Queue) -> None:
    try:
        for scraper in scrapers:
            if scraper.stop_event.is_set():
                break
            try:
                scraper.search_jobs(keywords)
            except Exception as e:
                print(f"{scraper.board_name} search failed: {e}", file=sys.stderr)
    finally:
        out.put(None)


def _search_keywords(keywords: str, level: str) -> str:
    level_word = "Staff" if level == "Staff" else level
    if re.search(rf"\b{re.escape(level_word)}\b", keywords, re.IGNORECASE):
        return keywords
    if level == "Manager":
        keywords = re.sub(r"\bengineer\b", "Engineering", keywords, flags=re.IGNORECASE)
        return f"{keywords} Manager"
    return f"{level_word} {keywords}"


def _listing_key(job) -> str:
    parsed = urlparse(job.job_url)
    host = (parsed.hostname or "").lower()
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        match = re.search(r'(?:-|/)(\d+)/?$', parsed.path)
        job_id = match.group(1) if match else (parse_qs(parsed.query).get("currentJobId") or [None])[0]
        if job_id and job_id.isdigit():
            return f"linkedin:{job_id}"
    if host.endswith("indeed.com"):
        jk = (parse_qs(parsed.query).get("jk") or [None])[0]
        if jk:
            return f"indeed:{jk}"
    return f"url:{host}{parsed.path.rstrip('/')}"


def _listing_identity(job: dict):
    fields = tuple(" ".join(str(job.get(field) or "").casefold().split())
                   for field in ("company", "title", "location"))
    return fields if all(fields) else None


def stream_search(params: dict, emit, stop_event=None) -> None:
    stop_event = stop_event or threading.Event()
    level = (params.get("levels") or SEARCH_CONFIG["levels"])[0]
    config = {
        **SEARCH_CONFIG,
        "locations": params.get("locations") or SEARCH_CONFIG["locations"],
        "levels": [level],
        "min_salary_eur": 0,
    }
    keywords = _search_keywords(params.get("keywords") or "Software Engineer", level)
    boards = [board for board in (params.get("boards") or DEFAULT_BOARDS) if board in SCRAPER_CLASSES]

    DATABASE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE_FILE)) as database:
        database.execute("""CREATE TABLE IF NOT EXISTS jobs (
            listing_key TEXT PRIMARY KEY, job_json TEXT NOT NULL,
            first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            original_posted TEXT
        )""")
        if "original_posted" not in {row[1] for row in database.execute("PRAGMA table_info(jobs)")}:
            database.execute("ALTER TABLE jobs ADD COLUMN original_posted TEXT")
        init_cache(database)
        database.commit()
        previously_seen = {}
        similar_listings = {}
        saved_jobs = {}
        for key, job_json, first_seen, original_posted, last_seen in database.execute(
                "SELECT listing_key, job_json, first_seen, original_posted, last_seen FROM jobs ORDER BY last_seen DESC, rowid"):
            saved_job = json.loads(job_json)
            saved_jobs[key] = saved_job
            register_logo(database, saved_job.get("company"), saved_job.get("logo_url"))
            if saved_job.get("salary"):
                try:
                    save_salary(database, saved_job.get("company"), saved_job.get("title"), saved_job.get("location"),
                                Salary(**saved_job["salary"]), overwrite=False, fetched_at=last_seen)
                except (TypeError, ValueError):
                    pass
            previous = (first_seen, original_posted or saved_job.get("date_posted"), key)
            previously_seen[key] = previous
            identity = _listing_identity(saved_job)
            if identity:
                existing = similar_listings.get(identity)
                if existing is None or first_seen < existing[0]:
                    similar_listings[identity] = previous
        database.commit()
        found: queue.Queue = queue.Queue()
        scrapers = []
        for board in boards:
            scraper = SCRAPER_CLASSES[board](config)
            scraper.stop_event = stop_event
            scraper.board = board
            scraper.on_match = lambda job, s=scraper: found.put((s, job))
            scrapers.append(scraper)
        threading.Thread(target=_scrape, args=(scrapers, keywords, found), daemon=True).start()

        total = 0
        seen = set()
        while not stop_event.is_set():
            try:
                item = found.get(timeout=0.1)
            except queue.Empty:
                continue
            if item is None:
                break
            if isinstance(item, Exception):
                raise item
            scraper, item = item
            key = _listing_key(item)
            if key in seen:
                continue
            seen.add(key)
            saved_job = saved_jobs.get(key, {})
            if not item.description or item.description == "No description available":
                item.description = saved_job.get("description") or item.description
            if not item.logo_url:
                item.logo_url = saved_job.get("logo_url")
            enriched = queue.Queue(maxsize=1)

            def enrich(job, output):
                try:
                    _enrich_salary(job, scraper)
                    output.put(None)
                except Exception as error:
                    output.put(error)

            threading.Thread(target=enrich, args=(item, enriched), daemon=True).start()
            while not stop_event.is_set():
                try:
                    error = enriched.get(timeout=0.1)
                    if error:
                        raise error
                    break
                except queue.Empty:
                    continue
            if stop_event.is_set():
                break
            salary_source = "live"
            cached_at = None
            with database:
                logo_url = register_logo(database, item.company, item.logo_url)
                if item.salary:
                    save_salary(database, item.company, item.title, item.location, item.salary)
                else:
                    cached = load_salary(database, item.company, item.title, item.location)
                    if cached:
                        item.salary, cached_at = cached
                        salary_source = "localDB"
            job = item.to_dict()
            job["board"] = scraper.board
            if item.salary:
                job["salary_source"] = salary_source
                job["salary_cached_at"] = cached_at
            identity = _listing_identity(job)
            similar = similar_listings.get(identity) if identity else None
            previous = previously_seen.get(key)
            with database:
                inserted = database.execute(
                    "INSERT OR IGNORE INTO jobs (listing_key, job_json, original_posted) VALUES (?, ?, ?)",
                    (key, json.dumps(job, ensure_ascii=False), job.get("date_posted")),
                ).rowcount == 1
                if not inserted:
                    database.execute("UPDATE jobs SET job_json = ?, last_seen = CURRENT_TIMESTAMP, original_posted = COALESCE(original_posted, ?) WHERE listing_key = ?",
                                     (json.dumps(job, ensure_ascii=False), previous[1] if previous else job.get("date_posted"), key))
                first_seen = database.execute("SELECT first_seen FROM jobs WHERE listing_key = ?", (key,)).fetchone()[0]
            earliest = min((entry for entry in (previous, similar) if entry), key=lambda entry: entry[0], default=None)
            job["is_new"] = inserted and similar is None
            job["is_similar"] = similar is not None and similar[2] != key
            job["first_seen"] = earliest[0] if earliest else first_seen
            job["original_posted"] = earliest[1] if earliest else job.get("date_posted")
            if logo_url:
                job["logo_url"] = logo_url
            total += 1
            emit({"type": "job", "job": job})
        emit({"type": "stopped" if stop_event.is_set() else "done", "keywords": keywords, "total": total})


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, INDEX_FILE.read_bytes(), "text/html; charset=utf-8", "no-store")
        elif path == "/styles.css":
            self._send(200, STYLES_FILE.read_bytes(), "text/css; charset=utf-8", "no-store")
        elif path == "/api/config":
            self._json(200, SEARCH_CONFIG)
        elif re.fullmatch(r"/api/logo/[0-9a-f]{64}", path) and DATABASE_FILE.exists():
            with closing(sqlite3.connect(DATABASE_FILE)) as database:
                logo = load_logo(database, path.rsplit('/', 1)[-1])
            if logo:
                self._send(200, logo[0], logo[1], "public, max-age=86400")
            else:
                self._json(404, {"error": "logo unavailable"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/search", "/api/search/stop"):
            self._json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", 0))
        try:
            params = json.loads(self.rfile.read(length) or b"{}")
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return

        search_id = params.get("search_id")
        if path == "/api/search/stop":
            with SEARCHES_LOCK:
                stop_event = ACTIVE_SEARCHES.get(search_id) if isinstance(search_id, str) else None
                if stop_event:
                    stop_event.set()
            self._json(200, {"stopping": bool(stop_event)})
            return

        if not isinstance(search_id, str) or not re.fullmatch(r"[0-9a-f]{32}", search_id):
            search_id = uuid.uuid4().hex
        stop_event = threading.Event()
        with SEARCHES_LOCK:
            if search_id in ACTIVE_SEARCHES:
                self._json(409, {"error": "Search already running"})
                return
            ACTIVE_SEARCHES[search_id] = stop_event

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

        def emit(event: dict) -> None:
            self.wfile.write((json.dumps(event, ensure_ascii=False, default=str) + "\n").encode("utf-8"))
            self.wfile.flush()

        self.close_connection = True
        try:
            emit({"type": "started", "search_id": search_id})
            while not stop_event.is_set():
                if SEARCH_LOCK.acquire(timeout=0.1):
                    try:
                        if not stop_event.is_set():
                            stream_search(params, emit, stop_event)
                        else:
                            emit({"type": "stopped", "total": 0})
                    finally:
                        SEARCH_LOCK.release()
                    break
            else:
                emit({"type": "stopped", "total": 0})
        except Exception as e:
            try:
                emit({"type": "error", "error": str(e)})
            except (BrokenPipeError, ConnectionResetError):
                pass
        finally:
            stop_event.set()
            with SEARCHES_LOCK:
                ACTIVE_SEARCHES.pop(search_id, None)

    def _json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _send(self, status: int, body: bytes, content_type: str, cache_control: str = ""):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if cache_control:
            self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(body)


def _watched_mtimes() -> dict:
    files = [ROOT / "main.py"]
    for directory in WATCH_DIRS:
        files += (ROOT / directory).rglob("*.py")
        files += (ROOT / directory).rglob("*.html")
    return {str(p): p.stat().st_mtime for p in files if p.exists()}


def run_with_reload():
    env = {**os.environ, RELOAD_CHILD_ENV: "1"}
    proc = None
    last = None
    try:
        while True:
            mtimes = _watched_mtimes()
            if mtimes != last:
                if proc:
                    proc.terminate()
                    proc.wait()
                    print("Source changed, restarting server", flush=True)
                proc = subprocess.Popen([sys.executable, "-m", "web.server"], cwd=ROOT, env=env)
                last = mtimes
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        if proc:
            proc.terminate()


def main():
    if "--debug" in sys.argv and not os.environ.get(RELOAD_CHILD_ENV):
        run_with_reload()
        return

    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Job crawler UI running at http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
