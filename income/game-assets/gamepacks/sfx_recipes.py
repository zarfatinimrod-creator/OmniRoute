"""The 100 sound recipes of "Synth Game SFX". Each recipe is a function (rng, v) -> signal
(mono (n,) or stereo (n, 2)); v is the variation number (1, 2, ...) and changes pitch,
timing and timbre so numbered variations are related but not copies."""

import numpy as np

from . import synth as sy
from .synth import SR, n_of, tvec, note


# ---------------------------------------------------------------- UI

def click_soft(rng, v):
    # v1: short soft click; v2: rounder click with a longer body
    d = (0.045, 0.09)[v - 1]
    t = tvec(d)
    f = (2200, 1700)[v - 1]
    body = np.sin(2 * np.pi * f * t) * np.exp(-t / (0.009, 0.022)[v - 1])
    tick = sy.fft_filter(sy.white(n_of(d), rng), lo=2500, hi=9000) * np.exp(-t / 0.0015)
    return 0.6 * body + 0.35 * tick


def click_wood(rng, v):
    # v1: a light pre-tap then the knock; v2: knock-knock
    def knock(f, dec):
        d = 0.07
        t = tvec(d)
        modes = (np.sin(2 * np.pi * f * t) * np.exp(-t / dec) + 0.5 * np.sin(2 * np.pi * f * 2.31 * t) * np.exp(-t / (dec / 2)))
        burst = sy.fft_filter(sy.white(n_of(d), rng), lo=800, hi=4000) * np.exp(-t / 0.003)
        return 0.7 * modes + 0.4 * burst
    if v == 1:
        return sy.place(0.1, (0, 0.35 * knock(1400, 0.004)), (0.016, knock(1000, 0.012)))
    return sy.place(0.16, (0, knock(1180, 0.01)), (0.075, 0.75 * knock(1180, 0.01)))


def click_glass(rng, v):
    # v1: glassy click with a short ring; v2: higher, with a long ring
    d = (0.16, 0.45)[v - 1]
    t = tvec(d)
    base = (3400, 4300)[v - 1]
    dec0 = (0.045, 0.2)[v - 1]
    out = np.zeros_like(t)
    for r, a, k in ((1.0, 1.0, 1.0), (1.51, 0.5, 0.7), (2.37, 0.3, 0.5)):
        out += a * np.sin(2 * np.pi * base * r * t) * np.exp(-t / (dec0 * k))
    return out


def click_mech(rng, v):
    d = 0.09
    a = sy.fft_filter(sy.white(n_of(0.012), rng), lo=1500, hi=7000) * sy.env_exp(0.012, 0.01)
    b = sy.fft_filter(sy.white(n_of(0.02), rng), lo=900, hi=5000) * sy.env_exp(0.02, 0.018)
    ring = np.sin(2 * np.pi * (1900 + 200 * v) * tvec(0.03)) * sy.env_exp(0.03, 0.02)
    gap = 0.028 + 0.008 * v
    return sy.place(d, (0, a), (gap, sy.add(0.8 * b, 0.25 * ring)))


def tick(rng, v):
    # v1: one tiny tick; v2: three quick ticks, higher
    def one(f):
        d = 0.04
        t = tvec(d)
        return (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.0025) + 0.12 * np.sin(2 * np.pi * f * 0.5 * t) * np.exp(-t / 0.007)
                + 0.15 * sy.fft_filter(sy.white(n_of(d), rng), lo=3000) * np.exp(-t / 0.001))
    if v == 1:
        return one(1900)
    return sy.place(0.1, (0, one(2300)), (0.028, 0.8 * one(2300)), (0.056, 0.65 * one(2300)))


def hover(rng, v):
    # v1: quick blip; v2: slower swell
    d = (0.06, 0.13)[v - 1]
    f = sy.sweep(d, (940, 1100)[v - 1], (1340, 1500)[v - 1])
    e = sy.env_points(d, [(0, 0), (0.008, 1), (d, 0)]) if v == 1 else sy.env_points(d, [(0, 0), (0.07, 1), (d, 0)])
    return sy.triangle(f) * e


def confirm_chime(rng, v):
    # v1: two notes; v2: three notes
    names = (("C6", "G6"), ("E6", "G#6", "B6"))[v - 1]
    gap = (0.07, 0.06)[v - 1]
    parts = []
    for i, nm in enumerate(names):
        last = i == len(names) - 1
        b = sy.bell(note(nm), 0.38 if last else 0.3, 0.34 if last else 0.22, ratios=(1.0, 2.0, 3.0), amps=(1.0, 0.25, 0.08))
        parts.append((i * gap, (1.0 if last else 0.8) * b))
    return sy.place(0.46, *parts)


def confirm_blip(rng, v):
    # v1: two staccato steps; v2: three faster steps, lower
    if v == 1:
        d = 0.14
        f = sy.steps(d, [note("A5"), note("E6")], 0.06)
        e = sy.env_points(d, [(0, 0), (0.003, 1), (0.045, 0.8), (0.05, 0), (0.06, 0), (0.063, 1), (0.11, 0.6), (0.14, 0)])
    else:
        d = 0.15
        f = sy.steps(d, [note("D5"), note("A5"), note("D6")], 0.04)
        e = sy.env_points(d, [(0, 0), (0.003, 1), (0.03, 0.8), (0.034, 0), (0.04, 0), (0.043, 1), (0.07, 0.8),
                              (0.074, 0), (0.08, 0), (0.083, 1), (0.15, 0)])
    return sy.square(f, 12) * e * 0.8


def confirm_ok(rng, v):
    freqs = [note("C5"), note("E5"), note("G5"), note("C6")]
    parts = []
    for i, f in enumerate(freqs):
        parts.append((i * 0.045, sy.fm(np.full(n_of(0.25), f), 2.0, 1.2 * sy.env_exp(0.25, 0.15)) * sy.env_exp(0.25, 0.22)))
    return sy.place(0.42, *parts)


