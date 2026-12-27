"""Links to other search pages, for when we have no answer (Member B).

We only make the link. We never open it ourselves and never show results from there.
"""
import re
from urllib.parse import quote_plus

PLACES = {
    "wikipedia": ("Wikipedia", "https://en.wikipedia.org/w/index.php?search="),
    "youtube": ("YouTube", "https://www.youtube.com/results?search_query="),
    "google": ("Google", "https://www.google.com/search?q="),
}
_SHORTCUTS = {"w": "wikipedia", "wikipedia": "wikipedia", "yt": "youtube", "youtube": "youtube", "g": "google", "google": "google"}


def links(query):
    """Return [{"name": "Wikipedia", "url": ...}, ...] that search for the same words."""
    return [{"name": name, "url": address + quote_plus(query)} for name, address in PLACES.values()]


def read_shortcut(query):
    """"!w batman" goes to Wikipedia and "!yt batman" to YouTube. Return the address, or None for a normal search.

    The address always starts with one of the three above, so nobody can use this to send people anywhere else.
    """
    match = re.fullmatch(r"\s*!(\w+)\s+(\S.*)", query or "", re.DOTALL)
    place = _SHORTCUTS.get(match[1].lower()) if match else None
    return PLACES[place][1] + quote_plus(match[2].strip()) if place else None
