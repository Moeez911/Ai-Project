"""Crawl real websites, then build the search index:  python scripts/crawl.py

With no options it does the full crawl for the demo, which takes about 20
minutes. For a quick try:  python scripts/crawl.py --pages 20
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.models import CrawlJob, db  # noqa: E402
from app.services.crawler import create_job, run_crawl  # noqa: E402
from app.services.indexer import rebuild_index  # noqa: E402

DEFAULT_SEEDS = [
    "https://books.toscrape.com/",
    "https://quotes.toscrape.com/",
    "https://docs.python.org/3/",
    "https://nodejs.org/api/",
    "https://nodejs.org/learn/",
]


def main():
    parser = argparse.ArgumentParser(description="Crawl websites and build the search index.")
    parser.add_argument("seeds", nargs="*", default=DEFAULT_SEEDS, help="where to start")
    parser.add_argument("--pages", type=int, default=2500, help="stop after this many pages")
    parser.add_argument("--depth", type=int, default=12, help="how many clicks away from the start")
    parser.add_argument("--delay", type=float, help="seconds between requests to one site")
    options = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with create_app().app_context():
        try:
            job_id = create_job("\n".join(options.seeds), options.pages, options.depth, options.delay)
        except ValueError as error:
            parser.error(str(error))
        run_crawl(job_id)
        job = db.session.get(CrawlJob, job_id)
        print(f"\nCrawl {job.status}: {job.pages_crawled} pages saved")
        if job.status == "failed":
            sys.exit(job.error)
        print("Index built:", rebuild_index())


if __name__ == "__main__":
    main()
