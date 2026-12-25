"""One row for each website that somebody asked us to add to the search."""
from app.models import db, utc_now


class SiteRequest(db.Model):
    __tablename__ = "site_requests"

    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String(2048), nullable=False)
    status = db.Column(db.String(10), default="waiting", index=True, nullable=False)  # waiting, approved, rejected
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    crawl_job_id = db.Column(db.Integer, db.ForeignKey("crawl_jobs.id"))  # filled when an admin approves

    user = db.relationship("User")