def back(rng, v):
    # v1: legato falling two notes; v2: one slower falling glide, lower
    d = (0.18, 0.26)[v - 1]
    if v == 1:
        f = sy.steps(d, [note("G5"), note("D5")], 0.06)
        e = sy.env_points(d, [(0, 0), (0.004, 1), (0.06, 0.8), (0.18, 0)])
    else:
        f = sy.sweep(d, note("E5"), note("A4"))
        e = sy.env_points(d, [(0, 0), (0.03, 1), (0.12, 0.9), (d, 0)])
    return sy.triangle(f) * e


def cancel(rng, v):
    d = 0.16
    f = sy.sweep(d, 900, 420)
    e = sy.env_points(d, [(0, 0), (0.005, 1), (0.16, 0)], curve=1.5)
    return (sy.sine(f) + 0.3 * sy.sine(f * 2)) * e


def error_buzz(rng, v):
    # v1: two buzzes; v2: three shorter buzzes, higher
    d = (0.32, 0.36)[v - 1]
    f = (180, 230)[v - 1]
    tone = sy.square(np.full(n_of(d), f), 25) * 0.6 + 0.4 * sy.saw(np.full(n_of(d), f * 1.01), 25)
    if v == 1:
        gate = sy.env_points(d, [(0, 0), (0.005, 1), (0.11, 1), (0.13, 0), (0.17, 0), (0.175, 1), (0.29, 1), (0.32, 0)])
    else:
        gate = sy.env_points(d, [(0, 0), (0.004, 1), (0.07, 1), (0.08, 0), (0.12, 0), (0.124, 1), (0.19, 1),
                                 (0.2, 0), (0.24, 0), (0.244, 1), (0.34, 1), (0.36, 0)])
    return sy.fft_filter(tone, hi=3500) * gate


def deny(rng, v):
    # v1: two-tone deny; v2: two dull thuds
    d = 0.3
    if v == 1:
        f = sy.steps(d, [note("E4"), note("D#4")], 0.12)
        e = sy.env_points(d, [(0, 0), (0.005, 1), (0.11, 0.7), (0.125, 0.2), (0.13, 1), (0.3, 0)])
        return sy.fft_filter(sy.square(f, 15), hi=2500) * e
    def thud(dd):
        t = tvec(dd)
        th = np.sin(sy.phase_of(sy.sweep(dd, 140, 60))) * np.exp(-t / 0.04)
        low = sy.triangle(np.full(n_of(dd), note("A3"))) * sy.env_points(dd, [(0, 0), (0.01, 0.5), (dd, 0)])
        return 0.8 * th + 0.6 * low
    return sy.place(0.36, (0, thud(0.14)), (0.16, 0.85 * thud(0.2)))


def notify_bell(rng, v):
    if v == 1:
        return sy.bell(note("A6"), 0.47, 0.6, ratios=(1.0, 2.0, 2.76, 5.4), amps=(1.0, 0.3, 0.2, 0.06))
    a = sy.bell(note("E6"), 0.3, 0.26, ratios=(1.0, 2.0, 2.76), amps=(1.0, 0.3, 0.15))
    b = sy.bell(note("A6"), 0.34, 0.3, ratios=(1.0, 2.0, 2.76), amps=(1.0, 0.3, 0.15))
    return sy.place(0.46, (0, 0.8 * a), (0.12, b))


def notify_pop(rng, v):
    # two bubble pops, the second one higher
    def pop(d, f0, f1):
        return sy.sine(sy.sweep(d, f0, f1, "fast")) * sy.env_points(d, [(0, 0), (0.008, 1), (d, 0)])
    return sy.place(0.11, (0, 0.6 * pop(0.04, 380, 1300)), (0.05, pop(0.055, 480, 1800)))


def toggle(rng, v, up=True):
    # on: a click, then a rising tone; off: a short falling tone, then a firm latch click
    if up:
        click = sy.fft_filter(sy.white(n_of(0.012), rng), lo=2000, hi=8000) * sy.env_exp(0.012, 0.01)
        tone = sy.sine(sy.sweep(0.1, 600, 1100)) * sy.env_points(0.1, [(0, 0), (0.005, 1), (0.1, 0)])
        return sy.place(0.13, (0, 1.2 * click), (0.006, 0.8 * tone))
    t = tvec(0.03)
    latch = (sy.fft_filter(sy.white(n_of(0.03), rng), lo=1200, hi=6000) * np.exp(-t / 0.006)
             + 0.8 * np.sin(2 * np.pi * 900 * t) * np.exp(-t / 0.012))
    tone = sy.sine(sy.sweep(0.05, 1100, 600)) * sy.env_points(0.05, [(0, 0), (0.03, 1), (0.05, 0.2)])
    return sy.place(0.1, (0, 0.35 * tone), (0.05, 1.3 * latch))


def toggle_switch(rng, v):
    a = click_mech(rng, 2)
    b = click_mech(rng, 1)
    return sy.place(0.2, (0, a), (0.1, 0.7 * b))


# ---------------------------------------------------------------- coins and pickups

def coin(rng, v):
    # v1 classic; v2 soft and short; v3 higher with a small echo; v4 lower with a long ring
    pairs = [("B5", "E6"), ("A5", "E6"), ("C6", "G6"), ("G5", "D6")]
    f1, f2 = (note(p) for p in pairs[v - 1])
    d = (0.5, 0.26, 0.2, 0.9)[v - 1]
    step = (0.07, 0.05, 0.06, 0.08)[v - 1]
    f = sy.steps(d, [f1, f2], step)
    tone = sy.square(f, 14) if v in (1, 3) else sy.additive(f, [(1, 1.0), (2, 0.35), (3, 0.2), (4, 0.1)])
    if v == 4:
        e = sy.env_points(d, [(0, 0), (0.003, 1), (0.08, 0.95), (d, 0)], curve=1.0)
    else:
        e = sy.env_points(d, [(0, 0), (0.003, 1), (0.07 if v != 2 else 0.05, 0.9), (d, 0)], curve=(2.0, 2.6, 2.0)[min(v, 3) - 1])
    out = tone * e * 0.8
    if v == 3:
        echo = sy.square(np.full(n_of(0.25), f2), 14) * sy.env_points(0.25, [(0, 0), (0.003, 0.75), (0.25, 0)], curve=2.0)
        out = sy.place(0.5, (0, out), (0.21, echo * 0.8))
    return out


