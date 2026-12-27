"""Reading about a topic at the moment somebody asks. A fake Wikipedia stands in for the internet."""
import io
from datetime import date

import pytest
import requests
from bs4 import BeautifulSoup

from app.models import Alias, Media, MediaPosting, Page, Posting, Term, db
from app.services import learn_service
from app.services.indexer import add_to_index, rebuild_index
from app.services.page_facts import find_about, main_facts
from app.services.questions import find_fact, read_question
from app.services.search_service import search

WIKI = "https://en.wikipedia.org/wiki/"
BATMAN = """
<html lang="en"><head><title>Batman - Wikipedia</title></head><body><h1>Batman</h1><div id="mw-content-text">
  <div class="shortdescription" style="display:none">DC Comics superhero</div>
  <table class="infobox">
    <tr><th colspan="2">Batman</th></tr>
    <tr><th>Created by</th><td><ul><li>Bob Kane<sup class="reference">[1]</sup></li><li>Bill Finger</li></ul></td></tr>
    <tr><th>Website</th><td>dc.com</td></tr>
    <tr><th>Alter ego</th><td>Bruce Wayne</td></tr>
  </table>
  <p>Batman is a <a href="/wiki/Superhero" title="Superhero">superhero</a> in comics.<sup class="reference">[2]</sup></p>
  <p>He protects Gotham City.</p>
  <h2>History</h2><p>Batman was first drawn in 1939.</p>
</div></body></html>"""
MERCURY = """
<html lang="en"><head><title>Mercury</title></head><body><div id="mw-content-text"><p>Mercury most commonly refers to:</p>
<ul><li><a href="/wiki/Mercury_(planet)" title="Mercury (planet)">planet</a></li>
<li><a href="/wiki/Mercury_(element)" title="Mercury (element)">metal</a></li>
<li><a href="/wiki/Help:Contents" title="Help:Contents">help</a></li></ul></div></body></html>"""
SIMPLE = BATMAN.replace("is a <a", "is a made-up hero, a <a")


@pytest.fixture
def wikipedia(monkeypatch):
    """A Wikipedia with three articles. Return the list of addresses that were asked for."""
    pages = {
        WIKI + "Batman": BATMAN,
        WIKI + "Mercury": MERCURY,
        "https://simple.wikipedia.org/wiki/Batman": SIMPLE,
    }
    asked = []

    def fake_get(self, url, **options):
        asked.append(url)
        response = requests.Response()
        response.url = url
        response.status_code = 200 if url in pages else 404
        response.raw = io.BytesIO(pages.get(url, "").encode())
        response.headers["Content-Type"] = "text/html"
        return response

    monkeypatch.setattr(requests.Session, "get", fake_get)
    monkeypatch.setattr(learn_service, "_fetcher", learn_service.PoliteFetcher(0))
    monkeypatch.setattr(learn_service, "_not_found", {})
    monkeypatch.setattr(learn_service, "_meanings", {})
    return asked


# ---------- Who or what is it? ----------

def test_facts_come_from_the_box_and_the_first_paragraphs():
    about = find_about(BeautifulSoup(BATMAN, "html.parser"))
    assert about["description"] == "DC Comics superhero"
    assert about["summary"] == "Batman is a superhero in comics. He protects Gotham City."
    assert main_facts(about["facts"]) == [["Created by", "Bob Kane, Bill Finger"], ["Alter ego", "Bruce Wayne"]]
    assert about["related"] == ["Superhero"]
    assert about["meanings"] == []


def test_a_page_with_many_meanings():
    assert find_about(BeautifulSoup(MERCURY, "html.parser"))["meanings"] == ["Mercury (planet)", "Mercury (element)"]


def test_other_websites_give_their_own_description():
    html = '<html><head><meta name="description" content=" All about  cats "></head><body>Hi</body></html>'
    assert find_about(BeautifulSoup(html, "html.parser"))["summary"] == "All about cats"


