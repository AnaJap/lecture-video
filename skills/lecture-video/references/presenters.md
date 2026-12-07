# Presenters and voices (Part 3)

## The cast that comes with the skill

Pictures in the skill's `characters/` folder, details in its `cast.json`, whose order is the catalog order. All are 3D animated-film
style, head and shoulders, facing the camera, on a plain light grey background.

| name | look | usual voice |
|---|---|---|
| ana | long wavy brown hair, pink hoodie | Heart |
| mariami | long black hair, yellow clip, denim jacket over a yellow tee | Sarah |
| zakaria | short dark hair, full beard, grey hoodie | Puck |
| keti | long straight black hair, black blazer, gold necklace | Emma |
| anna | long wavy brown hair, beige cable-knit sweater | Heart |
| chloe | platinum bob, freckles, denim jacket | Emma |
| elena | chestnut layered hair, terracotta linen blouse | Sarah |
| maya | wavy brown bob, round glasses, cream cable-knit sweater | Bella |
| nia | natural curly afro, olive utility jacket | Bella |
| priya | long dark wavy hair, mustard turtleneck | Heart |
| aris | dark curls, stubble, sage linen shirt | Fable |
| david | salt-and-pepper hair, grey beard, navy quarter-zip | George |
| kenji | swept-back black hair, green overshirt | Puck |
| marcus | short fade, full beard, charcoal bomber jacket | Michael |
| mateo | dark wavy hair, stubble, rust corduroy jacket | Fenrir |

`python3 scripts/cast.py` lists them all (the user's own too) and whether each is prepared.
`python3 scripts/gallery.py presenters` draws the numbered gallery picture.

## Voices

Only these nine Kokoro voices (all English, all installed by `setup.py install`); any presenter can
use any of them. Don't create, clone or download other voices.

| key | voice | |
|---|---|---|
| kokoro_heart | Heart | female, American, warm |
| kokoro_bella | Bella | female, American, bright |
| kokoro_sarah | Sarah | female, American, calm |
| kokoro_emma | Emma | female, British |
| kokoro_michael | Michael | male, American, warm |
| kokoro_fenrir | Fenrir | male, American, deeper |
| kokoro_puck | Puck | male, American, lively |
| kokoro_george | George | male, British |
| kokoro_fable | Fable | male, British, storyteller |

`python3 scripts/gallery.py voices female` (or `male`, or nothing for all 9) makes the voice tour
(each voice introduces itself); the voices offered match the presenter's gender.

## A new character

When no presenter fits, the user makes one in Gemini (gemini.google.com, an image model such as
"Nano Banana"). Tell them, step by step:

1. **Attach the style picture first**: `maya.webp` from the skill's `characters/` folder (give the
   full path: `<skill folder>/characters/maya.webp`). It sets the style, framing, light and
   background, so the new character matches the cast.
2. **For a character based on a real person**, also attach one clear photo of that person: facing
   the camera, good light, eyes open, nothing covering the face. Only with that person's consent,
   and only for videos they agree to.
3. **Use one of the prompts below**, filled in.
4. **Check the result** against the list below; if it is off, ask Gemini in the same chat:
   "Same picture, but facing the camera with the mouth closed." (fixes a turned head, an open
   mouth, hair over the eyes)
5. **Save it** as `<name>.png` (lowercase, no spaces: the file name is the presenter's name) in
   the user's characters folder, `engine.CHARACTERS`, by default
   `~/Desktop/Lecture Videos/characters/` (create the folder if it is not there). `python3
   scripts/engine.py` prints the exact path.
6. Tell Claude it is saved. Claude then gives it a label, gender, usual voice and description in
   `cast.json` in that folder (`{"name": {"label": .., "gender": .., "voice": .., "about": ..}}`),
   prepares it, and makes a short talking clip to check (next section).

A picture animates well when:
- the face looks straight at the camera; head and shoulders, centred, square, 1024 px or more;
- the mouth is closed (a gentle smile) and both eyes are open with the whites visible;
- no hair, hand or thick frame covers the eyes or mouth (thin glasses are fine, as on Maya);
- the background is plain light grey; clothes plain: no logos, brand names or slogans.

### Prompt: a new character

```
Create a new character in exactly the same 3D animated-film style, framing, lighting and plain light grey background as the attached picture. Head and shoulders, centred, facing the camera, square. Mouth closed in a gentle smile, both eyes open, nothing covering the face. Plain clothes without logos or text. <Name>: <who, age>, <hair>, <one or two details>, <clothes>.
```
Example ending: `Kenji: Japanese man, late 20s, textured black hair swept back, clean-shaven, forest-green overshirt over a black t-shirt.`

### Prompt: a character from a person's photo

Attach the person's photo first, then `maya.webp`:
```
Turn the person in the first picture into a character in exactly the same 3D animated-film style, framing, lighting and plain light grey background as the second picture. Keep what makes them recognisable: face shape, eye colour, eyebrows, skin tone, hair colour and hairstyle, beard if any. Head and shoulders, centred, facing the camera, square. Mouth closed in a gentle smile, both eyes open, nothing covering the face. Plain clothes without logos or text: <a soft knit sweater / a denim jacket / ...>.
```

## Bringing it to life (Claude does this)

```bash
python3 scripts/cast.py                         # the new name should be listed, "(own)"
"<video python>" scripts/picture/talk.py <name> "<project>/<name>_talk_test.mp4"   # engine.VIDEO_PY
```
`talk.py` prepares the picture once (about 3 s: square 1024 px, face points and cut-out from Apple
Vision on a Mac or MediaPipe on Windows, then the eyelid, lip and brow lines), then speaks one line in the character's usual voice
(`--voice` to try another). Look at a few frames (`ffmpeg -ss 2 -i clip.mp4 -frames:v 1 f.png`):
the mouth opens between the lips (not under a moustache), blinks close the eyes fully, brows
lift in one piece. Then send the clip to the user.

If preparing fails ("cannot be animated well"), read `rig_debug.png` in the presenter's cache
folder (`cast.layers(name)`): green upper lid, red lower lid, cyan iris, yellow lip line. The usual
fix is a better picture (see the list above); ask the user for that rather than tuning the code
for one picture.
