"""Remember what people searched for (Member C)."""
from app.models import Query, db


def save_search(query_text, results_count, user_id=None):
    """Save one search. user_id is empty when nobody is logged in."""
    db.session.add(Query(query_text=query_text, results_count=results_count, user_id=user_id))
    db.session.commit()


def get_history(user_id, limit=50):
    """Return this user's newest searches first."""
    rows = db.session.query(Query).filter_by(user_id=user_id).order_by(Query.id.desc()).limit(limit)
    return [
        {
            "query": row.query_text,
            "results_count": row.results_count,
            "created_at": row.created_at.isoformat(timespec="seconds") + "Z",  # Z means UTC
        }
        for row in rows
    ]


def clear_history(user_id):
    """Delete every search this user made."""
    db.session.query(Query).filter_by(user_id=user_id).delete()
    db.session.commit()


def get_popular(limit=10):
    """Return the most common searches. Python and python count as the same."""
    text = db.func.lower(Query.query_text)
    times = db.func.count(Query.id)
    rows = db.session.query(text, times).group_by(text).order_by(times.desc(), text).limit(limit)
    return [{"query": query, "times": count} for query, count in rows]
