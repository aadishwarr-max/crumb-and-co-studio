"""
Unscroll: one command in, one short video out (it waits in review/ for your approval).

    python make.py                     # next episode: topic -> script -> voice -> visuals -> captions -> posted
    python make.py --topic "a cassette recorded off the radio"
    python make.py --count 3           # make several episodes in a row
    python make.py --loop              # keep posting on a timer (like the original bot)
    python make.py --film              # staged short film: characters move, camera moves, VFX
    python make.py --skit              # animated comedy skit (add a genre: spy, haunted, cricket, exam)
    python make.py --no-ai             # never call Gemini
    python make.py --post-last         # post the newest approved episode to Instagram + YouTube
"""
import argparse
import random
import time

from unscroll import generator, movie, poster, settings, skit


def one_skit(client, genre=None):
    sk = skit.next_skit(client, genre)                          # 01 topic + 02 script (comedy)
    print(f"\nComedy skit: {sk['title']} ({sk['genre']})")
    entry = skit.make_skit(sk, client)                          # 03 voices + music + sfx, 04 animation, 05 captions
    return to_review(entry)


def one_film(client):
    made = settings.made_ids()
    film = next((f for f in movie.FILMS if f["id"] not in made), None)
    if film is None:
        if client is None:
            raise SystemExit("All hand-made films are done. Add GEMINI_API_KEY so the AI writes the next one.")
        feed = settings.load_feed()["episodes"]
        film = movie.write_film(client, random.choice(["heist", "spy", "horror", "sports final", "war"]),
                                feed[-1]["cliff"] if feed else "This is the first film.")
    print(f"\nFilm: {film['title']}")
    return to_review(movie.make_film(film, client))           # shots, blocking, camera, VFX, film finish


def one(client, topic=None):
    story = generator.next_episode(client, topic)              # 01 topic + 02 script
    print(f"\nEpisode {story['episode']}: {story['title']}")
    entry = generator.make_video(story, client)                 # 03 voice, 04 visuals, 05 captions
    return to_review(entry)


def to_review(entry):
    """06 waits for you: nothing is pushed or posted until you approve it."""
    p = settings.load_pending()
    p["pending"] = [e for e in p["pending"] if e["id"] != entry["id"]] + [entry]
    settings.save_pending(p)
    print(f"  ready for review: review/{entry['id']}.mp4 ({entry['seconds']} s)")
    print("  watch it, then run: python approve.py")
    return entry


def main():
    ap = argparse.ArgumentParser(description="Unscroll: microdramas from before the feed")
    ap.add_argument("--topic", help="optional topic hint for the AI writer")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--loop", action="store_true", help="post every POST_INTERVAL_SECONDS")
    ap.add_argument("--no-ai", action="store_true")
    ap.add_argument("--skit", nargs="?", const="", metavar="GENRE",
                    help="make an animated comedy skit instead (spy, haunted, cricket, exam)")
    ap.add_argument("--film", action="store_true", help="make a staged short film with camera moves and VFX")
    ap.add_argument("--post-last", action="store_true", help="only send the newest episode to Instagram")
    a = ap.parse_args()
    if a.post_last:
        last = settings.load_feed()["episodes"][-1]
        for post in (poster.to_instagram, poster.to_youtube):
            try:
                post(last)
            except Exception as e:
                print(f"  {post.__name__} failed: {e}")
        return
    settings.NO_AI = a.no_ai
    settings.VIDEO_DIR = settings.REVIEW_DIR  # render into review/, approve.py moves it to site/
    client = generator.gemini_client()
    print(f"{settings.PAGE_NAME}: {'Gemini on' if client else 'no API key, using the hand-written season'}")

    posted = 0
    while True:
        for _ in range(a.count):
            if a.film:
                one_film(client)
            elif a.skit is not None:
                one_skit(client, a.skit or None)
            else:
                one(client, a.topic)
            posted += 1
        if not a.loop or posted >= settings.POST_LIMIT:
            break
        print(f"Next episode in {settings.POST_INTERVAL_SECONDS} s")
        time.sleep(settings.POST_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
