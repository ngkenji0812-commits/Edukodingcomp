"""Makes the 8-bit (chiptune) sound effects and the background music.

Run:  python3 build_sounds.py <out_dir>
Writes WAV files (22050 Hz, mono, 16-bit) into <out_dir>/sounds/.
"""
import os
import sys
import wave

import numpy as np

RATE = 22050
OUT = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "build", "sounds")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

NOTES = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}


def hz(note):
    name, octave = note[:-1], int(note[-1])
    return 440.0 * 2 ** ((NOTES[name] + (octave - 4) * 12) / 12)


def t_axis(dur):
    return np.arange(int(dur * RATE)) / RATE


def pulse(freq, dur, duty=0.5):
    """Square / pulse wave. freq can be a number or an array (for sweeps)."""
    n = int(dur * RATE)
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    phase = np.cumsum(f / RATE) % 1.0
    return np.where(phase < duty, 1.0, -1.0)


def tri(freq, dur):
    n = int(dur * RATE)
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    phase = np.cumsum(f / RATE) % 1.0
    return 4 * np.abs(phase - 0.5) - 1


def noise(dur):
    return rng.uniform(-1, 1, int(dur * RATE))


def env(x, attack=0.004, release=0.03, decay=None):
    n = len(x)
    e = np.ones(n)
    a = max(1, int(attack * RATE))
    r = max(1, int(release * RATE))
    e[:a] = np.linspace(0, 1, a)
    if decay:
        e *= np.exp(-np.arange(n) / RATE / decay)
    e[-r:] *= np.linspace(1, 0, r)
    return x * e


def cat(*parts):
    return np.concatenate(parts)


