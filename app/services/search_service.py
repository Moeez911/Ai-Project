"""Search (Member B)."""
import time
from collections import Counter, defaultdict

from app.config import Config
from app.models import Page, Posting, Term, db
from app.services import ranking, spelling
from app.services.instant import find_instant
from app.services.learn_service import can_learn, find_alias, known_meanings, wanted_fact
from app.services.media_search import first_images
from app.services.query_parser import can_relax, parse_query
from app.services.quick_answer import find_quick_answer
from app.services.synonyms import SYNONYM_WEIGHT, find_synonyms
from app.services.text_processing import WORD_PIECE, is_urdu, tokenize
from app.services.topics import TOPICS, host_of, topic_of

SNIPPET_WORDS = 30
SNIPPET_WORDS_BEFORE = 10
MAX_SITE_FILTERS = 8
MAX_CLOSEST = 5


def search(query, page=1, per_page=10, site=None, topic=None):
    """Return a dict with everything the results page shows.

    results, total, suggestion, partial and took_ms are always there. `learn` is True if
    our robot could read about this topic now, see learn_service.py. `site` (such as
    nasa.gov) and `topic` (such as space) keep only the results from there.
    """
    started = time.perf_counter()
    page, per_page = max(page, 1), max(per_page, 1)

    found = _find(query)
    wanted = [
        page_id for page_id in found.ranked
        if (not site or found.hosts[page_id] == site) and (not topic or topic_of(found.hosts[page_id]) == topic)
    ]
    start = (page - 1) * per_page
    shown = wanted[start:start + per_page]

    first_page = page == 1 and not site and not topic
    instant = find_instant(query) if first_page else None
    suggestion = None
    if found.terms and not instant and (not found.ranked or found.partial or found.unknown):
        suggestion = spelling.suggest(query)
    closest, similar = _help(query, found, suggestion) if found.terms and not found.ranked else ([], [])

    exact = first_page and len(found.groups) == 1
    quick = find_quick_answer([page_id for page_id in shown[:5] if found.shares[page_id] == 1], wanted_fact(query)) if exact else None
    meanings = known_meanings(query) if first_page and not quick else []
    return {
        "results": _build_results(shown, found),
        "total": len(wanted),
        "suggestion": suggestion,
        "partial": found.partial,
        "quick": quick,
        "learn": first_page and not instant and (not quick or _is_thin(quick, query)) and can_learn(query),
        "meanings": meanings,
        "instant": instant,
        "filters": _count_filters(found),
        "synonyms": _used_synonyms(found),
        "closest": closest,
        "similar": similar,
        "took_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def _is_thin(quick, query):
    """Return True if the answer has no facts because the page was saved by an older version of the robot.

    The robot then reads the article once more. After that the topic is in the aliases.
    """
    from_wikipedia = quick["host"].endswith(".wikipedia.org")
    return from_wikipedia and not quick["facts"] and not quick["description"] and find_alias(query) is None


def query_words(query):
    """Return the words of a query as they were typed."""
    return WORD_PIECE.findall(query or "")


class _Found:
    """What one search found: the pages, best first, and how that was decided."""

    def __init__(self, query):
        self.groups = parse_query(query)
        # dict.fromkeys removes repeated words but keeps their order.
        self.terms = list(dict.fromkeys(term for group in self.groups for term in group.all_terms()))
        in_phrases = {term for group in self.groups for term in group.phrase_terms()}
        # A word in "quotes" must be exactly that word.
        self.typed = {stem: word for word in query_words(query) for stem in tokenize(word)}  # stem -> as typed
        self.synonyms = {term: find_synonyms(term) for term in self.terms if term not in in_phrases}
        self.partial = False
        self.unknown = False  # True if a typed word is on no page at all
        self.ranked = []      # page ids, best first
        self.parts = {}       # page id -> the points, see ranking.score_parts
        self.shares = {}      # page id -> how much of the title was typed, 0 to 1
        self.hosts = {}       # page id -> website
        self.counts = {}      # word -> {page id: times}, for typed words and synonyms


    def title_words(self, title):
        """Return the words of a title. For the query "car", the title "Automobile" counts as "car"."""
        meaning = {other: term for term, others in self.synonyms.items() for other in others}
        return [stem if stem in self.terms else meaning.get(stem, stem) for stem in tokenize(title)]


def _find(query):
    """Do the search itself: match the pages, give points and sort."""
    found = _Found(query)
    everything = dict.fromkeys([*found.terms, *(word for words in found.synonyms.values() for word in words)])
    term_ids = _load_term_ids(everything)
    found.counts = _load_postings(term_ids)
    postings = _add_synonyms(found)
    found.unknown = any(term not in postings for term in found.terms)

    matches = _find_matches(found.groups, postings, term_ids)
    if not matches and can_relax(query, found.groups):
        # No page has every word, so show the pages that have the most of them.
        matches = ranking.closest_matches(postings, len(found.terms))
        found.partial = bool(matches)
    alias = find_alias(query)
    if alias:
        matches.add(alias)
    _score(found, matches, postings, term_ids, alias)
    return found


def _add_synonyms(found):
    """Return the postings of the typed words, where a word that means the same counts half."""
    postings = {}
    for term in found.terms:
        pages = dict(found.counts.get(term, {}))
        for other in found.synonyms.get(term, {}):
            for page_id, times in found.counts.get(other, {}).items():
                pages[page_id] = pages.get(page_id, 0) + SYNONYM_WEIGHT * times
        if pages:
            postings[term] = pages
    return postings


def _used_synonyms(found):
    """Return the words we also searched for, but only those that are on some page."""
    used = []
    for term, others in found.synonyms.items():
        also = [word for stem, word in others.items() if stem in found.counts]
        if also:
            used.append({"word": found.typed.get(term, term), "also": also})
    return used


def _count_filters(found):
    """Count the results of each website and topic, for the filter buttons."""
    hosts = Counter(found.hosts[page_id] for page_id in found.ranked)
    topics = Counter()
    for host, count in hosts.items():
        if topic_of(host):
            topics[topic_of(host)] += count
    return {
        "sites": [{"value": host, "label": host, "count": count} for host, count in hosts.most_common(MAX_SITE_FILTERS)],
        "topics": [{"value": slug, "label": TOPICS[slug][0], "count": count} for slug, count in topics.most_common()],
    }


def _help(query, found, suggestion):
    """Nothing was found: return the closest pages and some searches that do find something."""
    similar = []
    if suggestion and _find(suggestion).ranked:
        similar.append(suggestion)
    if len(found.terms) > 1:
        similar += [found.typed[term] for term in found.terms if term in found.counts]
    if not similar:
        return [], []
    # The corrected query first. If there is none, any page with one of the words.
    other = _find(similar[0] if suggestion in similar else " OR ".join(similar))
    closest = _build_results(other.ranked[:MAX_CLOSEST], other)
    for result in closest:
        del result["why"]
    return closest, similar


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


def _score(found, matches, postings, term_ids, alias=None):
    """Give every matching page its points and put the best first.

    alias is the page that has the typed words as another name: "messi" is Lionel Messi.
    """
    if not matches:
        return
    total_pages, average_length = (
        db.session.query(db.func.count(Page.id), db.func.avg(Page.word_count))
        .filter(Page.word_count > 0)
        .one()
    )
    # Only read pages that contain a query word, never the whole table.
    rows = (
        db.session.query(Page.id, Page.word_count, Page.pagerank, Page.title, Page.url)
        .outerjoin(Posting, Posting.page_id == Page.id)
        .filter(Posting.term_id.in_(term_ids.values()) | (Page.id == alias))
        .distinct()
    )
    wanted = set(postings)
    lengths, pagerank, urls = {}, {}, {}
    for page_id, word_count, page_score, title, url in rows:
        if page_id in matches:
            lengths[page_id] = word_count
            pagerank[page_id] = page_score or 0.0
            title_fits = ranking.title_share(wanted, found.title_words(title))
            found.shares[page_id] = 1 if page_id == alias else title_fits
            urls[page_id] = url
            found.hosts[page_id] = host_of(url)

    bm25 = ranking.bm25_scores(postings, lengths, total_pages, average_length)
    found.parts = ranking.score_parts(bm25, pagerank, found.shares, urls, Config.BM25_WEIGHT)
    # Pages in the language of the search first, then the best score. Equal scores
    # are ordered by page id, so pages never swap places.
    urdu = is_urdu(" ".join(found.typed.values()))
    found.ranked = sorted(found.parts, key=lambda page_id: (
        found.hosts[page_id].startswith("ur.") != urdu, -_total(found.parts[page_id]), page_id
    ))


def _total(parts):
    return round(parts["words"] + parts["popular"] + parts["title"], 10)


def _build_results(page_ids, found):
    """Return the result dicts for one page of results, in ranked order."""
    pages = {page.id: page for page in db.session.query(Page).filter(Page.id.in_(page_ids))}
    thumbnails = first_images(page_ids)
    terms = set(found.terms).union(*found.synonyms.values())
    return [
        {
            "page_id": page_id,
            "url": pages[page_id].url,
            "host": found.hosts[page_id],
            "title": pages[page_id].title or pages[page_id].url,
            "score": round(_total(found.parts[page_id]), 4),
            "thumbnail": thumbnails.get(page_id),
            "snippet": page_snippet(pages[page_id], terms),
            "why": _explain(page_id, found),
        }
        for page_id in page_ids
    ]


def _explain(page_id, found):
    """Say which words are on the page and where its points come from."""
    matched = []
    for term in found.terms:
        words = [(term, found.typed.get(term, term), None)]
        words += [(other, word, found.typed.get(term, term)) for other, word in found.synonyms.get(term, {}).items()]
        for stem, word, meaning_of in words:
            count = found.counts.get(stem, {}).get(page_id)
            if count:
                matched.append({"word": word, "count": count, "meaning_of": meaning_of})
    parts = found.parts[page_id]
    return {
        "matched": matched,
        "parts": [
            {"label": "Your words are on the page", "points": round(parts["words"], 4)},
            {"label": "Other pages link to it", "points": round(parts["popular"], 4)},
            {"label": "The title fits your search", "points": round(parts["title"], 4)},
        ],
        "held_back": parts["held_back"],
    }


def page_snippet(page, terms):
    """Prefer the first paragraphs. The full text of a page often starts with a menu or a box."""
    if page.summary and terms.intersection(tokenize(page.summary)):
        return make_snippet(page.summary, terms)
    return make_snippet(page.content, terms)


def make_snippet(content, terms):
    """Return about 30 words around the first query word, as plain text."""
    words = (content or "").replace("¶", " ").split()  # ¶ is the link sign next to headings in manuals
    found = next((i for i, word in enumerate(words) if terms.intersection(tokenize(word))), 0)
    start = max(found - SNIPPET_WORDS_BEFORE, 0)
    end = start + SNIPPET_WORDS
    snippet = " ".join(words[start:end])
    return ("... " if start > 0 else "") + snippet + (" ..." if end < len(words) else "")
