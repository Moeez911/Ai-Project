"""Shared test setup. Every test gets its own empty database in memory."""
import pytest

from app import create_app
from app.models import Page, db
from app.services.indexer import rebuild_index


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        yield app
        db.session.remove()


@pytest.fixture
def add_pages(app):
    """Save one page for each text (ids 1, 2, 3...) and build the index."""

    def _add_pages(*texts, title=""):
        for number, text in enumerate(texts, start=1):
            db.session.add(Page(id=number, url=f"http://test/{number}", title=title, content=text))
        db.session.commit()
        return rebuild_index()

    return _add_pages
