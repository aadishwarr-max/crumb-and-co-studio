"""
All settings in one place (same idea as settings.py in the original
auto-Instagram-posting-bot). Secrets come only from environment variables or a
local .env file, never from the repo.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_dotenv():
    path = os.path.join(ROOT, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


_load_dotenv()

PAGE_NAME = "Unscroll"
TAGLINE = "Microdramas from before the feed"

# AI (optional: everything still works without a key)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_TEXT_MODEL = os.environ.get("GEMINI_TEXT_MODEL", "gemini-2.5-flash")
GEMINI_IMAGE_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
GEMINI_TTS_MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
GEMINI_VOICE = os.environ.get("GEMINI_VOICE", "Sulafat")  # Google lists it as "warm"
AI_IMAGES = os.environ.get("AI_IMAGES", "0") == "1"  # 1 = Gemini paints the scenes
NO_AI = False  # set by --no-ai

# Free local voice (Kokoro)
MODELS_DIR = os.path.join(ROOT, "models")
KOKORO_MODEL = os.path.join(MODELS_DIR, "kokoro-v1.0.int8.onnx")
KOKORO_VOICES = os.path.join(MODELS_DIR, "voices-v1.0.bin")
LOCAL_VOICE = os.environ.get("LOCAL_VOICE", "af_heart")

# Posting (Instagram is optional; the web page is always updated)
IG_USER_ID = os.environ.get("IG_USER_ID", "")
IG_ACCESS_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")  # where site/ is hosted, for Instagram
POST_INTERVAL_SECONDS = int(os.environ.get("POST_INTERVAL_SECONDS", "86400"))
POST_LIMIT = int(os.environ.get("POST_LIMIT", "1"))

# YouTube Shorts (optional): OAuth client + refresh token with the youtube.upload scope
YT_CLIENT_ID = os.environ.get("YT_CLIENT_ID", "")
YT_CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "")
YT_REFRESH_TOKEN = os.environ.get("YT_REFRESH_TOKEN", "")

# Every approved video is pushed to this one repo
GITHUB_REPO = os.environ.get("GITHUB_REPO", "aadishwarr-max/unscroll")

REVIEW_DIR = os.path.join(ROOT, "review")  # new videos wait here for your approval
PENDING_FILE = os.path.join(REVIEW_DIR, "pending.json")
SITE_DIR = os.path.join(ROOT, "site")
VIDEO_DIR = os.path.join(SITE_DIR, "videos")
FEED_FILE = os.path.join(SITE_DIR, "feed.json")
SEASON_FILE = os.path.join(ROOT, "season.json")  # remembers the last cliffhanger


def load_feed():
    try:
        return json.load(open(FEED_FILE, encoding="utf8"))
    except Exception:
        return {"page": PAGE_NAME, "tagline": TAGLINE, "episodes": []}


def save_feed(feed):
    json.dump(feed, open(FEED_FILE, "w", encoding="utf8"), indent=1, ensure_ascii=False)


def load_pending():
    try:
        return json.load(open(PENDING_FILE, encoding="utf8"))
    except Exception:
        return {"pending": [], "rejected": []}


def save_pending(p):
    os.makedirs(REVIEW_DIR, exist_ok=True)
    json.dump(p, open(PENDING_FILE, "w", encoding="utf8"), indent=1, ensure_ascii=False)


def made_ids():
    """Duplicate check, like filesCheck.txt in the original bot:
    posted, waiting for review, or rejected."""
    p = load_pending()
    return ({e["id"] for e in load_feed()["episodes"]}
            | {e["id"] for e in p["pending"]} | set(p["rejected"]))
