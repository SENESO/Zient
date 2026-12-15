"""What the store window shows, with no GTK in it.

The window is the part that needs a display; this is the part that decides what
a card says and what a detail page claims. Keeping them apart means the text can
be tested on a machine with no GTK, which is every machine this repo is built
on so far.

Nothing here invents a fact: every line comes from the catalog, and an app whose
compatibility we do not know says so instead of looking finished.
"""

DOMAIN = "zient-store"


def _gettext():
    import gettext
    import os

    return gettext.translation(
        DOMAIN, localedir=os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale"), fallback=True
    ).gettext


_ = _gettext()


# Each section names the symbols it would like, best first. The window takes the
# first one the icon theme actually has and says on the console which it took,
# because a name that does not exist is a blank space in a photograph and
# nothing else - run 75 shipped two of those.
SECTION_ICONS = {
    "all": ("view-app-grid-symbolic", "application-x-executable-symbolic"),
    "installed": ("system-software-install-symbolic", "application-x-executable-symbolic"),
    "updates": ("software-update-available-symbolic", "view-refresh-symbolic"),
    # applications-graphics-symbolic is a pen and two tools drawn small: at 16px
    # in the sidebar it reads as a scribble (run 112's frame). A picture frame
    # is the same idea in one shape.
    "graphics": ("image-x-generic-symbolic", "applications-graphics-symbolic"),
    "media": ("media-playback-start-symbolic", "audio-x-generic-symbolic",
              "applications-multimedia-symbolic"),
    # The document with the badge reads as a page with a smudge on it at this
    # size; a plain page reads as a page.
    "office": ("text-x-generic-symbolic", "x-office-document-symbolic"),
    "internet": ("web-browser-symbolic", "network-wireless-symbolic",
                 "applications-internet-symbolic"),
    "development": ("utilities-terminal-symbolic", "text-x-script-symbolic",
                    "applications-development-symbolic"),
    "games": ("applications-games-symbolic", "input-gaming-symbolic"),
    # A wrench and a screwdriver crossed read as a smudge at 16px (run 112), and
    # preferences-system-symbolic draws as three specks in this icon theme (run
    # 114). A toolbox is one solid shape.
    "utilities": ("applications-accessories-symbolic", "emblem-system-symbolic",
                  "preferences-system-symbolic", "applications-utilities-symbolic"),
    "education": ("accessories-dictionary-symbolic", "x-office-presentation-symbolic"),
}

FALLBACK_ICON = "application-x-executable-symbolic"


def match_desktop(entry, candidates):
    """The desktop file that belongs to a catalogue entry, or None.

    candidates are (desktop_id, display_name, executable) triples from the
    installed applications. The entry's own desktop id wins when it has one; a
    real program otherwise matches by the name its desktop file shows, then by
    the executable the catalogue names, so an entry whose id is not its desktop
    id still finds the icon its package installed instead of a placeholder.
    """
    if entry.get("desktop_id"):
        return entry["desktop_id"]
    wanted = (entry.get("desktop_name") or entry.get("title") or "").strip().casefold()
    if wanted:
        for desktop_id, display_name, _ in candidates:
            if (display_name or "").strip().casefold() == wanted:
                return desktop_id
    wanted_id = (entry.get("id") or "").strip().casefold()
    for desktop_id, _, executable in candidates:
        if (executable or "").strip().casefold() == wanted_id:
            return desktop_id
    return None


def pick_icon(candidates, has_icon):
    """The first symbol the theme has, or the generic one, and which it was."""
    for name in candidates:
        if has_icon(name):
            return name, False
    return FALLBACK_ICON, True


def section_rows(catalog):
    """The eight sections as the sidebar wants them.

    A section with no apps is kept and says zero: the promise is that a thing
    the system does not carry is found here, so hiding an empty section would
    hide the work still to do.
    """
    import zientstore as store

    rows = []
    for section in store.sections(catalog):
        rows.append({
            "id": section["id"],
            # The catalog carries both names; the window picks by language.
            "name": section["title"],
            "name_ar": section.get("title_ar", section["title"]),
            "count": section["count"],
            "empty": section["count"] == 0,
            # Every row in the study carries a symbol beside its label. These
            # are the standard names, and the window prints whether the icon
            # theme actually has each one, so a wrong name shows up on the
            # console instead of as a blank space in a photograph.
            "icon": SECTION_ICONS.get(section["id"], (FALLBACK_ICON,)),
        })
    return rows


