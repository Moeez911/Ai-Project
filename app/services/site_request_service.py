"""People ask for a website, an admin says yes or no (Member A)."""
from app.models import Page, SiteRequest, db
from app.services.crawler import create_job, normalize_url, resolve_url, start_in_background
from app.services.practice_sites import is_practice_site
from app.services.safe_requests import check_public_address

MAX_WAITING = 5  # for one person, so nobody can fill the admin's list
PAGES_PER_SITE = 50
CLICKS_DEEP = 2


def add_request(typed, user_id):
    """Save a request. Raise ValueError with a message to show if it is not possible."""
    typed = (typed or "").strip()
    if typed and "://" not in typed:
        typed = "https://" + typed  # people type example.com
    url = resolve_url(typed, "") if typed else None
    if url is None or any(letter.isspace() for letter in url):
        raise ValueError("Type a web address, such as https://example.com/")
    if is_practice_site(url):
        raise ValueError("That is a practice website with made-up pages, so we don't add it")

    if db.session.query(Page.id).filter(Page.url == normalize_url(url, ""), Page.crawled_at.isnot(None)).first():
        raise ValueError("This page is already in the search")
    if db.session.query(SiteRequest.id).filter_by(url=url, status="waiting").first():
        raise ValueError("Somebody already asked for this website. It is waiting for an admin.")
    if db.session.query(SiteRequest).filter_by(user_id=user_id, status="waiting").count() >= MAX_WAITING:
        raise ValueError(f"You already have {MAX_WAITING} websites waiting. Wait until an admin has looked at them.")
    check_public_address(url)

    request = SiteRequest(url=url, user_id=user_id)
    db.session.add(request)
    db.session.commit()
    return request


def get_my_requests(user_id):
    """Return this person's requests, newest first."""
    rows = db.session.query(SiteRequest).filter_by(user_id=user_id).order_by(SiteRequest.id.desc()).limit(20)
    return [_to_dict(row) for row in rows]


def get_waiting():
    """Return the requests an admin still has to look at, oldest first."""
    rows = db.session.query(SiteRequest).filter_by(status="waiting").order_by(SiteRequest.id)
    return [{**_to_dict(row), "asked_by": row.user.username if row.user else None} for row in rows]


def approve(request_id, admin_id, app):
    """Say yes: crawl the website in the background, then update the index. Return its address."""
    request = _decide(request_id, "approved")
    # Saved first, so two clicks at the same moment cannot start two crawls.
    request.crawl_job_id = create_job(request.url, PAGES_PER_SITE, CLICKS_DEEP, started_by=admin_id)
    db.session.commit()
    start_in_background(app, request.crawl_job_id)
    return request.url


def reject(request_id):
    """Say no. Return the address."""
    return _decide(request_id, "rejected").url


def get_approved_urls():
    """Return the approved websites. The weekly crawl reads them again."""
    rows = db.session.query(SiteRequest.url).filter_by(status="approved").order_by(SiteRequest.id)
    return list(dict.fromkeys(url for (url,) in rows if not is_practice_site(url)))


def _decide(request_id, status):
    # Only a waiting request can change. The database checks and changes it in one step.
    changed = db.session.query(SiteRequest).filter_by(id=request_id, status="waiting").update({"status": status})
    db.session.commit()
    if not changed:
        raise ValueError("Somebody already decided about this website")
    return db.session.get(SiteRequest, request_id)


def _to_dict(row):
    return {
        "id": row.id,
        "url": row.url,
        "status": row.status,
        "created_at": row.created_at.isoformat(timespec="seconds") + "Z",
    }
