"""Render the sound recipes to mastered WAV (48 kHz, 24-bit) + OGG and measure them."""

import os
import re
import subprocess
import zlib

import numpy as np

from . import audio_io as aio
from . import sfx_recipes as sr


def sound_rng(seed, stem):
    return np.random.default_rng([int(seed), zlib.crc32(stem.encode())])


def render(entry, seed):
    cat, name, var, _desc, fn, kw = entry
    stem = sr.file_stem(cat, name, var)
    x = fn(sound_rng(seed, stem), var, **kw)
    y = aio.master(np.asarray(x, dtype=np.float64), sr.TARGETS[cat])
    return stem, y


def ffmpeg_measure(path):
    """Max momentary loudness (file padded with 1 s silence) and true peak, via ffmpeg."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-v", "verbose", "-i", path, "-af",
           "apad=pad_dur=1,ebur128=peak=true:framelog=verbose", "-f", "null", "-"]
    p = subprocess.run(cmd, capture_output=True, text=True, check=True)
    txt = p.stderr
    ms = [float(v) for v in re.findall(r"\bM:\s*(-?\d+(?:\.\d+)?)", txt)]
    tp = re.findall(r"True peak:\s*\n\s*Peak:\s*(-?\d+(?:\.\d+)?|-inf)", txt)
    return (max(ms) if ms else -120.0), (float(tp[-1]) if tp and tp[-1] != "-inf" else -120.0)


def encode_ogg(wav_path, ogg_path, quality=6, extra=None):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", wav_path,
           "-fflags", "+bitexact", "-flags:a", "+bitexact", "-map_metadata", "-1",
           "-c:a", "libvorbis", "-q:a", str(quality), "-ar", "48000"]
    if extra:
        cmd += extra
    cmd.append(ogg_path)
    subprocess.run(cmd, check=True)


def ogg_duration(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                        "default=nw=1:nk=1", path], capture_output=True, text=True, check=True)
    return float(p.stdout.strip())


def build_sound(entry, seed, wav_dir, ogg_dir):
    cat, name, var, desc, _fn, _kw = entry
    stem, y = render(entry, seed)
    os.makedirs(os.path.join(wav_dir, cat), exist_ok=True)
    os.makedirs(os.path.join(ogg_dir, cat), exist_ok=True)
    wav = os.path.join(wav_dir, cat, stem + ".wav")
    ogg = os.path.join(ogg_dir, cat, stem + ".ogg")
    aio.write_wav24(wav, y)
    encode_ogg(wav, ogg)
    m, tp = ffmpeg_measure(wav)
    ch = 1 if y.ndim == 1 else y.shape[1]
    return {
        "file": stem,
        "category": cat,
        "description": desc,
        "channels": ch,
        "duration_s": round(len(y) / aio.SR, 3),
        "peak_dbfs": round(float(aio.db(np.abs(y).max())), 2),
        "true_peak_dbtp": round(tp, 2),
        "m_max_lufs": round(m, 2),
        "wav": wav,
        "ogg": ogg,
    }


def _job(args):
    entry_idx, seed, wav_dir, ogg_dir = args
    return build_sound(sr.SOUNDS[entry_idx], seed, wav_dir, ogg_dir)


def build_all(seed, wav_dir, ogg_dir, workers=3, only=None):
    from concurrent.futures import ProcessPoolExecutor
    idx = [i for i, e in enumerate(sr.SOUNDS) if not only or sr.file_stem(e[0], e[1], e[2]) in only]
    jobs = [(i, seed, wav_dir, ogg_dir) for i in idx]
    if workers <= 1:
        return [_job(j) for j in jobs]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(_job, jobs))
