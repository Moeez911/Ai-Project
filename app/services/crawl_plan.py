"""What the full crawl reads: the topics, the websites and their limits (Member A)."""
from urllib.parse import quote, urlsplit

from app.models import CrawlJob, db
from app.services.crawler import create_job, run_crawl
from app.services.famous_sites import add_famous_sites
from app.services.indexer import rebuild_index
from app.services.site_request_service import PAGES_PER_SITE, get_approved_urls

FULL_PAGES = 3500
FULL_DEPTH = 12

# Topics to start from on Simple English Wikipedia: short articles about everything.
# The topics take turns, so each one brings in about the same number of pages.
WIKI_TOPICS = """
    Pakistan Lahore Karachi Islamabad India China Japan United_States New_York_City London Paris
    Africa Europe Islam Religion History World_War_II Ancient_Egypt
    Cricket Association_football Basketball Tennis Olympic_Games Lionel_Messi Cristiano_Ronaldo Babar_Azam
    Movie Bollywood Shah_Rukh_Khan Marvel_Cinematic_Universe Harry_Potter Television Music Taylor_Swift Michael_Jackson Anime Video_game Minecraft
    Science Physics Chemistry Biology Mathematics Medicine Human_body Disease Albert_Einstein
    Solar_System Mars Moon Black_hole NASA SpaceX Earth Volcano Climate_change Weather
    Animal Cat Dog Bird Lion Dinosaur Shark Plant Food Pizza Rice
    Computer Internet Artificial_intelligence JavaScript Robot Smartphone Google Apple_Inc. Programming_language
    Car Aircraft Train Money Business Elon_Musk Imran_Khan
    Batman Superman Spider-Man Iron_Man Wonder_Woman Superhero Joker_(character) DC_Comics Marvel_Comics
    Star_Wars Titanic_(1997_movie) Pokémon Naruto Disney Netflix Virat_Kohli Neymar MrBeast
    Muhammad_Ali_Jinnah Allama_Iqbal Malala_Yousafzai Abdul_Sattar_Edhi Mahatma_Gandhi Nelson_Mandela Bill_Gates Isaac_Newton
    Turkey Saudi_Arabia Germany Brazil Egypt Mount_Everest K2 Pacific_Ocean Tiger Elephant Tea
""".split()

# Lists of free videos on Wikimedia Commons.
VIDEO_TOPICS = """
    cats dogs horses fish Panthera_leo Elephantidae Aves animals butterflies nature rivers waterfalls oceans forests mountains
    rain lightning weather earthquakes volcanoes the_Moon Mars rockets rocket_launches
    association_football cricket basketball tennis swimming gymnastics sports dance music festivals fireworks
    automobiles trains aircraft airplanes bicycles robots robotics computers
    science physics chemistry biology mathematics food cooking plants cities history World_War_II
""".split()

# The same kind of topics on Urdu Wikipedia.
URDU_TOPICS = """
    پاکستان لاہور کراچی اسلام_آباد پشاور کوئٹہ محمد_علی_جناح علامہ_اقبال عمران_خان اردو اسلام قرآن مکہ
    کرکٹ فٹ_بال بابر_اعظم سائنس طبیعیات کیمیا ریاضی شمسی_نظام چاند زمین کمپیوٹر انٹرنیٹ
    تاریخ بھارت چین لندن حیوان بلی شیر پودا خوراک موسیقی کتاب
""".split()

# Travel guides on Wikivoyage.
TRAVEL_PLACES = """
    Pakistan Lahore Islamabad Karachi Hunza Istanbul Dubai Mecca London Paris Rome New_York_City Tokyo
""".split()

DEFAULT_SEEDS = [
    *(f"https://simple.wikipedia.org/wiki/{topic}" for topic in WIKI_TOPICS),
    # quote() writes Urdu letters the way they stand in a web address: %D9%84...
    *(f"https://ur.wikipedia.org/wiki/{quote(topic)}" for topic in URDU_TOPICS),
    *(f"https://commons.wikimedia.org/wiki/Category:Videos_of_{topic}" for topic in VIDEO_TOPICS),
    *(f"https://en.wikivoyage.org/wiki/{place}" for place in TRAVEL_PLACES),
    "https://www.nasa.gov/",
    "https://science.nasa.gov/",
    "https://theconversation.com/global",
    "https://globalvoices.org/",
    "https://www.nps.gov/index.htm",
    "https://www.usgs.gov/",
    "https://medlineplus.gov/",
    "https://developer.mozilla.org/en-US/docs/Learn_web_development",
    "https://docs.python.org/3/",
    "https://nodejs.org/api/",
    "https://nodejs.org/learn/",
]

# The most pages to take from each site. Simple English Wikipedia has no limit, so it gets the rest.
SITE_LIMITS = {
    "ur.wikipedia.org": 500,
    "en.wikivoyage.org": 200,
    "medlineplus.gov": 200,
    "developer.mozilla.org": 150,
    "docs.python.org": 200,
    "www.nasa.gov": 150,
    "science.nasa.gov": 100,
    "theconversation.com": 150,
    "www.nps.gov": 80,
    "www.usgs.gov": 80,
    "nodejs.org": 80,
    "globalvoices.org": 40,  # its robots.txt asks for 10 seconds between pages
}


def full_crawl(seeds=None, pages=FULL_PAGES, depth=FULL_DEPTH, delay=None):
    """Crawl, add the famous sites and build the index. Return (job, counts of the index).

    Websites that people asked for and an admin approved are read again too.
    """
    limits = dict(SITE_LIMITS)
    if seeds is None:
        extra = get_approved_urls()
        seeds = DEFAULT_SEEDS + extra
        our_hosts = {urlsplit(url).netloc for url in DEFAULT_SEEDS}
        for host in {urlsplit(url).netloc for url in extra} - our_hosts:
            limits.setdefault(host, PAGES_PER_SITE)
    job_id = create_job("\n".join(seeds), pages, depth, delay)
    run_crawl(job_id, limits)
    job = db.session.get(CrawlJob, job_id)
    if job.status == "failed":
        return job, None
    add_famous_sites()
    return job, rebuild_index()
