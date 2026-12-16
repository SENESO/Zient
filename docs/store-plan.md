# Store plan

The store is not a grid of cards next to each other. It is the place where anything
the system does not carry is found and installed without anyone knowing its name.
This plan was written before any code, and the order is at the end.

## The three promises

1. **Complete:** anything the base image does not carry has an install route from
   here in one click. If there is no supported route, the app says next to it that it
   is unavailable and why, and is not shown as if it works.
2. **Smooth:** search, details, install and update with no dead end and no
   unexplained waiting. A visible install queue with real progress, cancel, and
   retry.
3. **Organised:** clear sections, real screenshots, ratings, and sizes. The page
   reads as one product, not as scattered cards.

## The screens, and what each one has to show

| Screen | What it shows | Empty state | On error |
|---|---|---|---|
| **Home** | Large sections with images, recent updates, and "installed" on top | "The store cannot find the catalog" + a retry button | A written reason and a try-again button |
| **Sections** | The section list with the app count in each | An empty section is not shown at all | - |
| **Section** | The apps in the section, ordered by most used, each card with its name, size and state | "No apps here yet" | - |
| **Search** | Instant results as you type, in Arabic and English, with letter normalisation | "No results for ..." + the nearest section | - |
| **App details** | Name, description, real screenshots, size, version, licence, rating and voter count, the route (apt/flatpak/AppImage), the compatibility state and its gaps, and one button: install or remove | A blocked app: the full reason and no button | Install failure: the reason + retry |
| **Queue** | Every install or update, with real progress, cancel, retry, and the remaining time when known | "Nothing running" | A failed operation stays in the queue with its reason |
| **Updates** | What has a newer version, the update size, and an "update all" button | "Everything is up to date" | - |
| **Installed** | Everything installed from the store, with its size, and a remove button | "Nothing yet" | - |

## The data model that has to grow

The current one has: `id`, `name`, `category`, `summary`, `version`, `released`,
`status`, `upstream`, `compat`, `install`, `origin`. What is missing:

| Field | Why | From where |
|---|---|---|
| `section` | One of eight fixed sections instead of 26 free-text descriptions | We define it |
| `size` | The size before install, and people decide with it | From the manifest or the repo |
| `screenshots` | Real images on the detail page | From the project page or AppStream |
| `rating` and `rating_count` | A real rating, and no faked one | Needs a real source, otherwise the field is absent |
| `installed_size` | The size after install | From dpkg/flatpak |
| `update` | The available version when higher than the installed one | From the source |
| `keywords` | Search finds "photo editor" and "image editor" | We write them |

**The ratings rule:** no rating of ours. With no real source, the field is absent and
the page says "no ratings yet". An invented rating is worse than none.

## The eight sections

Graphics, sound and video, office, internet, programming, games, utilities,
education. The 26 free-text descriptions in the catalog now turn into a section plus
search keywords.

## The queue

**Implemented in `mkosi.extra/usr/lib/zient/store/zientqueue.py`, and exercised in
`tests/test_store_queue.py` (19 tests).**

- A state file at `/var/lib/zient/store/queue.json`, one operation per line.
- The worker writes progress from apt's or flatpak's output, not from a timer.
- Cancel stops the operation and leaves the system in a consistent state (if dpkg
  has started, the cancel waits for the current step to finish).
- Retry makes a new line, and the original stays in the queue with its failure.
- The queue carries on after a restart.

The file is written whole and swapped with `os.replace`, so a reader sees the old
copy or the new one and never half a file. A corrupt file does not take the store
down: it is read as an empty queue. The percentage comes from the tool's own number
(`45%`), never goes backwards when another tool reports zero, and is clamped between
0 and 1. A cancel is immediate when the operation is still waiting, and when it is
running it records a request and stops after the current step, because dpkg in the
middle of writing is not killed without breaking the machine. Retry adds a new line,
and the failed one stays in the queue with its reason.

**What is still missing:** the interface that reads the queue and runs it - that is
the screens step.

## Section state after the first step

| Section | Apps | State |
|---|---|---|
| Graphics | 11 | Acceptable |
| Utilities | 11 | Acceptable |
| Sound and video | 6 | Acceptable |
| Office | 6 | Acceptable |
| Games | 1 | **Short** |
| Internet | 1 | **Short** |
| Programming | 0 | **Empty** |
| Education | 0 | **Empty** |

Programming and education are completely empty, and internet and games have one app
each. The first promise says anything the system does not carry is found here, so
those four are outstanding work, not a note. The order: programming (a code editor,
git, a terminal, containers), then internet (a browser, mail, chat), then education,
then games.

## The order, one commit per step

