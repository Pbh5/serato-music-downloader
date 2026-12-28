---
name: serato-music-downloader
description: Turn a playlist into a DJ-ready folder and Serato crate. Use when the user gives a Spotify playlist link, a tracklist, a CSV or Google Sheet of songs and wants them downloaded in the best quality, wants extended mixes instead of short versions, wants bad-sounding tracks found and replaced, wants a sound-quality check of their music, or wants songs added to Serato DJ or a USB stick.
---

# Serato Music Downloader

Playlist in, checked 320 kbps MP3s and a Serato crate out. The scripts are in `scripts/`. Run them with `python3`.
Setup is in `references/setup.md`. How to read the numbers and choose a source is in `references/quality.md`.

## Rules

- Only use music the user has the right to download. Use official releases, artist and label uploads and free
  downloads offered by the artist. No piracy sites. Never work around DRM, paywalls or "follow to download" gates:
  give the user the link instead.
- Ask before using the browser sign-in (`--cookies-from-browser`). Never ask for, print or save a password or cookie.
- Never overwrite or delete the user's music. Move replaced files to a separate folder and say where it is.
- Never close Serato without asking. Never write to its folder while it is open.
- Report what really happened: which songs were not found, which are a different version, which have a weaker source.

## Workflow

Work in a folder of the user's choice. Keep the TSV files next to the music, not inside this skill.

### 1. Read the playlist

```bash
python3 scripts/read_playlist.py "<Spotify link, songs.txt or songs.csv>" -o tracks.tsv
```

Compare the number of songs with the real playlist. A public Spotify page lists at most 100 songs. For a Google Sheet,
use its CSV download. Without a length column (`seconds`) the finder cannot confirm the version, so rows come out as `check`.

Then look for songs the user already owns, so they are not downloaded twice.

### 2. Find sources

```bash
python3 scripts/find_sources.py tracks.tsv -o picks.tsv --cookies-from-browser chrome
```

| Status | Meaning | What to do |
|---|---|---|
| `ok` | official upload, right length, good bitrate | skim it for a wrong version |
| `check` | something is off; the `note` column says what | look at it, compare with `picks.tsv.candidates.tsv`, then set `ok` or change the `url` |
| `none` | nothing matched | search by hand with other spellings, else report it as missing |

Read every row. A wrong remix with the right name is the most common mistake. If you change a `url`, also correct
`found_seconds`, `format` and `kbps`.

### 3. Extended mixes (when asked)

```bash
python3 scripts/find_sources.py tracks.tsv -o picks_ext.tsv --extended --cookies-from-browser chrome
```

Many uploads called "extended" are the short version on repeat. Download both versions and line them up:

```bash
python3 scripts/check_extended.py "short.mp3" "extended.mp3"
```

Keep `REAL`. Reject `LOOPED`, `DIFFERENT` and `NOT LONGER`. Listen when it says borderline. When no real extended mix
exists, keep the short version and say so.

### 4. Download

```bash
python3 scripts/download.py picks.tsv "Music/My Playlist" --cookies-from-browser chrome --trim-silence
```

Makes tagged 320 kbps MP3s with square cover art, checks each length, and writes `playlist.m3u8` and `report.tsv`.
Running it again keeps finished files and retries the rest.

### 5. Check the sound

```bash
python3 scripts/audit.py "Music/My Playlist" -o audit.tsv
```

Look at `QUIET`, `DULL` and `UNREADABLE` flags, then compare suspects with another source of the same song. If the user has
tracks they trust, measure those first and use them as the yardstick. See `references/quality.md`.

### 6. Add it to Serato (macOS)

```bash
python3 scripts/serato_crate.py "Music/My Playlist" --name "My Playlist" --parent "Downloads" --dry-run
```

Ask the user to quit Serato, then run it without `--dry-run`. It backs up what it changes, keeps the playlist order and
reads the crate back. Tell the user to run **Analyze Files** on the crate for BPM, key and waveforms.

### 7. Copy to USB (when asked)

Check the free space and that the folder is not there yet. Copy, then compare checksums. macOS adds hidden `._` files on
FAT32 sticks, which some players show as broken tracks: remove only the ones inside the folder you just made. A plain
folder shows up under folder browsing on Pioneer players, not in the rekordbox playlists.

## Finish with

How many songs are done, which are missing, which are a different version than asked, which come from a source under
200 kbps, where the files are, and what was not checked.
