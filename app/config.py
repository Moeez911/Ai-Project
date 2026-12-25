import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-key")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///search.db")
    CRAWL_DELAY = float(os.getenv("CRAWL_DELAY", "1.0"))
    BM25_WEIGHT = float(os.getenv("BM25_WEIGHT", "0.8"))

    # The full crawl starts again by itself when the last one is a week old.
    WEEKLY_CRAWL = os.getenv("WEEKLY_CRAWL", "true").lower() == "true"
    # Only for trying the crawler on a website on your own computer.
    ALLOW_LOCAL_SITES = os.getenv("ALLOW_LOCAL_SITES", "false").lower() == "true"

    # Other websites cannot send forms to ours in the name of a logged-in user.
    SESSION_COOKIE_SAMESITE = "Lax"

    # SQLite lets one writer in at a time. Wait up to 60 seconds for a turn, so a
    # crawl does not fail because the index is being rebuilt.
    if SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"timeout": 60}}
