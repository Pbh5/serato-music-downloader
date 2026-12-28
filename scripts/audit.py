#!/usr/bin/env python3
"""Measure audio files so good and bad copies can be told apart.

  audit.py <file or folder> [...] [-o report.tsv]

lufs  loudness. Modern club tracks sit around -5 to -10. Below -12 is quiet.
peak  true peak in dBFS.
hf16  energy above 16 kHz compared with the whole track, in dB. Closer to 0 is brighter. Compare versions of the
hf19  same song: a much lower number means a dull, re-compressed or video-ripped copy. hf19 is the same above 19 kHz.
"""
import argparse, concurrent.futures as cf, os, re, statistics
from common import need, run, write_tsv

EXT = (".mp3", ".wav", ".m4a", ".aiff", ".aif", ".flac", ".opus", ".webm", ".ogg")
COLS = ["path", "seconds", "codec", "kbps", "lufs", "peak", "hf16", "hf19", "flags"]


def measure(path):
    """One decode of the whole file: length, loudness, true peak and high-frequency energy."""
    _, o, _ = run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                   "format=duration,bit_rate:stream=codec_name", "-of", "default=nw=1", path])
    info = dict(l.split("=", 1) for l in o.splitlines() if "=" in l)
    hp = lambda f: ",".join([f"highpass=f={f}"] * 3)
    st = "astats@{}=metadata=0:measure_perchannel=none"
    graph = (f"[0:a:0]asplit=4[a][b][c][d];[a]ebur128=peak=true:framelog=quiet[oa];[b]{st.format('full')}[ob];"
             f"[c]{hp(16000)},{st.format('h16')}[oc];[d]{hp(19000)},{st.format('h19')}[od]")
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-filter_complex", graph]
    for x in ("oa", "ob", "oc", "od"):
        cmd += ["-map", f"[{x}]", "-f", "null", "-"]
    _, _, e = run(cmd, 600)

    def rms(tag):
        v = re.findall(r"\[astats@" + tag + r"[^\]]*\]\s*RMS level dB:\s*(-?[\d.]+|-inf)", e)
        return -120.0 if not v or v[-1] == "-inf" else float(v[-1])
    last = lambda pat: float((re.findall(pat, e) or ["-99"])[-1])
    num = lambda k: float(info[k]) if re.fullmatch(r"[\d.]+", info.get(k, "")) else 0.0
    full = rms("full")
    m = dict(path=path, seconds=round(num("duration"), 1), codec=info.get("codec_name", ""), kbps=round(num("bit_rate") / 1000),
             lufs=last(r"I:\s*(-?[\d.]+) LUFS"), peak=last(r"Peak:\s*(-?[\d.]+) dBFS"),
             hf16=round(rms("h16") - full, 1), hf19=round(rms("h19") - full, 1))
    f = ["unreadable"] if not m["codec"] or m["lufs"] <= -90 else \
        [n for n, bad in (("quiet", m["lufs"] < -12), ("dull", m["hf16"] < -50)) if bad]
    m["flags"] = ",".join(f)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+"); ap.add_argument("-o", "--out"); ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args(); need("ffmpeg", "ffprobe"); files = []
    for p in a.paths:
        files += [p] if os.path.isfile(p) else [os.path.join(r, f) for r, _, fs in os.walk(p) for f in fs
                                                 if f.lower().endswith(EXT) and not f.startswith(".")]
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(measure, sorted(files)))
    for m in rows:
        print(f"{m['seconds']:7.1f}s {m['kbps']:4}k  lufs {m['lufs']:6}  peak {m['peak']:5}  hf16 {m['hf16']:6}  "
              f"hf19 {m['hf19']:6}  {os.path.basename(m['path'])}  {m['flags'].upper()}")
    if rows:
        print(f"{len(rows)} files, median lufs {statistics.median(m['lufs'] for m in rows):.1f}, "
              f"median hf16 {statistics.median(m['hf16'] for m in rows):.1f}, flagged {sum(bool(m['flags']) for m in rows)}")
    if a.out:
        write_tsv(a.out, rows, COLS)


if __name__ == "__main__":
    main()
