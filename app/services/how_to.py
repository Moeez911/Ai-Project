"""Find the part of a page that answers "how to ..." (Member B).

A page is not an answer because it has the same words. For "how to make a door in Minecraft"
we want a few lines that are about a door, that say how it is made, on a page about Minecraft.
If there are no such lines we return None, and the search page says so honestly.
"""
import re
from functools import lru_cache

from app.services.synonyms import find_synonyms
from app.services.text_processing import tokenize

MAX_LETTERS = 420
MIN_LETTERS = 40
MAX_HEADING = 80
MANY_HEADINGS = 60
NEAR = 6  # "open" and "file" are together if there are fewer words than this between them

# Other words a guide uses for the same step.
_SAME_ACTION = {
    "make": "make made craft crafted crafting build create recipe ingredients",
    "craft": "make made craft crafted crafting recipe ingredients",
    "build": "make made craft build create construct",
    "create": "create make new add",
    "cook": "cook bake boil fry heat recipe ingredients",
    "bake": "bake oven recipe ingredients",
    "open": "open opens launch view access",
    "show": "show display view turn see reveal",
    "see": "show display view see",
    "hide": "hide",
    "change": "change set choose switch select replace",
    "set": "set change choose select",
    "delete": "delete remove erase",
    "remove": "remove delete uninstall",
    "install": "install installer installation download setup",
    "get": "get download obtain find",
    "use": "use using",
    "read": "read reads open",
    "write": "write writes",
    "fix": "fix repair solve",
    "find": "find locate search",
    "take": "take capture press",
}
# A guide tells you what to do. These words are in instructions, and much less in other texts.
_STEP = re.compile(
    r"\b(?:select|click|press|type|tap|choose|right-click|double-click|go to|run|enter|open|download|install|place|use|using|add|mix|"
    r"bake|crafted|recipe|ingredients|first|then|next|steps?|you can|you need|to do this|command|call|returns?|by)\b", re.IGNORECASE,
)


# How a line starts that tells you what to do: "Select ...", "To open ...", "In the menu, choose ...".
_ORDER = re.compile(
    r"(?:^|\n|[.:!?,>] |\band |\bthen )(?:first |then |next |simply |just )*(?:select|click|press|type|tap|choose|right-click|double-click|go to|run|enter|open|"
    r"download|install|place|put|add|mix|bake|heat|use)\b|(?:^|\n|[.!?] )(?:to|if you|how to) \w+|\byou (?:can|need|should|do this|must|will need)\b",
    re.IGNORECASE,
)


def find_steps(understood, page, subject=""):
    """Return the lines of this page that tell how to do it, or None."""
    needed = understood.meanings[0].needed
    weak = {stem for word in subject.split() for stem in tokenize(word)}
    if weak and not weak.intersection(needed):
        return None  # a manual about something the question does not name
    title = _with_synonyms(tokenize(page.title or "")) | weak
    actions = _action_stems(understood.verb)
    if not title.intersection(needed):
        return None  # the page is about something else and only mentions it

    best, best_points = None, 0
    lines = _lines(page.content)
    heading = ""
    for number, line in enumerate(lines):
        if _is_heading(line):
            heading = line
            continue
        text = _take(lines, number)
        if len(text) < MIN_LETTERS:
            continue
        here = _with_synonyms(tokenize(text))
        above = _with_synonyms(tokenize(heading))
        # What the question is about must be in the title or the heading. A page that only has the
        # words somewhere is about something else. With many words, one may be in the lines only.
        only_in_lines = [stem for stem in needed if stem not in above | title]
        if len(only_in_lines) > len(needed) // 3 or not here.issuperset(only_in_lines):
            continue
        # The thing itself, not only the place: "door", not only "Minecraft".
        things = [stem for stem in needed if stem not in weak] or needed
        if not here.intersection(things) and not (above | title).issuperset(things):
            continue
        doing = actions - set(things)  # in "make a crafting table", "crafting" is a part of the thing
        together = _says_it_together(line, doing, things)  # the answer starts at the line that says it
        # "Installing" above the lines, on a page about Python, says it too.
        if not together and not (doing & set(tokenize(f"{heading} {page.title}")) and (above | title).issuperset(things)):
            continue
        if not _ORDER.search(text):
            continue  # it tells about it, but not what to do
        does_it = bool(doing & set(tokenize(text))), bool(doing & set(tokenize(f"{heading} {page.title}")))
        steps = len(set(match.group().lower() for match in _STEP.finditer(text)))
        if not any(does_it) or not steps:
            continue
        points = (
            2 * does_it[0] + 2 * does_it[1] + min(steps, 4)
            + 2 * len(here.intersection(things)) / len(things) + len(above.intersection(things)) / len(things)
            + together
        )
        if points > best_points:
            best, best_points = text, points
    return best if best_points >= 5 else None


