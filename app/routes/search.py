"""Search pages (web, images, videos) and history page (Member C)."""
from flask import Blueprint, g, render_template, request

from app.routes.saved import current_owner
from app.services import history_service, related_service, saved_service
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
    try:
        query = validate_query(typed)
        page = validate_page(request.args.get("page"))
    except ValueError as error:
        return render_template("home.html", query=typed, error=error), 400

    site, topic = request.args.get("site") or None, request.args.get("topic") or None
    answer = search(query, page, PER_PAGE, site, topic)
    first_page = page == 1 and not site and not topic
    # Turning to page 2, using a filter or showing what the robot just learned is not a new search.
    if first_page and "learned" not in request.args:
        history_service.save_search(query, answer["total"], g.user.id if g.user else None)

    last_page = count_pages(answer["total"], PER_PAGE)
    return render_template(
        "results.html",
        query=query,
        answer=answer,
        highlight=highlight,
        page=page,
        last_page=last_page,
        buttons=page_buttons(page, last_page),
        site=site,
        topic=topic,
        images=_exact(search_images(query, 1, IMAGES_ON_ALL)) if first_page else [],
        videos=_exact(search_videos(query, 1, VIDEOS_ON_ALL)) if first_page else [],
        related=related_service.related_searches(query, [result["page_id"] for result in answer["results"]]),
        learned="learned" in request.args,
    )


def _exact(answer):
    """On the All page, show pictures and videos only if they have all the words."""
    return [] if answer["partial"] else answer["results"]


@search_bp.get("/images")
def images():
    return _show_media("images.html", search_images, IMAGES_PER_PAGE)


@search_bp.get("/videos")
def videos():
    return _show_media("videos.html", search_videos, VIDEOS_PER_PAGE)


def _show_media(template, search_media, per_page):
    """The Images and Videos pages do the same steps with a different search."""
    typed = request.args.get("q", "")
    try:
        query = validate_query(typed)
        page = validate_page(request.args.get("page"))
    except ValueError as error:
        return render_template("home.html", query=typed, error=error), 400
    # Not saved in the history: people type once, then click from All to Images.
    answer = search_media(query, page, per_page)
    last_page = count_pages(answer["total"], per_page)
    return render_template(
        template,
        query=query,
        answer=answer,
        page=page,
        last_page=last_page,
        buttons=page_buttons(page, last_page),
    )


@search_bp.get("/history")
@login_required
def history():
    return render_template("history.html", searches=history_service.get_history(g.user.id))
