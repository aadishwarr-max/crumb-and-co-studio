"""
Your approval step. Nothing goes public until you say yes.

    python approve.py            # shows each new video, asks y / n / s
    python approve.py --open     # also opens each video in your video player first
    python approve.py --yes      # approve everything waiting (used by GitHub after you click Approve)

y = move it to the page, commit and push to GitHub (GitHub then publishes it
    and posts it to Instagram and YouTube, if those keys are set)
n = reject it (deleted, and never made again)
s = skip for now
"""
import argparse
import os
import shutil
import subprocess
import sys

from unscroll import poster, settings


def git(*args):
    print("  $ git " + " ".join(args))
    return subprocess.run(["git", *args], cwd=settings.ROOT).returncode


def open_video(path):
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", path])
        elif os.name == "nt":
            os.startfile(path)  # noqa
        else:
            subprocess.run(["xdg-open", path])
    except Exception as e:
        print(f"  (could not open the player: {e})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="approve everything waiting")
    ap.add_argument("--open", action="store_true", help="open each video before asking")
    ap.add_argument("--no-push", action="store_true", help="commit but do not push")
    a = ap.parse_args()

    p = settings.load_pending()
    if not p["pending"]:
        print("Nothing waiting for review. Make one with: python make.py --skit")
        return
    approved = []
    for e in list(p["pending"]):
        mp4 = os.path.join(settings.REVIEW_DIR, e["id"] + ".mp4")
        print(f"\n{e['title']}  ({e['seconds']} s)\n  hook: {e['hook']}\n  file: {mp4}\n  caption: {e['caption']}")
        if a.yes:
            ans = "y"
        else:
            if a.open:
                open_video(mp4)
            ans = input("  Approve and publish? [y]es / [n]o / [s]kip: ").strip().lower()[:1]
        if ans == "y":
            os.makedirs(settings.VIDEO_DIR, exist_ok=True)
            for ext in (".mp4", ".jpg"):
                src = os.path.join(settings.REVIEW_DIR, e["id"] + ext)
                if os.path.exists(src):
                    shutil.move(src, os.path.join(settings.VIDEO_DIR, e["id"] + ext))
            poster.to_page(e)
            p["pending"].remove(e)
            approved.append(e)
        elif ans == "n":
            for ext in (".mp4", ".jpg"):
                f = os.path.join(settings.REVIEW_DIR, e["id"] + ext)
                if os.path.exists(f):
                    os.remove(f)
            p["pending"].remove(e)
            p["rejected"].append(e["id"])
            print("  rejected")
        else:
            print("  skipped, still waiting")
    settings.save_pending(p)

    if approved:
        # always push to the one Unscroll repo, whatever this folder was cloned from
        url = f"https://github.com/{settings.GITHUB_REPO}.git"
        if not os.environ.get("GITHUB_ACTIONS"):
            if git("remote", "set-url", "origin", url) != 0:
                git("remote", "add", "origin", url)
        git("add", "site", "review/pending.json")
        git("commit", "-m", "Approved: " + ", ".join(e["title"] for e in approved))
        if not a.no_push:
            if git("push", "-u", "origin", "HEAD") == 0:
                print("\nPushed to GitHub. GitHub Actions will publish the page and post it.")
            else:
                print("\nPush failed. Check your GitHub login, then run: git push")


if __name__ == "__main__":
    main()