def gem(rng, v):
    # v1: four quick notes; v2: three slower notes, lower, with a long last ring
    if v == 1:
        base = [note("E6"), note("G#6"), note("B6"), note("E7")]
        parts = [(i * 0.04, sy.bell(f, 0.5, 0.4, ratios=(1.0, 2.0, 4.1), amps=(1.0, 0.3, 0.1))) for i, f in enumerate(base)]
        return sy.place(0.7, *parts) * 0.7
    base = [note("D6"), note("A6"), note("D7")]
    parts = [(i * 0.085, sy.bell(f, 0.9 if i == 2 else 0.3, 0.85 if i == 2 else 0.22, ratios=(1.0, 2.0, 4.1), amps=(1.0, 0.3, 0.1)))
             for i, f in enumerate(base)]
    return sy.place(1.1, *parts) * 0.7


def pickup_item(rng, v):
    # v1: one smooth rise; v2: two quick rising steps, higher
    d = (0.22, 0.24)[v - 1]
    vib = 1 + 0.02 * np.sin(2 * np.pi * 30 * tvec(d))
    if v == 1:
        f = sy.sweep(d, 650, 2100)
        e = sy.env_points(d, [(0, 0), (0.005, 1), (0.15, 0.7), (d, 0)])
    else:
        f = np.concatenate([sy.sweep(0.1, 800, 1500), sy.sweep(d - 0.1, 1200, 2400)])[:n_of(d)]
        e = sy.env_points(d, [(0, 0), (0.004, 1), (0.08, 0.6), (0.095, 0), (0.12, 0), (0.124, 1), (d, 0)], curve=1.4)
    return sy.triangle(f * vib) * e


def pickup_heart(rng, v):
    a = sy.additive(np.full(n_of(0.3), note("E5")), [(1, 1), (2, 0.3), (3, 0.1)]) * sy.env_exp(0.3, 0.28, 0.01)
    b = sy.additive(np.full(n_of(0.45), note("A5")), [(1, 1), (2, 0.3), (3, 0.1)]) * sy.env_exp(0.45, 0.4, 0.01)
    return sy.place(0.6, (0, 0.8 * a), (0.1, b))


def key_jingle(rng, v):
    parts = []
    for i in range(5):
        f = rng.uniform(2800, 5200)
        parts.append((i * 0.045 + rng.uniform(0, 0.01), sy.bell(f, 0.25, 0.18, ratios=(1.0, 1.73, 2.9), amps=(1.0, 0.6, 0.3)) * rng.uniform(0.5, 1.0)))
    return sy.place(0.5, *parts)


def collect_star(rng, v):
    seq = [note(n) for n in ("C6", "E6", "G6", "C7", "E7")]
    parts = [(i * 0.05, sy.square(np.full(n_of(0.12), f), 10) * sy.env_exp(0.12, 0.11)) for i, f in enumerate(seq)]
    dry = sy.place(0.45, *parts) * 0.6
    sh = sy.fft_filter(sy.white(n_of(0.45), rng), lo=6000) * sy.env_points(0.45, [(0, 0), (0.05, 0.2), (0.45, 0)])
    return dry + sh * 0.3


def pickup_ammo(rng, v):
    a = click_mech(rng, 1)
    b = click_wood(rng, 2) * 0.7
    return sy.place(0.25, (0, a), (0.12, b))


# ---------------------------------------------------------------- jump and land

def jump(rng, v):
    d = (0.22, 0.28, 0.18)[v - 1]
    f0, f1 = ((200, 700), (160, 520), (300, 950))[v - 1]
    f = sy.sweep(d, f0, f1)
    e = sy.env_points(d, [(0, 0), (0.004, 1), (d * 0.7, 0.7), (d, 0)])
    tone = sy.square(f, 20) if v != 2 else sy.triangle(f)
    return sy.fft_filter(tone, hi=5000) * e * 0.8


def jump_double(rng, v):
    a = jump(rng, 3) * 0.8
    b = jump(rng, 1)
    return sy.place(0.36, (0, a), (0.12, b))


def jump_spring(rng, v):
    d = 0.5
    t = tvec(d)
    f = sy.sweep(d, 180, 420) * (1 + 0.12 * np.sin(2 * np.pi * 14 * t) * np.exp(-t / 0.25))
    e = sy.env_points(d, [(0, 0), (0.005, 1), (d, 0)], curve=1.6)
    return sy.fm(f, 1.0, 1.5 * np.exp(-t / 0.2)) * e


def land(rng, v, kind="soft"):
    if kind == "soft":
        d = 0.16
        t = tvec(d)
        thump = np.sin(sy.phase_of(sy.sweep(d, 110, 50))) * np.exp(-t / 0.035)
        dust = sy.fft_filter(sy.white(n_of(d), rng), lo=200, hi=1800) * np.exp(-t / 0.025)
        return 0.9 * thump + 0.35 * dust
    if kind == "hard":
        d = 0.35
        t = tvec(d)
        thump = np.sin(sy.phase_of(sy.sweep(d, 140, 45))) * np.exp(-t / 0.07)
        crunch = sy.fft_filter(sy.white(n_of(d), rng), lo=300, hi=4500) * np.exp(-t / 0.05)
        debris = sy.fft_filter(sy.crackle(n_of(d), rng, 120, 0.003), lo=1500) * np.exp(-t / 0.12)
        return sy.saturate(0.9 * thump + 0.5 * crunch + 0.6 * debris, 1.5)
    d = 0.7
    t = tvec(d)
    clank = sy.bell(620, d, 1.0, ratios=(1.0, 1.59, 2.31, 3.17), amps=(1.0, 0.7, 0.5, 0.3))
    thump = np.sin(sy.phase_of(sy.sweep(d, 120, 55))) * np.exp(-t / 0.04)
    bounce = sy.bell(660, 0.4, 0.5, ratios=(1.0, 1.59, 2.31), amps=(1.0, 0.6, 0.4))
    return sy.place(d, (0, 0.6 * clank + 0.7 * thump), (0.13, 0.45 * bounce))


# ---------------------------------------------------------------- hits and hurt

