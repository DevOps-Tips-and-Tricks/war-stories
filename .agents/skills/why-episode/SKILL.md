---
name: why-episode
description: Write, change or produce an episode of "The WHY behind it", the YouTube series that explains the reason behind a rule engineers already follow (fstab UUID, mount options, and so on). Use when the user names a rule, setting or habit to explain, asks for a WHY episode, or wants to edit, voice or render a file in why/.
---

# WHY episode

One YAML file in `why/` is the whole episode. You write the file; `scripts/why.py`
makes the video. Start from the newest file in `why/` and use
`schema/why-episode.schema.json` for the fields.

## 1. Answer four questions before you write

If you cannot answer one, research it or tell the user. Do not write around it.

1. **rule**: what does everyone already do?
2. **why**: which mechanism makes the rule right? One sentence.
3. **limits**: where does the rule stop working?
4. **move**: what idea stays true on a different stack?

One episode covers one why. If the answer needs two mechanisms, propose two episodes.

## 2. Prove it in the lab

- Break the rule on purpose. The best break is silent: a wrong result with exit code 0.
- `setup` and `teardown` are not shown. Every `run` line is shown as typed.
- `expect` holds the text that proves the narration. A lab that does not print it fails.
- The container is privileged and shares the Docker host's kernel. Refuse to start if
  a resource is in use, and remove only what the lab made.
- If something stands in for the real thing (loop devices for disks), say so in a beat.

Run `uv run scripts/why.py lab ID` until it passes. Write the beats after that.

## 3. Write the beats

Order: the rule, the question (with a `hold` of 2 to 3 seconds), the break, the
mechanism, the fix, the limits, a check the viewer can run, the move, the next episode.

- One beat is one idea and one picture. Two ideas are two beats.
- `show` is one of `card`, `code` or `run`. Use `run` when the lab can show it.
  Repeat a `run` with a different `highlight` to move the viewer's eye.
- Write for the ear: short sentences, common words, no idioms. Many viewers have
  English as a second language.
- Use `{shown|spoken}` for anything a voice reads badly: `{/etc/fstab|F S tab}`.
- Write `say` as a `>-` block. Plain YAML breaks on `{` and `: `.
- Start a `chapter` at beat 1 and at each turn. Keep chapters over 10 seconds.
- Read `stories/0001-*/channel-mental-models.md` for how to name the move.

## 4. Produce

1. `python scripts/why.py check`
2. `uv run scripts/why.py render ID --draft`, then look at every PNG in
   `video-scripts/why-ID/frames/`. Show the draft to the user.
3. Use a stock ElevenLabs voice, never the maintainer's cloned voice. If
   `ELEVENLABS_VOICE_ID` is not in `.env`, ask the user to choose one.
   ElevenLabs costs money. After the user accepts the script, generate two beats:
   `uv run --env-file .env scripts/why.py voice ID 1 5`. Let the user judge the voice.
4. After they accept it, run `voice ID` with no numbers, then
   `uv run --env-file .env scripts/why.py render ID`.
   An edited beat gets a new take; unchanged beats keep theirs.
5. Give the user the MP4, the SRT and `final-youtube.txt`. Remind them
   to check YouTube's altered-content question. They upload it.
6. Update the series table in `README.md`.
