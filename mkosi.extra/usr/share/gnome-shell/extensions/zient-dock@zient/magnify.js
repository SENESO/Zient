/* The magnification, as arithmetic and nothing else.
 *
 * The study asks for the numbers macOS does not publish (docs/macos-study.md
 * 5.4): a 1.4x peak, a cosine falloff over three neighbours so the derivative
 * is zero at the edge and there is no step in the curve, and the icon under the
 * pointer staying under the pointer while the strip grows around it. Keeping
 * that as a pure function means it can be checked without a shell.
 */

export const MAX_SCALE = 1.4;
export const NEIGHBOURS = 3;

/* How big an icon is drawn, from its distance to the pointer in icons. */
export function scaleFor(distance) {
    const d = Math.min(Math.abs(distance), NEIGHBOURS);
    return 1 + (MAX_SCALE - 1) * 0.5 * (1 + Math.cos((Math.PI * d) / NEIGHBOURS));
}

/* The widths to draw and how far the strip moves.
 *
 * `pointerX` is in the strip's own coordinates at rest, `base` the icon size,
 * `gap` the space between icons and `padding` the strip's own padding. The
 * widths are computed from where the icons sit at rest, so they do not feed
 * back into each other; `offset` is then the shift that puts the nearest icon
 * back under the pointer once the widths have pushed everything apart.
 */
export function magnified(count, pointerX, base, gap, padding) {
    const step = base + gap;
    const widths = [];
    const restCentres = [];

    for (let i = 0; i < count; i++) {
        const centre = padding + i * step + base / 2;
        restCentres.push(centre);
        widths.push(Math.round(base * scaleFor((pointerX - centre) / step)));
    }

    let x = padding;
    let nearest = 0;
    let best = Infinity;
    let drawnCentre = 0;
    for (let i = 0; i < count; i++) {
        const centre = x + widths[i] / 2;
        if (Math.abs(pointerX - restCentres[i]) < best) {
            best = Math.abs(pointerX - restCentres[i]);
            nearest = i;
            drawnCentre = centre;
        }
        x += widths[i] + gap;
    }

    return {widths, offset: Math.round(restCentres[nearest] - drawnCentre), nearest};
}

/* How wide the strip is with those widths, so it can be centred when the
 * pointer leaves and nothing is magnified. */
export function stripWidth(count, base, gap, padding) {
    if (count <= 0)
        return padding * 2;
    return count * base + (count - 1) * gap + padding * 2;
}
