# Architecture & System Design

## Design Principles

The implementation follows these core principles:

1. **Modularity**: Clear separation of concerns across distinct modules
2. **Extensibility**: Easy addition of new job boards without modifying core code
3. **Maintainability**: Clean code structure with minimal coupling
4. **Scalability**: Support for multiple job boards and large datasets
5. **Testability**: Isolated components for easy unit testing

## Project Structure

```
linkedin-jobs-clawler/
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
├── docs/                        # Documentation (this folder)
│   ├── README.md               # Documentation overview
│   ├── USER_PROFILE.md         # User profile details
│   ├── REQUIREMENTS.md         # Requirements specification
│   ├── ARCHITECTURE.md         # This file
│   └── FEATURES.md             # Features list
├── main.py                      # Main entry point
├── setup.sh                     # Quick setup script
└── requirements_new.txt         # Python dependencies
```

## Core Modules

### 1. Configuration Module (`config/search_config.py`)

**Purpose**: Centralized configuration management for all job boards and search criteria

**Responsibilities**:
- Define default search criteria (locations, levels, salary)
- Store URL templates and parameters for each job board
- Manage job board-specific configurations
- Handle configuration loading and validation

**Key Classes/Functions**:
- Search criteria constants
- Job board URL mappings
- Configuration dictionaries

### 2. Data Models Module (`models/job_models.py`)

**Purpose**: Define data structures for consistent job data representation

**Key Classes**:

#### `Salary`
- Represents salary information with validation
- Properties: `min_salary`, `max_salary`, `currency`, `is_estimated`
- Methods: 
  - `average()` - Calculate average salary
  - `meets_minimum(min_salary)` - Check if salary meets minimum requirement

#### `JobListing`
- Represents a single job posting
- Properties: job_id, title, company, location, level, salary, description, job_url, date_posted, company_url, is_remote, is_hybrid, applicants_count
- Methods: 
  - `is_matching(search_config)` - Check if job matches search criteria
  - `to_dict()` - Convert to dictionary
  - `to_json()` - Convert to JSON string

#### `JobSearchResult`
- Aggregates search results
- Properties: jobs (List[JobListing]), total_found (int)
- Used to return structured results from search operations

### 3. Scraper Module (`scrapers/`)

#### Base Class: `JobBoardScraper`

**Purpose**: Abstract base class defining interface for all job board scrapers

**Key Methods**:
```python
def __init__(self, config: dict)
    """Initialize scraper with configuration"""

def search_jobs(self, **kwargs) -> List[JobListing]
    """Execute job search and return listings"""

def _parse_job_card(self, card_element) -> JobListing
    """Parse individual job card from HTML"""

def get_filtered_jobs(self, criteria: dict) -> List[JobListing]
    """Get jobs filtered by criteria"""
```

**Responsibilities**:
- Define scraper interface
- Ensure consistency across implementations
- Handle common scraping patterns
- Error handling and logging

#### LinkedIn Implementation: `LinkedInJobsScraper`

**Purpose**: LinkedIn-specific job board scraper

**Inherits from**: `JobBoardScraper`

**Responsibilities**:
- Implement LinkedIn-specific scraping logic
- Parse LinkedIn HTML structure
- Extract job information from LinkedIn cards
- Handle LinkedIn-specific attributes (applicants, etc.)
- Respect LinkedIn's terms of service (request delays)

**Methods**:
- `search_jobs()`: Execute LinkedIn search
- `_parse_job_card()`: Parse LinkedIn job card HTML
- LinkedIn-specific parsing helpers

### 4. Filtering Module (`filters/job_filter.py`)

#### `JobFilter` Class

**Purpose**: Filter, sort, and deduplicate job listings

**Key Methods**:
- `filter_by_location()`: Filter jobs by location
- `filter_by_level()`: Filter by position level
- `filter_by_salary()`: Filter by minimum salary
- `filter_by_keywords()`: Filter by job description keywords
- `deduplicate()`: Remove duplicate listings
- `sort_results()`: Sort by various criteria
  - By date (newest first)
  - By salary (highest first)
  - By level (seniority)
  - By company (alphabetical)

