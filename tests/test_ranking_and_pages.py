"""Rare words, words side by side, different websites, no doubles, and pages that stay the same."""
import pytest

from app.models import Page, db
from app.services import ranking
from app.services.indexer import add_to_index, rebuild_index
from app.services.search_service import _title_extras, _title_stems, make_snippet, page_snippet, search
from app.services.text_processing import tokenize

LONG = "python is a language that many people like to use for their work and their hobby " * 6


def save(*pages):
    for number, (url, title, content) in enumerate(pages, start=1):
        db.session.add(Page(id=number, url=url, title=title, content=content))
    db.session.commit()
    rebuild_index()


def found(query, **options):
    return [result["page_id"] for result in search(query, **options)["results"]]


def test_c_plus_plus_is_a_word():
    assert tokenize("C++ and C#") == ["cpp", "csharp"]
    assert tokenize("C++11 pointers") == ["cpp", "11", "pointer"]


def test_a_rare_word_says_more_than_a_common_one(app):
    save(*[(f"https://{n}.test/", f"Page {n}", "door handle wall") for n in range(1, 9)], ("https://9.test/", "Page 9", "minecraft blocks"))
    # Nobody has both words. The pages with only "door" are not about Minecraft at all.
    answer = search("minecraft door handles wall paint")
    assert 9 not in [result["page_id"] for result in answer["results"]]
    assert found("minecraft door") == [9]


def test_words_side_by_side_come_first(app):
    far = "virtual " + "filler " * 40 + "memory"
    save(("https://a.test/", "A", far + " other"), ("https://b.test/", "B", "virtual memory " + "filler " * 40 + "other"))
    assert found("virtual memory") == [2, 1]


def test_closeness():
    typed = {"virtual": 0, "memori": 1}
    assert ranking.closeness({"virtual": [5], "memori": [6]}, typed) == 1
    assert ranking.closeness({"virtual": [5, 90], "memori": [94]}, typed) == pytest.approx(2 / 5)
    assert ranking.closeness({"virtual": [5]}, typed) == 0


@pytest.mark.parametrize("host, domain", [
    ("docs.python.org", "python.org"), ("bbc.co.uk", "bbc.co.uk"), ("news.bbc.co.uk", "bbc.co.uk"), ("dawn.com", "dawn.com"), ("localhost", "localhost"),
])
def test_domain_of(host, domain):
    assert ranking.domain_of(host) == domain


def test_one_website_has_at_most_two_places_in_the_first_ten(app):
    save(
        *[(f"https://{part}.big.test/{n}", "Python", f"python code number{n}") for n, part in enumerate("abcdef", start=1)],
        ("https://small.org/", "Python", "python code"), ("https://other.net/", "Python", "python code too"),
    )
    first, second = search("python"), search("python", page=2)
    hosts = [ranking.domain_of(result["host"]) for result in first["results"]]
    assert hosts.count("big.test") == 2 and len(hosts) == 4  # not filled up to ten
    assert first["total"] == 8 and first["last_page"] == 2
    ids = [result["page_id"] for answer in (first, second) for result in answer["results"]]
    assert sorted(ids) == list(range(1, 9))  # every page once
    assert len(found("python", site="a.big.test")) == 1


def test_the_same_page_is_shown_once(app):
    save(
        ("https://www.a.test/x/index.html", "One", "python one"), ("http://a.test/x", "Two", "python two"),
        ("https://b.test/", "Copy", LONG), ("https://c.test/", "Copy again", LONG),
        ("https://en.wikipedia.org/wiki/Python", "Python", "python snake a"), ("https://simple.wikipedia.org/wiki/Python", "Python", "python snake b"),
    )
    assert search("python")["total"] == 3


def test_page_two_does_not_change_when_the_robot_saves_a_page(app, monkeypatch):
    monkeypatch.setattr(ranking, "PER_DOMAIN", 10)
    save(*[(f"https://{n}.test/", "Text", "python " * (30 - n) + f"code{n}") for n in range(1, 26)])
    first = search("python")
    before = found("python", page=2, snapshot=first["snapshot"])
    db.session.add(Page(id=99, url="https://new.test/", title="Python", content="python"))
    db.session.commit()
    add_to_index(99)
    assert found("python", page=2, snapshot=first["snapshot"]) == before
    assert found("python")[0] == 99  # a new search does see it
    assert found("other", snapshot=first["snapshot"]) == []  # the name only works for its own search
    assert len(found("python", page=2, snapshot="nonsense")) == 10


def test_deleted_pages_do_not_break_page_two(app):
    save(*[(f"https://a.test/{n}", "Text", f"python {n}") for n in range(1, 13)])
    first = search("python")
    db.session.query(Page).filter_by(id=12).delete()
    db.session.commit()
    assert found("python", page=2, snapshot=first["snapshot"]) == [11]


def test_the_snippet_has_as_many_query_words_as_possible():
    text = "memory " + "filler " * 60 + "End. Virtual memory is an idea. " + "filler " * 60
    assert make_snippet(text, {"virtual", "memori"}).startswith("... Virtual memory is an idea.")


def test_a_heading_on_the_page_counts_like_a_small_title(app):
    text = "python file read text words in this line are about many things."
    save(
        ("https://a.test/", "Words", text + "\nNothing here either."),
        ("https://b.test/", "Input", text + "\nReading text files\nNothing here either."),
        ("https://c.test/", "Glossary", text + "\n" + "\n".join(f"text file {n}" for n in range(80))),
    )
    assert found("read text file")[0] == 2


def test_words_that_only_say_the_kind_do_not_make_a_title_longer():
    assert _title_stems("stopPropagation() method") == ("stop", "propag", "method")
    assert _title_stems("YouTube") == ("youtub",)
    assert _title_extras("Synchronization (computer science)") == {"comput", "scienc"}
    assert _title_extras("Git - Rebasing") == frozenset()  # here the last word is the name
    assert "learn" in _title_extras("Event bubbling - Learn web development")


def test_the_snippet_shows_the_thing_and_not_only_the_verb():
    page = Page(summary="They make and create and craft many things.", content="Many things here. " * 20 + "They can be crafted into doors.")
    assert "doors" in page_snippet(page, {"make": "make", "craft": "make", "creat": "make", "door": "door"}, {"make"})
