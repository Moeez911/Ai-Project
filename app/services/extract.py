"""Take the real text out of a web page (Member A).

A page is full of things that are not its text: menus, side boxes, "this article needs more
sources", adverts, cookie questions. We find them by how the page is built (the names of the
tags and their classes), never by throwing away words, because a word can be right somewhere else.
"""
import re
from urllib.parse import urlsplit

MIN_PARAGRAPH = 60   # letters. Shorter ones are captions and "Skip to content".
MAX_INTRO = 1500
INTRO_BEFORE = 1500   # a paragraph that starts later than this is not the start of the page

# What is never text of the page, on any website.
_ALWAYS = """
    script, style, noscript, template, svg, nav, aside, form, button, select, dialog,
    [role=navigation], [role=banner], [role=contentinfo], [role=complementary], [role=search], [role=dialog],
    [hidden], [aria-hidden=true], [style*='display:none'], [style*='display: none'],
    .sr-only, .visually-hidden, .screen-reader-text, .skip-link, .breadcrumb, .breadcrumbs,
    .cookie-banner, .cookie-consent, #onetrust-consent-sdk, .share, .social-share, .newsletter,
    .ad, .ads, .advert, .advertisement, .sponsored, [id^=google_ads], ins.adsbygoogle
"""
# Wikipedia and other wikis: notes for the writers, boxes with links, footnotes.
_WIKI = """
    .hatnote, .ambox, .tmbox, .ombox, .mbox-small, .navbox, .vertical-navbox, .sidebar, .side-box, .sistersitebox,
    .metadata, .mw-editsection, sup.reference, .references, .reflist, .refbegin, .toc, #toc, .catlinks, .noprint, .printfooter,
    .shortdescription, .authority-control, .navigation-not-searchable, .mw-jump-link, .mw-empty-elt, .stub,
    .msgbox, .notaninfobox, .navbox-inner, .pi-navigation
"""
# Manuals: links to the next chapter, the sign next to a heading, "copy this code".
_MANUAL = """
    .sphinxsidebar, .headerlink, div.related, .copybutton, .prev-next, .page-footer, .left-sidebar, .document-toc,
    .baseline-indicator, .language-menu, .feedback-section, .dropdown-panel, .dropdown-menu, .dropdown-trigger, .ocpArticleFeedback, .supLeftNav, .action-container
"""
NOISE = ", ".join(" ".join(part.split()) for part in (_ALWAYS, _WIKI, _MANUAL))
# Which part is the main part, best sign first.
_MAIN = ("#mw-content-text", "main article", "main", "[role=main]", "article", "[itemprop=articleBody]", "#content", ".content")

_NEW_LINE = {
    "address", "article", "blockquote", "br", "dd", "div", "dl", "dt", "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5",
    "h6", "header", "hr", "li", "main", "ol", "p", "pre", "section", "table", "tr", "ul",
}


def find_main(soup):
    """Return the part of the page with its real text. If the page does not say which part it is, look for it."""
    parts = [part for part in map(soup.select_one, _MAIN) if part]
    sizes = [len(part.get_text(strip=True)) for part in parts]
    # Some pages have a small <article> for each link to another story. That is not the main part.
    for part, size in zip(parts, sizes):
        if size and size >= 0.5 * max(sizes):
            return part
    return _fullest_part(soup) or soup.body or soup


def _fullest_part(soup):
    """Return the part with the most text in its own paragraphs, or None if no part stands out."""
    points = {}
    for paragraph in soup.find_all("p"):
        size = len(paragraph.get_text(strip=True)) - _link_letters(paragraph)
        if size >= MIN_PARAGRAPH and paragraph.parent is not None:
            entry = points.setdefault(id(paragraph.parent), [0, paragraph.parent])
            entry[0] += size
    if not points:
        return None
    size, part = max(points.values(), key=lambda entry: entry[0])
    everything = sum(entry[0] for entry in points.values())
    return part if size > 0.6 * everything else None


def remove_noise(part):
    for tag in part.select(NOISE):
        if not tag.decomposed:
            tag.decompose()


def remove_link_rows(part):
    """Remove the rows of links that books on a wiki have on top: "Blocks | Items | Mobs"."""
    for row in part.find_all("p"):
        if is_link_row(row):
            row.decompose()


def is_link_row(row):
    links = "".join(link.get_text() for link in row.find_all("a"))
    return bool(links) and re.sub(r"\W", "", links) == re.sub(r"\W", "", row.get_text())


def readable_text(tag):
    """Return the text with one line for each paragraph, heading, list item or row of a table."""
    pieces = []

    def read(part):
        for child in part.children:
            if isinstance(child, str):
                if type(child).__name__ == "NavigableString":  # not a comment
                    pieces.append(re.sub(r"\s+", " ", str(child)))
                continue
            name = child.name
            if name == "img":
                continue
            if name in _NEW_LINE:
                pieces.append("\n")
            read(child)
            if name in _NEW_LINE:
                pieces.append("\n")
            elif name in ("td", "th"):
                pieces.append(" ")

    read(tag)
    lines = (re.sub(r"[ \u200b\ufeff\xa0]+", " ", line).strip() for line in "".join(pieces).split("\n"))
    return "\n".join(line for line in lines if line)


def find_intro(main):
    """Return the first real paragraphs, or None if the page has no usable start.

    A page without one gets no summary. Then the search page shows words from the middle
    of the page, and never says that it is a summary.
    """
    everything = " ".join(readable_text(main).split())
    found, size = [], 0
    for tag in main.find_all(["p", "h2", "h3"]):
        if tag.name != "p":
            if found:
                break
            continue
        if tag.find_parent(["table", "li", "figure", "aside", "footer"]):
            continue
        text = " ".join(readable_text(tag).split())
        is_real = len(text) >= MIN_PARAGRAPH and text.endswith((".", "!", "?", ":", "۔", ")")) and _link_letters(tag) < 0.6 * len(text)
        if not found and everything.find(text[:80]) > INTRO_BEFORE:
            break
        if is_real or (found and len(text) > 20):
            found.append(text)
            size += len(text)
        if size > 500:
            break
    return " ".join(found)[:MAX_INTRO] or None


def find_title(soup, url):
    """Return the title without the name of the website at the end."""
    title = " ".join(soup.title.get_text().split()) if soup.title else ""
    heading = soup.select_one("h1")
    if not title:
        return " ".join(heading.get_text(" ").split()) if heading else ""
    site = soup.select_one("meta[property='og:site_name']")
    names = [_letters(site.get("content") or "")] if site else []
    names.append(_letters((urlsplit(url).hostname or "").removeprefix("www.").rpartition(".")[0]))
    while True:
        start, separator, end = _split_last(title)
        name = _letters(end)
        if not separator or not start or len(name) < 3 or not any(known and (name in known or known in name) for known in names):
            return title
        title = start


def _split_last(title):
    """Split "Lists - Learn - MDN" into ("Lists - Learn", " - ", "MDN")."""
    match = re.fullmatch(r"(.+)( [-–—|·:] | \| ?)(.+)", title)
    return match.groups() if match else (title, "", "")


def _letters(text):
    """Return only the small letters: "Python 3.14.0 documentation" is "pythondocumentation"."""
    return re.sub(r"[^a-z]", "", text.lower())


def _link_letters(tag):
    return sum(len(link.get_text(strip=True)) for link in tag.find_all("a"))


def page_description(soup):
    """Return what the page says about itself in its head, or None."""
    tag = soup.select_one("meta[name=description], meta[property='og:description']")
    return " ".join((tag.get("content") or "").split()) or None if tag else None
