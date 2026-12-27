"""Search the pictures and videos (Member B).

The same ideas as search_service.py: an inverted index, AND/OR/phrases and BM25.
The words of a picture are its caption, its file name and the title of its page.
"""
import time
from collections import Counter, defaultdict

from app.models import Media, MediaPosting, Page, db
from app.services import ranking, spelling
from app.services.media_parser import picture_key, words_in_file_name
from app.services.query_parser import can_relax, has_phrase, parse_query
from app.services.synonyms import SYNONYM_WEIGHT, find_synonyms
from app.services.text_processing import tokenize

CAPTION_WEIGHT = 2  # the caption is about this picture, the page title only about the page


# ---------- Building the index ----------

def build_media_rows(page_id=None):
    """Return (posting rows, word counts) for every picture and video, or only for those on one page."""
    posting_rows, count_rows = [], []
    query = db.session.query(Media.id, Media.kind, Media.url, Media.caption, Page.title).join(Media.page)
    if page_id is not None:
        query = query.filter(Media.page_id == page_id)
    for media_id, kind, url, caption, page_title in query:
        words = Counter(tokenize(page_title))
        # A YouTube address has no words in it, so only our own kind of file name is read.
        words.update(tokenize(words_in_file_name(url)))
        for term in tokenize(caption):
            words[term] += CAPTION_WEIGHT
        count_rows.append({"id": media_id, "word_count": sum(words.values())})
        posting_rows += [
            {"term": term, "kind": kind, "media_id": media_id, "term_freq": term_freq}
            for term, term_freq in words.items()
        ]
    return posting_rows, count_rows


# ---------- Searching ----------

def search_images(query, page=1, per_page=24):
    """Return a dict with results, total, suggestion, partial and took_ms."""
    return _search("image", query, page, per_page, _image_result)


def search_videos(query, page=1, per_page=12):
    """Return a dict with results, total, suggestion, partial and took_ms."""
    return _search("video", query, page, per_page, _video_result)


def _search(kind, query, page, per_page, make_result):
    started = time.perf_counter()
    page, per_page = max(page, 1), max(per_page, 1)
    groups = parse_query(query)
    terms = list(dict.fromkeys(term for group in groups for term in group.all_terms()))

    in_phrases = {term for group in groups for term in group.phrase_terms()}
    synonyms = {term: list(find_synonyms(term)) for term in terms if term not in in_phrases}
    everything = [*terms, *(other for others in synonyms.values() for other in others)]
    postings = _add_synonyms(_load_postings(kind, everything), terms, synonyms)
    rows = _load_rows(kind, everything)
    matches = _find_matches(groups, postings, rows)
    partial = False
    if not matches and can_relax(query, groups):
        matches = ranking.closest_matches(postings, len(terms)) & rows.keys()
        partial = bool(matches)

    ranked = _rank(kind, matches, postings, rows)
    start = (page - 1) * per_page
    shown = ranked[start:start + per_page]
    found = {
        media.id: make_result(media, media.page)
        for media in db.session.query(Media).filter(Media.id.in_(shown))
    }
    return {
        "results": [found[media_id] for media_id in shown if media_id in found],
        "total": len(ranked),
        "suggestion": spelling.suggest(query) if terms and (partial or not matches) else None,
        "partial": partial,
        "took_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def _load_postings(kind, terms):
    """Return {term: {media_id: term_freq}} for the query words."""
    postings = defaultdict(dict)
    rows = db.session.query(MediaPosting.term, MediaPosting.media_id, MediaPosting.term_freq).filter(
        MediaPosting.kind == kind, MediaPosting.term.in_(terms)
    )
    for term, media_id, term_freq in rows:
        postings[term][media_id] = term_freq
    return postings


def _add_synonyms(counts, terms, synonyms):
    """Let "car" find pictures of an "automobile" too, for half the points."""
    postings = {}
    for term in terms:
        found = dict(counts.get(term, {}))
        for other in synonyms.get(term, []):
            for media_id, times in counts.get(other, {}).items():
                found[media_id] = found.get(media_id, 0) + SYNONYM_WEIGHT * times
        if found:
            postings[term] = found
    return postings


def _load_rows(kind, terms):
    """Return {media_id: row} for everything that has at least one of the words."""
    rows = (
        db.session.query(Media.id, Media.url, Media.word_count, Media.caption, Page.title, Page.url.label("page_url"))
        .join(Media.page)
        .join(MediaPosting, MediaPosting.media_id == Media.id)
        .filter(MediaPosting.kind == kind, MediaPosting.term.in_(terms), Media.word_count > 0)
        .distinct()
    )
    return {row.id: row for row in rows}


def _find_matches(groups, postings, rows):
    """AND inside a group, OR between the groups."""
    matches = set()
    for group in groups:
        found = set(rows)
        for term in group.all_terms():
            found &= postings.get(term, {}).keys()
        if group.phrases:
            found = {
                media_id for media_id in found
                if all(
                    any(has_phrase(phrase, text) for text in (rows[media_id].caption, rows[media_id].title))
                    for phrase in group.phrases
                )
            }
        matches |= found
    return matches


def _rank(kind, matches, postings, rows):
    """Return the ids, best first, with each picture only once."""
    if not matches:
        return []
    total, average_length = (
        db.session.query(db.func.count(Media.id), db.func.avg(Media.word_count))
        .filter(Media.kind == kind, Media.word_count > 0)
        .one()
    )
    lengths = {media_id: rows[media_id].word_count for media_id in matches}
    scores = ranking.bm25_scores(postings, lengths, total, average_length)
    scores = ranking.hold_back_practice_sites(scores, {media_id: rows[media_id].page_url for media_id in matches})

    best = {}  # the same picture is often on many pages, so keep only its best place
    for media_id in sorted(scores, key=lambda media_id: (-scores[media_id], media_id)):
        best.setdefault(picture_key(rows[media_id].url), media_id)
    return list(best.values())


def _image_result(media, page):
    return {
        "image_url": media.url,
        "alt": media.caption or page.title or "",
        "page_url": page.url,
        "page_title": page.title or page.url,
        "width": media.width,
        "height": media.height,
    }


def _video_result(media, page):
    return {
        "video_url": media.url,
        "embed_url": media.embed_url,
        "thumbnail_url": media.thumbnail_url,
        "title": media.caption or page.title or media.url,
        "page_url": page.url,
        "page_title": page.title or page.url,
        "provider": media.provider,
    }


def first_images(page_ids):
    """Return {page_id: address of the first picture on that page}."""
    rows = db.session.query(Media.page_id, Media.url).filter(
        Media.kind == "image", Media.page_id.in_(page_ids)
    ).order_by(Media.id.desc())
    return dict(rows.all())  # the newest is read first, so the oldest one stays
