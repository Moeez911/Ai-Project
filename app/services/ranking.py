"""BM25 ranking written by hand, blended with four other signs of a good page (Member B)."""
import math
from urllib.parse import urlsplit

from app.services.practice_sites import is_practice_site

K1 = 1.5  # how much repeating a word helps (higher = repeats keep helping)
B = 0.75  # how much long pages are held back (0 = not at all, 1 = fully)

# The points of a page. Together they are at most 1.
TITLE_POINTS = 0.5    # a title that is exactly the query beats a page that only mentions it
WORDS_POINTS = 0.4    # BM25 and PageRank share these, see BM25_WEIGHT in config.py
CLOSE_POINTS = 0.1    # the words stand close together
PRACTICE_WEIGHT = 0.4      # how much of its score a page of the practice bookshop keeps
HEADING_SHARE = 0.6  # a heading on the page counts like a title, but less
OTHER_MANUAL_WEIGHT = 0.4  # the same for a manual about something the query does not name

ENOUGH_COVERAGE = 0.5  # a page with less than half of what the query says is not a result


def idf(total_pages, doc_freq):
    """Return how rare a word is. Rare words get a bigger number."""
    return math.log((total_pages - doc_freq + 0.5) / (doc_freq + 0.5) + 1)


def word_weights(postings, terms, total_pages):
    """Return {term: how much this word says}. "minecraft" says more than "door", because fewer pages have it.

    A common word is never thrown away, it only counts less.
    """
    return {term: idf(total_pages, max(len(postings.get(term, ())), 1)) for term in terms}


def bm25_term_score(term_freq, page_length, average_length, term_idf):
    """Return the points one word gives to one page."""
    length_penalty = 1 - B + B * page_length / average_length
    return term_idf * term_freq * (K1 + 1) / (term_freq + K1 * length_penalty)


def bm25_scores(postings, page_lengths, total_pages, average_length):
    """Return {page_id: score} for the pages in page_lengths.

    postings is {term: {page_id: term_freq}} for the words in the query.
    """
    scores = dict.fromkeys(page_lengths, 0.0)
    for pages_with_term in postings.values():
        term_idf = idf(total_pages, len(pages_with_term))
        for page_id, term_freq in pages_with_term.items():
            if page_id in scores:
                scores[page_id] += bm25_term_score(
                    term_freq, page_lengths[page_id], average_length, term_idf
                )
    return scores


def coverage(terms_here, weights):
    """Return how much of the query is here, from 0 to 1. A rare word counts for more than a common one."""
    total = sum(weights.values())
    return sum(weights[term] for term in weights if term in terms_here) / total if total else 0.0


def closest_matches(postings, terms, total_pages):
    """Return the pages that say most of the query, for when no page has every word.

    For "taylor swift songs", a page with "taylor" and "swift" is close. A page with only
    "songs" is not: that word is on many pages, so it says little.
    """
    weights = word_weights(postings, terms, total_pages)
    found = {}
    for term in terms:
        for page_id in postings.get(term, ()):
            found[page_id] = found.get(page_id, 0) + weights[term]
    most = max(found.values(), default=0)
    if most < ENOUGH_COVERAGE * sum(weights.values()):
        return set()
    # Everything that is nearly as close as the closest page.
    return {page_id for page_id, weight in found.items() if weight >= 0.8 * most}


def min_max(scores):
    """Scale scores to 0..1, so BM25 and PageRank can be added fairly."""
    if not scores:
        return {}
    low, high = min(scores.values()), max(scores.values())
    if low == high:  # all equal: avoid dividing by zero
        return dict.fromkeys(scores, 1.0 if high > 0 else 0.0)
    return {page_id: (score - low) / (high - low) for page_id, score in scores.items()}


def title_share(terms, title_terms):
    """Return how much of a title the query covers, from 0 to 1.

    For the query "new york", the title "New York" gets 1 and "New York City"
    gets 2/3. A title that misses a query word gets 0.
    """
    words = set(title_terms)
    return len(terms) / len(words) if terms and terms <= words else 0.0


