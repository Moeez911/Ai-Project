import pytest

from app.models import Page, db
from app.services import ranking, spelling
from app.services.indexer import rebuild_index
from app.services.search_service import search


def found(query):
    """Return the ids of the pages a search finds, best first."""
    return [result["page_id"] for result in search(query)["results"]]


def test_page_with_more_matches_ranks_higher(add_pages):
    add_pages("python snake zoo animal", "python python python code", "java code")
    assert found("python") == [2, 1]


def test_bm25_matches_a_score_worked_out_by_hand():
    # 1 word, on 1 of 3 pages, twice, page of average length:
    # idf = ln(2.5 / 1.5 + 1) = 0.98083, score = idf * 2 * 2.5 / (2 + 1.5)
    scores = ranking.bm25_scores({"cat": {1: 2}}, {1: 4}, total_pages=3, average_length=4)
    assert scores[1] == pytest.approx(1.40118, abs=1e-4)


def test_and_needs_both_words_and_or_needs_either(add_pages):
    add_pages("python code", "java code", "python java", "cooking")
    assert found("python java") == [3]
    assert found("python AND java") == [3]
    assert sorted(found("python OR java")) == [1, 2, 3]


def test_phrase_needs_words_side_by_side_in_order(add_pages):
    add_pages("I love new york pizza", "york new pizza", "new pizza in york")
    assert found('"new york"') == [1]
    assert sorted(found("new york")) == [1, 2, 3]


def test_phrase_cannot_join_content_and_title(add_pages):
    add_pages("everything here is new", title="York guide")
    assert found('"new york"') == []


def test_phrase_and_word_or_word(add_pages):
    add_pages("machine learning python", "learning machine python", "java")
    assert sorted(found('"machine learning" python OR java')) == [1, 3]


def test_pagerank_breaks_a_tie(add_pages):
    add_pages("python code", "python code")
    db.session.get(Page, 2).pagerank = 0.9
    db.session.commit()
    assert found("python") == [2, 1]


def test_results_are_split_into_pages(add_pages):
    add_pages(*["python code"] * 12)
    second = search("python", page=2, per_page=10)
    assert second["total"] == 12
    assert [result["page_id"] for result in second["results"]] == [11, 12]


@pytest.mark.parametrize("query", ["", "   ", "the", '"', '""', "OR", "OR OR", "!!!", "zebra", None])
def test_odd_queries_return_nothing_and_do_not_crash(add_pages, query):
    add_pages("python code")
    answer = search(query)
    assert answer["results"] == []
    assert answer["total"] == 0


def test_unknown_word_asks_for_a_spelling_suggestion(add_pages, monkeypatch):
    add_pages("python code")
    monkeypatch.setattr(spelling, "suggest", lambda terms: "python")
    assert search("pyhton")["suggestion"] == "python"
    assert search("python")["suggestion"] is None


def test_snippet_shows_text_around_the_match(add_pages):
    add_pages("word " * 50 + "Python is fun " + "word " * 50)
    snippet = search("python")["results"][0]["snippet"]
    assert "Python is fun" in snippet
    assert snippet.startswith("... ") and snippet.endswith(" ...")
    assert len(snippet.split()) == 32


def test_title_that_is_the_query_beats_a_page_that_only_mentions_it(app):
    texts = {"New York": "a big city", "Tipping the Velvet": "new york new york new york", "New York City Guide": "maps"}
    for number, (title, text) in enumerate(texts.items(), start=1):
        db.session.add(Page(id=number, url=f"http://test/{number}", title=title, content=text))
    db.session.commit()
    rebuild_index()
    assert found("new york")[0] == 1


def test_title_share():
    assert ranking.title_share({"new", "york"}, ["new", "york"]) == 1
    assert ranking.title_share({"new", "york"}, ["new", "york", "citi", "guid"]) == 0.5
    assert ranking.title_share({"new", "york"}, ["new", "music"]) == 0
    assert ranking.title_share(set(), []) == 0
