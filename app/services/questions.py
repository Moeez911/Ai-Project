"""Understand simple questions such as "how old is Messi?" (Member B).

We look for two things: the topic (Messi) and the fact people want (his birthday).
The fact is then taken from the box on his Wikipedia page, so it is never made up.
"""
import re
from datetime import date, datetime

# What people ask for -> how the row is called in the box on a Wikipedia page, best name first.
_ROWS = {
    "age": ["date of birth", "born", "birth date", "founded", "formation"],
    "born": ["date of birth", "born", "birth date"],
    "birthplace": ["place of birth", "born"],
    "died": ["died", "date of death"],
    "height": ["height", "elevation", "architectural$", "tip$"],
    "capital": ["capital"],
    "population": ["population"],
    "area": ["area"],
    "currency": ["currency"],
    "language": ["official languages?", "national languages?", "language"],
    "religion": ["religion"],
    "president": ["president"],
    "prime minister": ["prime minister"],
    "wife": ["spouse", "wife", "partner"],
    "children": ["children"],
    "parents": ["parent"],
    "job": ["occupation", "profession"],
    "team": ["current team", "team"],
    "net worth": ["net worth"],
    "maker": ["created by", "inventor", "invented", "designed by", "founder", "creator", "developer", "author", "written by", "directed by"],
    "founder": ["founder", "founded by", "created by"],
    "ceo": ["key people", "ceo"],
    "director": ["directed by"],
    "author": ["author", "written by", "created by"],
    "actors": ["starring", "cast"],
    "start": ["date", "founded", "release date", "released", "first appearance", "formation", "established", "initial release"],
    "place": ["location", "headquarters", "countr", "place of origin"],
}
# Other words for the same fact.
_WORDS = {
    **{name: name for name in _ROWS if name not in ("maker", "start", "place", "died", "born", "team")},
    "birthday": "born", "date of birth": "born", "birth date": "born", "place of birth": "birthplace",
    "death": "died", "elevation": "height", "husband": "wife", "spouse": "wife", "kids": "children",
    "languages": "language", "official language": "language", "size": "area", "occupation": "job",
    "founders": "founder", "cast": "actors", "release date": "start", "location": "place", "headquarters": "place",
}
_FACT = "|".join(sorted(map(re.escape, _WORDS), key=len, reverse=True))
_IS = r"(?:'s| is| are| was| were)"
_THE = r"(?:the |an? )?"

_QUESTIONS = [(re.compile(pattern, re.IGNORECASE), fact) for pattern, fact in [
    (rf"(?:(?:what|who){_IS} )?{_THE}(?P<fact>{_FACT}) of {_THE}(?P<topic>.+)", None),
    (rf"(?:(?:what|who){_IS} )?(?P<topic>.+?)(?:'s|’s)? (?P<fact>{_FACT})", None),
    (rf"how old{_IS} {_THE}(?P<topic>.+)", "age"),
    (rf"how (?:tall|high){_IS} {_THE}(?P<topic>.+)", "height"),
    (rf"how (?:big|large){_IS} {_THE}(?P<topic>.+)", "area"),
    (rf"how many people live in {_THE}(?P<topic>.+)", "population"),
    (rf"when (?:is|was) {_THE}(?P<topic>.+?) born", "born"),
    (rf"where (?:is|was) {_THE}(?P<topic>.+?) (?:born|from)", "birthplace"),
    (rf"(?:when|how) did {_THE}(?P<topic>.+?) die", "died"),
    (rf"when (?:did|was|were) {_THE}(?P<topic>.+?) (?:start|begin|happen|come out|made|founded|released|invented|created)", "start"),
    (rf"where{_IS} {_THE}(?P<topic>.+)", "place"),
    (rf"who (?:invented|created|made|founded|started|discovered|designed|wrote|directed) {_THE}(?P<topic>.+)", "maker"),
    (rf"who (?:plays|acts|starred) in {_THE}(?P<topic>.+)", "actors"),
    (rf"(?:how (?:to|do i|do you|can i|can you)|steps to) [a-z]+ {_THE}(?P<topic>.+)", "nothing"),
]]

# For these facts the first sentences about something do not help: only the fact itself is an answer.
EXACT_FACTS = {
    "age", "born", "died", "height", "population", "area", "capital", "currency", "religion", "president", "prime minister",
    "wife", "children", "parents", "net worth", "ceo", "actors",
}


def read_question(text):
    """Return (topic, fact): "how old is Messi" gives ("Messi", "age"). (None, None) if it is no such question."""
    for pattern, fact in _QUESTIONS:
        match = pattern.fullmatch(text)
        if match and match["topic"].lower() != "world":  # "world population" is a topic of its own
            return match["topic"], fact or _WORDS[match["fact"].lower()]
    return None, None


def find_fact(facts, wanted):
    """Return the [name, value] that answers the question, or None."""
    if wanted == "age":
        return find_fact(facts, "died") or _age(find_fact(facts, "born")) or _find_row(facts, wanted)
    return _find_row(facts, wanted)


def _age(born):
    """Turn a birthday into an age. We count it today, because the page may be saved long ago."""
    match = re.search(r"(\d{1,2}) ([A-Z][a-z]+),? (\d{4})|([A-Z][a-z]+) (\d{1,2}), (\d{4})", born[1]) if born else None
    if match is None:
        return None
    day, month, year = match.group(1, 2, 3) if match[1] else match.group(5, 4, 6)
    try:
        birthday = datetime.strptime(f"{day} {month} {year}", "%d %B %Y").date()
    except ValueError:  # "12 Rajab 1400" is not a month we know
        return None
    today = date.today()
    years = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
    return ["Age", f"{years} years (born {day} {month} {year})"]


def _find_row(facts, wanted):
    for row in _ROWS.get(wanted, []):
        for name, value in facts:
            if re.match(rf"(?:\w+: )?{row}", name, re.IGNORECASE):
                return [name, value]
    return None
