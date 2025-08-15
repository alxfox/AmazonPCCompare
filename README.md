# Amazon PC Specs Scraper

This script scrapes Amazon search results for gaming PCs (e.g. with specific components like an RTX 5060/5070) and extracts product specs into a CSV file for easy comparison.

## Features
- Scrapes multiple pages of Amazon search results
- Extracts CPU, GPU (RTX 50XX series), RAM, Storage, Motherboard, Price, and Title
- Outputs results to CSV files
- Supports multiple queries
- Configurable via command line arguments

## Requirements
- Python 3.7+
- `requests`, `beautifulsoup4`, `pandas`

Install dependencies:
```bash
pip install requests beautifulsoup4 pandas
```

## Usage

### Default (scrapes 2 pages for "gaming pc 5060" and "gaming pc 5070")
```bash
python main.py
```

### Custom queries and page count
```bash
python main.py --queries "gaming pc 5090" "gaming pc 5080" --pages 3
```

- `--queries` accepts one or more search terms (in quotes)
- `--pages` sets how many result pages to scrape per query

### Output
- Results are saved as CSV files named after each query, e.g. `amazon_pc_specs_gaming_pc_5060.csv`

## Notes
- Amazon may block frequent requests; scraping is for research/educational use only.
- For best results, use specific queries (e.g., "gaming pc rtx 5070")
- The script uses multiple selectors to adapt to Amazon's changing HTML structure.
- No guarantees for correctness/completeness.
## Example
```bash
python main.py --queries "gaming pc rtx 5070" "gaming pc rtx 5060" --pages 2
```

## License
MIT
