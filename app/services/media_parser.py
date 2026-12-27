"""Find the pictures and videos on a page (Member A).

It only reads the HTML. It never downloads a picture or a video.
"""
import re
from urllib.parse import parse_qs, unquote, urljoin, urlsplit, urlunsplit

MAX_PER_PAGE = 100
MAX_CAPTION = 500
MAX_CONTEXT = 300
MAX_URL_LENGTH = 2048
SMALLEST_SIDE = 80  # smaller pictures are icons, flags and buttons
_SIZE = re.compile(r"(?:w|h|width|height|resize|fit|quality|q|dpr|auto|crop|format|fm)=", re.IGNORECASE)
VIDEO_FILES = (".mp4", ".webm", ".ogv", ".ogg", ".mov")  # what a browser can play by itself

# Link texts that say nothing about the video. The page title is used instead.
EMPTY_WORDS = {"video", "youtube", "vimeo", "watch", "watch video", "link", "here", "trailer"}


def find_media(content, page_url):
    """Return a list of dicts, one for each picture and video in this part of a page."""
    found = {}
    for item in [*_images(content, page_url), *_video_files(content, page_url), *_players(content, page_url)]:
        found.setdefault((item["kind"], item["url"]), item)  # the first one wins
    images = [item for item in found.values() if item["kind"] == "image"]
    videos = [item for item in found.values() if item["kind"] == "video"]
    return images[:MAX_PER_PAGE] + videos[:MAX_PER_PAGE]


def picture_key(url):
    """Return the same text for every size of one picture. Different photos keep different texts.

    .../thumb/a/ab/Cat.jpg/250px-Cat.jpg and .../thumb/a/ab/Cat.jpg/500px-Cat.jpg
    are both .../a/ab/Cat.jpg
    """
    if "/thumb/" in url:
        url = url.replace("/thumb/", "/", 1).rpartition("/")[0]
    parts = urlsplit(url)
    # ?w=300 and ?resize=... only say how big the picture must be.
    query = "&".join(part for part in parts.query.split("&") if part and not _SIZE.match(part))
    return f"{parts.netloc.lower()}{unquote(parts.path)}?{query}"


def words_in_file_name(url):
    """Turn .../250px-Lahore_Fort.jpg into "Lahore Fort"."""
    name = unquote(urlsplit(url).path).rpartition("/")[2].rpartition(".")[0]
    return re.sub(r"[\W_]+", " ", re.sub(r"^(\w+-)?\d+px-", "", name)).strip()


# ---------- Pictures ----------

def _images(content, page_url):
    for tag in content.find_all("img"):
        # Many sites put the real address in data-src and load it later.
        url = _full_url(page_url, _sharp_copy(tag) or tag.get("data-src") or tag.get("src"))
        width, height = _size(tag.get("width")), _size(tag.get("height"))
        if url is None or any(side and side < SMALLEST_SIDE for side in (width, height)):
            continue
        alt, beside = _join(tag.get("alt")), _join(_text_beside(tag))
        caption = beside or alt
        if not caption and not width:
            continue  # nothing says what it is or how big it is, so it is probably decoration
        yield {
            "kind": "image", "url": url, "caption": caption, "alt": alt if alt != caption and alt else None,
            "context": _context(tag), "width": width, "height": height,
        }


def _context(tag):
    """Return the heading above a picture and the text of the paragraph or list item it is in."""
    heading = tag.find_previous(["h1", "h2", "h3", "h4"])
    around = tag.find_parent(["p", "li", "td"])
    texts = [part.get_text(" ", strip=True) for part in (heading, around) if part]
    return _join(*texts)[:MAX_CONTEXT] or None


def _sharp_copy(tag):
    """Return the biggest copy in srcset="small.jpg 1.5x, big.jpg 2x", or None."""
    last = (tag.get("srcset") or "").rpartition(", ")[2].split()
    return last[0] if len(last) == 2 and last[1].endswith("x") else None


# ---------- Videos ----------

def _video_files(content, page_url):
    """The <video> tag: the file is on the site itself."""
    for tag in content.find_all("video"):
        files = [_full_url(page_url, part.get("src")) for part in [tag, *tag.find_all("source")]]
        files = [url for url in files if url and urlsplit(url).path.lower().endswith(VIDEO_FILES)]
        if not files:
            continue
        # A medium size starts quickly. If there is none, take the first.
        url = next((url for url in files if ".480p." in url), files[0])
        name = words_in_file_name(tag.get("data-mwtitle") or url)
        yield {
            "kind": "video", "url": url, "provider": "File", "embed_url": None,
            "thumbnail_url": _bigger_still(tag, _full_url(page_url, tag.get("poster"))),
            "caption": _join(tag.get("title") or tag.get("aria-label"), _text_beside(tag)) or name,
        }


