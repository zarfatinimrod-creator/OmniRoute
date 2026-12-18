"""Script -> finished video.  Python plans (verify, voice, timeline, mix); a small
Node script drives headless Chromium frame by frame; ffmpeg encodes."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

from . import audio, metadata, timeline
from .schema import load_script
from .verify import verify

HERE = Path(__file__).resolve().parent
PLAYER = HERE / "web" / "player.html"
FRAMES_JS = HERE / "render_frames.cjs"
DEFAULT_FONT_DIR = "/usr/share/fonts/opentype/inter"
FONT_FILES = {"500": "Inter-Medium.otf", "700": "Inter-Bold.otf",
              "800": "Inter-ExtraBold.otf", "900": "Inter-Black.otf"}
AAC_PRIMING = 1024  # samples the AAC encoder puts in front; without an edit list they play


class RenderError(RuntimeError):
    pass


def load_config(path=None) -> dict:
    path = Path(path) if path else HERE.parent / "config.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _need(tool: str) -> str:
    found = shutil.which(tool)
    if not found:
        raise RenderError(f"'{tool}' is not installed or not on PATH")
    return found


def plan(script_path, cfg: dict, tts) -> dict:
    """Everything the page and the mixer need, with the puzzle verified first."""
    script = load_script(script_path)
    verification = verify(script)          # raises PuzzleError: the build stops here
    end_card = cfg.get("end_card", timeline.DEFAULT_END_CARD)
    lines = timeline.narration(script, end_card)
    clips = [tts.synth(line["say"]) for line in lines]
    tl = timeline.build(script, lines, [len(c) / audio.SR for c in clips])
    font_dir = Path(cfg.get("font_dir") or DEFAULT_FONT_DIR)
    fonts = {w: str(font_dir / name) for w, name in FONT_FILES.items()}
    missing = [p for p in fonts.values() if not Path(p).is_file()]
    if missing:
        raise RenderError(f"font file not found: {missing[0]} (pass --font-dir)")
    payload = {
        "script": script, "verify": verification, "timeline": tl, "fonts": fonts,
        "config": {"channel_name": cfg["channel_name"], "end_card": end_card,
                   "end_lines": timeline.END_CARDS[end_card]["lines"],
                   "format_name": metadata.FORMAT_NAMES[script["format"]]},
    }
    return {"script": script, "verify": verification, "timeline": tl, "clips": clips,
            "payload": payload, "end_card": end_card}


def _wav_for_encoder(path: Path, mono: np.ndarray) -> None:
    shifted = np.concatenate((mono[AAC_PRIMING:], np.zeros(AAC_PRIMING, dtype=np.float32)))
    audio.write_wav(path, shifted)


def measure_loudness(media: Path) -> dict:
    """Integrated loudness (LUFS) and true peak (dBTP) as ffmpeg's loudnorm reports them."""
    run = subprocess.run([_need("ffmpeg"), "-hide_banner", "-nostats", "-i", str(media), "-vn",
                          "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True)
    found = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", run.stderr)
    if not found:
        raise RenderError("could not measure loudness: " + run.stderr[-300:])
    data = json.loads(found.group(0))
    return {"lufs": float(data["input_i"]), "true_peak": float(data["input_tp"])}


def _encode_audio(wav: Path, m4a: Path) -> None:
    subprocess.run([_need("ffmpeg"), "-v", "error", "-y", "-i", str(wav), "-c:a", "aac",
                    "-b:a", "192k", "-ar", "48000", "-ac", "2", str(m4a)], check=True)


def master_audio(mono: np.ndarray, work: Path, stem: str) -> tuple[Path, dict]:
    """Master, encode to AAC, measure the ENCODED audio, correct if needed."""
    gain, ceiling = 0.0, audio.CEILING_DB
    wav, m4a = work / f"{stem}.wav", work / f"{stem}.m4a"
    for _ in range(4):
        _wav_for_encoder(wav, audio.master(mono, ceiling_db=ceiling, gain_db=gain))
        _encode_audio(wav, m4a)
        got = measure_loudness(m4a)
        if abs(got["lufs"] - audio.TARGET_LUFS) <= 0.7 and got["true_peak"] <= -1.2:
            return m4a, got
        gain += audio.TARGET_LUFS - got["lufs"]
        if got["true_peak"] > -1.2:
            ceiling -= got["true_peak"] + 1.5
    raise RenderError(f"audio did not settle at the loudness target: {got}")


def _node_cmd(payload_path: Path, extra: list[str]) -> list[str]:
    return [_need("node"), str(FRAMES_JS), str(PLAYER), str(payload_path), *extra]


def frames_to_png(payload: dict, work: Path, frame_numbers: list[int], png_dir: Path) -> dict:
    """Render chosen frames to PNG files; returns {frame: md5}.  For review and tests."""
    work.mkdir(parents=True, exist_ok=True)
    png_dir.mkdir(parents=True, exist_ok=True)
    payload_path = work / f"{payload['script']['id']}.payload.json"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")
    run = subprocess.run(_node_cmd(payload_path, ["--frames", ",".join(map(str, frame_numbers)),
                                                   "--png-dir", str(png_dir)]),
                         capture_output=True, text=True)
    if run.returncode != 0:
        raise RenderError("frame renderer failed: " + run.stderr[-800:])
    return json.loads(run.stdout)


def _ask_page(payload: dict, work: Path, frame_numbers: list[int], mode: str) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    payload_path = work / f"{payload['script']['id']}.payload.json"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")
    run = subprocess.run(_node_cmd(payload_path, ["--frames", ",".join(map(str, frame_numbers)),
                                                   mode]), capture_output=True, text=True)
    if run.returncode != 0:
        raise RenderError(f"page query {mode} failed: " + run.stderr[-800:])
    return json.loads(run.stdout)


def audit_text(payload: dict, work: Path, every: int = 15) -> dict:
    """Ask the page, for a sample of frames, which text leaves the safe area.
    Returns {frame: [{"text", "box"}]}; empty means every sampled frame is clean.
    The end card is skipped while it slides in (0.6 s)."""
    tl = payload["timeline"]
    end = tl["phases"]["end"]["t0"]
    numbers = [n for n in range(0, tl["frames"], every)
               if not end <= n / tl["fps"] < end + 0.6]
    return _ask_page(payload, work, numbers, "--audit")


def probe(payload: dict, work: Path, frame_numbers: list[int]) -> dict:
    """Numbers a scene exposes for tests, per frame (the balance scene: the tilt of each beam)."""
    return _ask_page(payload, work, frame_numbers, "--probe")


def contact_sheet(video: Path, tl: dict, out_png: Path) -> list[float]:
    """Five frames side by side: 0.5 s, mid-question, mid-countdown, reveal + 1 s, end card."""
    ph = tl["phases"]
    times = [0.5, (ph["question"]["t0"] + ph["question"]["t1"]) / 2,
             (ph["countdown"]["t0"] + ph["countdown"]["t1"]) / 2, ph["reveal"]["t0"] + 1.0,
             ph["end"]["t0"] + (ph["end"]["t1"] - ph["end"]["t0"]) * 0.7]
    cmd = [_need("ffmpeg"), "-v", "error", "-y"]
    for t in times:
        cmd += ["-ss", f"{t:.3f}", "-i", str(video)]
    scale = "".join(f"[{i}:v]scale=432:768[s{i}];" for i in range(5))
    cmd += ["-filter_complex", scale + "".join(f"[s{i}]" for i in range(5)) + "hstack=inputs=5",
            "-frames:v", "1", str(out_png)]
    subprocess.run(cmd, check=True)
    return times


FOLDER_NOTE = "README.txt"
FOLDER_NOTES = {
    "no-books": "Upload these. books/ only after a book link is on the channel page.\n",
    "books": "Do NOT upload these yet. Their end card says 'Puzzle books: link on our channel "
             "page', so they wait until the channel page really has a book link.\n",
}


def write_folder_note(out_dir, end_card: str) -> Path:
    """One line in the output folder that says whether its videos may be uploaded now."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    note = out_dir / FOLDER_NOTE
    note.write_text(FOLDER_NOTES[end_card], encoding="utf-8")
    return note


def render(script_path, out_dir, cfg: dict, tts, work_dir=None, log=print) -> dict:
    out_dir = Path(out_dir)
    work = Path(work_dir) if work_dir else out_dir / ".work"
    out_dir.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)

    p = plan(script_path, cfg, tts)
    script, tl = p["script"], p["timeline"]
    stem = script["id"]
    log(f"[{stem}] verified: answer {p['verify']['answer']!r} is the only solution; "
        f"{tl['duration']:.2f} s, {tl['frames']} frames")

    outside = audit_text(p["payload"], work)
    if outside:
        frame, items = next(iter(outside.items()))
        raise RenderError(f"[{stem}] text outside the safe area at frame {frame}: {items[:3]}")

    mono = audio.mix(tl, p["clips"], seed=script["seed"])
    m4a, loud = master_audio(mono, work, stem)

    payload_path = work / f"{stem}.payload.json"
    payload_path.write_text(json.dumps(p["payload"]), encoding="utf-8")
    video = out_dir / f"{stem}.mp4"
    node = subprocess.Popen(_node_cmd(payload_path, []), stdout=subprocess.PIPE)
    ffmpeg = subprocess.Popen([
        _need("ffmpeg"), "-v", "error", "-y",
        "-f", "image2pipe", "-framerate", str(tl["fps"]), "-c:v", "png", "-i", "-",
        "-i", str(m4a),
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-r", str(tl["fps"]), "-b:v", "8M", "-maxrate", "10M", "-bufsize", "16M",
        "-g", str(2 * tl["fps"]), "-bf", "0",
        # one encoder thread: x264's bitrate control depends on thread timing, so with
        # several threads the same frames give a slightly different file on every run
        "-threads", "1",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-color_range", "tv",
        "-c:a", "copy", "-frames:v", str(tl["frames"]),
        "-movflags", "+faststart", "-use_editlist", "0", "-map_metadata", "-1",
        str(video)], stdin=node.stdout)
    node.stdout.close()
    if ffmpeg.wait() != 0 or node.wait() != 0:
        raise RenderError(f"[{stem}] rendering failed (node {node.returncode}, "
                          f"ffmpeg {ffmpeg.returncode})")

    (out_dir / f"{stem}.txt").write_text(metadata.build(script, p["end_card"]), encoding="utf-8")
    record = dict(p["verify"], duration_s=tl["duration"], frames=tl["frames"],
                  end_card=p["end_card"], loudness=loud, phases=tl["phases"],
                  channel_name=cfg["channel_name"],
                  spoken=[{"t0": l["t0"], "t1": l["t1"], "say": l["say"]} for l in tl["lines"]])
    (out_dir / f"{stem}.verify.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    contact_sheet(video, tl, out_dir / f"{stem}_sheet.png")
    log(f"[{stem}] wrote {video.name} ({video.stat().st_size / 1e6:.1f} MB), "
        f"{loud['lufs']:.1f} LUFS, peak {loud['true_peak']:.1f} dBTP")
    return {"video": video, "timeline": tl, "verify": p["verify"], "loudness": loud}
