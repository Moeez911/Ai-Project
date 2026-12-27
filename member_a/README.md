# Member A: Crawler, database and PageRank

This folder is yours. It holds your guide, and you can keep notes and viva practice here.

**Your code goes in `app/`, not in this folder.** The website only runs code from there, and the project brief gives marks for separate routes, services, models and utilities folders.

## Your files

- [`app/models/`](../app/models/): one file per table
- [`app/services/crawler.py`](../app/services/crawler.py)
- [`app/services/pagerank.py`](../app/services/pagerank.py)
- [`app/services/stats_service.py`](../app/services/stats_service.py)
- [`scripts/seed.py`](../scripts/seed.py) and [`scripts/crawl.py`](../scripts/crawl.py)
- [`HOW_IT_WORKS.md`](HOW_IT_WORKS.md): every file explained simply, plus viva questions
- [`tests/`](../tests/): `test_crawler.py`, `test_pagerank.py`

## Start here

1. Join and set up: [CONTRIBUTING.md](../CONTRIBUTING.md).
2. Read the [function list and database tables](../TEAM_GUIDE.md#shared-setup-days-1-to-2-all-three-together) that all three members share.
3. Build the first item below. When it works, run `python save_work.py` and name your branch `a/models`.

## Your guide

A’s job is to get 2,000+ real pages and their links into the database politely, and to compute PageRank over that link graph. Everything B and C build depends on this data, so A delivers sample data first and the real crawl second.

### What A builds

1. **Models** (`app/models/`): the 7 tables from the schema, with relationships and the indexes listed above.
2. **Seed script** (`scripts/seed.py`): creates `admin / admin123` and `demo / demo123` (hashed with C’s helper), plus about 30 sample pages with links, so B and C can work from Day 3 without a real crawl. Safe to run twice (skip rows that already exist).
3. **Crawler** (`services/crawler.py`).
4. **PageRank** (`services/pagerank.py`).
5. **Stats service** (`services/stats_service.py`) and the back end of the admin page: start crawl, view job progress, view stats.

### How to build the crawler

1. Use a **BFS queue** of `(url, depth)` pairs, started from the seed URLs, and a `seen` set so no URL is fetched twice.
2. **Normalize every URL** before using it: `urljoin(base, href)`, drop the `#fragment`, lowercase the host, strip a trailing slash. Skip `mailto:`, `javascript:`, images, PDFs and other non-HTML links.
3. **robots.txt**: keep one `urllib.robotparser.RobotFileParser` per domain in a dict. Call `rp.can_fetch(USER_AGENT, url)` before every request, and skip the URL if it returns False. Use `rp.crawl_delay(USER_AGENT)` when the site sets one.
4. **Politeness delay**: store the last request time per domain and `time.sleep()` until at least `delay_seconds` (default 1.0, from `.env`) has passed for that domain. Rotating between several domains keeps the crawl fast while staying polite to each one.
5. **Depth limit**: don’t enqueue links found on a page whose depth already equals `max_depth`.
6. **Fetch** with `requests.get(url, timeout=10, headers={"User-Agent": USER_AGENT})`. Keep only status 200 with `Content-Type` containing `text/html`. Wrap each fetch in `try/except requests.RequestException`, log the error and move on, so one bad page never stops the crawl.
7. **Parse** with BeautifulSoup: take the `<title>`, remove `script`, `style`, `nav` and `footer` tags, then `get_text(" ", strip=True)` for the content. Collect every `<a href>` for the links table.
8. **Save** the page and its links, then update `crawl_jobs.pages_crawled` every 10 pages and commit, so the admin page can show live progress. Set `status` to `done` or `failed` at the end.
9. After the crawl, fill `links.to_page_id` for every link whose `to_url` matches a crawled page.

Good seed sites when we started (the robot refuses the first two now, see `practice_sites.py`): `books.toscrape.com` and `quotes.toscrape.com` (built for practice scraping, about 1,000+ pages together) plus `docs.python.org/3/`. In our real crawl these gave 1,912 pages, so `nodejs.org/api/` and `nodejs.org/learn/` were added. Check each site’s robots.txt first. At a 1 second delay across three domains, 2,000 pages takes roughly 15 to 20 minutes, so run the full crawl once, early (Day 6 or 7), and keep the `.db` file locally (never commit it).

### How to compute PageRank

Use the iterative power method over pages that have a `to_page_id`:

```math
PR(p) = \frac{1-d}{N} + d \sum_{q \to p} \frac{PR(q)}{L(q)}
```

`d` = 0.85 (damping), `N` = number of pages, `L(q)` = number of outgoing links from page q. Start every page at 1/N. Pages with no outgoing links (dangling pages) share their rank equally with all pages. Repeat until the total change between rounds is below `tol` or `max_iter` is reached, then save each score to `pages.pagerank`. The scores should add up to 1, which is a good test.

### A’s tests (3)

- [x] URL normalizer removes fragments and resolves relative links
- [x] Crawler skips a URL that robots.txt disallows (use a `RobotFileParser` fed with fake robots.txt lines, no network)
- [x] PageRank on a 4-page hand-made graph sums to 1 and ranks the most-linked page highest

### What A must be able to explain in the viva

Why BFS and not DFS for a depth limit, how robots.txt is checked, what happens on a timeout or 404, what the damping factor means, and how dangling pages are handled.
