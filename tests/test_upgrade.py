"""An old database gets the new columns and keeps its rows."""
from sqlalchemy import text

from app import create_app
from app.models import SavedSite, db


def test_old_database_gets_the_new_columns(tmp_path):
    settings = {"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'old.db'}"}
    with create_app(settings).app_context():
        db.session.execute(text("DROP TABLE saved_sites"))
        db.session.execute(text(
            "CREATE TABLE saved_sites (id INTEGER PRIMARY KEY, user_id INTEGER, visitor VARCHAR(32), "
            "url VARCHAR(2048) NOT NULL, name VARCHAR(60) NOT NULL, created_at DATETIME NOT NULL)"
        ))
        db.session.execute(text(
            "INSERT INTO saved_sites VALUES (1, 7, NULL, 'https://bbc.com', 'BBC', '2026-12-25 10:00:00')"
        ))
        db.session.commit()
        db.engine.dispose()

    with create_app(settings).app_context():  # starting the app again repairs the table
        site = db.session.query(SavedSite).one()
        assert (site.name, site.folder, site.position) == ("BBC", None, None)
        db.engine.dispose()
