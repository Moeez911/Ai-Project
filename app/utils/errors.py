"""Error pages for people, and JSON errors for the API (Member C)."""
from flask import jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from app.models import db

MESSAGES = {
    403: "Only admins can open this page.",
    404: "We could not find that page.",
    500: "Something broke on our side. The details are in logs/app.log.",
}


def register_error_handlers(app):
    # Flask turns every crash into a 500 error, so this handles crashes too.
    app.register_error_handler(HTTPException, show_error)


def show_error(error):
    code = error.code
    if code == 500:
        db.session.rollback()  # forget any half-finished database work
    if request.path.startswith("/api/"):
        return jsonify(error=MESSAGES.get(code, error.description)), code
    # current_user=None: after a crash, the menu must not ask the database who is logged in.
    extra = {"current_user": None} if code == 500 else {}
    message = MESSAGES.get(code, error.description)
    return render_template("error.html", code=code, message=message, **extra), code
