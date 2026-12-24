"""Save and remove websites on the home page (Member C)."""
from uuid import uuid4

from flask import Blueprint, flash, g, redirect, request, session, url_for

from app.services import saved_service
from app.utils.validators import validate_site_name, validate_site_url

saved_bp = Blueprint("saved", __name__, url_prefix="/saved")


def current_owner():
    """Return whose list to use, or None for a visitor who has not saved anything yet."""
    if g.user:
        return {"user_id": g.user.id}
    return {"visitor": session["visitor"]} if "visitor" in session else None


@saved_bp.post("/")
def save():
    try:
        url = validate_site_url(request.form.get("url"))
        name = validate_site_name(request.form.get("name"))
        if not current_owner():
            # A random name tag in the visitor's cookie. It stays for 31 days.
            session["visitor"] = uuid4().hex
            session.permanent = True
        site = saved_service.save_site(current_owner(), url, name)
        flash(f"Saved {site.name}", "success")
    except ValueError as error:
        flash(str(error), "danger")
    return redirect(url_for("search.home"))


@saved_bp.post("/<int:site_id>/remove")
def remove(site_id):
    if current_owner():
        saved_service.remove_site(current_owner(), site_id)
    return redirect(url_for("search.home"))
