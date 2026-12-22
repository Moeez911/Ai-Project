"""Database models, one file per table (Member A).

Import each model here once it exists, so create_app() creates its table.
"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# These imports come after `db` because each model file imports `db` from here.
from app.models.page import Page  # noqa: E402
from app.models.posting import Posting  # noqa: E402
from app.models.term import Term  # noqa: E402

__all__ = ["db", "Page", "Posting", "Term"]
