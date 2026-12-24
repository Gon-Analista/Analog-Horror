"""The inventory icons (game/assets/textures/items.png: one
32x32 cell per item, in the order of Inventory.ICONS) are pictures of the
models: gen_gear_3d.py takes them and sheet() reduces them, with a dark
outline so they read on any background.
"""
from PIL import Image, ImageDraw, ImageFilter

S = 32          # icon size
B = S * 4       # drawn at 4x
ORDER = ["hand", "flashlight", "camcorder", "battery", "tape"]


def hand() -> Image.Image:
    """An open hand, faint: "empty"."""
    im = Image.new("RGBA", (B, B), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = (150, 140, 128, 150)
    d.rounded_rectangle((40, 58, 92, 110), 14, fill=c)
    for i, x in enumerate((42, 55, 68, 81)):
        d.rounded_rectangle((x, 22 + abs(i - 1.5) * 6, x + 10, 70), 5, fill=c)
    d.rounded_rectangle((18, 62, 50, 76), 6, fill=c)
    return im


def reduce(im: Image.Image) -> Image.Image:
    small = im.resize((S, S), Image.BOX)
    # A dark outline: the alpha grown by a pixel, under the icon.
    a = small.split()[3].point(lambda v: 255 if v > 40 else 0)
    ring = a.filter(ImageFilter.MaxFilter(3))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste((8, 6, 6, 220), (0, 0), ring)
    out.alpha_composite(small)
    return out


def sheet(pictures: dict) -> Image.Image:
    """The whole items.png, from a picture of each item (gen_gear_3d.py)."""
    out = Image.new("RGBA", (S * len(ORDER), S), (0, 0, 0, 0))
    for i, name in enumerate(ORDER):
        out.paste(reduce(hand() if name == "hand" else pictures[name]), (i * S, 0))
    return out

