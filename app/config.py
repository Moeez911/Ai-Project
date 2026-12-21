import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-key")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///search.db")
    CRAWL_DELAY = float(os.getenv("CRAWL_DELAY", "1.0"))
    BM25_WEIGHT = float(os.getenv("BM25_WEIGHT", "0.8"))
