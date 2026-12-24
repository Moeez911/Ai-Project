"""Web crawler (Member A).

It starts from the seed URLs, saves each page, then follows the links on it.
It stays inside the folder of each seed URL, so it never wanders off across the
whole web. For https://docs.python.org/3/ that means only pages under /3/.
"""
import logging
import threading
import time
from collections import deque
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from app.config import Config
from app.models import CrawlJob, Link, Page, db, utc_now

logger = logging.getLogger(__name__)

USER_AGENT = "MiniSearchBot/1.0"
TIMEOUT_SECONDS = 10
MAX_REDIRECTS = 5
MAX_URL_LENGTH = 2048
SKIP_EXTENSIONS = (
    ".7z", ".avi", ".bmp", ".bz2", ".css", ".csv", ".doc", ".docx", ".epub", ".exe", ".gif",
    ".gz", ".ico", ".jpeg", ".jpg", ".js", ".json", ".mp3", ".mp4", ".pdf", ".png", ".ppt",
    ".pptx", ".svg", ".tar", ".tgz", ".txt", ".webp", ".xls", ".xlsx", ".xml", ".zip",
)


# ---------- URLs ----------

def resolve_url(base, href):
    """Turn a link into a full URL without its #fragment, or None if it is not a web page."""
    try:
        parts = urlsplit(urljoin(base, href.strip()))
    except ValueError:  # a broken link such as http://[oops
        return None
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None  # mailto:, javascript: and friends
    if parts.path.lower().endswith(SKIP_EXTENSIONS):
        return None
    url = urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", parts.query, ""))
    return url if len(url) <= MAX_URL_LENGTH else None


def normalize_url(base, href):
    """Like resolve_url, but also without the last slash. Two links to the same page look equal."""
    url = resolve_url(base, href)
    if url is None:
        return None
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), parts.query, ""))


class Scope:
    """The part of the web that one crawl may visit: the folder of each seed URL."""

    def __init__(self, seeds):
        parts = [urlsplit(seed) for seed in seeds]
        self.folders = {(part.netloc, part.path.rpartition("/")[0] + "/") for part in parts}
        self.https_hosts = {part.netloc for part in parts if part.scheme == "https"}

    def contains(self, url):
        """Return True if the URL is inside the folder of any seed."""
        parts = urlsplit(url)
        # The added slash lets /3 count as being inside the folder /3/.
        path = parts.path + "/"
        return any(parts.netloc == host and path.startswith(folder) for host, folder in self.folders)

    def prefer_https(self, url):
        """Change http to https if the seed used https, so no page is saved under both."""
        if url.startswith("http://") and urlsplit(url).netloc in self.https_hosts:
            return "https://" + url.removeprefix("http://")
        return url


# ---------- Reading a page ----------

def parse_page(html, url, encoding=None):
    """Return (title, clean text, list of full link URLs) for one page."""
    soup = BeautifulSoup(html, "html.parser", from_encoding=encoding)
    title = " ".join(soup.title.get_text().split()) if soup.title else ""

    # Collect the links first, because many of them are in the menu we remove next.
    links = [resolve_url(url, tag["href"]) for tag in soup.find_all("a", href=True)]
    links = list(dict.fromkeys(link for link in links if link))

    for tag in soup(["title", "script", "style", "nav", "footer"]):
        tag.decompose()
    return title[:500], soup.get_text(" ", strip=True), links


