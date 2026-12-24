"""Check what people type (Member C).

Each function returns the clean value, or raises ValueError with a message
that can be shown on the page.
"""
import re

MAX_QUERY_LENGTH = 200
MAX_PAGES = 10_000
MAX_DEPTH = 50


def validate_username(username):
    username = (username or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        raise ValueError("Username must be 3 to 30 letters, digits or underscores")
    return username


def validate_password(password):
    if len(password or "") < 6:
        raise ValueError("Password must be at least 6 characters")
    return password


def validate_query(query):
    query = (query or "").strip()
    if not query:
        raise ValueError("Type something to search for")
    if len(query) > MAX_QUERY_LENGTH:
        raise ValueError(f"Search text can be at most {MAX_QUERY_LENGTH} characters")
    return query


def validate_page(page):
    """No page number means page 1."""
    if page in (None, ""):
        return 1
    return _whole_number(page, "Page", 1, 1_000_000)


def validate_crawl_settings(data):
    """Return the settings for create_job(). `data` is a form or a JSON object."""
    seed_urls = data.get("seed_urls") or ""
    if isinstance(seed_urls, list):  # JSON may send a list
        seed_urls = "\n".join(str(url) for url in seed_urls)
    delay = data.get("delay_seconds")
    try:
        delay = None if delay in (None, "") else float(delay)  # None means the .env value
    except (TypeError, ValueError):
        raise ValueError("Delay must be a number of seconds") from None
    return {
        "seed_urls": str(seed_urls),
        "max_pages": _whole_number(data.get("max_pages", 100), "Max pages", 1, MAX_PAGES),
        "max_depth": _whole_number(data.get("max_depth", 3), "Max depth", 0, MAX_DEPTH),
        "delay_seconds": delay,
    }


def _whole_number(value, name, lowest, highest):
    try:
        number = int(str(value))
    except ValueError:
        number = None
    if number is None or not lowest <= number <= highest:
        raise ValueError(f"{name} must be a whole number from {lowest} to {highest}")
    return number
