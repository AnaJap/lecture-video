# Planning: what the videos are about (Part 1)

## Contents
- The questions, with options to offer
- Kinds of video that fit this style
- Materials: where they are and how to read them
- Research
- Formats: notebooks, slides, both
- The project folder and plan.md

## The questions, with options to offer

Ask in two or three rounds of AskUserQuestion, not all at once. Put the option you recommend
first, marked "(Recommended)", and keep each question understandable on its own.

**Round 1: the subject**
- *What should the videos teach, and to whom?* Usually typed as "Other". If the user already
  said it, skip it and confirm in one line instead.
- *What kind of video?* Offer: "A course: a series of lectures", "One explainer video", "A
  walkthrough or onboarding", and one more from the list below that fits what they said.
- *Is there a syllabus or existing material?* Offer: "Yes, I'll tell you where", "Only an
  outline in my head", "Nothing yet: research it".

**Round 2: materials and research** (after reading what they pointed to)
- *Where are the materials?* Ask for folder paths or links (a shared drive folder, a Git
  repository, a Confluence page, a PDF, a slide deck, notebooks). Read them before going on.
- *How should I use them?* Offer: "Use them as they are", "Use them, and fill gaps with
  research (Recommended when the material is thin or older than a year)", "Research the topic;
  the material is only a starting point".

**Round 3: shape and place**
- *Format?* "Videos from slides (Recommended for most topics)", "Jupyter notebooks, and videos
  from them (Recommended for code and data topics)", "Both: notebooks and a slide deck".
  Also ask whether viewers should get the slides as a PDF (`"deck": true`).
- *How many lectures, how long?* Suggest a split from the syllabus: one lecture per topic,
  4–7 minutes each (a 30-minute course is about 6 lectures). Offer your split first.
- *Where should viewers ask questions?* "A Slack channel" (ask its name), "An email address",
  "Nowhere: just the materials".
- *Where should the project go?* "~/Desktop/Lecture Videos/<Project name> (Recommended)" or
  "Another folder". Use a short, readable project name from the topic.

## Kinds of video that fit this style

All of them are slides with a presenter, so the same scripts make them; only the shape differs.

| Kind | Shape | Length |
|---|---|---|
| Course / lecture series | per lecture: title, overview, parts with section cards, summary, resources | 4–7 min each |
| Explainer (one idea) | title, the problem, 2–3 parts, summary, resources | 3–5 min |
| Onboarding / how-to walkthrough | title, what you will be able to do, steps as parts (screenshots as `image` blocks), recap | 4–8 min |
| What's new / release update | title, overview table (before → after), one part per change, migration tips | 4–6 min |
| Code walkthrough | from a notebook or repository: each part shows code and its real output | 5–7 min |
| Talk or paper recap | title, the key claims as parts, what it means for us, links | 4–6 min |
| FAQ series | one short video per question: question, answer in 2–3 slides, where to learn more | 1–3 min each |

Not a fit: videos that need live screen recording, real people on camera, music videos,
anything not in English, or anything longer than about 15 minutes in one piece (split it).

## Materials: where they are and how to read them

- Jupyter notebooks: `python3 scripts/notebook_outline.py <notebook.ipynb>` (headings, cells,
  saved outputs, links).
- PDF: the pdf skill, or `pdftotext -layout file.pdf -` when it is installed.
- PowerPoint: the pptx skill (or unzip the .pptx and read `ppt/slides/*.xml`).
- Word: the docx skill. Markdown, text, HTML: read them directly.
- Pictures (diagrams, screenshots) can go on slides: copy them into the lecture folder and use
  an `image` block.
- Links to web pages: read them if you can fetch them; otherwise ask for an export.
Don't copy large materials into the project; note in `plan.md` where each lecture's sources are.

Code and data topics (Python, SQL, Spark, data engineering) are where this skill started: copy
code and real outputs from the notebook, trim setup lines and long tracebacks, and say code the
way a person reads it aloud (see `lecture-format.md`). For a Spark lab that runs in Docker, the
outputs come from running the notebooks there (`docker compose up -d` in its folder).

## Research

When the user wants research: search the web for the current, authoritative sources (official
docs, release notes, standards, well-known papers), prefer sources from the last year or two for
fast-moving topics, and check every fact a slide states against at least one source. Note the
sources per lecture in `plan.md`, and put the best two or three on the resources slide as `links`.
Say in the plan which facts came from research rather than from the user's material, so they can
check them.

## Formats: notebooks, slides, both

- **Slides**: `lecture.json` is the slide source; each lecture's video is built from it. With
  `"deck": true` the build also writes `<lecture>_slides.pdf` (one page per slide).
- **Notebooks**: write one notebook per lecture in `<project>/notebooks/NN_name.ipynb`: a title,
  `### 1.1 ...` headings per part, short markdown explanations and code cells. Run them so the
  outputs are real (`jupyter nbconvert --to notebook --execute --inplace <nb>` in the user's
  environment, or ask the user to run them), then build each video from its notebook. The
  resources slide lists the notebook.
- **Both**: notebooks for hands-on practice plus the PDF deck.

## The project folder and plan.md

```
<workspace>/<Project name>/          default workspace: ~/Desktop/Lecture Videos
  plan.md                            the plan and progress (below)
  notebooks/                         if the format includes notebooks
  sample/lecture.json, sample.mp4    the 20-second sample
  lectures/01_<short_name>/lecture.json, build/, 01_<short_name>.mp4, .srt, _slides.pdf
```

`plan.md`:

```markdown
# <Project name>
Topic: ... · Audience: ... · Kind: course (6 lectures, about 5 min each)
Presenter: Maya · Voice: Bella · Colours: blue · Format: slides + PDF deck · Questions: #channel on Slack
Materials: <paths or links> · Research: fill gaps (sources listed per lecture)

| # | Lecture | Goal | Sources | Status | Video |
|---|---|---|---|---|---|
| 1 | Introduction | what the course covers and why | syllabus.pdf §1 | planned | |
| 2 | ... | ... | ... | planned | |
```
Status goes planned → written → built → approved. Update it as you go, and tell the user where
the series stands after each lecture.
