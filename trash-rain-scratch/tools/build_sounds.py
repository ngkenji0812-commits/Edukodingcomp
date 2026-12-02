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
    d = 1.0
    t = t_axis(d)
    siren = 650 + 250 * np.sin(2 * np.pi * 2 * t - np.pi / 2)
    write("Storm Warning", env(pulse(siren, d, 0.5) * 0.6 + tri(siren / 2, d) * 0.4, release=0.08), 0.3)
    d = 1.4
    rumble = noise(d)
    for _ in range(3):
        rumble = np.convolve(rumble, np.ones(40) / 40, mode="same")
    rumble = rumble / np.abs(rumble).max()
    crack = noise(0.15) * np.exp(-np.arange(int(0.15 * RATE)) / RATE / 0.03)
    rumble[: len(crack)] += crack * 0.6
    write("Thunder", env(rumble * np.exp(-t_axis(d) / 0.6), attack=0.002, release=0.2), 0.7)
    write("Badge", cat(*[env(pulse(hz(n), 0.1, 0.25) * 0.7 + tri(hz(n), 0.1) * 0.3, release=0.015)
                         for n in ["G5", "B5", "D6"]],
                       env(pulse(hz("G6"), 0.4, 0.25) * 0.7 + tri(hz("G6"), 0.4) * 0.3, decay=0.2)), 0.3)
    write("Combo Up", cat(env(pulse(hz("E6"), 0.06, 0.25), release=0.01),
                          env(pulse(hz("A6"), 0.16, 0.25), decay=0.08)), 0.28)
    write("Beach Up", cat(*[env(tri(hz(n), 0.12) * 0.8 + pulse(hz(n) * 2, 0.12, 0.125) * 0.15, release=0.02)
                            for n in ["C6", "E6", "G6"]],
                          env(tri(hz("C7"), 0.5) * 0.8 + pulse(hz("C7") * 2, 0.5, 0.125) * 0.15, decay=0.25)), 0.5)
    d = 0.1
    write("Pause", env(pulse(np.geomspace(900, 500, int(d * RATE)), d, 0.25), release=0.02), 0.3)
    write("Locked", env(pulse(140, 0.12, 0.5), release=0.04), 0.3)


def music():
    bpm = 132
    e8 = 60 / bpm / 2                      # one eighth note in seconds
    melody = [
        ("E5", 2), ("G5", 2), ("C6", 2), ("G5", 2),
        ("D5", 2), ("G5", 2), ("B5", 3), ("A5", 1),
        ("C6", 2), ("B5", 1), ("A5", 1), ("E5", 2), ("A5", 2),
        ("F5", 2), ("A5", 2), ("G5", 2), ("E5", 2),
        ("E5", 1), ("F5", 1), ("G5", 2), ("C6", 2), ("E6", 2),
        ("D6", 2), ("B5", 2), ("G5", 2), ("B5", 2),
        ("A5", 2), ("C6", 2), ("F5", 2), ("A5", 2),
        ("G5", 2), ("B5", 2), ("C6", 4),
    ]
    roots = ["C3", "G2", "A2", "F2", "C3", "G2", "A2", "G2"]
    total = int(8 * 8 * e8 * RATE)
    mix = np.zeros(total)
    pos = 0
    for note, ln in melody:
        d = ln * e8
        tone = env(pulse(hz(note), d * 0.92, 0.25), release=0.03, decay=0.6)
        n = len(tone)
        mix[pos:pos + n] += tone * 0.17
        pos += int(d * RATE)
    for bar, root in enumerate(roots):
        for k in range(8):
            f = hz(root) * (2 if k % 2 else 1)
            tone = env(tri(f, e8 * 0.9), release=0.02) * 0.30
            tone += env(pulse(f, e8 * 0.9, 0.5), release=0.02) * 0.05
            s = int((bar * 8 + k) * e8 * RATE)
            mix[s:s + len(tone)] += tone[: total - s]
            if k % 2 == 1:
                hat = noise(0.03) * np.exp(-np.arange(int(0.03 * RATE)) / RATE / 0.008)
                mix[s:s + len(hat)] += hat * 0.06
    write("Music", mix, 0.8)


if __name__ == "__main__":
    sfx()
    music()