def _bigger_still(tag, url):
    """Wikimedia lists show tiny stills, 120 dots wide. Ask for 330, if the video is that big."""
    widths = [_size(source.get("data-width")) or 0 for source in tag.find_all("source")]
    if url and "/thumb/" in url and max(widths, default=0) >= 330:
        return url.replace("/120px-", "/330px-")
    return url


def _players(content, page_url):
    """Videos on YouTube and friends: a player inside the page, or a link to the video."""
    for tag in content.find_all(["iframe", "a"]):
        if tag.name == "iframe":
            address, caption = tag.get("data-src") or tag.get("src"), tag.get("title") or ""
        else:
            address, caption = tag.get("href"), tag.get_text(" ", strip=True)
        video = _known_player(_full_url(page_url, address))
        if video:
            if caption.lower().strip(" .\"'") in EMPTY_WORDS:
                caption = ""
            yield {"kind": "video", "caption": _join(caption), **video}


def _known_player(url):
    """Return the addresses of a YouTube, Vimeo or Dailymotion video, or None."""
    if url is None:
        return None
    parts = urlsplit(url)
    host = parts.netloc.lower().removeprefix("www.").removeprefix("m.")
    path = parts.path.strip("/").split("/")

    if host in ("youtube.com", "youtube-nocookie.com", "youtu.be"):
        if host == "youtu.be":
            video_id = path[0]
        elif path[0] in ("embed", "shorts", "live") and len(path) > 1:
            video_id = path[1]
        else:
            video_id = parse_qs(parts.query).get("v", [""])[0]
        if re.fullmatch(r"[\w-]{11}", video_id, re.ASCII) and video_id != "videoseries":
            return {
                "url": f"https://www.youtube.com/watch?v={video_id}", "provider": "YouTube",
                "embed_url": f"https://www.youtube-nocookie.com/embed/{video_id}",
                "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
            }
    elif host in ("vimeo.com", "player.vimeo.com") and re.fullmatch(r"[0-9]+", path[-1]):
        return {
            "url": f"https://vimeo.com/{path[-1]}", "provider": "Vimeo",
            "embed_url": f"https://player.vimeo.com/video/{path[-1]}", "thumbnail_url": None,
        }
    elif host == "dailymotion.com" and "video" in path[:-1] and re.fullmatch(r"[A-Za-z0-9]+", path[-1]):
        return {
            "url": f"https://www.dailymotion.com/video/{path[-1]}", "provider": "Dailymotion",
            "embed_url": f"https://www.dailymotion.com/embed/video/{path[-1]}",
            "thumbnail_url": f"https://www.dailymotion.com/thumbnail/video/{path[-1]}",
        }
    return None


# ---------- Small helpers ----------

def _full_url(page_url, address):
    """Return a full http(s) address, or None. This also drops data: and javascript:."""
    try:
        url = urljoin(page_url, (address or "").strip())
        parts = urlsplit(url)
    except ValueError:
        return None
    if not address or parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    # utm_... only tells a site where its visitors come from. It is not part of the address.
    query = "&".join(part for part in parts.query.split("&") if not part.startswith("utm_"))
    url = urlunsplit(parts._replace(query=query, fragment=""))
    return url if len(url) <= MAX_URL_LENGTH else None


def _size(value):
    """Read width="250" or width="250px". Return None for anything else, such as 100%."""
    match = re.fullmatch(r"\s*(\d{1,5})(?:\.\d+)?(?:px)?\s*", str(value or ""))
    return int(match[1]) if match else None


def _text_beside(tag):
    """Return the caption printed next to a picture or video, or "" if there is none."""
    # A normal figure, then the two boxes that Wikipedia uses instead.
    for box, caption in (("figure", "figcaption"), (".gallerybox", ".gallerytext"),
                         (".infobox-image", ".infobox-caption")):
        around = tag.css.closest(box)
        text = around.select_one(caption) if around else None
        if text:
            file_name = text.select_one(".galleryfilename")
            if file_name:  # a list of files: only the name is useful, not the size in MB
                return words_in_file_name(file_name.get_text())
            return text.get_text(" ", strip=True)
    return ""


def _join(*texts):
    """Join the texts with one space between words, and leave out repeats."""
    clean = dict.fromkeys(" ".join((text or "").split()) for text in texts)
    return " ".join(text for text in clean if re.search(r"\w", text))[:MAX_CAPTION]
