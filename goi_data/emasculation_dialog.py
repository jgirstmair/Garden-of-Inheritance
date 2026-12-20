"""
Interactive Emasculation Dialog

Provides an interactive interface for emasculating pea plants by clicking
on individual anthers that need to be removed from the flower.
"""

import tkinter as tk
from tkinter import Canvas
from PIL import Image, ImageTk
import math
import os

# the forceps cursor in the emasculation dialog (was 24 px)
FORCEPS_PX = 128
# The forceps' tip (found in each picture: its visible point furthest
# towards the bottom left) sits exactly on the mouse point; this extra
# offset can fine-tune it: DX moves the forceps that many pixels to the
# left, DY that many pixels down.
FORCEPS_TIP_DX, FORCEPS_TIP_DY = 2, 0
# while the mouse button is held down the forceps are shown closed
FORCEPS_CLOSED_ICON = "icons/forceps_closed_128x128.png"

# Same look as the plant inspection window: cream background, dark brown
# text, Segoe UI, flat buttons (Labels, so the colours also show on a Mac).
BG = "#f5f0e6"
INK = "#3b2a1a"
MUTED = "#6b5a44"
OK_GREEN = "#2e7d32"
CRIMSON = "#B0102C"
BTN_BG = "#e0dccf"
BTN_HOVER = "#d0c8b7"


_MISSING = object()


def _icfg(dlg, item, **kw):
    """canvas.itemconfig only for values that change: Tk redraws an item
    on every itemconfig, even with the same values (on the Mac each such
    redraw of the big flower picture is slow)."""
    c = dlg.__dict__.setdefault("_icfg_cache", {})
    ch = {k: v for k, v in kw.items() if c.get((item, k), _MISSING) != v}
    if ch:
        dlg.canvas.itemconfig(item, **ch)
        for k, v in ch.items():
            c[(item, k)] = v


def _set_cursor(dlg, name):
    """The canvas cursor, only when it changes (a canvas configure redraws
    the whole canvas)."""
    if dlg.__dict__.get("_cur_cursor") != name:
        dlg.canvas.config(cursor=name)
        dlg._cur_cursor = name


def _coords(dlg, item, x, y):
    if dlg.__dict__.get("_last_xy", {}).get(item) != (x, y):
        dlg.canvas.coords(item, x, y)
        dlg.__dict__.setdefault("_last_xy", {})[item] = (x, y)


FILAMENT_FILL, FILAMENT_EDGE = "#f2e6bf", "#8c6a3f"

# Where the filaments start: spread along the underside of the ovary, out
# of sight behind the pistil (see pistil_overlay), from back to front (in
# the picture's own pixels)
FILAMENT_BASE_FROM, FILAMENT_BASE_TO = (318, 389), (372, 374)
# How far the anthers spread round the middle of their bunch, and how much
# each filament bends (like a banana: down first, its tip turning up)
ANTHER_SPREAD = 1.0
FILAMENT_BEND = 0.26
_PISTIL_CACHE = {}


def pistil_overlay(path, size):
    """The green / yellow parts of the flower picture (pistil, calyx,
    stalk) on their own, at the canvas size: drawn over the filaments so
    they run behind the pistil, as in a botanical drawing."""
    key = (path, tuple(size))
    if key in _PISTIL_CACHE:
        return _PISTIL_CACHE[key]
    try:
        import numpy as _np
        im = Image.open(path).convert("RGBA")
        a = _np.asarray(im).astype(int)
        r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
        keep = ((g > r + 15) | ((r > 170) & (g > 140) & (b < 120))) & (al > 0)
        out = _np.asarray(im).copy()
        out[..., 3] = _np.where(keep, out[..., 3], 0)
        pil = Image.fromarray(out.astype("uint8"), "RGBA").resize(tuple(size),
                                                                Image.Resampling.LANCZOS)
    except Exception:
        pil = None
    _PISTIL_CACHE[key] = pil
    return pil


def filament_bases(anthers_xy, scale):
    """A start for each anther's filament, spread along the ovary, so
    the filaments run side by side instead of all from one point."""
    (x0, y0), (x1, y1) = FILAMENT_BASE_FROM, FILAMENT_BASE_TO
    # (the lowest anther from the back of the ovary, the highest from its
    # front: so the filaments lie side by side, hardly crossing)
    order = sorted(range(len(anthers_xy)), key=lambda i: -anthers_xy[i][1])
    n = max(1, len(order) - 1)
    out = [None] * len(anthers_xy)
    for rank, i in enumerate(order):
        t = rank / float(n)
        out[i] = ((x0 + (x1 - x0) * t) * scale, (y0 + (y1 - y0) * t) * scale)
    return out


# The stamens start where the ovary does (at its base, by the calyx) and
# run along its lower half before they fan out to their anthers. The one
# free stamen of the pea flower (the other nine filaments are joined)
# starts there on top of the ovary and arches up to an anther of its own,
# higher up and a little apart. (Picture pixels; the ovary's axis runs from
# OVARY_A at its base to OVARY_B at its end.)
OVARY_A, OVARY_B = (282, 394), (425, 350)
FIL_START_S, FIL_ALONG_S = -12, 92        # along the axis: start (under the calyx), end of the run
CALYX_S = 2                               # the calyx ends here along the axis
FIL_D_TOP, FIL_D_BOT = 3, 15              # across: the lower half of the ovary
FREE_BASE_SD = (-10, -17)                 # the free one: under the calyx, at the base
FREE_ANTHER = (398, 312)
FREE_LIFT = 0.16
FIL_BEHIND = 3                            # of the nine, this many run behind the pistil


def filaments_behind(n, free_i):
    """Which filaments run behind the ovary and style (a few, differing
    from flower to flower); the rest lie in front, in sight."""
    import random
    pool = [i for i in range(n) if i != free_i]
    return set(random.sample(pool, min(FIL_BEHIND, len(pool))))


def _ovary_pt(s, d, scale):
    (ax, ay), (bx, by) = OVARY_A, OVARY_B
    L = math.hypot(bx - ax, by - ay) or 1.0
    ux, uy = (bx - ax) / L, (by - ay) / L
    return ((ax + ux * s - uy * d) * scale, (ay + uy * s + ux * d) * scale)


_CALYX_CACHE = {}


def calyx_overlay(path, size, scale):
    """Only the calyx (the green round the base of the ovary) of the
    pistil picture: laid over the filaments, so they start under it."""
    key = (path, tuple(size), round(scale, 4))
    if key in _CALYX_CACHE:
        return _CALYX_CACHE[key]
    pil = None
    try:
        import numpy as _np
        ov = pistil_overlay(path, size)
        if ov is not None:
            a = _np.asarray(ov).copy()
            H, W = a.shape[:2]
            (ax, ay), (bx, by) = OVARY_A, OVARY_B
            L = math.hypot(bx - ax, by - ay) or 1.0
            ux, uy = (bx - ax) / L, (by - ay) / L
            yy, xx = _np.mgrid[0:H, 0:W]
            s_ = (xx / scale - ax) * ux + (yy / scale - ay) * uy
            a[..., 3] = _np.where(s_ < CALYX_S, a[..., 3], 0)
            pil = Image.fromarray(a.astype("uint8"), "RGBA")
    except Exception:
        pil = None
    _CALYX_CACHE[key] = pil
    return pil


def free_filament(anthers_xy):
    """Which anther sits on the free filament (the highest one)."""
    if not anthers_xy:
        return None
    return min(range(len(anthers_xy)), key=lambda i: anthers_xy[i][1])


