#!/usr/bin/env bash
set -euo pipefail

echo "================================"
echo "Job Board Crawler - Quick Start"
echo "================================"
echo ""

if ! command -v uv >/dev/null 2>&1; then
    echo "uv is not installed. Install it by following https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
fi

echo "✓ uv found: $(uv --version)"
echo ""

echo "📦 Installing dependencies with uv..."
uv sync
echo "✓ Dependencies installed"

echo ""
echo "✅ Setup complete!"
echo ""
echo "To run the crawler:"
echo "  uv run main.py                                    # LinkedIn (default)"
echo "  uv run main.py --boards linkedin                  # LinkedIn only"
echo "  uv run main.py --boards linkedin indeed           # Multiple boards"
echo ""
echo "With custom options:"
echo "  uv run main.py --keywords 'Principal Engineer' --sort-by salary"
echo "  uv run main.py --limit 20 --output-dir ./results"
echo ""
echo "For help:"
echo "  uv run main.py --help"
echo ""
