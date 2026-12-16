# Unscroll

**Microdramas from before the feed.** A social page that makes its own AI videos.

Each video is a 45-second episode about the same street, the same family and the same summer of 1998 in Bengaluru, before anyone had a smartphone. Every episode ends on a cliffhanger, so you come back tomorrow. Every episode also ends by asking you to put the phone down and look up.

It's an anti-doomscrolling page that uses the hooks of a binge format for something good.

**One command in, one short video out:**

```
python make.py
```

```
01 Topic  ->  02 Script  ->  03 Voice  ->  04 Visuals  ->  05 Captions  ->  06 Posted
```

---

## Who it's for and why they'd follow

- **Audience:** Indians aged 20 to 35 who grew up in the 90s and 2000s and now lose their evenings to Reels.
- **Name and look:** *unscroll*, with soft pastels, a serif typeface, slow motion and film grain. Every frame is in one style.
- **Reason to follow:** it's a story with a season. You'll want to know what happens next, and each episode is a small nudge to live a little more like that summer.

## Season 1: Summer of '98 (already made, in `site/videos/`)

| Ep | Title | Hook (first 2 seconds) | Cliffhanger |
|---|---|---|---|
| 1 | The Hallway Phone | "In 1998, our whole street shared one secret. Our phone." | A whispered voice: terrace, seven o'clock |
| 2 | Seven O'Clock | "At seven sharp, the whole street went dark." | A kite flying in the dark |
| 3 | The Night Kite | "Nobody flies a kite at night. Somebody was." | The letter's second page is for Paati |

From episode 4 on, Gemini writes each new episode, and it starts exactly where the last cliffhanger left off. The page remembers the season through `site/feed.json`.

---

## The storytelling: two formats, one beat sheet

Every episode uses both formats, and both are required.

**1. The vignette** (as filmmaker Adrian Yang describes it). A glimpse into someone's life: one conversation, one encounter or one moment. It cares more about character, emotion and observation than plot. Very little has to happen, but you leave understanding the people and their world.

**2. The microdrama.** Vertical, short episodes (the format usually runs 60 to 90 seconds; ours run about 45 so they finish before attention drops), a cliffhanger at the end of every episode, and a season built to binge on a phone.

**The beat sheet** (enforced in code: an AI script with the beats in the wrong order is rejected):

| Beat | Time | What it does | Where it comes from |
|---|---|---|---|
| hook | 0–2 s | One line that opens a question, spoken on the first frame | The 2-second hook rule from the brief |
| world | ~10 s | Who, where, when, and one specific object | R.K. Narayan's *Malgudi Days*: ordinary life told plainly |
| want | ~10 s | What the child wants right now: small and real | Classic character want |
| pillow | ~4 s | An empty, quiet frame with no words | Ozu's "pillow shots", Miyazaki's "ma" (the pause) |
| turn | ~10 s | The tiny moment something changes | Matthew Dicks, *Storyworthy*: the "5-second moment" |
| payoff | ~10 s | The warm landing | Kahneman's peak-end rule: we remember the peak and the end |
| cliff | ~8 s | A new open question | Zeigarnik effect: unfinished things stick in memory |
| nudge | ~6 s | "Episode 4 tomorrow" plus look up from your phone | Call to action |

**Tone rules:** funny-warm, curious, never sad, never preachy. Nobody dies and there are no villains. The captions say the season is fiction.

## The feel-good design (brain chemistry, kept honest)

- **Oxytocin (warmth, belonging):** family, neighbours, shared rituals such as the terrace, the one phone on the street, a kite.
- **Dopamine (wanting, anticipation):** an open question in the hook, a small reveal at the turn, and a cliffhanger. This is the gentle anticipation side, not the slot machine: there are no like counts and no infinite feed.
- **Calm:** the music swells and fades every 10 seconds, which is 6 breaths a minute, a commonly used slow-breathing pace. The page ends with a breathing circle at the same pace.
- **Attention:**
  - The hook is spoken on frame one.
  - The picture changes about every 6–8 seconds.
  - Captions appear word by word in time with the voice, so the video works on mute.
  - Lines are short.

## How it scores against the brief

| Criterion | What we built |
|---|---|
| Niche and page identity (15) | A specific audience, the name *unscroll*, one pastel look, and a season to follow |
| Story structure (20) | Hook in the first 2 seconds, one idea per episode, a cliffhanger payoff, and a "look up" call to action, enforced by the beat sheet |
| Visual craft (25) | 9:16 at 720×1280, slow push-in and drift on every scene, crossfades, floating dust, rain and fireflies, film grain, readable captions on a pale band, one style throughout |
| Voice and audio (15) | A natural narrator voice (Gemini TTS, or the free Kokoro voice offline), generated music and ambience under the voice that dips when she speaks |
| Automation (25) | One command (`python make.py`), a daily GitHub Actions schedule, this README, secrets only in `.env` or GitHub Secrets, and it runs without any key |

