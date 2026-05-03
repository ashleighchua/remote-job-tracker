# Remote Job Tracker

A daily job scraper that pulls remote listings from multiple free sources and generates a clean, filterable HTML report.

**Sources:** Remotive, Arbeitnow, Himalayas, LinkedIn search URLs

## What it does

- Fetches new remote job postings each day
- Filters by keywords, timezone preference, salary floor, and exclude terms
- Tracks which jobs you've already seen so reports only show new listings
- Outputs a self-contained HTML file you can open in any browser
- Includes a separate ski/resort jobs profile (easily adaptable for any niche)

## Setup

```bash
pip3 install -r requirements.txt
cp config.example.json config.json
```

Edit `config.json` with your own search queries, filters, and output path.

## Usage

```bash
python3 tracker.py
```

Opens the HTML report automatically. Run it daily (or set up a cron job) to get fresh listings.

## Config options

| Key | Description |
|-----|-------------|
| `search_queries` | Keywords to search across all sources |
| `preferred_timezone` | Filters for timezone-compatible roles (e.g. `"Asia"`) |
| `exclude_keywords` | Skip listings containing these words |
| `min_salary_usd` | Ignore listings below this salary (where disclosed) |
| `output_dir` | Where to save HTML reports |
