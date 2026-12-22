"""One row for each different word (stemmed) found in the pages."""
from app.models import db


class Term(db.Model):
    __tablename__ = "terms"

    id = db.Column(db.Integer, primary_key=True)
    term = db.Column(db.String(255), unique=True, index=True, nullable=False)
    doc_freq = db.Column(db.Integer, nullable=False)  # how many pages contain the word

    postings = db.relationship("Posting", back_populates="term")
