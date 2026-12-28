---
name: open-montage
description: Plan and produce a complete video with OpenMontage, the local agentic production pipeline (explainers, documentary montage, motion graphics, talking-head edits, reference-driven videos). Use when the user names OpenMontage or asks for an end-to-end produced video, not for a single ffmpeg edit.
---

# OpenMontage

OpenMontage is a separate AGPL-3.0 application, so it is not vendored here. Its
checkout lives in the git-ignored `video-scripts/OpenMontage`.

1. If that directory is missing, run from the repository root:
   `git clone --depth 1 https://github.com/OpenMontageInc/OpenMontage.git video-scripts/OpenMontage`
2. If it has no `.venv`, ask the user before running `make setup` there; it
   installs Python and Node dependencies.
3. Work from that directory. Read its `AGENT_GUIDE.md` first and follow it.

This repository's `AGENTS.md` wins where the two differ: ElevenLabs is for
voiceover only, and video is created and rendered locally.
