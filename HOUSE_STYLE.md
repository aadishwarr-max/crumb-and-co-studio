# House style: Crumb & Co.

Written down so every video comes out of the same page, not a random reel.

## The look
- **Palette:** natural pastel, warm neutrals, soft daylight. Flour white, honey, sage, muted terracotta.
- **Grade:** contrast pulled back slightly and brightness lifted a touch, so nothing reads harsh or high-saturation. Applied in the render, not per-clip, so it is identical every time.
- **Framing:** 1080x1920, subject centred, slow push-in on every still (motion, never a frozen frame).
- **Captions:** one line at a time, white with a soft dark outline, bottom third, 15px-equivalent, word-timed so the text lands with the voice.
- **Type:** Be Vietnam Pro Bold for captions.
- **Wordmark:** "Crumb & Co.  @crumbandco" sits top-centre in every frame, white with a dark outline so it reads on bright and dark scenes alike.

## The story shape
A 15-second short built on three named ideas:

1. **Chef's Table beat structure** (David Gelb): *origin -> craft -> sensory payoff*. Every food story that holds attention moves from where the thing comes from, to the work that makes it, to what it feels like to eat it.
2. **"But / therefore" causality** (Trey Parker and Matt Stone): consecutive beats must connect with *but* or *therefore*, never *and then*. If a line could be joined with "and then", it is filler and gets cut.
3. **Hook before 2 seconds:** the first sentence states the tension (what is missing, what is surprising). No logos, no "hey guys", no setup.

## The tone
Warm and rewarding, not hypey. Concrete nouns, short sentences, no superlatives. The feeling we want is the one you get from something made carefully for you, not from a sales pitch.

**Honest note:** the "dopamine / oxytocin" framing is a design rationale for *warm, rewarding, non-hypey* tone. It is not a scientific claim and is not presented as one.

## What this means for the generator
`page.json` carries the identity (name, niche, voice, CTA, scene queries). `pipeline.py` forces the hook line first and the CTA last, so structure cannot drift between runs.