def title_fit(weights, title_terms):
    """Like title_share, but a title that misses one word of a long query still gets something."""
    words = set(title_terms)
    here = weights.keys() & words
    return coverage(here, weights) ** 2 * len(here) / len(words) if here else 0.0


def closeness(spots, spots_typed):
    """Return 1 if the words stand as close together as in the query, and less if they are further apart.

    spots is {term: positions on the page} and spots_typed {term: position in the query}.
    """
    here = [term for term in spots_typed if spots.get(term)]
    if len(spots_typed) < 2 or len(here) < 2:
        return 0.0
    typed_width = max(spots_typed[term] for term in here) - min(spots_typed[term] for term in here) + 1
    # Slide a window over all positions, and keep the smallest one with every word in it.
    events = sorted((spot, term) for term in here for spot in spots[term])
    last, best = {}, None
    for spot, term in events:
        last[term] = spot
        if len(last) == len(here):
            width = spot - min(last.values()) + 1
            best = width if best is None else min(best, width)
    return min(1.0, typed_width / best) * len(here) / len(spots_typed)


def hold_back_practice_sites(scores, urls):
    """Lower the pages of the practice bookshop, so real websites come first."""
    return {
        page_id: score * PRACTICE_WEIGHT if is_practice_site(urls[page_id]) else score
        for page_id, score in scores.items()
    }


def score_parts(bm25, pagerank, titles, close, covered, sizes, bm25_weight):
    """Return {page_id: {"words", "popular", "title", "close"}}. The four added up are the score, at most 1.

    covered is how much of the query is on the page. sizes is 1 for a normal page and less
    for a page we hold back.
    """
    bm25, pagerank = min_max(bm25), min_max(pagerank)
    return {
        page_id: {
            "words": sizes[page_id] * WORDS_POINTS * bm25_weight * bm25[page_id] * covered[page_id],
            "popular": sizes[page_id] * WORDS_POINTS * (1 - bm25_weight) * pagerank[page_id],
            "title": sizes[page_id] * TITLE_POINTS * titles[page_id],
            "close": sizes[page_id] * CLOSE_POINTS * close.get(page_id, 0.0),
        }
        for page_id in bm25
    }


# ---------- The first ten ----------

PER_DOMAIN = 2         # at most this many results from one website in the first ten
FIRST = 10
WORTH_SHOWING = 0.35   # a page from another website moves up only if it has this part of the best score

# Endings with two parts, so that bbc.co.uk and dawn.com.pk are one website and not "co.uk".
_TWO_PART_ENDINGS = {
    f"{kind}.{country}" for country in "pk uk in au nz za br jp tr bd lk sg my".split()
    for kind in "com co org net gov edu ac gob".split()
}


def domain_of(host):
    """Return the website a host belongs to: docs.python.org and www.python.org are both python.org."""
    parts = host.lower().split(".")
    size = 3 if ".".join(parts[-2:]) in _TWO_PART_ENDINGS else 2
    return ".".join(parts[-size:])


def mix_websites(ranked, hosts, scores):
    """Return (first page, everything after it), so that one website cannot fill the first page.

    The first page may have fewer than ten results. A weak page is never moved up to fill it.
    If all results come from one website there is nothing to mix, so nothing changes.
    """
    if len({domain_of(hosts[page_id]) for page_id in ranked}) < 2:
        return ranked[:FIRST], ranked[FIRST:]
    enough = WORTH_SHOWING * scores[ranked[0]]
    taken, first = {}, []
    for page_id in ranked:
        domain = domain_of(hosts[page_id])
        if taken.get(domain, 0) < PER_DOMAIN and scores[page_id] >= enough:
            taken[domain] = taken.get(domain, 0) + 1
            first.append(page_id)
            if len(first) == FIRST:
                break
    chosen = set(first)
    return first, [page_id for page_id in ranked if page_id not in chosen]


def same_page_key(url):
    """Return the same text for addresses that open the same page: www or not, http or https, index.html or not."""
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    for ending in ("/index.html", "/index.htm", "/index.php"):
        path = path.removesuffix(ending)
    query = "&".join(sorted(part for part in parts.query.split("&") if part and not part.startswith(("utm_", "ref="))))
    return f"{(parts.hostname or '').removeprefix('www.')}{path}?{query}"
