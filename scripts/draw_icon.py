"""Draw amber's icon (a glowing amber drop) into amber_memory/ui/amber.ico.

    python scripts/draw_icon.py

Needs Pillow (only this script; nothing at run time). The .ico is committed, so
run this only to change the design. Sizes 16-256 px, drawn at 4x and scaled
down for smooth edges.
"""

import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "amber_memory", "ui", "amber.ico")
SIZE = 1024


def _radial(size, inner, outer, center, radius):
    """A radial gradient disc, inner colour at ``center`` fading to ``outer``."""
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pixels = image.load()
    cx, cy = center
    for y in range(size):
        for x in range(size):
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / radius
            t = min(1.0, d)
            pixels[x, y] = tuple(int(inner[i] + (outer[i] - inner[i]) * t) for i in range(3)) + (255,)
    return image


def draw() -> Image.Image:
    small = 256                                       # gradient size, scaled up later
    orb = _radial(small, (255, 228, 150), (176, 98, 14), (small * 0.38, small * 0.36),
                  small * 0.62).resize((SIZE, SIZE), Image.BICUBIC)
    mask = Image.new("L", (SIZE, SIZE), 0)
    margin = SIZE * 0.08
    ImageDraw.Draw(mask).ellipse((margin, margin, SIZE - margin, SIZE - margin), fill=255)

    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((margin * 0.6, margin * 0.6, SIZE - margin * 0.6,
                                  SIZE - margin * 0.6), fill=(232, 163, 61, 110))
    glow = glow.filter(ImageFilter.GaussianBlur(SIZE * 0.03))

    icon = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    icon.alpha_composite(glow)
    icon.paste(orb, (0, 0), mask)

    shine = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(shine).ellipse((SIZE * 0.26, SIZE * 0.2, SIZE * 0.5, SIZE * 0.38),
                                  fill=(255, 255, 255, 120))
    icon.alpha_composite(shine.filter(ImageFilter.GaussianBlur(SIZE * 0.025)))
    return icon


if __name__ == "__main__":
    image = draw()
    sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]
    image.resize((256, 256), Image.LANCZOS).save(OUT, sizes=sizes)
    print("wrote", os.path.abspath(OUT))
