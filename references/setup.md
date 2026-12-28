# Setup

## What you need

| Tool | Why |
|---|---|
| Python 3.9 or newer | runs the scripts |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | search and download |
| [FFmpeg](https://ffmpeg.org) (with ffprobe) | convert, tag, measure |
| [Deno](https://deno.com) | yt-dlp uses it for YouTube |
| numpy | only for `check_extended.py` |

macOS with [Homebrew](https://brew.sh):

```bash
brew install python yt-dlp ffmpeg deno
```

numpy goes in its own environment, because Homebrew's Python does not allow direct installs:

```bash
python3 -m venv ~/.venvs/serato-music
~/.venvs/serato-music/bin/pip install numpy
~/.venvs/serato-music/bin/python scripts/check_extended.py short.mp3 extended.mp3
```

Windows and Linux: install the same tools with your package manager. Everything except `serato_crate.py` is plain Python
and should run there, but it has only been tested on macOS.

## YouTube Premium sound

Without a sign-in YouTube offers about 130 kbps. With a YouTube Premium or Music Premium account, most official songs also
have a stream of about 256 kbps. Sign in at youtube.com in your browser and add:

```bash
--cookies-from-browser chrome
```

Also works with `firefox`, `safari`, `edge` and `brave`. yt-dlp reads the sign-in from the browser on your own computer. These
scripts never print or save it. macOS may ask for permission to read the browser's keychain entry. Heavy use of an account can
get it limited by YouTube, so keep `--jobs` low.

## Problems

| Problem | Fix |
|---|---|
| "Requested format is not available", or everything fails | `brew upgrade yt-dlp`. YouTube changes often |
| Everything comes out around 130 kbps | You are not signed in to Premium in that browser, or the browser name is wrong |
| "Sign in to confirm your age" | Use `--cookies-from-browser` with an account that can play it |
| "DRM protected" on SoundCloud | That stream cannot be downloaded. Use another source |
| Could not read the Spotify page | Make the playlist public, or export it to CSV |
| The crate is not in Serato | Serato was open while it was written. Quit it and run again with `--replace` |
