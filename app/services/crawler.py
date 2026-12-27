"""Web crawler (Member A).

It starts from the seed URLs, saves each page, then follows the links on it.
It stays inside the folder of each seed URL, so it never wanders off across the
whole web. For https://docs.python.org/3/ that means only pages under /3/.
"""
import logging
import re
import threading
import time
from collections import Counter, deque
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from app.config import Config
from app.models import CrawlJob, Link, Media, Page, db, utc_now
from app.services.extract import find_main, find_title, readable_text, remove_link_rows, remove_noise
from app.services.indexer import rebuild_index
from app.services.media_parser import find_media
from app.services.page_facts import find_about
from app.services.practice_sites import is_practice_site
from app.services.safe_requests import make_session

logger = logging.getLogger(__name__)

USER_AGENT = "MiniSearchBot/1.0"
TIMEOUT_SECONDS = 10
MAX_REDIRECTS = 5
MAX_PAGE_BYTES = 10_000_000
MAX_PAGE_SECONDS = 60
MAX_URL_LENGTH = 2048
SKIP_EXTENSIONS = (
    ".7z", ".avi", ".bmp", ".bz2", ".css", ".csv", ".doc", ".docx", ".epub", ".exe", ".gif",
    ".gz", ".ico", ".jpeg", ".jpg", ".js", ".json", ".mp3", ".mp4", ".pdf", ".png", ".ppt",
    ".pptx", ".svg", ".tar", ".tgz", ".txt", ".webp", ".xls", ".xlsx", ".xml", ".zip",
)

