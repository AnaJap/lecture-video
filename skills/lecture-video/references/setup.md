# Setup: requirements, what is installed where, fixes (Part 2)

`python3 scripts/setup.py check` (Windows: `py -3.12 scripts/setup.py check`) reports this computer against the requirements, the tools it has, and
the engine parts that are missing with their sizes. `setup.py install` downloads the engine parts
(ask the user first); `setup.py install --dry-run` prints its commands without running them.

## Requirements

| | Mac | Windows |
|---|---|---|
| Computer | Apple silicon (M1 or later; M3 or later recommended) | 64-bit Intel or AMD (x64) |
| System | macOS 14 (Sonoma) or later | Windows 10 (1809 or later) or 11 |
| Memory | 8 GB (16 GB recommended) | 8 GB (16 GB recommended) |
| Free disk | 8 GB (15 GB or more for a long series) | 10 GB |
| Network | for the one-time install (about 2.7 GB) | for the one-time install (about 2 GB) |

Not supported: Intel Macs, Windows on ARM, Linux. Narration is English only.

## What gets installed

### On a Mac

Tools (the user installs these; `check` prints the commands):

| Tool | Why | How |
|---|---|---|
| Apple command line tools (`swiftc`) | compiles the face finder (Apple Vision) | `xcode-select --install` (a window opens; 1–2 GB) |
| Rosetta 2 | Rhubarb is an Intel program | `softwareupdate --install-rosetta --agree-to-license` (password) |
| Homebrew | installs FFmpeg | https://brew.sh |
| FFmpeg | audio and video | `brew install ffmpeg` (`setup.py install` does it when Homebrew is there) |
| Chrome, Chromium, Edge or Brave | draws slides headless | from the browser's website |
| uv (or Python 3.11/3.12) | makes the Python environments | `brew install uv` |

The engine (`setup.py install`, into `engine.HOME`, by default
`~/Library/Application Support/lecture-video/engine`):

| Part | Size | Used by |
|---|---|---|
| `.venv-voice`: Python 3.12, mlx-audio, misaki, spaCy + en_core_web_sm (versions in `setup/requirements-voice.txt`) | ~650 MB | `make_voice.py` |
| `models/hf`: Kokoro-82M-8bit with its voices (Hugging Face `mlx-community/Kokoro-82M-8bit`, Apache 2.0) | ~340 MB | `make_voice.py` |
| `.venv-lipsync`: numpy, OpenCV, librosa, PyTorch, transformers (`setup/requirements-video.txt`) | ~1.4 GB | `assemble.py`, `picture/`, `check.py` |
| `models/whisper-tiny` (Hugging Face `openai/whisper-tiny`, MIT) | ~150 MB | `check.py` |
| `tools/rhubarb`: Rhubarb Lip Sync 1.14 (GitHub DanielSWolf/rhubarb-lip-sync, MIT) | ~160 MB | lip-sync cues |

### On Windows

Tools (the user installs these in PowerShell; `check` prints the commands). After a winget
install, restart Claude Code so the new programs are on its PATH (the scripts also look in
winget's and Chocolatey's folders themselves).

| Tool | Why | How |
|---|---|---|
| Python 3.12 | runs these scripts (`py -3.12`), makes the environment | `winget install Python.Python.3.12` |
| uv (optional) | installs the environment faster | `winget install astral-sh.uv` |
| FFmpeg | audio and video | `winget install Gyan.FFmpeg` |
| Edge or Chrome | draws slides headless | Edge comes with Windows |
| Git for Windows | Claude Code needs it on Windows (its shell is Git Bash) | https://git-scm.com |

The engine (`setup.py install`, into `engine.HOME`, by default `%LOCALAPPDATA%\lecture-video\engine`):

| Part | Size | Used by |
|---|---|---|
| `.venv`: Python 3.12, kokoro (PyTorch, CPU), misaki, spaCy + en_core_web_sm, OpenCV, librosa, transformers, MediaPipe (versions in `setup/requirements-windows.txt`, made from `requirements-windows.in`) | ~1.5 GB | everything |
| `models/hf`: Kokoro-82M with the 9 voices (Hugging Face `hexgrad/Kokoro-82M`, Apache 2.0) | ~320 MB | `make_voice.py` |
| `models/whisper-tiny` (Hugging Face `openai/whisper-tiny`, MIT) | ~150 MB | `check.py` |
| `tools/rhubarb`: Rhubarb Lip Sync 1.14 for Windows (MIT) | ~90 MB | lip-sync cues |
| `models/face_landmarker.task`: MediaPipe Face Landmarker (Google, Apache 2.0) | ~4 MB | a new character's face (`picture/face_points_mp.py`) |

Caches: `%LOCALAPPDATA%\lecture-video\cache`. Settings: `%APPDATA%\lecture-video\config.json`.

