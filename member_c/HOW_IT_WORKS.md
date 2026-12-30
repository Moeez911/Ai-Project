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
| `saved.py` | `/saved/`: save a website, and remove it |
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

It writes down every search with its kind (All, Images or Videos) and shows you your last 50. You can delete one, delete all, or turn it off in **Settings**. The admin sees which searches are popular.

### 7. `app/utils/`: the small tools

| File | Its job |
| --- | --- |
| `highlight.py` | Paints the words you searched for yellow |
| `pagination.py` | Works out the page buttons: 12 results, 10 on a page, so 2 pages |
| `validators.py` | Checks what people type, and says what is wrong |
| `errors.py` | Shows a friendly page when something is missing or broken |
| `logging_config.py` | Writes what happened into `logs/app.log`, like a ship's diary |

### 8. `app/templates/`: the pages

Templates are pages with holes in them, and Flask fills the holes. `base.html` is the picture frame: it has the menu, and every other page sits inside it.

A name that starts with `_` is not a whole page. It is a **Lego brick** that many pages use, so we write it only once.

| File | Its job |
| --- | --- |
| `home.html` | The front door: the pear, its name and the search box. Nothing else |
| `saved.html` | The page with your saved websites |
| `results.html`, `images.html`, `videos.html` | The three kinds of results |
| `history.html`, `settings.html`, `error.html`, `auth/`, `admin/` | The other pages |
| `_header.html` | The top: our name, and one menu with everything else: login, Settings, History, Saved websites, light or dark |
| `_saved.html` | The boxes with your saved websites, and the window to add one |
| `_search_box.html` | The search box with your own earlier searches. The same one on every page |
| `_tabs.html` | All, Images and Videos, above the search box after a search. Your words stay when you change |
| `_answers.html` | The answer card on top: a sum, a unit, or who or what something is, with a picture and facts. Or "Which mercury do you mean?" |
| `_learning.html` | The line "Reading about batman for you" |
| `_filters.html` | One small **Filter** button. The topics and websites are inside |
| `_media_rows.html` | A row of pictures and a row of videos between the web results |
| `_nothing_found.html`, `_no_media.html` | Help when nothing matches: the closest pages, and "Add a website" |
| `_no_answer.html` | "We don't have a guide for this yet", with the page that comes closest |
| `_voice_button.html` | The microphone |
| `add_website.html` | The page to ask for a new website |
| `_summary.html` | "12 results in 0.03 s" and "Did you mean" |
| `_pagination.html` | The page buttons |
| `_elsewhere.html` | Links to look on other search engines. They only open their website. We never read their results |
| `_viewer.html` | The window for a picture or a video. JavaScript fills it |
| `_macros.html` | Small pieces we use many times: the icons, the logo, one result, one picture, one video, one saved box |

**Less on the screen.** Imagine a desk with everything on it: you can't find your pencil. So we put things in drawers.

| Before | Now |
| --- | --- |
| About 13 filter buttons above the first result | One **Filter** button |
| Save, Preview and Why on every result | One **⋯** button on each result |
| Score and full address on every result | Only the website's name. The score is in "Why this result?" |
| A panel on the right with related searches and websites | One column, and no recommended searches |
| Menu lines such as "Light or dark" in the home box | Empty until you type |
| The same page in the answer card and as the first result | Only in the card |

### 9. `app/static/`: colours and movement

| File | Its job |
| --- | --- |
| `style.css` | All colours, sizes and movement. The colours have names, like `--accent`. Dark mode only gives the same names other colours |
| `theme.js` | Runs first. Remembers if you like light or dark. Also shows website icons, and takes away broken pictures |
| `pear.js` | The pear on the home page: it leans, looks at the mouse and swings its leaf |
| `app.js` | The menu buttons, closing windows, and the crawl jobs every 3 seconds |
| `searchbox.js` | "You searched this" while you type, and the keys: `/`, arrows, Enter, Esc and Tab |
| `learn.js` | Asks our robot to read about a new topic and then shows the page again. Also the "Simpler words" button |
| `bootstrap.min.css` | Bootstrap, saved here so the design works without the internet |
| `results.js` | The Save button on a result, and more results when you scroll |
| `media.js` | The window that slides in from the right: a picture, a video or a page preview |
| `saved.js` | Your saved boxes: the window, the folders and dragging |
| `voice.js` | Listens to your voice, if the browser can |
| `fonts/` | The Geist letters, saved here so they work without the internet |

### 10. `earlier_searches()` in `app/services/history_service.py`: the good memory

You type `bat`. The memory says "You searched this" next to `batman`, because you did that last week.

1. If the box is empty, it says nothing.
2. It only looks at your own searches, never at those of somebody else.
3. A word must start with your letters. So `bat` finds `robin and batman`, but not `acrobat`.
4. If you switched your history off in Settings, it stays quiet.

Without an account, your searches stay in your own browser, and `searchbox.js` does the same steps there.

**How does the pear move?** Each movement in `pear.js` is a spring with a place, a goal and a speed. The mouse moves the goal and the spring runs after it. When every spring rests, we stop drawing, so the page uses no power.

`app/utils/site.py` helps: it takes a link apart to get the website's name, its icon and a colour.

### 11. Saved websites: your sticker book

You click **Save website** and type `youtube.com`. It becomes a box with the website's icon on it.

| File | Its job |
| --- | --- |
| `app/models/saved_site.py` | The table: who saved it, the address and the name |
| `app/services/saved_service.py` | Gets, saves and removes the websites |
| `app/routes/saved.py` | The addresses that the buttons send you to |

