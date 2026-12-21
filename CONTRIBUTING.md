# How to join, work and publish

Follow this from top to bottom the first time. After that, you only need parts 3 and 4.

## 1. Become a contributor

1. Create a free account at [github.com](https://github.com/signup) if you don't have one.
2. Send your GitHub username to Moeez.
3. Moeez opens [the Collaborators page](https://github.com/Moeez911/Ai-Project/settings/access), clicks **Add people** and invites you.
4. Open the invitation email from GitHub and click **Accept invitation**. No email? Sign in and open [the invitation page](https://github.com/Moeez911/Ai-Project/invitations).

You can now save work to this repo. Your name appears in the Contributors list after your first work is merged.

## 2. Set up your computer (once)

1. Install [Git](https://git-scm.com/downloads) and [Python 3.11 or newer](https://www.python.org/downloads/). On Windows, tick **Add python.exe to PATH** in the Python installer.
2. Open a terminal and tell Git who you are. Use the email from your GitHub account, or your commits won't count as yours.

   ```
   git config --global user.name "Your Name"
   git config --global user.email "your GitHub email"
   ```

3. Download the project and start it. On Mac or Linux, see the two different commands in the [README](README.md#run-it-on-your-computer).

   ```
   git clone https://github.com/Moeez911/Ai-Project.git
   cd Ai-Project
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   python run.py
   ```

4. Open http://localhost:5000. If you see the starter page, you are ready. Press Ctrl+C in the terminal to stop it.

## 3. Work on your part

1. Open your guide: [Member A](member_a/README.md), [Member B](member_b/README.md) or [Member C](member_c/README.md).
2. Before a new part, get the team's latest work:

   ```
   git switch main
   git pull
   ```

3. Write your code in the files your guide lists. Change only your own files, or tell the team first.
4. Each time a small piece works, save it to GitHub:

   ```
   python save_work.py
   ```

   It asks what you changed. Write it clearly, like `Add robots.txt check to crawler`. The first time, it also asks for a branch name, such as `a/crawler`. A branch is your own copy, so you can't break anyone else's work. Git may open a browser window to sign in to GitHub.

Each member needs at least 8 commits from their own account, so save often.

## 4. Publish your part to the project

Saved work stays on your branch until a teammate merges it into `main`, the shared version.

1. Run `pytest` and check that it passes.
2. Run `python save_work.py` and open the link it prints.
3. Write what your part does and how to try it. Click **Create pull request**.
4. Wait for the test result on that page. A red cross means a test failed: fix it and run `python save_work.py` again. The pull request updates itself.
5. Member B reads it and clicks **Merge pull request**. Member C does this for B's work. Don't merge your own.
6. Start your next part from step 2 of part 3. Use a new branch name.

## If something goes wrong

| Problem | What to do |
| --- | --- |
| `Permission denied` or `403` when saving | Accept the invitation (part 1), and check that Git is signed in to the same GitHub account |
| The script says your work clashes with `main` | Follow the steps it prints. Your work is already safe on GitHub |
| `No module named flask` | Run `venv\Scripts\activate`, then try again |
| Your commits don't show your name | Set `user.email` to your GitHub email (part 2) |

Never upload `.env`, database files or `venv/`. Git already ignores them.
