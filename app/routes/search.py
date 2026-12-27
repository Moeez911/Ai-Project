"""Search pages (web, images, videos) and history page (Member C)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.routes.saved import current_owner
from app.services import elsewhere, history_service, learn_service, related_service, saved_service
from app.services.media_search import search_images, search_videos
from app.services.search_service import search
from app.utils.decorators import login_required
from app.utils.highlight import highlight
from app.utils.pagination import count_pages, page_buttons
from app.utils.validators import validate_page, validate_query

PER_PAGE = 10
IMAGES_PER_PAGE = 24
VIDEOS_PER_PAGE = 12
IMAGES_ON_ALL = 8
VIDEOS_ON_ALL = 4

search_bp = Blueprint("search", __name__)


@search_bp.get("/")
def home():
    owner = current_owner()
    return render_template("home.html", saved_sites=saved_service.get_sites(owner) if owner else [])


@search_bp.get("/search")
def results():
    typed = request.args.get("q", "")
    outside = elsewhere.read_shortcut(typed)
    if outside:
        return redirect(outside)
    try:
        query = validate_query(typed)
        page = validate_page(request.args.get("page"))
    except ValueError as error:
        return render_template("home.html", query=typed, error=error), 400

    site, topic = request.args.get("site") or None, request.args.get("topic") or None
    answer = search(query, page, PER_PAGE, site, topic, request.args.get("s"))
    first_page = page == 1 and not site and not topic
    # Turning to page 2, using a filter or showing what the robot just learned is not a new search.
    if first_page and "learned" not in request.args:
        history_service.save_search(query, answer["total"], g.user)

    return render_template(
        "results.html",
        query=query,
        answer=answer,
        highlight=highlight,
        page=page,
        last_page=answer["last_page"],
        buttons=page_buttons(page, answer["last_page"]),
        site=site,
        topic=topic,
        images=_exact(search_images(query, 1, IMAGES_ON_ALL)) if first_page else [],
        videos=_exact(search_videos(query, 1, VIDEOS_ON_ALL)) if first_page else [],
        related=related_service.related_searches(query, [result["page_id"] for result in answer["results"]]),
        learned="learned" in request.args,
        elsewhere=elsewhere.links(query),
    )


def _exact(answer):
    """On the All page, show pictures and videos only if they have all the words."""
    return [] if answer["partial"] else answer["results"]


@search_bp.get("/images")
def images():
    return _show_media("images", search_images, IMAGES_PER_PAGE)


@search_bp.get("/videos")
def videos():
    return _show_media("videos", search_videos, VIDEOS_PER_PAGE)


def _show_media(category, search_media, per_page):
    """The Images and Videos pages do the same steps with a different search."""
    typed = request.args.get("q", "")
    outside = elsewhere.read_shortcut(typed)
    if outside:
        return redirect(outside)
    try:
        query = validate_query(typed)
        page = validate_page(request.args.get("page"))
    except ValueError as error:
        return render_template("home.html", query=typed, error=error), 400
    answer = search_media(query, page, per_page, request.args.get("s"))
    learned = "learned" in request.args
    if page == 1 and not learned:
        history_service.save_search(query, answer["total"], g.user, category)
    last_page = count_pages(answer["total"], per_page)
    empty = not answer["total"]
    return render_template(
        f"{category}.html",
        query=query,
        answer=answer,
        page=page,
        last_page=last_page,
        buttons=page_buttons(page, last_page),
        # Nothing to show? Then help with a web page, and let the robot look for more.
        web_results=search(query)["results"][:1] if empty else [],
        highlight=highlight,
        learn=empty and not learned and learn_service.can_learn(query),
        elsewhere=elsewhere.links(query) if empty else [],
    )


@search_bp.get("/history")
@login_required
def history():
    return render_template("history.html", searches=history_service.get_history(g.user.id))


@search_bp.post("/history/<int:search_id>/delete")
@login_required
def delete_search(search_id):
    if not history_service.delete_search(g.user.id, search_id):
        abort(404)
    return redirect(url_for("search.history"))


@search_bp.get("/settings")
@login_required
def settings():
    return render_template("settings.html")


@search_bp.post("/settings/history")
@login_required
def save_history_setting():
    history_service.set_saving(g.user, request.form.get("save") == "on")
    flash("Your choice is saved", "success")
    return redirect(url_for("search.settings"))
