"""Shared helpers: finding tools, comparing titles, and reading and writing the TSV files."""
import csv, os, re, shutil, subprocess, sys, unicodedata

BREW = "/opt/homebrew/bin"
if os.path.isdir(BREW) and BREW not in os.environ.get("PATH", ""):
    os.environ["PATH"] = BREW + os.pathsep + os.environ.get("PATH", "")


def need(*tools):
    """Stop with a clear message when a command-line tool is missing."""
    missing = [t for t in tools if not shutil.which(t)]
    if missing:
        sys.exit(f"Missing: {', '.join(missing)}. See references/setup.md")


def run(cmd, timeout=180):
    """Run a command and return (exit code, stdout, stderr); a timeout counts as a failure."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s"


def norm(s):
    """Lower case, no accents, no punctuation. Keeps non-Latin letters so any language can be matched."""
    s = unicodedata.normalize("NFKD", (s or "").lower().replace("đ", "d").replace("ø", "o"))
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("'", "").replace("’", "")
    return re.sub(r"[\W_]+", " ", s).strip()


def contains(hay, needle):
    return bool(needle) and f" {needle} " in f" {hay} "


def core_title(t):
    """The song name without '(feat. ...)', '- Remix' and similar endings."""
    return re.split(r"\s[\(\[]|\s-\s|\.\.\.", t)[0].strip() or t


def safe_name(s):
    """A file name that is valid on macOS, Windows and FAT32 USB sticks."""
    s = re.sub(r'[/\\:*"<>|\x00-\x1f]', "-", s).replace("?", "")
    return re.sub(r"\s+", " ", s).strip(" .")[:180]


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def write_tsv(path, rows, cols):
    clean = lambda v: re.sub(r"[\t\r\n]+", " ", "" if v is None else str(v))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(cols) + "\n")
        for r in rows:
            f.write("\t".join(clean(r.get(c)) for c in cols) + "\n")
