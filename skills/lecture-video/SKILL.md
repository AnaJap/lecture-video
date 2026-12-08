---
name: lecture-video
description: Plan and make narrated lecture videos on any topic — a course or lecture series, a single explainer, an onboarding walkthrough, a "what's new" update or a code walkthrough — from a syllabus, notes, slides, docs, research or Jupyter notebooks. Each video has clean 1080p slides with highlights that follow the narration, section breaks with goals, a closing slide with materials and where to ask questions, English captions, and a lip-synced 3D animated-film style presenter (Maya, Kenji, Keti and others, or a new character from a picture) speaking in a chosen voice; slides can also come out as a PDF deck and lectures as Jupyter notebooks. Everything runs locally, on a Mac with Apple silicon or a Windows 10/11 PC. Use this whenever the user wants a lecture, lesson, course, training, tutorial, explainer or walkthrough video, a video "presented by" an avatar or character, a narrated version of a notebook or slide deck, wants to remake, re-voice, re-cast or tweak such a video, or add a new presenter from a picture, even if they only say "make the video for notebook 3", "do lecture 5 next", "turn my syllabus into videos" or "I saved priya.png".
---

# Lecture videos

A lecture video is a 1080p video: slides on the left show the content (text, tables, code and its
output, pictures), and a presenter in the bottom-right corner talks with lip-sync, blinks, raises
the brows on emphasised words and glances at the slide while the part being talked about lights up.
Section cards between parts state each part's goal; the last slide lists materials, docs and where
to ask questions. English captions come inside every video as a subtitle track viewers switch on and off
in the player, and as an `.srt` file next to it; a PDF of the slides on request.

Narration is **English only** (Kokoro voices). Everything runs locally and free, on a Mac with
Apple silicon or on Windows 10/11 (64-bit): Kokoro for the voice (on Apple's MLX on a Mac, on
PyTorch on Windows: the same voices), Rhubarb for lip-sync, headless Chrome or Edge for drawing
slides, FFmpeg for video, Whisper tiny to check pronunciation. The 15 bundled presenters come with
their face points; a new character's face is found by Apple Vision on a Mac, MediaPipe on Windows.

All commands below run from this skill's folder (the "Base directory" shown when the skill loads).
`python3 scripts/engine.py` shows where everything lives.

**On Windows** (Claude Code runs commands in Git Bash there): use `py -3.12` wherever this guide
says `python3`, and the engine's Python, `engine.VIDEO_PY` (`<engine>/.venv/Scripts/python.exe`,
printed by `scripts/engine.py`), wherever it says `<engine>/.venv-lipsync/bin/python` or
`.venv-voice/bin/python`. The default project folder is `Lecture Videos` on the user's Desktop
(`engine.WORKSPACE`; it follows the Desktop into OneDrive).

**Work through the parts in order, as a conversation.** Don't jump to building: first agree on the
content, then the setup, then the look, then a sample. Ask a few questions at a time with
AskUserQuestion (it allows 4 options per question; "Other" lets the user type anything), and give
each question a recommended first option. A choice with more than four answers that the user can
see (the presenter gallery) is asked in plain text instead, and a question whose options depend
on an earlier answer (the voice, on the presenter) waits for that answer. Keep `plan.md` in the project folder up to date: it is
the shared record of what was decided and what is done.

**Before the first question, say what it takes on this computer**, every time, even when all is
installed. Run `python3 scripts/setup.py check` (a few seconds) and tell the user, in a few lines:
- the five parts you will go through: content, technical, presenter and voice, time and a
  20-second sample, then the lectures;
- that the videos are made on this computer by a local engine (voice, lip-sync, slides, video,
  pronunciation check) that is installed once: about 2.7 GB on a Mac, 2 GB on Windows, 10–20
  minutes of downloads, plus a few tools the user installs themselves;
- what the check found, plainly: either "everything it needs is already installed here (the
  engine, 2.7 GB, is in <folder>): nothing to install", or what is missing (each tool and engine
  part, with its size), and that it is installed in Part 2, after the content is agreed, and only
  after their yes. If this computer does not meet the minimum, say so now, before any planning.

## Part 1. Content: what the videos are about

Read `references/planning.md` first; it has the questions with good options, the kinds of video
that fit this style, and the `plan.md` template. In short, find out:

