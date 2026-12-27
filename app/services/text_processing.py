"""Text cleaning and tokenizing, for English and Urdu (Member B)."""
import re
import unicodedata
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

# The most common small words of Urdu: "of", "in", "is", "and", "this"...
URDU_STOP_WORDS = """
    کا کی کے کو سے میں پر نے اور ہے ہیں تھا تھی تھے ہو ہوا ہوئی ہوئے ہوتا ہوتی ہوتے یہ وہ اس ان جو کہ
    تو بھی ہی یا نہیں ایک اپنے اپنی اپنا گیا گئی گئے کر کرنے کیا کیے رہا رہے رہی لیے لئے ساتھ تک جس جن
    کوئی کچھ جب تب اب اگر مگر لیکن ہم تم آپ میرا میری ان کون کہاں کیوں کیسے کب وہاں یہاں
"""

MIN_WORD_LENGTH = 2

# Small marks above and below letters (é, and the zabar and zer of Urdu), and two invisible
# letters that only change how a word looks.
MARKS = "\u0300-\u036f\u0610-\u061a\u064b-\u065f\u0670\u0640\u200c"
# One word in a text as it is written. Use it to cut a text that people will see.
WORD_PIECE = re.compile(rf"([cC]\+\+|[cC]#|(?:[^\W_]|[{MARKS}])+)")

# Without this, C++ and C# would both become "c", which is too short to keep.
_LANGUAGES = [(re.compile(r"\bc\+\+"), "cpp "), (re.compile(r"\bc#"), "csharp ")]
_ANY_MARK = re.compile(f"[{MARKS}]")
_WORD = re.compile("[a-z0-9]+|[\u0620-\u064a\u066e-\u06d3\u06d5\u06ee\u06ef\u06fa-\u06ff]+")
# Arabic and Urdu keyboards have different codes for the same letter, and their own digits.
_SAME_LETTERS = str.maketrans(
    "يىكهةۂۃ" + "٠١٢٣٤٥٦٧٨٩" + "۰۱۲۳۴۵۶۷۸۹",
    "ییکہہہہ" + "0123456789" + "0123456789",
)

_stemmer = PorterStemmer()


def _plain(text):
    """Make letters small and remove marks, so "Café" is "cafe" and every way to type an Urdu word is equal."""
    text = (text or "").lower()
    for pattern, name in _LANGUAGES:
        text = pattern.sub(name, text)
    if text.isascii():
        return text
    return _ANY_MARK.sub("", unicodedata.normalize("NFKD", text)).translate(_SAME_LETTERS)


STOP_WORDS.update(_plain(URDU_STOP_WORDS).split())


@lru_cache(maxsize=100_000)
def _stem(word):
    """Stem one word. The cache remembers answers, because words repeat a lot. Urdu words stay whole."""
    return _stemmer.stem(word) if word.isascii() else word


def tokenize_with_positions(text):
    """Return (token, position) pairs.

    The position counts every word, including the stop words we drop. So in
    "Python is fun", python is at 0 and fun is at 2.
    """
    return [
        (_stem(word), position)
        for position, word in enumerate(_WORD.findall(_plain(text)))
        if len(word) >= MIN_WORD_LENGTH and word not in STOP_WORDS
    ]


def tokenize(text):
    """Return a list of stemmed tokens."""
    return [token for token, _ in tokenize_with_positions(text)]


def is_urdu(text):
    """Return True if most letters of the text are Urdu letters."""
    letters = [letter for letter in (text or "")[:300] if letter.isalpha()]
    return sum("\u0600" <= letter <= "\u06ff" for letter in letters) > len(letters) / 2
