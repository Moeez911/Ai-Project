# Team guide

The shared plan for all three members.

- **New here?** Start with [CONTRIBUTING.md](CONTRIBUTING.md): how to join, work and publish.
- **Your own part:** [Member A](member_a/README.md), [Member B](member_b/README.md), [Member C](member_c/README.md).

## Overview and ownership

Each member owns one layer of the search engine end to end: A gets data **in**, B makes it **searchable**, C makes it **usable**. Every requirement in the brief has exactly one owner, and every member writes code, tests and at least one pull request.

**Tech stack (agree on Day 1, then don’t change it):** Python 3.11+, Flask, SQLAlchemy ORM, SQLite (one file, so it runs on any laptop), Jinja2 templates with Bootstrap 5, `requests` + `beautifulsoup4` for crawling, `nltk` (only for the Porter stemmer and stop-word list), `python-dotenv`, `werkzeug.security` for password hashing, `pytest`.

| Requirement from the brief | Owner | Main files |
| --- | --- | --- |
| Crawler: robots.txt, depth limit, politeness delay, 2,000+ pages | A | `services/crawler.py` |
| Database: 7 tables, models, seed script | A | `models/`, `scripts/seed.py` |
| Link graph and PageRank | A | `services/pagerank.py` |
| Admin page: start crawls, stats, re-index button | A (back end) + C (page) | `routes/admin.py`, `templates/admin/` |
| Text cleaning, tokenizing, stop words, stemming | B | `services/text_processing.py` |
| Inverted index and re-index job | B | `services/indexer.py` |
| BM25 ranking (the challenge component) + PageRank blend | B | `services/ranking.py` |
| Phrase search and AND/OR queries | B | `services/query_parser.py` |
| **Integration: connecting all parts, merging PRs, full-flow check** | **B** | all |
| Flask app, layered structure, `.env`, logging, error pages | C | `app/__init__.py`, `config.py`, `utils/` |
| Login, hashed passwords, admin and user roles | C | `services/auth_service.py`, `routes/auth.py` |
| Search page: ranked results, highlighted snippets, pagination | C | `routes/search.py`, `utils/highlight.py` |
| Spelling suggestions (edit distance) | C | `services/spelling.py` |
| Query history, JSON API, README, bonus items | C | `routes/api.py`, `README.md`, `Dockerfile` |

> Rule for everyone: you may use AI tools, but the viva asks you to explain and change your code live. Never commit a line you can’t explain.

## Shared setup (Days 1 to 2, all three together)

The whole team agrees on three things before anyone writes features: the folder layout, the database schema and the function signatures each member promises the others. Once these are fixed, all three can work in parallel without waiting on each other.

### Folder layout

```
Ai-Project/
  CONTRIBUTING.md        # how to join, work and publish
  TEAM_GUIDE.md          # this file
  member_a/ member_b/ member_c/   # each member's own guide and notes
  save_work.py           # saves your work to GitHub
  app/                   # the website: all code goes here
    __init__.py          # create_app(): config, db, blueprints, logging (C)
    config.py            # reads .env (C)
    models/              # SQLAlchemy models, one file per table (A)
    services/            # business logic, no Flask imports here
      crawler.py, pagerank.py, stats_service.py        (A)
      text_processing.py, indexer.py, ranking.py,
      query_parser.py, search_service.py               (B)
      spelling.py, auth_service.py, history_service.py (C)
    routes/              # thin Flask blueprints: auth, search, admin, api (C, admin with A)
    utils/               # logging_config, validators, decorators, highlight (C)
    templates/  static/  # Jinja2 + Bootstrap (C)
  scripts/seed.py        # demo users + sample pages (A)
  tests/                 # pytest, one file per service
  run.py  requirements.txt  .env.example  .gitignore  README.md
```

Some of these files don't exist yet. Their owner creates them.

Keep routes thin: a route validates input, calls one service function and renders the result. All real logic lives in `services/` so it can be tested without Flask.

### Database schema (7 tables)

| Table | Columns | Relations |
| --- | --- | --- |
| `users` | id, username (unique), password_hash, role (`admin` or `user`), created_at | has many queries, crawl_jobs |
| `crawl_jobs` | id, seed_urls, max_pages, max_depth, delay_seconds, status (`queued`, `running`, `done`, `failed`), pages_crawled, error, started_by, started_at, finished_at | started_by → users.id; has many pages |
| `pages` | id, url (unique), title, content (clean text), word_count, depth, status_code, crawled_at, pagerank (float, default 0), crawl_job_id | crawl_job_id → crawl_jobs.id |
| `links` | id, from_page_id, to_url, to_page_id (nullable), unique(from_page_id, to_url) | both page ids → pages.id |
| `terms` | id, term (unique, stemmed), doc_freq | has many postings |
| `postings` | id, term_id, page_id, term_freq, positions (JSON list of ints), unique(term_id, page_id) | term_id → terms.id, page_id → pages.id |
| `queries` | id, user_id (nullable), query_text, results_count, created_at | user_id → users.id |

