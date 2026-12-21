"""
pea_render.py — draws a growing pea plant from its traits and age
(the "Grown" plant style of the Garden of Inheritance).

Structure: seed -> folded shoot that opens its first leaves -> leaf pair
after leaf pair (tall: long stem pieces, dwarf: short ones and fewer pairs)
-> buds -> flowers (axial in the leaf angles or terminal at the top,
purple or white) -> pods exactly where the flowers were (green or yellow,
inflated or constricted) -> dry, ripe pods. Optional soft painted polish.

Pictures are drawn with Pillow at 3x size and scaled down, once per plant
and half day (the game caches them) — never per frame.
"""
import math
import os
import random
import threading
from collections import OrderedDict

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

TILE = 64            # final picture size (same as the plant icons)
SS = 3               # supersampling (module default; plant_image picks per size)
TILE_SS = 5          # tile pictures are drawn at 5x and scaled down: finer edges.
                     # (the background helpers do this work, see pea_worker.py)
S = TILE * SS
OW = 2               # outline width at 3x (~2/3 px in the tile: soft, less pixelated)
# Strength of the "painted" style (Game Settings > Plant style)
PAINT_SHADE = 0.22   # leaf base a bit darker...
PAINT_LIGHT = 0.40   # ...and its sunlit half lighter
PAINT_GLOW = 0.32    # soft glow around the plant
PAINT_WARM = (1.02, 2, 0.97)   # a hint of golden light: red x1.02 +2, blue x0.97
PAINT_SAT = 1.12     # a little more colour, so the painted plants stay lush green
PAINTERLY = True     # soft, hand-painted polish (set per call by plant_image)
STAKED = False       # "staked" style: support stake, smaller pods, soft outline
TENDRIL_FRAME = 0    # 0 = at rest; 1..4 = the plant swaying (see SWAY)
TENDRIL_FRAMES = 5
# The slow nodding of a growing pea (as in time-lapse films): in frame f the
# stem leans by SWAY[f] (right +, left -) — the top most, the foot not at
# all — and the tendril tips curl a little further, each its own way. The
# game steps through 0, 1, 2, 1, 0 (or 0, 3, 4, 3, 0) on a few plants at a
# time; each frame is drawn once per picture and then only swapped.
SWAY = (0.0, 0.5, 1.0, -0.5, -1.0)
SWAY_PX = 2.2        # how far the top of a full-grown plant moves (tile pixels)
# Dead plant: the plant as it was, but dried out — every part brown and
# shrivelled, leaves hanging limp against the stem, the top bowed over.
DEAD = False
DEAD_LEAF = ((150, 112, 58, 255), (118, 84, 42, 255), (172, 138, 80, 255), (96, 68, 36, 255))
DEAD_STEM = (122, 92, 50, 255)
DEAD_THIN = (110, 84, 48, 255)          # tendrils and stalks
DEAD_FLOWER = (140, 104, 70, 255)
# capture=True (plant_image): the buds/flowers and the pods are also kept
# as masks, so a picture can show where they are (see last_parts()).
CAPTURE = False
TENDRIL_AMP = 0.55   # how far a tendril tip may bend (radians, roughly)

# ---------------------------------------------------------------- colours
OUT = (22, 38, 20, 255)          # thin outline (~1 px in the tile): a deep green, not black
HEIGHT = 0.9                     # overall plant height factor
DEPTH_ALPHA = 1.0                # leaves on the far side are drawn this opaque (depth cue)
DEPTH_BRIGHT = 0.15              # ...and this much brighter, as if further away in the light
STEM = (60, 128, 38, 255)
LEAF = (78, 150, 72, 255)      # slightly blue-green, like real pea leaves
LEAF_HI = (124, 190, 84, 255)       # light midrib / highlight
LEAF_OLD = (186, 170, 70, 255)      # yellowing at the end of the season
# Purple peas: a lilac standard with a deeper base and dark veins, deep
# wine-purple wings, a pale keel. White peas: white petals, the keel a touch green.
PURPLE = {"std": (184, 140, 214, 255), "std_base": (150, 92, 176, 255),
          "wing": (122, 46, 128, 255), "out": (26, 16, 36, 255)}
WHITE = {"std": (252, 252, 246, 255), "std_base": (236, 240, 222, 255),
         "wing": (240, 242, 232, 255), "out": (28, 30, 24, 255)}
POD_GREEN = (110, 182, 54, 255)
POD_YELLOW = (238, 214, 60, 255)
POD_DRY = (204, 172, 100, 255)
POD_DRY_OUT = (40, 30, 16, 255)
SEED = (122, 200, 70, 255)
SEED_COL = {"yellow": ((232, 204, 78, 255), (120, 96, 30, 255)),
            "green": ((128, 186, 76, 255), (44, 80, 30, 255))}
TENDRIL = (70, 112, 58, 255)        # thin stalks
TENDRIL_CURL = (128, 160, 92, 255)  # the tendrils themselves: pale, fine (as in the time-lapse)

# ---------------------------------------------------------------- curiosity looks
# The Curiosity Garden's invented genes (curiosity.py) change only the
# colour, pattern or size of what is drawn anyway: traits["_looks"] =
# "code:strength,..." (strength 0.5: one copy of an intermediate gene).
# plant_image sets these for one picture and puts everything back after.
LOOKS = {}
FLOWER_K = 1.0       # flower size
LEAF_K = 1.0         # leaf length and width
LEAF_WK = 1.0        # leaf width only (narrow leaves)
STEM_W = 1.0         # stem thickness
POD_LK = 1.0         # pod length
SEED_K = 1.0         # the sown pea's size
VEIN_W = 1           # petal veins
PATTERN = {}         # extra drawing: picotee rim colour, flake / stripe colours...
_FL_PALS = {
    "fl_pink": {"std": (246, 186, 212, 255), "std_base": (226, 120, 170, 255),
                "wing": (214, 86, 146, 255), "vein": (190, 80, 130, 255),
                "keel": (246, 226, 234, 255), "out": (60, 20, 40, 255)},
    "fl_crimson": {"std": (214, 40, 60, 255), "std_base": (160, 20, 40, 255),
                   "wing": (178, 24, 48, 255), "vein": (120, 10, 30, 255),
                   "keel": (240, 200, 206, 255), "out": (50, 10, 16, 255)},
    "fl_sky": {"std": (178, 204, 240, 255), "std_base": (120, 150, 214, 255),
               "wing": (110, 140, 210, 255), "vein": (80, 100, 170, 255),
               "keel": (226, 234, 248, 255), "out": (24, 30, 60, 255)},
    "fl_maroon": {"std": (92, 24, 48, 255), "std_base": (60, 10, 30, 255),
                  "wing": (70, 14, 36, 255), "vein": (40, 6, 20, 255),
                  "keel": (180, 150, 170, 255), "out": (20, 4, 10, 255)},
    "fl_salmon": {"std": (250, 170, 140, 255), "std_base": (236, 120, 96, 255),
                  "wing": (232, 120, 100, 255), "vein": (200, 90, 70, 255),
                  "keel": (252, 226, 214, 255), "out": (70, 30, 20, 255)},
    "fl_yellow": {"std": (250, 236, 150, 255), "std_base": (236, 210, 90, 255),
                  "wing": (246, 228, 130, 255), "vein": (210, 190, 80, 255),
                  "keel": (250, 244, 200, 255), "out": (60, 50, 10, 255)},
    "fl_pale": {"std": (236, 226, 236, 255), "std_base": (220, 206, 222, 255),
                "wing": (214, 198, 216, 255), "vein": (200, 186, 200, 255),
                "keel": (240, 236, 240, 255), "out": (60, 50, 60, 255)},
}
_LEAF_COLS = {"lf_gold": (176, 196, 70, 255), "lf_wine": (128, 58, 78, 255),
              "lf_silver": (120, 158, 150, 255), "lf_albino": (236, 240, 226, 255),
              "lf_pale": (150, 186, 110, 255)}
_POD_COLS = {"pd_purple": (124, 60, 138, 255), "pd_red": (204, 56, 52, 255),
             "pd_black": (56, 44, 52, 255)}
_PEA_COLS = {"ps_ruby": ((196, 40, 52, 255), (90, 14, 20, 255)),
             "ps_coal": ((44, 38, 42, 255), (10, 8, 10, 255)),
             "ps_blue": ((96, 160, 150, 255), (30, 70, 66, 255)),
             "ps_gold": ((236, 186, 40, 255), (120, 84, 10, 255))}
PALE_PATCH = (238, 242, 214, 255)
_LOOK_GLOBALS = ("LOOKS", "FLOWER_K", "LEAF_K", "LEAF_WK", "STEM_W", "POD_LK", "SEED_K",
                 "VEIN_W", "PATTERN", "LEAF", "LEAF_HI", "STEM", "POD_GREEN", "POD_YELLOW",
                 "TENDRIL", "TENDRIL_CURL", "PURPLE", "WHITE", "SEED_COL", "HEIGHT")


def parse_looks(text):
    out = {}
    for part in str(text or "").split(","):
        if ":" in part:
            k, v = part.split(":", 1)
            try:
                out[k.strip()] = max(0.0, min(1.0, float(v)))
            except Exception:
                pass
        elif part.strip():
            out[part.strip()] = 1.0
    return out


