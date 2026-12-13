"""Contrast measured over the real wallpapers, not over a flat colour.

The material is translucent, so text on a glass surface sits over whatever the
wallpaper puts behind it. A pair that passes against a flat surface can fail
over the bright part of a photograph, which is the failure Apple shipped and
then spent a year adding toggles for. This test composites the material tint
over sampled colours from every wallpaper the image ships and fails the build
if any text-on-surface pair drops below 4.5:1.

The samples come from tools/wallpaper-sample.py, and each carries its
wallpaper's sha256: if a wallpaper changes and the sample is not regenerated,
this test fails rather than measuring the old picture.
"""

import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"
SAMPLES = ROOT / "mkosi.extra/usr/share/zient/theme/wallpaper-samples.json"
BACKGROUNDS = ROOT / "mkosi.extra/usr/share/backgrounds/zient"
TEXT_FLOOR = 4.5


def parse(value):
    """A token colour to (r, g, b, a)."""
    value = value.strip()
    if value.startswith("#"):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5)) + (1.0,)
    numbers = [float(n) for n in value[value.index("(") + 1:value.index(")")].split(",")]
    return tuple(numbers[:3]) + (numbers[3] if len(numbers) > 3 else 1.0,)


def luminance(colour):
    parts = [c / 255 for c in colour[:3]]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one, other):
    first, second = luminance(one), luminance(other)
    high, low = max(first, second), min(first, second)
    return (high + 0.05) / (low + 0.05)


def over(colour, background):
    """Composite a translucent colour over an opaque one."""
    red, green, blue, alpha = colour
    return tuple(round(background[i] * (1 - alpha) + (red, green, blue)[i] * alpha) for i in range(3))


class TheSamples(unittest.TestCase):
    def setUp(self):
        self.samples = json.loads(SAMPLES.read_text(encoding="utf-8"))

    def test_every_shipped_wallpaper_has_a_sample(self):
        shipped = {path.name for path in BACKGROUNDS.iterdir()
                   if path.suffix.lower() in (".png", ".jpg", ".jpeg")}
        sampled = {entry["file"] for entry in self.samples["wallpapers"]}
        self.assertEqual(shipped, sampled, "run tools/wallpaper-sample.py")

    def test_no_sample_is_of_an_older_picture(self):
        for entry in self.samples["wallpapers"]:
            path = BACKGROUNDS / entry["file"]
            self.assertTrue(path.is_file(), entry["file"])
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(digest, entry["sha256"],
                             "%s changed; run tools/wallpaper-sample.py" % entry["file"])


class TextOnTheMaterial(unittest.TestCase):
    def setUp(self):
        self.document = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.samples = json.loads(SAMPLES.read_text(encoding="utf-8"))

    def worst(self, mode, surface_token):
        """The worst text-on-surface ratio over every wallpaper and every sample."""
        values = self.document["modes"][mode]
        text = parse(values["text"])
        surface = parse(values[surface_token])
        worst = None
        for entry in self.samples["wallpapers"]:
            for colour in entry["colours"]:
                behind = over(surface, tuple(colour))
                ratio = contrast(text, behind)
                if worst is None or ratio < worst[0]:
                    worst = (ratio, entry["file"], tuple(colour))
        return worst

    def test_text_on_glass_clears_4_5_over_every_wallpaper(self):
        for mode in ("light", "dark"):
            ratio, wallpaper, colour = self.worst(mode, "material-tint")
            self.assertGreaterEqual(
                ratio, TEXT_FLOOR,
                "%s: text on the material over %s at rgb%s is %.2f:1"
                % (mode, wallpaper, colour, ratio))

    def test_text_on_the_opaque_surfaces_clears_4_5(self):
        for mode in ("light", "dark"):
            values = self.document["modes"][mode]
            text = parse(values["text"])
            for token in ("surface", "surface-raised", "surface-sunken", "control-bg"):
                ratio = contrast(text, parse(values[token]))
                self.assertGreaterEqual(ratio, TEXT_FLOOR,
                                        "%s: text on %s is %.2f:1" % (mode, token, ratio))

    def test_the_material_is_opaque_enough_to_carry_text(self):
        # The floor the brief asks for: 0.56 light, 0.45 over the lifted dark base.
        for mode, floor in (("light", 0.56), ("dark", 0.45)):
            _, _, _, alpha = parse(self.document["modes"][mode]["material-tint"])
            self.assertGreaterEqual(alpha, floor, "%s material tint is %.2f" % (mode, alpha))


if __name__ == "__main__":
    unittest.main()
