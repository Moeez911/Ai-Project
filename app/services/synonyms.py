"""Words that mean the same, so "car" also finds "automobile" (Member B).

This is a list written by hand. Each line is one group. To teach the search
engine a new pair, add a line. Only single words work here.
"""
from functools import lru_cache

from app.services.text_processing import tokenize

SYNONYM_WEIGHT = 0.5  # a word that means the same counts half as much as the typed word

GROUPS = """
car automobile motorcar
bike bicycle
motorbike motorcycle
plane airplane aeroplane aircraft
train railway railroad
ship boat vessel
lorry truck
taxi cab
movie film cinema
actor actress
picture photo image photograph
song music
doctor physician
medicine drug medication
illness disease sickness
tumour tumor
diabetes diabetic
heart cardiac
kid child
baby infant
man male
woman female
house home
flat apartment
shop store
buy purchase
job career employment
salary wage
money cash
rich wealthy
company business firm
teacher tutor
student pupil
school academy
university college
exam test
maths math mathematics
lesson tutorial
make craft create build
recipe crafting
erase delete remove
propagation bubbling
folder directory
begin start
end finish
big large huge
small little tiny
fast quick rapid
smart intelligent clever
happy glad
sad unhappy
angry furious
beautiful pretty
scary frightening
funny humorous
war battle conflict
army military
soldier troops
gun weapon
murder killing
king monarch
president leader
election vote
law legislation
country nation
city town
village hamlet
street road
forest woods
sea ocean
river stream
mountain hill
stone rock
weather climate
storm hurricane cyclone typhoon
earthquake quake
flood flooding
rubbish trash garbage waste
space cosmos universe
astronaut cosmonaut
rocket spacecraft
animal creature
dog puppy canine
cat kitten feline
cow cattle
rabbit bunny
insect bug
snake serpent
food meal
sweet candy
biscuit cookie
soccer football
player athlete
match game
trophy cup
trip travel journey
holiday vacation
hotel accommodation hostel
tourist visitor
guide handbook
computer pc laptop
phone telephone smartphone mobile
internet web
website webpage
app application
programme program
code programming
function method
error bug
bot robot
book novel
author writer
writer poet
newspaper journal
news headlines
colour color
grey gray
centre center
theatre theater
favourite favorite
behaviour behavior
clothes clothing
shoes footwear
religion faith
mosque masjid
muslim islamic
prayer worship
usa america
britain uk
"""


@lru_cache(maxsize=1)
def _table():
    """Return {stem: {stem: the word as it is written above}}."""
    table = {}
    for line in GROUPS.strip().splitlines():
        words = {tokenize(word)[0]: word for word in line.split()}
        for stem in words:
            others = {other: word for other, word in words.items() if other != stem}
            table.setdefault(stem, {}).update(others)
    return table


def find_synonyms(term):
    """Return {stem: word} for the words that mean the same as this stemmed word."""
    return _table().get(term, {})
