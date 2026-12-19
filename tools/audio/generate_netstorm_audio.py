#!/usr/bin/env python3
"""Procedural audio synthesizer for NetStorm: Islands at War (Godot 4.8).

Generates 18 deterministic 22,050 Hz 16-bit PCM mono WAV files (3 seamless loops
and 15 envelope-shaped SFX) under godot/assets/audio/ using Python 3 stdlib ONLY.
"""

import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 22050
TWO_PI = 2.0 * math.pi
SEED = 1997

# Musical pitches (Hz)
NOTE_HZ = {
    "D2": 73.416,
    "F2": 87.307,
    "G2": 97.999,
    "A2": 110.000,
    "Bb2": 116.541,
    "C3": 130.813,
    "D3": 146.832,
    "E3": 164.814,
    "F3": 174.614,
    "G3": 195.998,
    "A3": 220.000,
    "Bb3": 233.082,
    "C4": 261.626,
    "D4": 293.665,
    "E4": 329.628,
    "F4": 349.228,
    "F#4": 369.994,
    "G4": 391.995,
    "A4": 440.000,
    "Bb4": 466.164,
    "C5": 523.251,
    "D5": 587.330,
    "E5": 659.255,
    "F5": 698.456,
    "F#5": 739.989,
    "G5": 783.991,
    "A5": 880.000,
    "C6": 1046.502,
    "D6": 1174.659,
}


def quantize_loop_freq(freq: float, loop_seconds: float) -> float:
    """Snap frequency to an exact integer cycle count over loop_seconds."""
    cycles = max(1, round(freq * loop_seconds))
    return cycles / loop_seconds


def pink_noise_buffer(length: int, rng: random.Random) -> list[float]:
    """Generate Paul Kellet's warm pink-filtered noise normalized to roughly [-1, 1]."""
    out = [0.0] * length
    b0 = b1 = b2 = b3 = b4 = b5 = b6 = 0.0
    gauss = rng.uniform
    for i in range(length):
        white = gauss(-1.0, 1.0)
        b0 = 0.99886 * b0 + white * 0.0555179
        b1 = 0.99332 * b1 + white * 0.0750759
        b2 = 0.96900 * b2 + white * 0.1538520
        b3 = 0.86650 * b3 + white * 0.3104856
        b4 = 0.55000 * b4 + white * 0.5329522
        b5 = -0.7616 * b5 - white * 0.0168980
        pink = b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362
        b6 = white * 0.115926
        out[i] = pink * 0.12
    return out


def biquad_filter(
    samples: list[float],
    mode: str,
    cutoff_hz: float,
    q: float = 0.707,
) -> list[float]:
    """Apply a standard RBJ biquad filter ('lowpass', 'highpass', 'bandpass')."""
    omega = TWO_PI * min(cutoff_hz, SAMPLE_RATE * 0.45) / SAMPLE_RATE
    sin_w = math.sin(omega)
    cos_w = math.cos(omega)
    alpha = sin_w / (2.0 * max(0.05, q))

    if mode == "lowpass":
        b0 = (1.0 - cos_w) * 0.5
        b1 = 1.0 - cos_w
        b2 = b0
    elif mode == "highpass":
        b0 = (1.0 + cos_w) * 0.5
        b1 = -(1.0 + cos_w)
        b2 = b0
    elif mode == "bandpass":
        b0 = alpha
        b1 = 0.0
        b2 = -alpha
    else:
        raise ValueError(f"Unsupported filter mode: {mode}")

    a0 = 1.0 + alpha
    a1 = -2.0 * cos_w
    a2 = 1.0 - alpha

    inv_a0 = 1.0 / a0
    b0 *= inv_a0
    b1 *= inv_a0
    b2 *= inv_a0
    a1 *= inv_a0
    a2 *= inv_a0

    out = [0.0] * len(samples)
    x1 = x2 = y1 = y2 = 0.0
    for i, x0 in enumerate(samples):
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out[i] = y0
        x2, x1 = x1, x0
        y2, y1 = y1, y0
    return out


def one_pole_lowpass(samples: list[float], cutoff_hz: float) -> list[float]:
    """Warm, gentle 1-pole low-pass smoother."""
    rc = 1.0 / (TWO_PI * max(1.0, cutoff_hz))
    dt = 1.0 / SAMPLE_RATE
    alpha = dt / (rc + dt)
    out = [0.0] * len(samples)
    y = 0.0
    for i, x in enumerate(samples):
        y += alpha * (x - y)
        out[i] = y
    return out


def apply_cathedral_reverb(
    samples: list[float],
    wet: float = 0.28,
    decay: float = 0.78,
    damping: float = 0.42,
) -> list[float]:
    """Lush Schroeder-Moorer 4-comb + 2-allpass reverb with warm HF damping."""
    n = len(samples)
    comb_delays = (683, 811, 967, 1129)  # Prime-like delays ~31-51ms at 22050 Hz
    comb_gains = (decay, decay * 0.97, decay * 0.94, decay * 0.91)
    comb_sum = [0.0] * n

    for d, g in zip(comb_delays, comb_gains):
        buf = [0.0] * d
        idx = 0
        lp = 0.0
        one_minus_damp = 1.0 - damping
        for i, x in enumerate(samples):
            delayed = buf[idx]
            lp = delayed * one_minus_damp + lp * damping
            buf[idx] = x + lp * g
            comb_sum[i] += delayed
            idx += 1
            if idx == d:
                idx = 0

    scale = 0.25
    y = [v * scale for v in comb_sum]

    for d in (199, 73):
        buf = [0.0] * d
        idx = 0
        g = 0.5
        for i, x in enumerate(y):
            buf_out = buf[idx]
            out_val = -x + buf_out
            buf[idx] = x + buf_out * g
            y[i] = out_val
            idx += 1
            if idx == d:
                idx = 0

    dry = 1.0 - wet * 0.45
    return [samples[i] * dry + y[i] * wet for i in range(n)]


def soft_limit(samples: list[float], drive: float = 1.15) -> list[float]:
    """Smooth analog-style tanh saturation preventing harsh digital clipping."""
    norm = 1.0 / math.tanh(drive)
    tanh = math.tanh
    return [tanh(x * drive) * norm for x in samples]


def remove_dc(samples: list[float]) -> list[float]:
    """Remove any residual DC offset from low-frequency or stochastic synthesis."""
    if not samples:
        return samples
    mean = sum(samples) / len(samples)
    return [x - mean for x in samples]


