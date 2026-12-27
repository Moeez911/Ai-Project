"""Tests for suggestions, quick answers, filters, synonyms, sums and Urdu."""
import pytest

from app.models import Media, Page, Query, db
from app.services.indexer import rebuild_index
from app.services.instant import find_instant
from app.services.quick_answer import first_sentences
from app.services.search_service import search
from app.services.spelling import suggest
from app.services.suggest_service import get_suggestions
from app.services.text_processing import tokenize

WIKI = "https://simple.wikipedia.org/wiki/"


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def pages(app):
    db.session.add_all([
        Page(id=1, url=WIKI + "Lahore", title="Lahore",
             content="Lahore Fort at night Lahore (Urdu: لاہور) is a city in Pakistan. It has a car museum."),
        Page(id=2, url=WIKI + "Automobile", title="Automobile",
             content="A car, or an automobile, is a motor vehicle with wheels."),
        Page(id=3, url="https://www.nasa.gov/moon", title="Moon base", content="Rockets, cars and automobile parts"),
        Page(id=4, url="https://ur.wikipedia.org/wiki/x", title="لاہور", content="لاہور پاکستان کا ایک بڑا شہر ہے۔"),
        Media(page_id=1, kind="image", url="https://img.test/fort.jpg", caption="Lahore Fort"),
    ])
    db.session.commit()
    rebuild_index()


# ---------- Suggestions ----------

def test_suggestions_have_websites_pages_and_pictures(pages, client):
    first, second = client.get("/api/suggest?q=you").json["suggestions"][:2]
    assert (first["kind"], first["title"]) == ("search", "you")  # what was typed always comes first
    assert (second["kind"], second["title"]) == ("site", "YouTube")
    found = client.get("/api/suggest?q=LAH").json["suggestions"]
    assert {(item["kind"], item["title"]) for item in found} >= {("page", "Lahore"), ("image", "Lahore Fort")}
    assert get_suggestions("2+3")[1]["title"] == "2+3 = 5"


def test_suggestions_are_not_history_and_empty_is_fine(pages, client):
    for typed in ("", "  ", "%", "_", "'", "x" * 5000):
        assert client.get("/api/suggest", query_string={"q": typed}).status_code == 200
    assert client.get("/api/suggest").json == {"suggestions": []}
    assert [item["kind"] for item in get_suggestions("%")] == ["search"]
    assert db.session.query(Query).count() == 0


# ---------- Quick answer, reasons, preview ----------

def test_quick_answer_comes_from_the_page_with_that_title(pages):
    quick = search("lahore")["quick"]
    assert quick["text"].startswith("Lahore (Urdu: لاہور) is a city in Pakistan.")
    assert (quick["url"], quick["image"]) == (WIKI + "Lahore", "https://img.test/fort.jpg")
    assert search("moon base")["quick"] is None  # not a page we take answers from
    assert search("museum")["quick"] is None  # no page is called that


@pytest.mark.parametrize("title, content, start", [
    ("Black hole", "The black hole was the first to be seen. A black hole is an object in space.", "A black hole is an"),
    ("Albert Einstein", "Albert Einstein in 1947 Albert Einstein (1879 – 1955) was a scientist.", "Albert Einstein (1879"),
    ("Elon Musk", "Born June 28 Elon Reeve Musk (born 1971) is a businessman.", "Elon Reeve Musk"),
    ("Automobile", "automobiles A car, or an automobile, is a motor vehicle.", "A car, or an"),
    ("Moon", "Moon phases. The Moon, also known as Luna, is Earth 's only moon.", "The Moon, also"),
])
def test_the_answer_starts_at_the_real_sentence(title, content, start):
    assert first_sentences(title, content).startswith(start)


def test_no_answer_is_better_than_a_wrong_one():
    assert first_sentences("Imran Khan", "Later Imran Khan was arrested.") is None
    assert first_sentences("", "") is None
    assert first_sentences("C++ (", "C++ ( is broken") is None


def test_the_reasons_add_up_to_the_score(pages):
    result = search("car")["results"][0]
    assert sum(part["points"] for part in result["why"]["parts"]) == pytest.approx(result["score"], abs=0.001)
    assert {"word": "automobile", "count": 3, "meaning_of": "car"} in result["why"]["matched"]


def test_preview(pages, client):
    preview = client.get("/api/preview/1").json
    assert (preview["title"], preview["host"]) == ("Lahore", "simple.wikipedia.org")
    assert "car museum" in preview["text"]
    assert client.get("/api/preview/99").status_code == 404


# ---------- Synonyms, filters, nothing found ----------

def test_a_synonym_finds_pages_but_a_phrase_does_not(pages):
    answer = search("car")
    assert answer["results"][0]["title"] == "Automobile"
    assert answer["synonyms"] == [{"word": "car", "also": ["automobile"]}]
    assert search('"automobile"')["total"] == 2
    assert search("automobile")["total"] == 3


def test_filters_count_and_keep_only_that_website(pages):
    answer = search("car")
    assert {(site["value"], site["count"]) for site in answer["filters"]["sites"]} == {
        ("simple.wikipedia.org", 2), ("nasa.gov", 1),
    }
    space = search("car", topic="space")
    assert [result["host"] for result in space["results"]] == ["nasa.gov"]
    assert space["filters"] == answer["filters"]  # so people can still change the filter
    assert search("car", site="nothing.test")["total"] == 0


def test_filter_and_page_two_are_not_new_searches(pages, client):
    client.get("/api/search?q=car&topic=space")
    client.get("/api/search?q=car&page=2")
    assert db.session.query(Query).count() == 0


def test_nothing_found_shows_the_closest_pages(pages):
    answer = search('lahore "purple giraffe"')
    assert answer["total"] == 0
    assert "lahore" in answer["similar"]
    assert answer["closest"][0]["title"] == "Lahore"
    assert answer["closest"][0]["page_id"] == 1


def test_two_wrong_letters_do_not_become_another_word(add_pages):
    add_pages("epstein dinosaur")
    assert suggest("einstein") is None
    assert suggest("dinasour") == "dinosaur"


# ---------- Sums and units ----------

@pytest.mark.parametrize("typed, result", [
    ("15*3", "45"), ("(4+5)/2", "4.5"), ("0.1+0.2", "0.3"), ("20% of 500", "100"), ("100-20", "80"),
    ("5 km in miles", "3.106856 mi"), ("1 tola in grams", "11.663804 g"), ("100 f to c", "37.777778 °C"),
])
def test_sums_and_units(typed, result):
    assert find_instant(typed)["result"] == result


@pytest.mark.parametrize("typed", [
    "", "42", "9/11", "24/7", "2024-25", "25/12/2026", "1/0", "2**99999999", "9**9**9", "(" * 500,
    "__import__('os')", "pakistan", "5 km in kg",
])
def test_these_are_not_sums(typed):
    assert find_instant(typed) is None


# ---------- Urdu ----------

def test_urdu_search(pages):
    answer = search("لاہور")
    assert answer["results"][0]["title"] == "لاہور"
    assert answer["quick"]["text"] == "لاہور پاکستان کا ایک بڑا شہر ہے۔"


def test_two_ways_to_type_a_letter_are_the_same_word():
    assert tokenize("پاكستان") == tokenize("پاکستان")
    assert tokenize("کا ہے") == []  # boring words


# ---------- The All page ----------

def test_the_all_page_works_with_and_without_filters(pages, client):
    for address in ("/search?q=lahore", "/search?q=car&topic=space", "/search?q=car&site=nasa.gov", "/search?q=2%2B3"):
        assert client.get(address).status_code == 200
