"""Database models, one file per table (Member A).

Import each model here once it exists, so create_app() creates its table.
"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