# The card's one line is a subtitle, and at three columns a long category runs
# out of room and ends in an ellipsis: run 117's frame has eleven of fifteen
# cards cut that way, which is what makes the grid read as cramped. The card
# says the short name of the thing; the detail page keeps the full category.
SHORT_CATEGORY = {
    "Vector illustration": "Vector graphics",
    "Photo library and raw developer": "Photo library",
    "Motion graphics and VFX": "Motion graphics",
    "2D vector animation": "2D animation",
    "Page layout and publishing": "Page layout",
    "3D texture painting": "3D textures",
    "Procedural materials": "Materials",
    "Digital audio workstation": "Audio",
    "Word processing": "Writing",
    "CAD and drafting": "CAD",
    "Software exploration": "Software",
    "Development tools": "Development",
}


def card_subtitle(category):
    """The one line under a card's name, short enough not to be cut."""
    return SHORT_CATEGORY.get(category, category)


def cards(catalog, section=None, term=None):
    """One entry per app card, in the order a person should meet them."""
    import zientstore as store

    if term:
        apps = store.search(catalog, term)
        if section:
            apps = [app for app in apps if app.get("section") == section]
    elif section:
        apps = store.in_section(catalog, section)
    else:
        apps = list(catalog["apps"])

    out = []
    for app in apps:
        status = app.get("status", "")
        out.append({
            "id": app["id"],
            "title": app["name"],
            "subtitle": card_subtitle(app.get("category", "")),
            "summary": app.get("summary", ""),
            "status": status,
            # Our own applications carry a plate we drew, under their id. A real
            # program carries the icon its own package installed, which the
            # window resolves through the program's desktop file: a store shows
            # a program's own icon, not our artwork standing in for its logo.
            "icon": app.get("icon") or app["id"],
            # The name a desktop file would carry for this entry, so a real
            # program can be matched to the icon its package installed even when
            # the catalogue id is not the desktop id (vscode is code.desktop,
            # LibreOffice is libreoffice-startcenter.desktop).
            "desktop_name": app.get("desktop_name") or app["name"],
            "desktop_id": app.get("desktop") or "",
            # The badge is upstream's own word for the app, and it is shown as
            # upstream's word, never as ours.
            "badge": app.get("upstream_badge", ""),
            "section": app.get("section", ""),
            "blocked": bool(app.get("blocked")),
            "early": "alpha" in status or "beta" in status,
        })
    return out


# The store's home is not a list of everything: it is a shelf with one thing
# put forward and rows under headings. These are the apps the home page leads
# with, chosen for what a new machine should show first.
FEATURED_IDS = ("designcraft", "soundcraft", "filmcraft")


def featured(catalog):
    """The cards the home page puts forward, in order.

    The first one is never taken from the first section: the hero sits directly
    above that section's row, and an app that appears in both is the same thing
    offered twice on one screen (run 122's frame has LightCraft as the hero and
    again as the first card of Graphics).
    """
    import zientstore as store

    by_id = {app["id"]: app for app in catalog["apps"]}
    sections = store.sections(catalog)
    first = sections[0]["id"] if sections else None
    chosen = []
    for app_id in FEATURED_IDS:
        app = by_id.get(app_id)
        if app is None or app.get("section") == first:
            continue
        chosen.append(app)
        if len(chosen) == 3:
            break
    if not chosen:
        chosen = list(catalog["apps"])[:3]
    wanted = {app["id"] for app in chosen}
    return [card for card in cards(catalog) if card["id"] in wanted]


def home_sections(catalog, section=None, term=None, per_section=4, limit=None, exclude=()):
    """Rows of cards under headings: what a store shows instead of a flat grid.

    With a search term there is one row and it is called Results. With a
    section chosen there is one row and it is that section. With neither, every
    section that has apps gets its row.
    """
    import zientstore as store

    if term:
        found = cards(catalog, section, term)
        return [{"id": "results", "name": _("Results"), "cards": found}] if found else []
    rows = []
    for entry in store.sections(catalog):
        if section and entry["id"] != section:
            continue
        found = [card for card in cards(catalog, entry["id"]) if card["id"] not in set(exclude)]
        found = found[:per_section]
        if found:
            rows.append({"id": entry["id"], "name": entry["title"], "cards": found})
        if limit and len(rows) >= limit:
            break
    return rows


