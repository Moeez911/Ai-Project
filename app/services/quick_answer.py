"""The box above the results: a short answer from one of our own pages (Member B)."""
import re

from app.models import Page, db
from app.services.media_search import first_images
from app.services.ranking import title_share
from app.services.text_processing import tokenize
from app.services.topics import host_of

GOOD_SOURCES = {"simple.wikipedia.org", "ur.wikipedia.org", "en.wikipedia.org", "medlineplus.gov"}
MAX_LETTERS = 320
PREVIEW_WORDS = 150

# "Lahore is a city", "Dinosaurs were reptiles". In Urdu the verb stands at the end.
_VERB = r"\b(?:is|are|was|were)\b"
_URDU_VERB = r"(?:ہے|ہیں|تھا|تھی|تھے)\s*۔"


def find_quick_answer(terms, page_ids):
    """Return the answer from the first page whose title is exactly what was typed, or None."""
    pages = {page.id: page for page in db.session.query(Page).filter(Page.id.in_(page_ids))}
    for page_id in page_ids:
        page = pages[page_id]
        host = host_of(page.url)
        if host not in GOOD_SOURCES or title_share(set(terms), tokenize(page.title)) < 1:
            continue
        text = first_sentences(page.title, page.content)
        if text:
            return {
                "title": page.title,
                "text": text,
                "image": first_images([page_id]).get(page_id),
                "url": page.url,
                "host": host,
            }
    return None


def first_sentences(title, content):
    """Return the sentence that says what the title is, and what follows, up to about 320 letters.

    A Wikipedia page starts with a box of facts. So we look for the title followed
    by "is", "are", "was" or "were" in the same sentence.
    """
    name = re.escape(re.sub(r"\s*\(.*\)$", "", title or "").strip())
    if not name:
        return None
    text = _tidy(content)
    match = (
        re.search(rf"(?:(?:The|An?) )?\b{name}[^.!?]{{0,220}}?{_VERB} [^.]{{15}}", text, re.IGNORECASE)
        or re.search(rf"{name}[^۔]{{10,400}}?{_URDU_VERB}", text)
    )
    if match is None:
        return None
    text = text[match.start():match.start() + 2 * MAX_LETTERS]
    # Stop at the end of a sentence. A dot after one letter, as in J. K. Rowling, is not an end.
    ends = [end.end() for end in re.finditer(r"(?<!\b\w)[.!?۔](?=\s|$)", text)]
    inside = [end for end in ends if end <= MAX_LETTERS]
    if inside:
        return text[:inside[-1]]
    return text[:ends[0]] if ends else text[:MAX_LETTERS].rpartition(" ")[0] + "..."


def _tidy(content):
    """Take out the empty brackets and the spaces before commas that are left when HTML becomes text."""
    text = re.sub(r"\s+", " ", content or "")
    text = re.sub(r"\[ ?\w+ ?\]", "", text)
    text = re.sub(r"\s+([,.;:!?)۔،])", r"\1", text)
    return re.sub(r"\(\s*[,;]*\s*\)|(?<=\()\s+", "", text)


def get_preview(page_id):
    """Return the start of a saved page, or None if there is no such page."""
    page = db.session.get(Page, page_id)
    if page is None:
        return None
    words = _tidy(page.content).split()
    return {
        "title": page.title or page.url,
        "url": page.url,
        "host": host_of(page.url),
        "text": " ".join(words[:PREVIEW_WORDS]) + ("..." if len(words) > PREVIEW_WORDS else ""),
        "image": first_images([page_id]).get(page_id),
        "crawled_at": page.crawled_at.isoformat(timespec="seconds") + "Z" if page.crawled_at else None,
    }
