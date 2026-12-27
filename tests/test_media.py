"""Pictures and videos: finding them on a page, saving them and searching them."""
import pytest
from bs4 import BeautifulSoup

from app.models import Media, Page, db
from app.routes import search as search_routes
from app.services.crawler import Scope, parse_page, save_page
from app.services.indexer import rebuild_index
from app.services.media_parser import find_media, picture_key
from app.services.media_search import search_images, search_videos
from app.services.search_service import search
from tests.test_crawler import SITE, crawl, links_to, make_response, saved_urls, web  # noqa: F401

URL = "https://site.test/wiki/Cat"


def media_in(html):
    return find_media(BeautifulSoup(html, "html.parser"), URL)


def save(html, url=URL):
    save_page(None, url, 0, make_response(url, html), Scope([url]))
    db.session.commit()


# ---------- Finding ----------

def test_picture_gets_its_full_address_caption_and_size():
    [cat] = media_in(
        '<figure><img src="//pics.test/cat.jpg" alt="A cat" width="250" height="200px">'
        "<figcaption>Asleep <b>at home</b></figcaption></figure>"
    )
    assert cat == {
        "kind": "image", "url": "https://pics.test/cat.jpg", "caption": "Asleep at home", "alt": "A cat", "context": None,
        "width": 250, "height": 200,
    }


@pytest.mark.parametrize("html", [
    '<img src="icon.png" alt="Edit" width="20" height="20">',
    '<img src="line.png" alt="">',
    '<img src="line.png" alt="-">',
    '<img src="data:image/png;base64,AAAA" alt="A cat">',
    '<img src="javascript:alert(1)" alt="A cat">',
    '<img src="http://[broken" alt="A cat">',
    '<img alt="No address">',
])
def test_icons_and_broken_pictures_are_skipped(html):
    assert media_in(html) == []


def test_picture_that_loads_later_uses_its_real_address():
    assert media_in('<img src="grey.gif" data-src="cat.jpg" alt="Cat">')[0]["url"] == "https://site.test/wiki/cat.jpg"


def test_the_same_picture_twice_is_one_picture():
    assert len(media_in('<img src="cat.jpg" alt="Cat"><img src="cat.jpg" alt="Cat again">')) == 1


@pytest.mark.parametrize("html", [
    '<iframe src="https://www.youtube.com/embed/abcdefghijk?rel=0" title="Cats"></iframe>',
    '<a href="https://www.youtube.com/watch?v=abcdefghijk&t=9">Cats</a>',
    '<a href="https://youtu.be/abcdefghijk">Cats</a>',
])
def test_youtube_players_and_links_are_the_same_video(html):
    [video] = media_in(html)
    assert video["url"] == "https://www.youtube.com/watch?v=abcdefghijk"
    assert video["embed_url"] == "https://www.youtube-nocookie.com/embed/abcdefghijk"
    assert (video["provider"], video["caption"]) == ("YouTube", "Cats")


@pytest.mark.parametrize("address", [
    "https://www.youtube.com/@somebody", "https://www.youtube.com/", "https://youtu.be/",
    "https://youtube.com.evil.test/watch?v=abcdefghijk", "https://vimeo.com/about",
    "https://www.youtube.com/embed/",
])
def test_other_links_are_not_videos(address):
    assert media_in(f'<a href="{address}">Cats</a>') == []


def test_video_file_takes_its_first_source():
    [video] = media_in(
        '<video poster="/still.jpg"><source src="/Cat_playing.webm"><source src="/small.mp4"></video>'
    )
    assert video["url"] == "https://site.test/Cat_playing.webm"
    assert video["thumbnail_url"] == "https://site.test/still.jpg"
    assert (video["provider"], video["embed_url"], video["caption"]) == ("File", None, "Cat playing")


def test_wikimedia_list_of_videos():
    [video] = media_in(
        '<li class="gallerybox"><video><source src="/v/Red_fox.ogv.mpd"><source src="/v/Red_fox.ogv.240p.webm">'
        '<source src="/v/Red_fox.ogv.480p.webm?utm_source=x"></video><div class="gallerytext">'
        '<a class="galleryfilename">Red fox.ogv</a> 8 min, 30 MB</div></li>'
    )
    assert (video["url"], video["caption"]) == ("https://site.test/v/Red_fox.ogv.480p.webm", "Red fox")


