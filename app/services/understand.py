"""Find out what somebody means (Member B). All, Images and Videos use the same rules.

"how to make a door in minecraft" becomes:
    needed:  door, minecraft      a page without these is about something else
    helpful: make                 a page with this is better
    kind:    "how to"             only a page that explains the steps is an answer
"""
import re
from dataclasses import dataclass, field

from app.services.aliases import other_name
from app.services.query_parser import Group, parse_query
from app.services.questions import EXACT_FACTS, read_question
from app.services.text_processing import tokenize

_HOW_TO = re.compile(
    r"^(?:please )?(?:how (?:to|do i|do you|do we|does one|can i|can you|can we|should i)|(?:the )?(?:steps|way|ways) to|learn(?: how)? to)\s+"
    r"(?:(?:quickly|easily|safely) )?(?P<verb>[a-z]+)\s+(?P<thing>.+)$",
    re.IGNORECASE,
)
_QUESTION = re.compile(r"^(?:how|what|who|whom|whose|when|where|why|which|can|does|do|did|is|are|was|were|should)\b", re.IGNORECASE)
# These say which kind of page somebody wants, not what it is about.
_KIND_WORDS = {stem for word in "tutorial tutorials guide guides recipe recipes steps instructions explained example examples".split() for stem in tokenize(word)}


@dataclass
class Meaning:
    """One way to read the query."""

    text: str
    needed: list = field(default_factory=list)   # stems that must be on the page
    helpful: list = field(default_factory=list)  # stems that only give points

    @property
    def terms(self):
        return self.needed + self.helpful


@dataclass
class Understood:
    query: str
    groups: list            # AND/OR groups, see query_parser.py
    kind: str               # "how to", "question" or "words"
    meanings: list          # empty if somebody used "quotes", AND or OR: then we do exactly what they say
    other_name: str | None  # "Cristiano Ronaldo" for "CR7"
    verb: str | None        # "make" for "how to make a door"


def understand(query):
    text = " ".join((query or "").split()).rstrip("?!. ")
    groups = parse_query(query)
    kind = "how to" if _HOW_TO.match(text) else "question" if _QUESTION.match(text) else "words"
    if not groups or len(groups) > 1 or groups[0].phrases or re.search(r"\b(?:AND|OR)\b", query):
        return Understood(query, groups, kind, [], None, None)

    if read_question(text)[1] in EXACT_FACTS:
        kind = "question"  # "net worth of Messi" is one too, without a question word
    match = _HOW_TO.match(text)
    verb = match["verb"].lower() if match and tokenize(match["thing"]) else None
    other = other_name(text)
    meanings = [_read(version, verb, kind) for version in (text, other) if version]
    return Understood(
        query, [Group(terms=meaning.needed) for meaning in meanings], kind, meanings, other, verb,
    )


def _read(text, verb, kind):
    stems = list(dict.fromkeys(tokenize(text)))
    helpful = [stem for stem in stems if stem in _KIND_WORDS or (verb and stem in tokenize(verb))]
    # "How tall is Messi?" is about Messi. His page may say "height" and never "tall".
    topic, fact = read_question(text)
    if topic and fact != "nothing" and tokenize(topic) and kind == "question":
        helpful = [stem for stem in stems if stem not in tokenize(topic)]
    needed = [stem for stem in stems if stem not in helpful]
    return Meaning(text, needed, helpful) if needed else Meaning(text, stems, [])
