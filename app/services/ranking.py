"""BM25 ranking written by hand, blended with PageRank (Member B)."""
import math
from collections import Counter
from urllib.parse import urlsplit

K1 = 1.5  # how much repeating a word helps (higher = repeats keep helping)
B = 0.75  # how much long pages are held back (0 = not at all, 1 = fully)
TITLE_BONUS = 1.0  # a title that is exactly the query always beats a page that only mentions it
PRACTICE_SITES = {"books.toscrape.com", "quotes.toscrape.com"}  # made-up shops for testing crawlers
PRACTICE_WEIGHT = 0.4  # how much of their score they keep


def idf(total_pages, doc_freq):
    """Return how rare a word is. Rare words get a bigger number."""
    return math.log((total_pages - doc_freq + 0.5) / (doc_freq + 0.5) + 1)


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


def closest_matches(postings, word_count):
    """Return the pages that have the most query words, for when no page has them all.

    For "taylor swift songs", pages with 2 of the words win over pages with only
    "swift", which could be about the bird. Pages with less than half of the
    words are not close at all, so then nothing is returned.
    """
    words_on_page = Counter(page_id for pages in postings.values() for page_id in pages)
    most = max(words_on_page.values(), default=0)
    if most < word_count / 2:
        return set()
    return {page_id for page_id, words in words_on_page.items() if words == most}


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


def closest_matches(postings, word_count):
    """Return the pages that have the most query words, for when no page has them all.

    For "taylor swift songs", pages with 2 of the words win over pages with only
    "swift", which could be about the bird. Pages with less than half of the
    words are not close at all, so then nothing is returned.
    """
    words_on_page = Counter(page_id for pages in postings.values() for page_id in pages)
    most = max(words_on_page.values(), default=0)
    if most < word_count / 2:
        return set()
    return {page_id for page_id, words in words_on_page.items() if words == most}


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


def add_title_bonus(scores, shares):
    """Lift the pages whose title is what was typed. Scores stay between 0 and 1."""
    return {
        page_id: (score + TITLE_BONUS * shares[page_id]) / (1 + TITLE_BONUS)
        for page_id, score in scores.items()
    }


def hold_back_practice_sites(scores, urls):
    """Lower the pages of the practice bookshop, so real websites come first."""
    return {
        page_id: score * PRACTICE_WEIGHT if is_practice_site(urls[page_id]) else score
        for page_id, score in scores.items()
    }


def score_parts(bm25, pagerank, shares, urls, bm25_weight):
    """Return {page_id: {"words", "popular", "title", "held_back"}}. The three points added up are the score.

    First BM25 and PageRank are mixed (80% and 20%), then the title bonus is
    added, and the sum is squeezed so that the best possible score is 1.
    """
    bm25, pagerank = min_max(bm25), min_max(pagerank)
    parts = {}
    for page_id in bm25:
        held_back = is_practice_site(urls[page_id])
        size = (PRACTICE_WEIGHT if held_back else 1) / (1 + TITLE_BONUS)
        parts[page_id] = {
            "words": size * bm25_weight * bm25[page_id],
            "popular": size * (1 - bm25_weight) * pagerank[page_id],
            "title": size * TITLE_BONUS * shares[page_id],
            "held_back": held_back,
        }
    return parts


def is_practice_site(url):
    return urlsplit(url).netloc in PRACTICE_SITES
