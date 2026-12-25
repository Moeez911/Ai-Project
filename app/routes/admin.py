"""Admin page: start crawls, watch them, rebuild the index (Member C)."""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for

from app.services import history_service
from app.services.crawler import create_job, start_in_background
from app.services.indexer import rebuild_index
from app.services.site_request_service import get_waiting
from app.services.stats_service import get_stats
from app.services.weekly import get_weekly
from app.utils.decorators import admin_required
from app.utils.validators import MAX_DEPTH, MAX_PAGES, validate_crawl_settings

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def show_dashboard(form=None, error=None):
    return render_template(
        "admin/dashboard.html",
        stats=get_stats(),
        popular=history_service.get_popular(),
        form=form or {"max_pages": 100, "max_depth": 3, "delay_seconds": current_app.config["CRAWL_DELAY"]},
        limits={"pages": MAX_PAGES, "depth": MAX_DEPTH},
        error=error,
        site_requests=get_waiting(),
        weekly=get_weekly(),
    )


@admin_bp.get("/")
@admin_required
def dashboard():
    return show_dashboard()


@admin_bp.post("/crawl")
@admin_required
def crawl():
    try:
        job_id = create_job(**validate_crawl_settings(request.form), started_by=g.user.id)
    except ValueError as error:
        return show_dashboard(form=request.form, error=error), 400
    # The thread needs the real app, not the stand-in that current_app is.
    start_in_background(current_app._get_current_object(), job_id)
    flash(f"Crawl {job_id} started. When it is done, the new pages can be found.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/reindex")
@admin_required
def reindex():
    counts = rebuild_index()
    flash(f"Index rebuilt: {counts['pages']:,} pages and {counts['terms']:,} words", "success")
    return redirect(url_for("admin.dashboard"))
