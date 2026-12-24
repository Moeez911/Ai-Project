"""One row says: this word describes this picture or video, this many times."""
from app.models import db


class MediaPosting(db.Model):
    __tablename__ = "media_postings"
    __table_args__ = (db.Index("ix_media_postings_term_kind", "term", "kind"),)

    id = db.Column(db.Integer, primary_key=True)
    term = db.Column(db.String(255), nullable=False)
    kind = db.Column(db.String(5), nullable=False)
    media_id = db.Column(db.Integer, db.ForeignKey("media.id"), nullable=False)
    term_freq = db.Column(db.Integer, nullable=False)
