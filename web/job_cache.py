"""Local cache for reusable company and job information."""

import hashlib
import json
from dataclasses import asdict
from urllib.parse import urlparse

import requests

from models.job_models import Salary

# Hosts that company logos may be downloaded from (LinkedIn, StepStone, Xing, Indeed)
LOGO_HOST_SUFFIXES = (
    '.licdn.com', '.stepstone.de', '.stepstone.com',
    '.xing.com', '.xingcdn.com', '.indeed.com', '.indeedcdn.com',
)


def is_trusted_logo_url(url):
    parsed = urlparse(url or '')
    return parsed.scheme == 'https' and (parsed.hostname or '').endswith(LOGO_HOST_SUFFIXES)


def init_cache(database):
    database.execute("""CREATE TABLE IF NOT EXISTS salary_cache (
        company TEXT NOT NULL, title TEXT NOT NULL, location TEXT NOT NULL,
        salary_json TEXT NOT NULL, fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (company, title, location)
    )""")
    database.execute("""CREATE TABLE IF NOT EXISTS company_logos (
        company_key TEXT PRIMARY KEY, source_url TEXT NOT NULL,
        image BLOB, content_type TEXT
    )""")


def _salary_key(company, title, location):
    values = tuple(" ".join(str(value or "").casefold().split()) for value in (company, title, location))
    return values if all(value and value != "unknown" for value in values) else None


def save_salary(database, company, title, location, salary, overwrite=True, fetched_at=None):
    key = _salary_key(company, title, location)
    if not key or not salary or (salary.min_salary is None and salary.max_salary is None):
        return
    action = "DO UPDATE SET salary_json = excluded.salary_json, fetched_at = excluded.fetched_at" if overwrite else "DO NOTHING"
    database.execute(
        f"INSERT INTO salary_cache (company, title, location, salary_json, fetched_at) VALUES (?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP)) ON CONFLICT(company, title, location) {action}",
        (*key, json.dumps(asdict(salary), ensure_ascii=False), fetched_at),
    )


def load_salary(database, company, title, location):
    key = _salary_key(company, title, location)
    if not key:
        return None
    row = database.execute(
        "SELECT salary_json, fetched_at FROM salary_cache WHERE company = ? AND title = ? AND location = ?", key
    ).fetchone()
    return (Salary(**json.loads(row[0])), row[1]) if row else None


LEGAL_SUFFIXES = {'gmbh', 'ag', 'se', 'kg', 'co', '&', 'co.', 'ug', 'mbh', 'inc', 'inc.', 'ltd', 'ltd.',
                  'llc', 'plc', 'sa', 'bv', 'group', 'germany', 'deutschland'}


def _company_key(company):
    words = " ".join(str(company or "").casefold().split()).split(" ")
    while len(words) > 1 and words[-1] in LEGAL_SUFFIXES:
        words.pop()
    name = " ".join(words)
    if not name or name == "unknown":
        return None
    return hashlib.sha256(name.encode('utf-8')).hexdigest()


def _is_linkedin_logo(url):
    return (urlparse(url or '').hostname or '').endswith('.licdn.com')


def register_logo(database, company, source_url):
    key = _company_key(company)
    if not key:
        return None
    if is_trusted_logo_url(source_url):
        row = database.execute("SELECT source_url FROM company_logos WHERE company_key = ?", (key,)).fetchone()
        if row is None or _is_linkedin_logo(source_url) or not _is_linkedin_logo(row[0]):
            database.execute(
                "INSERT INTO company_logos (company_key, source_url) VALUES (?, ?) "
                "ON CONFLICT(company_key) DO UPDATE SET source_url = excluded.source_url, "
                "image = CASE WHEN company_logos.source_url = excluded.source_url THEN company_logos.image END, "
                "content_type = CASE WHEN company_logos.source_url = excluded.source_url THEN company_logos.content_type END",
                (key, source_url),
            )
    row = database.execute("SELECT 1 FROM company_logos WHERE company_key = ?", (key,)).fetchone()
    return f"/api/logo/{key}" if row else None


def load_logo(database, key):
    row = database.execute(
        "SELECT source_url, image, content_type FROM company_logos WHERE company_key = ?", (key,)
    ).fetchone()
    if not row:
        return None
    source_url, image, content_type = row
    if image and content_type:
        return image, content_type
    if not is_trusted_logo_url(source_url):
        return None
    response = None
    try:
        response = requests.get(source_url, stream=True, timeout=(3, 8), allow_redirects=False)
        if response.status_code != 200:
            return None
        content_type = response.headers.get('Content-Type', '').split(';', 1)[0].strip().lower()
        if content_type not in {'image/png', 'image/jpeg', 'image/webp', 'image/gif'}:
            return None
        parts = []
        size = 0
        for chunk in response.iter_content(chunk_size=65536):
            size += len(chunk)
            if size > 1024 * 1024:
                return None
            parts.append(chunk)
        image = b''.join(parts)
        signatures = {
            'image/png': image.startswith(b'\x89PNG\r\n\x1a\n'),
            'image/jpeg': image.startswith(b'\xff\xd8\xff'),
            'image/gif': image.startswith((b'GIF87a', b'GIF89a')),
            'image/webp': len(image) >= 12 and image[:4] == b'RIFF' and image[8:12] == b'WEBP',
        }
        if not signatures[content_type]:
            return None
        with database:
            database.execute("UPDATE company_logos SET image = ?, content_type = ? WHERE company_key = ?",
                             (image, content_type, key))
        return image, content_type
    except requests.RequestException:
        return None
    finally:
        if response is not None:
            response.close()