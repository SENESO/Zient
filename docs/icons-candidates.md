# Icon bases: what to take, what it costs

The question is how to fill the gap in `docs/icons-spec.md`: the inherited
Adwaita/Colloid tiles are flat glyphs, and hand-drawing forty icons in the
reference's register is weeks of work we do not have. So: take an open set in
the right register and reshape it. Every licence below was read on 16 December
2026 from the project's own repository metadata, not from a blog post.

| candidate | licence | register | activity | what it gives us | what it costs |
| --- | --- | --- | --- | --- | --- |
| `vinceliuice/MacTahoe-icon-theme` | GPL-3.0 | Tahoe - one release before our Golden Gate 27 reference | active: pushed 10 Sep 2026, 581 stars | the closest register on offer, a full desktop's worth of tiles, and the same author whose GTK themes we already vendor | GPL-3.0: shipping is fine, but our derived icons inherit the licence and we must ship the source SVGs and the licence text. And it is Tahoe, so the corner and the light are one generation off |
| `vinceliuice/WhiteSur-icon-theme` | GPL-3.0 | Big Sur - two generations before the reference | active, widely used | already in the repo for the GTK themes, so the licence and the vendoring path are known | the same GPL-3.0 consequence, and a register further from 27 than MacTahoe |
| `chris1111/IconSet-Tahoe-Style-Linux-Mac` | MIT | Tahoe with "Liquid Glass" effects | young: pushed 5 Sep 2026, 14 stars | a permissive licence, which means our derived set can be ours | small and unproven: fewer icons, one author, and no way to judge coverage without opening every file |
| `USBA/Cupertino-iCons`, `USBA/Cupertino-Sonoma-iCons` | none declared | Sonoma / Big Sur | stale: last push 2021 and 2023 | nothing we can use | **no licence means all rights reserved**: we cannot ship them at all, whatever their quality |
| `keeferrourke/la-capitaine-icon-theme` | custom (NOASSERTION) | mixed macOS and Material | stale: last push 2021 | a large set | a custom licence to read line by line, and a look that is not the reference's |

## The ranking

1. **MacTahoe** if the GPL-3.0 consequence is acceptable. It is the closest
   register, it is maintained, and its author's themes are already in the image,
   so there is one vendoring path and one licence file to keep current. The cost
   is real but it is a decision rather than a risk: our icon theme becomes
   GPL-3.0 and we ship its sources.
2. **chris1111's MIT set** if the derived set has to be ours. Permissive, so no
   consequence at all, but it is a 14-star repository with unknown coverage and
   it would need a survey before we promise anything on it.
3. **WhiteSur** if we want no new licence at all. It is already vendored, and a
   Big Sur register is closer to 27 than Adwaita is by a wide margin.

## What none of them fix

Every one of these sets is a *rendering* of the Mac register, not Apple's
artwork, which is what makes them shippable at all. None of them is Golden Gate
27, so the light direction, the corner and the glass will be one or two
generations off whatever we take. That is the same trade the file manager
decision made: Nemo is not Finder either, and it won because it was the closest
base with the least debt. The masks, the inset and the shadow stay ours, because
those are the dock's job and no icon set can apply them.