def free_filament_ctrl(x0, y0, x1, y1, lift=FREE_LIFT):
    """The middle point of the free filament: lifted, so it arches over."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    return x0 + dx * 0.5, y0 + dy * 0.5 - L * lift


def stamen_paths(anthers_xy, scale, free_i=None, behind=()):
    """Each filament's course (canvas points for a smoothed line): from the
    base of the ovary along its lower half, then bent like a banana to its
    anther; the free one from the top of the base, arching up."""
    import random
    n = len(anthers_xy)
    order = sorted((i for i in range(n) if i != free_i), key=lambda i: -anthers_xy[i][1])
    k = max(1, len(order) - 1)
    paths = [None] * n
    for rank, i in enumerate(order):
        t = rank / float(k)                        # (lowest anther: lowest run)
        d = FIL_D_BOT + (FIL_D_TOP - FIL_D_BOT) * t
        # (the few behind the pistil start on its far side, out of sight)
        p0 = _ovary_pt((6 if i in behind else FIL_START_S) + 4 * t, d * 0.6, scale)
        # (each flower a little different: where it leaves the ovary and,
        # most of all, how its free half bends)
        p1 = _ovary_pt(FIL_ALONG_S - 30 * (1 - t) + random.uniform(-6, 6),
                       d + random.uniform(-1.5, 1.5), scale)
        x2, y2 = anthers_xy[i]
        cx, cy = filament_ctrl(p1[0], p1[1], x2, y2, FILAMENT_BEND * random.uniform(0.7, 1.3))
        paths[i] = [p0, p1, (cx, cy), (x2, y2)]
    if free_i is not None:
        x2, y2 = anthers_xy[free_i]
        p0 = _ovary_pt(FREE_BASE_SD[0], FREE_BASE_SD[1], scale)
        cx, cy = free_filament_ctrl(p0[0], p0[1], x2, y2, FREE_LIFT * random.uniform(0.8, 1.2))
        paths[free_i] = [p0, (cx, cy), (x2, y2)]
    return paths


def filament_spots(pts):
    """Points on the free-standing part of a filament (for the label line)."""
    (x1, y1), (cx, cy), (x2, y2) = pts[-3], pts[-2], pts[-1]
    out = []
    for t in (0.45, 0.6, 0.75):
        u = 1 - t
        out.append((u * u * x1 + 2 * u * t * cx + t * t * x2,
                    u * u * y1 + 2 * u * t * cy + t * t * y2))
    return out


def filament_path(canvas, pts, scale, thin=False, tags=()):
    """A filament along `pts` (smoothed): pale cream with a thin darker edge."""
    flat = [v for p in pts for v in p]
    w = (3.6 if thin else 4.6) * scale
    edge = canvas.create_line(*flat, fill=FILAMENT_EDGE, width=max(3, int(round(w + 2))),
                              smooth=True, splinesteps=20, capstyle="round", tags=tags)
    core = canvas.create_line(*flat, fill=FILAMENT_FILL, width=max(1, int(round(w))),
                              smooth=True, splinesteps=20, capstyle="round", tags=tags)
    return edge, core


def filament_ctrl(x0, y0, x1, y1, bend=FILAMENT_BEND):
    """The middle point of a filament from its base (x0, y0) to its anther:
    pushed off the straight line to the lower side, so the filament bends
    like a banana (all of them the same way, lying in one another)."""
    dx, dy = x1 - x0, y1 - y0
    nx, ny = -dy, dx
    if ny < 0 or (ny == 0 and nx > 0):      # always towards the lower side
        nx, ny = -nx, -ny
    # a little nearer the base than the middle: the tip turns up longer
    return x0 + dx * 0.45 + nx * bend, y0 + dy * 0.45 + ny * bend


def filament_lines(canvas, x0, y0, cx, cy, x1, y1, scale, thin=False, tags=()):
    """A filament from the base (x0, y0) through (cx, cy) to its anther:
    pale cream with a thin darker edge. Returns (edge, fill) items."""
    w = (3.6 if thin else 4.6) * scale
    edge = canvas.create_line(x0, y0, cx, cy, x1, y1, fill=FILAMENT_EDGE,
                              width=max(3, int(round(w + 2))), smooth=True,
                              splinesteps=20, capstyle="round", tags=tags)
    core = canvas.create_line(x0, y0, cx, cy, x1, y1, fill=FILAMENT_FILL,
                              width=max(1, int(round(w))), smooth=True,
                              splinesteps=20, capstyle="round", tags=tags)
    return edge, core


def anther_shape(canvas, x, y, ang, scale, tags=(), pollen_tags=()):
    """An anther as in a botanical drawing: an oblong head of two pollen
    sacs on the tip of its filament, fixed at its middle and lying across
    the filament (`ang`: the filament's way, radians; turned by about a
    right angle, a little different for each). Returns (body, pollen): the body (yellow, orange
    edge) and the pollen on it (the two sacs, lighter; they pale when the
    brush takes some)."""
    import random as _r
    L = 18 * scale                    # half length
    W = 9 * scale                     # half width
    ang = ang + math.pi / 2 + _r.uniform(-0.35, 0.35)
    ca, sa = math.cos(ang), math.sin(ang)

    def ell(cx, cy, a, b, n=22, pinch=0.0):
        pts = []
        for k in range(n):
            t = 2 * math.pi * k / n
            u, v = a * math.cos(t), b * math.sin(t)
            # a little waist in the middle (the two sacs)
            v *= 1.0 - pinch * math.exp(-(u / (a * 0.35)) ** 2)
            pts += [cx + u * ca - v * sa, cy + u * sa + v * ca]
        return pts
    body = canvas.create_polygon(ell(x, y, L, W, pinch=0.25), smooth=True,
                                 fill="#f4d03f", outline="#ff8c00",
                                 width=max(3, int(4 * scale)), tags=tags)
    pollen = []
    # the two sacs, side by side along the head (a seam between them)
    for side in (-1, 1):
        ox, oy = -sa * side * W * 0.42, ca * side * W * 0.42
        pollen.append(canvas.create_polygon(ell(x + ox, y + oy, L * 0.72, W * 0.3, n=16),
                                            smooth=True, fill="#ffeb3b", outline="",
                                            tags=pollen_tags))
    return body, pollen


def bind_motion_coalesced(dlg, handler, ms=14):
    """Mouse moves arrive far more often than the screen can show them;
    only the latest one is handled, at most every `ms` milliseconds. The
    handler gets an event with x, y and path: every point the mouse
    passed since the last handled one (so hover checks follow the whole
    way in between)."""
    state = {"job": None, "xy": None, "prev": None, "pts": []}

    def _flush():
        state["job"] = None
        xy = state["xy"]
        if xy is None:
            return
        path = [state["prev"] or state["pts"][0]] + state["pts"]
        state["pts"] = []
        ev = type("E", (), {"x": xy[0], "y": xy[1], "path": path})()
        state["prev"] = xy
        try:
            handler(ev)
        except Exception:
            pass

    def _in(event):
        state["xy"] = (event.x, event.y)
        if len(state["pts"]) < 200:
            state["pts"].append(state["xy"])
        if state["job"] is None:
            try:
                state["job"] = dlg.after(ms, _flush)
            except Exception:
                pass
    dlg.canvas.bind("<Motion>", _in, add="+")      # (the part names listen too)
    return _in


def path_dist(px, py, event):
    """Distance of point p from the mouse's way (event.path, see
    bind_motion_coalesced), or from the mouse point."""
    path = getattr(event, "path", None) or [(event.x, event.y)]
    if len(path) == 1:
        return math.hypot(px - path[0][0], py - path[0][1])
    return min(seg_dist(px, py, a[0], a[1], b[0], b[1]) for a, b in zip(path, path[1:]))


def seg_dist(px, py, ax, ay, bx, by):
    """Distance of point p from the segment a-b."""
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class _FlatButton(tk.Label):
    """A flat button like the inspector's (configure(command=...) works)."""

    def __init__(self, parent, text="", command=None, **kw):
        kw.setdefault("font", ("Segoe UI", 14, "bold"))
        kw.setdefault("bg", BTN_BG)
        kw.setdefault("fg", "#333333")
        kw.setdefault("padx", 14)
        kw.setdefault("pady", 4)
        kw.setdefault("cursor", "hand2")
        super().__init__(parent, text=text, **kw)
        self._command = command
        self.bind("<Enter>", lambda e: tk.Label.configure(self, bg=BTN_HOVER))
        self.bind("<Leave>", lambda e: tk.Label.configure(self, bg=BTN_BG))
        self.bind("<ButtonRelease-1>", self._click)

    def _click(self, _e=None):
        if callable(self._command):
            self._command()

    def configure(self, cnf=None, **kw):
        if "command" in kw:
            self._command = kw.pop("command")
        return tk.Label.configure(self, cnf, **kw)

    config = configure



