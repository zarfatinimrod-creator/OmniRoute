"""SFX previews: the full preview reel (every sound once, name + live waveform), the 30 s highlight
reel, the spectrogram sheet (ffmpeg showspectrumpic) and 1920x1080 category sheets for store pages."""

import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from . import audio_io as aio
from . import fonts
from . import sfx_recipes as sr

BG = (18, 20, 23)
FG = (232, 228, 220)
DIM = (150, 146, 140)
ACCENT = (224, 160, 64)
GAP_S = 0.4
CARD_S = 1.5
W, H = 1920, 1080


def _mono(x):
    return x if x.ndim == 1 else x.mean(axis=1)


def _stereo(x):
    return np.stack([x, x], axis=1) if x.ndim == 1 else x


# ---------------------------------------------------------------- small pictures (numpy)

def _palette(t):
    stops = np.array([[10, 10, 16], [58, 24, 92], [168, 52, 84], [236, 128, 40], [252, 232, 140]], float)
    t = np.clip(t, 0, 1) * (len(stops) - 1)
    i = np.minimum(t.astype(int), len(stops) - 2)
    f = (t - i)[..., None]
    return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8)


def spectro_image(x, w, h, n_fft=1024, hop=128, floor_db=-90.0):
    m = _mono(x)
    if len(m) < n_fft:
        m = np.concatenate([m, np.zeros(n_fft - len(m))])
    win = np.hanning(n_fft)
    frames = np.lib.stride_tricks.sliding_window_view(m, n_fft)[::hop] * win
    spec = np.abs(np.fft.rfft(frames, axis=1)).T + 1e-9
    db = 20 * np.log10(spec / spec.max())
    t = np.clip((db - floor_db) / -floor_db, 0, 1)
    # log-frequency rows from 40 Hz to 20 kHz
    freqs = np.fft.rfftfreq(n_fft, 1 / aio.SR)
    rows = np.geomspace(40, 20000, h)[::-1]
    idx = np.clip(np.searchsorted(freqs, rows), 0, len(freqs) - 1)
    img = _palette(t[idx])
    return Image.fromarray(img).resize((w, h), Image.BILINEAR)


def wave_image(x, w, h, colour=ACCENT, bg=BG):
    m = _mono(x)
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    cols = np.array_split(m, w)
    mid = h / 2
    for i, c in enumerate(cols):
        if len(c) == 0:
            continue
        lo, hi = float(c.min()), float(c.max())
        d.line([(i, mid - hi * mid * 0.95), (i, mid - lo * mid * 0.95)], fill=colour)
    return img


