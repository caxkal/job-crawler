# Using UV to Install Packages and Run the Application

## Setup (Already Done ✓)
```bash
# Install dependencies
uv sync

# Upgrade to newer compatible versions
uv sync --upgrade
```

## Running the Application

### Basic Usage
```bash
# Run with defaults (searches LinkedIn for "Software Engineer")
uv run main.py

# Specify keywords
uv run main.py --keywords "Python Developer"

# Search multiple boards
uv run main.py --boards linkedin indeed glassdoor

# Sort by salary
uv run main.py --sort-by salary --limit 20

# Custom output directory
uv run main.py --output-dir ./my_results
```

## Installed Dependencies
- beautifulsoup4 (4.15.0)
- lxml (6.1.1)
- requests (2.34.2)
- python-dateutil (2.9.0.post0)

## Supported Job Boards
- linkedin (LinkedIn)
- startupmap (StartupMap)
- glassdoor (Glassdoor)
- indeed (Indeed)
- stackoverflow (Stack Overflow)

## UV Commands Reference
```bash
# Install packages from pyproject.toml
uv sync

# Install with latest compatible versions
uv sync --upgrade

# Run Python script
uv run main.py [args]

# Run Python REPL
uv run python

# Check installed packages
uv pip list
```
