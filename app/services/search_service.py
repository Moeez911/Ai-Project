"""Search (Member B)."""
import time
from collections import defaultdict

from app.config import Config
from app.models import Page, Posting, Term, db
from app.services import ranking, spelling
from app.services.media_search import first_images
from app.services.query_parser import can_relax, parse_query
from app.services.text_processing import tokenize

SNIPPET_WORDS = 30
SNIPPET_WORDS_BEFORE = 10


def search(query, page=1, per_page=10):
    """Return a dict with results, total, suggestion, partial and took_ms."""
    started = time.perf_counter()
    page, per_page = max(page, 1), max(per_page, 1)

    groups = parse_query(query)
    # dict.fromkeys removes repeated words but keeps their order.
    terms = list(dict.fromkeys(term for group in groups for term in group.all_terms()))

    term_ids = _load_term_ids(terms)
    postings = _load_postings(term_ids)
    matches = _find_matches(groups, postings, term_ids)
    partial = False
    if not matches and can_relax(query, groups):
        # No page has every word, so show the pages that have the most of them.
        matches = ranking.closest_matches(postings, len(terms))
        partial = bool(matches)
    scores = _score(matches, postings, term_ids)

    # Best score first. Equal scores are ordered by page id, so pages never swap places.
    ranked = sorted(scores, key=lambda page_id: (-scores[page_id], page_id))
    start = (page - 1) * per_page
    results = _build_results(ranked[start:start + per_page], scores, set(terms))

    suggestion = None
    if terms and (not matches or partial or len(term_ids) < len(terms)):
        suggestion = spelling.suggest(query)

    return {
        "results": results,
        "total": len(ranked),
        "suggestion": suggestion,
        "partial": partial,
        "took_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def _load_term_ids(terms):
    """Return {term: id} for the query words that are in the index."""
    rows = db.session.query(Term.term, Term.id).filter(Term.term.in_(terms))
    return {term: term_id for term, term_id in rows}


def _load_postings(term_ids):
    """Return {term: {page_id: term_freq}} for the query words."""
    names = {term_id: term for term, term_id in term_ids.items()}
    postings = defaultdict(dict)
    rows = db.session.query(Posting.term_id, Posting.page_id, Posting.term_freq).filter(
        Posting.term_id.in_(names)
    )
    for term_id, page_id, term_freq in rows:
        postings[names[term_id]][page_id] = term_freq
    return postings


def _load_positions(term_id):
    """Return {page_id: set of positions} for one word."""
    rows = db.session.query(Posting.page_id, Posting.positions).filter_by(term_id=term_id)
    return {page_id: set(positions) for page_id, positions in rows}


def _find_matches(groups, postings, term_ids):
    """Return the ids of the pages that match the query."""
    matches = set()
    for group in groups:
        # AND: keep only the pages that are in every word's set.
        page_sets = [set(postings.get(term, {})) for term in group.all_terms()]
        pages = set.intersection(*page_sets)
        for phrase in group.phrases:
            if pages:
                pages = _pages_with_phrase(phrase, pages, term_ids)
        # OR: add this group's pages to the pages from the other groups.
        matches |= pages
    return matches


def _pages_with_phrase(phrase, pages, term_ids):
    """Keep the pages where the phrase's words sit next to each other, in order."""
    positions = {term: _load_positions(term_ids[term]) for term, _ in phrase}
    first_term = phrase[0][0]
    return {
        page_id
        for page_id in pages
        if any(
            all(start + offset in positions[term][page_id] for term, offset in phrase)
            for start in positions[first_term][page_id]
        )
    }


def _score(matches, postings, term_ids):
    """Return {page_id: final score} for the matching pages."""
    if not matches:
        return {}

    total_pages, average_length = (
        db.session.query(db.func.count(Page.id), db.func.avg(Page.word_count))
        .filter(Page.word_count > 0)
        .one()
    )
    # Only read pages that contain a query word, never the whole table.
    rows = (
        db.session.query(Page.id, Page.word_count, Page.pagerank, Page.title, Page.url)
        .join(Posting, Posting.page_id == Page.id)
        .filter(Posting.term_id.in_(term_ids.values()))
        .distinct()
    )
    wanted = set(term_ids)
    lengths, pagerank, titles, urls = {}, {}, {}, {}
    for page_id, word_count, page_score, title, url in rows:
        if page_id in matches:
            lengths[page_id] = word_count
            pagerank[page_id] = page_score or 0.0
            titles[page_id] = ranking.title_share(wanted, tokenize(title))
            urls[page_id] = url

    bm25 = ranking.bm25_scores(postings, lengths, total_pages, average_length)
    scores = ranking.blend(bm25, pagerank, Config.BM25_WEIGHT)
    scores = ranking.add_title_bonus(scores, titles)
    return ranking.hold_back_practice_sites(scores, urls)


def _build_results(page_ids, scores, terms):
    """Return the result dicts for one page of results, in ranked order."""
    pages = {page.id: page for page in db.session.query(Page).filter(Page.id.in_(page_ids))}
    thumbnails = first_images(page_ids)
    return [
        {
            "page_id": page_id,
            "url": pages[page_id].url,
            "title": pages[page_id].title or pages[page_id].url,
            "score": round(scores[page_id], 4),
            "thumbnail": thumbnails.get(page_id),
            "snippet": make_snippet(pages[page_id].content, terms),
        }
        for page_id in page_ids
    ]


def make_snippet(content, terms):
    """Return about 30 words around the first query word, as plain text."""
    words = (content or "").split()
    found = next((i for i, word in enumerate(words) if terms.intersection(tokenize(word))), 0)
    start = max(found - SNIPPET_WORDS_BEFORE, 0)
    end = start + SNIPPET_WORDS
    snippet = " ".join(words[start:end])
    return ("... " if start > 0 else "") + snippet + (" ..." if end < len(words) else "")
