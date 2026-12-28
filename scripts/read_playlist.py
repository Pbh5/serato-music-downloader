#!/usr/bin/env python3
"""Turn a playlist into tracks.tsv (n, artist, title, seconds).

  read_playlist.py <Spotify playlist or album link> -o tracks.tsv
  read_playlist.py songs.txt  -o tracks.tsv     one "Artist - Title" per line
  read_playlist.py songs.csv  -o tracks.tsv     needs artist and title columns (Google Sheets: File > Download > CSV)

A Spotify link must be public. Its public page lists at most 100 songs.
"""
import argparse, csv, html, json, re, sys, urllib.request
from common import write_tsv


def spotify(url):
    m = re.search(r"open\.spotify\.com/(?:intl-\w+/)?(playlist|album|track)/([A-Za-z0-9]+)", url)
    if not m:
        sys.exit("That is not a Spotify playlist, album or track link.")
    req = urllib.request.Request(f"https://open.spotify.com/embed/{m[1]}/{m[2]}", headers={"User-Agent": "Mozilla/5.0"})
    page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    data = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    try:
        ent = json.loads(data[1])["props"]["pageProps"]["state"]["data"]["entity"]
    except (TypeError, KeyError, ValueError):
        sys.exit("Could not read that page. Is the playlist public?")
    items = ent.get("trackList") or [dict(title=ent.get("title") or ent.get("name"), duration=ent.get("duration"),
                                          subtitle=", ".join(a["name"] for a in ent.get("artists", [])))]
    print(f"{ent.get('name') or ent.get('title')}: {len(items)} songs")
    if len(items) >= 100:
        print("NOTE: the public page stops at 100 songs. Split a longer playlist or export it to CSV.")
    return [dict(artist=html.unescape(x["subtitle"] or "").replace("\xa0", " "), title=html.unescape(x["title"]),
                 seconds=round((x.get("duration") or 0) / 1000) or "") for x in items]


def text(path):
    rows = []
    for line in open(path, encoding="utf-8-sig"):
        line = re.sub(r"^\s*(?:[-*•]\s+(?:\[[ xX]\]\s*)?|\d+[.)]\s+)", "", line).strip()
        if not line or line.startswith("#"):
            continue
        a, sep, t = re.sub(r"\s[–—]\s", " - ", line).partition(" - ")
        rows.append(dict(artist=a.strip() if sep else "", title=(t if sep else a).strip(), seconds=""))
    return rows


def table(path):
    f = open(path, encoding="utf-8-sig", newline="")
    rd = csv.DictReader(f, delimiter="\t" if path.lower().endswith(".tsv") else ",")
    col = lambda *names: next((c for n in names for c in rd.fieldnames or [] if n in c.lower()), None)
    a, t, d = col("artist"), col("title", "track name", "song", "track"), col("seconds")
    if not t:
        sys.exit(f"No title column found. Columns: {rd.fieldnames}")
    return [dict(artist=(r.get(a) or "").strip(), title=r[t].strip(), seconds=(r.get(d) or "") if d else "")
            for r in rd if (r.get(t) or "").strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source"); ap.add_argument("-o", "--out", default="tracks.tsv")
    a = ap.parse_args()
    rows = spotify(a.source) if a.source.startswith("http") else \
        table(a.source) if a.source.lower().endswith((".csv", ".tsv")) else text(a.source)
    for i, r in enumerate(rows, 1):
        r["n"] = i
        print(f"{i:4}  {r['artist']} - {r['title']}  {r['seconds']}")
    write_tsv(a.out, rows, ["n", "artist", "title", "seconds"])
    print(f"Wrote {len(rows)} songs to {a.out}")


if __name__ == "__main__":
    main()
