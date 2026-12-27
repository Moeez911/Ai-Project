"""Read what a page is about: who or what it is, and the key facts (Member A).

A Wikipedia article starts with a box of facts and then says in one sentence what
the thing is. We keep both, so the search page can answer "who is Batman?".
"""
import copy
import re

from app.services.extract import find_intro, find_main, is_link_row, page_description, remove_noise

MAX_FACTS = 40      # we save many, so we can answer "how tall is ...", but show only a few
MAX_FACT = 250      # letters. Longer rows are lists that nobody reads.
MAX_SHOWN = 5
MAX_SHOWN_FACT = 110
MAX_SUMMARY = 1500
MAX_RELATED = 8
MAX_MEANINGS = 8

# Parts of an article that are not normal text: footnotes, sounds, hidden dates.
_NOISE = "style, script, .reference, .noprint, .IPA, .respell, .ext-phonos, .geo-inline, .geo-default, .hatnote, .metadata, .mw-empty-elt, [style*='display:none'], [style*='display: none']"
# Rows of the box that say little about the thing itself. We never show them by themselves.
_DULL = {
    "monarch", "coordinates", "listing", "native name", "years", "preceded by", "succeeded by", "president", "prime minister", "website", "official website", "signature", "motto",
    "anthem", "flag", "iso 3166 code", "calling code", "internet tld", "time zone", "date format", "drives on",
}


def find_about(soup):
    """Return {"description", "summary", "facts", "related", "meanings"} for one page.

    A part we can't find is None or []. "meanings" is only for a page such as Mercury,
    which says that the word can be a planet, a metal or a god.

    This must run before parse_page(), which takes the page apart.
    """
    article = soup.select_one("#mw-content-text")
    if article is None:
        own_words = page_description(soup)
        main = copy.copy(find_main(soup))  # a copy, because parse_page() still needs the menus for their links
        remove_noise(main)
        return {
            "description": own_words[:200] if own_words else None,
            "summary": (find_intro(main) or own_words or "")[:MAX_SUMMARY] or None,
            "facts": [], "related": [], "meanings": [],
        }

    short = article.select_one(".shortdescription")
    paragraphs = _first_paragraphs(article)
    summary = " ".join(filter(None, map(_text, paragraphs)))
    many = re.search(r"\brefers? to:?$", summary) or (short and re.search(r"same term|^name list", _text(short), re.IGNORECASE))
    return {
        "description": _text(short)[:200] or None if short else None,
        "summary": summary[:MAX_SUMMARY] or None,
        "facts": _facts(article),
        "related": _related(paragraphs),
        "meanings": _meanings(article) if many else [],
    }


def _first_paragraphs(article):
    """Return the paragraphs above the first heading. They say what the article is about."""
    found = []
    for tag in article.find_all(["p", "h2"]):
        if tag.name == "h2":
            break
        if tag.find_parent("table") is None and tag.get_text(strip=True) and not is_link_row(tag):
            found.append(tag)
    return found


def _facts(article):
    """Return the rows of the box: [["Created by", "Bob Kane, Bill Finger"], ...]

    A row with a dot belongs to the title above it: "Population: 2023 census".
    """
    box = article.select_one(".infobox")
    facts, title = [], ""
    for row in box.find_all("tr") if box else []:
        name, value = row.find("th"), row.find("td")
        if name is None:
            continue
        name = _text(name)
        inside = name.startswith("•")
        name = name.strip(" •:")
        if not inside:
            title = name
        if value is None or value.find("table"):  # the rows of the small table come by themselves
            continue
        value = _text(value)
        if inside and title and name.lower() not in _DULL:
            name = f"{title}: {name}"
        if not 1 < len(name) <= 60 or not 1 < len(value) <= MAX_FACT or name[0].isdigit():
            continue
        facts.append([name, value])
        if len(facts) == MAX_FACTS:
            break
    return facts


def main_facts(facts):
    """Return the few rows that are worth showing on the card."""
    good = [
        [name, value] for name, value in facts
        if name.lower() not in _DULL and ": " not in name and len(name) <= 30 and len(value) <= MAX_SHOWN_FACT
    ]
    return good[:MAX_SHOWN]


def _related(paragraphs):
    """Return the names of the articles that the first paragraphs link to."""
    names = []
    for paragraph in paragraphs:
        for link in paragraph.select("a[title][href*='/wiki/']"):
            name = link["title"]
            if ":" not in name and len(name) <= 40:
                names.append(name)
    return list(dict.fromkeys(names))[:MAX_RELATED]


def _meanings(article):
    """Return the names on a page with many meanings: Mercury (planet), Mercury (element)..."""
    names = [link["title"] for link in article.select("li a[title][href*='/wiki/']")]
    return list(dict.fromkeys(
        name for name in names if not re.search(r":|\(disambiguation\)|[Pp]age does not exist", name)
    ))[:MAX_MEANINGS]


def _text(tag):
    """Return the text of a tag on one line, without footnotes. The items of a list get commas."""
    noise = {id(part) for part in tag.select(_NOISE)}
    pieces = []

    def read(part):
        for child in part.children:
            if isinstance(child, str):
                if type(child).__name__ == "NavigableString":  # not a comment
                    pieces.append(str(child))
            elif id(child) not in noise:
                if child.name in ("li", "br") and "".join(pieces).strip():
                    pieces.append(", ")
                if child.name == "div":
                    pieces.append(" ")
                read(child)

    read(tag)
    text = re.sub(r"[\u200b\ufeff]", "", "".join(pieces))
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\bpronounced\b[\s;,]*(?=born|or\b|\))", "", text)
    text = re.sub(r"\(\s*[;,]*\s*\)", "", text)                # brackets that are empty now
    text = re.sub(r"(?<=\()[\s;,]+", "", text)
    text = re.sub(r"\s+([,.;:!?)])", r"\1", text)
    return re.sub(r"(,\s*)+(?=,|$)|(?<=[(\w]),(?=\s*,)", "", re.sub(r"\s+", " ", text)).strip(" ,")
