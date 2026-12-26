#!/usr/bin/env python3
"""
Crunch Lab Sim - Procedural Physical-Modeling ASMR Audio Synthesizer (CC0 / 100% Original)
Synthesizes natural tactile ASMR sound effects synced to physics collision events from events.json:
  - glass_shatter: rapid cascading high-Q glass modal resonances + micro-crack transients
  - glass_clink: crisp inharmonic crystal/glass bell-plate clinks
  - marble_click: ultra-short woody/glassy impulse clicks with tight ceramic modes
  - metal_hit: low body thud + brushed steel inharmonic overtones
  - domino_clack: snappy tactile ceramic/metal slap clicks
  - press_hum: subtle low-frequency hydraulic servo hum + tactile compression crunches
Strictly NO music. Stereo panning + subtle studio early reflections.
"""

import json
import math
import sys
import wave
import numpy as np

SR = 48000


def _biquad_bandpass(x, f0, q, sr=SR):
    """Simple 2nd-order bandpass filter in pure numpy (via FFT for speed & stability)."""
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    bw = f0 / max(q, 0.5)
    # Smooth resonant bandpass transfer function
    resp = 1.0 / np.sqrt(1.0 + ((freqs * freqs - f0 * f0) / np.maximum(freqs * bw, 1e-6)) ** 2)
    resp[0] = 0.0
    return np.fft.irfft(np.fft.rfft(x) * resp, n=n)


def _highpass(x, cutoff, sr=SR):
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    resp = (freqs / np.maximum(cutoff, 1.0)) ** 2
    resp = resp / (1.0 + resp)
    return np.fft.irfft(np.fft.rfft(x) * resp, n=n)


def synth_glass_clink(rng, intensity, pitch):
    dur = rng.uniform(0.09, 0.22)
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros(n, dtype=np.float64)

    # Inharmonic glass shard modal frequencies (2.2 kHz - 9.2 kHz)
    base = rng.uniform(2100.0, 3800.0) * pitch
    ratios = [1.0, 1.47, 2.09, 2.76, 3.41, 4.18]
    for k, r in enumerate(ratios):
        f = base * r * rng.uniform(0.97, 1.03)
        if f > 16000:
            continue
        decay = rng.uniform(22.0, 55.0) * (1.0 + 0.35 * k)
        amp = (0.55 ** k) * rng.uniform(0.7, 1.2)
        out += amp * np.sin(2.0 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-decay * t)

    # Crisp micro-crack transient (3ms high-passed noise burst)
    crack_n = min(n, int(SR * 0.006))
    noise = rng.standard_normal(crack_n)
    noise = _highpass(noise, 3000.0) * np.exp(-np.arange(crack_n) / (SR * 0.0012))
    out[:crack_n] += 0.65 * noise

    # Smooth 0.3ms attack to avoid digital clicks
    atk = min(n, int(SR * 0.0003))
    out[:atk] *= np.linspace(0.0, 1.0, atk)
    peak = np.max(np.abs(out)) + 1e-9
    return (out / peak) * (0.28 * intensity)


def synth_glass_shatter(rng, intensity, pitch):
    dur = rng.uniform(0.28, 0.48)
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Initial heavy fracture crunch
    crunch_n = min(n, int(SR * 0.045))
    cr = rng.standard_normal(crunch_n)
    cr = _biquad_bandpass(cr, 3200.0 * pitch, 1.2) * np.exp(-np.arange(crunch_n) / (SR * 0.010))
    # Add low-mid structural snap
    thud = _biquad_bandpass(rng.standard_normal(crunch_n), 420.0, 2.0) * np.exp(-np.arange(crunch_n) / (SR * 0.008))
    out[:crunch_n] += 0.8 * cr + 0.5 * thud

    # Cascade of 12-20 tiny glass shards clinking over 250ms
    num_shards = rng.integers(12, 21)
    for _ in range(num_shards):
        offset = int(rng.exponential(0.065) * SR)
        if offset >= n - 200:
            continue
        clink = synth_glass_clink(rng, intensity * rng.uniform(0.35, 0.9), pitch * rng.uniform(0.85, 1.35))
        end = min(n, offset + len(clink))
        out[offset:end] += clink[: end - offset]

    peak = np.max(np.abs(out)) + 1e-9
    return (out / peak) * (0.58 * intensity)


