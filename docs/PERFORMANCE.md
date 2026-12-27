# How fast is it?

All times are milliseconds on the cloud computer we tested on. Your laptop will give other numbers, but the difference between old and new should look the same. Measure it yourself:

```
python scripts/benchmark_search.py
python scripts/benchmark_search.py --database a-copy-of-search.db
```

## What was slow

To give points, the search needs the length, title and popularity of each page it found. The old question joined **every** saved page to the word list, and then threw most of them away. It is like reading the whole phone book to find three friends.

| | Old | New |
| --- | --- | --- |
| What SQLite does (`EXPLAIN QUERY PLAN`) | `SCAN pages`, then `SEARCH postings` for every page | `SEARCH pages USING INTEGER PRIMARY KEY` |
| This question, 3,000 made-up pages | 65.9 | 5.6 |
| This question, 1,622 real pages, 617 of them found | 69.5 | 3.5 |

Both questions found the same pages for every search we tried. The benchmark checks that each time.

## The whole search, old code against new code

The same database (1,782 real pages) and the 20 searches of the report card:

| | Old code | New code |
| --- | --- | --- |
| Average, search made before | 74.7 | 19.4 |
| First time, middle | 74.8 | 20.2 |
| First time, slowest | 111.7 | 85.9 |

The slowest are how-to questions, because we read whole pages to find the steps. With 3,000 made-up pages where the words are on nearly every page (2,230 pages found on average), the whole search takes 55 and the API 57.

## Other changes

- **An index on `pages.word_count`.** The average length of all pages is needed for BM25: 3.6 before, 0.09 after. Old databases get the index by themselves when the app starts.
- **Remembered stems.** The preview text cut the same words to their root again and again. Now it remembers them.
- **Tried and not kept:** a bigger index on `postings`. It saved less than 1 millisecond and makes the database bigger.

## When it gets big

The points are worked out in Python for every page found. That is fine for some thousands of pages. With hundreds of thousands, a search for a common word would be slow, and this part needs another design.
