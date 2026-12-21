"""Save your work to GitHub with one command:  python save_work.py

It commits everything you changed to your own branch, adds the team's latest
work from main, and pushes the branch. It never pushes to main.
"""
import os
import re
import subprocess
import sys


def git(*args, check=True):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        sys.exit(f"\nStopped. Git said:\n{(result.stderr or result.stdout).strip()}")
    return result


def ask(question):
    answer = ""
    while not answer:
        answer = input(question).strip()
    return answer


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    for key, example in (("user.name", "Your Name"), ("user.email", "your GitHub email")):
        if not git("config", key, check=False).stdout.strip():
            sys.exit(f'Run this once, then try again:\n  git config --global {key} "{example}"')

    if git("ls-files", "--unmerged").stdout and git("grep", "-lE", "^(<<<<<<<|>>>>>>>) ", check=False).stdout:
        sys.exit("Some files still have conflict marks (<<<<<<< and >>>>>>>). Fix them, then try again.")

    branch = git("branch", "--show-current").stdout.strip()
    if not branch:
        sys.exit("You are not on a branch. Run: git switch main")
    if branch == "main":
        print("You are on main, so your work needs its own branch.")
        branch = ask("Branch name, for example a/crawler or b/bm25: ").replace(" ", "-")
        if branch == "main":
            sys.exit("Choose a name other than main.")
        git("switch", "-c", branch)

    if git("status", "--porcelain").stdout:
        print(git("status", "--short").stdout.rstrip())
        message = " ".join(sys.argv[1:]).strip() or ask("What did you change? ")
        git("add", "--all")
        git("commit", "-m", message)
        print("Saved on your computer.")
    else:
        print("No new changes. Checking that everything is on GitHub.")

    git("fetch", "origin")
    conflict = git("merge", "--no-edit", "origin/main", check=False).returncode != 0
    if conflict:
        git("merge", "--abort", check=False)

    git("push", "--set-upstream", "origin", branch)
    print(f"Saved on GitHub, in the branch {branch}.")

    if conflict:
        print(
            "\nYour work is safe, but it clashes with newer work in main."
            "\nRun: git merge origin/main"
            "\nIn each file it names, keep the right lines and delete the <<<<<<<, ======= and >>>>>>> marks."
            "\nThen run this script again."
        )
        return

    match = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", git("remote", "get-url", "origin").stdout.strip())
    if match:
        print("\nWhen this part is finished, open a pull request here:")
        print(f"https://github.com/{match[1]}/compare/main...{branch}?expand=1")


if __name__ == "__main__":
    main()
