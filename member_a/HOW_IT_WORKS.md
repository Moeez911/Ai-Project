# How Member A's part works (the very simple version)

Imagine you want a library, but you have no books yet. Member A builds the **robot that collects the books**, the **shelves** they go on, and the **popularity contest** that decides which books are famous.

```
Seed URLs -> robot visits a page -> saves it -> follows its links -> ... -> joins the links -> popularity scores
```

## See it work

```
python scripts/seed.py
python scripts/crawl.py --pages 20
```

The first makes 2 users and 30 sample pages. The second visits 20 real pages and builds the search index.

For the demo, start clean: stop the app, delete `instance/search.db`, then run these. The big crawl takes a bit more than an hour and saves 3,500 pages.

```
python scripts/seed.py --users-only
python scripts/crawl.py
```

## The files, one by one

### 1. `app/models/`: the shelves

A table is a shelf, and each file describes one shelf. There are 11:

| File | What is on the shelf |
| --- | --- |
| `user.py` | People who can log in. The password is scrambled (**hashed**), never saved as it is |
| `crawl_job.py` | Each robot trip: where it started, its limits, how far it got |
| `page.py` | Each web page: address, title, text, popularity, and what it is about: a short description, the first paragraphs, 5 facts and related names |
| `alias.py` | Other names for a page. "messi" is tied to the page "Lionel Messi" |
| `link.py` | Each arrow from one page to another |
| `query.py` | Each search somebody typed |
| `media.py` | Each picture and video seen on a page: its address, the words about it, its size |
| `media_posting.py` | The word list for pictures and videos |
| `site_request.py` | Each website that somebody asked us to add, and if the admin said yes |
| `term.py`, `posting.py` | The word list for Member B's index |

A **foreign key** is a string tied between two shelves. `link.from_page_id` is tied to a page, so we always know where the arrow starts.

### 2. `app/services/crawler.py`: the robot

The robot has a to-do list. It does this again and again:

1. Take the next address from the list.
2. **Ask permission.** Each website has a rules file called `robots.txt`. If it says no, the robot doesn't go in.
3. **Wait its turn.** It waits 1 second between visits to the same website, so it doesn't bother it. While one website rests, it visits another.
4. Download the page. If the page is missing, slow or not a web page, write that down and carry on.
5. Save the title and the text, without the menus, the adverts and the code (`extract.py` does this). Write down the pictures and videos too.
6. Put the new links at the **end** of the list, unless it has seen them before.

It stops when the list is empty or it has enough pages. Then it joins the arrows: if a link points to a page we saved, it writes down that page's id.

The main functions:

| Function | Its job |
| --- | --- |
| `normalize_url` | Tidies an address, so `/a#top` and `/a/` both count as `/a` |
| `Scope` | Knows which part of the web the robot may visit |
| `PoliteFetcher` | Checks `robots.txt`, waits, downloads |
| `parse_page` | Takes the title, text and links out of the HTML |
| `save_page` | Puts the page and its links in the database |
| `resolve_links` | Joins the arrows at the end |
| `create_job` | Checks the settings and saves a new job |
| `run_crawl` | Runs a job, and marks it `done` or `failed` |
| `start_in_background` | Runs a job on the side, so the website doesn't freeze. At the end it updates the index |

At the end it writes a **report**: how many pages were found, new, updated, the same as another page, not allowed by `robots.txt`, without text, or broken. You see it on the admin page. A second trip updates the pages it knows, so nothing is saved twice.

### 2a-0. `app/services/extract.py`: the orange peeler

You want the orange and not the peel. The peel of a web page is the menu, the adverts, "Share this" and "this article needs more sources". The peeler knows them by how the page is **built** and never by their words, because a word such as "share" can be real text on another page. Every paragraph, heading and step stays on its own line. That is how we can show steps later.

### 2a. `app/services/page_facts.py`: the fact finder

Before, if you searched "batman", nobody told you who he is. The fact finder reads a Wikipedia page the way you do:

1. **Who is it?** A short line, such as "DC Comics superhero".
2. **Tell me more.** The paragraphs above the first heading.
3. **The box on the right.** It saves up to 40 rows, such as "Created by: Bob Kane, Bill Finger". The card shows the first 5 useful ones. The others are for questions such as "currency of Japan".
4. **Who are the friends?** The names those paragraphs link to.

