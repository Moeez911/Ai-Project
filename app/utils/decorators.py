"""Guards that stand in front of a route (Member C).

Put them under the route line:

    @admin_bp.get("/")
    @admin_required
    def dashboard():
"""
from functools import wraps

from flask import abort, flash, g, redirect, request, url_for


def login_required(view):
    """Let the person in only if they are logged in."""

    @wraps(view)
    def guarded(*args, **kwargs):
        if g.user is None:
            return _ask_to_log_in()
        return view(*args, **kwargs)

    return guarded


def admin_required(view):
    """Let the person in only if they are an admin. Other users get error 403."""

    @wraps(view)
    def guarded(*args, **kwargs):
        if g.user is None:
            return _ask_to_log_in()
        if g.user.role != "admin":
            abort(403)
        return view(*args, **kwargs)

    return guarded


def _ask_to_log_in():
    if request.path.startswith("/api/"):
        abort(401, "Log in first")
    flash("Please log in first", "warning")
    # Remember the page they wanted, so login can bring them back to it.
    wanted = request.full_path.rstrip("?") if request.method == "GET" else None
    return redirect(url_for("auth.login", next=wanted))
