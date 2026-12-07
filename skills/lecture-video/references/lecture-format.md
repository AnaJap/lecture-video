# lecture.json

One file describes a whole lecture: its slides, and on each slide the sentences ("beats") the
presenter says while it is shown. `scripts/lecture.py` checks it. A complete example:
`references/example-lecture.json`.

## Contents
- Top level
- Slides: title, content (with blocks), section, resources
- Samples and slide decks
- Beats: text, show, emo, pause
- Writing the narration
- Pronunciation
- Timing

## Top level

```json
{
  "title": "ANSI SQL mode is on by default",
  "label": "Spark 4 · Lecture 2",
  "footer": "Source: notebooks/02_ansi_mode.ipynb · outputs from Spark 4.3.0 and 3.5.10",
  "presenter": "ana",
  "voice": "kokoro_heart",
  "theme": "blue",
  "say": {"DataFrame": "data frame"},
  "phonemes": {"ANSI": "ˈænsi"},
  "slides": [ ... ]
}
```
- `label`: shown top left (no brand name); the slide number shows top right.
- `footer`: small grey line at the bottom left (source notebook, versions).
- `presenter`, `voice`: the user's choice for this lecture (see SKILL.md, Part 3).
- `theme`: the colours of the slides and of the circle behind the presenter, the user's choice
  (Part 3): one of `green` (the default), `teal`, `blue`, `indigo`, `violet`, `rose`,
  `terracotta`, `graphite`, or any colour as `#RRGGBB` (a brand colour; it is darkened only as
  much as text needs to read well), then ` dark` for a dark background (`"blue dark"`,
  `"#1A73E8 dark"`). Use the same theme in every lecture of a series. `python3 scripts/theme.py`
  lists the gallery's numbers.
- `deck`: `true` to also write the slides as a PDF (`<folder>_slides.pdf`), one page per slide.
- `say`, `phonemes`: see Pronunciation.

Text fields on slides understand `` `code` ``, `**bold**` and `\n` for a line break; everything
else is shown as written (HTML is escaped).

## Slides

Every slide has an `id` (letters, digits, `_`, `-`; unique), a `type`, and `beats` (at least one:
every slide is narrated).

### title
```json
{"id": "title", "type": "title", "tag": "Spark 4 · new default",
 "title": "ANSI SQL mode\nis on by default",
 "subtitle": "Invalid data now raises an **error**\ninstead of a quiet NULL.", "beats": [...]}
```

### content
```json
{"id": "errors", "type": "content", "kicker": "1.1 Invalid operations now fail loudly",
 "heading": "optional big heading", "intro": "optional sentence above the blocks",
 "blocks": [ ... ], "beats": [...]}
```
Use `kicker` (small green line) on slides that belong to a numbered part, `heading` for
standalone slides (overview, summary). Blocks are stacked top to bottom:

| type | fields | highlight with `show` |
|---|---|---|
| `code` | `text` (newlines kept; Python and SQL get colors), optional `size` (px, default 27) | `id` = whole block, `id:2` = line 2, `id:2-3` |
| `output` | `text`, optional `"style": "err"` (red error box), `size` (default 24) | same as code |
| `table` | `header` (list), `rows` (list of lists), `cols` (CSS class per column: `mono`, `bad` amber, `err` red, `good` green, combine with a space) | `id` = table, `id:3` = row 3 |
| `bullets` | `items` (list) | `id:2` = item 2 |
| `note` | `text` (one paragraph) | `id` |
| `image` | `src` (a picture next to lecture.json, e.g. `img/flow.png`), optional `caption`, `height` (px, default up to 640) | `id` |
| `row` | `blocks` (side by side, no `id` itself) | its blocks by their ids |

Any block can have a `label`: a small caption above it (for example "Spark 3.5" over an output).
Only blocks with an `id` can be highlighted. Copy code and outputs from the notebook, trimming
what the narration does not mention (setup lines, long tracebacks: keep the error name and the
useful sentence, as in the example). A slide holds about 14 lines of code and output; content
that does not fit is scaled down automatically, but past roughly 80% it gets hard to read, so
split it into two slides.

### section
The card between parts. Shows the part number large, its title, its goal in a box, and a row of
pills for all parts (done ones ticked, the current one filled).
```json
{"id": "s1_2", "type": "section", "number": "1.2", "short": "try functions",
 "title": "When you want NULL, say so",
 "goal": "Learn the try functions: they give you NULL on purpose, instead of an error.",
 "beats": [
  {"text": "Part one point two: when you want null, say so.", "emo": "happy"},
  {"text": "The goal: learn the try functions, which give you null on purpose, instead of an error."}]}
```
`short` is the pill label (2–3 words). Before a section card the video holds the finished part
for a moment, then shows the card in silence before the presenter speaks: a small break between parts.

