"""Take a picture of the screen, mark it up, and read the text in it.

Arabic OCR is the reason this exists, so the honest limits are part of the
interface: the text that comes back carries a warning when it mixes Arabic and
Latin on one line, because that is the case that does not work.
"""

import gettext
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DOMAIN = "zient-shot"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

DEFAULT_LANGS = "ara+eng"
BIDI_CONTROLS = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"), None)
ARABIC_LETTER = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
LATIN_LETTER = re.compile(r"[A-Za-z]")

# Measured on this machine, 13 December 2026, with tesseract 4.1 and the fast
# Arabic model, on rendered text at 12 to 24 px: see docs/verification.md.
MIXED_WARNING = _("this text mixes Arabic and Latin on the same line, which is the weak case: read it before you paste it")


def tessdata_dir():
    return os.environ.get("TESSDATA_PREFIX") or "/usr/share/tesseract-ocr/4.00/tessdata"


def available_languages(tessdata=None):
    """Which languages tesseract can actually load here."""
    tessdata = tessdata or tessdata_dir()
    try:
        result = subprocess.run(["tesseract", "--list-langs"], capture_output=True,
                                text=True, env=dict(os.environ, TESSDATA_PREFIX=str(tessdata)))
    except FileNotFoundError:
        return []
    return [line.strip() for line in result.stdout.splitlines()[1:] if line.strip()]


def missing_languages(langs=None, tessdata=None):
    wanted = (langs or DEFAULT_LANGS).split("+")
    have = set(available_languages(tessdata))
    return [lang for lang in wanted if lang not in have]


def normalize(text):
    """Strip what breaks a paste: invisible direction marks and stray spacing."""
    text = (text or "").translate(BIDI_CONTROLS)
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def mixed_direction(text):
    """True when one line carries both scripts, which is what OCR gets wrong."""
    for line in normalize(text).splitlines():
        if ARABIC_LETTER.search(line) and LATIN_LETTER.search(line):
            return True
    return False


def warning_for(text):
    return MIXED_WARNING if mixed_direction(text) else None


def ocr(image, langs=None, psm=6, tessdata=None):
    """Read the text in an image. Returns the text and what to be careful about."""
    image = Path(image)
    if not image.exists():
        raise ValueError(_("there is no image at %s") % image)
    langs = langs or DEFAULT_LANGS
    missing = missing_languages(langs, tessdata)
    if missing:
        raise RuntimeError(_("the OCR language data for %s is not installed; install tesseract-ocr-%s")
                           % (", ".join(missing), ", tesseract-ocr-".join(missing)))
    env = dict(os.environ, TESSDATA_PREFIX=str(tessdata or tessdata_dir()))
    result = subprocess.run(["tesseract", str(image), "-", "-l", langs, "--psm", str(psm)],
                            capture_output=True, text=True, env=env)
    if result.returncode != 0:
        raise RuntimeError(_("the text could not be read: %s") % result.stderr.strip())
    text = normalize(result.stdout)
    return {"text": text, "lines": text.splitlines(), "langs": langs,
            "warning": warning_for(text), "psm": psm}


# --- capture ----------------------------------------------------------------
def capture_command(region=None, full=False, window=False, tool=None, target=None):
    """The command that takes the picture, on this session.

    gnome-screenshot does region and window selection on GNOME; grim is the
    Wayland fallback for a region. Neither needs root.
    """
    target = str(target or "zient-screenshot.png")
    tool = tool or ("gnome-screenshot" if shutil.which("gnome-screenshot") else
                    ("grim" if shutil.which("grim") else None))
    if tool == "gnome-screenshot":
        if region:
            raise ValueError(_("gnome-screenshot picks the region itself; do not give one"))
        argv = ["gnome-screenshot", "-f", target]
        argv.append("-a" if region is False and window is False and not full else
                    ("-w" if window else "-a" if not full else "-f"))
        if full:
            argv = ["gnome-screenshot", "-f", target]
        elif window:
            argv = ["gnome-screenshot", "-w", "-f", target]
        else:
            argv = ["gnome-screenshot", "-a", "-f", target]
        return argv
    if tool == "grim":
        if region:
            x, y, width, height = region
            return ["grim", "-g", "%d,%d %dx%d" % (x, y, width, height), target]
        return ["grim", target]
    raise RuntimeError(_("no screenshot tool found: install gnome-screenshot or grim"))


def clipboard_command():
    if shutil.which("wl-copy"):
        return ["wl-copy"]
    if shutil.which("xclip"):
        return ["xclip", "-selection", "clipboard"]
    raise RuntimeError(_("no clipboard tool found: install wl-clipboard"))


def copy(text):
    """Put text on the clipboard so it can be pasted somewhere."""
    if not text:
        raise ValueError(_("there is no text to copy"))
    process = subprocess.run(clipboard_command(), input=text, text=True)
    if process.returncode != 0:
        raise RuntimeError(_("the clipboard refused the text"))
    return True


def notes_from(boxes=(), highlights=(), colour="#ff3b30"):
    """Build the annotations from the numbers on a command line."""
    _preview_dir = Path(__file__).resolve().parent.parent / "preview"
    if str(_preview_dir) not in sys.path:
        sys.path.insert(0, str(_preview_dir))
    import zientpreview as preview

    notes = []
    for box in boxes:
        notes.append(preview.Annotation("box", box=tuple(box), color=colour))
    for box in highlights:
        notes.append(preview.Annotation("highlight", box=tuple(box)))
    return notes


def annotate(source, target, notes):
    """Mark up a screenshot with the same annotations Preview uses."""
    _preview_dir = Path(__file__).resolve().parent.parent / "preview"
    if str(_preview_dir) not in sys.path:
        sys.path.insert(0, str(_preview_dir))
    import zientpreview as preview

    image = preview.open_image(source)
    marked = preview.draw_annotations(image, notes) if notes else image
    return preview.export(marked, target)


def character_error_rate(expected, got):
    """How wrong the reading is, for the tests and the honest numbers."""
    expected, got = normalize(expected), normalize(got)
    if not expected:
        return 0.0 if not got else 1.0
    previous = list(range(len(got) + 1))
    for i, expected_char in enumerate(expected, 1):
        current = [i]
        for j, got_char in enumerate(got, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1,
                               previous[j - 1] + (expected_char != got_char)))
        previous = current
    return previous[-1] / len(expected)
