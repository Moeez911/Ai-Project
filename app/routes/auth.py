"""Register, log in and log out (Member C)."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from app.services import auth_service, history_service, saved_service
from app.utils.decorators import login_required
from app.utils.validators import validate_password, validate_username

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("auth/register.html")
    try:
        username = validate_username(request.form.get("username"))
        password = validate_password(request.form.get("password"))
        user = auth_service.register(username, password)
    except ValueError as error:
        return render_template("auth/register.html", error=error), 400
    _remember(user)
    flash(f"Welcome, {user.username}!", "success")
    return redirect(url_for("search.home"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth/login.html")
    user = auth_service.check_login(request.form.get("username"), request.form.get("password"))
    if user is None:
        # Don't say which one was wrong, or strangers could find out who has an account.
        return render_template("auth/login.html", error="Wrong username or password"), 401
    _remember(user)
    wanted = request.args.get("next")
    return redirect(wanted if _is_our_page(wanted) else url_for("search.home"))


@auth_bp.post("/logout")
def logout():
    session.clear()
    flash("You are logged out", "success")
    return redirect(url_for("search.home"))


@auth_bp.post("/history/clear")
@login_required
def clear_history():
    history_service.clear_history(g.user.id)
    flash("Your search history is empty now", "success")
    return redirect(url_for("search.history"))


def _remember(user):
    """Put the user's id in the session, a cookie signed with SECRET_KEY.

    The role is not stored. It is read from the database on every page, so a
    change of role works at once.
    """
    visitor = session.get("visitor")
    session.clear()
    session["user_id"] = user.id
    if visitor:  # they saved websites before logging in
        saved_service.give_to_user(visitor, user.id)


def _is_our_page(path):
    """Only go to pages of this site, never to a link like //evil.example."""
    return bool(path) and path.startswith("/") and path[1:2] != "/" and "\\" not in path and path.isprintable()
