"""PageRank (Member A): a page is important if important pages link to it."""
import logging

from app.models import Link, Page, db

logger = logging.getLogger(__name__)


def calculate_scores(page_ids, edges, damping=0.85, max_iter=50, tol=1e-6):
    """Return {page_id: score}. edges is a set of (from_page_id, to_page_id)."""
    total = len(page_ids)
    if total == 0:
        return {}

    links_from = {page_id: [] for page_id in page_ids}
    for source, target in edges:
        if source != target:  # a page cannot vote for itself
            links_from[source].append(target)

    scores = dict.fromkeys(page_ids, 1 / total)
    for round_number in range(1, max_iter + 1):
        # Dangling pages link to nobody, so they share their score with everybody.
        dangling = sum(scores[page_id] for page_id, targets in links_from.items() if not targets)
        base = (1 - damping) / total + damping * dangling / total

        new_scores = dict.fromkeys(page_ids, base)
        for source, targets in links_from.items():
            for target in targets:
                new_scores[target] += damping * scores[source] / len(targets)

        change = sum(abs(new_scores[page_id] - scores[page_id]) for page_id in page_ids)
        scores = new_scores
        if change < tol:
            break
    logger.info("PageRank: %s pages, %s rounds, last change %.1e", total, round_number, change)
    return scores


def compute_pagerank(damping=0.85, max_iter=50, tol=1e-6):
    """Save pages.pagerank and return a dict of page_id to score."""
    page_ids = [page_id for (page_id,) in db.session.query(Page.id)]
    rows = db.session.query(Link.from_page_id, Link.to_page_id).filter(Link.to_page_id.isnot(None))
    edges = {(source, target) for source, target in rows}

    scores = calculate_scores(page_ids, edges, damping, max_iter, tol)
    db.session.bulk_update_mappings(
        Page, [{"id": page_id, "pagerank": score} for page_id, score in scores.items()]
    )
    db.session.commit()
    return scores