def hit_punch(rng, v):
    # v1 punch; v2 heavier with a longer body; v3 snappier and short
    d = (0.25, 0.4, 0.15)[v - 1]
    t = tvec(d)
    f0 = (160, 120, 200)[v - 1]
    body_dec = (0.05, 0.085, 0.018)[v - 1]
    body = np.sin(sy.phase_of(sy.sweep(d, f0, 45, "fast"))) * np.exp(-t / body_dec)
    crack = sy.fft_filter(sy.white(n_of(d), rng), lo=900, hi=6000) * np.exp(-t / (0.011, 0.014, 0.005)[v - 1])
    return sy.saturate(1.0 * body + 0.7 * crack, 2.0)


def hit_sword(rng, v):
    # v1: clash with a long ring; v2: lower clash, a short scrape, then the ring
    if v == 1:
        d = 1.0
        t = tvec(d)
        ring = sy.bell(1250, d, 1.6, ratios=(1.0, 1.41, 2.17, 2.91, 3.83), amps=(1.0, 0.7, 0.5, 0.35, 0.2))
        scrape = sy.fft_filter(sy.white(n_of(d), rng), lo=2500, hi=9000) * np.exp(-t / 0.02)
        return 0.7 * ring + 0.6 * scrape
    d = 0.8
    t = tvec(d)
    ring = sy.bell(980, d, 0.9, ratios=(1.0, 1.41, 2.17, 2.91, 3.83), amps=(1.0, 0.7, 0.5, 0.35, 0.2))
    slide = sy.svf(sy.white(n_of(d), rng), sy.sweep(d, 6000, 2500), 2.0, "bp")
    slide = slide * sy.env_points(d, [(0, 0), (0.01, 1), (0.5, 0.8), (0.62, 0), (d, 0)])
    hit = sy.fft_filter(sy.white(n_of(d), rng), lo=2000, hi=9000) * np.exp(-t / 0.01)
    return 0.45 * ring + 0.9 * slide + 0.6 * hit


def hit_blunt(rng, v):
    # a wooden bonk and a small bounce; v2 lower, with a later bounce
    def bonk(f, d=0.2):
        t = tvec(d)
        knock = (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.03) + 0.4 * np.sin(2 * np.pi * f * 2.6 * t) * np.exp(-t / 0.015))
        thump = np.sin(sy.phase_of(sy.sweep(d, 150, 60))) * np.exp(-t / 0.035)
        clack = sy.fft_filter(sy.white(n_of(d), rng), lo=1000, hi=5000) * np.exp(-t / 0.004)
        return 0.7 * knock + 0.6 * thump + 0.4 * clack
    f = (420, 300)[v - 1]
    gap = (0.075, 0.14)[v - 1]
    return sy.place(gap + 0.2, (0, bonk(f)), (gap, (0.45, 0.6)[v - 1] * bonk(f * 1.06, 0.15)))


def hurt(rng, v):
    # v1 falling square; v2 buzzier saw; v3 two short stutters
    if v == 3:
        def blip(dd, f0):
            t = tvec(dd)
            f = sy.sweep(dd, f0, f0 * 0.6) * (1 + 0.06 * np.sin(2 * np.pi * 40 * t))
            return sy.fft_filter(sy.square(f, 18), hi=4000) * sy.env_points(dd, [(0, 0), (0.004, 1), (dd, 0)])
        return sy.place(0.22, (0, 0.8 * blip(0.08, 640)), (0.11, 0.7 * blip(0.1, 520)))
    d = (0.3, 0.38)[v - 1]
    t = tvec(d)
    f0 = (520, 440)[v - 1]
    f = sy.sweep(d, f0, f0 * 0.45) * (1 + 0.06 * np.sin(2 * np.pi * (28 + 4 * v) * t))
    tone = sy.square(f, 18) if v != 2 else sy.saw(f, 18)
    e = sy.env_points(d, [(0, 0), (0.004, 1), (d * 0.6, 0.6), (d, 0)])
    return sy.fft_filter(tone, hi=4000) * e * 0.8


def hit_shield(rng, v):
    # a clang on a metal shield, then a short rattle
    d = 0.7
    t = tvec(d)
    ring = sy.bell(520, d, 0.3, ratios=(1.0, 1.7, 2.45, 3.9), amps=(1.0, 0.6, 0.45, 0.25))
    thump = np.sin(sy.phase_of(sy.sweep(d, 160, 60))) * np.exp(-t / 0.04)
    clang = sy.fft_filter(sy.white(n_of(d), rng), lo=1500, hi=8000) * np.exp(-t / 0.01)
    rattle = sy.fft_filter(sy.crackle(n_of(0.3), rng, 260, 0.004), lo=1200, hi=7000)
    rattle = rattle / (np.abs(rattle).max() + 1e-9) * sy.env_points(0.3, [(0, 0), (0.03, 1), (0.12, 0.8), (0.3, 0)])
    return sy.place(d, (0, 0.6 * ring + 0.6 * thump + 0.5 * clang), (0.12, 0.7 * rattle))


def hit_crit(rng, v):
    # a heavy punch, then a bright ring that swells in
    p = hit_punch(rng, 3)
    d = 0.7
    ring = sy.bell(1760, d, 0.9, ratios=(1.0, 2.0, 3.0), amps=(1.0, 0.3, 0.1))
    ring = ring * sy.env_points(d, [(0, 0), (0.08, 1), (d, 1)])
    t = tvec(d)
    air = sy.fft_filter(sy.white(n_of(d), rng), lo=3000) * sy.env_points(d, [(0, 0), (0.07, 1), (0.3, 0), (d, 0)]) * 0.15
    return sy.place(0.75, (0, p), (0.03, 0.6 * ring + air))


# ---------------------------------------------------------------- explosions (stereo)

