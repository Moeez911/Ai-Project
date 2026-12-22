# Member B: Text processing, index and ranking

This folder is yours. It holds your guide, and you can keep notes and viva practice here.

**Your code goes in `app/`, not in this folder.** The website only runs code from there, and the project brief gives marks for separate routes, services, models and utilities folders.

**The code is written.** [HOW_IT_WORKS.md](HOW_IT_WORKS.md) explains every file in simple words.

## Your files

- [`app/services/text_processing.py`](../app/services/text_processing.py)
- [`app/services/indexer.py`](../app/services/indexer.py)
- `app/services/ranking.py`
- `app/services/query_parser.py`
- [`app/services/search_service.py`](../app/services/search_service.py)
- [`tests/`](../tests/): `test_text_processing.py`, `test_indexer.py`, `test_search.py`

## Start here

1. Join and set up: [CONTRIBUTING.md](../CONTRIBUTING.md).
2. Read the [function list and database tables](../TEAM_GUIDE.md#shared-setup-days-1-to-2-all-three-together) that all three members share.
3. Build the first item below. When it works, run `python save_work.py` and name your branch `b/tokenizer`.

## Your guide

B owns the challenge component, the part that carries the most marks: turning page text into an inverted index and ranking results with BM25 written by hand. No search libraries (no Whoosh, Elasticsearch, `rank_bm25` or scikit-learn TF-IDF). B writes 6 of the tests and is also the integration lead, connecting everyone’s work into the final app (see the [team guide](../TEAM_GUIDE.md#integration-lead-member-b-connects-everything)).

### What B builds

1. **Text processing** (`services/text_processing.py`)
2. **Indexer** (`services/indexer.py`) and the re-index job
3. **BM25 ranking** combined with PageRank (`services/ranking.py`)
4. **Query parser** for phrases and AND/OR (`services/query_parser.py`)
5. **`search_service.search()`**, which ties all of the above together, calls C’s `spelling.suggest()` and returns the agreed format
6. **Integration**: connecting A’s and C’s work, merging pull requests and running the full-flow check

### How to build text processing

`tokenize(text)` runs these steps in order, and the indexer and the query must use the exact same function, or queries won’t match the index:

1. Lowercase the text.
2. Split into words with `re.findall(r"[a-z0-9]+", text)`, which also removes punctuation.
3. Drop stop words (NLTK’s English list, about 180 words, stored in a Python set) and words shorter than 2 characters.
4. Stem with `nltk.stem.PorterStemmer` (so “running” and “runs” both become “run”).

Also write `tokenize_with_positions(text)`, which returns `(token, position)` pairs. Phrase search needs positions.

### How to build the inverted index

1. For each page, tokenize the content (and the title, which you can count twice to give titles a small boost).
2. Count term frequencies with `collections.Counter`, and keep each term’s positions.
3. Build everything in Python dicts first, then write to the database in bulk (`session.bulk_insert_mappings`) and commit once. Inserting row by row at 2,000 pages is very slow.
4. Save `terms.doc_freq` (how many pages contain the term), `postings.term_freq` and `postings.positions`, and `pages.word_count` (needed for BM25).
5. `rebuild_index()` deletes old postings and terms, rebuilds, calls A’s `compute_pagerank()`, logs the time taken and returns the counts.

### How to rank with BM25

```math
\text{score}(D,Q) = \sum_{t \in Q} \text{IDF}(t) \cdot \frac{f(t,D) \cdot (k_1 + 1)}{f(t,D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}
```

```math
\text{IDF}(t) = \ln\left(\frac{N - n(t) + 0.5}{n(t) + 0.5} + 1\right)
```

`f(t,D)` = term_freq, `|D|` = word_count, `avgdl` = average word_count over all pages, `N` = number of pages, `n(t)` = doc_freq. Use k1 = 1.5 and b = 0.75. Only score pages that appear in the postings of at least one query term (never loop over all 2,000 pages).

To blend in PageRank, scale both scores to 0 to 1 over the candidate pages (min-max), then `final = 0.8 × bm25 + 0.2 × pagerank`. Put the 0.8 weight in config, so you can change it live in the viva.

### How to build query features

- **Parsing**: split the query into groups on the word `OR` (uppercase). Inside each group, terms are joined by AND, which is also the default with no operator. Text in double quotes is a phrase. So `"machine learning" python OR java` means (phrase AND python) OR java. No brackets needed.
- **AND** = intersect the sets of page ids from each term’s postings. **OR** = union of the groups.
- **Phrase**: first AND the phrase’s terms, then keep a page only if there is a position p where term 1 is at p, term 2 at p+1, and so on.
- **Spelling**: built by C. When a query has no results or unknown terms, `search()` calls `spelling.suggest(terms)` and puts the answer in `suggestion`.

### B’s tests (6)

- [ ] `tokenize` lowercases, removes punctuation and stop words
- [ ] `tokenize` stems “running” and “runs” to the same token
- [ ] Indexer gives correct term_freq and doc_freq for 3 tiny hand-made pages
- [ ] BM25 ranks a page with more matches above a page with fewer
- [ ] AND returns only pages containing both terms; OR returns pages containing either
- [ ] Phrase search matches “new york” but not a page with “york new”

Run these on an in-memory SQLite database (`sqlite:///:memory:`) with fixtures, never the real crawl.

### What B must be able to explain in the viva

What k1 and b do, why IDF uses a log, why stemming must match between index and query, how phrase search uses positions, how to change the BM25/PageRank weight, and how every part of the app connects, since B is the integration lead.
