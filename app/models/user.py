"""One row for each person who can log in."""
from app.models import db, utc_now


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, index=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)  # never the real password
    role = db.Column(db.String(10), default="user", nullable=False)  # "admin" or "user"
    save_history = db.Column(db.Boolean)  # False = don't remember searches. Empty counts as yes.
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    queries = db.relationship("Query", back_populates="user")
    crawl_jobs = db.relationship("CrawlJob", back_populates="starter")
