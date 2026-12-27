"""Add new columns to an old database, so nobody has to delete theirs (Member C).

db.create_all() makes new tables, but it never changes a table that is already there.
"""
from sqlalchemy import inspect, text

from app.models import db


def add_missing_columns():
    """Compare every table with its model and add the columns the table does not have yet.

    New columns must be allowed to be empty, because the old rows have no value for them.
    """
    inspector = inspect(db.engine)
    for table in db.metadata.sorted_tables:
        existing = {column["name"] for column in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name not in existing:
                kind = column.type.compile(db.engine.dialect)
                db.session.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {kind}'))
    db.session.commit()


def add_missing_indexes():
    """Make the indexes an old database does not have yet.

    They are compared by their columns, because the names change with every re-index.
    """
    inspector = inspect(db.engine)
    for table in db.metadata.sorted_tables:
        existing = [tuple(index["column_names"]) for index in inspector.get_indexes(table.name)]
        for index in table.indexes:
            if tuple(column.name for column in index.columns) not in existing:
                index.create(db.engine)
