# Member C: App, login, search page and API

This folder is yours. It holds your guide, and you can keep notes and viva practice here.

**Your code goes in `app/`, not in this folder.** The website only runs code from there, and the project brief gives marks for separate routes, services, models and utilities folders.

## Your files

- [`app/__init__.py`](../app/__init__.py): the app itself
- [`app/config.py`](../app/config.py)
- [`app/routes/`](../app/routes/): search, auth, admin and api
- [`app/utils/`](../app/utils/): logging, validators, decorators, highlighting
- [`app/templates/`](../app/templates/): the pages
- [`app/services/spelling.py`](../app/services/spelling.py)
- [`app/services/auth_service.py`](../app/services/auth_service.py)
- [`app/services/history_service.py`](../app/services/history_service.py)
- [`tests/`](../tests/): `test_auth.py`, `test_api.py`, `test_highlight.py`, `test_spelling.py`, `test_web_pages.py`

The code is built. [HOW_IT_WORKS.md](HOW_IT_WORKS.md) explains every file in simple words.

## Start here

1. Join and set up: [CONTRIBUTING.md](../CONTRIBUTING.md).
2. Read the [function list and database tables](../TEAM_GUIDE.md#shared-setup-days-1-to-2-all-three-together) that all three members share.
3. Build the first item below. When it works, run `python save_work.py` and name your branch `c/auth`.

## Your guide

C builds the application around A’s and B’s services: the Flask app and config, login with two roles, the search and admin pages, spelling suggestions, the JSON API, and everything the marker checks on setup (README, `.env.example`, bonus items). C reviews B’s pull requests; B then connects all the parts (see the [team guide](../TEAM_GUIDE.md#integration-lead-member-b-connects-everything)).

### What C builds

1. **App skeleton**: `create_app()` factory, `config.py` loading `.env` with `python-dotenv` (`SECRET_KEY`, `DATABASE_URL`, `CRAWL_DELAY`, `BM25_WEIGHT`), and blueprints for auth, search, admin and api.
2. **Logging** (`utils/logging_config.py`): Python `logging` with a format of time, level, module and message, written to the console and to `logs/app.log` (rotating). Every member uses `logger = logging.getLogger(__name__)` instead of `print`.
3. **Error handling**: 404 and 500 error pages, plus a JSON error format for the API: `{"error": "message"}` with the right status code.
4. **Authentication** (`services/auth_service.py`, `routes/auth.py`).
5. **Search page** with highlighted snippets and pagination.
6. **Spelling suggestions** (`services/spelling.py`).
7. **Admin page** front end, wired to A’s and B’s functions.
8. **Query history** page and **JSON API**.
9. **README** and the **bonus** items.

### How to build authentication

1. Register and login forms. Hash with `werkzeug.security.generate_password_hash` and check with `check_password_hash`. Never store or log plain passwords.
2. Store `user_id` in Flask’s signed `session` after login, and read the role from the database on every page. Logout clears the session.
3. Write two decorators in `utils/decorators.py`: `@login_required` (redirects to login) and `@admin_required` (returns 403 for non-admins). Put `@admin_required` on every admin route.
4. Validate input in `utils/validators.py`: username 3 to 30 letters, digits or underscores; password at least 6 characters; show the error on the form instead of crashing.
5. Decide early whether search needs login. Simplest: anyone can search, but only logged-in users get saved history.

### How to build the search page

1. `GET /search?q=...&page=2`. Validate `q` (strip it, reject empty, cap at 200 characters) and `page` (a positive int, default 1). Bad input shows a friendly message, never a stack trace.
2. Call `search_service.search(q, page, per_page=10)` and render title (linked to the URL), URL, snippet and score.
3. **Snippets** (`utils/highlight.py`): find the first place in the page content where a query term appears, take about 30 words around it, and wrap matching words in `<mark>`. Match by stemming each word with B’s `tokenize`, so “running” is highlighted for the query “run”. Escape the text with `markupsafe.escape` first, then add `<mark>`, so page content can’t inject HTML.
4. **Pagination**: total pages = ceil(total / 10). Show Previous, page numbers and Next with Bootstrap’s pagination component, keeping `q` in each link.
5. Show “Did you mean *suggestion*?” as a link when `suggestion` is set, and “About N results (0.04 s)” at the top.
6. Save each search to `queries` (user, text, result count). The history page lists the user’s last 50 searches as links.

### How to build spelling suggestions

Write `suggest(query)` in `services/spelling.py`. B’s `search()` calls it and puts the answer in `suggestion`.

1. Look up each query word in the `terms` table.
2. For each word that is not there, read the terms within 2 characters of its length and compute the Levenshtein edit distance to each. Write the dynamic-programming version yourself.
3. Pick the closest term with a distance of 2 or less, breaking ties by swapped letters first, then by higher doc_freq.
4. Return the query text with only the wrong words replaced, or None if nothing changed.

### How to build the admin page

- A form to start a crawl (seed URLs, max pages, max depth, delay). The route creates a `crawl_jobs` row and starts `crawler.run_crawl(job_id)` in a `threading.Thread(daemon=True)`, so the page doesn’t freeze.
- A job table that refreshes every 3 seconds (a small `fetch()` call to `/api/admin/jobs`) to show progress.
- Stats from A’s `get_stats()`, a “Re-index” button calling B’s `rebuild_index()`, and the top 10 popular queries from the `queries` table.

### JSON API

| Method and path | Who | Returns |
| --- | --- | --- |
| `GET /api/search?q=&page=` | anyone | the `search()` result as JSON |
| `POST /api/admin/crawl` | admin | the new job id |
| `GET /api/admin/jobs` | admin | recent crawl jobs with progress |
| `POST /api/admin/reindex` | admin | index counts |
| `GET /api/history` | logged in | the user’s recent queries |

### C’s tests (4)

- [x] Passwords are hashed and a wrong password fails login (use Flask’s `test_client`)
- [x] A normal user gets 403 on an admin route; an empty query returns a 400 error from the API
- [x] The highlighter wraps matching words in `<mark>` and escapes HTML
- [x] Edit distance is correct (“kitten” to “sitting” = 3) and “pyhton” suggests “python”

### README and bonus

README: what it is, setup steps (`python -m venv venv`, `pip install -r requirements.txt`, copy `.env.example` to `.env`, `python scripts/seed.py`, `python run.py`), demo logins, how to run a crawl and tests, and a table of who built which module. For bonus marks, add in this order: a GitHub Actions workflow running `pytest` on every push, a `Dockerfile` with `docker-compose.yml`, and Swagger docs (`flasgger`) for the API.

### What C must be able to explain in the viva

How password hashing works and why it is salted, how the session and decorators protect admin routes, how a snippet is chosen and highlighted safely, how pagination is calculated, why the crawl runs in a background thread, and how edit distance picks a spelling suggestion.
