# How Member B's part works (the very simple version)

Imagine a huge library with 2,000 books and one very fast helper. You say a word, and the helper brings you the best books. Member B builds the helper.

```
Pages -> clean the words -> make the index -> (someone searches) -> find pages -> give points -> show the best first
```

## See it work

```
python scripts/try_search.py
```

Type `python`, then `"new york"`, then `python OR java`. It uses 7 practice pages.

## The files, one by one

### 1. `app/services/text_processing.py`: the word cleaner

It is like washing vegetables before cooking.

1. Make every letter small: `Running` becomes `running`.
2. Cut the text into words and throw away the commas and dots.
3. Throw away boring words like "the" and "is". They are on every page, so they don't help.
4. Cut each word down to its root: `running` and `runs` both become `run`. This is called **stemming**.

"The Cat is running!" becomes `cat`, `run`.

It also remembers each word's seat number (its **position**). In "Python is fun", python is in seat 0 and fun is in seat 2.

It knows Urdu too. The same Urdu letter can be typed in two ways, so it turns both into one, and it throws away boring Urdu words like "کا" and "ہے". It does not cut Urdu words down to a root.

### 2. `app/services/indexer.py`: the back of the book

A big book has a list at the back: "Cats: pages 4, 9". You look there instead of reading the whole book. This file makes that list for all the pages. It is called an **inverted index**.

For every word it writes down which pages have it, how many times, and in which seats. A word in the title counts twice, because titles are important. It makes a second, smaller list for the pictures and videos.

While it writes the new list, people keep using the old one. When the new list is ready, it swaps the two in about a second. If something breaks halfway, the old list stays safe.

### 3. `app/services/ranking.py`: the points judge

Many pages can have your word, so which comes first? The judge gives points. This is **BM25**:

- **The word is on the page more times:** more points. But the 10th time adds much less than the 2nd.
- **The word is rare:** more points. "Dinosaur" tells you more than "good".
- **The page is very long:** fewer points, because long pages contain lots of words by luck.

Then it adds **PageRank**, which means how popular a page is with other pages. BM25 is 80% of this part and PageRank is 20%. Both are first squeezed to between 0 and 1, so they can be added fairly.

Four things together make the score, and it is never more than 1:

| Part | At most | The question it asks |
| --- | --- | --- |
| Title | 0.5 | Is the page **called** what you typed? A heading inside the page counts too, but only 60% as much |
| Words and popularity | 0.4 | BM25 and PageRank, as above |
| Close together | 0.1 | Do your words stand side by side? For "how to", is there a line that says the action and the thing: "crafted into doors"? |

**A rare word says more.** For "minecraft door", "minecraft" is on few pages and "door" on many. So a page about doors at home does not win from a page about Minecraft.

**Some pages keep only 40% of their points:** a Python manual when you ask about Windows, because it is a manual about something you did not name.

**Not ten times the same website.** At most two of the first ten results come from one website. The others come after them, so nothing is lost. And the same page with two addresses is shown once.

### 4. `app/services/query_parser.py`: the question reader

It works out what you meant:

| You type | It means |
| --- | --- |
| `python java` | the page must have both words (**AND**) |
| `python OR java` | either word is fine (OR must be in capitals) |
| `"new york"` | these words next to each other, in this order (**phrase**) |

### 5. `app/services/search_service.py`: the boss

The boss asks everyone else to do their job, in this order:

1. Ask the question reader what you want.
2. Look in the index to find the pages.
3. For AND, keep the pages that are in every list. For OR, join the lists together. For a phrase, check that the seat numbers are next to each other.
4. Ask the judge for points and put the best first.
5. Cut out 10 results and a small piece of text (a **snippet**) for each one.
6. If a word is unknown, ask Member C's spelling checker for a suggestion.

If you type several plain words and **no page has them all**, the boss shows the pages with the most of your words and says so (`partial` is true). It never does this for `"phrases"`, `AND` or `OR`, because then you asked for something exact.

### 5a. `understand.py`, `aliases.py` and `how_to.py`: what do you really want?

You ask a friend: "How do I make a door in Minecraft?" Your friend knows three things. It must be about a **door** and about **Minecraft** (`needed`). "Make" is only a hint (`helpful`). And you want **steps**, not a story about doors (`kind`).

- `understand.py` finds these three things. All, Images and Videos use the same rules.
- `aliases.py` is a list, written by hand: `cr7 = Cristiano Ronaldo`. To teach it a new name, add a line.
- `how_to.py` looks for the lines that tell you what to do. They must say the action and the thing, and there must be an order in them, such as "Select" or "To open a file". "The first pizzeria started making pizzas in 1738" has the right words, but it is history and not a recipe, so it is not an answer.

**No answer is better than a wrong answer.** If no page tells it, the website says so, shows the page that comes closest and gives links to other search engines.

### 5a-2. `snapshots.py`: the bookmark

You look at page 1. Meanwhile the robot saves a new page, and all results move one place. Then page 2 would show something twice. So the boss keeps your list for 30 minutes and page 2 goes on in the same list. The lists are kept in memory, so they are gone when the app restarts.