@pytest.mark.parametrize("width, still", [("640", "330px"), ("320", "120px")])
def test_tiny_still_is_swapped_for_a_bigger_one(width, still):
    [video] = media_in(f'<video poster="/thumb/a/Fox.ogv/120px-Fox.ogv.jpg"><source src="/Fox.webm" data-width="{width}"></video>')
    assert video["thumbnail_url"] == f"https://site.test/thumb/a/Fox.ogv/{still}-Fox.ogv.jpg"


def test_sharpest_copy_of_a_picture_is_used():
    [cat] = media_in('<img src="cat.jpg" srcset="cat-m.jpg 1.5x, cat-l.jpg 2x" alt="Cat">')
    assert cat["url"] == "https://site.test/wiki/cat-l.jpg"


def test_two_sizes_of_a_wikipedia_picture_have_one_key():
    small = "https://upload.test/commons/thumb/a/ab/Cat.jpg/250px-Cat.jpg"
    assert picture_key(small) == "upload.test/commons/a/ab/Cat.jpg?"
    assert picture_key(small) == picture_key(small.replace("250px", "500px"))


def test_only_the_main_part_of_a_page_is_read():
    title, content, links, media = parse_page(BeautifulSoup(
        "<title>Cat - Simple English Wikipedia, the free encyclopedia</title>"
        '<div>Menu <a href="/wiki/Dog">Dog</a><img src="logo.png" alt="Logo"></div>'
        '<main>Cats purr <img src="cat.jpg" alt="Cat"></main>', "html.parser"), URL,
    )
    assert (title, content) == ("Cat", "Cats purr")
    assert links == ["https://site.test/wiki/Dog"]  # links in the menu still count
    assert [item["caption"] for item in media] == ["Cat"]


def test_wikipedia_work_pages_are_skipped_but_a_seed_is_not(app, web):
    seed = "https://site.test/wiki/Category:Videos"
    web[seed] = links_to("/wiki/Gallery")
    web["https://site.test/wiki/Fire"] = links_to("/wiki/Avatar:_Fire", "/wiki/File:Cat.jpeg_2", "/wiki/User_talk:Me", "/wiki/New?action=edit", "/wiki/Special%3ARandom")
    web["https://site.test/wiki/Avatar:_Fire"] = links_to()
    crawl(seed + "\nhttps://site.test/wiki/Fire")
    # The list itself is saved, but its links are not followed.
    assert saved_urls() == {seed, "https://site.test/wiki/Fire", "https://site.test/wiki/Avatar:_Fire"}


def test_every_seed_of_a_site_gets_its_turn(app, web):
    web[SITE + "/a"] = links_to("/a1", "/a2", "/a3")
    web[SITE + "/b"] = links_to("/b1")
    for name in ("a1", "a2", "a3", "b1"):
        web[f"{SITE}/{name}"] = links_to()
    crawl(f"{SITE}/a\n{SITE}/b", max_pages=4)
    assert saved_urls() == {SITE + "/a", SITE + "/b", SITE + "/a1", SITE + "/b1"}


# ---------- Saving ----------

def test_reading_a_page_again_keeps_ids_and_removes_what_is_gone(app):
    save('<img src="a.jpg" alt="Old words"><img src="b.jpg" alt="B">')
    first = db.session.query(Media).filter(Media.url.endswith("a.jpg")).one().id
    save('<img src="a.jpg" alt="New words"><img src="c.jpg" alt="C">')
    rows = {row.url[-5:]: (row.id, row.caption) for row in db.session.query(Media)}
    assert rows.keys() == {"a.jpg", "c.jpg"}
    assert rows["a.jpg"] == (first, "New words")
    assert rows["c.jpg"][0] == first + 2  # the id of the deleted picture is not used again


# ---------- Searching ----------