def write(name, x, vol=0.6):
    x = np.clip(x * vol, -1, 1)
    data = (x * 32767).astype("<i2")
    path = os.path.join(OUT, name + ".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())
    print(name, len(data), "samples")


def sfx():
    write("Click", cat(env(pulse(1300, 0.03, 0.25), release=0.01),
                       env(pulse(1950, 0.04, 0.25), release=0.03)), 0.35)
    write("Correct", cat(env(pulse(hz("B5"), 0.07, 0.25), release=0.01),
                         env(pulse(hz("E6"), 0.22, 0.25), decay=0.09)), 0.4)
    d = 0.32
    t = t_axis(d)
    f = np.linspace(170, 85, len(t)) * (1 + 0.06 * np.sin(2 * np.pi * 30 * t))
    write("Wrong", env(pulse(f, d, 0.5) * 0.8 + noise(d) * 0.15, release=0.06), 0.4)
    d = 0.3
    f = np.geomspace(700, 160, int(d * RATE))
    thump = env(noise(0.08) * np.exp(-np.arange(int(0.08 * RATE)) / RATE / 0.02), release=0.01)
    miss = env(tri(f, d), release=0.05)
    miss[: len(thump)] += thump * 0.5
    write("Miss", miss, 0.45)
    d = 0.11
    write("Swap", env(pulse(np.geomspace(380, 1300, int(d * RATE)), d, 0.25), release=0.02), 0.3)
    start = cat(*[env(pulse(hz(n), 0.085, 0.25), release=0.015) for n in ["C5", "E5", "G5"]],
                env(pulse(hz("C6"), 0.3, 0.25), decay=0.15))
    write("Start", start, 0.35)
    go = cat(*[env(pulse(hz(n), 0.24, 0.5) * 0.6 + tri(hz(n) / 2, 0.24) * 0.4, release=0.04)
               for n in ["G4", "F#4", "F4"]],
             env(pulse(np.geomspace(hz("E4"), hz("E4") * 0.94, int(0.7 * RATE)), 0.7, 0.5) * 0.6
                 + tri(hz("E3"), 0.7) * 0.4, decay=0.5, release=0.1))
    write("Game Over", go, 0.35)
    fan = cat(*[env(pulse(hz(n), 0.09, 0.25), release=0.015) for n in ["G5", "C6", "E6", "G6"]],
              env(pulse(hz("C7"), 0.35, 0.25), decay=0.2))
    write("New Best", fan, 0.3)
    # ---- sounds for power-ups, B3 items, storms, badges ...
    write("Power Up", cat(*[env(pulse(hz(n), 0.055, 0.25), release=0.01) for n in ["C6", "E6", "G6", "C7", "E7"]],
                          env(pulse(hz("G7"), 0.18, 0.125), decay=0.08)), 0.3)
    d = 0.35
    shatter = noise(d) * np.exp(-np.arange(int(d * RATE)) / RATE / 0.06)
    shatter = shatter - np.convolve(shatter, np.ones(6) / 6, mode="same")          # keep the hiss, drop the rumble
    write("Shield Break", env(shatter * 1.6 + pulse(np.geomspace(1400, 300, int(d * RATE)), d, 0.25) * 0.3,
                              release=0.05), 0.45)
    alarm = cat(*[env(pulse(f, 0.09, 0.5), release=0.01) for f in [880, 660, 880, 660]])
    write("B3 Alarm", alarm, 0.32)
    d = 0.14
    write("Dodge", env(tri(np.geomspace(300, 900, int(d * RATE)), d), release=0.04), 0.45)
    d = 1.3
    t = t_axis(d)
    wind = noise(d)
    for _ in range(2):
        wind = np.convolve(wind, np.ones(12) / 12, mode="same")
    wind = wind / np.abs(wind).max() * (0.5 + 0.5 * np.sin(np.pi * t / d)) * (1 + 0.3 * np.sin(2 * np.pi * 3 * t))
    whistle = tri(700 + 250 * np.sin(2 * np.pi * 0.8 * t), d) * 0.12 * np.sin(np.pi * t / d)
    write("Storm Warning", env(wind + whistle, attack=0.05, release=0.2), 0.45)
    d = 1.6
    gust = noise(d)
    for _ in range(3):
        gust = np.convolve(gust, np.ones(30) / 30, mode="same")
    gust = gust / np.abs(gust).max()
    write("Thunder", env(gust * np.sin(np.pi * t_axis(d) / d), attack=0.05, release=0.3), 0.6)
    write("Sleigh Bells", env(bells(1.6, 18, 0.085), release=0.2) * np.linspace(1, 0.5, int(1.6 * RATE)), 0.4)
    write("Gift", cat(env(pulse(hz("G6"), 0.06, 0.25), release=0.01), env(pulse(hz("D6"), 0.06, 0.25), release=0.01),
                      env(pulse(hz("G5"), 0.12, 0.25), decay=0.06)) + 0, 0.3)
    write("Badge", cat(*[env(pulse(hz(n), 0.1, 0.25) * 0.7 + tri(hz(n), 0.1) * 0.3, release=0.015)
                         for n in ["G5", "B5", "D6"]],
                       env(pulse(hz("G6"), 0.4, 0.25) * 0.7 + tri(hz("G6"), 0.4) * 0.3, decay=0.2)), 0.3)
    write("Combo Up", cat(env(pulse(hz("E6"), 0.06, 0.25), release=0.01),
                          env(pulse(hz("A6"), 0.16, 0.25), decay=0.08)), 0.28)
    write("Lights Up", cat(*[env(tri(hz(n), 0.12) * 0.8 + pulse(hz(n) * 2, 0.12, 0.125) * 0.15, release=0.02)
                            for n in ["C6", "E6", "G6"]],
                          env(tri(hz("C7"), 0.5) * 0.8 + pulse(hz("C7") * 2, 0.5, 0.125) * 0.15, decay=0.25)), 0.5)
    d = 0.1
    write("Pause", env(pulse(np.geomspace(900, 500, int(d * RATE)), d, 0.25), release=0.02), 0.3)
    write("Locked", env(pulse(140, 0.12, 0.5), release=0.04), 0.3)


def bells(dur, n_hits=1, gap=0.06):
    """sleigh bells: short bursts of bright, ringing noise"""
    out = np.zeros(int(dur * RATE))
    for k in range(n_hits):
        d = 0.09
        hit = noise(d)
        hit = hit - np.convolve(hit, np.ones(4) / 4, mode="same")          # keep only the bright part
        t = t_axis(d)
        ring = 0.5 * np.sign(np.sin(2 * np.pi * 5200 * t)) + 0.5 * np.sign(np.sin(2 * np.pi * 6700 * t))
        hit = (hit * 1.4 + ring * 0.25) * np.exp(-t / 0.025)
        s0 = int(k * gap * RATE)
        n = min(len(hit), len(out) - s0)
        if n > 0:
            out[s0:s0 + n] += hit[:n]
    return out


def music():
    """Jingle Bells (James Lord Pierpont, 1857 - public domain), as 8-bit chiptune with sleigh bells."""
    bpm = 150
    e8 = 60 / bpm / 2                      # one eighth note in seconds
    jingle = [("B5", 2), ("B5", 2), ("B5", 4), ("B5", 2), ("B5", 2), ("B5", 4),
              ("B5", 2), ("D6", 2), ("G5", 3), ("A5", 1), ("B5", 8)]
    fun = [("C6", 2), ("C6", 2), ("C6", 3), ("C6", 1), ("C6", 2), ("B5", 2), ("B5", 2), ("B5", 1), ("B5", 1)]
    melody = jingle + fun + [("B5", 2), ("A5", 2), ("A5", 2), ("B5", 2), ("A5", 4), ("D6", 4)] + \
        jingle + fun + [("D6", 2), ("D6", 2), ("C6", 2), ("A5", 2), ("G5", 8)]
    roots = ["G2", "G2", "G2", "G2", "C3", "G2", "A2", "D3", "G2", "G2", "G2", "G2", "C3", "G2", "D3", "G2"]
    total = int(len(roots) * 8 * e8 * RATE)
    mix = np.zeros(total)
    pos = 0
    for note, ln in melody:
        d = ln * e8
        tone = env(pulse(hz(note), d * 0.9, 0.25), release=0.03, decay=0.5)
        tone += env(pulse(hz(note) / 2, d * 0.9, 0.125), release=0.03, decay=0.5) * 0.25
        n = min(len(tone), total - pos)
        mix[pos:pos + n] += tone[:n] * 0.16
        pos += int(d * RATE)
    for bar, root in enumerate(roots):
        for k in range(8):
            f = hz(root) * (1.5 if k in (2, 6) else 1) * (2 if k % 2 else 1)
            tone = env(tri(f, e8 * 0.9), release=0.02) * 0.30
            tone += env(pulse(f, e8 * 0.9, 0.5), release=0.02) * 0.04
            s0 = int((bar * 8 + k) * e8 * RATE)
            mix[s0:s0 + len(tone)] += tone[: total - s0]
            if k % 2 == 1:
                b = bells(0.12)
                mix[s0:s0 + len(b)] += b[: total - s0] * 0.07
    write("Music", mix, 0.8)


def chiptune(name, melody, roots, bar_len, e8, pattern, bell_every=2, lead_duty=0.25):
    total = int(len(roots) * bar_len * e8 * RATE)
    mix = np.zeros(total)
    pos = 0
    for note, ln in melody:
        d = ln * e8
        if note != "-":
            tone = env(pulse(hz(note), d * 0.9, lead_duty), release=0.03, decay=0.5)
            tone += env(pulse(hz(note) / 2, d * 0.9, 0.125), release=0.03, decay=0.5) * 0.25
            n = min(len(tone), total - pos)
            mix[pos:pos + n] += tone[:n] * 0.16
        pos += int(d * RATE)
    for bar, root in enumerate(roots):
        for k, mult in enumerate(pattern):
            if mult == 0:
                continue
            f = hz(root) * mult
            tone = env(tri(f, e8 * 0.9), release=0.02) * 0.30
            s0 = int((bar * bar_len + k) * e8 * RATE)
            mix[s0:s0 + len(tone)] += tone[: total - s0]
            if k % bell_every == 1:
                b = bells(0.12)
                mix[s0:s0 + len(b)] += b[: total - s0] * 0.06
    write(name, mix, 0.8)


def more_carols():
    """Deck the Halls and We Wish You a Merry Christmas (both traditional, public domain)."""
    a = [("D6", 3), ("C6", 1), ("B5", 2), ("A5", 2), ("G5", 2), ("A5", 2), ("B5", 2), ("G5", 2),
         ("A5", 1), ("B5", 1), ("C6", 1), ("A5", 1), ("B5", 3), ("A5", 1), ("G5", 2), ("F#5", 2), ("G5", 4)]
    b = [("A5", 3), ("B5", 1), ("C6", 2), ("A5", 2), ("B5", 3), ("C6", 1), ("D6", 2), ("A5", 2),
         ("B5", 1), ("C#6", 1), ("D6", 2), ("E6", 1), ("F#6", 1), ("G6", 2), ("F#6", 2), ("E6", 2), ("D6", 4)]
    a2 = [("D6", 3), ("C6", 1), ("B5", 2), ("A5", 2), ("G5", 2), ("A5", 2), ("B5", 2), ("G5", 2),
          ("E6", 1), ("E6", 1), ("E6", 1), ("E6", 1), ("D6", 3), ("C6", 1), ("B5", 2), ("A5", 2), ("G5", 4)]
    roots = ["G2", "G2", "D3", "G2", "G2", "G2", "D3", "G2", "D3", "G2", "A2", "D3", "G2", "G2", "C3", "G2"]
    chiptune("Music Deck", a + a + b + a2, roots, 8, 60 / 160 / 2, [1, 2, 1.5, 2, 1, 2, 1.5, 2])
    w = [("-", 4), ("D5", 2),
         ("G5", 2), ("G5", 1), ("A5", 1), ("G5", 1), ("F#5", 1), ("E5", 2), ("C5", 2), ("E5", 2),
         ("A5", 2), ("A5", 1), ("B5", 1), ("A5", 1), ("G5", 1), ("F#5", 2), ("D5", 2), ("D5", 2),
         ("B5", 2), ("B5", 1), ("C6", 1), ("B5", 1), ("A5", 1), ("G5", 2), ("E5", 2), ("D5", 1), ("D5", 1),
         ("E5", 2), ("A5", 2), ("F#5", 2), ("G5", 4), ("D5", 2),
         ("G5", 2), ("G5", 2), ("G5", 2), ("F#5", 4), ("F#5", 2), ("G5", 2), ("F#5", 2), ("E5", 2), ("D5", 4), ("A5", 2),
         ("B5", 2), ("A5", 2), ("G5", 2), ("D6", 2), ("D5", 2), ("D5", 1), ("D5", 1), ("E5", 2), ("A5", 2), ("F#5", 2),
         ("G5", 6)]
    roots = ["G2", "G2", "C3", "A2", "D3", "B2", "C3", "D3", "G2", "G2", "D3", "E2", "D3", "G2", "B2", "D3", "G2"]
    chiptune("Music Merry", w, roots, 6, 60 / 170 / 2, [1, 0, 2, 0, 2, 0], bell_every=2)


def more_sfx():
    d = 0.18
    write("Throw", env(tri(np.geomspace(300, 1100, int(d * RATE)), d) * 0.6 + noise(d) * 0.2, release=0.05), 0.4)
    d = 0.22
    splat = noise(d)
    for _ in range(2):
        splat = np.convolve(splat, np.ones(6) / 6, mode="same")
    write("Splat", env(splat / np.abs(splat).max() * np.exp(-t_axis(d) / 0.06), release=0.05), 0.5)
    laugh = cat(*[env(pulse(np.linspace(f, f * 0.85, int(0.14 * RATE)), 0.14, 0.5) * 0.7 + noise(0.14) * 0.15,
                      release=0.03) + 0 for f in (330, 300, 270)])
    write("Laugh", laugh, 0.35)


if __name__ == "__main__":
    sfx()
    music()
    more_carols()
    more_sfx()
