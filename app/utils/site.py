"""Describe the website behind a link: its name, icon and colour (Member C)."""
from urllib.parse import unquote, urlsplit

TINTS = 5  # style.css has the colours .tint-0 to .tint-4


def site_info(url):
    """Return what a result card shows above its title."""
    parts = urlsplit(url)
    name = (parts.hostname or "").removeprefix("www.")
    folders = [unquote(folder) for folder in parts.path.split("/") if folder]
    return {
        "name": name,
        "path": " › ".join(folders),  # /catalogue/book-1 becomes catalogue › book-1
        "home": f"{parts.scheme}://{parts.netloc}/",
        "icon": f"{parts.scheme}://{parts.netloc}/favicon.ico",
        "big_icon": f"{parts.scheme}://{parts.netloc}/apple-touch-icon.png",
        "letter": name[:1].upper() or "?",  # shown when the site has no icon
        # Adding up the letters gives a site the same colour every time.
        "tint": sum(map(ord, name)) % TINTS,
    }