---

## Run it

```bash
git clone https://github.com/aadishwarr-max/unscroll.git
cd unscroll
pip install -r requirements.txt        # also needs ffmpeg and cairo installed
python scripts/get_voice.py            # one-time: downloads the free voice (about 120 MB)
cp .env.example .env                   # add your GEMINI_API_KEY (optional)
python make.py                         # makes and posts the next episode
```

Other options:

```bash
python make.py --topic "a cassette recorded off the radio"   # steer the AI writer
python make.py --count 3                                     # several episodes in a row
python make.py --loop                                        # post on a timer, like the original bot
python make.py --no-ai                                       # never call Gemini
python make.py --post-last                                   # send the newest episode to Instagram
```

See the page: `python -m http.server -d site 8000`, then open http://localhost:8000.

**Without a key**, it posts the hand-written Season 1 episodes using the free voice and the built-in pastel painter.

**With `GEMINI_API_KEY`**, Gemini writes each new episode from the last cliffhanger (`gemini-2.5-flash`) and voices it (`gemini-2.5-flash-preview-tts`, voice "Sulafat"). With `AI_IMAGES=1`, it also paints each scene (`gemini-2.5-flash-image`). If any AI step fails, the pipeline falls back to the local voice or painter, so a run still produces a video.

## On a schedule

`.github/workflows/daily-episode.yml` runs every day at 7 pm IST, or whenever you click **Run workflow**. Each run:

1. Makes the next episode.
2. Commits it to `site/`.
3. Publishes the page on GitHub Pages.
4. Posts the episode as an Instagram Reel, if the Instagram secrets are set.

To set it up:

1. Add `GEMINI_API_KEY` under Settings → Secrets and variables → Actions. Add `IG_USER_ID` and `IG_ACCESS_TOKEN` too if you want Instagram posting.
2. Turn on Pages under Settings → Pages → Source: GitHub Actions.

## Files

| Path | What it does |
|---|---|
| `make.py` | The one command. Runs all six steps |
| `unscroll/stories.py` | The season bible, the beat sheet, the AI prompt, and the hand-written episodes 1–3 |
| `unscroll/generator.py` | Steps 01–05: picks the episode, gets the script, voice and pictures, draws captions, renders the MP4 |
| `unscroll/voice.py` | Gemini TTS, with Kokoro (free, local) as a fallback |
| `unscroll/visuals.py` | Pastel scene painter (10 scenes: phone, candle, kite, letter, terrace, rain window, train window, tea, paper boat, hills) plus Gemini images |
| `unscroll/sound.py` | Music and ambience generated from scratch: pad, rain, crickets, train, birds, chimes |
| `unscroll/poster.py` | Step 06: updates the page feed, and publishes Instagram Reels through the official Graph API |
| `site/` | The Unscroll page: a short feed that ends on purpose, with a breathing circle |
| `legacy/` | The original auto-Instagram-posting-bot code, kept for reference |

## Built on top of auto-Instagram-posting-bot

This repo is a continuation of [HenryAlbu/auto-Instagram-posting-bot](https://github.com/HenryAlbu/auto-Instagram-posting-bot), and its git history is kept.

**What we kept:**
- The pipeline shape: content source → queue → duplicate check → poster on a timer with a post limit
- One `settings.py` for all options
- The `--loop` timer

**What we replaced:**
- **Content source.** The old bot reposted 9gag and other people's Instagram posts, so the content wasn't theirs. The new source is our own AI-made videos.
- **Posting.** The old bot used Selenium and AutoIt to click through Instagram. That only ran on Windows, it broke whenever Instagram changed its UI, and that kind of automation risks account bans. Posting now goes through the official Instagram Graph API plus our own web page.
- **Media type.** The old bot posted images only. The new one makes video.

The original code is in `legacy/`, and the GPL-3.0 licence carries over.

## Honest limits

- The built-in painter draws simple illustrated scenes, not people. Set `AI_IMAGES=1` for richer Gemini pictures.
- The free Kokoro voice is an American-English narrator. Gemini TTS sounds closer to the intended tone.
- Instagram posting needs a professional (Business or Creator) Instagram account linked to a Meta app, and a public URL for the video.
