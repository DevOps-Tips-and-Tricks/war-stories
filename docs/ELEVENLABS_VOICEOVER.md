# ElevenLabs voiceover

**Do not use the maintainer’s cloned voice.** The maintainer retired it on
2026-12-30. Use a stock ElevenLabs voice that the maintainer has chosen by ear.
The Episode 01 Short and long-form pilot were made with the clone before that
date. Do not make new takes with it.

## Set the voice

1. The maintainer chooses a stock voice in the ElevenLabs voice library.
2. Put its ID in the ignored repo-root `.env` as `ELEVENLABS_VOICE_ID`, beside
   `ELEVENLABS_API_KEY`.
3. Generate one or two beats first. Include a line with commands and a line
   with a contrast the voice needs to land. Generate the rest once the
   maintainer accepts them.

`scripts/why.py` holds the model, the voice settings and the delivery direction
for the WHY series. They have not been tested with a stock voice yet, so judge
them on the first takes. Measured pitch and speaking rate did not predict which
voice sounded right in Episode 01; listening did.

## Generate in beats and cut to the audio

1. **Write for the ear.** Use short sentences and preserve the technical
   meaning in each beat. Keep the text that ElevenLabs reads separate from the
   caption spelling. The local script uses `{display|spoken}`, for example
   `{df|D F}`, `{du|D U}`, `{rm|R M}` and
   `{lsof +L1|L S O F, plus L one}`.
2. **Save each take with its timestamps.** The generation script requests
   audio and character alignment together and passes the neighbouring beats
   as context. It saves a matching MP3 and alignment JSON per beat. It
   locates the spoken text in the returned alignment and drops the delivery
   tag’s characters so the caption offsets match the script.
3. **Check the spoken output.** Listen for command names, stress and any
   audible delivery tag. Transcribing the six Short beats back with
   ElevenLabs Scribe gave us a second check on the intended words. The
   selected takes matched the narration, and the tag stayed out of the
   transcript. Give edited beats new audio and alignment together.
4. **Join the final takes before rendering.** The join step measures each MP3
   with `ffprobe`, inserts 0.55 seconds of silence between beats, and writes
   the 48 kHz mono `narration.wav` and `words.json`. Use those actual word and
   beat times for captions, terminal highlights and animation. Word count put
   the Short narration at roughly 56 seconds. The selected narration was
   68.4 seconds. Regenerate the timing file and affected visuals if a take
   changes length.
5. **Check the rendered cut.** Inspect frames at known word times and review
   the mix at normal playback speed. The Short’s commands use their literal
   spelling on screen, and captions sit above the Shorts controls. The
   Episode 01 mix measured about −15.9 LUFS with a −1.5 dBTP peak in the
   production check. The episode’s publishing notes record the decision to
   select YouTube’s altered-content setting for this cut.

## Put a real camera take between narrated scenes

For the long-form pilot, the generated voice explained the demo, then the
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

## Where the Mac workflow lives

- `scripts/why.py` generates and joins the takes for the WHY series.
- `video-scripts/0001-short/` holds the Episode 01 production files. Its
  `voice.py` and `voice_id.txt` use the retired clone, so do not run
  `voice.py speak` there. `voice.py join` and `render3.py` only reuse the
  existing takes.
- The pilot supplies its own script via `BEATS_FILE` and uses separate
  `BEATS_DIR` and `OUT_DIR` paths. Its renderer reads the matching
  `narration.wav` and `words.json`.
- Keep the API key and voice ID in `.env`. Keep takes, alignment files and video
  masters in the ignored production workspace.
