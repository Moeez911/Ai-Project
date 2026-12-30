# What was wrong, and what we did

We checked every reported problem in the newest code of `main` first, before changing anything. "Still there?" is what we saw then.

| # | Problem | Still there? | Why it happened | Where | What we changed | Test |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | "How to make a door in Minecraft" showed pages about other things, with a card that looked like an answer | Yes | A page counted as an answer if it had enough of the words. Common words counted as much as rare ones | `search_service.search`, `quick_answer.py`, `learn_service.learn` | The question is split into what is **needed**, what only **helps** and which **kind** it is. A how-to card needs a line that says the action and the thing, with a step in it | `test_honest_answers.py` |
| 2 | "How to open a file in Windows" showed Python manuals | Yes | Nothing knew that a manual is about one subject | `search_service._score` | `topics.MANUALS`: a manual about something you did not name keeps 40% of its points. Microsoft Support was added | `test_a_python_manual_is_no_answer_about_windows` |
| 3 | "We found an answer" although there was none | Yes | `learn()` counted any page it had read as a success | `learn_service.learn`, `learn.js` | The page has a `state`: `answer`, `results` or `none`. With `none` it says so, and names the page that comes closest | `test_honest_answers.py` |
| 4 | `CR7` worked on All but not on Images | Yes | Only one of the three searches knew other names | `media_search.py` | One list, `aliases.py`, and one `understand()` for All, Images and Videos | `test_short_names` |
| 5 | Search was slow | Yes | One question joined every saved page to the word list, also pages that did not match | `search_service._score` | Only the pages that match are read, by their number. See [PERFORMANCE.md](PERFORMANCE.md) | `scripts/benchmark_search.py` |
| 6 | Pages of the practice bookshop came up | Yes, in older databases | Older crawls had read them | database | `scripts/clean_practice_pages.py` counts first, makes a copy, then deletes. The robot refuses these websites now | `test_the_cleanup` |
| 7 | Menus, "needs more sources" and adverts were in the text | Yes | The text of the whole page was taken, on one line | `crawler.parse_page` | `extract.py` finds the main part and keeps each paragraph and step on its own line | `test_extraction_and_cleanup.py` |
| 8 | Pages that only say "Redirecting..." were saved | Yes (found while adding the Git book) | The robot did not know this kind of page | `crawler._crawl` | It goes on to the real page | `test_a_page_that_only_sends_you_on_is_not_saved` |
| 9 | Enter opened a suggestion that nobody picked | Yes | The first suggestion was picked by itself | `palette.js` (gone) | `searchbox.js`: Enter searches for what you typed, unless you pick a line with the arrows | browser check |
| 10 | Pictures were found only by their own caption | Yes | The page around the picture was not used | `media_parser.py`, `media_search.py` | The alt text, the heading above and the page count too. The same picture in two sizes is shown once. Signatures and logos come later | `test_media.py` |
| 11 | One website filled the first page, and the same page came twice | Yes | No rule for it | `ranking.py` | At most two of the first ten from one website. The same address or the same text counts once | `test_ranking_and_pages.py` |
| 12 | Page 2 could repeat or skip results | Yes | Every page made a new list | `search_service.search` | Your list is kept for 30 minutes (`snapshots.py`) | `test_page_two_does_not_change...` |
| 13 | Related searches were words glued together | Yes | Loose words from the results were used | `related_service.py` (gone) | First only names of real pages. Since 30 December 2026 no searches are recommended at all | `test_account_and_suggestions.py` |
| 14 | "C++" was not a word | Yes | The word cleaner threw `+` and `#` away | `text_processing.py` | `C++` and `C#` are words | `test_c_plus_plus_is_a_word` |
| 15 | Side menu, Ctrl+K window and two search boxes | Yes | Grew over time | templates | One search box, one row with All, Images and Videos. Settings and History are in the account menu | `test_design.py` |
| 16 | History could not be turned off, and one line could not be deleted | Yes | Not built | `history_service.py` | Both are there, and each line says All, Images or Videos | `test_account_and_suggestions.py` |

## What we did not do

- **Learning from clicks.** The plan said: only if we can measure that it helps. Nobody uses the website enough yet to measure that, so it is not built.
- **The recipe for a Minecraft door.** No website that we may read has it. See [CRAWLING.md](CRAWLING.md).