def explosion(rng, v, size="medium"):
    dur = {"small": 1.1, "medium": 2.0, "large": 3.2, "distant": 2.6, "retro": 1.2}[size]
    n = n_of(dur)
    t = tvec(dur)
    outs = []
    for ch in range(2):
        r = np.random.default_rng(rng.integers(1 << 31) + ch)
        body = sy.coloured(n, r, -4.5)
        cutoff = {"small": 2600, "medium": 1800, "large": 1300, "distant": 500, "retro": 3000}[size]
        dec = {"small": 0.5, "medium": 1.1, "large": 1.9, "distant": 1.5, "retro": 0.7}[size]
        f_env = cutoff * (0.15 + 0.85 * np.exp(-t / (dec * 0.35)))
        rumble = sy.svf(body, f_env, 0.8, "lp")
        amp = np.exp(-t / (dec * 0.45)) * np.clip(t / 0.004, 0, 1)
        sig = rumble * amp
        sub = np.sin(sy.phase_of(sy.sweep(dur, 70 + 15 * v, 32, "fast"))) * np.exp(-t / (dec * 0.3))
        sig = sig + (0.0 if size == "retro" else 0.9) * sub
        if size not in ("distant", "retro"):
            deb = sy.fft_filter(sy.crackle(n, r, 90 + 40 * v, 0.004), lo=1200, hi=7000)
            sig = sig + 0.5 * deb * np.exp(-t / (dec * 0.6)) * np.clip((t - 0.05) / 0.1, 0, 1)
        if size == "retro":
            sig = sy.bitcrush(sig, bits=5, hold=6)
        outs.append(sy.saturate(sig * 1.4, 2.2))
    st = np.stack(outs, axis=1)
    mid = st.mean(axis=1, keepdims=True)
    return mid + 0.6 * (st - mid)


# ---------------------------------------------------------------- magic (stereo)

def magic_cast(rng, v):
    d = 0.9 + 0.2 * v
    t = tvec(d)
    noise = sy.white(n_of(d), rng)
    swp = sy.svf(noise, sy.sweep(d, 400, 6000), 3.0, "bp") * sy.env_points(d, [(0, 0), (d * 0.7, 1), (d, 0)])
    carrier = sy.sweep(d, note("A4") * (1 + 0.5 * (v - 1)), note("A5") * (1 + 0.5 * (v - 1)))
    shim = sy.fm(carrier, 3.01, 2.0 * sy.env_points(d, [(0, 0.2), (d, 1.5)])) * sy.env_points(d, [(0, 0), (0.2, 0.6), (d * 0.85, 0.8), (d, 0)])
    dry = 0.6 * swp + 0.35 * shim
    return sy.stereo_reverb(dry, 1.0, 0.8, 0.35)


def magic_shimmer(rng, v):
    d = 1.1 + 0.3 * v
    parts = []
    scale = [note(n) for n in ("C6", "D6", "E6", "G6", "A6", "C7", "D7", "E7")]
    for i in range(18 + 4 * v):
        f = scale[rng.integers(len(scale))] * (2 if rng.random() < 0.2 else 1)
        start = rng.uniform(0, d * 0.7)
        parts.append((start, sy.bell(f, 0.4, 0.3, ratios=(1.0, 2.0), amps=(1.0, 0.2)) * rng.uniform(0.3, 0.8)))
    dry = sy.place(d, *parts) * sy.env_points(d, [(0, 0.5), (d * 0.3, 1), (d, 0.4)])
    return sy.stereo_reverb(dry, 1.2, 0.84, 0.45)


def magic_heal(rng, v):
    # v1: a soft chord that swells in; v2: a slow rolled chord, each note plucked, alternate key
    d = 1.6
    chord = [note("C5"), note("E5"), note("G5"), note("C6")] if v == 1 else [note("F5"), note("A5"), note("C6"), note("F6")]
    gap = (0.12, 0.24)[v - 1]
    parts = []
    for i, f in enumerate(chord):
        nd = d - i * gap
        tone = sy.additive(np.full(n_of(nd), f) * (1 + 0.003 * np.sin(2 * np.pi * 5 * tvec(nd))), [(1, 1.0), (2, 0.4), (3, 0.15), (4, 0.08)])
        if v == 1:
            env = sy.env_points(nd, [(0, 0), (0.12, 1), (nd * 0.6, 0.7), (nd, 0)])
        else:
            env = sy.env_exp(nd, 0.5 if i < 3 else 1.1, 0.006)
        parts.append((i * gap, tone * env))
    dry = sy.place(d, *parts) * 0.5
    sparkle = sy.fft_filter(sy.white(n_of(d), rng), lo=7000) * sy.env_points(d, [(0, 0), (0.3, 0.12), (d, 0)])
    return sy.stereo_reverb(dry + sparkle, 1.1, 0.82, 0.4)


def magic_teleport(rng, v):
    d = 0.9
    t = tvec(d)
    up = v == 1
    f = sy.sweep(d, 200, 2400) if up else sy.sweep(d, 2400, 200)
    tone = sy.fm(f, 1.5, 3.0 * np.exp(-t / 0.5)) * 0.5
    noise = sy.svf(sy.white(n_of(d), rng), f * 1.5, 4.0, "bp") * 0.6
    trem = 0.6 + 0.4 * np.sin(2 * np.pi * sy.sweep(d, 8, 30) * t)
    e = sy.env_points(d, [(0, 0), (0.05, 1), (d * 0.8, 0.8), (d, 0)])
    dry = (tone + noise) * trem * e
    l = dry
    r = np.concatenate([np.zeros(int(0.012 * SR)), dry])[:len(dry)]
    st = np.stack([l, r], axis=1)
    rv = sy.stereo_reverb(dry, 0.9, 0.78, 0.3)
    n = min(len(rv), len(st) + int(SR * 1.0))
    out = rv[:n].copy()
    out[:len(st)] += 0.4 * st
    return out


def magic_fire(rng, v):
    d = 1.3
    t = tvec(d)
    roar = sy.svf(sy.coloured(n_of(d), rng, -3.0), sy.sweep(d, 300, 2200, "fast"), 0.9, "lp")
    roar *= sy.env_points(d, [(0, 0), (0.15, 1), (0.7, 0.7), (d, 0)])
    crk = sy.fft_filter(sy.crackle(n_of(d), rng, 160, 0.0015), lo=2000) * sy.env_points(d, [(0, 0), (0.1, 1), (d, 0.2)])
    dry = 0.9 * roar + 0.5 * crk
    return sy.stereo_reverb(dry, 0.8, 0.75, 0.2)


