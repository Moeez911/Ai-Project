"""Fill the database with 2 users and 30 sample pages:  python scripts/seed.py

It is safe to run twice: whatever already exists is skipped.
Use --users-only before a real crawl, so the sample pages don't show up in searches.
"""
import sys
from pathlib import Path

from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.models import Link, Page, User, db, utc_now  # noqa: E402
from app.services.crawler import resolve_links  # noqa: E402
from app.services.indexer import rebuild_index  # noqa: E402

USERS = [("admin", "admin123", "admin"), ("demo", "demo123", "user")]

SITE = "https://sample.example/"  # a made-up site: .example addresses never open

# name: (title, text, names of the pages it links to)
PAGES = {
    "home": ("Sample Library", "Welcome to the sample library. Read about programming, science, food, sport and cities.", "python java space pizza football new-york databases"),
    "python": ("Learn Python", "Python is a friendly programming language. Beginners learn Python quickly because the code is easy to read.", "home python-lists python-functions flask machine-learning"),
    "python-lists": ("Python lists", "A list in Python keeps many items in order. Lists can grow, shrink and be sorted.", "python python-dictionaries"),
    "python-dictionaries": ("Python dictionaries", "A dictionary in Python joins a key to a value, so finding things is very fast.", "python python-lists inverted-index"),
    "python-functions": ("Python functions", "A function is a named piece of code. Write it once and run it many times.", "python testing"),
    "java": ("Java basics", "Java is a programming language used for Android apps and large company systems.", "home python testing"),
    "javascript": ("JavaScript basics", "JavaScript runs inside the web browser and makes pages move and react.", "html python"),
    "html": ("HTML pages", "HTML describes the parts of a web page: headings, paragraphs, links and pictures.", "javascript web-crawlers"),
    "flask": ("Build a website with Flask", "Flask is a small Python framework for building websites. A route joins an address to a function.", "python html databases"),
    "testing": ("Testing your code", "A test runs your code and checks the answer. Good tests find bugs before your users do.", "python python-functions"),
    "databases": ("What is a database?", "A database stores information in tables. SQL is the language used to ask it questions.", "home sqlite flask"),
    "sqlite": ("SQLite", "SQLite keeps a whole database in one file, which makes it perfect for small projects.", "databases python"),
    "search-engines": ("How search engines work", "A search engine crawls pages, builds an index and ranks the results.", "web-crawlers inverted-index pagerank home"),
    "web-crawlers": ("Web crawlers", "A web crawler visits a page, saves it and follows its links. Polite crawlers obey robots.txt.", "search-engines html"),
    "inverted-index": ("The inverted index", "An inverted index lists every word and the pages that contain it, like the back of a book.", "search-engines"),
    "pagerank": ("PageRank", "PageRank gives a high score to pages that many important pages link to.", "search-engines web-crawlers"),
    "machine-learning": ("Machine learning", "Machine learning teaches computers from examples. Python is the most popular language for it.", "python robots"),
    "robots": ("Robots", "Robots build cars, clean floors and explore other planets.", "machine-learning mars"),
    "space": ("Exploring space", "Rockets carry astronauts and telescopes into space to study planets and stars.", "home mars moon"),
    "mars": ("The planet Mars", "Mars is a cold red planet. Robots drive across it looking for signs of old water.", "space robots"),
    "moon": ("The Moon", "The Moon travels around the Earth and causes the tides. People first walked on it in 1969.", "space"),
    "pizza": ("How to make pizza", "Pizza needs dough, tomato sauce and cheese. Bake it in a very hot oven.", "home bread new-york"),
    "bread": ("Baking bread", "Bread is flour, water, salt and yeast. Let the dough rest before baking.", "pizza"),
    "football": ("Football rules", "Football is played by two teams of eleven. The team that scores more goals wins.", "home running"),
    "running": ("Running for beginners", "Start running slowly and rest between runs. Good running shoes protect your feet.", "football"),
    "cricket": ("Cricket basics", "Cricket is played with a bat and a ball. Batters score runs while bowlers try to get them out.", "football running"),
    "new-york": ("New York", "New York is a big city in America, famous for tall buildings, yellow taxis and pizza.", "home pizza london"),
    "london": ("London", "London is the capital of England. The river Thames runs through the city.", "new-york york"),
    "york": ("York", "York is an old city in England with high stone walls and a new railway museum.", "london"),
    "lahore": ("Lahore", "Lahore is a city in Pakistan, famous for its old fort, its gardens and its food.", "london cricket"),
}


def add_users():
    """Add the two demo users. Return how many were new."""
    added = 0
    for username, password, role in USERS:
        if not db.session.query(User).filter_by(username=username).first():
            db.session.add(User(username=username, password_hash=generate_password_hash(password), role=role))
            added += 1
    db.session.commit()
    return added


def add_pages():
    """Add the sample pages and their links. Return how many pages were new."""
    added = 0
    for name, (title, content, link_names) in PAGES.items():
        if db.session.query(Page).filter_by(url=SITE + name).first():
            continue
        page = Page(
            url=SITE + name,
            title=title,
            content=content,
            word_count=len(content.split()),
            status_code=200,
            crawled_at=utc_now(),
        )
        db.session.add(page)
        db.session.flush()  # gives the page its id
        db.session.add_all(Link(from_page_id=page.id, to_url=SITE + link) for link in link_names.split())
        added += 1
    db.session.commit()
    resolve_links()
    return added


def main():
    with create_app().app_context():
        print("New users:", add_users())
        if "--users-only" not in sys.argv[1:]:
            print("New sample pages:", add_pages())
            print("Index built:", rebuild_index())


if __name__ == "__main__":
    main()
