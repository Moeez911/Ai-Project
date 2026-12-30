"""The websites people save on their page Saved websites (Member C).

`owner` says whose list it is: {"user_id": 5} or {"visitor": "a1b2..."}.
"""
from app.models import SavedSite, db
from app.utils.site import site_info

MAX_SITES = 60


def get_sites(owner):
    """Return this person's saved websites in the order they chose."""
    sites = db.session.query(SavedSite).filter_by(**owner).all()
    return sorted(sites, key=lambda site: (site.position or 0, site.id))


def group_by_folder(sites):
    """Return (sites in no folder, {folder name: its sites})."""
    loose, folders = [], {}
    for site in sites:
        if site.folder:
            folders.setdefault(site.folder, []).append(site)
        else:
            loose.append(site)
    return loose, folders


def save_site(owner, url, name="", folder=""):
    """Save one website. Without a name, use the website's address, like bbc.com."""
    sites = get_sites(owner)
    if url in [site.url for site in sites]:
        raise ValueError("You already saved this website")
    if len(sites) >= MAX_SITES:
        raise ValueError(f"You can save at most {MAX_SITES} websites. Remove one first.")
    site = SavedSite(
        url=url,
        name=name or site_info(url)["name"][:60],
        folder=folder or None,
        position=_after(sites),
        **owner,
    )
    db.session.add(site)
    db.session.commit()
    return site


def change_site(owner, site_id, name, folder, url=None):
    """Give a saved website another name, folder or address."""
    site = _find(owner, site_id)
    if site:
        if url and url != site.url:
            if url in [other.url for other in get_sites(owner)]:
                raise ValueError("You already saved this website")
            site.url = url
        site.name = name or site_info(site.url)["name"][:60]
        site.folder = folder or None
        db.session.commit()


def set_order(owner, site_ids):
    """Put the websites in the order of `site_ids`. Ids of other people are ignored."""
    places = {site_id: place for place, site_id in enumerate(site_ids)}
    for site in get_sites(owner):
        if site.id in places:
            site.position = places[site.id]
        else:
            site.position = (site.position or 0) + len(places)  # not in the list: goes to the end
    db.session.commit()


def remove_site(owner, site_id):
    """Remove one website. Asking for the owner too stops people from removing other people's."""
    db.session.query(SavedSite).filter_by(id=site_id, **owner).delete()
    db.session.commit()


def give_to_user(visitor, user_id):
    """After a login, move what the visitor saved to their account."""
    mine = get_sites({"user_id": user_id})
    already = [site.url for site in mine]
    place = _after(mine)
    for number, site in enumerate(get_sites({"visitor": visitor})):
        if site.url in already:
            db.session.delete(site)
        else:
            site.user_id, site.visitor, site.position = user_id, None, place + number
    db.session.commit()


def _find(owner, site_id):
    return db.session.query(SavedSite).filter_by(id=site_id, **owner).first()


def _after(sites):
    """Return the place behind the last website."""
    return max(((site.position or 0) for site in sites), default=-1) + 1
