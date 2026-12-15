# Job Board Crawler - Extensible Job Search Platform

A comprehensive, modular Python web scraper for finding job opportunities across multiple job boards with customizable filters:
- **Primary Support**: LinkedIn (with easy extension for Indeed, Stack Overflow, etc.)
- **Locations**: Berlin area or Fully Remote  
- **Position Levels**: Principal, Manager, or Staff Engineer
- **Salary**: 100,000+ EUR (optional)

## Key Features

✅ **Multi-job-board support**: LinkedIn, with architecture for Indeed, Stack Overflow, Glassdoor, etc.  
✅ **Extensible scraper architecture**: Abstract base class for easy integration of new sources  
✅ **Multi-location search**: Berlin + Remote with OR logic  
✅ **Level filtering**: Principal, Manager, Staff Engineer  
✅ **Salary extraction**: Parse and filter €100K+ positions  
✅ **Deduplication**: Remove duplicate job listings  
✅ **Sorting**: By date, salary, level, or company  
✅ **Statistics**: Aggregate data analysis  
✅ **Multiple exports**: JSON and CSV formats  
✅ **Error handling**: Network errors, missing data, structure changes  
✅ **Logging**: Detailed logs for debugging  
✅ **Respectful scraping**: Delays between requests  

## Project Structure

```
jobs-crawler/
├── config/                      # Configuration package
│   ├── __init__.py
│   └── search_config.py        # Search configuration for all boards
├── models/                      # Data models package
│   ├── __init__.py
│   └── job_models.py           # Job, Salary, and Result models
├── scrapers/                    # Job board scrapers package
│   ├── __init__.py
│   ├── job_board_scraper.py    # Abstract base scraper
│   └── linkedin_jobs_scraper.py # LinkedIn implementation
├── filters/                     # Filtering and reporting package
│   ├── __init__.py
│   └── job_filter.py           # Filter and reporter classes
├── tests/                       # Tests package
│   ├── __init__.py
│   └── test_setup.py           # Installation verification
├── results/                     # Output directory
│   ├── jobs_*.json             # JSON results
│   └── jobs_*.csv              # CSV results
├── main.py                      # Main entry point
├── setup.sh                     # Quick setup script
├── requirements_new.txt         # Python dependencies
├── IMPLEMENTATION_GUIDE.md      # This file
└── task.md                      # Project requirements
```

## Installation

### Prerequisites
- Python 3.8+
- pip or conda

### Setup Steps

1. **Navigate to project directory**:
   ```bash
   cd /Users/en1aoja/projects/linkedin-jobs-clawler
   ```

2. **Create virtual environment** (recommended):
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements_new.txt
   ```

   Or manually:
   ```bash
   pip install requests beautifulsoup4 lxml python-dateutil
   ```

## Configuration

Edit `search_config.py` to customize your search:

```python
SEARCH_CONFIG = {
    "locations": ["Berlin", "Remote"],
    "levels": ["Principal", "Manager", "Staff Engineer"],
    "min_salary_eur": 50000,
    "job_categories": ["Software Engineer", "Engineering Manager", ...],
    "experience_level": ["Senior", "Executive", "Director"],
    "contract_type": ["Full-time"],
}
```

## Usage

### Basic Usage - LinkedIn (default)
```bash
python main.py
```

### Search Multiple Job Boards
```bash
python main.py --boards linkedin indeed stackoverflow
```

### Custom Keywords
```bash
python main.py --keywords "Principal Engineer"
```

### Sort Results
```bash
python main.py --sort-by salary      # Highest salary first
python main.py --sort-by level       # By seniority level
python main.py --sort-by date        # Newest first
python main.py --sort-by company     # Alphabetically
```

### Limit Output
```bash
python main.py --limit 20
```

### Custom Output Directory
```bash
python main.py --output-dir ./my_results
```

### Combined Example
```bash
python main.py --boards linkedin --keywords "Engineering Manager" --sort-by salary --limit 15 --output-dir ./jobs_berlin
```

## Architecture & Extensibility

### Abstract Base Class: JobBoardScraper

All job board scrapers inherit from `JobBoardScraper`:

```python
class JobBoardScraper(ABC):
    def __init__(self, config: dict):
        self.config = config
        self.jobs = []
    
    @abstractmethod
    def search_jobs(self, keywords: str) -> List[JobListing]:
        """Scrape jobs from the job board"""
        pass
    
    @abstractmethod
    def _parse_job_card(self, card) -> Optional[JobListing]:
        """Parse a single job listing"""
        pass
