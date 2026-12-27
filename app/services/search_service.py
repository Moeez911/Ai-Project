"""Search (Member B)."""
import re
import time
from collections import Counter, defaultdict
from functools import lru_cache

from app.config import Config
from app.models import Page, Posting, Term, db
from app.services import ranking, snapshots, spelling
from app.services.how_to import find_headings, tells_how
from app.services.instant import find_instant
from app.services.learn_service import can_learn, find_alias, known_meanings, wanted_fact
from app.services.media_search import first_images
from app.services.query_parser import can_relax, parse_query
from app.services.practice_sites import is_practice_site
from app.services.quick_answer import find_how_to_answer, find_quick_answer
from app.services.synonyms import SYNONYM_WEIGHT, find_synonyms
from app.services.text_processing import WORD_PIECE, is_urdu, tokenize, tokenize_with_positions
from app.services.topics import TOPICS, host_of, subject_of, topic_of
from app.services.understand import Meaning, understand

SNIPPET_WORDS = 30
MAX_SITE_FILTERS = 8
MAX_CLOSEST = 5
FEW_MATCHES = 5       # with fewer pages than this, pages that miss a small word are shown too
CHECK_CLOSENESS = 100  # how many of the best pages we look at more closely
CHECK_HEADINGS = 30   # how many of the best pages we read the headings of
IDS_AT_ONCE = 900     # SQLite does not like very long questions