class PoliteFetcher:
    """Downloads pages, but obeys robots.txt and waits between requests to one site."""

    def __init__(self, delay):
        self.delay = delay
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.robots = {}      # site -> RobotFileParser
        self.site_delay = {}  # host -> seconds, when robots.txt asks for longer than ours
        self.last_request = {}  # host -> time of the last request

    def seconds_to_wait(self, host):
        """Return how long until we may ask this host again."""
        if host not in self.last_request:
            return 0.0
        delay = self.site_delay.get(host, self.delay)
        return max(0.0, self.last_request[host] + delay - time.monotonic())

    def _get(self, url, **options):
        """Wait for our turn, then send one request."""
        host = urlsplit(url).netloc
        time.sleep(self.seconds_to_wait(host))
        try:
            return self.session.get(url, timeout=TIMEOUT_SECONDS, **options)
        finally:
            self.last_request[host] = time.monotonic()

    def _load_robots(self, site, host):
        """Download and read one site's robots.txt."""
        rules = RobotFileParser()
        try:
            response = self._get(site + "/robots.txt")
        except requests.RequestException as error:
            logger.warning("No answer for %s/robots.txt, so the site is skipped: %s", site, error)
            rules.disallow_all = True
            return rules

        if response.status_code == 200:
            rules.parse(response.text.splitlines())
            asked = rules.crawl_delay(USER_AGENT)
            if asked:
                self.site_delay[host] = max(self.delay, float(asked))
        elif response.status_code in (401, 403) or response.status_code >= 500:
            logger.warning("robots.txt of %s gave %s, so the site is skipped", site, response.status_code)
            rules.disallow_all = True
        else:
            rules.allow_all = True  # no robots.txt means there are no rules
        return rules

    def allowed(self, url):
        """Return True if the site's robots.txt lets us read this URL."""
        parts = urlsplit(url)
        site = f"{parts.scheme}://{parts.netloc}"
        if site not in self.robots:
            self.robots[site] = self._load_robots(site, parts.netloc)
        return self.robots[site].can_fetch(USER_AGENT, url)

    def fetch(self, url, scope):
        """Return (final URL, response) for an HTML page, or None if it must be skipped."""
        # We follow redirects ourselves, so each new address gets the same checks.
        for _ in range(MAX_REDIRECTS + 1):
            if not scope.contains(url):
                logger.info("Skipped, outside the seed folders: %s", url)
                return None
            if not self.allowed(url):
                logger.info("Skipped, robots.txt says no: %s", url)
                return None
            try:
                # stream=True reads the headers first, so a big file is never downloaded.
                with self._get(url, allow_redirects=False, stream=True) as response:
                    if response.is_redirect:
                        url = resolve_url(url, response.headers["Location"])
                        if url is None:
                            return None
                        url = scope.prefer_https(url)
                        continue
                    if response.status_code != 200:
                        logger.warning("Skipped, status %s: %s", response.status_code, url)
                        return None
                    if "text/html" not in response.headers.get("Content-Type", "").lower():
                        logger.info("Skipped, not HTML: %s", url)
                        return None
                    response.content  # download the page before the connection closes
                    return url, response
            except requests.RequestException as error:
                logger.warning("Skipped, could not load %s: %s", url, error)
                return None
        logger.warning("Skipped, too many redirects: %s", url)
        return None


# ---------- Saving ----------

def save_page(job_id, url, depth, response, scope):
    """Save one page and its links. Return the full link URLs found on it."""
    header = response.headers.get("Content-Type", "").lower()
    encoding = response.encoding if "charset" in header else None  # None = look inside the page
    title, content, links = parse_page(response.content, response.url, encoding)
    links = list(dict.fromkeys(scope.prefer_https(link) for link in links))

    page = db.session.query(Page).filter_by(url=url).first()
    if page is None:
        page = Page(url=url)
        db.session.add(page)
    page.title = title
    page.content = content
    page.word_count = len(content.split())
    page.depth = depth
    page.status_code = response.status_code
    page.crawled_at = utc_now()
    page.crawl_job_id = job_id
    db.session.flush()  # gives a new page its id

    # If the page was saved by an older crawl, its old links are replaced.
    db.session.query(Link).filter_by(from_page_id=page.id).delete()
    targets = dict.fromkeys(normalize_url(link, "") for link in links)
    db.session.add_all(Link(from_page_id=page.id, to_url=target) for target in targets)
    return links


def resolve_links(redirects=None):
    """Fill links.to_page_id wherever we have saved the page that the link points to."""
    redirects = redirects or {}
    page_ids = {url: page_id for page_id, url in db.session.query(Page.id, Page.url)}
    updates = []
    for link_id, to_url in db.session.query(Link.id, Link.to_url).filter(Link.to_page_id.is_(None)):
        page_id = page_ids.get(to_url) or page_ids.get(redirects.get(to_url))
        if page_id:
            updates.append({"id": link_id, "to_page_id": page_id})
    db.session.bulk_update_mappings(Link, updates)
    db.session.commit()
    return len(updates)


