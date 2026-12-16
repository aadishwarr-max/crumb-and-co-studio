"""
Step 06: Posted.

Always: adds the episode to site/feed.json, so the Unscroll web page shows it.
Optional: publishes it as an Instagram Reel through the official Instagram
Graph API (replaces the old bot's Selenium clicking, which Instagram blocks).
Needs IG_USER_ID, IG_ACCESS_TOKEN and PUBLIC_BASE_URL (a public link to the
site folder, e.g. your GitHub Pages address).
"""
import json
import time
import urllib.parse
import urllib.request

from . import settings

GRAPH = "https://graph.facebook.com/v21.0"


def to_page(entry):
    feed = settings.load_feed()
    feed["episodes"] = [e for e in feed["episodes"] if e["id"] != entry["id"]] + [entry]
    feed["episodes"].sort(key=lambda e: e["episode"])
    settings.save_feed(feed)
    print(f"  posted to the page: site/feed.json now has {len(feed['episodes'])} episodes")


def _post(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST")
    return json.load(urllib.request.urlopen(req, timeout=60))


def _get(url, params):
    return json.load(urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=60))


def to_instagram(entry):
    if not (settings.IG_USER_ID and settings.IG_ACCESS_TOKEN and settings.PUBLIC_BASE_URL):
        print("  Instagram: skipped (IG_USER_ID, IG_ACCESS_TOKEN or PUBLIC_BASE_URL not set)")
        return None
    tok = settings.IG_ACCESS_TOKEN
    video_url = settings.PUBLIC_BASE_URL.rstrip("/") + "/" + entry["video"]
    box = _post(f"{GRAPH}/{settings.IG_USER_ID}/media",
                {"media_type": "REELS", "video_url": video_url, "caption": entry["caption"], "access_token": tok})
    for _ in range(30):  # Instagram processes the video first
        status = _get(f"{GRAPH}/{box['id']}", {"fields": "status_code", "access_token": tok})
        if status.get("status_code") == "FINISHED":
            break
        if status.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram could not process the video: {status}")
        time.sleep(10)
    res = _post(f"{GRAPH}/{settings.IG_USER_ID}/media_publish", {"creation_id": box["id"], "access_token": tok})
    print(f"  Instagram: published reel {res.get('id')}")
    return res.get("id")