```

### Adding a New Job Board

1. **Create a new scraper class**:
```python
# indeed_scraper.py
from job_board_scraper import JobBoardScraper

class IndeedJobsScraper(JobBoardScraper):
    def search_jobs(self, keywords: str) -> List[JobListing]:
        # Implement Indeed-specific scraping logic
        pass
    
    def _parse_job_card(self, card) -> Optional[JobListing]:
        # Implement Indeed card parsing logic
        pass
```

2. **Register the scraper in main.py**:
```python
from indeed_scraper import IndeedJobsScraper

SCRAPERS = {
    'linkedin': LinkedInJobsScraper,
    'indeed': IndeedJobsScraper,
}
```

3. **Use it**:
```bash
python main.py --boards linkedin indeed
```

## Output Formats

### JSON Format (`jobs_*.json`)
Detailed structured data:
```json
{
  "search_criteria": { ... },
  "timestamp": "2026-07-08T10:30:00",
  "total_found": 45,
  "total_matching": 32,
  "jobs": [
    {
      "job_id": "12345",
      "title": "Principal Software Engineer",
      "company": "Tech Corp",
      "location": "Berlin, Germany",
      "level": "Principal",
      "salary": {
        "min_salary": 130000,
        "max_salary": 180000,
        "currency": "EUR"
      },
      "date_posted": "2026-07-08T09:00:00",
      "is_remote": true,
      "job_url": "https://www.linkedin.com/jobs/view/12345/"
    }
  ]
}
```

### CSV Format (`jobs_*.csv`)
Spreadsheet-compatible format with columns:
```
job_id, title, company, location, level, date_posted, is_remote, 
min_salary, max_salary, salary_currency, job_url
```

## Console Output Example

```
================================================================================
JOB BOARD CRAWLER - SEARCH RESULTS SUMMARY
================================================================================

Total Jobs Found: 45
Jobs with Salary Info: 28
Average Salary: €125,000
Salary Range: €100,000 - €200,000

Work Arrangement:
  Remote: 22
  Hybrid: 15
  On-site: 8

By Position Level:
  Principal: 18
  Manager: 22
  Staff Engineer: 5
```

## Data Models

### Salary
Represents salary information:
- `min_salary`, `max_salary`
- `currency` (EUR, USD, GBP)
- `is_estimated` flag
- Methods: `average()`, `meets_minimum()`

### JobListing
Represents a single job listing:
- `job_id`, `title`, `company`, `location`
- `level` (position seniority)
- `salary` (Salary object)
- `date_posted`, `job_url`
- `is_remote`, `is_hybrid` flags
- Method: `is_matching(config)`

### JobSearchResult
Aggregates search results:
- `jobs` list
- `total_found`, `total_matching` counts
- `search_criteria`
- `timestamp`

## Filtering Logic

### Location Filter
- Matches "Remote" in job location string
- OR matches specific cities (Berlin)

### Level Filter
- Matches keywords: "Principal", "Manager", "Staff"
- Case-insensitive matching

### Salary Filter
- Extracts min/max salary from listing
- Converts to EUR if needed
- Filters jobs with min_salary ≥ requirement

## Error Handling

Handles gracefully:
- Network timeouts and connection errors
- Job board page structure changes
- Missing or incomplete data fields
- Currency conversion edge cases
- Rate limiting and throttling
- Invalid configuration parameters

## Advanced Usage

### Processing Results Programmatically
```python
from main import get_scraper
from job_filter import JobFilter
from search_config import SEARCH_CONFIG

scraper = get_scraper('linkedin', config=SEARCH_CONFIG)
jobs = scraper.search_jobs()
filter = JobFilter(SEARCH_CONFIG)
filtered = filter.filter_jobs(jobs)

