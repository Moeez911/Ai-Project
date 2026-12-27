"""One row for each picture or video that the crawler saw on a page.

We save only the address and the words about it, never the file itself.
"""
from app.models import db


class Media(db.Model):
    __tablename__ = "media"
    __table_args__ = (
        db.UniqueConstraint("page_id", "kind", "url"),
        # Never give a deleted row's id to a new row: the index may still use the old id.
        {"sqlite_autoincrement": True},
    )

    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(db.Integer, db.ForeignKey("pages.id"), nullable=False)
    kind = db.Column(db.String(5), index=True, nullable=False)  # "image" or "video"
    url = db.Column(db.String(2048), nullable=False)  # the picture, or what to open for a video
    caption = db.Column(db.String(500), default="", nullable=False)  # the words about it on the page
    alt = db.Column(db.String(500))      # the words for blind people, if they are not the caption already
    context = db.Column(db.String(300))  # the heading above it and the text around it
    width = db.Column(db.Integer)  # empty if the page does not say
    height = db.Column(db.Integer)
    provider = db.Column(db.String(20))  # videos only: YouTube, Vimeo, Dailymotion or File
    embed_url = db.Column(db.String(2048))  # videos only: the player to put in an iframe
    thumbnail_url = db.Column(db.String(2048))  # videos only: a still picture
    word_count = db.Column(db.Integer, default=0, nullable=False)  # filled when the index is built

    page = db.relationship("Page")