Add database indexes on `pages.url`, `terms.term`, `postings.term_id` and `postings.page_id`, or search will be slow at 2,000 pages.

### Interface contract

These are the only functions that cross member boundaries. Write them as stubs on Day 2 (returning fake data) so everyone can build against them immediately.

| Function | Owner | Called by | Returns |
| --- | --- | --- | --- |
| `crawler.run_crawl(job_id)` | A | admin route (C) in a background thread | nothing; updates the `crawl_jobs` row as it goes |
| `pagerank.compute_pagerank(damping=0.85, max_iter=50, tol=1e-6)` | A | admin route, `indexer.rebuild_index` | dict page_id → score; also saves `pages.pagerank` |
| `text_processing.tokenize(text)` | B | indexer, query parser, highlighter (C) | list of stemmed tokens |
| `indexer.rebuild_index()` | B | admin “Re-index” button | dict with pages, terms and postings counts |
| `search_service.search(query, page=1, per_page=10)` | B | search route and API (C) | `{"results": [{"page_id", "url", "title", "score", "snippet"}], "total": int, "suggestion": str or None, "took_ms": float}` |
| `spelling.suggest(query)` | C | `search()` (B) | the query text with its misspelled words corrected, or None if there is nothing to correct |
| `stats_service.get_stats()` | A | admin page (C) | pages, links, terms, last crawl, top 10 PageRank pages |

### Day 1 to 2 checklist

- [x] Create the GitHub repo with the starter files
- [ ] Moeez adds the team members and the instructor to the repo
- [ ] A writes all 7 models and a first `seed.py` with 2 users and about 30 hand-made sample pages
- [ ] B writes the stub of `search()` returning fake results in the agreed format
- [ ] All three review and merge these as the first pull requests

## Integration lead: Member B connects everything

Member B is the integration lead: B takes everything the group builds and connects it into one working app. B owns `search()` and `rebuild_index()`, the two functions the whole app depends on, so B is the natural person to wire A’s crawler and PageRank and C’s routes and pages together, merge pull requests into `main`, and run the full-flow check after every merge. A and C still write their own parts and hand over working, tested code that matches the interface contract. To keep the work even, spelling suggestions and one of B’s tests moved to C.

### What B wires together

| Connection | From | Into | Done when |
| --- | --- | --- | --- |
| Models and database setup | A’s `models/` | C’s `create_app()` (`db.init_app`, `db.create_all`) | The app starts and creates all 7 tables |
| Seed data | A’s `seed.py` | C’s login | `admin` and `demo` can log in |
| Search | B’s `search()` | C’s search route, API and template | Real ranked results show with snippets and pagination |
| Spelling | C’s `suggest()` | B’s `search()` | A misspelled query shows “Did you mean ...?” |
| Highlighting | B’s `tokenize()` | C’s `highlight.py` | Stemmed matches get `<mark>` |
| Crawling | A’s `run_crawl()` | C’s admin form, background thread, progress table | A crawl started from the admin page finishes and shows progress |
| Re-index | B’s `rebuild_index()`, which calls A’s `compute_pagerank()` | C’s admin “Re-index” button | The button rebuilds and new pages become searchable |
| Stats | A’s `get_stats()` | C’s admin page | Page, link and term counts and top PageRank pages show |
| Config | `.env` values (`CRAWL_DELAY`, `BM25_WEIGHT`) | A’s crawler and B’s ranking, through C’s `config.py` | Changing `.env` changes behaviour without code edits |

### When each part gets merged

1. **Day 2**: skeleton, models, seed script and the `search()` stub. From here `main` always runs.
2. **Day 5**: auth (C), tokenizer and indexer on seed data (B), basic crawler (A).
3. **Day 7, checkpoint**: real `search()` with BM25 replaces the stub; the full 2,000-page crawl works.
4. **Day 10**: PageRank, query features, admin page and highlighting.
5. **Day 12, feature freeze**: spelling, API, all tests. After this only bug fixes are merged.

### How A and C hand work over to B

