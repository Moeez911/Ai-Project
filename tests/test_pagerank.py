import pytest

from app.models import Link, Page, db
from app.services.pagerank import calculate_scores, compute_pagerank


def test_four_page_graph_sums_to_1_and_most_linked_page_wins(app):
    for page_id in (1, 2, 3, 4):
        db.session.add(Page(id=page_id, url=f"http://test/{page_id}"))
    # Everybody links to page 3. Page 4 links to nobody, so it is dangling.
    for source, target in [(1, 2), (1, 3), (2, 3), (3, 1), (3, 4)]:
        db.session.add(Link(from_page_id=source, to_url=f"http://test/{target}", to_page_id=target))
    db.session.commit()

    scores = compute_pagerank()
    assert sum(scores.values()) == pytest.approx(1)
    assert max(scores, key=scores.get) == 3
    assert db.session.get(Page, 3).pagerank == pytest.approx(scores[3])


def test_scores_match_a_graph_worked_out_by_hand():
    # 1 -> 2 and 2 is dangling. With d = 0.85: a = 0.075 + 0.425b, b = a + 0.85a, a + b = 1
    scores = calculate_scores([1, 2], {(1, 2)}, max_iter=200, tol=1e-12)
    assert scores[1] == pytest.approx(1 / 2.85)
    assert scores[2] == pytest.approx(1.85 / 2.85)


def test_no_pages_gives_no_scores(app):
    assert compute_pagerank() == {}
