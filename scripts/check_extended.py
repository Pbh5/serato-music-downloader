#!/usr/bin/env python3
"""Tell a real extended mix from a fake one by lining it up with the official short version. Needs numpy.

  check_extended.py short.mp3 extended.mp3

A real extended mix holds the short version once and adds new material, usually a DJ intro and outro.
A fake one repeats pieces of the short version. A different song or remix hardly matches at all.
"""
import argparse, subprocess, sys
from common import need
try:
    import numpy as np
except ImportError:
    sys.exit("This script needs numpy: python3 -m pip install numpy")

RATE, HOP, SIZE = 11025, 441, 1024          # 25 frames a second


def bands(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.float32); k = (len(x) - SIZE) // HOP
    if k < 300:
        sys.exit(f"Could not read enough audio from {path}")
    win, out = np.hanning(SIZE), []
    for a in range(0, k, 2000):
        idx = np.arange(a, min(k, a + 2000))[:, None] * HOP + np.arange(SIZE)
        out.append(np.abs(np.fft.rfft(x[idx] * win, axis=1)))
    s = np.vstack(out); e = np.unique(np.geomspace(3, 500, 33).astype(int))
    return np.log(np.stack([s[:, i:j].mean(1) for i, j in zip(e[:-1], e[1:])], 1) + 1e-3)


def align(ext, short, win=200, step=125):
    """For every 8 s window of ext, 5 s apart: (time in ext, best matching time in short, similarity)."""
    n, z, res = len(short), short - short.mean(0), []
    fz = np.fft.rfft(z, n=n + win, axis=0); zero = np.zeros((1, z.shape[1]))
    c1, c2 = (np.vstack([zero, np.cumsum(v, 0)]) for v in (z, z ** 2))
    var = ((c2[win:] - c2[:-win]) - (c1[win:] - c1[:-win]) ** 2 / win).sum(1)[:n - win]
    for a in range(0, len(ext) - win, step):
        q = ext[a:a + win]; q = q - q.mean(0)
        r = np.fft.irfft(fz * np.conj(np.fft.rfft(q, n=n + win, axis=0)), n=n + win, axis=0)[:n - win].sum(1)
        r = r / np.sqrt(np.maximum(var, 1e-6) * max((q ** 2).sum(), 1e-6)); j = int(r.argmax())
        res.append((a / 25, j / 25, float(r[j])))
    return res


def verdict(rows, short_len, ext_len, limit=0.8):
    hit = [c > limit for *_, c in rows]; share = sum(hit) / len(rows)
    lead = next((i for i, h in enumerate(hit) if h), len(hit)); tail = next((i for i, h in enumerate(hit[::-1]) if h), len(hit))
    info = f"{share:.0%} of it is found in the short version, about {lead * 5}s new at the start and {tail * 5}s at the end"
    if share < 0.25:
        return "DIFFERENT", info
    if ext_len < short_len + 15:
        return "NOT LONGER", info
    if share >= 0.87:
        return "LOOPED", info
    return "REAL", info + (". Borderline: listen to it" if share >= 0.8 else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("short"); ap.add_argument("extended"); ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(); need("ffmpeg")
    s, e = bands(a.short), bands(a.extended); rows = align(e, s); v, info = verdict(rows, len(s) / 25, len(e) / 25)
    print(f"{v}: {len(s) / 25:.0f}s -> {len(e) / 25:.0f}s, {info}")
    if a.verbose:
        print(" ".join(f"{b:.0f}" if c > .8 else "--" for _, b, c in rows))
    sys.exit(0 if v == "REAL" else 1)


if __name__ == "__main__":
    main()
