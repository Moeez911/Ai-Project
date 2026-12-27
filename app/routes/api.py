"""The same features as JSON, for programs instead of people (Member C).

The text under each --- is read by flasgger, which makes the page at /apidocs/.
"""
from flask import Blueprint, abort, current_app, g, jsonify, request

from app.services import history_service, learn_service
from app.services.crawler import create_job, start_in_background
from app.services.indexer import rebuild_index
from app.services.media_search import search_images, search_videos
from app.services.quick_answer import get_preview
from app.services.search_service import search
from app.services.stats_service import get_jobs
from app.services.suggest_service import get_suggestions
from app.utils.decorators import admin_required, login_required
from app.utils.pagination import count_pages
from app.utils.validators import MAX_QUERY_LENGTH, validate_crawl_settings, validate_page, validate_query

PER_PAGE = 10
IMAGES_PER_PAGE = 24
VIDEOS_PER_PAGE = 12

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/search")
def search_pages():
    """Search the saved pages
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, required: true, description: What to search for}
      - {name: page, in: query, type: integer, default: 1}
      - {name: site, in: query, type: string, description: "Only this website, such as nasa.gov"}
      - {name: topic, in: query, type: string, description: "Only this topic, such as space"}
    responses:
      200: {description: "results, total, last_page, quick, instant, filters and more"}
      400: {description: The query or the page number is wrong}
    """
    query, page = _read_search()
    site, topic = request.args.get("site"), request.args.get("topic")
    answer = search(query, page, PER_PAGE, site, topic)
    answer["last_page"] = count_pages(answer["total"], PER_PAGE)
    if page == 1 and not site and not topic:
        history_service.save_search(query, answer["total"], g.user.id if g.user else None)
    return jsonify(answer)


@api_bp.post("/learn")
def learn():
    """Let the robot read about a topic that we don't know yet
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, required: true, description: "What to read about, such as batman"}
    responses:
      200: {description: "status: found, meanings, nothing or busy. Search again if it is found or meanings"}
      400: {description: The query is wrong}
    """
    query, _ = _read_search()
    have = search(query)
    answer = learn_service.learn(query, try_parts=have["partial"] or have["total"] < 3)
    if answer["status"] == "found":
        learn_service.learn_more_in_background(current_app._get_current_object(), answer["page_id"])
    return jsonify(answer)


@api_bp.get("/simple/<int:page_id>")
def simple(page_id):
    """The same answer in easier words, from Simple English Wikipedia
    ---
    tags: [Search]
    parameters:
      - {name: page_id, in: path, type: integer, required: true}
    responses:
      200: {description: text}
      404: {description: There is no easier version}
    """
    text = learn_service.simple_words(page_id)
    if text is None:
        abort(404)
    return jsonify(text=text)


@api_bp.get("/images")
def images():
    """Search the pictures on the saved pages
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, required: true, description: What to search for}
      - {name: page, in: query, type: integer, default: 1}
    responses:
      200: {description: "results, total, last_page, suggestion, partial and took_ms"}
      400: {description: The query or the page number is wrong}
    """
    return _media_answer(search_images, IMAGES_PER_PAGE)


@api_bp.get("/videos")
def videos():
    """Search the videos on the saved pages
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, required: true, description: What to search for}
      - {name: page, in: query, type: integer, default: 1}
    responses:
      200: {description: "results, total, last_page, suggestion, partial and took_ms"}
      400: {description: The query or the page number is wrong}
    """
    return _media_answer(search_videos, VIDEOS_PER_PAGE)


def _media_answer(search_media, per_page):
    answer = search_media(*_read_search(), per_page)
    answer["last_page"] = count_pages(answer["total"], per_page)
    return jsonify(answer)


@api_bp.get("/suggest")
def suggest():
    """Suggestions while somebody types
    ---
    tags: [Search]
    parameters:
      - {name: q, in: query, type: string, description: The letters typed so far}
    responses:
      200: {description: "suggestions with kind, title, url, image and host"}
    """
    # Not saved in the history, because this runs on every letter.
    return jsonify(suggestions=get_suggestions(request.args.get("q", "")[:MAX_QUERY_LENGTH]))


@api_bp.get("/preview/<int:page_id>")
def preview(page_id):
    """The start of a saved page
    ---
    tags: [Search]
    parameters:
      - {name: page_id, in: path, type: integer, required: true}
    responses:
      200: {description: "title, url, host, text, image and crawled_at"}
      404: {description: There is no such page}
    """
    page = get_preview(page_id)
    if page is None:
        abort(404)
    return jsonify(page)


def _read_search():
    """Return (query, page) from the address or the form, or answer with error 400."""
    try:
        return validate_query(request.values.get("q")), validate_page(request.values.get("page"))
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
