"""The page with your saved websites: save, change, order and remove them (Member C)."""
from uuid import uuid4

from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, session, url_for

from app.services import saved_service
from app.utils.validators import validate_folder, validate_site_name, validate_site_url

saved_bp = Blueprint("saved", __name__, url_prefix="/saved")


def current_owner():
    """Return whose list to use, or None for a visitor who has not saved anything yet."""
    if g.user:
        return {"user_id": g.user.id}
    return {"visitor": session["visitor"]} if "visitor" in session else None


def saved_ids():
    """Return {address: id} of what this person saved. The result cards use it to show "Saved"."""
    owner = current_owner()
    return {site.url: site.id for site in saved_service.get_sites(owner)} if owner else {}


@saved_bp.get("/")
def show():
    owner = current_owner()
    return render_template("saved.html", saved_sites=saved_service.get_sites(owner) if owner else [])


@saved_bp.post("/")
def save():
    try:
        url = validate_site_url(request.form.get("url"))
        name = validate_site_name(request.form.get("name"))
        folder = validate_folder(request.form.get("folder"))
        if not current_owner():
            # A random name tag in the visitor's cookie. It stays for 31 days.
            session["visitor"] = uuid4().hex
            session.permanent = True
        site = saved_service.save_site(current_owner(), url, name, folder)
    except ValueError as error:
        return _answer(400, "danger", str(error))
    return _answer(200, "success", f"Saved {site.name}", id=site.id)


@saved_bp.post("/<int:site_id>/change")
def change(site_id):
    try:
        name = validate_site_name(request.form.get("name"))
        folder = validate_folder(request.form.get("folder"))
        url = validate_site_url(request.form["url"]) if request.form.get("url") else None  # empty keeps the old one
        if current_owner():
            saved_service.change_site(current_owner(), site_id, name, folder, url)
    except ValueError as error:
        return _answer(400, "danger", str(error))
    return redirect(url_for("saved.show"))


@saved_bp.post("/order")
def order():
    """JavaScript sends the ids in their new order after somebody dragged a box."""
    site_ids = (request.get_json(silent=True) or {}).get("ids")
    if not isinstance(site_ids, list) or not all(type(site_id) is int for site_id in site_ids):
        abort(400, "Send a list of ids")
    if current_owner():
        saved_service.set_order(current_owner(), site_ids)
    return "", 204  # 204 means: done, nothing to show


@saved_bp.post("/<int:site_id>/remove")
def remove(site_id):
    if current_owner():
        saved_service.remove_site(current_owner(), site_id)
    return _answer(200)


def _answer(code, kind=None, message=None, **data):
    """JavaScript gets JSON and stays on its page. A normal form goes to the saved websites."""
    if request.accept_mimetypes.best == "application/json":
        return jsonify(message=message, **data), code
    if message:
        flash(message, kind)
    return redirect(url_for("saved.show"))
