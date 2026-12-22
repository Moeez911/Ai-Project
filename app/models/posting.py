"""One row says: this word is on this page, this many times, at these positions."""
from app.models import db


class Posting(db.Model):
    __tablename__ = "postings"
    __table_args__ = (db.UniqueConstraint("term_id", "page_id"),)

    id = db.Column(db.Integer, primary_key=True)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), index=True, nullable=False)
    page_id = db.Column(db.Integer, db.ForeignKey("pages.id"), index=True, nullable=False)
    term_freq = db.Column(db.Integer, nullable=False)
    positions = db.Column(db.JSON, nullable=False)

    term = db.relationship("Term", back_populates="postings")
    page = db.relationship("Page")
