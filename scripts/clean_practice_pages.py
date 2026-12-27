"""Take the made-up practice shop (books.toscrape.com, quotes.toscrape.com) out of your database.

    python scripts/clean_practice_pages.py             only counts, changes nothing
    python scripts/clean_practice_pages.py --delete    makes a backup, deletes, builds the index again

Stop the website first. It is safe to run twice: the second time there is nothing left to delete.
Accounts, searches, saved websites and all other pages stay as they are.
"""
import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.models import Alias, Link, Media, MediaPosting, Page, Posting, db  # noqa: E402
from app.services.indexer import rebuild_index  # noqa: E402
from app.services.practice_sites import PRACTICE_SITES, is_practice_site  # noqa: E402

AT_ONCE = 500  # SQLite does not like very long questions


def find_practice_pages():
    """Return the ids of the pages whose address is on a practice website. The full address is checked, not a part of it."""
    return sorted(page_id for page_id, url in db.session.query(Page.id, Page.url) if is_practice_site(url))


def _parts(ids):
    return [ids[start:start + AT_ONCE] for start in range(0, len(ids), AT_ONCE)]


def _related_rows(page_ids):
    """Yield (what it is, question) for everything that belongs to these pages. The pages come last."""
    for ids in _parts(page_ids):
        media = db.session.query(Media.id).filter(Media.page_id.in_(ids))
        yield "words in the index", db.session.query(Posting).filter(Posting.page_id.in_(ids))
        yield "words of pictures in the index", db.session.query(MediaPosting).filter(MediaPosting.media_id.in_(media))
        yield "pictures and videos", db.session.query(Media).filter(Media.page_id.in_(ids))
        yield "links on these pages", db.session.query(Link).filter(Link.from_page_id.in_(ids))
        yield "other names for these pages", db.session.query(Alias).filter(Alias.page_id.in_(ids))
        yield "pages", db.session.query(Page).filter(Page.id.in_(ids))


def count_rows(page_ids):
    counts = {}
    for name, rows in _related_rows(page_ids):
        counts[name] = counts.get(name, 0) + rows.count()
    return counts


def database_file():
    """Return the database file, or stop. Only a SQLite file on this computer may be cleaned."""
    url = db.engine.url
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        sys.exit("This script only cleans a SQLite file on your own computer.")
    path = Path(url.database).resolve()
    if not path.is_file():
        sys.exit(f"There is no database at {path}")
    return path


def make_backup(path):
    """Copy the database next to itself and check that the copy is whole. Return its path."""
    copy = path.with_name(f"{path.stem}-backup-{datetime.now():%Y%m%d-%H%M%S}{path.suffix}")
    source, target = sqlite3.connect(path), sqlite3.connect(copy)
    try:
        source.backup(target)  # this copies the latest changes too, which copying the file would not
        if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            sys.exit("The backup is not right, so nothing was deleted.")
    finally:
        source.close()
        target.close()
    return copy


def delete_pages(page_ids):
    """Delete the pages and everything that belongs to them, all or nothing. Return the counts."""
    counts = {}
    try:
        for ids in _parts(page_ids):  # links from real pages stay, but they no longer lead to a saved page
            db.session.query(Link).filter(Link.to_page_id.in_(ids)).update({Link.to_page_id: None}, synchronize_session=False)
        for name, rows in _related_rows(page_ids):
            counts[name] = counts.get(name, 0) + rows.delete(synchronize_session=False)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return counts


def main():
    parser = argparse.ArgumentParser(description="Remove the practice shop pages from the database.")
    parser.add_argument("--delete", action="store_true", help="really delete (without this it only counts)")
    options = parser.parse_args()
    with create_app().app_context():
        path = database_file()
        page_ids = find_practice_pages()
        total = db.session.query(Page).count()
        print(f"Database: {path}\nWebsites: {', '.join(sorted(PRACTICE_SITES))}")
        print(f"{len(page_ids)} of {total} pages are practice pages")
        if not page_ids:
            print("Nothing to clean.")
            return
        for name, count in count_rows(page_ids).items():
            print(f"  {count:>8,} {name}")
        if not options.delete:
            print("Nothing was changed. Run it again with --delete to delete them.")
            return
        print("Backup:", make_backup(path))
        delete_pages(page_ids)
        print("Deleted. Building the index again:", rebuild_index())
        print(f"{db.session.query(Page).count()} pages are left, {len(find_practice_pages())} of them practice pages.")


if __name__ == "__main__":
    main()