1. **Topic and audience**: what the videos teach, for whom, what viewers know already.
2. **Kind of video**: a course or lecture series is the default, but it may be something else
   (one explainer, onboarding, a how-to walkthrough, a release update, a talk recap). Suggest the
   kinds from `planning.md` that fit what they describe; all of them use the same video style.
3. **Syllabus and materials**: ask for a syllabus or outline and any existing materials (slides,
   notes, docs, notebooks, recordings' transcripts), and **where they are stored** (folder paths,
   links). Read them before planning.
4. **Research**: offer the choice: use the materials as they are, fill gaps and check facts with
   web research, or research the topic from scratch (materials as a starting point). Facts from
   research get their sources on the closing slide.
5. **Format**: what the lectures are built as: Jupyter notebooks (best for code and data topics:
   viewers run the same code), slides (any topic; also a PDF deck for viewers), or both.
6. **How many and how long**: number of lectures and minutes each (4–7 minutes each works well;
   suggest a split from the syllabus).
7. **Where viewers ask questions**: a Slack channel, an email address, a forum, or nothing.
8. **Where to create the project**: offer `<Desktop>/Lecture Videos/<Project name>` first (the
   default, `engine.WORKSPACE`; give the real path `engine.py` prints), or a folder they choose. Create it and write `plan.md` there.
   If they choose another place for all their projects, remember it:
   `python3 scripts/setup.py config --workspace "<folder>"`.

Then write `plan.md` (lectures with titles, goals, sources and length) and ask the user to confirm
or change it before Part 3 work goes into the lectures.

The skill knows code and data topics well (Python, SQL, Spark, data engineering):
`references/example-lecture.json` is a complete, approved lecture on Spark's ANSI mode. Use the
same care for any other subject.

## Part 2. Technical: what it needs, and what to expect

Run `python3 scripts/setup.py check` again and tell the user, in plain words (all of it, also
when nothing is missing):
- **English only**: the narration and captions are English (Kokoro has no other voices installed).
  Slides can show any text, but the presenter speaks English.
- **This computer**: what it is, whether it meets the minimum, and how fast it will build.
  Minimum on a Mac: Apple silicon (M1 or later), macOS 14+, 8 GB memory (16 GB recommended),
  8 GB free disk (the engine takes 2.7 GB; each lecture needs about 1 GB while it builds).
  Minimum on Windows: Windows 10 or 11, 64-bit on Intel or AMD (x64; not ARM), 8 GB memory
  (16 GB recommended), 10 GB free disk (the engine takes about 2 GB). Intel Macs and Linux are
  not supported. Windows builds run on the processor alone, so they are slower than on a Mac;
  after the install, `setup.py check` gives this computer's figure.
- **What it needs and what is installed**: every tool and engine part the check lists, each with
  ok or missing (engine parts with their size), then one plain sentence: "Nothing to install or
  download" or what has to be installed, by whom and how long it takes.
  - Mac: some the user installs in Terminal because they ask for the password (Apple's command
    line tools, Rosetta, Homebrew); the rest `setup.py install` downloads: two Python
    environments, the Kokoro voice model, Whisper tiny, Rhubarb Lip Sync and FFmpeg, about 2.7 GB.
  - Windows: the user installs Python 3.12 and FFmpeg with winget in PowerShell
    (`winget install Python.Python.3.12`, `winget install Gyan.FFmpeg`, optionally
    `winget install astral-sh.uv` for a faster install) and restarts Claude Code; Edge is already
    there. `setup.py install` downloads one Python environment, the Kokoro voice model, Whisper
    tiny, Rhubarb Lip Sync and MediaPipe's face model, about 2 GB.
  Either way it takes 10–20 minutes. Name each part with its size (the check prints them) and
  **ask for a clear yes before installing**.

When something is missing and the user says yes, run `python3 scripts/setup.py install` in the
background and tell the user when each part is done; finish with `setup.py check` again. Details, timings and fixes: `references/setup.md`.

## Part 3. Presenter, voice and colours

Three questions, one after the other: the voices offered depend on who presents, and the colours
are shown with that presenter.

