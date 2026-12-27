"""An answer card only when a page really answers the question. Otherwise we say that we have none."""
import json

import pytest

from app.models import Alias, Media, Page, db
from app.services import elsewhere, learn_service
from app.services.how_to import find_steps
from app.services.indexer import rebuild_index
from app.services.search_service import search
from app.services.understand import understand

WIKI = "https://en.wikipedia.org/wiki/"
DOOR = """Wooden doors can be opened by players by hand.
Obtaining
Crafting
To craft a door, place 6 matching planks in the crafting table. The recipe gives 3 doors."""


def save(*pages):
    for number, (url, title, content, extra) in enumerate(pages, start=1):
        db.session.add(Page(id=number, url=url, title=title, content=content, **extra))
    db.session.commit()
    rebuild_index()


@pytest.fixture
def library(app):
    save(
        (WIKI + "Door", "Door", "A door is a panel that closes a room. People make a door from wood.", {"summary": "A door is a panel that closes a room."}),
        ("https://docs.python.org/3/tutorial/io", "Input and Output", "open() returns a file object. On Windows, open the file in binary mode. First use open.", {}),
        ("https://en.wikibooks.org/wiki/Minecraft/Wooden_Door", "Wooden Door", DOOR, {}),
        (WIKI + "Minecraft", "Minecraft", "Minecraft is a game. Players craft and make things.", {"summary": "Minecraft is a game."}),
        (WIKI + "Cristiano_Ronaldo", "Cristiano Ronaldo", "Cristiano Ronaldo plays football.",
         {"summary": "Cristiano Ronaldo is a footballer.", "facts": [["Height", "1.87 m"]], "description": "Footballer"}),
    )
    db.session.add(Media(page_id=5, kind="image", url="https://img.test/a1.jpg", caption=""))
    db.session.commit()
    rebuild_index()


# ---------- Reading the question ----------

def test_the_verb_and_the_kind_of_page_are_not_needed():
    door = understand("How to make a door in Minecraft?")
    assert (door.kind, door.verb) == ("how to", "make")
    assert (door.meanings[0].needed, door.meanings[0].helpful) == (["door", "minecraft"], ["make"])
    assert understand("pizza recipe").meanings[0].needed == ["pizza"]
    assert understand("recipe").meanings[0].needed == ["recip"]  # something must be needed


@pytest.mark.parametrize("query, other", [
    ("CR7", "Cristiano Ronaldo"), ("cr7 goals", "Cristiano Ronaldo goals"), ("minecraft door", "Minecraft wooden door"),
    ("Cristiano Ronaldo", None), ("rain", None), ('"cr7"', None), ("cr7 OR messi", None), ("c++ pointers", None),
])
def test_short_names(query, other):
    assert understand(query).other_name == other


# ---------- The card ----------

def test_the_question_about_minecraft_gets_the_minecraft_page(library):
    answer = search("how to make a door in minecraft")
    assert answer["state"] == "answer"
    assert (answer["quick"]["kind"], answer["quick"]["host"]) == ("steps", "en.wikibooks.org")
    assert "6 matching planks" in answer["quick"]["text"]
    assert answer["results"][0]["host"] == "en.wikibooks.org"


def test_a_python_manual_is_no_answer_about_windows(library):
    answer = search("how to open a file in windows")
    assert answer["quick"] is None and answer["state"] == "none"
    assert find_steps(understand("how to open a file in windows"), db.session.get(Page, 2), "python") is None


def test_a_fact_that_the_page_does_not_have_is_no_answer(library):
    assert search("how tall is cristiano ronaldo")["quick"]["fact"] == ["Height", "1.87 m"]
    unknown = search("net worth of cristiano ronaldo")
    assert unknown["quick"] is None and unknown["state"] == "none"


def test_cr7_is_ronaldo_everywhere_and_the_box_keeps_what_was_typed(app, library):
    client = app.test_client()
    assert search("cr7")["quick"]["title"] == "Cristiano Ronaldo"
    assert client.get("/api/images?q=CR7").json["results"][0]["page_title"] == "Cristiano Ronaldo"
    assert 'value="CR7"' in client.get("/search?q=CR7").text


def test_the_page_says_it_honestly(app, library):
    page = app.test_client().get("/search?q=how+to+fly+a+kite").text
    assert "We don&#39;t have a guide for this yet." in page or "We don't have a guide for this yet." in page
    assert "We found an answer" not in page and 'aria-label="Answer"' not in page
    assert "Looking for a guide..." in page
    quiet = app.test_client().get("/search?q=door+wood").text
    assert "have a guide" not in quiet and "data-quiet" in quiet  # there are results, so the robot works in silence


# ---------- The robot ----------

