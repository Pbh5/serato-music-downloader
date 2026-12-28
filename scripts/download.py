#!/usr/bin/env python3
"""Download every 'ok' row of picks.tsv as a tagged 320 kbps MP3 with cover art, then check each file.

  download.py picks.tsv "Music/My Playlist" --cookies-from-browser chrome

Only 'ok' rows are taken. After looking at a 'check' row, change its status to ok, or pass --include-check.
Writes playlist.m3u8 (in playlist order) and report.tsv into the folder. Files already there are kept.
"""
import argparse, concurrent.futures as cf, glob, os, re, sys, tempfile
from audit import measure
from common import need, read_tsv, run, safe_name, write_tsv


def tail_silence(src, total):
    """Where the closing silence starts, or None when the track does not end in more than a second of it."""
    _, _, e = run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-map", "0:a:0", "-af",
                   "silencedetect=n=-55dB:d=1", "-f", "null", "-"], 300)
    s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", e)]
    z = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", e)]
    return s[-1] + 0.4 if s and (len(z) < len(s) or z[-1] > total - 0.5) else None


def fetch(r, name, a):
    dst = os.path.join(a.folder, name)
    row = dict(n=r["n"], file=name, source_kbps=r["kbps"], url=r["url"])
    if os.path.exists(dst):
        return dict(row, result="kept", **{k: v for k, v in measure(dst).items() if k not in ("path", "codec")})
    with tempfile.TemporaryDirectory() as tmp:
        c = ["yt-dlp", "-q", "--no-warnings", "--no-progress", "--no-playlist", "-f", "774/141/bestaudio/best",
             "--write-thumbnail", "--convert-thumbnails", "jpg", "-o", os.path.join(tmp, "a.%(ext)s")]
        c += ["--cookies-from-browser", a.cookies_from_browser] if a.cookies_from_browser else []
        code, _, err = run(c + ["--", r["url"]], 600)
        src = [f for f in glob.glob(os.path.join(tmp, "a.*")) if not f.endswith((".jpg", ".webp", ".png", ".part"))]
        if code or not src:
            return dict(row, result="FAILED " + (err.strip().splitlines() or ["no file"])[-1][:200])
        art, want = os.path.join(tmp, "a.jpg"), float(r["found_seconds"] or 0)
        end = tail_silence(src[0], want) if a.trim_silence and want else None
        c = ["ffmpeg", "-v", "error", "-y", "-i", src[0]] + (["-i", art] if os.path.exists(art) else []) + ["-map", "0:a:0"]
        if os.path.exists(art):
            c += ["-map", "1:v:0", "-c:v", "mjpeg", "-q:v", "3", "-disposition:v", "attached_pic",
                  "-vf", "crop='min(iw,ih)':'min(iw,ih)',scale=600:600"]
        if end:
            c += ["-af", f"atrim=0:{end}"]
        c += ["-c:a", "libmp3lame", "-b:a", "320k", "-ar", "44100", "-map_metadata", "-1", "-id3v2_version", "3"]
        note = f"source {r['format']} {r['kbps']}k {r['url']}"
        for k, v in dict(artist=r["artist"], title=r["title"], album=a.album or "", comment=note).items():
            c += ["-metadata", f"{k}={v}"] if v else []
        part = os.path.join(tmp, "out.mp3")
        code, _, err = run(c + [part], 600)
        if code:
            return dict(row, result="FAILED " + err.strip()[-200:])
        m = measure(part)
        if (end or want) and abs(m["seconds"] - (end or want)) > 3:
            return dict(row, result=f"FAILED length {m['seconds']}s, expected {end or want:.0f}s")
        with open(part, "rb") as i, open(dst + ".part", "wb") as o:
            o.write(i.read())
        os.replace(dst + ".part", dst)
    return dict(row, result="ok", **{k: v for k, v in m.items() if k not in ("path", "codec")})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("picks"); ap.add_argument("folder")
    ap.add_argument("--cookies-from-browser", metavar="BROWSER"); ap.add_argument("--album", help="album tag for every file")
    ap.add_argument("--include-check", action="store_true", help="also take rows still marked check")
    ap.add_argument("--trim-silence", action="store_true", help="cut silence off the end of each track")
    ap.add_argument("--jobs", type=int, default=5)
    a = ap.parse_args(); need("yt-dlp", "ffmpeg", "ffprobe"); os.makedirs(a.folder, exist_ok=True)
    take = {"ok", "check"} if a.include_check else {"ok"}
    rows = [r for r in read_tsv(a.picks) if r["status"] in take and r["url"]]
    names, used = [], set()
    for r in rows:
        base = safe_name(f"{r['artist'].replace(', ', ' & ')} - {r['title']}" if r["artist"] else r["title"]); n, i = base, 2
        while n.lower() in used:
            n, i = f"{base} ({i})", i + 1
        used.add(n.lower()); names.append(n + ".mp3")
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        done = list(ex.map(lambda x: fetch(*x, a), zip(rows, names)))
    for d in done:
        print(f"{d['n']:>4} {d['result']:6} {d['file']}  {d.get('seconds', '')}s lufs {d.get('lufs', '')} "
              f"hf16 {d.get('hf16', '')} source {d['source_kbps']}k {d.get('flags', '').upper()}")
    write_tsv(os.path.join(a.folder, "report.tsv"), done,
              ["n", "file", "result", "seconds", "kbps", "source_kbps", "lufs", "peak", "hf16", "hf19", "flags", "url"])
    good = [d["file"] for d in done if d["result"] in ("ok", "kept")]
    with open(os.path.join(a.folder, "playlist.m3u8"), "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n" + "".join(g + "\n" for g in good))
    print(f"{len(good)} of {len(rows)} songs in {a.folder}")
    sys.exit(0 if len(good) == len(rows) else 1)


if __name__ == "__main__":
    main()
