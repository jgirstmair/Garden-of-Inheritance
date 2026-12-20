"""A small gold laurel wreath: the mark of an achievement earned on
Realistic (Achievements window, the pop-up). Drawn, no picture file."""

import math

_CACHE = {}

GOLD = (212, 160, 23)
GOLD_LIGHT = (246, 214, 110)
GOLD_DARK = (122, 86, 12)


def laurel_image(size=24, dim=False):
    """The wreath as a PIL RGBA image, size x size px. dim: pale and grey
    (not yet earned)."""
    key = (int(size), bool(dim))
    if key in _CACHE:
        return _CACHE[key].copy()
    from PIL import Image, ImageDraw
    S = 8
    W = int(size) * S
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = W / 2, W * 0.50
    R = W * 0.36
    if dim:
        fill, light, dark = (205, 198, 182), (228, 222, 208), (165, 156, 138)
    else:
        fill, light, dark = GOLD, GOLD_LIGHT, GOLD_DARK

    def leaf(x, y, ang, L, Wd):
        """A pointed leaf centred at x, y, pointing at ang (radians)."""
        pts = []
        n = 14
        for i in range(n + 1):                       # one side, tip to base
            t = i / n
            a = math.pi * t
            px = (0.5 - t) * L
            py = math.sin(a) * Wd / 2
            pts.append((px, py))
        for i in range(n + 1):                       # other side back
            t = 1 - i / n
            a = math.pi * t
            px = (0.5 - t) * L
            py = -math.sin(a) * Wd / 2
            pts.append((px, py))
        ca, sa = math.cos(ang), math.sin(ang)
        out = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
        d.polygon(out, fill=fill + (255,), outline=dark + (255,), width=ow)
        # the midrib, a little lighter
        d.line([(x - 0.35 * L * ca, y - 0.35 * L * sa), (x + 0.35 * L * ca, y + 0.35 * L * sa)],
               fill=light + (255,), width=max(1, S // 2))

    ow = S if size <= 40 else max(1, S // 2)          # outlines: 1 px when small
    stem_w = max(2, int(W * 0.035))
    for side in (-1, 1):
        # the stem: an arc from the bottom (0) up one side to near the top
        arc = []
        for i in range(40):
            t = i / 39
            th = math.pi * (0.06 + 0.80 * t)                # 0 = bottom
            arc.append((cx + side * R * math.sin(th), cy + R * math.cos(th)))
        d.line(arc, fill=dark + (255,), width=stem_w, joint="curve")
        # leaves along it, pointing up and outward, smaller towards the top
        nl = 6
        for k in range(nl):
            t = (k + 0.5) / nl
            th = math.pi * (0.10 + 0.76 * t)
            x = cx + side * R * math.sin(th)
            y = cy + R * math.cos(th)
            tang = math.atan2(-R * math.sin(th), side * R * math.cos(th))   # along the stem, upward
            L = W * (0.20 - 0.06 * t)
            Wd = L * 0.46
            for off in (-0.55, 0.55):                         # a pair: outer and inner
                ang = tang + off * side
                ox = math.cos(ang) * L * 0.42
                oy = math.sin(ang) * L * 0.42
                leaf(x + ox, y + oy, ang, L, Wd)
        # the top leaf
        th = math.pi * 0.88
        x = cx + side * R * math.sin(th)
        y = cy + R * math.cos(th)
        tang = math.atan2(-R * math.sin(th), side * R * math.cos(th))
        L = W * 0.14
        leaf(x + math.cos(tang) * L * 0.4, y + math.sin(tang) * L * 0.4, tang, L, L * 0.46)
    # a little bow at the bottom
    by = cy + R * 0.98
    bw = W * 0.07
    d.ellipse([cx - bw * 1.6, by - bw * 0.7, cx - bw * 0.1, by + bw * 0.7],
              fill=light + (255,), outline=dark + (255,))
    d.ellipse([cx + bw * 0.1, by - bw * 0.7, cx + bw * 1.6, by + bw * 0.7],
              fill=light + (255,), outline=dark + (255,))
    d.ellipse([cx - bw * 0.5, by - bw * 0.5, cx + bw * 0.5, by + bw * 0.5],
              fill=fill + (255,), outline=dark + (255,))
    out = im.resize((int(size), int(size)), Image.LANCZOS)
    _CACHE[key] = out
    return out.copy()
