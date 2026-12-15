# Jobs Crawler - Berlin/Remote + Principal/Manager + 100K+ EUR

## User Profile
I am an experienced software engineer looking to build a job crawler to find open positions matching my specific criteria:
- **Location**: Berlin area or Fully Remote
- **Position Level**: Principal, Manager, or Staff Engineer  
- **Salary**: 100,000+ EUR (optional but preferred)

The crawler should initially support LinkedIn (https://www.linkedin.com/jobs/) but be designed to easily extend to other job boards (Indeed, Stack Overflow, Glassdoor, etc.) without requiring authentication, providing sufficient data for analysis.

## Task Overview

Build a comprehensive, modular, **extensible job board crawler** with professional architecture that can:
1. Search job listings from multiple job boards with customizable filters (initial implementation: LinkedIn)
2. Extract detailed job information (title, company, location, level, salary, posting date)
3. Filter by specific criteria: location, position level, minimum salary
4. Export results in multiple formats (JSON, CSV)
5. Generate detailed statistics and reports
6. Be easily extensible for adding new job boards in the future
7. Support pluggable scraper architecture with abstract base classes

## Implementation Requirements

### 1. **Input Parameters**
- Location (multiple locations with OR logic): Berlin, Remote
- Position Level: Principal, Manager, Staff Engineer, Senior
- Salary Range: Minimum €100,000 EUR
- Job Keywords: Configurable (default: "Staff Engineer")
- Sort Options: date, salary, level, company
- **Job Boards**: Selectable (default: LinkedIn, with support for multiple boards)

### 2. **Data Extraction**
Each job listing must capture:
- Job ID (unique identifier)
- Job Title
- Company Name
- Location (with remote/hybrid detection)
- Position Level (classified as Principal/Manager/Senior/etc.)
- Salary Range (min, max, currency) - if available
- Job Description / Summary
- Date Posted
- Direct Job URL
- Applicant Count (if available)

### 3. **Output Formats**
- **JSON**: Structured format with search criteria, timestamp, and job details
- **CSV**: Spreadsheet-compatible format for easy analysis
- **Console Reports**: Detailed summary with statistics

### 4. **Architecture & Modularity**

The implementation follows a clean, modular, **pluggable architecture** with separation of concerns and support for multiple job boards:

#### Core Modules
- **job_board_scraper.py**: Abstract base class for all scrapers
  - `JobBoardScraper` class: Defines interface for job board scrapers
  - Ensures consistency across different job boards
  - Methods: search_jobs(), _parse_job_card(), get_filtered_jobs()
  
- **search_config.py**: Configuration management
  - Search criteria (locations, levels, salary)
  - URL templates and parameters for each job board
  - Job board-specific configurations (LinkedIn, Indeed, Stack Overflow, etc.)
  
- **job_models.py**: Data models
  - `Salary` class: Handles salary data and validation
  - `JobListing` class: Represents individual job with filtering logic
  - `JobSearchResult` class: Aggregates search results
  
- **linkedin_jobs_scraper.py**: LinkedIn implementation
  - `LinkedInJobsScraper` class: Inherits from JobBoardScraper
  - Implements LinkedIn-specific scraping logic
  - Handles LinkedIn HTML parsing
  
- **job_filter.py**: Filtering and processing
  - `JobFilter` class: Filters jobs by criteria
  - Deduplicates listings
  - Sorts results
  - Generates statistics
  - `JobReporter` class: Creates console reports
  
- **main.py**: Main entry point
  - Scraper registry for multi-board support
  - Orchestrates entire workflow
  - CLI argument parsing with job board selection
  - Report generation
  - File export

### 5. **Features**

✅ **Multi-job-board support**: LinkedIn ready, extensible for Indeed, Stack Overflow, etc.  
✅ **Pluggable scraper architecture**: Abstract base class for easy integration  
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

### 5.1 **Extensible Architecture - Adding New Job Boards**

The project is designed with a **pluggable architecture** that makes it easy to add support for new job boards:

1. **Create a new scraper class** inheriting from `JobBoardScraper`:
   ```python
   from job_board_scraper import JobBoardScraper
   
   class IndeedJobsScraper(JobBoardScraper):
       def search_jobs(self, keywords: str) -> List[JobListing]:
           # Implement Indeed-specific scraping logic
           pass
       
       def _parse_job_card(self, card) -> Optional[JobListing]:
           # Implement Indeed HTML parsing
           pass
   ```

2. **Register the scraper** in `main.py`:
   ```python
   SCRAPERS = {
       'linkedin': LinkedInJobsScraper,
       'indeed': IndeedJobsScraper,  # New board
   }
   ```

3. **Use it immediately**:
   ```bash
   python main.py --boards linkedin indeed
   ```

This design ensures:
- Consistency across all job boards (same data models)
- Code reuse through inheritance
- Easy maintenance (each scraper in its own module)
- Scalability (add new boards without modifying existing code)

### 6. **Implementation Steps**

1. **Environment Setup** ✅
   - Python 3.8+ with venv
   - Dependencies: requests, beautifulsoup4, lxml, python-dateutil
   - setup.sh for automated installation

2. **Base Architecture** ✅
   - Create abstract JobBoardScraper base class
   - Define common interface for all scrapers
   - Ensure consistency across job boards

3. **Data Models** ✅
   - Define Salary, JobListing, JobSearchResult classes
   - Implement filtering logic
   - Add validation methods

4. **LinkedIn Implementation** ✅
   - Create LinkedInJobsScraper inheriting from JobBoardScraper
   - Parse LinkedIn job cards
   - Extract salary, level, location information
   - Handle multiple locations

5. **Filtering & Processing** ✅
   - Implement JobFilter class
   - Filter by location, level, salary
   - Deduplicate jobs
   - Sort and rank results
   - Generate statistics

6. **Multi-board Runner** ✅
   - Create scraper registry in main.py
   - Support --boards CLI argument
   - Aggregate results from multiple sources
   - Report generation

7. **Reporting & Export** ✅
   - Create console reports
   - Export to JSON format
   - Export to CSV format
   - Summary statistics

8. **Testing & Validation** ✅
   - test_setup.py: Verify installation
   - Test data models
   - Test scraping functionality
   - Validate filters

### 7. **Project Structure**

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
├── IMPLEMENTATION_GUIDE.md      # Complete documentation
├── task.md                      # This file
└── .gitignore                  # Git ignore file
```

### 8. **Documentation**

- **IMPLEMENTATION_GUIDE.md**: Complete guide with setup, usage, and advanced features
- **setup.sh**: Automated setup and dependency installation
- **test_setup.py**: Verify environment and configuration
- **Inline comments**: Clear documentation throughout codebase

### 9. **Usage Examples**

```bash
# Basic usage - searches LinkedIn only (default)
python main.py

# Search multiple job boards
python main.py --boards linkedin indeed

# Custom keywords
python main.py --keywords "Principal Engineer"

# Sort by salary (highest first)
python main.py --sort-by salary

# Show top 20 results with details
python main.py --limit 20

# Custom output directory
python main.py --output-dir ./my_jobs

# Combined options - multi-board search
python main.py --boards linkedin --keywords "Manager" --sort-by salary --limit 15

# Multiple boards with custom parameters
python main.py --boards linkedin indeed --keywords "Engineering Manager" --sort-by salary --output-dir ./results
```

### 10. **Quality Standards**

✅ **Code Quality**
- Clean, readable code with clear naming
- Modular design with single responsibility principle
- Error handling and graceful degradation
- Type hints and docstrings

✅ **Documentation**
- Comprehensive README/Implementation Guide
- Inline comments explaining complex logic
- Usage examples for all features
- Setup and troubleshooting guides

✅ **Testing**
- Automated test script for dependencies
- Configuration validation
- Data model testing
- Error condition handling

✅ **Performance**
- Efficient scraping with request delays
- Duplicate detection and removal
- Streaming JSON export for large datasets
- Memory-efficient data structures

### 11. **Error Handling**

Handles gracefully:
- Network timeouts and connection errors
- Job board page structure changes
- Missing or incomplete data fields
- Currency conversion edge cases
- Rate limiting and throttling
- Invalid configuration parameters

### 12. **Future Enhancements**

Designed to support:
- [ ] Indeed scraper implementation (inheriting from JobBoardScraper)
- [ ] Stack Overflow Jobs scraper
- [ ] Glassdoor scraper
- [ ] Selenium for JavaScript-heavy job boards
- [ ] Automatic pagination across all boards
- [ ] Email notifications for new matching jobs
- [ ] Database storage (SQLite/PostgreSQL) for historical tracking
- [ ] Web dashboard for results visualization
- [ ] Salary negotiation analysis across boards
- [ ] Company comparison metrics
- [ ] Job market trend analysis
- [ ] Advanced filtering options (benefits, tech stack, company size)
- [ ] API/webhook support for third-party integration    
