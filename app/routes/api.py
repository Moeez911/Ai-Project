"""The same features as JSON, for programs instead of people (Member C).

The text under each --- is read by flasgger, which makes the page at /apidocs/.
"""
from flask import Blueprint, abort, current_app, g, jsonify, request

from app.services import history_service
from app.services.crawler import create_job, start_in_background
from app.services.indexer import rebuild_index
from app.services.media_search import search_images, search_videos
from app.services.search_service import search
from app.services.stats_service import get_jobs
from app.utils.decorators import admin_required, login_required
from app.utils.validators import validate_crawl_settings, validate_page, validate_query

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/search")
def search_pages():
    """Search the saved pages
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, required: true, description: What to search for}
      - {name: page, in: query, type: integer, default: 1}
    responses:
      200: {description: "results, total, suggestion, partial and took_ms"}
      400: {description: The query or the page number is wrong}
    """
    query, page = _read_search()
    answer = search(query, page)
    if page == 1:
        history_service.save_search(query, answer["total"], g.user.id if g.user else None)
    return jsonify(answer)


@api_bp.get("/images")
def images():
    """Search the pictures on the saved pages
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, required: true, description: What to search for}
      - {name: page, in: query, type: integer, default: 1}
    responses:
      200: {description: "results, total, suggestion, partial and took_ms"}
      400: {description: The query or the page number is wrong}
    """
    return jsonify(search_images(*_read_search()))


@api_bp.get("/videos")
def videos():
    """Search the videos on the saved pages
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, required: true, description: What to search for}
      - {name: page, in: query, type: integer, default: 1}
    responses:
      200: {description: "results, total, suggestion, partial and took_ms"}
      400: {description: The query or the page number is wrong}
    """
    return jsonify(search_videos(*_read_search()))


def _read_search():
    """Return (query, page) from the address, or answer with error 400."""
    try:
        return validate_query(request.args.get("q")), validate_page(request.args.get("page"))
    except ValueError as error:
        abort(400, str(error))


@api_bp.get("/history")
@login_required
def history():
    """Your last 50 searches
    ---
    tags: [Search]
    responses:
      200: {description: "queries, newest first"}
      401: {description: Not logged in}
    """
    return jsonify(queries=history_service.get_history(g.user.id))


@api_bp.post("/admin/crawl")
@admin_required
def crawl():
    """Start a crawl
    ---
    tags: [Admin]
    parameters:
      - name: settings
        in: body
        required: true
        schema:
          type: object
          required: [seed_urls]
          properties:
            seed_urls: {type: array, items: {type: string}, example: ["https://quotes.toscrape.com/"]}
            max_pages: {type: integer, default: 100}
            max_depth: {type: integer, default: 3}
            delay_seconds: {type: number, default: 1}
    responses:
      202: {description: job_id of the crawl that has started}
      400: {description: A setting is wrong}
      401: {description: Not logged in}
      403: {description: Not an admin}
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "Send the settings as a JSON object")
    try:
        job_id = create_job(**validate_crawl_settings(data), started_by=g.user.id)
    except ValueError as error:
        abort(400, str(error))
    start_in_background(current_app._get_current_object(), job_id)
    return jsonify(job_id=job_id), 202  # 202 means: accepted, but not finished yet


@api_bp.get("/admin/jobs")
@admin_required
def jobs():
    """The newest crawl jobs and their progress
    ---
    tags: [Admin]
    responses:
      200: {description: "jobs, newest first"}
      401: {description: Not logged in}
      403: {description: Not an admin}
    """
    return jsonify(jobs=get_jobs())


@api_bp.post("/admin/reindex")
@admin_required
def reindex():
    """Rebuild the search index
    ---
    tags: [Admin]
    responses:
      200: {description: "how many pages, terms and postings there are"}
      401: {description: Not logged in}
      403: {description: Not an admin}
    """
    return jsonify(rebuild_index())