def normalize_peak(samples: list[float], target_peak: float = 0.82) -> list[float]:
    """Normalize buffer peak to target_peak."""
    peak = max((abs(x) for x in samples), default=0.0)
    if peak < 1e-9:
        return samples
    gain = target_peak / peak
    return [x * gain for x in samples]


def finalize_sfx(
    samples: list[float],
    target_peak: float = 0.82,
    drive: float = 1.15,
    fade_in_ms: float = 2.0,
    fade_out_ms: float = 25.0,
) -> list[float]:
    """Apply soft limiting, DC removal, edge fades, and peak normalization for SFX."""
    return normalize_peak(apply_fade(remove_dc(soft_limit(samples, drive)), fade_in_ms, fade_out_ms), target_peak)


def finalize_loop(samples: list[float], target_peak: float = 0.80, drive: float = 1.15) -> list[float]:
    """Apply DC removal, soft limiting, and peak normalization for seamless loops."""
    return normalize_peak(soft_limit(remove_dc(samples), drive), target_peak)


def apply_fade(samples: list[float], fade_in_ms: float = 3.0, fade_out_ms: float = 12.0) -> list[float]:
    """Apply smooth raised-cosine edge fades to prevent start/end clicks."""
    out = list(samples)
    n = len(out)
    fi = min(n // 2, int(SAMPLE_RATE * fade_in_ms * 0.001))
    fo = min(n // 2, int(SAMPLE_RATE * fade_out_ms * 0.001))
    for i in range(fi):
        out[i] *= 0.5 * (1.0 - math.cos(math.pi * i / fi))
    for i in range(fo):
        w = 0.5 * (1.0 - math.cos(math.pi * i / fo))
        out[n - 1 - i] *= w
    return out


def crossfade_loop(
    tonal_ext: list[float],
    noise_ext: list[float],
    loop_len: int,
    overlap_len: int,
) -> list[float]:
    """Wrap extended buffers (loop_len + overlap_len) seamlessly into loop_len samples.

    Uses linear raised-cosine weighting for phase-aligned periodic tonal content
    and constant-power sin/cos weighting for stochastic noise/reverb layers.
    """
    out = [0.0] * loop_len
    cos = math.cos
    sin = math.sin
    pi = math.pi
    half_pi = 0.5 * pi

    for i in range(overlap_len):
        t = i / overlap_len
        w_tonal_in = 0.5 * (1.0 - cos(pi * t))
        w_tonal_out = 1.0 - w_tonal_in
        w_noise_in = sin(half_pi * t)
        w_noise_out = cos(half_pi * t)
        tonal = tonal_ext[i] * w_tonal_in + tonal_ext[loop_len + i] * w_tonal_out
        noise = noise_ext[i] * w_noise_in + noise_ext[loop_len + i] * w_noise_out
        out[i] = tonal + noise

    for i in range(overlap_len, loop_len):
        out[i] = tonal_ext[i] + noise_ext[i]

    return out


def write_wav(path: Path, samples: list[float]) -> None:
    """Write normalized mono 16-bit PCM WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = bytearray(len(samples) * 2)
    pack_into = struct.pack_into
    for i, s in enumerate(samples):
        if s > 1.0:
            s = 1.0
        elif s < -1.0:
            s = -1.0
        val = int(round(s * 32767.0))
        pack_into("<h", pcm, i * 2, val)

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)


def add_bell_note(
    buf: list[float],
    start_s: float,
    freq: float,
    amp: float,
    decay_s: float,
    metallic: float = 0.5,
) -> None:
    """Add a warm haunted gothic harp/bell tone into buf."""
    start_idx = int(start_s * SAMPLE_RATE)
    dur_idx = min(len(buf) - start_idx, int(decay_s * 4.5 * SAMPLE_RATE))
    if dur_idx <= 0 or start_idx >= len(buf):
        return

    partials = [
        (1.0, 1.00, 1.0),
        (2.0, 0.45, 1.35),
        (2.756, 0.28 * metallic, 1.9),
        (3.0, 0.22 * (1.0 - 0.5 * metallic), 2.1),
        (4.07, 0.14 * metallic, 2.8),
        (5.40, 0.07 * metallic, 3.6),
    ]
    # Filter partials above Nyquist safety limit
    active = [(freq * r, a, d) for (r, a, d) in partials if freq * r < 9200.0]
    attack_samples = max(1, int(0.008 * SAMPLE_RATE))
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE

    for i in range(dur_idx):
        t = i * inv_sr
        att = i / attack_samples if i < attack_samples else 1.0
        val = 0.0
        for pf, pa, pd in active:
            val += pa * exp(-t / (decay_s / pd)) * sin(TWO_PI * pf * t)
        buf[start_idx + i] += val * amp * att


def add_war_drum(buf: list[float], start_s: float, amp: float, pitch_hz: float = 54.0) -> None:
    """Add a distant ominous low-pitched war drum pulse."""
    start_idx = int(start_s * SAMPLE_RATE)
    dur_idx = min(len(buf) - start_idx, int(0.45 * SAMPLE_RATE))
    if dur_idx <= 0 or start_idx < 0:
        return
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    phase = 0.0
    for i in range(dur_idx):
        t = i * inv_sr
        f = pitch_hz * (0.65 + 0.85 * exp(-t / 0.045))
        phase += TWO_PI * f * inv_sr
        env = (1.0 - exp(-t / 0.008)) * exp(-t / 0.14)
        body = sin(phase) + 0.35 * sin(phase * 2.02) * exp(-t / 0.05)
        buf[start_idx + i] += body * env * amp


# ---------------------------------------------------------------------------
# 3 Looping Music & Ambience Tracks
# ---------------------------------------------------------------------------

def gen_bgm_nimbus_menu(rng: random.Random) -> list[float]:
    """14.0s eerie gothic Anticipation-inspired D-minor cathedral drone & bells."""
    loop_s = 14.0
    overlap_s = 1.0
    loop_n = int(loop_s * SAMPLE_RATE)
    over_n = int(overlap_s * SAMPLE_RATE)
    ext_n = loop_n + over_n

    # Cathedral organ/choir pad notes (D2, A2, D3, F3, A3) quantized to exact cycles in 14s
    chord_voices = [
        (NOTE_HZ["D2"], 0.30, (1.0, 0.55, 0.28, 0.14, 0.06)),
        (NOTE_HZ["A2"], 0.20, (1.0, 0.42, 0.22, 0.10)),
        (NOTE_HZ["D3"], 0.22, (1.0, 0.48, 0.24, 0.11, 0.05)),
        (NOTE_HZ["F3"], 0.17, (1.0, 0.36, 0.16, 0.08)),
        (NOTE_HZ["A3"], 0.11, (1.0, 0.28, 0.10)),
    ]

    tonal = [0.0] * ext_n
    sin = math.sin
    inv_sr = 1.0 / SAMPLE_RATE

    # Precompute quantized voice harmonic frequencies with subtle +/- detuned chorus pairs
    # Detune by +/- 1 or 2 cycles over 14.0s so chorus beating also loops cleanly!
    osc_specs = []
    for base_f, base_a, harms in chord_voices:
        f0 = quantize_loop_freq(base_f, loop_s)
        f_up = f0 + 1.0 / loop_s
        f_dn = f0 - 2.0 / loop_s
        for h_idx, h_amp in enumerate(harms, start=1):
            if f0 * h_idx < 4500.0:
                osc_specs.append((f0 * h_idx, base_a * h_amp * 0.50))
                osc_specs.append((f_up * h_idx, base_a * h_amp * 0.26))
                osc_specs.append((f_dn * h_idx, base_a * h_amp * 0.24))

    lfo_f1 = 1.0 / loop_s
    lfo_f2 = 2.0 / loop_s
    lfo_f3 = 3.0 / loop_s

    for i in range(ext_n):
        t = i * inv_sr
        # Slow cathedral choir breathing modulation
        breath = 0.78 + 0.14 * sin(TWO_PI * lfo_f1 * t) + 0.08 * sin(TWO_PI * lfo_f2 * t + 1.1)
        shimmer = 0.88 + 0.12 * sin(TWO_PI * lfo_f3 * t + 0.4)
        val = 0.0
        for freq, amp in osc_specs:
            val += amp * sin(TWO_PI * freq * t)
        tonal[i] = val * breath * shimmer * 0.42

    tonal = biquad_filter(tonal, "lowpass", 1050.0, q=0.68)

    # Sparse haunted metallic harp/bell notes in D minor (D, F, A, Bb, C, E)
    bells = [0.0] * ext_n
    melody = [
        (0.75, "D4", 0.24, 1.4, 0.55),
        (2.40, "A4", 0.20, 1.5, 0.60),
        (4.10, "F4", 0.22, 1.3, 0.50),
        (5.85, "E5", 0.15, 1.6, 0.70),
        (7.35, "D5", 0.19, 1.5, 0.65),
        (9.10, "Bb4", 0.18, 1.4, 0.55),
        (10.75, "A4", 0.21, 1.4, 0.58),
        (12.30, "C5", 0.16, 1.2, 0.62),
    ]
    for st, note, amp, dec, met in melody:
        add_bell_note(bells, st, NOTE_HZ[note], amp, dec, metallic=met)

    # Airy windswept sky shimmer
    raw_pink = pink_noise_buffer(ext_n, rng)
    wind_low = biquad_filter(raw_pink, "bandpass", 360.0, q=1.1)
    wind_high = biquad_filter(raw_pink, "bandpass", 1120.0, q=1.8)
    wind = [0.0] * ext_n
    for i in range(ext_n):
        t = i * inv_sr
        swirl = 0.65 + 0.35 * sin(TWO_PI * lfo_f2 * t + 0.7)
        wind[i] = (wind_low[i] * 0.22 + wind_high[i] * 0.12) * swirl

    reverb_bed = apply_cathedral_reverb([bells[i] + wind[i] * 0.7 for i in range(ext_n)], wet=0.45, decay=0.83)
    noise_layer = [reverb_bed[i] + wind[i] * 0.45 for i in range(ext_n)]

    mixed = crossfade_loop(tonal, noise_layer, loop_n, over_n)
    return finalize_loop(mixed, target_peak=0.78, drive=1.12)


def gen_bgm_battle_storm(rng: random.Random) -> list[float]:
    """14.0s atmospheric Wind/Thunder battle theme with D2/A2/Bb2/C3 progression & war drums."""
    loop_s = 14.0
    overlap_s = 1.0
    loop_n = int(loop_s * SAMPLE_RATE)
    over_n = int(overlap_s * SAMPLE_RATE)
    ext_n = loop_n + over_n

    # 4-chord brooding progression over 14.0s (3.5s per chord), quantized to loop_s
    chords = [
        (0.0, 3.5, ("D2", "A2", "D3", "F3")),
        (3.5, 7.0, ("A2", "E3", "A3", "C4")),
        (7.0, 10.5, ("Bb2", "F3", "Bb3", "D4")),
        (10.5, 14.0, ("C3", "G3", "C4", "E4")),
    ]

    tonal = [0.0] * ext_n
    sin = math.sin
    inv_sr = 1.0 / SAMPLE_RATE

    for start_s, end_s, notes in chords:
        # Wrap chord window across loop_s + overlap_s cleanly
        chord_specs = []
        for idx_n, nname in enumerate(notes):
            f0 = quantize_loop_freq(NOTE_HZ[nname], loop_s)
            w = 0.28 if idx_n == 0 else (0.19 if idx_n == 1 else 0.13)
            for h_idx, h_amp in enumerate((1.0, 0.52, 0.26, 0.12), start=1):
                if f0 * h_idx < 3600.0:
                    chord_specs.append((f0 * h_idx, w * h_amp))
                    chord_specs.append(((f0 + 1.0 / loop_s) * h_idx, w * h_amp * 0.45))

        fade = 0.55
        for i in range(ext_n):
            t_mod = (i * inv_sr) % loop_s
            # Wrapped distance relative to chord window [start_s - fade/2, end_s + fade/2]
            rel_t = (t_mod - start_s) % loop_s
            if rel_t > loop_s - fade:
                rel_t -= loop_s
            dur = end_s - start_s
            if -fade * 0.5 < rel_t < dur + fade * 0.5:
                if rel_t < fade * 0.5:
                    env = 0.5 * (1.0 - math.cos(math.pi * (rel_t + fade * 0.5) / fade))
                elif rel_t > dur - fade * 0.5:
                    env = 0.5 * (1.0 - math.cos(math.pi * (dur + fade * 0.5 - rel_t) / fade))
                else:
                    env = 1.0
                t = i * inv_sr
                s = 0.0
                for freq, amp in chord_specs:
                    s += amp * sin(TWO_PI * freq * t)
                tonal[i] += s * env * 0.48

    # Subtle pulsing fifth drone underpinning entire 14.0s continuously
    d2 = quantize_loop_freq(NOTE_HZ["D2"], loop_s)
    a2 = quantize_loop_freq(NOTE_HZ["A2"], loop_s)
    pulse_f = 16.0 / loop_s  # ~68.6 BPM rhythmic pulse
    for i in range(ext_n):
        t = i * inv_sr
        sub_pulse = 0.72 + 0.28 * sin(TWO_PI * pulse_f * t)
        tonal[i] += (0.20 * sin(TWO_PI * d2 * t) + 0.10 * sin(TWO_PI * a2 * t)) * sub_pulse

    tonal = biquad_filter(tonal, "lowpass", 920.0, q=0.72)

    # Subtle distant war-drum heartbeat pulses (~72 BPM -> 0.875s beat grid across 14s = 16 beats)
    drums = [0.0] * ext_n
    beat = 14.0 / 16.0  # 0.875s (~68.6 BPM, heartbeat double-pulse at 1.75s)
    for b in range(18):  # include overlap beats at 14.0s and 14.875s
        t_beat = b * beat
        if b % 2 == 0:
            add_war_drum(drums, t_beat, 0.34, pitch_hz=56.0)
            add_war_drum(drums, t_beat + 0.28, 0.20, pitch_hz=48.0)
        else:
            add_war_drum(drums, t_beat + 0.05, 0.11, pitch_hz=52.0)

    # Sparse tense bell accents
    bells = [0.0] * ext_n
    accents = [
        (0.875, "A4", 0.18, 1.1, 0.70),
        (2.625, "F4", 0.16, 1.0, 0.65),
        (4.375, "E5", 0.15, 1.2, 0.75),
        (6.125, "C5", 0.16, 1.1, 0.68),
        (7.875, "Bb4", 0.19, 1.3, 0.72),
        (9.625, "D5", 0.17, 1.1, 0.70),
        (11.375, "E5", 0.15, 1.2, 0.75),
        (13.125, "G4", 0.17, 1.0, 0.65),
    ]
    for st, note, amp, dec, met in accents:
        add_bell_note(bells, st, NOTE_HZ[note], amp, dec, metallic=met)
        if st < overlap_s:
            add_bell_note(bells, st + loop_s, NOTE_HZ[note], amp, dec, metallic=met)

    # Stormy windswept harmonics + distant thunder rumble
    raw_pink = pink_noise_buffer(ext_n, rng)
    wind_mid = biquad_filter(raw_pink, "bandpass", 520.0, q=1.2)
    wind_air = biquad_filter(raw_pink, "bandpass", 1380.0, q=1.6)
    wind = [0.0] * ext_n
    swell_f = 2.0 / loop_s
    for i in range(ext_n):
        t = i * inv_sr
        gust = 0.62 + 0.38 * sin(TWO_PI * swell_f * t + 0.3)
        wind[i] = (wind_mid[i] * 0.25 + wind_air[i] * 0.14) * gust

    drums_lp = biquad_filter(drums, "lowpass", 340.0, q=0.7)
    perc_and_bells = [drums_lp[i] + bells[i] + wind[i] * 0.85 for i in range(ext_n)]
    reverb_bed = apply_cathedral_reverb(perc_and_bells, wet=0.38, decay=0.78)
    noise_layer = [reverb_bed[i] + drums_lp[i] * 0.55 for i in range(ext_n)]

    mixed = crossfade_loop(tonal, noise_layer, loop_n, over_n)
    return finalize_loop(mixed, target_peak=0.80, drive=1.18)


def gen_amb_sky_wind(rng: random.Random) -> list[float]:
    """10.0s high-altitude cloud-abyss wind bed with two subtle distant thunder swells."""
    loop_s = 10.0
    overlap_s = 1.0
    loop_n = int(loop_s * SAMPLE_RATE)
    over_n = int(overlap_s * SAMPLE_RATE)
    ext_n = loop_n + over_n

    raw_pink = pink_noise_buffer(ext_n, rng)
    brown_bed = one_pole_lowpass(raw_pink, 140.0)
    wind_body = biquad_filter(raw_pink, "bandpass", 290.0, q=0.9)
    wind_howl = biquad_filter(raw_pink, "bandpass", 740.0, q=2.1)
    wind_air = biquad_filter(raw_pink, "bandpass", 1650.0, q=1.4)

    # Subtle distant rolling thunder swells around t = 2.4s and t = 7.3s
    thunder_raw = biquad_filter(pink_noise_buffer(ext_n, rng), "lowpass", 82.0, q=0.8)
    thunder_raw = one_pole_lowpass(thunder_raw, 65.0)

    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    f1 = 1.0 / loop_s
    f2 = 2.0 / loop_s
    f3 = 3.0 / loop_s

    noise_layer = [0.0] * ext_n
    for i in range(ext_n):
        t = i * inv_sr
        swell_a = 0.72 + 0.28 * sin(TWO_PI * f1 * t)
        swell_b = 0.65 + 0.35 * sin(TWO_PI * f2 * t + 1.2)
        swell_c = 0.55 + 0.45 * sin(TWO_PI * f3 * t + 2.3)

        w = (
            brown_bed[i] * 0.45 * swell_a
            + wind_body[i] * 0.42 * swell_b
            + wind_howl[i] * 0.16 * swell_c
            + wind_air[i] * 0.08 * swell_b
        )

        # Two distant rolling thunder envelopes (Gaussian-like smooth rises + rolling tail)
        t_mod = t % loop_s
        th_env = 0.0
        for tc, width, amp in ((2.4, 0.85, 0.52), (7.3, 1.05, 0.44)):
            d = t_mod - tc
            if -2.5 < d < 3.5:
                rumble_mod = 0.78 + 0.22 * sin(TWO_PI * 3.1 * t_mod)
                th_env += amp * exp(-(d * d) / (2.0 * width * width)) * rumble_mod

        noise_layer[i] = w + thunder_raw[i] * th_env * 1.4

    tonal_zero = [0.0] * ext_n
    mixed = crossfade_loop(tonal_zero, noise_layer, loop_n, over_n)
    return finalize_loop(mixed, target_peak=0.72, drive=1.08)


# ---------------------------------------------------------------------------
# 15 Crisp Game & UI SFX
# ---------------------------------------------------------------------------

def gen_sfx_ui_click(rng: random.Random) -> list[float]:
    """0.09s tactile carved-stone & antique bronze latch click."""
    n = int(0.09 * SAMPLE_RATE)
    noise = biquad_filter(pink_noise_buffer(n, rng), "bandpass", 1550.0, q=1.5)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    phase = 0.0
    for i in range(n):
        t = i * inv_sr
        # Carved-stone click transient
        f_thud = 290.0 * exp(-t / 0.012) + 125.0
        phase += TWO_PI * f_thud * inv_sr
        stone = sin(phase) * exp(-t / 0.016) * 0.55 + noise[i] * exp(-t / 0.011) * 0.85
        # Antique bronze latch ping
        bronze = (
            0.30 * sin(TWO_PI * 2280.0 * t) * exp(-t / 0.022)
            + 0.16 * sin(TWO_PI * 3720.0 * t) * exp(-t / 0.014)
        )
        out[i] = stone + bronze
    return finalize_sfx(out, target_peak=0.82, fade_in_ms=1.0, fade_out_ms=12.0)


def gen_sfx_ui_hover(rng: random.Random) -> list[float]:
    """0.07s subtle soft bronze bell-tap."""
    n = int(0.07 * SAMPLE_RATE)
    noise = biquad_filter(pink_noise_buffer(n, rng), "bandpass", 2600.0, q=2.0)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    for i in range(n):
        t = i * inv_sr
        env = (1.0 - exp(-t / 0.0025)) * exp(-t / 0.018)
        bell = (
            0.65 * sin(TWO_PI * 1320.0 * t)
            + 0.32 * sin(TWO_PI * 2640.0 * t) * exp(-t / 0.012)
            + 0.14 * sin(TWO_PI * 3560.0 * t) * exp(-t / 0.008)
        )
        out[i] = bell * env + noise[i] * exp(-t / 0.008) * 0.15
    return finalize_sfx(out, target_peak=0.78, fade_in_ms=2.0, fade_out_ms=15.0)


def gen_sfx_bridge_place(rng: random.Random) -> list[float]:
    """0.42s heavy stone slab locking into place + warm bronze resonance."""
    n = int(0.42 * SAMPLE_RATE)
    raw = pink_noise_buffer(n, rng)
    grit = biquad_filter(raw, "bandpass", 620.0, q=1.1)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    ph1 = ph2 = 0.0
    lock_idx = int(0.055 * SAMPLE_RATE)

    for i in range(n):
        t = i * inv_sr
        # Primary heavy stone slab drop
        f1 = 48.0 + 95.0 * exp(-t / 0.024)
        ph1 += TWO_PI * f1 * inv_sr
        thud1 = sin(ph1) * exp(-t / 0.075) * 0.78 + grit[i] * exp(-t / 0.045) * 0.55

        # Secondary mechanical lock click at 55ms
        thud2 = 0.0
        if i >= lock_idx:
            t2 = (i - lock_idx) * inv_sr
            f2 = 74.0 + 130.0 * exp(-t2 / 0.016)
            ph2 += TWO_PI * f2 * inv_sr
            thud2 = sin(ph2) * exp(-t2 / 0.045) * 0.45 + grit[i] * exp(-t2 / 0.025) * 0.40

        # Warm antique bronze resonance
        bronze = (
            0.22 * sin(TWO_PI * 220.0 * t) * exp(-t / 0.20)
            + 0.14 * sin(TWO_PI * 330.0 * t) * exp(-t / 0.16)
            + 0.09 * sin(TWO_PI * 587.3 * t) * exp(-t / 0.12)
        )
        out[i] = thud1 + thud2 + bronze

    out = apply_cathedral_reverb(out, wet=0.18, decay=0.62)
    return finalize_sfx(out, target_peak=0.82, drive=1.25, fade_in_ms=2.0, fade_out_ms=25.0)


def gen_sfx_bridge_rotate(rng: random.Random) -> list[float]:
    """0.14s crisp stone-ratchet 90-degree mechanical click."""
    n = int(0.14 * SAMPLE_RATE)
    grit = biquad_filter(pink_noise_buffer(n, rng), "bandpass", 1850.0, q=1.4)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    clicks = ((0.0, 0.70, 420.0), (0.036, 0.55, 510.0), (0.072, 0.85, 620.0))

    for start_s, amp, f_base in clicks:
        s_idx = int(start_s * SAMPLE_RATE)
        for i in range(s_idx, n):
            t = (i - s_idx) * inv_sr
            if t > 0.055:
                break
            tick = (
                sin(TWO_PI * f_base * t) * exp(-t / 0.012)
                + 0.5 * sin(TWO_PI * f_base * 2.4 * t) * exp(-t / 0.008)
                + grit[i] * exp(-t / 0.010) * 1.1
            )
            out[i] += tick * amp
    return finalize_sfx(out, target_peak=0.82, fade_in_ms=1.5, fade_out_ms=14.0)


def gen_sfx_bridge_invalid(rng: random.Random) -> list[float]:
    """0.24s low dull muted stone thump."""
    n = int(0.24 * SAMPLE_RATE)
    noise = biquad_filter(pink_noise_buffer(n, rng), "lowpass", 320.0, q=0.7)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    ph = 0.0
    for i in range(n):
        t = i * inv_sr
        f = 52.0 + 48.0 * exp(-t / 0.025)
        ph += TWO_PI * f * inv_sr
        dull_body = sin(ph) * 0.75 + 0.35 * sin(TWO_PI * 118.0 * t) + 0.28 * sin(TWO_PI * 126.0 * t)
        env = (1.0 - exp(-t / 0.005)) * exp(-t / 0.068)
        out[i] = dull_body * env + noise[i] * exp(-t / 0.045) * 0.45
    out = biquad_filter(out, "lowpass", 380.0, q=0.7)
    return finalize_sfx(out, target_peak=0.82, fade_in_ms=2.0, fade_out_ms=22.0)


def gen_sfx_bridge_collapse(rng: random.Random) -> list[float]:
    """1.15s cascading crumbling masonry rumble fading into the abyss."""
    n = int(1.15 * SAMPLE_RATE)
    raw = pink_noise_buffer(n, rng)
    rumble_lp = biquad_filter(raw, "lowpass", 240.0, q=0.8)
    debris_bp = biquad_filter(raw, "bandpass", 950.0, q=1.0)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE

    # Initial heavy structural crack + abyssal rumble bed
    for i in range(n):
        t = i * inv_sr
        crack_env = exp(-t / 0.07)
        rumble_env = (1.0 - exp(-t / 0.04)) * exp(-t / 0.42)
        out[i] = (
            debris_bp[i] * (0.65 * crack_env + 0.35 * exp(-t / 0.32))
            + rumble_lp[i] * rumble_env * 1.35
        )

    # 10 cascading falling stone chunks with descending pitch & level
    for k in range(10):
        st_s = 0.03 + k * 0.075 + rng.uniform(-0.015, 0.02)
        s_idx = max(0, int(st_s * SAMPLE_RATE))
        f0 = 165.0 - k * 9.0 + rng.uniform(-12.0, 12.0)
        amp = 0.58 * (0.88 ** k)
        for i in range(s_idx, n):
            t_loc = (i - s_idx) * inv_sr
            if t_loc > 0.22:
                break
            thud = sin(TWO_PI * (f0 * (0.55 + 0.45 * exp(-t_loc / 0.02))) * t_loc)
            out[i] += (thud * exp(-t_loc / 0.055) + debris_bp[i] * exp(-t_loc / 0.03) * 0.7) * amp

    out = apply_cathedral_reverb(out, wet=0.30, decay=0.72)
    return finalize_sfx(out, target_peak=0.82, drive=1.2, fade_in_ms=2.0, fade_out_ms=60.0)


def gen_sfx_build_turret(rng: random.Random) -> list[float]:
    """0.48s gothic foundry hammer strike + masonry lock."""
    n = int(0.48 * SAMPLE_RATE)
    grit = biquad_filter(pink_noise_buffer(n, rng), "bandpass", 1400.0, q=1.2)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    slam_idx = int(0.13 * SAMPLE_RATE)
    ph_slam = 0.0

    for i in range(n):
        t = i * inv_sr
        # Anvil / foundry hammer metallic ring
        hammer = (
            0.50 * sin(TWO_PI * 640.0 * t) * exp(-t / 0.16)
            + 0.36 * sin(TWO_PI * 1190.0 * t) * exp(-t / 0.11)
            + 0.24 * sin(TWO_PI * 1940.0 * t) * exp(-t / 0.07)
            + 0.15 * sin(TWO_PI * 2980.0 * t) * exp(-t / 0.04)
            + grit[i] * exp(-t / 0.018) * 0.65
        )
        # Masonry lock thud at 130ms
        lock = 0.0
        if i >= slam_idx:
            t2 = (i - slam_idx) * inv_sr
            f_lock = 58.0 + 110.0 * exp(-t2 / 0.022)
            ph_slam += TWO_PI * f_lock * inv_sr
            lock = sin(ph_slam) * exp(-t2 / 0.075) * 0.72 + grit[i] * exp(-t2 / 0.03) * 0.45
        out[i] = hammer + lock

    out = apply_cathedral_reverb(out, wet=0.22, decay=0.66)
    return finalize_sfx(out, target_peak=0.82, drive=1.2, fade_in_ms=1.5, fade_out_ms=30.0)


def gen_sfx_cannon_fire(rng: random.Random) -> list[float]:
    """0.45s punchy storm-cannon boom + crackling electric lightning whip."""
    n = int(0.45 * SAMPLE_RATE)
    raw = pink_noise_buffer(n, rng)
    boom_noise = biquad_filter(raw, "lowpass", 520.0, q=0.8)
    spark_noise = biquad_filter(raw, "highpass", 2200.0, q=0.9)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    ph_boom = 0.0
    ph_whip = 0.0

    for i in range(n):
        t = i * inv_sr
        # Deep punchy cannon boom
        f_boom = 42.0 + 145.0 * exp(-t / 0.028)
        ph_boom += TWO_PI * f_boom * inv_sr
        boom = sin(ph_boom) * exp(-t / 0.11) * 0.85 + boom_noise[i] * exp(-t / 0.095) * 0.90

        # Crackling electric lightning whip sweeping downward with FM buzz
        f_whip = 320.0 + 2100.0 * exp(-t / 0.055)
        ph_whip += TWO_PI * (f_whip + 190.0 * sin(TWO_PI * 115.0 * t)) * inv_sr
        crackle_gate = 1.0 if (i % 97 < 32 or rng.random() < 0.25) else 0.35
        whip = (
            0.34 * sin(ph_whip) * exp(-t / 0.09)
            + spark_noise[i] * crackle_gate * exp(-t / 0.08) * 0.72
        )
        out[i] = boom + whip

    out = apply_cathedral_reverb(out, wet=0.22, decay=0.68)
    return finalize_sfx(out, target_peak=0.82, drive=1.35, fade_in_ms=1.0, fade_out_ms=28.0)


def gen_sfx_turret_hit(rng: random.Random) -> list[float]:
    """0.26s crisp stone/metal impact crunch + spark sizzle."""
    n = int(0.26 * SAMPLE_RATE)
    raw = pink_noise_buffer(n, rng)
    crunch = biquad_filter(raw, "bandpass", 1100.0, q=1.0)
    sizzle = biquad_filter(raw, "highpass", 3100.0, q=0.9)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    ph = 0.0
    for i in range(n):
        t = i * inv_sr
        f = 75.0 + 160.0 * exp(-t / 0.015)
        ph += TWO_PI * f * inv_sr
        impact = sin(ph) * exp(-t / 0.045) * 0.70 + crunch[i] * exp(-t / 0.038) * 0.90
        metal = 0.26 * sin(TWO_PI * 910.0 * t) * exp(-t / 0.055) + 0.16 * sin(TWO_PI * 1640.0 * t) * exp(-t / 0.04)
        spark = sizzle[i] * exp(-t / 0.075) * 0.55
        out[i] = impact + metal + spark
    return finalize_sfx(out, target_peak=0.82, drive=1.25, fade_in_ms=1.0, fade_out_ms=20.0)


def gen_sfx_geyser_consecrate(rng: random.Random) -> list[float]:
    """1.10s shimmering ascending cyan crystalline arpeggio chord (D5-F5-A5-D6)."""
    n = int(1.10 * SAMPLE_RATE)
    out = [0.0] * n
    arp = [
        (0.00, NOTE_HZ["D5"], 0.34, 0.52),
        (0.09, NOTE_HZ["F5"], 0.32, 0.54),
        (0.18, NOTE_HZ["A5"], 0.34, 0.58),
        (0.28, NOTE_HZ["D6"], 0.38, 0.65),
    ]
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE

    for start_s, freq, amp, dec in arp:
        s_idx = int(start_s * SAMPLE_RATE)
        for i in range(s_idx, n):
            t = (i - s_idx) * inv_sr
            att = min(1.0, t / 0.012)
            # Crystalline shimmer with gentle detuned pair
            tone = (
                1.00 * sin(TWO_PI * freq * t) * exp(-t / dec)
                + 0.36 * sin(TWO_PI * (freq * 1.003) * t) * exp(-t / (dec * 0.9))
                + 0.32 * sin(TWO_PI * (freq * 2.0) * t) * exp(-t / (dec * 0.65))
                + 0.14 * sin(TWO_PI * (freq * 3.01) * t) * exp(-t / (dec * 0.40))
            )
            out[i] += tone * amp * att

    # Ethereal cyan mist shimmer layer
    shimmer = biquad_filter(pink_noise_buffer(n, rng), "bandpass", 3400.0, q=2.2)
    for i in range(n):
        t = i * inv_sr
        mist_env = (1.0 - exp(-t / 0.12)) * exp(-t / 0.52)
        out[i] += shimmer[i] * mist_env * 0.18

    out = apply_cathedral_reverb(out, wet=0.38, decay=0.80)
    return finalize_sfx(out, target_peak=0.82, drive=1.12, fade_in_ms=4.0, fade_out_ms=55.0)


def gen_sfx_priest_command(rng: random.Random) -> list[float]:
    """0.38s resonant mystic temple chime (A4 + E5 harmonics)."""
    n = int(0.38 * SAMPLE_RATE)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    f_a4 = NOTE_HZ["A4"]
    f_e5 = NOTE_HZ["E5"]

    for i in range(n):
        t = i * inv_sr
        att = 1.0 - exp(-t / 0.004)
        chime_a = (
            0.58 * sin(TWO_PI * f_a4 * t) * exp(-t / 0.16)
            + 0.25 * sin(TWO_PI * f_a4 * 2.0 * t) * exp(-t / 0.10)
            + 0.10 * sin(TWO_PI * f_a4 * 3.0 * t) * exp(-t / 0.06)
        )
        # Slight 35ms stagger on E5 for luminous temple depth
        chime_e = 0.0
        if t >= 0.032:
            te = t - 0.032
            atte = 1.0 - exp(-te / 0.004)
            chime_e = (
                0.50 * sin(TWO_PI * f_e5 * te) * exp(-te / 0.15)
                + 0.20 * sin(TWO_PI * f_e5 * 2.0 * te) * exp(-te / 0.09)
            ) * atte
        out[i] = chime_a * att + chime_e

    out = apply_cathedral_reverb(out, wet=0.30, decay=0.72)
    return finalize_sfx(out, target_peak=0.82, fade_in_ms=2.0, fade_out_ms=25.0)


def gen_sfx_priest_stun(rng: random.Random) -> list[float]:
    """0.72s dramatic lightning crack + descending resonant stun hum."""
    n = int(0.72 * SAMPLE_RATE)
    raw = pink_noise_buffer(n, rng)
    crack_bp = biquad_filter(raw, "bandpass", 2400.0, q=0.9)
    low_boom = biquad_filter(raw, "lowpass", 280.0, q=0.8)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    ph = 0.0

    for i in range(n):
        t = i * inv_sr
        # Sharp lightning bolt snap at t=0
        snap = crack_bp[i] * exp(-t / 0.035) * 1.1 + low_boom[i] * exp(-t / 0.075) * 0.9

        # Descending resonant stun hum (420 Hz -> 95 Hz) with electric vibrato
        f_hum = 95.0 + 325.0 * exp(-t / 0.22)
        vib = 1.0 + 0.025 * sin(TWO_PI * 19.0 * t)
        ph += TWO_PI * f_hum * vib * inv_sr
        hum_env = (1.0 - exp(-t / 0.02)) * exp(-t / 0.30)
        hum = (
            0.52 * sin(ph)
            + 0.24 * sin(ph * 2.0)
            + 0.14 * sin(ph * 3.0)
        ) * hum_env
        out[i] = snap + hum

    out = apply_cathedral_reverb(out, wet=0.28, decay=0.72)
    return finalize_sfx(out, target_peak=0.82, drive=1.3, fade_in_ms=1.5, fade_out_ms=40.0)


def gen_sfx_sacrifice_rune(rng: random.Random) -> list[float]:
    """1.35s deep ritual bronze gong + rising ethereal fifth chant swell."""
    n = int(1.35 * SAMPLE_RATE)
    out = [0.0] * n
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE

    # Deep ritual bronze gong (D2=73.4, A2=110, D3=146.8 + shimmering gong partials)
    gong_modes = [
        (NOTE_HZ["D2"], 0.45, 0.72),
        (NOTE_HZ["A2"], 0.30, 0.65),
        (NOTE_HZ["D3"], 0.26, 0.58),
        (NOTE_HZ["D3"] * 1.58, 0.18, 0.42),
        (NOTE_HZ["D3"] * 2.41, 0.14, 0.34),
        (NOTE_HZ["D3"] * 3.17, 0.09, 0.26),
    ]
    chant_notes = (NOTE_HZ["D4"], NOTE_HZ["A4"], NOTE_HZ["D5"])

    for i in range(n):
        t = i * inv_sr
        att_g = 1.0 - exp(-t / 0.015)
        gong = 0.0
        for gf, ga, gd in gong_modes:
            # Classic gong bloom: slight pitch shimmer + slow bloom
            gong += ga * sin(TWO_PI * gf * t) * exp(-t / gd)

        # Rising ethereal fifth chant swell peaking around t = 0.75s
        if t < 0.78:
            swell_env = (0.5 * (1.0 - math.cos(math.pi * t / 0.78))) ** 1.4
        else:
            swell_env = exp(-(t - 0.78) / 0.26)

        chant = 0.0
        for cf in chant_notes:
            chant += (
                0.24 * sin(TWO_PI * cf * t)
                + 0.12 * sin(TWO_PI * (cf * 1.004) * t)
                + 0.10 * sin(TWO_PI * cf * 2.0 * t) * swell_env
            )
        out[i] = gong * att_g + chant * swell_env

    # Subtle mystical airy breath
    breath = biquad_filter(pink_noise_buffer(n, rng), "bandpass", 620.0, q=1.8)
    for i in range(n):
        t = i * inv_sr
        b_env = (1.0 - exp(-t / 0.30)) * exp(-t / 0.60)
        out[i] += breath[i] * b_env * 0.16

    out = apply_cathedral_reverb(out, wet=0.40, decay=0.82)
    return finalize_sfx(out, target_peak=0.82, drive=1.15, fade_in_ms=4.0, fade_out_ms=65.0)


def add_brass_voice(buf: list[float], start_s: float, dur_s: float, freq: float, amp: float) -> None:
    """Add a warm band-limited brass horn voice with natural bloom."""
    s_idx = int(start_s * SAMPLE_RATE)
    e_idx = min(len(buf), int((start_s + dur_s) * SAMPLE_RATE))
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    harms = [(k, 1.0 / (k ** 1.25)) for k in range(1, 9) if freq * k < 6500.0]

    for i in range(s_idx, e_idx):
        t = (i - s_idx) * inv_sr
        att = 1.0 - exp(-t / 0.045)
        rel = exp(-(t - (dur_s - 0.35)) / 0.18) if t > dur_s - 0.35 else 1.0
        bright = 0.45 + 0.55 * min(1.0, t / 0.12)
        val = 0.0
        for k, ha in harms:
            h_weight = ha * (bright if k > 2 else 1.0)
            val += h_weight * sin(TWO_PI * freq * k * t)
        buf[i] += val * amp * att * rel


def gen_sfx_victory_fanfare(rng: random.Random) -> list[float]:
    """2.10s triumphant mythic brass-and-chime D-major chord fanfare (D4-F#4-A4-D5-F#5)."""
    n = int(2.10 * SAMPLE_RATE)
    out = [0.0] * n

    # Heroic ascending motif leading into radiant full D-major chord at t = 0.42s
    add_brass_voice(out, 0.00, 0.24, NOTE_HZ["D4"], 0.24)
    add_brass_voice(out, 0.14, 0.26, NOTE_HZ["A4"], 0.24)
    add_brass_voice(out, 0.28, 0.26, NOTE_HZ["D5"], 0.25)

    chord = ("D4", "F#4", "A4", "D5", "F#5")
    for idx_n, nname in enumerate(chord):
        amp = 0.26 if idx_n in (0, 2) else 0.22
        add_brass_voice(out, 0.42, 1.55, NOTE_HZ[nname], amp)
        add_bell_note(out, 0.42 + idx_n * 0.025, NOTE_HZ[nname], 0.18, 0.95, metallic=0.45)

    # Extra high F#5 chime sparkle & timpani punch at climax
    add_bell_note(out, 0.55, NOTE_HZ["D5"], 0.16, 1.0, metallic=0.5)
    add_war_drum(out, 0.00, 0.25, pitch_hz=73.4)
    add_war_drum(out, 0.42, 0.45, pitch_hz=73.4)

    out = apply_cathedral_reverb(out, wet=0.36, decay=0.80)
    return finalize_sfx(out, target_peak=0.82, drive=1.15, fade_in_ms=3.0, fade_out_ms=75.0)


def add_cathedral_bell(buf: list[float], start_s: float, freq: float, amp: float, decay_s: float) -> None:
    """Add a deep solemn gothic church bell with classic minor-third partial."""
    s_idx = int(start_s * SAMPLE_RATE)
    sin = math.sin
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    # Classic European church bell partial ratios (hum=0.5, prime=1.0, tierce=1.2, quint=1.5, nominal=2.0)
    modes = [
        (0.5, 0.55, 1.25),
        (1.0, 1.00, 1.00),
        (1.2, 0.48, 0.85),
        (1.5, 0.30, 0.70),
        (2.0, 0.42, 0.58),
        (2.6, 0.16, 0.38),
        (3.0, 0.14, 0.32),
    ]
    for i in range(s_idx, len(buf)):
        t = (i - s_idx) * inv_sr
        att = 1.0 - exp(-t / 0.008)
        val = 0.0
        for ratio, ma, md in modes:
            val += ma * sin(TWO_PI * (freq * ratio) * t) * exp(-t / (decay_s * md))
        buf[i] += val * amp * att


def gen_sfx_defeat_toll(rng: random.Random) -> list[float]:
    """2.15s solemn deep gothic cathedral bell toll descending in D minor."""
    n = int(2.15 * SAMPLE_RATE)
    out = [0.0] * n

    # Descending D-minor tolls: A3 -> F3 -> D3 (with deep D2 sub resonance)
    add_cathedral_bell(out, 0.00, NOTE_HZ["A3"], 0.34, 0.95)
    add_cathedral_bell(out, 0.48, NOTE_HZ["F3"], 0.38, 1.05)
    add_cathedral_bell(out, 0.96, NOTE_HZ["D3"], 0.46, 1.25)

    # Low ominous wind gust underneath
    wind = biquad_filter(pink_noise_buffer(n, rng), "bandpass", 240.0, q=1.2)
    exp = math.exp
    inv_sr = 1.0 / SAMPLE_RATE
    for i in range(n):
        t = i * inv_sr
        w_env = (1.0 - exp(-t / 0.18)) * exp(-t / 1.15)
        out[i] += wind[i] * w_env * 0.18

    out = apply_cathedral_reverb(out, wet=0.42, decay=0.83)
    return finalize_sfx(out, target_peak=0.82, drive=1.15, fade_in_ms=3.0, fade_out_ms=90.0)


# ---------------------------------------------------------------------------
# Manifest & Runner
# ---------------------------------------------------------------------------

def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    out_dir = repo_root / "godot" / "assets" / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(SEED)

    generators = [
        ("bgm_nimbus_menu.wav", gen_bgm_nimbus_menu),
        ("bgm_battle_storm.wav", gen_bgm_battle_storm),
        ("amb_sky_wind.wav", gen_amb_sky_wind),
        ("sfx_ui_click.wav", gen_sfx_ui_click),
        ("sfx_ui_hover.wav", gen_sfx_ui_hover),
        ("sfx_bridge_place.wav", gen_sfx_bridge_place),
        ("sfx_bridge_rotate.wav", gen_sfx_bridge_rotate),
        ("sfx_bridge_invalid.wav", gen_sfx_bridge_invalid),
        ("sfx_bridge_collapse.wav", gen_sfx_bridge_collapse),
        ("sfx_build_turret.wav", gen_sfx_build_turret),
        ("sfx_cannon_fire.wav", gen_sfx_cannon_fire),
        ("sfx_turret_hit.wav", gen_sfx_turret_hit),
        ("sfx_geyser_consecrate.wav", gen_sfx_geyser_consecrate),
        ("sfx_priest_command.wav", gen_sfx_priest_command),
        ("sfx_priest_stun.wav", gen_sfx_priest_stun),
        ("sfx_sacrifice_rune.wav", gen_sfx_sacrifice_rune),
        ("sfx_victory_fanfare.wav", gen_sfx_victory_fanfare),
        ("sfx_defeat_toll.wav", gen_sfx_defeat_toll),
    ]

    total_bytes = 0
    for filename, fn in generators:
        samples = fn(rng)
        target = out_dir / filename
        write_wav(target, samples)
        size = target.stat().st_size
        total_bytes += size
        dur = len(samples) / SAMPLE_RATE
        peak = max((abs(s) for s in samples), default=0.0)
        print(f"Generated {filename:<26} | {dur:5.2f}s | {size:8d} bytes | peak={peak:.3f}")

    print(f"Total: {len(generators)} files, {total_bytes / (1024 * 1024):.2f} MB in {out_dir}")


if __name__ == "__main__":
    main()
