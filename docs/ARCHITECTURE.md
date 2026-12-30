# From the search box to the page

```
robot (crawler.py) -> real text (extract.py) -> word list (indexer.py) -> SQLite
                                                                             |
you type -> understand.py -> search_service.py -> ranking.py -> answer card? -> page
```

There are three layers. `app/routes/` takes the question and gives back the page. `app/services/` does the thinking. `app/models/` is the database. A route never talks to the database by itself if there is a service for it.

## How a search works

1. `understand()` reads the question. "How to make a door in Minecraft" needs `door` and `minecraft`, `make` only helps, and the kind is "how to". `CR7` is read as "Cristiano Ronaldo" too.
2. The word list gives the pages with the needed words. If you use `"quotes"`, `AND` or `OR`, we do exactly what you say.
3. `ranking.py` gives points (below).
4. The same page is shown once, and at most two of the first ten come from one website.
5. The list is kept for 30 minutes, so that page 2 goes on where page 1 stopped. It is kept in memory. With more than one server process each has its own lists; then page 2 is simply made again.

## The points

| Part | Most | How |
| --- | --- | --- |
| Title | 0.50 | How much of the title you typed, and how much of what you typed is in the title. Rare words count more. "(computer science)" and "- Learn web development" at the end do not count against a title. A heading on the page counts 60% of a title, for the best 30 pages. Pages with more than 60 headings, such as word lists, get nothing for them |
| Words | 0.32 | BM25 (`K1` 1.5, `B` 0.75), times the part of the query that is on the page |
| Popularity | 0.08 | PageRank |
| Close together | 0.10 | The words stand side by side. For a how-to question: a line says the action and then the thing |

A manual about something you did not name keeps 40% of its points. `BM25_WEIGHT` in `.env` changes how words and popularity share their 0.40. All other numbers are at the top of `ranking.py`.

The points were chosen by hand and tried with the report card and with 20 other questions. No page or website gets extra points because it is in the report card.

## When is there an answer card?

| Kind | The card is shown if |
| --- | --- |
| A name: `batman` | A Wikipedia or MedlinePlus page has exactly this name |
| A fact: `capital of pakistan` | The page has this name **and** the fact is in its box of facts |
| How to: `how to ...` | The title or heading is about the thing, one line says the action and then the thing, and there is a step in it |
| Anything else | Never. You only see results |

If there is no card for a question, the page says so, shows the page that comes closest, and has links to other search engines. Those links only open their website. We never read or show their results.

## The design

- The home page has the pear, its name and the search box. The pear moves while the mouse moves around it (`pear.js`).
- One search box, the same on every page. After a search, All, Images and Videos are above it and keep your words.
- The box shows nothing before you type. While you type, it only shows your own earlier searches that match, with "You searched this". We never recommend a search.
- Enter searches for what you typed. The arrows pick an earlier search, Esc closes the list, Tab goes on.
- No menu on the side. Everything else is in one menu, top right: login, Settings, History, Saved websites, Suggest a site, light or dark.
- You never need an account to search.
- `!w cats` opens Wikipedia and `!yt cats` opens YouTube.
