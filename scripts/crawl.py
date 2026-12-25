"""Crawl real websites, then build the search index:  python scripts/crawl.py

With no options it does the full crawl for the demo, which takes a bit more than an
hour. For a quick try:  python scripts/crawl.py --pages 20
The topics and websites are listed in app/services/crawl_plan.py.
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.services.crawl_plan import FULL_DEPTH, FULL_PAGES, full_crawl  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Crawl websites and build the search index.")
    parser.add_argument("seeds", nargs="*", help="where to start (default: the list in crawl_plan.py)")
    parser.add_argument("--pages", type=int, default=FULL_PAGES, help="stop after this many pages")
    parser.add_argument("--depth", type=int, default=FULL_DEPTH, help="how many clicks away from the start")
    parser.add_argument("--delay", type=float, help="seconds between requests to one site")
    options = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with create_app().app_context():
        try:
            job, counts = full_crawl(options.seeds or None, options.pages, options.depth, options.delay)
        except ValueError as error:
            parser.error(str(error))
        print(f"\nCrawl {job.status}: {job.pages_crawled} pages saved")
        if job.status == "failed":
            sys.exit(job.error)
        print("Index built:", counts)


if __name__ == "__main__":
    main()
