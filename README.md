# Serato Music Downloader

An open-source skill for [Claude Code](https://claude.com/claude-code) and other AI agents. Give it a playlist and it
gives you back a DJ-ready folder: the right version of every song, from the best source it can find, as tagged 320 kbps
MP3s, with a crate in Serato DJ.

You can talk to it in plain words, or run the six Python scripts yourself.

```text
download this playlist https://open.spotify.com/playlist/...
make them the extended versions
check every song for bad quality and replace the bad ones
put the music into my Serato
```

## Why it exists

Most playlist downloaders take the first search result. For a DJ that goes wrong in ways you only hear on a big system:

- the "song" is a music video rip, a live recording, a cover or somebody's slowed edit
- the file says 320 kbps, but it was made from a dull 128 kbps copy
- the "extended mix" is the short version pasted together twice
- the files still have to be sorted into Serato by hand

This skill checks for each of these before a song reaches your crate.

## What it does

| Step | Script | Result |
|---|---|---|
| 1. Read the playlist | `read_playlist.py` | Song list from a Spotify link, a text file or a CSV |
| 2. Find the best source | `find_sources.py` | Searches YouTube Music, YouTube and SoundCloud, scores each match, rejects wrong versions |
| 3. Check extended mixes | `check_extended.py` | Lines up the long version with the short one and exposes fakes |
| 4. Download | `download.py` | 320 kbps MP3s with artist, title, square cover art and a note of the real source |
| 5. Measure the sound | `audit.py` | Loudness, peaks and high frequencies, with quiet and dull files flagged |
| 6. Add to Serato | `serato_crate.py` | A crate in playlist order, with a backup of the files it changes |

## Install

**1. Install the tools** (macOS with [Homebrew](https://brew.sh)):

```bash
brew install python yt-dlp ffmpeg deno
```

**2. Install the skill:**

```bash
npx skills add Pbh5/serato-music-downloader
```

Or copy it by hand, so that Claude Code has it in every project:

```bash
git clone https://github.com/Pbh5/serato-music-downloader ~/.claude/skills/serato-music-downloader
```

**3. Ask your agent** to download a playlist. More detail, Windows and Linux notes, and fixes for common problems are in
[references/setup.md](references/setup.md).

## Use it without an AI agent

Run these from the repo folder.

```bash
# 1. Playlist to song list
python3 scripts/read_playlist.py "https://open.spotify.com/playlist/..." -o tracks.tsv

# 2. Find sources. The cookies option uses your own YouTube Premium sign-in for better sound
python3 scripts/find_sources.py tracks.tsv -o picks.tsv --cookies-from-browser chrome

# 3. Open picks.tsv, look at every row marked "check", and change the good ones to "ok"

# 4. Download
python3 scripts/download.py picks.tsv "Music/My Playlist" --cookies-from-browser chrome --trim-silence

# 5. Measure the sound
python3 scripts/audit.py "Music/My Playlist"

# 6. Quit Serato, then make the crate
python3 scripts/serato_crate.py "Music/My Playlist" --name "My Playlist" --parent "Downloads"
```

Every script explains its options with `--help`.

### Playlist formats

| Source | How |
|---|---|
| Spotify | A public playlist, album or track link. No account or API key needed. At most 100 songs per link |
| Text file | One `Artist - Title` per line. Numbers, bullets and checkboxes are fine |
| CSV or TSV | Needs a title column, and an artist column if you have one. An optional `seconds` column helps to confirm versions |
| Google Sheets | File > Download > CSV |

### Extended mixes

```bash
python3 scripts/find_sources.py tracks.tsv -o picks_ext.tsv --extended --cookies-from-browser chrome
python3 scripts/check_extended.py "short.mp3" "extended.mp3"
```

```text
REAL: 159s -> 270s, 74% of it is found in the short version, about 30s new at the start and 15s at the end
LOOPED: 170s -> 304s, 95% of it is found in the short version, about 5s new at the start and 0s at the end
```

`check_extended.py` needs numpy. [Setup](references/setup.md) shows how to add it.

## How it picks a source

Every result is compared with the song you asked for:

- **The name must match**, and so must the artist. This works for non-English titles too.
- **Wrong versions are thrown out:** music videos, lyric videos, live, covers, karaoke, slowed, sped up, 8D, mashups,
  bootlegs, and any remix you did not ask for. If you did ask for a remix, it has to be by the right remixer.
- **The length must fit.** More than 5 seconds off is marked for checking.
- **Official uploads win**, then the best audio stream.

Rows are marked `ok`, `check` or `none`, with the reason. Only `ok` rows are downloaded, so nothing doubtful gets in unseen.

## About sound quality

An MP3 can never sound better than the file it was made from. YouTube offers about 130 kbps without an account and about
256 kbps with YouTube Premium. The MP3s are saved at 320 kbps so that converting costs almost nothing, and the **real
source bitrate** is written in `report.tsv` and in each file's comment tag. For the best possible files, buy the track
from a store like Bandcamp or Beatport.

[references/quality.md](references/quality.md) explains what the measurements mean and how to compare two copies of a song.

## About Serato

- **Close Serato first.** It rewrites its crate list when it quits, so the script stops if Serato is open.
- The script adds one crate, plus the parent crate if you name a new one. Your other crates stay as they are, and an
  existing crate is only replaced if you pass `--replace`.
- The files it changes are copied to `~/Music/_Serato_/crate-backups/` first. Try `--dry-run` to see what would happen.
- Afterwards, select the crate in Serato and run **Analyze Files** for BPM, key and waveforms.
- Your music has to stay where it is. If you move the folder, Serato will show the songs as missing.

## Limits

- Tested on macOS with Serato DJ Pro 5.2. The other scripts should run on Windows and Linux, but nobody has tested that yet.
- Crates are only written for music on the Mac's own drive. For an external drive, drag the folder into Serato.
- Automatic matching makes mistakes, especially with edits and remixes. Read `picks.tsv` before you download.
- `check_extended.py` was tuned on 12 comparisons. Treat it as a strong hint and use your ears.
- YouTube changes often. If downloads suddenly fail, update yt-dlp first.

## Privacy

No accounts, API keys or tracking. The only online services used are Spotify's public page, YouTube and SoundCloud. If you
use `--cookies-from-browser`, yt-dlp reads your sign-in from your own browser, and these scripts never print or save it.

## Please use it fairly

Download only music you have the right to: your own, free releases, or what the law where you live allows. YouTube's and
SoundCloud's terms restrict downloading, and following them is up to you. The skill does not break DRM, get around
paywalls or use piracy sites. Playing in public usually needs a license, which is often the venue's. Support the artists
you play: buy their tracks.

This project is not connected to Serato, Spotify, YouTube or SoundCloud.

## What's in the repo

```text
SKILL.md                    instructions the AI agent follows
scripts/
  read_playlist.py          playlist to song list
  find_sources.py           search, score and reject
  check_extended.py         real or fake extended mix
  download.py               download, convert, tag, check
  audit.py                  measure the sound
  serato_crate.py           write the Serato crate
  common.py                 shared helpers
references/
  setup.md                  installing, Premium sound, fixing problems
  quality.md                sources and measurements explained
```

## Contributing

Issues and pull requests are welcome. The most useful ones right now: testing on Windows and Linux, crates on external
drives, rekordbox export, and songs that were matched wrongly (please include the row from `picks.tsv`).

## Credits

- Inspired by [Nymbo's Music Downloader Skill](https://github.com/Nymbo/Music-Downloader-Skill), which downloads whole
  artist discographies. The code here was written separately.
- Built on [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org) and [NumPy](https://numpy.org).
- Written with Claude Code.

## License

[MIT](LICENSE). Use it, change it, share it.
