"""The box above the results: a short answer from one of our own pages (Member B)."""
import re

from app.models import Page, db
from app.services.media_search import first_images
from app.services.page_facts import main_facts
from app.services.questions import find_fact
from app.services.topics import host_of

GOOD_SOURCES = {"simple.wikipedia.org", "ur.wikipedia.org", "en.wikipedia.org", "medlineplus.gov"}
MAX_LETTERS = 320
PREVIEW_WORDS = 150

_URDU_VERB = r"(?:ہے|ہیں|تھا|تھی|تھے)\s*۔"


def find_quick_answer(page_ids, wanted=None):
    """Return the answer from the best of these pages, or None.

    The pages are the best results whose title is exactly what was typed. `wanted` is the
    fact somebody asks for, such as "age", see questions.py.
    """
    pages = {page.id: page for page in db.session.query(Page).filter(Page.id.in_(page_ids))}
    # A page with facts says more than one without, so it goes first. The order is kept otherwise.
    for page_id in sorted(page_ids, key=lambda page_id: not pages[page_id].facts):
        page = pages[page_id]
        host = host_of(page.url)
        text = short_answer(page) if host in GOOD_SOURCES else None
        if text:
            return {
                "page_id": page_id,
                "title": page.title,
                "description": page.description,
                "text": text,
                "fact": find_fact(page.facts or [], wanted),
                "facts": main_facts(page.facts or []),
                "related": page.related or [],
                "image": first_images([page_id]).get(page_id),
                "url": page.url,
                "host": host,
                "can_be_simpler": host == "en.wikipedia.org",
            }
    return None


def short_answer(page):
    """Return a few sentences that say what the page is about, or None."""
    if page.summary:
        return cut_sentences(page.summary)
    return first_sentences(page.title, page.content)  # saved before we had summaries


def first_sentences(title, content):
    """Return the sentence that says what the title is, and what follows, up to about 320 letters."""
    name = re.sub(r"\s*\(.*\)$", "", title or "").strip()
    text = _tidy(content)
    start = _find_start(name, text) if name else None
    return None if start is None else cut_sentences(text[start:])


def cut_sentences(text):
    """Return the first sentences, up to about 320 letters."""
    text = text[:2 * MAX_LETTERS]
    # Stop at the end of a sentence. A dot after one letter, as in J. K. Rowling, is not an end.
    ends = [end.end() for end in re.finditer(r"(?<!\b\w)[.!?۔](?=\s|$)", text)]
    inside = [end for end in ends if end <= MAX_LETTERS]
    if inside:
        return text[:inside[-1]]
    return text[:ends[0]] if ends else text[:MAX_LETTERS].rpartition(" ")[0] + "..."


def _find_start(name, text):
    """Return where the first real sentence about `name` starts, or None.

    A Wikipedia page starts with a box of facts and picture captions, so the first
    place with the name is often wrong. We want "Lahore (Urdu: ...) is a city":
    the name, perhaps an extra between brackets or commas, then "is", "are", "was" or "were".
    """
    # People often have more names on their page: "Elon Reeve Musk", "Imran Ahmed Khan Niazi".
    letters = r"(?: [A-Z][\w.]*){0,2} ".join(re.escape(word) for word in name.split())
    # The name starts with a capital letter, or it stands after "The", "A" or "An".
    subject = (
        rf"(?:\b(?:(?:An?|The) \w+,? or )?(?:The|An?|the|an?) (?i:{re.escape(name)})"
        rf"|(?<!\w){re.escape(name[0].upper())}{letters.removeprefix(re.escape(name[0]))}(?: (?!{letters})[A-Z]\w+)?)(?:e?s)?"
    )
    brackets = r" ?\([^)]{0,250}\)"
    commas = r",? (?:or|also|sometimes|often|officially|commonly) [^.]{1,150}?|,[^.]{1,200}?,"
    match = (
        # "X is a ..." says what X is. "X was the first to ..." is more often a caption.
        re.search(rf"{subject}(?:{brackets})?(?:{commas})?,? (?:(?:is|are) the|(?:is|are|was|were) (?:an?|any|one))\b(?!-)", text)
        # With an extra in the middle, any sentence will do: "The Moon, also known as Luna, is Earth's ..."
        or re.search(rf"{subject}(?:{brackets}(?:{commas})?|{commas}),? (?:is|are|was|were)\b", text)
        # In Urdu the verb stands at the end of the sentence.
        or re.search(rf"(?<!\w){re.escape(name)}(?!\w)[^۔]{{10,300}}?{_URDU_VERB}", text)
    )
    return match.start() if match else None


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
