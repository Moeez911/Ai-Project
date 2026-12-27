"""The parts behind the new design: website labels, related searches and the tabs."""
import pytest
from flask import render_template

from app.models import Page, db
from app.services import related_service
from app.services.indexer import rebuild_index
from app.services.search_service import search
from app.utils.site import site_info


def test_site_info():
    site = site_info("https://www.example.com/books/war%20and%20peace")
    assert site["name"] == "example.com"
    assert site["path"] == "books › war and peace"
    assert site["icon"] == "https://www.example.com/favicon.ico"
    assert site["letter"] == "E"
    assert site["tint"] == site_info("https://example.com/other")["tint"]


@pytest.fixture
def os_pages(app):
    """A few real-looking pages about operating systems and something else."""
    for number, (title, text, related) in enumerate([
        ("Virtual memory", "Virtual memory gives programs more memory.", ["Paging", "Computer", "Not saved"]),
        ("Paging", "Paging moves memory to the disk.", []),
        ("Computer memory", "Memory keeps data.", []),
        ("Pizza", "Pizza has no memory.", []),
    ], start=1):
        db.session.add(Page(id=number, url=f"http://{number}.test/", title=title, content=text, related=related))
    db.session.commit()
    rebuild_index()


def test_related_searches_are_names_of_real_pages(os_pages):
    found = [result["page_id"] for result in search("virtual memory")["results"]] + [2, 3, 4]
    related = related_service.related_searches("virtual memory", found)
    assert related == ["Paging", "Computer memory"]  # not "Not saved", not "Pizza", and no glued words
    assert all(search(text)["total"] for text in related)


def test_related_searches_are_on_the_results_page(app, os_pages):
    assert ">Paging</a>" in app.test_client().get("/search?q=virtual+memory").text


def test_search_without_results_has_no_related_searches(app):
    assert related_service.related_searches("nothing", []) == []


@pytest.mark.parametrize("template, result", [
    ("images.html", {"image_url": "http://a.test/x.png", "alt": "<b>cat</b>", "page_title": "Cats"}),
    ("videos.html", {"video_url": "http://a.test/x.mp4", "embed_url": None, "thumbnail_url": None,
                     "title": "<b>cat</b>", "page_title": "Cats", "provider": "File"}),
])
def test_images_and_videos_pages(app, template, result):
    answer = {"results": [{**result, "page_url": "http://a.test/"}], "total": 1, "suggestion": None,
              "took_ms": 5, "partial": True}
    with app.test_request_context("/"):
        html = render_template(template, query="cat", answer=answer, page=1, last_page=1, buttons=[1])
    assert html.count("<figure") == 1
    assert "&lt;b&gt;cat" in html and "<b>cat" not in html  # text from a website cannot become HTML
    assert "Nothing has all your words" in html