for job in filtered:
    print(f"{job.title} at {job.company}: €{job.salary.average()}")
```

### Scheduling Regular Searches
```bash
# Run every Monday at 9 AM (crontab)
0 9 * * 1 cd /path/to/project && python main.py --output-dir ./archive
```

## Future Enhancements

- Selenium for JavaScript-heavy job boards
- Automatic pagination
- Email notifications for new matches
- Database storage (SQLite/PostgreSQL)
- Web dashboard for results
- Salary negotiation analysis
- Company comparison metrics
- Job market trend analysis
- API support for integration with other tools

## Troubleshooting

### "No jobs found"
- Check internet connection
- Verify job board accessibility
- Review search configuration
- Check page structure hasn't changed

### "Import errors"
```bash
pip install -r requirements_new.txt
```

### "Timeout errors"
- Check network connection
- Verify job board isn't blocking requests
- Consider LinkedIn/job board rate limiting

## License

Educational use only. Ensure compliance with job board Terms of Service and robots.txt.

## Installation

### Prerequisites
- Python 3.8+
- pip or conda

### Setup Steps

1. **Navigate to project directory**:
   ```bash
   cd /Users/en1aoja/projects/linkedin-jobs-clawler
   ```

2. **Create virtual environment** (recommended):
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

   Or manually install:
   ```bash
   pip install requests beautifulsoup4
   ```

## Configuration

Edit `search_config.py` to customize your search:

```python
SEARCH_CONFIG = {
    "locations": ["Berlin", "Remote"],      # Where to search
    "levels": ["Principal", "Manager", "Staff Engineer"],  # Position levels
    "min_salary_eur": 120000,               # Minimum salary
    "job_categories": ["Software Engineer", "Engineering Manager", ...],
    "experience_level": ["Senior", "Executive", "Director"],
    "contract_type": ["Full-time"],
}
```

## Usage

### Basic Usage
Run the scraper with default settings:
```bash
python main.py
```

### Custom Keywords
Search for specific job titles:
```bash
python main.py --keywords "Principal Engineer"
```

### Sort Results
Sort by salary, level, date, or company:
```bash
python main.py --sort-by salary
python main.py --sort-by level
```

### Limit Output
Show fewer detailed listings (default: 10):
```bash
python main.py --limit 20
```

### Custom Output Directory
Save results to a specific folder:
```bash
python main.py --output-dir ./my_results
```

### Combined Example
```bash
python main.py --keywords "Engineering Manager" --sort-by salary --limit 15 --output-dir ./jobs_berlin
```

## Output

The crawler generates two output files:

### JSON Format (`linkedin_jobs_*.json`)
Detailed structured data:
```json
{
  "search_criteria": { ... },
  "timestamp": "2026-07-08T10:30:00",
  "total_found": 45,
  "total_matching": 32,
  "jobs": [
    {
      "job_id": "12345",
      "title": "Principal Software Engineer",
      "company": "Tech Corp",
      "location": "Berlin, Germany",
      "level": "Principal",
      "salary": {
        "min_salary": 130000,
        "max_salary": 180000,
        "currency": "EUR"
      },
      "date_posted": "2026-07-08T09:00:00",
      "is_remote": true,
      "job_url": "https://www.linkedin.com/jobs/view/12345/"
    }
  ]
}
```

### CSV Format (`linkedin_jobs_*.csv`)
Spreadsheet-compatible format:
```
job_id,title,company,location,level,date_posted,is_remote,min_salary,max_salary,salary_currency,job_url
```

## Console Output

The script prints a detailed summary:

```
================================================================================
LINKEDIN JOBS SEARCH RESULTS SUMMARY
================================================================================

Total Jobs Found: 45
Jobs with Salary Info: 28
Average Salary: €148,500
Salary Range: €120,000 - €220,000

Work Arrangement:
  Remote: 22
  Hybrid: 15
  On-site: 8

By Position Level:
  Principal: 18
  Manager: 22
  Staff Engineer: 5

Top Companies Hiring:
  Google: 3 positions
  Microsoft: 2 positions
  ...