def magic_ice(rng, v):
    d = 1.2
    parts = []
    for i in range(7):
        f = rng.uniform(3000, 7000)
        parts.append((i * 0.05 + rng.uniform(0, 0.03), sy.bell(f, 0.6, 0.5, ratios=(1.0, 1.32, 2.71), amps=(1.0, 0.6, 0.4)) * rng.uniform(0.4, 0.9)))
    glass = sy.place(d, *parts)
    t = tvec(d)
    crack = sy.fft_filter(sy.crackle(n_of(d), rng, 300, 0.0008), lo=3000) * np.exp(-t / 0.15)
    return sy.stereo_reverb(0.6 * glass + 0.5 * crack, 1.0, 0.8, 0.35)


# ---------------------------------------------------------------- whooshes

def whoosh(rng, v, kind="fast"):
    # (duration, peak position, rise power, fall power) per kind and variation
    shapes = {"fast": [(0.38, 0.55, 2.0, 1.6), (0.44, 0.25, 1.5, 2.6), (0.24, 0.55, 2.0, 1.6)],
              "slow": [(1.2, 0.55, 2.0, 1.6), (1.4, 0.55, 2.0, 1.6)],
              "sword": [(0.32, 0.8, 2.5, 1.0), (0.55, 0.65, 3.0, 1.2)],
              "heavy": [(0.9, 0.55, 2.0, 1.6)]}
    d, peak, rp, fp = shapes[kind][v - 1]

    def one(dd):
        t = tvec(dd)
        noise = sy.coloured(n_of(dd), rng, -2.0 if kind != "heavy" else -5.0)
        if kind == "sword":
            sig = sy.svf(noise, sy.sweep(dd, 1200 + 300 * v, 5000, "lin"), 6.0, "bp")
        elif kind == "heavy":
            sig = sy.svf(noise, 120 + 900 * np.sin(np.pi * t / dd) ** 2, 1.5, "bp")
        else:
            sig = sy.svf(noise, 300 + 3200 * np.sin(np.pi * t / dd) ** 1.5, 1.8, "bp")
        e = np.where(t < peak * dd, (t / (peak * dd)) ** rp, ((dd - t) / ((1 - peak) * dd)) ** fp)
        return sig * e

    if kind == "fast" and v == 3:
        return sy.place(0.5, (0, 0.75 * one(d)), (0.25, one(d)))
    sig = one(d)
    if kind == "slow":
        p = np.linspace(-0.8, 0.8, len(sig)) * (1 if v == 1 else -1)
        return sy.pan(sig, p)
    return sig


# ---------------------------------------------------------------- power-up / down / level-up

def powerup(rng, v):
    # v1 rising square that grows louder; v2 arpeggio; v3 FM rise
    d = (0.7, 0.9, 0.6)[v - 1]
    t = tvec(d)
    if v == 1:
        f = sy.sweep(d, 220, 1760) * (1 + 0.04 * np.sin(2 * np.pi * 18 * t))
        return sy.square(f, 16) * sy.env_points(d, [(0, 0), (0.01, 0.35), (d * 0.85, 1), (d, 0)]) * 0.6
    if v == 2:
        seq = [note(n) for n in ("C5", "E5", "G5", "C6", "E6", "G6", "C7")]
        f = sy.steps(d, seq, d / len(seq))
        return sy.triangle(f) * sy.env_points(d, [(0, 0), (0.01, 1), (d * 0.85, 0.9), (d, 0)])
    f = sy.sweep(d, 300, 1500)
    return sy.fm(f, 2.0, 2.5 * sy.env_points(d, [(0, 0.5), (d, 2.0)])) * sy.env_points(d, [(0, 0), (0.02, 1), (d * 0.8, 0.8), (d, 0)]) * 0.7


def powerdown(rng, v):
    # v1 falling square that fades out as it falls; v2 falling staccato arpeggio
    d = (0.8, 0.72)[v - 1]
    t = tvec(d)
    if v == 1:
        f = sy.sweep(d, 1200, 120) * (1 + 0.05 * np.sin(2 * np.pi * 12 * t))
        return sy.square(f, 16) * sy.env_points(d, [(0, 0), (0.01, 1), (d, 0)], curve=1.8) * 0.6
    seq = [note(n) for n in ("G5", "E5", "C5", "G4", "E4", "C4")]
    step = d / len(seq)
    f = sy.steps(d, seq, step)
    pts = []
    for i in range(len(seq)):
        s0 = i * step
        pts += [(s0, 0), (s0 + 0.004, 1), (s0 + step * 0.6, 0.7), (s0 + step * 0.7, 0)]
    pts.append((d, 0))
    return sy.fft_filter(sy.saw(f, 20), hi=3000) * sy.env_points(d, pts) * 0.7


def levelup(rng, v):
    # v1: four rising notes then a chord; v2: three quick repeated notes, a fifth, then the chord
    d = 1.6
    root = note("C5") if v == 1 else note("D5")
    ratios = [1.0, 1.26, 1.498, 2.0]
    if v == 1:
        seq, times, lens, chord_at = ratios, [0, 0.1, 0.2, 0.3], [0.35, 0.35, 0.35, 1.0], 0.4
    else:
        seq, times, lens, chord_at = [1.0, 1.0, 1.0, 1.498], [0, 0.07, 0.14, 0.28], [0.06, 0.06, 0.12, 0.6], 0.5
    parts = []
    for r, t0, nd in zip(seq, times, lens):
        tone = sy.square(np.full(n_of(nd), root * r), 10) * 0.5 + 0.5 * sy.triangle(np.full(n_of(nd), root * r))
        parts.append((t0, tone * sy.env_points(nd, [(0, 0), (0.005, 1), (nd * 0.7, 0.6), (nd, 0)])))
    chord = sum(sy.triangle(np.full(n_of(1.0), root * r)) for r in ratios) / 3.0
    parts.append((chord_at, chord * sy.env_points(1.0, [(0, 0), (0.02, 0.8), (1.0, 0)])))
    dry = sy.place(d, *parts) * 0.6
    return sy.reverb(dry, 1.0, 0.78, 0.25)


