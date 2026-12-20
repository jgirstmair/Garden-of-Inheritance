"""
Tile Canvas Module

Provides the TileCanvas widget for displaying individual garden plots.
Each tile shows a plant's icon, health bar, water bar, and status badges.
"""

import math
import random
import tkinter as tk
import functools
from plant import Plant

try:
    from PIL import Image as _PilImage, ImageTk as _PilImageTk
    _PIL_AVAILABLE = True
except ImportError:
    _PIL_AVAILABLE = False


def _find_base_image(pil_imgs, mode, season, vi, bucket):
    """
    Return the best available PIL image for (mode, season, vi, bucket).

    Fallback order (most-specific to least):
      1. Exact (mode, season, vi, bucket)
      2. Same season, nearest lower vi
      3. Any other season, same vi
      4. Any other season, nearest lower vi
    Returns None only if pil_imgs has nothing at all for this mode.
    """
    # 1. Exact match
    img = pil_imgs.get((mode, season, vi, bucket))
    if img is not None:
        return img
    # 2. Same season, nearest lower vi
    for v in range(vi - 1, -1, -1):
        img = pil_imgs.get((mode, season, v, bucket))
        if img is not None:
            return img
    # 3 & 4. Other seasons
    _SEASON_ORDER = ('spring', 'summer', 'autumn', 'winter')
    for s in _SEASON_ORDER:
        if s == season:
            continue
        img = pil_imgs.get((mode, s, vi, bucket))
        if img is not None:
            return img
        for v in range(vi - 1, -1, -1):
            img = pil_imgs.get((mode, s, v, bucket))
            if img is not None:
                return img
    return None


# ============================================================================
# Small seasonal things on empty grass (experiment: GRASS_DECOR = False
# turns it off). Drawn ONCE per design in daylight colours and baked into
# the grass picture the plot already uses — no extra canvas items, nothing
# per frame; for each light level only toned like the grass under it.
# ============================================================================

GRASS_DECOR = True

# How snow is SHOWN (the weather's cover itself is unchanged): only a narrow
# band of the cover (SNOW_VISUAL_WINDOW wide, around SNOW_VISUAL_CENTER) is
# drawn as the see-through, half-snowy look; below it the plot is green,
# above it white. 0.15 = 15 % of the old in-between look; 1.0 = as before.
SNOW_VISUAL_WINDOW = 0.15
SNOW_VISUAL_CENTER = 0.20       # (a little snow already shows: one snowy hour)


def snow_visual(cover):
    """The cover as it is drawn (see SNOW_VISUAL_WINDOW / _CENTER)."""
    w = max(0.01, min(1.0, SNOW_VISUAL_WINDOW))
    c = SNOW_VISUAL_CENTER if w < 1.0 else 0.5
    v = (float(cover) - (c - w / 2.0)) / w
    v = max(0.0, min(1.0, v))
    return v * v * (3.0 - 2.0 * v) if w < 1.0 else v      # (soft at both ends)
_DECOR_LAYERS = {}      # (kind, design, size, grass colour) -> RGBA layer (daylight)
_DECOR_TONE = {}        # (season, vi, bucket) -> per-channel (gain, offset)


def _decor_kind(season, base_season, snow_bkt):
    """What lies on the grass: snowballs on snow, twigs in autumn and in a
    winter without snow, flowers in spring, tall grass in summer."""
    if snow_bkt >= 3:
        return "snow"
    if snow_bkt > 0:
        return None                  # (snow coming / going: nothing)
    if season == "winter":
        return "bare"
    return {"spring": "spring", "summer": "summer", "autumn": "autumn"}.get(base_season)


def _leaf_picture(rng, col, S, maple=False, kind=None):
    """One fallen leaf, drawn S times larger than it will show: a maple
    (five pointed lobes, deep cuts between them), an oak (rounded lobes)
    or a pointed leaf with a toothed edge (beech, linden), each with its
    stem and veins. `kind`: "maple", "oak" or "pointed"."""
    import math
    from PIL import ImageDraw as _D
    kind = kind or ("maple" if maple else "pointed")
    dark = tuple(int(c * 0.55) for c in col)
    vein = tuple(int(c * 0.48) for c in col)
    L = rng.uniform(10.0, 12.5) * S                # leaf length (blade)
    pad = int(S * 3)
    size = int(L * 1.6) + 2 * pad
    im = _PilImage.new("RGBA", (size, size), (0, 0, 0, 0))
    d = _D.Draw(im)
    cx, base_y = size / 2, size / 2 + L / 2        # leaf points up from its base
    ow = max(1, int(S * 0.45))
    if kind == "maple":
        # five lobes, each a sharp point with a tooth on either side, and
        # deep, round-bottomed cuts between them; the stem in the bottom cut
        R = L * 0.62
        cy = base_y - R * 0.80
        lobes = [(-212, 0.62), (-152, 0.92), (-90, 1.0), (-28, 0.92), (32, 0.62)]
        pts = [(cx, cy + R * 0.30)]                 # the bottom cut, at the stem
        for i, (ang, rr) in enumerate(lobes):
            a = math.radians(ang)
            def P(da, r):
                return (cx + math.cos(a + math.radians(da)) * R * r,
                        cy + math.sin(a + math.radians(da)) * R * r)
            pts += [P(-25, 0.50 * rr + 0.04), P(-19, 0.80 * rr), P(-12, 0.72 * rr),
                    P(-6, 0.90 * rr), P(0, 1.04 * rr), P(6, 0.90 * rr), P(12, 0.72 * rr),
                    P(19, 0.80 * rr), P(25, 0.50 * rr + 0.04)]
            if i < len(lobes) - 1:                  # the cut to the next lobe
                am = math.radians((ang + lobes[i + 1][0]) / 2)
                pts.append((cx + math.cos(am) * R * 0.36, cy + math.sin(am) * R * 0.36))
        d.polygon(pts, fill=col + (252,), outline=dark + (255,), width=ow)
        for ang, rr in lobes:                       # veins out to each point
            a = math.radians(ang)
            d.line([(cx, cy), (cx + math.cos(a) * R * rr * 0.88,
                               cy + math.sin(a) * R * rr * 0.88)],
                   fill=vein + (215,), width=max(1, int(S * 0.38)))
        d.line([(cx, cy), (cx + S * 0.3, base_y + S * 0.6)], fill=vein + (245,),
               width=max(1, int(S * 0.6)))         # the stem
        return im
    if kind == "oak":
        # long, with 4-5 rounded lobes a side, narrow at the stem
        W = L * rng.uniform(0.62, 0.70)
        nl = rng.choice((4, 5))
        left, right = [], []
        for k in range(61):
            t = k / 60.0
            env = (math.sin(math.pi * min(1.0, t * 1.08)) ** 0.55) * (0.55 + 0.45 * t ** 0.4)
            wav = 0.50 + 0.50 * abs(math.sin(math.pi * nl * t + 0.3)) ** 0.6
            w = W / 2 * env * wav
            yy = base_y - L * t
            left.append((cx - w, yy))
            right.append((cx + w, yy))
        d.polygon(left + right[::-1], fill=col + (252,), outline=dark + (255,), width=ow)
        d.line([(cx, base_y), (cx, base_y - L * 0.93)], fill=vein + (230,),
               width=max(1, int(S * 0.45)))
        for j in range(1, nl + 1):                  # a vein into each lobe
            t = (j - 0.2) / (nl + 0.3)
            yy = base_y - L * t
            env = (math.sin(math.pi * min(1.0, t * 1.08)) ** 0.55) * (0.55 + 0.45 * t ** 0.4)
            for sgn in (-1, 1):
                d.line([(cx, yy + L * 0.05), (cx + sgn * W / 2 * env * 0.8, yy)],
                       fill=vein + (160,), width=max(1, int(S * 0.25)))
        d.line([(cx, base_y), (cx - S * 0.3, base_y + S * 1.6)], fill=vein + (245,),
               width=max(1, int(S * 0.6)))         # the stem
        return im
    # a pointed leaf: widest a little below the middle, a sharp tip, and a
    # toothed edge
    W = L * rng.uniform(0.60, 0.70)
    left, right = [], []
    n = 40
    for k in range(n + 1):
        t = k / float(n)                            # 0 = base, 1 = tip
        w = W / 2 * (math.sin(math.pi * t) ** 0.7) * (1.0 - 0.30 * t)
        if 0.12 < t < 0.92 and k % 2:
            w *= 0.86                               # the teeth
        yy = base_y - L * t
        left.append((cx - w, yy))
        right.append((cx + w, yy))
    d.polygon(left + right[::-1], fill=col + (252,), outline=dark + (255,), width=ow)
    d.line([(cx, base_y), (cx, base_y - L * 0.95)], fill=vein + (230,),
           width=max(1, int(S * 0.45)))             # the midrib
    for t in (0.25, 0.42, 0.59, 0.76):              # side veins
        yy = base_y - L * t
        w = W / 2 * (math.sin(math.pi * t) ** 0.7) * (1.0 - 0.30 * t) * 0.85
        for sgn in (-1, 1):
            d.line([(cx, yy), (cx + sgn * w, yy - L * 0.13)], fill=vein + (160,),
                   width=max(1, int(S * 0.25)))
    d.line([(cx, base_y), (cx + S * 0.3, base_y + S * 1.6)], fill=vein + (245,),
           width=max(1, int(S * 0.6)))             # the stem
    return im


import collections as _collections

_PENCIL = {}


def _pencil_photo(size, master):
    """The quill (icons/quill.png) at `size` px, for the notebook mark."""
    hit = _PENCIL.get(size)
    if hit is not None:
        return hit
    try:
        import os
        from PIL import Image, ImageTk, ImageFilter
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "quill.png")
        src = Image.open(path).convert("RGBA")
        # a dark rim behind it, so its thin outline still reads on grass when small
        pad = 6
        big = Image.new("RGBA", (src.width + 2 * pad, src.height + 2 * pad), (0, 0, 0, 0))
        big.paste(src, (pad, pad), src)
        rim = (big.getchannel("A").point(lambda v: 255 if v > 80 else 0)
               .filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(0.8)))
        back = Image.new("RGBA", big.size, (40, 28, 18, 0))
        back.putalpha(rim)
        im = Image.alpha_composite(back, big).resize((size, size), Image.LANCZOS)
        ph = ImageTk.PhotoImage(im, master=master)
    except Exception:
        return None
    _PENCIL[size] = ph
    return ph
_PERSONAL_PIL = _collections.OrderedDict()   # key -> PIL picture (a plot's own tracks/leaves)
PERSONAL_PIL_MAX = 1500         # (~30 MB)
SHARED_PHOTO_MAX = 2400         # PhotoImages shared by plots; beyond, the oldest unused go


def _trim_photo_cache(app, cache):
    """Let the oldest shared pictures go that no plot shows now, down to
    four fifths of SHARED_PHOTO_MAX (they are made again when needed)."""
    try:
        used = set()
        tiles = app._all_plot_tiles() if hasattr(app, "_all_plot_tiles") else []
        for t in tiles:
            used.add(getattr(t, "_bg_cache_key", None))
        goal = int(SHARED_PHOTO_MAX * 0.8)
        for k in list(cache.keys()):
            if len(cache) <= goal:
                break
            if k not in used:
                del cache[k]
    except Exception:
        pass


_DECOR_FLOWERS = {}             # (kind, design) -> its flowers, (x, y) as parts of the plot


def decor_flower_spots(tile):
    """Where the little flowers in the grass of this plot are (canvas
    points), as it shows now: for bees and butterflies; [] if none."""
    dk = getattr(tile, "_decor_now", None)
    if not dk:
        return []
    fl = _DECOR_FLOWERS.get(tuple(dk))
    if not fl:
        return []
    try:
        w = int(getattr(tile, "w", 0) or tile.winfo_width() or 85)
        h = int(tile.winfo_height() or w)
    except Exception:
        w = h = 85
    return [(int(fx * w), int(fy * h)) for fx, fy in fl]


