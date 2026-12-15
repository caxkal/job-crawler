# LinkedIn Jobs Crawler - Documentation

Welcome to the comprehensive documentation for the LinkedIn Jobs Crawler project. This folder contains detailed information about all aspects of the project.

## Documentation Structure

- **[USER_PROFILE.md](USER_PROFILE.md)** - Details about the target user and use case
- **[REQUIREMENTS.md](REQUIREMENTS.md)** - Complete functional and input requirements
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - System design and module structure
- **[FEATURES.md](FEATURES.md)** - Complete feature list and capabilities

## Quick Overview

The LinkedIn Jobs Crawler is a comprehensive, modular, **extensible job board crawler** designed to search job listings from multiple job boards with customizable filters.

### Primary Features
- Search job listings across multiple job boards (LinkedIn, with extensible support for Indeed, Stack Overflow, Glassdoor, etc.)
- Extract detailed job information (title, company, location, level, salary, posting date)
- Filter by specific criteria: location, position level, minimum salary
- Export results in multiple formats (JSON, CSV)
- Generate detailed statistics and reports
- Professional pluggable scraper architecture

### Target Criteria (Default)
- **Location**: Berlin area or Fully Remote
- **Position Level**: Principal, Manager, or Staff Engineer
- **Salary**: 100,000+ EUR (optional but preferred)
- **Keywords**: Software Engineer (customizable)

### Supported Job Boards
- ✅ **LinkedIn** (initial implementation)
- 🔄 **Extensible for**: Indeed, Stack Overflow, Glassdoor, and other boards

For more details, see the complete documentation files listed above.

### Web Search History

Web searches store matching listings in `results/jobs.sqlite3`. The first search establishes the history; previously exported results are not imported. New listings are marked green, while listings already in the database are marked as seen before. Seen status does not mean an application was submitted.

Use **Stop search** to stop a running search while keeping the results already shown. An external request already in progress may finish in the background.

Cards show the current posting date and the first-seen date. When a posting date changes, the original posting date is also shown. A listing with a different LinkedIn ID but the same company, title, and location is marked as a similar listing seen before; this is a possible repost, not proof that the jobs are identical. Salary filtering and salary warning colors still apply.

Company logos are taken from LinkedIn search results when available. Skills are recognized from the listing description using a predefined set of technologies and professional skills; the tags are not an exhaustive list of every requirement. The full description is available on the card when LinkedIn provides it. LinkedIn rate limits or missing details can leave logos, descriptions, or skills unavailable, and previously saved details are reused when possible.

Available LinkedIn company logos are downloaded on demand and cached in the local database for reuse across listings. Existing salary data seeds a cache keyed by company, job title, and location. When no current salary is found, the matching saved value is shown as `localDB` with its saved date; this may represent an older listing or estimate, not the current offer. Current values are marked `Live`.
