#!/usr/bin/env python3
"""
Daily Remote Job Tracker
Fetches remote jobs from multiple free APIs and generates an HTML report.
Sources: Remotive, Arbeitnow, Himalayas, LinkedIn (search URLs)
"""

import json
import os
import re
import hashlib
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote_plus

import argparse
import requests

SCRIPT_DIR = Path(__file__).parent
CONFIG_PATH = SCRIPT_DIR / "config.json"
SEEN_PATH = SCRIPT_DIR / "seen_jobs.json"


def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)


def load_seen_jobs():
    if SEEN_PATH.exists():
        with open(SEEN_PATH) as f:
            return json.load(f)
    return {}


def save_seen_jobs(seen):
    with open(SEEN_PATH, "w") as f:
        json.dump(seen, f, indent=2)


def job_id(job):
    raw = f"{job['title']}|{job['company']}|{job['source']}"
    return hashlib.md5(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Job sources
# ---------------------------------------------------------------------------

def fetch_remotive(queries):
    """Fetch from Remotive API (free, no key needed)."""
    jobs = []
    for q in queries:
        try:
            resp = requests.get(
                "https://remotive.com/api/remote-jobs",
                params={"search": q, "limit": 20},
                timeout=15,
            )
            resp.raise_for_status()
            for j in resp.json().get("jobs", []):
                jobs.append({
                    "title": j.get("title", ""),
                    "company": j.get("company_name", ""),
                    "url": j.get("url", ""),
                    "location": j.get("candidate_required_location", "Anywhere"),
                    "salary": j.get("salary", "Not listed"),
                    "tags": j.get("tags", []),
                    "date": j.get("publication_date", ""),
                    "source": "Remotive",
                    "description_snippet": strip_html(j.get("description", ""))[:300],
                })
        except Exception as e:
            print(f"  [Remotive] Error for '{q}': {e}")
    return jobs


def fetch_arbeitnow(queries):
    """Fetch from Arbeitnow API (free, no key needed)."""
    jobs = []
    for q in queries:
        try:
            resp = requests.get(
                "https://www.arbeitnow.com/api/job-board-api",
                params={"search": q, "remote": "true"},
                timeout=15,
            )
            resp.raise_for_status()
            for j in resp.json().get("data", []):
                jobs.append({
                    "title": j.get("title", ""),
                    "company": j.get("company_name", ""),
                    "url": j.get("url", ""),
                    "location": j.get("location", "Remote"),
                    "salary": "Not listed",
                    "tags": j.get("tags", []),
                    "date": j.get("created_at", ""),
                    "source": "Arbeitnow",
                    "description_snippet": strip_html(j.get("description", ""))[:300],
                })
        except Exception as e:
            print(f"  [Arbeitnow] Error for '{q}': {e}")
    return jobs


def fetch_himalayas(queries):
    """Fetch from Himalayas API (free, no key needed)."""
    jobs = []
    for q in queries:
        try:
            resp = requests.get(
                "https://himalayas.app/jobs/api",
                params={"q": q, "limit": 20},
                timeout=15,
            )
            resp.raise_for_status()
            for j in resp.json().get("jobs", []):
                jobs.append({
                    "title": j.get("title", ""),
                    "company": j.get("companyName", ""),
                    "url": j.get("applicationLink") or j.get("guid", ""),
                    "location": ", ".join(j.get("locationRestrictions", [])) or "Anywhere",
                    "salary": format_salary(j.get("minSalary"), j.get("maxSalary")),
                    "tags": j.get("categories", []),
                    "date": j.get("pubDate", ""),
                    "source": "Himalayas",
                    "description_snippet": strip_html(j.get("description", ""))[:300],
                })
        except Exception as e:
            print(f"  [Himalayas] Error for '{q}': {e}")
    return jobs


def generate_linkedin_links(queries):
    """Generate LinkedIn job search URLs (user clicks to browse)."""
    links = []
    for q in queries:
        url = (
            f"https://www.linkedin.com/jobs/search/?"
            f"keywords={quote_plus(q)}"
            f"&f_WT=2"  # remote filter
            f"&sortBy=DD"  # sort by date
        )
        links.append({"query": q, "url": url})
    return links


def generate_seek_links(queries, locations):
    """Generate Seek Australia job search URLs for each query+location combo."""
    links = []
    for q in queries:
        for loc in locations:
            query_slug = q.lower().replace(" ", "-")
            loc_slug = loc.lower().replace(" ", "-")
            url = (
                f"https://www.seek.com.au/{query_slug}-jobs"
                f"/in-{loc_slug}"
                f"?dateRange=30&sortMode=ListedDate"
            )
            links.append({"query": q, "location": loc, "url": url})
    return links


def generate_indeed_links(queries, locations):
    """Generate Indeed Australia job search URLs for each query+location combo."""
    links = []
    for q in queries:
        for loc in locations:
            url = (
                f"https://au.indeed.com/jobs"
                f"?q={quote_plus(q)}"
                f"&l={quote_plus(loc)}"
                f"&fromage=30&sort=date"
            )
            links.append({"query": q, "location": loc, "url": url})
    return links


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def strip_html(text):
    return re.sub(r"<[^>]+>", "", text or "").strip()


def format_salary(min_s, max_s):
    if min_s and max_s:
        return f"${min_s:,} - ${max_s:,}"
    if min_s:
        return f"${min_s:,}+"
    return "Not listed"


def matches_timezone(location, preferred_tz):
    """Basic check if location string hints at the preferred timezone region."""
    if not preferred_tz:
        return True
    asia_keywords = [
        "asia", "singapore", "india", "japan", "korea", "china", "hong kong",
        "taiwan", "philippines", "malaysia", "indonesia", "vietnam", "thailand",
        "remote", "anywhere", "worldwide", "global", "apac",
    ]
    loc_lower = location.lower()
    if any(kw in loc_lower for kw in asia_keywords):
        return True
    # If location is empty, very generic, or not region-specific, keep it
    if len(loc_lower) < 3:
        return True
    # Only exclude if location explicitly restricts to non-Asia regions
    exclude_regions = ["us only", "usa only", "americas only", "eu only", "europe only",
                       "uk only", "north america only", "latam only", "emea only"]
    if any(region in loc_lower for region in exclude_regions):
        return False
    return True


def is_english(text):
    """Check if text is in English using common word detection."""
    if not text:
        return False
    text_lower = text.lower()
    # Common English words that appear frequently in job listings
    english_markers = [
        " the ", " and ", " for ", " with ", " you ", " will ", " our ",
        " this ", " that ", " are ", " have ", " from ", " your ", " about ",
        " team ", " work ", " role ", " experience ", " looking ", " join ",
        " responsibilities ", " requirements ", " company ", " remote ",
        " manager ", " engineer ", " design ", " we ", " is ", " in ",
        " to ", " of ", " a ",
    ]
    # Non-English markers (common words in other languages)
    non_english_markers = [
        # German
        " und ", " der ", " die ", " das ", " für ", " mit ", " wir ", " sie ",
        " ist ", " auf ", " ein ", " den ", " dem ", " oder ", " von ", " zur ",
        " ihre ", " nach ", " über ", " bei ", " sind ", " werden ", " als ",
        # Spanish
        " los ", " las ", " del ", " para ", " por ", " una ", " con ",
        " como ", " más ", " pero ", " sus ", " este ", " ser ", " está ",
        " son ", " nos ", " todo ", " desde ", " hay ", " muy ", " entre ",
        # French
        " les ", " des ", " une ", " est ", " dans ", " pour ", " avec ",
        " sur ", " sont ", " nous ", " vous ", " pas ", " ces ", " qui ",
        " aux ", " ont ", " ses ", " mais ", " tout ", " être ", " leur ",
        # Portuguese
        " dos ", " das ", " para ", " com ", " uma ", " não ", " mais ",
        " como ", " são ", " nos ", " seu ", " sua ", " pela ", " pelo ",
        # Dutch
        " het ", " een ", " van ", " naar ", " voor ", " zijn ", " met ",
        " ook ", " dat ", " niet ", " wordt ", " aan ", " kan ", " bij ",
    ]

    # Check the combined title + description text
    en_score = sum(1 for m in english_markers if m in text_lower)
    non_en_score = sum(1 for m in non_english_markers if m in text_lower)

    # If very short text, check for non-ASCII extended Latin (accented chars common in EU languages)
    if len(text) < 40:
        accented = sum(1 for c in text if c.isalpha() and ord(c) > 127 and ord(c) < 0x250)
        if accented > 2:
            return False
        # Short text with no strong signal — assume English
        return non_en_score < 2

    return en_score > non_en_score or (en_score >= 2 and non_en_score == 0)


def filter_jobs(jobs, config):
    """Filter out unwanted jobs."""
    exclude = [kw.lower() for kw in config.get("exclude_keywords", [])]
    filtered = []
    for j in jobs:
        title_lower = j["title"].lower()
        if any(kw in title_lower for kw in exclude):
            continue
        if not matches_timezone(j["location"], config.get("preferred_timezone")):
            continue
        combined_text = j["title"] + " " + j.get("description_snippet", "")
        if not is_english(combined_text):
            continue
        filtered.append(j)
    return filtered


def deduplicate(jobs):
    """Remove duplicates by job_id."""
    seen = set()
    unique = []
    for j in jobs:
        jid = job_id(j)
        if jid not in seen:
            seen.add(jid)
            unique.append(j)
    return unique


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def generate_html_report(jobs, linkedin_links, output_dir):
    today = datetime.now().strftime("%Y-%m-%d")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    filepath = output_dir / f"jobs_{today}.html"

    # Group by source
    by_source = {}
    for j in jobs:
        by_source.setdefault(j["source"], []).append(j)

    job_rows = ""
    for source, source_jobs in sorted(by_source.items()):
        for j in source_jobs:
            jid = job_id(j)
            tags = ", ".join(j["tags"][:5]) if j["tags"] else "—"
            job_rows += f"""
        <tr data-jid="{jid}">
            <td><a href="{j['url']}" target="_blank">{j['title']}</a></td>
            <td>{j['company']}</td>
            <td>{j['location']}</td>
            <td>{j['salary']}</td>
            <td><span class="source-badge">{j['source']}</span></td>
            <td class="tags">{tags}</td>
            <td><button class="dismiss-btn" onclick="dismissJob(this)">Reviewed</button></td>
        </tr>"""

    linkedin_items = ""
    for link in linkedin_links:
        linkedin_items += f'<li><a href="{link["url"]}" target="_blank">{link["query"]}</a></li>\n'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Job Report — {today}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: #f5f5f7; color: #1d1d1f; padding: 2rem; }}
  h1 {{ font-size: 1.8rem; margin-bottom: 0.3rem; }}
  .subtitle {{ color: #86868b; margin-bottom: 2rem; }}
  .stats {{ display: flex; gap: 1.5rem; margin-bottom: 2rem; }}
  .stat {{ background: white; border-radius: 12px; padding: 1rem 1.5rem;
           box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  .stat-num {{ font-size: 1.6rem; font-weight: 700; color: #0071e3; }}
  .stat-label {{ font-size: 0.85rem; color: #86868b; }}
  table {{ width: 100%; border-collapse: collapse; background: white;
           border-radius: 12px; overflow: hidden;
           box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  th {{ background: #0071e3; color: white; text-align: left;
       padding: 0.8rem 1rem; font-weight: 600; font-size: 0.85rem; }}
  td {{ padding: 0.75rem 1rem; border-bottom: 1px solid #f0f0f0;
       font-size: 0.9rem; vertical-align: top; }}
  tr:hover {{ background: #f5f8ff; }}
  a {{ color: #0071e3; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .source-badge {{ background: #e8f0fe; color: #0071e3; padding: 2px 8px;
                   border-radius: 6px; font-size: 0.8rem; font-weight: 500; }}
  .tags {{ font-size: 0.8rem; color: #86868b; max-width: 180px; }}
  .dismiss-btn {{ background: #f0f0f0; border: 1px solid #d0d0d0; color: #666;
                  padding: 4px 12px; border-radius: 6px; font-size: 0.8rem;
                  cursor: pointer; white-space: nowrap; }}
  .dismiss-btn:hover {{ background: #e0e0e0; }}
  tr.dismissed {{ opacity: 0.35; }}
  tr.dismissed .dismiss-btn {{ background: #e8f5e9; color: #388e3c; border-color: #a5d6a7; }}
  .controls {{ display: flex; gap: 1rem; align-items: center; margin-bottom: 1.2rem; }}
  .toggle-btn {{ background: white; border: 1px solid #d0d0d0; padding: 6px 16px;
                 border-radius: 8px; font-size: 0.85rem; cursor: pointer; }}
  .toggle-btn:hover {{ background: #f5f5f5; }}
  .dismissed-count {{ font-size: 0.85rem; color: #86868b; }}
  .linkedin-section {{ margin-top: 2rem; background: white; border-radius: 12px;
                       padding: 1.5rem; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  .linkedin-section h2 {{ font-size: 1.2rem; margin-bottom: 1rem; }}
  .linkedin-section ul {{ list-style: none; display: flex; flex-wrap: wrap; gap: 0.5rem; }}
  .linkedin-section li a {{ display: inline-block; background: #0a66c2; color: white;
                            padding: 6px 14px; border-radius: 8px; font-size: 0.85rem; }}
  .linkedin-section li a:hover {{ background: #004182; text-decoration: none; }}
</style>
</head>
<body>
<h1>Daily Remote Job Report</h1>
<p class="subtitle">{today} &middot; Tailored for Ashleigh</p>

<div class="controls">
  <button class="toggle-btn" id="toggleDismissed" onclick="toggleDismissed()">Show reviewed</button>
  <span class="dismissed-count" id="dismissedCount"></span>
</div>

<div class="stats">
  <div class="stat"><div class="stat-num">{len(jobs)}</div><div class="stat-label">Jobs found</div></div>
  <div class="stat"><div class="stat-num">{len(by_source)}</div><div class="stat-label">Sources</div></div>
  <div class="stat"><div class="stat-num">{sum(1 for j in jobs if j['salary'] != 'Not listed')}</div><div class="stat-label">With salary info</div></div>
</div>

<table>
<thead>
<tr><th>Title</th><th>Company</th><th>Location</th><th>Salary</th><th>Source</th><th>Tags</th><th></th></tr>
</thead>
<tbody>
{job_rows if job_rows else '<tr><td colspan="7" style="text-align:center;padding:2rem;color:#86868b;">No new jobs found today. Try adjusting search queries in config.json.</td></tr>'}
</tbody>
</table>

<div class="linkedin-section">
<h2>Search LinkedIn Directly</h2>
<p style="color:#86868b;font-size:0.85rem;margin-bottom:0.8rem;">Click to open pre-filtered LinkedIn searches (requires login):</p>
<ul>
{linkedin_items}
</ul>
</div>

<script>
const STORAGE_KEY = 'jobtracker_dismissed';

function getDismissed() {{
  try {{ return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{{}}'); }}
  catch {{ return {{}}; }}
}}

function saveDismissed(d) {{
  localStorage.setItem(STORAGE_KEY, JSON.stringify(d));
}}

function dismissJob(btn) {{
  const row = btn.closest('tr');
  const jid = row.dataset.jid;
  const dismissed = getDismissed();
  if (dismissed[jid]) {{
    delete dismissed[jid];
    row.classList.remove('dismissed');
    btn.textContent = 'Reviewed';
  }} else {{
    dismissed[jid] = new Date().toISOString();
    row.classList.add('dismissed');
    btn.textContent = 'Undo';
  }}
  saveDismissed(dismissed);
  updateUI();
}}

let showingDismissed = false;

function toggleDismissed() {{
  showingDismissed = !showingDismissed;
  document.getElementById('toggleDismissed').textContent =
    showingDismissed ? 'Hide reviewed' : 'Show reviewed';
  updateUI();
}}

function updateUI() {{
  const dismissed = getDismissed();
  const rows = document.querySelectorAll('tr[data-jid]');
  let dismissedCount = 0;
  rows.forEach(row => {{
    const jid = row.dataset.jid;
    if (dismissed[jid]) {{
      row.classList.add('dismissed');
      row.querySelector('.dismiss-btn').textContent = 'Undo';
      dismissedCount++;
      row.style.display = showingDismissed ? '' : 'none';
    }} else {{
      row.classList.remove('dismissed');
      row.querySelector('.dismiss-btn').textContent = 'Reviewed';
      row.style.display = '';
    }}
  }});
  const visible = rows.length - dismissedCount;
  document.getElementById('dismissedCount').textContent =
    dismissedCount > 0 ? dismissedCount + ' reviewed, ' + visible + ' remaining' : '';
}}

// On load: hide previously dismissed jobs
updateUI();
</script>

</body>
</html>"""

    with open(filepath, "w") as f:
        f.write(html)
    return filepath


def generate_ski_report(seek_links, indeed_links, resort_pages, output_dir):
    today = datetime.now().strftime("%Y-%m-%d")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    filepath = output_dir / f"ski_jobs_{today}.html"

    total_links = len(seek_links) + len(indeed_links)

    # Build resort cards
    resort_cards = ""
    for r in resort_pages:
        resort_cards += f"""
        <a href="{r['url']}" target="_blank" class="resort-card">
            <div class="resort-name">{r['name']}</div>
            <div class="resort-sub">View job listings →</div>
        </a>"""

    def build_link_rows(links, flag_keywords):
        rows = ""
        for lnk in links:
            query_lower = lnk["query"].lower()
            needs_flag = any(kw.lower() in query_lower for kw in flag_keywords)
            flag_badge = ' <span class="cert-badge">⚠️ cert may be required</span>' if needs_flag else ""
            rows += f"""
        <tr>
            <td><a href="{lnk['url']}" target="_blank">{lnk['query']}</a>{flag_badge}</td>
            <td>{lnk['location']}</td>
        </tr>"""
        return rows

    flag_keywords = ["food handling", "food safety certificate", "rsa", "food handler cert", "food handler", "food beverage", "food & beverage"]
    seek_rows = build_link_rows(seek_links, flag_keywords)
    indeed_rows = build_link_rows(indeed_links, flag_keywords)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Ski Resort Jobs — {today}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: #f0f4f8; color: #1d1d1f; padding: 2rem; }}
  h1 {{ font-size: 1.8rem; margin-bottom: 0.3rem; }}
  .subtitle {{ color: #86868b; margin-bottom: 2rem; }}
  .stats {{ display: flex; gap: 1.5rem; margin-bottom: 2rem; flex-wrap: wrap; }}
  .stat {{ background: white; border-radius: 12px; padding: 1rem 1.5rem;
           box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  .stat-num {{ font-size: 1.6rem; font-weight: 700; color: #1a6fd4; }}
  .stat-label {{ font-size: 0.85rem; color: #86868b; }}
  .section {{ background: white; border-radius: 12px; padding: 1.5rem;
              box-shadow: 0 1px 3px rgba(0,0,0,0.08); margin-bottom: 1.5rem; }}
  .section h2 {{ font-size: 1.15rem; margin-bottom: 0.4rem; }}
  .section-sub {{ color: #86868b; font-size: 0.85rem; margin-bottom: 1rem; }}
  .resort-grid {{ display: flex; gap: 1rem; flex-wrap: wrap; }}
  .resort-card {{ display: block; background: #f0f6ff; border: 1.5px solid #c7dcff;
                  border-radius: 10px; padding: 1rem 1.4rem; text-decoration: none;
                  color: #1d1d1f; transition: background 0.15s; min-width: 160px; }}
  .resort-card:hover {{ background: #ddeeff; }}
  .resort-name {{ font-weight: 700; font-size: 1rem; color: #1a6fd4; }}
  .resort-sub {{ font-size: 0.8rem; color: #86868b; margin-top: 0.3rem; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 0.5rem; }}
  th {{ text-align: left; padding: 0.7rem 1rem; background: #1a6fd4; color: white;
       font-size: 0.85rem; font-weight: 600; }}
  td {{ padding: 0.65rem 1rem; border-bottom: 1px solid #f0f0f0; font-size: 0.9rem; }}
  tr:hover td {{ background: #f5f8ff; }}
  a {{ color: #1a6fd4; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .cert-badge {{ background: #fff3cd; color: #856404; border: 1px solid #ffc107;
                 padding: 2px 8px; border-radius: 6px; font-size: 0.78rem;
                 font-weight: 500; margin-left: 6px; white-space: nowrap; }}
  details summary {{ cursor: pointer; font-size: 0.9rem; color: #86868b;
                     padding: 0.5rem 0; user-select: none; }}
  details summary:hover {{ color: #1a6fd4; }}
  .tip {{ background: #e8f5e9; border-left: 3px solid #4caf50; padding: 0.8rem 1rem;
          border-radius: 0 8px 8px 0; font-size: 0.85rem; color: #2e7d32;
          margin-bottom: 1.5rem; }}
</style>
</head>
<body>
<h1>Ski Resort Jobs — Victorian Alps</h1>
<p class="subtitle">{today} · 2026 Winter Season (Jun–Sep)</p>

<div class="tip">
  💡 <strong>Pro tip:</strong> Check resort career pages first — Mt Buller, Falls Creek, and Mt Hotham post seasonal roles directly before they hit job boards. Apply early, season hiring ramps up from April.
</div>

<div class="stats">
  <div class="stat"><div class="stat-num">3</div><div class="stat-label">Resorts covered</div></div>
  <div class="stat"><div class="stat-num">{len(seek_links)}</div><div class="stat-label">Seek searches</div></div>
  <div class="stat"><div class="stat-num">{len(indeed_links)}</div><div class="stat-label">Indeed searches</div></div>
  <div class="stat"><div class="stat-num">{total_links}</div><div class="stat-label">Total search links</div></div>
</div>

<div class="section">
  <h2>Resort Career Pages</h2>
  <p class="section-sub">Highest priority — apply directly. Seasonal roles often posted here first.</p>
  <div class="resort-grid">
    {resort_cards}
  </div>
</div>

<div class="section">
  <h2>Seek Australia Searches</h2>
  <p class="section-sub">Filtered to Victorian Alps, last 30 days, sorted by date. Click to open.</p>
  <table>
    <thead><tr><th>Role / Query</th><th>Location</th></tr></thead>
    <tbody>{seek_rows}</tbody>
  </table>
</div>

<div class="section">
  <details>
    <summary><strong>Indeed Australia Searches</strong> — click to expand</summary>
    <br>
    <p class="section-sub">Backup source. Same queries, sorted by date.</p>
    <table>
      <thead><tr><th>Role / Query</th><th>Location</th></tr></thead>
      <tbody>{indeed_rows}</tbody>
    </table>
  </details>
</div>

</body>
</html>"""

    with open(filepath, "w") as f:
        f.write(html)
    return filepath


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Job Tracker")
    parser.add_argument(
        "--profile",
        choices=["remote", "ski"],
        default="remote",
        help="Which job profile to run (default: remote)",
    )
    args = parser.parse_args()

    print(f"🔍 Job Tracker — {datetime.now().strftime('%Y-%m-%d %H:%M')} [{args.profile} profile]")
    print("=" * 50)

    config = load_config()

    if args.profile == "ski":
        ski = config.get("ski_profile", {})
        queries = ski["search_queries"]
        locations = ski["locations"]
        resort_pages = ski["resort_career_pages"]
        output_dir = ski.get("output_dir", str(SCRIPT_DIR / "reports" / "ski"))

        seek_links = generate_seek_links(queries, locations)
        indeed_links = generate_indeed_links(queries, locations)

        filepath = generate_ski_report(seek_links, indeed_links, resort_pages, output_dir)
        print(f"\n✅ Ski report saved: {filepath}")
        print(f"   Open it: open '{filepath}'")
        return

    # --- existing remote flow (unchanged) ---
    queries = config["search_queries"]
    seen = load_seen_jobs()

    all_jobs = []

    print("Fetching from Remotive...")
    all_jobs.extend(fetch_remotive(queries))

    print("Fetching from Arbeitnow...")
    all_jobs.extend(fetch_arbeitnow(queries))

    print("Fetching from Himalayas...")
    all_jobs.extend(fetch_himalayas(queries))

    print(f"\nRaw results: {len(all_jobs)} jobs")

    all_jobs = filter_jobs(all_jobs, config)
    all_jobs = deduplicate(all_jobs)
    print(f"After filtering: {len(all_jobs)} jobs")

    new_jobs = []
    for j in all_jobs:
        jid = job_id(j)
        if jid not in seen:
            seen[jid] = datetime.now().isoformat()
            new_jobs.append(j)

    print(f"New jobs: {len(new_jobs)}")

    cutoff = (datetime.now() - timedelta(days=30)).isoformat()
    seen = {k: v for k, v in seen.items() if v > cutoff}
    save_seen_jobs(seen)

    linkedin_links = generate_linkedin_links(queries)

    report_jobs = new_jobs if new_jobs else all_jobs
    output_dir = config.get("output_dir", str(SCRIPT_DIR / "reports"))
    filepath = generate_html_report(report_jobs, linkedin_links, output_dir)

    print(f"\n✅ Report saved: {filepath}")
    print(f"   Open it: open '{filepath}'")


if __name__ == "__main__":
    main()