def synth_marble_click(rng, intensity, pitch):
    dur = rng.uniform(0.035, 0.075)
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros(n, dtype=np.float64)

    # Tight glassy/ceramic sphere modes (2.8 kHz - 7.5 kHz)
    base = rng.uniform(2600.0, 4400.0) * pitch
    for k, r in enumerate([1.0, 1.62, 2.38]):
        f = base * r
        if f > 15000:
            continue
        decay = rng.uniform(75.0, 140.0) * (1.0 + 0.3 * k)
        out += (0.6 ** k) * np.sin(2.0 * np.pi * f * t) * np.exp(-decay * t)

    # Ultra-short crisp contact impulse (1.5ms)
    imp_n = min(n, int(SR * 0.003))
    imp = _biquad_bandpass(rng.standard_normal(imp_n), 4200.0 * pitch, 1.8)
    imp *= np.exp(-np.arange(imp_n) / (SR * 0.0005))
    out[:imp_n] += 0.9 * imp

    peak = np.max(np.abs(out)) + 1e-9
    return (out / peak) * (0.36 * intensity)


def synth_domino_clack(rng, intensity, pitch):
    dur = rng.uniform(0.045, 0.095)
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros(n, dtype=np.float64)

    # Crisp woody-ceramic tile resonance (900 Hz - 3.6 kHz)
    base = rng.uniform(950.0, 1550.0) * pitch
    for k, r in enumerate([1.0, 1.82, 2.94, 4.12]):
        f = base * r
        decay = rng.uniform(55.0, 110.0) * (1.0 + 0.25 * k)
        out += (0.65 ** k) * np.sin(2.0 * np.pi * f * t) * np.exp(-decay * t)

    slap_n = min(n, int(SR * 0.006))
    slap = _biquad_bandpass(rng.standard_normal(slap_n), 2400.0 * pitch, 1.4)
    slap *= np.exp(-np.arange(slap_n) / (SR * 0.0012))
    out[:slap_n] += 0.85 * slap

    peak = np.max(np.abs(out)) + 1e-9
    return (out / peak) * (0.42 * intensity)


def synth_metal_hit(rng, intensity, pitch):
    dur = rng.uniform(0.18, 0.35)
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros(n, dtype=np.float64)

    # Deep body thump + metallic ring
    out += 0.7 * np.sin(2.0 * np.pi * 165.0 * pitch * t) * np.exp(-32.0 * t)
    base = rng.uniform(750.0, 1250.0) * pitch
    for k, r in enumerate([1.0, 1.58, 2.24, 3.19, 4.45]):
        f = base * r
        decay = rng.uniform(14.0, 34.0) * (1.0 + 0.3 * k)
        out += (0.55 ** k) * np.sin(2.0 * np.pi * f * t) * np.exp(-decay * t)

    imp_n = min(n, int(SR * 0.01))
    out[:imp_n] += 0.6 * _highpass(rng.standard_normal(imp_n), 1500.0) * np.exp(-np.arange(imp_n) / (SR * 0.002))
    peak = np.max(np.abs(out)) + 1e-9
    return (out / peak) * (0.48 * intensity)


