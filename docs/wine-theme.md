# The colours of programs running under Wine

## 1. What Wine can do, and what it cannot

Wine takes its colours from one place: `HKCU\Control Panel\Colors`, which holds
thirty-one values, each three decimal numbers (`R G B`), plus one key that tells a
program whether to use a light or a dark interface
(`HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize`).

That is all we have. Any program that draws its own interface (the Office ribbon,
the AutoCAD canvas, any game) will not be coloured, and we will not say it is.

## 2. Where the colours come from

From the same `tokens.json` the stylesheet is generated from. `tokens.json` has a
`wine` block that maps every Windows name to a name in our palette (a name, not a
value):

```json
"ActiveBorder": "border-strong",
"Window": "surface",
"Hilight": "accent"
```

`tools/wine-theme-build.py` reads that block, resolves each name to its value in
both modes (light and dark), flattens any translucent colour to the solid colour
that shows on our surface (for example `rgba(0,0,0,0.14)` over `#FBF9F6` comes out
`216 214 212`), and writes `/usr/share/zient/wine/theme.json`. The test fails if the
file is not up to date.

## 3. How it reaches the prefix

`zient-wine install` adds a step straight after `wineboot`: it writes a `.reg` file
inside the prefix and imports it with `wine reg import`. Which means every prefix
made after that takes Zient's colours from the first moment.

`zient-wine retheme` rewrites the colours for every existing prefix, because a
prefix keeps the colours it was created with. `--mode light|dark` picks the mode
(light by default), and `--dry-run` says what it will do without doing it.

## 4. What is verified and what is not

**Verified:** the 31 names come from a published table of `[Control Panel\Colors]`
entries (the Windows 10 table); every name points at a colour that exists in both
modes; every value is three decimal numbers between 0 and 255; a translucent colour
is flattened correctly (a test computes it itself); the `AppsUseLightTheme` key
follows the mode; the install plan contains the step after `wineboot`;
`retheme --dry-run` finds the prefixes. 754 tests pass.

**Not verified:** no real Wine ran here, so no Windows program has opened and seen
these colours. The file was generated and checked, and the registry was written as
text, but `wine reg import` itself has never run. The first person to run
`zient-wine install` on a machine with Wine is the one who can say the look is
right.

**One difference from the brief:** the brief says 30 colours, and the published
table has 31. The extra one is `ButtonAlternateFace`, and it is left in: a program
that does not read it is unaffected, and a program that does read it finds it.
