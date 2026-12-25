"""Turn the text in the search box into AND/OR groups and phrases (Member B)."""
import re
from dataclasses import dataclass, field

from app.services.text_processing import tokenize, tokenize_with_positions


@dataclass
class Group:
    """Everything in one group must be on the page (AND)."""

    terms: list = field(default_factory=list)
    phrases: list = field(default_factory=list)  # each phrase is [(term, offset), ...]

    def all_terms(self):
        return self.terms + self.phrase_terms()

    def phrase_terms(self):
        return [term for phrase in self.phrases for term, _ in phrase]


def parse_query(query):
    """Return a list of groups. A page matches if it matches any group (OR).

    `"machine learning" python OR java` gives two groups:
    the phrase and python, then java.
    """
    # Phones and Word type curly quotes, so make them straight first.
    query = (query or "").replace("\u201c", '"').replace("\u201d", '"')

    groups = [Group()]
    for phrase, word in re.findall(r'"([^"]*)"|([^\s"]+)', query):
        if word == "OR":
            groups.append(Group())
        elif word:
            # "AND" needs no special code: it is a stop word, so it disappears,
            # and words in a group are joined by AND anyway.
            groups[-1].terms.extend(tokenize(word))
        else:
            tokens = tokenize_with_positions(phrase)
            if tokens:
                first = tokens[0][1]
                groups[-1].phrases.append([(term, spot - first) for term, spot in tokens])

    return [group for group in groups if group.terms or group.phrases]


def can_relax(query, groups):
    """Return True if pages with only some of the words may be shown when none has them all.

    Not for "phrases", AND or OR: whoever types those wants exactly that.
    """
    return (
        len(groups) == 1
        and len(set(groups[0].terms)) > 1
        and not groups[0].phrases
        and not re.search(r"\bAND\b", query)
    )


def has_phrase(phrase, text):
    """Return True if the words of a phrase stand side by side in a short text."""
    spots = set(tokenize_with_positions(text))
    first_term = phrase[0][0]
    return any(
        all((term, start + offset) in spots for term, offset in phrase)
        for word, start in spots if word == first_term
    )
