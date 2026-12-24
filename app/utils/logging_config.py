"""Write the app's messages to the console and to logs/app.log (Member C)."""
import logging
from logging.config import dictConfig
from pathlib import Path

LOG_FILE = Path(__file__).resolve().parents[2] / "logs" / "app.log"


def is_not_web_request(record):
    """Flask's server writes a line for every request. Keep those out of the file."""
    return not record.name.startswith("werkzeug")


def setup_logging():
    LOG_FILE.parent.mkdir(exist_ok=True)
    dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "simple": {"format": "%(asctime)s %(levelname)s %(module)s: %(message)s"},
        },
        "filters": {
            "no_requests": {"()": lambda: is_not_web_request},
        },
        "handlers": {
            "console": {"class": "logging.StreamHandler", "formatter": "simple"},
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "formatter": "simple",
                "filters": ["no_requests"],
                "filename": str(LOG_FILE),
                # At 1 MB start a new file, and keep the 3 newest old ones.
                "maxBytes": 1_000_000,
                "backupCount": 3,
                "encoding": "utf-8",
                "delay": True,
            },
        },
        "root": {"level": logging.INFO, "handlers": ["console", "file"]},
    })
