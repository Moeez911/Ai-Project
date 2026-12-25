"""Topics for the filter buttons (Member B). Each topic is a list of websites."""
from urllib.parse import urlsplit

# slug: (name on the button, websites without www.)
TOPICS = {
    "encyclopedia": ("Encyclopedia", "simple.wikipedia.org ur.wikipedia.org en.wikipedia.org wikipedia.org"),
    "news": ("News", "theconversation.com globalvoices.org bbc.com cnn.com aljazeera.com reuters.com nytimes.com "
                     "theguardian.com dawn.com geo.tv arynews.tv tribune.com.pk"),
    "travel": ("Travel", "en.wikivoyage.org booking.com airbnb.com"),
    "space": ("Space", "nasa.gov science.nasa.gov"),
    "nature": ("Nature", "nps.gov usgs.gov weather.com"),
    "health": ("Health", "medlineplus.gov who.int"),
    "coding": ("Coding", "developer.mozilla.org docs.python.org nodejs.org python.org github.com stackoverflow.com "
                         "w3schools.com kaggle.com"),
    "sport": ("Sport", "espn.com espncricinfo.com cricbuzz.com fifa.com icc-cricket.com pcb.com.pk"),
    "shopping": ("Shopping", "amazon.com ebay.com aliexpress.com daraz.pk olx.com.pk pakwheels.com nike.com adidas.com"),
    "social": ("Social", "facebook.com instagram.com whatsapp.com tiktok.com x.com reddit.com linkedin.com "
                         "snapchat.com pinterest.com discord.com telegram.org"),
    "books": ("Practice books", "books.toscrape.com quotes.toscrape.com"),
}
_TOPIC_OF = {host: slug for slug, (_, hosts) in TOPICS.items() for host in hosts.split()}


def host_of(url):
    """Return the website of an address: https://www.nasa.gov/moon is nasa.gov."""
    return (urlsplit(url).hostname or "").removeprefix("www.")


def topic_of(host):
    """Return the slug of a website's topic, or None if it has none."""
    return _TOPIC_OF.get(host)
