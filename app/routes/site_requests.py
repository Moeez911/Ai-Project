"""Ask for a website, and the admin's yes or no (Member C)."""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for

from app.services import site_request_service
from app.utils.decorators import admin_required, login_required

site_requests_bp = Blueprint("site_requests", __name__)


def show_form(url="", error=None):
    requests = site_request_service.get_my_requests(g.user.id) if g.user else []
    return render_template("add_website.html", requests=requests, url=url, error=error)


@site_requests_bp.get("/add-website")
def form():
    """Everybody may read how it works. Only people who are logged in get the form."""
    return show_form()


@site_requests_bp.post("/add-website")
@login_required
def add():
    typed = request.form.get("url", "")
    try:
        site_request_service.add_request(typed, g.user.id)
    except ValueError as error:
        return show_form(typed, error), 400
    flash("Thank you! Our administrator looks at it before it is added to the search.", "success")
    return redirect(url_for("site_requests.form"))


@site_requests_bp.post("/admin/requests/<int:request_id>/approve")
@admin_required
def approve(request_id):
    try:
        url = site_request_service.approve(request_id, g.user.id, current_app._get_current_object())
        flash(f"We are reading {url} now. It can be found in a few minutes.", "success")
    except ValueError as error:
        flash(str(error), "danger")
    return redirect(url_for("admin.dashboard"))


@site_requests_bp.post("/admin/requests/<int:request_id>/reject")
@admin_required
def reject(request_id):
    try:
        flash(f"You said no to {site_request_service.reject(request_id)}", "success")
    except ValueError as error:
        flash(str(error), "danger")
    return redirect(url_for("admin.dashboard"))