1. **Presenter.** Prepare the gallery and the last choice (cached; the first time a few seconds):
   ```bash
   python3 scripts/gallery.py presenters
   python3 scripts/gallery.py choice
   ```
   Send the gallery picture (every presenter, numbered, with its usual voice) with SendUserFile
   (`display: render`). Then ask in plain text, not with AskUserQuestion (that shows only four
   options, and the gallery has more): which presenter, by number or name; name the last choice,
   if there is one, and say that a new character is possible too. Wait for the answer.
2. **Voice**, matching the presenter: women get the female voices, men the male ones (the gender
   is on the gallery card and in `python3 scripts/cast.py`):
   ```bash
   python3 scripts/gallery.py voices female      # or male; nothing when the gender is not known
   ```
   It prints the voice tour of those voices (each introduces itself). Send it with SendUserFile,
   then ask with AskUserQuestion: the presenter's usual voice first ("Its usual voice: Puck"), then
   the other voices of the same gender, four options in all. Female: Heart, Bella, Sarah, Emma.
   Male: Michael, Fenrir, Puck, George, Fable; name the one left out in the question ("Other" takes
   it). Gender not known: the full tour, and the usual voice, Heart, Michael, George. Offer a voice
   of the other gender only when the user asks for one. Voices are only these 9 Kokoro voices:
   don't make, clone or download other voices.
3. **Colours** of the slides and of the circle behind the presenter:
   ```bash
   python3 scripts/gallery.py themes <presenter>
   ```
   It draws the colour gallery: 16 themes, numbered (8 colours light, the same 8 dark), each as a
   section card and a content slide with the chosen presenter. Send it with SendUserFile
   (`display: render`) and ask in plain text: a number, or their own colour (a brand colour as
   `#RRGGBB`; if they name a colour in words, suggest a code and check it with them), light or
   dark. The last choice, if any, comes first; the default is 1, green. `python3 scripts/theme.py`
   maps the numbers to names (`3` is `blue`, `11` is `blue dark`).
4. Remember the answers (offered first next time) and use them in every `lecture.json`
   (`presenter`, `voice`, `theme`): `python3 scripts/gallery.py choice <presenter> <voice> <theme>`.

**None of them fits?** Follow `references/presenters.md`: the user makes a new character in Gemini
(what to attach, the prompt, how the picture must look; from a real person's photo only with that
person's consent), saves it in their characters folder (`engine.CHARACTERS`, by default
`~/Desktop/Lecture Videos/characters/<name>.png`), and you prepare it and make a short talking
clip to check before it presents anything.

## Part 4. Time, progress and a 20-second sample

**Tell the user how long it will take** before production, from the plan:
- Setup (first time only): 10–20 minutes of downloads.
- Writing: about 5–10 minutes per lecture for you to draft from materials or a notebook
  (longer with research or new notebooks), plus the user's review.
- Building: `python3 scripts/build.py <lecture.json> --estimate` once a lecture exists; before
  that, about 3 minutes per 5-minute lecture on an M5 (`setup.py check` prints this computer's
  figure; M1 machines take about twice as long, a 4-core Windows PC 12–15 minutes). Lectures
  build one after another.
Give one total ("6 lectures: about 1.5 hours, most of it hands-off") and say you will report
progress after each lecture.

**Offer a 20-second sample first** (recommended): it shows the presenter, voice and slide style
on their topic before the whole series is made. Write `sample/lecture.json` in the project from
`references/sample-lecture.json` (a title slide and one content slide about their topic,
`"sample": true`), build it, and send the video. For an existing lecture,
`build.py <lecture.json> --sample` builds its first 20 seconds.

## Part 5. Make the lectures

For each lecture, in the plan's order:

1. **Write** `lectures/<NN_short_name>/lecture.json`. Read `references/lecture-format.md` (format and
   narration rules) and use `references/example-lecture.json` as the model.
   - From a notebook: `python3 scripts/notebook_outline.py <notebook.ipynb>` prints headings, cells,
     saved outputs and links. Narration must describe real outputs: if cells have no saved output,
     run the notebook (`jupyter nbconvert --to notebook --execute --inplace`) or ask the user to,
     rather than inventing them.
   - From slides, notes or research: one content slide per idea, with bullets, tables, notes,
     code or pictures (`image` blocks, copied into the lecture folder).
   - The usual shape: title slide (greeting, topic, why it matters) → overview → for each part a
     section card (its first beat names the part, the second states its goal) and one or two
     content slides → summary → resources slide (always last: materials, docs, where to ask).
