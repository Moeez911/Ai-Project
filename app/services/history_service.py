"""Remember what people searched for (Member C).

A person who is logged in can switch this off, take out one search, or empty the whole list.
Nobody ever sees the searches of somebody else.
"""
from app.models import Query, db

CATEGORIES = ("all", "images", "videos")
ENOUGH_PEOPLE = 3  # a search is only suggested to others after this many different people made it


def save_search(query_text, results_count, user=None, category="all"):
    """Save one search. `user` is None when nobody is logged in."""
    if user is not None and user.save_history is False:
        return
    db.session.add(Query(
        query_text=query_text, results_count=results_count, user_id=user.id if user else None, category=category,
    ))
    db.session.commit()


def get_history(user_id, limit=50):
    """Return this user's newest searches first."""
    rows = db.session.query(Query).filter_by(user_id=user_id).order_by(Query.id.desc()).limit(limit)
    return [
        {
            "id": row.id,
            "query": row.query_text,
            "category": row.category or "all",  # empty in rows from before we had images here
            "results_count": row.results_count,
            "created_at": row.created_at.isoformat(timespec="seconds") + "Z",  # Z means UTC
        }
        for row in rows
    ]


def clear_history(user_id):
    """Delete every search this user made."""
    db.session.query(Query).filter_by(user_id=user_id).delete()
    db.session.commit()


def delete_search(user_id, search_id):
    """Delete one search. Return False if this user has no such search."""
    deleted = db.session.query(Query).filter_by(user_id=user_id, id=search_id).delete()
    db.session.commit()
    return bool(deleted)


def set_saving(user, on):
    """Switch the history of this user on or off. What was saved stays until they clear it."""
    user.save_history = bool(on)
    db.session.commit()


def own_searches(user_id, letters, limit=3):
    """Return this user's own earlier searches that start with these letters, newest first."""
    text = db.func.lower(Query.query_text)
    rows = (
        db.session.query(db.func.max(Query.query_text))
        .filter(Query.user_id == user_id, text.startswith(letters.lower(), autoescape=True))
        .group_by(text).order_by(db.func.max(Query.id).desc()).limit(limit)
    )
    return [query for (query,) in rows]


def common_searches(letters, limit=3):
    """Return searches that start with these letters and that found something for several people.

    Only searches of logged-in people count, because only those can be told apart. So one person
    who types a private thing ten times never puts it on somebody else's screen.
    """
    text = db.func.lower(Query.query_text)
    people = db.func.count(db.distinct(Query.user_id))
    rows = (
        db.session.query(text)
        .filter(Query.user_id.isnot(None), Query.results_count > 0, text.startswith(letters.lower(), autoescape=True))
        .group_by(text).having(people >= ENOUGH_PEOPLE).order_by(people.desc(), text).limit(limit)
    )
    return [query for (query,) in rows]


def get_popular(limit=10):
    """Return the most common searches, for the admin. Python and python count as the same."""
    text = db.func.lower(Query.query_text)
    times = db.func.count(Query.id)
    rows = db.session.query(text, times).group_by(text).order_by(times.desc(), text).limit(limit)
    return [{"query": query, "times": count} for query, count in rows]
