"""One row for each search somebody made."""
from app.models import db, utc_now


class Query(db.Model):
    __tablename__ = "queries"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)  # empty if not logged in
    query_text = db.Column(db.String(200), nullable=False)
    results_count = db.Column(db.Integer, default=0, nullable=False)
    category = db.Column(db.String(10))  # "all", "images" or "videos"
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    user = db.relationship("User", back_populates="queries")