# The parts of the pea flower named on the emasculation picture:
# (name, sex sign, point it names, where the name sits), in the picture's own
# pixels. A pea flower is both: the pistil (stigma and ovary, which grows
# into the pod) is its female part, the stamens (anthers on their
# filaments) its male part.
# (name, sign, the part (in the picture's own pixels), where the name
# sits, what it is: shown larger when the mouse is on the name)
FLOWER_PART_LABELS = [
    # the pistil, from its tip back to its base: stigma, style, ovary
    # (the swollen part at the base, yellow-green in the picture)
    ("Stigma", "\u2640", (476, 320), (600, 245),
     "The sticky green tip of the pistil: it takes up the pollen."),
    ("Style", "\u2640", (428, 346), (430, 228),
     "The stalk of the pistil, between stigma and ovary: the pollen grows "
     "down through it to the ovules."),
    ("Ovary", "\u2640", (357, 359), (205, 150),
     "Holds the ovules. Once they are fertilised it grows into the pod, "
     "and the ovules into the peas."),
    ("Anthers", "\u2642", (510, 462), (630, 560),
     "Make the pollen, the yellow dust: they sit on the tips of the filaments."),
    ("Filaments", "\u2642", (377, 452), (250, 575),
     "The thin stalks that carry the anthers. A pea flower has ten: nine "
     "are joined at the base into a sheath round the ovary, one stays free."),
    ("Standard", "", (560, 150), (655, 60),
     "The large upper petal, also called the banner: it stands up like a "
     "flag that catches the eye of bees."),
    ("Wing", "", (385, 610), (555, 690),
     "One of the two side petals: they cover the keel from either side "
     "and give bees a place to land."),
    ("Keel", "", (540, 410), (668, 418),
     "Two petals joined like the keel of a boat: they enclose the anthers and "
     "the stigma, so a pea flower usually pollinates itself."),
]
PETAL_INK = "#8a6a3c"
FLOWER_HOVER_HINT = ("Point at a name to learn more about it, "
                     "or at \u00bb?\u00ab to see the other parts.")
# the names always shown; the others come up while the mouse is on »?«
FLOWER_ALWAYS_SHOWN = ("Anthers", "Stigma")
QUESTION_INK = "#2f5d9a"
FEMALE_INK, MALE_INK = "#b0306a", "#2f5d9a"
FLOWER_PETALS_NOTE = ("Petals: standard (top), two wings (sides) and the keel, "
                      "which encloses the anthers and the stigma.")
FLOWER_SEXES_NOTE = ("The pea flower is both female and male: \u2640 the pistil (stigma, "
                     "style and ovary) and \u2642 the stamens (anthers on their filaments).")


def draw_flower_labels(canvas, scale, width, height, tag="part_label", names=None,
                       always=FLOWER_ALWAYS_SHOWN):
    """Names the main parts of the flower on the canvas: a thin leader
    line from each name to its part, with the sign of its sex (\u2640 / \u2642).
    names: only these parts. always: the names shown all the time; the
    others stay hidden until the mouse is on the »?« in the corner (None:
    all shown). Returns {name: [canvas items]}."""
    out = {}
    extra_tag = tag + "_extra"
    pad = 6
    boxes = []                      # (bbox, name, info): for the mouse (see below)
    for name, sign, (px, py), (lx, ly), info in FLOWER_PART_LABELS:
        head, _, sub = name.partition("\n")
        if names is not None and head not in names:
            continue
        ink = (FEMALE_INK if sign == "\u2640" else MALE_INK if sign == "\u2642"
               else PETAL_INK)
        x0, y0 = px * scale, py * scale
        # the sign (in its colour) and the name side by side, a small line under them
        sg = canvas.create_text(0, 0, text=sign or " ", fill=ink, anchor="w",
                                font=("Segoe UI", 13, "bold") if sign else ("Segoe UI", 2),
                                tags=tag)
        nm = canvas.create_text(0, 0, text=head, fill=INK, anchor="w",
                                font=("Segoe UI", 11, "bold"), tags=tag)
        sb = (canvas.create_text(0, 0, text=sub, fill=MUTED, anchor="n",
                                 font=("Segoe UI", 9), tags=tag) if sub else None)
        b1, b2 = canvas.bbox(sg), canvas.bbox(nm)
        w1, w2 = b1[2] - b1[0], b2[2] - b2[0]
        tw = w1 + 3 + w2
        if sb is not None:
            bs = canvas.bbox(sb)
            tw = max(tw, bs[2] - bs[0])
        half = tw / 2 + pad + 3
        x1 = min(max(lx * scale, half), width - half)        # the whole box on the canvas
        y1 = min(max(ly * scale, 16), height - 16)
        hy = y1 - (7 if sb is not None else 0)
        left = x1 - (w1 + 3 + w2) / 2
        canvas.coords(sg, left, hy)
        canvas.coords(nm, left + w1 + 3, hy)
        if sb is not None:
            canvas.coords(sb, x1, hy + 9)
        parts = [i for i in (sg, nm, sb) if i is not None]
        bbs = [canvas.bbox(i) for i in parts]
        bx = (min(b[0] for b in bbs), min(b[1] for b in bbs),
              max(b[2] for b in bbs), max(b[3] for b in bbs))
        r = canvas.create_rectangle(bx[0] - pad, bx[1] - 2, bx[2] + pad, bx[3] + 2,
                                    fill=BG, outline=ink, tags=tag)
        l1 = canvas.create_line(x1, y1, x0, y0, fill="#ffffff", width=3, tags=tag)
        l2 = canvas.create_line(x1, y1, x0, y0, fill=INK, width=1, tags=tag)
        dot = canvas.create_oval(x0 - 3, y0 - 3, x0 + 3, y0 + 3, fill="#ffffff",
                                 outline=INK, tags=tag)
        for it in (l1, l2):
            canvas.tag_lower(it, r)
        for it in parts:
            canvas.tag_raise(it, r)
        out[head] = [l1, l2, dot, r] + parts
        boxes.append((r, head, sign, ink, info))
        if always is not None and head not in always:
            for it in out[head]:
                canvas.addtag_withtag(extra_tag, it)
    extras = bool(canvas.find_withtag(extra_tag))
    if extras:
        canvas.itemconfigure(extra_tag, state="hidden")
    _hover_info(canvas, boxes, width, height, tag,
                question=_question_button(canvas, scale, tag) if extras else None,
                extra_tag=extra_tag)
    return out


def _question_button(canvas, scale, tag):
    """The round »?« in the top left corner of the flower picture: the
    mouse on it shows the names of the other parts. Returns its middle
    and radius."""
    r = max(13, int(17 * scale))
    cx = cy = r + 10
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#ffffff",
                       outline=QUESTION_INK, width=2, tags=(tag, tag + "_q", tag + "_qring"))
    canvas.create_text(cx, cy + 1, text="?", fill=QUESTION_INK,
                       font=("Segoe UI", max(12, int(16 * scale)), "bold"),
                       tags=(tag, tag + "_q"))
    return cx, cy, r


