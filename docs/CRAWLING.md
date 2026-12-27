# What the robot reads

The list is in `app/services/crawl_plan.py`. The robot only reads websites on that list, and those an admin said yes to. It stays in the folder of each start address.

It is polite: it reads `robots.txt` before every website, waits at least 1 second between two pages of the same website (more if `robots.txt` asks), and takes no more than `SITE_LIMITS` pages from one website.

## The how-to websites we added (checked on 27 December 2026)

| Website | For | Most pages | robots.txt | Rules |
| --- | --- | --- | --- | --- |
| `support.microsoft.com` | Windows: open files, default apps, file extensions | 10 (it gives 3) | Allows these pages | Microsoft's terms allow personal, non-commercial use and use in class. They do not name crawling. We save text for search, show a short part with a link, and copy no pictures. Ask Microsoft before you use this for more than a school project |
| `git-scm.com` | The free book Pro Git | 10 | Has none, so nothing is forbidden | The book is CC BY-NC-SA 3.0: free to share if you name it and earn no money |
| `en.wikibooks.org` | Books about Minecraft and C++ | 35 | Says "Friendly, low-speed bots are welcome viewing article pages" | CC BY-SA: free to copy if you name it |

We also added 40 pages of `en.wikipedia.org` about computer science, and more pages of the Python and MDN manuals we already read.

## A website we may not read

**`minecraft.wiki`** has the best page about doors. But the terms of its owner (Weird Gloop) say that nobody may use the site "in an automated fashion without prior consent". So the robot does not read it. The big gaming websites have guides too, but none of the ones we found clearly allows robots.

Wikibooks has no page about making a door. The best it says is that planks are used for doors. So for "how to make a door in Minecraft" our search shows that page first, and says that it has no guide.

To fix this gap: ask Weird Gloop for permission. If they say yes, put the address of the page in `HOW_TO_PAGES`, a small number in `SITE_LIMITS` and `"minecraft.wiki/": "minecraft"` in `MANUALS` in `topics.py`.

## Add a website

1. Read its `robots.txt` and its terms. If you are not sure, ask or leave it out.
2. Put the start address in `HOW_TO_PAGES` and a small limit in `SITE_LIMITS`.
3. If the website is a manual about one thing, add it to `MANUALS` in `topics.py`.
4. Run `python scripts/crawl.py`, then `python scripts/report_card.py`.

## Our last full crawl

27 December 2026, from an empty database, with a limit of 1,700 pages (the normal limit is 3,500):

| | |
| --- | --- |
| Pages saved | 1,700, and 82 famous websites from the address book, which are not crawled |
| Addresses seen | 77,117 |
| Skipped, because the same page was saved already | 39 |
| Skipped, not English or Urdu | 5 |
| Skipped, sent us to a place outside the list | 2 |
| Microsoft Support, Git book, Wikibooks | 3, 10 and 35 pages |
| Words in the index | 127,099 |
| Pictures and videos | 14,340 |

Most pages came from copies we had downloaded about an hour earlier, so that we did not ask the websites twice. That is why it took only 8 minutes, and why this run cannot count the pages that were forbidden or broken. Your own crawl counts them, and the admin page shows them.

**No doubles.** We crawled the how-to websites twice. The first time gave 48 new pages. The second time gave 48 updated and 0 new, and every address is in the database once.