def tells_how(content, verb, things):
    """Return True if a page has a line that says the action and the thing: "crafted into ... doors"."""
    actions = _action_stems(verb) - set(things)
    if not actions or not things:
        return False
    # Most lines do not have the word, so we look for its letters first. That is much faster.
    thing = max(things, key=len)[:4]
    return any(
        thing in line.lower() and _says_it_together(line, actions, things, synonyms=False)
        for line in _lines(content)
    )


@lru_cache(maxsize=200)
def _action_stems(verb):
    words = _SAME_ACTION.get(verb, verb or "")
    return frozenset(stem for word in words.split() if word not in ("recipe", "ingredients") for stem in tokenize(word))


def _says_it_together(text, actions, things, synonyms=True):
    """Return points if one line says the action and then the thing, close together.

    "To open a file, ..." is what we look for. "Planks are needed to make beds" has the words
    "planks" and "make" too, but it does not say how to make planks.
    """
    best = 0
    for line in re.split(r"\n|(?<=[.!?])\s", text):
        stems = tokenize(line)
        for spot, stem in enumerate(stems):
            if stem not in actions:
                continue
            after = stems[spot + 1:spot + 1 + NEAR]
            if (_with_synonyms(after) if synonyms else set(after)).issuperset(things):
                starts = re.match(r"(to|if|how to)\b", line, re.IGNORECASE)
                best = max(best, 2 if not starts else 3 if starts[1].lower() == "if" else 6)
    return best


def _with_synonyms(stems):
    """Return the stems, and the stems that mean the same."""
    found = set(stems)
    return found.union(*(find_synonyms(stem) for stem in found))


def _lines(content):
    """Return the lines of a page. A page from before we kept lines is cut into sentences."""
    content = content or ""
    if "\n" in content:
        return [line.strip() for line in content.split("\n") if line.strip()]
    return [part for part in re.split(r"(?<=[.!?])\s+", content) if part]


def find_headings(content):
    """Return the headings of a page. A page from before we kept lines has none.

    A page with very many headings is a list of words, like a glossary. It is about none of them.
    """
    if "\n" not in (content or ""):
        return []
    headings = [line for line in _lines(content) if _is_heading(line) and len(line.split()) > 1]
    return headings if len(headings) <= MANY_HEADINGS else []


def _is_heading(line):
    if line.startswith(("$", ">", "#")):  # something to type
        return False
    return len(line) <= MAX_HEADING and not re.search(r"[.!?:;,]$", line) and len(line.split()) <= 10


def _starts_a_part(lines, number):
    """Return True for a heading with real sentences below it. "Open Settings" is short too, but it is a step."""
    line, below = lines[number], lines[number + 1] if number + 1 < len(lines) else ""
    if not _is_heading(line):
        return False
    if line.lower().startswith("how to"):
        return True
    return not _ORDER.search(line) and (len(line.split()) < 4 or below.endswith((".", ":")))


def _take(lines, start):
    """Return this line and the ones after it, as long as they fit and no new part begins."""
    taken, size = [], 0
    for number in range(start, len(lines)):
        line = lines[number]
        goes_on = taken and taken[-1].endswith(":")  # "Do it with this command:" needs its next line
        if taken and (_starts_a_part(lines, number) and not goes_on or size + len(line) > MAX_LETTERS):
            break
        taken.append(line)
        size += len(line) + 1
    text = "\n".join(taken)
    if len(text) <= MAX_LETTERS:
        return text
    cut = text[:MAX_LETTERS]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[:end + 1] if end > MIN_LETTERS else cut.rpartition(" ")[0] + "..."