# ---------- Running a job ----------

def create_job(seed_urls, max_pages=100, max_depth=3, delay_seconds=None, started_by=None):
    """Check the settings, save a queued job and return its id.

    seed_urls is text with one URL per line. Bad settings raise ValueError with
    a message that can be shown on the form.
    """
    seeds = []
    for line in seed_urls.split():
        url = resolve_url(line, "")
        if url is None:
            raise ValueError(f"Not a web page address: {line}")
        seeds.append(url)
    if not seeds:
        raise ValueError("Give at least one seed URL")
    if delay_seconds is None:
        delay_seconds = Config.CRAWL_DELAY
    if max_pages < 1 or max_depth < 0 or not 0 <= delay_seconds <= 60:
        raise ValueError("Pages must be 1 or more, depth 0 or more, and delay 0 to 60 seconds")

    job = CrawlJob(
        seed_urls="\n".join(dict.fromkeys(seeds)),
        max_pages=max_pages,
        max_depth=max_depth,
        delay_seconds=delay_seconds,
        started_by=started_by,
    )
    db.session.add(job)
    db.session.commit()
    return job.id


def start_in_background(app, job_id):
    """Run a job in its own thread, so the web page that started it does not freeze."""

    def work():
        with app.app_context():
            run_crawl(job_id)

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


def run_crawl(job_id):
    """Run one crawl job and update its crawl_jobs row as it goes."""
    job = db.session.get(CrawlJob, job_id)
    if job is None:
        raise ValueError(f"There is no crawl job {job_id}")
    job.status = "running"
    job.pages_crawled = 0
    job.error = None
    job.started_at = utc_now()
    job.finished_at = None
    db.session.commit()

    try:
        _crawl(job)
        if job.pages_crawled == 0:
            raise RuntimeError("No page could be saved. Check the seed URLs, robots.txt and the log.")
        job.status = "done"
    except Exception as error:
        logger.exception("Crawl job %s failed", job_id)
        db.session.rollback()
        job.status = "failed"
        job.error = str(error)[:500]
    job.finished_at = utc_now()
    db.session.commit()
    logger.info("Crawl job %s %s: %s pages", job_id, job.status, job.pages_crawled)


def _crawl(job):
    """The crawl itself: a breadth-first search, with one queue for each site."""
    # Copied out of the row, because these are read thousands of times.
    job_id, max_pages, max_depth = job.id, job.max_pages, job.max_depth
    seeds = job.seed_urls.split()
    scope = Scope(seeds)
    fetcher = PoliteFetcher(job.delay_seconds)

    queues = {}      # host -> queue of (url, depth)
    seen = set()     # every URL that was ever queued, so none is queued twice
    saved = set()    # every URL this job has saved
    redirects = {}   # old URL -> the URL it sent us to

    def add(url, depth):
        key = normalize_url(url, "")
        if key not in seen and scope.contains(url):
            seen.add(key)
            queues.setdefault(urlsplit(url).netloc, deque()).append((url, depth))

    for seed in seeds:
        add(seed, 0)

    while len(saved) < max_pages:
        waiting = [host for host, queue in queues.items() if queue]
        if not waiting:
            break
        # Visit the site that is ready first. While one site rests, we read another.
        host = min(waiting, key=fetcher.seconds_to_wait)
        url, depth = queues[host].popleft()

        fetched = fetcher.fetch(url, scope)
        if fetched is None:
            continue
        final_url, response = fetched
        page_url, asked_url = normalize_url(final_url, ""), normalize_url(url, "")
        if page_url != asked_url:
            redirects[asked_url] = page_url
        if page_url in saved:
            continue
        seen.add(page_url)
        saved.add(page_url)

        links = save_page(job_id, page_url, depth, response, scope)
        job.pages_crawled = len(saved)
        # Saved after every page: progress is live, and the database is never
        # locked while we wait for the next page.
        db.session.commit()
        logger.info("Saved %s/%s (depth %s): %s", len(saved), max_pages, depth, page_url)

        if depth < max_depth:
            for link in links:
                add(link, depth + 1)

    resolve_links(redirects)
