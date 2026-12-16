"""
Unscroll: one command in, one short video out.

    python make.py                     # next episode: topic -> script -> voice -> visuals -> captions -> posted
    python make.py --topic "a cassette recorded off the radio"
    python make.py --count 3           # make several episodes in a row
    python make.py --loop              # keep posting on a timer (like the original bot)
    python make.py --no-ai             # never call Gemini
    python make.py --post-last         # send the newest episode to Instagram (after the site is live)
"""
import argparse
import time

from unscroll import generator, poster, settings


def one(client, topic=None):
    story = generator.next_episode(client, topic)              # 01 topic + 02 script
    print(f"\nEpisode {story['episode']}: {story['title']}")
    entry = generator.make_video(story, client)                 # 03 voice, 04 visuals, 05 captions
    poster.to_page(entry)                                       # 06 posted (web page)
    try:
        entry["instagram_id"] = poster.to_instagram(entry)      # 06 posted (Instagram, optional)
    except Exception as e:
        print(f"  Instagram post failed: {e}")
    print(f"  done: site/{entry['video']} ({entry['seconds']} s, voice: {entry['voice']})")
    return entry


def main():
    ap = argparse.ArgumentParser(description="Unscroll: microdramas from before the feed")
    ap.add_argument("--topic", help="optional topic hint for the AI writer")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--loop", action="store_true", help="post every POST_INTERVAL_SECONDS")
    ap.add_argument("--no-ai", action="store_true")
    ap.add_argument("--post-last", action="store_true", help="only send the newest episode to Instagram")
    a = ap.parse_args()
    if a.post_last:
        poster.to_instagram(settings.load_feed()["episodes"][-1])
        return
    settings.NO_AI = a.no_ai
    client = generator.gemini_client()
    print(f"{settings.PAGE_NAME}: {'Gemini on' if client else 'no API key, using the hand-written season'}")

    posted = 0
    while True:
        for _ in range(a.count):
            one(client, a.topic)
            posted += 1
        if not a.loop or posted >= settings.POST_LIMIT:
            break
        print(f"Next episode in {settings.POST_INTERVAL_SECONDS} s")
        time.sleep(settings.POST_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
