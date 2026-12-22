"""Text cleaning and tokenizing (Member B)."""
import re
from functools import lru_cache

from nltk.stem import PorterStemmer

# NLTK's English stop words, kept here so nobody has to download NLTK data.
# Words like "don't" are not listed because the split turns them into "don" + "t".
STOP_WORDS = set("""
    a about above after again against ain all am an and any are aren as at
    be because been before being below between both but by can couldn d did
    didn do does doesn doing don down during each few for from further had
    hadn has hasn have haven having he her here hers herself him himself his
    how i if in into is isn it its itself just ll m ma me mightn more most
    mustn my myself needn no nor not now o of off on once only or other our
    ours ourselves out over own re s same shan she should shouldn so some
    such t than that the their theirs them themselves then there these they
    this those through to too under until up ve very was wasn we were weren
    what when where which while who whom why will with won wouldn y you your
    yours yourself yourselves
""".split())

MIN_WORD_LENGTH = 2

_stemmer = PorterStemmer()


@lru_cache(maxsize=100_000)
def _stem(word):
    """Stem one word. The cache remembers answers, because words repeat a lot."""
    return _stemmer.stem(word)


def tokenize_with_positions(text):
    """Return (token, position) pairs.

    The position counts every word, including the stop words we drop. So in
    "Python is fun", python is at 0 and fun is at 2.
    """
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [
        (_stem(word), position)
        for position, word in enumerate(words)
        if len(word) >= MIN_WORD_LENGTH and word not in STOP_WORDS
    ]


def tokenize(text):
    """Return a list of stemmed tokens."""
    return [token for token, _ in tokenize_with_positions(text)]