def sound_tile(x, label, w, h):
    f = fonts.font(max(12, h // 9), "Medium")
    tile = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(tile)
    d.text((6, 3), label, font=f, fill=FG)
    top = h // 7 + 4
    wave_h = (h - top) // 3
    tile.paste(wave_image(x, w - 12, wave_h), (6, top))
    tile.paste(spectro_image(x, w - 12, h - top - wave_h - 8), (6, top + wave_h + 2))
    return tile


def category_sheet(rows, path, title, cols=4):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((60, 36), title, font=fonts.font(48, "SemiBold"), fill=FG)
    n = len(rows)
    rws = (n + cols - 1) // cols
    tw = (W - 120 - (cols - 1) * 16) // cols
    th = min(200, (H - 150 - (rws - 1) * 14) // max(rws, 1))
    for i, r in enumerate(rows):
        x, _sr_, _c, _s = aio.read_wav(r["wav"])
        t = sound_tile(x, r["file"], tw, th)
        img.paste(t, (60 + (i % cols) * (tw + 16), 130 + (i // cols) * (th + 14)))
    img.save(path, optimize=True)
    return path


# ---------------------------------------------------------------- ffmpeg spectrogram sheet

def spectrogram_sheet(rows, path, work_dir, cols=10, tw=300, th=110):
    os.makedirs(work_dir, exist_ok=True)
    label_h = 22
    n = len(rows)
    rws = (n + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 10) + 10, rws * (th + label_h + 10) + 70), BG)
    d = ImageDraw.Draw(sheet)
    d.text((12, 16), f"Spectrograms of all {n} sounds (ffmpeg showspectrumpic, log frequency)",
           font=fonts.font(30, "SemiBold"), fill=FG)
    f = fonts.font(14, "Medium")
    for i, r in enumerate(rows):
        tmp = os.path.join(work_dir, f"spec_{i:03d}.png")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", r["wav"], "-lavfi",
                        f"showspectrumpic=s={tw}x{th}:legend=0:fscale=log:color=magma:mode=combined",
                        tmp], check=True)
        im = Image.open(tmp).convert("RGB").resize((tw, th))
        x0 = 10 + (i % cols) * (tw + 10)
        y0 = 70 + (i // cols) * (th + label_h + 10)
        d.text((x0, y0), r["file"][4:], font=f, fill=DIM)
        sheet.paste(im, (x0, y0 + label_h))
        os.remove(tmp)
    sheet.save(path, optimize=True)
    return path


# ---------------------------------------------------------------- reels

def _frame_sound(r, index, total, path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((80, 60), "SYNTH GAME SFX", font=fonts.font(28, "SemiBold"), fill=DIM)
    d.text((W - 80, 60), f"{index} / {total}", font=fonts.font(28, "Medium"), fill=DIM, anchor="ra")
    d.text((80, 170), sr.CATEGORY_TITLES[r["category"]].upper(), font=fonts.font(34, "SemiBold"), fill=ACCENT)
    d.text((80, 230), r["file"] + ".wav", font=fonts.font(72, "SemiBold"), fill=FG)
    d.text((80, 340), r["description"], font=fonts.font(36), fill=DIM)
    ch = "stereo" if r["channels"] == 2 else "mono"
    d.text((80, 400), f"{r['duration_s']:.2f} s  ·  {ch}  ·  48 kHz 24-bit WAV + OGG", font=fonts.font(30),
           fill=DIM)
    d.line([(80, 1000), (W - 80, 1000)], fill=(40, 43, 48), width=2)
    img.save(path)


def _frame_card(title, sub, path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W / 2, H / 2 - 40), title, font=fonts.font(96, "SemiBold"), fill=FG, anchor="mm")
    d.text((W / 2, H / 2 + 60), sub, font=fonts.font(40), fill=ACCENT, anchor="mm")
    img.save(path)


def _render(segments, audio, out_mp4, work_dir, wave=True):
    """segments: [(png_path, seconds)], audio: stereo float array with the same total length."""
    wav = os.path.join(work_dir, "reel_audio.wav")
    aio.write_wav24(wav, audio)
    lst = os.path.join(work_dir, "reel_list.txt")
    with open(lst, "w") as fh:
        for p, dur in segments:
            fh.write(f"file '{os.path.basename(p)}'\nduration {dur:.6f}\n")
        fh.write(f"file '{os.path.basename(segments[-1][0])}'\n")
    filt = "[0:v]fps=30,format=rgba[bg];"
    if wave:
        filt += ("[1:a]showwaves=s=1760x480:mode=cline:rate=30:scale=sqrt:draw=full:colors=0xF0B050,format=rgba[wv];"
                 "[bg][wv]overlay=80:500:format=auto,format=yuv420p[v]")
    else:
        filt += "[bg]format=yuv420p[v]"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
           "-i", wav, "-filter_complex", filt, "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset",
           "medium", "-crf", "31", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "192k", "-ar",
           "48000", "-movflags", "+faststart", "-map_metadata", "-1", "-shortest", out_mp4]
    subprocess.run(cmd, check=True, cwd=work_dir)
    os.remove(wav)
    os.remove(lst)


def preview_reel(rows, out_mp4, work_dir):
    """Every sound once: category title card (CARD_S), then each sound + GAP_S of silence.
    Returns the expected duration in seconds."""
    os.makedirs(work_dir, exist_ok=True)
    segs, parts = [], []
    by_cat = {}
    for r in rows:
        by_cat.setdefault(r["category"], []).append(r)
    k = 0
    total = len(rows)
    for ci, (cat, rs) in enumerate(by_cat.items()):
        card = os.path.join(work_dir, f"card_{ci:02d}.png")
        _frame_card(sr.CATEGORY_TITLES[cat], f"{len(rs)} sounds", card)
        segs.append((card, CARD_S))
        parts.append(np.zeros((int(round(CARD_S * aio.SR)), 2)))
        for r in rs:
            k += 1
            x, _s, _c, _w = aio.read_wav(r["wav"])
            x = _stereo(x)
            gap = np.zeros((int(round(GAP_S * aio.SR)), 2))
            seg = np.vstack([x, gap])
            fp = os.path.join(work_dir, f"s_{k:03d}.png")
            _frame_sound(r, k, total, fp)
            segs.append((fp, len(seg) / aio.SR))
            parts.append(seg)
    audio = np.vstack(parts)
    _render(segs, audio, out_mp4, work_dir)
    for p, _d in segs:
        if os.path.exists(p):
            os.remove(p)
    return len(audio) / aio.SR


HIGHLIGHT = [
    "sfx_ui_click_soft_01", "sfx_ui_confirm_chime_01", "sfx_ui_notify_bell_02", "sfx_ui_error_buzz_01",
    "sfx_pickup_coin_01", "sfx_pickup_coin_03", "sfx_pickup_gem_01", "sfx_pickup_heart_01",
    "sfx_jump_jump_01", "sfx_jump_jump_spring_01", "sfx_jump_land_hard_01",
    "sfx_hit_punch_01", "sfx_hit_sword_01", "sfx_hit_critical_01",
    "sfx_whoosh_fast_01", "sfx_whoosh_sword_01",
    "sfx_laser_laser_01", "sfx_laser_blaster_01",
    "sfx_magic_cast_01", "sfx_magic_heal_01", "sfx_magic_teleport_01",
    "sfx_power_powerup_01", "sfx_power_levelup_01",
    "sfx_explosion_small_01", "sfx_explosion_large_01",
]


def highlight_reel(rows, out_mp4, work_dir, total_s=30.0, gap_s=0.25):
    os.makedirs(work_dir, exist_ok=True)
    by = {r["file"]: r for r in rows}
    picks = [by[s] for s in HIGHLIGHT if s in by]
    segs, parts, used = [], [], 0
    n_total = int(round(total_s * aio.SR))
    for i, r in enumerate(picks):
        x, _s, _c, _w = aio.read_wav(r["wav"])
        seg = np.vstack([_stereo(x), np.zeros((int(round(gap_s * aio.SR)), 2))])
        if used + len(seg) > n_total:
            break
        fp = os.path.join(work_dir, f"h_{i:03d}.png")
        _frame_sound(r, i + 1, len(picks), fp)
        segs.append((fp, len(seg) / aio.SR))
        parts.append(seg)
        used += len(seg)
    pad = n_total - used
    end = os.path.join(work_dir, "h_end.png")
    _frame_card("Synth Game SFX", "100 sounds  ·  WAV + OGG", end)
    segs.append((end, pad / aio.SR))
    parts.append(np.zeros((pad, 2)))
    _render(segs, np.vstack(parts), out_mp4, work_dir)
    for p, _d in segs:
        if os.path.exists(p):
            os.remove(p)
    return total_s


def probe(path):
    """(width, height, duration_s, has_audio) of a video file via ffprobe."""
    import json
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                        "-of", "json", path], capture_output=True, text=True, check=True)
    j = json.loads(p.stdout)
    v = [s for s in j["streams"] if s["codec_type"] == "video"]
    a = [s for s in j["streams"] if s["codec_type"] == "audio"]
    return (v[0]["width"] if v else 0, v[0]["height"] if v else 0, float(j["format"]["duration"]), bool(a))
