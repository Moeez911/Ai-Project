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

# Pages that explain how to do something, or that answer what students ask. The robot starts at each
# of these, so they are always in the index, and follows a few links from there.
# Before you add a website: read its robots.txt and its terms, and look if it wants to be read.
HOW_TO_PAGES = """
    https://docs.python.org/3/tutorial/index.html
    https://docs.python.org/3/tutorial/inputoutput.html
    https://docs.python.org/3/using/windows.html
    https://docs.python.org/3/library/pathlib.html
    https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/Event_bubbling
    https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/Events
    https://developer.mozilla.org/en-US/docs/Web/API/Event/stopPropagation
    https://support.microsoft.com/en-us/windows/apps/change-default-apps-in-windows
    https://support.microsoft.com/en-us/windows/experience/storage-filemanagement/common-file-name-extensions-in-windows
    https://support.microsoft.com/en-us/windows/experience/fileexplorer/file-explorer-in-windows
    https://git-scm.com/book/en/v2/Git-Branching-Branches-in-a-Nutshell
    https://git-scm.com/book/en/v2/Git-Branching-Basic-Branching-and-Merging
    https://git-scm.com/book/en/v2/Git-Branching-Branch-Management
    https://git-scm.com/book/en/v2/Git-Basics-Undoing-Things
    https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository
""".split()

# Books on Wikibooks: free to copy, and its robots.txt lets us read them.
BOOK_PAGES = """
    Minecraft/Planks Minecraft/Logs Minecraft/Stick Minecraft/Crafting Minecraft/First_Day Minecraft/Redstone
    Minecraft/A_Guide_to_Redstone Minecraft/Furnace Minecraft/Bed Minecraft/Armour Minecraft/Chest
    Minecraft/How_To_Build_a_Nether_Portal Minecraft/How_To_Brew Minecraft/Zombie Minecraft/Creeper
    How_to_Survive_in_Minecraft/Day_1 How_to_Survive_in_Minecraft/Nether
    Simple_Guide_to_Minecraft/Survival_Tutorials Simple_Guide_to_Minecraft/Controls Minecraft_resource_gathering/Wood
    C++_Programming/Operators/Pointers C++_Programming/Operators/Pointers/Smart_Pointers C++_Programming/STL
    C++_Programming/Operators/Arrays C++_Programming/Classes C++_Programming/Exception_Handling
""".split()

# Longer articles about computer science. Simple English Wikipedia has little about these.
COMPUTER_TOPICS = """
    Synchronization_(computer_science) Virtual_memory Operating_system Process_(computing) Thread_(computing) Deadlock_(computer_science)
    Semaphore_(programming) Paging Memory_management Scheduling_(computing) C++ Smart_pointer Pointer_(computer_programming)
    Standard_Template_Library Sequence_container_(C++) Data_structure Algorithm Database SQL Git Python_(programming_language)
    JavaScript Computer_network Recursion_(computer_science) Object-oriented_programming
""".split()

DEFAULT_SEEDS = [
    *(f"https://simple.wikipedia.org/wiki/{topic}" for topic in WIKI_TOPICS),
    # quote() writes Urdu letters the way they stand in a web address: %D9%84...
    *(f"https://ur.wikipedia.org/wiki/{quote(topic)}" for topic in URDU_TOPICS),
    *(f"https://commons.wikimedia.org/wiki/Category:Videos_of_{topic}" for topic in VIDEO_TOPICS),
    *(f"https://en.wikivoyage.org/wiki/{place}" for place in TRAVEL_PLACES),
    *HOW_TO_PAGES,
    *(f"https://en.wikibooks.org/wiki/{page}" for page in BOOK_PAGES),
    *(f"https://en.wikipedia.org/wiki/{topic}" for topic in COMPUTER_TOPICS),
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
    "en.wikipedia.org": 40,
    # Small on purpose: only the guides above and a few pages they link to.
    "en.wikibooks.org": 35,
    "support.microsoft.com": 10,
    "git-scm.com": 10,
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
