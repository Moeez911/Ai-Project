"""Short names and other names for the same thing, written by hand (Member B).

    typed name = the name to search for as well

"cr7 goals" is then also searched as "Cristiano Ronaldo goals", on All, Images and Videos.
What the person typed stays in the search box. To teach the search engine a new name, add a
line. Only whole words count, so "ai" does not change "rain".

These lines name things. They must never name a page or an answer.
"""
import re
from functools import lru_cache

ALIASES = """
cr7 = Cristiano Ronaldo
ronaldo = Cristiano Ronaldo
messi = Lionel Messi
leo messi = Lionel Messi
srk = Shah Rukh Khan
king khan = Shah Rukh Khan
mj = Michael Jackson
quaid e azam = Muhammad Ali Jinnah
jinnah = Muhammad Ali Jinnah
edhi = Abdul Sattar Edhi
mcu = Marvel Cinematic Universe
nyc = New York City
usa = United States
uk = United Kingdom
uae = United Arab Emirates
ksa = Saudi Arabia
ww2 = World War II
wwii = World War II
ww1 = World War I
ai = Artificial intelligence
ml = Machine learning
os = Operating system
js = JavaScript
css3 = CSS
html5 = HTML
cpp = C++
c plus plus = C++
c sharp = C#
golang = Go programming language
psl = Pakistan Super League
ipl = Indian Premier League
minecraft door = Minecraft wooden door
minecraft doors = Minecraft wooden door
default app = default application
default apps = default application
default program = default application
default programs = default application
file extensions = file name extensions
"""


@lru_cache(maxsize=1)
def read_aliases():
    """Return [(pattern that finds the typed name, the other name)], longest name first."""
    pairs = [tuple(part.strip() for part in line.split("=")) for line in ALIASES.strip().splitlines()]
    return [
        (re.compile(rf"(?<!\w){re.escape(name)}(?!\w|\+)", re.IGNORECASE), other)
        for name, other in sorted(pairs, key=lambda pair: -len(pair[0]))
    ]


def other_name(query):
    """Return the query with its short name written out, or None if there is no short name in it."""
    for pattern, other in read_aliases():
        if pattern.search(query) and other.lower() not in query.lower():
            return pattern.sub(lambda _: other, query, count=1)
    return None
