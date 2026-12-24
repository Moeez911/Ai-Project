"""Crawl real websites, then build the search index:  python scripts/crawl.py

With no options it does the full crawl for the demo, which takes a bit more than an
hour. For a quick try:  python scripts/crawl.py --pages 20
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.models import CrawlJob, db  # noqa: E402
from app.services.crawler import create_job, run_crawl  # noqa: E402
from app.services.famous_sites import add_famous_sites  # noqa: E402
from app.services.indexer import rebuild_index  # noqa: E402

# Topics to start from on Simple English Wikipedia: short articles about everything.
# The topics take turns, so each one brings in about the same number of pages.
WIKI_TOPICS = """
    Pakistan Lahore Karachi Islamabad India China Japan United_States New_York_City London Paris
    Africa Europe Islam Religion History World_War_II Ancient_Egypt
    Cricket Association_football Basketball Tennis Olympic_Games Lionel_Messi Cristiano_Ronaldo Babar_Azam
    Movie Bollywood Shah_Rukh_Khan Marvel_Cinematic_Universe Harry_Potter Television Music Taylor_Swift Michael_Jackson Anime Video_game Minecraft
    Science Physics Chemistry Biology Mathematics Medicine Human_body Disease Albert_Einstein
    Solar_System Mars Moon Black_hole NASA SpaceX Earth Volcano Climate_change Weather
    Animal Cat Dog Bird Lion Dinosaur Shark Plant Food Pizza Rice
    Computer Internet Artificial_intelligence JavaScript Robot Smartphone Google Apple_Inc. Programming_language
    Car Aircraft Train Money Business Elon_Musk Imran_Khan
""".split()

# Lists of free videos on Wikimedia Commons.
VIDEO_TOPICS = """
    cats dogs horses fish Panthera_leo Elephantidae Aves animals butterflies nature rivers waterfalls oceans forests mountains
    rain lightning weather earthquakes volcanoes the_Moon Mars rockets rocket_launches
    association_football cricket basketball tennis swimming gymnastics sports dance music festivals fireworks
    automobiles trains aircraft airplanes bicycles robots robotics computers
    science physics chemistry biology mathematics food cooking plants cities history World_War_II
""".split()

# Travel guides on Wikivoyage.
TRAVEL_PLACES = """
    Pakistan Lahore Islamabad Karachi Hunza Istanbul Dubai Mecca London Paris Rome New_York_City Tokyo
""".split()

DEFAULT_SEEDS = [
    *(f"https://simple.wikipedia.org/wiki/{topic}" for topic in WIKI_TOPICS),
    *(f"https://commons.wikimedia.org/wiki/Category:Videos_of_{topic}" for topic in VIDEO_TOPICS),
    *(f"https://en.wikivoyage.org/wiki/{place}" for place in TRAVEL_PLACES),
    "https://www.nasa.gov/",
    "https://science.nasa.gov/",
    "https://theconversation.com/global",
    "https://globalvoices.org/",
    "https://www.nps.gov/index.htm",
    "https://www.usgs.gov/",
    "https://medlineplus.gov/",
    "https://developer.mozilla.org/en-US/docs/Learn_web_development",
    "https://docs.python.org/3/",
    "https://nodejs.org/api/",
    "https://nodejs.org/learn/",
]

# The most pages to take from each site. Wikipedia has no limit, so it gets the rest.
SITE_LIMITS = {
    "en.wikivoyage.org": 200,
    "medlineplus.gov": 200,
    "developer.mozilla.org": 150,
    "docs.python.org": 200,
    "www.nasa.gov": 150,
    "science.nasa.gov": 100,
    "theconversation.com": 150,
    "www.nps.gov": 80,
    "www.usgs.gov": 80,
    "nodejs.org": 80,
    "globalvoices.org": 40,  # its robots.txt asks for 10 seconds between pages
}


def main():
    parser = argparse.ArgumentParser(description="Crawl websites and build the search index.")
    parser.add_argument("seeds", nargs="*", default=DEFAULT_SEEDS, help="where to start")
    parser.add_argument("--pages", type=int, default=3500, help="stop after this many pages")
    parser.add_argument("--depth", type=int, default=12, help="how many clicks away from the start")
    parser.add_argument("--delay", type=float, help="seconds between requests to one site")
    options = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with create_app().app_context():
        try:
            job_id = create_job("\n".join(options.seeds), options.pages, options.depth, options.delay)
        except ValueError as error:
            parser.error(str(error))
        run_crawl(job_id, SITE_LIMITS)
        job = db.session.get(CrawlJob, job_id)
        print(f"\nCrawl {job.status}: {job.pages_crawled} pages saved")
        if job.status == "failed":
            sys.exit(job.error)
        print("Famous websites added:", add_famous_sites())
        print("Index built:", rebuild_index())


if __name__ == "__main__":
    main()
