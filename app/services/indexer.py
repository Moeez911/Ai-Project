"""Inverted index (Member B)."""
import logging
import time
from array import array
from collections import Counter, defaultdict

from app.models import Media, MediaPosting, Page, Posting, Term, db
from app.services.media_search import build_media_rows
from app.services.pagerank import compute_pagerank
from app.services.text_processing import tokenize_with_positions

logger = logging.getLogger(__name__)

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
    started = time.perf_counter()

    # 1. Build everything in memory first, because that is fast.
    term_ids = {}
    doc_freq = Counter()
    posting_rows = []
    page_rows = []
    for page_id, title, content in db.session.query(Page.id, Page.title, Page.content):
        frequencies, positions = index_page(title, content)
        page_rows.append({"id": page_id, "word_count": sum(frequencies.values())})
        for term, term_freq in frequencies.items():
            term_id = term_ids.setdefault(term, len(term_ids) + 1)
            doc_freq[term] += 1
            # An array needs far less memory than a list, and there are over a million rows.
            posting_rows.append((term_id, page_id, term_freq, array("I", positions[term])))
    term_rows = [
        {"id": term_id, "term": term, "doc_freq": doc_freq[term]}
        for term, term_id in term_ids.items()
    ]

    media_posting_rows, media_count_rows = build_media_rows()

    # 2. Swap the old index for the new one in a single commit. If anything
    #    fails, rollback keeps the old index working.
    try:
        db.session.query(Posting).delete()
        db.session.query(Term).delete()
        db.session.query(MediaPosting).delete()
        db.session.bulk_insert_mappings(Term, term_rows)
        for start in range(0, len(posting_rows), BATCH_SIZE):
            db.session.bulk_insert_mappings(Posting, [
                {"term_id": term_id, "page_id": page_id, "term_freq": term_freq, "positions": spots.tolist()}
                for term_id, page_id, term_freq, spots in posting_rows[start:start + BATCH_SIZE]
            ])
        db.session.bulk_insert_mappings(MediaPosting, media_posting_rows)
        db.session.bulk_update_mappings(Page, page_rows)
        db.session.bulk_update_mappings(Media, media_count_rows)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    # 3. Refresh PageRank (Member A's part).
    compute_pagerank()

    counts = {
        "pages": len(page_rows),
        "terms": len(term_rows),
        "postings": len(posting_rows),
        "media": len(media_count_rows),
    }
    logger.info("Index rebuilt in %.2f s: %s", time.perf_counter() - started, counts)
    return counts
