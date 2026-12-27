"""Build the app and join all its parts (Member C)."""
from flasgger import Swagger
from flask import Flask, g, request, session

from app.config import Config
from app.models import db
from app.routes.admin import admin_bp
from app.routes.api import api_bp
from app.routes.auth import auth_bp
from app.routes.saved import saved_bp, saved_ids
from app.routes.search import search_bp
from app.routes.site_requests import site_requests_bp
from app.services import auth_service
from app.services.saved_service import group_by_folder
from app.utils.errors import register_error_handlers
from app.utils.logging_config import setup_logging
from app.utils.site import site_info
from app.utils.upgrade import add_missing_columns, add_missing_indexes

API_DOCS = {
    "info": {
        "title": "Mini Search Engine API",
        "description": "Log in on the website first to try the admin and history calls.",
        "version": "1.0",
    },
}

# The tabs above the results: (route, label, icon).
SECTIONS = [
    ("search.results", "All", "search"),
    ("search.images", "Images", "image"),
    ("search.videos", "Videos", "video"),
]


def create_app(config=None):
    """Build the Flask app. Tests pass a dict in `config` to override settings."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    if not app.testing:
        setup_logging()

    db.init_app(app)
    for blueprint in (search_bp, saved_bp, site_requests_bp, auth_bp, admin_bp, api_bp):
        app.register_blueprint(blueprint)
    register_error_handlers(app)
    # The page at /apidocs/. Without "auth", flasgger writes broken JavaScript.
    Swagger(app, template=API_DOCS, config={"auth": {}}, merge=True)

    @app.before_request
    def load_user():
        """Before every page, look up who is logged in."""
        g.user = auth_service.get_user(session.get("user_id"))

    @app.context_processor
    def share_user():
        """Let every template use `current_user` and `saved_ids()`."""
        return {"current_user": g.get("user"), "saved_ids": saved_ids}

    @app.context_processor
    def share_sections():
        """Tell the templates which tabs there are and which one is open."""
        # On the home page the tab is in the address: /?tab=images
        wanted = f"search.{request.args['tab']}" if "tab" in request.args else request.endpoint
        is_section = wanted in [name for name, _, _ in SECTIONS]
        return {"sections": SECTIONS, "section": wanted if is_section else "search.results"}

    app.add_template_filter(site_info, "site")
    app.add_template_filter(group_by_folder, "by_folder")

    with app.app_context():
        db.create_all()
        add_missing_columns()
        add_missing_indexes()

    return app
