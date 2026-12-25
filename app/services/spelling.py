"""Spelling suggestions, the "Did you mean" line (Member C)."""
from collections import Counter

from app.models import Page, Posting, Term, db
from app.services.text_processing import WORD_PIECE, tokenize

MAX_DISTANCE = 2


def edit_distance(first, second, limit=None):
    """Count the single-letter changes that turn one word into the other.

    A change is adding, removing or replacing a letter (Levenshtein distance).
    With a limit, stop early once the answer must be bigger than the limit.
    """
    # row[j] = changes needed to turn the part of `first` read so far into second[:j]
    row = list(range(len(second) + 1))
    for i, letter in enumerate(first, start=1):
        above, row = row, [i]
        for j, other in enumerate(second, start=1):
            row.append(min(
                above[j] + 1,                        # remove a letter
                row[j - 1] + 1,                      # add a letter
                above[j - 1] + (letter != other),    # replace it, or keep it if equal
            ))
        if limit is not None and min(row) > limit:
            return limit + 1
    return row[-1]


def suggest(query):
    """Return the query with its unknown words corrected, or None if nothing changed.

    Only the wrong words are replaced, so quotes and OR stay where they were.
    """
    fixed = WORD_PIECE.sub(lambda match: _fix_word(match.group()), query)
    return fixed if fixed != query else None


def _fix_word(word):
    stems = tokenize(word)
    if not stems or any(letter.isdigit() for letter in word):
        return word  # boring words like "the" and numbers are left alone
    stem = stems[0]
    if db.session.query(Term.id).filter_by(term=stem).first():
        return word  # we know this word
    closest = _closest_term(stem)
    return _whole_word(closest) if closest else word


def _closest_term(stem):
    """Return the known stem with the fewest changes.

    On a tie, swapped letters win ("yrok" is "york", not "book"), then the more
    common word.
    """
    # In a 3-letter word, 2 changes would allow almost any other word.
    limit = MAX_DISTANCE if len(stem) > 3 else 1
    # A word 3 letters longer needs at least 3 changes, so don't even read it.
    rows = db.session.query(Term.term, Term.doc_freq).filter(
        db.func.length(Term.term).between(len(stem) - limit, len(stem) + limit)
    )
    best = None
    for term, doc_freq in rows:
        distance = edit_distance(stem, term, limit)
        swapped = sorted(term) == sorted(stem)
        # Two changes can make a different word: "einstein" is not a wrong "epstein".
        # Real mistakes with two changes are in longer words, and almost never at the start.
        if distance == 2 and not swapped and (len(stem) < 6 or term[:2] != stem[:2]):
            continue
        if distance <= limit:
            candidate = (distance, not swapped, -doc_freq, term)
            best = min(best, candidate) if best else candidate
    return best[-1] if best else None


def _whole_word(stem):
    """Turn a stem back into a real word: "machin" becomes "machine".

    The index only keeps stems, so look at the pages that use the word most.
    """
    pages = (
        db.session.query(Page.title, Page.content)
        .join(Posting, Posting.page_id == Page.id)
        .join(Term, Term.id == Posting.term_id)
        .filter(Term.term == stem)
        .order_by(Posting.term_freq.desc())
        .limit(3)
    )
    words = Counter()
    for title, content in pages:
        words.update(WORD_PIECE.findall(f"{title or ''} {content or ''}".lower()))
    matching = {word: count for word, count in words.items() if tokenize(word) == [stem]}
    return max(matching, key=matching.get) if matching else stem
