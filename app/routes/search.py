"""Search page and history page (Member C)."""
from flask import Blueprint, g, render_template, request

from app.services import history_service, related_service
from app.services.search_service import search
from app.utils.decorators import login_required
from app.utils.highlight import highlight
from app.utils.pagination import count_pages, page_buttons
from app.utils.validators import validate_page, validate_query

PER_PAGE = 10

search_bp = Blueprint("search", __name__)


@search_bp.get("/")
def home():
    return render_template("home.html")


@search_bp.get("/search")
def results():
    typed = request.args.get("q", "")
    try:
        query = validate_query(typed)
        page = validate_page(request.args.get("page"))
    except ValueError as error:
        return render_template("home.html", query=typed, error=error), 400

    answer = search(query, page, PER_PAGE)
    if page == 1:  # turning to page 2 is not a new search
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
        panel=related_service.get_panel(query, answer["results"]),
    )


@search_bp.get("/history")
@login_required
def history():
    return render_template("history.html", searches=history_service.get_history(g.user.id))
