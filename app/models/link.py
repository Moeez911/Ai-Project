"""One row says: this page has a link to that URL."""
from app.models import db


class Link(db.Model):
    __tablename__ = "links"
    __table_args__ = (db.UniqueConstraint("from_page_id", "to_url"),)

    id = db.Column(db.Integer, primary_key=True)
    from_page_id = db.Column(db.Integer, db.ForeignKey("pages.id"), nullable=False)
    to_url = db.Column(db.String(2048), nullable=False)
    # Empty until the crawl ends, and stays empty if we never saved that page.
    to_page_id = db.Column(db.Integer, db.ForeignKey("pages.id"), index=True)

    from_page = db.relationship("Page", foreign_keys=[from_page_id])
    to_page = db.relationship("Page", foreign_keys=[to_page_id])
