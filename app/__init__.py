"""Build the app and join all its parts (Member C)."""
from flasgger import Swagger
from flask import Flask, g, session

from app.config import Config
from app.models import db
from app.routes.admin import admin_bp
from app.routes.api import api_bp
from app.routes.auth import auth_bp
from app.routes.search import search_bp
from app.services import auth_service
from app.utils.errors import register_error_handlers
from app.utils.logging_config import setup_logging

API_DOCS = {
    "info": {
        "title": "Mini Search Engine API",
        "description": "Log in on the website first to try the admin and history calls.",
        "version": "1.0",
    },
}


def create_app(config=None):
    """Build the Flask app. Tests pass a dict in `config` to override settings."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    if not app.testing:
        setup_logging()

    db.init_app(app)
    for blueprint in (search_bp, auth_bp, admin_bp, api_bp):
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
        """Let every template use `current_user`."""
        return {"current_user": g.get("user")}

    with app.app_context():
        db.create_all()

    return app
