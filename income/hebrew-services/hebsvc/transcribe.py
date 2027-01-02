"""Optional speech-to-text into SRT cues with faster-whisper (MIT licence).

Default model: ivrit-ai/whisper-large-v3-turbo-ct2 (Apache-2.0), a Hebrew fine-tune of
Whisper large-v3-turbo converted for CTranslate2, run on CPU with int8 weights. The model
(about 1.6 GB) is downloaded from huggingface.co on first use. Any object with a
faster-whisper style .transcribe(path, **options) -> (segments, info) method can be passed
as `model`, which is how the tests run with no network and no model.

The transcript is a draft: a person listens and corrects it before it is used.
"""

from __future__ import annotations

from . import srt

DEFAULT_MODEL = "ivrit-ai/whisper-large-v3-turbo-ct2"


def load_model(name: str = DEFAULT_MODEL, device: str = "cpu", compute_type: str = "int8", cpu_threads: int = 0):
    from faster_whisper import WhisperModel  # imported here so the rest of the package needs no extra library

    return WhisperModel(name, device=device, compute_type=compute_type, cpu_threads=cpu_threads)


def load_audio(path: str, sample_rate: int = 16000):
    """Decode any audio or video file to 16 kHz mono float32 with the ffmpeg binary.

    faster-whisper can decode files itself through PyAV, but some PyAV builds do not match
    the faster-whisper version; ffmpeg avoids that. Arguments go as a list (no shell)."""
    import subprocess

    import numpy as np

    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(sample_rate), "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def transcribe(audio_path: str, model=None, language: str = "he", beam_size: int = 5, vad_filter: bool = True,
               model_name: str = DEFAULT_MODEL, decode: bool = True) -> tuple[list[srt.Cue], dict]:
    """Return (cues, info). Each Whisper segment becomes one cue; long segments are wrapped
    to two lines and then checked with srt.validate like any other subtitle file.
    decode=False hands the path to the model unchanged (used by the tests' fake model)."""
    if model is None:
        model = load_model(model_name)
    audio = load_audio(audio_path) if decode else audio_path
    segments, info = model.transcribe(audio, language=language, beam_size=beam_size, vad_filter=vad_filter)
    cues = []
    for seg in segments:
        text = (seg.text or "").strip()
        if not text:
            continue
        start, end = int(round(seg.start * 1000)), int(round(seg.end * 1000))
        if end <= start:
            end = start + 500
        cues.append(srt.Cue(len(cues) + 1, start, end, srt.wrap_text(text)))
    meta = {
        "language": getattr(info, "language", language),
        "language_probability": round(float(getattr(info, "language_probability", 0.0) or 0.0), 3),
        "duration_s": round(float(getattr(info, "duration", 0.0) or 0.0), 2),
        "segments": len(cues),
    }
    return cues, meta


def model_host_reachable(timeout: float = 5.0, name: str = DEFAULT_MODEL) -> bool:
    """True if huggingface.co answers for the model page (used by the CLI before a download)."""
    import urllib.request

    try:
        with urllib.request.urlopen(f"https://huggingface.co/api/models/{name}", timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001 - any network failure means "not reachable"
        return False