def _decor_layer(kind, design, size, grass_rgb, tex=None):
    """The layer for one design (cached): an RGBA picture of `size`.
    `tex`: the ground picture in daylight (snow heaps are made of it)."""
    key = (kind, design, size, grass_rgb)
    lay = _DECOR_LAYERS.get(key)
    if lay is not None:
        return lay
    import math, random as _r
    from PIL import ImageDraw as _D
    W, H = size
    S = 4                                    # drawn 4x, then scaled down
    im = _PilImage.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = _D.Draw(im)
    import zlib
    rng = _r.Random(zlib.crc32(f"{kind}:{design}".encode()))     # (the same every run)

    def spot(top=0.16, bottom=0.92):
        # anywhere but the corners (the number top right, the note corner
        # bottom right) and the very edges
        for _ in range(60):
            x = rng.uniform(0.07, 0.93) * W
            y = rng.uniform(top, bottom) * H
            if x > 0.70 * W and y > 0.72 * H:
                continue                        # (the note corner)
            if x > 0.55 * W and y < 0.24 * H:
                continue                        # (the number)
            return x, y
        return 0.4 * W, 0.6 * H

    # (shape: blades, height px, spread px, lean, arching)
    SHAPES = {"tuft": ((6, 9), (6, 10), 2.0, 0.5, 0.0),
              "tall": ((4, 6), (14, 20), 1.4, 0.3, 0.0),
              "wide": ((8, 12), (5, 8), 4.2, 0.9, 0.0),
              "arch": ((5, 8), (9, 14), 1.8, 0.4, 1.0)}

    def clumps(n, dark, mid, pale, seeds=0.0, scale=(0.7, 1.3), seed_col=(176, 162, 112)):
        """`n` clumps of grass, each its own shape and size; a seed head
        on some tall ones (`seeds`: how often)."""
        for _ in range(n):
            x, y = spot(top=0.30)
            shape = rng.choice(("tuft", "tuft", "tall", "wide", "arch"))
            (b0, b1), (h0, h1), spread, lean0, arch = SHAPES[shape]
            k = rng.uniform(*scale)                      # this clump's size
            side = rng.choice((-1, 1))
            d.ellipse([x * S - spread * 1.3 * k * S, y * S - 0.7 * S,
                       x * S + spread * 1.3 * k * S, y * S + 0.9 * S], fill=dark + (40,))
            heads = rng.randint(1, 2) if (shape == "tall" and rng.random() < seeds) else 0
            for b in range(rng.randint(b0, b1)):
                hgt = rng.uniform(h0, h1) * k * S
                lean = rng.uniform(-lean0, lean0) + side * arch * rng.uniform(0.6, 1.0)
                x0 = x * S + rng.uniform(-spread, spread) * k * S
                pts = [(x0 + lean * hgt * (t / 6.0) ** (1.6 if arch else 2.0),
                        y * S - hgt * (t / 6.0) * (1.0 - 0.25 * arch * (t / 6.0)))
                       for t in range(7)]
                colr = (mid if b % 3 == 0 else pale if b % 5 == 4 else dark)
                d.line(pts, fill=colr + (250,), width=int(S * rng.uniform(1.2, 1.6)))
                if b < heads:
                    tx, ty = pts[-1]
                    d.ellipse([tx - 0.8 * S, ty - 2.2 * S, tx + 0.8 * S, ty + 0.5 * S],
                              fill=seed_col + (230,))

    def tex_clumps(n, scale, light=1.40, dark=0.66, tint=(206, 232, 96), lines=False,
                   dry=None):
        """(dry: (dark, light) straw colours — the same clump, gone dry)"""
        """`n` round, bushy clumps made of the grass texture itself:
        brighter on top, darker at the foot, short blade tips on top."""
        from PIL import ImageFilter as _F, ImageChops as _C
        if tex is None:
            return
        tS = tex.convert("RGB").resize((W * S, H * S), _PilImage.NEAREST)
        for _ in range(n):
            x, y = spot(top=0.34, bottom=0.90)
            k = rng.uniform(*scale)
            w = rng.uniform(8, 12) * k * S
            # (a fan of blades: as tall as it is wide, dry tufts a bit taller)
            h = w * (rng.uniform(1.0, 1.3) if dry is not None else rng.uniform(0.85, 1.15))
            cx, foot = x * S, y * S
            # an airy clump: a fan of single tapered blades from a small,
            # low base, the ground showing between them
            mask = _PilImage.new("L", im.size, 0)
            md = _D.Draw(mask)
            md.ellipse([cx - w * 0.24, foot - h * 0.14, cx + w * 0.24, foot + h * 0.08],
                       fill=120)                                  # the base
            nbl = rng.randint(12, 18) if dry is not None else rng.randint(9, 15)
            for _bl in range(nbl):
                bx = cx + rng.uniform(-0.36, 0.36) * w
                bh = h * rng.uniform(0.55, 1.15)
                lean = (bx - cx) / (w * 0.3) * rng.uniform(0.15, 0.45) * bh \
                    + rng.uniform(-0.12, 0.12) * bh             # fanning outwards
                bw = S * rng.uniform(0.45, 0.75)                  # half its width at the foot
                tip = (bx + lean, foot - bh)
                mid = (bx + lean * 0.45, foot - bh * 0.55)
                md.polygon([(bx - bw, foot), (mid[0] - bw * 0.6, mid[1]), tip,
                            (mid[0] + bw * 0.6, mid[1]), (bx + bw, foot)], fill=255)
            mask = mask.filter(_F.GaussianBlur(S * 0.12))
            # its own grass, from elsewhere in the picture (on the pixel grid)
            src = _C.offset(tS, rng.randrange(-20, 20) * S, rng.randrange(-20, 20) * S)
            if dry is not None:
                from PIL import ImageOps as _O
                src = _O.colorize(src.convert("L"), black=dry[0], white=dry[1])
            lit = src.point(lambda v: min(255, int(v * light + 6)))
            shd = src.point(lambda v: int(v * dark))
            if tint is not None:
                lit = _PilImage.blend(lit, _PilImage.new("RGB", im.size, tint), 0.28)
            grad = _PilImage.new("L", (1, 256))
            for v in range(256):                                # top light, foot dark
                grad.putpixel((0, v), max(0, min(255, int(255 * (1.35 - v / 175.0)))))
            top_y, bot_y = int(foot - h), int(foot + h * 0.15)
            gmask = _PilImage.new("L", im.size, 0)
            gm = grad.resize((im.size[0], max(1, bot_y - top_y)))
            gmask.paste(gm, (0, top_y))
            body = _PilImage.composite(lit, shd, gmask)
            # the blades in smooth shades of the grass (straw when dry): the
            # busy texture alone made thin blades vanish; a touch of it stays
            if dry is not None:
                c_hi, c_lo = dry[1], dry[0]
            else:
                c_hi = tuple(min(255, int(v * 1.45 + 10)) for v in (gr, gg, gb))
                if tint is not None:
                    c_hi = tuple(int(a_ * 0.75 + b_ * 0.25) for a_, b_ in zip(c_hi, tint))
                c_lo = (int(gr * 0.62), int(gg * 0.70), int(gb * 0.40))
            smooth = _PilImage.composite(_PilImage.new("RGB", im.size, c_hi),
                                         _PilImage.new("RGB", im.size, c_lo), gmask)
            body = _PilImage.blend(smooth, body, 0.30).convert("RGBA")
            # a soft shade at its foot
            sh = _PilImage.new("RGBA", im.size, (0, 0, 0, 0))
            _D.Draw(sh).ellipse([cx - w * 0.55, foot - h * 0.12, cx + w * 0.6, foot + h * 0.28],
                                fill=(int(gr * 0.42), int(gg * 0.48), int(gb * 0.28), 95))
            im.alpha_composite(sh.filter(_F.GaussianBlur(S * 0.8)))
            if lines:
                # a hint of shade between the blades: a few thin darker
                # strokes rising from the foot
                ln = _PilImage.new("RGBA", im.size, (0, 0, 0, 0))
                lnd = _D.Draw(ln)
                shade_c = ((int(dry[0][0] * 0.9), int(dry[0][1] * 0.9), int(dry[0][2] * 0.9), 95)
                           if dry is not None else
                           (int(gr * 0.50), int(gg * 0.58), int(gb * 0.32), 95))
                for _l in range(rng.randint(3, 5)):
                    lx = cx + rng.uniform(-0.38, 0.38) * w
                    lh = h * rng.uniform(0.45, 0.85)
                    lean = rng.uniform(-0.25, 0.25) * lh
                    lnd.line([(lx, foot), (lx + lean * 0.5, foot - lh * 0.5), (lx + lean, foot - lh)],
                             fill=shade_c, width=max(1, int(S * 0.6)))
                body = _PilImage.alpha_composite(body, ln)
            body.putalpha(mask)
            im.alpha_composite(body)

    flowers = []

    def flower(x, y, pet, mid, r):
        flowers.append((x / W, y / H))           # (for the bees and butterflies)
        for k_ in range(5):
            a_ = k_ * 2 * math.pi / 5 + rng.uniform(0, 1)
            px, py = x * S + math.cos(a_) * r, y * S + math.sin(a_) * r
            d.ellipse([px - r * 0.75, py - r * 0.75, px + r * 0.75, py + r * 0.75],
                      fill=pet + (235,))
        d.ellipse([x * S - r * 0.55, y * S - r * 0.55, x * S + r * 0.55, y * S + r * 0.55],
                  fill=mid + (245,))

    gr, gg, gb = grass_rgb
    if kind == "spring":
        cols = [((246, 243, 232), (236, 196, 60)),    # daisy
                ((150, 182, 226), (246, 226, 120)),   # forget-me-not
                ((240, 214, 80), (214, 160, 40))]     # a small yellow one
        # mostly young grass (clumps with a hint of shade between the
        # blades); a flower on about one plot in three
        tex_clumps(rng.randint(2, 4), (0.6, 1.0), tint=(190, 238, 96), lines=True)
        for _ in range(rng.choice((0, 0, 0, 0, 1, 1, 2))):
            x, y = spot()
            pet, mid = rng.choice(cols)
            flower(x, y, pet, mid, rng.uniform(1.5, 2.1) * S)
    elif kind == "summer":
        # round, bushy clumps of the grass itself, different sizes; a dry,
        # pale tuft now and then; a summer flower very rarely
        tex_clumps(rng.randint(4, 7), (0.6, 1.35), lines=True)
        if rng.random() < 0.45:
            tex_clumps(rng.randint(1, 2), (0.85, 1.2), light=1.22, dark=0.74, tint=None,
                       lines=True, dry=((122, 104, 52), (232, 210, 136)))
        if rng.random() < 0.15 or design == 5:     # (about one plot in ten)
            pet, mid = rng.choice([((196, 52, 40), (60, 40, 30)),        # poppy
                                   ((86, 116, 204), (60, 70, 140)),      # cornflower
                                   ((244, 242, 232), (230, 190, 60))])   # chamomile
            x, y = spot()
            flower(x, y, pet, mid, rng.uniform(1.6, 2.0) * S)
    elif kind in ("autumn", "bare"):
        if kind == "autumn":                     # dry, straw-coloured clumps
            tex_clumps(rng.randint(1, 3), (0.9, 1.35), light=1.28, dark=0.70, tint=None,
                       lines=True, dry=((126, 98, 50), (238, 206, 128)))
        else:                                    # winter: greyer, flattened
            clumps(rng.randint(0, 2), (104, 90, 66), (146, 130, 100), (178, 164, 132),
                   scale=(0.5, 0.8))
        n_twigs = (rng.randint(2, 3) if kind == "bare"
                   else (1 if rng.random() < 0.2 else 0))        # autumn: now and then
        for _ in range(n_twigs):
            x, y = spot()
            L = rng.uniform(13, 20) * S
            a = rng.uniform(-0.5, 0.5) + (0 if rng.random() < 0.5 else math.pi)
            x2, y2 = x * S + math.cos(a) * L, y * S + math.sin(a) * L * 0.5
            wood = rng.choice([(74, 50, 30), (86, 58, 34), (66, 46, 30)])
            d.line([(x * S, y * S + 0.6 * S), (x2, y2 + 0.6 * S)], fill=(40, 30, 20, 90),
                   width=int(S * 1.8))                                # its shade
            d.line([(x * S, y * S), (x2, y2)], fill=wood + (250,), width=int(S * 2.0))
            d.line([(x * S, y * S - 0.4 * S), (x2, y2 - 0.4 * S)], fill=(168, 128, 86, 150),
                   width=int(S * 0.5))                                # the light edge
            for _k in range(rng.randint(1, 2)):          # a side twig or two
                f = rng.uniform(0.3, 0.7)
                bx, by = x * S + (x2 - x * S) * f, y * S + (y2 - y * S) * f
                b_a = a + rng.choice((-1, 1)) * rng.uniform(0.5, 0.9)
                bl = L * rng.uniform(0.25, 0.4)
                d.line([(bx, by), (bx + math.cos(b_a) * bl, by + math.sin(b_a) * bl * 0.5)],
                       fill=wood + (245,), width=int(S * 1.4))
        # (the fallen leaves are a layer of their own: _leaf_layer, new each day)
    elif kind == "snow":
        # a low heap or two: a few overlapping mounds, lit from above,
        # shaded blue-grey low down, a soft shadow at the foot
        from PIL import ImageFilter as _F, ImageChops as _C
        n_heaps = rng.choice((1, 1, 1, 2))
        sizes = sorted((rng.uniform(8, 24) for _ in range(n_heaps)), reverse=True)
        for wid_px in sizes:                     # big and small heaps
            x, y = spot(top=0.40, bottom=0.88)
            wid = wid_px * S
            hgt = wid * rng.uniform(0.45, 0.60)
            bumps = [(x * S, wid * 0.62, hgt)]   # the main mound
            for _b in range(rng.randint(1, 3)):  # and smaller ones beside it
                off = rng.uniform(0.18, 0.36) * wid * rng.choice((-1, 1))
                bumps.append((x * S + off, wid * rng.uniform(0.35, 0.5),
                              hgt * rng.uniform(0.45, 0.75)))
            foot = y * S
            # the shadow, a little to the right
            sh = _PilImage.new("RGBA", im.size, (0, 0, 0, 0))
            _D.Draw(sh).ellipse([x * S - wid * 0.50, foot - hgt * 0.10, x * S + wid * 0.70,
                                 foot + hgt * 0.26], fill=(70, 92, 140, 80))
            im.alpha_composite(sh.filter(_F.GaussianBlur(S * 0.8)))
            body = _PilImage.new("L", im.size, 0)
            bd = _D.Draw(body)
            for bx, bw, bh in bumps:              # each mound a half-ellipse
                bd.ellipse([bx - bw / 2, foot - bh, bx + bw / 2, foot + bh], fill=255)
            bd.rectangle([0, foot, im.size[0], im.size[1]], fill=0)   # (flat foot)
            shade = _PilImage.new("RGBA", im.size, (128, 148, 188, 255))
            lit = _PilImage.new("RGBA", im.size, (0, 0, 0, 0))
            ld = _D.Draw(lit)
            for bx, bw, bh in bumps:              # the lit upper part, shifted up-left
                ld.ellipse([bx - bw / 2 - S * 0.4, foot - bh - S * 0.4,
                            bx + bw / 2 - bw * 0.18, foot + bh * 0.10],
                           fill=(236, 242, 250, 255))
            for bx, bw, bh in bumps:              # a bright rim on top
                ld.ellipse([bx - bw * 0.30, foot - bh - S * 0.2,
                            bx + bw * 0.12, foot - bh * 0.55], fill=(255, 255, 255, 235))
            if tex is not None:
                # made of the snow around it: its own texture, but lit
                # brighter on top and bluer in the shade, the two blending
                # softly, and a faint contour (the same texture alone would
                # vanish into the snow)
                tS = tex.convert("RGB").resize(im.size, _PilImage.NEAREST)
                r_, g_, b_ = tS.split()
                sh_t = _PilImage.merge("RGB", (r_.point(lambda v: int(v * 0.60)),
                                               g_.point(lambda v: int(v * 0.67)),
                                               b_.point(lambda v: int(v * 0.86))))
                li_t = _PilImage.blend(tS, _PilImage.new("RGB", im.size, (250, 252, 255)), 0.40)
                lit_mask = lit.getchannel("A").filter(_F.GaussianBlur(S * 0.9))
                heap = _PilImage.composite(li_t, sh_t, lit_mask).convert("RGBA")
                edge = _C.subtract(body, body.filter(_F.MinFilter(int(S * 1.5) | 1)))
                heap.paste((112, 132, 178), mask=edge.point(lambda v: int(v * 0.55)))
            else:
                heap = _PilImage.alpha_composite(shade, lit)
            # (a soft edge, the foot fading into the snow around it)
            body = body.filter(_F.GaussianBlur(S * 0.5))
            fade = _PilImage.new("L", im.size, 255)
            _D.Draw(fade).rectangle([0, foot - hgt * 0.18, im.size[0], im.size[1]], fill=150)
            fade = fade.filter(_F.GaussianBlur(hgt * 0.12))
            heap.putalpha(_C.multiply(body, fade))
            im.alpha_composite(heap)
    lay = im.resize((W, H), _PilImage.LANCZOS)
    if len(_DECOR_LAYERS) > 120:
        _DECOR_LAYERS.clear()
    _DECOR_LAYERS[key] = lay
    _DECOR_FLOWERS[(kind, design)] = tuple(flowers)
    return lay


DECOR_PERIOD_DAYS = 4          # each plot's design changes every few days (staggered)
BIRD_TRACKS = True              # bird footprints in fresh snow, across plots
TRACK_VISITS_PER_DAY = (0, 1, 1, 2)   # birds come 0-2 times a day (1 on average), any hour
TRACK_MAX_VISITS = 60           # (a safety cap: ~6 weeks without fresh snow)


def sim_abs_day(app):
    """The garden's calendar day as one running number (the date's ordinal):
    it goes on from day to day and year to year (garden.day stays put)."""
    g = getattr(app, "garden", None)
    try:
        import datetime as _dt
        return _dt.date(int(g.year), int(g.month), int(g.day_of_month)).toordinal()
    except Exception:
        return int(getattr(g, "day", 0) or 0)


def sim_abs_hour(app):
    """The garden's hour as one running number (for the bird tracks)."""
    g = getattr(app, "garden", None)
    return sim_abs_day(app) * 24 + int(getattr(g, "clock_hour", 0) or 0) % 24


@functools.lru_cache(maxsize=512)
def _visit_hours(day):
    """The hours the birds came on this calendar day: 0-2 visits, each at
    a random hour, day or night (the same for this day every time)."""
    import random as _r, zlib
    rng = _r.Random(zlib.crc32(f"birdvisits{int(day)}".encode()))
    return sorted(rng.sample(range(24), rng.choice(TRACK_VISITS_PER_DAY)))


def track_epoch(app):
    """The bird visits whose tracks lie in the snow now (a tuple of the
    hours they came), or None: each visit leaves new trails in new places;
    they all stay until it snows again (the app notes the last hour it
    snowed, _last_snow_abs, also in the save); while it snows, none."""
    g = getattr(app, "garden", None)
    if "\u2744" in str(getattr(g, "weather", "") or ""):
        return None                                  # snowing: covered
    day = sim_abs_day(app)
    now = sim_abs_hour(app)
    last = getattr(app, "_last_snow_abs", None)
    if last is None or last < 240000:                # (unknown, or an old-style count:
        last = now                                   #  as if it had just snowed)
        try:
            app._last_snow_abs = now
        except Exception:
            pass
    ck = (now, last)
    if _EPOCH_MEMO.get("k") == ck:                   # (asked by every plot: once an hour)
        return _EPOCH_MEMO["v"]
    visits = []
    d_ = day
    while len(visits) < TRACK_MAX_VISITS and d_ > day - 40:
        for h_ in reversed(_visit_hours(d_)):
            t = d_ * 24 + h_
            if t > now:
                continue
            if last is not None and t <= last:
                break
            visits.append(t)
            if len(visits) >= TRACK_MAX_VISITS:
                break
        else:
            d_ -= 1
            continue
        break
    out = tuple(sorted(visits)) if visits else None
    _EPOCH_MEMO["k"], _EPOCH_MEMO["v"] = ck, out
    return out
_EPOCH_MEMO = {}
_TRACK_SETS = {}                # (plot, day, rows, cols, cell) -> footprints in the garden


def _decor_design(idx, plot_idx, day):
    """Which design (0 = none) lies on this plot today: each plot changes
    every DECOR_PERIOD_DAYS days, all plots on different days."""
    import zlib
    off = zlib.crc32(f"o{plot_idx}:{idx}".encode()) % DECOR_PERIOD_DAYS
    epoch = (int(day) + off) // DECOR_PERIOD_DAYS
    h = zlib.crc32(f"d{plot_idx}:{idx}:{epoch}".encode())
    return (0, 0, 0, 1, 2, 3, 4, 5, 6)[h % 9]


_LEAF_LAYERS = {}


LEAF_SHARE = 10                 # % of plots with fallen leaves at any time
LEAF_PERIOD_HOURS = 5           # the wind brings and takes them this often


