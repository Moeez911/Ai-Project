"""One row for each website somebody saved on the home page (Member C)."""
from app.models import db, utc_now


class SavedSite(db.Model):
    __tablename__ = "saved_sites"

    id = db.Column(db.Integer, primary_key=True)
    # Who saved it: a user, or a visitor who is not logged in. One of the two is always empty.
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    visitor = db.Column(db.String(32), index=True)
    url = db.Column(db.String(2048), nullable=False)
    name = db.Column(db.String(60), nullable=False)
    folder = db.Column(db.String(40))    # empty when it is in no folder
    position = db.Column(db.Integer)     # its place in the row; empty in rows from before folders existed
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
