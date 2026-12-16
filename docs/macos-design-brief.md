# Zient: implementable design brief from macOS 27 Golden Gate and Windows 11

> **Reference version (updated 13 December 2026):** this file was titled "macOS
> Tahoe 26" in the original attachment, and section 0 corrects itself from the start
> and says macOS is now **27 Golden Gate**. The title is fixed here, and the content
> is unchanged.
>
> **The current version of macOS:** 27 Golden Gate **27.2.1**, released 9 November
> 2026 ([Apple](https://support.apple.com/en-us/109033)), with **27.3** at release
> candidate since 7 December 2026
> ([MacRumors](https://www.macrumors.com/2026/12/07/macos-golden-gate-27-3-rc/)).
>
> **The one visual difference between Tahoe and Golden Gate that we carry, in one
> line:** Golden Gate keeps Liquid Glass and corrects it: one global transparency
> slider for the glass, the window radius back from 26 to 16, and colour back in the
> sidebar icons ([The Verge](https://www.theverge.com/tech/943695/apple-wwdc-2026-macos-27-macbook-mac-announcement-features),
> and [bremer-media's measurements](https://notes.bremer-media.com/macos/corner-radius-sizes.html));
> and 27.3 itself brought nothing visual at system level: vertical tabs and adaptive
> Dark Mode in Safari, a more capable Siri, and Live Activities on the desktop
> ([MacRumors](https://www.macrumors.com/2026/12/07/macos-golden-gate-27-3-rc/)).

Compiled 13 December 2026. Every claim about a vendor carries its URL. Where the vendor publishes no number, I say so and give the measured value with the source of the measurement. Nothing invented is presented as a vendor spec.

Provenance tags used throughout:

- **[V]** vendor documentation or support page, linked.
- **[M]** measured by a third party or by me, source named, with the caveat that comes with it.
- **[J]** my judgement. The reason is stated. These are the values you may overrule.

## 0. Currency: what "latest" means today

You named Tahoe 26 and Windows 11. Both have moved since.

- macOS is now **27 Golden Gate**, announced 8 June 2026, shipping since September. It keeps Liquid Glass but changes it: a global opacity slider for the glass, a tighter window corner radius, and colour returning to sidebar icons ([The Verge](https://www.theverge.com/tech/943695/apple-wwdc-2026-macos-27-macbook-mac-announcement-features)). Apple's own HIG has been updated for it (the Sidebars page changelog shows a 8 June 2026 revision, [HIG Sidebars](https://developer.apple.com/design/human-interface-guidelines/sidebars)). So "Tahoe" is now the *first* Liquid Glass release, and the corrections Apple made after it are the more useful reference.
- Windows 11's current release is **26H2** (the 2026 Update, 29 September 2026), with a December 2026 cumulative update (KB5135566) that rebuilt Search on WinUI 3 ([Microsoft Learn](https://learn.microsoft.com/en-us/windows/whats-new/whats-new-windows-11-version-26h2), [Ars Technica, 9 Dec 2026](https://arstechnica.com/gadgets/2026/12/microsoft-finally-addresses-years-of-complaints-about-windows-search/)). The Fluent material and geometry docs are unchanged since Windows 11 shipped, so Windows' design language is stable where Apple's is still moving.

Practical consequence for Zient: copy Golden Gate's corrections, not Tahoe's excesses.

---

## 1. Materials

### 1.1 Apple: Liquid Glass plus four standard materials

Apple splits materials in two, and the split is the whole design ([HIG Materials](https://developer.apple.com/design/human-interface-guidelines/materials)):

- **Liquid Glass** is a *functional* layer for controls and navigation that floats above content. It is explicitly forbidden in the content layer. The one exception is a transient interactive control, a slider or toggle, which takes on a glass appearance only while being manipulated.
- **Standard materials** (ultraThin, thin, regular, thick) create differentiation *inside* the content layer: app backgrounds, sidebars, grouped tables.

Liquid Glass has two variants. **Regular** blurs the backdrop and adjusts its luminosity to keep text legible; most system components use it, and Apple says to use it whenever background content could hurt legibility or the component carries a lot of text (alerts, sidebars, popovers). **Clear** is highly translucent, for components floating over media, and the only numeric spec Apple publishes for the entire material system is here: if the content behind clear glass is bright, add a **dimming layer at 35% opacity** ([HIG Materials](https://developer.apple.com/design/human-interface-guidelines/materials)).

macOS additionally exposes the older AppKit materials and two blending modes, *behind window* and *within window*, plus vibrancy styles for labels and fills ([HIG Materials, macOS section](https://developer.apple.com/design/human-interface-guidelines/materials)).

That is the entire published numeric surface for Apple's materials: 35%, and the type sizes in section 3. There is no published blur radius, tint, border, or shadow value.

### 1.2 Apple: the numbers, measured

The only rigorous public measurement of the material I found is a fitted optical model built from capture stills of iOS 27 on an iPhone 13 at 3x, published as a working document by a reimplementation project ([measured-model.md](https://github.com/shayann07/liquidglass/blob/main/docs/research/measured-model.md)). It is iOS, not macOS, so treat the *structure* as Apple's and the *exact* numbers as one platform's calibration.

What it establishes, and what matters for Zient:

| Property | Measured value | How it was obtained |
| --- | --- | --- |
| Tint opacity, light | 0.435 at tint slider 0, **0.565 at default 50**, 0.733 at 100 | flat black and flat white samples under the same pill |
| Tint opacity, dark | 0.416 at 0, **0.451 at 50**, 0.737 at 100 | same |
| Tint colour | light: neutral ≈241 grey; dark: pure black plus a **+35 level lift** | solving the two unknowns from black and white samples |
| Blur | two kernels: fine detail at sigma 1-2.5 px, plus a wide "local mean" at sigma ≈26 px | edge-spread fits on striped test targets |
| Detail share | `w = 0.78 × (1 - t/100)`, i.e. glass gets smoother as tint rises | stripe contrast at 16 px period |
| Rim highlight | 1 px bead one pixel inside the edge at **+60 levels** over the backdrop, then +40, +22, +10, +6, +3 over the next five pixels; outermost pixel is a **dark contour** ~30 levels under | pixel scans across the top edge |
| Bevel width | **W ≈ 0.6 × corner radius** | solved across icons, folders, dock, sheets |
| Refraction | backdrop sampled 10-20 px inward within 16 px of the edge; straight runs show almost none | stripe displacement mapping |
| Shell glass blur | dock sigma 2.5-3.8 px; system context menu 28-29 px; Spotlight 62-80 px | same edge fits |

Two structural findings are worth more than the numbers. First, Apple's glass is **not one blur**: it is a wide blur for tone plus a high-frequency term for detail, mixed by the tint slider. That is why it reads as glass rather than as frosted plastic. Second, the **rim is a bead plus a dark contour**, not a uniform 1 px border. Almost every Linux imitation gets this wrong and looks flat because of it.

### 1.3 Microsoft: Mica, Mica Alt, Acrylic, Smoke

Windows has four materials with hard rules about where each may appear ([Materials in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/materials), [Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica), [Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic)):

- **Mica** is *opaque*. It samples the desktop wallpaper **once** and tints the window backdrop with it. It is for long-lived windows (apps, Settings) and it carries window focus state: active windows are tinted, inactive ones fall back to a neutral solid. This is a material you cannot see through, and that is deliberate, for performance.
- **Mica Alt** is the same with stronger wallpaper tint, for windows where the title bar must separate from commanding areas, typically a tabbed title bar.
- **Acrylic** is transparent, and splits in two: *background acrylic* (shows the desktop and windows behind, for transient surfaces: context menus, flyouts, light-dismiss popups) and *in-app acrylic* (blurs content inside the app, for supporting UI such as a navigation pane overlapping content). The recipe is documented as: backdrop, blur, **exclusion blend** to protect contrast, colour tint, noise.
- **Smoke** is translucent black, not mode aware, for blocking interaction under a modal.

The app structure is a two-layer system: base layer (Mica or Mica Alt) plus a content layer painted with `LayerFillColorDefaultBrush`, a low-opacity solid that picks up the material beneath. Mica Alt adds a third, commanding layer for menu bars and navigation ([Mica, app layering](https://learn.microsoft.com/en-us/windows/apps/design/style/mica)).

Fallbacks are specified, not optional: Mica collapses to `SolidBackgroundFillColorBase` when transparency is off, in Battery Saver, on low-end hardware, on a deactivated window, and below build 22000; Acrylic collapses to a solid the same way ([Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica), [Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic)).

Microsoft publishes **no** blur radius, tint opacity or noise value for its own system materials. The `TintOpacity="0.8"` and `TintLuminosityOpacity="0.5"` in the docs are sample values for a *custom* brush, not the system defaults ([In-app acrylic](https://learn.microsoft.com/en-us/windows/apps/develop/ui/in-app-acrylic)). Anyone who quotes them as Windows' spec is guessing.

### 1.4 The materials verdict

| | Apple | Microsoft |
| --- | --- | --- |
| Number of treatments | 2 glass variants + 4 standard materials + vibrancy | 4 (Mica, Mica Alt, Acrylic, Smoke) |
| Where glass is allowed | only the functional layer | only transient surfaces (Acrylic) or the window backdrop (Mica) |
| Backdrop sampled | continuously, per frame, per element | once, for Mica; live only for Acrylic |
| Focus state in the material | no | yes, Mica is a focus indicator |
| Cost control | GPU-heavy, no published fallback ladder | explicit fallback ladder, battery-aware |

Apple's material is the more beautiful and the more expensive. Microsoft's is the more honest engineering: it tells you what happens when the GPU cannot pay.

---

## 2. Motion

### 2.1 Microsoft publishes the numbers

Windows has a documented table of purpose, curve and duration ([Motion in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/motion)):

| Purpose | Easing | Duration | Used for |
| --- | --- | --- | --- |
| Direct entrance | `cubic-bezier(0, 0, 0, 1)` | 167 / 250 / 333 ms | position, scale, rotation |
| Existing elements moving | `cubic-bezier(0.55, 0.55, 0, 1)` | 167 / 250 / 333 ms | position, scale, rotation |
| Direct exit | `cubic-bezier(0, 0, 0, 1)` | 167 ms | always combined with a fade out |
| Gentle exit | `cubic-bezier(1, 0, 1, 1)` | 167 ms | position, scale |
| Bare minimum | linear | 83 ms | opacity only |
| Strong entrance | elastic, 3 keyframes: `(0.85,0,0,1)` 167 ms, `(0.85,0,0.75,1)` 167 ms, `(0.85,0,0,1)` 333 ms | 667 ms total | position, scale |

The named resources are `ControlNormalAnimationDuration` 250 ms, `ControlFastAnimationDuration` 167 ms, `ControlFasterAnimationDuration` 83 ms ([Timing and easing](https://learn.microsoft.com/en-us/windows/apps/design/motion/timing-and-easing)).

The named transitions are **page transitions** (top-level pages slide up from the bottom, sub-pages slide left and right), **connected animations** (an element in one layer becomes the element in the next, retaining context) and **animated icons** (Lottie, for micro-interaction). The stated principles are connected, consistent, responsive, delightful, resourceful, and the last one says outright: avoid custom animations, reuse the platform's ([Motion in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/motion)).

Which of these carry meaning: page direction (up for top-level, sideways for depth) and connected animation are information, not decoration. The elastic entrance and the icon bounce are decoration, and Microsoft labels them as such ("moments of delight", "brief and fleeting").

### 2.2 Apple publishes none, and the measurement is thin

The HIG Motion page contains no duration or curve at all ([HIG Motion](https://developer.apple.com/design/human-interface-guidelines/motion)). It gives rules instead: motion must be purposeful, must be optional, must follow the gesture that caused it, must be brief, should not be added to frequent interactions, and people must be able to cancel it. Liquid Glass responds more strongly to direct touch than to a trackpad, which is a motion decision driven by input device.

The only measurement I could find: a round button press runs **~170 ms in, ~200 ms out**, and chrome show/hide runs 16-66 ms with no fade at all ([measured-model.md §7](https://github.com/shayann07/liquidglass/blob/main/docs/research/measured-model.md)).

So the widely repeated "Apple uses 0.35 s ease-in-out" is folklore. Do not put it in a spec and call it Apple's.

### 2.3 What to conclude

Microsoft's motion is **specified** and slightly mechanical. Apple's is **unmeasured in public** and tuned per interaction, with springs rather than fixed durations on anything you touch. For Zient the useful synthesis is: take Microsoft's curves and durations as the base vocabulary because they are real numbers you can ship, then add a spring for direct manipulation (dock magnification, window drag) because that is the part of Apple's feel that fixed curves cannot produce.

---

## 3. Type and rhythm

### 3.1 Apple's macOS type scale

macOS does not support Dynamic Type, and the built-in text styles are published ([HIG Typography](https://developer.apple.com/design/human-interface-guidelines/typography)):

| Style | Weight | Size / line height (pt) |
| --- | --- | --- |
| Large Title | Regular | 26 / 32 |
| Title 1 | Regular | 22 / 26 |
| Title 2 | Regular | 17 / 22 |
| Title 3 | Regular | 15 / 20 |
| Headline | Bold | 13 / 16 |
| Body | Regular | **13 / 16** |
| Callout | Regular | 12 / 15 |
| Subheadline | Regular | 11 / 14 |
| Footnote | Regular | 10 / 13 |
| Caption 1 | Regular | 10 / 13 |
| Caption 2 | Medium | 10 / 13 |

Platform default is 13 pt, platform minimum 10 pt ([HIG Typography](https://developer.apple.com/design/human-interface-guidelines/typography)). Emphasis is a weight bump on the same size (Semibold, or Bold for Headline), never a size bump.

### 3.2 Windows' type ramp

Windows uses Segoe UI Variable, with an optical size axis that engages automatically from 8 to 36 pt ([Typography in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/typography)):

| Role | Weight | Size / line height (epx) |
| --- | --- | --- |
| Caption | Small | 12 / 16 |
| Body | Text | **14 / 20** |
| Body Strong | Text semibold | 14 / 20 |
| Body Large | Text | 18 / 24 |
| Subtitle | Display semibold | 20 / 28 |
| Title | Display semibold | 28 / 36 |
| Title Large | Display semibold | 40 / 52 |
| Display | Display semibold | 68 / 92 |

The rules matter as much as the ramp: only Regular and Semibold exist, **Bold and Italic are excluded on purpose** (italic for readability, especially dyslexia), minimums are 14 px semibold and 12 px regular, casing is sentence case everywhere including titles, and line length targets 50-60 characters ([Typography in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/typography)).

### 3.3 Spacing

Microsoft publishes a spacing rationale tied to its corner logic ([Content layout and spacing](https://learn.microsoft.com/en-us/windows/apps/design/basics/content-basics)): 8 epx between buttons, 8 between a control and a flyout, 8 between a control and its header, 12 between a control and its label, 12 between content areas, 16 between a surface edge and text, 16 between a control and an expander button, 48 indent for controls inside an expander.

Apple publishes no spacing scale at all. The 4 pt grid everybody cites is convention, not documentation. **[J]** Use a 4 px base with the Windows steps as the named stops: 4, 8, 12, 16, 24, 32, 48. The Windows numbers are already the ones the eye expects on a desktop.

### 3.4 Control heights and hit targets

- Windows: **40 × 40 px minimum touch target**, expressed as 7.5 mm at 135 PPI ([Guidelines for touch targets](https://learn.microsoft.com/en-us/windows/apps/develop/input/guidelines-for-targeting)). WinUI ships two densities only, default and compact, with no arbitrary density API ([Compact sizing](https://learn.microsoft.com/en-us/windows/apps/develop/ui/controls/compact-sizing)). Microsoft does not publish a table of default heights; 32 epx for single-line controls and 24 epx compact are what its templates do, and should be treated as measured behaviour, not a spec.
- Apple: a button needs a hit region of **at least 44 × 44 pt** ([HIG Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)). The only published button size table is visionOS: mini 28, small 32, regular 44, large 52, extra large 64 pt ([HIG Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)). Do not quote that table as macOS; macOS button heights are not published.

The honest summary: 44 is the accessible floor on both systems, Windows enforces it as 40 px at desktop scale, and every dense desktop UI then goes below it for pointer use.

---

## 4. Colour

### 4.1 How each derives its palette

**Apple.** Colour is semantic first: system colours exist per appearance, and "vibrant" variants exist specifically to be used *on* materials, so text and glyphs keep contrast against whatever glass they sit on ([HIG Materials](https://developer.apple.com/design/human-interface-guidelines/materials)). The HIG's instruction for controls is to be sparing: use system colours, and if you must define your own, define a light variant, a dark variant, and an increased-contrast variant for each ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)). That is a three-value contract per colour, not a single hex.

**Microsoft.** Colour is a neutral ladder plus one accent. Each mode is a set of neutrals adjusted to hold contrast, with the rule that darker surfaces are less important and brighter ones more important ([Color in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/color)). The accent colour is generated from the user's pick and **optimised for contrast in both modes automatically**, and is meant to be used sparingly, for state and emphasis ([Color in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/color)).

### 4.2 Dark mode is not an inversion, on either system

- Windows changes the *elevation logic*: in light mode higher surfaces are whiter, in dark mode higher surfaces are lighter greys, and the shadow's intensity changes with the theme at the same elevation value ([Elevation in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/layering)). Mica's tint differs by mode and drops to a neutral when the window is inactive ([Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica)).
- Apple keeps separate appearances, and in the measured model dark glass is not light glass inverted: dark glass keeps its tint at pure black and adds a **+35 level lift**, so it reads as smoked rather than as white at 45% ([measured-model.md](https://github.com/shayann07/liquidglass/blob/main/docs/research/measured-model.md)).

The lesson for Zient is concrete: dark mode needs its own elevation ladder, its own border alphas, and its own glass lift. Inverting light tokens produces the flat, muddy dark theme that makes Linux desktops look cheap.

### 4.3 Accent propagation

**Apple.** macOS has one system accent, chosen by the user, and apps are expected to follow it, including sidebar icon colour, which the HIG revised in June 2026 to say sidebar icons should display the colour people chose ([HIG Sidebars](https://developer.apple.com/design/human-interface-guidelines/sidebars)). Accent reaches selection fills, focus rings, toggle-on states, sidebar glyphs, and the tint of prominent buttons.

**Microsoft.** Accent reaches the accent button fill, the toggle-on fill, the checkbox fill, the slider thumb and filled track, the focus rectangle, and hyperlinks. It does **not** reach text placed on acrylic, which the docs forbid because contrast is likely to fail at the default 14 px ([Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic)).

### 4.4 The admission worth copying

Apple shipped Tahoe with one glass appearance, then added a **Clear / Tinted** choice in 26.1 because of legibility complaints ([Six Colors, 24 Nov 2025](https://sixcolors.com/post/2025/11/soaping-up-liquid-glass-less-transparency-more-contrast/)), then a global opacity slider in macOS 27 ([The Verge](https://www.theverge.com/tech/943695/apple-wwdc-2026-macos-27-macbook-mac-announcement-features)). A design system whose signature material needs a user-facing dial within a year is telling you that one fixed transparency cannot serve every wallpaper.

**[J]** Zient should ship that dial from day one, in Settings > Appearance, with three stops (Solid, Tinted, Clear) rather than a continuous slider. It costs one token switch, it pre-empts the most common complaint about glass UIs, and it is the cheapest accessibility win available.

---

## 5. Controls

How each system specifies the seven controls that decide whether a UI feels native. Apple's control specs are almost entirely behavioural in the HIG; Microsoft's are partly numeric. Where a number has no citation it is marked measured or judgement.

### 5.1 Button

| | Apple | Windows |
| --- | --- | --- |
| Shape | Capsule or rounded rectangle; system styles include glass and glass-prominent, plus bezel styles for square and image buttons ([HIG Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)) | 4 px radius on in-page buttons ([Geometry](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry)) |
| Fill | Glass background when floating, thin material when on a glass window; a press state is mandatory ("without a press state, a button can feel unresponsive") | Neutral fill at rest, accent fill for the primary action, 1 px stroke ([Elevation in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/layering)) |
| Elevation | none published | value 2 at rest, 2 on hover, **1 when pressed**, stroke 1 ([Elevation in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/layering)) |
| States | rest, hover (tooltip after a delay on macOS), pressed, disabled, focused, plus window-active vs window-inactive | rest, hover, pressed, disabled, focused |
| Reserved | white fill with black text is reserved by the system for the toggled state ([HIG Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)) | accent fill reserved for one primary action per view |
| Target | 44 × 44 pt minimum hit region ([HIG Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)) | 40 × 40 px minimum ([Touch targets](https://learn.microsoft.com/en-us/windows/apps/develop/input/guidelines-for-targeting)) |

Note the pressed state: Windows *lowers* elevation from 2 to 1 on press. That single change is most of what makes a Windows button feel physical, and it is a value you can copy in one line.

### 5.2 Text field

- **Apple:** fields carry a label and a placeholder hint; shape and material follow the surrounding container, and on a glass window the field is drawn as a recessed glass shape ([HIG Text fields](https://developer.apple.com/design/human-interface-guidelines/text-fields), [HIG Materials](https://developer.apple.com/design/human-interface-guidelines/materials)). Focus is a ring around the field, not a fill change.
- **Windows:** 4 px radius, 32 epx default height, a 1 px bottom border that becomes a 2 px accent underline on focus, accent caret, clear button when non-empty ([Text box](https://learn.microsoft.com/en-us/windows/apps/develop/ui/controls/text-box), [Geometry](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry)).

The difference is philosophical: Apple changes the *ring*, Microsoft changes the *underline*. Zient should pick one and apply it to every focusable control, because mixed focus treatments are one of the strongest "this is Linux" tells.

### 5.3 Switch

- **Apple:** a switch has more visual weight than a checkbox and is for settings worth emphasising; default on-colour is green, with accent as an option; a **mini** switch exists for grouped forms so rows keep a consistent height ([HIG Toggles](https://developer.apple.com/design/human-interface-guidelines/toggles)). During interaction the knob becomes Liquid Glass ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)).
- **Windows:** ToggleSwitch is a 40 × 20 track with a 20 px thumb that slides; the on state fills with accent, the off state is a neutral track with a 1 px stroke (**[M]** measured from WinUI templates; Microsoft publishes no switch dimension table).

### 5.4 Checkbox

- **Apple:** square, empty when off, checkmark when on, dash for mixed, title trailing; radio buttons for mutually exclusive sets, and more than about five options should become a pop-up button instead ([HIG Toggles](https://developer.apple.com/design/human-interface-guidelines/toggles)).
- **Windows:** 20 × 20 px box, 4 px radius, accent fill with a white glyph when checked, indeterminate dash for tri-state (**[M]** measured from WinUI templates).

### 5.5 Slider

- **Apple:** the knob transforms into Liquid Glass during interaction, which is the documented exception to "no glass in the content layer" ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass), [HIG Materials](https://developer.apple.com/design/human-interface-guidelines/materials)).
- **Windows:** bars and lines use a 4 px radius, which covers the slider track, progress bar and scrollbar ([Geometry](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry)); the filled portion and thumb take accent.

### 5.6 Menu

- **Apple:** title-style capitalisation, icons used sparingly, submenus limited to one level and about five items, and the menu bar exposes every command the app can perform ([HIG Menus](https://developer.apple.com/design/human-interface-guidelines/menus)). A menu opened from a glass toolbar inherits the glass layer.
- **Windows:** MenuFlyout uses **8 px** radius (the overlay class), background acrylic, elevation 32 with a shadow cast from 32 px depth, and a 1 px stroke ([Geometry](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry), [Shadows in Windows apps](https://learn.microsoft.com/en-us/windows/apps/develop/ui/shadows)).

### 5.7 Sidebar

- **Apple:** sidebars float in the Liquid Glass layer above content, and content is expected to extend beneath them, either by scrolling horizontally under the sidebar or with a background-extension effect that mirrors adjacent content so it looks continuous ([HIG Sidebars](https://developer.apple.com/design/human-interface-guidelines/sidebars)). The sidebar can be hidden, but not hidden by default, and its bottom edge must not carry critical actions.
- **Windows:** NavigationView in Left or Top mode; when the pane overlaps content it uses in-app acrylic, when it is a fixed column the guidance is an opaque background instead; in a tabbed-titlebar app the navigation sits on a commanding layer over Mica Alt ([Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic), [Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica)).

The sidebar is where Apple's approach costs the most and looks the best: content genuinely continues under the panel. Section 9 explains why Zient can fake it convincingly and cannot do it truly.

---

## 6. What each system refuses to do

This is the more useful half. Every refusal below is documented, with the reason the vendor gives.

### Apple refuses

1. **Glass in the content layer.** "Don't use Liquid Glass in the content layer", because it can create "unnecessary complexity and a confusing visual hierarchy" ([HIG Materials](https://developer.apple.com/design/human-interface-guidelines/materials)).
2. **Glass on glass.** Avoid crowding controls or layering Liquid Glass elements on top of each other ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)).
3. **Custom backgrounds under system bars.** They "might overlay or interfere with Liquid Glass or the system's scroll edge effect" ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)).
4. **White fill with black text outside the toggled state.** The system reserves that combination ([HIG Buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)).
5. **Colour as the only state signal.** Not everyone perceives the difference ([HIG Toggles](https://developer.apple.com/design/human-interface-guidelines/toggles)).
6. **Dynamic Type on macOS.** It does not exist there ([HIG Typography](https://developer.apple.com/design/human-interface-guidelines/typography)).
7. **Deep menu hierarchies.** One submenu level, roughly five items, no more ([HIG Menus](https://developer.apple.com/design/human-interface-guidelines/menus)).
8. **Motion on frequent interactions.** "Generally avoid adding motion to UI interactions that occur frequently" ([HIG Motion](https://developer.apple.com/design/human-interface-guidelines/motion)).

### Microsoft refuses

1. **Rounded corners when a window is snapped or maximised**, and when two elements touch, such as the halves of a SplitButton ([Geometry](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry)).
2. **A corner-radius scale.** There are exactly two global values, `ControlCornerRadius` 4 and `OverlayCornerRadius` 8, overridable only globally ([Geometry](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/geometry)).
3. **More than two densities.** Default and compact, with no arbitrary density API ([Compact sizing](https://learn.microsoft.com/en-us/windows/apps/develop/ui/controls/compact-sizing)).
4. **Multiple acrylic layers, and acrylic on large backgrounds.** Both produce visual noise or seams ([Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic)).
5. **Backdrop material on an element.** It appears only if every layer between the element and the window is transparent; you cannot paint Mica on a card ([Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica)).
6. **Accent-coloured text on acrylic.** Likely to fail contrast at 14 px ([Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic)).
7. **Bold and italic.** Excluded from the type ramp on purpose ([Typography in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/typography)).
8. **Live backdrop sampling for Mica.** It samples the wallpaper once, by design, for performance ([Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica)).

Both lists are shorter than the list of things each system does, and that is the point: a design language is defined by its exclusions. Zient's stylesheet currently excludes nothing, which is why every Adwaita control that ships unmodified makes the system look unfinished.

---

## 7. Side by side, one line each

| Axis | Winner | Why, in one line |
| --- | --- | --- |
| Material realism | **Apple** | Two blur kernels plus a bead-and-contour rim read as glass; Microsoft's blur-and-tint reads as frosted plastic. |
| Material honesty | **Microsoft** | Mica is opaque by design and degrades on battery, low-end hardware and inactive windows, which is engineering rather than theatre. |
| Depth model | **Microsoft** | A numbered elevation ladder (1, 2, 8, 16, 32, 128) with a 1 px contour is directly implementable; Apple publishes nothing. |
| Motion specification | **Microsoft** | Published curves and 83/167/250/333 ms durations; Apple publishes none and its real values are folklore. |
| Motion feel | **Apple** | Springs that follow the gesture beat fixed curves, especially on anything you drag. |
| Type scale | **Tie** | Apple's 13 pt body suits a dense desktop, Microsoft's 14/20 is more legible; both are coherent, neither is wrong. |
| Type discipline | **Microsoft** | Two weights, sentence case, no italics, stated minimums. |
| Spacing | **Microsoft** | Publishes 8/12/16 relationships; Apple publishes nothing and relies on convention. |
| Dark mode | **Microsoft** | Inverts the elevation ladder and re-tunes shadow intensity per theme, rather than shipping one dark tint. |
| Accent propagation | **Apple** | One user accent flows into sidebar glyphs, selection and focus system-wide, which is why macOS feels personalised. |
| Control craft | **Apple** | Press states, morphing knobs and reserved states are specified as behaviour, not as paint. |
| State design | **Microsoft** | Elevation 2 to 1 on press is a physical rule you can copy in one line of CSS. |
| Accessibility honesty | **Microsoft** | Contrast floors are stated for text on materials; Apple shipped a material that fails WCAG on real wallpapers and then added a toggle. |
| Performance honesty | **Microsoft** | Battery Saver and low-end hardware fallbacks are documented behaviour, not an afterthought. |
| Refusal discipline | **Apple** | Its exclusions (no glass in content, no glass on glass) are what keep the material from becoming decoration. |
| Implementability without a compositor | **Microsoft** | Mica's opaque tint is reproducible in GTK4 today; Apple's continuous backdrop sampling is not. |

---

## 8. What Zient should take, as tokens

Every value below is tagged. `[V]` values come from a linked vendor document, `[M]` from a named measurement, `[J]` is my judgement with the reason given. Nothing here is a vendor spec that I have guessed.

```json
{
  "$comment": "Zient design tokens, derived from macOS 27 Golden Gate, macOS 26 Tahoe and Windows 11 26H2. Provenance tags in the accompanying brief.",

  "radius": {
    "window":      { "value": 16, "src": "M", "note": "Golden Gate default window radius is 16; Tahoe was 26 and was widely judged too round; Sequoia was 10 (bremer-media, defaults key NSConvolutionOverride1)" },
    "window-max":  { "value": 0,  "src": "V", "note": "Microsoft: no rounding when snapped or maximised (learn.microsoft.com/.../geometry)" },
    "panel":       { "value": 12, "src": "J", "note": "concentric: parent 16 minus a 4px inset; Apple's HIG asks for shapes concentric to their container" },
    "card":        { "value": 10, "src": "J", "note": "one step inside panel so nested cards stay visibly nested" },
    "control":     { "value": 8,  "src": "J", "note": "Windows uses 4, Apple uses capsules; 8 keeps a capsule feel on text buttons without going full pill at 32px height" },
    "control-sm":  { "value": 6,  "src": "J", "note": "keeps the same 2px optical step at 24px height" },
    "overlay":     { "value": 12, "src": "J", "note": "Windows uses 8 for overlays; 12 matches our panel so menus align with the surfaces that spawn them" },
    "pill":        { "value": 999, "src": "J", "note": "capsule for filter chips and the dock" }
  },

  "blur": {
    "backdrop-window":  { "value": 24, "src": "J", "note": "anchored to measured Apple context menu 9.5pt (~28px) and Control Center 7.7pt (~23px); only usable once the compositor blur protocol lands" },
    "backdrop-overlay": { "value": 16, "src": "J", "note": "menus and popovers sit closer to the viewer, less blur keeps them crisp" },
    "detail-sigma":     { "value": 1.2, "src": "M", "note": "Apple's fine kernel is sigma 1-2.5px; the fine share is what stops glass looking like frosted plastic" },
    "fallback":         { "value": 0, "src": "V", "note": "with no compositor blur: no blur at all, tint instead. A wrong blur is worse than none" }
  },

  "glass": {
    "fill-light":   { "value": "rgba(241,241,243,0.56)", "src": "M", "note": "measured Apple tint opacity at the default slider: 0.565 with a neutral 241 tint" },
    "fill-dark":    { "value": "rgba(28,28,30,0.45)",   "src": "M", "note": "measured 0.451 in dark, over a base lifted +35 levels" },
    "lift-dark":    { "value": 35, "src": "M", "note": "dark glass is not inverted light glass; it keeps black and adds a 35/255 lift" },
    "border-light": { "value": "rgba(0,0,0,0.10)", "src": "J", "note": "Windows uses a 1px stroke at every elevation (V); the alpha is ours" },
    "border-dark":  { "value": "rgba(255,255,255,0.12)", "src": "J", "note": "same" },
    "rim-top":      { "value": "inset 0 1px 0 rgba(255,255,255,0.65)", "src": "M", "note": "measured bead is +60 levels one pixel inside the rim, which is ~0.24 alpha over a mid backdrop; 0.65 is the bead plus the specular it sits in" },
    "rim-bottom":   { "value": "inset 0 -1px 0 rgba(0,0,0,0.18)", "src": "M", "note": "measured dark contour, ~30 levels under the backdrop, at the outermost pixel" },
    "noise-opacity":{ "value": 0.02, "src": "J", "note": "Acrylic's documented recipe includes a noise layer (V); 2% is enough to kill banding on large fills" }
  },

  "shadow": {
    "$note": "Microsoft publishes elevation VALUES (1,2,8,16,32,128) and a 1px stroke, not pixel offsets (V). The offsets below are my mapping from that ladder to CSS, tuned for a 1x display.",
    "e1-layer":   { "value": "0 1px 2px rgba(0,0,0,0.06)", "src": "J" },
    "e2-control": { "value": "0 1px 2px rgba(0,0,0,0.08), 0 1px 1px rgba(0,0,0,0.04)", "src": "J" },
    "e8-card":    { "value": "0 2px 6px rgba(0,0,0,0.08), 0 1px 2px rgba(0,0,0,0.06)", "src": "J" },
    "e16-tooltip":{ "value": "0 4px 12px rgba(0,0,0,0.12), 0 1px 3px rgba(0,0,0,0.08)", "src": "J" },
    "e32-menu":   { "value": "0 8px 24px rgba(0,0,0,0.16), 0 2px 6px rgba(0,0,0,0.08)", "src": "J" },
    "e128-window":{ "value": "0 24px 64px rgba(0,0,0,0.28), 0 8px 20px rgba(0,0,0,0.12)", "src": "J" },
    "pressed":    { "value": "e1", "src": "V", "note": "Windows drops a control from elevation 2 to 1 when pressed; copy that, not a scale transform" }
  },

  "motion": {
    "duration": {
      "instant": { "value": 83,  "src": "V", "note": "ControlFasterAnimationDuration, opacity only" },
      "fast":    { "value": 167, "src": "V", "note": "ControlFastAnimationDuration; also every Windows exit" },
      "base":    { "value": 250, "src": "V", "note": "ControlNormalAnimationDuration" },
      "slow":    { "value": 333, "src": "V", "note": "top of the Windows entrance range" },
      "window":  { "value": 200, "src": "M", "note": "measured Apple button press out is ~200ms; a window open should not exceed it" }
    },
    "easing": {
      "enter":    { "value": "cubic-bezier(0,0,0,1)",       "src": "V", "note": "Windows direct entrance" },
      "exit":     { "value": "cubic-bezier(1,0,1,1)",       "src": "V", "note": "Windows gentle exit" },
      "move":     { "value": "cubic-bezier(0.55,0.55,0,1)","src": "V", "note": "Windows point-to-point" },
      "linear":   { "value": "linear",                       "src": "V", "note": "opacity only, 83ms" },
      "spring-dock": { "value": "response 0.35, damping 0.72", "src": "J", "note": "Apple uses springs for direct manipulation and publishes no values; these overshoot ~4% and settle in ~350ms" }
    },
    "rule": { "value": "exit = 167ms + fade, never a bare slide", "src": "V", "note": "Microsoft: exits are ALWAYS combined with a fade out" }
  },

  "type": {
    "family-ui":     { "value": "Inter", "src": "J", "note": "keep; it is already in the tree and metrically close to Segoe UI Variable" },
    "family-arabic": { "value": "IBM Plex Sans Arabic", "src": "J", "note": "must be named explicitly in the stack: Inter has no Arabic and the fallback currently drops to a third font, which is a visible bug" },
    "stack":         { "value": "Inter, \"IBM Plex Sans Arabic\", \"Noto Sans Arabic\", sans-serif", "src": "J" },
    "weights":       { "value": [400, 600], "src": "V", "note": "Windows ships exactly Regular and Semibold and excludes bold and italic (learn.microsoft.com/.../typography)" },
    "scale": {
      "caption":  { "value": "11/14", "src": "J", "note": "between Apple's 10/13 footnote and Windows' 12/16 caption" },
      "body":     { "value": "13/18", "src": "V", "note": "Apple's macOS body is 13/16; 18 leading matches Windows' 1.43 ratio and reads better in Arabic" },
      "body-strong": { "value": "13/18 w600", "src": "V" },
      "subhead":  { "value": "15/20", "src": "V", "note": "Apple Title 3 is 15/20" },
      "title-3":  { "value": "17/22", "src": "V", "note": "Apple Title 2 is 17/22" },
      "title-2":  { "value": "20/26", "src": "J" },
      "title-1":  { "value": "24/30", "src": "J" },
      "large":    { "value": "32/38", "src": "J" }
    },
    "min-size": { "value": 11, "src": "V", "note": "Apple's macOS minimum is 10pt, Windows' regular minimum is 12px; 11 is the honest compromise" },
    "numbers":  { "value": "tabular-nums for clocks, tables, and any value that changes in place", "src": "J" }
  },

  "space": {
    "unit": { "value": 4, "src": "J" },
    "steps": { "value": [4, 8, 12, 16, 24, 32, 48], "src": "J", "note": "8/12/16 relationships are documented by Microsoft (V); 4 and 24/32/48 are ours" },
    "label-gap":   { "value": 12, "src": "V", "note": "Windows: 12epx between control and label" },
    "control-gap": { "value": 8,  "src": "V", "note": "Windows: 8epx between buttons" },
    "surface-pad": { "value": 16, "src": "V", "note": "Windows: 16epx between surface edge and text" },
    "section-gap": { "value": 24, "src": "J" }
  },

  "control": {
    "height-sm":  { "value": 24, "src": "M", "note": "WinUI compact density; Microsoft publishes no table, this is measured from its templates" },
    "height-md":  { "value": 32, "src": "M", "note": "WinUI default density, same caveat" },
    "height-lg":  { "value": 40, "src": "V", "note": "the documented 40x40 WinUI navigation-back-button size, and the documented 40x40 touch target" },
    "height-xl":  { "value": 44, "src": "V", "note": "Apple's documented minimum hit region is 44x44pt" },
    "target-min": { "value": 40, "src": "V", "note": "Windows 7.5mm / 40px; the padding may exceed the visual box, the hit area may not go below it" },
    "focus-ring": { "value": "0 0 0 2px var(--accent), 0 0 0 3px rgba(255,255,255,0.9)", "src": "J", "note": "two rings so the accent stays visible on both light and dark surfaces; WCAG 1.4.11 wants 3:1 against the adjacent colour" },
    "border":     { "value": 1, "src": "V", "note": "Windows strokes every elevation at width 1" }
  }
}
```

Three notes on the token file.

The radius ladder is the one place I deliberately reject both vendors. Tahoe's 26 px window radius was widely called excessive and Golden Gate pulled it back to 16 ([bremer-media notes on the defaults keys](https://notes.bremer-media.com/macos/corner-radius-sizes.html), [Lapcat Software on the inconsistency](https://www.lapcatsoftware.com/articles/2026/3/1.html)). Windows' 4 px control radius is correct for a 32 px control but reads sharp next to a 16 px window. The 16/12/10/8 ladder is concentric and holds at every nesting depth.

The glass values are the only numbers here taken from a measurement of Apple's actual pixels, and they are from iOS. Use them as a starting point, then tune against the Zient wallpaper set with a contrast meter, because that is exactly what Apple ended up doing by hand.

The `lift-dark` value is the single most portable discovery in this brief. Dark glass on Apple is not white at 45%; it is black at 45% over a base lifted 35 levels. That one line is why Apple's dark glass looks smoked and everyone else's looks grey.

---

## 9. What is impossible in GTK4 plus mutter 50 on Ubuntu 26.04

Stated plainly, with the closest honest approximation for each. The compositor findings are from the check already run in the Zient repo: mutter 50 has no backdrop blur for windows, no client can request it, the shell itself uses blur only for the lock screen, and the protocol that exposes it arrives in GNOME 51.

| # | Impossible | Why | Closest honest approximation |
| --- | --- | --- | --- |
| 1 | Blurring the desktop behind a window (Liquid Glass, Acrylic, Mica's live behaviour) | mutter 50 samples nothing behind a window; no protocol exists for a client to ask | Opaque window backdrop tinted from the wallpaper's average colour at that region, plus a 1 px contour and the e128 shadow. This is Mica, and Mica is opaque on purpose, so it is a real match rather than a fake |
| 2 | Blurring app content behind a widget inside the window (in-app acrylic, sidebar over content) | GTK4 CSS has no backdrop-filter; `filter: blur()` blurs the widget's own subtree, not what is beneath it | Snapshot the content below into a texture and blur that, in a custom `GtkWidget` with a GL shader. Affordable for the dock and for a sidebar whose content is static; not affordable per frame during scroll. Where it is not affordable, use a 0.56 tint and no blur |
| 3 | Refraction, the lens that displaces the backdrop near a glass edge | Requires sampling the backdrop with a per-pixel offset, i.e. a compositor shader | Fake the rim, not the lens: 1 px white bead at 0.65 alpha on the top edge, 1 px dark contour at 0.18 on the bottom, and a 6 px inner gradient. At 1x this reads as glass; it does not move |
| 4 | A rim highlight that samples what is behind it | The measured Apple bead is +60 levels over the backdrop, so it changes with content | Fixed-alpha rim. Accept that it looks identical over dark and light content, and compensate with a slightly stronger dark contour |
| 5 | Adaptive contrast (Apple's luminosity adjustment, Acrylic's exclusion blend) | Both need the backdrop's luminance per pixel | Enforce a tint opacity floor so the worst case still passes: 0.56 in light, 0.45 over the lifted dark base. Then add a test that fails the build if any text-on-glass pair drops below 4.5:1 |
| 6 | A specular highlight that follows the pointer across the glass | Needs a per-widget shader with pointer position | One pointer-following radial gradient on the dock only, drawn in a custom widget. Do not attempt it on every surface |
| 7 | A button that morphs into a menu (Apple's fluid morph) | GTK4 has no geometry-morph between a widget and a popover | Cross-fade plus a scale from 0.96 with the 167 ms entrance curve, anchored to the button's corner. Keep the menu's origin at the button so the eye reads continuity |
| 8 | A live wallpaper tint that tracks the window across the screen (Windows actually samples once, then adapts) | No way to read the wallpaper under a window's current position | Sample the wallpaper once per session into a 64×64 thumbnail, compute the mean colour under the window's initial position, tint the backdrop 8-12% toward it. Recompute on wallpaper change only |
| 9 | Per-frame blur during live resize or drag | Cost, plus item 1 | Freeze to a flat fill during interactive resize, restore on release. Apple does the equivalent on several paths |
| 10 | Window shadows that follow rounded corners exactly | Actually possible; the earlier failures in the stylesheet were CSS parse errors, not a toolkit limit. GTK4 supports `box-shadow` and `border-radius` on a CSD window with shadow margins | Fix the parse errors (already done: 38 rejected lines to 0) and use the e128 shadow with a 24 px CSD margin |

Two things that are *not* impossible and are usually assumed to be:

- **Concentric radii.** GTK4 honours `border-radius` per widget, so a child's radius can be computed from the parent's minus the inset. Do that in the token generator rather than by hand.
- **Spring motion.** libadwaita ships spring animation support (`Adw.SpringAnimation` and `Adw.SpringParams` in recent releases), which is enough for the dock and for card entrances without writing physics.

The blunt summary: with mutter 50 you can build a system that looks like Mica plus a well-drawn rim, and you cannot build one that looks like Liquid Glass over arbitrary content. Anything that claims otherwise is a screenshot of a static wallpaper.

---

## 12. App-level coherence

The system's own chrome can be perfect and the desktop still feel broken, because every app arrives with someone else's design. This section is about what we can do to the apps, split by what we are allowed to change.

### 12.1 The six toolkit families

| Toolkit | What we control | Mechanism | How close it gets | What it cannot do |
| --- | --- | --- | --- | --- |
| **GTK4 / libadwaita** | colours, radii, spacing, most widget internals | a user stylesheet at `~/.config/gtk-4.0/gtk.css`, which GTK loads for every GTK4 app; `@define-color accent_color / accent_bg_color / accent_fg_color` for accent; `GTK_THEME` still works but is documented as "intended mainly for easy debugging" ([GTK 4 running](https://docs.gtk.org/gtk4/running.html), [GNOME blog on libadwaita theming](https://blogs.gnome.org/alatiera/2021/09/18/the-truth-they-are-not-telling-you-about-themes/)) | ~95% visually, but **unsupported**: libadwaita overrides the theme name on purpose so high-contrast and dark styles work, and its authors say arbitrary stylesheets are not something they can support ([same blog](https://blogs.gnome.org/alatiera/2021/09/18/the-truth-they-are-not-telling-you-about-themes/)) | guarantee anything across releases: libadwaita's stylesheet is treated as API and can change between minor versions |
| **GTK3** | almost everything | the `gtk-theme-name` GSetting plus a theme in `/usr/share/themes`, and `~/.config/gtk-3.0/gtk.css` for per-app overrides ([TingPing on how GTK3 picks a theme](https://blog.tingping.se/2023/04/20/Themes-and-Flatpak.html)) | ~90%, and this is the best-behaved family in the list | nothing structural; GTK3 is frozen, so a theme written today keeps working |
| **Qt 5 / Qt 6** | fonts, icons, cursor, some palette, native dialogs | Qt's own GTK platform theme plugin, selected with `QT_QPA_PLATFORMTHEME=gtk3`; `qt6ct` for everything else ([Qt QPA overview](https://doc.qt.io/qt-6/qpa.html), [qt6ct](https://github.com/trialuser02/qt6ct), [Jan Grulich on what the built-in plugin covers](https://jgrulich.cz/2023/03/08/explained-qgnomeplatform-and-adwaita-qt/)) | ~55%: the right font, icons and a plausible palette, on top of a widget style that is still Qt's | match our controls: Qt draws its own buttons, switches and sliders unless a style plugin paints them, and that plugin is the expensive path described below |
| **Electron / CEF** | dark vs light, and the window frame | `nativeTheme` and `prefers-color-scheme`, which Chromium reads from the platform ([Electron nativeTheme](https://www.electronjs.org/docs/latest/api/native-theme)) | ~20%: correct brightness, correct titlebar, everything inside is the app's own | anything else. This is by construction, not by neglect |
| **Java / Swing, Flutter, other self-drawn** | almost nothing | Swing's GTK look-and-feel exists, but most Java desktop apps ship their own; Flutter reads platform brightness and draws the rest | ~10% | everything |
| **Windows apps under Wine** | the 30 Windows system colours and the light/dark preference, per prefix | `HKCU\Control Panel\Colors` and `HKCU\...\Themes\Personalize\AppsUseLightTheme`, which Wine's `uxtheme` reads; `.msstyles` is partially implemented ([Wine theming MR, June 2026](https://list.winehq.org/hyperkitty/list/wine-gitlab@list.winehq.org/thread/FGERDVA2NPP6B73N4SYXV4GBUDZNG4N7/)) | ~35% for apps built from standard Win32 controls, ~5% for anything that draws its own chrome | theming an app's own UI. Excel's ribbon, AutoCAD's canvas and every game are painted by the app |

The honest reading of that table: only two families can be brought close, and both are the ones that were designed to be themed. The rest is a question of how gracefully they stay foreign.

### 12.2 The rule that decides the strategy

Split the world by what we may change, not by toolkit:

- **Open source, follows the system.** Adopt. Nothing to do beyond the system theme.
- **Open source, follows badly.** Patch or upstream, but only if the app is in the image or the store.
- **Open source, hardcodes its look.** A patch we would own. Apply the patch test below.
- **Closed source.** State the limit. An Electron app will look like itself, and the correct move is to say so rather than ship a half-working injection.

### 12.3 The patch test

A carried patch is a rebase tax on every release, the same reason we refused to fork mutter. A patch must pass all four:

1. The app ships in our image or store, so a person meets it in the first hour.
2. The change is small and self-contained: a stylesheet, a palette or one preference, not a diff in application logic.
3. There is an upstream route: an issue, an MR, or a maintainer who has said they would take it.
4. It survives the app's next release without us touching it, or the fix is one line when it does not.

Anything that fails 1 is not worth starting. Anything that fails 2 or 4 belongs upstream or nowhere.

### 12.4 Who is already a good citizen

Leave these completely alone; there is nothing to gain and a rebase to lose:

- **GNOME's own apps** (Files, Text Editor, Console, Settings, Calculator, Weather). They are libadwaita, so they take our GTK4 stylesheet and our accent through `@define-color`, which is the closest thing to a supported path that exists.
- **Firefox and Thunderbird.** Both draw their chrome from the GTK theme and their content from the web; the chrome follows a GTK3 theme with no patching.
- **GIMP, Inkscape and the GTK3 lineage.** A GTK3 theme reaches them properly.
- **LibreOffice**, with one condition: it must run the GTK VCL plugin (`SAL_USE_VCLPLUGIN=gtk4`, or `gtk3` on older builds) so its widget colours come from the GTK theme rather than from its own Application Colours scheme ([LibreOffice VCL plugin discussion](https://lists.freedesktop.org/archives/libreoffice/2024-March/091655.html)). Without that environment variable it is foreign no matter what we ship.
- **KDE apps**, if we ship a Breeze-compatible palette: they use their own style engine, and they are coherent with themselves, which is the next best thing.

That list covers most of what a person opens in a normal week, which is why the problem is smaller than it looks.

### 12.5 Who hardcodes, and what the patch actually is

- **Electron apps** (VS Code, Slack, Discord, Spotify, Obsidian). The patch would be injecting CSS into someone else's renderer. It breaks on their next release, it breaks their own dark theme, and it is exactly the class of hack this brief refuses. **Leave alone.** What we can honestly give them is correct dark mode, correct titlebar and correct font rendering.
- **Java apps.** Same answer, plus the JVM's own look-and-feel indirection. **Leave alone.**
- **Blender, OBS, DaVinci Resolve.** Each ships a theme system of its own (Blender an XML theme, OBS a Qt stylesheet inside the app). The correct patch is an upstream theme file, not a system override. **Upstream, if anyone asks.**
- **Steam.** CEF with its own skinning. **Leave alone.**
- **Qt apps that ignore the platform theme** (a minority, usually ones that force Fusion or set their own palette). The patch is one line in their `main()`, which makes it a fine upstream PR and a terrible carried patch. **Upstream.**

### 12.6 Qt, specifically: why the obvious answer is a money pit

The obvious answer is to build a Qt style plugin that paints our controls, the way Adwaita-qt did. That path has been walked and abandoned:

- **Adwaita-qt is archived and unmaintained**; its own README says so ([FedoraQt/adwaita-qt](https://github.com/FedoraQt/adwaita-qt)).
- **Fedora dropped both QGnomePlatform and Adwaita-qt in Fedora 39.** The change proposal calls them "outdated and semi-occasionally broken", says Adwaita-qt "doesn't match the current Adwaita (GTK4) style", and says it was "responsible for the most of the issues users are facing" with Qt styling. Fedora defaulted to Qt's own GTK platform theme plus Fusion ([Fedora change proposal](https://fedoraproject.org/wiki/Changes/NoCustomQtThemingForWorkstation)).
- **Qt style plugins are version-locked.** Qt states outright that there are "no source or binary compatibility guarantees" for the QPA classes ([Qt QPA](https://doc.qt.io/qt-6/qpa.html)), so a style plugin must be rebuilt and retested against every Qt release.

So the decision for Qt is **approximate, never adopt.** Set `QT_QPA_PLATFORMTHEME=gtk3` system-wide so fonts, icons, cursors and dialogs are ours, choose Fusion as the widget style because it is maintained and neutral, and accept that Qt apps will look like a well-dressed guest rather than a resident. A distro that fights Qt loses, and the evidence is that Fedora stopped fighting.

### 12.7 Flatpak and Snap

**Flatpak.** The sandbox cannot see `/usr/share/themes`, so a theme has to be shipped as a runtime extension: GTK3 themes are exposed through `org.gtk.Gtk3theme.<Name>`, and `flatpak update` fetches a packaged one automatically when the host GSetting names it ([TingPing](https://blog.tingping.se/2023/04/20/Themes-and-Flatpak.html), [Flatpak desktop integration](https://docs.flatpak.org/en/latest/desktop-integration.html)). GTK4 and libadwaita apps are the easy case: they read colour scheme, accent, contrast and reduced motion through the settings portal, so they follow the system with no extension at all ([portal Settings](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Settings.html)). Qt apps inside Flatpak need the platform theme present in the runtime, which is why KDE's runtime exists.

The concrete work for Zient: package our GTK3 theme as an `org.gtk.Gtk3theme.Zient` extension, publish it, and rely on the portal for everything GTK4.

**Snap.** Snap apps see themes only from the `gtk-common-themes` snap, which Canonical publishes and which Snapcraft itself flags as not updated in a while ([gtk-common-themes](https://snapcraft.io/gtk-common-themes)). A custom distro theme cannot reach a confined snap unless we publish our own content snap and get apps to consume it. **Leave alone**: on a distro that controls its own image, Snap is optional and theming it is not worth the packaging.

### 12.8 What the consistent distros actually do

- **Zorin OS.** Its answer to libadwaita is a **patched libadwaita** that lets a theme opt in by placing an empty `.libadwaita` file in the theme's `gtk-4.0` folder; themes that do not opt in leave libadwaita apps on Adwaita ([Zorin Help, third-party themes](https://help.zorin.com/docs/system-software/third-party-themes/)). That is the most direct precedent for what Zient should do, and it is a small, well-understood patch. Qt is not themed by default, and the forum answer for years has been "use qt5ct, and it slows launches" ([Zorin forum](https://forum.zorin.com/t/why-isnt-qt-theming-configured-by-default/15213)).
- **elementary OS.** It sets its stylesheet system-wide for natively installed GTK apps but deliberately does **not** ship it in Flatpak, so containerised apps fall back to Adwaita; the maintainers also documented that GNOME apps can be unusable under the elementary stylesheet because the two HIGs differ ([elementary discussion #164](https://github.com/elementary/default-settings/discussions/164)). The lesson: coherence is achieved partly by *not* forcing the theme where it will break.
- **Deepin.** Because the desktop is Qt (DTK), Qt apps are native by construction and GTK apps are the foreign ones; the coherence comes from shipping the toolkit the desktop is built on, not from theming someone else's ([deepin qt5integration](https://github.com/linuxdeepin/qt5integration)).

Ranked by what they teach Zient: Zorin for the libadwaita patch, elementary for the discipline of not forcing, Deepin for the reminder that a single-toolkit desktop is coherent for free, which Zient cannot have.

### 12.9 Ranking: coherence per unit of work

1. **GTK4 user stylesheet plus accent.** Highest return in this section. One file, every libadwaita app, and our accent flows through `@define-color`. Cost: days. Risk: upstream changes, which we own.
2. **GTK3 theme package.** One theme directory, most legacy apps and Firefox chrome. Cost: days. Risk: near zero, GTK3 is frozen.
3. **Wine theme generator.** Medium cost, and it is the product's promise, so it is not optional. Generate the 30 system colours and the light/dark flag from the same tokens and write them into each prefix. Cost: about a week plus a regression pass.
4. **Flatpak runtime extension for GTK3.** Packaging work, once, then it keeps working.
5. **Qt platform theme variable plus Fusion.** Hours, and it stops Qt apps being actively ugly. Do not go further.
6. **Electron, Java, self-drawn apps.** Nothing. Not a money pit, just a boundary, stated in the store.
7. **A Qt style plugin.** The money pit. Every Qt release, every app, forever, for a class of app the user did not ask for.

### 12.10 Wine, because it is the promise

What Wine themes today: the thirty Windows system colours in `HKCU\Control Panel\Colors`, the light/dark preference in `Themes\Personalize`, and partially `.msstyles` visual styles through `uxtheme`. A June 2026 merge request tried to make `.theme` files global, and the maintainer's answer was that it is "not suitable for upstream" ([Wine MR11219 thread](https://list.winehq.org/hyperkitty/list/wine-gitlab@list.winehq.org/thread/FGERDVA2NPP6B73N4SYXV4GBUDZNG4N7/)). So the supported path is per-prefix registry values, set by us when the prefix is created, not a global theme file.

What that buys: standard Win32 dialogs, menus, message boxes, buttons, list views and scrollbars in our colours, with the right light or dark state. That is Notepad++, most installers, and the chrome around bigger apps.

What it does not buy: anything the app paints itself. Excel's ribbon, Word's canvas, AutoCAD's entire window, every game. Those are not themed by Wine and will not be.

**[J]** Set the expectation in the product, not only in the code: the store page for a Windows app should say whether it is a standard-controls app (themed) or a self-drawn one (not). One line per app, generated by a test that launches it and samples the window. That piece of honesty protects the promise better than any stylesheet.

### 12.11 The five apps that decide it

Coherence is a first-hour impression, not a census. If the first five apps look right, the system reads as consistent even when the twentieth does not. For this image those five are:

| App | Family | Will it look right? | What it needs from us |
| --- | --- | --- | --- |
| Firefox | GTK3 chrome | Yes | our GTK3 theme named in `gtk-theme-name` |
| Files (Nautilus) | libadwaita | Yes | our GTK4 stylesheet, accent through `@define-color`, and the libadwaita patch if the theme is to override Adwaita properly |
| Terminal (Console or Ptyxis) | libadwaita | Yes | same as above, plus a terminal palette that matches the tokens |
| VS Code or another Electron app | Electron | No, and it should not | correct dark mode, correct titlebar, correct font; nothing else |
| Word or Excel under Wine | Wine | Partly | the generated per-prefix colour scheme, and an honest label in the store |

Two of the five are fully ours, one is ours with a patch, one is a stated boundary, and one is partly ours because it is the product's promise. That ratio is what "looks like the best of both, not like Linux" means in practice: three coherent, one honest exception, one honest partial.

The highest-leverage item in this section is therefore the libadwaita patch, because without it the two apps a person opens first (Files and Terminal) fall back to stock Adwaita and the system reads as GNOME with a nice wallpaper. Zorin's `.libadwaita` opt-in marker is a working, small precedent, and it is the one patch I would carry.

---

## 11. The interface and the feel

This section sits before the ten decisions on purpose: those decisions are drawn from it.

### 11.1 Window management

**Apple.** Tiling is a named set of arrangements, reached four ways: drag a window to an edge, corner or the menu bar; hold Option while dragging to a highlighted area; the green button's menu; or the Window > Move & Resize menu. There are ten single-window arrangements (Fill, Center, Left, Right, Top, Bottom and four corners) and nine multi-window ones (Left & Right, quarters, left & quarters, and so on), each with a keyboard shortcut on `Fn-Control-arrows`, plus **Return to Previous Size** on `Fn-Control-R` ([Apple Support, tiling icons and shortcuts](https://support.apple.com/guide/mac-help/mac-window-tiling-icons-keyboard-shortcuts-mchl9674d0b0/mac), [Tile windows on Mac](https://support.apple.com/guide/mac-help/tile-app-windows-mchlef287e5d/mac)). Dragging a window through the top edge opens Mission Control instead of tiling, and that can be turned off.

**Microsoft.** Snapping is gesture-first and previews itself: drag to an edge or corner, drag to the top for a vertical maximise, or `Win+Arrow`. Hovering the maximise button reveals the **Snap layouts flyout** (`Win+Z` does the same), and after the first snap, **Snap Assist** offers thumbnails to fill the remaining slots. **Snap groups** remember an arrangement and can be restored by hovering the taskbar icon, and they appear in Task View and Alt+Tab. Dragging the divider between snapped windows resizes both ([Microsoft Support, Snap your windows](https://support.microsoft.com/en-us/windows/experience/snap-your-windows)).

Which is better: **Windows**, for restoring. Remembering that three windows belong together and bringing them back in one click is a thing people do ten times a day. Apple's named arrangements are more precise but forgettable.

For Zient: mutter gives you halves and maximise for free; quarters and the flyout are shell work. The cheap win is state memory: store the arrangement per workspace and restore it on demand. That is a dozen lines of state plus a taskbar menu, and no compositor changes.

### 11.2 Multitasking and spaces

**Apple.** Mission Control on a three-finger swipe up, `Control-Up`, a two-finger double-tap on a Magic Mouse, or by dragging a window to the top; it shows windows in one layer with Spaces along the top. App Exposé is `Control-Down`. Show Desktop is `Command-Mission Control`. Stage Manager keeps recent apps in a strip on the left and the current window centred, with groups ([Mission Control](https://support.apple.com/guide/mac-help/view-open-windows-spaces-mission-control-mh35798/mac), [Stage Manager](https://support.apple.com/guide/mac-help/use-stage-manager-mchl534ba392/mac)).

**Microsoft.** Alt+Tab, Task View (`Win+Tab`) with multiple desktops you can drag windows between, and a taskbar button ([How to multitask in Windows](https://support.microsoft.com/en-us/windows/experience/how-to-multitask-in-windows)).

Which is better: **Apple**, on the strength of one gesture. Three fingers up is the fastest overview in either system, and it works without aiming.

For Zient: GNOME's Activities is already this, and Super is already the key. Keep it, do not replace it, and make sure the animation is 250 ms and interruptible.

### 11.3 The launcher and search

**Apple.** Spotlight on `Command-Space`. Tahoe gave it actions, a clipboard history that is searchable, and custom shortcuts ([Apple Support, clipboard history in Spotlight](https://support.apple.com/guide/mac-help/search-your-clipboard-history-mchl40d5b86b/mac)); Golden Gate rebuilt the index so content is added almost immediately ([The Verge](https://www.theverge.com/tech/943695/apple-wwdc-2026-macos-27-macbook-mac-announcement-features)).

**Microsoft.** Start menu search. 26H2 redesigned Start with a scrollable All list plus category and grid views, and the December 2026 update rebuilt search: out went the WebView2 shell and its subprocesses, in came WinUI 3, a clean result list, web results optional and Store results suppressible ([What's new in 26H2](https://learn.microsoft.com/en-us/windows/whats-new/whats-new-windows-11-version-26h2), [Ars Technica](https://arstechnica.com/gadgets/2026/12/microsoft-finally-addresses-years-of-complaints-about-windows-search/)).

Which is better: **Apple**, decisively. Ars describes the old Windows behaviour plainly: a blank window for ten seconds, then an Edge page about Photoshop when you typed an app name. That was the state of the art until two weeks ago.

For Zient: this is the highest-leverage thing you can build. A local index, one keystroke, first results in under 100 ms, never a blank frame, and no web results unless asked. It is also the hardest item on this list, because it needs a real indexer rather than a stylesheet.

### 11.4 Notifications and focus

**Apple.** Focus modes with per-mode allowed people and apps, notification summaries, and per-app notification settings ([Apple Support, notifications settings](https://support.apple.com/guide/mac-help/notifications-settings-mh40583/mac)).

**Microsoft.** Banners plus a notification centre on `Win+N`, per-app toggles, priority senders, and Do Not Disturb with automatic rules, plus Focus sessions ([Notifications and DND](https://support.microsoft.com/en-us/windows/experience/notifications-and-do-not-disturb-in-windows), [Focus](https://support.microsoft.com/en-us/windows/experience/focus-stay-on-task-without-distractions-in-windows)).

Which is better: **Apple**, because it groups and summarises rather than just silencing. Windows' DND is a switch; Apple's Focus is a filter with a summary at the end.

For Zient: GNOME ships DND only. Grouping by app and a "hold until" rule are shell-level work with no compositor dependency.

### 11.5 The keyboard model

**Apple.** Shortcuts are discoverable because the menu bar lists every command with its shortcut, which the HIG requires: the menu bar holds all the commands the app can perform ([HIG Menus](https://developer.apple.com/design/human-interface-guidelines/menus)). Global shortcuts are deliberately few.

**Microsoft.** A large `Win`-key namespace (`Win+Z` snap layouts, `Win+Tab` Task View, `Win+N` notifications, `Win+Arrow` snapping), strong for people who know it and invisible to people who do not ([Snap](https://support.microsoft.com/en-us/windows/experience/snap-your-windows), [Multitask](https://support.microsoft.com/en-us/windows/experience/how-to-multitask-in-windows)).

Which is better: **Apple**, because the model teaches itself. Windows' model rewards memorisation and has no on-screen map.

For Zient: GNOME's Super-key shortcut overlay is the closest thing either system has to a cheat sheet. Keep it, and put every custom Zient shortcut in it.

### 11.6 Sound and feedback

**Apple.** The HIG asks feedback to match significance: passive status for status, interruption only for real warnings, and multiple channels (colour, text, sound, haptics) so it survives a muted device or a screen reader ([HIG Feedback](https://developer.apple.com/design/human-interface-guidelines/feedback)). System sound is close to absent by design.

**Microsoft.** The sound guidance is a list of reasons not to: use sound only with a clear advantage, "when in doubt, don't use sound", never as the primary channel, and the startup sound is explicitly branding ([Sound, Win32 guidance](https://learn.microsoft.com/en-us/windows/win32/uxguide/vis-sound)).

Which is better: **Tie**. Both are mostly silent, and both reserve one branded moment: Windows' startup chime, Apple's boot chime.

For Zient: one boot sound, no UI sounds, and a single soft click on destructive confirmations only.

### 11.7 The window itself

**Apple.** Traffic lights top-left; the green button's menu appears on hover and carries the tiling arrangements; the title bar merges into the toolbar; sidebars float and content runs beneath them ([Apple Support](https://support.apple.com/guide/mac-help/mac-window-tiling-icons-keyboard-shortcuts-mchl9674d0b0/mac), [HIG Sidebars](https://developer.apple.com/design/human-interface-guidelines/sidebars)).

**Microsoft.** Caption buttons top-right; hovering maximise reveals the snap flyout, which is the best discoverability trick in either system; every window carries a 1 px contour; an inactive window loses its Mica tint and goes neutral ([Snap](https://support.microsoft.com/en-us/windows/experience/snap-your-windows), [Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica)).

Which is better: **Microsoft**, on the hover-to-maximise flyout. It turns a hidden feature into a visible one at the exact moment of intent.

For Zient: put the tiling menu on hover of the maximise button. In GTK4 that is a `GtkWindowControls` with a popover; the cost is a day, the payoff is that nobody has to read documentation to discover tiling.

### 11.8 Perceived speed

**Apple.** Response starts on pointer-down, springs carry the motion, and the scroll-edge effect hides the seam between content and chrome so nothing appears to repaint. The measured button press is ~170 ms in, ~200 ms out ([measured-model.md](https://github.com/shayann07/liquidglass/blob/main/docs/research/measured-model.md)).

**Microsoft.** An 83 ms opacity floor for the "bare minimum" case, directional page transitions, and connected animations that carry an element from one layer to the next instead of cutting ([Motion in Windows](https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/motion)). The 2026 search rebuild is explicitly a speed and memory project ([Ars](https://arstechnica.com/gadgets/2026/12/microsoft-finally-addresses-years-of-complaints-about-windows-search/)).

Which is better: **Apple**, narrowly. It hides latency with continuity rather than with speed.

For Zient: paint on press, never on release; never show a spinner for work under 200 ms; keep the content visible while a menu opens rather than replacing it.

### 11.9 The honest failures

**macOS.**
- Contrast. An independent audit measured notification body text at 2.8:1 on a light wallpaper, stacked notifications at 1.5:1 in the worst case, Control Center icons at 2.1:1, and a nav bar title that swings between 3.1:1 and 7.2:1 depending on what is scrolling underneath ([The Crit, 6 months with Liquid Glass](https://thecrit.co/resources/liquid-glass-accessibility-audit)). Apple's fix was a Clear/Tinted setting in 26.1 and an opacity slider in 27, which is an admission that one fixed transparency cannot work over arbitrary wallpapers.
- Corner radius. Tahoe's 26 px window radius was called excessive, and worse, it was **inconsistent**: adding a toolbar to a window changed its radius ([Lapcat Software](https://www.lapcatsoftware.com/articles/2026/3/1.html)). Golden Gate pulled the default to 16 ([bremer-media](https://notes.bremer-media.com/macos/corner-radius-sizes.html)).
- Legibility of the material itself. Six Colors' reviewer, who ended up liking it, wrote that the original was hard to read where type overlapped images and translucent fields ([Six Colors](https://sixcolors.com/post/2025/11/soaping-up-liquid-glass-less-transparency-more-contrast/)).

**Windows.**
- Inconsistency across the system. PCWorld's list of things to fix leads with the UI not being one UI, alongside OneDrive's behaviour and forced Microsoft accounts ([PCWorld, March 2026](https://www.pcworld.com/article/3095077/i-use-windows-11-every-day-these-6-issues-need-fixing-asap.html)).
- Start menu. Repeatedly named the worst part of Windows 11 by reviewers ([XDA](https://www.xda-developers.com/start-menu-is-the-worst-piece-of-windows-11/)); 26H2 rebuilt it, which is itself the evidence.
- Search. Ten-second blank windows and web results ranked above local files, until December 2026 ([Ars](https://arstechnica.com/gadgets/2026/12/microsoft-finally-addresses-years-of-complaints-about-windows-search/)).

The pattern in both lists is worth more than the individual complaints: **nobody complains that the material is wrong.** They complain that the system contradicts itself (two window radii, two UIs, two search behaviours) and that it is slow. Zient's current problem is the same one, in a purer form: our stylesheet governs two widgets and Adwaita governs the rest.

---

## 10. The one page: ten decisions, ordered by how much they change the feel

Each with the value to ship and what it costs. Visual-only decisions are deliberately at the bottom. These are decisions about the system's own surfaces; the app side of the same problem is section 12, and its single highest-leverage item is the libadwaita patch in 12.11.

**1. Own every state of every control.**
Value: no Adwaita blue, no Adwaita green switch, no Adwaita focus halo; every colour from the token file.
Cost: one to two weeks of stylesheet work across roughly 40 widgets, plus the screenshot harness you already built to prove it.
Why first: this is the entire "it still feels like Linux" complaint. Nothing below matters while a stock control can appear.

**2. Answer in under 100 ms, on press, every time.**
Value: hover fill at 83 ms, pressed elevation drop e2 → e1, toggles that move on press rather than on release.
Cost: a state audit and one CSS pass.
Why second: speed is felt before beauty is seen, and a 100 ms response reads as a better-built system than a 300 ms one with nicer glass.

**3. One motion vocabulary, applied everywhere.**
Value: 167 ms entrance with `cubic-bezier(0,0,0,1)`, 167 ms exit with `cubic-bezier(1,0,1,1)` plus a fade, 250 ms for anything that moves across the screen, 83 ms for opacity only.
Cost: two days, mostly spent deleting the other curves.
Why third: mixed easing is the second-strongest "unfinished" signal after stock controls, and it is the cheapest to fix.

**4. Nothing sits flat on the wallpaper.**
Value: the elevation ladder e1/e2/e8/e16/e32/e128, each with a 1 px contour, so every surface has a shadow *and* an edge.
Cost: medium; the shadows now parse, so it is mapping, not debugging.
Why fourth: depth is what makes a screenshot read as a designed system, and it survives even when the glass does not.

**5. A type rhythm that includes Arabic.**
Value: 11/13/15/17/20/24/32 with 400 and 600 only, tabular numerals, and an explicit Arabic family in the stack.
Cost: a day, plus a font licence decision.
Why fifth: the Arabic fallback bug is visible in your own screenshots, and a system that breaks its own second language cannot feel premium to the person who speaks it.

**6. A focus and selection state that never disappears.**
Value: 2 px accent ring plus a 1 px inner contrast ring, on every focusable control, at 3:1 minimum against both neighbours.
Cost: an audit, then one shared style.
Why sixth: keyboard users judge a system by whether they can see where they are, and it is the accessibility fix with the largest visible payoff.

**7. Windows that open from where they came from and remember where they were.**
Value: open at scale 0.96 plus fade over 167 ms anchored to the launcher icon; restore last size and position per app; snap state per workspace.
Cost: shell work; the state store is small, the animation needs a shell hook.
Why seventh: this is the difference between a window appearing and a window being *placed*, and it is where macOS still beats Windows.

**8. A launcher that never shows a blank frame.**
Value: one keystroke, first results under 100 ms, app results before file results, no web results by default.
Cost: the largest engineering item on this list, because it needs an indexer.
Why eighth: it is the most-used surface in the system and the one where Windows just lost a decade.

**9. Glass as a layer discipline, with the dial.**
Value: glass only on the navigation layer and the dock; Solid / Tinted / Clear in Settings > Appearance; tint floor at 0.56 light and 0.45 over the lifted dark base.
Cost: small, and it makes the impossible things in section 9 stop mattering.
Why ninth: the glass is the part you cannot fully build, so make the part you can build obey the rule Apple itself broke and had to patch.

**10. A contrast test in CI.**
Value: a build that fails if any text-on-surface pair drops below 4.5:1, measured on all three Zient wallpapers.
Cost: half a day, reusing the pixel harness.
Why tenth: Apple shipped a material that fails WCAG on real wallpapers and spent a year adding toggles to fix it. A test is cheaper than a toggle and it never regresses.

---

## What I could not verify

- **Apple's macOS blur radii, shadow values and control heights.** Not published anywhere. The measured model I cite is iOS 27 at 3x, so its numbers describe the same material on a different platform.
- **Windows' default control heights.** Microsoft publishes touch targets (40 × 40) and two density modes, but no table of heights. The 32 / 24 figures are measured from WinUI templates, not quoted from a spec.
- **Windows' system acrylic tint and luminosity values.** The numbers in the docs are examples for a custom brush. No published default.
- **GNOME 51's blur protocol.** Taken from the investigation already done in the Zient repo, not from a vendor document, so treat its timing as a plan rather than a promise.
- **Motion timing for macOS as a whole.** The 170/200 ms figures are from one measured button; window and menu timings on macOS are unpublished and unmeasured as far as I could find.