def powerup_charge(rng, v):
    d = 1.4
    t = tvec(d)
    f = sy.sweep(d, 110, 880)
    trem = 0.5 + 0.5 * np.sin(2 * np.pi * sy.sweep(d, 6, 28) * t)
    tone = sy.fft_filter(sy.saw(f, 30), hi=6000) * (0.4 + 0.6 * trem)
    return tone * sy.env_points(d, [(0, 0), (0.1, 0.5), (d * 0.95, 1), (d, 0)]) * 0.6


# ---------------------------------------------------------------- lasers and shots

def laser(rng, v):
    d = (0.22, 0.42)[v - 1]
    t = tvec(d)
    f = sy.sweep(d, (2600, 1800)[v - 1], (320, 180)[v - 1])
    sig = sy.fm(f, (1.5, 0.5)[v - 1], (4.0, 6.0)[v - 1] * np.exp(-t / 0.08))
    return sig * sy.env_points(d, [(0, 0), (0.002, 1), (d, 0)], curve=1.5)


def shot_blaster(rng, v):
    # a blaster shot with a short echo
    d = 0.35
    t = tvec(d)
    tone = np.sin(sy.phase_of(sy.sweep(d, 1400, 160, "fast"))) * np.exp(-t / 0.06)
    burst = sy.svf(sy.white(n_of(d), rng), sy.sweep(d, 7000, 600, "fast"), 0.9, "lp") * np.exp(-t / 0.04)
    dry = sy.saturate(0.8 * tone + 0.7 * burst, 1.8)
    return sy.place(0.5, (0, dry), (0.13, 0.45 * sy.fft_filter(dry, hi=3500)))


def shot_retro(rng, v):
    # a short bit-crushed shot
    d = 0.13
    f = sy.sweep(d, 1700, 260)
    return sy.bitcrush(sy.square(f, 12), bits=4, hold=3) * sy.env_points(d, [(0, 0), (0.002, 1), (d, 0)], curve=2.6) * 0.7


# ---------------------------------------------------------------- registry
# (category, name, variation, description, function, kwargs)

