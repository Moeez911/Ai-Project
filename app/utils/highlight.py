"""Mark the search words in a piece of text (Member C)."""
from markupsafe import Markup, escape

from app.services.query_parser import parse_query
from app.services.synonyms import find_synonyms
from app.services.text_processing import WORD_PIECE, tokenize


def highlight(text, query):
    """Return safe HTML with every matching word inside <mark>.

    Words are compared by their stem, so "running" is marked for "run". Words that
    mean the same are marked too, but not for a "phrase in quotes".
    """
    groups = parse_query(query)
    wanted = {term for group in groups for term in group.all_terms()}
    wanted.update(other for group in groups for term in group.terms for other in find_synonyms(term))
    pieces = []
    # The brackets in the pattern make split() keep the words as well as the gaps.
    for piece in WORD_PIECE.split(text or ""):
        safe = escape(piece)  # <script> in a web page becomes harmless text
        if wanted.intersection(tokenize(piece)):
            safe = Markup("<mark>{}</mark>").format(safe)
        pieces.append(safe)
    return Markup("").join(pieces)
