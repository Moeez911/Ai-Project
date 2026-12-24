"""Accounts: make one, and check a login (Member C)."""
import logging

from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.models import User, db

logger = logging.getLogger(__name__)


def register(username, password):
    """Save a new normal user and return it. Only scripts/seed.py makes admins."""
    if find_user(username):
        raise ValueError("That username is taken")
    # The hash is a scramble that cannot be turned back into the password.
    user = User(username=username, password_hash=generate_password_hash(password), role="user")
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:  # somebody took the name a moment ago
        db.session.rollback()
        raise ValueError("That username is taken") from None
    logger.info("New user %s", user.id)
    return user


def check_login(username, password):
    """Return the user, or None if the name or the password is wrong."""
    user = find_user(username or "")
    if user and check_password_hash(user.password_hash, password or ""):
        return user
    logger.warning("Failed login")
    return None


def find_user(username):
    """Find a user by name. Admin and admin are the same person."""
    return db.session.query(User).filter(db.func.lower(User.username) == username.strip().lower()).first()


def get_user(user_id):
    return db.session.get(User, user_id) if user_id else None