@pytest.fixture
def pictures(app):
    save('<title>Cat</title><img src="Sleeping_cat.jpg" alt="A cat on a sofa">'
         '<img src="paw.jpg" alt="Paw"><a href="https://youtu.be/abcdefghijk">Funny cats</a>')
    save('<title>Lahore</title><img src="fort.jpg" alt="Lahore Fort in Pakistan">'
         '<img src="street.jpg" alt="A cat in the street">', "https://site.test/wiki/Lahore")
    rebuild_index()


def captions(query):
    return [result["alt"] for result in search_images(query)["results"]]


def test_picture_search_reads_captions_and_page_titles(pictures):
    assert captions("cat")[0] == "A cat on a sofa"
    assert sorted(captions("cat")) == ["A cat in the street", "A cat on a sofa", "Paw"]
    assert captions("lahore street") == ["A cat in the street"]
    assert sorted(captions("paw OR fort")) == ["Lahore Fort in Pakistan", "Paw"]
    assert captions('"lahore fort"') == ["Lahore Fort in Pakistan"]
    assert captions('"fort lahore"') == []


def test_video_search_finds_only_videos(pictures):
    answer = search_videos("cat")
    assert (answer["total"], answer["results"][0]["title"]) == (1, "Funny cats")
    assert answer["results"][0]["page_url"] == URL
    assert search_videos("lahore")["total"] == 0


def test_one_picture_on_two_pages_is_shown_once(app):
    for size, name in (("250", "Cat"), ("500", "Lion")):
        save(f'<title>{name}</title><img src="/thumb/a/ab/Cat.jpg/{size}px-Cat.jpg" alt="Cat">',
             f"https://site.test/wiki/{name}")
    rebuild_index()
    assert search_images("cat")["total"] == 1


def test_picture_results_are_split_into_pages(app):
    save("<title>Cat</title>" + "".join(f'<img src="{n}.jpg" alt="Cat">' for n in range(5)))
    rebuild_index()
    second = search_images("cat", page=2, per_page=3)
    assert (second["total"], len(second["results"])) == (5, 2)


@pytest.mark.parametrize("query", ["", "the", '""', "OR", "zebra", None])
def test_odd_picture_queries_return_nothing(pictures, query):
    assert search_images(query)["total"] == 0


def test_web_results_have_a_thumbnail(pictures):
    [result] = search("sofa OR lahore")["results"]
    assert result["thumbnail"] == "https://site.test/wiki/fort.jpg"


def test_some_of_the_words_are_enough_when_no_page_has_all(add_pages):
    add_pages("python code", "java code", "cooking")
    answer = search("python cooking")
    assert answer["partial"] and answer["total"] == 2
    assert not search("python code")["partial"]
    assert search("python code cooking")["total"] == 1  # only the page with 2 of the 3 words
    assert search("python zebra unicorn")["total"] == 0  # 1 word of 3 is not close
    for strict in ('"python" cooking', "python AND cooking", "zebra"):
        assert search(strict)["total"] == 0


# ---------- Addresses ----------

def test_media_api(app, pictures):
    client = app.test_client()
    assert client.get("/api/images?q=fort").json["results"][0]["image_url"] == "https://site.test/wiki/fort.jpg"
    assert client.get("/api/videos?q=cat").json["total"] == 1
    assert client.get("/api/images?q=").status_code == 400
    assert client.get("/api/videos?q=cat&page=0").status_code == 400


@pytest.mark.parametrize("kind", ["images", "videos"])
def test_media_pages_give_the_template_what_it_needs(app, pictures, monkeypatch, kind):
    used = {}
    monkeypatch.setattr(search_routes, "render_template", lambda name, **data: used.update(data, name=name) or "ok")
    client = app.test_client()
    assert client.get(f"/{kind}?q=cat").status_code == 200
    assert used["name"] == f"{kind}.html"
    assert (used["query"], used["page"], used["last_page"], used["buttons"]) == ("cat", 1, 1, [1])
    assert used["answer"]["results"]
    assert client.get(f"/{kind}?q=").status_code == 400
    assert used["name"] == "home.html"