1. `store: the taxonomy` - the eight sections, converting the catalog, and keywords.
2. `store: the data the detail page needs` - size, screenshots and the rating (or
   its absence).
3. `store: search that finds it without the name` - search in Arabic and English.
4. `store: the install queue` - the queue, progress, cancel and retry.
5. `store: the screens` - the interface over this model.

**What is done:** `storewindow.py` (a GTK4 window: the eight sections, a card per
app, search in Arabic and English, a detail page that says what the app does not do,
and an install button that runs `zient-store install` itself) and `storeview.py`
(all the text that is displayed, without GTK, so it is tested on a machine with no
screen). And `io.zient.Store.desktop` so the app shows in the overview.

It was really photographed on GTK 4.6.9 under Xvfb, and this is the evidence in the
repo: `docs/store-window-light.png` and `docs/store-window-dark.png` (the window
over a real background, a transparent surface with rounded edges and cards inside
the material), `docs/store-window-detail-dark.png`, and
`docs/store-window-grid-before.png` / `docs/store-window-grid.png` (before and after
changing the selected-row rule and the cards).

The background in those images is drawn by another window inside the same program
(`ZIENT_BACKDROP`), not by the compositor: the real blur behind the window comes
from the shell extension, and the window itself only does the transparency.

What is still missing: no real install has run from the window, so the install
button is confirmed to call `zient-store install`, but not that it really installs.
6. `store: updates and installed` - the updates and what is installed.
7. `store: the completeness check` - a check that fails if a section has fewer than
   the floor, or an app has no install route, or a blocked app has no reason.

## The check: `tools/store-audit.py`

The check is deliberately not inside `tests/run.sh`: a short section is a result to
fix, not a reason to stop every other test. What is inside the tests is that every
rule fires when it should.

The rules: a section with fewer than 8 apps (failure), an app with no install route
and no reason (failure), a blocked app with no clear reason (failure), a section
that is not one of the eight (failure), a rating with no voter count (failure), a
duplicate id (failure), an app with no size and no reason for the missing size
(warning).

**And the source rule, which is the most important of them:** every app has to say
where its facts come from - the upstream page, the route identifier (package name or
`app_id` or AppImage link), and the date the facts were read (`compat.verified[].
checked` or `upstream.read`). An app without those three fails, so a section never
gets padded with plausible names nobody confirmed. And the report prints each
section's sources beside it, so a short section shows up short rather than propped up
with filler.

**Apps that were tried and rejected** are written into `docs/store-rejected.md` with
the reason, so the next person does not repeat the same search.

Today's result, from the check itself:

```
89 apps across 8 sections
  graphics       12   (artcraft 7, flathub 4, ubuntu 1)
  media           8   (artcraft 4, flathub 2, ubuntu 2)
  office          8   (artcraft 5, flathub 1, ubuntu 2)
  internet        9   (flathub 5, ubuntu 4)
  development    23   (flathub 5, ubuntu 18)
  games           8   (flathub 5, ubuntu 3)
  utilities      13   (artcraft 1, flathub 1, ubuntu 11)
  education       8   (flathub 7, ubuntu 1)

0 failures, 0 warnings
```

Which means all eight sections are above the floor, and what is left in the store is
the screens only.


## What the screen needs from the queue, field by field

The screen is a thin drawing over something already tried. This table is the
contract between them, so if a field changes the screen changes with it, and if the
screen needs a field that does not exist then that is a change in the queue first,
not arithmetic inside the screen.

| Field | From the queue | What the screen does with it |
| --- | --- | --- |
| `id` | `entries[].id` | The key for the cancel and retry buttons, and for the row |
| `name` | `entries[].name` | The row's title |
| `route` | `entries[].route` | The small word under the name (`flatpak` / `apt`) |
| `state` | `waiting` / `running` / `done` / `failed` / `cancelled` | The row's shape, and which button shows |
| `progress` | 0 to 1 | The bar's width. The screen does not compute progress and does not count time |
| `message` | text from the tool or from the queue | The line under the bar |
| `error` | the failure reason | The failure text, and it stays visible after the operation stops |
| `cancel_requested` | true/false | If true and the operation is running: the row says "stopping" and the cancel button is disabled |
| `summary()` | the count of each state | The header counters |
| `pending()` and `running()` | the lists | The icon badge and the header counter |
| `next()` | the first one waiting | The worker asks this one question. The screen does not choose what runs |
| `retry(id)` | a new line | The retry button. The old line stays where it is |

**Forbidden to the screen:** computing a percentage, ordering the queue, removing a
failed operation, or saying "done" before the state is `done`.

## What we will not do

- Ratings with no source.
- Images with no right to use them.
- "Available" for an app whose route is not supported on 26.04, such as Waydroid.
