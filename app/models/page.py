"""One row for each web page the crawler saved."""
from app.models import db


class Page(db.Model):
    __tablename__ = "pages"

    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String(2048), unique=True, index=True, nullable=False)
    title = db.Column(db.String(500))
    content = db.Column(db.Text)
    word_count = db.Column(db.Integer, default=0, index=True)  # the index makes the average length quick
    depth = db.Column(db.Integer, default=0)
    status_code = db.Column(db.Integer)
    crawled_at = db.Column(db.DateTime)
    pagerank = db.Column(db.Float, default=0.0)
    # What page_facts.py found out. Empty for pages that were saved before these columns existed.
    description = db.Column(db.String(200))  # "DC Comics superhero"
    summary = db.Column(db.Text)             # the first paragraphs, without menus and boxes
    facts = db.Column(db.JSON)               # [["Created by", "Bob Kane, Bill Finger"], ...]
    related = db.Column(db.JSON)             # ["Superhero", "DC Comics", ...]
    content_key = db.Column(db.String(40))   # equal for two pages with the same text
    crawl_job_id = db.Column(db.Integer, db.ForeignKey("crawl_jobs.id"))

    crawl_job = db.relationship("CrawlJob", back_populates="pages")
