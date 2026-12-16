# A study of macOS: System 1 to Golden Gate, and what we build from it

> **Purpose:** this file is the historical and reference foundation for Zient's
> desktop. The implementation brief (`docs/macos-design-brief.md`) says **what we
> build**; this file says **where each thing came from, why it changed, and what has
> not changed in forty years**.
>
> **Reference version:** macOS **27 Golden Gate**, version **27.2.1** released 9
> November 2026 ([Apple](https://support.apple.com/en-us/109033)), with **27.3** at
> release candidate since 7 December 2026
> ([MacRumors](https://www.macrumors.com/2026/12/07/macos-golden-gate-27-3-rc/)).
> On the Windows side: **Windows 11 26H2** (the 2026 update, 29 September 2026)
> ([Microsoft Learn](https://learn.microsoft.com/en-us/windows/whats-new/whats-new-windows-11-version-26h2)).
>
> **The source rule in this file:** every line carries one of three tags:
> `[S]` a published source (link), `[M]` a published third-party measurement with its
> name, `[J]` our own engineering judgement with the reason. No line is untagged.
> What I could not verify is collected in section 7.

---

## 0. Why we study the history before drawing a window

Because the constants are the product. Every era in this list tried to change the
look, succeeded in some of it and failed in some of it, and then the next era went
back to what worked. A company that carries the final look without this context builds
a window that looks like the 2026 Mac without knowing why it looks like that, and the
first new design decision it takes will break it.

The observation that comes out of the whole table: **Apple changed the material, the
font, the shadow and the corners many times, and never changed the menu bar's
position, the order of the window buttons, or the idea that the file is the window.**
That is section 2.

---

## 1. The eras, one by one

### 1.1 System 1 (1984): the desktop

- **What changed:** a desktop with file and icon metaphors on a two-dimensional
  space, one window per application, one menu bar at the top of the screen, opening
  by double click, and dragging files onto folders. One application in memory at a
  time, apart from desk accessories.
  ([How-To Geek](https://www.howtogeek.com/732546/macintosh-system-1-what-was-apples-mac-os-1.0-like/))
- **Why:** because the competitor was a saved command line. The metaphor (folder,
  sheet, bin) makes the computer readable to someone who never learned to compose
  commands. The same source says 128 KB of memory is the physical reason for one
  application only.
- **What survived:** the desktop itself, the icon, the double click, dragging onto a
  folder, the menu bar at the top.

### 1.2 System 2-5 (1985-1987): a tree filesystem, and the first multitasking

- **What changed:** System 2 (April 1985) added AppleTalk and the LaserWriter printer,
  and System 2.1 came with the Hard Disk 20 and added the **Hierarchical File
  System (HFS)** with a real folder tree. System 5 added **MultiFinder** as an
  extension allowing several programs at once.
  ([Classic Mac OS](https://en.wikipedia.org/wiki/Classic_Mac_OS))
- **Why:** because hard disks made "everything on one disk" possible, and because the
  user started wanting two things at once.
- **What survived:** the tree, and the idea of switching between applications. An
  important note: MultiFinder was **optional** in System 5, and InfoWorld measured it
  halving file copy and print speed against System 6 without MultiFinder
  ([Classic Mac OS](https://en.wikipedia.org/wiki/Classic_Mac_OS)). So multitasking
  entered the system with a declared performance loss, not as a courtesy.

### 1.3 System 6 (1988): colour becomes the system

- **What changed:** Color QuickDraw moved inside the system file itself after being
  a separate INIT and CDEV, and MultiFinder became part of the standard distribution.
  ([Apple, System 6.0 change notes](https://savagetaylor.com/TIL/TIL03034.pdf))
- **Why:** because colour screens became common, and because colour as an external
  extension meant the experience differed from machine to machine.
- **What survived:** the idea that graphics capability is part of the system, not an
  add-on. Every glass material we see today is the heir of that decision.

### 1.4 System 7 (1991): colour in the interface, aliases, and help

- **What changed:** a colour interface, **Aliases** (a shortcut pointing at a file,
  folder or disk), **Balloon Help** (an explanation system like tooltips), virtual
  memory, Force Quit, and network files.
  ([System 7](https://en.wikipedia.org/wiki/System_7),
  [AppleInsider](https://appleinsider.com/articles/21/05/13/system-7-transformed-the-mac-on-may-13-1991))
- **Why:** because files became many and scattered, so the user needed a reference to
  a file rather than a copy of it, and because a system with no built-in explanation
  leaves the user guessing.
- **What survived:** the alias as a concept, help on hover, and the Apple menu at the
  far left. Balloon Help itself died, but its function moved to tooltips and then to
  Spotlight and built-in Help.

### 1.5 Mac OS 8 (1997): Platinum

- **What changed:** the **Platinum** look, grey with three dimensions instead of black
  and white, with the Charcoal font, a new multithreaded Finder, **spring-loaded
  folders** (a folder opens while you hold the drag), and pop-up windows at the bottom
  of the screen.
  ([TidBITS, 21 July 1997](https://tidbits.com/1997/07/21/apple-double-clicks-mac-os-8/))
- **Why:** because the old Finder did one thing at a time, and the user had to wait
  for a copy to finish to open a window. TidBITS describes the result as the Finder
  becoming "snappy".
- **What survived:** the idea that dragging opens folders along the way (still in
  today's Finder), and that the look is managed from an Appearance panel rather than
  from code.

### 1.6 Mac OS 9 (1999): the last classic system

- **What changed:** Sherlock 2 with a brushed metal interface and search channels
  (files and the internet), and non-standard windows that do not collapse or zoom the
  same way.
  ([TidBITS, 25 October 1999](https://tidbits.com/1999/10/25/major-features-in-mac-os-9/))
- **Why:** because search became more important than navigation, and Apple wanted
  search to be a place rather than a dialog box.
- **What survived:** the idea (central search), not the look. Sherlock itself ended,
  and its heir is Spotlight. And a negative lesson: TidBITS described the Sherlock
  window as non-standard with hidden elements, which is exactly what Apple criticised
  two years later in Aqua.

### 1.7 Mac OS X 10.0 Cheetah (2001): Aqua and the Dock

- **What changed:** the full Aqua interface (watery buttons, transparency, shadows),
  the **Dock** as the centre of applications and minimised windows, and one menu bar
  for all applications. In 10.0 the Dock's icons were "endless" in height, and any
  folder on the Dock gave a pop-up menu of its contents.
  ([Ars Technica, the 10.0 review, the interface page](https://archive.arstechnica.com/reviews/01q2/macos-x-final/macos-x-8.html))
- **Why:** because the new system (NeXT-derived) needed a look that said "this is a
  new Mac" and hid a deeper change: protected memory, preemptive multitasking,
  PDF-based drawing with Quartz.
- **What survived:** the Dock, the single active application at the centre, and
  transparency as a functional layer. And a lesson: the first release of any new
  material is exaggerated.

### 1.8 10.2 Jaguar - 10.4 Tiger (2002-2005): graphics become architecture

- **What changed:** **Quartz Extreme** in Jaguar moved window compositing to the GPU
  as textures instead of the CPU ([Apple, the archived Quartz Extreme page](https://web.archive.org/web/20060821003102/http:/www.apple.com/macosx/features/quartzextreme),
  [WWDC 2002](https://nonstrict.eu/wwdcindex/wwdc2002/516/)); then **Expose** in
  Panther (2003) and **Dashboard** and Spotlight in Tiger (2005)
  ([AppleInsider](https://appleinsider.com/articles/07/10/19/road_to_mac_os_x_leopard_dashboard_spotlight_and_the_desktop)).
- **Why:** because Apple tied interface features to graphics capability: Expose is
  all real animation, and Dashboard is built on WebKit. So "beautiful motion" became
  possible because compositing was on the GPU.
- **What survived:** Expose/Mission Control, and the idea that the interface is built
  on the graphics accelerator. Which is exactly why Zient cannot imitate Liquid
  Glass: there is no background compositing path in mutter 50
  (`docs/macos-design-brief.md`, section 9).

### 1.9 10.5 Leopard (2007): glass for the first time

- **What changed:** a three-dimensional Dock with a reflection, a semi-transparent
  menu bar instead of white, **Stacks**, Cover Flow in Finder, Quick Look, Time
  Machine, Spaces.
  ([Apple Newsroom, 11 June 2007](https://www.apple.com/newsroom/2007/06/11Apple-Unveils-Near-Final-Mac-OS-X-Leopard/),
  [Computerworld, photo gallery](https://www.computerworld.com/article/1565209/image-gallery-first-look-at-leopard.html))
- **Why:** because the hardware got stronger, and because Apple wanted the system to
  look more expensive before the iPhone.
- **What survived:** Quick Look (a behaviour, not a look), Time Machine, and the idea
  of a preview without opening an app. The 3D Dock died in Yosemite, and transparency
  stayed as a functional layer only.

### 1.10 10.6 Snow Leopard (2009): zero features

- **What changed:** nothing in the look. Apple announced "no new features" and
  focused on 64-bit, Grand Central Dispatch and cleaning up the code.
  ([Ars Technica, the 10.6 review](https://arstechnica.com/gadgets/2009/08/mac-os-x-10-6/))
- **Why:** because the previous release left technical debt, and because a user
  notices slowness more than they notice a feature.
- **What survived:** this is the era that proves **performance is a design
  decision**. Any Zient release that is "the same features but faster" is a
  legitimate release, not a failed one.

### 1.11 10.7 Lion (2011): the Mac imitates the iPhone

- **What changed:** **natural scrolling** by default, scrollbars hidden until you
  scroll, full-screen apps, Launchpad, Mission Control, and multi-touch trackpad
  gestures. And also the peak of skeuomorphism (leather and paper in iCal and Address
  Book).
  ([Macworld, the Lion review](https://www.macworld.com/article/213243/osx_lion_review.html),
  [The Guardian, 20 July 2011](https://www.theguardian.com/technology/2011/jul/20/mac-osx-lion-review),
  [MacStories](https://www.macstories.net/stories/os-x-lion-interface-tour/))
- **Why:** because most Macs became laptops with trackpads, and Apple decided the
  scroll direction should follow the finger rather than the bar. Macworld calls the
  scrollbar change "the biggest change since 1984".
- **What survived:** natural scrolling, hiding the bar until needed, full-screen, and
  the gestures. And this is the most dangerous era to imitate: half of it survived,
  and half of it (the leather and paper) became the example of what not to do.

### 1.12 10.8 Mountain Lion - 10.9 Mavericks (2012-2013): Notification Center, then the end of the cats

- **What changed:** Mountain Lion brought **Notification Center**, Share Sheets and
  Messages from the iPad ([Apple Newsroom, 16 February 2012](https://www.apple.com/newsroom/2012/02/16Apple-Releases-OS-X-Mountain-Lion-Developer-Preview-with-Over-100-New-Features/)).
  Mavericks added tabs and tags in Finder, and dropped cat names in favour of places
  in California ([Ars Technica, 10 June 2013](https://arstechnica.com/gadgets/2013/06/apple-unveils-os-x-10-9-mavericks/)).
- **Why:** because Apple began moving the iOS interface onto the Mac gradually, and
  because cat names literally ran out (Federighi joked about it on stage).
- **What survived:** a notification centre on the right, tabs in the file manager, and
  tags. Mavericks is the last release with Lucida Grande as the system font
  ([OS X Mavericks](https://en.wikipedia.org/wiki/OS_X_Mavericks)).

### 1.13 10.10 Yosemite (2014): the flattening

- **What changed:** a full move to a flat design, "flat but not flat": transparency
  in sidebars and title bars, less deep dock icons, and part of the skeuomorphism
  gone ([Ars Technica, 2 June 2014](https://arstechnica.com/gadgets/2014/06/the-desktop-flattened-os-x-yosemite-in-pictures/)).
- **Why:** because iOS 7 (2013) redefined Apple's visual language, and the two devices
  had to speak one language.
- **What survived:** transparency as a sign of layering (sidebar and titlebar over
  content), which is the direct ancestor of Liquid Glass. What died: artificial shadow
  and depth, and the gradients.

### 1.14 10.11 El Capitan - 10.14 Mojave (2015-2018): the font, the split, and dark mode

- **What changed:** El Capitan brought the **San Francisco** font as the system font,
  Split View, and a cleaner Mission Control
  ([9to5Mac, 8 June 2015](https://9to5mac.com/2015/06/08/apple-reveals-os-x-10-11-el-capitan-with-refinements-at-wwdc/)).
  Mojave added **Dark Mode** as a full mode with a developer API, and Stacks for
  tidying the desktop
  ([Apple Newsroom, 4 June 2018](https://www.apple.com/newsroom/2018/06/apple-introduces-macos-mojave/)).
- **Why:** because Retina screens made the font the interface, and because users
  started working at night and wanted a system that does not light up the room.
- **What survived:** San Francisco (the font every release after it copies), Split
  View, and dark mode as a mode rather than a filter. Apple's Dark Mode is not the
  inverse of the light one, and that is what we take.

### 1.15 11 Big Sur (2020): the biggest change since Aqua

- **What changed:** rounded window corners, unified dock icons on a squircle, a
  **Control Center** in the menu bar, a new notification centre and widgets, and a
  customisable menu bar. Apple itself called it "the biggest design update in more
  than a decade".
  ([Apple Newsroom, 22 June 2020](https://www.apple.com/newsroom/2020/06/apple-introduces-macos-big-sur-with-a-beautiful-new-design/))
- **Why:** because Apple Silicon was coming, and Apple wanted the Mac to look part of
  one family with the iPhone and iPad.
- **What survived:** Control Center, the rounded corners, and the unified icon
  constraint. And the menu bar became 24pt here and stayed so
  ([bjango, measurements](https://bjango.com/articles/designingmenubarextras/)).

### 1.16 12 Monterey - 15 Sequoia (2021-2024): organisation, not look

- **What changed:** Monterey brought Shortcuts, Universal Control and Focus
  ([Apple Newsroom, 7 June 2021](https://www.apple.com/newsroom/2021/06/macos-monterey-introduces-powerful-features-to-get-more-done/)).
  Ventura rebuilt **System Settings** in the iPad style
  ([Lapcat Software, a detailed critique](https://lapcatsoftware.com/articles/SystemSettings.html)).
  Sonoma added desktop widgets and a video conferencing menu
  ([Apple Newsroom, 5 June 2023](https://www.apple.com/newsroom/2023/06/macos-sonoma-brings-new-capabilities-for-elevating-productivity-and-creativity/)).
  Sequoia added **iPhone Mirroring** and window tiling
  ([Apple Support, what's new in 15](https://support.apple.com/en-nz/120283)).
- **Why:** because the feature became organisational (where settings live, how windows
  are arranged) rather than material. And this is the period in which the Mac started
  to look more like an iPad than itself.
- **What survived:** window tiling with named arrangements, widgets, and iPhone
  Mirroring. System Settings, though, stayed a **negative example**: the same critic
  shows navigation got longer and keyboard navigation got worse. The lesson for us:
  moving settings into a sidebar with no clear keyboard path is a net loss.

### 1.17 26 Tahoe (2025): Liquid Glass

- **What changed:** a new material called **Liquid Glass** that reflects and refracts
  what is around it, a fully transparent menu bar, polished docks, sidebars and
  toolbars, icons that can be tinted with a new clear mode, and more control in
  Control Center.
  ([Apple Newsroom, 9 June 2025](https://www.apple.com/newsroom/2025/06/macos-tahoe-26-makes-the-mac-more-capable-productive-and-intelligent-than-ever/))
- **Why:** because Apple wanted one language across all its systems under the name
  Liquid Glass, and described it as "instantly familiar".
- **What survived:** the material itself (after correction), and the idea that glass
  is a functional layer. What broke: contrast and reading. Eclectic Light's post after
  three months of use names the problems: large corners that clip content, larger
  controls for no benefit, icons that cannot be told apart, and a light mode that is
  "white on white"
  ([Eclectic Light, 28 December 2025](https://eclecticlight.co/2025/12/28/last-year-on-my-mac-look-back-in-disbelief/)).

### 1.18 27 Golden Gate (2026): correcting Liquid Glass

- **What changed:** a global transparency slider, a smaller unified radius, sidebars
  edge to edge with no floating, colour back in the sidebar icons, and traffic-light
  buttons in a glass material. (Section 3 in detail, with its sources.)
- **Why:** because Apple listened to the criticism. MacRumors opens its piece with the
  complaints: contrast, reading, corners, consistency
  ([MacRumors, 9 June 2026](https://www.macrumors.com/2026/06/09/macos-golden-gate-liquid-glass/)).

---

## 2. The constants: what has not changed in forty years

This section matters more than all of section 1. Everything above it is fashion; what
is here is what makes a system "a Mac" even if we change every colour in it.

### 2.1 The menu bar at the top of the screen, one, following the active application

- **Contemporary evidence:** "Only one app at a time is active; the name of the app
  (in bold) and the app menus are shown in the menu bar"
  ([Apple Support, arranging app windows](https://support.apple.com/guide/mac-help/work-with-app-windows-mchlp2469/mac)).
- **Historical evidence:** the bar was 19pt in System 1, then 21pt in the beta, then
  22pt in Yosemite, then 24pt in Big Sur and to this day
  ([bjango, menu bar measurements](https://bjango.com/articles/designingmenubarextras/)).
  So the bar has not moved in forty years, and its height changed four times.
- **Why it matters:** because it gives the user **one place** to look for any command.
  And that is why a menu bar matters more than any toolbar: a toolbar shows what the
  developer wants, and the bar shows **everything** the application can do.
- **Zient's decision:** the bar at the top always, 24pt tall, built from the same
  command source the keyboard shortcuts are built from, or the two drift apart.

### 2.2 The three window buttons: order and behaviour

- **The order:** red, then yellow, then green, at the top left, in every window.
- **The behaviour as Apple documents it:** red closes the window (and may close the
  whole app in some apps), yellow hides it in the Dock, and green opens full screen,
  Split View and arrangements
  ([Apple Support, managing windows](https://support.apple.com/guide/mac-pro/manage-windows-on-your-mac-apd2345fc25d/mac)).
- **An honest exception:** the three-button order is not from 1984; System 1 had one
  close box on the left. But the **position** (top left) has been fixed since the
  first day, and the three-button order has been fixed since 10.0. `[J]` So we treat
  the position as fixed since 1984 and the order as fixed since 2001.
- **What changes without breaking the constant:** the shape (glass, colour, symbol).
  Golden Gate gave them a glass material
  ([9to5Mac](https://9to5mac.com/2026/09/14/macos-27-golden-gate-now-available-here-is-everything-new/))
  and the constant did not move.

### 2.3 Drag and drop everywhere

- **The evidence:** Apple documents dragging as a system skill rather than an app
  feature: "You can drag and drop items to do things like move or copy files and
  folders, add an image to an email, or move text around in a document", and Option
  while dragging copies
  ([Apple Support, drag and drop](https://support.apple.com/guide/mac-help/drag-and-drop-items-mh35852/mac)).
- **Why it matters:** because it means any item in any app can be **input** to any
  other app with no prior integration between them. That is the cheapest way to
  connect programs that do not know each other.
- **Zient's decision:** any item with meaning (a file, an image, text, a colour) has
  to be draggable. And if it is not, that is a defect, not a deferred feature.

### 2.4 One window per document

- **The behavioural evidence:** Apple separates an app that shows "multiple windows"
  from the document: "Some apps, such as Safari or Mail, let you open multiple windows
  or different types of windows at the same time"
  ([Apple Support, windows](https://support.apple.com/guide/mac-help/work-with-app-windows-mchlp2469/mac)).
  So multiplicity is allowed, but the **identity** stays with the document: the
  window's title is the document's name, and closing the window does not close the
  app.
- `[J]` **The formulation we commit to:** the window is the document, and the app is a
  container. Which explains why the red close button does not kill the app in most Mac
  software, and why saving is automatic in the document rather than in the app.
- **The exception:** apps with no document (Settings, Calculator) have one window, and
  that is consistent with the rule rather than against it.

### 2.5 Direct manipulation: the thing itself is what you touch

- **The evidence:** from the first release: open by double-clicking the icon, and move
  files by dragging them onto a folder
  ([How-To Geek, System 1](https://www.howtogeek.com/732546/macintosh-system-1-what-was-apples-mac-os-1.0-like/)),
  and still so in the current documentation (2.3).
- **The practical meaning:** there is no "command layer" between the user and the
  object. You do not type the file's name to select it, and you do not open a dialog
  to change a window's size.
- `[J]` **Zient's decision:** any operation that can be expressed by dragging or
  resizing has to be, and any operation that needs a dialog has to be justified. This
  is the constant we refuse to lose for any new look.

### 2.6 What is not a constant (and should not be imitated as one)

| Thing | Changed | The rule |
|---|---|---|
| Window radius | 10 (Sequoia) -> 26 (Tahoe) -> 16 (Golden Gate) | The number is habit, not a constant |
| Transparency | none -> transparent sidebar (Yosemite) -> full glass (Tahoe) -> glass with a switch (Golden Gate) | The material is habit |
| Dock | flat (10.0) -> three-dimensional (Leopard) -> flat (Yosemite) | The look is habit |
| Font | Chicago -> Charcoal -> Lucida Grande -> Helvetica Neue -> San Francisco | The font is habit |
| Settings | separate panels -> System Preferences -> System Settings in the iPad style | The pattern is habit |

The sources in the table are in section 1 at each era. The conclusion: **the number we
choose today is not identity, it is documented taste.** Which frees us to choose 16
instead of 26 without fear.

---

## 3. Golden Gate specifically: what actually changed in 2026

This section is the direct reference for implementation. Every item here is documented
either at Apple or at an industry observer, with what it means for us written beside
it.

### 3.1 Liquid Glass stays, but "corrected"

Apple describes 27 as "More refined design with enhanced Liquid Glass, ensuring
exceptional readability and greater consistency across apps"
([Apple's macOS 27 page](https://www.apple.com/os/macos/)). So Apple did not retreat
from the material, it implicitly admitted that the first release broke reading and
consistency.

`[J]` **What we take:** the material stays, but with a **rule** rather than taste: glass
is a navigation layer only (dock, sidebar, toolbar), and contrast is measured rather
than estimated. The brief in `docs/macos-design-brief.md` explains why that is the
right design in the first place.

### 3.2 The global transparency slider

- **The fact:** Apple added a full slider under System Settings > Appearance that
  changes the transparency of every Liquid Glass element, from a clear version that
  shows the background to a more opaque tinted version that improves text reading, and
  everything between. And there is no ultra-clear version: the most transparency
  available does not equal the glass Apple showed at WWDC 2025.
  ([MacRumors, 9 June 2026](https://www.macrumors.com/2026/06/09/macos-golden-gate-liquid-glass/))
- **Also:** Apple changed the glass's own opacity, and added a dark edge and stronger
  specular highlights to create depth and separation (same source).
- `[J]` **Zient's decision:** we do not ship glass without a switch. The switch is in
  Settings > Appearance with three named states (Solid / Tinted / Clear) rather than a
  continuous slider, because named states can be tested, and a continuous slider
  cannot have its contrast guaranteed at every point.

### 3.3 The window radius: from 26 to 16, and unified

- **The number:** Tahoe = 26, Golden Gate = 16, Sequoia = 10, and it can be adjusted
  through the `NSConvolutionOverride1` defaults key
  ([bremer-media, measured on the system](https://notes.bremer-media.com/macos/corner-radius-sizes.html)).
- **The consistency:** Golden Gate unified the radius across every window and app
  instead of having it vary with the menu bar's contents; and the inconsistency in
  Tahoe read as a bug, to the point that Apple explained the change in the keynote
  ([9to5Mac, 14 September 2026](https://9to5mac.com/2026/09/14/macos-27-golden-gate-now-available-here-is-everything-new/)).
- `[J]` **Zient's decision:** 16 for the window, and a concentric ladder (12 plate, 10
  card, 8 control, 6 small). The reason is in the brief: 16/12/10/8 is one ladder that
  works at every nesting, and 26 was a number that constrained rectangular content.

### 3.4 The glass traffic lights

- **The fact:** Apple redesigned the traffic-light buttons in the middle of the beta:
  instead of the flat red, yellow and green, they became Liquid Glass material
  ([9to5Mac](https://9to5mac.com/2026/09/14/macos-27-golden-gate-now-available-here-is-everything-new/)).
- **What did not change:** the order and the behaviour (section 2.2).
- `[J]` **Zient's decision:** we take the behaviour and the order, and make our own
  material (a specular edge plus a dark edge) rather than copying Apple's. A glass
  shape for the window buttons is allowed because it sits on the window's border
  rather than over the content.

### 3.5 Faster motion

- **The fact:** Golden Gate "improves Safari and Calendar scrolling, and Mission
  Control and Spaces animation", and it has performance improvements that make the Mac
  feel faster
  ([9to5Mac](https://9to5mac.com/2026/09/14/macos-27-golden-gate-now-available-here-is-everything-new/),
  [MacRumors](https://www.macrumors.com/2026/06/09/macos-golden-gate-liquid-glass/)).
- **"A fade on quit":** unconfirmed. Apple does not document the close animation. What
  I found: a beta 1 walkthrough video with a segment titled "Quitting and Opening
  Animations" ([WilliApple, 8 June 2026](https://www.youtube.com/watch?v=vORDl1m9Orw)),
  so the motion did change, but **the word fade specifically is the user's
  description, not Apple's**. Treat it as `[J]`, not as `[S]`.
- `[J]` **Zient's decision:** close = fade + slide 167ms, open 167ms on an entrance
  curve, and the window never exceeds 200ms. Those are Microsoft's published numbers
  (the brief, section 2), because Apple does not publish motion numbers at all.

### 3.6 The sidebar: no longer "floating"

- **The fact:** "Sidebars are no longer floating and are instead edge-to-edge. It's a
  design that's less distracting and more uniform because there's no unnecessary
  sidebar shadowing that just takes up space", and colour returned to the sidebar icons
  after Tahoe removed it
  ([MacRumors](https://www.macrumors.com/2026/06/09/macos-golden-gate-liquid-glass/)).
- **The technical evidence:** the key `NSSplitViewItemSidebarDefaultsToFloatingAppearance`
  is true in Tahoe and false in Golden Gate
  ([bremer-media](https://notes.bremer-media.com/macos/corner-radius-sizes.html)).
- `[J]` **Zient's decision:** the sidebar is glued to the window's edge
  (edge-to-edge), with no shadow, no inner radius, and coloured icons. That is also
  cheaper for us: the shadow and the float need compositing we do not have.

### 3.7 Other details documented in 27

| Item | The fact | Source |
|---|---|---|
| Edges and lights | A dark edge and stronger highlights for depth and separation | MacRumors |
| HDR | Apple uses HDR for depth in the interface | MacRumors |
| Icons | The squircle stays, but with more glass layers so it reads in every mode | MacRumors |
| Menu bar | Icons for some bar items, to make commands easier to find | MacRumors |
| Active windows | Easier to tell apart thanks to the sidebar, opacity and shadows | MacRumors |
| 27.3 | No visual change at system level: vertical tabs and adaptive Dark Mode in Safari, Siri, Live Activities | [MacRumors](https://www.macrumors.com/2026/12/07/macos-golden-gate-27-3-rc/) |

`[J]` **HDR we do not take:** it needs an HDR screen and display, and the performance
budget in `docs/design-language.md` cannot carry it. Deferred.

---

## 4. Windows: nine behaviours worth having, and their Mac counterpart

Windows is not studied here for the look. What follows are **behaviours**, all with a
source from Microsoft, each with a decision: we take it or not. The rule: we take the
behaviour if it saves daily time, and leave it if it depends on a look we cannot draw.

### 4.1 Snap, snap layouts and snap groups

- **The behaviour:** drag a window to an edge or corner, or `Win+Arrow`, or hover the
  maximise button and a flyout of arrangements appears, and `Win+Z` for the same menu.
  After the first snap, **Snap Assist** offers thumbnails to fill the gap, and **Snap
  groups** remember a group of windows and restore it by hovering the app's icon
  ([Microsoft Support, Snap](https://support.microsoft.com/en-us/windows/experience/snap-your-windows)).
- **On the Mac:** Sequoia gave named arrangements (Fill, Center, Left, Right, four
  corners) and shortcuts on `Fn-Control-arrows`, but there is no "restore the group".
  ([Apple Support, the tiling icons and their shortcuts](https://support.apple.com/guide/mac-help/mac-window-tiling-icons-keyboard-shortcuts-mchl9674d0b0/mac))
- **Do we ship it? Yes, in the Windows shape.** Half the arrangements exist in mutter
  for free, and the real value is **Snap groups**: storing an arrangement per workspace
  and restoring it from one menu. The brief calls it "the cheapest win" (section 11.1).

### 4.2 Taskbar button grouping + jump lists

- **The behaviour:** window buttons are grouped under one icon, and the user chooses
  "Combine taskbar buttons: Never / When full / Always". And every icon has a **jump
  list** on right click: recent files, frequent tasks, and pinning the app
  ([Microsoft Support, customising the taskbar](https://support.microsoft.com/en-us/windows/experience/personalization/customize-the-taskbar-in-windows)).
- **On the Mac:** `[J]` the Dock groups apps by nature (one icon per app), and the
  right-click menu shows the app's windows. There is no full equivalent of a jump list
  (recent files + tasks + pin, in one menu).
- **Do we ship it? Yes, the jump list, not the grouping.** Grouping already exists for
  us because the Dock is icons rather than buttons. The icon's menu becomes: open
  windows, then recent files, then "pin to the Dock".

### 4.3 Explorer's breadcrumb title bar

- **The behaviour:** since Vista the title bar is a clickable path: every segment is a
  folder, and clicking its name takes you there, replacing the old "Up One Level"
  button ([Raymond Chen, the history of Up One Level](https://learn.microsoft.com/en-us/previous-versions/technet-magazine/gg502640(v=msdn.10))).
  And modern Explorer adds an Up arrow and navigation buttons beside the bar
  ([Microsoft Support, File Explorer](https://support.microsoft.com/en-us/windows/experience/fileexplorer/file-explorer-in-windows)).
- **On the Mac:** `[J]` Finder has an optional Path Bar at the bottom of the window and
  Go to Folder, which means the path is separate information from the place you
  navigate in, rather than being that place.
- **Do we ship it? Yes.** The path at the top, clickable, turning into a text field on
  `Ctrl+L`. That is cheaper than a separate Path Bar and closer to what people know.

### 4.4 Alt-Tab and its variants

- **The behaviour:** `Alt+Tab` switches between windows while held, and `Ctrl+Alt+Tab`
  opens a fixed thumbnail list navigated with the arrows
  ([Microsoft Support, Windows keyboard shortcuts](https://support.microsoft.com/en-us/accessibility/windows/keyboard-shortcuts-in-windows)).
- **On the Mac:** `Cmd+Tab` between apps, and `Cmd+backtick` between the windows of the
  same app `[J]` (behaviour documented in every app's menus).
- **Do we ship it? Both.** `Alt+Tab` for windows (not apps) and `Super+backtick` for
  the current app's windows, with a thumbnail preview. The separation between "all
  windows" and "this app's windows" is the most important thing in both models, and we
  do not lose it.

### 4.5 Win+X (the Quick Link menu)

- **The behaviour:** `Win+X` opens the quick links menu, the same as right-clicking the
  Start button: Disk Management, Device Manager, Terminal, shut down / restart
  ([Microsoft Support, Windows keyboard shortcuts](https://support.microsoft.com/en-us/accessibility/windows/keyboard-shortcuts-in-windows)).
- **On the Mac:** `[J]` no direct equivalent; the closest thing is the Apple menu at
  the far left.
- **Do we ship it? Yes, as a system menu.** One place for every system tool (Settings,
  the hidden terminal, power management). The benefit is that these tools need no icon
  in the Dock, so an ordinary user does not see what is not theirs.

### 4.6 Search from the Start key

- **The behaviour:** `Win+S` or the search box on the taskbar, and the user types what
  they want and finds files, apps and settings. The December 2026 update rebuilt search
  on WinUI 3 instead of WebView2, making it faster and lighter, and it can change
  settings and change window arrangement
  ([Microsoft Support, Windows Search](https://support.microsoft.com/en-us/windows/experience/do-more-with-windows-search))
- **On the Mac:** `Cmd+Space` opens Spotlight, and Golden Gate rebuilt the index so
  content is added instantly
  ([The Verge](https://www.theverge.com/tech/943695/apple-wwdc-2026-macos-27-macbook-mac-announcement-features)).
- **Do we ship it? Yes, and it is the most important item in this whole section.** One
  key (Super), first results under 100ms, apps before files, and no web results unless
  asked for. It needs a real index, and that is the biggest piece of engineering in the
  list.

### 4.7 Per-app volume (Volume mixer)

- **The behaviour:** an independent volume level for every app, from Settings > System
  > Sound > Volume mixer, with quick access through `Win+Ctrl+V`, which opens the
  output page in Quick Settings including the volume mixer
  ([Microsoft Support, Windows keyboard shortcuts](https://support.microsoft.com/en-us/accessibility/windows/keyboard-shortcuts-in-windows)).
- **On the Mac:** `[J]` there is no system mixer for all apps; per-app control sits
  with the app itself, and otherwise Audio MIDI Setup.
- **Do we ship it? Yes, without hesitation.** This is a feature everyone coming from
  Windows misses, and its cost in PipeWire is low because every stream is already
  identified. The hard part is the interface, not the audio.

### 4.8 System Restore points

- **The behaviour:** System Protection creates **restore points**: snapshots of system
  files, installed apps, the Registry and settings, returning the machine to an earlier
  stable state without touching personal files
  ([Microsoft Support, System Protection](https://support.microsoft.com/en-us/windows/experience/backup-recovery/system-protection)).
- **On the Mac:** `[J]` Time Machine for backup, and local APFS snapshots to bring back
  a version of a file; there is no "take the whole system back three days".
- **Do we ship it? Yes, but honestly.** On Ubuntu that means snapper or Timeshift on
  btrfs with a snapshot before every update. That is tied to
  `docs/crash-recovery.md`, and it does not ship without a real restore test: a restore
  point that has not been tried is not a restore point.

### 4.9 Search inside Settings

- **The behaviour:** Settings has a search bar that finds a setting by word, and on
  Copilot+ machines it searches by describing a problem ("my mouse pointer is too
  small") ([Microsoft Support, exploring Windows Settings](https://support.microsoft.com/en-us/windows/experience/exploring-windows-settings)).
- **On the Mac:** `[J]` System Settings has a search field, and Ventura made navigation
  harder overall (Lapcat's critique in section 1.16).
- **Do we ship it? Yes, minimally:** word search over every settings row, with the path
  visible ("Network -> Wi-Fi"), and no AI in the first release. What matters is that it
  finds, not that it explains.

---

## 5. The numeric specification

Every number here carries a tag. The tags: `[S]` a published source, `[M]` a
third-party measurement, `[J]` our judgement with the reason. The numbers are
consistent with `docs/macos-design-brief.md` (section 8) because they are taken from
it; any difference from `docs/design-language.md` is noted in 5.8.

### 5.1 Radii

| Element | Value | Tag | Reason |
|---|---|---|---|
| Window | 16 | `[M]` | Golden Gate; Tahoe was 26 and Sequoia 10 ([bremer](https://notes.bremer-media.com/macos/corner-radius-sizes.html)) |
| Maximised/split window | 0 | `[S]` | Microsoft: no rounding on snap or maximise ([Geometry](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry)) |
| Plate | 12 | `[J]` | Concentric: 16 minus 4 of inset |
| Card | 10 | `[J]` | One step inside the plate, so the nesting stays visible |
| Control | 8 | `[J]` | 4 on Windows is sharp next to a 16 window; 8 keeps the capsule feel |
| Small control | 6 | `[J]` | The same optical step at 24 height |
| Overlay (menu/popup) | 12 | `[J]` | Matches the plate that created it |
| Pill (chips, dock) | 999 | `[J]` | A full capsule |

### 5.2 Shadow per elevation

Microsoft publishes **values** for elevation (1, 2, 8, 16, 32, 128) and a 1px stroke
limit, not pixel offsets
([Layering](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/layering)).
The following offsets are our conversion from the ladder to CSS, all `[J]`:

| Elevation | Use | Value |
|---|---|---|
| e1 | An inner layer | `0 1px 2px rgba(0,0,0,0.06)` |
| e2 | A control | `0 1px 2px rgba(0,0,0,0.08), 0 1px 1px rgba(0,0,0,0.04)` |
| e8 | A card | `0 2px 6px rgba(0,0,0,0.08), 0 1px 2px rgba(0,0,0,0.06)` |
| e16 | A tooltip | `0 4px 12px rgba(0,0,0,0.12), 0 1px 3px rgba(0,0,0,0.08)` |
| e32 | A menu/popup | `0 8px 24px rgba(0,0,0,0.16), 0 2px 6px rgba(0,0,0,0.08)` |
| e128 | A window | `0 24px 64px rgba(0,0,0,0.28), 0 8px 20px rgba(0,0,0,0.12)` |

Two more rules: every elevation has a **1px border** above the shadow `[S]`, and a
pressed element drops from e2 to e1 rather than shrinking `[S]`. As for the shadow
tinted with the content's colour in `docs/design-language.md`, that is Zient's choice,
neither Apple's nor Microsoft's `[J]`.

### 5.3 The menu bar

| Item | Value | Tag |
|---|---|---|
| Height on an ordinary screen | 24pt | `[M]` ([bjango](https://bjango.com/articles/designingmenubarextras/)) |
| On a MacBook Pro with a camera housing | 37pt (and it changes with display scaling: 27/29/34/37/43) | `[M]` (same source) |
| Working space for a bar item | 22pt maximum | `[M]` (same source) |
| Bar icon size | 16x16pt | `[M]` (same source) |
| Our height | 24px @1x | `[J]`, we take 24 because it is Apple's current number, and we do not take the notch logic |

### 5.4 The dock: size and magnification

Apple does not publish the dock icon size or the magnification curve; it only
documents that there is a Size slider and a Magnification slider
([Apple Support, dock settings](https://support.apple.com/guide/mac-help/change-desktop-dock-settings-mchlp1119/mac)).
So everything in this table is `[J]`:

| Item | Value | Reason |
|---|---|---|
| Base icon size | 48px | Readable at 1080p and does not steal screen height; 64 is big on a laptop |
| Maximum magnification | 1.4x (67px) | 1.25 looks faint, and 1.6 jumps the neighbours |
| Influence range | 3 icons on each side | Beyond the third the difference is not visible |
| Curve | cosine falloff on distance in icons: `s = 0.5*(1+cos(pi*d/3))` | Its derivative is zero at the boundary, so there is no "edge" in the magnification |
| Time | 180ms on an imitated spring curve | Longer = slow, shorter = jitter |
| On launch | one 200ms bounce | A signal that the app is opening, not a permanent animation |
| The pointer | stays on the icon, and the magnification spreads around it | Otherwise the icon runs away from under the pointer |

### 5.5 Motion: durations and curves

The only published numbers in this area are Microsoft's
([Timing and easing](https://learn.microsoft.com/en-us/windows/apps/design/motion/timing-and-easing)):

| Token | Value | Tag |
|---|---|---|
| instant | 83ms, for opacity only | `[S]` |
| fast | 167ms | `[S]` |
| base | 250ms | `[S]` |
| slow | 333ms | `[S]` |
| entrance | `cubic-bezier(0,0,0,1)` | `[S]` |
| exit | `cubic-bezier(1,0,1,1)` + always a fade | `[S]` |
| movement between two points | `cubic-bezier(0.55,0.55,0,1)` | `[S]` |

And the rule that governs the whole table: **exit always comes with a fade**, and there
is no exit by slide alone `[S]`.

### 5.6 The motion table per interaction

| Interaction | Duration/spring | Tag |
|---|---|---|
| Hover on an item | 83ms fill | `[S]` |
| Press | drop from e2 to e1, no scale | `[S]` |
| Switch | moves on press rather than on release, 167ms | `[S]` |
| Opening a menu | 167ms entrance, originating at the item's edge | `[S]` |
| Closing a menu | 167ms + fade | `[S]` |
| Opening a window | 200ms, scale from 0.96 + fade | `[M]` (a measured button press at Apple is about 200ms to exit) |
| Closing a window | 167ms + fade | `[J]` |
| Minimising to the dock | 250ms on a curved path | `[J]` |
| Switching workspace | 250ms, interruptible | `[S]` (base) |
| A sheet coming down | spring: response 0.4, damping 0.8 | `[J]` |
| Dock magnification | spring: response 0.35, damping 0.72 | `[J]` |
| Tooltip | 83ms appearing after a 500ms hover | `[J]` |

**Zient's rule:** no `linear` except for opacity, no motion longer than 333ms, and
every motion is interruptible by the user's touch.

### 5.7 Spacing and type

| Item | Value | Tag |
|---|---|---|
| Unit | 4 | `[J]` |
| Scale | 4 / 8 / 12 / 16 / 24 / 32 / 48 | `[S]` for 8/12/16, `[J]` for the rest ([Content basics](https://learn.microsoft.com/en-us/windows/apps/design/basics/content-basics)) |
| Between a control and its label | 12 | `[S]` |
| Between two buttons | 8 | `[S]` |
| From a surface edge to text | 16 | `[S]` |
| Between sections | 24 | `[J]` |
| Control heights | 24 / 32 / 40 / 44 | `[M]` for 24 and 32 (measured from WinUI templates), `[S]` for 40 and 44 |
| Smallest click target | 40px | `[S]` |
| Type scale | 11 / 13 / 15 / 17 / 20 / 24 / 32 | `[S]` at 13, 15 and 17 (Apple's scale), `[J]` for the rest ([HIG Typography](https://developer.apple.com/design/human-interface-guidelines/typography)) |
| Weights | 400 and 600 only | `[S]` (Windows excludes bold and italic) |
| Smallest size | 11 | `[J]`, between Apple's 10 and Windows' 12 |
| The font | Inter, then IBM Plex Sans Arabic explicitly | `[J]`, Inter has no Arabic, and dropping to a third font is a visible defect |

### 5.8 A conflict that has to be closed before implementation

`docs/design-language.md` says "radii 12px for windows". This file and the brief say
**16**, because Golden Gate itself is 16. The two cannot both be right:

- 16 is Apple's current number `[M]`, and it is the basis the 12/10/8 ladder was built
  on.
- 12 was an earlier choice in the repo before the reference was updated to Golden Gate.

`[J]` **Recommendation:** 16 is the right one, and `design-language.md` is updated to
it. I did not edit that file because it is outside this task's scope (no code, no
change to standing decisions), but it is a real conflict and it has to be closed before
any CSS is built on it.

---

## 6. What cannot be shipped, and the substitute for each

This is a line we do not cross, not a preference. The brief says the same thing in
`docs/design-language.md` section 9; here is the full list with the substitute.

| Asset | Why it cannot ship | Our substitute |
|---|---|---|
| The **SF Pro / San Francisco** font | Apple's licence restricts the font to designing interfaces that run on iOS, macOS or tvOS ([Apple's fonts page](https://developer.apple.com/fonts/)) `[S]` | Inter for Latin and IBM Plex Sans Arabic for Arabic, at weights 400 and 600 only |
| **SF Symbols** and the system icon set | The same platform restriction; the library is licensed for Apple apps | A free icon set (Lucide, or GNOME's Symbolic) drawn on a 16pt grid, redrawing what we need |
| **Apple's application icons** | Registered marks and artwork | Zient's own icons, on the same squircle geometry and in our material |
| **Apple's wallpapers** (Tahoe/Golden Gate) | Images protected by copyright | Wallpapers generated by us (abstract gradients), which are also better for contrast testing because we know their colours |
| **The traffic-light shapes** as they are | The shape itself is Apple's work, not the behaviour | Circles of our own diameters and edges; the order and behaviour from section 2.2 |
| **The startup chime** | A recorded sound and a mark | One Zient chime, composed by us |
| **The Liquid Glass material itself** | It is not a file that can be copied; it is a shader inside Apple's system | We do not try to imitate the refraction. The honest substitute: a tinted fill + a 1px border + a specular edge, that is Mica-plus-rim (the brief, section 9) |
| **Numbers measured on iOS** | Not assets, but a measurement on another platform | We take them as a starting point `[M]`, then calibrate on our own backgrounds with a contrast measurement |

**One important legal note:** there is no Apple file, font, icon or image in this file
or in the brief. Everything carried over is a **measurement**, a **behaviour** or a
**published number**, and those are things to study rather than copy.

---

## 7. What I did not verify

Written plainly so it is not read later as though it were documented:

1. **"A fade on quit" in Golden Gate.** Apple does not document the close animation.
   What is confirmed is that the motion changed (a segment in a beta 1 video titled
   Quitting and Opening Animations, and 9to5Mac mentions improved Mission Control and
   Spaces animation), but the description "fade" is the user's, and it is written in
   section 3.5 as a judgement rather than a source.
2. **Apple's dock icon size and magnification curve.** Not published. All the numbers
   in 5.4 are our judgements.
3. **macOS motion durations.** Apple does not publish them, and the measurement
   available (about 170ms press, about 200ms exit) comes from a measurement model on
   iOS 27 rather than macOS. The numbers in 5.5 and 5.6 are built on Microsoft's
   published numbers, and that is stated in every row.
4. **The material of the traffic-light buttons in Golden Gate.** The only source I
   found is 9to5Mac (the description "Liquid Glass"), and there is no HIG page or Apple
   support page describing the material.
5. **Windows' default control heights.** Microsoft publishes touch targets (40x40) and
   two densities, and does not publish a height table; 24 and 32 are measured from WinUI
   templates.
6. **The Verge's WWDC 2026 piece.** The page returned no text on fetch (it depends on
   JavaScript), so I cited it only where the brief already in the repo points at it.
   Everything in section 3 rests on MacRumors, 9to5Mac, Apple's page and bremer-media.
7. **System Restore's behaviour on Ubuntu.** The shipping decision in 4.8 depends on
   snapper or Timeshift, and I have not tested either in this repo, and there is no
   tried restore yet.
