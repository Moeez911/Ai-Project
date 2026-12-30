# Is it good, and does it work?

## The report card

```
python scripts/report_card.py --save before.json
(change something)
python scripts/report_card.py --compare before.json
```

It asks 20 questions. For each one it checks if the first result is right, how many of the first five are about it, if the answer card is right, and how long it took.

| | Right first result | First five are about it | Cards fine | Average time |
| --- | --- | --- | --- | --- |
| Old code, old pages | 3 of 20 | 8 of 83 (10%) | 15 of 20 | 81 ms |
| Old code, new pages | 9 of 20 | 63 of 89 (71%) | 15 of 20 | 75 ms |
| **New code, new pages** | **17 of 20** | **52 of 64 (81%)** | **20 of 20** | **19 ms** |

So about half of the improvement comes from the new pages and half from the new code.

**The three that are not right** are the three about Minecraft doors. We have no page with the recipe, and we may not read the one that has it, see [CRAWLING.md](CRAWLING.md). The search shows the page about planks and does not pretend to have an answer.

**Be careful with this number.** We looked at these 20 searches while we improved the code, so they flatter us. That is why we also asked 20 other questions, such as "git rebase" and "things to do in istanbul": the old code had 15 right and the new code 17, on the same pages. After the first try we fixed three mistakes that those questions showed, so they are not completely fair either. The new code was wrong on "python list methods", "git rebase" (that page is not in our index) and "javascript events".

### Add or change a question

Open `scripts/report_card.json`, copy a block and change it. The search never reads this file.

| Field | Meaning |
| --- | --- |
| `query` | What somebody types |
| `expected` | The right answer in words, for people |
| `good` | Parts of the address of pages that are a right first result (regular expressions) |
| `related` | The same for pages that are fine in the first five |
| `answer` | `true`: there must be a card. `false`: there must be none. `null`: both are fine |
| `gap` | Only if needed: why we can't answer this yet. It still counts as wrong |

The right pages depend on what you crawled. If your crawl did not reach a page, the question is wrong, although the search did its best.

## The tests

```
pytest
```

On 27 December 2026 all 395 tests passed, none failed and none were skipped. They need no internet.

| What | Where |
| --- | --- |
| Understanding questions, cards, how-to steps, no answer | `test_honest_answers.py`, `test_better_search.py` |
| Points, two from one website, doubles, page 2, previews | `test_ranking_and_pages.py`, `test_search.py` |
| Real text, redirect pages, cleaning the practice shop | `test_extraction_and_cleanup.py`, `test_crawler.py` |
| Images and videos | `test_media.py` |
| Earlier searches in the box, history, settings, home page, shortcuts | `test_account_and_suggestions.py` |
| Old databases, private addresses, login, admin | `test_upgrade.py`, `test_site_requests.py`, `test_auth.py`, `test_web_pages.py` |

We also opened the website in a real browser (Chromium): Enter searches what you typed, Esc closes the list, the arrows pick one and Enter opens it, Back brings you to your last search, and light, dark and phone size look right.

## What does not work yet

- No steps for making a Minecraft door.
- We know only the short names, synonyms and manuals on our own lists.
- Pages that are drawn by JavaScript look empty to the robot.
- How-to answers are found by rules. A guide that is written in an unusual way is missed.
- Not tried on Windows, and not with a full crawl of 3,500 pages.