def _apply_looks(looks):
    """Sets the drawing's colours and sizes for these looks; returns what
    was there before (for _restore_looks)."""
    g = globals()
    saved = {k: g[k] for k in _LOOK_GLOBALS}
    if not looks:
        return saved
    g["LOOKS"] = dict(looks)
    pat = {}
    # flowers: colour
    pur, wht = dict(PURPLE), dict(WHITE)
    for code, pal in _FL_PALS.items():
        s = looks.get(code)
        if s:
            pur = {k: mix(pur[k], pal.get(k, pur[k]), s) for k in pur}
            wht = {k: mix(wht[k], pal.get(k, wht[k]), s) for k in wht}
    s = looks.get("fl_painted")
    if s:
        for p_ in (pur, wht):
            p_["wing"] = mix(p_["wing"], (250, 248, 242, 255), 0.85 * s)
            p_["keel"] = mix(p_["keel"], (252, 250, 246, 255), 0.8 * s)
    s = looks.get("fl_picotee")
    if s:
        pat["picotee"] = mix(pur["wing"], pur["out"], 0.25)
        pat["picotee_w"] = s
        for p_ in (pur, wht):
            p_["std"] = mix(p_["std"], (252, 250, 246, 255), 0.85 * s)
            p_["std_base"] = mix(p_["std_base"], (246, 242, 240, 255), 0.75 * s)
            p_["wing"] = mix(p_["wing"], (250, 248, 244, 255), 0.8 * s)
    s = looks.get("fl_flake")
    if s:
        pat["flake"] = (mix(pur["wing"], pur["out"], 0.2), s)
        for p_ in (pur, wht):
            p_["std"] = mix(p_["std"], (250, 246, 246, 255), 0.6 * s)
            p_["std_base"] = mix(p_["std_base"], (246, 240, 240, 255), 0.5 * s)
    s = looks.get("fl_stripe")
    if s:
        for p_ in (pur, wht):
            p_["vein"] = mix(p_["vein"], mix(pur["wing"], pur["out"], 0.45), s)
        g["VEIN_W"] = 2 if s >= 0.75 else 1
    g["PURPLE"], g["WHITE"] = pur, wht
    g["FLOWER_K"] = (1.0 + 0.45 * looks.get("fl_giant", 0.0)) * (1.0 - 0.3 * looks.get("fl_tiny", 0.0))
    # leaves
    leaf_, hi_ = LEAF, LEAF_HI
    for code, col in _LEAF_COLS.items():
        s = looks.get(code)
        if s:
            leaf_ = mix(leaf_, col, s)
            hi_ = mix(hi_, mix(col, (255, 255, 255, 255), 0.35), s)
    g["LEAF"], g["LEAF_HI"] = leaf_, hi_
    for code in ("lf_stripe", "lf_margin", "lf_spots", "lf_hairs"):
        if looks.get(code):
            pat[code] = looks[code]
    g["LEAF_K"] = ((1.0 + 0.3 * looks.get("lf_big", 0.0)) * (1.0 - 0.25 * looks.get("lf_small", 0.0))
                   * (1.0 + 0.2 * looks.get("ht_giant", 0.0)) * (1.0 - 0.15 * looks.get("ht_bush", 0.0))
                   * (1.0 - 0.3 * looks.get("ht_stunt", 0.0)))
    g["LEAF_WK"] = 1.0 - 0.38 * looks.get("lf_narrow", 0.0)
    # stem and height
    stem_ = STEM
    if looks.get("st_purple"):
        stem_ = mix(stem_, (120, 50, 110, 255), looks["st_purple"])
    if looks.get("lf_albino"):
        stem_ = mix(stem_, (214, 222, 196, 255), looks["lf_albino"])
    g["STEM"] = stem_
    if looks.get("st_ring"):
        pat["st_ring"] = looks["st_ring"]
    g["HEIGHT"] = HEIGHT * ((1.0 + 0.25 * looks.get("ht_giant", 0.0))
                            * (1.0 - 0.4 * looks.get("ht_bush", 0.0))
                            * (1.0 - 0.55 * looks.get("ht_stunt", 0.0)))
    g["STEM_W"] = 1.0 + 0.35 * looks.get("ht_giant", 0.0) - 0.2 * looks.get("ht_stunt", 0.0)
    # pods
    pg, py = POD_GREEN, POD_YELLOW
    for code, col in _POD_COLS.items():
        s = looks.get(code)
        if s:
            pg, py = mix(pg, col, s), mix(py, col, s)
    g["POD_GREEN"], g["POD_YELLOW"] = pg, py
    for code in ("pd_tiger", "pd_speckle"):
        if looks.get(code):
            pat[code] = looks[code]
    g["POD_LK"] = (1.0 + 0.3 * looks.get("pd_long", 0.0)) * (1.0 - 0.3 * looks.get("pd_stubby", 0.0))
    # tendrils
    s = looks.get("td_red")
    if s:
        g["TENDRIL_CURL"] = mix(TENDRIL_CURL, (196, 60, 72, 255), s)
        g["TENDRIL"] = mix(TENDRIL, (150, 60, 66, 255), 0.6 * s)
    # the sown pea
    sc = dict(SEED_COL)
    for code, cols in _PEA_COLS.items():
        s = looks.get(code)
        if s:
            sc = {k: (mix(v[0], cols[0], s), mix(v[1], cols[1], s)) for k, v in sc.items()}
    g["SEED_COL"] = sc
    g["SEED_K"] = (1.0 + 0.4 * looks.get("ps_jumbo", 0.0)) * (1.0 - 0.35 * looks.get("ps_mini", 0.0))
    for code in ("ps_speckle", "ps_twotone"):
        if looks.get(code):
            pat[code] = looks[code]
    g["PATTERN"] = pat
    return saved


def _restore_looks(saved):
    globals().update(saved)

# ---------------------------------------------------------------- timing (days)
GERMINATE = 3          # seed leaves appear
FIRST_NODE = 6         # first true leaf pair
NODE_EVERY = 4.0
NODES_MAX = 5
FLOWER_FROM_NODE = 3   # axial: flowers at this leaf pair and above
BUD_DAY = 30
OPEN_AFTER = 3         # bud -> open flower
FLOWER_DAYS = 4        # open flower lasts
POD_GROW = 8           # pod grows to full size
POD_DRY_DAYS = 22      # then dries / ripens
WITHER_DAYS = 5.0      # the dry flower stays on the young pod this long
SENESCE = 70           # leaves start yellowing


class PeaPlant:
    def __init__(self, tall=True, terminal=False, purple=True,
                 pod_yellow=False, constricted=False, seed=1):
        self.tall, self.terminal, self.purple = tall, terminal, purple
        self.pod_yellow, self.constricted = pod_yellow, constricted
        self.seed_color = "green"
        self.rseed = seed
        r = random.Random(seed)
        self.zig = [r.uniform(-1, 1) for _ in range(NODES_MAX + 2)]
        self.leaf_var = [r.uniform(0.9, 1.1) for _ in range(NODES_MAX + 2)]
        self.tilt = [r.uniform(-0.12, 0.12) for _ in range(NODES_MAX + 2)]
        self.flower_delay = [r.uniform(0, 2.0) for _ in range(NODES_MAX + 6)]
        # The first flower keeps to the game's calendar exactly, so a plant
        # in the "Budding" stage always shows a bud and a "Flowering" plant
        # always has an open flower; only the later ones vary.
        self.flower_delay[0] = 0.0
        self.lean = r.uniform(-0.05, 0.05)
        # Individual variation, fixed for the plant's life: every plant is
        # a little different in height, leaf size, colour and posture.
        self.h_var = r.uniform(0.84, 1.03)            # overall height
        self.inter_var = [r.uniform(0.85, 1.15) for _ in range(NODES_MAX + 2)]
        self.size_var = r.uniform(0.9, 1.1)            # leaf size
        self.spread_var = r.uniform(-0.16, 0.16)       # leaves held more upright / open
        self.green_var = r.uniform(-1, 1)              # a touch lighter/yellower or bluer/darker
        self.side_reach = r.uniform(0.85, 1.12)        # length of the side leaves
        # Dwarfs are drawn with fewer leaf pairs and pods so the short
        # plant doesn't look squeezed (a tile picture, not a botany plate).
        self.max_nodes = NODES_MAX if tall else 3
        self.node_every = NODE_EVERY if tall else NODE_EVERY * 1.8

    def node_count(self, age):
        if age < FIRST_NODE:
            return 0
        n = 1 + int((age - FIRST_NODE) / self.node_every)
        if self.terminal:
            n = min(n, self.max_nodes - 1)   # stem stops at the flower cluster
        return min(n, self.max_nodes)

    def internode(self):
        # Same leaf pairs, only the stem pieces differ: dwarfs ~1/3 as long.
        return ((S * 0.122) if self.tall else (S * 0.083)) * HEIGHT     # dwarfs +17%

    def flowers(self, age):
        """[(node, slot, start_day)]."""
        out = []
        if self.terminal:
            top = self.node_count(age)
            if top < self.max_nodes - 1:
                return out
            for k in range(3 if self.tall else 2):
                out.append((top, k, BUD_DAY + self.flower_delay[k] * 0.6))
        else:
            first = FLOWER_FROM_NODE if self.tall else 2
            for i, node in enumerate(range(first, self.max_nodes + 1)):
                start = BUD_DAY + i * 3.0 + self.flower_delay[i]
                out.append((node, 0, start))
                if i % 2 == 0 and self.tall:
                    out.append((node, 1, start + 1.2))   # a second flower on the same stalk
        return out


# ---------------------------------------------------------------- helpers
def _rot(px, py, ang):
    c, s = math.cos(ang), math.sin(ang)
    return px * c - py * s, px * s + py * c


_LEAF_PROFILE = {}


def _leaf_profile(steps):
    """Unit leaf outline (t along the leaf, half-width factor), computed once."""
    prof = _LEAF_PROFILE.get(steps)
    if prof is None:
        right = []
        for i in range(steps + 1):
            t = i / steps
            right.append((t, (math.sin(math.pi * t) ** 0.75) * 0.5 * (1.0 - 0.15 * t)))
        prof = right + [(t, -w) for t, w in reversed(right)]
        _LEAF_PROFILE[steps] = prof
    return prof


def leaf_shape(cx, cy, ang, length, width, steps=16):
    """Oval, slightly pointed leaflet from (cx, cy) along angle `ang`."""
    c, s = math.cos(ang), math.sin(ang)
    out = []
    for t, w in _leaf_profile(steps):
        x, y = t * length, w * width
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


def poly(d, pts, fill, out=OUT, w=OW):
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=out, width=w, joint="curve")


# Gentle wiggle: every leaf gets its own small, smooth angle offset that
# depends on the animation phase (0..1). In the game a few phases per plant
# and day would be drawn once and cycled — not redrawn every frame.
WIGGLE_AMP = 0.05          # radians (~3 degrees)
WIGGLE_FRAMES = 16         # positions per cycle
_wig = {"phase": 0.0, "k": 0}


def wiggle():
    """Each leaf rests, then makes a tiny, quick shift to a new position and
    rests again — a few such moves per cycle, each leaf on its own schedule
    (no continuous bouncing)."""
    _wig["k"] += 1
    k = _wig["k"]
    rng = random.Random(k * 7919 + 13)
    moves = sorted(rng.sample(range(WIGGLE_FRAMES), 3))
    targets = [rng.uniform(-1, 1) for _ in moves]
    f = (_wig["phase"] % 1.0) * WIGGLE_FRAMES
    cur, prev = targets[-1], targets[-2]
    when = moves[-1] - WIGGLE_FRAMES
    for m, tgt, i in zip(moves, targets, range(len(moves))):
        if f >= m:
            cur, prev, when = tgt, targets[i - 1], m
    t = min(1.0, max(0.0, f - when))            # the move itself takes one frame
    return WIGGLE_AMP * (prev + (cur - prev) * t)


_layers = {"back": None}

# Sickness (0 = healthy .. 1 = nearly dead): some leaves dry up (brown,
# curled) and others get black spots with a yellow rim, like a leaf-spot
# fungus. Which leaf is hit is fixed per plant, so the damage doesn't jump
# around between redraws; lower (older) leaves go first.
_sick = {"level": 0.0, "seed": 0, "i": 0}
DRY = (156, 120, 62, 255)
DRY_DARK = (104, 74, 36, 255)
SPOT = (24, 20, 14, 255)
SPOT_RIM = (196, 176, 70, 255)


def _leaf_damage():
    """('dry' | 'spots' | None, rng) for the next leaf drawn."""
    i = _sick["i"]
    _sick["i"] = i + 1
    s = _sick["level"]
    if s <= 0:
        return None, None
    r = random.Random(_sick["seed"] * 7919 + i * 104729)
    u, v = r.random(), r.random()
    low = 1.35 - 0.7 * min(1.0, i / 14.0)            # older leaves first
    if u < s * 0.55 * low:
        return "dry", r
    if v < min(0.75, s * 0.85):
        return "spots", r
    return None, r