def search(query, page=1, per_page=10, site=None, topic=None, snapshot=None):
    """Return a dict with everything the results page shows.

    results, total, suggestion, partial and took_ms are always there. `learn` is True if
    our robot could read about this topic now, see learn_service.py. `site` (such as
    nasa.gov) and `topic` (such as space) keep only the results from there. `snapshot` is
    the name of the list that page 1 made, so that page 2 goes on in the same list.
    """
    started = time.perf_counter()
    page, per_page = max(page, 1), max(per_page, 1)

    question = (query, site, topic)
    found = snapshots.get(snapshot, question) if snapshot else None
    if found is None:
        found = _find(query)
        found.arrange(site, topic)
        snapshot = snapshots.keep(question, found)
    shown = found.page(page, per_page)

    first_page = page == 1 and not site and not topic
    instant = find_instant(query) if first_page else None
    suggestion = None
    if found.terms and not instant and (not found.ranked or found.partial or found.unknown):
        suggestion = spelling.suggest(query)
    closest, similar = _help(query, found, suggestion) if found.terms and not found.ranked else ([], [])

    quick = _find_answer(query, found) if first_page and not instant else None
    meanings = known_meanings(query) if first_page and not quick else []
    results = _build_results(shown, found)
    # Is there an answer? "none" means we say honestly that we don't have one.
    if quick or instant:
        state = "answer"
    elif meanings or not first_page or (results and not found.partial and found.understood.kind == "words"):
        state = "results"
    else:
        state = "none"
    return {
        "results": results,
        "total": len(found.wanted),
        "last_page": found.count_pages(per_page),
        "snapshot": snapshot,
        "suggestion": suggestion,
        "partial": found.partial,
        "state": state,
        "quick": quick,
        "nearest": _nearest(results or closest) if state == "none" else None,
        "other_name": found.understood.other_name,
        "learn": first_page and not instant and (not quick or _is_thin(quick, query)) and can_learn(query),
        "meanings": meanings,
        "instant": instant,
        "filters": _count_filters(found),
        "synonyms": _used_synonyms(found),
        "closest": closest,
        "similar": similar,
        "took_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def _find_answer(query, found):
    """Return the answer for the box above the results, or None. No answer is better than a wrong one."""
    if not found.ranked or found.partial and found.understood.kind != "how to" or len(parse_query(query)) != 1:
        return None
    if found.understood.kind == "how to":
        return find_how_to_answer(found.understood, found.ranked[:10])
    exact = [page_id for page_id in found.ranked[:5] if found.shares[page_id] == 1]
    return find_quick_answer(exact, wanted_fact(query))


def _nearest(results):
    """Return the page that comes closest when we have no answer."""
    return {name: results[0][name] for name in ("title", "url", "host")} if results else None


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
        self.understood = understand(query)
        self.groups = self.understood.groups
        # With "quotes", AND or OR there is only one way to read each group.
        self.meanings = self.understood.meanings or [
            Meaning("", list(dict.fromkeys(group.all_terms()))) for group in self.groups
        ]
        # dict.fromkeys removes repeated words but keeps their order.
        self.terms = list(dict.fromkeys(term for meaning in self.meanings for term in meaning.terms))
        in_phrases = {term for group in self.groups for term in group.phrase_terms()}
        # A word in "quotes" must be exactly that word.
        written = f"{query} {self.understood.other_name or ''}"
        self.typed = {stem: word for word in query_words(written) for stem in tokenize(word)}  # stem -> as typed
        self.synonyms = {term: find_synonyms(term) for term in self.terms if term not in in_phrases}
        self.partial = False
        self.unknown = False  # True if a typed word is on no page at all
        self.ranked = []      # page ids, best first
        self.first = []       # the first ten, from different websites
        self.wanted = []      # the first ten and then the others
        self.scores = {}      # page id -> all points together
        self.parts = {}       # page id -> the points, see ranking.score_parts
        self.shares = {}      # page id -> how much of the title was typed, 0 to 1
        self.hosts = {}       # page id -> website
        self.held_back = {}   # page id -> why it keeps only a part of its points
        self.counts = {}      # word -> {page id: times}, for typed words and synonyms

    def title_words(self, title):
        """Return the words of a title. For the query "car", the title "Automobile" counts as "car"."""
        meaning = {other: term for term, others in self.synonyms.items() for other in others}
        return [stem if stem in self.terms else meaning.get(stem, stem) for stem in _title_stems(title)]

    def arrange(self, site, topic):
        """Use the filters and put different websites in the first ten."""
        ranked = [
            page_id for page_id in self.ranked
            if (not site or self.hosts[page_id] == site) and (not topic or topic_of(self.hosts[page_id]) == topic)
        ]
        if not ranked:
            return
        self.first, rest = (ranked[:ranking.FIRST], ranked[ranking.FIRST:]) if site else (
            ranking.mix_websites(ranked, self.hosts, self.scores)
        )
        self.wanted = self.first + rest

    def page(self, number, per_page):
        """Return the page ids on one page of results. Page 1 may be shorter, see mix_websites()."""
        if per_page != ranking.FIRST:
            return self.wanted[(number - 1) * per_page:number * per_page]
        if number == 1:
            return self.first
        start = len(self.first) + (number - 2) * per_page
        return self.wanted[start:start + per_page]

    def count_pages(self, per_page):
        if per_page != ranking.FIRST:
            return -(-len(self.wanted) // per_page)
        # Minus twice is a trick to round up.
        return bool(self.first) + -(-(len(self.wanted) - len(self.first)) // per_page)


def _find(query):
    """Do the search itself: match the pages, give points and sort."""
    found = _Found(query)
    everything = dict.fromkeys([*found.terms, *(word for words in found.synonyms.values() for word in words)])
    term_ids = _load_term_ids(everything)
    found.counts = _load_postings(term_ids)
    postings = _add_synonyms(found)
    needed = [term for meaning in found.meanings[:1] for term in meaning.needed]
    found.unknown = any(term not in postings for term in needed)

    matches = _find_matches(found.groups, postings, term_ids)
    if len(matches) < FEW_MATCHES and found.understood.meanings and can_relax(query, parse_query(query)):
        # Show the pages that say most of the query too.
        total_pages = db.session.query(db.func.count(Page.id)).scalar()
        close = set()
        for meaning in found.meanings:
            close |= ranking.closest_matches(postings, meaning.needed, total_pages)
        found.partial = bool(close) and not matches
        matches |= close
    alias = find_alias(query)
    if alias:
        matches.add(alias)
        found.partial = False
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


def _load_pages(page_ids):
    """Return only the small columns of these pages, never the long texts."""
    page_ids = sorted(page_ids)
    rows = []
    for start in range(0, len(page_ids), IDS_AT_ONCE):
        rows += db.session.query(
            Page.id, Page.word_count, Page.pagerank, Page.title, Page.url, Page.content_key
        ).filter(Page.id.in_(page_ids[start:start + IDS_AT_ONCE]))
    return rows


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
    if not total_pages:
        return
    terms_on = defaultdict(set)  # page id -> the words of the query that are on it
    for term, pages in postings.items():
        for page_id in matches & pages.keys():
            terms_on[page_id].add(term)
    weights = [_weigh(meaning, postings, total_pages) for meaning in found.meanings]

    lengths, pagerank, urls, titles, covered, sizes, keys = {}, {}, {}, {}, {}, {}, {}
    typed = set(found.terms)
    for page_id, word_count, page_score, title, url, content_key in _load_pages(matches):
        subject = set(tokenize(subject_of(url)))
        words = found.title_words(title)
        words += [stem for stem in subject & typed if stem not in words]
        is_alias = page_id == alias
        lengths[page_id] = word_count or 1
        pagerank[page_id] = page_score or 0.0
        found.shares[page_id] = 1 if is_alias else max(
            (ranking.title_share(set(meaning.needed), words) for meaning in found.meanings), default=0
        )
        extra = _title_extras(title)  # words that are only a hint do not make a title longer
        fitting = [word for word in words if word in typed or word not in extra]
        titles[page_id] = 1 if is_alias else max(ranking.title_fit(weight, fitting) for weight in weights)
        covered[page_id] = max(ranking.coverage(terms_on[page_id], weight) for weight in weights)
        urls[page_id] = url
        found.hosts[page_id] = host_of(url)
        keys[page_id] = _same_page_keys(url, title, content_key)
        sizes[page_id] = 1
        if is_practice_site(url):
            sizes[page_id] = ranking.PRACTICE_WEIGHT
            found.held_back[page_id] = "It is on a practice website, so it keeps only 40% of its points."
        elif subject and not subject & typed:
            sizes[page_id] = ranking.OTHER_MANUAL_WEIGHT
            found.held_back[page_id] = "It is in a manual about something you did not name, so it keeps only 40% of its points."

    bm25 = ranking.bm25_scores(postings, lengths, total_pages, average_length)

    def add_up(close):
        found.parts = ranking.score_parts(bm25, pagerank, titles, close, covered, sizes, Config.BM25_WEIGHT)
        found.scores = {page_id: round(sum(parts.values()), 10) for page_id, parts in found.parts.items()}
        # Pages in the language of the search first, then the best score. Equal scores
        # are ordered by page id, so pages never swap places.
        urdu = is_urdu(" ".join(found.typed.values()))
        return sorted(found.parts, key=lambda page_id: (
            found.hosts[page_id].startswith("ur.") != urdu, -found.scores[page_id], page_id
        ))

    ranked = add_up({})
    explains = _pages_that_explain(found, ranked[:CHECK_HEADINGS], urls)
    for page_id, headings in _load_headings(ranked[:CHECK_HEADINGS]).items():
        subject = set(tokenize(subject_of(urls[page_id]))) & typed
        for heading in headings:
            words = set(found.title_words(heading)) | subject
            fit = max(ranking.title_fit(weight, words) for weight in weights)
            titles[page_id] = max(titles[page_id], ranking.HEADING_SHARE * fit)
    ranked = add_up({})
    close = _closeness(found, ranked[:CHECK_CLOSENESS], term_ids)
    close.update(dict.fromkeys(explains, 1.0))
    found.ranked = _without_repeats(add_up(close) if close else ranked, keys)


def _load_headings(page_ids):
    """Return {page id: headings} for a few pages."""
    rows = db.session.query(Page.id, Page.crawled_at).filter(Page.id.in_(page_ids))
    return {page_id: _headings_of(page_id, crawled_at) for page_id, crawled_at in rows}


def _pages_that_explain(found, page_ids, urls):
    """Return the pages with a line that says how it is made or done. Only for "how to ..." and "... tutorial"."""
    meanings = found.understood.meanings
    if not meanings or not (found.understood.verb or meanings[0].helpful) or found.understood.kind == "question":
        return []
    needed = meanings[0].needed
    rows = db.session.query(Page.id, Page.content).filter(Page.id.in_(page_ids))
    return [
        page_id for page_id, content in rows
        # The thing itself, not the subject of the manual: "door", not "Minecraft".
        if tells_how(content, found.understood.verb or "make", [
            stem for stem in needed if stem not in set(tokenize(subject_of(urls[page_id])))
        ])
    ]


@lru_cache(maxsize=4000)
def _headings_of(page_id, crawled_at):
    """Return the headings of a page. They are kept in memory until the page is read again."""
    content = db.session.query(Page.content).filter(Page.id == page_id).scalar() or ""
    return tuple(find_headings(content))


@lru_cache(maxsize=20000)
def _title_stems(title):
    """Return the words of a title. "stopPropagation()" is also "stop propagation"."""
    title = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", title or "")  # "7.2. Reading files" is "Reading files"
    # Only names in code start with a small letter. YouTube stays one word.
    return tuple(tokenize(re.sub(r"\b[a-z]{3,}(?:[A-Z][a-z]+)+", lambda name: re.sub(r"(?=[A-Z])", " ", name[0]), title)))


@lru_cache(maxsize=20000)
def _title_extras(title):
    """Return the words of a title that only say which kind it is, or on which website.

    "Synchronization (computer science)" is a page about synchronization, and
    "Event bubbling - Learn web development" is a page about event bubbling.
    """
    # Two words at least before the line: in "Git - Rebasing" the last word is the name.
    name = re.sub(r"\s*\([^)]*\)\s*$", "", re.sub(r"^(\S+\s+\S.*?)\s+[-|–]\s+[^-|–]+$", r"\1", title or ""))
    return frozenset(_title_stems(title)) - set(_title_stems(name)) if name else frozenset()


def _weigh(meaning, postings, total_pages):
    """Return how much each word of the query says. A helpful word counts half."""
    weights = ranking.word_weights(postings, meaning.terms, total_pages)
    return {term: weight / 2 if term in meaning.helpful else weight for term, weight in weights.items()}


def _closeness(found, page_ids, term_ids):
    """Return {page id: 0 to 1}: do the words of the query stand close together on this page?"""
    asked = []
    for meaning in found.understood.meanings:
        spots = {}
        for term, spot in tokenize_with_positions(meaning.text):
            spots.setdefault(term, spot)
        if len(spots) > 1:
            asked.append(spots)
    names = {term_ids[term]: term for spots in asked for term in spots if term in term_ids}
    if len(names) < 2:
        return {}
    positions = defaultdict(dict)
    rows = db.session.query(Posting.page_id, Posting.term_id, Posting.positions).filter(
        Posting.page_id.in_(page_ids), Posting.term_id.in_(names)
    )
    for page_id, term_id, spots in rows:
        positions[page_id][names[term_id]] = spots
    return {
        page_id: max(ranking.closeness(here, spots) for spots in asked) for page_id, here in positions.items()
    }


def _same_page_keys(url, title, content_key):
    """Return the texts that are equal for two copies of the same page."""
    keys = [ranking.same_page_key(url)]
    if content_key:
        keys.append(content_key)
    host = host_of(url)
    if host in ("en.wikipedia.org", "simple.wikipedia.org") and title:
        keys.append(f"wikipedia {title.lower()}")  # the same article, once in easy words
    return keys


def _without_repeats(ranked, keys):
    """Keep only the best copy of each page."""
    seen, kept = set(), []
    for page_id in ranked:
        if seen.isdisjoint(keys[page_id]):
            kept.append(page_id)
        seen.update(keys[page_id])
    return kept


def _build_results(page_ids, found):
    """Return the result dicts for one page of results, in ranked order."""
    pages = {page.id: page for page in db.session.query(Page).filter(Page.id.in_(page_ids))}
    thumbnails = first_images(page_ids)
    # Every word that may be shown fat -> the typed word it stands for.
    terms = {other: term for term, others in found.synonyms.items() for other in others}
    terms.update((term, term) for term in found.terms)
    helpful = {term for meaning in found.meanings for term in meaning.helpful}
    return [
        {
            "page_id": page_id,
            "url": pages[page_id].url,
            "host": found.hosts[page_id],
            "title": pages[page_id].title or pages[page_id].url,
            "score": round(found.scores[page_id], 4),
            "thumbnail": thumbnails.get(page_id),
            "snippet": page_snippet(pages[page_id], terms, helpful),
            "why": _explain(page_id, found),
        }
        for page_id in page_ids if page_id in pages  # it may be deleted since page 1 was made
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
            {"label": "Your words stand close together", "points": round(parts["close"], 4)},
        ],
        "held_back": found.held_back.get(page_id),
    }


def page_snippet(page, terms, helpful=()):
    """Prefer the first paragraphs, because they say what the page is about. But if another
    part of the page has more of the query, that part is a better reason to open the page."""
    text, points = _best_part(page.content, terms, helpful)
    if page.summary:
        start, start_points = _best_part(page.summary, terms, helpful)
        if start_points and start_points >= points:
            return start
    return text


def make_snippet(content, terms):
    """Return about 30 words with as many different query words as possible, as plain text."""
    return _best_part(content, {term: term for term in terms})[0]


def _best_part(content, terms, helpful=()):
    """Return (snippet, its points). terms is {word: the typed word it stands for}.

    A word and its synonyms count once. A word that only helps, such as "make", counts little.
    """
    words = (content or "").replace("¶", " ").split()  # ¶ is the link sign next to headings in manuals
    # Where each query word stands. The first 400 places are enough.
    spots = []
    for number, word in enumerate(words):
        spots += [(number, terms[stem]) for stem in _stems(word) if stem in terms]
        if len(spots) > 400:
            break
    start, most = 0, 0
    for place, (number, _) in enumerate(spots):
        here = set()
        for spot, term in spots[place:]:
            if spot >= number + SNIPPET_WORDS - 10:
                break
            here.add(term)
        points = sum(0.3 if term in helpful else 1 for term in here)
        if points > most:
            start, most = number, points
    start = _start_of_sentence(words, start)
    end = start + SNIPPET_WORDS
    snippet = " ".join(words[start:end])
    return ("... " if start > 0 else "") + snippet + (" ..." if end < len(words) else ""), most


@lru_cache(maxsize=50_000)
def _stems(word):
    """Words repeat a lot, so remember their stems."""
    return tuple(tokenize(word))


def _start_of_sentence(words, found):
    """Go back to the start of the sentence if it is near, otherwise 10 words."""
    for number in range(found, max(found - 12, -1), -1):
        if number == 0 or words[number - 1].endswith((".", "!", "?", "۔")):
            return number
    return max(found - 10, 0)
