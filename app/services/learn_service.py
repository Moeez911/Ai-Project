"""Read about a topic at the moment somebody asks for it (Member A).

Nobody can crawl the whole web, so there is always a word we don't know. When that
happens our robot opens the Wikipedia article with that name, saves it like every
other page and adds it to the index. The next person finds it at once.

It is not a search on Wikipedia. The robot only tries the address where an article
with this name would be, such as /wiki/Batman, and it obeys robots.txt.
"""
import difflib
import logging
import re
import threading
import time
from urllib.parse import quote

from app.config import Config
from app.models import Alias, Link, Page, db
from app.services.aliases import other_name
from app.services.crawler import PoliteFetcher, Scope, main_address, make_soup, normalize_url, save_page
from app.services.indexer import add_to_index
from app.services.instant import find_instant
from app.services.page_facts import find_about
from app.services.questions import read_question
from app.services.quick_answer import cut_sentences
from app.services.text_processing import STOP_WORDS, is_urdu

logger = logging.getLogger(__name__)

MAX_WORDS = 7
MAX_TRIES = 4
MORE_PAGES = 4            # how many related pages to read afterwards
WAIT_SECONDS = 8          # how long to wait if the robot is busy for somebody else
FORGET_AFTER = 10 * 60    # seconds until we try a name again that was not there

_QUESTION = re.compile(
    r"^(?:who|what|where)(?:'s| is| are| was| were)\s+(?:an? |the )?|^(?:define|meaning of|tell me about|about)\s+",
    re.IGNORECASE,
)

_one_reader = threading.Lock()  # one page at a time, so we stay polite
_fetcher = None                 # made at the first question
_not_found = {}                 # topic -> when we looked
_meanings = {}                  # topic -> ["Mercury (planet)", "Mercury (element)", ...]


# ---------- What is the question about? ----------

def _tidy(query):
    return " ".join((query or "").split()).rstrip("?!. ")


def wanted_fact(query):
    """Return the fact somebody asks for: "age" for "how old is Messi". None if it is no such question."""
    return read_question(_tidy(query))[1]


def find_topic(query):
    """Return the name in a query: "How old is Batman?" is about "Batman". None if it is not a name."""
    text = _tidy(query)
    if re.search(r'["“”<>\[\]{}|#/\\]|\b(?:OR|AND)\b', text) or find_instant(text):
        return None
    topic = read_question(text)[0] or _QUESTION.sub("", text)
    if not topic or len(topic) > 100 or len(topic.split()) > MAX_WORDS or not re.search(r"[^\W\d_]", topic):
        return None
    return None if topic.lower() in STOP_WORDS else topic


def find_alias(query):
    """Return the id of the page this name belongs to, or None."""
    topic = find_topic(query)
    row = db.session.query(Alias.page_id).join(Page, Page.id == Alias.page_id).filter(Alias.name == topic.lower()).first() if topic else None
    return row[0] if row else None


def can_learn(query):
    """Return True if it makes sense to look this up now."""
    topic = find_topic(query)
    if topic is None or topic.lower() in _meanings:
        return False
    return time.monotonic() - _not_found.get(topic.lower(), -FORGET_AFTER) >= FORGET_AFTER


def known_meanings(query):
    """Return the different things a word can mean, if we found that out before."""
    return _meanings.get((find_topic(query) or "").lower(), [])


def _names_to_try(topic):
    """Return [(name, is it the whole topic?)]. Wikipedia sees a difference between Babar_azam and Babar_Azam."""
    def big(words):
        return " ".join(
            word if word.lower() in STOP_WORDS and i else word[:1].upper() + word[1:] for i, word in enumerate(words)
        )

    words = topic.split()
    names = [(topic[:1].upper() + topic[1:], True), (big(words), True)]
    if re.search(r" (?:e|ul|al|o) ", topic, re.IGNORECASE):  # Quaid-e-Azam is written with lines
        names.insert(0, (re.sub(r"\b(E|Ul|Al|O)\b", lambda small: small[0].lower(), "-".join(big(words).split())), True))
    # "batman actors" has no article, but "Batman" has.
    important = [word for word in words if word.lower() not in STOP_WORDS]
    if len(important) > 1:
        names += [(big(important[:-1]), False), (big(important[1:]), False)]
    return list(dict(reversed(names)).items())[::-1][:MAX_TRIES]


# ---------- Reading ----------