# ---------- What is the question about? ----------

@pytest.mark.parametrize("query, topic", [
    ("batman", "batman"), ("Who is Batman?", "Batman"), ("what is a black hole", "black hole"), ("tell me about K2", "K2"),
    ("15*3", None), ("5 km in miles", None), ("cat OR dog", None), ('"new york"', None), ("the", None), ("2024", None),
    ("a b c d e f g h", None), ("", None), ("../admin", None),
])
def test_find_topic(query, topic):
    assert learn_service.find_topic(query) == topic


@pytest.mark.parametrize("text, expected", [
    ("how old is Messi", ("Messi", "age")), ("capital of France", ("France", "capital")), ("what is the population of India", ("India", "population")),
    ("messi height", ("messi", "height")), ("when did Jinnah die", ("Jinnah", "died")), ("who directed Titanic", ("Titanic", "maker")),
    ("how to make tea", ("tea", "nothing")), ("world population", (None, None)), ("batman", (None, None)),
])
def test_read_question(text, expected):
    assert read_question(text) == expected


def test_the_fact_comes_from_the_box():
    facts = [["Born", "24 June 1987, Rosario"], ["Capital", "Paris"], ["Population: 2026 estimate", "1.48 billion"]]
    assert find_fact(facts, "population") == ["Population: 2026 estimate", "1.48 billion"]
    assert find_fact(facts, "currency") is None
    years = date.today().year - 1987 - ((date.today().month, date.today().day) < (6, 24))
    assert find_fact(facts, "age") == ["Age", f"{years} years (born 24 June 1987)"]
    assert find_fact([*facts, ["Died", "2050 (aged 63)"]], "age")[0] == "Died"


def test_rows_with_a_dot_belong_to_the_title_above_them():
    html = """<div id="mw-content-text"><table class="infobox"><tr><th>Population</th></tr>
        <tr><th>• 2023 census</th><td>241 million</td></tr><tr><th>Capital<div>and largest city</div></th><td>Paris</td></tr></table></div>"""
    facts = find_about(BeautifulSoup(html, "html.parser"))["facts"]
    assert facts == [["Population: 2023 census", "241 million"], ["Capital and largest city", "Paris"]]


# ---------- Reading ----------

def test_an_unknown_topic_is_read_and_then_found(app, add_pages, wikipedia):
    add_pages("python code")
    before = search("who is batman")
    assert before["learn"] and before["quick"] is None

    assert learn_service.learn("who is batman")["status"] == "found"
    after = search("batman")
    assert after["quick"]["description"] == "DC Comics superhero"
    assert after["quick"]["facts"][1] == ["Alter ego", "Bruce Wayne"]
    assert not after["learn"]
    assert search("python")["total"] == 1  # the old pages are still there


def test_a_nickname_leads_to_the_page(app, wikipedia):
    learn_service.learn("batman")
    db.session.add(Alias(name="dark knight", page_id=db.session.query(Page.id).scalar()))
    db.session.commit()
    assert search("dark knight")["quick"]["title"] == search("batman")["quick"]["title"]


def test_a_part_of_the_question_is_enough_only_if_we_have_nothing_better(app, wikipedia):
    assert learn_service.learn("batman stories", try_parts=False)["status"] == "nothing"
    learn_service._not_found.clear()
    assert learn_service.learn("batman stories")["status"] == "found"


def test_a_question_shows_the_fact(app, wikipedia):
    learn_service.learn("who created batman")
    assert search("who created batman")["quick"]["fact"] == ["Created by", "Bob Kane, Bill Finger"]
    assert search("batman")["quick"]["fact"] is None


def test_a_spelling_mistake_finds_the_nearest_page(app, wikipedia):
    learn_service.learn("batman")
    page = db.session.query(Page).one()
    page.title = "Batman"
    db.session.commit()
    assert learn_service.learn("batmann")["status"] == "found"
    assert search("batmann")["quick"]["title"] == "Batman"


