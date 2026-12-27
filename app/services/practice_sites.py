"""Made-up shops for testing crawlers (Member A). Their pages are not real information.

New crawls refuse them, and scripts/clean_practice_pages.py takes old ones out of the database.
"""
from urllib.parse import urlsplit

PRACTICE_SITES = {"books.toscrape.com", "quotes.toscrape.com"}


def is_practice_site(url):
    host = (urlsplit(url or "").hostname or "").removeprefix("www.")
    return host in PRACTICE_SITES
