# Lecture Video: a Claude Code skill

Turn a topic, a syllabus, your slides or your Jupyter notebooks into narrated lecture videos with a
friendly animated presenter, just by talking to Claude Code.

![The presenters](docs/presenters.jpg)

Every video is 1080p: slides on the left (text, tables, code with its real output, pictures), a
3D animated-film style presenter in the corner who speaks with lip-sync, blinks, raises the brows
on emphasised words and glances at the slide while the part being explained lights up. Section
cards state the goal of each part, and the last slide lists the materials, docs and where to ask
questions. Captions (`.srt`) come with every video, and a PDF of the slides if you want it.

It runs **locally and free on your Mac** (Apple silicon). Narration is **English only**.

## What it can make

- a course: a series of lectures from a syllabus (4–7 minutes each)
- a single explainer, an onboarding or how-to walkthrough, a "what's new" update, a talk recap
- code walkthroughs from Jupyter notebooks: Python, SQL, Spark and data engineering are its home
  ground, but any subject works

## Requirements

| | Minimum | Recommended |
|---|---|---|
| Computer | Mac with Apple silicon (M1 or later) | M3 or later |
| macOS | 14 (Sonoma) | the latest |
| Memory | 8 GB | 16 GB |
| Free disk | 8 GB | 15 GB |
| Software | [Claude Code](https://claude.com/claude-code) | |

Intel Macs, Windows and Linux are not supported (the voice model runs on Apple's MLX, the face
finder on Apple Vision).

The first time, the skill checks your Mac and, **after asking you**, installs its engine (about
2.7 GB, 10–20 minutes): two Python environments, the [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M)
voice model, [Whisper tiny](https://huggingface.co/openai/whisper-tiny) and
[Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync). A few tools you install
yourself because they ask for your password; the skill tells you which ones are missing:
Apple's command line tools (`xcode-select --install`), Rosetta (`softwareupdate --install-rosetta`),
[Homebrew](https://brew.sh) with FFmpeg and [uv](https://docs.astral.sh/uv/), and Google Chrome
(or Chromium, Edge, Brave).

## Install

In a terminal, add this repository as a plugin marketplace and install the plugin:

```bash
claude plugin marketplace add AnaJap/lecture-video
```

```bash
claude plugin install lecture-video@lecture-video
```

(Inside Claude Code the same works as `/plugin marketplace add AnaJap/lecture-video` and
`/plugin install lecture-video@lecture-video`.) Start a new Claude Code session, and the skill is there.

Prefer a clone you can edit? Clone it and register the folder instead:

```bash
git clone https://github.com/AnaJap/lecture-video.git ~/lecture-video
```

```bash
claude plugin marketplace add ~/lecture-video
```

```bash
claude plugin install lecture-video@lecture-video
```

Or, without the plugin system, link the skill into your personal skills folder:

```bash
mkdir -p ~/.claude/skills && ln -s ~/lecture-video/skills/lecture-video ~/.claude/skills/lecture-video
```

To get a newer version later: `claude plugin marketplace update lecture-video`, then
`claude plugin update lecture-video@lecture-video` (or `git pull` in your clone).

## Use it

Open Claude Code in any folder and say what you want, for example:

> Make a short course about data contracts for our analysts. The syllabus is in ~/Documents/dc-syllabus.pdf.

> Turn the notebooks in ~/work/spark-lab/notebooks into lecture videos.

> I want a 4-minute explainer on our new release process, presented by Kenji.

Claude then works through five parts with you:

1. **Content**: the topic and audience, what kind of video, your syllabus and materials (and
   where they are), whether to research the topic, the format (notebooks, slides, or both), how
   many lectures, where viewers ask questions, and where to create the project (by default
   `~/Desktop/Lecture Videos/<Project name>`). It writes `plan.md` there and asks you to confirm.
2. **Technical**: what your Mac has, what needs installing (with sizes), the minimum
   requirements, and that narration is English only. Nothing is downloaded without your yes.
3. **Presenter and voice**: a gallery of the 15 presenters and a tour of the 9 voices; you
   pick. None fits? It tells you how to make your own character in Gemini (see below).
4. **Time and a sample**: how long the whole series will take, and a 20-second sample with your
   presenter and voice on your topic before it makes everything.
5. **The lectures**: it writes each one, builds it, checks it (slide layout, the presenter's
   face, pronunciation) and sends you the video, with progress updates along the way.

You can ask for changes at any time: "say this sentence differently", "highlight the second
row", "slower", "use George's voice", "split this slide". Rebuilds reuse everything that did not
change and take about a minute.

## Presenters and voices

15 characters come with the skill (`skills/lecture-video/characters/`). Any presenter can use
any of the 9 English voices (Heart, Bella, Sarah, Emma, Michael, Fenrir, Puck, George, Fable).

**Your own character:** in [Gemini](https://gemini.google.com), attach
`skills/lecture-video/characters/maya.webp` (it sets the style) and, for a character based on a
real person, a clear photo of them (with their consent). Use the prompt Claude gives you (it is
in `skills/lecture-video/references/presenters.md`). Save the result as
`~/Desktop/Lecture Videos/characters/<name>.png` and tell Claude. It prepares the picture and
shows you a short talking test clip. A picture works best when the face looks straight at the
camera, the mouth is closed, both eyes are open, nothing covers the face, and the background is
plain light grey.

## How it works

```mermaid
flowchart LR
  A[syllabus, materials,<br/>notebooks, research] --> B[lecture.json<br/>slides + spoken sentences]
  B --> C[slides<br/>headless Chrome]
  B --> D[voice<br/>Kokoro]
  D --> E[mouth shapes<br/>Rhubarb]
  P[character picture] --> F[face rig<br/>Apple Vision + OpenCV]
  E --> G[presenter animation]
  F --> G
  C --> H[video<br/>FFmpeg]
  D --> H
  G --> H
  H --> I[check<br/>Whisper + contact sheets]
```

- **lecture.json** describes a lecture: its slides, and the sentences ("beats") said on each,
  with what lights up while each is said and the mood. Claude writes it from your material.
- **Slides** are HTML rendered to PNG by headless Chrome, one picture per highlight state.
- **Voice**: Kokoro (82M parameters, on Apple's MLX) reads each sentence; unchanged sentences are reused.
- **Presenter**: the character picture itself is animated, with no AI video model.
  - Apple Vision finds the face points.
  - OpenCV warps the picture: lips part for each mouth shape, with teeth and tongue painted
    inside; the lash line slides down to blink; brows lift in one piece; the head tilts and
    breathes.
  - Rhubarb Lip Sync gives the mouth shapes from the audio.
- **Video**: FFmpeg puts slides, narration and presenter together; the result is checked by
  listening to it with Whisper and by contact sheets of the slides and the face.

Building a 5-minute lecture takes about 3 minutes on an M5 (about twice that on an M1).

## Where things are

| What | Where |
|---|---|
| your projects | `~/Desktop/Lecture Videos/<Project>/` (or the folder you chose) |
| your own characters | `~/Desktop/Lecture Videos/characters/` |
| the engine | `~/Library/Application Support/lecture-video/engine/` |
| caches (safe to delete) | `~/Library/Caches/lecture-video/` |
| settings | `~/.config/lecture-video/config.json` (`python3 scripts/setup.py config`) |

Useful commands, run from `skills/lecture-video/` (Claude runs them for you):

```bash
python3 scripts/setup.py check
```
(your Mac, what is installed and what is missing)

```bash
python3 scripts/build.py path/to/lecture.json --estimate
```
(how long a build will take)

## Repository layout

```
.claude-plugin/          plugin and marketplace manifests
skills/lecture-video/
  SKILL.md               what Claude follows
  references/            planning, setup, presenters, the lecture.json format, examples
  scripts/               setup, build steps, the presenter animation (picture/)
  characters/            the 15 presenters and cast.json
  setup/                 pinned Python requirements for the engine
docs/                    pictures for this README
```

## Uninstall

```bash
claude plugin uninstall lecture-video@lecture-video
```
Then delete `~/Library/Application Support/lecture-video`, `~/Library/Caches/lecture-video`
and `~/.config/lecture-video`. Your projects stay where they are.

## Credits

Kokoro-82M (Apache 2.0), Whisper (MIT), Rhubarb Lip Sync (MIT), mlx-audio, misaki, spaCy,
OpenCV, librosa, PyTorch, FFmpeg. The character pictures were made with Google Gemini.
