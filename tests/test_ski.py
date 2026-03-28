import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from tracker import generate_seek_links, generate_indeed_links


def test_seek_links_returns_one_per_query_location_combo():
    queries = ["lift operator", "resort retail"]
    locations = ["Mount Buller", "Falls Creek"]
    links = generate_seek_links(queries, locations)
    assert len(links) == 4  # 2 queries × 2 locations


def test_seek_link_has_required_keys():
    links = generate_seek_links(["ski patrol"], ["Mount Buller"])
    assert links[0]["query"] == "ski patrol"
    assert links[0]["location"] == "Mount Buller"
    assert links[0]["url"].startswith("https://www.seek.com.au/")


def test_seek_link_url_contains_location_slug():
    links = generate_seek_links(["ski patrol"], ["Mount Buller"])
    assert "mount-buller" in links[0]["url"]


def test_seek_link_url_contains_query_slug():
    links = generate_seek_links(["ski patrol"], ["Mount Buller"])
    assert "ski-patrol" in links[0]["url"]


def test_indeed_links_returns_one_per_query_location_combo():
    queries = ["lift operator", "resort retail"]
    locations = ["Mount Buller", "Falls Creek"]
    links = generate_indeed_links(queries, locations)
    assert len(links) == 4


def test_indeed_link_has_required_keys():
    links = generate_indeed_links(["ski patrol"], ["Mount Buller"])
    assert links[0]["query"] == "ski patrol"
    assert links[0]["location"] == "Mount Buller"
    assert links[0]["url"].startswith("https://au.indeed.com/")


def test_indeed_link_url_contains_query():
    links = generate_indeed_links(["ski patrol"], ["Mount Buller"])
    assert "ski+patrol" in links[0]["url"] or "ski%20patrol" in links[0]["url"]
