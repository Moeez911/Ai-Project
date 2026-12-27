"""The real text of a page, and taking the practice shop out of the database."""
import importlib.util
import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from app import create_app
from app.models import Alias, Link, Media, MediaPosting, Page, Posting, Query, SavedSite, db
from app.services.crawl_plan import DEFAULT_SEEDS
from app.services.crawler import create_job, is_search_page, parse_page, sent_on_to
from app.services.indexer import rebuild_index
from app.services.page_facts import find_about

HTML = """
<html><head><title>Change default apps - Example Help</title><meta property="og:site_name" content="Example Help"></head><body>
<nav>Menu Home</nav><div role="banner">Buy now</div>
<main>
  <div class="hatnote">Not to be confused with something</div>
  <aside>Popular pages</aside><p>Share</p>
  <p>You can choose which <b>app</b> opens a file<sup class="reference">[1]</sup>, and this page tells you how to do that.</p>
  <h2>Steps</h2><ol><li>Open Settings.</li><li>Select Apps.</li></ol>
  <div class="ambox">This article needs more sources</div><p style="display: none">secret words</p>
  <img src="/a.png" width="300" alt="The Settings window">
</main><footer>Copyright</footer></body></html>"""


def read(html, url="https://help.example.com/x"):
    soup = BeautifulSoup(html, "html.parser")
    about = find_about(soup)
    return about, *parse_page(soup, url)


def test_only_the_real_text_is_kept():
    about, title, text, links, media = read(HTML)
    assert title == "Change default apps"
    assert text.split("\n")[1:] == [
        "You can choose which app opens a file, and this page tells you how to do that.", "Steps", "Open Settings.", "Select Apps.",
    ]
    assert about["summary"] == "You can choose which app opens a file, and this page tells you how to do that."
    assert (media[0]["caption"], media[0]["context"]) == ("The Settings window", "Steps")


def test_a_page_without_a_start_gets_no_summary():
    about, title, text, *_ = read("<html><title>List</title><body><ul><li><a href='/a'>One</a></li><li>Two</li></ul></body></html>")
    assert about["summary"] is None and title == "List" and "Two" in text


def test_a_page_that_does_not_say_what_its_main_part_is():
    long = "This is a long real sentence about the subject of this page, with enough words. " * 2
    _, _, text, *_ = read(f"<body><div id='menu'><a href='/'>Home</a> <a href='/b'>Shop</a></div><div><p>{long}</p><p>{long}</p></div></body>")
    assert "Shop" not in text and text.startswith("This is a long")


def test_the_facts_box_goes_to_the_end():
    html = """<div id="mw-content-text"><table class="infobox"><tr><th>Born</th><td>1985</td></tr></table>
              <p>Somebody is a person who is known for many different things.</p></div>"""
    assert read(html)[2].split("\n") == ["Somebody is a person who is known for many different things.", "Born 1985"]


def test_a_book_on_a_wiki():
    about, title, text, *_ = read(
        """<html><head><title>Minecraft/Planks - Wikibooks, open books for an open world</title></head><body><div id="mw-content-text">
        <p><a href="/wiki/Blocks">Blocks</a> | <a href="/wiki/Items">Items</a></p><p>Planks are <a href="/wiki/Wood">wood</a>.</p></div></body></html>""",
        "https://en.wikibooks.org/wiki/Minecraft/Planks",
    )
    assert title == "Planks (Minecraft)" and text == about["summary"] == "Planks are wood."


def test_a_page_that_only_sends_you_on_is_not_saved():
    html = b'<title>Redirecting</title><meta http-equiv="refresh" content="0; url=/book/Rebasing">'
    assert sent_on_to(html, "https://git.test/book/ch03") == "https://git.test/book/Rebasing"
    assert sent_on_to(b"<title>Rebasing</title>", "https://git.test/book/Rebasing") is None
    assert sent_on_to(html, "https://git.test/book/Rebasing") is None  # it only reloads itself


def test_practice_sites_and_word_lists_are_not_crawled(app):
    for url in ("https://books.toscrape.com/", "http://www.quotes.toscrape.com/page/2"):
        with pytest.raises(ValueError, match="practice website"):
            create_job(url)
    assert not any("toscrape" in seed for seed in DEFAULT_SEEDS)
    assert is_search_page("https://docs.python.org/3/genindex-A.html")


@pytest.fixture
def cleaner():
    path = Path(__file__).parent.parent / "scripts" / "clean_practice_pages.py"
    spec = importlib.util.spec_from_file_location("clean_practice_pages", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_cleanup(tmp_path, monkeypatch, capsys, cleaner):
    file = tmp_path / "search.db"
    settings = {"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{file.as_posix()}"}
    monkeypatch.setattr(cleaner, "create_app", lambda: create_app(settings))
    with create_app(settings).app_context():
        db.session.add_all([
            Page(id=1, url="https://books.toscrape.com/a", title="Shop", content="made up book"),
            Page(id=2, url="https://real.test/books.toscrape.com", title="Real", content="a real book"),  # only looks like it
            Link(from_page_id=1, to_url="https://real.test/"), Link(from_page_id=2, to_url="https://books.toscrape.com/a", to_page_id=1),
            Media(page_id=1, kind="image", url="https://books.toscrape.com/a.jpg", caption="book"), Alias(name="shop", page_id=1),
            Query(query_text="book"), SavedSite(url="https://books.toscrape.com", name="mine", visitor="x"),
        ])
        db.session.commit()
        rebuild_index()

    monkeypatch.setattr(sys, "argv", ["clean"])
    cleaner.main()
    assert "1 of 2 pages are practice pages" in capsys.readouterr().out
    assert len(list(tmp_path.glob("*.db"))) == 1  # only counted: no backup, nothing deleted

    monkeypatch.setattr(sys, "argv", ["clean", "--delete"])
    cleaner.main()
    cleaner.main()  # twice is fine
    assert "Nothing to clean" in capsys.readouterr().out
    assert len(list(tmp_path.glob("*backup*.db"))) == 1
    with create_app(settings).app_context():
        assert [page.id for page in db.session.query(Page)] == [2]
        assert db.session.query(Media).count() == db.session.query(MediaPosting).count() == db.session.query(Alias).count() == 0
        assert {row.page_id for row in db.session.query(Posting)} == {2}
        assert [link.to_page_id for link in db.session.query(Link)] == [None]
        assert db.session.query(Query).count() == db.session.query(SavedSite).count() == 1  # people's own things stay
        db.session.remove()
        db.engine.dispose()
