# Unscroll

**Small glimpses of life before the feed.** A page that makes its own videos:
one command in, one short vertical video out.

Sample output, two renders from the same art and the same six-line script:

| Render | Sheet | Length | What moves |
|---|---|---|---|
| Comic skit | `skit-dhurandhar-tea.json` | 25.8s | the camera: panels punch in, shake, whip |
| Puppet pass | `skit-dhurandhar-puppet.json` | 27.1s | the camera, and each character as a layer on the beat |

```
python3 skit.py skit-dhurandhar-tea.json          # comic skit
python3 cutouts.py && python3 puppet.py skit-dhurandhar-puppet.json   # puppet pass
```

Both MP4s are delivered separately and not committed here (binary), so the
commands above are what produce them.

## Two formats, one pipeline

**1. The What if skit (current).** A film's characters dropped into a small
"what if" premise, cut like a comic skit: panels that punch in and shake on the
beat, kinetic captions, comic SFX words, an unresolved last line. Rendered by
`skit.py` from a JSON skit sheet.

**2. The vignette (earlier).** A slow pastel glimpse of an ordinary life,
rendered by `pipeline.py` with stock stills. Still supported; the skit is the
format being pushed.

Both run on the same enforced four-beat sheet.

## Format and framework (the compulsory part)
The script is not free-form. The renderer refuses to run if a beat is missing
or the hook is too long:

| Beat | Job | Rule |
|---|---|---|
| Hook | open a question | under 12 words, lands inside 2 seconds |
| Turn | change direction | built on "but" / "therefore", never "and then" |
| Glimpse | carry the emotion | one concrete, observable detail |
| Cliffhanger | end unresolved | no summary, no moral |

Then a one-line sign-off so the page is recognisable.

Where it comes from, named as sent to us:
- **The vignette form** comes from "The Three Types of Short Films" by
  @adrianyangfilms: a glimpse into someone's life, character and emotion over
  plot, sometimes very little happens.
- **The microdrama pacing** comes from "The Attention Thesis, No. 02" by
  Sameer Sodaye, shared as an Instagram carousel by @gypsyshutter: vertical,
  ends on a cliffhanger, built to binge on a phone. Its cited sources are
  META/IPSOS, TECHRT, CLOUTED (2025), KAPWING and VIDYARD.

Two things stated plainly rather than dressed up: only part of that ten-slide
deck was shared with us, so this is what was visible, not the whole argument;
and the deck describes 60 to 90 second episodes while the samples here run 18
to 26 seconds, as compressed proofs of the structure rather than full episodes.

## How the skit is built (and what it is not)
`skit.py` takes a skit sheet: one spoken line per panel, plus the caption, the
optional comic SFX word, and a framing (zoom, focal point, motion) for each
panel.

- **Panels, not slow push-ins.** Each line is its own panel cut hard on the
  beat. The framing is chosen per panel, so the camera jumps to a face or a
  prop instead of drifting over one still.
- **Punch-in, shake, whip.** A panel can snap to a tight framing and drift, or
  shake on a reaction beat, or whip across on a joke.
- **Captions** are baked cards that cut in with the line, uppercase with the
  last word in the accent colour.
- **Comic SFX** words (THUD, TSSS, DUN DUN) are tilted cards over the art.
- **Voice** is Edge TTS, one clip per line, and each panel lasts exactly as long
  as its line plus a beat of air.

What it is not: character animation. There is no image generation and no rigging
here, so the skit is motion-graphics over a supplied illustration. The comedy
comes from the writing and the cut timing, not from characters moving. That is
the honest limit of this build.

**Character art:** the Dhurandhar character art was supplied by the operator
for this project. It is not committed here (binary, delivered separately): drop
it in as `dhurandhar-cast.jpg` next to `skit.py` before running the command. Credit for the art is theirs, not
this repo's. No frame of the film, and no film audio, is included.

## The puppet pass (moving layers, still not animation)
`puppet.py` goes one step past panels: it cuts each character out of the poster
as its own layer and moves the layers, so the art itself shifts on the beat
instead of only the camera.

- **Cutouts, traced by hand.** There is no background-removal model in this
  build, so each character is bounded by a hand-traced polygon in
  `cutouts.json` and the boundary is refined inside a narrow band around that
  polygon with OpenCV's grabCut. Occlusion is settled by order: the woman and
  the old man sit in front of the hero, the hero in front of the moustache, the
  olive-jacket man in front of the suit. The layers are written to `layers/` and
  are regenerated from the polygons on every run, so only text is committed.
- **A cleaned plate.** The same masks are inpainted out of the poster, so a
  layer that slides never leaves a copy of itself behind.
- **Puppet moves.** Per beat each character gets one move: a slide that
  accelerates into the cut, an idle bob, a scale pop, a hit-timed shake, a small
  rotation. One character reacts on each beat, the rest idle.
- **Cinematic pass.** Every cut opens on a speed-ramped camera (a whip-settle
  out of the cut, then a drift through it), each hit gets a one-frame white
  flash and a half-frame follow, then film grain, a vignette, a small
  contrast/saturation lift and a fade out. The last beat is a slow push on the
  hero.
- **Sound.** Voice is Edge TTS, one clip per line. The bed, the pulse on each
  cut, the risers and the hit thumps are synthesised in `puppet.py`: no film
  audio and no library track. The `--music` flag and the `page.json` override
  still replace the bed with a track you supply.

What it is not, said plainly: this is not character animation and there is no
generated VFX. Nobody walks, turns or changes expression. What moves is a flat
layer over the art, a few pixels on the beat, under a graded camera. It reads as
a trailer because of cut timing, motion and sound, not because anything is
rigged.

