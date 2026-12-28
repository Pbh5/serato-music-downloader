#!/usr/bin/env python3
"""Make a Serato DJ crate from a folder of music (macOS).

  serato_crate.py "Music/My Playlist" --name "My Playlist" --parent "Downloads" --dry-run
  serato_crate.py "Music/My Playlist" --name "My Playlist" --parent "Downloads"

Uses the order in the folder's playlist.m3u8 when there is one, otherwise the file names. Serato must be closed,
because it rewrites its crate list when it quits. The files it changes are backed up first. An existing crate is
only replaced with --replace.
"""
import argparse, datetime, os, shutil, struct, subprocess, sys

COLUMNS = [("song", "250"), ("artist", "250"), ("bpm", "30"), ("key", "30"), ("album", "250"), ("length", "250"), ("comment", "250")]
EXT = (".mp3", ".wav", ".m4a", ".aiff", ".aif", ".flac")
u16 = lambda s: s.encode("utf-16-be")
field = lambda tag, body: tag.encode("ascii") + struct.pack(">I", len(body)) + body


def songs(folder):
    m3u = os.path.join(folder, "playlist.m3u8")
    if os.path.exists(m3u):
        names = [l.strip() for l in open(m3u, encoding="utf-8") if l.strip() and not l.startswith("#")]
    else:
        names = sorted((f for f in os.listdir(folder) if f.lower().endswith(EXT) and not f.startswith(".")), key=str.lower)
    return [os.path.abspath(os.path.join(folder, n)) for n in names]


def build(paths):
    out = field("vrsn", u16("1.0/Serato ScratchLive Crate"))
    for name, width in COLUMNS:
        out += field("ovct", field("tvcn", u16(name)) + field("tvcw", u16(width)))
    return out + b"".join(field("otrk", field("ptrk", u16(p.lstrip("/")))) for p in paths)


def read(data):
    i, paths = 0, []
    while i < len(data):
        tag, n = data[i:i + 4], struct.unpack(">I", data[i + 4:i + 8])[0]
        if tag == b"otrk":
            paths.append("/" + data[i + 16:i + 8 + n].decode("utf-16-be"))
        i += 8 + n
    return paths


def add_to_order(path, entries):
    """List the crates in neworder.pref, each after its last sibling, keeping every line that is already there."""
    text = open(path, "rb").read().decode("utf-16-be"); lines = text.split("\n")
    eol = "\r" if any(l.endswith("\r") for l in lines) else ""
    for e in entries:
        have = [l.strip() for l in lines]
        if e in have:
            continue
        root = e.split("%%")[0]
        kin = [i for i, l in enumerate(have) if l == root or l.startswith(root + "%%")]
        at = kin[-1] + 1 if kin else have.index("[end record]") if "[end record]" in have else len(lines)
        lines.insert(at, e + eol)
    new = "\n".join(lines)
    if new != text:
        with open(path + ".tmp", "wb") as f:
            f.write(u16(new))
        os.replace(path + ".tmp", path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder"); ap.add_argument("--name"); ap.add_argument("--parent", help="put the crate inside this crate")
    ap.add_argument("--serato-dir", default=os.path.expanduser("~/Music/_Serato_"))
    ap.add_argument("--replace", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if sys.platform != "darwin":
        sys.exit("Only macOS is supported. On Windows, drag the folder into Serato's crates panel.")
    folder = os.path.abspath(a.folder); paths = songs(folder); missing = [p for p in paths if not os.path.exists(p)]
    if not paths or missing:
        sys.exit(f"No songs in {folder}" if not paths else "Missing files:\n" + "\n".join(missing))
    if any(p.startswith("/Volumes/") for p in paths):
        sys.exit("This music is on another drive, where Serato keeps a separate library. Drag the folder into Serato instead.")
    parts = [p.replace("%%", "-").replace("/", "-") for p in (a.parent, a.name or os.path.basename(folder)) if p]
    subs, name = os.path.join(a.serato_dir, "Subcrates"), "%%".join(parts)
    dst, order = os.path.join(subs, name + ".crate"), os.path.join(a.serato_dir, "neworder.pref")
    print(f"{' > '.join(parts)}: {len(paths)} songs")
    if a.dry_run:
        print("Dry run. Would write", dst); return
    if not os.path.isdir(subs):
        sys.exit(f"{subs} not found. Open Serato once first.")
    if os.path.exists(dst) and not a.replace:
        sys.exit("That crate already exists. Pass --replace to overwrite it, or pick another --name.")
    closed = lambda: subprocess.run(["pgrep", "-x", "Serato DJ Pro|Serato DJ Lite"], capture_output=True).returncode == 1
    if not closed():
        sys.exit("Serato is open. Quit it first, then run this again.")
    backup = os.path.join(a.serato_dir, "crate-backups", datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    os.makedirs(backup)
    for f in (dst, order):
        if os.path.exists(f):
            shutil.copy2(f, backup)
    parent = os.path.join(subs, parts[0] + ".crate")
    if len(parts) > 1 and not os.path.exists(parent):
        with open(parent, "wb") as f:
            f.write(build([]))
    with open(dst, "wb") as f:
        f.write(build(paths))
    if os.path.exists(order):
        add_to_order(order, ["[crate]" + "%%".join(parts[:i]) for i in range(1, len(parts) + 1)])
    back = read(open(dst, "rb").read())
    if back != paths:
        sys.exit("The crate did not read back correctly. The old files are in " + backup)
    if not closed():
        print("WARNING: Serato was opened while the crate was being written. Check that the crate is there.")
    print(f"Wrote {dst}\nBackup of the old files: {backup}\nIn Serato, select the crate and run Analyze Files.")


if __name__ == "__main__":
    main()
