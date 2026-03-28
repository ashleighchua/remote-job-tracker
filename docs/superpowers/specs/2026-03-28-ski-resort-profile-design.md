# Ski Resort Job Profile — Design Spec
**Date:** 2026-03-28
**Status:** Approved

---

## Overview

Extend the existing `tracker.py` daily job tracker with a `--profile ski` flag that targets ski resort jobs in Victoria, Australia for the 2026 winter season (June–September). The user holds a Working Holiday Visa valid until September 2026.

The existing remote job tracker (default profile) is untouched. The ski profile is additive only.

---

## Architecture

`tracker.py` gains a `--profile` CLI argument (default: `remote`).

When `--profile ski` is passed:
- Skips all remote job API calls (Remotive, Arbeitnow, Himalayas — these have no ski resort listings)
- Generates **Seek Australia** job search URLs for ski-specific queries
- Generates **Indeed Australia** job search URLs as backup
- Lists **direct resort career page links** for the three major Victorian resorts
- Produces a separate HTML report saved to `reports/ski/`

Config is loaded from a `ski_profile` key inside the existing `config.json` — no new config file needed.

---

## Config Changes (`config.json`)

Add a `ski_profile` block:

```json
"ski_profile": {
  "search_queries": [
    "ski resort staff",
    "lift operator",
    "ski patrol",
    "snow sports instructor",
    "resort retail",
    "resort food beverage",
    "alpine resort",
    "ski hire technician",
    "guest services resort",
    "mountain operations",
    "alpine resort hospitality",
    "resort activities coordinator"
  ],
  "locations": ["Mount Buller", "Falls Creek", "Mount Hotham"],
  "exclude_keywords": ["housekeeping", "cleaner", "cleaning", "housekeeper"],
  "flag_keywords": ["food handling", "food safety certificate", "RSA", "food handler cert", "food handler"],
  "resort_career_pages": [
    {"name": "Mt Buller", "url": "https://www.mtbuller.com.au/Winter/about/employment"},
    {"name": "Falls Creek", "url": "https://www.fallscreek.com.au/about/employment"},
    {"name": "Mt Hotham", "url": "https://www.mthotham.com.au/about/employment"}
  ],
  "output_dir": "/Users/ashleighchua/projects/job-tracker/reports/ski"
}
```

---

## Code Changes (`tracker.py`)

### 1. CLI argument
Add `argparse` with `--profile` flag (values: `remote`, `ski`; default: `remote`).

### 2. New functions

**`generate_seek_links(queries, locations)`**
Returns a list of `{query, location, url}` dicts. Seek URL format:
```
https://www.seek.com.au/<query-slug>-jobs/in-<location-slug>?dateRange=30&sortMode=ListedDate
```

**`generate_indeed_links(queries, locations)`**
Returns a list of `{query, location, url}` dicts. Indeed AU URL format:
```
https://au.indeed.com/jobs?q=<query>&l=<location>&fromage=30&sort=date
```

**`generate_ski_report(seek_links, indeed_links, resort_pages, output_dir, profile)`**
Renders the ski-specific HTML report (see Report section below).

### 3. `main()` branching
```python
if profile == "ski":
    # ski flow — no API calls
    seek_links = generate_seek_links(...)
    indeed_links = generate_indeed_links(...)
    resort_pages = ski_config["resort_career_pages"]
    filepath = generate_ski_report(...)
else:
    # existing remote flow unchanged
    ...
```

---

## Report Design

Same visual style as the existing HTML report (Apple-esque, white cards, blue accents).

**Sections:**
1. **Header** — "Ski Resort Jobs — Victorian Alps · [date]"
2. **Stats bar** — total search links, resorts covered, season dates (Jun–Sep 2026)
3. **Resort Career Pages** — card grid with direct links to Mt Buller, Falls Creek, Mt Hotham employment pages (highest priority — resorts post directly here first)
4. **Seek searches** — table of links, one row per query+location combo
5. **Indeed searches** — same format as Seek, collapsible

**Food & bev cert flag:**
Rows where the query contains any `flag_keywords` term get a yellow ⚠️ badge: `"cert may be required"`. This is a visual hint only — the link still appears and is clickable.

**No "Reviewed" dismiss button** — links don't need state management (they're search URLs, not individual jobs).

---

## What's Not In Scope

- Auto-scraping job listings (Seek/Indeed block scrapers; link generation is safer and sufficient)
- Cover letter generation (user prefers to write their own)
- Email/notification alerts
- NSW resorts (user wants to stay near Melbourne for a July wedding)
- Salary filtering (short-term seasonal roles rarely list salary)

---

## Running It

```bash
# Existing remote tracker (unchanged)
python tracker.py

# New ski profile
python tracker.py --profile ski
```

The `run_and_open.sh` script can optionally be updated to accept a profile argument too, but that's optional post-implementation cleanup.
