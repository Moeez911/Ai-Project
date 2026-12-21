# Mini Search Engine

A web crawler and search engine built with Flask and SQLite.
This is the starter version: the app runs, and each part is still to be built.

**Joining the team?** Follow [CONTRIBUTING.md](CONTRIBUTING.md). It covers joining, working and publishing.
The full plan is in [TEAM_GUIDE.md](TEAM_GUIDE.md).

## Run it on your computer

You need [Git](https://git-scm.com/downloads) and [Python 3.11 or newer](https://www.python.org/downloads/).

```
git clone https://github.com/Moeez911/Ai-Project.git
cd Ai-Project
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python run.py
```

On Mac or Linux, use `source venv/bin/activate` and `cp .env.example .env`.

Open http://localhost:5000. You should see the starter page.

## Who builds what

| Member | Part | Guide |
| --- | --- | --- |
| A | Database, crawler, PageRank, stats | [member_a](member_a/README.md) |
| B | Text processing, index, ranking, connecting all parts | [member_b](member_b/README.md) |
| C | Login, pages, API, spelling | [member_c](member_c/README.md) |

All code goes in `app/`. The member folders hold each person's guide and notes.

## Run the tests

```
pytest
```

## Never upload

`.env`, database files and `venv/`. Git already ignores them.
