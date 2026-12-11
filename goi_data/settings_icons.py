"""
Small pictures for the Game Settings window: one beside each setting, so
it is easier to see what a setting changes.

icon_photo(name, size) -> a Tk PhotoImage (or None if PIL is missing).
They are drawn once (4x larger, then scaled down for soft edges) and
kept; a few reuse the game's own icon files (watering can, beehive …).
"""
import math
import os

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageTk
except Exception:                     # (no PIL: the settings show no pictures)
    Image = None

_HERE = os.path.dirname(os.path.abspath(__file__))
_ICONS = os.path.join(_HERE, "icons")
_CACHE = {}

# colours (the game's warm parchment look)
GRASS = (112, 150, 52, 255)
GRASS_D = (74, 108, 34, 255)
SOIL = (148, 104, 62, 255)
SOIL_D = (108, 72, 40, 255)
INK = (70, 52, 34, 255)
SUN = (246, 196, 60, 255)
NIGHT = (52, 64, 112, 255)
WATER = (52, 120, 200, 255)
RED = (206, 48, 52, 255)
GREY = (150, 146, 138, 255)
WHITE = (250, 250, 246, 255)


def _rounded(d, box, r, **kw):
    try:
        d.rounded_rectangle(box, r, **kw)
    except Exception:
        d.rectangle(box, **kw)


