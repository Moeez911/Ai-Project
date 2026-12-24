# How Member C's part works (the very simple version)

Member A's robot collected the books. Member B made the list at the back and the points judge. Member C builds the **shop where people come in**: the front door, the counter, the guard and the manager's office.

```
You type a word -> the route checks it -> Member B's search finds pages -> C marks the words in yellow -> you see the page
```

## See it work

```
pip install -r requirements.txt
python scripts/seed.py
python run.py
```

Open http://localhost:5000 and try this:

1. Search `python`. The word is yellow in every result.
2. Search `pyhton`. It asks "Did you mean python?".
3. Log in as `demo / demo123`, search, then open **History**.
4. Open http://localhost:5000/admin/ as `demo`. The guard says no (error 403).
5. Log in as `admin / admin123` and open **Admin**. Start a small crawl and watch the number go up.

## The files, one by one

### 1. `app/__init__.py`: the builder

It puts the shop together: settings, database, pages, error messages. Before every page it also checks who you are.

`app/config.py` reads the settings from the secret `.env` file.

### 2. `app/routes/`: the counter

A **route** joins a web address to a function. The person at the counter doesn't do the hard work. They check what you asked, call the right helper and hand you the answer.

| File | Addresses |
| --- | --- |
| `search.py` | `/`, `/search`, `/history` |
| `auth.py` | `/register`, `/login`, `/logout` |
| `admin.py` | `/admin/` and its two buttons |
| `api.py` | `/api/...`: the same things for programs, with no colours or buttons, only data (**JSON**) |

### 3. `app/services/auth_service.py`: the name list

It makes accounts and checks logins. It never saves your password. It saves a **hash**, which is like a fruit smoothie: you can make it from the fruit, but you can't get the fruit back. When you log in, it makes a new smoothie and checks that it matches.

### 4. `app/utils/decorators.py`: the guard

`@login_required` and `@admin_required` stand in front of a page. No login? You are sent to the login page. Not an admin? Error 403.

### 5. `app/services/spelling.py`: "Did you mean"

It counts how many letters you must change to turn one word into another. `kitten` to `sitting` needs 3. This is called **edit distance**.

1. You type a word that no page has.
2. It compares it with the known words of about the same length.
3. It picks the word with the fewest changes, 2 at most.
4. If two words are equally close, it picks the one with the same letters in a different order. After that, it picks the more common one.

The index only keeps roots like `machin`, so it looks inside the pages to find the whole word, `machine`.

### 6. `app/services/history_service.py`: the diary

It writes down every search, shows you your last 50, and tells the admin which searches are popular.

### 7. `app/utils/`: the small tools

| File | Its job |
| --- | --- |
| `highlight.py` | Paints the words you searched for yellow |
| `pagination.py` | Works out the page buttons: 12 results, 10 on a page, so 2 pages |
| `validators.py` | Checks what people type, and says what is wrong |
| `errors.py` | Shows a friendly page when something is missing or broken |
| `logging_config.py` | Writes what happened into `logs/app.log`, like a ship's diary |

### 8. `app/templates/` and `app/static/`: how it looks

Templates are pages with holes in them, and Flask fills the holes. `base.html` has the menu, and all the other pages sit inside it. `style.css` has the colours. `app.js` asks for the crawl jobs every 3 seconds, so the admin sees the number grow.

### 9. `Dockerfile` and `docker-compose.yml`: the lunch box

They pack the app with everything it needs, so it runs the same on any computer. You don't need them for normal use.

### 10. `tests/`: the checkers

`test_auth.py`, `test_api.py`, `test_highlight.py`, `test_spelling.py` and `test_web_pages.py` try the good and the bad cases. Run them with `pytest`.

## One change in Member B's file

`suggest()` used to get only the roots of the words. Then `"new yrok"` lost its quotes, and `machine` came back as `machin`. Now `search_service.py` gives it the whole text you typed.

## Questions the teacher may ask

**Why is a password hash salted?** Salt is a bit of random text mixed in before hashing. So two people with the same password get different hashes, and a thief can't use a ready-made list of hashes.

**How does the site remember me?** After login, it puts your user id in a cookie called the **session**. The cookie is signed with `SECRET_KEY`. If someone changes it, the signature is wrong and Flask ignores it. The cookie is signed, not hidden, so we never put secrets in it.

**Why isn't the role in the session?** If an admin becomes a normal user, an old cookie would still say admin. We read the role from the database every time.

**Can a web page put bad code in our results?** No. `highlight()` first turns `<` into `&lt;` (**escaping**), and only then adds our own `<mark>`.

**How do you know how many pages of results there are?** Total divided by 10, rounded up.

**Why does the crawl run in a thread?** It can take 20 minutes. Without a thread, the browser would wait all that time.

**Why does edit distance use a table?** Each box asks: what is the cheapest way to get here, by adding, removing or replacing a letter? It uses the boxes already filled, so nothing is worked out twice. This is **dynamic programming**. We keep only two rows, because the older ones aren't needed.

**Why not load all the words into memory once?** Then we would have to load them again after every re-index. Reading only words of nearly the same length is fast enough: two wrong words took 0.3 seconds with 50,000 made-up words.

**How do I change the results per page?** `PER_PAGE` in `app/routes/search.py`. The API uses the default in `search()`.

**What can't it do?** The spelling checker only knows words from saved pages. If a wrong spelling is on some page, it counts as a real word. Admins can only be made by `scripts/seed.py`.
