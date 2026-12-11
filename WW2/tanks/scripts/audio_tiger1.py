#!/usr/bin/env python3
"""Procedural WWII battlefield sound design for animated Tiger I (10.0s):
- Maybach HL230 V12 heavy tank engine rumble
- Rhythmic metallic 725mm steel track clatter & squeak
- Turret traverse hydraulic hum
- Deafening 8.8 cm KwK 36 L/56 cannon crack + sub-bass concussion + rolling valley echo
- Heavy recoil hydraulic hiss & spent brass shell casing clang!
"""
import math
import os
import sys
import wave

import numpy as np

SR = 44100
DUR = 10.0
SHOT_TIMES = [2.50, 6.50]


def add_sig(buf, t0, sig, gain=1.0):
    i0 = int(round(t0 * SR))
    if i0 < 0 or i0 >= len(buf):
        return
    i1 = min(len(buf), i0 + len(sig))
    buf[i0:i1] += sig[:i1 - i0] * gain


def lp_filter(x, win):
    k = np.ones(win) / win
    return np.convolve(x, k, mode='same')


def cannon_88mm(dur=2.8, seed=1):
    """Thunderous 8.8 cm KwK 36 high-velocity crack + sub-bass shockwave + rolling echo!"""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)

    # 1. Supersonic muzzle crack (sharp broadband transient, 0..0.09s)
    crack = noise * np.exp(-t * 28.0) * 1.4
    # 2. Chest-thumping sub-bass cannon shockwave (pitch-dropping 110Hz -> 28Hz)
    sub = np.sin(2 * math.pi * (82 * np.exp(-t * 9.0) + 28) * t) * np.exp(-t * 4.5) * 1.5
    # 3. Mid-low roaring blast body
    roar = lp_filter(noise, 14) * np.exp(-t * 4.2) * 1.8
    # 4. Distant rolling battlefield thunder echo
    echo = lp_filter(noise, 55) * np.clip((t - 0.15) * 3.0, 0, 1) * np.exp(-t * 1.15) * 1.1
    # 5. Metallic breech recoil & brass shell casing clatter (0.55s after firing!)
    sig = crack + sub + roar + echo
    ct = np.arange(int(0.35 * SR)) / SR
    clang = (0.5 * np.sin(2 * math.pi * 780 * ct) * np.exp(-ct * 14)
             + 0.35 * np.sin(2 * math.pi * 1420 * ct) * np.exp(-ct * 20))
    add_sig(sig, 0.58, clang, gain=0.18)
    return sig


def build_audio(out_wav):
    n = int(round(DUR * SR))
    t = np.arange(n) / SR
    rng = np.random.default_rng(42)
    buf = np.zeros(n, np.float64)

    # 1. Maybach HL230 V12 heavy engine rumble (multi-harmonic low throb)
    eng = (
        0.24 * np.sin(2 * math.pi * 34.0 * t + 0.3 * np.sin(2 * math.pi * 1.4 * t))
        + 0.18 * np.sin(2 * math.pi * 68.0 * t)
        + 0.11 * np.sin(2 * math.pi * 102.0 * t)
        + 0.08 * lp_filter(rng.normal(0, 1, n), 35)
    )
    buf += eng * 0.72

    # 2. Rhythmic metallic track link clatter (~17 links/sec at 2.35 m/s -> 17 Hz pulse!)
    clatter_rate = 17.2
    n_cl = int(DUR * clatter_rate)
    for k in range(n_cl):
        tc = k / clatter_rate + rng.uniform(-0.008, 0.008)
        lt = np.arange(int(0.045 * SR)) / SR
        cl = (
            rng.normal(0, 1, len(lt)) * np.exp(-lt * 85) * 0.14
            + np.sin(2 * math.pi * rng.uniform(280, 420) * lt) * np.exp(-lt * 60) * 0.08
        )
        add_sig(buf, tc, cl, gain=0.75)

    # Subtle steel road-wheel squeak while rolling
    squeak = np.sin(2 * math.pi * (1480 + 80 * np.sin(2 * math.pi * 1.9 * t)) * t) * (
        0.5 + 0.5 * np.sin(2 * math.pi * 1.9 * t)
    ) ** 6
    buf += squeak * 0.014

    # 3. Turret traverse hydraulic hum during sweeps (0.2..2.1s and 3.6..5.8s)
    for t0, t1 in ((0.2, 2.1), (3.6, 5.8)):
        mask = np.clip((t - t0) * 4.0, 0, 1) * np.clip((t1 - t) * 4.0, 0, 1)
        hum = (0.045 * np.sin(2 * math.pi * 185 * t) + 0.025 * np.sin(2 * math.pi * 370 * t)) * mask
        buf += hum

    # 4. Both 8.8 cm KwK 36 cannon shots!
    for i, ts in enumerate(SHOT_TIMES):
        add_sig(buf, ts, cannon_88mm(seed=10 + i), gain=1.05)

    # Smooth fade in/out & cinematic warm saturation limiter
    buf *= np.clip(t / 0.25, 0, 1) * np.clip((DUR - t) / 0.35, 0, 1)
    buf = np.tanh(buf * 1.05) * 0.92
    pcm = (buf * 32767).astype(np.int16)
    with wave.open(out_wav, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f'wrote {out_wav} ({DUR:.1f}s)')


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'tiger_1_audio.wav')
    build_audio(out)