def _hover_info(canvas, boxes, width, height, tag, question=None, extra_tag=None):
    """The mouse on a name: what the part is, in larger letters, in a
    box next to it (the dialogs draw their own cursor on the canvas, so
    the name is found by its place, not by canvas events). The mouse on
    the »?« (question: its middle and radius): the hidden names come up,
    and stay while the mouse is on »?« or on one of them (and a moment
    longer, to get from the one to the other)."""
    state = {"on": None, "extra": False, "hide_job": None}
    itag = tag + "_info"

    def is_shown(r):
        try:
            return canvas.itemcget(r, "state") != "hidden"
        except Exception:
            return False

    def set_extra(on):
        if state["hide_job"] is not None:
            try:
                canvas.after_cancel(state["hide_job"])
            except Exception:
                pass
            state["hide_job"] = None
        if on == state["extra"]:
            return
        state["extra"] = on
        try:
            canvas.itemconfigure(extra_tag, state="normal" if on else "hidden")
            canvas.itemconfigure(tag + "_qring", fill="#dce8f7" if on else "#ffffff")
            if on:
                canvas.tag_raise(extra_tag)
                canvas.tag_raise(itag)
                canvas.tag_raise("cursor_icon")
        except Exception:
            pass

    def hide_later():
        if state["extra"] and state["hide_job"] is None:
            def _go():
                state["hide_job"] = None
                set_extra(False)
            try:
                state["hide_job"] = canvas.after(700, _go)
            except Exception:
                pass

    def show(r, head, sign, ink, info):
        canvas.delete(itag)
        try:
            bx0, by0, bx1, by1 = canvas.coords(r)
        except Exception:
            return
        wrap = max(180, min(300, int(width * 0.45)))
        t = canvas.create_text(0, 0, text=f"{sign}  {head}: {info}" if sign else f"{head}: {info}",
                               width=wrap, anchor="nw", fill=INK,
                               font=("Segoe UI", 13), tags=itag)
        tb = canvas.bbox(t)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        x = min(max(4, (bx0 + bx1) / 2 - tw / 2), width - tw - 10)
        y = by1 + 6 if by1 + 6 + th + 12 <= height else by0 - 6 - th - 12
        canvas.coords(t, x + 6, y + 5)
        b = canvas.create_rectangle(x, y, x + tw + 12, y + th + 10, fill="#fffbea",
                                    outline=ink, width=2, tags=itag)
        canvas.tag_raise(b)
        canvas.tag_raise(t)

    def motion(event):
        hit = None
        on_q = False
        if question is not None:
            qx, qy, qr = question
            on_q = math.hypot(event.x - qx, event.y - qy) <= qr + 3
        for r, head, sign, ink, info in boxes:
            if not is_shown(r):
                continue
            try:
                bx0, by0, bx1, by1 = canvas.coords(r)
            except Exception:
                continue
            if bx0 - 2 <= event.x <= bx1 + 2 and by0 - 2 <= event.y <= by1 + 2:
                hit = (r, head, sign, ink, info)
                break
        if question is not None:
            on_extra = bool(hit) and extra_tag in canvas.gettags(hit[0])
            if on_q or on_extra:
                set_extra(True)
            else:
                hide_later()
        key = hit[1] if hit else None
        if key == state["on"]:
            return
        state["on"] = key
        if hit:
            show(*hit)
        else:
            canvas.delete(itag)

    try:
        canvas.bind("<Motion>", motion, add="+")
        canvas.bind("<Leave>", lambda e: (state.update(on=None), canvas.delete(itag),
                                          hide_later()), add="+")
    except Exception:
        pass


