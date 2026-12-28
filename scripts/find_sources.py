#!/usr/bin/env python3
"""Find the best source for every song in tracks.tsv and write picks.tsv.

  find_sources.py tracks.tsv -o picks.tsv --cookies-from-browser chrome
  find_sources.py tracks.tsv -o picks_ext.tsv --extended --cookies-from-browser chrome

Searches YouTube Music songs, YouTube and SoundCloud. Rejects music videos, live recordings, covers, karaoke,
slowed or sped-up edits, and any remix that was not asked for. Read picks.tsv before downloading: 'check' and
'none' rows need a person or an agent to look at them. The runner-up results are in <out>.candidates.tsv.
"""
import argparse, concurrent.futures as cf, re, urllib.parse
from common import contains, core_title, need, norm, read_tsv, run, write_tsv

VIDEO = re.compile(r"\b(official|music|lyrics?)\s+(music\s+)?video\b|\bvisuali[sz]er\b|\blyrics?\b|\bm/?v\b", re.I)
UNWANTED = ["live", "karaoke", "cover", "tribute", "originally performed", "made famous", "slowed", "sped up", "reverb",
            "nightcore", "8d", "instrumental", "acapella", "acapellas", "ringtone", "chopped", "workout", "reaction",
            "snippet", "preview", "teaser", "mashup", "bootleg", "vs"]
VERSION = ["remix", "edit", "flip", "rework", "vip", "remake", "dub", "acoustic", "demo"]
LONG = re.compile(r"\b(extended|original mix|club mix)\b", re.I)
REMIXER = re.compile(r"([^()\[\]]+?)\s+(?:remix|rework|flip)", re.I)
COLS = ["n", "artist", "title", "seconds", "status", "url", "source", "found_title", "uploader", "found_seconds",
        "format", "kbps", "note"]


def ytdlp(cookies, *args, timeout=120):
    c = ["yt-dlp", "--no-warnings", "--ignore-errors"] + (["--cookies-from-browser", cookies] if cookies else [])
    return run(c + list(args), timeout)[1].splitlines()


def search(site, q, cookies):
    url = {"ytm": "https://music.youtube.com/search?q=" + urllib.parse.quote_plus(q) + "#songs",
           "yt": f"ytsearch10:{q}", "sc": f"scsearch10:{q}"}[site]
    out = []
    for line in ytdlp(cookies, "--flat-playlist", "--playlist-end", "10", "--print",
                      "%(id)s\t%(uploader,channel|)s\t%(title)s\t%(duration|)s\t%(url)s", url):
        p = line.split("\t")
        if len(p) == 5:
            u = p[4] if site == "sc" else f"https://music.youtube.com/watch?v={p[0]}"
            out.append(dict(source=site, url=u, uploader=p[1], found_title=p[2], found_seconds=p[3]))
    return out


def details(c, cookies):
    """Full lookup of one result: artist, album, real length and the best audio stream on offer."""
    o = ytdlp(cookies, "--no-playlist", "--skip-download", "-f", "774/141/bestaudio/best", "--print",
              "%(artist,creator,uploader|)s\t%(album|)s\t%(duration|)s\t%(format_id)s\t%(abr,tbr|0)s\t%(channel,uploader|)s", c["url"])
    p = o[0].split("\t") if o else []
    if len(p) != 6:
        return None                       # unavailable, region locked or DRM protected: never worked around
    return dict(c, artist_found=p[0], album=p[1], found_seconds=p[2], format=p[3], kbps=round(float(p[4] or 0)), uploader=p[5])


