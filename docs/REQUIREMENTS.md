# Requirements Specification

## Functional Requirements

The crawler must be capable of:

1. **Multi-Board Search**: Search job listings from multiple job boards with customizable filters (initial implementation: LinkedIn)
2. **Data Extraction**: Extract detailed job information from listings
3. **Flexible Filtering**: Filter by specific user-defined criteria
4. **Multiple Exports**: Export results in various formats
5. **Analytics**: Generate detailed statistics and reports
6. **Extensibility**: Support easy addition of new job boards
7. **Pluggable Architecture**: Use abstract base classes for consistent integration

## Input Parameters

### Required and Configurable Search Parameters

#### Location
- **Type**: Multiple locations with OR logic
- **Default Values**: Berlin, Remote
- **Requirement**: Must support multiple locations (user can be in either)

#### Position Level
- **Type**: Multiple levels with OR logic
- **Default Values**: Principal, Manager, Staff Engineer
- **Supported Levels**:
  - Principal
  - Manager
  - Staff Engineer
  - Senior (generic)
  - Executive
  - Director

#### Salary Range
- **Type**: Minimum salary filter
- **Default Minimum**: €100,000 EUR
- **Currency**: EUR (Euros)
- **Requirement**: Optional but recommended for filtering

#### Job Keywords
- **Type**: Search terms
- **Default**: "Software Engineer"
- **Requirement**: Fully configurable to support different queries

#### Sort Options
- **Available Sort Criteria**:
  - By date (newest first)
  - By salary (highest first)
  - By level (seniority)
  - By company (alphabetical)

#### Job Boards Selection
- **Type**: Selectable job board(s)
- **Default**: LinkedIn
- **Requirement**: Support multiple boards in single run

## Data Extraction Requirements

### Job Information to Capture

Each job listing must capture the following data:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| Job ID | String | Yes | Unique identifier for the job |
| Job Title | String | Yes | Position title (e.g., "Senior Software Engineer") |
| Company Name | String | Yes | Company hiring |
| Location | String | Yes | Job location with remote/hybrid detection |
| Position Level | String | Yes | Classified level (Principal/Manager/Senior/etc.) |
| min_salary | Decimal | No | Minimum salary if available |
| max_salary | Decimal | No | Maximum salary if available |
| Salary Currency | String | No | Currency code (EUR, USD, etc.) |
| Job Description | Text | Yes | Full job description or summary |
| Date Posted | DateTime | Yes | When the position was posted |
| job_url | URL | Yes | Link to the job posting |
| applicants_count | Integer | No | Number of applicants if available |

## Output Formats

### JSON Export
- **Format**: Structured JSON with hierarchical organization
- **Includes**:
  - Search criteria used
  - Timestamp of search
  - Array of job listings with all extracted fields
  - Statistics summary (count, salary range, etc.)

### CSV Export
- **Format**: Comma-separated values for spreadsheet compatibility
- **Includes**:
  - Column headers matching job fields
  - One row per job listing
  - Ready for import into Excel/Google Sheets

### Console Reports
- **Includes**:
  - Detailed summary with key statistics
  - Total jobs found
  - Salary range (min, max, average)
  - Distribution by level
  - Distribution by location
  - Distribution by company

## Quality Requirements

### Data Quality
- Remove duplicate job listings
- Handle missing data gracefully
- Validate salary data format
- Normalize location names

### Performance
- Handle network errors gracefully
- Implement request delays for respectful scraping
- Support batch processing of multiple queries

### Reliability
- Error handling for network failures
- Structured logging for debugging
- Verification of data completeness
- Graceful degradation when data is unavailable

### Extensibility
- Abstract base class for new scrapers
- Configuration-driven board selection
- Pluggable filter system
- Easy addition of new output formats