### 5b. `app/services/media_search.py`: the picture and video finder

It works like the boss, but for pictures and videos. The words of a picture are its caption (counts twice), its file name and the title of its page. BM25 gives the points here too. If one picture is on five pages, you see it once.

### 5c. The new helpers

| File | What it does |
| --- | --- |
| `suggest_service.py` | The first line is always a search for exactly what you typed. Then websites, your own searches, searches that at least 3 people made, page titles and pictures |
| `quick_answer.py` | The box on top. If a Wikipedia or MedlinePlus page is called exactly what you typed, it shows what that is, a few sentences, the facts and related names. For "how to", it shows the steps |
| `questions.py` | Understands questions. "How old is Messi" is about **Messi**, and wants his **birthday**. It then looks in the fact box of his page. If the box doesn't say it, we show the normal card and never guess |
| `synonyms.py` | A list, written by hand, of words that mean the same. "car" finds "automobile" too, but for half the points |
| `instant.py` | Works out sums (`15*3`) and units (`5 km in miles`). It reads the sum piece by piece. It never runs what people type as code |
| `topics.py` | Says which website belongs to which topic, for the filter buttons |

**"Why this result?"** shows the points from the judge: for your words, for the popularity, for the title and for words that stand close together. Together they are the score.

**One new page, no waiting.** `add_to_index()` in `indexer.py` adds one page to the back of the book without writing the whole book again. A test checks that the result is the same as after a full re-index.

**Two more answers from the boss.** `learn` is true if we don't know the topic and Member A's runner could get it. `meanings` is the list of choices for a word such as "mercury". Pages in Urdu now come after the English ones if you type English, and the other way round.

### 6. `app/models/page.py`, `term.py`, `posting.py`: the boxes

These are three of the ten database tables: the pages, the words, and which word is on which page. They are Member A's job in the plan, but search cannot run without them, so they were made here from the team guide. Member A made the others.

### 7. `tests/`: the checkers

`test_text_processing.py`, `test_indexer.py` and `test_search.py` try small examples and check the answers. `conftest.py` gives each test a new empty database. Run them with `pytest`.

## How all the parts join together

Think of a restaurant. Member A buys the food, Member B cooks it, and Member C serves it.

```
Admin clicks Start crawl (C) -> crawler saves pages (A) -> the crawl ends or admin clicks Re-index (C)
-> indexer makes the word list (B) -> PageRank gives popularity points (A)

Someone types a search (C) -> search() finds and ranks the pages (B)
-> spelling fixes unknown words (C) -> the page shows results with yellow words (C)
```

| Join | Where to see it in the code |
| --- | --- |
| C's website asks B for results | `routes/search.py` and `routes/api.py` call `search()` |
| C's Re-index button wakes B's indexer | `routes/admin.py` calls `rebuild_index()` |
| B's indexer asks A for popularity points | the end of `rebuild_index()` calls `compute_pagerank()` |
| B's search asks C for spelling | `search()` calls `spelling.suggest(query)` |
| C's yellow pen uses B's word cleaner | `utils/highlight.py` calls `tokenize()` |
| C's Start crawl button sends out A's robot | `routes/admin.py` calls `start_in_background()` |

## Questions the teacher may ask

**What do k1 and b do?** `K1` (1.5) sets how much repeating a word helps. `B` (0.75) sets how much long pages lose. Both are at the top of `ranking.py`.

**Why does IDF use a log?** Without it, a very rare word would get such huge points that no other word would matter. The log makes big numbers calmer.

**Why must the search text and the pages use the same `tokenize`?** The index stores `run`. If the search looked for `running`, it would find nothing.

**How does phrase search work?** For "new york", if `new` is in seat 7, then `york` must be in seat 8.

**How do I change the 80/20 mix?** Change `BM25_WEIGHT` in `.env` and restart the app. `1` means only BM25.

**How do I add a stop word?** Add it to `STOP_WORDS` in `text_processing.py`, then rebuild the index.

**Why can't I find a page I just crawled?** Crawling only saves the page. It gets into the word list at the end of the crawl, or when you click Re-index. A page that the runner gets is added straight away.

**Is the search good? How do you know?** `python scripts/report_card.py` asks it 20 questions and checks the first result. The answers are in `scripts/report_card.json`, and the search itself never reads that file. See [docs/TESTING.md](../docs/TESTING.md).

**What made it slow?** One question to the database read every saved page, also the ones we did not need. Now it asks only for the pages it found. See [docs/PERFORMANCE.md](../docs/PERFORMANCE.md).

**Can people search while the index is being rebuilt?** Yes. SQLite runs in **WAL** mode: new things are written in a second file first, so readers never wait. The swap at the end can hold up a search for about a second, because each search is also saved in the history.

**Why not use `eval` for the sums?** `eval` runs any Python code. Somebody could type code that deletes our files.

**What can't it do?** It only understands English, Urdu and numbers. `C++` and `C#` are two special words we taught it. It knows only the synonyms on our list. Brackets in a search are ignored.
