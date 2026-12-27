"""Inverted index (Member B)."""
import hashlib
import logging
import re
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
from app.services.topics import subject_of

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


def index_page(title, content, url=""):
    """Return ({term: term_freq}, {term: [positions]}) for one page.

    A manual is found by the name of its subject too: every page of the Minecraft book is about Minecraft.
    """
    frequencies = Counter()
    positions = defaultdict(list)

    for token, position in tokenize_with_positions(content):
        frequencies[token] += 1
        positions[token].append(position)

    last_position = max((spots[-1] for spots in positions.values()), default=0)
    title_start = last_position + TITLE_GAP
    for token, position in tokenize_with_positions(f"{title or ''} {subject_of(url)}"):
        frequencies[token] += TITLE_WEIGHT
        positions[token].append(title_start + position)

    return frequencies, positions


def content_key(content):
    """Return a short text that is equal for two pages with the same words. None for a very short page."""
    words = re.findall(r"\w+", (content or "").lower())
    return hashlib.sha1(" ".join(words).encode()).hexdigest() if len(words) >= 40 else None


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


def add_to_index(page_id, wait_seconds=5):
    """Add one new or changed page to the index, without counting all the others again.

    Return False if the index is being rebuilt right now, which takes too long to wait for.
    """
    if not _one_at_a_time.acquire(timeout=wait_seconds):
        return False
    try:
        _add_page(page_id)
        db.session.commit()
        return True
    except Exception:
        db.session.rollback()
        raise
    finally:
        _one_at_a_time.release()


def _add_page(page_id):
    # Take the page out first, in case it is already in the index.
    old_ids = [term_id for (term_id,) in db.session.query(Posting.term_id).filter_by(page_id=page_id)]
    db.session.query(Posting).filter_by(page_id=page_id).delete()
    media_ids = [media_id for (media_id,) in db.session.query(Media.id).filter_by(page_id=page_id)]
    gone = MediaPosting.media_id.notin_(db.session.query(Media.id))  # pictures that are no longer on the page
    db.session.query(MediaPosting).filter(MediaPosting.media_id.in_(media_ids) | gone).delete()
    for start in range(0, len(old_ids), 500):
        part = Term.id.in_(old_ids[start:start + 500])
        db.session.query(Term).filter(part).update({Term.doc_freq: Term.doc_freq - 1}, synchronize_session=False)

    page = db.session.get(Page, page_id)
    frequencies, positions = index_page(page.title, page.content, page.url)
    page.content_key = content_key(page.content)
    words = list(frequencies)
    term_ids = {}
    for start in range(0, len(words), 500):  # SQLite does not like very long questions
        known = db.session.query(Term.term, Term.id).filter(Term.term.in_(words[start:start + 500]))
        term_ids.update((term, term_id) for term, term_id in known)
    known_ids = list(term_ids.values())
    for start in range(0, len(known_ids), 500):
        part = Term.id.in_(known_ids[start:start + 500])
        db.session.query(Term).filter(part).update({Term.doc_freq: Term.doc_freq + 1}, synchronize_session=False)

    new_ids = count((db.session.query(db.func.max(Term.id)).scalar() or 0) + 1)
    new_rows = [{"id": next(new_ids), "term": word, "doc_freq": 1} for word in words if word not in term_ids]
    term_ids.update((row["term"], row["id"]) for row in new_rows)
    db.session.bulk_insert_mappings(Term, new_rows)
    db.session.bulk_insert_mappings(Posting, [
        {"term_id": term_ids[word], "page_id": page_id, "term_freq": times, "positions": positions[word]}
        for word, times in frequencies.items()
    ])
    media_posting_rows, media_count_rows = build_media_rows(page_id)
    db.session.bulk_insert_mappings(MediaPosting, media_posting_rows)
    db.session.bulk_update_mappings(Media, media_count_rows)
    page.word_count = sum(frequencies.values())
    # The real PageRank comes with the next full re-index. Until then the page counts as an average one.
    page.pagerank = page.pagerank or 1 / db.session.query(db.func.count(Page.id)).scalar()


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
    for page_id, title, content, url in db.session.query(Page.id, Page.title, Page.content, Page.url):
        frequencies, positions = index_page(title, content, url)
        page_rows.append({"id": page_id, "word_count": sum(frequencies.values()), "content_key": content_key(content)})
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
