"""Related searches, shown below the results (Member C).

Every one is the name of something real: a page we have that is about nearly the same thing. We
never glue a word to what was typed, and never say that something is popular.
"""
from app.models import Page, db
from app.services.text_processing import tokenize
from app.services.topics import subject_of
from app.services.understand import understand

MAX_LETTERS = 60
PAGES_TO_READ = 30


def related_searches(query, page_ids, limit=6):
    """Return at most `limit` names. page_ids are the results, best first.

    First come the things that the best pages link to in their first lines, if we have a page
    about them. Then the titles of other results that share a word with the query.
    """
    understood = understand(query)
    typed = {term for group in understood.groups for term in group.all_terms()}
    if not typed or not page_ids:
        return []
    rows = db.session.query(Page.id, Page.title, Page.url, Page.related).filter(Page.id.in_(page_ids[:PAGES_TO_READ]))
    pages = {row.id: row for row in rows}
    best = [pages[page_id] for page_id in page_ids[:PAGES_TO_READ] if page_id in pages]

    linked = []
    for page in best[:3]:
        if typed & set(tokenize(page.title)):  # the page is about it, and does not only mention it
            linked += page.related or []
    titles = [
        page.title for page in best
        if page.title and typed & set(tokenize(page.title)) and _fits_subject(page.url, typed)
    ]
    # Take turns, so that both kinds have a chance.
    names = [name for pair in zip(_we_have(linked)[:limit] + [None] * limit, titles + [None] * limit) for name in pair if name]

    seen, chosen = {frozenset(typed), frozenset(tokenize(query))}, []
    for name in names:
        words = frozenset(tokenize(name))
        if words and words not in seen and len(name) <= MAX_LETTERS:
            seen.add(words)
            chosen.append(name)
    return chosen[:limit]


def _fits_subject(url, typed):
    """A page of the Python manual is only related if somebody asked about Python."""
    subject = set(tokenize(subject_of(url)))
    return not subject or bool(subject & typed)


def _we_have(names):
    """Keep the names of which we have a page, so that every related search finds something."""
    names = list(dict.fromkeys(names))[:60]
    known = {title for (title,) in db.session.query(Page.title).filter(Page.title.in_(names))}
    return [name for name in names if name in known]