You don't need to log in. A visitor gets a random name tag in a cookie, and the tag says which boxes are theirs. When you log in, your boxes move to your account.

You can drag a box to another place, or drop it on a folder. The pencil opens a window to change its name or folder, and to move it left or right without dragging. Every box has a `position` number, so the order stays.

The Save button on a search result does the same as the + box, but you stay on the page.

The icon comes from the website itself. First we try its big icon (`/apple-touch-icon.png`), then the small one (`/favicon.ico`). If it has neither, you see its first letter.

### 12. `Dockerfile` and `docker-compose.yml`: the lunch box

They pack the app with everything it needs, so it runs the same on any computer. You don't need them for normal use.

### 13. `tests/`: the checkers

`test_auth.py`, `test_api.py`, `test_design.py`, `test_saved_sites.py`, `test_result_page.py`, `test_add_website_page.py`, `test_upgrade.py`, `test_highlight.py`, `test_spelling.py` and `test_web_pages.py` try the good and the bad cases. Run them with `pytest`.

### 14. `app/utils/upgrade.py`: the carpenter

The saved boxes got two new columns: `folder` and `position`. Flask can make new tables, but it can't add a column to an old table. The carpenter looks at every table when the app starts, and adds the columns that are missing. So nobody has to delete their database.

## One change in Member B's file

`suggest()` used to get only the roots of the words. Then `"new yrok"` lost its quotes, and `machine` came back as `machin`. Now `search_service.py` gives it the whole text you typed.

## Questions the teacher may ask

**Why is a password hash salted?** Salt is a bit of random text mixed in before hashing. So two people with the same password get different hashes, and a thief can't use a ready-made list of hashes.

**How does the site remember me?** After login, it puts your user id in a cookie called the **session**. The cookie is signed with `SECRET_KEY`. If someone changes it, the signature is wrong and Flask ignores it. The cookie is signed, not hidden, so we never put secrets in it.

**Why isn't the role in the session?** If an admin becomes a normal user, an old cookie would still say admin. We read the role from the database every time.

**Can a web page put bad code in our results?** No. `highlight()` first turns `<` into `&lt;` (**escaping**), and only then adds our own `<mark>`.

**How do you know how many pages of results there are?** Total divided by 10, rounded up.

**Why does the crawl run in a thread?** It can take an hour. Without a thread, the browser would wait all that time.

**Why does edit distance use a table?** Each box asks: what is the cheapest way to get here, by adding, removing or replacing a letter? It uses the boxes already filled, so nothing is worked out twice. This is **dynamic programming**. We keep only two rows, because the older ones aren't needed.

**Why not load all the words into memory once?** Then we would have to load them again after every re-index. Reading only words of nearly the same length is fast enough: two wrong words took 0.3 seconds with 50,000 made-up words.

**How do I change the results per page?** `PER_PAGE` in `app/routes/search.py`. The API uses the default in `search()`.

**How does dark mode work?** `theme.js` writes `data-bs-theme="dark"` on the `<html>` tag. `style.css` has a second list of colours for that. The choice is kept in **localStorage**, a small notebook inside the browser.

**Why does `theme.js` load at the top, and the others at the bottom?** The colours must be known before the page is drawn, or a dark page would flash white first.

**What is a spring movement?** It goes a little too far and then comes back, like a real spring. In `style.css`, `--spring` is a list of numbers: 1.08 is "too far" and 1 is "arrived". If your computer asks for less movement, we don't move anything.

**Can people use it without a mouse?** Yes. Tab goes from link to link, `/` jumps to the search box, the arrows pick an earlier search, Enter opens it and Esc closes it.

**Where do the website icons come from?** Nearly every website keeps one at `/favicon.ico`. If it is missing, you see the first letter of the website's name.

**Can I remove somebody else's saved website?** No. We look for the box number and the owner together, so another person's box is never found.

**Why do you check the address of a saved website?** An address that starts with `javascript:` would run code when somebody clicks it. We only take `http` and `https`.

**How does the box know what I searched?** When you type, `searchbox.js` waits until you stop for 0.12 seconds. Then it asks `/api/history?q=` for your own searches that match. If you type more, it cancels the old question, so an old answer never comes on top of a new one.

**What does Enter do?** It always searches for what you typed. Only if you pick a line with the arrows, Enter opens that line.

**How do more results come when you scroll?** An **IntersectionObserver** tells us when the page buttons are nearly on the screen. Then we fetch the next page, take its cards and put them under the others. Without JavaScript the page buttons still work.

**Where are my last searches kept?** Logged in: in the database, on the History page. Not logged in: only in your own browser. "Clear" deletes them.

**Who listens when I use the microphone?** The browser. In Chrome it sends your voice to Google to turn it into text. We only get the text.

**How does Urdu go from right to left?** `dir="auto"` tells the browser to look at the first letter and choose the direction by itself.

**Why do you hide buttons in menus?** People come to read results. A button that few people press should not take space from the thing everybody needs. This is **progressive disclosure**: show the main thing first, and the rest when you ask.

**What happens on the screen when we don't know a topic?** The page opens at once with what we have. `learn.js` asks `/api/learn` on the side, and then shows the page again with the answer. If you already scrolled down, it shows a button first, so the page doesn't jump.

**What can't it do?** The spelling checker only knows words from saved pages. If a wrong spelling is on some page, it counts as a real word. Admins can only be made by `scripts/seed.py`.
