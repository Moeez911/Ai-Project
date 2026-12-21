from flask import Flask

from app.config import Config
from app.models import db
from app.routes.search import search_bp


def create_app(config=None):
    """Build the Flask app. Tests pass a dict in `config` to override settings."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    db.init_app(app)
    app.register_blueprint(search_bp)

    with app.app_context():
        db.create_all()

    return app
