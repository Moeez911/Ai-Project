"""Inverted index (Member B)."""
import logging
import sys
import threading
import time
from array import array
from collections import Counter, defaultdict
from itertools import count

from sqlalchemy import MetaData, text

from app.models import Media, MediaPosting, Page, Posting, Term, db
from app.services.media_search import build_media_rows
from app.services.pagerank import compute_pagerank
from app.services.text_processing import tokenize_with_positions

logger = logging.getLogger(__name__)

# If two people click Re-index, the second one waits for the first.
_one_at_a_time = threading.Lock()

# A word in the title counts this many times, so title matches rank higher.
TITLE_WEIGHT = 2
# Empty space between content and title positions, so that a phrase can never
# match half in the content and half in the title.
TITLE_GAP = 1000
# Save this many rows at a time. More rows need more memory.
BATCH_SIZE = 20_000


def index_page(title, content):
    """Return ({term: term_freq}, {term: [positions]}) for one page."""
    frequencies = Counter()
    positions = defaultdict(list)

    for token, position in tokenize_with_positions(content):
        frequencies[token] += 1
        positions[token].append(position)

    last_position = max((spots[-1] for spots in positions.values()), default=0)
    title_start = last_position + TITLE_GAP
    for token, position in tokenize_with_positions(title):
        frequencies[token] += TITLE_WEIGHT
        positions[token].append(title_start + position)

    return frequencies, positions


def rebuild_index():
    """Rebuild the index and return the pages, terms and postings counts."""
    with _one_at_a_time:
        # Python runs one thread at a time. Let the others have a turn 50 times more
        # often than normal, so the website stays quick while we count words.
        normal = sys.getswitchinterval()
        sys.setswitchinterval(normal / 50)
        try:
            return _rebuild()
        finally:
            sys.setswitchinterval(normal)


def _make_new_tables():
    """Make empty tables terms_new, postings_new and media_postings_new. Return {old name: new table}."""
    copies = MetaData()
    for table in db.metadata.tables.values():
        table.to_metadata(copies)  # all of them, because the tables point to each other
    stamp = time.time_ns()  # two indexes in SQLite can never have the same name
    new_tables = {}
    for model in (Term, Posting, MediaPosting):
        name = model.__tablename__
        table = db.metadata.tables[name].to_metadata(copies, name=f"{name}_new")
        for index in table.indexes:
            index.name = f"{index.name}_{stamp}"
        table.drop(db.session.connection(), checkfirst=True)  # left over if the computer was switched off
        table.create(db.session.connection())
        new_tables[name] = table
    db.session.commit()
    return new_tables


def _fill(table, rows, to_dict=None):
    """Save the rows in small parts, so other writers, such as a login, can go in between."""
    for start in range(0, len(rows), BATCH_SIZE):
        part = rows[start:start + BATCH_SIZE]
        db.session.execute(table.insert(), [to_dict(row) for row in part] if to_dict else part)
        db.session.commit()


def _posting_to_dict(row):
    term_id, page_id, term_freq, spots = row
    return {"term_id": term_id, "page_id": page_id, "term_freq": term_freq, "positions": spots.tolist()}


def _rebuild():
    started = time.perf_counter()

    # 1. Build everything in memory first, because that is fast.
    # A word keeps its number, so a search that runs during the swap stays right.
    term_ids = dict(db.session.query(Term.term, Term.id).all())
    new_ids = count(max(term_ids.values(), default=0) + 1)
    doc_freq = Counter()
    posting_rows = []
    page_rows = []
    for page_id, title, content in db.session.query(Page.id, Page.title, Page.content):
        frequencies, positions = index_page(title, content)
        page_rows.append({"id": page_id, "word_count": sum(frequencies.values())})
        for term, term_freq in frequencies.items():
            if term not in term_ids:
                term_ids[term] = next(new_ids)
            term_id = term_ids[term]
            doc_freq[term] += 1
            # An array needs far less memory than a list, and there are over a million rows.
            posting_rows.append((term_id, page_id, term_freq, array("I", positions[term])))
    term_rows = [
        {"id": term_ids[term], "term": term, "doc_freq": pages}
        for term, pages in doc_freq.items()
    ]

    media_posting_rows, media_count_rows = build_media_rows()

    # 2. Write the new index into new tables, next to the old ones. This is the
    #    slow part, and people keep searching in the old index.
    tables = _make_new_tables()
    _fill(tables["terms"], term_rows)
    _fill(tables["postings"], posting_rows, _posting_to_dict)
    _fill(tables["media_postings"], media_posting_rows)

    # 3. Swap the old tables for the new ones. This takes a moment. If anything
    #    fails, rollback keeps the old index working.
    try:
        db.session.execute(text("BEGIN IMMEDIATE"))
        for name in tables:
            db.session.execute(text(f"DROP TABLE {name}"))
            db.session.execute(text(f"ALTER TABLE {name}_new RENAME TO {name}"))
        db.session.bulk_update_mappings(Page, page_rows)
        db.session.bulk_update_mappings(Media, media_count_rows)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    # 4. Refresh PageRank (Member A's part).
    compute_pagerank()

    counts = {
        "pages": len(page_rows),
        "terms": len(term_rows),
        "postings": len(posting_rows),
        "media": len(media_count_rows),
    }
    logger.info("Index rebuilt in %.2f s: %s", time.perf_counter() - started, counts)
    return counts