def learn(query, try_parts=True):
    """Look up the topic. Return {"status", "title", "page_id"}.

    try_parts: if there is no article "Batman actors", is "Batman" good enough? Never for a
    question such as "how to make a door in Minecraft": an article about doors does not help.

    status is "found" (a page was saved, which does not mean that it answers the question),
    "meanings" (the word means many things), "nothing" or "busy".
    """
    topic = find_topic(query)
    if topic is None or not can_learn(query):
        return {"status": "meanings" if known_meanings(query) else "nothing"}
    if not _one_reader.acquire(timeout=WAIT_SECONDS):
        return {"status": "busy"}
    try_parts = try_parts and wanted_fact(query) != "nothing"
    try:
        # "cr7" has no article of its own, but we know that he is Cristiano Ronaldo.
        for name, whole in _names_to_try(other_name(topic) or topic):
            found = _read(name) if whole or try_parts else None
            if found is None:
                continue
            url, response, about = found
            if about["meanings"]:
                if not whole:
                    continue
                _meanings[topic.lower()] = about["meanings"]
                return {"status": "meanings"}
            page = _save(url, response)
            if page is None:
                return {"status": "busy"}
            if whole:
                _remember_name(topic, page.id)
            else:
                _not_found[topic.lower()] = time.monotonic()  # don't look for the whole topic again
            return {"status": "found", "title": page.title, "page_id": page.id}
        _not_found[topic.lower()] = time.monotonic()
        page_id = _similar_page(topic)
        if page_id:
            _remember_name(topic, page_id)
            return {"status": "found", "title": db.session.get(Page, page_id).title, "page_id": page_id}
        return {"status": "nothing"}
    finally:
        _one_reader.release()


def learn_more_in_background(app, page_id):
    """Read a few related pages too, so "batman" soon also finds Bill Finger and DC Comics."""

    def work():
        with app.app_context():
            for name in (db.session.get(Page, page_id).related or [])[:MORE_PAGES]:
                url = _address(name)
                if db.session.query(Page.id).filter_by(url=normalize_url(url, "")).first():
                    continue
                with _one_reader:
                    found = _read(name)
                    if found and not found[2]["meanings"]:
                        _save(found[0], found[1])

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


def simple_words(page_id):
    """Return the start of the same article in Simple English, or None if there is none."""
    page = db.session.get(Page, page_id)
    if page is None or "//en.wikipedia.org/" not in page.url:
        return None
    if not _one_reader.acquire(timeout=WAIT_SECONDS):
        return None
    try:
        found = _read(page.title, "simple")
    finally:
        _one_reader.release()
    summary = found[2]["summary"] if found and not found[2]["meanings"] else None
    return cut_sentences(summary) if summary else None


def _similar_page(topic):
    """Return the page whose title is nearly what was typed: "spidermn" is Spider-Man. None if there is none."""
    pages = {}
    for page_id, title in db.session.query(Page.id, Page.title).filter(Page.summary.isnot(None), Page.title.isnot(None)):
        pages.setdefault(title.lower(), page_id)
    close = difflib.get_close_matches(topic.lower(), pages, n=1, cutoff=0.85) if len(topic) > 4 else []
    return pages[close[0]] if close else None


def _address(name, language=None):
    language = language or ("ur" if is_urdu(name) else "en")
    return f"https://{language}.wikipedia.org/wiki/{quote(name.replace(' ', '_'), safe='()_,-.')}"


def _read(name, language=None):
    """Return (url, response, about) of one article, or None if there is no article with this name."""
    global _fetcher
    if _fetcher is None:
        _fetcher = PoliteFetcher(Config.CRAWL_DELAY)
    asked = _address(name, language)
    fetched = _fetcher.fetch(asked, Scope([asked]))
    if fetched is None:
        return None
    url, response = fetched
    return main_address(response.content, url), response, find_about(make_soup(response))


def _save(url, response):
    """Save the page and add it to the index. Return the page, or None if the index is busy."""
    address = normalize_url(url, "")
    save_page(None, address, 0, response, Scope([url]))
    page = db.session.query(Page).filter_by(url=address).one()
    # Pages we already have may link to this one.
    db.session.query(Link).filter_by(to_url=address).update({Link.to_page_id: page.id})
    db.session.commit()
    if not add_to_index(page.id):
        return None  # the page is saved, and the re-index that is running or the next one will add it
    logger.info("Learned about %s: %s", page.title, address)
    return page


def _remember_name(topic, page_id):
    alias = db.session.query(Alias).filter_by(name=topic.lower()).first()
    if alias is None:
        db.session.add(Alias(name=topic.lower(), page_id=page_id))
    else:
        alias.page_id = page_id
    db.session.commit()
