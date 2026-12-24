import pytest

from app.services.search_service import search
from app.services.spelling import edit_distance, suggest


@pytest.mark.parametrize("first, second, changes", [
    ("kitten", "sitting", 3), ("python", "python", 0), ("", "cat", 3), ("cat", "", 3), ("pyhton", "python", 2),
])
def test_edit_distance(first, second, changes):
    assert edit_distance(first, second) == changes


def test_limit_stops_early():
    assert edit_distance("kitten", "sitting", limit=2) > 2
    assert edit_distance("pyhton", "python", limit=2) == 2


@pytest.mark.parametrize("typed, better", [
    ("pyhton", "python"),
    ("mahcine learning", "machine learning"),  # a whole word, not the stem "machin"
    ('"new yrok" OR pyhton', '"new york" OR python'),  # quotes and OR stay
    ("the pyhton", "the python"),
    ("python", None),
    ("xylophones", None),  # nothing is close
    ("ct", None),
])
def test_suggestions(add_pages, typed, better):
    add_pages("python code", "machine learning", "new york city")
    assert suggest(typed) == better


def test_common_word_wins_a_tie(add_pages):
    add_pages("care", "card", "card")
    assert suggest("carx") == "card"


def test_swapped_letters_win_a_tie(add_pages):
    add_pages("book", "book", "york")
    assert suggest("yrok") == "york"


def test_search_shows_the_suggestion(add_pages):
    add_pages("python code")
    assert search("pyhton")["suggestion"] == "python"
