"""Try the search in the terminal:  python scripts/try_search.py

It uses a few practice pages in memory, so it never touches the real database.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.models import Page, db  # noqa: E402
from app.services.indexer import rebuild_index  # noqa: E402
from app.services.search_service import search  # noqa: E402

PRACTICE_PAGES = [
    ("Learn Python", "Python is a friendly language. Learning Python is fun for beginners."),
    ("Python lists", "A list in Python keeps many things in order. Lists can grow and shrink."),
    ("Java basics", "Java is a language used for Android apps and big company systems."),
    ("Machine learning", "Machine learning with Python teaches computers using examples."),
    ("New York pizza", "The best pizza in New York is thin, hot and cheap."),
    ("York castle", "York is an old city in England. A new museum opened near the castle."),
    ("Running shoes", "Good shoes help you run faster. She runs every day."),
]


def main():
    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        for number, (title, content) in enumerate(PRACTICE_PAGES, start=1):
            db.session.add(Page(url=f"http://practice/{number}", title=title, content=content))
        db.session.commit()
        print("Index built:", rebuild_index())
        print('Try:  python   |   "new york"   |   python OR java   |   running')

        while True:
            try:
                query = input("\nSearch (press Enter to stop): ").strip()
            except EOFError:
                break
            if not query:
                break
            answer = search(query)
            print(f"{answer['total']} results in {answer['took_ms']} ms")
            for place, result in enumerate(answer["results"], start=1):
                print(f"{place}. {result['title']}  (score {result['score']})")
                print(f"   {result['snippet']}")


if __name__ == "__main__":
    main()
