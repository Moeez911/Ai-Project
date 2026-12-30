"""The new parts of the result page: answers, reasons, filters, rows and help when nothing is found."""
from flask import g, render_template

from app.services import auth_service, history_service
from app.services.elsewhere import links
from app.utils.highlight import highlight

RESULT = {
    "page_id": 1, "url": "https://nasa.gov/moon", "title": "The <Moon>", "snippet": "moon rocks", "score": 0.9,
    "thumbnail": None,
    "why": {
        "matched": [{"word": "moon", "count": 1, "meaning_of": None}, {"word": "lunar", "count": 2, "meaning_of": "moon"}],
        "parts": [{"label": "Words", "points": 0.7}, {"label": "Links", "points": 0.2}],
        "held_back": None,
    },
}
PANEL = {"searches": [], "other_ways": [], "sites": []}


def show(app, answer, **extra):
    answer = {"results": [], "total": 0, "suggestion": None, "took_ms": 5, **answer}
    values = {"query": "moon", "page": 1, "last_page": 1, "buttons": [1], "panel": PANEL,
              "images": [], "videos": [], "site": None, "topic": None, **extra}
    with app.test_request_context("/search?q=moon"):
        g.user = None
        return " ".join(render_template("results.html", answer=answer, highlight=highlight, **values).split())


def test_a_result_explains_its_score(app):
    page = show(app, {"results": [RESULT], "total": 1})
    assert "is on the page 1 time," in page
    assert "is on the page 2 times (it means the same as moon)." in page
    assert "+0.7000" in page and "0.9000" in page
    assert "&lt;" in page and "<Moon>" not in page


def test_answers_above_the_results(app):
    quick = {"title": "Moon", "text": "The <b>Moon</b> goes around the Earth.", "image": None, "url": "https://nasa.gov/moon"}
    page = show(app, {"results": [RESULT], "total": 1, "quick": quick,
                      "instant": {"kind": "sum", "input": "2 + 2", "result": "4"}})
    assert "2 + 2 =" in page and "<strong>4</strong>" in page
    assert "The &lt;b&gt;Moon" in page


def test_filters_keep_each_other_and_the_page_links(app):
    filters = {"sites": [{"value": "nasa.gov", "label": "nasa.gov", "count": 3}, {"value": "bbc.com", "label": "bbc.com", "count": 1}],
               "topics": [{"value": "space", "label": "Space", "count": 4}]}
    page = show(app, {"results": [RESULT], "total": 11, "filters": filters}, topic="space", last_page=2, buttons=[1, 2])
    assert 'href="/search?q=moon&amp;site=nasa.gov&amp;topic=space"' in page
    assert 'href="/search?q=moon"' in page  # a click on the chosen topic switches it off
    assert 'rel="next" href="/search?q=moon&amp;page=2&amp;topic=space"' in page


def test_nothing_found_helps_people_on(app):
    closest = {**RESULT, "why": None}
    page = show(app, {"similar": ["moon landing"], "closest": [closest], "state": "none", "nearest": closest}, elsewhere=links("a & b"))
    assert "We don&#39;t have a guide for this yet." in page or "We don't have a guide for this yet." in page
    assert "https://en.wikipedia.org/w/index.php?search=a+%26+b" in page  # written safely for an address
    assert "https://www.youtube.com/results?search_query=a+%26+b" in page and "https://www.google.com/search?q=a+%26+b" in page
    assert ">moon landing</a>" not in page  # we never recommend a search
    assert "The closest pages" in page and page.count("<article") == 1
    assert "Suggest a site" in page


def test_a_sum_without_pages_is_not_an_empty_search(app):
    page = show(app, {"instant": {"kind": "sum", "input": "2 + 2", "result": "4"}})
    assert "have a guide" not in page


def test_people_can_clear_their_history(app):
    client = app.test_client()
    assert client.post("/history/clear").status_code == 302  # to the login page
    for name in ("sara", "omar"):
        history_service.save_search("python", 1, auth_service.register(name, "secret1"))
    client.post("/login", data={"username": "sara", "password": "secret1"})
    client.post("/history/clear")
    assert history_service.get_history(1) == []
    assert len(history_service.get_history(2)) == 1
