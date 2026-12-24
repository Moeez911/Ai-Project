from app.models import Page, Posting, Term, db
from app.services.indexer import rebuild_index


def test_index_has_correct_term_freq_and_doc_freq(add_pages):
    counts = add_pages("cat cat dog", "cat bird", "fish")

    assert counts == {"pages": 3, "terms": 4, "postings": 5, "media": 0}
    cat = db.session.query(Term).filter_by(term="cat").one()
    assert cat.doc_freq == 2
    posting = db.session.query(Posting).filter_by(term_id=cat.id, page_id=1).one()
    assert posting.term_freq == 2
    assert posting.positions == [0, 1]
    assert db.session.get(Page, 1).word_count == 3


def test_rebuilding_twice_does_not_duplicate_the_index(add_pages):
    first = add_pages("cat cat dog", "cat bird")
    assert rebuild_index() == first
    assert db.session.query(Posting).count() == first["postings"]


def test_title_words_count_twice(add_pages):
    add_pages("dog", title="cat")
    cat = db.session.query(Term).filter_by(term="cat").one()
    assert cat.postings[0].term_freq == 2
