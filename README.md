# Mini Search Engine

A web crawler and search engine built with Flask and SQLite.
This is the starter version: the app runs, and each part is still to be built.

## Set up (once per person)

1. Accept the GitHub invitation in your email.
2. Install [Git](https://git-scm.com/downloads) and [Python 3.11 or newer](https://www.python.org/downloads/).
3. Tell Git who you are. Use your GitHub email, so your commits count as yours.

   ```
   git config --global user.name "Your Name"
   git config --global user.email "your GitHub email"
   ```

4. Download the project and install what it needs.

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

5. Open http://localhost:5000. You should see the starter page.

## Save your work

```
python save_work.py
```

It asks what you changed, then saves it to your own branch on GitHub.
The first time, it also asks for a branch name, such as `a/crawler`.
Git may open a browser window to sign in to GitHub.

Run it each time a small piece works, not once at the end.

## Add your finished part to the project

1. Run `python save_work.py` and open the link it prints.
2. Click **Create pull request**. The tests run by themselves.
3. A teammate reads it and clicks **Merge pull request**. Don't merge your own.
4. Get the updated project before you start the next part:

   ```
   git switch main
   git pull
   ```

## Who builds what

| Member | Part | Files in `app/` |
| --- | --- | --- |
| A | Database, crawler, PageRank, stats | `models/`, `services/crawler.py`, `services/pagerank.py`, `services/stats_service.py` |
| B | Text processing, index, ranking, connecting all parts | `services/text_processing.py`, `services/indexer.py`, `services/search_service.py` |
| C | Login, pages, API, spelling | `routes/`, `templates/`, `utils/`, `services/spelling.py` |

Files in `services/` list the functions the other members depend on.
Keep their names and arguments the same.

## Run the tests

```
pytest
```

## Never upload

`.env`, database files and `venv/`. Git already ignores them.