SOUNDS = [
    ("ui", "click_soft", 1, "Soft short UI click", click_soft, {}),
    ("ui", "click_soft", 2, "Soft UI click, rounder and longer", click_soft, {}),
    ("ui", "click_wood", 1, "Wooden UI click with a light pre-tap", click_wood, {}),
    ("ui", "click_wood", 2, "Wooden double knock", click_wood, {}),
    ("ui", "click_glass", 1, "Glassy UI click", click_glass, {}),
    ("ui", "click_glass", 2, "Glassy UI click, higher, long ring", click_glass, {}),
    ("ui", "click_mech", 1, "Two-part mechanical click", click_mech, {}),
    ("ui", "click_mech", 2, "Two-part mechanical click, slower", click_mech, {}),
    ("ui", "tick", 1, "Tiny tick for sliders and lists", tick, {}),
    ("ui", "tick", 2, "Three tiny ticks, higher", tick, {}),
    ("ui", "hover", 1, "Quick rising hover blip", hover, {}),
    ("ui", "hover", 2, "Slow rising hover swell", hover, {}),
    ("ui", "confirm_chime", 1, "Two-note rising confirm chime", confirm_chime, {}),
    ("ui", "confirm_chime", 2, "Three-note rising confirm chime", confirm_chime, {}),
    ("ui", "confirm_blip", 1, "Retro two-step confirm", confirm_blip, {}),
    ("ui", "confirm_blip", 2, "Retro three-step confirm, lower", confirm_blip, {}),
    ("ui", "confirm_ok", 1, "Quick major arpeggio OK", confirm_ok, {}),
    ("ui", "back", 1, "Two-note falling back", back, {}),
    ("ui", "back", 2, "Slow falling glide back, lower", back, {}),
    ("ui", "cancel", 1, "Soft falling cancel", cancel, {}),
    ("ui", "error_buzz", 1, "Double low error buzz", error_buzz, {}),
    ("ui", "error_buzz", 2, "Triple error buzz, higher", error_buzz, {}),
    ("ui", "deny", 1, "Two-tone deny", deny, {}),
    ("ui", "deny", 2, "Two dull thuds deny", deny, {}),
    ("ui", "notify_bell", 1, "Single notification ding", notify_bell, {}),
    ("ui", "notify_bell", 2, "Double notification ding", notify_bell, {}),
    ("ui", "notify_pop", 1, "Double bubble pop notification", notify_pop, {}),
    ("ui", "toggle_on", 1, "Toggle on (click, then rising tone)", toggle, {"up": True}),
    ("ui", "toggle_off", 1, "Toggle off (falling tone, then latch click)", toggle, {"up": False}),
    ("ui", "toggle_switch", 1, "Mechanical switch flip", toggle_switch, {}),
    ("pickup", "coin", 1, "Classic two-tone coin", coin, {}),
    ("pickup", "coin", 2, "Coin, soft tone, short", coin, {}),
    ("pickup", "coin", 3, "Coin, higher, with a small echo", coin, {}),
    ("pickup", "coin", 4, "Coin, lower soft tone, long ring", coin, {}),
    ("pickup", "gem", 1, "Sparkling gem arpeggio", gem, {}),
    ("pickup", "gem", 2, "Three-note gem arpeggio, lower, long ring", gem, {}),
    ("pickup", "item", 1, "Rising item pickup", pickup_item, {}),
    ("pickup", "item", 2, "Two-step rising item pickup, higher", pickup_item, {}),
    ("pickup", "heart", 1, "Warm two-note health pickup", pickup_heart, {}),
    ("pickup", "key", 1, "Small metal key jingle", key_jingle, {}),
    ("pickup", "star", 1, "Five-note star collect", collect_star, {}),
    ("pickup", "ammo", 1, "Mechanical ammo pickup", pickup_ammo, {}),
    ("jump", "jump", 1, "Cartoon jump", jump, {}),
    ("jump", "jump", 2, "Soft jump", jump, {}),
    ("jump", "jump", 3, "Short high jump", jump, {}),
    ("jump", "jump_double", 1, "Double jump", jump_double, {}),
    ("jump", "jump_spring", 1, "Spring bounce", jump_spring, {}),
    ("jump", "land_soft", 1, "Soft landing thud", land, {"kind": "soft"}),
    ("jump", "land_hard", 1, "Hard landing with debris", land, {"kind": "hard"}),
    ("jump", "land_metal", 1, "Landing on metal with a bounce", land, {"kind": "metal"}),
    ("hit", "punch", 1, "Punch impact", hit_punch, {}),
    ("hit", "punch", 2, "Punch impact, heavier", hit_punch, {}),
    ("hit", "punch", 3, "Punch impact, snappier", hit_punch, {}),
    ("hit", "sword", 1, "Sword clash with a long ring", hit_sword, {}),
    ("hit", "sword", 2, "Sword clash and scrape, lower", hit_sword, {}),
    ("hit", "blunt", 1, "Blunt wooden bonk with a bounce", hit_blunt, {}),
    ("hit", "blunt", 2, "Blunt wooden bonk, lower, later bounce", hit_blunt, {}),
    ("hit", "hurt", 1, "Retro damage", hurt, {}),
    ("hit", "hurt", 2, "Retro damage, buzzier", hurt, {}),
    ("hit", "hurt", 3, "Retro damage, two short stutters", hurt, {}),
    ("hit", "shield", 1, "Hit on a metal shield with a rattle", hit_shield, {}),
    ("hit", "critical", 1, "Critical hit with a swelling ring", hit_crit, {}),
    ("explosion", "small", 1, "Small explosion", explosion, {"size": "small"}),
    ("explosion", "small", 2, "Small explosion, alternate", explosion, {"size": "small"}),
    ("explosion", "medium", 1, "Medium explosion", explosion, {"size": "medium"}),
    ("explosion", "medium", 2, "Medium explosion, alternate", explosion, {"size": "medium"}),
    ("explosion", "large", 1, "Large explosion with long rumble", explosion, {"size": "large"}),
    ("explosion", "large", 2, "Large explosion, alternate", explosion, {"size": "large"}),
    ("explosion", "retro", 1, "Crunchy retro explosion", explosion, {"size": "retro"}),
    ("explosion", "distant", 1, "Distant muffled explosion", explosion, {"size": "distant"}),
    ("magic", "cast", 1, "Rising spell cast", magic_cast, {}),
    ("magic", "cast", 2, "Rising spell cast, higher", magic_cast, {}),
    ("magic", "shimmer", 1, "Sparkle shimmer", magic_shimmer, {}),
    ("magic", "shimmer", 2, "Sparkle shimmer, longer", magic_shimmer, {}),
    ("magic", "heal", 1, "Soft healing chord", magic_heal, {}),
    ("magic", "heal", 2, "Rolled healing chord, alternate key", magic_heal, {}),
    ("magic", "teleport", 1, "Teleport out (rising)", magic_teleport, {}),
    ("magic", "teleport", 2, "Teleport in (falling)", magic_teleport, {}),
    ("magic", "fire", 1, "Fire spell burst", magic_fire, {}),
    ("magic", "ice", 1, "Ice spell crystals", magic_ice, {}),
    ("whoosh", "fast", 1, "Fast whoosh", whoosh, {"kind": "fast"}),
    ("whoosh", "fast", 2, "Fast whoosh, early peak, long tail", whoosh, {"kind": "fast"}),
    ("whoosh", "fast", 3, "Fast double whoosh", whoosh, {"kind": "fast"}),
    ("whoosh", "slow", 1, "Slow whoosh, left to right", whoosh, {"kind": "slow"}),
    ("whoosh", "slow", 2, "Slow whoosh, right to left", whoosh, {"kind": "slow"}),
    ("whoosh", "sword", 1, "Sword swing", whoosh, {"kind": "sword"}),
    ("whoosh", "sword", 2, "Sword swing, lower and slower", whoosh, {"kind": "sword"}),
    ("whoosh", "heavy", 1, "Heavy low swing", whoosh, {"kind": "heavy"}),
    ("power", "powerup", 1, "Retro rising power-up, growing louder", powerup, {}),
    ("power", "powerup", 2, "Arpeggio power-up", powerup, {}),
    ("power", "powerup", 3, "FM rising power-up", powerup, {}),
    ("power", "powerdown", 1, "Retro falling power-down, fading out", powerdown, {}),
    ("power", "powerdown", 2, "Falling staccato arpeggio power-down", powerdown, {}),
    ("power", "levelup", 1, "Level-up fanfare", levelup, {}),
    ("power", "levelup", 2, "Level-up fanfare, alternate key and rhythm", levelup, {}),
    ("power", "charge", 1, "Charging power with tremolo", powerup_charge, {}),
    ("laser", "laser", 1, "Laser zap", laser, {}),
    ("laser", "laser", 2, "Laser zap, lower and longer", laser, {}),
    ("laser", "blaster", 1, "Blaster shot with a short echo", shot_blaster, {}),
    ("laser", "retro", 1, "Short bit-crushed retro shot", shot_retro, {}),
]

# loudness targets (max momentary, LUFS) per category
TARGETS = {"ui": -21.0, "pickup": -18.0, "jump": -18.0, "hit": -15.5, "explosion": -13.0,
           "magic": -17.0, "whoosh": -18.0, "power": -17.0, "laser": -16.5}

LENGTH_LIMITS = {"ui": (0.03, 0.5), "pickup": (0.08, 1.2), "jump": (0.08, 1.2), "hit": (0.08, 1.2),
                 "laser": (0.08, 1.2), "magic": (0.3, 2.5), "power": (0.3, 2.5), "whoosh": (0.2, 1.5),
                 "explosion": (0.8, 4.0)}

CATEGORY_TITLES = {"ui": "UI", "pickup": "Coins & Pickups", "jump": "Jump & Land", "hit": "Hits & Hurt",
                   "explosion": "Explosions", "magic": "Magic", "whoosh": "Whooshes",
                   "power": "Power-Up, Power-Down & Level-Up", "laser": "Lasers & Shots"}


def file_stem(category, name, variation):
    return f"sfx_{category}_{name}_{variation:02d}"
