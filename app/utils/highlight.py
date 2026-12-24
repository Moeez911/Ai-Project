"""Mark the search words in a piece of text (Member C)."""
import re

from markupsafe import Markup, escape

from app.services.query_parser import parse_query
from app.services.text_processing import tokenize


def highlight(text, query):
    """Return safe HTML with every matching word inside <mark>.

    Words are compared by their stem, so "running" is marked for "run".
    """
    wanted = {term for group in parse_query(query) for term in group.all_terms()}
    pieces = []
    # The brackets in the pattern make split() keep the words as well as the gaps.
    for piece in re.split(r"([A-Za-z0-9]+)", text or ""):
        safe = escape(piece)  # <script> in a web page becomes harmless text
        if wanted.intersection(tokenize(piece)):
            safe = Markup("<mark>{}</mark>").format(safe)
        pieces.append(safe)
    return Markup("").join(pieces)