2. **Check** it: `python3 scripts/lecture.py <lecture.json>` (fix errors; warnings point at beats
   that look like code or are too long).
3. **Build** it in the background: `python3 scripts/build.py <lecture.json>` (add `"deck": true`
   to the lecture for a PDF of the slides). Lines starting with `==` are progress (`[3/6] voice
   done in 20s, about 2 min left`): pass them on to the user briefly, not every line.
4. **Check the result**: read `build/check/report.txt`, then look at `build/check/slides_sheet.jpg`
   (text running into the presenter's corner, highlights on the wrong line, content shrunk too
   small: split the slide) and `build/check/presenter_sheet.jpg` (a dark mouth inside with teeth at
   the top, a face like the picture: no smears). For pronunciation, see the format guide.
5. **Deliver** with SendUserFile (`display: render`): length, presenter, voice, where the `.mp4`,
   `.srt` and PDF are, and anything the check found that you could not fix.
6. **Update `plan.md`** (status, length, file) and tell the user where the series stands
   ("2 of 6 done, about 25 minutes to go").

## Design rules (keep them unless the user asks otherwise)

- English narration only, a calm pace (speed 0.9) with real pauses, section breaks with a goal,
  and a resources slide at the end.
- No brand or product name in the videos: the top bar shows only the lecture's label.
- Presenters are 3D animated-film style character pictures, animated by bending and painting the
  picture itself (no AI model download). No code-drawn cartoon characters (they all look alike),
  no photoreal lip-sync of a real person's video, no cloned voices, no wide open-mouthed grin.
- Characters look friendly and not nerdy: no bow ties, code logos or slogan shirts.
- The user chooses the presenter, the voice and the colours; any presenter can use any of the 9
  voices and any theme.

## When the user gives feedback

Fix the shared scripts, so every later lecture gets it too, and say so.

| Feedback about | Change |
|---|---|
| a sentence, what is highlighted, mood | that beat in `lecture.json` |
| pronunciation | `say` / `phonemes` in `lecture.json` |
| pauses, breaks, pace between sentences | constants at the top of `scripts/assemble.py`, or a beat's `pause` |
| speaking speed, available voices | `VOICES` in `scripts/make_voice.py` |
| presenter's mouth, teeth, tongue | `SHAPES` and `paint_mouth` in `scripts/picture/puppet.py` |
| presenter's blinks, brows, head motion, moods | `Face.lid`, `brow_prep`, `emphasis`, `motion`, `MOODS` in `scripts/picture/puppet.py` |
| a picture's eye or lip lines found wrongly | `scripts/picture/rig.py` (check `rig_debug.png`) |
| a presenter's name, voice, description | `cast.json` in the characters folder |
| colours | the lecture's `theme` (every lecture of the series); the ready themes in `scripts/theme.py` |
| slide look and layout | `CSS` and the slide functions in `scripts/render_slides.py` |

After a change to `scripts/picture/`, make a talking clip with `talk.py` and look at it before building.

## Files

- `scripts/setup.py`: device check, install, settings. `engine.py`: where everything lives.
- `scripts/build.py`: builds a lecture (also `--sample`, `--estimate`). `lecture.py`: checks one.
- `scripts/notebook_outline.py`: notebook to outline. `gallery.py`: presenter gallery, voice tour,
  colour gallery, last choice. `theme.py`: the colour themes.
- `scripts/cast.py`: who can present. `characters/`: the cast that comes with the skill (+ `cast.json`).
- `scripts/picture/`: the presenters (`prepare.py` once per picture, `face_points.swift`, `rig.py`,
  `puppet.py` animates, `talk.py` one test clip).
- `scripts/render_slides.py`, `make_voice.py`, `assemble.py`, `check.py`: the build steps;
  `animate.py`: lip-sync cues and the backdrop circle.
- `references/planning.md`: Part 1 questions, kinds of video, formats, `plan.md`.
- `references/setup.md`: requirements, what is installed where, timings, fixes.
- `references/presenters.md`: the cast, voices, and making a new character with Gemini.
- `references/lecture-format.md`: the lecture.json format and how to write the narration.
- `references/example-lecture.json`: a complete lecture. `references/sample-lecture.json`: a 20-second sample.
