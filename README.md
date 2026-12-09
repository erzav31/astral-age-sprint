# Astral Age: 60 Seconds, 8 Shots, 1 Hooded Traveller

[![repo size](https://img.shields.io/github/repo-size/erzav31/astral-age-sprint)](https://github.com/erzav31/astral-age-sprint)
[![last commit](https://img.shields.io/github/last-commit/erzav31/astral-age-sprint)](https://github.com/erzav31/astral-age-sprint/commits/main)
[![license](https://img.shields.io/github/license/erzav31/astral-age-sprint)](https://github.com/erzav31/astral-age-sprint/blob/main/LICENSE)

Entry for [Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) — a 60-second vertical pilot for an 80s New Age space magic fantasy series, made entirely by its own program.

## What it is

- **60 seconds, 8 shots, 1 hooded traveller** — the traveller appears in the
  first shot and returns in the last, holding the star.
- Nebula skies, a ringed planet, chrome pyramid, glowing sigil portal,
  crystal field, shooting stars, orbiting chrome rings, and a golden doorway.
- Original characters, visuals and audio only — nothing borrowed, no real
  people, no stock footage, no existing music or art.

## How it was made

`generate_video.py` renders all 720 frames procedurally with numpy + PIL
(deterministic — two runs produce byte-identical video) and pipes them to
ffmpeg; the synth-pad soundtrack is four sine layers mixed in ffmpeg.
`keyframes.jpg` is the 8-still sheet made from `video.mp4` with the exact
commands from the competition kit. `main.py` (standard library only) copies
`keyframes.jpg` to `/output/entry.png`.

## Files

- `video.mp4` — the 60 s vertical pilot (720×1280, H.264 + AAC, 3.6 MB)
- `keyframes.jpg` — the 8-still sheet (1004×886) the judge sees
- `generate_video.py` — the program that made the video
- `main.py` — hands in the sheet
