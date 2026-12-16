"""
The storytelling brain of Unscroll.

PAGE: Unscroll - microdramas from before the feed.
AUDIENCE: Indians aged 20 to 35 who grew up in the 90s and 2000s and now
spend their evenings scrolling. REASON TO FOLLOW: one short episode a day
from the same street, the same family, the same summer. Every episode ends on
a cliffhanger, and every episode ends by asking you to look up from the phone.

FORMATS WE COMBINE (both are compulsory for every episode):

1. THE VIGNETTE (as Adrian Yang describes it)
   A glimpse into someone's life: one conversation, one encounter, one moment.
   More about character, emotion and observation than plot. Very little has to
   happen, but you leave understanding the people and their world.

2. THE MICRODRAMA
   Vertical, 60 to 90 seconds an episode, every episode ends on a cliffhanger,
   and the episodes add up to a season you binge.

THE EPISODE BEAT SHEET (every script must follow it, in this order):
   hook      0-2 s   One line that opens a question. Spoken on frame one.
   world     ~10 s   Who, where, when. One specific object (a curly phone
                     wire, a Hero cycle bell) beats a general description.
   want      ~10 s   What the child narrator wants right now. Small and real.
   pillow    ~4 s    A quiet empty frame, no words (Ozu's "pillow shot",
                     Miyazaki's "ma"): the pause that lets a feeling land.
   turn      ~10 s   The 5-second moment (Matthew Dicks, "Storyworthy"): the
                     instant something small changes. Surprising, never sad.
   payoff    ~10 s   The warm landing. Peak-end rule (Daniel Kahneman):
                     people remember the peak and the end, so it goes here.
   cliff     ~8 s    A new open question for the next episode. The Zeigarnik
                     effect: we remember unfinished things better than finished
                     ones, so the viewer comes back tomorrow.
   nudge     ~6 s    Call to action: next episode tomorrow, and look up now.

TONE RULES: funny-warm, curious, never sad, never preachy, nobody dies, no
villains. Short spoken lines (4 to 16 words). Indian English, plain words.
The season is fiction and says so in the caption.
"""

SEASON = {
    "name": "Season 1: Summer of '98",
    "setting": "A narrow lane in Malleswaram, Bengaluru, summer holidays, 1998.",
    "narrator": "Meera, now grown up, remembering when she was 10.",
    "characters": {
        "Meera": "10, curious, keeps lists of everything",
        "Chintu": "her brother, 7, loud, always hungry",
        "Paati": "their grandmother, sharp, secretly the funniest person on the street",
        "Appa": "their father, fixes everything with tape",
        "Rafi": "the new boy next door, 11, shy, good at kites",
    },
}

SCRIPT_PROMPT = """You write the next episode of "Unscroll", a microdrama page.
Each episode is a 45 to 60 second vertical vignette: a glimpse of everyday life before
smartphones. It must feel like a binge-able microdrama, not a sad memory.

Season bible:
{season}

Previous episode ended on this cliffhanger (pick up exactly from it):
"{previous_cliff}"

Optional topic hint for this episode: {topic}

Follow this beat sheet EXACTLY, one scene per beat, in this order:
hook, world, want, pillow, turn, payoff, cliff, nudge
- hook: one spoken line that opens a question, under 12 words.
- pillow: line must be "" (an empty quiet frame).
- cliff: ends on a new unanswered question for the next episode.
- nudge: "Episode {next_no} tomorrow." plus a short gentle line to look up from
  the phone right now. Never preachy.
- Other lines: 6 to 16 words, spoken by narrator Meera (grown up), Indian
  English, plain words, funny-warm, never sad, nobody dies, no villains.
- Use one specific physical object per episode.

Return ONLY JSON:
{{
  "id": "ep{next_no:02d}-kebab-title",
  "episode": {next_no},
  "title": "2-4 words",
  "sound": one of ["rain", "night", "train", "afternoon", "evening"],
  "palette": one of ["peach", "lavender", "mint", "sky", "butter"],
  "scenes": [
    {{"beat": "hook", "line": "...", "motif": one of {motifs},
      "image_prompt": "what the picture shows, no text, no faces close up"}}
  ],
  "caption": "1-2 sentences + 'A fictional microdrama.' + 3 hashtags"
}}
"""

