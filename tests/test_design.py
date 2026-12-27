"""The parts behind the new design: website labels, related searches and the tabs."""
import pytest
from flask import render_template

from app.services import related_service
from app.services.search_service import search
from app.utils.site import site_info


def test_site_info():
    site = site_info("https://www.example.com/books/war%20and%20peace")
    assert site["name"] == "example.com"
    assert site["path"] == "books › war and peace"
    assert site["icon"] == "https://www.example.com/favicon.ico"
    assert site["letter"] == "E"
    assert site["tint"] == site_info("https://example.com/other")["tint"]


def test_related_searches_always_find_something(app, add_pages):
    add_pages("python snake jungle", "python snake code", "java coffee beans")
    related = related_service.related_searches("python", [result["page_id"] for result in search("python")["results"]])
    assert related[0] == "python snake"
    assert not any("java" in text or "coffee" in text for text in related)
    assert all(search(text)["total"] for text in related)


def test_words_on_every_result_are_not_related_searches(app, add_pages):
    add_pages(*[f"python menu {word}" for word in ("lists", "lists", "loops", "files", "tests")], "java")
    related = related_service.related_searches("python", [1, 2, 3, 4, 5])
    assert "python menu" not in related
    assert related[0] == "python lists"


def test_related_searches_are_on_the_results_page(app, add_pages):
    add_pages("python snake", "python snake")
    page = app.test_client().get("/search?q=python").text
    assert 'href="/search?q=python+snake"' in page or 'href="/search?q=python%20snake"' in page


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
