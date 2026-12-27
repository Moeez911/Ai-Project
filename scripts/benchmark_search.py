"""Measure how fast a search is, and where the time goes:  python scripts/benchmark_search.py

It makes its own test database with 3,000 made-up pages in a temporary folder, always the same
ones, so two runs can be compared. Your real database is not touched. To measure a copy of a
real one instead:  python scripts/benchmark_search.py --database copy-of-search.db

"Old question" is how the pages were read before December 2026. It is timed on the same data.
"""
import argparse
import os
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PAGES = 3000
WORDS_ON_A_PAGE = 600
WORDS = 20_000          # how many different words there are
QUERIES = ["wa", "wb wc", "how to make wd in we", "wab", "wbc wde", "wabc", "\"wa wb\"", "wzz wyy"]


def word(number):
    """Return a made-up word: wa, wb ... wz, waa. Low numbers are common words, like in a real language."""
    letters = ""
    while True:
        letters = chr(97 + number % 26) + letters
        number = number // 26 - 1
        if number < 0:
            return "w" + letters


def fill(db, Page):
    dice = random.Random(9)
    # Word number n is used 1/n as often as the first one (Zipf's law).
    weights = [1 / (number + 1) for number in range(WORDS)]
    words = [word(number) for number in range(WORDS)]
    for number in range(1, PAGES + 1):
        db.session.add(Page(
            url=f"https://site{number % 40}.example/{number}",
            title=" ".join(dice.choices(words, weights, k=4)),
            content=" ".join(dice.choices(words, weights, k=WORDS_ON_A_PAGE)),
            pagerank=dice.random() / PAGES,
        ))
    db.session.commit()


def middle(function, times):
    """Run it a few times and return the middle time in milliseconds."""
    took = []
    for _ in range(times):
        started = time.perf_counter()
        function()
        took.append((time.perf_counter() - started) * 1000)
    return statistics.median(took)


def old_question(db, Page, Posting, term_ids):
    return (
        db.session.query(Page.id, Page.word_count, Page.pagerank, Page.title, Page.url)
        .outerjoin(Posting, Posting.page_id == Page.id)
        .filter(Posting.term_id.in_(term_ids) | (Page.id == None))  # noqa: E711
        .distinct()
    )


def show_plan(db, name, query):
    sql = str(query.statement.compile(db.engine, compile_kwargs={"literal_binds": True}))
    print(f"\n{name}:")
    for row in db.session.execute(text("EXPLAIN QUERY PLAN " + sql)):
        print("   ", row[3])


def main():
    parser = argparse.ArgumentParser(description="Measure the speed of the search.")
    parser.add_argument("--database", help="a copy of a real database")
    parser.add_argument("--times", type=int, default=5, help="how often each search is repeated")
    parser.add_argument("queries", nargs="*", help="what to search for")
    options = parser.parse_args()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(options.database).resolve() if options.database else Path(folder) / "benchmark.db"
        if options.database and not path.is_file():
            parser.error(f"There is no file {path}")
        os.environ["DATABASE_URL"] = f"sqlite:///{path.as_posix()}"

        from app import create_app
        from app.models import Page, Posting, db
        from app.services import search_service as service
        from app.services.indexer import rebuild_index

        app = create_app({"TESTING": True})  # no log lines between the numbers
        with app.app_context():
            if not options.database:
                print(f"Making {PAGES} pages...")
                fill(db, Page)
                rebuild_index()
            measure(app, db, Page, Posting, service, options.queries or QUERIES, options.times)
            db.session.remove()
            db.engine.dispose()  # Windows can't delete a file that is still open


def measure(app, db, Page, Posting, service, queries, times):
    client = app.test_client()
    print(f"\n{db.session.query(Page).count()} pages. Milliseconds, the middle of {times} runs.\n")
    print(f"{'search':<26}{'candidates':>11}{'old question':>14}{'new question':>14}{'scoring':>9}{'service':>9}{'API':>8}")
    rows, last = [], None
    for query in queries:
        found = service._Found(query)
        term_ids = service._load_term_ids(found.terms)
        counts = service._load_postings(term_ids)
        candidates = set().union(*counts.values()) if counts else set()
        if not candidates:
            print(f"{query[:25]:<26}{0:>11}   (these words are on no page)")
            continue
        ids = list(term_ids.values())
        old = old_question(db, Page, Posting, ids)
        assert {row[0] for row in old} == {row[0] for row in service._load_pages(candidates)}, "the pages differ"
        new_time = middle(lambda: service._load_pages(candidates), times)

        def score():
            fresh = service._Found(query)
            fresh.counts = counts
            service._score(fresh, set(candidates), service._add_synonyms(fresh), term_ids)

        row = [
            len(candidates),
            middle(old.all, times),
            new_time,
            max(middle(score, times) - new_time, 0),
            middle(lambda: service.search(query), times),
            middle(lambda: client.get("/api/search", query_string={"q": query}), times),
        ]
        rows.append(row)
        last = (candidates, old)
        print(f"{query[:25]:<26}{row[0]:>11}{row[1]:>14.1f}{row[2]:>14.1f}{row[3]:>9.1f}{row[4]:>9.1f}{row[5]:>8.1f}")
    if not rows:
        return
    means = [statistics.mean(column) for column in zip(*rows)]
    print(f"{'average':<26}{means[0]:>11.0f}{means[1]:>14.1f}{means[2]:>14.1f}{means[3]:>9.1f}{means[4]:>9.1f}{means[5]:>8.1f}")
    print("\nBoth questions found the same pages for every search.")
    candidates, old = last
    show_plan(db, "Old question", old)
    show_plan(db, "New question", db.session.query(Page.id, Page.title).filter(Page.id.in_(sorted(candidates)[:3])))


if __name__ == "__main__":
    main()
