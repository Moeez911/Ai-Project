"""A small list of famous websites, written by hand (Member A).

Most of these sites do not let small robots in, so we never open them. We only
know their address and one sentence about them. That is enough to show
youtube.com when somebody searches for "youtube". Old search engines such as the
first Yahoo worked like this too.

To add a site, copy a line and change it: address | name | one sentence.
"""
from app.models import Page, db
from app.services.crawler import normalize_url

SITES = """
https://www.youtube.com/ | YouTube | Watch, share and upload videos, music and live streams.
https://www.google.com/ | Google | Search the whole web, with maps, mail and images.
https://www.facebook.com/ | Facebook | Social network to keep in touch with friends, family and groups.
https://www.instagram.com/ | Instagram | Share photos, stories and short videos with your followers.
https://www.whatsapp.com/ | WhatsApp | Free messages, voice calls and video calls on your phone.
https://www.tiktok.com/ | TikTok | Short videos, trends and music.
https://x.com/ | X (Twitter) | Short public posts, news and trends. It was called Twitter before.
https://www.reddit.com/ | Reddit | Thousands of communities where people discuss every topic.
https://www.linkedin.com/ | LinkedIn | Jobs, careers and professional contacts.
https://www.snapchat.com/ | Snapchat | Send photos and videos that disappear.
https://www.pinterest.com/ | Pinterest | Find and save pictures and ideas for home, food and fashion.
https://discord.com/ | Discord | Chat, voice and video for gamers and communities.
https://telegram.org/ | Telegram | Fast messages, groups and channels.
https://www.netflix.com/ | Netflix | Watch movies and TV series online.
https://www.primevideo.com/ | Prime Video | Movies and TV series from Amazon.
https://www.disneyplus.com/ | Disney Plus | Movies and series from Disney, Pixar, Marvel and Star Wars.
https://www.spotify.com/ | Spotify | Listen to music and podcasts.
https://www.twitch.tv/ | Twitch | Live streams of games, sport and chat.
https://www.imdb.com/ | IMDb | Facts, ratings and reviews of movies, TV series and actors.
https://www.amazon.com/ | Amazon | Online shop for books, electronics, clothes and nearly everything else.
https://www.ebay.com/ | eBay | Buy and sell new and used things in online auctions.
https://www.aliexpress.com/ | AliExpress | Online shop with cheap products from China.
https://www.daraz.pk/ | Daraz | Online shopping in Pakistan: phones, clothes, home and beauty.
https://www.foodpanda.pk/ | foodpanda Pakistan | Order food and groceries to your home in Pakistan.
https://www.olx.com.pk/ | OLX Pakistan | Buy and sell used cars, phones and property in Pakistan.
https://www.pakwheels.com/ | PakWheels | New and used cars and bikes for sale in Pakistan.
https://www.wikipedia.org/ | Wikipedia | The free encyclopedia that anyone can edit.
https://www.khanacademy.org/ | Khan Academy | Free lessons in maths, science and computing.
https://www.coursera.org/ | Coursera | Online courses and certificates from universities.
https://www.edx.org/ | edX | Online courses from universities such as Harvard and MIT.
https://www.udemy.com/ | Udemy | Online courses in programming, business and design.
https://www.duolingo.com/ | Duolingo | Learn a language with short free lessons.
https://www.w3schools.com/ | W3Schools | Simple tutorials for HTML, CSS, JavaScript, SQL and Python.
https://stackoverflow.com/ | Stack Overflow | Questions and answers about programming.
https://github.com/ | GitHub | Store, share and review code with git.
https://www.python.org/ | Python | Download Python and find news about the programming language.
https://www.kaggle.com/ | Kaggle | Datasets, notebooks and competitions for machine learning.
https://chatgpt.com/ | ChatGPT | An AI chatbot made by OpenAI.
https://claude.ai/ | Claude | An AI assistant made by Anthropic.
https://gemini.google.com/ | Google Gemini | An AI assistant made by Google.
https://www.microsoft.com/ | Microsoft | Windows, Office, Xbox and Surface computers.
https://www.apple.com/ | Apple | iPhone, iPad, Mac and Apple Watch.
https://www.samsung.com/ | Samsung | Galaxy phones, televisions and home electronics.
https://www.nike.com/ | Nike | Sports shoes and clothes.
https://www.adidas.com/ | Adidas | Sports shoes and clothes.
https://www.canva.com/ | Canva | Make posters, slides and videos online.
https://zoom.us/ | Zoom | Video meetings and online classes.
https://www.bbc.com/ | BBC News | World news, sport and weather.
https://www.cnn.com/ | CNN | Breaking news from the United States and the world.
https://www.aljazeera.com/ | Al Jazeera | World news with a focus on the Middle East.
https://www.reuters.com/ | Reuters | International news about business, politics and markets.
https://www.nytimes.com/ | The New York Times | Newspaper from New York with world news and opinion.
https://www.theguardian.com/ | The Guardian | British newspaper with news, sport and culture.
https://www.dawn.com/ | Dawn | Pakistani newspaper with news, business and sport in English.
https://www.geo.tv/ | Geo News | Pakistani news channel with live news and videos.
https://arynews.tv/ | ARY News | Pakistani news channel with latest news and live TV.
https://tribune.com.pk/ | The Express Tribune | Pakistani newspaper with news in English.
https://www.espn.com/ | ESPN | Sports news, live scores and fixtures.
https://www.espncricinfo.com/ | ESPNcricinfo | Live cricket scores, news and statistics.
https://www.cricbuzz.com/ | Cricbuzz | Live cricket scores and match commentary.
https://www.fifa.com/ | FIFA | World football: the World Cup, rankings and fixtures.
https://www.icc-cricket.com/ | ICC | International Cricket Council: rankings, fixtures and world cups.
https://www.pcb.com.pk/ | Pakistan Cricket Board | The Pakistan cricket team, the PSL and match tickets.
https://www.nadra.gov.pk/ | NADRA | Identity cards and family certificates in Pakistan.
https://www.hec.gov.pk/ | Higher Education Commission | Universities, scholarships and degree attestation in Pakistan.
https://nust.edu.pk/ | NUST | National University of Sciences and Technology in Islamabad.
https://lums.edu.pk/ | LUMS | Lahore University of Management Sciences.
https://www.nu.edu.pk/ | FAST NUCES | National University of Computer and Emerging Sciences in Pakistan.
https://www.harvard.edu/ | Harvard University | University in Cambridge, Massachusetts, in the United States.
https://www.ox.ac.uk/ | University of Oxford | The oldest university in England.
https://www.mit.edu/ | MIT | Massachusetts Institute of Technology.
https://www.who.int/ | World Health Organization | Health advice and disease news from the United Nations.
https://www.un.org/ | United Nations | Peace, human rights and development work of 193 countries.
https://www.booking.com/ | Booking.com | Book hotels, flights and holiday homes.
https://www.airbnb.com/ | Airbnb | Rent rooms and homes for your holiday.
https://www.weather.com/ | The Weather Channel | Weather forecast for today and the next 10 days.
https://www.xe.com/ | Xe | Convert money and see exchange rates.
https://www.chess.com/ | Chess.com | Play chess online and learn from lessons.
https://www.minecraft.net/ | Minecraft | Download and play the Minecraft game.
https://www.roblox.com/ | Roblox | Play and make games with friends.
https://store.steampowered.com/ | Steam | Buy, download and play computer games.
https://www.playstation.com/ | PlayStation | PS5 consoles, games and the online store.
"""


def read_sites():
    """Return a list of (url, name, sentence)."""
    return [tuple(part.strip() for part in line.split("|")) for line in SITES.strip().splitlines()]


def add_famous_sites():
    """Save the sites as pages and return how many are new. Pages the robot has read stay as they are."""
    added = 0
    for address, name, sentence in read_sites():
        url = normalize_url(address, "")
        page = db.session.query(Page).filter_by(url=url).first()
        if page is None:
            page = Page(url=url)
            db.session.add(page)
            added += 1
        elif page.crawled_at:
            continue  # the robot has read the real page, which is better
        page.title = name
        page.content = f"{name} official website. {sentence}"
    db.session.commit()
    return added