def synth_press_hum(rng, dur, intensity):
    n = int(SR * max(0.5, dur))
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    # Subtle mechanical hydraulic rumble (70 - 190 Hz) + gentle air hiss (800 - 2200 Hz)
    rumble = _biquad_bandpass(noise, 115.0, 2.2)
    hiss = _biquad_bandpass(rng.standard_normal(n), 1350.0, 1.5) * 0.12
    # Slight low harmonic mechanical hum (not musical, pure actuator whir)
    whir = 0.25 * np.sin(2.0 * np.pi * (88.0 + 6.0 * np.sin(2.0 * np.pi * 0.4 * t)) * t)
    out = rumble + hiss + whir

    # Smooth fade in/out
    fade = min(n // 4, int(SR * 0.25))
    out[:fade] *= np.linspace(0.0, 1.0, fade)
    out[-fade:] *= np.linspace(1.0, 0.0, fade)
    peak = np.max(np.abs(out)) + 1e-9
    return (out / peak) * (0.14 * intensity)


def add_studio_reverb(stereo):
    """Subtle short stereo early reflections (realistic 3D studio table feel, no wash)."""
    n = stereo.shape[0]
    wet = np.zeros_like(stereo)
    taps = [
        (0.011, 0.16, 0.08),
        (0.019, 0.09, 0.15),
        (0.031, 0.11, 0.06),
        (0.047, 0.06, 0.09),
        (0.073, 0.04, 0.05),
    ]
    for delay_s, g_l, g_r in taps:
        d = int(delay_s * SR)
        if d < n:
            wet[d:, 0] += stereo[: n - d, 0] * g_l + stereo[: n - d, 1] * (g_r * 0.4)
            wet[d:, 1] += stereo[: n - d, 1] * g_r + stereo[: n - d, 0] * (g_l * 0.4)
    return stereo + 0.55 * wet


def main():
    if len(sys.argv) < 3:
        print("Usage: audio_synth.py <events.json> <out.wav>")
        sys.exit(1)

    events_path, out_wav = sys.argv[1], sys.argv[2]
    with open(events_path, "r") as fp:
        data = json.load(fp)

    rng = np.random.default_rng(int(data.get("seed", 42)) + 777)
    dur_s = float(data["duration_s"])
    total_n = int(math.ceil(dur_s * SR)) + SR // 4
    stereo = np.zeros((total_n, 2), dtype=np.float64)

    # Very subtle studio room tone (-58 dB) so silent gaps sound natural
    room_tone = _biquad_bandpass(rng.standard_normal(total_n), 280.0, 0.8) * 0.0008
    stereo[:, 0] += room_tone
    stereo[:, 1] += room_tone

    events = data.get("events", [])
    for ev in events:
        etype = ev.get("type", "glass_clink")
        t_start = float(ev.get("time", 0.0))
        intensity = float(ev.get("intensity", 0.5))
        pitch = float(ev.get("pitch_hint", 1.0))
        pan = float(ev.get("pan", 0.0))

        # Slight micro-timing jitter (0-12ms) for natural acoustic realism
        jitter_s = 0.0 if etype == "press_hum" else float(rng.uniform(0.0, 0.012))
        idx0 = int((t_start + jitter_s) * SR)
        if idx0 < 0 or idx0 >= total_n - 100:
            continue

        if etype == "glass_shatter":
            sig = synth_glass_shatter(rng, intensity, pitch)
        elif etype == "glass_clink":
            sig = synth_glass_clink(rng, intensity, pitch)
        elif etype == "marble_click":
            sig = synth_marble_click(rng, intensity, pitch)
        elif etype == "domino_clack":
            sig = synth_domino_clack(rng, intensity, pitch)
        elif etype == "metal_hit":
            sig = synth_metal_hit(rng, intensity, pitch)
        elif etype == "press_hum":
            p_dur = max(0.5, float(ev.get("end_time", t_start + 3.0)) - t_start)
            sig = synth_press_hum(rng, p_dur, intensity)
        else:
            sig = synth_glass_clink(rng, intensity, pitch)

        # Equal-power stereo panning
        ang = (pan + 1.0) * 0.25 * math.pi
        g_l, g_r = math.cos(ang), math.sin(ang)

        idx1 = min(total_n, idx0 + len(sig))
        seg = sig[: idx1 - idx0]
        stereo[idx0:idx1, 0] += seg * g_l
        stereo[idx0:idx1, 1] += seg * g_r

    stereo = add_studio_reverb(stereo)

    # Trim to exact video duration
    exact_n = int(round(dur_s * SR))
    stereo = stereo[:exact_n]

    # Soft-clip limiter + normalize peak to -1.5 dBFS before ffmpeg loudnorm
    stereo = np.tanh(stereo * 1.15)
    peak = np.max(np.abs(stereo)) + 1e-9
    stereo = (stereo / peak) * 0.85

    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    print(f"[audio_synth] Mixed {len(events)} ASMR events into {out_wav} ({dur_s:.2f}s, 48kHz stereo)")


if __name__ == "__main__":
    main()