def detail(catalog, app_id, locale=None):
    """The detail page for one app, as headings and lines.

    The three groups are the promise of the store in order: what it is, what it
    will not do yet, and where the claim came from.
    """
    import zientstore as store

    app = next((a for a in catalog["apps"] if a["id"] == app_id), None)
    if app is None:
        return None
    compat = app.get("compat", {})
    blocks = [
        {
            "heading": _("What it is"),
            "lines": [app.get("summary", ""), _("Good for: %s") % compat.get("usable_for", "")],
        },
        {
            "heading": _("What it does not do yet"),
            "lines": list(compat.get("gaps", [])) + list(compat.get("not_tested", [])),
        },
        {
            "heading": _("Where this came from"),
            "lines": [
                _("Version: %s") % store.version_of(app),
                _("Status: %s") % app.get("status", ""),
                _("Source: %s") % (app.get("upstream", {}).get("repo") or app.get("upstream", {}).get("site", "")),
                _("Checked: %s") % _checked_on(app),
            ],
        },
    ]
    blocks.append({"heading": _("How it looks"), "lines": _looks_like(app)})
    if app.get("blocked"):
        blocks.insert(0, {"heading": _("Not installable"), "lines": [app["blocked"]]})
    if not blocks[1]["lines"]:
        blocks[1]["lines"] = [_("Nothing known yet. That is not the same as nothing wrong.")]
    return {
        "id": app["id"],
        "title": app["name"],
        "subtitle": "%s - %s" % (app.get("category", ""), app.get("status", "")),
        "blocks": blocks,
        "installable": not app.get("blocked"),
    }


def _looks_like(app):
    """Whether Zient's own look reaches this app, said plainly.

    An app that draws its whole window itself (a Wine program, a game, a canvas
    app) is not themed by us and will not be. Saying that on the page is the
    promise: the store never implies a look it cannot deliver. Where the
    catalog does not say, this says it does not know rather than guessing.
    """
    chrome = app.get("chrome")
    if chrome == "self-drawn":
        return [_("This app draws its own window. Zient will not change how it looks.")]
    if chrome == "system":
        return [_("This app uses the system look, so it follows Zient's colours.")]
    if chrome == "partial":
        return [_("Zient colours this app's standard controls. Anything the app draws itself stays as the app drew it.")]
    return [_("How much of this app follows Zient's look is not recorded yet.")]


def installed_rows(catalog, installed_ids):
    """The apps from our catalog that are on this machine.

    `installed_ids` is what the system actually reports; nothing here is
    inferred from the catalog, so an app we offer but nobody installed does not
    appear.
    """
    import zientstore as store

    rows = []
    for app in catalog["apps"]:
        if app["id"] in installed_ids:
            rows.append({
                "id": app["id"],
                "title": app["name"],
                "subtitle": app.get("category", ""),
                "version": store.version_of(app),
                "status": app.get("status", ""),
            })
    return rows


def _checked_on(app):
    """When we last looked at this app's own page, from the catalog itself."""
    upstream = app.get("upstream") or {}
    if upstream.get("read"):
        return upstream["read"]
    for entry in app.get("compat", {}).get("verified", []) or []:
        if entry.get("checked"):
            return entry["checked"]
    return _("not recorded")


def toolbar_start(controls_start, controls_width, title_start, gap, header_width):
    """How far the toolbar's first item has to move to clear the window controls.

    GTK lays the header bar's title widget out against the header itself, and on
    some builds that space begins under the window controls, so a title widget
    that expands is drawn beneath the traffic lights: the search field's left
    edge and its first letters end up under the green button. macOS reserves the
    lights' width before the first toolbar item, so this is that reservation.

    Given where the controls begin and how wide they are, where the item already
    starts, the gap the toolbar wants after the lights, and how wide the bar is,
    this is the extra margin that puts the item one gap past them. A build that
    already leaves room needs nothing and gets zero, so the same code is right on
    both. An item that starts before the lights, which is what a bar that lays
    its title out across the whole width does, gets the full width of the lights
    as its margin. Lights on the trailing side of the bar are on the other side
    and reserve nothing.
    """
    if header_width and controls_start + controls_width / 2.0 >= header_width / 2.0:
        return 0
    return max(0, int(round(controls_start + controls_width + gap - title_start)))