- Open a pull request that changes only your own files plus their tests. If you need to change a shared file (`models/`, `config.py`, the contract), say so in the PR description and tell the team first.
- Keep the function names, arguments and return format from the interface contract. If the contract must change, agree it with B before coding it.
- In the PR description write: what it does, how to try it (one command or one URL), and confirm `pytest` passes locally.
- B reviews and merges within a day. If a PR breaks the app, B comments with the error and the author fixes it on the same branch.
- B’s own pull requests are reviewed and merged by C, so nobody merges their own code unchecked.

### How B checks the full flow (after every merge)

- [ ] `pytest` passes (and in GitHub Actions once CI is added)
- [ ] Delete the local `.db`, run `python scripts/seed.py`, then `python run.py`: the app starts with no errors
- [ ] Log in as admin, start a small crawl (about 20 pages), watch the progress, click Re-index
- [ ] Search a single word, a phrase, an AND/OR query and a misspelling; go to page 2
- [ ] Log in as `demo`: admin routes return 403 and history shows the searches
- [ ] Check `logs/app.log` for errors

If any step fails, B finds which part broke and opens an issue for its owner. Integration is B’s job, but every member should run this checklist at least once before the viva, since any of them may be asked how the parts connect.

## Timeline, GitHub workflow and viva prep

The Day 7 checkpoint is the first hard deadline: by then each member must have real commits, the crawler must run, the index must build on sample data, and login must work.

### Day-by-day plan

| Days | Member A | Member B (integration lead) | Member C |
| --- | --- | --- | --- |
| 1 to 2 | Models, first seed script | `search()` stub, stop-word list, test setup, merge the skeleton PRs | Finish the app skeleton, config, logging |
| 3 to 5 | Crawler: queue, fetch, parse, save, robots.txt | `tokenize`, indexer on seed data; merge Day 5 PRs | Auth, decorators, validators |
| 6 to 7 | Politeness delay, full 2,000-page crawl, link resolution | BM25, real `search()` replaces the stub; connect it to C’s search page for the Day 7 checkpoint | Search page with real results, pagination |
| 8 to 10 | PageRank, stats service | AND/OR, phrase search, PageRank blend; connect crawl, re-index and stats to the admin page | Snippets and highlighting, admin page, history, spelling suggestions |
| 11 to 12 | Crawler tests, admin crawl form with live progress | 6 tests, merge everything before the Day 12 freeze, full-flow check | API, error pages, 4 tests, README |
| 13 to 14 | Bug fixes, demo data check | Final integration fixes, speed check on 2,000 pages, fresh-machine test | CI, Docker, Swagger, bug fixes |

### GitHub rules (from the brief)

- Each member commits from their **own account**, at least **8 meaningful commits**, spread over the two weeks. Small commits per feature, not one upload at the end.
- Branch per feature: `a/crawler`, `b/bm25`, `c/auth`, and so on. Open a pull request into `main`; another member reviews and merges it. The brief needs at least 3 merged PRs, so aim for 3 or more per member.
- Commit messages say what changed: “Add robots.txt check to crawler”, not “update”.
- Never commit `.env`, the `.db` file or `venv/`. Pushed secrets lose marks.
- Pull `main` every morning before starting, to avoid big merge conflicts.

### Suggested commits per member

| Member A | Member B | Member C |
| --- | --- | --- |
| Add database models | Add tokenizer with stop words | Set up Flask app skeleton and config |
| Add seed script with sample pages | Add Porter stemming | Add logging and error pages |
| Add BFS crawler and page saving | Build inverted index with positions | Add login and register with hashing |
| Add robots.txt support | Add BM25 scoring | Add role decorators |
| Add per-domain politeness delay | Add AND/OR query parsing | Add search page and pagination |
| Resolve link targets | Add phrase search | Add snippet highlighting |
| Add PageRank | Connect search and re-index to the app | Add spelling suggestions |
| Add stats and crawler tests | Add core logic tests and integration fixes | Add admin page, API, README, CI |

### Viva preparation

Each member is asked about a **random** module, so everyone must understand all three layers, not just their own.

- [ ] Every PR gets a real review: the reviewer reads the code and asks the author one “why” question in the PR comments.
- [ ] Day 13: each member explains one other member’s module to the group in 5 minutes.
- [ ] Practice small live changes: change the BM25/PageRank weight, add a stop word, change results per page, make the crawler skip a domain, add a field to the search API.
- [ ] Practice finding a planted bug: one member breaks something small (for example an off-by-one in phrase positions), another finds and fixes it.
- [ ] Rehearse the 5-minute demo: log in as admin, show crawl stats, re-index, search a phrase, show an AND/OR query, show a misspelling suggestion, page through results, then log in as a normal user and show history.
- [ ] Day 14: clone the repo into a fresh folder and follow the README exactly. If it doesn’t run there, it won’t run for the instructor.