### resources
Always the last slide (except in a sample). Give at least one of these; each is shown only when given.
```json
{"id": "resources", "type": "resources", "title": "Keep exploring",
 "notebooks": [{"path": "notebooks/02_ansi_mode.ipynb", "note": "every example from this lecture"}],
 "materials": [{"path": "Data Contracts course/slides/01_intro.pdf", "note": "the slides of this lecture"}],
 "links": [{"title": "ANSI compliance (Spark docs)", "url": "https://spark.apache.org/docs/..."}],
 "slack": "#data_engineering_guild",
 "contact": "Questions? Write to **training@example.com**.",
 "beats": [...]}
```
- `notebooks`: the lecture's notebook first, then closely related ones from the same folder
  (only if they really relate). Paths as the user sees them in their project.
- `materials`: other files viewers get (the PDF deck, handouts, a repository). `materials_title`
  and `notebooks_title` change the headings.
- `links`: docs and articles (from the notebook, the materials or research), each with a readable title.
- `slack`: a Slack channel; the card says to reach out there with questions (`slack_text` replaces
  the sentence; `{channel}` marks the channel name).
- `contact`: any other way to ask questions (an email, a forum, office hours), as one sentence.
- Highlights: `notebooks:1`, `materials`, `links`, `links:2`, `slack`, `contact`.

Beats for this slide: one for the materials or notebook, one for the docs, one for where to ask
questions ("Questions, or something to discuss with colleagues? Reach out in the ... channel on
Slack."), then a warm goodbye.

## Samples and slide decks

- A **sample** (`"sample": true` at the top) is a short lecture to try a presenter, a voice and
  the slide style: no resources slide needed. `references/sample-lecture.json` is one (about 20 s).
  `build.py LECTURE.json --sample` makes one from a lecture's first 20 seconds
  (`lecture.sample.json` next to it, video `<folder>_sample.mp4`).
- A **deck**: `"deck": true` writes the slides as a PDF next to the video.

## Beats

```json
{"text": "The second line divides ten by zero.", "show": "run:2, errs:2", "emo": "neutral", "pause": 0.8}
```
- `text`: one spoken sentence (two very short ones are fine). Required.
- `show`: what lights up while it is said; several refs separated by commas. Empty: nothing
  highlighted, nothing dimmed. When something is highlighted, the other blocks dim.
- `emo` (default `neutral`): `neutral`, `happy`, `excited`, `curious`, `serious`, `surprised`.
  Sets eyebrows, a small head tilt and the face in the pause after the sentence (happy and
  excited: a gentle closed smile; happy also smiles softly with the eyes).
- `pause`: seconds of silence after this beat, replacing the default.

The presenter also turns a little toward the slide on beats with a `show`, blinks, breathes and
sways a little, without any setting. Presenters have no hands; an old `gesture` field is ignored.

## Writing the narration

- Start like a person, not a document: "Hi everyone, and welcome back!", then the topic and why
  it matters. End on the resources slide with "Thanks for watching, and happy ...!"
- One idea per beat. Walk through what is on screen in order: for a table, one beat per row (or
  two for an important row: the old result, then the new one); for code, one beat per meaningful
  line, then one for its output. Each beat highlights exactly what it talks about.
- Explain the why, not only the what: what the output proves, when you would use this, what to
  watch out for.
- Questions make it lively: "So, what if null is exactly what you want?" with `curious` and a
  0.8 pause, answered by the next beat.
- Vary the moods; avoid three `neutral` beats in a row.
- Write for the ear. No symbols, no underscores: `try_cast` is "try cast", `!=` is "not equal",
  `spark.sql.ansi.enabled` is "spark dot S Q L dot ANSI dot enabled", `'12a'` is "one, two, a".
  Numbers as you would say them ("ten divided by zero", "Spark 4 point 3").
- 20 words is a good sentence length; `lecture.py` warns above 32.

## Pronunciation

The voice reads `text` after two replacements, both in lecture.json and added to defaults in
`scripts/make_voice.py`:
- `say`: plain replacements for words that are written one way and said another,
  `{"DataFrame": "data frame", "PySpark": "pie spark"}`. Whole words only.
- `phonemes`: IPA for Kokoro, `{"ANSI": "ˈænsi"}`, when spelling it differently is not enough.

`check.py` lists beats where Whisper heard something different. Whisper tiny itself mishears
names and code words, so listen before changing anything that only it complains about.

## Timing

About 2.3 spoken words per second, plus pauses: 0.55 s between beats, 1.3 s between slides,
2.2 s around a section card, 2 s at the end. `lecture.py` prints an estimate. Aim for 4–7
minutes per notebook; a longer notebook is better as two lectures (ask the user).
