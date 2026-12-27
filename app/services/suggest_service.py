"""Suggestions while somebody types (Member B). It runs on every letter, so it must be quick."""
from app.models import Media, Page, db
from app.services import history_service
from app.services.famous_sites import read_sites
from app.services.instant import find_instant
from app.services.media_search import first_images
from app.services.topics import host_of

MAX_SUGGESTIONS = 8
MAX_SITES = 2
MAX_IMAGES = 1


def get_suggestions(typed, user=None):
    """Return at most 8 dicts with kind, title, url, image and host.

    The first is always a search for exactly what was typed. Then come a sum, a famous website,
    searches (kind "query") and pages. Only this person's own searches and searches that
    several people made are used, see history_service.py.
    """
    typed = " ".join((typed or "").split())
    if not typed:
        return []
    found = [_item("search", typed, None)] + _instant(typed) + _sites(typed) + _searches(typed, user)
    images = _images(typed) if len(typed) > 2 else []
    room = max(MAX_SUGGESTIONS - len(found) - len(images), 0)
    known = {item["url"].rstrip("/") for item in found if item["url"]}
    return (found + _pages(typed, room, known) + images)[:MAX_SUGGESTIONS]


def _searches(typed, user):
    own = history_service.own_searches(user.id, typed) if user and user.save_history is not False else []
    names = {}
    for kind, queries in (("history", own), ("query", history_service.common_searches(typed))):
        for query in queries:
            if query.lower() != typed.lower():
                names.setdefault(query.lower(), _item(kind, query, None))
    return list(names.values())[:3]


def _instant(typed):
    answer = find_instant(typed)
    if answer is None:
        return []
    return [_item("instant", f"{answer['input']} = {answer['result']}", None)]


def _sites(typed):
    """Famous websites whose name, a word of the name or address starts with the letters."""
    letters = typed.lower()
    found = []
    for url, name, _ in read_sites():
        words = name.lower().replace("(", "").split()
        if name.lower().startswith(letters) or host_of(url).startswith(letters):
            found.append((0, len(name), url, name))
        elif any(word.startswith(letters) for word in words):
            found.append((1, len(name), url, name))
    return [_item("site", name, url) for _, _, url, name in sorted(found)[:MAX_SITES]]


def _pages(typed, room, known):
    """Pages whose title starts with the letters, then pages with a word that does."""
    title = db.func.lower(Page.title)
    letters = typed.lower()
    starts = title.startswith(letters, autoescape=True)
    rows = (
        db.session.query(Page.id, Page.title, Page.url)
        .filter(starts | title.contains(" " + letters, autoescape=True))
        .order_by(starts.desc(), (title == letters).desc(), Page.pagerank.desc(), Page.id)
        .limit(room + len(known) + 10)
        .all()
    )
    chosen, titles = [], set()
    for page_id, name, url in rows:
        if url.rstrip("/") not in known and name.lower() not in titles and len(chosen) < room:
            titles.add(name.lower())
            chosen.append((page_id, name, url))
    pictures = first_images([page_id for page_id, _, _ in chosen])
    return [_item("page", name, url, pictures.get(page_id)) for page_id, name, url in chosen]


def _images(typed):
    rows = (
        db.session.query(Media.url, Media.caption, Page.url)
        .join(Media.page)
        .filter(Media.kind == "image", db.func.lower(Media.caption).startswith(typed.lower(), autoescape=True))
        .order_by(db.func.length(Media.caption), Media.id)
        .limit(4 * MAX_IMAGES)
    )
    best = {}  # the same picture can be on many pages
    for picture, caption, page_url in rows:
        best.setdefault(caption.lower(), _item("image", caption, page_url, picture))
    return list(best.values())[:MAX_IMAGES]


def _item(kind, title, url, image=None):
    return {"kind": kind, "title": title, "url": url, "image": image, "host": host_of(url) if url else None}
