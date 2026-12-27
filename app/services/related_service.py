"""Related searches, shown below the results (Member C)."""
import math
from collections import Counter

from app.models import Page, Term, db
from app.services.text_processing import WORD_PIECE, tokenize

WORDS_TO_READ = 300  # the start of a page says what it is about
MIN_LETTERS = 4


def related_searches(query, page_ids, limit=6):
    """Return the query with one extra word each time, best word first.

    A good extra word is on many of the pages we found, but on few pages in
    general. This is the idea of TF-IDF. A word in a title counts 3 times. Words
    on nearly all the pages we found are menu words like "next", so we skip them.
    The extra word comes from a page that
    matched, so a related search always finds something.
    """
    pages = db.session.query(Page.title, Page.content).filter(Page.id.in_(page_ids)).all()
    typed = set(tokenize(query))
    found_on = Counter()   # stem -> how many of these pages have it
    in_titles = Counter()  # stem -> how many of these titles have it
    spellings = {}         # stem -> the real words, because "machin" is not a word
    for title, content in pages:
        text = f"{title or ''} {' '.join((content or '').split()[:WORDS_TO_READ])}"
        stems_here = set()
        for word in WORD_PIECE.findall(text.lower()):
            stems = tokenize(word)
            if len(word) >= MIN_LETTERS and word.isalpha() and stems and stems[0] not in typed:
                stems_here.add(stems[0])
                spellings.setdefault(stems[0], Counter())[word] += 1
        found_on.update(stems_here)
        in_titles.update(stems_here.intersection(tokenize(title)))

    total = db.session.query(db.func.count(Page.id)).scalar()
    too_common = 0.8 * len(pages) if len(pages) > 3 else len(pages) + 1
    useful = Counter({
        stem: count + 2 * in_titles[stem] for stem, count in found_on.items() if count < too_common
    })
    # Ask the index about the 200 most common words only, to keep the question short.
    candidates = [stem for stem, _ in useful.most_common(200)]
    rows = db.session.query(Term.term, Term.doc_freq).filter(Term.term.in_(candidates))
    scores = {stem: useful[stem] * math.log(1 + total / doc_freq) for stem, doc_freq in rows}
    best = sorted(scores, key=lambda stem: (-scores[stem], stem))[:limit]
    return [f"{query} {spellings[stem].most_common(1)[0][0]}" for stem in best]
