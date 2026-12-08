# Lecture Video: a Claude Code skill

Turn a topic, a syllabus, your slides or your Jupyter notebooks into narrated lecture videos with a
friendly animated presenter, just by talking to Claude Code.

![The presenters](docs/presenters.jpg)

Every video is 1080p: slides on the left (text, tables, code with its real output, pictures), a
3D animated-film style presenter in the corner who speaks with lip-sync, blinks, raises the brows
on emphasised words and glances at the slide while the part being explained lights up. Section
cards state the goal of each part, and the last slide lists the materials, docs and where to ask
questions. Captions come inside every video as a subtitle track you can switch on and off in the
player, and as an `.srt` file next to it; a PDF of the slides if you want it.

It runs **locally and free**, on a **Mac with Apple silicon** or a **Windows 10/11 PC**. Narration is **English only**.

## What it can make

- a course: a series of lectures from a syllabus (4–7 minutes each)
- a single explainer, an onboarding or how-to walkthrough, a "what's new" update, a talk recap
- code walkthroughs from Jupyter notebooks: Python, SQL, Spark and data engineering are its home
  ground, but any subject works

## Requirements

| | Mac | Windows |
|---|---|---|
| Computer | Apple silicon, M1 or later (M3 or later recommended) | 64-bit Intel or AMD (x64) |
| System | macOS 14 (Sonoma) or later | Windows 10 (1809+) or 11 |
| Memory | 8 GB (16 GB recommended) | 8 GB (16 GB recommended) |
| Free disk | 8 GB | 10 GB |
| Software | [Claude Code](https://claude.com/claude-code) | [Claude Code](https://claude.com/claude-code) (with Git for Windows) |

Intel Macs, Windows on ARM and Linux are not supported. On Windows the voice and the animation run
on the processor alone, so a build takes longer than on a Mac.

The first time, the skill checks your computer and, **after asking you**, installs its engine
(10–20 minutes): Python packages, the [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) voice
model, [Whisper tiny](https://huggingface.co/openai/whisper-tiny) and
[Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync); on Windows also
[MediaPipe](https://ai.google.dev/edge/mediapipe)'s face model. About 2.7 GB on a Mac, 2 GB on
Windows. A few tools you install yourself; the skill tells you which ones are missing:

- **Mac** (they ask for your password): Apple's command line tools (`xcode-select --install`),
  Rosetta (`softwareupdate --install-rosetta`), [Homebrew](https://brew.sh) with FFmpeg and
  [uv](https://docs.astral.sh/uv/), and Google Chrome (or Chromium, Edge, Brave).
- **Windows** (in PowerShell, then restart Claude Code):

  ```powershell
  winget install Python.Python.3.12
  winget install Gyan.FFmpeg
  winget install astral-sh.uv
  ```
  (uv is optional; it makes the install faster.) Microsoft Edge, which comes with Windows, draws the slides.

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

Before the first question, Claude tells you what the skill needs on your computer (a local engine
of about 2.7 GB on a Mac, 2 GB on Windows, and a few tools) and whether it is already installed:
either "nothing to install", or exactly what is missing and how big it is. Then it works through
five parts with you:

1. **Content**: the topic and audience, what kind of video, your syllabus and materials (and
   where they are), whether to research the topic, the format (notebooks, slides, or both), how
   many lectures, where viewers ask questions, and where to create the project (by default
   `~/Desktop/Lecture Videos/<Project name>`). It writes `plan.md` there and asks you to confirm.
2. **Technical**: what your computer has, every part the skill needs with what is installed
   and what is missing (with sizes), the minimum requirements, and that narration is English
   only. Nothing is downloaded without your yes.
3. **Presenter, voice and colours**: a numbered gallery of the 15 presenters (you write a number
   or a name), then a tour of the voices that suit that presenter (female or male) to pick from,
   then a gallery of 16 colour themes (8 colours, each light or dark) with your presenter on
   them. You can also give your own colour, for example your company's (`#1A73E8`): the slides,
   highlights and the circle behind the presenter all follow it. None of the presenters fits? It
   tells you how to make your own character in Gemini (see below).
4. **Time and a sample**: how long the whole series will take, and a 20-second sample with your
   presenter, voice and colours on your topic before it makes everything.
5. **The lectures**: it writes each one, builds it, checks it (slide layout, the presenter's
   face, pronunciation) and sends you the video, with progress updates along the way.

You can ask for changes at any time: "say this sentence differently", "highlight the second
row", "slower", "use George's voice", "make it dark", "split this slide". Rebuilds reuse everything that did not
change and take about a minute.

## Presenters and voices

15 characters come with the skill (`skills/lecture-video/characters/`). Any presenter can use
any of the 9 English voices (Heart, Bella, Sarah, Emma, Michael, Fenrir, Puck, George, Fable).

**Your own character:** in [Gemini](https://gemini.google.com), attach
`skills/lecture-video/characters/maya.webp` (it sets the style) and, for a character based on a
real person, a clear photo of them (with their consent). Use the prompt Claude gives you (it is
in `skills/lecture-video/references/presenters.md`). Save the result as
`~/Desktop/Lecture Videos/characters/<name>.png` (on Windows `Desktop\Lecture Videos\characters\`)
and tell Claude. It prepares the picture and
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
  P[character picture] --> F[face rig<br/>Vision or MediaPipe + OpenCV]
  E --> G[presenter animation]
  F --> G
  C --> H[video<br/>FFmpeg]
  D --> H
  G --> H
  H --> I[check<br/>Whisper + contact sheets]
```

- **lecture.json** describes a lecture: its slides, and the sentences ("beats") said on each,
  with what lights up while each is said and the mood. Claude writes it from your material.
- **Slides** are HTML rendered to PNG by headless Chrome, one picture per highlight state, in the
  lecture's colour theme.
- **Voice**: Kokoro (82M parameters; on Apple's MLX on a Mac, on PyTorch on Windows: the same
  voices) reads each sentence; unchanged sentences are reused.
- **Presenter**: the character picture itself is animated, with no AI video model.
  - The face points: the 15 bundled presenters come with theirs (found once with Apple Vision).
    For a new character, Apple Vision finds them on a Mac, MediaPipe on Windows.
  - OpenCV warps the picture: lips part for each mouth shape, with teeth and tongue painted
    inside; the lash line slides down to blink; brows lift in one piece; the head tilts and
    breathes.
  - Rhubarb Lip Sync gives the mouth shapes from the audio.
- **Video**: FFmpeg puts slides, narration and presenter together; the result is checked by
  listening to it with Whisper and by contact sheets of the slides and the face.

Building a 5-minute lecture takes about 3 minutes on an M5 (about twice that on an M1) and about
12–15 minutes on a 4-core Windows PC; the skill tells you the figure for your computer.

## Where things are

| What | Mac | Windows |
|---|---|---|
| your projects | `~/Desktop/Lecture Videos/<Project>/` | `Desktop\Lecture Videos\<Project>\` |
| your own characters | `~/Desktop/Lecture Videos/characters/` | `Desktop\Lecture Videos\characters\` |
| the engine | `~/Library/Application Support/lecture-video/engine/` | `%LOCALAPPDATA%\lecture-video\engine\` |
| caches (safe to delete) | `~/Library/Caches/lecture-video/` | `%LOCALAPPDATA%\lecture-video\cache\` |
| settings (`setup.py config`) | `~/.config/lecture-video/config.json` | `%APPDATA%\lecture-video\config.json` |

(Projects go to the folder you choose; these are the defaults.)

Useful commands, run from `skills/lecture-video/` (Claude runs them for you; on Windows `py -3.12`
in place of `python3`):

```bash
python3 scripts/setup.py check
```
(this computer, what is installed and what is missing)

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
  characters/            the 15 presenters, cast.json, and their face points (faces/)
  setup/                 pinned Python requirements for the engine
docs/                    pictures for this README
```

## Uninstall

```bash
claude plugin uninstall lecture-video@lecture-video
```
Then delete the engine, caches and settings folders from the table above (on a Mac
`~/Library/Application Support/lecture-video`, `~/Library/Caches/lecture-video` and
`~/.config/lecture-video`; on Windows `%LOCALAPPDATA%\lecture-video` and `%APPDATA%\lecture-video`).
Your projects stay where they are.

## Credits

Kokoro-82M (Apache 2.0), Whisper (MIT), Rhubarb Lip Sync (MIT), MediaPipe (Apache 2.0),
mlx-audio, kokoro, misaki, spaCy, OpenCV, librosa, PyTorch, FFmpeg. The character pictures were made with Google Gemini.