# Wikipedia pages that are for its writers, not its readers. Films and books may
# have a colon in their name too, so only these names are skipped. A seed may be
# one of them, because somebody chose it.
WIKI_WORK_PAGES = re.compile(
    r"/wiki/(Special|Talk|User|Wikipedia|WP|Commons|Creator|File|Media|MediaWiki|Template|Help|Category|Portal|Draft"
    r"|Module|Book|TimedText|[A-Za-z]+_talk"
    # The same on Urdu Wikipedia: special, talk, user, project, file, template, help, category, module, portal.
    r"|خاص|تبادلۂ_خیال[^:]*|صارف|منصوبہ|ویکیپیڈیا|فائل|سانچہ|معاونت|زمرہ|ماڈیول|باب):", re.IGNORECASE
)
# Names of websites that find_title() cannot recognise by the address. Without them the titles say more.
SITE_NAME = re.compile(
    r"(?: [-–—|] |: )(?:[^-–—|:]*(?:Wikipedia|ویکیپیڈیا|Wikivoyage)[^-–—|:]*|Wikimedia Commons|MDN|MedlinePlus|U\.S\. Geological Survey"
    r"|Python [\d.]+ documentation|NASA Science|Microsoft Support|Wikibooks[^-–—|:]*)$| \(U\.S\. National Park Service\)$"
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


def is_wiki_work_page(url):
    """Return True for Wikipedia's talk pages, file pages, "edit this page" and so on."""
    parts = urlsplit(url)
    return bool(WIKI_WORK_PAGES.match(unquote(parts.path))) or (
        parts.path.startswith("/wiki/") and bool(parts.query)
    )


def is_search_page(url):
    """Return True for a website's own search page, or a list of all its words. They have nothing new in them."""
    parts = urlsplit(url)
    path = parts.path.lower()
    return "search" in path.split("/") or "/genindex" in path or "/py-modindex" in path or path == "/3/contents.html" or bool(
        re.search(r"(^|&)(s|q|search|query|keywords)=", parts.query)
    )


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

def make_soup(response):
    """Turn the HTML of a page into a tree of tags."""
    header = response.headers.get("Content-Type", "").lower()
    encoding = response.encoding if "charset" in header else None  # None = look inside the page
    return BeautifulSoup(response.content, "html.parser", from_encoding=encoding)


def parse_page(soup, url):
    """Return (title, clean text, list of full link URLs, pictures and videos). This takes the soup apart."""
    title = SITE_NAME.sub("", find_title(soup, url)).removeprefix("Category:")
    if urlsplit(url).netloc == "en.wikibooks.org" and "/" in title:
        book, _, chapter = title.partition("/")  # "Minecraft/Planks" reads better as "Planks (Minecraft)"
        title = f"{chapter.rpartition('/')[2]} ({book})"
    main = find_main(soup)

    # Collect the links first, because many of them are in the menu we remove next. On Wikipedia
    # only the links in the article count: those around it go to 300 other languages.
    is_article = main.get("id") == "mw-content-text"
    links = [resolve_url(url, tag["href"]) for tag in (main if is_article else soup).find_all("a", href=True)]
    links = list(dict.fromkeys(link for link in links if link))

    remove_noise(main)
    if is_article:
        remove_link_rows(main)
    for tag in main.select("title, footer"):
        tag.decompose()
    media = find_media(main, url)

    # The box of facts goes to the end. People can still find its words, but it is not the start of the text.
    facts = [readable_text(box) for box in main.select(".infobox, .infobox_v2, .notion")]
    for box in main.select(".infobox, .infobox_v2, .notion"):
        if not box.decomposed:
            box.decompose()
    text = "\n".join(part for part in (readable_text(main), *facts) if part)
    return title[:500], text, links, media


def is_known_language(html):
    """Read <html lang="...">. Our word cleaner knows English and Urdu. No lang counts as English."""
    match = re.search(rb"<html\b[^>]*?\slang\s*=\s*[\"']?([a-zA-Z]+)", html[:5000])
    return match is None or match[1].lower() in (b"en", b"ur")


def sent_on_to(html, url):
    """Return the address that a "Redirecting..." page sends its visitors to, or None for a normal page."""
    match = re.search(rb"<meta\b[^>]*http-equiv\s*=\s*[\"']?refresh[^>]*?url\s*=\s*[\"']?([^\"'>\s]+)", html[:20000], re.IGNORECASE)
    target = resolve_url(url, match[1].decode("utf-8", "ignore")) if match else None
    return target if target and normalize_url(target, "") != normalize_url(url, "") else None


def main_address(html, url):
    """Return the address the page itself calls its main one, or `url` if it names none.

    /wiki/Einstein and /wiki/Albert_Einstein show the same article. Both say that
    the second is the main address, so the article is saved only once.
    """
    for tag in re.findall(rb"<link\b[^>]*>", html):
        link = BeautifulSoup(tag, "html.parser").link
        if link and "canonical" in (link.get("rel") or []):
            main = resolve_url(url, link.get("href") or "")
            same_site = main and urlsplit(main).netloc == urlsplit(url).netloc
            return main if same_site else url
    return url


def download(response):
    """Read the page, but give up if it is far too big or far too slow. Return True if it worked."""
    started, chunks, size = time.monotonic(), [], 0
    for chunk in response.iter_content(64 * 1024):
        chunks.append(chunk)
        size += len(chunk)
        if size > MAX_PAGE_BYTES or time.monotonic() - started > MAX_PAGE_SECONDS:
            return False
    response._content = b"".join(chunks)  # this is where response.content looks
    return True


class PoliteFetcher:
    """Downloads pages, but obeys robots.txt and waits between requests to one site."""

    def __init__(self, delay):
        self.delay = delay
        self.session = make_session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.robots = {}      # site -> RobotFileParser
        self.site_delay = {}  # host -> seconds, when robots.txt asks for longer than ours
        self.last_request = {}  # host -> time of the last request
        self.counts = Counter()  # why pages were not read, for the report of the crawl

    def seconds_to_wait(self, host):
        """Return how long until we may ask this host again."""
        return max(0.0, self.ready_at(host) - time.monotonic())

    def ready_at(self, host):
        """Return the moment from which we may ask this host again. A new host is always ready."""
        if host not in self.last_request:
            return 0.0
        return self.last_request[host] + self.site_delay.get(host, self.delay)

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
            if is_practice_site(url):
                self.counts["practice"] += 1
                logger.info("Skipped, a practice website: %s", url)
                return None
            if not scope.contains(url):
                self.counts["outside"] += 1
                logger.info("Skipped, outside the seed folders: %s", url)
                return None
            if not self.allowed(url):
                self.counts["robots"] += 1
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
                        self.counts["error"] += 1
                        logger.warning("Skipped, status %s: %s", response.status_code, url)
                        return None
                    if "text/html" not in response.headers.get("Content-Type", "").lower():
                        self.counts["not_html"] += 1
                        logger.info("Skipped, not HTML: %s", url)
                        return None
                    if not download(response):
                        self.counts["error"] += 1
                        logger.warning("Skipped, too big or too slow: %s", url)
                        return None
                    return url, response
            except requests.RequestException as error:
                self.counts["error"] += 1
                logger.warning("Skipped, could not load %s: %s", url, error)
                return None
        self.counts["error"] += 1
        logger.warning("Skipped, too many redirects: %s", url)
        return None


# ---------- Saving ----------

def save_page(job_id, url, depth, response, scope):
    """Save one page and its links. Return the full link URLs found on it."""
    soup = make_soup(response)
    about = find_about(soup)
    title, content, links, media = parse_page(soup, response.url)
    links = list(dict.fromkeys(scope.prefer_https(link) for link in links))

    page = db.session.query(Page).filter_by(url=url).first()
    if page is None:
        page = Page(url=url)
        db.session.add(page)
    elif not content and page.content:
        logger.warning("No text found, so the saved text stays: %s", url)
        return links
    page.title = title
    page.content = content
    page.word_count = len(content.split())
    page.description, page.summary = about["description"], about["summary"]
    page.facts, page.related = about["facts"], about["related"]
    page.depth = depth
    page.status_code = response.status_code
    page.crawled_at = utc_now()
    page.crawl_job_id = job_id
    db.session.flush()  # gives a new page its id

    # If the page was saved by an older crawl, its old links are replaced.
    db.session.query(Link).filter_by(from_page_id=page.id).delete()
    targets = dict.fromkeys(normalize_url(link, "") for link in links)
    db.session.add_all(Link(from_page_id=page.id, to_url=target) for target in targets)
    _save_media(page.id, media)
    return links


def _save_media(page_id, found):
    """Save the pictures and videos of one page. Rows that are still right keep their id."""
    old = {(row.kind, row.url): row for row in db.session.query(Media).filter_by(page_id=page_id)}
    for item in found:
        row = old.pop((item["kind"], item["url"]), None)
        if row is None:
            row = Media(page_id=page_id)
            db.session.add(row)
        for name, value in item.items():
            setattr(row, name, value)
    for row in old.values():  # no longer on the page
        db.session.delete(row)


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
        if is_practice_site(url):
            raise ValueError(f"{url} is a practice website with made-up pages, so we don't read it")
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
    """Run a job in its own thread, so the website does not freeze. Then update the index."""

    def work():
        with app.app_context():
            run_crawl(job_id)
            if db.session.get(CrawlJob, job_id).status == "done":
                rebuild_index()

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


def run_crawl(job_id, site_limits=None):
    """Run one crawl job and update its crawl_jobs row as it goes.

    site_limits is {host: most pages to save from it}, so one site cannot fill the crawl.
    """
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
        _crawl(job, site_limits or {})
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


def _crawl(job, site_limits):
    """The crawl itself: a breadth-first search, with one queue for each seed.

    The seeds of one site take turns. If they shared one queue, the first topic
    would fill the crawl and the last topics would never be reached.
    """
    # Copied out of the row, because these are read thousands of times.
    job_id, max_pages, max_depth = job.id, job.max_pages, job.max_depth
    seeds = job.seed_urls.split()
    scope = Scope(seeds)
    fetcher = PoliteFetcher(job.delay_seconds)

    queues = [deque() for _ in seeds]  # for each seed: a queue of (url, depth)
    taken = [0] * len(seeds)           # how many URLs were taken from each queue
    seen = set()     # every URL that was ever queued, so none is queued twice
    saved = set()    # every URL this job has saved
    saved_from = Counter()  # host -> how many pages this job saved from it
    redirects = {}   # old URL -> the URL it sent us to
    counts = fetcher.counts
    known = {url for (url,) in db.session.query(Page.url)}  # pages from older crawls

    def add(number, url, depth):
        key = normalize_url(url, "")
        if key not in seen and scope.contains(url):
            seen.add(key)
            queues[number].append((url, depth))

    for number, seed in enumerate(seeds):
        add(number, seed, 0)

    while len(saved) < max_pages:
        waiting = {}  # host -> the numbers of its queues that are not empty
        for number, queue in enumerate(queues):
            host = urlsplit(queue[0][0]).netloc if queue else None
            if host and saved_from[host] < site_limits.get(host, max_pages):
                waiting.setdefault(host, []).append(number)
        if not waiting:
            break
        # Visit the site that has been ready the longest. While one site rests, we read another.
        host = min(waiting, key=fetcher.ready_at)
        number = min(waiting[host], key=lambda number: taken[number])
        taken[number] += 1
        url, depth = queues[number].popleft()

        fetched = fetcher.fetch(url, scope)
        if fetched is None:
            continue
        final_url, response = fetched
        target = sent_on_to(response.content, final_url)
        if target:  # this page has no text of its own
            add(number, target, depth)
            continue
        if not is_known_language(response.content):
            counts["language"] += 1
            logger.info("Skipped, not in English or Urdu: %s", final_url)
            continue
        main_url = scope.prefer_https(main_address(response.content, final_url))
        if scope.contains(main_url):
            final_url = main_url
        page_url, asked_url = normalize_url(final_url, ""), normalize_url(url, "")
        if page_url != asked_url:
            redirects[asked_url] = page_url
        if page_url in saved:
            counts["same_page"] += 1
            continue
        seen.add(page_url)
        saved.add(page_url)
        saved_from[host] += 1

        links = save_page(job_id, page_url, depth, response, scope)
        counts["updated" if page_url in known else "new"] += 1
        if not db.session.query(Page.word_count).filter_by(url=page_url).scalar():
            counts["no_text"] += 1
        job.pages_crawled = len(saved)
        job.report = {"found": len(seen), "sites": dict(saved_from), **counts}
        # Saved after every page: progress is live, and the database is never
        # locked while we wait for the next page.
        db.session.commit()
        logger.info("Saved %s/%s (depth %s): %s", len(saved), max_pages, depth, page_url)

        # A list such as Category:Videos_of_cats is read for its videos only.
        # Its links go to galleries in many languages, which would fill the crawl.
        if depth < max_depth and not is_wiki_work_page(url):
            for link in links:
                if not is_wiki_work_page(link) and not is_search_page(link):
                    add(number, link, depth + 1)

    resolve_links(redirects)