def _file(name, S):
    path = os.path.join(_ICONS, name)
    im = Image.open(path).convert("RGBA")
    bb = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if bb:
        im = im.crop(bb)                     # (the files' empty margins off)
    k = min(S / im.width, S / im.height)     # (grown or shrunk to fit)
    im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))),
                   Image.NEAREST if k > 2 else Image.LANCZOS)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(im, ((S - im.width) // 2, (S - im.height) // 2))
    return out


def _draw(name, S):
    """The picture at S x S pixels (S = 4 x the final size)."""
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = max(1, S // 18)                      # outline width
    u = S / 24.0                             # a 24-unit grid

    def B(x0, y0, x1, y1):
        return (x0 * u, y0 * u, x1 * u, y1 * u)

    if name == "daynight":                   # half sun, half night with a moon
        d.pieslice(B(2, 2, 22, 22), 90, 270, fill=SUN, outline=INK, width=w)
        d.pieslice(B(2, 2, 22, 22), 270, 90, fill=NIGHT, outline=INK, width=w)
        d.ellipse(B(13, 7, 19, 13), fill=(236, 232, 200, 255))
        d.ellipse(B(15, 6, 21, 12), fill=NIGHT)
    elif name == "texture":                  # a patch of textured grass
        _rounded(d, B(2, 2, 22, 22), 3 * u, fill=GRASS, outline=INK, width=w)
        for x, y in ((6, 8), (12, 6), (17, 10), (8, 15), (14, 16), (18, 18), (5, 19)):
            d.line([(x * u, (y + 2) * u), ((x + 1) * u, y * u), ((x + 2) * u, (y + 2) * u)],
                   fill=GRASS_D, width=w)
    elif name == "soilbed":                  # a drawn bed of soil in the grass
        _rounded(d, B(2, 2, 22, 22), 3 * u, fill=GRASS, outline=INK, width=w)
        d.ellipse(B(5, 6, 19, 19), fill=SOIL, outline=SOIL_D, width=w)
        for x, y in ((9, 10), (13, 13), (11, 15), (15, 10)):
            d.ellipse(B(x, y, x + 1.6, y + 1.3), fill=SOIL_D)
    elif name == "blur":                     # soft grass
        _rounded(d, B(2, 2, 22, 22), 3 * u, fill=GRASS)
        for x, y in ((6, 7), (13, 6), (17, 12), (8, 15), (14, 17)):
            d.ellipse(B(x, y, x + 4, y + 3), fill=GRASS_D)
        im = im.filter(ImageFilter.GaussianBlur(S / 22.0))
        d = ImageDraw.Draw(im)
        _rounded(d, B(2, 2, 22, 22), 3 * u, outline=INK, width=w)
    elif name == "stones":                   # a plot with its stone border
        _rounded(d, B(2, 2, 22, 22), 2 * u, fill=GREY, outline=INK, width=w)
        d.rectangle(B(6, 6, 18, 18), fill=SOIL)
        for x in (3, 8, 13, 18):
            d.line([(x * u, 2 * u), (x * u, 6 * u)], fill=INK, width=max(1, w // 2))
            d.line([(x * u, 18 * u), (x * u, 22 * u)], fill=INK, width=max(1, w // 2))
    elif name == "garden_only":              # a framed garden picture
        d.rectangle(B(2, 4, 22, 20), fill=(150, 196, 228, 255), outline=INK, width=w)
        d.polygon([(2 * u, 15 * u), (9 * u, 10 * u), (15 * u, 14 * u), (22 * u, 11 * u),
                   (22 * u, 20 * u), (2 * u, 20 * u)], fill=GRASS)
        d.ellipse(B(16, 6, 19, 9), fill=SUN)
        d.rectangle(B(2, 4, 22, 20), outline=INK, width=w)
    elif name == "rainsnow":                 # a cloud with rain and a flake
        d.ellipse(B(3, 6, 12, 14), fill=(196, 200, 210, 255))
        d.ellipse(B(8, 3, 18, 13), fill=(206, 210, 220, 255))
        d.ellipse(B(13, 7, 21, 14), fill=(196, 200, 210, 255))
        d.rectangle(B(6, 10, 18, 14), fill=(200, 204, 214, 255))
        for x in (7, 12):
            d.line([(x * u, 16 * u), ((x - 1) * u, 20 * u)], fill=WATER, width=w + 1)
        cx, cy = 17 * u, 18.5 * u
        for k in range(3):
            a = math.pi * k / 3
            d.line([(cx - math.cos(a) * 2.5 * u, cy - math.sin(a) * 2.5 * u),
                    (cx + math.cos(a) * 2.5 * u, cy + math.sin(a) * 2.5 * u)], fill=(120, 150, 190, 255), width=w)
    elif name == "hearts":                   # a red heart
        d.ellipse(B(3, 5, 12.5, 14), fill=RED)
        d.ellipse(B(11.5, 5, 21, 14), fill=RED)
        d.polygon([(3.6 * u, 11.5 * u), (12 * u, 21 * u), (20.4 * u, 11.5 * u), (12 * u, 8 * u)], fill=RED)
        d.ellipse(B(6, 7, 9, 9.5), fill=(240, 150, 150, 255))
    elif name == "drop":                     # a water drop
        d.polygon([(12 * u, 2 * u), (6 * u, 13 * u), (18 * u, 13 * u)], fill=WATER)
        d.ellipse(B(5.6, 8.5, 18.4, 21.5), fill=WATER)
        d.ellipse(B(8.5, 12, 11, 16), fill=(170, 210, 245, 255))
    elif name == "plantinfo":                # a plant with its little label
        d.line([(9 * u, 21 * u), (9 * u, 9 * u)], fill=GRASS_D, width=w + 1)
        d.ellipse(B(3, 9, 9, 13), fill=GRASS)
        d.ellipse(B(9, 6, 15, 10), fill=GRASS)
        _rounded(d, B(13, 13, 23, 21), 2 * u, fill=WHITE, outline=INK, width=w)
        d.line([(15 * u, 16 * u), (21 * u, 16 * u)], fill=INK, width=w)
        d.line([(15 * u, 18.5 * u), (19 * u, 18.5 * u)], fill=INK, width=w)
    elif name == "perf":                     # a lightning bolt: lighter, faster
        d.polygon([(14 * u, 1 * u), (5 * u, 13 * u), (11 * u, 13 * u), (9 * u, 23 * u),
                   (19 * u, 10 * u), (13 * u, 10 * u)], fill=SUN, outline=INK)
    elif name == "twilight":                 # the sun half under the horizon
        d.rectangle(B(2, 3, 22, 15), fill=(238, 160, 110, 255))
        d.rectangle(B(2, 3, 22, 8), fill=(150, 120, 170, 255))
        d.pieslice(B(7, 9, 17, 19), 180, 360, fill=SUN)
        d.rectangle(B(2, 14, 22, 21), fill=GRASS_D)
        d.rectangle(B(2, 3, 22, 21), outline=INK, width=w)
    elif name == "redraw":                   # two arrows going round
        d.arc(B(4, 4, 20, 20), 200, 340, fill=GRASS_D, width=w + 2)
        d.arc(B(4, 4, 20, 20), 20, 160, fill=GRASS_D, width=w + 2)
        d.polygon([(19 * u, 6 * u), (21 * u, 12 * u), (15.5 * u, 10 * u)], fill=GRASS_D)
        d.polygon([(5 * u, 18 * u), (3 * u, 12 * u), (8.5 * u, 14 * u)], fill=GRASS_D)
    elif name == "ff":                       # Fast Forward
        d.polygon([(3 * u, 5 * u), (12 * u, 12 * u), (3 * u, 19 * u)], fill=INK)
        d.polygon([(12 * u, 5 * u), (21 * u, 12 * u), (12 * u, 19 * u)], fill=INK)
    elif name == "clock":                    # time speed
        d.ellipse(B(2, 2, 22, 22), fill=WHITE, outline=INK, width=w + 1)
        d.line([(12 * u, 12 * u), (12 * u, 6 * u)], fill=INK, width=w + 1)
        d.line([(12 * u, 12 * u), (16.5 * u, 14 * u)], fill=INK, width=w + 1)
    elif name == "difficulty":               # a thermometer: the weather's stress
        _rounded(d, B(10, 2, 14, 17), 2 * u, fill=WHITE, outline=INK, width=w)
        d.ellipse(B(8, 15, 16, 23), fill=RED, outline=INK, width=w)
        d.rectangle(B(11.2, 8, 12.8, 17), fill=RED)
    elif name == "speaker":                  # sound effects
        d.polygon([(3 * u, 9 * u), (8 * u, 9 * u), (14 * u, 3 * u), (14 * u, 21 * u),
                   (8 * u, 15 * u), (3 * u, 15 * u)], fill=INK)
        d.arc(B(12, 7, 20, 17), 300, 60, fill=INK, width=w)
        d.arc(B(13, 4, 23, 20), 300, 60, fill=INK, width=w)
    elif name == "music":                    # a note
        d.ellipse(B(3, 15, 10, 21), fill=INK)
        d.ellipse(B(13, 13, 20, 19), fill=INK)
        d.line([(9.3 * u, 18 * u), (9.3 * u, 4 * u)], fill=INK, width=w + 1)
        d.line([(19.3 * u, 16 * u), (19.3 * u, 2 * u)], fill=INK, width=w + 1)
        d.polygon([(9.3 * u, 4 * u), (19.3 * u, 2 * u), (19.3 * u, 6 * u), (9.3 * u, 8 * u)], fill=INK)
    elif name == "grid":                     # the garden's size
        _rounded(d, B(2, 2, 22, 22), 2 * u, fill=GRASS, outline=INK, width=w)
        for k in (8.7, 15.3):
            d.line([(k * u, 2 * u), (k * u, 22 * u)], fill=INK, width=w)
            d.line([(2 * u, k * u), (22 * u, k * u)], fill=INK, width=w)
    elif name == "screen":                   # fit to the screen
        _rounded(d, B(2, 4, 22, 18), 2 * u, fill=(150, 196, 228, 255), outline=INK, width=w)
        d.rectangle(B(10, 18, 14, 21), fill=INK)
        d.line([(7 * u, 21.5 * u), (17 * u, 21.5 * u)], fill=INK, width=w)
    elif name == "fullscreen":               # four corners going out
        for (x, y, sx, sy) in ((3, 3, 1, 1), (21, 3, -1, 1), (3, 21, 1, -1), (21, 21, -1, -1)):
            d.line([(x * u, y * u), ((x + 6 * sx) * u, y * u)], fill=INK, width=w + 1)
            d.line([(x * u, y * u), (x * u, (y + 6 * sy) * u)], fill=INK, width=w + 1)
    elif name == "bird":                     # wildlife
        d.ellipse(B(5, 8, 17, 18), fill=(150, 110, 70, 255))
        d.ellipse(B(13, 5, 20, 12), fill=(150, 110, 70, 255))
        d.polygon([(20 * u, 8 * u), (23 * u, 9 * u), (20 * u, 10 * u)], fill=SUN)
        d.ellipse(B(16.5, 7, 18, 8.5), fill=INK)
        d.polygon([(5 * u, 12 * u), (1 * u, 9 * u), (2 * u, 15 * u)], fill=(120, 86, 54, 255))
        d.line([(10 * u, 18 * u), (9 * u, 22 * u)], fill=INK, width=w)
        d.line([(13 * u, 18 * u), (13 * u, 22 * u)], fill=INK, width=w)
    else:
        return None
    return im


_FILES = {
    "autowater": "can.png",
    "beehive": "beehive.png",
    "autotemp": "measuringstation.png",
    "breed": "forceps_64x64.png",
}


def icon_pil(name, size=24):
    if Image is None:
        return None
    S = size * 4
    try:
        if name in _FILES:
            im = _file(_FILES[name], S)
        elif name == "autowater_ff":         # the can, with a little Fast Forward mark
            im = _file("can.png", S)
            d = ImageDraw.Draw(im)
            u = S / 24.0
            d.polygon([(13 * u, 15 * u), (18 * u, 19 * u), (13 * u, 23 * u)], fill=INK)
            d.polygon([(18 * u, 15 * u), (23 * u, 19 * u), (18 * u, 23 * u)], fill=INK)
        else:
            im = _draw(name, S)
        if im is None:
            return None
        return im.resize((size, size), Image.LANCZOS)
    except Exception:
        return None


def icon_photo(name, size=24, master=None):
    """The setting's picture as a Tk PhotoImage (kept), or None."""
    key = (name, size)
    if key in _CACHE:
        return _CACHE[key]
    pil = icon_pil(name, size)
    ph = None
    if pil is not None:
        try:
            ph = ImageTk.PhotoImage(pil, master=master)
        except Exception:
            ph = None
    _CACHE[key] = ph
    return ph
