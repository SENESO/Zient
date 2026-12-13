"""Search, calculate, convert.

The window is a text field over this module. Everything that decides what a
query means lives here, including the Arabic folding, because that is the part
worth getting right and the part worth testing.
"""

import gettext
import math
import os
import re
import unicodedata
from pathlib import Path

DOMAIN = "zient-launcher"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

# --- Arabic -----------------------------------------------------------------
# People type the same word in several ways: with or without the vowel marks,
# with أ or ا, with ى or ي, with ة or ه. A launcher that only matches the exact
# spelling is a launcher that "does not work" for Arabic.
TASHKEEL = "\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u08d3-\u08ff"
TATWEEL = "\u0640"
ARABIC_LETTER_MAP = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ا": "ا",
    "ى": "ي", "ئ": "ي", "ي": "ي",
    "ة": "ه", "ه": "ه",
    "ؤ": "و", "و": "و",
    "ک": "ك", "گ": "ك", "ژ": "ز", "چ": "ج", "پ": "ب", "ڤ": "ف",
}
ARABIC_DIGITS = {"٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
                 "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
                 "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
                 "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9"}
ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
                 (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))


def fold(text):
    """A form of the text that two spellings of the same word share."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub("[%s]" % TASHKEEL, "", text)
    text = text.replace(TATWEEL, "")
    text = "".join(ARABIC_DIGITS.get(char, char) for char in text)
    text = "".join(ARABIC_LETTER_MAP.get(char, char) for char in text)
    return text.casefold().strip()


def is_arabic(text):
    return any(start <= ord(char) <= end for char in text for start, end in ARABIC_RANGES)


def base_direction(text):
    """Left or right, decided by the first strong character, as Unicode says."""
    for char in text:
        if is_arabic(char):
            return "rtl"
        if char.isalpha():
            return "ltr"
    return "ltr"


def display(text, locale=None):
    """The text as it should be shown: Arabic name when there is one."""
    return text


# --- scoring ----------------------------------------------------------------
def score(query_folded, candidate_folded, weight=1.0):
    """How well one folded candidate answers one folded query. 0 means no."""
    if not query_folded:
        return 0.0
    if candidate_folded == query_folded:
        return 100.0 * weight
    if candidate_folded.startswith(query_folded):
        return 80.0 * weight
    words = candidate_folded.split()
    if any(word.startswith(query_folded) for word in words):
        return 60.0 * weight
    if query_folded in candidate_folded:
        return 40.0 * weight
    if _subsequence(query_folded, candidate_folded):
        return 20.0 * weight
    return 0.0


def _subsequence(needle, haystack):
    position = 0
    for char in haystack:
        if position < len(needle) and char == needle[position]:
            position += 1
    return position == len(needle)


# --- apps -------------------------------------------------------------------
def parse_desktop_file(text):
    """The few fields a launcher needs out of a .desktop file."""
    entry = {"name": None, "names": {}, "exec": None, "icon": None,
             "keywords": {}, "nodisplay": False, "terminal": False}
    in_entry = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("["):
            in_entry = line == "[Desktop Entry]"
            continue
        if not in_entry or "=" not in line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        if key == "Name":
            entry["name"] = value
        elif key.startswith("Name["):
            entry["names"][key[5:-1]] = value
        elif key == "Exec":
            entry["exec"] = re.sub(r"%[a-zA-Z]", "", value).strip()
        elif key == "Icon":
            entry["icon"] = value
        elif key.startswith("Keywords["):
            entry["keywords"][key[9:-1]] = [part.strip() for part in value.split(";") if part.strip()]
        elif key == "Keywords":
            entry["keywords"]["C"] = [part.strip() for part in value.split(";") if part.strip()]
        elif key == "NoDisplay":
            entry["nodisplay"] = value.lower() == "true"
        elif key == "Terminal":
            entry["terminal"] = value.lower() == "true"
    if not entry["name"] or not entry["exec"]:
        return None
    return entry


def app_label(entry, locale="ar"):
    """What to show: the localised name when the file has one."""
    return entry["names"].get(locale) or entry["names"].get("C") or entry["name"]


def load_apps(directories=None, locale="ar"):
    """Every launchable app on this machine, with both its names searchable."""
    if not directories:
        override = os.environ.get("ZIENT_APP_DIRS")
        directories = (override.split(":") if override else
                       ["/usr/share/applications",
                        os.path.expanduser("~/.local/share/applications"),
                        "/var/lib/flatpak/exports/share/applications"])
    apps = []
    for directory in directories:
        root = Path(directory)
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*.desktop")):
            try:
                entry = parse_desktop_file(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if not entry or entry["nodisplay"]:
                continue
            entry["id"] = path.stem
            entry["label"] = app_label(entry, locale)
            apps.append(entry)
    return apps


def search_apps(query, apps, locale="ar", limit=8):
    """Ranked apps for a query, matching any spelling of the same Arabic word."""
    folded = fold(query)
    if not folded:
        return []
    scored = []
    for app in apps:
        names = [app["name"], app.get("label") or ""] + list(app["names"].values())
        keywords = [word for words in app["keywords"].values() for word in words]
        best = max([score(folded, fold(name), 1.0) for name in names] +
                   [score(folded, fold(word), 0.6) for word in keywords] +
                   [score(folded, fold(app["id"]), 0.7)])
        if best:
            scored.append((best, app))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["label"]))
    return [app for _score, app in scored[:limit]]


# --- files ------------------------------------------------------------------
SKIP_DIRS = {"node_modules", ".git", ".cache", "__pycache__", ".local/share/Trash"}


def search_files(query, roots=None, limit=6, max_depth=4, max_entries=20000):
    """Files whose name matches, without indexing the whole disk."""
    folded = fold(query)
    if not folded:
        return []
    roots = roots or [os.path.expanduser("~/Desktop"), os.path.expanduser("~/Documents"),
                      os.path.expanduser("~/Downloads"), os.path.expanduser("~/Pictures")]
    hits = []
    seen = 0
    for root in roots:
        base = Path(root)
        if not base.is_dir():
            continue
        for path in _walk(base, max_depth):
            seen += 1
            if seen > max_entries:
                break
            if score(folded, fold(path.name)) >= 40:
                hits.append(str(path))
    hits.sort(key=lambda item: (-score(folded, fold(Path(item).name)), len(item)))
    return hits[:limit]


def _walk(root, max_depth):
    stack = [(root, 0)]
    while stack:
        directory, depth = stack.pop()
        try:
            entries = list(directory.iterdir())
        except (OSError, PermissionError):
            continue
        for entry in entries:
            if entry.name in SKIP_DIRS or entry.name.startswith("."):
                continue
            if entry.is_dir():
                if depth < max_depth:
                    stack.append((entry, depth + 1))
            else:
                yield entry


# --- arithmetic -------------------------------------------------------------
MATH_TOKEN = re.compile(r"^[\d\s+\-*/%().,^]+$")
FUNCTIONS = {"sqrt": math.sqrt, "abs": abs, "round": round, "sin": math.sin,
             "cos": math.cos, "tan": math.tan, "log": math.log, "log10": math.log10}


def evaluate(expression):
    """Arithmetic, without handing the string to eval.

    Returns the number, or None when this is not arithmetic at all.
    """
    text = expression.strip().replace("×", "*").replace("÷", "/").replace("^", "**")
    text = "".join(ARABIC_DIGITS.get(char, char) for char in text)
    if not text:
        return None
    lowered = text.lower()
    for name, function in FUNCTIONS.items():
        if lowered.startswith(name + "(") and lowered.endswith(")"):
            argument = lowered[len(name) + 1:-1]
            inner = evaluate(argument)
            if inner is None:
                try:
                    inner = float(argument.replace(",", ""))
                except ValueError:
                    return None
            try:
                return function(inner)
            except (ValueError, ZeroDivisionError):
                return None
    if not MATH_TOKEN.match(text) or not re.search(r"\d", text):
        return None
    if not re.search(r"[+\-*/%^]", text):
        return None
    # A comma is a thousands separator here, not an argument list.
    text = text.replace(",", "")
    try:
        import ast

        tree = ast.parse(text, mode="eval")
        return float(_walk_ast(tree.body))
    except (SyntaxError, ValueError, ZeroDivisionError, TypeError, OverflowError):
        return None


def _walk_ast(node):
    import ast

    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp):
        left, right = _walk_ast(node.left), _walk_ast(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.Mod):
            return left % right
        if isinstance(node.op, ast.Pow):
            return left ** right
        raise ValueError("unsupported operator")
    if isinstance(node, ast.UnaryOp):
        operand = _walk_ast(node.operand)
        if isinstance(node.op, ast.USub):
            return -operand
        if isinstance(node.op, ast.UAdd):
            return operand
        raise ValueError("unsupported operator")
    raise ValueError("not arithmetic")


def format_number(value):
    if value is None:
        return ""
    if isinstance(value, float):
        if value == int(value) and abs(value) < 1e15:
            return "{:,}".format(int(value))
        return "{:,.6g}".format(value)
    return "{:,}".format(value)


# --- units ------------------------------------------------------------------
UNIT_TABLE = {
    # length, metres
    "mm": ("length", 0.001), "cm": ("length", 0.01), "m": ("length", 1.0),
    "km": ("length", 1000.0), "in": ("length", 0.0254), "ft": ("length", 0.3048),
    "yd": ("length", 0.9144), "mi": ("length", 1609.344), "nmi": ("length", 1852.0),
    # mass, kilograms
    "mg": ("mass", 1e-6), "g": ("mass", 0.001), "kg": ("mass", 1.0),
    "t": ("mass", 1000.0), "oz": ("mass", 0.028349523125), "lb": ("mass", 0.45359237),
    "st": ("mass", 6.35029318),
    # volume, litres
    "ml": ("volume", 0.001), "l": ("volume", 1.0), "tsp": ("volume", 0.00492892159375),
    "tbsp": ("volume", 0.01478676478125), "cup": ("volume", 0.2365882365),
    "floz": ("volume", 0.0295735295625), "pt": ("volume", 0.473176473),
    "qt": ("volume", 0.946352946), "gal": ("volume", 3.785411784),
    # data, bytes
    "b": ("data", 1.0), "kb": ("data", 1000.0), "mb": ("data", 1e6),
    "gb": ("data", 1e9), "tb": ("data", 1e12),
    "kib": ("data", 1024.0), "mib": ("data", 1024.0 ** 2),
    "gib": ("data", 1024.0 ** 3), "tib": ("data", 1024.0 ** 4),
    # time, seconds
    "s": ("time", 1.0), "min": ("time", 60.0), "h": ("time", 3600.0),
    "day": ("time", 86400.0), "week": ("time", 604800.0),
    "month": ("time", 2629800.0), "year": ("time", 31557600.0),
    # area, square metres
    "m2": ("area", 1.0), "km2": ("area", 1e6), "ft2": ("area", 0.09290304),
    "acre": ("area", 4046.8564224), "ha": ("area", 10000.0),
    # speed, metres per second
    "kmh": ("speed", 0.277777778), "mph": ("speed", 0.44704),
    "ms": ("speed", 1.0), "knot": ("speed", 0.514444444),
}
UNIT_ALIASES = {
    "kilometre": "km", "kilometer": "km", "kilometres": "km", "kilometers": "km",
    "metre": "m", "meter": "m", "metres": "m", "meters": "m",
    "centimetre": "cm", "centimeter": "cm", "centimetres": "cm", "centimeters": "cm",
    "millimetre": "mm", "millimeter": "mm", "inch": "in", "inches": "in",
    "foot": "ft", "feet": "ft", "yard": "yd", "yards": "yd",
    "mile": "mi", "miles": "mi",
    "gram": "g", "grams": "g", "kilogram": "kg", "kilograms": "kg", "kilo": "kg",
    "pound": "lb", "pounds": "lb", "ounce": "oz", "ounces": "oz", "stone": "st",
    "litre": "l", "liter": "l", "litres": "l", "liters": "l",
    "millilitre": "ml", "milliliter": "ml", "millilitres": "ml", "milliliters": "ml",
    "cup": "cup", "cups": "cup", "tablespoon": "tbsp", "tablespoons": "tbsp",
    "teaspoon": "tsp", "teaspoons": "tsp", "gallon": "gal", "gallons": "gal",
    "pint": "pt", "pints": "pt", "quart": "qt", "quarts": "qt",
    "byte": "b", "bytes": "b", "kilobyte": "kb", "megabyte": "mb", "gigabyte": "gb",
    "terabyte": "tb", "kibibyte": "kib", "mebibyte": "mib", "gibibyte": "gib",
    "second": "s", "seconds": "s", "sec": "s", "minute": "min", "minutes": "min",
    "hour": "h", "hours": "h", "hr": "h", "days": "day", "weeks": "week",
    "months": "month", "years": "year",
    "acre": "acre", "acres": "acre", "hectare": "ha", "hectares": "ha",
    "kph": "kmh", "km/h": "kmh", "mph": "mph", "knots": "knot",
    "m2": "m2", "m²": "m2", "km2": "km2", "km²": "km2", "ft2": "ft2", "ft²": "ft2",
}
CONVERSION = re.compile(
    r"^\s*(?P<amount>-?[\d.,]+)\s*(?P<source>[a-zA-Z°µ/²]+)\s*"
    r"(?:to|in|as|إلى|الى|فى|في|=)\s*(?P<target>[a-zA-Z°µ/²]+)\s*$", re.IGNORECASE)


def canonical_unit(name):
    lowered = name.strip().lower().rstrip(".")
    lowered = UNIT_ALIASES.get(lowered, lowered)
    return lowered


def convert_units(query):
    """'12 km to miles' -> a result dict, or None when it is not a conversion."""
    match = CONVERSION.match(query)
    if not match:
        return None
    amount = float(match.group("amount").replace(",", ""))
    source = canonical_unit(match.group("source"))
    target = canonical_unit(match.group("target"))

    if source in ("c", "f", "k") and target in ("c", "f", "k"):
        value = _temperature(amount, source, target)
        return {"kind": "unit", "value": value, "source": source, "target": target,
                "line": "%s %s = %s %s" % (format_number(amount), source, format_number(round(value, 4)), target)}

    if source not in UNIT_TABLE or target not in UNIT_TABLE:
        return None
    source_family, source_factor = UNIT_TABLE[source]
    target_family, target_factor = UNIT_TABLE[target]
    if source_family != target_family:
        return None
    value = amount * source_factor / target_factor
    return {"kind": "unit", "value": value, "source": source, "target": target,
            "line": "%s %s = %s %s" % (format_number(amount), source, format_number(round(value, 6)), target)}


def _temperature(amount, source, target):
    celsius = {"c": amount, "f": (amount - 32) * 5 / 9, "k": amount - 273.15}[source]
    return {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[target]


# --- currency ---------------------------------------------------------------
RATES_PATH = Path(os.environ.get("ZIENT_RATES", "/var/lib/zient/rates.json"))
CURRENCY_SIGNS = {"$": "USD", "€": "EUR", "£": "GBP", "ج.م": "EGP", "EGP": "EGP", "ريال": "SAR"}
CURRENCY_QUERY = re.compile(
    r"^\s*(?P<sign>[$€£])?\s*(?P<amount>-?[\d.,]+)?\s*(?P<source>[A-Za-z]{3}|[$€£])?\s*"
    r"(?:to|in|as|إلى|الى|=)\s*(?P<target>[A-Za-z]{3}|[$€£])\s*$", re.IGNORECASE)


def load_rates(path=None):
    import json

    path = Path(path or RATES_PATH)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not data.get("rates") or not data.get("date"):
        return None
    return data


def convert_currency(query, rates=None):
    """'100 usd to egp' with the rates file we have, and its date on the line."""
    match = CURRENCY_QUERY.match(query)
    if not match:
        return None
    rates = rates if rates is not None else load_rates()
    if not rates:
        return {"kind": "currency", "line": _("no exchange rates yet: run zient-launcher rates update"),
                "stale": True}
    amount = float((match.group("amount") or "1").replace(",", ""))
    source = match.group("source") or match.group("sign")
    if not source:
        return None
    source = CURRENCY_SIGNS.get(source, source.upper())
    target = CURRENCY_SIGNS.get(match.group("target"), match.group("target").upper())
    table = rates["rates"]
    if source not in table or target not in table:
        return None
    value = amount / table[source] * table[target]
    return {"kind": "currency", "value": value, "date": rates["date"], "source": source,
            "target": target, "stale": rates_is_stale(rates),
            "line": "%s %s = %s %s (%s %s)" % (format_number(amount), source,
                                               format_number(round(value, 2)), target,
                                               _("rates from"), rates["date"])}


def rates_is_stale(rates, days=7):
    from datetime import date

    try:
        year, month, day = [int(part) for part in rates["date"].split("-")]
    except (KeyError, ValueError):
        return True
    return (date.today() - date(year, month, day)).days > days


# --- one entry point --------------------------------------------------------
def query(text, apps=None, roots=None, rates=None, limit=8):
    """Everything the launcher shows for one query, best first."""
    text = (text or "").strip()
    results = []
    if not text:
        return results

    number = evaluate(text)
    if number is not None:
        results.append({"kind": "math", "line": "%s = %s" % (text, format_number(number)),
                        "value": number})

    units = convert_units(text)
    if units:
        results.append(units)

    currency = convert_currency(text, rates)
    if currency:
        results.append(currency)

    apps = apps if apps is not None else load_apps()
    for app in search_apps(text, apps, limit=limit):
        results.append({"kind": "app", "line": app["label"], "detail": app["exec"],
                        "id": app["id"], "direction": base_direction(app["label"])})

    for path in search_files(text, roots=roots, limit=4):
        results.append({"kind": "file", "line": Path(path).name, "detail": path,
                        "direction": base_direction(Path(path).name)})
    return results