def _leaf_variant(idx, plot_idx, hour):
    """Which few fallen leaves lie on this plot now (0: none): about one
    plot in ten; the wind brings and takes them every few hours, each
    plot at its own time (`hour`: the garden's running hour)."""
    import zlib
    off = zlib.crc32(f"leafoff{plot_idx}:{idx}".encode()) % LEAF_PERIOD_HOURS
    slot = (int(hour) + off) // LEAF_PERIOD_HOURS
    h = zlib.crc32(f"leaves{plot_idx}:{idx}:{slot}".encode())
    if h % 100 >= LEAF_SHARE:
        return 0
    return 1 + (h // 100) % 60


def _leaf_layer(variant, size):
    """1-3 fallen leaves, each its own kind, colour, place and angle (cached
    per variant; 0: none)."""
    if variant <= 0:
        return None
    key = (variant, size)
    lay = _LEAF_LAYERS.get(key)
    if lay is not None:
        return lay
    import random as _r
    W, H = size
    S = 4
    rng = _r.Random(variant * 7919 + 17)
    im = _PilImage.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    for _ in range(rng.choice((1, 1, 2, 2, 3))):
        for _try in range(30):
            x, y = rng.uniform(0.08, 0.92) * W, rng.uniform(0.18, 0.92) * H
            if not (x > 0.70 * W and y > 0.72 * H) and not (x > 0.55 * W and y < 0.24 * H):
                break
        col = rng.choice([(206, 104, 34), (180, 62, 30), (218, 156, 44), (150, 52, 30),
                          (196, 132, 40)])
        leaf = _leaf_picture(rng, col, S, kind=rng.choice(
            ("maple", "maple", "maple", "maple", "oak", "oak", "pointed")))
        leaf = leaf.rotate(rng.uniform(0, 360), expand=True, resample=_PilImage.BICUBIC)
        im.alpha_composite(leaf, (int(x * S - leaf.width / 2), int(y * S - leaf.height / 2)))
    lay = im.resize(size, _PilImage.LANCZOS)
    _LEAF_LAYERS[key] = lay
    return lay


_BATCH_BY_TILE = {}


def _batch_prints(plot_idx, batch, rows, cols, cell):
    """The trails one visit of birds left (seeded by the hour it came: no
    two visits leave the same trails)."""
    return _track_set(plot_idx, batch, rows, cols, cell)


def _batch_by_tile(plot_idx, batch, rows, cols, cell):
    """One visit's footprints sorted by the plot they fall on (cached):
    {tile index: [(x, y, heading) in that plot's pixels]}."""
    key = (plot_idx, batch, rows, cols, cell)
    out = _BATCH_BY_TILE.get(key)
    if out is not None:
        return out
    out = {}
    m = 6
    for x, y, h in _batch_prints(plot_idx, batch, rows, cols, cell):
        c0, c1 = int((x - m) // cell), int((x + m) // cell)
        r0, r1 = int((y - m) // cell), int((y + m) // cell)
        for r in range(max(0, r0), min(rows - 1, r1) + 1):
            for c in range(max(0, c0), min(cols - 1, c1) + 1):
                out.setdefault(r * cols + c, []).append((x - c * cell, y - r * cell, h))
    if len(_BATCH_BY_TILE) > 400:
        _BATCH_BY_TILE.clear()
    _BATCH_BY_TILE[key] = out
    return out


def _track_set(plot_idx, day, rows, cols, cell):
    """One night's bird tracks in one plot's garden (cached): footprints
    as (x, y, heading) in garden pixels — a walk or a hop that wanders
    across the plots. `day`: which night (see track_epoch)."""
    key = (plot_idx, day, rows, cols, cell)
    ts = _TRACK_SETS.get(key)
    if ts is not None:
        return ts
    import math, random as _r, zlib
    rng = _r.Random(zlib.crc32(f"tracks{plot_idx}:{int(day)}".encode()))
    GW, GH = cols * cell, rows * cell
    prints = []
    n = rng.choice((2, 3, 3, 4))
    for t_i in range(n):
        # spread over the whole garden: each trail starts in its own part of
        # it (a grid of the garden, a random cell), some come in at an edge
        gx, gy = rng.random(), rng.random()
        part = (t_i + rng.randrange(4)) % 4
        x = (gx * 0.5 + (0.5 if part % 2 else 0.0)) * GW
        y = (gy * 0.5 + (0.5 if part // 2 else 0.0)) * GH
        head = rng.uniform(0, 2 * math.pi)
        if rng.random() < 0.3:                    # flew in: starts at an edge, heads inwards
            edge = rng.randrange(4)
            if edge == 0:
                x, head = 0.0, rng.uniform(-0.8, 0.8)
            elif edge == 1:
                x, head = GW, math.pi + rng.uniform(-0.8, 0.8)
            elif edge == 2:
                y, head = 0.0, math.pi / 2 + rng.uniform(-0.8, 0.8)
            else:
                y, head = GH, -math.pi / 2 + rng.uniform(-0.8, 0.8)
        hop = rng.random() < 0.4                  # sparrows hop, crows and doves walk
        step = cell * (0.15 if hop else 0.10)
        side = 1
        for _k in range(rng.randint(20, 55)):
            head += rng.gauss(0, 0.22)
            if rng.random() < 0.05:
                head += rng.uniform(-1.2, 1.2)    # a sudden turn: something to peck at
            x += math.cos(head) * step
            y += math.sin(head) * step
            if not (-cell < x < GW + cell and -cell < y < GH + cell):
                break
            nx, ny = -math.sin(head), math.cos(head)
            gap = cell * 0.035
            if hop:                               # two feet side by side
                prints.append((x + nx * gap, y + ny * gap, head))
                prints.append((x - nx * gap, y - ny * gap, head))
            else:                                 # left, right, left ...
                prints.append((x + nx * gap * side, y + ny * gap * side, head))
                side = -side
    if len(_TRACK_SETS) > 64:
        _TRACK_SETS.clear()
    _TRACK_SETS[key] = prints
    return prints


_TRACK_ACC = {}                 # (plot, idx, rows, cols, size) -> (visits, layer or None)


def _draw_prints(mine, size, cell):
    """An RGBA layer with these footprints (plot pixels), or None."""
    if not mine:
        return None
    import math
    from PIL import ImageDraw as _D
    S = 4
    im = _PilImage.new("RGBA", (size[0] * S, size[1] * S), (0, 0, 0, 0))
    d = _D.Draw(im)
    col_ = (78, 98, 146, 235)                 # pressed snow, in its own shade
    w = max(1, int(S * 0.85))
    toe = cell * 0.068 * S
    for x, y, h in mine:
        X, Y = x * S, y * S
        for da, ln in ((-0.6, 0.8), (0.0, 1.0), (0.6, 0.8)):      # three toes forward
            d.line([(X, Y), (X + math.cos(h + da) * toe * ln, Y + math.sin(h + da) * toe * ln)],
                   fill=col_, width=w)
        d.line([(X, Y), (X - math.cos(h) * toe * 0.45, Y - math.sin(h) * toe * 0.45)],
               fill=col_, width=w)                                # and one back
    return im.resize(size, _PilImage.LANCZOS)


def _track_layer(plot_idx, day, idx, row, col, rows, cols, size):
    """The footprints of these visits (`day`: a tuple of visit hours, or one)
    that fall on this plot: an RGBA layer, or None. Kept per plot and
    built on: a new visit only draws its own trails on top of the last."""
    visits = day if isinstance(day, tuple) else (day,)
    cell = size[0]
    akey = (plot_idx, idx, rows, cols, size)
    old = _TRACK_ACC.get(akey)
    if old is not None and old[0] == visits:
        return old[1]
    if old is not None and visits[:len(old[0])] == old[0]:
        base, new_v = old[1], visits[len(old[0]):]          # only the new visits
    else:
        base, new_v = None, visits                          # (snowed since: anew)
    mine = []
    for v in new_v:
        mine += _batch_by_tile(plot_idx, v, rows, cols, cell).get(idx, ())
    add = _draw_prints(mine, size, cell)
    if add is None:
        lay = base
    elif base is None:
        lay = add
    else:
        lay = base.copy()
        lay.alpha_composite(add)
    ver = old[2] if (old is not None and lay is old[1] and len(old) > 2) else (akey, visits)
    _TRACK_ACC[akey] = (visits, lay, ver)
    return lay


def _track_version(plot_idx, idx, rows, cols, size):
    """A name for the tracks picture this plot shows now (it stays the same
    while new visits leave nothing on this plot)."""
    acc = _TRACK_ACC.get((plot_idx, idx, rows, cols, size))
    return acc[2] if acc is not None and len(acc) > 2 and acc[1] is not None else None



# ============================================================================
# Drawn soil beds (DRAWN_SOIL): a plot with a plant shows its own grass
# (the same as when empty, so the edges match the plots around it in every
# season) with a dug bed drawn on it — each plot its own bed (shape,
# moisture, clods, pebbles, straw). False: the old soil pictures
# (icons/textures/soil_*.png) with their own grass round the soil.
# ============================================================================
DRAWN_SOIL = True
SOIL_VARIANTS = 12
_SOIL_PATCHES = {}
_DRAWN_SOIL = {}


def _soil_variant(idx, plot_idx):
    return 1 + (idx * 37 + plot_idx * 101 + (idx // 7) * 5) % SOIL_VARIANTS


_SOIL_PAL = {
    "dark":  (108, 72, 40),
    "mid":   (148, 104, 62),
    "light": (176, 131, 81),
    "hi":    (204, 162, 106),
    "rim":   (82, 54, 29),
    "stone": (138, 132, 122),
    "stone_d": (96, 90, 82),
    "straw": (196, 172, 104),
}

def _vnoise(rng, W, H, cell):
    """Value noise 0..1 (bilinear), one octave."""
    gw, gh = W // cell + 2, H // cell + 2
    g = [[rng.random() for _ in range(gw)] for _ in range(gh)]
    out = [[0.0] * W for _ in range(H)]
    for y in range(H):
        gy, fy = divmod(y / cell, 1)
        gy = int(gy)
        for x in range(W):
            gx, fx = divmod(x / cell, 1)
            gx = int(gx)
            a = g[gy][gx] * (1 - fx) + g[gy][gx + 1] * fx
            b = g[gy + 1][gx] * (1 - fx) + g[gy + 1][gx + 1] * fx
            out[y][x] = a * (1 - fy) + b * fy
    return out

def _soil_patch_layer(variant, size=(85, 85)):
    """A dug soil patch in pixel style (RGBA, transparent outside): an
    uneven bed with a dark rim, clods with light tops and dark undersides,
    furrows, a few pebbles and bits of straw, crumbs spilled onto the
    grass. Each variant different (shape, moisture, clods, stones)."""
    key = (variant, size)
    lay = _SOIL_PATCHES.get(key)
    if lay is not None:
        return lay
    import math
    import random
    W, H = size
    rng = random.Random(variant * 92821 + 7)
    im = _PilImage.new("RGBA", (W, H), (0, 0, 0, 0))
    px = im.load()
    cx = W / 2 + rng.uniform(-2.5, 2.5)
    cy = H / 2 + rng.uniform(-1.5, 2.5)
    hw = W * rng.uniform(0.29, 0.34)
    hh = H * rng.uniform(0.37, 0.415)
    rad = min(hw, hh) * rng.uniform(0.35, 0.7)
    edge_n = _vnoise(rng, W, H, 6)
    edge_n2 = _vnoise(rng, W, H, 3)
    tone_n = _vnoise(rng, W, H, 7)
    fine_n = _vnoise(rng, W, H, 2)
    moist = rng.uniform(-0.12, 0.14)        # darker (wetter) or drier bed
    furrow_k = rng.uniform(0.0, 1.0)        # how plain the furrows are
    fy0 = rng.uniform(0, 6.28)
    inside = [[False] * W for _ in range(H)]
    # -- the bed's outline: a rounded rectangle, its edge wobbling
    for y in range(H):
        for x in range(W):
            dx = max(0.0, abs(x + 0.5 - cx) - (hw - rad))
            dy = max(0.0, abs(y + 0.5 - cy) - (hh - rad))
            dist = math.hypot(dx, dy) - rad
            dist += (edge_n[y][x] - 0.5) * 4.5 + (edge_n2[y][x] - 0.5) * 2.2
            inside[y][x] = dist < 0
    def lerp(a, b, t):
        return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    for y in range(H):
        for x in range(W):
            if not inside[y][x]:
                continue
            t = tone_n[y][x] * 0.45 + fine_n[y][x] * 0.55 - moist + (rng.random() - 0.5) * 0.12
            # furrows: rows a little darker, gently wavy
            fr = math.sin((y + 1.5 * math.sin(x * 0.18 + fy0)) * 0.9 + fy0)
            t -= 0.10 * furrow_k * max(0.0, fr)
            if t < 0.30:
                c = _SOIL_PAL["dark"]
            elif t < 0.52:
                c = _SOIL_PAL["mid"]
            elif t < 0.72:
                c = _SOIL_PAL["light"]
            else:
                c = _SOIL_PAL["mid"] if rng.random() < 0.5 else _SOIL_PAL["light"]
            px[x, y] = c + (255,)
    # -- clods: small uneven lumps, each its own shape and shade (a little
    # lighter on top, a soft shadow below and to the right), some of them
    # darker moist clumps — scattered unevenly, more in some places
    shapes = (((0, 0),), ((0, 0), (1, 0)), ((0, 0), (1, 1)), ((0, 0), (0, 1)),
              ((0, 0), (1, 0), (0, 1)), ((0, 0), (1, 0), (1, 1)),
              ((1, 0), (0, 1), (1, 1)), ((0, 0), (1, 0), (2, 1)),
              ((0, 0), (1, 0), (0, 1), (1, 1)))

    def _mix(a, b, t):
        return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    clump_n = _vnoise(rng, W, H, 5)              # (where the clods gather)
    n_clods = int(rng.uniform(16, 32))
    for _ in range(n_clods * 6):
        if n_clods <= 0:
            break
        x, y = rng.randrange(W), rng.randrange(H)
        if not inside[y][x] or rng.random() > clump_n[y][x] * 1.3:
            continue
        shp = rng.choice(shapes)
        if not all(0 <= x + dx < W - 1 and 0 <= y + dy < H - 1 and inside[y + dy][x + dx]
                   for dx, dy in shp):
            continue
        moist = rng.random() < 0.3
        if moist:
            top = _mix(_SOIL_PAL["dark"], _SOIL_PAL["mid"], rng.uniform(0.0, 0.4))
        else:
            top = _mix(_SOIL_PAL["light"], _SOIL_PAL["hi"], rng.uniform(0.0, 0.75))
        cells = set(shp)
        for dx, dy in shp:
            old = px[x + dx, y + dy][:3]
            px[x + dx, y + dy] = _mix(old, top, rng.uniform(0.55, 0.95)) + (255,)
        if not moist:
            for dx, dy in shp:
                for sx, sy in ((dx, dy + 1), (dx + 1, dy + 1)):
                    if (sx, sy) in cells or not inside[y + sy][x + sx] or rng.random() < 0.35:
                        continue
                    old = px[x + sx, y + sy][:3]
                    px[x + sx, y + sy] = _mix(old, _SOIL_PAL["dark"], rng.uniform(0.35, 0.7)) + (255,)
        n_clods -= 1
    # -- pebbles and straw
    for _ in range(rng.randint(1, 5)):
        x, y = rng.randrange(W), rng.randrange(H)
        if inside[y][x] and x + 1 < W and y + 1 < H and inside[y + 1][x + 1]:
            px[x, y] = _SOIL_PAL["stone"] + (255,)
            px[x + 1, y] = _SOIL_PAL["stone"] + (255,) if rng.random() < 0.6 else px[x + 1, y]
            px[x, y + 1] = _SOIL_PAL["stone_d"] + (255,)
    for _ in range(rng.randint(0, 3)):
        x, y = rng.randrange(W), rng.randrange(H)
        dx_ = rng.choice((1, 1, -1))
        for k in range(rng.randint(2, 4)):
            xx, yy = x + k * dx_, y + (k // 2)
            if 0 <= xx < W and 0 <= yy < H and inside[yy][xx]:
                px[xx, yy] = _SOIL_PAL["straw"] + (255,)
    # -- the rim: the bed's outermost pixels darker (a little dug in)
    for y in range(H):
        for x in range(W):
            if not inside[y][x]:
                continue
            border = any(not (0 <= x + ex < W and 0 <= y + ey < H and inside[y + ey][x + ex])
                         for ex, ey in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            far = y > 0 and not inside[y - 1][x]
            if far:
                px[x, y] = _SOIL_PAL["rim"] + (255,)        # the far edge in shadow
                if y + 1 < H and inside[y + 1][x]:
                    px[x, y + 1] = _SOIL_PAL["dark"] + (255,)
            elif border:
                px[x, y] = _SOIL_PAL["dark"] + (255,)
    # -- crumbs spilled onto the grass, near the bed
    for _ in range(rng.randint(6, 16)):
        x, y = rng.randrange(W), rng.randrange(H)
        if inside[y][x]:
            continue
        near = any(0 <= x + ex < W and 0 <= y + ey < H and inside[y + ey][x + ex]
                   for ex in (-2, -1, 0, 1, 2) for ey in (-2, -1, 0, 1, 2))
        if near:
            px[x, y] = (_SOIL_PAL["mid"] if rng.random() < 0.6 else _SOIL_PAL["dark"]) + (255,)
    # a touch of softness (the pixels' edges a little less hard)
    try:
        from PIL import ImageFilter as _F
        soft = im.filter(_F.GaussianBlur(0.45))
        im = _PilImage.blend(im, soft, 0.55)
    except Exception:
        pass
    _SOIL_PATCHES[key] = im
    return im


def soil_wet_from_water(percent):
    """How wet a bed looks (0 … 3) from its plant's soil moisture (the water
    bar): dry or slightly moist 0, evenly moist 1, soggy 2, waterlogged 3."""
    try:
        p = float(percent or 0)
    except Exception:
        return 0
    return 0 if p <= 50 else (1 if p <= 75 else (2 if p <= 90 else 3))


def _wet_soil_layer(lay, wet):
    """The bed after rain (wet 1 … 3): darker and a little richer in
    colour, its light clod tops dulled — moist earth."""
    try:
        from PIL import ImageEnhance as _E
        a = lay.getchannel("A")
        rgb = lay.convert("RGB")
        rgb = _E.Color(rgb).enhance(1.0 + 0.08 * wet)
        rgb = _E.Contrast(rgb).enhance(1.0 - 0.07 * wet)
        rgb = _E.Brightness(rgb).enhance(1.0 - 0.07 * wet)
        out = rgb.convert("RGBA")
        out.putalpha(a)
        return out
    except Exception:
        return lay


def clear_texture_caches():
    """The ground textures were made anew (Background Texture Blur — it
    softens only the grass; the soil and the drawn beds stay sharp): every
    picture made from them is dropped, so the plots are made from the new
    ones."""
    for c in (_DRAWN_SOIL, _DECOR_LAYERS, _DECOR_TONE, _PERSONAL_PIL, _PUD_SRC):
        try:
            c.clear()
        except Exception:
            pass


def _drawn_soil_image(pil_imgs, season, gvi, bucket, svar, wet=0):
    """The plot's grass (season, its grass variant, light step) with its dug
    bed on it, toned like the grass (cached). Winter: the bed only faintly
    (snow lies on it). wet: the earth darker and moister after rain."""
    key = (season, gvi, bucket, svar, wet)
    im = _DRAWN_SOIL.get(key)
    if im is not None:
        return im
    g = _find_base_image(pil_imgs, 'grass', season, gvi, bucket)
    if g is None:
        return None
    gd = _find_base_image(pil_imgs, 'grass', season, gvi, 100) or g
    lay = _soil_patch_layer(svar, g.size)
    if wet:
        lay = _wet_soil_layer(lay, wet)
    if season == 'winter':
        a = lay.getchannel("A").point(lambda v: int(v * 0.3))
        lay = lay.copy()
        lay.putalpha(a)
    im = _with_layer(g, gd, lay, ('soil', season, gvi, bucket))
    try:
        if im.mode == "RGBA":
            im = im.convert("RGB")
    except Exception:
        pass
    _DRAWN_SOIL[key] = im
    if len(_DRAWN_SOIL) > 1500:
        for k in list(_DRAWN_SOIL)[:300]:
            _DRAWN_SOIL.pop(k, None)
    return im

# ============================================================================
# Rain and snowfall on the ground (cheap: baked into the plot pictures, which
# only change when the wetness or the snowfall changes — about once per game
# hour at most, never per frame)
# ============================================================================
_FLAKE_LAYERS = {}
# puddle plots: their picture before the puddle, to draw its shimmer from
_PUD_SRC = _collections.OrderedDict()


def wet_bucket(level):
    """0 (dry) … 3 (soaked) from the garden's wetness (0 … 1)."""
    v = float(level or 0.0)
    return 0 if v < 0.15 else (1 if v < 0.45 else (2 if v < 0.75 else 3))


def _wet_img(img, wet):
    """The ground after rain: darker and a little deeper in colour, the
    wetter the more (wet 1 … 3)."""
    try:
        from PIL import ImageEnhance as _E
        out = img.convert("RGB")
        out = _E.Color(out).enhance(1.0 - 0.03 * wet)
        out = _E.Brightness(out).enhance(1.0 - 0.08 * wet)
        return _E.Contrast(out).enhance(1.0 + 0.05 * wet)
    except Exception:
        return img


def _puddle_spot(idx, plot_idx):
    """Where this plot's puddle lies after rain, or None (about one plot in
    fourteen has a hollow where the water gathers)."""
    import random as _r
    rng = _r.Random(idx * 7907 + plot_idx * 104729 + 3)
    if rng.random() >= 0.07:
        return None
    return rng.randint(1, 10 ** 6)


def _with_puddle(img, day_img, seed, level, phase=0):
    """A wet spot in the plot's own picture after rain: the grass in a
    hollow soaked — darker, a little cooler, its own texture still showing
    through — fading out over a ragged, pixel-dithered edge; when it is
    very wet (level 3) a thin film of standing water in the middle, only
    a faint grey-blue sheen over the grass, with a few tiny glints of sky
    (they shimmer: phase 0, 1, 2, see TileCanvas.show_puddle_phase). No
    rim, no open water — a soaked patch, not a pond. Toned to the light
    of the hour like the rest of the picture."""
    import math
    import random
    from PIL import ImageDraw as _D, ImageFilter as _F, ImageStat as _St
    base = img.convert("RGB")
    try:
        import numpy as _np
    except Exception:
        return base                     # (no numpy: no wet spots)
    W, H = base.size
    rng = random.Random(seed)
    R = (0.15 if level <= 2 else 0.20) * min(W, H) * rng.uniform(0.85, 1.15)
    cx = rng.uniform(max(0.30 * W, 1.6 * R), min(0.70 * W, W - 1.6 * R))
    cy = rng.uniform(max(0.40 * H, 1.0 * R), min(0.72 * H, H - 1.0 * R))
    # -- the shape: two or three overlapping lumpy blobs, flattened
    m = _PilImage.new("L", (W, H), 0)
    d = _D.Draw(m)
    for j in range(rng.choice((2, 2, 3))):
        ox, oy = (0.0, 0.0) if j == 0 else (rng.uniform(-0.7, 0.7) * R, rng.uniform(-0.2, 0.2) * R)
        rx = R * (rng.uniform(0.95, 1.15) if j == 0 else rng.uniform(0.5, 0.75))
        ry = rx * rng.uniform(0.45, 0.6)
        ph = [rng.uniform(0, 6.28) for _ in range(3)]
        pts = []
        for i in range(32):
            t = 2 * math.pi * i / 32
            k = 1 + 0.14 * math.sin(2 * t + ph[0]) + 0.09 * math.sin(3 * t + ph[1]) + 0.07 * math.sin(6 * t + ph[2])
            pts.append((cx + ox + math.cos(t) * rx * k, cy + oy + math.sin(t) * ry * k))
        d.polygon(pts, fill=255)
    soft = _np.asarray(m.filter(_F.GaussianBlur(max(1.0, R * 0.32))), dtype=_np.float32) / 255.0
    if not soft.any():
        return base
    # pixel-art edge: the soaked part fades out in dithered steps, so its
    # rim is ragged pixels among the grass rather than a smooth smudge
    noise = _np.random.RandomState(seed % (2 ** 31)).rand(H, W).astype(_np.float32)
    w = _np.clip(soft * 1.35 - 0.12, 0.0, 1.0)
    w = _np.where(w > noise * 0.9, _np.maximum(w, 0.55), w * 0.25)
    w = _np.round(w * 3.0) / 3.0                       # three strengths: pixel steps
    arr = _np.asarray(base, dtype=_np.float32)
    lum = arr.mean(axis=2)
    # -- soaked grass: darker and a touch cooler / richer, texture kept
    soak = 0.30 + 0.08 * min(level, 3)
    dark = arr * _np.array([1.0 - soak * 1.15, 1.0 - soak * 0.95, 1.0 - soak * 0.75], _np.float32)
    out = arr * (1.0 - w[..., None]) + dark * w[..., None]
    # -- the light of the hour (for the sky's colours below)
    try:
        f = (_St.Stat(base.convert("L")).mean[0] + 1) / (_St.Stat(day_img.convert("L")).mean[0] + 1)
    except Exception:
        f = 1.0
    f = max(0.25, min(1.1, f))
    if level >= 3:
        # a thin film of standing water in the middle: a faint sheen, the
        # grass still visible beneath (brighter blades poke through)
        # (dithered and broken by the blades: no smooth pond-like oval)
        cw = _np.clip((soft - 0.6) / 0.3, 0.0, 1.0)
        noise2 = _np.random.RandomState((seed * 7 + 1) % (2 ** 31)).rand(H, W).astype(_np.float32)
        cw = _np.where(cw > noise2 * 0.85, cw, 0.0)
        blade = _np.where(lum < 125, 1.0, 0.35).astype(_np.float32)
        a = (0.30 * cw * blade)[..., None]
        core = (cw > 0.5) & (lum < 125)
        sheen = _np.array([118, 138, 156], _np.float32) * f
        out = out * (1.0 - a) + sheen * a
        # tiny glints of sky: single pixels / short dashes in the film,
        # a few of them moving a pixel between the shimmer steps
        ys, xs = _np.nonzero(core)
        if len(ys):
            glint = _np.array([196, 210, 224], _np.float32) * f
            n = max(2, int(R / 3))
            for j in range(n):
                i = rng.randrange(len(ys))
                y, x = int(ys[i]), int(xs[i])
                st = (phase + j) % 3
                x += (0, 1, -1)[st]
                L = 1 if (st == 2 or rng.random() < 0.5) else 2
                for k in range(L):
                    xx = x + k
                    if 0 <= xx < W and core[y, xx]:
                        out[y, xx] = out[y, xx] * 0.35 + glint * 0.65
    return _PilImage.fromarray(_np.clip(out, 0, 255).astype(_np.uint8), "RGB")


def _flake_layer(variant, size):
    """Falling snow on the plot: small soft flakes (shared by all plots of
    the same variant, 1 … 3)."""
    key = (variant, size)
    lay = _FLAKE_LAYERS.get(key)
    if lay is not None:
        return lay
    import random as _r
    from PIL import ImageDraw as _D, ImageFilter as _F
    W, H = size
    S = 3
    rng = _r.Random(variant * 4447 + 11)
    im = _PilImage.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = _D.Draw(im)
    n = int(W * H / 230)
    for _ in range(n):
        x, y = rng.uniform(0, W) * S, rng.uniform(0, H) * S
        r = rng.choice((1.2, 1.4, 1.7, 2.1)) * S
        d.ellipse((x - r + S * 0.6, y - r + S * 0.6, x + r + S * 0.6, y + r + S * 0.6),
                  fill=(120, 136, 160, 70))                      # (a faint shadow)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(250, 252, 255, rng.randint(190, 245)))
    im = im.filter(_F.GaussianBlur(S * 0.35))
    lay = im.resize(size, _PilImage.LANCZOS)
    _FLAKE_LAYERS[key] = lay
    return lay


def _with_layer(img, day_img, lay, tone_key, neutral=False):
    """`img` with an extra layer drawn in daylight colours, toned like it.
    neutral: only darker with the light, in its own colours (the bird
    tracks: toned like the snow they turned blue at night)."""
    try:
        if neutral and day_img is not img:
            from PIL import ImageStat as _St
            k = (_St.Stat(img.convert("L")).mean[0] + 1.0) / (_St.Stat(day_img.convert("L")).mean[0] + 1.0)
            k = max(0.2, min(1.0, k))
            r, g, b, a = lay.split()
            lut = [int(x * k) for x in range(256)]
            lay = _PilImage.merge("RGBA", (r.point(lut), g.point(lut), b.point(lut), a))
        elif day_img is not img:
            tone = _decor_tone(day_img, img, tone_key)
            r, g, b, a = lay.split()
            ch = [band.point([max(0, min(255, int(x * gain + off))) for x in range(256)])
                  for band, (gain, off) in zip((r, g, b), tone)]
            lay = _PilImage.merge("RGBA", (ch[0], ch[1], ch[2], a))
        out = img.convert("RGBA")
        out.alpha_composite(lay)
        return out
    except Exception:
        return img


def _decor_tone(day_img, now_img, key):
    """How the light of the hour changes colours: per channel gain and
    offset, from the grass in daylight to the grass now (cached)."""
    t = _DECOR_TONE.get(key)
    if t is not None:
        return t
    from PIL import ImageStat as _S
    a = _S.Stat(day_img.convert("RGB"))
    b = _S.Stat(now_img.convert("RGB"))
    t = []
    for c in range(3):
        g = (b.stddev[c] / a.stddev[c]) if a.stddev[c] > 1e-3 else 1.0
        t.append((g, b.mean[c] - a.mean[c] * g))
    if len(_DECOR_TONE) > 4000:
        _DECOR_TONE.clear()
    _DECOR_TONE[key] = t
    return t


def _with_decor(img, day_img, kind, design, tone_key):
    """`img` (the grass now) with the design on it, toned like the grass."""
    try:
        size = img.size
        sm = day_img.convert("RGB").resize((1, 1), _PilImage.BOX).getpixel((0, 0))
        grass_rgb = tuple(int(v) // 8 * 8 for v in sm)        # (a few layers, not one per shade)
        lay = _decor_layer(kind, design, size, grass_rgb,
                           tex=(day_img if kind in ("snow", "spring", "summer", "autumn") else None))
        if day_img is not img:
            tone = _decor_tone(day_img, img, tone_key)
            r, g, b, a = lay.split()
            ch = []
            for band, (gain, off) in zip((r, g, b), tone):
                ch.append(band.point([max(0, min(255, int(x * gain + off))) for x in range(256)]))
            lay = _PilImage.merge("RGBA", (ch[0], ch[1], ch[2], a))
        out = img.convert("RGBA")
        out.alpha_composite(lay)
        return out
    except Exception:
        return img


# ============================================================================
# Color Utilities
# ============================================================================

def lerp(a, b, t):
    """Linear interpolation between two values."""
    return int(a + (b - a) * t)


def lerp_color(c1, c2, t):
    """
    Linear interpolation between two RGB colors.
    
    Args:
        c1: First color as (R, G, B) tuple
        c2: Second color as (R, G, B) tuple
        t: Interpolation factor (0.0 to 1.0)
        
    Returns:
        Hex color string
    """
    return "#{:02x}{:02x}{:02x}".format(
        lerp(c1[0], c2[0], t),
        lerp(c1[1], c2[1], t),
        lerp(c1[2], c2[2], t),
    )


# Color anchors (RGB tuples)
RED = (220, 53, 69)
YELLOW = (255, 193, 7)
GREEN = (40, 167, 69)

BLUE_LIGHT = (222, 235, 247)
BLUE_DARK = (33, 113, 181)

# Soil-moisture band colors — must match the "Soil Moisture Colors" legend
# in the in-game Help dialog (_show_help in Garden-of-Inheritance.py)
# exactly, hex for hex. Both the water bar and the water drop icon
# (update_water, below) use this single lookup, so the two displays and
# the documented legend can never drift out of sync with each other again.
WATER_MOISTURE_BANDS = (
    (25,  "#FFD54F"),   # Dry (0–25)
    (50,  "#81D4FA"),   # Slightly moist (26–50)
    (75,  "#42A5F5"),   # Evenly moist (51–75)
    (90,  "#1565C0"),   # Soggy (76–90)
    (100, "#003F8C"),   # Waterlogged (91–100)
)


def water_moisture_color(percent):
    """Hex color for a water percentage, per WATER_MOISTURE_BANDS."""
    percent = max(0, min(100, percent))
    for upper, color in WATER_MOISTURE_BANDS:
        if percent <= upper:
            return color
    return WATER_MOISTURE_BANDS[-1][1]


# Heart-display colors for the alternate health visualization (Game
# Settings ▸ "Health: show as hearts"). Filled hearts count down from
# 4 as health drops below each quarter (<25% -> 1, <50% -> 2, <75% -> 3,
# else 4); hearts beyond that count stay dim rather than disappearing,
# so the "out of 4" scale is always visible.
HEALTH_HEART_FILLED_COLOR = "#e53935"
HEALTH_HEART_EMPTY_COLOR = "#555555"


def health_heart_count(percent):
    """Number of filled hearts (1-4) for a health percentage."""
    percent = max(0, min(100, percent))
    if percent < 25:
        return 1
    elif percent < 50:
        return 2
    elif percent < 75:
        return 3
    else:
        return 4


def _teardrop_points(cx, bulb_cy, r, point_height, gap_half=35, steps=16):
    """
    Flat-polygon points for a classic "water drop" shape: a rounded bulb
    (most of a circle) with a point sticking up out of a gap left at its
    top. Used by TileCanvas's optional drop-icon water display (Game
    Settings ▸ Water: show as drop icon) in place of the fill bar.

    Args:
        cx: horizontal center of the bulb
        bulb_cy: vertical center of the bulb (the point extends above it)
        r: bulb radius
        point_height: how far the point extends above the bulb's top
        gap_half: half-angle (degrees) of the gap left at the top of the
            circle for the point to attach into — larger = a wider,
            stubbier point; smaller = a narrower, sharper one
        steps: number of segments used to approximate the bulb's arc

    Returns:
        Flat list [x0, y0, x1, y1, ...] ready for canvas.create_polygon
    """
    pts = []
    start_deg = 90 + gap_half
    total_sweep = 360 - 2 * gap_half
    for i in range(steps + 1):
        deg = start_deg + total_sweep * i / steps
        rad = math.radians(deg)
        pts.append(cx + r * math.cos(rad))
        pts.append(bulb_cy - r * math.sin(rad))
    pts.append(cx)
    pts.append(bulb_cy - r - point_height)
    return pts


# ============================================================================
# Tile Canvas Widget
# ============================================================================

# Colour of the selected-tile border (matches the drag rectangle).
SELECTION_BORDER_COLOR = "#4FC3F7"



_SIGN_COLOR = {}


def _sign_color(widget):
    """The colour of a plain window (as the Genotype Viewer has it) as
    #rrggbb, worked out once."""
    if "c" in _SIGN_COLOR:
        return _SIGN_COLOR["c"]
    col = "#f0f0f0"
    try:
        import tkinter as _tk
        fr = _tk.Frame(widget)
        name = fr.cget("background")
        fr.destroy()
        r, g, b = widget.winfo_rgb(name)
        col = "#%02x%02x%02x" % (r // 256, g // 256, b // 256)
    except Exception:
        pass
    _SIGN_COLOR["c"] = col
    return col

# Tags whose items are all made when the tile is built (never later), so
# their item ids can be looked up once and remembered.
def _hand_crossed(plant):
    """Has this plant pollen put on by hand? (Pollen a pea weevil brought
    in is not a cross of the player's: it is marked on the flower in the
    inspection window instead.)"""
    pc = getattr(plant, "pending_cross", None)
    if not pc:
        return False
    donors = (pc.get("donors") or []) if isinstance(pc, dict) else []
    if not donors:
        return True
    return any(not (isinstance(d, dict) and d.get("weevil")) for d in donors)


_STATIC_TAGS = frozenset({"plant_img", "badge_group", "p_badge", "e_badge", "note_badge",
                          "bang_badge", "sel_border", "water_items",
                          "health_items", "tile_label", "bg"})



# --------------------------------------------------------------------------
# Snow on the beehive and the weather station: lies on their upward-facing,
# gently sloped surfaces while the garden is snowed over (and stays with it)
# --------------------------------------------------------------------------
_SNOWY_OBJ = {}


def special_snow_level(cover):
    """0 (none), 1 (a thin layer), 2 (deep) from a plot's snow cover."""
    v = snow_visual(float(cover or 0.0))
    return 0 if v < 0.2 else (1 if v < 0.6 else 2)


def special_snow_light(bucket):
    """The light on the snow, in steps of 10 (0 night … 100 full day)."""
    try:
        return max(0, min(100, int(round(float(bucket) / 10.0)) * 10))
    except Exception:
        return 100


_LIT_LUT = {}


def lit_object_pil(pil, light):
    """The picture in the light of the hour (0 night … 100 day): darker
    toward night, with a cool cast — as much as the garden around it (about
    two thirds of daylight at full night)."""
    if light >= 100:
        return pil
    f = 0.67 + 0.33 * max(0.0, min(1.0, light / 100.0))
    n_ = 1.0 - max(0.0, min(1.0, light / 100.0))
    lut = _LIT_LUT.get(light)
    if lut is None:
        gains = (f * (1 - 0.07 * n_), f * (1 - 0.03 * n_), f * (1 + 0.05 * n_))
        lut = _LIT_LUT[light] = sum(([max(0, min(255, int(v * k))) for v in range(256)]
                                     for k in gains), []) + list(range(256))
    return pil.convert("RGBA").point(lut)


PLANT_NIGHT = True      # plants darken with the light of the hour (off in performance mode)
_LIT_KEEP = 6           # pictures per plot with their other-light copies (rest + sway frames)
_LIT_LEVELS = 3         # copies kept per picture (dusk, night, the next step)
import weakref as _weakref
# The PIL picture behind a plant PhotoImage, and the light it was made in
# (registered where the game makes one: a new picture at night is made
# straight in the night's light, and no picture is copied back out of Tk).
PHOTO_PIL = _weakref.WeakKeyDictionary()
PHOTO_LIGHT = _weakref.WeakKeyDictionary()
_DAY_PHOTO = _weakref.WeakKeyDictionary()


def register_photo(photo, pil, light=100):
    try:
        PHOTO_PIL[photo] = pil
        if light < 100:
            PHOTO_LIGHT[photo] = light
    except Exception:
        pass
    return photo


def plant_light_level(bucket, fast=False):
    """The light a plant is shown in for the garden's light step `bucket`
    (0 night … 100 day), in steps of 10. At the fastest speeds only day
    and night (the plants keep their daylight through the short twilight)."""
    lt = special_snow_light(bucket)
    if fast:
        return 0 if lt < 50 else 100
    return lt


def day_photo(photo):
    """The plant picture in daylight (for the side panel, the Inspect
    window …) even if it was made in the night's light."""
    if photo is None or PHOTO_LIGHT.get(photo, 100) >= 100:
        return photo
    ph = _DAY_PHOTO.get(photo)
    if ph is None:
        pil = PHOTO_PIL.get(photo)
        if pil is None:
            return photo
        ph = _DAY_PHOTO[photo] = _PilImageTk.PhotoImage(pil)
    return ph


def snowy_object_pil(pil, level, rails=False, light=100):
    """The object with soft snow lying on it: a rounded, cushion-like layer
    on its upward-facing surfaces (thinner on the slopes, rounded over the
    corners), only where the sky is open above; deep snow (level 3) covers
    the whole top face. light (0 night … 100 day): the snow darkens toward a
    cool blue-grey at night, like the snow on the ground. rails: the weather
    station's wooden handrails get a
    line of snow too. level 1..3. The picture grows by a transparent margin
    on every side (the snow may rise above the roof): its centre stays."""
    import math
    from PIL import Image, ImageFilter, ImageChops, ImageDraw
    src = pil.convert("RGBA")
    W0, H0 = src.size
    base = min(W0, H0)
    level = 1 if level <= 1 else 2
    t = {1: base * 0.05, 2: base * 0.12}[level]
    P = int(math.ceil(t * 1.5)) + 3
    im = Image.new("RGBA", (W0 + 2 * P, H0 + 2 * P), (0, 0, 0, 0))
    im.paste(src, (P, P))
    W, H = im.size
    A = im.getchannel("A").load()
    px = im.load()
    solid = lambda x, y: 0 <= x < W and 0 <= y < H and A[x, y] > 120
    lum = lambda x, y: 0.3 * px[x, y][0] + 0.59 * px[x, y][1] + 0.11 * px[x, y][2]
    # the open-sky surface: the topmost solid pixel of each column
    top = {}
    for x in range(W):
        for y in range(H):
            if solid(x, y):
                top[x] = y
                break
    # drawn 4x larger, then reduced: soft, rounded edges
    K = 4
    m = Image.new("L", (W * K, H * K), 0)
    d = ImageDraw.Draw(m)
    xs = sorted(top)
    for x in xs:
        y = top[x]
        nb = [top[x2] for x2 in (x - 2, x + 2) if x2 in top]
        slope = max([abs(v - y) for v in nb] or [9]) / 2.0
        if slope > 4:
            continue                                  # a vertical edge
        w_ = 1.0 if slope <= 1.0 else max(0.35, 1.0 - (slope - 1.0) * 0.22)
        # (the very ends of a roof: the snow rounds off over the corner)
        edge_ = min(x - xs[0], xs[-1] - x)
        if edge_ < 3:
            w_ *= 0.55 + 0.15 * edge_
        r = t * w_ * (0.9 + 0.1 * math.sin(x * 0.7))
        cy = y - r * 0.25
        d.ellipse(((x + 0.5 - r) * K, (cy - r * 0.75) * K, (x + 0.5 + r) * K,
                   (cy + r * 0.75) * K), fill=255)
    # the whole top face lies under the snow (thin or deep): the light
    # surface reached from the top, up to its outline — and whatever sits
    # on it (the hive's dark handle): each row filled from its first to its
    # last snowy pixel
    limit = min(top.values() or [0]) + int(H0 * (0.42 if H0 <= W0 * 1.3 else 0.22))
    seen, todo, face = set(), [(x, top[x] + 1) for x in xs], {}
    while todo:
        x, y = todo.pop()
        if (x, y) in seen or not (0 <= x < W and 0 <= y < H) or y > limit:
            continue
        seen.add((x, y))
        if not solid(x, y) or lum(x, y) < 150:
            continue
        face.setdefault(y, []).append(x)
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    for x in xs:                                   # (the top rim itself)
        face.setdefault(top[x], []).append(x)
    for y, row in face.items():
        x0, x1 = min(row), max(row)
        for x in range(x0, x1 + 1):
            if solid(x, y):
                d.rectangle((x * K, y * K, (x + 1) * K, (y + 1) * K), fill=255)
    if rails:
        def wood(x, y):
            if not solid(x, y):
                return False
            r_, g_, b_ = px[x, y][:3]
            return r_ > 140 and 80 <= g_ <= 175 and b_ < 110 and r_ - b_ > 70
        rr = {1: 0.55, 2: 0.9}[level]
        for x in range(W):
            for y in range(1, H):
                if wood(x, y) and not wood(x, y - 1):
                    # on the rail's upper side, the wood still showing below
                    d.ellipse(((x + 0.5 - rr) * K, (y - 1.0 - rr) * K, (x + 0.5 + rr) * K,
                               (y - 1.0 + rr * 0.8) * K), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(K * 0.6))
    snow = m.resize((W, H), Image.LANCZOS)
    snow = snow.point(lambda v: 0 if v < 18 else min(255, int(v * 1.25)))
    # soft shading: a cool blue toward the snow's lower rim, a faint grey
    # rim outside it (no hard outline)
    shifted = Image.new("L", (W, H), 0)
    shifted.paste(snow.crop((0, 2, W, H)), (0, 0))
    rim = ImageChops.subtract(snow, shifted).filter(ImageFilter.GaussianBlur(0.7))
    halo = ImageChops.subtract(snow.filter(ImageFilter.GaussianBlur(1.1)), snow)
    halo = halo.point(lambda v: min(255, int(v * 1.6)))
    # night: darker, as much as the snow on the ground (about two thirds of
    # its daylight at full night, as the garden's own light does)
    f = 0.67 + 0.33 * max(0.0, min(1.0, light / 100.0))
    n_ = 1.0 - max(0.0, min(1.0, light / 100.0))           # (a cool cast at night)
    tint = lambda r_, g_, b_: (int(r_ * f * (1 - 0.07 * n_)), int(g_ * f * (1 - 0.03 * n_)),
                               int(min(255, b_ * f * (1 + 0.05 * n_))))
    out = im.copy()
    for (r_, g_, b_), a_ in ((tint(120, 132, 155), halo), (tint(251, 253, 255), snow),
                             (tint(200, 212, 232), rim.point(lambda v: int(v * 0.8)))):
        out.alpha_composite(Image.merge("RGBA", (
            Image.new("L", (W, H), r_), Image.new("L", (W, H), g_),
            Image.new("L", (W, H), b_), a_)))
    return out

class TileCanvas(tk.Canvas):
    # (every new item may sit above the ones that must stay on top:
    # see _stack_raise)
    def _mk_create(_name):
        _base = getattr(tk.Canvas, _name)

        def _create(self, *args, **kw):
            self._stack_bump()
            return _base(self, *args, **kw)
        _create.__name__ = _name
        return _create
    for _n in ("create_image", "create_text", "create_rectangle", "create_line",
               "create_polygon", "create_oval", "create_arc", "create_window",
               "create_bitmap"):
        locals()[_n] = _mk_create(_n)
    del _n, _mk_create

    """
    Visual representation of a single garden plot.
    
    Displays:
    - Soil background
    - Plant icon
    - Water level bar (left side)
    - Health bar (bottom)
    - Status badges (P=pollinated, E=emasculated, !=pollen ready)
    - Plant ID or status label
    """
    
    # A selected plot always shows its plant's number (not only on hover):
    # setting .selected (done in many places) updates the label at once.
    @property
    def selected(self):
        return self.__dict__.get("_selected", False)

    @selected.setter
    def selected(self, value):
        value = bool(value)
        if value == self.__dict__.get("_selected"):
            return
        self.__dict__["_selected"] = value
        if "label_item" in self.__dict__:
            try:
                self._sync_label_visibility()     # (positions its background too)
            except Exception:
                pass

    def __init__(self, parent, idx, app, soil_color, plant: Plant, configs,
                 selected: bool = False, locked: bool = False, season_override=None):
        """
        Initialize a tile canvas.

        Args:
            parent: Parent widget
            idx: Tile index in garden grid
            app: Main application reference
            soil_color: Background color for soil
            plant: Plant instance (or None for empty plot)
            configs: Configuration dictionary
            selected: Whether this tile is currently selected
            locked: When True, this tile ignores all mouse interaction
                (planting, selection, context menu, etc.) — used for the
                un-plantable border tiles in tutorial scenes (see
                tutorial.py). Purely a click-eating flag; rendering is
                unaffected except via season_override below.
            season_override: One of "spring"/"summer"/"autumn"/"winter",
                or None. When set, this tile always renders with this
                season's background texture regardless of the app's
                current global season (self.app._bg_current_season) —
                used so a tutorial scene can show, e.g., a locked autumn
                border around a spring interior. None (the default)
                keeps the existing behavior of following the app's season.
        """
        self.configs = configs
        self.idx = idx
        self.app = app
        self.soil = soil_color
        self.plant = plant
        self.locked = bool(locked)
        self._season_override = season_override
        # None, or a string like "beehive" / "measuring_station" — a tile
        # with this set permanently blocks planting and normal selection;
        # clicking it triggers its own special handler instead (see
        # GardenApp._on_tile_left_press). plot_idx is set externally by
        # the app right after construction (see __init__'s tile-building
        # loop), same as for the texture-variant plot differentiation.
        self.special_object = None
        
        # Layout dimensions
        self.w = configs['TILE_SIZE']
        self.h = self.w
        
        # Bar configuration
        self.bar_pad = int(configs.get("BAR_PAD", 3))
        self.water_thick = int(configs.get("WATER_BAR_W", max(4, self.w // 8)))
        self.health_thick = int(configs.get("HEALTH_BAR_H", max(3, self.w // 14)))
        self.bottom_shift = int(configs.get("BOTTOM_SHIFT", 4))
        
        # Label and health bar spacing
        self.label_h = self.configs.get("LABEL_H", 14)
        self.hb_h = self.health_thick
        
        self.selected = selected
        
        # Texture background state
        self._lighting_bucket = 100   # 0=night … 100=full day; set by day/night loop
        self._bg_cache_key    = None  # last baked cache key
        self._bg_grass_vi     = None  # grass variant index — assigned lazily
        self._bg_soil_vi      = None  # soil variant index — assigned lazily
        self._soil_linger_until = 0   # sim-hour until which soil texture lingers after plant removal
        self._render_state    = None  # cached render state tuple for dirty-flag skip

        # Snow coverage (0.0 = bare soil, 1.0 = fully snow-covered).
        # Managed externally by the app via set_snow_cover().
        self.snow_cover = 0.0
        # The last raw (pre-snow-blend) colour passed to set_soil_color().
        # Needed so snow re-blends correctly when snow_cover changes between
        # day/night animation frames.
        self._last_applied_hex = soil_color
        
        # Per-tile snow parameters (lazy random, seeded by idx)
        _rng = random.Random(self.idx * 4999 + 83)
        self._snow_rate       = _rng.uniform(0.06, 0.16)   # accumulation per triggered hour
        self._snow_melt_rate  = _rng.uniform(0.04, 0.12)   # melt per triggered hour
        self._snow_since_hour = None                        # sim-hour when this tile first got snow
        
        # Initialize canvas — no highlight border; selection shown via the
        # 4 sel_line_* items (see _create_background / _update_selection_border)
        super().__init__(
            parent,
            width=self.w,
            height=self.h,
            bg=self.soil,
            highlightthickness=0,
            bd=0,
            relief="flat"
        )
        
        # Create visual elements
        self._create_background()
        self._create_water_bar()
        self._create_health_bar()
        self._create_plant_icon()
        self._create_label()
        self._create_badges()
        
        # Cache special icons
        self._load_special_icons()
        
        # Bind interaction events
        self._set_bindings()
        
        # Initial render
        self.render()
    
    def _create_background(self):
        """Create the soil background rectangle and texture image slot."""
        # Solid-colour fallback (always present, hidden by bg_img_item when textures load)
        self.bg_rect = self.create_rectangle(
            0, 0, self.w, self.h,
            fill=self.soil,
            outline="", width=0,
            tags="bg"
        )
        # Texture image sits on top of bg_rect; starts empty (shows bg_rect through)
        self.bg_img_item = self.create_image(0, 0, anchor='nw', tags='bg_img')

        # Selection border — drawn as 4 independent line segments (one per
        # side), not a single rectangle, so each side can be shown or
        # hidden based on whether the tile touching it in that direction
        # is ALSO selected (see _update_selection_border). That gives a
        # full-thickness border around the outer edge of a selection, and
        # a single line (not doubled) at the seam between two adjacent
        # selected tiles. Each line spans the tile's full length along
        # its own axis (0 to self.w, or 0 to self.h); inset is only
        # applied on the perpendicular axis, to keep the line's own
        # half-width from being clipped at the canvas edge. Invisible by
        # default; color set to white when a given side is shown.
        SEL_W = 3
        inset = 1
        self.sel_line_top = self.create_line(
            0, inset, self.w, inset, width=SEL_W, fill="", tags="sel_border")
        self.sel_line_bottom = self.create_line(
            0, self.h - inset, self.w, self.h - inset, width=SEL_W, fill="", tags="sel_border")
        self.sel_line_left = self.create_line(
            inset, 0, inset, self.h, width=SEL_W, fill="", tags="sel_border")
        self.sel_line_right = self.create_line(
            self.w - inset, 0, self.w - inset, self.h, width=SEL_W, fill="", tags="sel_border")
    
    def _create_water_bar(self):
        """Create the vertical water level bar on the left side."""
        wb_w = self.water_thick
        wb_min_y = self.bar_pad
        wb_max_y = self.w - self.bar_pad
        
        # Background slot
        self.wb_bg = self.create_rectangle(
            self.bar_pad, wb_min_y, wb_w, wb_max_y,
            fill=self.soil,
            outline="", width=0,
            tags="water_items"
        )
        
        # Dynamic fill bar
        self.wb_fill = self.create_rectangle(
            self.bar_pad, wb_min_y, wb_w, wb_max_y,
            fill="blue",
            outline="", width=0,
            tags="water_items"
        )

        self._create_water_drop()

    def _create_water_drop(self):
        """
        Create the alternate water-level display: a single teardrop icon,
        color-coded the same way the fill bar already is (light blue →
        dark blue, see update_water), instead of a height-based gauge.
        Hidden by default — render()/_render_alive() picks whichever of
        this or the bar is actually shown, based on the app's
        Game Settings ▸ "Water: show as drop icon" toggle.

        Sized at half the previous radius and anchored near the bottom
        of the bar's own column (not vertically centered across it) —
        same left-edge x position the bar used, but low rather than
        mid-tile. Lifted up by a small gap so its tip doesn't touch the
        health bar below it.
        """
        col_cx = self.bar_pad + self.water_thick / 2
        drop_bottom_gap = max(2, self.bar_pad) + 2
        wb_max_y = self.w - self.bar_pad - drop_bottom_gap
        r = max(2, self.water_thick * 0.45)
        point_h = r * 1.2
        bulb_cy = wb_max_y - r

        pts = _teardrop_points(col_cx, bulb_cy, r, point_h)
        self.water_drop_item = self.create_polygon(
            pts,
            fill="blue",
            outline="#0b3d63",
            width=1,
            state="hidden",
            tags="water_items",
        )

    def _create_health_bar(self):
        """Create the horizontal health bar at the bottom."""
        # Position with bottom shift
        self.hb_y_end = self.w - self.bar_pad + self.bottom_shift
        self.hb_y_start = self.hb_y_end - self.hb_h
        
        # Background slot
        self.hb_bg = self.create_rectangle(
            self.bar_pad, self.hb_y_start, 
            self.w - self.bar_pad, self.hb_y_end,
            fill=self.soil, outline="", width=0,
            tags="health_items"
        )

        # Dynamic fill bar
        self.hb_fill = self.create_rectangle(
            self.bar_pad, self.hb_y_start,
            self.w - self.bar_pad, self.hb_y_end,
            fill="green", outline="", width=0,
            tags="health_items"
        )

        self._create_health_hearts()

    def _create_health_hearts(self):
        """
        Create the alternate health display: up to 4 heart icons, the
        same size as the water teardrop, laid out across the same
        horizontal strip at the bottom of the tile that the health bar
        occupies. Filled/colored hearts (left to right) show how much
        health remains; hearts beyond that count stay dim.
        Hidden by default — render()/_render_alive() picks whichever of
        this or the bar is actually shown, based on the app's Game
        Settings ▸ "Health: show as hearts" toggle.
        """
        r = max(2, self.water_thick * 0.45) * 1.15 * 1.15  # same sizing basis as the water drop, enlarged twice
        font_size = max(6, int(r * 1.6))
        cy = (self.hb_y_start + self.hb_y_end) / 2 - 5 + 3 + 2  # 5px higher than bar center, then 3px + 2px back down

        # Clamp so the glyph's own bounding box never crosses the tile's
        # bottom (or top) edge — text this size can extend well past its
        # anchor point, and the canvas clips anything past its own bounds
        # rather than letting it spill onto whatever's visually below, so
        # an un-clamped cy here was being cut off at the tile boundary.
        text_half_h = font_size * 0.72
        cy = min(cy, self.w - 1 - text_half_h)
        cy = max(cy, text_half_h + 1)

        # Remembered so _create_label() (runs right after this) can keep
        # the plant-ID label clear of the hearts' top edge — the label's
        # position is fixed once at creation, regardless of which display
        # mode is active later, so it needs to stay clear of both.
        self._hearts_top_y = cy - text_half_h

        n_hearts = 4
        heart_gap = 2  # x-spacing between adjacent hearts
        heart_w = r * 2  # approx glyph width, same diameter as the water drop
        total_w = n_hearts * heart_w + (n_hearts - 1) * heart_gap
        usable_w = (self.w - self.bar_pad) - self.bar_pad
        start_x = self.bar_pad + ((usable_w - total_w) / 2) + 5  # shifted 5px right

        self.health_heart_items = []
        for i in range(n_hearts):
            cx = start_x + heart_w / 2 + i * (heart_w + heart_gap)
            item = self.create_text(
                cx, cy,
                text="♥",  # ♥
                font=("Segoe UI Symbol", font_size, "bold"),
                fill=HEALTH_HEART_EMPTY_COLOR,
                state="hidden",
                tags="health_items",
            )
            self.health_heart_items.append(item)

    def _create_plant_icon(self):
        """Create the centered plant icon."""
        icon_lift = max(6, self.w // 14)
        icon_drop = int(self.configs.get("ICON_DROP", 3))
        
        # centred on the plot (it used to sit half a water bar to the right,
        # for the old water bar on the left; the soil patch is centred)
        self._icon_default_xy = (self.w // 2,
                                 self.w // 2 - (self.health_thick // 2) - icon_lift + icon_drop)
        self.img_item = self.create_image(
            *self._icon_default_xy,
            image=None,
            tags="plant_img"
        )
    
    def _place_plant_icon(self):
        """Drawn ("Grown") plants stand just above the health hearts: their
        picture is anchored at the bottom, so tall plants never grow out of
        the top of the plot. The same spot with the health bar — the plant
        never moves when the display is switched. Classic pictures keep
        their centred spot."""
        try:
            key = getattr(self.plant, "_icon_key", None) if self.plant is not None else None
            grown = isinstance(key, tuple) and bool(key) and key[0] == "grown"
            x0, y0 = self._icon_default_xy
            if grown:
                top = getattr(self, "_hearts_top_y", None)
                base_y = (top if top is not None else self.hb_y_start) + 3
                self.itemconfig(self.img_item, anchor="s")
                self.coords(self.img_item, x0, base_y)
                ph = self._icon_height()
                self._icon_topleft = (x0 - ph // 2, base_y - ph)
            else:
                self.itemconfig(self.img_item, anchor="center")
                self.coords(self.img_item, x0, y0)
                self._icon_topleft = None
        except Exception:
            pass
        self._update_snow_top()

    def _icon_height(self):
        """Height of the picture on img_item. Read from the picture object
        the tile itself put there (no Tk call, and the collected changes of
        render() stay together); asks Tk only if that isn't known."""
        missing = self
        img = missing
        b = self.__dict__.get("_batch")
        if b:
            img = b.get((self.img_item, "image"), missing)
        if img is missing:
            img = self._cfg_cache().get((self.img_item, "image"), missing)
        try:
            if img is not missing:
                if not img:
                    return 0
                h = getattr(img, "height", None)
                if callable(h):
                    return int(h())
            name = self.itemcget(self.img_item, "image")
            return int(self.tk.call("image", "height", name)) if name else 0
        except Exception:
            return 64

    def apply_snow_state(self):
        """After quiet snow changes (Fast Forward): the snow over a sown
        seed and on the hive / station (the ground is repainted by the
        light pass that calls this)."""
        self.__dict__.pop("_snow_dirty", None)
        self._update_snow_top()
        if getattr(self, "special_object", None):
            try:
                if special_snow_level(self.snow_cover) != self.__dict__.get("_special_snow_lv"):
                    self._render_special_object()
            except Exception:
                pass

    def _update_snow_top(self):
        """A sown seed (not yet come up) lies under the snow: its picture
        is hidden while the plot is snowed over."""
        try:
            p = self.plant
            cover = snow_visual(float(getattr(self, "snow_cover", 0.0) or 0.0))
            stage = int(getattr(p, "stage", 0) or 0) if p is not None else 0
            hide = (p is not None and getattr(p, "alive", True) and stage <= 1
                    and cover > 0.15 and not getattr(self, "special_object", None))
            if hide:
                self.itemconfig(self.img_item, state="hidden")
                self._seed_snow_hidden = True
            elif getattr(self, "_seed_snow_hidden", False):
                self.itemconfig(self.img_item, state="normal")
                self._seed_snow_hidden = False
        except Exception:
            pass

    def _create_label(self):
        """Create the status label (plant ID or dead)."""
        label_gap = max(6, self.health_thick // 2)
        label_pad = int(self.configs.get("LABEL_PAD", 0))

        # Normal position — used whenever the health bar (not the hearts)
        # is the active display, so the label sits as low as it always
        # has, undisturbed by the hearts' size/position.
        label_y_normal = int(
            self.hb_y_start
            - label_gap
            - (self.label_h / 2)
            + label_pad
            + 6
            + 2  # nudged 2px lower
            + 3  # nudged another 3px lower
        )

        # Raised position — only used while the heart icons (Game
        # Settings ▸ Health: show as hearts) are actually the active
        # display, so it doesn't overlap their top edge. render()/
        # _render_alive() picks between the two every render, based on
        # which mode is live right now — same live-toggle pattern as the
        # water bar/drop and health bar/hearts themselves.
        hearts_top = getattr(self, "_hearts_top_y", None)
        if hearts_top is not None:
            label_y_hearts = int(hearts_top - (self.label_h / 2) - 2) + 3  # nudged 3px lower
            label_y_hearts = min(label_y_hearts, label_y_normal)
        else:
            label_y_hearts = label_y_normal

        self._label_y_normal = label_y_normal
        self._label_y_hearts = label_y_hearts
        self._label_y = label_y_normal

        # Plant number: a small sign in the plot's top-right corner, in
        # the Genotype Viewer's window colour with black text (see
        # _id_sign_sync, which sizes the sign to the text).
        self.label_bg = self.create_rectangle(
            0, 0, 1, 1, fill=_sign_color(self), outline="#6f6a60", width=1,
            state="hidden", tags=("tile_label",))
        self.label_item = self.create_text(
            self.w - 5, 2,
            anchor="ne",
            text="",
            font=("Segoe UI", 10, "bold"),
            fill="#000000",
            state="hidden",
            tags=("tile_label",)
        )
        # (a picture before the number: not used on plots, where the number
        # alone is clear — kept hidden)
        self.label_icon = self.create_image(0, 0, anchor="e", state="hidden",
                                            tags=("tile_label",))

    def _create_badges(self):
        """Create status badges (P, E, !) in corners."""
        self.badge_size = 18
        self.badge_y = 1          # the very top of the plot
        self.p_inset_right = 2
        self.e_overhang_left = 0
        
        # Plant plot area (after water bar)
        plot_x0 = self.water_thick
        plot_x1 = self.w
        
        # P badge (pollinated): top-right
        p_x = plot_x1 - self.p_inset_right - self.badge_size
        p_y = self.badge_y
        self._draw_badge(p_x, p_y, "P", bg="#FFD54F", fg="#000000", tag="p_badge")
        
        # ! badge (pollen ready): same position as P
        self._draw_badge(p_x, p_y, "!", bg="#FFCDD2", fg="#B71C1C", tag="bang_badge")
        
        # E badge (emasculated): top-left
        e_x = plot_x0 - self.e_overhang_left
        e_y = self.badge_y
        self._draw_badge(e_x, e_y, "E", bg="#BBDEFB", fg="#0D47A1", tag="e_badge")
        self._e_badge_x = e_x
        self._p_badge_x = p_x
        self._bang_badge_x = p_x
        # ✎ (The Magnificent Seven): this plant shows a form not yet in the
        # notebook — a click opens its Inspect window
        ph = _pencil_photo(int(getattr(self, "badge_size", 18)) + 4, self)
        if ph is not None:
            self._pencil_ph = ph
            self.create_image(e_x, e_y - 1, image=ph, anchor="nw",
                              tags=("note_badge", "badge_group"))
        else:
            self._draw_badge(e_x, e_y, "\u270e", bg="#FFF3C4", fg="#6B4E16", tag="note_badge")
        self._note_badge_x = e_x
        self._note_shown = False
        self.itemconfig("note_badge", state="hidden")
        self.tag_bind("note_badge", "<Enter>", lambda e: self.configure(cursor="hand2"))
        self.tag_bind("note_badge", "<Leave>", lambda e: self.configure(cursor=""))
        self.tag_bind("note_badge", "<ButtonRelease-1>", lambda e: self._note_badge_click())
    
    def _draw_badge(self, x, y, char, bg, fg, tag):
        """
        Draw a flat square badge with character.
        
        Args:
            x, y: Top-left corner position
            char: Character to display
            bg: Background color
            fg: Foreground (text) color
            tag: Canvas tag for this badge
        """
        s = self.badge_size
        
        # Background rectangle
        self.create_rectangle(
            x, y, x + s, y + s,
            fill=bg,
            outline="", width=0,
            tags=(tag, "badge_group")
        )
        
        # Character text
        self.create_text(
            x + s / 2, y + s / 2,
            text=char,
            font=("Arial", 12, "bold"),
            fill=fg,
            tags=(tag, "badge_group")
        )
    
    def _load_special_icons(self):
        """Load cached empty and dead plant icons."""
        self.empty_img = None
        try:
            self.empty_img = tk.PhotoImage(
                file=self.configs.get("EMPTY_ICON_PATH", "icons/empty.png")
            )
        except Exception:
            pass
        
        self.dead_img = None
        try:
            self.dead_img = tk.PhotoImage(
                file=self.configs.get("DEAD_ICON_PATH", "icons/dead.png")
            )
        except Exception:
            pass

    def clear_special_object(self):
        """Removes a beehive / measuring station from this tile again (it
        is moved elsewhere — see GardenApp._ensure_special_plots_free):
        back to a normal, single-square plot."""
        was_station = getattr(self, 'special_object', None) == 'measuring_station'
        self.special_object = None
        self._special_object_img = None
        if was_station:
            try:
                self.h = self.w
                self.config(height=self.h)
                self.coords(self.bg_rect, 0, 0, self.w, self.h)
                self._bg_cache_key = None
                inset = 1
                self.coords(self.sel_line_left, inset, 0, inset, self.h)
                self.coords(self.sel_line_right, self.w - inset, 0, self.w - inset, self.h)
                self.coords(self.sel_line_bottom, 0, self.h - inset, self.w, self.h - inset)
            except Exception:
                pass
        try:
            self.itemconfig("plant_img", state="hidden")
        except Exception:
            pass
        self._render_state = None

    def set_special_object(self, kind):
        """
        Marks this tile as permanently occupied by a non-plant object —
        kind is "beehive" or "measuring_station". Blocks planting/normal
        selection (see is_free_for_planting and
        GardenApp._on_tile_left_press) and swaps in its icon in place of
        the usual plant/empty rendering (see _render_special_object).

        A measuring station spans two grid rows vertically — its actual
        real-world size doesn't fit a single plant plot convincingly (see
        GardenApp._place_measuring_station / _grid_tile, which handle the
        rowspan and hide the covered tile below it) — so this canvas
        widget itself is resized taller to match before the icon is
        scaled, rather than just drawing a bigger icon inside a
        single-tile-sized canvas, which would just get clipped at the
        normal tile boundary (Canvas clips its own content — it can't
        visually overflow into a neighboring widget's space).

        Icon scaled up via PIL when available — target is most of
        whatever the tile's actual footprint is now (single square for
        a beehive, tall rectangle for a measuring station) — since these
        tiles have no water/health bar to share space with, there's no
        reason for the icon to stay at the source PNG's native size.
        Falls back to that native size if PIL isn't available or the
        resize fails.
        """
        self.special_object = kind
        icon_file = {"beehive": "beehive.png",
                     "measuring_station": "measuringstation.png"}.get(kind)

        if kind == "measuring_station":
            try:
                self.h = self.w * 2
                self.config(height=self.h)
                # bg_rect, bg_img_item, and the sel_line_* selection-
                # border items were all created at construction time
                # (see _create_background), sized to the tile's original
                # square dimensions — resizing the canvas taller here
                # doesn't automatically resize items already drawn on
                # it. Stretch the solid-colour fallback to the full new
                # height immediately, and extend the selection-border
                # lines that run along the height axis (left, right,
                # and bottom's position) to match. bg_img_item's old
                # (wrong-sized) texture is cleared here too, just so it
                # doesn't sit stretched/wrong for the instant before the
                # next render — _try_set_bg_image()'s own
                # _bg_img_item2 handling is what actually re-textures
                # the full doubled height properly (tiling a second
                # copy below the first), not "textures off for this
                # tile" the way this comment used to say. That re-bake
                # only happens on an actual cache-key change though, so
                # _bg_cache_key has to be invalidated here too — without
                # it, this itemconfig(image='') is the last thing that
                # ever touches bg_img_item, since _try_set_bg_image()'s
                # early-return guard (key == self._bg_cache_key) sees
                # nothing else changed and skips re-applying anything,
                # leaving the tile permanently blank.
                self.coords(self.bg_rect, 0, 0, self.w, self.h)
                self.itemconfig(self.bg_img_item, image='')
                self._bg_cache_key = None
                inset = 1
                self.coords(self.sel_line_left, inset, 0, inset, self.h)
                self.coords(self.sel_line_right, self.w - inset, 0, self.w - inset, self.h)
                self.coords(self.sel_line_bottom, 0, self.h - inset, self.w, self.h - inset)
            except Exception:
                pass

        self._special_object_img = None
        if icon_file:
            path = f"icons/{icon_file}"
            target_w = max(24, int(self.w * 0.85))
            target_h = max(24, int(self.h * 0.85))
            if _PIL_AVAILABLE:
                try:
                    pil_img = _PilImage.open(path).convert("RGBA")
                    pil_img.thumbnail((target_w, target_h), _PilImage.LANCZOS)
                    self._special_object_pil = pil_img
                    self._special_object_img = _PilImageTk.PhotoImage(pil_img)
                except Exception:
                    self._special_object_img = None
            if self._special_object_img is None:
                try:
                    self._special_object_img = tk.PhotoImage(file=path)
                except Exception:
                    pass
        self._render_state = None  # force the next render() to actually apply this

    def _set_bindings(self):
        """Set up mouse event bindings for interaction."""
        if getattr(self, 'locked', False):
            # Locked tiles (tutorial.py's un-plantable border) ignore every
            # mouse interaction entirely — no planting, selection, drag, or
            # context menu. Nothing to bind at all.
            return
        self.bind("<Button-1>",
                 lambda e: self.app._on_tile_left_press(e, self.idx))
        self.bind("<B1-Motion>", 
                 self.app._on_drag_motion)
        self.bind("<ButtonRelease-1>", 
                 lambda e: self.app._on_tile_left_release(e, self.idx))
        self.bind("<Button-3>", 
                 lambda e: self.app._on_tile_right_click(self, e))
        self.bind("<Button-2>", 
                 lambda e: self.app._on_tile_right_click(self, e))
        self.bind("<Double-Button-1>", 
                 lambda e: self.app._on_tile_double_click(e, self.idx))

        # Allele reveal-on-hover — only while the alleles are shown
        # (»Show alleles« ticked in the TIE or the Genotype Viewer; see
        # GardenApp._format_plant_alleles_for_hover), and only
        # for tiles that currently have a plant. Looks the plant up fresh
        # at hover time via self.app.tiles[self.idx] rather than caching
        # self.plant from __init__, since this tile's plant can change
        # (harvested, replanted) without this long-lived canvas object
        # itself being recreated. Small self-contained tooltip here
        # (not Garden-of-Inheritance.py's own _Tooltip/_attach_tooltip)
        # since that file imports TileCanvas FROM this one — importing
        # the other way would be circular.
        self._hover_tip = None
        self._hover_after_id = None

        def _hover_allele_text():
            try:
                tiles = self.app.tiles
                plant = tiles[self.idx].plant if 0 <= self.idx < len(tiles) else None
            except Exception:
                plant = None
            try:
                return self.app._format_plant_alleles_for_hover(plant)
            except Exception:
                return ""

        def _show_hover_tip_now():
            self._hover_after_id = None
            if self._hover_tip is not None:
                return
            text = _hover_allele_text()
            if not text:
                return
            try:
                x = self.winfo_rootx() + 12
                y = self.winfo_rooty() + self.winfo_height() + 4
                tip = tk.Toplevel(self)
                tip.wm_overrideredirect(True)
                tip.wm_geometry(f"+{x}+{y}")
                tk.Label(tip, text=text, justify="left", relief="solid",
                         borderwidth=1, font=("Segoe UI", 12),
                         bg="#ffffe0").pack(ipadx=4, ipady=2)
                self._hover_tip = tip
            except Exception:
                self._hover_tip = None

        def _show_hover_tip(event=None):
            # 500ms delay before the tooltip actually appears — without
            # this it was popping up the instant the cursor crossed into
            # any planted tile, which is noisy when just moving the
            # mouse across the grid.
            if self._hover_after_id is not None:
                return
            self._hover_after_id = self.after(500, _show_hover_tip_now)

        def _hide_hover_tip(event=None):
            if self._hover_after_id is not None:
                try:
                    self.after_cancel(self._hover_after_id)
                except Exception:
                    pass
                self._hover_after_id = None
            tip = self._hover_tip
            self._hover_tip = None
            if tip is not None:
                try:
                    tip.destroy()
                except Exception:
                    pass

        self.bind("<Enter>", _show_hover_tip, add="+")
        self.bind("<Leave>", _hide_hover_tip, add="+")

        # The plant's number shows only while the mouse is over the plot
        # (or when its pollen is ready: "#89!").
        def _hover_on(event=None):
            self._mouse_over = True
            self._sync_label_visibility()

        def _hover_off(event=None):
            self._mouse_over = False
            self._sync_label_visibility()

        self.bind("<Enter>", _hover_on, add="+")
        self.bind("<Leave>", _hover_off, add="+")
        self.bind("<ButtonPress>", _hide_hover_tip, add="+")
    
    # ========================================================================
    # Rendering
    # ========================================================================

    def _get_render_state(self):
        """
        Return a hashable tuple that encodes everything visible on this tile.
        render() compares this against _render_state and skips if unchanged.
        """
        p = self.plant
        if p is None:
            return (None, self.selected)
        alive = p.__dict__.get('alive', True)
        if not alive:
            return ('dead', id(p), id(p.__dict__.get('_dead_photo')),
                    '_dead_photo' in p.__dict__, self.selected)
        return (
            id(p),
            p.__dict__.get('stage', 0),
            p.__dict__.get('health', 100) // 5,   # 5-pt buckets avoid per-point redraws
            p.__dict__.get('water',  0)  // 5,
            id(p.__dict__.get('img_obj', None)),   # icon object identity
            bool(p.__dict__.get('pending_cross', False)),
            int(p.__dict__.get('n_emasculated', 0) or 0) > 0 or bool(p.__dict__.get('emasculated', False)),
            bool(p.__dict__.get('anthers_available_today', False)),
            self.selected,
        )

    def _update_selection_border(self):
        """
        Shows/hides each of the 4 selection-border line segments — a
        side is shown only if THIS tile is selected AND the neighboring
        tile in that direction is NOT ALSO responsible for drawing that
        same boundary. That gives a full-thickness border around the
        outer edge of a multi-tile selection, and a single (not doubled)
        line at the seam between two contiguous selected tiles.

        TOP and LEFT are always drawn when this tile is selected,
        regardless of neighbors. BOTTOM and RIGHT are drawn UNLESS the
        neighbor in that direction is also selected — in that case, that
        neighbor is the one responsible for this boundary instead, from
        its own TOP/LEFT.

        Special-object tiles (beehive, measuring station) behave exactly
        like any other tile here. The one genuine exception: a measuring
        station's canvas is resized taller (see set_special_object) to
        visually span both the grid row it sits in and the row below,
        which holds its "covered" tile — a tile that's never actually
        gridded/visible at all (see _place_measuring_station). That's
        one real canvas object spanning two grid cells, not two separate
        visual tiles, so:
        - the station's own "down" neighbor for hand-off purposes is 2
          rows down (its real neighbor), not 1 (the invisible covered
          tile occupying the same visual space);
        - the two ordinary tiles diagonally adjacent to the covered
          position (one row down, one column to either side of the
          station) treat the covering station's own .selected/hand-off
          state as authoritative for the side facing the covered tile,
          rather than the covered tile's own .selected (always False,
          since it's excluded from selection) — the station's own full-
          height side line already covers that boundary when it draws.

        Called unconditionally at the top of render(), every call, not
        gated behind the dirty-flag check — a side's correct visibility
        can depend on a NEIGHBORING tile's selection state changing, not
        just this tile's own state, which this tile's own dirty-flag (it
        only tracks self.selected, not a neighbor's) can't detect.
        """
        try:
            show_any = self.selected
            lines = (self.sel_line_top, self.sel_line_bottom,
                     self.sel_line_left, self.sel_line_right)
            if not show_any:
                # Skip the itemconfig() calls entirely once the lines are
                # already known to be hidden — this branch runs for
                # EVERY unselected tile on EVERY render_all() call (this
                # function isn't gated behind the dirty-flag check, see
                # docstring), and on a full grid the vast majority of
                # tiles are unselected essentially all the time. Without
                # this, that's 4 redundant itemconfig() calls per
                # unselected tile, every single render, for lines that
                # were already blank from the previous call — on a
                # 7×16×2-plot grid (224 tiles), ~220 of them doing
                # nothing useful 4 times each adds up to real Tk work
                # forced through on every render_all(), even when
                # nothing about selection changed at all.
                if not getattr(self, '_sel_border_hidden', False):
                    for line in lines:
                        self.itemconfig(line, fill="")
                    self._sel_border_hidden = True
                return

            cols = int(self.configs.get('TILES_PER_ROW', 1)) or 1
            col = self.idx % cols

            def _neighbor(n_idx):
                try:
                    tiles = self.app.tiles
                    if 0 <= n_idx < len(tiles):
                        return tiles[n_idx]
                except Exception:
                    pass
                return None

            def _neighbor_responsible(n_idx):
                n = _neighbor(n_idx)
                return bool(n is not None and getattr(n, 'selected', False))

            def _covering_station(covered_idx):
                """Given the idx of a measuring-station 'covered' tile,
                return the measuring-station tile that visually occupies
                that same space (one row up), or None."""
                n = _neighbor(covered_idx - cols)
                if n is not None and getattr(n, 'special_object', None) == 'measuring_station':
                    return n
                return None

            def _ms_own_right_shown(ms_tile):
                """Would this measuring-station tile show its own right
                line? Same rule as any tile's right side: hidden only if
                its same-row right neighbor is selected."""
                if not getattr(ms_tile, 'selected', False):
                    return False
                ms_col = ms_tile.idx % cols
                if ms_col >= cols - 1:
                    return True
                return not _neighbor_responsible(ms_tile.idx + 1)

            is_measuring_station = getattr(self, 'special_object', None) == 'measuring_station'
            bottom_idx = self.idx + (2 * cols if is_measuring_station else cols)

            # Left/right need an explicit column-boundary check — idx-1 /
            # idx+1 stay within bounds even when wrapping to the previous
            # or next ROW, which the plain index bounds check alone
            # wouldn't catch (unlike top/bottom, where going off the grid
            # vertically is inherently out of bounds).
            bottom_owned_by_neighbor = _neighbor_responsible(bottom_idx)

            # This tile's own right side, when the right-neighbor is a
            # covered tile: defer to the covering station's .selected
            # instead (see docstring).
            right_neighbor_idx = self.idx + 1
            right_neighbor = _neighbor(right_neighbor_idx) if col < cols - 1 else None
            if right_neighbor is not None and getattr(right_neighbor, '_covered_by_measuring_station', False):
                covering = _covering_station(right_neighbor_idx)
                right_owned_by_neighbor = bool(covering is not None and getattr(covering, 'selected', False))
            else:
                right_owned_by_neighbor = (col < cols - 1) and _neighbor_responsible(right_neighbor_idx)

            # Mirror case: this tile's own left side is normally always
            # drawn — suppressed only when its left-neighbor is a
            # covered tile AND the covering station's own right line
            # would actually be showing (which already spans the full
            # height and covers this boundary). If the station's right
            # is handed off elsewhere instead, that only covers the
            # upper half, so this tile's own left still needs to draw.
            left_suppressed = False
            if col > 0:
                left_neighbor = _neighbor(self.idx - 1)
                if left_neighbor is not None and getattr(left_neighbor, '_covered_by_measuring_station', False):
                    covering = _covering_station(self.idx - 1)
                    if covering is not None and _ms_own_right_shown(covering):
                        left_suppressed = True

            # Same light blue as the drag-selection rectangle (a test:
            # was white) — SELECTION_BORDER_COLOR below.
            c = SELECTION_BORDER_COLOR
            self.itemconfig(self.sel_line_top,    fill=c)
            self.itemconfig(self.sel_line_left,   fill=("" if left_suppressed else c))
            self.itemconfig(self.sel_line_bottom, fill=("" if bottom_owned_by_neighbor else c))
            self.itemconfig(self.sel_line_right,  fill=("" if right_owned_by_neighbor else c))
            self._stack_raise("sel_border")
            # Lines are now visible (or some may be "") — either way,
            # they're no longer in the known-fully-hidden state the
            # early-return branch above relies on, so the NEXT time this
            # tile becomes unselected, that branch needs to actually run
            # the hide again rather than assuming it's already done.
            self._sel_border_hidden = False
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Skip canvas calls that change nothing. Every Tk call costs time, and
    # a tile re-sets its bars, badges and picture on each refresh even when
    # they look the same. The tile remembers what it last set per item and
    # only talks to Tk when a value really changes.
    # ------------------------------------------------------------------
    def _ids_of(self, tag):
        if isinstance(tag, int):
            return (tag,)
        if isinstance(tag, str):
            if tag.isdigit():
                return (int(tag),)
            if tag in _STATIC_TAGS:
                m = self.__dict__.get("_tag_ids")
                if m is None:
                    m = self.__dict__["_tag_ids"] = {}
                ids = m.get(tag)
                if ids is None:
                    ids = m[tag] = tuple(tk.Canvas.find_withtag(self, tag))
                return ids
        return None

    def _cfg_cache(self):
        c = self.__dict__.get("_icfg")
        if c is None:
            c = self.__dict__["_icfg"] = {}
        return c

    def itemconfigure(self, tagOrId, cnf=None, **kw):
        if cnf is not None:
            if not isinstance(cnf, dict):            # option query
                return tk.Canvas.itemconfigure(self, tagOrId, cnf, **kw)
            kw = dict(cnf, **kw)
        if not kw:
            return tk.Canvas.itemconfigure(self, tagOrId)
        cache = self._cfg_cache()
        ids = self._ids_of(tagOrId)
        batch = self.__dict__.get("_batch")
        if not ids:
            if batch:
                self._batch_flush(keep=True)
            cache.clear()                            # unknown tag: forget all
            return tk.Canvas.itemconfigure(self, tagOrId, **kw)
        if batch is not None:
            # inside render(): only the last value per item counts
            for k, v in kw.items():
                for i in ids:
                    batch[(i, k)] = v
            return None
        changed = {}
        for k, v in kw.items():
            for i in ids:
                old = cache.get((i, k), cache)       # cache itself = "not known"
                if old is not v and (old is cache or old != v):
                    changed[k] = v
                    break
        if not changed:
            return None
        tk.Canvas.itemconfigure(self, tagOrId, **changed)
        for k, v in changed.items():
            for i in ids:
                cache[(i, k)] = v
        if len(cache) > 4000:
            cache.clear()
        return None

    itemconfig = itemconfigure

    # ------------------------------------------------------------------
    # Stacking order. Tk redraws an item every time it is raised — even
    # when it is already on top — and the selection border spans the
    # whole plot, so raising it on every refresh redrew every plot of the
    # garden on every refresh (slow on the Mac in particular). The tile
    # counts every change that can disturb the order (a new item, a raise
    # or lower from anywhere) and only puts the order right again after
    # such a change.
    # ------------------------------------------------------------------
    def _stack_bump(self):
        self.__dict__["_stack_gen"] = self.__dict__.get("_stack_gen", 0) + 1

    def _stack_clean(self):
        return self.__dict__.get("_stack_ok") == self.__dict__.get("_stack_gen", 0)

    def _stack_raise(self, *args):
        """tag_raise only if the order may have changed since it was last
        put right (see _stack_mark_clean)."""
        if self._stack_clean():
            return
        tk.Canvas.tag_raise(self, *args)

    def _stack_mark_clean(self):
        self.__dict__["_stack_ok"] = self.__dict__.get("_stack_gen", 0)

    def tag_raise(self, *args):
        self._stack_bump()
        return tk.Canvas.tag_raise(self, *args)

    def tag_lower(self, *args):
        self._stack_bump()
        return tk.Canvas.tag_lower(self, *args)

    lift = tkraise = tag_raise
    lower = tag_lower

    def _batch_flush(self, keep=False):
        """Sends the collected changes to Tk — one call per item, and only
        for values that differ from what the item already shows."""
        b = self.__dict__.pop("_batch", None)
        if keep:
            self.__dict__["_batch"] = {}
        if not b:
            return
        cache = self._cfg_cache()
        per_id = {}
        for (i, k), v in b.items():
            old = cache.get((i, k), cache)
            if old is v or (old is not cache and old == v):
                continue
            per_id.setdefault(i, {})[k] = v
        for i, kw in per_id.items():
            try:
                tk.Canvas.itemconfigure(self, i, **kw)
            except Exception:
                continue
            for k, v in kw.items():
                cache[(i, k)] = v
        if len(cache) > 4000:
            cache.clear()

    def bbox(self, *args):
        if self.__dict__.get("_batch"):
            self._batch_flush(keep=True)
        return tk.Canvas.bbox(self, *args)

    def itemcget(self, tagOrId, option):
        b = self.__dict__.get("_batch")
        if b and option in ("text", "state") and isinstance(tagOrId, int):
            v = b.get((tagOrId, option), self)
            if v is not self:
                return "" if v is None else str(v)
        if b and option not in ("text", "state"):
            self._batch_flush(keep=True)
        if option in ("text", "state") and isinstance(tagOrId, int):
            v = self._cfg_cache().get((tagOrId, option), self)
            if v is not self:
                return "" if v is None else str(v)
        return tk.Canvas.itemcget(self, tagOrId, option)

    def coords(self, tagOrId, *args):
        if not args:
            return tk.Canvas.coords(self, tagOrId)
        cc = self.__dict__.get("_ccache")
        if cc is None:
            cc = self.__dict__["_ccache"] = {}
        ids = self._ids_of(tagOrId)
        try:
            flat = args[0] if (len(args) == 1 and isinstance(args[0], (list, tuple))) else args
            key = tuple(round(float(x), 2) for x in flat)
        except Exception:
            key = None
        if not ids or key is None:
            cc.clear()
            return tk.Canvas.coords(self, tagOrId, *args)
        if all(cc.get(i) == key for i in ids):
            return None
        r = tk.Canvas.coords(self, tagOrId, *args)
        for i in ids:
            cc[i] = key
        if len(cc) > 2000:
            cc.clear()
        return r

    def move(self, *args):
        cc = self.__dict__.get("_ccache")
        if cc:
            ids = self._ids_of(args[0]) if args else None
            if ids:
                for i in ids:
                    cc.pop(i, None)
            else:
                cc.clear()
        return tk.Canvas.move(self, *args)

    def scale(self, *args):
        self.__dict__.pop("_ccache", None)
        return tk.Canvas.scale(self, *args)

    @staticmethod
    def _touches_static(tags):
        if tags is None:
            return False
        if isinstance(tags, str):
            tags = (tags,)
        try:
            return any(str(t) in _STATIC_TAGS or str(t) == "all" for t in tags)
        except Exception:
            return True

    def _create(self, itemType, args, kw):
        # Only items with one of the tile's fixed tags change those lookups
        # (note flags, previews, insects... have their own tags).
        if self._touches_static(kw.get("tags") if kw else None):
            self.__dict__.pop("_tag_ids", None)
        return tk.Canvas._create(self, itemType, args, kw)

    def delete(self, *args):
        if any(isinstance(a, int) or str(a).isdigit() or self._touches_static(a) for a in args):
            self.__dict__.pop("_tag_ids", None)
        return tk.Canvas.delete(self, *args)

    def addtag(self, *args):
        self.__dict__.pop("_tag_ids", None)
        return tk.Canvas.addtag(self, *args)

    def dtag(self, *args):
        self.__dict__.pop("_tag_ids", None)
        return tk.Canvas.dtag(self, *args)

    def render(self):
        """
        Render the tile based on current plant state.

        Dirty-flag guard: compares a state tuple against the last render.
        Skips all tkinter calls when nothing has changed — eliminates the
        majority of render work during stable simulation.
        """
        if self.__dict__.get("_batch") is not None:
            return self._render_inner()
        self.__dict__["_batch"] = {}
        try:
            return self._render_inner()
        finally:
            self._batch_flush()

    def _render_inner(self):
        # Cheap and self-contained (depends only on this tile's own
        # state, not a neighbor's) — left unconditional here rather than
        # moved into the dirty-flag-gated section below, since it's
        # harmless either way.
        self._update_selection_border()

        state = self._get_render_state()
        if getattr(self, 'special_object', None):
            # (the snow on a beehive / weather station is part of its look)
            try:
                if (special_snow_level(getattr(self, "snow_cover", 0.0))
                        != self.__dict__.get("_special_snow_lv")):
                    self._render_state = None
            except Exception:
                pass
        if state == self._render_state:
            return
        self._render_state = state

        try:
            # Hide bars and badges by default using explicit IDs (much faster than tags)
            try:
                self.itemconfig(self.wb_bg,  state="hidden")
                self.itemconfig(self.wb_fill, state="hidden")
                self.itemconfig(self.water_drop_item, state="hidden")
            except Exception:
                pass
            try:
                self.itemconfig(self.hb_bg,  state="hidden")
                self.itemconfig(self.hb_fill, state="hidden")
                for _heart in getattr(self, "health_heart_items", ()):
                    self.itemconfig(_heart, state="hidden")
            except Exception:
                pass
            try:
                self.itemconfig("badge_group", state="hidden")
            except Exception:
                pass

            # Special object tile (beehive, measuring station) — takes over
            # rendering entirely; these can never hold a plant, so self.plant
            # stays None and none of the normal empty/dead/alive paths apply.
            if getattr(self, 'special_object', None):
                self._render_special_object()
                return

            # Empty plot
            if self.plant is None:
                self._render_empty()
                return

            # Dead plant
            if not self.plant.__dict__.get('alive', True):
                self._render_dead()
                return

            # Living plant
            self._render_alive()
        finally:
            # _create_background() (which creates the sel_line_* items)
            # runs before _create_water_bar()/_create_health_bar() in
            # __init__, so Tkinter's default stacking (creation order —
            # later on top) puts those bars above the border by default.
            # _update_selection_border()'s own tag_raise (top of this
            # method) only fixes that at the moment it runs — everything
            # below it can restack things above the border again before
            # this call finishes. try/finally re-applies it after EVERY
            # branch above, regardless of which one ran or returned
            # early — a plain call after the if/elif chain would get
            # skipped by all of their early returns.
            try:
                # Raise the heart icons above everything created after them
                # (plant icon, label, badges) so those can never cover/clip
                # their bottom edge — but still below the selection border,
                # which gets raised above these right after.
                for _heart in getattr(self, "health_heart_items", ()):
                    self._stack_raise(_heart)
            except Exception:
                pass
            try:
                self._stack_raise("sel_border")
                self._stack_mark_clean()
            except Exception:
                pass

    def is_free_for_planting(self):
        """
        True if this tile can receive a new plant — empty, or holds only
        a dead plant. Special-object tiles (beehive, measuring station)
        are never available, even though self.plant is None for them
        too — centralizing this check here (rather than the scattered
        "pl is None or not pl.alive" pattern repeated across several
        planting functions) means every one of those call sites
        automatically respects special tiles without having to be
        individually updated.
        """
        if getattr(self, 'special_object', None):
            return False
        # (snow on the plot: nothing can be sown into it until it melts)
        if self.snowed_in():
            return False
        return self.plant is None or not getattr(self.plant, 'alive', True)

    # Snow this deep or deeper on a plot: no sowing (see is_free_for_planting)
    SNOW_NO_SOWING = 0.3

    def snowed_in(self):
        """True while snow covers the plot: seeds can't be sown into it."""
        try:
            return float(getattr(self, "snow_cover", 0.0) or 0.0) >= self.SNOW_NO_SOWING
        except Exception:
            return False

    def _render_special_object(self):
        """Render a beehive/measuring-station icon in place of a plant —
        reuses the same plant-icon canvas item/tag rather than creating a
        new one. Repositioned to the tile's true center (the plant-icon
        item is normally offset to leave room for the water bar on the
        left and health bar at the bottom — special-object tiles have
        neither, so that offset just wastes space here). Uses self.h
        rather than assuming it equals self.w — a measuring station's
        canvas is resized taller than it is wide (see
        set_special_object), so its true vertical center isn't self.w."""
        try:
            self.itemconfig(self.label_item, text="", state="hidden")
            self._id_sign_sync()
        except Exception:
            pass
        img = getattr(self, '_special_object_img', None)
        # in the light of the hour (darker at night), and snowed over: the
        # same picture with snow on it
        lv = 0
        try:
            lv = special_snow_level(getattr(self, "snow_cover", 0.0))
            pil = self.__dict__.get("_special_object_pil")
            lt = special_snow_light(getattr(self, "_lighting_bucket", 100))
            if (lv or lt < 100) and pil is not None and _PIL_AVAILABLE:
                key = (self.special_object, pil.size, lv, lt)
                ph = _SNOWY_OBJ.get(key)
                if ph is None:
                    im_ = (snowy_object_pil(pil, lv, rails=(self.special_object
                                                            == "measuring_station"))
                           if lv else pil)
                    ph = _PilImageTk.PhotoImage(lit_object_pil(im_, lt), master=self)
                    _SNOWY_OBJ[key] = ph
                img = ph
            self._special_snow_lt = lt
        except Exception:
            pass
        self._special_snow_lv = lv
        if img is not None:
            try:
                self.itemconfig("plant_img", state="normal")
                self.itemconfig(self.img_item, image=img)
                self.coords(self.img_item, self.w // 2, self.h // 2)
            except Exception:
                pass
        else:
            try:
                self.itemconfig("plant_img", state="hidden")
            except Exception:
                pass

    # ── Plants in the light of the hour ───────────────────────────────
    # The plant picture on the plot darkens toward night like the beehive
    # (lit_object_pil). The garden's plant light (GardenApp._plant_lt_shown)
    # changes for all plots together, once every plot's copy for the new
    # light is ready (made ahead of time, a few per frame — see
    # GardenApp._plant_relight_step): no plots darkening one after another.

    def _plant_light(self):
        if not (PLANT_NIGHT and _PIL_AVAILABLE):
            return 100
        return int(getattr(self.app, "_plant_lt_shown", 100))

    def _lit_plant_photo(self, photo, light):
        """photo in the light `light` (0..100); made once, then kept."""
        if photo is None:
            return photo
        base_lt = PHOTO_LIGHT.get(photo, 100)
        if light == base_lt:
            return photo
        c = self.__dict__.get("_lit_cache")
        if c is None:
            c = self._lit_cache = _collections.OrderedDict()
        ent = c.get(id(photo))
        if ent is None or ent[0] is not photo:
            ent = c[id(photo)] = [photo, None, {}]
            on_plot = self.__dict__.get("_plant_shown")
            for k_ in list(c):
                if len(c) <= _LIT_KEEP:
                    break
                e_ = c[k_]
                if e_[0] is not on_plot and on_plot not in e_[2].values():
                    del c[k_]
        else:
            c.move_to_end(id(photo))
        ph = ent[2].get(light)
        if ph is None:
            if ent[1] is None:                             # the picture itself, once
                ent[1] = PHOTO_PIL.get(photo)
                if ent[1] is None:
                    if base_lt < 100:
                        return photo
                    ent[1] = _PilImageTk.getimage(photo)
            # keep the last few light steps — never the one on the plot now
            # (its Tk image would vanish with it)
            on_plot = self.__dict__.get("_plant_shown")
            for old in list(ent[2]):
                if len(ent[2]) < _LIT_LEVELS:
                    break
                if ent[2][old] is not on_plot:
                    del ent[2][old]
            ph = ent[2][light] = _PilImageTk.PhotoImage(lit_object_pil(ent[1], light), master=self)
        return ph

    def plant_light_ready(self, light):
        """True when the plant's picture for this light is at hand."""
        base = self.__dict__.get("_plant_base")
        if base is None or self.plant is None or light == PHOTO_LIGHT.get(base, 100):
            return True
        ent = (self.__dict__.get("_lit_cache") or {}).get(id(base))
        return bool(ent and ent[0] is base and light in ent[2])

    def show_plant_photo(self, photo):
        """Shows this plant picture on the plot, in the garden's light."""
        self._plant_base = photo
        try:
            img = self._lit_plant_photo(photo, self._plant_light())
        except Exception:
            img = photo
        self.itemconfig(self.img_item, image=img)
        self._plant_shown = img

    def prepare_plant_light(self, light):
        """Makes the plant picture's copy for this light ahead of time."""
        base = self.__dict__.get("_plant_base")
        if base is None or self.plant is None or not (PLANT_NIGHT and _PIL_AVAILABLE):
            return
        try:
            self._lit_plant_photo(base, light)
        except Exception:
            pass

    def _render_empty(self):
        """Render an empty plot — label only, no icon (seedling is the first stage)."""
        self._plant_base = None
        try:
            self.itemconfig(self.label_item, text="", state="hidden")
            self._id_sign_sync()
        except Exception:
            pass
        try:
            self.itemconfig("plant_img", state="hidden")
        except Exception:
            pass
    
    def _render_dead(self):
        """Render a dead plant."""
        # "dead" takes the plant number's place on the corner sign — and,
        # like the number, only shows while the mouse is over the plot
        try:
            self.itemconfig(self.label_item, text="dead")
            self._sync_label_visibility()
        except Exception:
            pass
        
        # No cross (dead.png) any more: drawn plant styles show the plant's
        # dry remains lying on the ground; the classic pictures show nothing.
        img = None
        try:
            fn = getattr(self.app, "_dead_plant_photo", None)
            img = fn(self.plant) if fn is not None else None
        except Exception:
            img = None
        if img is not None:
            try:
                self.itemconfig("plant_img", state="normal")
                self.show_plant_photo(img)
                self._place_plant_icon()          # stands where the plant stood
            except Exception:
                pass
        elif self.plant is not None and self.plant.__dict__.get("_dead_pending"):
            pass        # being drawn: the last picture stays until it comes
        else:
            try:
                self.itemconfig("plant_img", state="hidden")
            except Exception:
                pass
    
    def _sync_label_visibility(self):
        """Plant number (or "dead"): on hover, on a selected plot, or when
        the game wants all numbers shown."""
        try:
            if self.plant is None:
                self._id_sign_sync()
                return
            text = str(self.itemcget(self.label_item, "text"))
            always = bool(getattr(self.app, "_always_show_plant_ids", False))
            show = (always or getattr(self, "_mouse_over", False) or self.selected
                    or text.endswith("!"))
            self.itemconfig(self.label_item, state=("normal" if show else "hidden"))
        except Exception:
            pass
        self._id_sign_sync()

    def _id_sign_sync(self):
        """Sizes the corner sign to the plant number and shows / hides it
        with the number. (The E and P badges sit in the top-left corner,
        away from it — see _place_badges.)"""
        try:
            text = str(self.itemcget(self.label_item, "text"))
            shown = (self.itemcget(self.label_item, "state") != "hidden") and bool(text)
            self.coords(self.label_item, self.w - 5, 2)
            icon = getattr(self, "label_icon", None)
            ph = None           # (on a plot the number alone: it's clearly a plant)
            if shown:
                x1, y1, x2, y2 = self.bbox(self.label_item)
                left = x1 - 3
                if ph is not None:
                    self.itemconfig(icon, image=ph, state="normal")
                    self.coords(icon, x1 - 1, (y1 + y2) / 2)
                    left = x1 - 1 - ph.width() - 2
                    y2 = max(y2, (y1 + y2) / 2 + ph.height() / 2)
                elif icon is not None:
                    self.itemconfig(icon, state="hidden")
                self.coords(self.label_bg, left, -1, self.w + 1, y2 + 1)
                self.itemconfig(self.label_bg, state="normal")
                self._stack_raise("tile_label")
            else:
                self.itemconfig(self.label_bg, state="hidden")
                if icon is not None:
                    self.itemconfig(icon, state="hidden")
        except Exception:
            pass

    def _render_alive(self):
        """Render a living plant with all UI elements."""
        # Label
        try:
            plant_id = getattr(self.plant, 'id', '')
            self.itemconfig(self.label_item, text=f"{plant_id}", state="normal")
        except Exception:
            pass
        
        # Show bars and icon using explicit IDs (faster than tag lookup).
        # Water is either the fill bar or the drop icon, never both —
        # which one is read live from the app each render, so toggling
        # Game Settings ▸ "Water: show as drop icon" takes effect the
        # moment _set_water_drop_enabled forces tiles to re-render.
        try:
            water_as_drop = bool(getattr(self.app, "_water_drop_enabled", False))
            self.itemconfig(self.wb_bg,   state=("hidden" if water_as_drop else "normal"))
            self.itemconfig(self.wb_fill, state=("hidden" if water_as_drop else "normal"))
            self.itemconfig(self.water_drop_item, state=("normal" if water_as_drop else "hidden"))
            # With the drop icon there is no water bar on the left, so the
            # E badge sits at the plot's left edge — mirroring the P badge
            # on the right.
            # (E / P badges: top-left corner, see _place_badges)

            # Health is either the fill bar or a row of heart icons, never
            # both — same live-toggle pattern as the water bar/drop above,
            # driven by Game Settings ▸ "Health: show as hearts".
            health_as_hearts = bool(getattr(self.app, "_health_hearts_enabled", False))
            self.itemconfig(self.hb_bg,   state=("hidden" if health_as_hearts else "normal"))
            self.itemconfig(self.hb_fill, state=("hidden" if health_as_hearts else "normal"))
            for _heart in getattr(self, "health_heart_items", ()):
                self.itemconfig(_heart, state=("normal" if health_as_hearts else "hidden"))

            # Plant-ID label rides along: raised only while hearts are the
            # active display (so it clears their top edge), otherwise at
            # its normal, lower spot.
            # (the plant number now sits on its corner sign — _id_sign_sync)

            self.itemconfig("plant_img",   state="normal")
        except Exception:
            pass
        
        # Update bar values
        try:
            self.update_health(getattr(self.plant, "health", 100))
        except Exception:
            pass
        
        try:
            self.update_water(getattr(self.plant, "water", 0))
        except Exception:
            pass
        
        # Update badges
        self._update_badges()
        
        # Update plant icon
        try:
            img_obj = getattr(self.plant, "img_obj", None)
            if img_obj is not None:
                self.show_plant_photo(img_obj)
            else:
                self._plant_base = None
                self.itemconfig(self.img_item, image="")
        except Exception:
            pass
        self._place_plant_icon()
    
    def _update_badges(self):
        """Update visibility of status badges."""
        # P badge: plant has pending cross/pollinated
        try:
            has_pending = _hand_crossed(self.plant)
            self.itemconfig("p_badge", state="normal" if has_pending else "hidden")
        except Exception:
            pass
        
        # ! badge: pollen ready today (only show if not pollinated)
        try:
            today = None
            try:
                today = int(getattr(self.app, "_today", lambda: 0)())
            except Exception:
                pass
            
            inspected_today = (getattr(self.plant, "last_anther_check_day", None) == today)
            anthers_ok = bool(getattr(self.plant, "anthers_available_today", False))
            has_pending = _hand_crossed(self.plant)
            
            show_bang = (not has_pending) and inspected_today and anthers_ok
            
            # Clear stale availability if day changed
            if (today is not None) and (getattr(self.plant, "last_anther_check_day", None) not in (None, today)):
                try:
                    self.plant.anthers_available_today = False
                except Exception:
                    pass
            
            # (Pollen ready used to be shown as "#89!" on the plot; the
            # Inspect window shows it now, so the plot keeps its plain number.)
            self.itemconfig("bang_badge", state="hidden")
            try:
                pid = getattr(self.plant, "id", "")
                self.itemconfig(self.label_item, text=f"{pid}")
            except Exception:
                pass
            self._sync_label_visibility()
        except Exception:
            try:
                self.itemconfig("bang_badge", state="hidden")
            except Exception:
                pass
        
        # E badge: emasculated
        try:
            # shown as soon as any flower of the plant is emasculated
            is_emasculated = (int(getattr(self.plant, "n_emasculated", 0) or 0) > 0
                              or bool(getattr(self.plant, "emasculated", False)))
            self.itemconfig("e_badge", state="normal" if is_emasculated else "hidden")
        except Exception:
            is_emasculated = False
        self._place_badges(is_emasculated)
        self.update_note_badge()

    _BADGE_LEFT = 1      # x of the first badge (the plot's very top-left)
    _BADGE_GAP = 2

    def update_note_badge(self):
        """The ✎ of »The Magnificent Seven« and »True Breeders«: shown while
        a notebook entry waits for this plant."""
        show = False
        try:
            if (self.plant is not None and getattr(self.app, "_active_mission", None)
                    in ("mission_seven", "mission_pure_line")):
                import missions as _ms
                show = _ms.note_needs_mark(self.app, self.plant)
        except Exception:
            show = False
        try:
            # (compared with what the canvas shows: elsewhere the whole
            # badge group is hidden now and then, e.g. in Fast Forward)
            cur = self.itemcget("note_badge", "state") != "hidden"
            if show != cur:
                self._note_shown = show
                self.itemconfig("note_badge", state="normal" if show else "hidden")
                e_shown = self.itemcget("e_badge", "state") != "hidden"
                self._place_badges(e_shown)
        except Exception:
            pass

    def _note_badge_click(self):
        """The ✎ clicked: this plant selected, its Inspect window open."""
        try:
            app = self.app
            idx = app.tiles.index(self)
            app.root.after(30, lambda: (app._apply_drag_selection({idx}),
                                        app._on_inspect_unified()))
        except Exception:
            pass

    def _place_badges(self, e_shown):
        """E (emasculated) in the very top-left corner of the plot and P
        (pollinated) right next to it — or in the corner itself when there
        is no E — so neither covers the plant number (top-right)."""
        try:
            s = getattr(self, "badge_size", 18)
            e_x = self._BADGE_LEFT
            p_x = self._BADGE_LEFT + ((s + self._BADGE_GAP) if e_shown else 0)
            p_shown = self.itemcget("p_badge", "state") != "hidden"
            n_x = p_x + ((s + self._BADGE_GAP) if p_shown else 0)     # ✎ after E and P
            for tag, attr, x in (("e_badge", "_e_badge_x", e_x),
                                 ("p_badge", "_p_badge_x", p_x),
                                 ("bang_badge", "_bang_badge_x", p_x),
                                 ("note_badge", "_note_badge_x", n_x)):
                cur = getattr(self, attr, x)
                if cur != x:
                    self.move(tag, x - cur, 0)
                setattr(self, attr, x)
                self._stack_raise(tag)
        except Exception:
            pass
    
    # ========================================================================
    # Bar Updates
    # ========================================================================
    
    def update_health(self, percent):
        """
        Update health bar display.
        
        Args:
            percent: Health percentage (0-100)
        """
        percent = max(0, min(100, percent))
        pad = self.bar_pad
        
        # Calculate bar width
        max_w = (self.w - pad) - pad
        # (whole pixels: a change too small to see doesn't redraw the plot)
        new_x1 = round(pad + (max_w * (percent / 100)))
        
        # Update bar geometry
        y0 = self.hb_y_start
        y1 = self.hb_y_end
        self.coords(self.hb_fill, pad, y0, new_x1, y1)
        
        # Color gradient: red → yellow → green (in 5 % steps)
        t = round(percent / 5) * 5 / 100
        if t < 0.5:
            color = lerp_color(RED, YELLOW, t * 2)
        else:
            color = lerp_color(YELLOW, GREEN, (t - 0.5) * 2)
        
        self.itemconfig(self.hb_fill, fill=color)

        # Heart display (Game Settings ▸ "Health: show as hearts") — kept
        # in sync every call, same as the bar above, regardless of which
        # one is actually visible right now.
        try:
            n_filled = health_heart_count(percent)
            for i, item in enumerate(getattr(self, "health_heart_items", ())):
                fill = HEALTH_HEART_FILLED_COLOR if i < n_filled else HEALTH_HEART_EMPTY_COLOR
                self.itemconfig(item, fill=fill)
        except Exception:
            pass

    def update_water(self, percent):
        """
        Update water bar display.
        
        Args:
            percent: Water percentage (0-100)
        """
        percent = max(0, min(100, percent))
        pad = self.bar_pad
        
        # Calculate bar height (fills from bottom up)
        wb_min_y = pad
        wb_max_y = self.w - pad
        total_height = wb_max_y - wb_min_y
        
        new_y0 = round(wb_max_y - (total_height * (percent / 100)))     # (whole pixels)
        
        # Update bar geometry
        self.coords(
            self.wb_fill,
            pad,
            new_y0,
            self.water_thick,
            wb_max_y
        )
        
        # Soil-moisture band color (see WATER_MOISTURE_BANDS above) — the
        # same lookup the Help dialog's legend documents, so both the bar
        # and the drop icon actually match what the game tells the player
        # to expect, instead of a smooth gradient of its own that never
        # matched those five named bands.
        color = water_moisture_color(percent)
        self.itemconfig(self.wb_fill, fill=color)
        try:
            self.itemconfig(self.water_drop_item, fill=color)
        except Exception:
            pass
        # the bed's earth shows how moist it is (watering can, rain): its
        # picture is made anew only when the moisture band changes
        try:
            band = soil_wet_from_water(percent)
            if band != self.__dict__.get('_water_band'):
                self._water_band = band
                if DRAWN_SOIL and self.__dict__.get('plant') is not None:
                    self._bg_cache_key = None
                    self.set_soil_color(self.__dict__.get('_last_applied_hex') or self.soil)
        except Exception:
            pass
    
    # ========================================================================
    # Appearance
    # ========================================================================
    
    def set_soil_color(self, soil_hex: str):
        """
        Change the soil background colour.

        Fast path: when a texture image is active it covers bg_rect, wb_bg,
        hb_bg, and the canvas bg entirely — so we skip all those itemconfigure
        calls and only pay for the image lookup/swap.

        Slow path (no textures / PIL missing): solid colour + snow blend,
        with a hex-change guard so bar updates only fire when the colour
        actually changes.
        """
        self._last_applied_hex = soil_hex
        # a beehive / weather station (and its snow) follows the light of the hour
        if self.__dict__.get("special_object"):
            try:
                if (special_snow_light(getattr(self, "_lighting_bucket", 100))
                        != self.__dict__.get("_special_snow_lt")):
                    self._render_special_object()
            except Exception:
                pass

        if self._try_set_bg_image():
            # Texture active — nothing else to update
            self.soil = soil_hex
            return

        # ── Fallback: solid colour + snow blend ───────────────────────────
        display = self._blend_snow(soil_hex)
        if display == getattr(self, '_last_display_hex', None):
            return   # colour unchanged — skip all tkinter calls
        self._last_display_hex = display
        self.soil = display

        try:
            self.itemconfigure(self.bg_rect, fill=display)
        except Exception:
            pass
        try:
            if hasattr(self, "wb_bg"):
                self.itemconfigure(self.wb_bg, fill=display)
            if hasattr(self, "hb_bg"):
                self.itemconfigure(self.hb_bg, fill=display)
        except Exception:
            pass
        try:
            self.configure(bg=display)
        except Exception:
            pass

    def _try_set_bg_image(self, bucket=None, apply=True) -> bool:
        """
        Look up (or lazily bake) the PhotoImage for the current
        (mode, season, variant, lighting_bucket, snow_bucket) and swap it
        onto bg_img_item.  Returns True on success, False if not ready.

        apply=False (with bucket: a coming light step): only bake the
        picture, ahead of time — into the shared cache, or (a plot's own
        picture) kept as self._prepared — so that when the step comes, the
        plot only has to show it (GardenApp._daynight_prefetch).

        Hot-path optimisations
        ──────────────────────
        • PIL imported at module level — no per-call import overhead.
        • Season read from app._bg_current_season (set once per sim-hour by
          _update_snow_covers) — not recomputed per tile per frame.
        • Early-exit on unchanged key — zero tkinter calls in the common case.
        • Variant indices assigned once at first call per tile.
        """
        if not _PIL_AVAILABLE:
            return False

        try:
            app = self.app
            if not app.__dict__.get('_bg_texture_enabled', True):
                # Textures turned off in Game Settings — fall back to the
                # plain solid-colour rendering path below (same one used
                # when PIL is unavailable). bg_img_item sits ON TOP of the
                # solid-colour rect and stays visible once an image is set
                # on it, so the fallback color change alone wouldn't show
                # through — it has to be explicitly cleared too. Guarded so
                # this only actually touches the canvas once, not on every
                # render call while textures stay disabled.
                if not getattr(self, '_bg_img_cleared_for_disabled', False):
                    try:
                        self.itemconfig(self.bg_img_item, image='')
                    except Exception:
                        pass
                    # Measuring station's second stacked texture copy
                    # (see below) needs clearing too, or it'd leave a
                    # stale texture on the bottom half even though the
                    # top half correctly went blank.
                    if hasattr(self, '_bg_img_item2'):
                        try:
                            self.itemconfig(self._bg_img_item2, image='')
                        except Exception:
                            pass
                    self._bg_img_cleared_for_disabled = True
                self._decor_now = None
                return False
            self._bg_img_cleared_for_disabled = False
            cache    = app.__dict__.get('_bg_photo_cache')
            pil_imgs = app.__dict__.get('_bg_pil_images')
            if not pil_imgs:   # None or empty — textures not loaded
                return False

            # ── Assign per-tile variant indices once ──────────────────────
            if self._bg_grass_vi is None:
                n_g = max(1, app.__dict__.get('_bg_grass_variants', 1))
                n_s = max(1, app.__dict__.get('_bg_soil_variants',  1))
                # Seeded by position AND plot — seeding on self.idx alone
                # meant every plot's tile at the same grid position (idx
                # ranges 0..GRID_SIZE-1 identically per plot) picked the
                # exact same variant, making every plot look like a clone
                # of the first regardless of soil colour. This same
                # variant index gets reused across every season change
                # (see below — season only picks which image FILE a given
                # variant number maps to), so this one fix is enough to
                # keep plots visually distinct through spring/summer/
                # autumn/winter too, without any separate seasonal fix.
                rng = random.Random(self.idx * 31337 + getattr(self, 'plot_idx', 0) * 104729)
                self._bg_grass_vi = rng.randint(0, n_g - 1)
                self._bg_soil_vi  = rng.randint(0, n_s - 1)
                # (GRASS_DECOR: the design changes by the day, see _decor_design)

            # ── Mode and variant ──────────────────────────────────────────
            plant = self.plant
            plant_alive = plant is not None and plant.__dict__.get('alive', True)
            plant_dead  = plant is not None and not plant.__dict__.get('alive', True)
            linger      = self._soil_linger_until
            use_soil    = plant_alive or plant_dead or (linger > app.__dict__.get('_snow_sim_hour', 0))
            if use_soil:
                mode = 'soil';  vi = self._bg_soil_vi
            else:
                mode = 'grass'; vi = self._bg_grass_vi

            # ── Season ────────────────────────────────────────────────────
            # A per-tile override (see __init__'s season_override param)
            # takes priority over the app's global season — lets a single
            # scene mix seasons tile-by-tile (tutorial.py's locked autumn
            # border around a spring interior).
            season = getattr(self, '_season_override', None) or app.__dict__.get('_bg_current_season', 'spring')
            snow_bkt    = min(7, round(snow_visual(self.snow_cover) * 7))

            # Winter always shows autumn textures as its base — winter textures
            # only appear when it's actually snowing (on any season).
            base_season = 'autumn' if season == 'winter' else season

            # When winter falls back to autumn, limit to grass_autumn1-5 /
            # soil_autumn1-5 so the heavier autumn variants don't appear
            # in winter. Cap vi to 4 (0-indexed → files 1-5).
            if season == 'winter':
                vi = min(vi, 4)

            # drawn soil beds: the plot's own grass with its bed on it
            drawn = DRAWN_SOIL and mode == 'soil'
            if drawn:
                gvi = min(self._bg_grass_vi, 4) if season == 'winter' else self._bg_grass_vi
                vi = ('d', gvi, _soil_variant(self.idx, getattr(self, 'plot_idx', 0)))

            wet = 0                     # (set below: the rain's wetness)
            soil_wet = 0                # (the bed: the rain's or its own watering)

            def fb(m_, s_, v_, b_):
                if drawn and m_ == 'soil':
                    return _drawn_soil_image(pil_imgs, s_, v_[1], b_, v_[2], soil_wet)
                return _find_base_image(pil_imgs, m_, s_, v_, b_)

            if bucket is None:
                bucket = self._lighting_bucket

            dk = None
            g_day = sim_abs_day(app)
            # (Fast Forward: the plots without their small details — tufts,
            # fallen leaves, bird tracks change day by day and would make
            # every refresh re-make every plot's picture; back when it ends.
            # Not with "full detail" in the Fast Forward Rendering settings.)
            _ffw = bool(app.__dict__.get('fast_forward', False)
                        and app.__dict__.get('_ff_lean', True))
            if GRASS_DECOR and mode == 'grass' and not _ffw:
                design = _decor_design(self.idx, getattr(self, 'plot_idx', 0), g_day)
                kind = _decor_kind(season, base_season, snow_bkt) if design else None
                if kind:
                    dk = (kind, design)
            tk_ = None
            trk_lay = None
            if BIRD_TRACKS and snow_bkt >= 7 and getattr(self, 'special_object', None) is None and not _ffw:
                try:
                    import sys as _sys
                    _mod = _sys.modules.get(type(app).__module__)
                    cols = int(getattr(_mod, 'TILES_PER_ROW', 16))
                    rows = int(getattr(_mod, 'ROWS', 8))
                    sz = fb(mode, base_season, vi, bucket)
                    sz = sz.size if sz is not None else (85, 85)
                    t_ep = track_epoch(app)
                    if t_ep is not None:
                        trk_lay = _track_layer(getattr(self, 'plot_idx', 0), t_ep, self.idx,
                                               self.idx // cols, self.idx % cols, rows, cols, sz)
                        if trk_lay is not None:
                            tk_ = _track_version(getattr(self, 'plot_idx', 0), self.idx,
                                                 rows, cols, sz)
                except Exception:
                    tk_ = None
            lk = None
            if GRASS_DECOR and mode == 'grass' and season == 'autumn' and snow_bkt == 0 and not _ffw:
                lk = _leaf_variant(self.idx, getattr(self, 'plot_idx', 0),
                                   sim_abs_hour(app)) or None
            # rain: the ground wet (darker), a puddle on some plots; falling
            # snow: flakes on the plots (not under deep snow / the station)
            wet = 0
            pud = None
            flk = 0
            if snow_bkt < 3:
                wet = int(app.__dict__.get('_wet_bkt', 0) or 0)
                # (puddles only on empty grass: none on a plot with a plant,
                # nor under the beehive / weather station)
                if (wet >= 2 and getattr(self, 'special_object', None) is None
                        and plant is None and mode == 'grass'):
                    pud = _puddle_spot(self.idx, getattr(self, 'plot_idx', 0))
            soil_wet = wet
            if drawn and plant is not None and snow_bkt < 3:
                soil_wet = max(wet, soil_wet_from_water(getattr(plant, 'water', 0)))
            if app.__dict__.get('_flakes_on') and getattr(self, 'special_object', None) is None:
                flk = 1 + (self.idx * 7 + getattr(self, 'plot_idx', 0) * 3) % 3
            # (the tracks by their picture: a visit that leaves nothing on this
            # plot doesn't redraw it)
            key = (mode, base_season, vi, bucket, snow_bkt, dk,
                   (tk_ if trk_lay is not None else None), lk,
                   wet, ((pud, wet) if pud is not None else None), flk, soil_wet)
            if key == self._bg_cache_key:
                return True   # nothing changed — zero tkinter calls
            if not apply and not app.__dict__.get('_bg_texture_enabled', True):
                return False

            # ── Lazily bake PhotoImage ────────────────────────────────────
            if cache is None:
                cache = {}
                app._bg_photo_cache = cache

            # Pictures with this plot's own bird tracks or fallen leaves are
            # the plot's own (one PhotoImage each, the last few pictures kept
            # as PIL images): in the shared cache they piled up by the
            # thousand — every plot x every visit x every light step — until
            # Tk ran out of memory (a crash on Windows).
            personal = trk_lay is not None or lk is not None or pud is not None
            photo = None if personal else cache.get(key)
            if personal:
                prep = self.__dict__.get('_prepared')
                if prep is not None and prep[0] == key:
                    photo = prep[1]            # (baked ahead of this light step)
                if not apply and photo is not None:
                    return True
            elif not apply and photo is not None:
                return True                    # (already baked)
            img = _PERSONAL_PIL.get(key) if (personal and photo is None) else None
            if photo is None and img is not None:
                _PERSONAL_PIL.move_to_end(key)
            if photo is None and img is None:
                base = fb(mode, base_season, vi, bucket)
                if base is None:
                    return False

                if snow_bkt > 0:
                    # Snow on any season blends from base toward winter textures.
                    t = (snow_bkt / 7.0) ** 0.75
                    winter_tex = fb(mode, 'winter', vi, bucket)
                    if winter_tex is not None:
                        img = _PilImage.blend(
                            base.convert('RGBA'),
                            winter_tex.convert('RGBA'), t)
                    else:
                        img = base
                else:
                    img = base
                # the bird tracks first: snow heaps lie on top of them
                if tk_ is not None:
                    day2 = fb(mode, base_season, vi, 100)
                    if day2 is not None:
                        wd = fb(mode, 'winter', vi, 100)
                        if wd is not None:
                            day2 = _PilImage.blend(day2.convert('RGBA'), wd.convert('RGBA'),
                                                   (snow_bkt / 7.0) ** 0.75)
                    lay = trk_lay
                    if lay is not None:
                        img = _with_layer(img, day2 if day2 is not None else img, lay,
                                          (mode, base_season, vi, bucket, snow_bkt),
                                          neutral=True)
                if dk is not None:
                    day = fb(mode, base_season, vi, 100)
                    if day is not None and snow_bkt > 0:
                        wd = fb(mode, 'winter', vi, 100)
                        if wd is not None:
                            day = _PilImage.blend(day.convert('RGBA'), wd.convert('RGBA'),
                                                  (snow_bkt / 7.0) ** 0.75)
                    img = _with_decor(img, day if day is not None else img, dk[0], dk[1],
                                      (base_season, vi, bucket, snow_bkt))
                if lk is not None:
                    # the day's fallen leaves, on top
                    lay = _leaf_layer(lk, img.size)
                    if lay is not None:
                        day3 = fb(mode, base_season, vi, 100)
                        img = _with_layer(img, day3 if day3 is not None else img, lay,
                                          (mode, base_season, vi, bucket, snow_bkt))
                if wet:
                    img = _wet_img(img, wet)
                if pud is not None:
                    day4 = fb(mode, base_season, vi, 100)
                    day4 = day4 if day4 is not None else img
                    if not flk:                 # (the shimmer: see show_puddle_phase)
                        _PUD_SRC[key] = (img, day4, pud, wet)
                        while len(_PUD_SRC) > 300:
                            _PUD_SRC.popitem(last=False)
                    img = _with_puddle(img, day4, pud, wet)
                if flk:
                    lay = _flake_layer(flk, img.size)
                    day5 = fb(mode, base_season, vi, 100)
                    img = _with_layer(img, day5 if day5 is not None else img, lay,
                                      (mode, base_season, vi, bucket, snow_bkt))
                # Soil and grass are opaque: without an alpha channel the
                # picture is copied rather than blended when drawn (cheaper,
                # above all on the Mac).
                try:
                    if img.mode == "RGBA" and img.getchannel("A").getextrema()[0] >= 255:
                        img = img.convert("RGB")
                except Exception:
                    pass
                if personal:
                    _PERSONAL_PIL[key] = img
                    while len(_PERSONAL_PIL) > PERSONAL_PIL_MAX:
                        _PERSONAL_PIL.popitem(last=False)
            if photo is None:
                photo = _PilImageTk.PhotoImage(img)
                if not personal:
                    cache[key] = photo
                    if len(cache) > SHARED_PHOTO_MAX:
                        _trim_photo_cache(app, cache)
            if not apply:
                if personal:
                    self._prepared = (key, photo)
                return True
            self._prepared = None

            self.itemconfig(self.bg_img_item, image=photo)
            self._own_photo = photo if personal else None   # (the last one is let go)
            self._bg_cache_key = key
            self._decor_now = dk                 # (its flowers: see decor_flower_spots)

            # Measuring station's canvas is resized taller than a single
            # baked texture image (see set_special_object) — tile a
            # second copy of the same image directly below the first, to
            # cover the full doubled height rather than leaving the
            # bottom half untextured.
            if getattr(self, 'special_object', None) == 'measuring_station':
                try:
                    if not hasattr(self, '_bg_img_item2'):
                        self._bg_img_item2 = self.create_image(0, self.w, anchor='nw', tags='bg_img')
                        # Stack above bg_rect (so the texture actually
                        # shows, not just the solid fallback underneath
                        # it) but below the plant-icon item (so the
                        # station's icon stays visible on top, rather
                        # than getting covered by this new background
                        # layer created after it).
                        self.tag_raise(self._bg_img_item2, self.bg_rect)
                        self.tag_lower(self._bg_img_item2, self.img_item)
                    self.itemconfig(self._bg_img_item2, image=photo)
                except Exception:
                    pass

            return True

        except Exception:
            return False
    def show_puddle_phase(self, phase):
        """The puddle's reflections in shimmer step 0, 1 or 2 (only this
        plot's picture is swapped; the three pictures are made once per
        light step and kept)."""
        key = self.__dict__.get('_bg_cache_key')
        if not key or len(key) < 11 or key[9] is None or key[10]:
            return
        fr = self.__dict__.get('_pud_frames')
        if fr is None or fr[0] != key:
            fr = (key, {})
            self._pud_frames = fr
        photo = fr[1].get(phase)
        if photo is None:
            src = _PUD_SRC.get(key)
            if src is None or not _PIL_AVAILABLE:
                return
            try:
                im = _with_puddle(src[0], src[1], src[2], src[3], phase=phase).convert("RGB")
                photo = _PilImageTk.PhotoImage(im)
            except Exception:
                return
            fr[1][phase] = photo
        try:
            self.itemconfig(self.bg_img_item, image=photo)
            self._own_photo = photo
        except Exception:
            pass

    # ========================================================================
    # Snow System
    # ========================================================================

    def _blend_snow(self, soil_hex: str) -> str:
        """
        Blend *soil_hex* toward a cold blue-white based on self.snow_cover.

        The snow colour is slightly blue-white (not pure white) so it looks
        like packed snow on soil rather than a blank tile.  A mild gamma
        curve makes coverage visible early.
        """
        cover = snow_visual(self.snow_cover)
        if cover <= 0.0:
            return soil_hex
        try:
            h = soil_hex.lstrip("#")
            r = int(h[0:2], 16)
            g = int(h[2:4], 16)
            b = int(h[4:6], 16)
            # Snow target: cold blue-white, with per-tile subtle variation
            sr, sg, sb = 238, 244, 255
            t = cover ** 0.75          # gamma: visible at low coverage too
            nr = int(r + (sr - r) * t)
            ng = int(g + (sg - g) * t)
            nb = int(b + (sb - b) * t)
            return f"#{nr:02x}{ng:02x}{nb:02x}"
        except Exception:
            return soil_hex

    def set_snow_cover(self, cover: float, quiet=False):
        """
        Update snow coverage (0.0–1.0) and refresh tile colours.

        Called each simulated hour by the garden app.  Uses the last colour
        the day/night system passed to set_soil_color() so snow blends
        correctly on top of whatever lighting is active.
        quiet (Fast Forward): only the state; drawn with the next garden
        refresh (see apply_snow_state).
        """
        cover = max(0.0, min(1.0, float(cover)))
        if abs(cover - self.snow_cover) < 0.004:
            return                                 # skip trivial updates
        self.snow_cover = cover
        if quiet:
            self._bg_cache_key = None
            self._snow_dirty = True
            return
        self._update_snow_top()                    # snow over a seed / seedling
        if getattr(self, "special_object", None):
            try:
                if special_snow_level(cover) != self.__dict__.get("_special_snow_lv"):
                    self._render_special_object()  # snow on the hive / station
            except Exception:
                pass
        self._bg_cache_key = None                  # force image rebake with new snow level
        last = getattr(self, "_last_applied_hex", self.soil.lstrip("#") and self.soil)
        self.set_soil_color(last)                  # re-composite with new cover
