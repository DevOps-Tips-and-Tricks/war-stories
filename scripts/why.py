# /// script
# requires-python = ">=3.12,<3.15"
# dependencies = ["jsonschema>=4.21", "PyYAML>=6.0", "pillow>=11"]
# ///
"""Build a WHY episode from its one YAML file.

    python scripts/why.py check                             # validate why/*.yaml (CI)
    uv run scripts/why.py lab EPISODE                       # run the lab in Docker, capture real output
    uv run scripts/why.py render EPISODE --draft            # free draft, macOS voice
    uv run --env-file .env scripts/why.py voice EPISODE 1 5 # paid ElevenLabs takes; no numbers = all beats
    uv run --env-file .env scripts/why.py render EPISODE    # final cut from the ElevenLabs takes

EPISODE is a path or an id such as 0001. Output goes to the ignored video-scripts/why-<id>/.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from validate import ROOT, Problem, check_leaked_ips, slugify

WHY_DIR = ROOT / "why"
SCHEMA_PATH = ROOT / "schema" / "why-episode.schema.json"
GAP = 0.55  # silence after each beat, as in Episode 01

# Never the maintainer's cloned voice; see docs/ELEVENLABS_VOICEOVER.md.
VOICE = {
    "model_id": "eleven_v4",
    "language_code": "en",
    "voice_settings": {"stability": 0.95, "similarity_boost": 0.95},
}
DIRECTION = "[calm, low, measured]"


# ---------------- the episode file ----------------
MARKUP_RE = re.compile(r"\{([^{}|]+)\|([^{}|]+)\}")


def parse(say: str) -> tuple[str, list[tuple[str, int, int]]]:
    """Return the spoken text and [(caption word, start char, end char)] into it."""
    spoken, words = "", []
    for token in re.findall(r"(?:\{[^{}]*\}|[^\s{])+", say):
        spoken += " " if spoken else ""
        start = len(spoken)
        spoken += MARKUP_RE.sub(r"\2", token)
        words.append((MARKUP_RE.sub(r"\1", token), start, len(spoken)))
    return spoken, words


def check(path: Path, validator: Draft202012Validator, seen: dict[str, Path]) -> list[Problem]:
    text = path.read_text(encoding="utf-8")
    problems: list[Problem] = []
    try:
        ep = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return [Problem(path, f"not valid YAML: {exc}")]
    for error in validator.iter_errors(ep):
        where = ".".join(str(p) for p in error.path) or "(root)"
        problems.append(Problem(path, f"{where}: {error.message}"))
    if problems:
        return problems

    expected = f"{ep['id']}-{slugify(ep['title'])}.yaml"
    if path.name != expected:
        problems.append(Problem(path, f"filename should be '{expected}'"))
    if ep["id"] in seen:
        problems.append(Problem(path, f"id '{ep['id']}' is already used by {seen[ep['id']].name}"))
    seen[ep["id"]] = path
    if "chapter" not in ep["beats"][0]:
        problems.append(Problem(path, "beat 1 needs a chapter; YouTube chapters must start at 0:00"))
    for n, beat in enumerate(ep["beats"], 1):
        if re.search(r"[{}|]", MARKUP_RE.sub("", beat["say"])):
            problems.append(Problem(path, f"beat {n}: broken {{shown|spoken}} markup"))
        step = beat["show"].get("run")
        if step and step not in ep["lab"]["steps"]:
            problems.append(Problem(path, f"beat {n}: no lab step '{step}'"))
    check_leaked_ips(text, path, problems)
    return problems


def check_all() -> int:
    assert parse("Use {/etc/fstab|F S tab}, now.") == (
        "Use F S tab, now.", [("Use", 0, 3), ("/etc/fstab,", 4, 12), ("now.", 13, 17)])
    validator = Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
    seen: dict[str, Path] = {}
    paths = sorted(WHY_DIR.glob("*.yaml"))
    problems = [p for path in paths for p in check(path, validator, seen)]
    for problem in problems:
        print(problem.render())
    if not problems:
        print(f"OK: {len(paths)} WHY episode(s) validated.")
    return 1 if problems else 0


def load(name: str) -> tuple[dict, Path]:
    matches = [Path(name).resolve()] if name.endswith(".yaml") else sorted(WHY_DIR.glob(f"{name}-*.yaml"))
    if len(matches) != 1:
        sys.exit(f"expected one episode for '{name}', found {len(matches)}")
    if check_all():
        sys.exit(1)
    ep = yaml.safe_load(matches[0].read_text(encoding="utf-8"))
    out = ROOT / "video-scripts" / f"why-{ep['id']}"
    out.mkdir(parents=True, exist_ok=True)
    return ep, out


# ---------------- lab ----------------
def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:12]


def run_lab(ep: dict, out: Path) -> None:
    lab = ep["lab"]
    script = ["exec 2>&1", "set -e", lab.get("setup", ""), "set +e",
              f"teardown() {{ :\n{lab.get('teardown', '')}\n}}", "trap teardown EXIT"]
    for step in lab["steps"].values():
        for command in step["run"]:
            script += [r"printf '\036'", command]
    script.append(r"printf '\036'")
    # --privileged: labs mount filesystems. Read a contributed lab before you run it.
    done = subprocess.run(["docker", "run", "--rm", "--privileged", lab["image"], "bash", "-c", "\n".join(script)],
                          stdout=subprocess.PIPE, text=True)
    outputs = done.stdout.split("\x1e")[1:-1]
    if len(outputs) != sum(len(s["run"]) for s in lab["steps"].values()):
        sys.exit(f"lab did not finish (exit {done.returncode}):\n{done.stdout}")

    captured, failed = {}, False
    for name, step in lab["steps"].items():
        lines = []
        for command in step["run"]:
            lines += [f"# {command}", *outputs.pop(0).expandtabs(8).splitlines()]
        captured[name] = lines
        shown = "\n".join(line for line in lines if not line.startswith("# "))
        print(f"--- {name}", *lines, sep="\n")
        for text in step["expect"]:
            if text not in shown:
                failed = True
                print(f"!!! '{name}' did not print: {text}")
    if failed:
        sys.exit("the lab does not prove what the episode says; nothing was saved")
    (out / "lab.json").write_text(json.dumps({"lab": digest(lab), "steps": captured}, indent=1))


def load_lab(ep: dict, out: Path) -> dict[str, list[str]]:
    path = out / "lab.json"
    saved = json.loads(path.read_text()) if path.exists() else {}
    if saved.get("lab") != digest(ep["lab"]):
        sys.exit(f"the lab changed or never ran; run: uv run scripts/why.py lab {ep['id']}")
    return saved["steps"]


# ---------------- voice ----------------
def voice_id() -> str:
    return os.environ.get("ELEVENLABS_VOICE_ID") or sys.exit("set ELEVENLABS_VOICE_ID in .env to a stock ElevenLabs voice")


def take_path(out: Path, spoken: str, draft: bool) -> Path:
    """Takes are named by content, so an edit only replaces the beat that changed."""
    if draft:
        return out / "takes" / f"draft-{digest(spoken)}.aiff"
    return out / "takes" / f"{digest([spoken, VOICE, DIRECTION, voice_id()])}.mp3"


def speak(ep: dict, out: Path, numbers: list[int]) -> None:
    key = os.environ.get("ELEVENLABS_API_KEY") or sys.exit("set ELEVENLABS_API_KEY (uv run --env-file .env ...)")
    spoken = [parse(b["say"])[0] for b in ep["beats"]]
    if any(not 1 <= n <= len(spoken) for n in numbers):
        sys.exit(f"beats are 1 to {len(spoken)}")
    (out / "takes").mkdir(exist_ok=True)
    for n in numbers or range(1, len(spoken) + 1):
        text, path = spoken[n - 1], take_path(out, spoken[n - 1], draft=False)
        if path.exists():
            print(f"beat {n}: kept {path.name}")
            continue
        body = {**VOICE, "text": f"{DIRECTION} {text}"}
        if n > 1:
            body["previous_text"] = spoken[n - 2]
        if n < len(spoken):
            body["next_text"] = spoken[n]
        request = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id()}/with-timestamps?output_format=mp3_44100_128",
            data=json.dumps(body).encode(),
            headers={"xi-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                take = json.load(response)
        except urllib.error.HTTPError as exc:
            sys.exit(f"beat {n}: ElevenLabs answered {exc.code}: {exc.read().decode()[:400]}")
        # The delivery direction is not spoken; drop its characters from the timing.
        chars = take["alignment"]
        skip = "".join(chars["characters"]).find(text)
        if skip < 0:
            sys.exit(f"beat {n}: the alignment does not contain the spoken text")
        window = slice(skip, skip + len(text))
        path.with_suffix(".json").write_text(json.dumps({
            "start": chars["character_start_times_seconds"][window],
            "end": chars["character_end_times_seconds"][window]}))
        path.write_bytes(base64.b64decode(take["audio_base64"]))
        print(f"beat {n}: {path}")


def beat_audio(ep: dict, out: Path, draft: bool) -> tuple[bytes, list[float], list[tuple[str, float, float]]]:
    """Return 48 kHz mono PCM, the start of each beat plus the end, and timed caption words."""
    pcm, starts, words = b"", [0.0], []
    for n, beat in enumerate(ep["beats"], 1):
        spoken, tokens = parse(beat["say"])
        path = take_path(out, spoken, draft)
        if not path.exists():
            if not draft:
                sys.exit(f"beat {n} has no take; run: uv run --env-file .env scripts/why.py voice {ep['id']} {n}")
            path.parent.mkdir(exist_ok=True)
            subprocess.run(["say", "-v", "Daniel", "-o", str(path), spoken], check=True)
        audio = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "48000", "-"],
                               capture_output=True, check=True).stdout
        length = len(audio) / 96000
        if draft:  # macOS gives no timing; spread the characters evenly
            step = length / len(spoken)
            timing = {"start": [i * step for i in range(len(spoken))], "end": [(i + 1) * step for i in range(len(spoken))]}
        else:
            timing = json.loads(path.with_suffix(".json").read_text())
        words += [(w, starts[-1] + timing["start"][a], starts[-1] + timing["end"][b - 1]) for w, a, b in tokens]
        pcm += audio + bytes(2 * round(48000 * (GAP + beat.get("hold", 0))))
        starts.append(len(pcm) / 96000)
    return pcm, starts, words


# ---------------- picture ----------------
W, H = 1920, 1080
GROUND, PANEL, RULE, TERMINAL = "#0A111D", "#111A2A", "#1F2A3E", "#070C15"
INK, DIM, DESC, ACCENT, HOT = "#F5EEE2", "#76829B", "#C8CEDC", "#EC9A46", "#2D2A2D"


def frame(beat: dict, chapter: str, steps: dict[str, list[str]]):
    from PIL import Image, ImageDraw, ImageFont

    def mono(size, bold=False):
        name = "JetBrainsMono-Bold.ttf" if bold else "JetBrainsMono-Medium.ttf"
        return ImageFont.truetype(str(Path.home() / "Library/Fonts" / name), size)

    def sans(size):
        font = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", size)
        font.set_variation_by_axes([100, 28, 400, 650])
        return font

    show = beat["show"]
    image = Image.new("RGB", (W, H), GROUND)
    draw = ImageDraw.Draw(image)
    draw.text((96, 72), "THE WHY BEHIND IT", ACCENT, mono(26, True))
    draw.text((1824, 72), chapter, DIM, mono(26), anchor="ra")

    top = 150
    if "card" in show:
        lines, title = show.get("lines", []), ""
        for word in show["card"].split():
            wider = f"{title} {word}".strip()
            title = wider if draw.textlength(wider.split("\n")[-1], sans(76)) <= 1720 else f"{title}\n{word}"
        top = 310 + 100 * title.count("\n")
    elif "code" in show:
        lines = show["code"].rstrip("\n").split("\n")
    else:
        lines = steps[show["run"]]
    # The largest type that fits; too much text is an error, not small print.
    longest = max(map(len, lines), default=0)
    size = next((s for s in range(56, 25, -2)
                 if mono(s).getlength("M") * longest <= 1632 and s * 1.65 * len(lines) <= 960 - top - 80), None)
    if size is None:
        sys.exit(f"does not fit on screen: {show}")
    pitch = size * 1.65
    shift = max(0, (960 - top - 80 - pitch * len(lines)) / 2)  # centre the block vertically
    if "card" in show:
        draw.multiline_text((96, 150 + shift), title, INK, sans(76), spacing=18)
    if not lines:
        return image
    top += shift
    box = (96, top, 1824, top + pitch * len(lines) + 80)
    draw.rounded_rectangle(box, 20, TERMINAL if "run" in show else PANEL, RULE, 2)
    for i, line in enumerate(lines):
        y = top + 40 + pitch * (i + 0.5)
        hot = any(text in line for text in show.get("highlight", []))
        if hot:
            draw.rounded_rectangle((116, y - pitch / 2 + 2, 1804, y + pitch / 2 - 2), 10, HOT)
            draw.rectangle((116, y - pitch / 2 + 2, 122, y + pitch / 2 - 2), ACCENT)
        typed = line.startswith("# ")
        draw.text((144, y), line, INK if hot or typed else DIM if "run" in show else DESC, mono(size, hot or typed), anchor="lm")
    if "run" in show:
        draw.text((96, 1010), "real output from the lab in the repository", DIM, mono(22))
    return image


# ---------------- output ----------------
def clock(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def captions(words: list[tuple[str, float, float]]) -> str:
    cues, current = [], []
    for word in words:
        current.append(word)
        if word[0][-1] in ".?!" or len(current) == 9:
            cues.append(current)
            current = []
    if current:
        cues.append(current)
    return "\n".join(f"{i}\n{clock(c[0][1])} --> {clock(c[-1][2])}\n{' '.join(w[0] for w in c)}\n"
                     for i, c in enumerate(cues, 1))


def render(ep: dict, out: Path, draft: bool) -> None:
    steps = load_lab(ep, out)
    pcm, starts, words = beat_audio(ep, out, draft)
    frames = out / "frames"
    frames.mkdir(exist_ok=True)
    chapter, chapters, playlist = "", [], []
    for n, beat in enumerate(ep["beats"], 1):
        if "chapter" in beat:
            chapter = beat["chapter"]
            chapters.append(f"{int(starts[n - 1]) // 60}:{int(starts[n - 1]) % 60:02} {chapter}")
        frame(beat, chapter, steps).save(frames / f"{n:02}.png")
        playlist += [f"file '{n:02}.png'", f"duration {starts[n] - starts[n - 1]:.6f}"]
    playlist.append(playlist[-2])  # the concat demuxer ignores the last duration without this
    (frames / "list.txt").write_text("\n".join(playlist) + "\n")

    with wave.open(str(out / "narration.wav"), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(48000)
        audio.writeframes(pcm)
    name = "draft" if draft else "final"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", str(frames / "list.txt"),
                    "-i", str(out / "narration.wav"), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-vf", "fps=30,tpad=stop_mode=clone:stop_duration=15",  # hold the last frame; -t cuts it
                    "-c:v", "libx264", "-tune", "stillimage", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{starts[-1]:.3f}",
                    "-movflags", "+faststart", str(out / f"{name}.mp4")], check=True)
    (out / f"{name}.srt").write_text(captions(words), encoding="utf-8")
    yt = ep["youtube"]
    (out / f"{name}-youtube.txt").write_text("\n".join([
        yt["title"], "", yt["description"].strip(), "", *chapters, "", "Sources:", *ep["sources"], "",
        "Tags: " + ", ".join(yt["tags"])]) + "\n", encoding="utf-8")
    print(f"{out / name}.mp4  {starts[-1]:.1f}s, {len(ep['beats'])} beats")


def main() -> int:
    match sys.argv[1:]:
        case ["check"]:
            return check_all()
        case ["lab", name]:
            run_lab(*load(name))
        case ["voice", name, *numbers] if all(n.isdigit() for n in numbers):
            speak(*load(name), [int(n) for n in numbers])
        case ["render", name]:
            render(*load(name), draft=False)
        case ["render", name, "--draft"]:
            render(*load(name), draft=True)
        case _:
            sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