def leaf(d, x, y, ang, length, width, col, back=False):
    """`back=True`: the leaf sits on the far side of the stem — it goes on a
    layer that is drawn behind everything and a little transparent, which
    gives the flat picture a sense of depth (like points further away in a
    3-D plot)."""
    if back and _layers["back"] is not None:
        d = _layers["back"]
    if LEAF_K != 1.0 or LEAF_WK != 1.0:
        length *= LEAF_K
        width *= LEAF_K * LEAF_WK
    ang += wiggle()
    dmg, rng = _leaf_damage()
    if DEAD:
        # shrivelled to a narrow brown strip, hanging down along the stem
        r_ = rng or random.Random(int(x) * 31 + int(y))
        col = mix(r_.choice(DEAD_LEAF), DRY_DARK, r_.random() * 0.25)
        width *= r_.uniform(0.30, 0.42)
        length *= r_.uniform(0.70, 0.82)
        tgt = (math.pi / 2 + 0.22) - 2 * math.pi if math.cos(ang) < 0 else math.pi / 2 - 0.22
        ang += (tgt - ang) * r_.uniform(0.55, 0.72)
        shape = leaf_shape(x, y, ang, length, width)
        poly(d, shape, col)
        x1, y1 = x + math.cos(ang) * length * 0.15, y + math.sin(ang) * length * 0.15
        x2, y2 = x + math.cos(ang) * length * 0.8, y + math.sin(ang) * length * 0.8
        d.line((x1, y1, x2, y2), fill=mix(col, (60, 40, 20, 255), 0.45), width=max(1, SS - 1))
        return
    if dmg == "dry":
        # dried leaf: brown, a bit shrivelled and curled
        col = mix(DRY, DRY_DARK, rng.random() * 0.5)
        width *= 0.72
        length *= 0.92
        ang += rng.uniform(-0.25, 0.25)
    shape = leaf_shape(x, y, ang, length, width)
    if not PAINTERLY:
        poly(d, shape, col)
    else:
        # Painted look: base colour, a soft lighter half facing the light
        # (upper left), a touch of shade on the other side, then the outline.
        d.polygon(shape, fill=mix(col, (22, 70, 30, 255), PAINT_SHADE))      # deep green shade
        lit = 1 if math.sin(ang) < 0 else -1          # side of the leaf facing up
        hl = []
        c_, s_ = math.cos(ang), math.sin(ang)
        L2, W2, lim = length * 0.92, width * 0.72, -width * 0.05
        for t, w in _leaf_profile(16):
            py_ = w * W2
            if py_ * lit >= lim:
                a_, b_ = t * L2 + length * 0.03, py_ * 0.9 + lit * width * 0.06
                hl.append((x + a_ * c_ - b_ * s_, y + a_ * s_ + b_ * c_))
        if len(hl) > 2:
            d.polygon(hl, fill=mix(col, (176, 232, 128, 255), PAINT_LIGHT))  # fresh light green
        d.line(shape + [shape[0]], fill=OUT, width=OW, joint="curve")
    if PATTERN and dmg != "dry":
        _leaf_pattern(d, x, y, ang, length, width, col, shape)
    # light midrib for a bit of depth, like the hand-drawn icons
    x1, y1 = x + math.cos(ang) * length * 0.2, y + math.sin(ang) * length * 0.2
    x2, y2 = x + math.cos(ang) * length * 0.75, y + math.sin(ang) * length * 0.75
    d.line((x1, y1, x2, y2), fill=mix(col, (255, 255, 255, 255), 0.25), width=SS)
    # a few fine side veins, curving out toward the tip (painted style)
    if PAINTERLY and dmg != "dry" and length > 6 * SS:
        vc = mix(col, (255, 255, 255, 255), 0.14)
        for t in (0.34, 0.52, 0.68):
            for side in (-1, 1):
                bx_, by_ = _rot(length * t, 0.0, ang)
                ex_, ey_ = _rot(length * (t + 0.16), side * width * 0.26, ang)
                d.line((x + bx_, y + by_, x + ex_, y + ey_), fill=vc, width=max(1, SS // 2))
    if dmg == "spots":
        for _ in range(1 + int(_sick["level"] * 1.6 + rng.random() * 0.8)):
            t, o = rng.uniform(0.3, 0.8), rng.uniform(-0.28, 0.28)
            px_, py_ = _rot(length * t, width * o, ang)
            sx, sy = x + px_, y + py_
            rr = SS * rng.uniform(0.75, 1.15)
            rim = rr + SS * 0.45
            d.ellipse((sx - rim, sy - rim, sx + rim, sy + rim), fill=mix(col, SPOT_RIM, 0.4))
            d.ellipse((sx - rr, sy - rr, sx + rr, sy + rr), fill=SPOT)


def _leaf_pattern(d, x, y, ang, length, width, col, shape):
    """Curiosity looks on a leaf: a pale stripe down the middle, a pale rim,
    pale spots, fine hairs along the edge."""
    s = PATTERN.get("lf_margin")
    if s:
        d.line(shape + [shape[0]], fill=mix(col, PALE_PATCH, 0.75 * s),
               width=max(2, int(width * 0.2)), joint="curve")
        d.line(shape + [shape[0]], fill=OUT, width=OW, joint="curve")
    s = PATTERN.get("lf_stripe")
    if s:
        band = leaf_shape(x + math.cos(ang) * length * 0.06, y + math.sin(ang) * length * 0.06,
                          ang, length * 0.84, width * 0.30)
        d.polygon(band, fill=mix(col, PALE_PATCH, 0.9 * s))
    s = PATTERN.get("lf_spots")
    if s:
        rng = random.Random(int(x) * 131 + int(y) * 7)
        for _ in range(3):
            t, o = rng.uniform(0.3, 0.78), rng.uniform(-0.26, 0.26)
            px_, py_ = _rot(length * t, width * o, ang)
            rr = SS * rng.uniform(0.8, 1.2) * max(0.6, width / (7.0 * SS))
            d.ellipse((x + px_ - rr, y + py_ - rr, x + px_ + rr, y + py_ + rr),
                      fill=mix(col, PALE_PATCH, 0.85 * s))
    s = PATTERN.get("lf_hairs")
    if s:
        hc = (250, 252, 246, 255)
        for i_ in range(1, len(shape)):
            px_, py_ = shape[i_]
            qx, qy = shape[i_ - 1]
            nx_, ny_ = -(py_ - qy), (px_ - qx)
            ln_ = math.hypot(nx_, ny_) or 1.0
            hl_ = SS * 1.8 * s
            d.line((px_, py_, px_ + nx_ / ln_ * hl_, py_ + ny_ / ln_ * hl_), fill=hc,
                   width=max(1, SS // 3))


STAKE_FROM = 7.0              # model day: early leafy stage (see STAGE_AGE[3])
STAKE = (128, 88, 48, 255)
STAKE_LIGHT = (182, 138, 84, 255)
STRING = (222, 206, 164, 255)


def _draw_stake(d, plant, cx, ground, nodes, old=0.0):
    """A slim wooden stake (dwarfs: a short twig) beside the stem."""
    r = random.Random(int(getattr(plant, "rseed", 0) or 0) * 17 + 3)
    side = r.choice((-1, 1))
    x0 = cx + side * r.uniform(4.5, 5.5) * SS
    top_h = (S * 0.80) if plant.tall else (S * 0.40)
    lean = side * r.uniform(0.0, 1.2) * SS
    x1 = x0 + lean
    y0 = ground + 1.5 * SS
    y1 = ground - top_h
    w = 2.3 * SS
    col = mix(STAKE, (120, 110, 90, 255), old * 0.3)
    # the stick, with a light edge and a cut, slightly pointed top
    d.polygon([(x0 - w / 2, y0), (x0 + w / 2, y0), (x1 + w / 2, y1 + w), (x1, y1),
               (x1 - w / 2, y1 + w)], fill=col, outline=OUT)
    d.line([(x0 - w * 0.15, y0 - SS), (x1 - w * 0.15, y1 + 2 * w)],
           fill=mix(col, STAKE_LIGHT, 0.7), width=max(1, int(SS * 0.5)))
    # string ties to the stem at a few leaf pairs below the stake's top
    for k in (2, 4, 6):
        if k < len(nodes):
            nx, ny = nodes[k]
            if ny < y1 + 2 * SS:
                continue
            t = (y0 - ny) / max(1.0, (y0 - y1))
            sx = x0 + (x1 - x0) * t
            d.line([(sx, ny), (nx, ny + 0.6 * SS)], fill=STRING, width=max(1, int(SS * 0.6)))
            d.ellipse((sx - 0.9 * SS, ny - 0.7 * SS, sx + 0.9 * SS, ny + 0.7 * SS), fill=STRING)


def stake_layer(traits, seed, args, size=TILE):
    """Just the support stake of this plant picture (weathered, no plant,
    no string ties), placed and scaled exactly as in the living picture —
    for a dead plant whose remains lie on the ground while the stake still
    stands. None if the picture has no stake (too young)."""
    _layers["stake_layer"] = Image.new("RGBA", (TILE * max(TILE_SS, min(8, int(math.ceil(
        int(size or TILE) * 3.0 / TILE)))), int(TILE * max(TILE_SS, min(8, int(math.ceil(
            int(size or TILE) * 3.0 / TILE)))) * 1.5)), (0, 0, 0, 0))
    _layers.pop("stake_out", None)
    try:
        plant_image(traits, seed, args["age"], pods_visible=args.get("pods_visible"),
                    painterly=args.get("painterly", False), sickness=args.get("sickness", 0.0),
                    flowers_max=args.get("flowers_max"), size=size, marks=args.get("marks"),
                    late=args.get("late"), staked=True)
    finally:
        _layers.pop("stake_layer", None)
    out = _layers.pop("stake_out", None)
    if out is not None and not out.getbbox():
        return None
    return out


def smooth(t):
    return t * t * (3 - 2 * t)


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def thick_line(d, pts, col, w):
    d.line(pts, fill=OUT, width=w + 2 * (OW - 1), joint="curve")
    d.line(pts, fill=col, width=w, joint="curve")


# ---------------------------------------------------------------- renderer
def render(plant, age, phase=0.0, pods_visible=None, sickness=0.0, flowers_max=None,
           marks=None, late=None):
    _wig["phase"], _wig["k"] = phase, 0
    _sick["level"] = max(0.0, min(1.0, float(sickness or 0)))
    _sick["seed"], _sick["i"] = int(getattr(plant, "rseed", 0) or 0), 0
    img = Image.new("RGBA", (S, HS), (0, 0, 0, 0))     # extra headroom, see _fit
    d = ImageDraw.Draw(img)
    back_img = Image.new("RGBA", (S, HS), (0, 0, 0, 0))
    _layers["back"] = ImageDraw.Draw(back_img)
    _layers["img"] = back_img
    ground = HS - 6 * SS
    cx = S // 2
    _layers["crumbs"] = (plant, cx, ground, age)  # drawn in _finish, in front of the stem foot
    _layers.pop("cap_mask", None)
    _layers["parts_out"] = None
    if CAPTURE:
        for k_ in ("fl", "pod"):
            im_ = Image.new("RGBA", (S, HS), (0, 0, 0, 0))
            _layers["cap_%s_img" % k_] = im_
            _layers["cap_" + k_] = ImageDraw.Draw(im_)

    old = max(0.0, min(1.0, (age - SENESCE) / 18.0))
    gv = plant.green_var
    base_leaf = mix(LEAF, (110, 170, 70, 255) if gv > 0 else (60, 128, 84, 255), abs(gv) * 0.45)
    leaf_col = mix(base_leaf, LEAF_OLD, old)
    stem_col = mix(STEM, LEAF_OLD, old * 0.7)
    if DEAD:
        _sick["level"] = 1.0                 # (gives every leaf its own fixed dice)
        stem_col = DEAD_STEM

    # The seed it grew from, in its seed colour (yellow or green),
    # lies at the foot of the plant until the shoot is up.
    if age < GERMINATE + 3:
        _draw_seed(d, plant, cx + (0 if age < GERMINATE else 3 * SS), ground,
                   1.0 if age < GERMINATE else max(0.0, 1 - (age - GERMINATE) / 3.0))
    if age < GERMINATE:
        return _finish(img)
    n = plant.node_count(age)
    # Seedling: short stalk with two seed leaves. They grow smoothly and
    # stay at the base all season (no jump when the first pairs appear).
    gs = max(0.0, min(1.0, (age - GERMINATE + 1) / (FIRST_NODE + 3 - GERMINATE)))
    hyp = (4 + 5 * gs) * SS * HEIGHT
    seed_old = max(old, max(0.0, min(1.0, (age - 45) / 30.0)) * 0.6)

    # The shoot comes up as a closed, folded bud and then opens its first
    # leaf pair (like in the seed-to-pod video).
    seed_open = smooth(min(1.0, max(0.0, (age - GERMINATE - 1.5) / 3.0)))

    def seed_leaves(bx, by):
        col = mix(LEAF, LEAF_OLD, seed_old)
        for s2 in (-1, 1):
            leaf(d, bx, by, -math.pi / 2 + s2 * (0.12 + (0.73 + 0.35 * gs) * seed_open),
                 (7 + 6 * gs) * SS, (5 + 3.5 * gs) * SS, col, back=(s2 > 0 and seed_open > 0.5))

    if n == 0:
        top = ground - hyp
        thick_line(d, [(cx, ground), (cx, top)], stem_col, 3 * SS)
        seed_leaves(cx, top)
        return _finish(img)

    grow = min(1.0, (age - FIRST_NODE - (n - 1) * plant.node_every) / plant.node_every)
    inter = plant.internode()

    # Node positions (gently zig-zagging stem)
    nodes = [(cx, ground)]
    x, y = cx, ground - hyp
    nodes.append((x, y))
    for i in range(1, n + 1):
        seg = inter * plant.h_var * plant.inter_var[i] * (0.35 + 0.65 * grow if i == n else 1.0)
        x += plant.zig[i] * 2.5 * SS + plant.lean * seg
        y -= seg
        nodes.append((x, y))

    if DEAD:
        # sagged: a little lower, and the upper part bowed over to one side
        bow = 1 if (int(getattr(plant, "rseed", 0) or 0) % 2) else -1
        h0 = max(1.0, ground - nodes[-1][1])
        nn = []
        for nx_, ny_ in nodes:
            f_ = max(0.0, (ground - ny_) / h0)
            nn.append((nx_ + bow * (f_ ** 2.2) * min(9 * SS, 0.1 * h0), ground - (ground - ny_) * 0.86))
        nodes = nn

    # Never grow out of the picture: leave room above the top for the
    # growing tip / flowers and squeeze the stem pieces if needed.
    room = 16 * SS
    y_base = nodes[1][1]
    if nodes[-1][1] < room and y_base > room:
        k = (y_base - room) / max(1.0, (y_base - nodes[-1][1]))
        nodes = nodes[:2] + [(nx_, y_base - (y_base - ny_) * k) for nx_, ny_ in nodes[2:]]

    # swaying (frames 1..4): the stem bends, more towards the top; young
    # plants and plants tied to a stake move less
    lean = 0.0 if DEAD else SWAY[TENDRIL_FRAME % len(SWAY)]
    if lean:
        h0 = max(1.0, ground - nodes[-1][1])
        amp = lean * SWAY_PX * SS * min(1.0, h0 / (34.0 * SS))
        if STAKED and age >= STAKE_FROM:
            amp *= 0.55
        sway_dx = [amp * max(0.0, (ground - ny_) / h0) ** 1.6 for _, ny_ in nodes]
        nodes = [(nx_ + dx_, ny_) for (nx_, ny_), dx_ in zip(nodes, sway_dx)]
    else:
        sway_dx = [0.0] * len(nodes)
    h_all = max(1.0, ground - nodes[-1][1])

    # Support stake from the leafy stage on, as Mendel kept his peas
    # upright "mit Stäben, Baumzweigen und gespannten Schnüren" — behind
    # the plant, with a couple of string ties to the stem.
    if STAKED and age >= STAKE_FROM:
        _draw_stake(d, plant, cx, ground, nodes, old)
        sl = _layers.get("stake_layer")
        if sl is not None:
            _draw_stake(ImageDraw.Draw(sl), plant, cx, ground, [], max(old, 0.7))

    # Stem (thicker at the base), round: a light stripe on its sunlit side
    thick_line(d, nodes, stem_col, int((2.2 if DEAD else 3) * SS * STEM_W))
    if PAINTERLY and not DEAD:
        d.line([(x_ - 0.7 * SS, y_) for x_, y_ in nodes], fill=mix(stem_col, LEAF_HI, 0.45),
               width=max(1, int(0.8 * SS)), joint="curve")

    seed_leaves(*nodes[1])

    # Leaf pairs — older (lower) pairs are bigger and droop outward
    for i in range(1, n + 1):
        nx, ny = nodes[i + 1]
        node_age = age - (FIRST_NODE + (i - 1) * plant.node_every)
        g = max(0.55, min(1.0, node_age / 7.0)) * plant.leaf_var[i]
        size = 1.0 - 0.07 * (i - 1)                       # smaller towards the top
        if not plant.tall:
            size *= 0.85                                  # dwarf: a little smaller, less crowded
        droop = min(1.0, max(0.0, node_age / 30.0))       # spread out with age
        unfold = smooth(min(1.0, node_age / 3.0))         # opens from a folded bud
        spread = (0.95 + plant.spread_var + 0.45 * droop) * (0.15 + 0.85 * unfold)
        if not plant.tall:
            spread += 0.25                                # dwarfs grow bushier
        sway_rot = lean * 0.07 * (ground - ny) / h_all          # leaves follow the nod
        for s in (-1, 1):
            ang = -math.pi / 2 + s * spread + plant.tilt[i] + sway_rot
            leaf(d, nx, ny, ang, 11 * SS * g * size * plant.size_var, 7 * SS * g * size * plant.size_var,
                 leaf_col if s < 0 else mix(leaf_col, OUT, 0.08),
                 back=(unfold > 0.5 and (s > 0) == (i % 2 == 1)))    # alternating sides behind
        # Compound leaf (like the time-lapse): from the 2nd pair on, a thin
        # stalk reaches outward with one pair of small leaflets and ends in
        # a branched tendril with curly tips. Thin lines — light, not dense.
        if (i >= 1 and node_age > 2.5 and not (plant.terminal and i == n)
                and (plant.tall or i % 2 == 0)):      # dwarfs: side leaves only now and then
            side = 1 if i % 2 else -1
            reach = min(1.0, (node_age - 2.5) / 6.0) * size
            pang = -math.pi / 2 + side * (0.8 + 0.25 * droop) + wiggle() * 0.6 + sway_rot * 1.4
            L = 24 * SS * reach * plant.side_reach
            if DEAD:                           # limp: shorter, hanging down
                L *= 0.55
                pang += ((math.pi / 2 - 0.35) - pang if side > 0 else
                         (math.pi / 2 + 0.35 - 2 * math.pi) - pang) * 0.55
            thin = DEAD_THIN if DEAD else TENDRIL
            mx, my = nx + math.cos(pang) * L * 0.5, ny + math.sin(pang) * L * 0.5
            ex, ey = nx + math.cos(pang) * L, ny + math.sin(pang) * L
            d.line((nx, ny, ex, ey), fill=thin, width=SS)
            for s2 in (-1, 1):
                leaf(d, mx, my, pang + s2 * 0.85, 12 * SS * reach, 7 * SS * reach,
                     mix(leaf_col, LEAF_HI, 0.15), back=(s2 > 0))
            # tendril: three thin branches with curled ends
            for b in (-0.5, 0.05):
                # tendrils search on their own: while the plant sways each
                # tip curls a little tighter or opens (its own way, fixed
                # per plant, growing with the sway — so the steps are smooth)
                o = 0.0
                if lean:
                    tr_ = random.Random(int(getattr(plant, "rseed", 0) or 0) * 131 + i * 17
                                        + int(b * 100) + (7919 if lean > 0 else 3301))
                    o = (tr_.uniform(-1.0, 1.0) * 0.85 + 0.35 * lean) * abs(lean) * TENDRIL_AMP
                ba = pang + b + o * 0.35
                bl = 9 * SS * reach * (0.5 if DEAD else 1.0)
                bx, by = ex + math.cos(ba) * bl, ey + math.sin(ba) * bl
                pts = [(ex, ey), (bx, by)]
                for k in range(4):                     # a single loose curl at the tip
                    a = ba + side * (k + 1) * (0.9 + o * 0.45)
                    rr = 2.2 * SS * reach
                    pts.append((pts[-1][0] + math.cos(a) * rr, pts[-1][1] + math.sin(a) * rr))
                d.line(pts, fill=(thin if DEAD else TENDRIL_CURL), width=max(1, SS - 2),
                       joint="curve")

    # (Curiosity: the red ring where each leaf sits, on top of the leaf bases)
    if PATTERN.get("st_ring") and not DEAD:
        rc = mix(stem_col, (204, 30, 52, 255), PATTERN["st_ring"])
        for nx_, ny_ in nodes[2:]:
            r_ = 2.2 * SS * STEM_W
            d.ellipse((nx_ - r_, ny_ - r_ * 0.75, nx_ + r_, ny_ + r_ * 0.75), fill=rc, outline=OUT)

    # Growing tip: a folded bud of young leaves, as in the video
    if not (plant.terminal and n >= plant.max_nodes - 1) and n < plant.max_nodes:
        tx, ty = nodes[-1]
        k = 0.6 + 0.4 * grow
        for s2 in (-1, 1):
            leaf(d, tx, ty, -math.pi / 2 + s2 * 0.16 + plant.tilt[n] * 0.5 + lean * 0.2, 9 * SS * k,
                 6 * SS * k, mix(leaf_col, LEAF_HI, 0.1 if s2 < 0 else 0.0))

    # Flowers / pods — same size on tall and dwarf plants. Only as many
    # pods are drawn as the plant really still carries (harvested pods
    # disappear; flowers that set no pod simply drop).
    pod_no = 0
    # in opening order, so drawn flower j matches the game's flower order
    fl = sorted(plant.flowers(age), key=lambda f_: f_[2])
    if flowers_max is not None:
        fl = fl[:max(0, int(flowers_max))]       # fewer flowers on plants that make fewer pods
    for j, (node, slot, start) in enumerate(fl):
        if node > n or age < start:
            continue
        mk = (marks[j] if marks is not None and j < len(marks) else None) or {}
        if age - start >= OPEN_AFTER + FLOWER_DAYS:
            if mk.get("gone"):                   # dropped (no pod) or already harvested
                continue
            pod_no += 1
            if pods_visible is not None and pod_no > pods_visible:
                continue
        nx, ny = nodes[node + 1]
        if plant.terminal:
            ang = -math.pi / 2 + (slot - 1) * 0.55
            ln = 9 * SS
        else:
            side = -1 if node % 2 else 1
            ang = -math.pi / 2 + side * (0.6 + 0.45 * slot)
            ln = (9 + 3 * slot) * SS
        fx, fy = nx + math.cos(ang) * ln, ny + math.sin(ang) * ln
        if DEAD:                                     # stalks hang down too
            ang += ((math.pi / 2 - 0.5) - ang if math.cos(ang) >= 0 else
                    (math.pi / 2 + 0.5 - 2 * math.pi) - ang) * 0.45
            ln *= 0.8
            fx, fy = nx + math.cos(ang) * ln, ny + math.sin(ang) * ln
        d.line((nx, ny, fx, fy), fill=POD_DRY_OUT if DEAD else OUT, width=SS + 1)  # flower stalk
        _flower_or_pod(d, plant, fx, fy, age - start, ang, rest_x=fx - sway_dx[node + 1])

    # Re-flowering: new buds where ripe pods were — on the upper nodes,
    # on the other side of the stem (at most 4 drawn).
    for j, item in enumerate((late or [])[:4]):
        tm, sid = (item if isinstance(item, (tuple, list)) else (item, j))
        rl = random.Random(int(getattr(plant, "rseed", 0) or 0) * 1009 + int(sid) * 31)
        if plant.terminal:
            node = n                                   # in the cluster at the top
            ang = -math.pi / 2 + rl.uniform(-0.9, 0.9)
            ln = 9 * SS * rl.uniform(0.8, 1.15)
        else:                                          # in a leaf axil somewhere up the stem
            node = rl.randint(max(1, n // 3), max(1, n))
            side = rl.choice((-1, 1))
            ang = -math.pi / 2 + side * rl.uniform(0.6, 1.25)
            ln = rl.uniform(8, 12) * SS
        if node + 1 >= len(nodes):
            continue
        nx, ny = nodes[node + 1]
        fx, fy = nx + math.cos(ang) * ln, ny + math.sin(ang) * ln
        d.line((nx, ny, fx, fy), fill=OUT, width=SS + 1)
        _flower_or_pod(d, plant, fx, fy, float(tm), ang, rest_x=fx - sway_dx[node + 1])

    if CAPTURE:
        # the flowers and pods back onto the picture (on top, as drawn last),
        # and their outlines as masks: R = buds/flowers, G = pods
        fl_im, pod_im = _layers.pop("cap_fl_img"), _layers.pop("cap_pod_img")
        img = Image.alpha_composite(img, fl_im)
        img = Image.alpha_composite(img, pod_im)
        z = Image.new("L", img.size, 0)
        _layers["cap_mask"] = Image.merge("RGBA", (fl_im.getchannel("A"),
                                                   pod_im.getchannel("A"), z,
                                                   Image.new("L", img.size, 255)))
    return _finish(img)


CALYX = (92, 150, 62, 255)
PURPLE.update({"vein": (110, 50, 130, 255), "keel": (222, 214, 228, 255)})
WHITE.update({"vein": (206, 212, 192, 255), "keel": (222, 236, 206, 255)})


def _draw_seed(d, plant, x, y, fade=1.0):
    """A pea at the shoot's foot, in the plant's seed colour."""
    if fade <= 0:
        return
    fill, out = SEED_COL.get(plant.seed_color, SEED_COL["green"])
    fill = fill[:3] + (int(255 * fade),)
    out = out[:3] + (int(255 * fade),)
    r = 3.4 * SS * SEED_K
    d.ellipse((x - r, y - r * 1.4, x + r, y + r * 0.6), fill=fill, outline=out, width=OW)
    if PATTERN.get("ps_twotone"):
        # one half in the other seed colour (yellow / green), and the
        # outline drawn again over it (the half covered it: a half moon)
        other = SEED_COL["green" if plant.seed_color == "yellow" else "yellow"][0]
        d.chord((x - r, y - r * 1.4, x + r, y + r * 0.6), 90, 270,
                fill=mix(fill, other[:3] + (int(255 * fade),), 0.85 * PATTERN["ps_twotone"]))
        d.ellipse((x - r, y - r * 1.4, x + r, y + r * 0.6), outline=out, width=OW)
    if PATTERN.get("ps_speckle"):
        rng = random.Random(int(x) + 17)
        for _ in range(6):
            sx, sy = x + rng.uniform(-0.7, 0.7) * r, y + rng.uniform(-1.1, 0.4) * r
            rr = max(1.0, 0.35 * SS)
            d.ellipse((sx - rr, sy - rr, sx + rr, sy + rr), fill=out)
    hl = tuple(min(255, c + 45) for c in fill[:3]) + (int(255 * fade),)
    d.ellipse((x - r * 0.55, y - r * 1.1, x - r * 0.1, y - r * 0.65), fill=hl)


def _local(fx, fy, ang):
    """Point mapper for a flower/pod: x along `ang`, y to its left."""
    c, s_ = math.cos(ang), math.sin(ang)
    return lambda x, y: (fx + x * c - y * s_, fy + x * s_ + y * c)


def _calyx(d, P, k=1.0, col=CALYX):
    """Green calyx where the flower / pod sits on its stalk: a short cup
    with five slender pointed sepals."""
    cup = [P(-0.6 * k * SS, -1.5 * k * SS), P(2.2 * k * SS, -2.1 * k * SS),
           P(2.6 * k * SS, 0), P(2.2 * k * SS, 2.1 * k * SS), P(-0.6 * k * SS, 1.5 * k * SS)]
    poly(d, cup, col)
    for off in (-2.0, -1.0, 0.0, 1.0, 2.0):           # the sepal tips
        base_y = off * 0.95 * k * SS
        tip = P((4.6 - 0.35 * abs(off)) * k * SS, off * 1.45 * k * SS)
        d.polygon([P(1.6 * k * SS, base_y - 0.55 * k * SS), tip,
                   P(1.6 * k * SS, base_y + 0.55 * k * SS)], fill=col)
        d.line([P(1.6 * k * SS, base_y - 0.55 * k * SS), tip,
                P(1.6 * k * SS, base_y + 0.55 * k * SS)], fill=OUT, width=1)


def _oval(P, cx, cy, rx, ry, rot=0.0, n=20):
    """Points of a (rotated) oval in a flower's local coordinates."""
    c, s_ = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = math.cos(t) * rx, math.sin(t) * ry
        pts.append(P(cx + x * c - y * s_, cy + x * s_ + y * c))
    return pts


def _draw_flower(d, plant, fx, fy, ang, k, wilt, rest_x=None):
    """Pea flower seen from the side, as in the garden: the large rounded
    standard petal (banner) stands up behind with fine dark veins and a
    deeper-coloured base, two rounded wing petals point forward over the
    pale boat-shaped keel, all held in a green calyx. `ang` = direction
    the flower faces."""
    pal = PURPLE if plant.purple else WHITE
    brown = (176, 156, 120, 255)
    # every flower a little different: size, how it is turned, how far the
    # banner is open — and now and then one seen from the front
    # (seeded by where the flower sits at rest, so a swaying plant keeps it)
    rx = fx if rest_x is None else rest_x + 1e-6
    rng = random.Random(int(rx) * 7919 + int(fy) * 104729 + int(getattr(plant, "rseed", 0) or 0))
    k *= rng.uniform(0.88, 1.10) * FLOWER_K
    ang += rng.uniform(-0.35, 0.35)
    open_ = rng.uniform(0.85, 1.15)
    wing_turn = rng.uniform(-0.25, 0.25)
    if rng.random() < 0.22 and wilt < 0.35:
        _draw_flower_front(d, plant, fx, fy, k, wilt, rng)
        return
    # fading: the flower nods down on its stalk and the banner closes
    # over the wings (it then sits on the young pod as a dry cap)
    if wilt > 0:
        hang = math.pi / 2 if math.cos(ang) >= 0 else math.pi / 2 - 2 * math.pi
        ang += (hang - ang) * 0.6 * wilt
    std = mix(pal["std"], brown, wilt * 0.6)
    std_base = mix(pal["std_base"], brown, wilt * 0.6)
    wing = mix(pal["wing"], brown, wilt * 0.6)
    wing2 = mix(wing, OUT, 0.18)
    keel = mix(pal["keel"], brown, wilt * 0.6)
    up = -1 if math.cos(ang) >= 0 else 1          # which side is "up" in local coords
    P = _local(fx, fy, ang)
    shrink = 1 - 0.25 * wilt
    u = k * SS
    # standard: a broad fan with a little notch at the top, leaning back
    sp = []
    for a in range(0, 361, 10):
        t = math.radians(a)
        r = (6.6 + 0.8 * math.cos(2 * t)) * u * shrink * open_
        notch = 0.8 if abs(math.sin(t) * up + 1) < 0.2 else 1.0
        fold = 1.0 - 0.45 * wilt                       # the banner closes as it fades
        sp.append(P(3.2 * u + math.cos(t) * r * 0.78 * (1 + 0.2 * wilt),
                    up * 5.4 * u * fold + math.sin(t) * r * notch * fold))
    poly(d, sp, std, out=pal["out"])
    if PATTERN.get("picotee"):
        d.line(sp + [sp[0]], fill=PATTERN["picotee"], width=max(2, int(OW * 1.8)), joint="curve")
    # deeper colour towards its base, and the fine radiating veins
    d.polygon(_oval(P, 3.2 * u, up * 2.2 * u, 3.0 * u * shrink, 2.2 * u * shrink), fill=std_base)
    for vx in (-3.4, -1.7, 0.0, 1.7, 3.4):
        d.line([P(3.2 * u, up * 1.2 * u),
                P((3.2 + vx * 0.55) * u, up * 6.0 * u),
                P((3.2 + vx) * u, up * 9.6 * u * shrink)],
               fill=pal["vein"], width=VEIN_W, joint="curve")
    if PATTERN.get("flake"):
        fc, fs = PATTERN["flake"]
        for _ in range(2 + int(4 * fs)):
            a_ = rng.uniform(-3.0, 3.0)
            r0 = rng.uniform(3.0, 7.5)
            d.line([P((3.2 + a_ * 0.6) * u, up * r0 * u),
                    P((3.2 + a_ * 0.8) * u, up * (r0 + rng.uniform(1.0, 2.2)) * u)],
                   fill=fc, width=max(1, SS - 1))
    # wings: two rounded petals forward, the far one a shade darker
    poly(d, _oval(P, 6.8 * u, up * 0.6 * u, 4.2 * u * shrink, 2.7 * u * shrink,
                  rot=up * (-0.35 + wing_turn)), wing2, out=pal["out"])
    poly(d, _oval(P, 6.2 * u, up * -0.5 * u, 4.0 * u * shrink, 2.6 * u * shrink,
                  rot=up * (-0.15 + wing_turn * 0.6)), wing, out=pal["out"])
    # keel: pale, boat-shaped, its tip curving up
    kpts = [P(3.0 * u, up * -1.6 * u), P(6.5 * u, up * -1.9 * u), P(9.4 * u, up * -1.2 * u),
            P(10.4 * u, up * 0.2 * u), P(9.2 * u, up * -2.8 * u), P(5.6 * u, up * -3.6 * u),
            P(3.0 * u, up * -3.0 * u)]
    poly(d, kpts, keel, out=pal["out"])
    _calyx(d, P, k)


def _draw_flower_front(d, plant, fx, fy, k, wilt, rng):
    """A pea flower seen from the front: the round banner fills the view,
    the two wings below it left and right, the keel peeping out between."""
    pal = PURPLE if plant.purple else WHITE
    brown = (176, 156, 120, 255)
    u = k * SS * (1 - 0.25 * wilt) * FLOWER_K
    cx, cy = fx + rng.uniform(-1, 1) * SS, fy - 4.5 * u
    std = mix(pal["std"], brown, wilt * 0.6)
    pts = []
    for a in range(0, 360, 10):
        t = math.radians(a)
        r = 6.6 * u * (0.93 if abs(math.sin(t) + 1) < 0.12 else 1.0)       # notch at the top
        pts.append((cx + math.cos(t) * r * 1.05, cy + math.sin(t) * r * 0.92))
    poly(d, pts, std, out=pal["out"])
    if PATTERN.get("picotee"):
        d.line(pts + [pts[0]], fill=PATTERN["picotee"], width=max(2, int(OW * 1.8)), joint="curve")
    d.ellipse((cx - 3.0 * u, cy - 1.0 * u, cx + 3.0 * u, cy + 3.4 * u),
              fill=mix(pal["std_base"], brown, wilt * 0.6))
    for vx in (-0.9, -0.45, 0.0, 0.45, 0.9):
        d.line([(cx, cy + 2.4 * u), (cx + vx * 3.2 * u, cy - 1.8 * u),
                (cx + vx * 5.4 * u, cy - 5.2 * u)], fill=pal["vein"], width=1, joint="curve")
    wing = mix(pal["wing"], brown, wilt * 0.6)
    P0 = lambda x, y: (cx + x, cy + y)
    for sx in (-1, 1):
        poly(d, _oval(P0, sx * 2.6 * u, 4.6 * u, 2.9 * u, 2.2 * u, rot=sx * 0.5), wing, out=pal["out"])
    d.ellipse((cx - 1.2 * u, cy + 4.0 * u, cx + 1.2 * u, cy + 6.6 * u),
              fill=mix(pal["keel"], brown, wilt * 0.6), outline=pal["out"])
    d.line((fx, fy, cx, cy + 5.6 * u), fill=OUT, width=SS)        # little stalk to the calyx


def _draw_bud(d, plant, fx, fy, ang, g):
    """Closed bud: green calyx with the coloured petal tip peeking out."""
    pal = PURPLE if plant.purple else WHITE
    P = _local(fx, fy, ang)
    # clearly a bud from the start: full colour tip, a good size
    # (white buds stay greener, so they don't look like open flowers)
    tip = (mix((150, 196, 120, 255), pal["wing"], 0.55 + 0.4 * g) if plant.purple
           else mix((150, 196, 120, 255), pal["std"], 0.3 + 0.35 * g))
    sz = (0.9 + 0.2 * g) * FLOWER_K
    pts = []
    for i2 in range(13):
        u = i2 / 12
        w = math.sin(math.pi * u) ** 0.7 * 3.9 * SS * sz
        pts.append((u * 11.0 * SS * sz, w))
    shape = [P(x, y) for x, y in pts] + [P(x, -y) for x, y in pts[::-1]]
    poly(d, shape, tip, out=pal["out"])
    _calyx(d, P, 0.9)


def _draw_pod(d, plant, fx, fy, side, g, dry, gw=None, withered=0.0):
    """Pea pod hanging from the flower stalk: slightly sickle-shaped with a
    slender curved beak, the star-shaped green calyx at the top, a light
    band along the back with the seam, a shaded belly and — once the peas
    fill out — their rounded shapes showing (deep waists between them on
    constricted pods)."""
    base = POD_YELLOW if plant.pod_yellow else POD_GREEN
    col = mix(base, POD_DRY, dry)
    outc = mix(OUT, POD_DRY_OUT, dry)
    light = mix(col, (255, 255, 225, 255), 0.38)
    shade = mix(col, (30, 50, 20, 255), 0.22)
    seam = mix(mix(base, (255, 255, 230, 255), 0.55), POD_DRY_OUT, dry * 0.7)
    # (young pods grow long and flat first, then the peas fill them out)
    gw = g if gw is None else gw
    L, W = 20.5 * SS * g * POD_LK, 5.5 * SS * max(0.3, gw)    # (~15 % smaller than the first pods)
    hang = math.pi / 2 - side * 0.28                  # down, a little outward
    P = _local(fx, fy, hang)
    n_seeds = 6
    back, belly, hl, sh = [], [], [], []
    for i2 in range(31):
        u = i2 / 30
        curve = math.sin(u * math.pi) * 1.8 * SS * g * -side       # gentle sickle bend
        w = math.sin(math.pi * min(1.0, u * 1.06)) ** 0.45 * W
        bump = 0.5 - 0.5 * math.cos(2 * math.pi * n_seeds * u)        # smooth: 0 between peas, 1 on a pea
        if plant.constricted:
            w *= 0.74 + 0.26 * bump                   # waists between the peas (a little gentler)
        elif gw > 0.6:
            w *= 0.95 + 0.05 * bump                                      # peas showing a little
        top = curve - W * 0.28
        back.append(P(u * L, top))
        belly.append(P(u * L, top + w))
        hl.append(P(u * L, top + w * 0.36))
        sh.append(P(u * L, top + w * 0.74))
    # slender beak, curving a little upward
    beak = [P(L + 1.2 * SS * g, -W * 0.22), P(L + 2.6 * SS * g, -W * 0.42)]
    outline = back + beak + belly[::-1]
    d.polygon(outline, fill=col)
    if g > 0.25:
        d.polygon(back[1:-1] + hl[-2:0:-1], fill=light)           # sunlit back
        d.polygon(sh[1:-1] + belly[-2:0:-1], fill=shade)          # shaded belly
        if gw > 0.6 and dry < 0.6:
            # the peas inside: soft rounded highlights along the middle
            for j in range(n_seeds):
                uu = (j + 0.5) / n_seeds * 0.92 + 0.03
                cx_, cy_ = P(uu * L, -W * 0.28 + W * 0.42 + math.sin(uu * math.pi) * 1.8 * SS * g * -side)
                r = W * (0.20 if plant.constricted else 0.15)
                d.ellipse((cx_ - r, cy_ - r * 0.8, cx_ + r, cy_ + r * 0.8),
                          fill=mix(light, (255, 255, 240, 255), 0.25))
    if g > 0.25 and (PATTERN.get("pd_tiger") or PATTERN.get("pd_speckle")):
        s_ = PATTERN.get("pd_tiger")
        if s_:
            tc = mix(col, (70, 30, 40, 255), 0.55 * s_)
            for j in range(1, 9):
                uu = j / 9.0
                i_ = int(uu * 30)
                d.line([back[i_], belly[i_]], fill=tc, width=max(1, SS - 1))
        s_ = PATTERN.get("pd_speckle")
        if s_:
            tc = mix(col, (60, 26, 30, 255), 0.6 * s_)
            rng_ = random.Random(int(fx) * 13 + int(fy))
            for _ in range(9):
                i_ = rng_.randint(3, 27)
                bx_, by_ = back[i_]
                ex_, ey_ = belly[i_]
                t_ = rng_.uniform(0.2, 0.8)
                px_, py_ = bx_ + (ex_ - bx_) * t_, by_ + (ey_ - by_) * t_
                rr = max(1.0, 0.45 * SS)
                d.ellipse((px_ - rr, py_ - rr, px_ + rr, py_ + rr), fill=tc)
    d.line(outline + [outline[0]], fill=outc, width=OW, joint="curve")
    # seam along the back
    d.line(back[2:-2], fill=seam, width=max(1, SS - 1))
    # dry pods: a few darker wrinkles
    if dry > 0.3:
        for u in (0.25, 0.45, 0.65, 0.82):
            a_ = P(u * L, -W * 0.1)
            b_ = P(u * L + 1.5 * SS, W * 0.45)
            d.line([a_, b_], fill=mix(col, POD_DRY_OUT, 0.5 * dry), width=max(1, SS - 1))
    if withered > 0.12:
        _draw_withered(d, plant, P, L - 1.2 * SS * g, -W * 0.18, withered)
    _calyx(d, _local(fx, fy, hang), 0.95, col=mix(CALYX, POD_DRY, dry))


def _draw_withered(d, plant, P, x0, y0, left):
    """The dried flower still sitting on the tip of a young pod (as in the
    flower-to-pod films: the pod grows out of the calyx and pushes the
    faded flower ahead of it): a crumpled papery cap, pale with the keel's
    darker end, shrinking as it falls off. `left` 1 -> 0. P maps the pod's
    own coordinates (x along the pod)."""
    pal = PURPLE if plant.purple else WHITE
    paper = mix(pal["std"], (236, 230, 214, 255), 0.55) if plant.purple else (232, 228, 206, 255)
    paper = mix(paper, (176, 150, 116, 255), 0.35 * (1 - left))
    dark = (78, 34, 74, 255) if plant.purple else (150, 124, 88, 255)
    rim = mix(paper, pal["out"], 0.5)
    k = SS * (0.6 + 0.4 * left)
    rng = random.Random(int(getattr(plant, "rseed", 0) or 0) * 53 + int(x0) % 97)
    pts = []
    for j in range(12):
        t = 2 * math.pi * j / 12
        rr = rng.uniform(0.75, 1.12)
        pts.append(P(x0 + (1.6 + math.cos(t) * 3.4 * rr) * k, y0 + math.sin(t) * 2.5 * rr * k))
    d.polygon(pts, fill=paper)
    # the keel's dark, shrivelled end
    d.polygon(_oval(P, x0 + 3.9 * k, y0 + 0.4 * k, 1.7 * k, 1.5 * k, rot=0.3), fill=dark)
    d.line(pts + [pts[0]], fill=rim, width=1)
    for j in range(3):                                   # crumpled creases
        yy = y0 + (j - 1) * 1.0 * k
        d.line([P(x0 - 1.0 * k, yy * 0.9), P(x0 + (1.2 + rng.uniform(-0.5, 0.5)) * k, yy)],
               fill=rim, width=1)


THREAD = (200, 40, 40, 255)        # red thread: emasculated flower
TAG = (250, 248, 236, 255)          # small paper tag: pollinated (crossed) flower


def _flower_or_pod(d, plant, fx, fy, t, ang, rest_x=None):
    if CAPTURE:
        d = _layers["cap_fl"] if t < OPEN_AFTER + FLOWER_DAYS else _layers["cap_pod"]
    if DEAD and t < OPEN_AFTER + FLOWER_DAYS:
        # a bud or flower dried on the stalk: a small shrivelled brown husk
        P = _local(fx, fy, ang + 0.9 * (1 if math.cos(ang) >= 0 else -1))
        pts = []
        for i2 in range(13):
            u = i2 / 12
            w = math.sin(math.pi * u) ** 0.8 * 2.4 * SS
            pts.append((u * 8.5 * SS, w))
        shape = [P(x_, y_) for x_, y_ in pts] + [P(x_, -y_) for x_, y_ in pts[::-1]]
        tint = (128, 92, 96, 255) if plant.purple else (164, 134, 92, 255)
        poly(d, shape, mix(DEAD_FLOWER, tint, 0.45), out=POD_DRY_OUT)
        _calyx(d, P, 0.8, col=DEAD_STEM)
        return
    if t < OPEN_AFTER:                                   # bud
        _draw_bud(d, plant, fx, fy, ang, t / OPEN_AFTER)
        return
    t -= OPEN_AFTER
    if t < FLOWER_DAYS:                                  # open flower
        wilt = max(0.0, (t - FLOWER_DAYS * 0.6) / (FLOWER_DAYS * 0.4))
        _draw_flower(d, plant, fx, fy, ang, 1.0, wilt, rest_x=rest_x)
        return
    t -= FLOWER_DAYS
    # the young pod comes out of the faded flower: first long and flat
    # (the dry flower still on it for a few days), then it fills out
    g = min(1.0, 0.22 + 0.78 * t / (POD_GROW * 0.7))
    gw = min(1.0, 0.3 + 0.7 * (t / POD_GROW) ** 1.3)
    dry = max(0.0, min(1.0, (t - POD_GROW) / POD_DRY_DAYS))
    withered = max(0.0, 1.0 - t / WITHER_DAYS)
    side = 1 if math.cos(ang) >= 0 else -1
    if DEAD:
        g, gw, dry, withered = g * 0.85, g * 0.85, max(dry, 0.9), 0.0     # shrunk and dried
    _draw_pod(d, plant, fx, fy, side, g, dry, gw=gw, withered=withered)


HS = int(S * 1.5)        # drawing canvas height (headroom above the tile picture)


# Lookup tables for the colour passes (built once, not per picture)
_LUT_A20 = [255 if v > 20 else 0 for v in range(256)]
_LUT_A100 = [255 if v > 100 else 0 for v in range(256)]
_LUT_EDGE = [190 if v else 0 for v in range(256)]
_LUT_EDGE_SOFT = [min(255, int(v * 0.9)) for v in range(256)]
_LUT_HALO = [min(255, int(v * 2.2)) for v in range(256)]
_LUT_BACK = [min(255, int(v * (1.0 + DEPTH_BRIGHT))) for v in range(256)]
_LUT_BACK_A = [int(v * DEPTH_ALPHA) for v in range(256)]
_LUT_WARM_R = [min(255, int(v * PAINT_WARM[0] + PAINT_WARM[1])) for v in range(256)]
_LUT_WARM_B = [int(v * PAINT_WARM[2]) for v in range(256)]
# sky light (see _sky_light): deeper and cooler below, sunlit and warmer above
_LUT_DEEP = ([int(v * 0.80) for v in range(256)], [int(v * 0.84) for v in range(256)],
             [min(255, int(v * 0.92)) for v in range(256)])
_LUT_SUNLIT = ([min(255, int(v * 1.10 + 6)) for v in range(256)],
               [min(255, int(v * 1.08 + 4)) for v in range(256)],
               [min(255, int(v * 1.0)) for v in range(256)])
_LUT_RIM = [int(min(255, v) * 0.42) for v in range(256)]


def _fit(img, companion=None):
    """Back to an S x S picture standing on its bottom edge. If anything
    reaches above the picture, the whole plant is scaled down a little to
    fit — so no plant ever grows out of its plot. A companion layer (e.g.
    the stake alone) gets exactly the same crop and scale; then a pair is
    returned."""
    def _done(a, b=None):
        return (a, b) if companion is not None else a
    if img.height <= S:
        return _done(img, companion)
    a = img.getchannel("A").point(_LUT_A20)
    bb = a.getbbox()
    top = bb[1] if bb else img.height - S
    need = img.height - top + 3 * SS              # content height + a little air (and the outline)
    if need <= S:
        box = (0, img.height - S, S, img.height)
        return _done(img.crop(box), companion.crop(box) if companion is not None else None)
    k = S / float(need)

    def _scale(im):
        small = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS,
                          reducing_gap=2.0)
        out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        out.paste(small, ((S - small.width) // 2, S - small.height), small)
        return out
    return _done(_scale(img), _scale(companion) if companion is not None else None)


SOIL = ((150, 112, 72, 255), (176, 136, 92, 255), (120, 86, 54, 255), (196, 160, 112, 255),
        (96, 68, 42, 255))
CRUMB_OUT = (16, 20, 14, 255)     # the crumbs keep their dark rim


def _draw_crumbs(d, plant, cx, ground, age=99.0):
    """A few tiny crumbs of earth where the stem meets the soil (fixed per
    plant, so they don't jump around between redraws)."""
    r = random.Random(int(getattr(plant, "rseed", 0) or 0) * 31 + 7)
    for _ in range(r.randint(10, 14)):
        side = r.choice((-1, 1))
        x = cx + side * r.uniform(1.2, 9.5) * SS
        y = ground + r.uniform(-0.8, 1.6) * SS
        w = r.uniform(0.8, 1.9) * SS
        h = w * r.uniform(0.6, 0.9)
        col = r.choice(SOIL)
        d.ellipse((x - w, y - h, x + w, y + h), fill=col, outline=mix(col, CRUMB_OUT, 0.55), width=1)
        # a tiny light speck on top
        d.ellipse((x - w * 0.45, y - h * 0.75, x, y - h * 0.2), fill=mix(col, (255, 240, 210, 255), 0.35))


def _finish(img):
    c = _layers.pop("crumbs", None)
    if c:
        try:
            _draw_crumbs(ImageDraw.Draw(img), *c)
        except Exception:
            pass
    back = _layers.get("img")
    _layers["back"] = None
    _layers["img"] = None
    if back is not None and back.getbbox():
        if back.size != img.size:
            back = back.resize(img.size)
        # far-side leaves: slightly brighter (and transparent if DEPTH_ALPHA < 1)
        r, g, b, a = back.split()
        r, g, b = r.point(_LUT_BACK), g.point(_LUT_BACK), b.point(_LUT_BACK)
        if DEPTH_ALPHA < 1.0:
            a = a.point(_LUT_BACK_A)
        img = Image.alpha_composite(Image.merge("RGBA", (r, g, b, a)), img)
    sl = _layers.pop("stake_layer", None)
    cm = _layers.pop("cap_mask", None)
    if cm is not None:
        _, cm = _fit(img, cm)          # (the same crop and scale as the picture)
    if sl is not None:
        img, sl = _fit(img, sl)
    else:
        img = _fit(img)
    out_px = int(_layers.get("out_px") or TILE)  # TILE, or larger (e.g. the Inspect window)
    if cm is not None:
        cm = cm.resize((out_px, out_px), Image.LANCZOS, reducing_gap=2.0)
        _layers["parts_out"] = (cm.getchannel("R"), cm.getchannel("G"))
    if sl is not None:
        _layers["stake_out"] = sl.resize((out_px, out_px), Image.LANCZOS, reducing_gap=2.0)
    small = img.resize((out_px, out_px), Image.LANCZOS, reducing_gap=2.0)
    plant_a = small.getchannel("A")
    if PAINTERLY:
        small = _paint_polish(small)          # done at tile size: same look, ~9x fewer pixels
    else:
        small = _ground_shadow(small)         # the plain style gets the shadow too
    # ~1-px dark border around the plant's outline. Built from the soft
    # (anti-aliased) outline rather than a hard on/off mask, so it is
    # smooth instead of a stair-stepped pixel line — at no extra cost.
    m = plant_a
    # leave thin things (tendrils, stalks) out: only solid shapes get the border
    solid = m.point(_LUT_A100).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    if STAKED:
        # soft halo just outside the shapes (blurred, not a hard pixel
        # ring), about one tile pixel wide at any picture size
        rad = 0.6 * out_px / float(TILE)
        halo = solid.filter(ImageFilter.GaussianBlur(rad)).point(_LUT_HALO)
        edge = ImageChops.subtract(halo, m)
    else:
        solid = ImageChops.multiply(solid.filter(ImageFilter.MaxFilter(3)),
                                    m.filter(ImageFilter.MaxFilter(3)))
        edge = ImageChops.subtract(solid, m)
    line = Image.new("RGBA", (out_px, out_px), (20, 36, 18, 0))
    line.putalpha(edge.point(_LUT_EDGE_SOFT))
    return Image.alpha_composite(small, line)


def _paint_polish(img):
    """Subtle finishing touches in a soft, hand-painted storybook spirit:
    warm sunlight, a gentle glow around the plant and a soft shadow on
    the ground. Only colours are touched — shapes stay exactly as drawn."""
    a = img.getchannel("A")
    rgb = img.convert("RGB")
    # warm, slightly golden light
    r, g, b = rgb.split()
    r = r.point(_LUT_WARM_R)
    b = b.point(_LUT_WARM_B)
    rgb = Image.merge("RGB", (r, g, b))
    # Works at any size: blur radii scale with the picture (drawn at S,
    # polished at TILE).
    k = img.width / float(S)
    # soft glow: a blurred copy screened over the plant at low strength
    glow = rgb.filter(ImageFilter.GaussianBlur(5 * SS / 3.0 * k))
    rgb = Image.blend(rgb, ImageChops.screen(rgb, glow), PAINT_GLOW)
    if PAINT_SAT != 1.0:
        rgb = ImageEnhance.Color(rgb).enhance(PAINT_SAT)
    # light from above: the top of the plant a touch brighter and warmer,
    # its lower part a little deeper and cooler (like sky light in a
    # painted film), and a soft warm rim where edges face the light
    rgb = _sky_light(rgb, a)
    out = Image.merge("RGBA", (*rgb.split(), a))
    return _ground_shadow(out, a, k)


_SKY = {}


def _sky_light(rgb, a):
    W, H = rgb.size
    g = _SKY.get((W, H))
    if g is None:
        lin = Image.linear_gradient("L").resize((W, H))          # 0 top .. 255 bottom
        g = (lin.point(lambda v: int(max(0.0, v - 110) * 0.55)),   # shade below
             lin.point(lambda v: int(max(0.0, 150 - v) * 0.30)))   # light above
        _SKY[(W, H)] = g
    shade_m, light_m = g
    deep = Image.merge("RGB", [c.point(lut) for c, lut in zip(rgb.split(), _LUT_DEEP)])
    rgb = Image.composite(deep, rgb, shade_m)
    warm = Image.merge("RGB", [c.point(lut) for c, lut in zip(rgb.split(), _LUT_SUNLIT)])
    rgb = Image.composite(warm, rgb, light_m)
    # rim: inside pixels whose upper-left neighbour is outside the plant
    px = max(1, int(round(W / 64.0)))
    sh = ImageChops.offset(a, px, px)
    rim = ImageChops.subtract(a, sh).filter(ImageFilter.GaussianBlur(0.5 * px))
    rim = rim.point(_LUT_RIM)
    rgb = Image.composite(Image.new("RGB", (W, H), (255, 242, 196)), rgb, rim)
    return rgb


def _ground_shadow(out, a=None, k=None):
    """Soft shadow on the soil under the plant (both plant styles)."""
    img = out
    if a is None:
        a = out.getchannel("A")
    if k is None:
        k = out.width / float(S)
    sh = Image.new("L", img.size, 0)
    dd = ImageDraw.Draw(sh)
    bbox = a.getbbox()
    if bbox:
        # compact, centred under the stem (the middle of the picture)
        cx = img.width / 2.0
        w = min((bbox[2] - bbox[0]) * 0.26, img.width * 0.2)
        # flat, soft, and kept inside the picture (it used to be cut off
        # at the bottom edge)
        ry, blur = 2.0 * SS * k, 1.5 * SS * k
        gy = min(bbox[3] - 2 * SS * k, img.height - 1 - ry - 2 * blur)
        dd.ellipse((cx - w, gy - ry, cx + w, gy + ry), fill=80)
        sh = sh.filter(ImageFilter.GaussianBlur(blur))
        shadow = Image.new("RGBA", img.size, (40, 30, 20, 0))
        shadow.putalpha(sh)
        out = Image.alpha_composite(shadow, out)
    return out




# ---------------------------------------------------------------- game API
_POD_SLOTS = {}


def pod_slots(tall, terminal):
    """How many pods the drawn plant can show at most (fixed per plant
    type, so worked out once)."""
    k = (bool(tall), bool(terminal))
    n = _POD_SLOTS.get(k)
    if n is None:
        p = PeaPlant(tall=k[0], terminal=k[1])
        n = _POD_SLOTS[k] = len(p.flowers(999))
    return n


def late_model_age(days):
    """Game days since a re-flowering bud appeared -> this drawing's flower
    timeline (bud 3 days, open 4, pod growing 5, then ripening)."""
    d = max(0.0, float(days))
    if d <= OPEN_AFTER + FLOWER_DAYS:
        return d
    if d <= 12:
        return OPEN_AFTER + FLOWER_DAYS + (d - 7) * (POD_GROW / 5.0)
    return OPEN_AFTER + FLOWER_DAYS + POD_GROW + min(POD_DRY_DAYS, (d - 12) * 1.5)


def flowers_drawn(tall, terminal, n_flowers):
    """How many of the plant's flowers (= later pods) the picture shows. A
    tile can't show 15 pods, so the drawing is a scaled-down view: about
    one drawn flower per 2 real ones, never fewer than one. Dwarfs carry
    half as many flowers and have fewer places to show them."""
    slots = pod_slots(tall, terminal)
    n = int(n_flowers or 0)
    if n <= 0:
        return 0
    ref = 12.0 if tall else 6.0
    return max(1, min(slots, int(slots * n / ref + 0.5)))


_FLAGS_CACHE = {}


def trait_flags(traits):
    """The drawing's yes/no traits from a plant's trait dict (cached)."""
    try:
        k = tuple(sorted((str(a), str(b)) for a, b in (traits or {}).items()))
    except Exception:
        return _trait_flags(traits)
    f = _FLAGS_CACHE.get(k)
    if f is None:
        if len(_FLAGS_CACHE) > 512:
            _FLAGS_CACHE.clear()
        f = _FLAGS_CACHE[k] = _trait_flags(traits)
    return dict(f)


def _trait_flags(traits):
    """The drawing's yes/no traits from a plant's trait dict. Tolerates the
    game's synonyms ("short" = "dwarf", "swollen" = "inflated", "violet" =
    "purple") and the old key stem_length."""
    t = {str(k).lower(): str(v).strip().lower() for k, v in (traits or {}).items()}
    h = t.get("plant_height", t.get("stem_length", "tall"))
    return {
        "tall": h not in ("dwarf", "short"),
        "terminal": t.get("flower_position", "axial") == "terminal",
        "purple": t.get("flower_color", "purple") != "white",
        "pod_yellow": t.get("pod_color", "green") == "yellow",
        "constricted": t.get("pod_shape", "inflated") == "constricted",
        "seed_yellow": t.get("seed_color", "green") == "yellow",
        "looks": t.get("_looks", ""),
    }


def plant_image(traits, seed, age, pods_visible=None, painterly=True, phase=0.0,
                sickness=0.0, flowers_max=None, size=TILE, marks=None, late=None,
                staked=False, tframe=0, dead=False, capture=False):
    """PIL RGBA picture (TILE x TILE) of a plant with these Mendel traits
    (dict with plant_height, flower_position, flower_color, pod_color,
    pod_shape) at `age` model days."""
    global PAINTERLY, SS, S, HS, OW, STAKED, TENDRIL_FRAME, DEAD, CAPTURE
    # Bigger pictures (Inspect window, map) are drawn with more detail:
    # the drawing scale follows the output size (3x for a tile, 6x for
    # 128 px), so they are not just a blown-up tile drawing.
    _saved = (SS, S, HS, OW)
    _want = int(size or TILE)
    _ss = max(TILE_SS, min(8, int(math.ceil(_want * 3.0 / TILE))))
    if _ss != SS:
        SS = _ss
        S = TILE * SS
        HS = int(S * 1.5)
        OW = max(2, int(round(2 * SS / 3.0)))
    f = trait_flags(traits)
    plant = PeaPlant(
        tall=f["tall"], terminal=f["terminal"], purple=f["purple"],
        pod_yellow=f["pod_yellow"], constricted=f["constricted"],
        seed=int(seed) if str(seed).lstrip("-").isdigit() else abs(hash(seed)) % 100000)
    plant.seed_color = "yellow" if f["seed_yellow"] else "green"
    old = PAINTERLY
    old_staked = STAKED
    old_tf = TENDRIL_FRAME
    old_dead = DEAD
    DEAD = bool(dead)
    CAPTURE = bool(capture)
    PAINTERLY = bool(painterly)
    STAKED = bool(staked)
    TENDRIL_FRAME = int(tframe or 0) % TENDRIL_FRAMES
    # The drawing is made at S x S (3x the tile), so a bigger picture of up
    # to S pixels simply keeps more of that detail.
    _layers["out_px"] = max(16, min(S, int(size or TILE)))
    _lk = _apply_looks(parse_looks(f.get("looks", "")))
    try:
        return render(plant, float(age), phase=phase, pods_visible=pods_visible,
                      sickness=sickness, flowers_max=flowers_max, marks=marks, late=late)
    finally:
        _restore_looks(_lk)
        PAINTERLY = old
        STAKED = old_staked
        TENDRIL_FRAME = old_tf
        DEAD = old_dead
        CAPTURE = False
        SS, S, HS, OW = _saved
        _layers["out_px"] = TILE


# ---------------------------------------------------------------------------
# Picture cache: pictures drawn in this process are kept in memory (plants
# with the same look share one), so drawing the same picture again is free.
# Nothing is saved to disk.
# ---------------------------------------------------------------------------
VARIANTS = 6                 # plant shapes per trait combination (x2 by mirroring)


def last_parts():
    """After plant_image(..., capture=True): (flowers, pods) as L masks of
    the picture's size — buds and open flowers, and the pods. None if the
    last picture wasn't captured."""
    return _layers.get("parts_out")


def variant_seed(plant_id):
    """The drawing seed for a plant: one of VARIANTS fixed shapes."""
    try:
        n = int(plant_id)
    except Exception:
        n = abs(hash(str(plant_id)))
    return 1000 + (n % VARIANTS)


# where earlier versions saved their pictures (removed by remove_store)
STORE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plant_pictures")
_MEM = OrderedDict()
_MEM_MAX = 1500
_MEM_LOCK = threading.Lock()


def _cache_key(traits, seed, args, size):
    f = trait_flags(traits)
    age = round(float(args["age"]), 2)
    purple, pod_y, constr = f["purple"], f["pod_yellow"], f["constricted"]
    if age < BUD_DAY - 1:
        # before the buds, flower and pod traits don't show: share pictures
        purple, pod_y, constr = True, False, False
    seed_y = f["seed_yellow"] if age < GERMINATE + 3 else None
    mk = tuple((bool(m.get("e")), bool(m.get("p")), bool(m.get("gone")))
               for m in (args.get("marks") or ()) if isinstance(m, dict))
    late = tuple(tuple(x) if isinstance(x, (list, tuple)) else (x,)
                 for x in (args.get("late") or ()))
    fmax = args.get("flowers_max")
    if age < BUD_DAY - 1:
        fmax, mk = None, ()               # no flowers yet: these don't show either
    return (bool(args.get("painterly")), bool(args.get("staked", False)),
            f["tall"], f["terminal"], purple, pod_y, constr, seed_y, int(seed), age,
            fmax, args.get("pods_visible"), mk, late,
            round(float(args.get("sickness") or 0.0), 3), int(size),
            int(args.get("tframe", 0) or 0), bool(args.get("dead", False)), f.get("looks", ""))


def _mem_get(key):
    with _MEM_LOCK:
        im = _MEM.get(key)
        if im is not None:
            _MEM.move_to_end(key)
        return im


def _mem_put(key, im):
    with _MEM_LOCK:
        _MEM[key] = im
        _MEM.move_to_end(key)
        while len(_MEM) > _MEM_MAX:
            _MEM.popitem(last=False)


def cached_plant_image(traits, seed, args, size, draw=True):
    """The plant picture (without flip / tint) from the memory cache, drawn
    first if it isn't there yet (draw=False: None instead)."""
    key = _cache_key(traits, seed, args, size)
    im = _mem_get(key)
    if im is not None or not draw:
        return im
    im = plant_image(traits, seed, args["age"],
                     pods_visible=args.get("pods_visible"), painterly=args["painterly"],
                     sickness=args["sickness"], flowers_max=args["flowers_max"],
                     size=size, marks=args.get("marks"), late=args.get("late"),
                     staked=bool(args.get("staked", False)), tframe=int(args.get("tframe", 0) or 0),
                     dead=bool(args.get("dead", False)))
    _mem_put(key, im)
    return im


def remove_store():
    """Deletes the plant_pictures folder left by earlier versions that
    saved every picture to disk (no longer used)."""
    try:
        import shutil
        if os.path.isdir(STORE_DIR):
            shutil.rmtree(STORE_DIR, ignore_errors=True)
    except Exception:
        pass


def final_image(traits, seed, args, size, health=100, draw=True):
    """The tile picture as the game shows it: the plant picture plus the
    flip and the weak / late-season tint. `args` is the game's _grown_args
    dict. draw=False: None unless the picture is already in the cache.
    (Used by the game itself and by its background helper pea_worker.py.)"""
    pil = cached_plant_image(traits, seed, args, size, draw=draw)
    if pil is None:
        return None
    if args.get("flipped"):
        pil = pil.transpose(Image.FLIP_LEFT_RIGHT)
    is_weak, is_late, needs_tint = args.get("tint", (False, False, False))
    if needs_tint:
        r, g, b, a = pil.split()
        if is_late and not is_weak:
            t = max(0.0, min(1.0, (80 - float(health)) / 80.0))
            r_m, g_m, b_m = 1.0 + 0.12 * t, 1.0 + 0.03 * t, 1.0 - 0.35 * t
        else:
            r_m, g_m, b_m = 1.10, 1.05, 0.70
        r = r.point(lambda v: min(255, int(v * r_m)))
        g = g.point(lambda v: min(255, int(v * g_m)))
        b = b.point(lambda v: max(0, int(v * b_m)))
        pil = Image.merge("RGBA", (r, g, b, a))
    return pil


# The game's growth stages (plant.STAGE_NAMES) on this drawing's timeline:
# where each stage begins, in model days.
STAGE_AGE = {0: 0.0, 1: 0.0, 2: 3.0, 3: 7.0, 4: 31.0, 5: 33.5, 6: 38.0, 7: 50.0}


def model_age(stage, frac, days_in_stage7=0.0):
    """Model age for a plant `frac` (0..1) of the way through `stage`."""
    stage = max(0, min(7, int(stage)))
    if stage >= 7:
        return STAGE_AGE[7] + min(28.0, max(0.0, days_in_stage7) * 0.8)
    a0, a1 = STAGE_AGE[stage], STAGE_AGE[stage + 1]
    return a0 + (a1 - a0) * max(0.0, min(1.0, frac))
