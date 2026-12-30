# Voiceover

**The maintainer records every voiceover.** Since 2026-12-30 no published video
uses a generated voice: no clone, no ElevenLabs, no other text to speech. The
Episode 01 Short and long-form pilot were made with a clone before that date. If
either gets a new cut, the maintainer records it.

## Record a WHY episode

1. Run `uv run scripts/why.py script 0001`. It writes the text for each beat to
   `video-scripts/why-0001/script.txt`.
2. Record one file per beat and save it as `video-scripts/why-0001/voice/01.m4a`,
   `02.m4a` and so on. Any format `ffmpeg` can read works.
3. Leave a short silence at each end. The render trims it and adds the same gap
   after every beat. Use the same room, microphone and distance for all beats.
4. Run `uv run scripts/why.py render 0001`. The picture follows the length of each
   recording. To change one beat, replace only its file.
5. Watch the cut at normal speed. The captions spread the words evenly over each
   beat, so check them where you pause in the middle of one.

## Put a real camera take between narrated scenes

For the long-form pilot, a generated voice explained the demo, then the
scene froze for the maintainer’s live teaching point. Record and time the
camera clip first. Render the hold to match that clip, then shift the
remaining captions by the inserted duration. Keep the pause’s narration
track silent so the camera audio has the floor. Match the camera clip’s
loudness to the narration, with noise reduction or voice enhancement limited to the
camera clip if needed. Listen across both joins.

The pilot exported an FCPXML timeline for Final Cut Pro. The CapCut handoff
provided three rendered clips and a separate SRT shifted for the hold.
Place the camera overlay over the middle clip. The detailed handoff is local at
`video-scripts/0001-long-pilot/CAPCUT.md`.

## Episode 01 files

`video-scripts/0001-short/` holds the Episode 01 production files. Do not run its
`voice.py speak`, which uses the retired clone. The pilot reads its own script
via `BEATS_FILE` and keeps separate `BEATS_DIR` and `OUT_DIR` paths.