### Settings

Settings (`setup.py config`, stored in `~/.config/lecture-video/config.json`, on Windows `%APPDATA%\lecture-video\config.json`; environment
variables `LECTURE_VIDEO_ENGINE`, `_WORKSPACE`, `_CHARACTERS`, `_CHROME` win over it):
`engine` (the folder above), `workspace` (new projects, default `~/Desktop/Lecture Videos`),
`characters` (the user's own presenters, default `<workspace>/characters`), `chrome`.

Caches: `~/Library/Caches/lecture-video/` holds the gallery and voice tour (`gallery/`), the last
presenter and voice choice (`last_choice.json`), prepared presenters (`picture-<name>-<hash>/`:
image, cut-out, face points, `rig.json`, `rig_debug.png`, `preview.png`) and the compiled face
finder (`tools/`). Deleting it is safe; it is rebuilt when needed.

Per lecture, next to `lecture.json`: `build/slides` (HTML and PNG per slide state),
`build/voice/<voice>/NN.wav` (+ `.key`), `build/lipsync/<voice>/` (Rhubarb cues),
`build/narration.wav`, `build/timeline.json`, `build/check/`, and the results `<folder>.mp4`,
`<folder>.srt` and, with `"deck": true`, `<folder>_slides.pdf`. The presenter animation
(`build/presenter.mov`, about 1 GB) is deleted after encoding; it is re-made on every build.

## Timings (Apple M5; `engine.build_seconds()` scales them by `engine.speed_factor()`: M1 about 2.2×, M2 1.8×, M3 1.4×, M4 1.15×; on Windows a short timing test after the install gives the factor, and the voice and the check slow down only by its square root)

- install: 10–20 minutes, mostly downloads
- slides: about 1 s per slide state, 4 at a time (unchanged ones are skipped)
- presenter: about 1 s for the 15 that come with the skill (their face files ship with it);
  a new character about 3 s on a Mac (the face finder builds once, a few seconds), longer on Windows
- voice: about 0.3 s per sentence on MLX (first load 2 s); with PyTorch (Windows) about 0.6 s per
  sentence on the processor, plus about 25 s to load; unchanged sentences are reused
- video: animation about 100 frames/s, Rhubarb about 0.6 s per sentence (8 at a time), encoding
  about 20 s per 5 minutes
- check: about 30 s
- in all: a 5-minute lecture in about 3 minutes; `build.py <lecture.json> --estimate` gives the figure
- measured on GitHub's Windows test computers (4 cores, 16 GB; speed factor 4.3–5): install
  1.5–2 minutes on their fast network; a 4-minute lecture (52 sentences) in 10–12 minutes (slides
  about 1 min, voice 2–3 min, video 6–7 min, check 1.5 min), estimated beforehand at 11–13 minutes

## Problems seen before

- **Windows: `ffmpeg` or `py` is not found right after a winget install**: Claude Code was started
  before the install; restart it.
- **Windows: the Desktop is in OneDrive**: `engine.WORKSPACE` follows it (it reads the Desktop's
  real place); a project inside OneDrive works, but the `build/` folders sync too: choose a folder
  outside OneDrive with `setup.py config --workspace` if syncing is slow.

- **Rhubarb does not start** ("Bad CPU type"): Rosetta is missing; the user runs
  `softwareupdate --install-rosetta --agree-to-license`.
- **The voice step tries to download**: `HF_HUB_OFFLINE=1` is set on purpose; the Kokoro model
  and all its voices are installed by `setup.py install`. Any other model needs the user's
  approval (name, source, size) and a licence check.
- **Kokoro misreads a word**: add it to `say` or `phonemes` in lecture.json (see the format
  guide). misaki needs spaCy's `en_core_web_sm` in the voice environment.
- **Slides are blank or the build says Chrome is missing**: install Chrome, or point to another
  Chromium browser with `setup.py config --chrome "/Applications/.../Contents/MacOS/..."`.
- **Light patches on dimmed code blocks**: dimming must use opacity in the slide CSS, not an overlay.
- **A picture presenter will not prepare** ("cannot be animated well"): open `rig_debug.png` in
  its cache folder (green = upper lid, red = lower lid, cyan = iris, yellow = the line between the
  lips). A side view, closed eyes, an open mouth or hair over the face are the usual causes: ask for
  a better picture (`presenters.md`).
- **The mouth opens in the wrong place** (a white strip under a moustache): the lip line follows the
  darkest line between Vision's outer lip points; check `rig_debug.png` and `rig.mouth`.
- **Disk fills up**: each lecture's `build/` keeps slides, voice and cues (100–200 MB); delete a
  finished lecture's `build/` folder if space is short (the next build makes it again).

## Removing it

Delete the engine folder, `~/Library/Caches/lecture-video` and `~/.config/lecture-video`; the
projects stay where they are.
