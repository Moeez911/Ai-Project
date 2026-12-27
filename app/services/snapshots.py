"""Remember the order of the results for a while (Member B).

Without this, a page that our robot saves while somebody reads page 1 could push a result from
page 1 to page 2, or hide one completely. Page 2 therefore uses the same list as page 1.

The lists live in memory. After a restart, or half an hour, the search is simply done again.
"""
import threading
import time
from collections import OrderedDict
from uuid import uuid4

KEEP_SECONDS = 30 * 60
KEEP_LISTS = 60

_lists = OrderedDict()  # name -> (time, question, answer)
_lock = threading.Lock()


def keep(question, answer):
    """Remember the answer and return its name, to put in the links to the next pages."""
    name = uuid4().hex[:16]
    with _lock:
        _lists[name] = (time.monotonic(), question, answer)
        while len(_lists) > KEEP_LISTS:
            _lists.popitem(last=False)
    return name


def get(name, question):
    """Return the remembered answer, or None. The question must be the same, or the name is of no use."""
    with _lock:
        saved = _lists.get(name)
    if saved is None or saved[1] != question or time.monotonic() - saved[0] > KEEP_SECONDS:
        return None
    return saved[2]