Some pages say "Mercury may refer to: a planet, a metal, a god". Then it writes down the choices.

### 2a-2. `app/services/learn_service.py`: the runner

A library can't have every book. If somebody asks for a book we don't have, the runner goes and gets it:

1. "Who is Batman?" is about **Batman** (`find_topic`). Sums and searches with `"quotes"` are not names, so the runner stays home.
2. He opens the address where that article would be: `en.wikipedia.org/wiki/Batman`. He asks `robots.txt` first, like the big robot.
3. He saves the page and puts it in the index. Now it can be found, today and tomorrow.
4. He ties the name you typed to the page (`Alias`).
5. While you read, he gets 4 related pages.

If you made a spelling mistake ("batmann"), he looks for a saved page with nearly the same name. If there is no such article, he remembers that for 10 minutes and doesn't run again. Only one runner runs at a time.

### 2b. `app/services/media_parser.py`: the picture spotter

The robot can't look at a picture. It has no eyes. So it reads the **words around** the picture:

- the `alt` text, which people write for blind visitors,
- the caption printed under it,
- the heading above it and the start of the page. A picture on the page of Cristiano Ronaldo is found with "cr7" too,
- the name of the file, such as `Lahore_Fort.jpg`.

It finds a video in three places: a video file on the page, a YouTube player inside the page, or a link to YouTube, Vimeo or Dailymotion.

It skips tiny pictures (smaller than 80 dots), because those are icons and buttons. It saves only the **address** of each picture, like writing down where a painting hangs. It never copies the painting.

### 2c. `app/services/famous_sites.py`: the address book

YouTube, Facebook and most other famous websites don't let small robots in. So we keep an **address book**, written by hand: the address, the name and one sentence. When you search for `youtube`, youtube.com comes up, even though our robot never opened it. If the robot does read one of these pages later, the real page wins.

### 2d. `app/services/site_request_service.py`: the suggestion box

People write a website on a note and put it in the box. The admin reads the note and says yes or no. After a yes, the robot reads up to 50 pages, not more than 2 clicks away, and the word list is updated.

### 2e. `app/services/safe_requests.py`: the guard

Somebody could ask the robot to read `http://192.168.1.1/`, which is the router at home. That is private. So the guard looks at the number of every computer the robot talks to. If the number is private, the guard hangs up before the robot says a word. It looks at the real number and not at the name, because a public name can point to a private computer.

To try the robot on a website on your own computer, write `ALLOW_LOCAL_SITES=true` in `.env`.

### 2f. `app/services/crawl_plan.py` and `weekly.py`: the travel plan and the alarm clock

`crawl_plan.py` is the list of topics and websites for the big trip. `weekly.py` is an alarm clock. While the website runs, it looks every 10 minutes if the last big trip is a week old. If it is, the robot goes again. If the computer was off that day, the trip starts soon after you turn the website on.

### 2g. `practice_sites.py` and `scripts/clean_practice_pages.py`: the cleaner

Our first trips went to a pretend bookshop (books.toscrape.com) that was made for practising. Its books are not real, so the robot does not go there any more. If your database still has those pages, the cleaner takes them out:

```
python scripts/clean_practice_pages.py
python scripts/clean_practice_pages.py --delete
```

The first line only **counts**. The second makes a copy of the database first and then deletes.

### 3. `app/services/pagerank.py`: the popularity contest

Every page starts with the same number of points. In each round, a page **shares its points between the pages it links to**. After some rounds the numbers stop changing. Pages with many links from popular pages end up with the most points.

All the points together always make 1.

### 4. `app/services/stats_service.py`: the scoreboard

It counts the pages, links and words, and lists the 10 most popular pages and the newest crawl jobs. The admin page shows this.

### 5. `scripts/seed.py` and `scripts/crawl.py`: the start buttons

`seed.py` adds the users `admin / admin123` and `demo / demo123`, plus the sample pages. Running it twice is safe. `crawl.py` starts a real crawl from the terminal, so you don't have to wait for the admin page.

### 6. `tests/`: the checkers