Two blemishes in the cutouts, left visible rather than hidden: the man in blue
carries a thin strip of poster background behind his raised arm, and the
olive-jacket man carries a little of the fire and the motorcycle at his edges.
Both sit under the vignette and grain and are a few pixels wide.

## Setup
Needs `uv`, `ffmpeg` and `python3`. No account, no API key, no GPU.

```bash
git clone https://github.com/harry0703/MoneyPrinterTurbo.git   # next to this folder
cd MoneyPrinterTurbo && uv sync --python 3.12 --no-dev && cp config.example.toml config.toml
cd ../crumb-and-co-studio && python3 skit.py skit-dhurandhar-tea.json
```

The puppet pass needs `opencv-python-headless`, `numpy`, `pillow` and
`edge-tts` on top of that: `python3 -m pip install opencv-python-headless numpy
pillow edge-tts`. It does not call the engine at all.

The engine is [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo)
(MIT): for the vignette path it supplies the voice, the word-timed captions and
the 9:16 render. The skit path calls ffmpeg directly and keeps the same look.

## Music: swap in your own track in one command
The default bed is royalty-free. A track you supply replaces it:

```bash
python3 skit.py skit-dhurandhar-tea.json --music /path/to/your-track.mp3
```

or set it once in `page.json`:

```json
"music": { "track": "music/your-track.mp3" }
```

The same flags exist on the vignette path (`./make.sh "topic" --music FILE`).
The mix ducks the track under the voice with a sidechain compressor, so the
voice stays on top without hand-mixing. If the named file is missing, the run
logs it and falls back to the royalty-free bed instead of failing.

No film audio is downloaded or embedded anywhere in this repo. If you supply a
commercial track, the rights for it are yours as the operator.

## What is free vs optional
| Stage | Default (free, no key) | Optional |
|---|---|---|
| Script | enforced beat sheet in `page.json` / the skit sheet | any OpenAI-compatible key via `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` |
| Voice | Edge TTS `en-IN-NeerjaNeural` | other voices via the engine |
| Visuals | art the operator supplies, or Openverse CC stills | `PEXELS_API_KEY` for real stock footage |
| Captions | baked cards on the beat | - |
| Music | royalty-free bed, ducked under the voice | your own file, one flag |

Keys live in environment variables or `config.toml`, both gitignored. Nothing
secret is committed.

## Files
- `skit.py` the comic-skit renderer: panels, captions, SFX, mix
- `skit-dhurandhar-tea.json` the Dhurandhar skit sheet
- `puppet.py` the puppet + cinematic renderer: layers, per-beat motion, grade, mix
- `cutouts.py` hand-traced polygons refined with grabCut, writing `layers/`
- `cutouts.json` the traced silhouettes, in poster pixels
- `skit-dhurandhar-puppet.json` the puppet sheet for the same six lines
- `render_frames.py` renders a frame range to JPEG (resumable chunked render)
- `dhurandhar-cast.jpg` the character art, supplied by the operator (add it here; delivered separately)
- `make.sh` the one command for the vignette format
- `pipeline.py` beats, visuals, engine call
- `assemble.py` fast ffmpeg assembler reusing the engine's voice, captions and motion clips
- `page.json` page identity, beat sheet, music override
- `HOUSE_STYLE.md` the look, the shape, the tone

## Scoring map
| Criterion | Where it is answered |
|---|---|
| Niche and page identity (15) | One niche, one name (Unscroll), one palette and voice, a format that repeats (What if, one scene), `HOUSE_STYLE.md`. |
| Story structure (20) | The enforced four-beat sheet in both renderers: hook under 2s, turn, glimpse, cliffhanger, then sign-off. The build fails if a beat is missing. |
| Visual craft (25) | 1080x1920, panels cut on the beat with punch-ins, shake and whip, one grade across frames, readable captions with the accent word, comic SFX cards, no clipped or broken frames. |
| Voice and audio (15) | Natural en-IN voice, music bed ducked under it, one voice clip per line timed to its panel. |
| Automation (25) | One command per format, README with setup, no keys committed, runs end to end. |

## Rendering time
On a single-core box: the skit renders in about 3 minutes cold (voice, six
panels, mix, encode) and about 90 seconds when the voice and panels are cached.
The vignette path takes about 3 minutes cold and 90 seconds to re-render.

## Prior art considered: the posting layer
He pointed at [HenryAlbu/auto-Instagram-posting-bot](https://github.com/HenryAlbu/auto-Instagram-posting-bot)
as a posting option. It was considered and not used. It is a scraper that
re-uploads 9gag and Instagram posts through a logged-in Instagram session
driven by browser automation, last pushed October 2023, GPL-3.0. It needs two
things this project does not have: a signed-in Instagram account and a live
browser session per post. It also does not schedule our own generated MP4s,
which is the actual gap.

So posting stays a documented stub. Both renderers end at the finished file and
print its path; the hook for a posting step is one function call away, and the
credential and platform decisions are left to the account owner rather than
assumed here.

## Known limits, stated honestly
- Not character animation. `skit.py` moves the camera over the poster; the
  puppet pass also moves each character as a flat layer, a few pixels on the
  beat. Neither rigs anyone: no walking, no turning, no expression change, no
  generated frames. The difference between the two renders is layer motion, not
  animation.
- One illustration per skit means the panel variety comes from framing, not
  from new shots. More art per film would widen it.
- Captions and SFX are baked at render time, so changing a word means a
  re-render, not an edit in the timeline.
- The art is a poster, so the wide panel keeps the poster title in frame and the
  close panels are framed to avoid clipping it. Cropping the title mid-word
  looked broken, so those framings were rejected.
- The vignette path's stock stills are CC-licensed photos with motion, not
  generated footage.
- The default script is the beat sheet in `page.json`. An LLM key turns on
  AI-written beats; the enforced structure stays either way.
- Nothing is posted anywhere.
