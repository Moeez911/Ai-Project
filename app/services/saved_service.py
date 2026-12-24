"""The websites people save on the home page (Member C).

`owner` says whose list it is: {"user_id": 5} or {"visitor": "a1b2..."}.
"""
from app.models import SavedSite, db
from app.utils.site import site_info

MAX_SITES = 60


def get_sites(owner):
    """Return this person's saved websites, oldest first, so boxes never change places."""
    return db.session.query(SavedSite).filter_by(**owner).order_by(SavedSite.id).all()


def save_site(owner, url, name=""):
    """Save one website. Without a name, use the website's address, like bbc.com."""
    sites = get_sites(owner)
    if url in [site.url for site in sites]:
        raise ValueError("You already saved this website")
    if len(sites) >= MAX_SITES:
        raise ValueError(f"You can save at most {MAX_SITES} websites. Remove one first.")
    site = SavedSite(url=url, name=name or site_info(url)["name"][:60], **owner)
    db.session.add(site)
    db.session.commit()
    return site


def remove_site(owner, site_id):
    """Remove one website. Asking for the owner too stops people from removing other people's."""
    db.session.query(SavedSite).filter_by(id=site_id, **owner).delete()
    db.session.commit()


def give_to_user(visitor, user_id):
    """After a login, move what the visitor saved to their account."""
    already = [site.url for site in get_sites({"user_id": user_id})]
    for site in get_sites({"visitor": visitor}):
        if site.url in already:
            db.session.delete(site)
        else:
            site.user_id, site.visitor = user_id, None
    db.session.commit()
