# Choosing a source and reading the numbers

## Best sources first

1. A file bought from a store or given away by the artist
2. An official song on YouTube Music with a Premium stream (format 774 or 141, about 256 kbps)
3. An upload by the artist or label on YouTube or SoundCloud (about 130 to 160 kbps)
4. A promo channel's upload of the same mix (about 130 kbps)

Avoid music videos (talking, sound effects, different edits), lyric videos, live recordings and re-uploads by strangers.

**An MP3 is never better than its source.** Every file here is saved at 320 kbps so that converting costs almost nothing,
but a 130 kbps source stays a 130 kbps source. The real number is in `report.tsv` (`source_kbps`) and in each file's
comment tag.

## What `audit.py` measures

| Number | Meaning | Typical club track |
|---|---|---|
| `lufs` | loudness | -5 to -10. Below -12 is flagged `QUIET` |
| `peak` | highest true peak | a little above 0 is common in loud masters |
| `hf16` | sound above 16 kHz compared with the whole track | about -30 to -42. Below -50 is flagged `DULL` |
| `hf19` | the same above 19 kHz | about -40 to -60 |

- Compare **two copies of the same song**. Songs differ from each other for musical reasons, so one number on its own
  proves little. A copy that is 8 dB or more below another copy in `hf16` has lost its highs.
- Quiet is not the same as bad. Some official releases are quiet: use the gain knob.
- Swap a file only when the new one is the right version and measures at least as well.

## How `check_extended.py` decides

It cuts the long version into 8 second windows and finds the best match for each one in the short version.

| Verdict | Share found in the short version | What it means |
|---|---|---|
| `REAL` | 25 to 87% | the song plus new parts, usually an intro and outro |
| `LOOPED` | 87% or more | pieces of the short version repeated |
| `DIFFERENT` | under 25% | another song, a remix, or a changed speed |
| `NOT LONGER` | any | not at least 15 seconds longer |

The limits come from 12 comparisons: eight real mixes, two loops, one different song and one identical file, all judged
correctly.
Real mixes scored 61 to 85% and loops 90 to 95%, so the gap is small. Listen to anything marked borderline.