def test_a_page_that_was_read_is_not_yet_an_answer(app, library, monkeypatch):
    monkeypatch.setattr(learn_service, "learn", lambda query, try_parts=True: {"status": "found", "title": "Door", "page_id": 1})
    monkeypatch.setattr(learn_service, "learn_more_in_background", lambda app, page_id: None)
    answer = app.test_client().post("/api/learn", data={"q": "how to fly a kite"}).json
    assert answer["status"] == "found" and answer["has_answer"] is False and answer["state"] == "none"


def test_a_how_to_question_never_reads_an_article_about_a_part_of_it(app, monkeypatch):
    asked = []
    monkeypatch.setattr(learn_service, "_read", lambda name, language=None: asked.append(name))
    monkeypatch.setattr(learn_service, "_not_found", {})
    learn_service.learn("how to make a door in minecraft")
    assert asked and "Door" not in asked


# ---------- Links to other places ----------

def test_links_and_shortcuts_only_go_to_three_places(app):
    assert elsewhere.read_shortcut("!w batman & robin") == "https://en.wikipedia.org/w/index.php?search=batman+%26+robin"
    assert elsewhere.read_shortcut("!yt cats").startswith("https://www.youtube.com/results?search_query=cats")
    for normal in ("batman", "!", "!w", "!evil https://evil.test", "wow! w x", ""):
        assert elsewhere.read_shortcut(normal) is None
    answer = app.test_client().get("/search?q=!w+//evil.test")
    assert answer.status_code == 302 and answer.headers["Location"].startswith("https://en.wikipedia.org/")


def test_no_pictures_shows_a_web_page_and_does_not_blame_the_spelling(app, library):
    page = app.test_client().get("/images?q=door").text
    assert "No pictures yet." in page and "wiki/Door" in page
    assert "spelling" not in page
    assert "No videos yet." in app.test_client().get("/videos?q=door").text


def test_pictures_of_a_learned_name(app, library):
    db.session.add(Alias(name="siuuu", page_id=5))
    db.session.commit()
    [picture] = app.test_client().get("/api/images?q=siuuu").json["results"]
    assert picture["caption"] is None and picture["page_title"] == "Cristiano Ronaldo"  # we never make up a caption


def test_the_report_card_has_20_good_questions():
    questions = json.load(open("scripts/report_card.json", encoding="utf-8"))
    assert len(questions) == 20 == len({question["query"] for question in questions})
    assert all(question["expected"] and question["good"] for question in questions)


# ---------- Which lines of the page ----------

def steps(query, title, *lines, subject=""):
    return find_steps(understand(query), Page(title=title, content="\n".join((title, *lines))), subject)


def test_the_card_starts_at_the_line_that_says_it():
    text = steps(
        "how to show file extensions in windows", "File name extensions in Windows",
        "Most file extensions work with more than one program, and you can change a file extension if you like.",
        "If you don't see file extensions when you view files:", "Select View > Show > File name extensions.", subject="windows",
    )
    assert text.startswith("If you don't see file extensions") and "View > Show" in text


def test_the_same_words_the_other_way_round_are_no_answer():
    # This says what planks are for, not how to craft them.
    assert steps("how to craft planks in minecraft", "Planks (Minecraft)",
                 "You need planks to make many things, such as crafting tables and beds.", subject="minecraft") is None
    # And this is history.
    assert steps("how to make pizza", "Pizza", "The first pizzeria in Italy started making pizzas in 1738 and still serves pizza.") is None


def test_a_page_that_says_what_a_thing_is_made_of_comes_first(app):
    book = "https://en.wikibooks.org/wiki/Minecraft/"
    save(
        (book + "Zombie", "Zombie (Minecraft)", "Zombies break doors. A door is not safe, and a wooden door breaks.", {}),
        (book + "Planks", "Planks (Minecraft)", "They are blocks.\nPlanks can be crafted into stairs, slabs and doors.", {}),
    )
    answer = search("how to make a door in minecraft")
    assert answer["results"][0]["page_id"] == 2
    assert answer["quick"] is None and answer["state"] == "none"  # it is close, but it does not tell how


def test_a_question_about_a_capital_is_answered_with_the_capital(app):
    save((WIKI + "Pakistan", "Pakistan", "Pakistan is a country in South Asia.",
          {"summary": "Pakistan is a country.", "facts": [["Capital", "Islamabad"]]}))
    assert search("capital of pakistan")["quick"]["fact"] == ["Capital", "Islamabad"]


def test_the_card_ends_before_the_next_part_but_keeps_the_command():
    text = steps(
        "how to create a branch in git", "Branches", "To create a new branch you use this command:", "$ git branch testing",
        "This makes a new pointer to where you are now.", "How to remove one", "Removing it is just as easy, and it takes no time.", subject="git",
    )
    assert "$ git branch testing" in text and "Removing" not in text
