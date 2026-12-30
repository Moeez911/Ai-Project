"""The parts behind the new design: website labels, pictures and videos."""
import pytest
from flask import render_template

from app.utils.site import site_info


def test_site_info():
    site = site_info("https://www.example.com/books/war%20and%20peace")
    assert site["name"] == "example.com"
    assert site["path"] == "books › war and peace"
    assert site["icon"] == "https://www.example.com/favicon.ico"
    assert site["letter"] == "E"
    assert site["tint"] == site_info("https://example.com/other")["tint"]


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