class EmasculationDialog(tk.Toplevel):
    """
    Interactive dialog for plant emasculation.
    
    Displays a flower image with 5 anthers that must be clicked to remove them.
    Only when all 5 anthers are removed does the emasculation complete.
    """
    
    def __init__(self, parent, flower_color="purple", callback=None, starting_removed=0,
                 title=None, heading=None, cancel_text=None, show_parts=True):
        """
        Initialize the emasculation dialog.
        
        Args:
            parent: Parent tkinter window
            flower_color: Color of the flower ("purple" or "white")
            callback: Function to call when the dialog closes:
                      callback(success: bool, anthers_removed: int).
                      success=True only when all anthers were removed;
                      anthers_removed is passed either way so a cancelled
                      attempt can be resumed later instead of losing
                      progress.
            starting_removed: How many anthers were already removed in a
                previous (cancelled) attempt on this same plant — those
                many anthers are created already-removed instead of the
                player having to redo them.
        """
        super().__init__(parent)
        # the names of the flower parts and the petals note: the tutorial only
        self._show_parts = bool(show_parts)
        self.configure(bg=BG)
        
        # Also used to collect pollen (take one or more anthers): then the
        # window has its own title/heading and "Done" instead of "Cancel".
        self._title_text = title or "Emasculation..."
        self._heading_text = heading or "Remove Anthers!"
        self._cancel_text = cancel_text or ("Done" if title else "Cancel")
        self.callback = callback
        self.flower_color = flower_color
        self.starting_removed = max(0, min(10, int(starting_removed or 0)))
        self.anthers_removed = self.starting_removed
        self.total_anthers = 10  # Changed from 5 to 10
        self.completed = False
        
        # Select correct flower image based on color (from icons folder)
        if flower_color == "white":
            self.flower_image_path = "icons/flower_white_emasculated.png"
        else:  # default to purple
            self.flower_image_path = "icons/flower_purple_emasculated.png"
        
        # Load tweezer cursor icon
        # the large forceps picture (the small pollen.png if it is missing)
        self.tweezer_cursor_path = ("icons/forceps_128x128.png"
                                    if os.path.exists("icons/forceps_128x128.png")
                                    else "icons/pollen.png")
        
        # Display scaling factor (0.5 = 50% size, 1.0 = 100% size)
        self.display_scale = 0.5  # Make everything 50% smaller
        
        # Configure window
        self.withdraw()   # hidden until fully built and positioned — see below
        self.title(self._title_text)
        self.transient(parent)
        self.resizable(False, False)
        
        # Create UI first (this sets self.canvas_width and self.canvas_height)
        self._create_widgets()
        
        # Center the window after widgets are created
        self.update_idletasks()
        # Calculate offset based on canvas size (which is now scaled)
        x_offset = max(250, self.canvas_width // 2 + 100)
        y_offset = max(250, self.canvas_height // 2 + 100)
        x = parent.winfo_x() + (parent.winfo_width() // 2) - x_offset
        y = parent.winfo_y() + (parent.winfo_height() // 2) - y_offset
        self.geometry(f"+{x}+{y}")

        # Only now become visible — avoids a flash at Tk's default
        # (top-left-ish) position before this repositioning takes effect.
        self.deiconify()
        self.lift()
        self.focus_force()
        self.grab_set()
        
        # Close button handler
        self.protocol("WM_DELETE_WINDOW", self._on_close)
    
    def _create_widgets(self):
        """Create the dialog widgets."""
        # Instructions
        instruction_frame = tk.Frame(self, bg=BG)
        instruction_frame.pack(fill="x", padx=10, pady=10)
        
        title_label = tk.Label(
            instruction_frame,
            text=self._heading_text,
            font=("Segoe UI", 16, "bold"),
            bg=BG, fg=INK
        )
        title_label.pack(pady=(0, 5))
        
        # Progress label
        self.progress_label = tk.Label(
            instruction_frame,
            text=f"Remaining: {self.total_anthers - self.starting_removed}",
            font=("Segoe UI", 14, "bold"),
            bg=BG,
            fg=CRIMSON
        )
        self.progress_label.pack(pady=(5, 0))
        
        # Canvas for flower image and anthers
        canvas_frame = tk.Frame(self, bg=BG)
        canvas_frame.pack(padx=20, pady=10)
        
        # Load flower image
        try:
            img = Image.open(self.flower_image_path)
            
            # Store original dimensions for coordinate scaling
            self.original_width = img.width
            self.original_height = img.height
            
            # Apply display scaling factor to make dialog smaller
            display_width = int(img.width * self.display_scale)
            display_height = int(img.height * self.display_scale)
            
            # Resize image
            img = img.resize((display_width, display_height), Image.Resampling.LANCZOS)
            print(f"Scaled from {self.original_width}x{self.original_height} to {display_width}x{display_height} (factor: {self.display_scale})")
            
            # Scale factor for coordinates
            self.scale_factor = self.display_scale
            
            self.flower_image = ImageTk.PhotoImage(img)
            self.canvas_width = display_width
            self.canvas_height = display_height
            
            print(f"Loaded flower image: {self.canvas_width}x{self.canvas_height} (scale: {self.scale_factor:.2f})")
        except Exception as e:
            print(f"Error loading flower image: {e}")
            self.flower_image = None
            self.canvas_width = int(600 * self.display_scale)
            self.canvas_height = int(600 * self.display_scale)
            self.original_width = 600
            self.original_height = 600
            self.scale_factor = self.display_scale
        
        self.canvas = Canvas(
            canvas_frame,
            width=self.canvas_width,
            height=self.canvas_height,
            bg="#000000",
            highlightthickness=0
        )
        self.canvas.pack()
        
        # Load custom tweezer cursor (the brush dialog has its own, see
        # BrushDialog._load_cursor)
        self._load_cursor()
        
        # Draw flower image first (at the back)
        if self.flower_image:
            self._flower_item = self.canvas.create_image(
                self.canvas_width // 2,
                self.canvas_height // 2,
                image=self.flower_image
            )
            print(f"Drew flower image at ({self.canvas_width // 2}, {self.canvas_height // 2})")
        
        # Create cursor icon overlay (initially hidden)
        if self.has_custom_cursor:
            self.cursor_icon = self.canvas.create_image(
                -100, -100,  # Start off-screen
                image=self.tweezer_cursor,
                tags="cursor_icon"
            )
            self.canvas.tag_raise(self.cursor_icon)  # Always on top
        else:
            self.cursor_icon = None
        
        # Create anthers AFTER flower so they're on top
        self._create_anthers()

        # the names of the main parts of the flower (the tutorial only)
        try:
            if not getattr(self, "_show_parts", True):
                raise StopIteration
            self._part_labels = draw_flower_labels(self.canvas, self.scale_factor,
                                                   self.canvas_width, self.canvas_height)
            # the names and their lines above everything (the anthers, the
            # pistil over the filaments), and pointing at a real anther / filament
            self.canvas.tag_raise("part_label")
            self._snap_part_labels()
            if self.cursor_icon:
                self.canvas.tag_raise(self.cursor_icon)
        except StopIteration:
            self._part_labels = {}
        except Exception as e:
            print(f"Could not draw the flower labels: {e}")
            self._part_labels = {}
        
        # Bind click event
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        bind_motion_coalesced(self, self._on_mouse_move)
        # the forceps close while the mouse button is held down
        self.canvas.bind("<ButtonPress-1>", lambda e: (setattr(self, "_last_ptr", (e.x, e.y)),
                                                       self._forceps_grip(True)), add="+")
        self.canvas.bind("<ButtonRelease-1>", lambda e: self._forceps_release(), add="+")
        
        # Set default cursor
        _set_cursor(self, "crosshair")
        
        if getattr(self, "_show_parts", True):
            tk.Label(self, text=FLOWER_SEXES_NOTE, font=("Segoe UI", 11, "bold"),
                     bg=BG, fg=INK, wraplength=max(260, self.canvas_width),
                     justify="center").pack(padx=20, pady=(0, 2))
            tk.Label(self, text=FLOWER_HOVER_HINT, font=("Segoe UI", 12, "italic"),
                     bg=BG, fg=MUTED, wraplength=max(260, self.canvas_width),
                     justify="center").pack(padx=20, pady=(0, 2))

        # Success message frame (pre-allocated, initially empty)
        self.success_frame = tk.Frame(self, bg=BG, height=0)
        self.success_frame.pack(fill="x", padx=10, pady=(5, 0))
        
        self.success_label = tk.Label(
            self.success_frame,
            text="",
            font=("Segoe UI", 14, "bold"),
            fg=OK_GREEN,
            bg=BG,
            pady=5
        )
        # Don't pack yet - will pack when needed
        
        # Button frame
        button_frame = tk.Frame(self, bg=BG)
        button_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        self.cancel_btn = _FlatButton(
            button_frame,
            text=self._cancel_text,
            command=self._on_cancel,
        )
        self.cancel_btn.pack(side="right", padx=5)
    
    def _load_cursor(self):
        try:
            cursor_img = Image.open(self.tweezer_cursor_path).convert("RGBA")
            # Constant size regardless of display scale (FORCEPS_PX)
            cursor_size = FORCEPS_PX
            cursor_img = cursor_img.resize((cursor_size, cursor_size), Image.Resampling.LANCZOS)
            self.tweezer_cursor = ImageTk.PhotoImage(cursor_img)
            self.tweezer_open = self.tweezer_cursor
            self._tip_open = brush_tip(cursor_img)
            self._tip = self._tip_open
            self.tweezer_closed = None
            self._tip_closed = self._tip_open
            if os.path.exists(FORCEPS_CLOSED_ICON):
                closed = Image.open(FORCEPS_CLOSED_ICON).convert("RGBA").resize(
                    (cursor_size, cursor_size), Image.Resampling.LANCZOS)
                self.tweezer_closed = ImageTk.PhotoImage(closed)
                self._tip_closed = brush_tip(closed)
            self.has_custom_cursor = True
        except Exception as e:
            print(f"Could not load custom cursor: {e}, using hand2 instead")
            self.has_custom_cursor = False
            self.tweezer_cursor = None

    def _create_anthers(self):
        """Create the 10 anthers using precise coordinates with slight randomization."""
        self.anthers = []
        
        # Original 5 anther coordinates from the reference image (original size)
        # Add slight jitter (±2-3 pixels) to make each flower unique
        import random
        
        base_anther_coords = [
            (437, 387),      # Anther 0
            (494.5, 395.5),  # Anther 1
            (510.5, 462.5),  # Anther 2
            (457.5, 447.5),  # Anther 3
            (420.5, 486.5),  # Anther 4
        ]
        
        # Apply slight random jitter to base positions (2-3 pixels)
        original_anther_coords = []
        for x, y in base_anther_coords:
            jitter_x = random.uniform(-3, 3)
            jitter_y = random.uniform(-3, 3)
            original_anther_coords.append((x + jitter_x, y + jitter_y))
        
        # Add 5 more anthers near the originals with random offsets
        additional_anthers = []
        for x, y in original_anther_coords:
            # Random offset: 16-32 pixels in random direction (spread out)
            offset_distance = random.uniform(12, 22)
            offset_angle = random.uniform(0, 2 * math.pi)
            # Add slight jitter to the offset too
            jitter_x = random.uniform(-2, 2)
            jitter_y = random.uniform(-2, 2)
            new_x = x + offset_distance * math.cos(offset_angle) + jitter_x
            new_y = y + offset_distance * math.sin(offset_angle) + jitter_y
            additional_anthers.append((new_x, new_y))
        
        # Combine all 10 anthers, spread a little further apart (round
        # the middle of the bunch)
        all_anther_coords = original_anther_coords + additional_anthers
        _mx = sum(p[0] for p in all_anther_coords) / len(all_anther_coords)
        _my = sum(p[1] for p in all_anther_coords) / len(all_anther_coords)
        all_anther_coords = [(_mx + (x - _mx) * ANTHER_SPREAD, _my + (y - _my) * ANTHER_SPREAD)
                             for x, y in all_anther_coords]
        
        # Scale coordinates if image was resized
        scaled_coords = [
            (x * self.scale_factor, y * self.scale_factor) 
            for x, y in all_anther_coords
        ]
        
        # Where each filament starts: spread along the underside of the
        # ovary, behind the pistil (see filament_bases, pistil_overlay)
        # the free stamen's anther: higher up, a little apart
        self._free_stamen = free_filament(scaled_coords)
        if self._free_stamen is not None:
            import random as _r
            scaled_coords[self._free_stamen] = (
                (FREE_ANTHER[0] + _r.uniform(-3, 3)) * self.scale_factor,
                (FREE_ANTHER[1] + _r.uniform(-3, 3)) * self.scale_factor)
        self._behind = filaments_behind(len(scaled_coords), self._free_stamen)
        paths = stamen_paths(scaled_coords, self.scale_factor, self._free_stamen, self._behind)
        
        # Anther dimensions
        anther_width = int(32 * self.scale_factor)
        anther_height = int(24 * self.scale_factor)
        click_tolerance = int(25 * self.scale_factor)
        
        # Store scaled tolerance for click detection
        self.click_tolerance = click_tolerance
        self.total_anthers = 10  # Update total count
        
        
        # Create 10 anthers at precise locations
        for i, (x, y) in enumerate(scaled_coords):
            is_additional = i >= 5  # Anthers 5-9 are the additional ones
            pts = paths[i]
            ctrl_x, ctrl_y = pts[-2]
            
            # The filament: a pale, slender stalk with a darker edge (as in
            # a botanical drawing; it was a thick black line), from the base
            # of the ovary (see stamen_paths)
            stalk_edge, stalk = filament_path(self.canvas, pts, self.scale_factor,
                                              thin=is_additional and i != self._free_stamen)
            
            # The anther: an oblong head of two pollen sacs, lying along
            # the end of its filament (from the control point to the tip)
            ang = math.atan2(y - ctrl_y, x - ctrl_x)
            anther, _pollen = anther_shape(self.canvas, x, y, ang, self.scale_factor,
                                           tags=f"anther_{i}",
                                           pollen_tags=f"anther_{i}_pollen")
            self.canvas.tag_raise(anther)
            for _p in _pollen:
                self.canvas.tag_raise(_p)
            
            # Store anther data
            self.anthers.append({
                "id": i,
                "body": anther,
                "stalk": stalk,
                "stalk_edge": stalk_edge,
                "_fil_spots": filament_spots(pts),
                "x": x,
                "y": y,
                "removed": False
            })

            # If this anther was already removed in a previous (cancelled)
            # attempt on this plant, show it gone immediately instead of
            # making the player redo it.
            if i < self.starting_removed:
                self.anthers[-1]["removed"] = True
                self.canvas.delete(anther)
                self.canvas.delete(stalk)
                self.canvas.delete(stalk_edge)
                self.canvas.delete(f"anther_{i}_pollen")

        # The pistil (and calyx) over the filaments: they start behind it
        try:
            ov = pistil_overlay(self.flower_image_path, (self.canvas_width, self.canvas_height))
            if ov is not None:
                self._pistil_photo = ImageTk.PhotoImage(ov)
                self._pistil_item = self.canvas.create_image(
                    self.canvas_width // 2, self.canvas_height // 2, image=self._pistil_photo)
                # (most filaments lie in front of the ovary and style, from its
                # base; a few run behind them)
                _behind = getattr(self, "_behind", set())
                for a in self.anthers:
                    if (a["id"] not in _behind and a["id"] != self._free_stamen
                            and not a["removed"]):     # (the free one: under the calyx)
                        self.canvas.tag_raise(a["stalk_edge"])
                        self.canvas.tag_raise(a["stalk"])
                # the calyx over the starts of all filaments
                cx_ = calyx_overlay(self.flower_image_path,
                                    (self.canvas_width, self.canvas_height), self.scale_factor)
                if cx_ is not None:
                    self._calyx_photo = ImageTk.PhotoImage(cx_)
                    self.canvas.create_image(self.canvas_width // 2, self.canvas_height // 2,
                                             image=self._calyx_photo)
                for a in self.anthers:
                    if not a["removed"]:
                        self.canvas.tag_raise(a["body"])
                        self.canvas.tag_raise(f"anther_{a['id']}_pollen")
        except Exception as e:
            print(f"Could not lay the pistil over the filaments: {e}")
        print(f"Created {len(self.anthers)} anthers (5 original + 5 additional)")
        
        # Ensure cursor icon is always on top
        if self.has_custom_cursor and self.cursor_icon:
            self.canvas.tag_raise(self.cursor_icon)
    
    def _on_mouse_move(self, event):
        """Handle mouse movement to show hover effects."""
        if self.completed:
            return
        
        # Check if hovering over an anther
        hovering = False
        near = False
        for anther in self.anthers:
            if anther["removed"]:
                continue
            
            dx = event.x - anther["x"]
            dy = event.y - anther["y"]
            distance = math.sqrt(dx * dx + dy * dy)
            
            # the forceps already show in a wider area around the anthers;
            # picking (highlight + click) still needs the anther itself
            if distance < self.click_tolerance * 3.0:
                near = True
            if distance < self.click_tolerance:  # Use scaled tolerance
                hovering = True
                # Highlight the anther with thicker bright orange outline
                _icfg(self, anther["body"], outline="#ff6600", width=max(5, int(6 * self.scale_factor)))
            else:
                # Reset to normal orange outline
                outline_width = max(4, int(5 * self.scale_factor))
                _icfg(self, anther["body"], outline="#ff8c00", width=outline_width)
        
        # Update cursor (the closed forceps stay in view while they are
        # closed — no crosshair in between)
        if hovering or near or getattr(self, "_forceps_closed", False):
            if self.has_custom_cursor and self.cursor_icon:
                # Show custom tweezer cursor icon at mouse position
                # bottom-left corner (the tips) on the mouse point
                if not getattr(self, "_brush_tip", None):
                    self._last_ptr = (event.x, event.y)
                    self._place_forceps()
                else:
                    _coords(self, self.cursor_icon, event.x, event.y)
                _icfg(self, self.cursor_icon, state='normal')
                # Hide system cursor
                _set_cursor(self, "none")
            else:
                # Fallback to hand cursor
                _set_cursor(self, "hand2")
        else:
            if self.has_custom_cursor and self.cursor_icon:
                # Hide custom cursor icon
                _icfg(self, self.cursor_icon, state='hidden')
                # Show crosshair
                _set_cursor(self, "crosshair")
            else:
                _set_cursor(self, "crosshair")
    
    def _place_forceps(self):
        """The forceps' tip exactly on the mouse point (open or closed
        picture: each has its own tip position)."""
        ptr = getattr(self, "_last_ptr", None)
        if ptr is None or not getattr(self, "cursor_icon", None):
            return
        tx, ty = getattr(self, "_tip", (0, FORCEPS_PX - 1))
        _icfg(self, self.cursor_icon, anchor="nw")
        _coords(self, self.cursor_icon, ptr[0] - tx - FORCEPS_TIP_DX,
                ptr[1] - ty + FORCEPS_TIP_DY)

    FORCEPS_CLOSED_MIN_MS = 150     # the forceps stay closed at least this long

    def _forceps_release(self):
        """Mouse button up: the forceps open again — but only once they
        have been closed for at least FORCEPS_CLOSED_MIN_MS."""
        import time as _t
        held = (_t.monotonic() - getattr(self, "_grip_t", 0.0)) * 1000.0
        wait = max(0, int(self.FORCEPS_CLOSED_MIN_MS - held))
        job = getattr(self, "_grip_job", None)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        if wait <= 0:
            self._grip_job = None
            self._forceps_grip(False)
        else:
            self._grip_job = self.after(wait, lambda: (setattr(self, "_grip_job", None),
                                                       self._forceps_grip(False)))

    def _forceps_grip(self, closed):
        """Closed forceps while the button is pressed, open again after."""
        if closed:
            import time as _t
            self._grip_t = _t.monotonic()
            job = getattr(self, "_grip_job", None)
            if job is not None:              # pressed again before it opened
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
                self._grip_job = None
        img = (getattr(self, "tweezer_closed", None) if closed
               else getattr(self, "tweezer_open", None))
        if img is None or not getattr(self, "cursor_icon", None):
            return
        try:
            self._forceps_closed = bool(closed)
            self._tip = (getattr(self, "_tip_closed", None) if closed
                         else getattr(self, "_tip_open", None)) or (0, FORCEPS_PX - 1)
            _icfg(self, self.cursor_icon, image=img)
            self._place_forceps()
            if closed:
                _icfg(self, self.cursor_icon, state="normal")
                _set_cursor(self, "none")
            else:
                # open again: show what the mouse is over now (forceps over
                # an anther, otherwise the crosshair)
                ptr = getattr(self, "_last_ptr", None)
                if ptr is not None:
                    self._on_mouse_move(type("E", (), {"x": ptr[0], "y": ptr[1]})())
        except Exception:
            pass

    def _on_canvas_click(self, event):
        """Handle click on canvas to check if an anther was clicked."""
        if self.completed:
            return
        
        # Check each anther
        for anther in self.anthers:
            if anther["removed"]:
                continue
            
            # Check if click is within anther bounds
            dx = event.x - anther["x"]
            dy = event.y - anther["y"]
            distance = math.sqrt(dx * dx + dy * dy)
            
            if distance < self.click_tolerance:  # Use scaled tolerance
                self._remove_anther(anther)
                print(f"Clicked anther {anther['id']} at ({event.x}, {event.y})")
                break
    
    def _part_spots(self, name, anther):
        """Where on a still-present anther the »Anthers« / »Filaments«
        name may point: the anther itself, or points along its stalk."""
        if name == "Anthers":
            return [(anther["x"], anther["y"])]
        if anther.get("_fil_spots"):
            return list(anther["_fil_spots"])
        try:
            xy = self.canvas.coords(anther["stalk"]) or anther.get("_stalk_xy") or []
            x0, y0, cx_, cy_, x2, y2 = xy[:6]
        except Exception:
            return []
        # (the stalk is a smoothed line through one control point: a
        # quadratic curve)
        out = []
        for t in (0.5, 0.6, 0.7):            # (its start lies behind the pistil)
            u = 1 - t
            out.append((u * u * x0 + 2 * u * t * cx_ + t * t * x2,
                        u * u * y0 + 2 * u * t * cy_ + t * t * y2))
        return out

    def _snap_part_labels(self):
        """At the start: the »Anthers« and »Filaments« lines end on a real
        anther / filament (the anthers lie a little differently each time),
        the one nearest to where the name would point."""
        labels = getattr(self, "_part_labels", None) or {}
        for name in ("Anthers", "Filaments"):
            items = labels.get(name)
            if not items:
                continue
            l1, l2, dot = items[0], items[1], items[2]
            try:
                x1, y1, x0, y0 = self.canvas.coords(l1)
            except Exception:
                continue
            spots = [p for a in getattr(self, "anthers", []) if not a.get("removed")
                     for p in self._part_spots(name, a)]
            if not spots:
                continue
            nx, ny = min(spots, key=lambda p: math.hypot(p[0] - x0, p[1] - y0))
            self.canvas.coords(l1, x1, y1, nx, ny)
            self.canvas.coords(l2, x1, y1, nx, ny)
            self.canvas.coords(dot, nx - 3, ny - 3, nx + 3, ny + 3)

    def _repoint_part_labels(self, gone=None):
        """After an anther has been removed: if the »Anthers« or
        »Filaments« name pointed at it, its leader line moves to the
        nearest part still there (or the name goes when none is left)."""
        labels = getattr(self, "_part_labels", None) or {}
        left = [a for a in getattr(self, "anthers", []) if not a.get("removed")]
        for name, near in (("Anthers", self.click_tolerance * 0.8),
                           ("Filaments", 6 * self.scale_factor + 3)):
            items = labels.get(name)
            if not items:
                continue
            l1, l2, dot = items[0], items[1], items[2]
            try:
                x1, y1, x0, y0 = self.canvas.coords(l1)
            except Exception:
                continue
            spots = [p for a in left for p in self._part_spots(name, a)]
            if not spots:
                for it in items:
                    try:
                        self.canvas.delete(it)
                    except Exception:
                        pass
                labels.pop(name, None)
                continue
            best = min(spots, key=lambda p: math.hypot(p[0] - x0, p[1] - y0))
            # (did it point at the part just removed? then it moves in any
            # case, even with another one close by)
            on_gone = False
            if gone is not None:
                try:
                    on_gone = any(math.hypot(p[0] - x0, p[1] - y0) <= near
                                  for p in self._part_spots(name, gone))
                except Exception:
                    on_gone = False
            if not on_gone and math.hypot(best[0] - x0, best[1] - y0) <= near:
                continue                          # (still on a part that is there)
            nx, ny = best
            try:
                self.canvas.coords(l1, x1, y1, nx, ny)
                self.canvas.coords(l2, x1, y1, nx, ny)
                self.canvas.coords(dot, nx - 3, ny - 3, nx + 3, ny + 3)
            except Exception:
                pass

    def _remove_anther(self, anther):
        """Remove an anther from the flower."""
        # Mark as removed
        anther["removed"] = True
        self.anthers_removed += 1
        
        # Animate removal with color fade
        def fade_out(step=0):
            if step == 0:
                # Flash red briefly
                self.canvas.itemconfig(anther["body"], fill="#ff4444", outline="#cc0000")
            elif step == 1:
                # Fade to gray
                self.canvas.itemconfig(anther["body"], fill="#888888", outline="#666666")
            elif step == 2:
                # Final fade
                self.canvas.itemconfig(anther["body"], fill="#444444", outline="#333333")
            elif step == 3:
                # Delete anther, stalk, and pollen (the stalk's line kept
                # for _part_spots: where the »Filaments« name pointed)
                try:
                    anther["_stalk_xy"] = list(self.canvas.coords(anther["stalk"]))
                except Exception:
                    pass
                self.canvas.delete(anther["body"])
                self.canvas.delete(anther["stalk"])
                if anther.get("stalk_edge"):
                    self.canvas.delete(anther["stalk_edge"])
                # Delete pollen dots by tag
                self.canvas.delete(f"anther_{anther['id']}_pollen")
                self._repoint_part_labels(anther)
                return
            
            self.canvas.after(80, lambda: fade_out(step + 1))
        
        fade_out()
        
        # Update progress
        remaining = self.total_anthers - self.anthers_removed
        self.progress_label.config(text=f"Anthers remaining: {remaining}")
        
        if remaining == 0:
            self.progress_label.config(
                text="✓ All anthers removed!",
                fg="#2e7d32"
            )
            self.canvas.after(300, self._complete_emasculation)
    
    def _complete_emasculation(self):
        """Complete the emasculation procedure."""
        self.completed = True
        
        # Show success message in pre-allocated frame
        self.success_label.config(
            text="Success!"
        )
        self.success_label.pack(fill="x")
        
        # Change cancel button to close
        self.cancel_btn.config(text="Close", command=self._on_complete)
        
        # Auto-close after 2 seconds
        self.after(500, self._on_complete)
    
    def _on_complete(self):
        """Handle successful completion."""
        if self.callback:
            self.callback(True, self.anthers_removed)
        self.destroy()
    
    def _on_cancel(self):
        """Handle cancellation — reports how many anthers were removed so
        far, so the next attempt on this plant can resume instead of
        starting over."""
        if self.callback:
            self.callback(False, self.anthers_removed)
        self.destroy()
    
    def _on_close(self):
        """Handle window close button."""
        self._on_cancel()


# ============================================================================
# Collecting pollen with a camel-hair brush (no anthers are removed)
# ============================================================================
# the camel-hair brush (high-quality picture; the older small one if missing)
BRUSH_ICONS = ("icons/brush_128x128.png", "icons/pollinate_64.png")
BRUSH_ICON = BRUSH_ICONS[0]
BRUSH_TOUCHES = 5
HOVER_TOUCH_FRAC = 0.7       # the brush tip this close to an anther touches it               # different anthers to touch for one brush
BRUSH_PX = 256                  # brush cursor size on the flower
POLLEN_YELLOW = (236, 196, 38)


def _fallback_brush(px=64):
    """A simple drawn brush (if pollinate_64.png is missing): wooden handle
    from the top right, bristles ending in a tip at the bottom left."""
    from PIL import ImageDraw
    im = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = px / 64.0
    d.line([(60 * k, 4 * k), (26 * k, 38 * k)], fill=(140, 92, 48, 255), width=int(7 * k))
    d.polygon([(30 * k, 30 * k), (36 * k, 36 * k), (24 * k, 46 * k), (18 * k, 40 * k)],
              fill=(170, 170, 170, 255), outline=(60, 60, 60, 255))
    d.polygon([(18 * k, 40 * k), (24 * k, 46 * k), (6 * k, 60 * k), (3 * k, 58 * k)],
              fill=(120, 84, 52, 255), outline=(50, 34, 20, 255))
    return im


def brush_image(px=64, yellow=0.0):
    """The brush picture (pollinate_64.png) at px pixels, its tip tinted
    pollen-yellow by `yellow` (0..1). Returns (PIL image, tip (x, y))."""
    im = None
    for path in BRUSH_ICONS:                 # looked up now, not at import
        try:
            im = Image.open(path).convert("RGBA")
            break
        except Exception:
            continue
    if im is None:
        im = _fallback_brush()
    im = im.resize((px, px), Image.Resampling.LANCZOS)
    tip = brush_tip(im)
    if yellow > 0:
        im = im.copy()
        pix = im.load()
        r = px * 0.22                 # the bristles (bottom-left part of the picture)
        tx, ty = tip
        for y in range(px):
            for x in range(px):
                cr, cg, cb, ca = pix[x, y]
                if ca < 20:
                    continue
                dd = math.hypot(x - tx, y - ty)
                if dd > r:
                    continue
                t = yellow * (1.0 - dd / r) ** 0.6
                pix[x, y] = (int(cr + (POLLEN_YELLOW[0] - cr) * t),
                             int(cg + (POLLEN_YELLOW[1] - cg) * t),
                             int(cb + (POLLEN_YELLOW[2] - cb) * t), ca)
    return im, tip


def brush_tip(im):
    """The brush's tip: the visible pixel furthest towards the bottom
    left (brushes are drawn diagonally, bristles at the bottom left)."""
    a = im.getchannel("A")
    w, h = im.size
    best, tip = None, (0, h - 1)
    px = a.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] > 60:
                v = x - y
                if best is None or v < best:
                    best, tip = v, (x, y)
    return tip


class BrushDialog(EmasculationDialog):
    """Collect pollen: touch the tips of five different anthers of this
    flower with a camel-hair brush. Nothing is removed — the anthers stay
    on the flower; the brush tip turns more yellow with every anther.
    callback(success, anthers_touched)."""

    def __init__(self, parent, flower_color="purple", callback=None, show_parts=True,
                 hold=None):
        """hold: a callable; while it returns True the brush is not handed
        over yet (the tutorial: Abbot Cyril is still explaining)."""
        self.touched = set()
        self._hold = hold
        super().__init__(parent, flower_color, callback, starting_removed=0,
                         title="Collect pollen",
                         heading="Brush over the tips of five anthers",
                         cancel_text="Cancel", show_parts=show_parts)
        self.progress_label.config(text=f"Anthers touched: 0 / {BRUSH_TOUCHES}", fg=MUTED)
        self._held = False
        self._watch_hold()

    def _is_held(self):
        try:
            return bool(self._hold and self._hold())
        except Exception:
            return False

    def _watch_hold(self):
        """While held: no brush yet, a note instead of the count."""
        held = self._is_held()
        if held != self._held:
            self._held = held
            if held:
                self.progress_label.config(text="Listen to Abbot Cyril first \u2026", fg=MUTED)
                if getattr(self, "cursor_icon", None):
                    _icfg(self, self.cursor_icon, state="hidden")
                _set_cursor(self, "arrow")
            else:
                self.progress_label.config(text=f"Anthers touched: {len(self.touched)} / "
                                                f"{BRUSH_TOUCHES}", fg=MUTED)
        if held:
            try:
                self.after(200, self._watch_hold)
            except Exception:
                pass

    # -- the brush as the mouse cursor ------------------------------------
    def _load_cursor(self):
        try:
            self._brush_level = 0.0
            self._set_brush(0.0)
            self.has_custom_cursor = True
        except Exception as e:
            print(f"Could not load the brush: {e}")
            self.has_custom_cursor = False
            self.tweezer_cursor = None

    def _set_brush(self, yellow):
        im, tip = brush_image(BRUSH_PX, yellow)
        self._brush_tip = tip
        self.tweezer_cursor = ImageTk.PhotoImage(im)
        if getattr(self, "cursor_icon", None):
            try:
                _icfg(self, self.cursor_icon, image=self.tweezer_cursor, anchor="nw")
            except Exception:
                pass

    def _on_mouse_move(self, event):
        if not (self.has_custom_cursor and self.cursor_icon):
            return
        if getattr(self, "_held", False):
            return                                  # (not handed over yet)
        tx, ty = getattr(self, "_brush_tip", (0, BRUSH_PX))
        # the brush follows the mouse with its tip exactly on the pointer
        _icfg(self, self.cursor_icon, anchor="nw", state="normal")
        _coords(self, self.cursor_icon, event.x - tx, event.y - ty)
        if not getattr(self, "_cursor_on_top", False):
            self.canvas.tag_raise(self.cursor_icon)
            self._cursor_on_top = True
        _set_cursor(self, "none")
        if self.completed:
            return
        # moving the brush tip over an anther is enough (no click needed) —
        # along the whole way since the last handled mouse position
        hits = []
        for anther in self.anthers:
            d = math.hypot(event.x - anther["x"], event.y - anther["y"])
            dpath = path_dist(anther["x"], anther["y"], event)
            near = d < self.click_tolerance and anther["id"] not in self.touched
            if (anther["id"] not in self.touched
                    and dpath < self.click_tolerance * HOVER_TOUCH_FRAC):
                hits.append(anther)
            _icfg(self, anther["body"], outline="#ff6600" if near else "#ff8c00",
                  width=max(5, int(6 * self.scale_factor)) if near
                  else max(4, int(5 * self.scale_factor)))
        for hit in hits:
            if not self.completed:
                self._touch_anther(hit)

    # -- touching an anther -------------------------------------------------
    def _on_canvas_click(self, event):
        if self.completed or getattr(self, "_held", False):
            return
        for anther in self.anthers:
            if anther["id"] in self.touched:
                continue
            if math.hypot(event.x - anther["x"], event.y - anther["y"]) < self.click_tolerance:
                self._touch_anther(anther)
                break

    def _touch_anther(self, anther):
        self.touched.add(anther["id"])
        # a little pollen came off: the anther's yellow dot pales
        try:
            self.canvas.itemconfig(f"anther_{anther['id']}_pollen", fill="#fff4c2")
        except Exception:
            pass
        n = len(self.touched)
        self._set_brush(min(1.0, n / float(BRUSH_TOUCHES)))
        if n < BRUSH_TOUCHES:
            self.progress_label.config(text=f"Anthers touched: {n} / {BRUSH_TOUCHES}", fg=MUTED)
            return
        self.completed = True
        self.progress_label.config(text=f"Anthers touched: {n} / {BRUSH_TOUCHES}", fg=OK_GREEN)
        self.success_label.config(text="Camel-hair brush prepared for pollination.")
        self.success_label.pack(fill="x")
        self.cancel_btn.config(text="Close", command=self._on_complete)
        self.after(1400, self._on_complete)

    def _on_complete(self):
        if self.callback:
            self.callback(True, len(self.touched))
        self.destroy()

    def _on_cancel(self):
        if self.callback:
            self.callback(False, len(self.touched))
        self.destroy()

