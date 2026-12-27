"""Search the pictures and videos (Member B).

The same ideas as search_service.py: an inverted index, AND/OR/phrases and BM25, and the same
rules for names, so "CR7" is Cristiano Ronaldo here too. The words of a picture are its caption,
its alt text, its file name, the words around it, and the title and first lines of its page.
"""
import time
from collections import Counter, defaultdict

from app.models import Alias, Media, MediaPosting, Page, db
from app.services import ranking, snapshots, spelling
from app.services.media_parser import picture_key, words_in_file_name
from app.services.query_parser import can_relax, has_phrase, parse_query
from app.services.synonyms import SYNONYM_WEIGHT, find_synonyms
from app.services.text_processing import tokenize
from app.services.topics import subject_of
from app.services.understand import Meaning, understand

# How often a word counts. The caption is about this picture, the first lines only about the page.
CAPTION_WEIGHT = 3
ALT_WEIGHT = 2
FILE_NAME_WEIGHT = 2
TITLE_WEIGHT = 2
AROUND_WEIGHT = 1
SUMMARY_LETTERS = 300   # how much of the first lines of the page we use
SIDE_WORDS = {stem for word in "signature logo icon flag map diagram coat".split() for stem in tokenize(word)}
SIDE_WEIGHT = 0.5       # somebody who types "messi" wants to see him, not his signature
WORTH_SHOWING = 0.15    # a picture with less than this part of the best score is about something else


# ---------- Building the index ----------

def build_media_rows(page_id=None):
    """Return (posting rows, word counts) for every picture and video, or only for those on one page."""
    posting_rows, count_rows = [], []
    query = db.session.query(
        Media.id, Media.kind, Media.url, Media.caption, Media.alt, Media.context, Page.title, Page.url, Page.description, Page.summary
    ).join(Media.page)
    if page_id is not None:
        query = query.filter(Media.page_id == page_id)
    for media_id, kind, url, caption, alt, context, title, page_url, description, summary in query:
        words = Counter()
        for text, weight in (
            (caption, CAPTION_WEIGHT),
            (alt, ALT_WEIGHT),
            # A YouTube address has no words in it, so only our own kind of file name is read.
            (words_in_file_name(url), FILE_NAME_WEIGHT),
            (f"{title or ''} {subject_of(page_url)}", TITLE_WEIGHT),
            (context, AROUND_WEIGHT),
            (f"{description or ''} {(summary or '')[:SUMMARY_LETTERS]}", AROUND_WEIGHT),
        ):
            for term in tokenize(text):
                words[term] += weight
        count_rows.append({"id": media_id, "word_count": sum(words.values())})
        posting_rows += [
            {"term": term, "kind": kind, "media_id": media_id, "term_freq": term_freq}
            for term, term_freq in words.items()
        ]
    return posting_rows, count_rows


# ---------- Searching ----------

def search_images(query, page=1, per_page=24, snapshot=None):
    """Return a dict with results, total, suggestion, partial and took_ms."""
    return _search("image", query, page, per_page, _image_result, snapshot)


def search_videos(query, page=1, per_page=12, snapshot=None):
    """Return a dict with results, total, suggestion, partial and took_ms."""
    return _search("video", query, page, per_page, _video_result, snapshot)