`test_crawler.py` uses a pretend website, so it needs no internet. `test_pagerank.py` checks the scores against sums done by hand. `test_seed_and_stats.py` checks the sample data and the scoreboard.

## How Member C uses it on the admin page

```python
job_id = create_job(seed_urls, max_pages, max_depth, delay_seconds, started_by=user_id)
start_in_background(current_app._get_current_object(), job_id)
```

- `create_job` raises `ValueError` with a message to show on the form when a setting is wrong.
- `get_jobs()` gives the job table, with live progress. `get_stats()` gives the numbers. Both can go straight into `jsonify`.

## Questions the teacher may ask

**Why BFS and not DFS?** BFS finishes everything 1 click away before going 2 clicks away, so it finds each page by a short path and the depth limit makes sense. DFS would run down one long path first.

**How is `robots.txt` checked?** Python's `RobotFileParser` reads it once for each website, and `can_fetch` is asked before every page. If there is no `robots.txt`, everything is allowed. If the website is broken or refuses to show it, we stay out.

**What happens on a timeout or a 404?** The page is skipped and written in the log. The crawl goes on. A job only fails if no page at all was saved, or if something unexpected breaks.

**What is the damping factor?** Imagine someone clicking links. 85% of the time (`d = 0.85`) they click a link on the page. 15% of the time they get bored and jump to any page. This stops a small ring of pages from keeping all the points.

**What is a dangling page?** A page with no links to other saved pages. It would swallow its points, so we share them between all pages.

**Why save after every page and not every 10?** SQLite lets only one person write at a time. If we held 10 pages unsaved while waiting 1 second between them, nobody else could save anything for 10 seconds.

**Why does it stay inside the seed's folder?** Otherwise one link to Wikipedia would send it across the whole internet. From `https://docs.python.org/3/` it reads only pages under `/3/`.

**Which sites do we crawl?** Simple English Wikipedia for general topics, Wikimedia Commons for videos, Wikivoyage for travel, NASA for space, The Conversation and Global Voices for news, the US National Park Service and USGS for nature, MedlinePlus for health, MDN, Python, Node.js and the Git book for programming, Microsoft Support for Windows, Wikibooks for Minecraft and C++, English Wikipedia for computer science, and Urdu Wikipedia for Urdu. Their `robots.txt` allows it. The list is `DEFAULT_SEEDS` in `app/services/crawl_plan.py`. `SITE_LIMITS` stops one site from filling the crawl.

**Why not crawl YouTube, Facebook or Amazon?** They don't want small robots, so we stay out and use the address book instead.

**Why not the Minecraft Wiki?** Its rules say that no robot may read it without permission. So we use the Minecraft books on Wikibooks, which are free to copy. They have no page about making a door, so our search says honestly that it has no steps for that. See [docs/CRAWLING.md](../docs/CRAWLING.md).

**Why are pages in other languages skipped?** Our word cleaner knows only English and Urdu. The page says its language in `<html lang="...">`.

**How do you stop one topic from filling the whole crawl?** Every seed has its own to-do list, and the lists of one website take turns. So Pakistan, football and space each get a fair share.

**What if one page has two addresses?** `/wiki/Einstein` and `/wiki/Albert_Einstein` show the same article. The page's HTML names its main address (`rel="canonical"`), and we save it under that one only.

**Why do you skip pages such as `File:` and `Talk:` on Wikipedia?** They are for the people who write Wikipedia, not for readers.

**Are you allowed to show other people's pictures?** We show them from their own website and link to the page they came from, like other search engines do. We keep no copies.

**Is reading Wikipedia live not cheating?** No. We don't use anybody's search. We only open the address with the name you typed, and our own crawler, index and ranking do the rest. If there is no article with that name, we find nothing.

**What if somebody searches for something private or strange?** The typed name goes to Wikipedia as an address, just like opening that page yourself. Only plain names of up to 7 words are tried.

**Why is `/api/learn` a POST?** It changes our database. A GET must only read, so a link or a robot can't start it by accident.

**What can't it do?** It doesn't run JavaScript, so pages that are drawn by JavaScript look empty. If the app is closed during a crawl, that job stays on `running`. The saved pages are kept, but you have to start a new job.