**Responsibilities**:
- Apply user-specified filters
- Remove duplicate jobs
- Sort results by selected criteria
- Maintain data integrity

#### `JobReporter` Class

**Purpose**: Generate reports and statistics

**Key Methods**:
- `generate_summary()`: Create console-friendly summary
- `get_statistics()`: Calculate aggregate statistics
  - Total job count
  - Salary statistics (min, max, average, distribution)
  - Level distribution
  - Location distribution
  - Company distribution
- `export_json()`: Export to JSON format
- `export_csv()`: Export to CSV format

**Responsibilities**:
- Generate formatted console output
- Calculate statistical analysis
- Handle file exports
- Format data for different output types

### 5. Main Entry Point (`main.py`)

**Purpose**: Orchestrate entire workflow and provide CLI interface

**Responsibilities**:
- Define command-line argument parser
- Load configurations
- Initialize appropriate scrapers
- Maintain scraper registry for multi-board support
- Execute search workflow:
  1. Create scraper instances
  2. Execute searches
  3. Apply filters
  4. Generate reports
  5. Export results
- Handle errors and logging

**Key Features**:
- Scraper registry for selecting which boards to search
- Support for multiple job boards in single run
- CLI argument handling
- Result export to JSON and CSV
- Detailed console reporting

## Data Flow

```
1. User Input
   ↓
2. Parse CLI Arguments (main.py)
   ↓
3. Load Configuration (config/search_config.py)
   ↓
4. Initialize Scraper(s) (scrapers/job_board_scraper.py + implementations)
   ↓
5. Execute Search
   └→ Fetch job listings from boards
   └→ Parse HTML/content
   └→ Extract job information → JobListing objects
   ↓
6. Apply Filters (filters/job_filter.py)
   ├→ Filter by location
   ├→ Filter by level
   ├→ Filter by salary
   ├→ Deduplicate
   └→ Sort results
   ↓
7. Generate Statistics (filters/job_filter.py - JobReporter)
   ↓
8. Export Results (main.py)
   ├→ JSON export
   ├→ CSV export
   └→ Console report
   ↓
9. Output
   ├→ Console display
   ├→ results/jobs_*.json
   └→ results/jobs_*.csv
```

## Extensibility Points

### Adding a New Job Board

1. **Create new scraper class** in `scrapers/new_board_scraper.py`
   ```python
   from scrapers.job_board_scraper import JobBoardScraper
   
   class NewBoardScraper(JobBoardScraper):
       def search_jobs(self, **kwargs):
           # Implementation
       
       def _parse_job_card(self, card_element):
           # Implementation
   ```

2. **Add configuration** in `config/search_config.py`
   ```python
   "new_board": {
       "url": "https://...",
       "selectors": { ... }
   }
   ```

3. **Register scraper** in `main.py`
   ```python
   SCRAPER_REGISTRY = {
       "linkedin": LinkedInJobsScraper,
       "new_board": NewBoardScraper,
   }
   ```

4. **Test and validate** using existing test framework

### Adding New Output Format

1. Add export method to `JobReporter` class
   ```python
   def export_xml(self, filepath):
       # Implementation
   ```

2. Call from `main.py`

### Adding New Filter Criteria

1. Add method to `JobFilter` class
   ```python
   def filter_by_custom_criteria(self, value):
       # Implementation
   ```

2. Call in filter chain in `main.py`

## Dependencies

See `requirements_new.txt`:
- `requests`: HTTP requests
- `beautifulsoup4`: HTML parsing
- `lxml`: XML/HTML processing
- `python-dateutil`: Date parsing and manipulation

## Error Handling Strategy

- Network errors: Retry with exponential backoff
- Missing data: Log warnings, continue processing
- Parsing errors: Skip problematic listings, log details
- Configuration errors: Fail fast with clear messages
- File I/O errors: Handle gracefully with user notification