def judge(t, c, extended):
    """Return (score, note), or None when the result is not the song that was asked for."""
    want, got = norm(t["title"]), norm(c["found_title"])
    if not contains(got, norm(core_title(t["title"]))) or VIDEO.search(c["found_title"]):
        return None
    if any(contains(got, w) and not contains(want, w) for w in UNWANTED + VERSION):
        return None
    if any(contains(want, w) and not contains(got, w) for w in ("remix", "rework", "flip", "vip")):
        return None
    m = REMIXER.search(t["title"].split(" - ", 1)[-1])
    if m and not all(contains(got, w) for w in norm(m[1]).split() if len(w) > 2 and w not in ("the", "and", "extended")):
        return None
    names = [norm(a) for a in re.split(r",|&| x | feat\.? | ft\.? | and ", t["artist"]) if norm(a)]
    where = norm(" ".join([c.get("artist_found", ""), c["uploader"], c["found_title"]]))
    if names and not any(contains(where, a) for a in names):
        return None
    dur, ref = float(c["found_seconds"] or 0), float(t.get("seconds") or 0)
    official = bool(c.get("album")) or c["uploader"].endswith(" - Topic") or any(contains(norm(c["uploader"]), a) for a in names)
    score, notes = 0, []
    if extended:
        full_remix = m and official and ref and dur >= ref + 30      # the full remix behind a short "remix edit"
        if not (LONG.search(c["found_title"]) or full_remix) or dur > 900 or (ref and dur < ref + 15):
            return None
        score -= 10 * (contains(got, "club") and not contains(want, "club"))
    elif LONG.search(c["found_title"]) and not LONG.search(t["title"]):
        return None
    elif ref:
        off = abs(dur - ref); score -= min(off, 60)
        if off > 5:
            notes.append(f"length differs by {off:.0f}s")
    else:
        notes.append("no reference length")
    if official:
        score += 30
    else:
        notes.append("not an official upload")
    if c.get("format") in ("774", "141"):
        score += 40
    elif c.get("kbps", 0) < 150:
        notes.append(f"only {c.get('kbps', 0)} kbps")
    return score, "; ".join(notes)


def pick(t, a):
    base = f"{t['artist'].replace(',', '')} {t['title']}".strip()
    q, m = base, REMIXER.search(t["title"].split(" - ", 1)[-1])
    if a.extended:
        who = f"{t['artist'].split(',')[0]} {core_title(t['title'])}"
        q = f"{who} {m[1].strip()} {'remix' if 'remix' in m[0].lower() else 'rework'} extended" if m else f"{who} extended mix"
    rough, seen = [], set()
    for site in a.sites.split(","):
        k = 0
        for c in search(site, q, a.cookies_from_browser):
            title = norm(c["found_title"])
            if c["url"] in seen or not contains(title, norm(core_title(t["title"]))) or VIDEO.search(c["found_title"]):
                continue
            if a.extended and not m and not LONG.search(c["found_title"]):
                continue
            seen.add(c["url"]); rough.append(c); k += 1
            if k == 4:
                break
    good = []
    for c in rough:
        d = details(c, a.cookies_from_browser)
        s = d and judge(t, d, a.extended)
        if s:
            good.append(dict(d, score=s[0], note=s[1]))
    good.sort(key=lambda c: -c["score"])
    row = {k: t.get(k, "") for k in ("n", "artist", "title", "seconds")}
    if not good:
        return dict(row, status="none", note="no matching source found"), []
    best = good[0]
    status = "check" if best["note"] else "ok"
    return {**best, **row, "status": status}, [{**c, **row, "status": "other"} for c in good[1:]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tracks"); ap.add_argument("-o", "--out", default="picks.tsv")
    ap.add_argument("--extended", action="store_true", help="look for extended mixes only")
    ap.add_argument("--cookies-from-browser", metavar="BROWSER", help="use your own YouTube sign-in, e.g. chrome")
    ap.add_argument("--sites", default="ytm,yt,sc", help="any of ytm,yt,sc (default: all)")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args(); need("yt-dlp")
    tracks = read_tsv(a.tracks); picks, others = [], []
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for p, o in ex.map(lambda t: pick(t, a), tracks):
            picks.append(p); others += o
            print(f"{p['n']:>4} {p['status']:5} {p['artist']} - {p['title']}  ->  {p.get('found_title', '')} "
                  f"[{p.get('uploader', '')}] {p.get('found_seconds', '')}s {p.get('kbps', '')}k  {p.get('note', '')}", flush=True)
    write_tsv(a.out, picks, COLS); write_tsv(a.out + ".candidates.tsv", others, COLS)
    print({s: sum(p["status"] == s for p in picks) for s in ("ok", "check", "none")}, "->", a.out)


if __name__ == "__main__":
    main()