```

## How It Works

### 1. Configuration Loading
Reads search parameters from `search_config.py`

### 2. Web Scraping
- Connects to LinkedIn job search page
- Extracts job listings using BeautifulSoup
- Parses job details (title, company, location, salary, etc.)

### 3. Data Filtering
- Filters jobs by location (Berlin OR Remote)
- Filters by position level (Principal, Manager, Staff)
- Filters by minimum salary (≥ €120,000)

### 4. Deduplication
- Removes duplicate job listings
- Keeps only unique opportunities

### 5. Sorting
- Sort by date (newest first)
- Sort by salary (highest first)
- Sort by level
- Sort by company name

### 6. Statistics Generation
- Total jobs found and matching
- Salary statistics (min, max, average)
- Distribution by level, location, company
- Work arrangement breakdown

### 7. Export
- Exports to JSON (detailed, machine-readable)
- Exports to CSV (spreadsheet-compatible)

## Data Models

### JobListing
Represents a single job listing with:
- job_id, title, company, location
- level (position seniority)
- salary (min, max, currency)
- date_posted
- job_url
- is_remote, is_hybrid flags

### Salary
Represents salary information:
- min_salary, max_salary
- currency (EUR, USD, GBP)
- is_estimated flag
- Methods: average(), meets_minimum()

### JobSearchResult
Contains aggregated search results:
- jobs list
- total_found, total_matching counts
- search_criteria used
- timestamp

## Filtering Logic

### Location Filter
- Matches jobs with "Remote" location string
- OR matches specific city names (Berlin)

### Level Filter
- Matches position title keywords: "Principal", "Manager", "Staff"
- OR matches level indicators from job cards

### Salary Filter
- Extracted from job listing text
- Supports multiple currencies (EUR, USD, GBP)
- Matches jobs with min_salary ≥ requirement

## Error Handling

The crawler handles:
- Network timeouts (10-second timeout per request)
- Invalid HTML structure changes
- Missing data fields (gracefully skipped)
- Currency conversion edge cases
- Duplicate job listings

## Limitations & Notes

### Current Limitations
- LinkedIn may require authentication for advanced filtering
- Some salary data may be missing or estimated
- LinkedIn page structure may change (requires updates)
- Rate limiting: respectful delays between requests

### Recommendations
- Run during off-peak hours
- Respect LinkedIn's terms of service
- Don't make excessive requests
- Consider LinkedIn's official API for large-scale scraping

## Advanced Usage

### Creating a Cronjob (Linux/macOS)
Schedule regular searches:
```bash
# Run every Monday at 9 AM
0 9 * * 1 cd /path/to/project && python main.py
```

### Processing Results Programmatically
```python
from main import LinkedInJobsScraper
from job_filter import JobFilter

scraper = LinkedInJobsScraper()
jobs = scraper.search_jobs()
filter = JobFilter(SEARCH_CONFIG)
filtered = filter.filter_jobs(jobs)

for job in filtered:
    print(f"{job.title} at {job.company}: €{job.salary.average()}")
```

## Troubleshooting

### "No jobs found"
- Check internet connection
- Verify LinkedIn website accessibility
- Review search configuration
- Check page structure hasn't changed

### "Import errors"
```bash
pip install -r requirements.txt
```

### "Timeout errors"
- Check network connection
- Try running with delays between requests
- Consider LinkedIn rate limiting

## Future Enhancements

- [ ] Selenium support for JavaScript-heavy content
- [ ] Automatic pagination handling
- [ ] Email notifications for new jobs
- [ ] Database storage (SQLite/PostgreSQL)
- [ ] Web dashboard for results
- [ ] Salary negotiation ranges analysis
- [ ] Company salary comparison
- [ ] Job market trend analysis

## License

This project is for educational purposes. Ensure compliance with LinkedIn's Terms of Service and robots.txt.

## Support

For issues or improvements:
1. Check error messages in console output
2. Review `search_config.py` settings
3. Verify internet connection
4. Check LinkedIn website accessibility

## Author

Created: 2026-07-08
Purpose: Find Principal/Manager engineering roles in Berlin or Remote with 120K+ EUR salary