TOPIC_IDEAS = [
    "an STD phone booth", "the evening power cut", "a letter that arrives late",
    "the first rain and paper boats", "a long train journey to Nani's house",
    "a kite flown at night", "a cassette recorded off the radio",
    "the Sunday Doordarshan movie", "a cricket match that ends at dark",
]

# Season 1, episodes 1 to 3, written by hand. They are the quality bar the AI
# is shown, and what the page posts if no API key is set.
STORY_BANK = [
    {
        "id": "ep01-the-hallway-phone",
        "episode": 1,
        "title": "The Hallway Phone",
        "sound": "evening",
        "palette": "peach",
        "scenes": [
            {"beat": "hook", "line": "In 1998, our whole street shared one secret. Our phone.", "motif": "phone"},
            {"beat": "world", "line": "It sat in our hallway, black, with one curly wire and zero privacy.", "motif": "phone"},
            {"beat": "want", "line": "Everyone got calls on it. Aunties, uncles, even the milkman. Never me.", "motif": "tea"},
            {"beat": "pillow", "line": "", "motif": "sun_hills"},
            {"beat": "turn", "line": "Then one evening it rang, and Paati said: Meera, it's for you.", "motif": "phone"},
            {"beat": "payoff", "line": "I walked to that phone like I was collecting an award.", "motif": "phone"},
            {"beat": "cliff", "line": "A voice whispered: don't tell your brother. Terrace. Seven o'clock.", "motif": "terrace_stars"},
            {"beat": "nudge", "line": "Episode two tomorrow. Till then, put the phone down and look up.", "motif": "terrace_stars"},
        ],
        "caption": "Nobody ever called for me. Until that evening. Episode 1 of Summer of '98. A fictional microdrama. #unscroll #microdrama #90skids",
    },
    {
        "id": "ep02-seven-oclock",
        "episode": 2,
        "title": "Seven O'Clock",
        "sound": "night",
        "palette": "lavender",
        "scenes": [
            {"beat": "hook", "line": "At seven sharp, the whole street went dark.", "motif": "candle"},
            {"beat": "world", "line": "Power cuts were normal. Appa found the torch. Amma found the candles.", "motif": "candle"},
            {"beat": "want", "line": "I just wanted to know who whispered to me on that phone.", "motif": "phone"},
            {"beat": "pillow", "line": "", "motif": "terrace_stars"},
            {"beat": "turn", "line": "On the terrace, holding a candle, was Paati. She'd called from the STD booth.", "motif": "terrace_stars"},
            {"beat": "payoff", "line": "She made a dog with her hands on the water tank. Then an elephant. The whole street came up.", "motif": "candle"},
            {"beat": "cliff", "line": "Then Chintu pointed at the sky. Someone was flying a kite. In the dark.", "motif": "kite"},
            {"beat": "nudge", "line": "Episode three tomorrow. Switch one light off tonight and see who shows up.", "motif": "terrace_stars"},
        ],
        "caption": "The voice on the phone was the last person I expected. Episode 2 of Summer of '98. A fictional microdrama. #unscroll #microdrama #powercut",
    },
    {
        "id": "ep03-the-night-kite",
        "episode": 3,
        "title": "The Night Kite",
        "sound": "afternoon",
        "palette": "butter",
        "scenes": [
            {"beat": "hook", "line": "Nobody flies a kite at night. Somebody was.", "motif": "kite"},
            {"beat": "world", "line": "Next morning, the kite was stuck on our mango tree, string and all.", "motif": "kite"},
            {"beat": "want", "line": "Chintu wanted to keep it. I wanted to know whose it was.", "motif": "sun_hills"},
            {"beat": "pillow", "line": "", "motif": "sun_hills"},
            {"beat": "turn", "line": "Folded inside the kite was a letter. From Rafi, the new boy next door.", "motif": "envelope"},
            {"beat": "payoff", "line": "It said: can I play cricket with you? By evening, we had a full team.", "motif": "sun_hills"},
            {"beat": "cliff", "line": "But the letter had a second page. And it wasn't for me. It was for Paati.", "motif": "envelope"},
            {"beat": "nudge", "line": "Episode four tomorrow. Today, say hello to someone you only wave at.", "motif": "envelope"},
        ],
        "caption": "A kite in the dark, and a letter nobody expected. Episode 3 of Summer of '98. A fictional microdrama. #unscroll #microdrama #kites",
    },
]
