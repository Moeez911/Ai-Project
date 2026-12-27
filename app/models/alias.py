"""One row says: when somebody types this name, they mean that page. "messi" is the page Lionel Messi."""
from app.models import db


class Alias(db.Model):
    __tablename__ = "aliases"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), unique=True, index=True, nullable=False)  # small letters
    page_id = db.Column(db.Integer, db.ForeignKey("pages.id"), nullable=False)