def test_a_word_with_many_meanings_gives_a_choice(app, wikipedia):
    assert learn_service.learn("mercury")["status"] == "meanings"
    answer = search("mercury")
    assert answer["meanings"] == ["Mercury (planet)", "Mercury (element)"] and not answer["learn"]
    assert db.session.query(Page).count() == 0


def test_a_name_that_does_not_exist_is_not_tried_again(app, wikipedia):
    assert learn_service.learn("asdfqwer")["status"] == "nothing"
    count = len(wikipedia)
    assert learn_service.learn("asdfqwer")["status"] == "nothing"
    assert len(wikipedia) == count and not search("asdfqwer")["learn"]


def test_a_page_saved_by_an_older_version_is_read_once_more(app, wikipedia):
    db.session.add(Page(url=WIKI + "Batman", title="Batman", content="Batman is a hero in many comics."))
    db.session.commit()
    rebuild_index()
    old = search("batman")
    assert old["quick"] and old["learn"]
    learn_service.learn("batman")
    new = search("batman")
    assert new["quick"]["facts"] and not new["learn"]
    assert db.session.query(Page).count() == 1


def test_api_learn_and_simple(app, wikipedia, monkeypatch):
    monkeypatch.setattr(learn_service, "learn_more_in_background", lambda app, page_id: None)
    client = app.test_client()
    found = client.post("/api/learn", data={"q": "batman"}).get_json()
    assert found["status"] == "found"
    assert "made-up hero" in client.get(f"/api/simple/{found['page_id']}").get_json()["text"]
    assert client.get("/api/simple/999").status_code == 404
    assert client.post("/api/learn", data={"q": ""}).status_code == 400
    assert client.get("/api/learn?q=batman").status_code == 405  # reading changes our data, so a link can't start it

    page = client.get("/search?q=batman").text
    assert "Alter ego" in page and "Simpler words" in page and 'id="learning"' not in page
    assert 'id="learning"' in client.get("/search?q=robin").text


# ---------- One page into the index ----------

def _index():
    """Return the whole index in a form that can be compared. The id numbers may differ."""
    words = {
        (term, page_id): (times, positions, doc_freq)
        for term, doc_freq, page_id, times, positions in db.session.query(
            Term.term, Term.doc_freq, Posting.page_id, Posting.term_freq, Posting.positions
        ).join(Posting, Posting.term_id == Term.id)
    }
    pictures = sorted((row.term, row.media_id, row.term_freq) for row in db.session.query(MediaPosting))
    return words, pictures, sorted(db.session.query(Page.id, Page.word_count))


def test_adding_one_page_gives_the_same_index_as_a_full_rebuild(app, add_pages):
    add_pages("python snake jungle", "java coffee")
    page = Page(url="http://test/new", title="Snake", content="snake river python")
    db.session.add(page)
    db.session.flush()
    pictures = [Media(page_id=page.id, kind="image", url=f"http://test/{name}.png", caption=name) for name in ("green", "red")]
    db.session.add_all(pictures)
    db.session.commit()
    add_to_index(page.id)
    add_to_index(page.id)  # twice must not count double
    page.content = "snake desert"
    db.session.delete(pictures[1])
    db.session.commit()
    add_to_index(page.id)
    one_by_one = _index()
    rebuild_index()
    db.session.expire_all()
    assert one_by_one == _index()


def test_pages_in_another_language_come_last(app):
    db.session.add_all([
        Page(id=1, url="https://ur.wikipedia.org/wiki/x", title="Lahore", content="Lahore Lahore Lahore"),
        Page(id=2, url="https://simple.wikipedia.org/wiki/y", title="Food", content="food in Lahore and more food words"),
    ])
    db.session.commit()
    rebuild_index()
    assert [result["page_id"] for result in search("lahore food OR lahore")["results"]] == [2, 1]
