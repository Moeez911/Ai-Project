# Mini Search Engine

A web crawler and search engine built with Flask and SQLite.
It crawls websites, builds its own index, ranks pages with BM25 and PageRank, and has a search page, logins, an admin page and a JSON API.

**Joining the team?** Follow [CONTRIBUTING.md](CONTRIBUTING.md). It covers joining, working and publishing.
The full plan is in [TEAM_GUIDE.md](TEAM_GUIDE.md).

## Run it on your computer

You need [Git](https://git-scm.com/downloads) and [Python 3.11 or newer](https://www.python.org/downloads/).

```
git clone https://github.com/Moeez911/Ai-Project.git
cd Ai-Project
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python scripts/seed.py
python run.py
```

On Mac or Linux, use `source venv/bin/activate` and `cp .env.example .env`.

In `.env`, change `SECRET_KEY` to a long random text. It protects the logins.

Open http://localhost:5000. You should see the search page. `seed.py` adds 30 sample pages and two users:

| Username | Password | Can do |
| --- | --- | --- |
| `admin` | `admin123` | Everything, and the admin page |
| `demo` | `demo123` | Search and see their own history |

## Crawl real websites

Log in as `admin`, open **Admin**, paste a seed URL such as `https://docs.python.org/3/`, and click **Start crawl**. When the job says `done`, the new pages can be found a moment later.

For the full crawl of 3,500 pages, which takes a bit more than an hour:

```
python scripts/seed.py --users-only
python scripts/crawl.py
```

It reads Simple English Wikipedia, videos on Wikimedia Commons, Wikivoyage, NASA, The Conversation, Global Voices, the US National Park Service, USGS, MedlinePlus, MDN, the Python and Node.js docs, Microsoft Support (3 Windows guides), the Git book, Wikibooks (Minecraft and C++), 40 pages of English Wikipedia about computer science, and Urdu Wikipedia. To add a topic, write its Wikipedia name in `WIKI_TOPICS` in `app/services/crawl_plan.py`. To add a website, put its address in `DEFAULT_SEEDS` there.

It also adds about 80 famous websites, such as YouTube and Daraz, from the list in `app/services/famous_sites.py`. Those are not crawled: we save only the address and one sentence written by hand.

**Already have an older copy?** Keep your database. Run `git pull`, then `pip install -r requirements.txt`, then `python scripts/crawl.py`. The new tables, columns and database indexes are added by themselves, pages you already have are updated, and your users stay. The new pages, pictures and videos can be found when it prints `Index built`.

**Is the practice bookshop still in your database?** Older crawls read books.toscrape.com, which has made-up books. The first command only counts those pages. The second makes a copy of the database and then deletes them:

```
python scripts/clean_practice_pages.py
python scripts/clean_practice_pages.py --delete
```

The full crawl starts again by itself when the last one is a week old. The website must be running for that. Write `WEEKLY_CRAWL=false` in `.env` to turn it off.

Anybody who is logged in can ask for a website at **Add a website**. After an admin says yes, up to 50 of its pages are read and can be searched.

## Ask about something new

Search for `batman`, even if no saved page is about him. The robot opens the Wikipedia article with that name, saves it, adds it to the index and shows who he is, usually in 2 to 4 seconds. The next time the answer is there at once. This needs the internet. A few related pages are read afterwards.

A word with more than one meaning, such as `mercury`, gives a choice. Questions such as `how old is messi`, `capital of france` or `who founded microsoft` show the fact in big letters, if it is in the fact box of the article. **Simpler words** on the answer shows the same thing in easy English.

The robot only opens the article with the name you typed. It does not use another search engine, so it cannot find everything that Google can.

Questions such as `how to show file extensions in windows` show the steps from a page that really tells how. If no page does, the search says so and shows the page that comes closest.

Short names work too: `cr7` finds Cristiano Ronaldo. The list is in `app/services/aliases.py`. Start with `!w` or `!yt` to open the same search on Wikipedia or YouTube.

## Is the search good?

```
python scripts/report_card.py
```

It asks 20 questions and shows which first results are right. How to add a question is in [docs/TESTING.md](docs/TESTING.md).

## Documents

| Document | What is in it |
| --- | --- |
| [docs/AUDIT.md](docs/AUDIT.md) | Every problem that was reported: the cause, the fix and the test |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How a search goes from box to page: ranking, answers and the design |
| [docs/PERFORMANCE.md](docs/PERFORMANCE.md) | What made it slow, and times before and after |
| [docs/CRAWLING.md](docs/CRAWLING.md) | Which websites we read, their rules, and the numbers of our crawl |
| [docs/TESTING.md](docs/TESTING.md) | The tests, the report card and what does not work yet |

## JSON API

The full list, with a button to try each call, is at http://localhost:5000/apidocs/.

| Method and path | Who | Returns |
| --- | --- | --- |
| `GET /api/search?q=&page=&site=&topic=` | anyone | search results |
| `GET /api/suggest?q=` | anyone | suggestions for the letters typed so far |
| `GET /api/preview/<page id>` | anyone | the start of a saved page |
| `POST /api/learn` with `q` | anyone | reads about a topic we don't know yet: `found`, `meanings`, `nothing` or `busy` |
| `GET /api/simple/<page id>` | anyone | the answer in easier words |
| `GET /api/images?q=&page=` | anyone | pictures |
| `GET /api/videos?q=&page=` | anyone | videos |
| `GET /api/history` | logged in | your last 50 searches |
| `POST /api/admin/crawl` | admin | the new job id |
| `GET /api/admin/jobs` | admin | crawl jobs and their progress |
| `POST /api/admin/reindex` | admin | how much is in the index |

Errors look like `{"error": "message"}`.

## Run it with Docker

Make the `.env` file first, as above. Then:

```
docker compose up --build -d
docker compose exec web python scripts/seed.py
```

## Who builds what

| Member | Part | Guide |
| --- | --- | --- |
| A | Database, crawler, PageRank, stats | [member_a](member_a/README.md) |
| B | Text processing, index, ranking, connecting all parts | [member_b](member_b/README.md) |
| C | Login, pages, API, spelling | [member_c](member_c/README.md) |

All code goes in `app/`. The member folders hold each person's guide and notes.

## Run the tests

```
pytest
```

## Never upload

`.env`, database files and `venv/`. Git already ignores them.