def _search(kind, query, page, per_page, make_result, snapshot):
    started = time.perf_counter()
    page, per_page = max(page, 1), max(per_page, 1)
    question = (kind, query)
    kept = snapshots.get(snapshot, question) if snapshot else None
    if kept is None:
        kept = _find(kind, query)
        snapshot = snapshots.keep(question, kept)
    ranked, partial, has_terms = kept

    start = (page - 1) * per_page
    shown = ranked[start:start + per_page]
    found = {
        media.id: make_result(media, media.page)
        for media in db.session.query(Media).filter(Media.id.in_(shown))
    }
    return {
        "results": [found[media_id] for media_id in shown if media_id in found],
        "total": len(ranked),
        "snapshot": snapshot,
        "suggestion": spelling.suggest(query) if has_terms and (partial or not ranked) else None,
        "partial": partial,
        "took_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def _find(kind, query):
    """Return (media ids with the best first, True if they miss a word, True if the query has words)."""
    understood = understand(query)
    groups = understood.groups
    meanings = understood.meanings or [Meaning("", list(dict.fromkeys(group.all_terms()))) for group in groups]
    terms = list(dict.fromkeys(term for meaning in meanings for term in meaning.terms))

    in_phrases = {term for group in groups for term in group.phrase_terms()}
    synonyms = {term: list(find_synonyms(term)) for term in terms if term not in in_phrases}
    everything = [*terms, *(other for others in synonyms.values() for other in others)]
    postings = _add_synonyms(_load_postings(kind, everything), terms, synonyms)
    rows = _load_rows(kind, everything)
    matches = _find_matches(groups, postings, rows)
    partial = False
    if not matches and can_relax(query, parse_query(query)):
        total = db.session.query(db.func.count(Media.id)).filter(Media.kind == kind).scalar()
        for meaning in meanings:
            matches |= ranking.closest_matches(postings, meaning.needed, total) & rows.keys()
        partial = bool(matches)
    # Our robot learned this name before: "dark knight" is the page Batman, so its pictures fit.
    page_id = db.session.query(Alias.page_id).filter_by(name=" ".join((query or "").lower().split()).rstrip("?!. ")).scalar()
    if page_id:
        more = _rows_of(kind).filter(Media.page_id == page_id)
        rows.update({row.id: row for row in more})
        matches |= {row.id for row in more}
    return _rank(kind, matches, postings, rows, meanings, page_id), partial and not page_id, bool(terms)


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


def _rows_of(kind):
    return (
        db.session.query(
            Media.id, Media.url, Media.word_count, Media.caption, Media.page_id, Page.title, Page.url.label("page_url")
        )
        .join(Media.page)
        .filter(Media.kind == kind, Media.word_count > 0)
    )


def _load_rows(kind, terms):
    """Return {media_id: row} for everything that has at least one of the words."""
    with_a_word = db.session.query(MediaPosting.media_id).filter(MediaPosting.kind == kind, MediaPosting.term.in_(terms))
    return {row.id: row for row in _rows_of(kind).filter(Media.id.in_(with_a_word))}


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


def _rank(kind, matches, postings, rows, meanings, page_id):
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
    weights = [ranking.word_weights(postings, meaning.terms, total) for meaning in meanings]
    fits = {}  # page title -> how well it fits, because many pictures are on one page
    for media_id in scores:
        row = rows[media_id]
        if row.title not in fits:
            words = tokenize(row.title)
            fits[row.title] = max((ranking.title_fit(weight, words) for weight in weights), default=0)
        # A picture on the page about the thing itself counts up to double.
        scores[media_id] *= 1 + (1 if row.page_id == page_id else fits[row.title])
        if SIDE_WORDS.intersection(tokenize(f"{row.caption} {words_in_file_name(row.url)}")) - set(postings):
            scores[media_id] *= SIDE_WEIGHT
    scores = ranking.hold_back_practice_sites(scores, {media_id: rows[media_id].page_url for media_id in matches})

    enough = WORTH_SHOWING * max(scores.values())
    best = {}  # the same picture is often on many pages, so keep only its best place
    for media_id in sorted(scores, key=lambda media_id: (-scores[media_id], media_id)):
        if scores[media_id] >= enough or rows[media_id].page_id == page_id:
            best.setdefault(picture_key(rows[media_id].url), media_id)
    return list(best.values())


def _image_result(media, page):
    """`caption` is None if the page says nothing about the picture. We never make one up."""
    return {
        "image_url": media.url,
        "caption": media.caption or media.alt or None,
        "alt": media.alt or media.caption or f"Picture on the page {page.title or page.url}",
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
