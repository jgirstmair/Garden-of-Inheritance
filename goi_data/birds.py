"""
Birds — Garden of Inheritance
=============================
Now and then a bird comes down into the garden: it flies in, lands on a
plot, hops about from plot to plot, pecks at the ground, looks around and
flies off again. Only at slow game speeds (real time up to about one game
hour per real minute), in daylight, without rain, and only while the
plots are on screen — at faster speeds a visit would be over in a blink.

The birds are drawn here (no picture files): a few poses per species,
facing right and mirrored for left, drawn once at the plot size and kept.
For now: the crow (Corvus — the carrion crow / rook of the fields around
Brno). More species can be added to SPECIES.

Every plot is its own canvas, so a bird is drawn on every plot its picture
overlaps (as the wildlife module does), and it moves across plot borders
in one piece. It always stays in front of the plants.
"""

import logging
import math
import random

try:
    from PIL import Image, ImageDraw, ImageTk
    _PIL = True
except Exception:
    _PIL = False

log = logging.getLogger("Birds")

# When: game speeds of at least this many real seconds per game hour
# (Real Time is 3600; the speed slider goes up to 120).
BIRDS_MIN_SECS = 60.0
CHECK_MS = 4000                 # how often a visit is considered
VISIT_CHANCE = 0.06             # per check: about one visit every minute or so
STAY_S = (25, 60)               # how long a visit lasts (real seconds): a usual one
# visits of every length: short, usual and long ones (real seconds, weight)
STAY_KINDS = (((8, 20), 0.35), ((25, 60), 0.45), ((70, 150), 0.20))
LINE_HOP_CHANCE = 0.14          # per choice: hop in a straight line over 2-4 plots
WORM_CHANCE = 0.45              # per choice, with a worm up on the plots: go for it


def _visit_length():
    r, acc = random.random(), 0.0
    for rng, w in STAY_KINDS:
        acc += w
        if r < acc:
            return random.uniform(*rng)
    return random.uniform(*STAY_S)
TARGET_STAY_S = (8, 16)         # a visit for a sown pea: soon off to it
STEP_MS = 40                    # animation step while moving (~25 fps)

# The crow's call (sounds/crow_caw*.ogg): now and then, never two at once
CAW_GAP_S = 1.4                 # at least this long between two caws (a whole flock)
CAW_VOLUME = 0.8                # of the sound-effects volume

# ---------------------------------------------------------------------------
# Drawing the birds
# ---------------------------------------------------------------------------
# A pose is drawn in a 48 x 36 box (facing right, feet at y = 34) at 4x,
# then scaled to the plot: about a third of a plot wide (a crow is ~45 cm).
BOX_W, BOX_H = 52, 46
_OFF_X, _OFF_Y = 2, 10           # (room above for raised wings)
FEET_Y = 34 + _OFF_Y

CROW = {
    "body": (36, 36, 44, 255),
    "back": (30, 30, 38, 255),
    "gloss": (78, 82, 108, 255),
    "wing": (24, 24, 31, 255),
    "edge": (60, 62, 82, 255),
    "beak": (44, 44, 48, 255),
    "eye": (14, 12, 12, 255),
    "leg": (40, 38, 40, 255),
}
SPECIES = {"crow": CROW}

POSES = ("stand", "look", "peck", "crouch", "hop", "glide", "flap_up", "flap_down", "land")
FLAP_MS = 110                   # one wing beat half (down or up): ~4.5 beats a second


# poses in the air (above every plant); the others are on the ground
AIR_POSES = ("glide", "flap_up", "flap_down")


def _rot(px, py, cx, cy, a):
    ca, sa = math.cos(a), math.sin(a)
    return (cx + (px - cx) * ca - (py - cy) * sa, cy + (px - cx) * sa + (py - cy) * ca)


def _ellipse_pts(cx, cy, rx, ry, a=0.0, n=28):
    return [_rot(cx + math.cos(2 * math.pi * i / n) * rx, cy + math.sin(2 * math.pi * i / n) * ry,
                 cx, cy, a) for i in range(n)]


def _wing(d, P, sh, ang, length, width, col, edge, K):
    """A spread wing from shoulder `sh` towards angle `ang` (radians, screen:
    0 right, -pi/2 up): a broad wing with the crow's fingered tips."""
    ux, uy = math.cos(ang), math.sin(ang)          # along the wing
    # the trailing edge lies to the back (towards the tail, -x)
    nx, ny = -uy, ux
    if nx > 0:
        nx, ny = -nx, -ny
    lead = [(sh[0] + ux * length * f, sh[1] + uy * length * f) for f in (0.0, 0.55, 0.9)]
    tip = (sh[0] + ux * length, sh[1] + uy * length)
    pts = lead + [tip]
    # fingers along the tip's trailing side
    for k in range(4):
        f = 0.98 - k * 0.09
        w_ = width * (0.45 + 0.14 * k)
        base = (sh[0] + ux * length * f, sh[1] + uy * length * f)
        pts.append((base[0] + nx * w_ + ux * 2.2, base[1] + ny * w_ + uy * 2.2))
        pts.append((base[0] + nx * (w_ * 0.9) - ux * 0.6, base[1] + ny * (w_ * 0.9) - uy * 0.6))
    pts.append((sh[0] + ux * length * 0.35 + nx * width, sh[1] + uy * length * 0.35 + ny * width))
    pts.append((sh[0] + nx * width * 0.7, sh[1] + ny * width * 0.7))
    d.polygon(P(pts), fill=col)
    for k in range(3):                              # a few feather lines
        f = 0.45 + k * 0.15
        a_ = (sh[0] + ux * length * f, sh[1] + uy * length * f)
        d.line(P([a_, (a_[0] + nx * width * 0.75, a_[1] + ny * width * 0.75)]),
               fill=edge, width=max(1, K // 2))


PEA_COLOURS = {"yellow": ((226, 190, 64, 255), (150, 118, 30, 255)),
               "green": ((128, 160, 70, 255), (74, 100, 38, 255))}


def _draw_pose(pose, pal, K=4, pea=None):
    """The bird in `pose`, facing right: RGBA, BOX_W x BOX_H at K x.
    pea: "yellow" / "green" — a pea held in the beak."""
    im = Image.new("RGBA", (BOX_W * K, BOX_H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def P(pts):
        return [((x + _OFF_X) * K, (y + _OFF_Y) * K) for x, y in pts]

    GROUND = 34

    # -- the pose's parameters
    air = pose in ("hop", "glide", "flap_up", "flap_down", "land")
    tilt = {"peck": 0.42, "crouch": 0.10, "flap_up": 0.05, "flap_down": 0.05,
            "glide": 0.06, "land": -0.30, "hop": -0.05}.get(pose, -0.22)   # body angle (head up < 0)
    drop = {"crouch": 3.0, "peck": 2.0}.get(pose, 0.0)
    lift = {"hop": 0.0, "glide": -2.0, "flap_up": -2.0, "flap_down": -2.0, "land": -1.0}.get(pose, 0.0)
    bcx, bcy = 19.0, 20.0 + drop + lift                          # body centre

    # ground shadow (only standing on the ground)
    if not air:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse(P([(9, GROUND - 1.4), (29, GROUND + 1.6)]), fill=(20, 24, 10, 70))
        im.alpha_composite(sh)
        d = ImageDraw.Draw(im)

    # -- legs
    hip1, hip2 = _rot(17, 25, bcx, bcy, tilt), _rot(21, 25, bcx, bcy, tilt)
    if pose in ("hop", "glide", "flap_up", "flap_down"):        # tucked under
        for hx, hy in (hip1, hip2):
            d.line(P([(hx, hy), (hx - 3, hy + 3), (hx - 5, hy + 3.5)]), fill=pal["leg"], width=K)
    elif pose == "land":                                        # reaching for the ground
        for hx, hy in (hip1, hip2):
            d.line(P([(hx, hy), (hx + 2.5, hy + 6), (hx + 5, hy + 6.6)]), fill=pal["leg"], width=K)
    else:
        kneel = 2.0 if pose == "crouch" else 0.0
        for k, (hx, hy) in enumerate((hip1, hip2)):
            fx = hx + (-1.0 if k == 0 else 1.5)
            d.line(P([(hx, hy), (fx - kneel * 0.6, (hy + GROUND) / 2 + kneel * 0.3), (fx, GROUND)]),
                   fill=pal["leg"], width=K)
            d.line(P([(fx - 1.5, GROUND), (fx + 3.2, GROUND)]), fill=pal["leg"], width=K)

    # -- wing behind the body (the far one, in flight)
    shoulder = _rot(21, 15.5, bcx, bcy, tilt)
    far = (shoulder[0] + 2.5, shoulder[1] - 0.5)
    if pose == "flap_up":
        _wing(d, P, far, -math.pi / 2 + 0.2, 19, 8.5, pal["back"], pal["back"], K)
    elif pose == "flap_down":
        _wing(d, P, far, math.pi / 2 - 0.35, 14, 7.5, pal["back"], pal["back"], K)
    elif pose == "land":
        _wing(d, P, far, -math.pi / 2 + 0.5, 18, 8.5, pal["back"], pal["back"], K)
    elif pose == "glide":                                       # spread, a little raised
        _wing(d, P, far, -math.pi / 2 - 0.95, 15, 6.5, pal["back"], pal["back"], K)

    # -- tail
    tail_root = _rot(10, 21, bcx, bcy, tilt)
    # the tail points back (a little down when standing, fanned when landing)
    t_ang = math.pi - {"stand": 0.42, "look": 0.42, "crouch": 0.3, "peck": 0.05,
                       "land": 0.75, "glide": 0.05}.get(pose, 0.12) + tilt * 0.5
    tl = 10.0
    spread = 0.30 if pose == "land" else 0.14
    tx1 = (tail_root[0] + math.cos(t_ang - spread) * tl, tail_root[1] + math.sin(t_ang - spread) * tl)
    tx2 = (tail_root[0] + math.cos(t_ang + spread) * tl, tail_root[1] + math.sin(t_ang + spread) * tl)
    side_x, side_y = -math.sin(t_ang) * 2.4, math.cos(t_ang) * 2.4
    d.polygon(P([(tail_root[0] - side_x, tail_root[1] - side_y), tx1, tx2,
                 (tail_root[0] + side_x, tail_root[1] + side_y)]), fill=pal["wing"])

    # -- body
    d.polygon(P(_ellipse_pts(bcx, bcy, 10.5, 6.8, tilt)), fill=pal["body"])
    # gloss along the back
    d.polygon(P(_ellipse_pts(bcx + 0.5, bcy - 3.5, 7.5, 2.0, tilt)), fill=pal["gloss"])

    # -- head (and neck)
    if pose == "peck":
        hc = (bcx + 10.5, bcy + 6.5)
    elif pose == "land":
        hc = (bcx + 9.0, bcy - 6.5)
    elif pose in ("flap_up", "flap_down", "hop", "glide"):
        hc = (bcx + 11.0, bcy - 3.5)
    elif pose == "look":
        hc = (bcx + 8.0, bcy - 9.5)
    else:
        hc = (bcx + 8.5, bcy - 8.0)
    neck = ((bcx + hc[0] * 2) / 3 + 1, (bcy + hc[1] * 2) / 3)
    d.polygon(P(_ellipse_pts(neck[0], neck[1], 4.6, 4.2, 0.0)), fill=pal["body"])
    d.ellipse(P([(hc[0] - 4.6, hc[1] - 4.2), (hc[0] + 4.6, hc[1] + 4.2)]), fill=pal["body"])
    d.ellipse(P([(hc[0] - 3.4, hc[1] - 4.0), (hc[0] + 2.4, hc[1] - 1.2)]), fill=pal["gloss"])
    # beak: long, strong, slightly curved — pointing down when pecking,
    # back over the shoulder when looking round
    if pose == "look":
        ba = -0.42                                              # head up, looking round
        bx, by = hc[0] + 3.2, hc[1] - 1.2
    elif pose == "peck":
        ba = 1.25
        bx, by = hc[0] + 2.0, hc[1] + 3.0
    else:
        ba = 0.18
        bx, by = hc[0] + 3.6, hc[1] + 0.2
    L = 7.0
    tip = (bx + math.cos(ba) * L, by + math.sin(ba) * L)
    nx, ny = -math.sin(ba), math.cos(ba)
    d.polygon(P([(bx - nx * 1.9, by - ny * 1.9), tip, (bx + nx * 1.7, by + ny * 1.7)]), fill=pal["beak"])
    if pea in PEA_COLOURS:                  # held between the mandibles
        fill, edge = PEA_COLOURS[pea]
        px_, py_ = bx + math.cos(ba) * L * 0.62, by + math.sin(ba) * L * 0.62
        r_ = 2.3
        d.ellipse(P([(px_ - r_, py_ - r_), (px_ + r_, py_ + r_)]), fill=fill, outline=edge,
                  width=max(1, K // 2))
    # eye
    ex = hc[0] + 1.4
    ey = hc[1] - 0.9
    d.ellipse(P([(ex - 0.95, ey - 0.95), (ex + 0.95, ey + 0.95)]), fill=pal["eye"])
    d.ellipse(P([(ex - 0.2, ey - 0.6), (ex + 0.35, ey - 0.1)]), fill=(150, 150, 160, 255))

    # -- the near wing
    if pose in ("stand", "look", "peck", "crouch"):
        w = [_rot(x, y, bcx, bcy, tilt) for x, y in
             ((23, 15.5), (12, 15.0), (5.5, 21.5), (9, 23.5), (20, 22.5))]
        d.polygon(P(w), fill=pal["wing"])
        for k in range(3):                                      # feather edges
            a_ = _rot(9 + k * 3.2, 17.5 + k * 0.6, bcx, bcy, tilt)
            b_ = _rot(6.5 + k * 3.2, 21.5 + k * 0.2, bcx, bcy, tilt)
            d.line(P([a_, b_]), fill=pal["edge"], width=max(1, K // 2))
    elif pose == "hop":                                         # half opened, for balance
        _wing(d, P, shoulder, math.pi + 0.6, 14, 6.0, pal["wing"], pal["edge"], K)
    elif pose == "glide":                                       # long, spread, held still
        _wing(d, P, shoulder, -math.pi / 2 - 1.2, 22, 7.5, pal["wing"], pal["edge"], K)
    elif pose == "flap_up":
        _wing(d, P, shoulder, -math.pi / 2 - 0.3, 22, 9.5, pal["wing"], pal["edge"], K)
    elif pose == "flap_down":
        _wing(d, P, shoulder, math.pi / 2 + 0.15, 17, 8.5, pal["wing"], pal["edge"], K)
    elif pose == "land":                                        # wings up and forward, braking
        _wing(d, P, shoulder, -math.pi / 2 + 0.2, 21, 9.5, pal["wing"], pal["edge"], K)
    return im


def pose_images(species, scale):
    """{(pose, facing): PIL RGBA} for one species at this scale (1.0: a
    plot of 85 px); facing +1 right, -1 left."""
    pal = SPECIES.get(species, CROW)
    out = {}
    w, h = max(8, int(round(BOX_W * scale))), max(6, int(round(BOX_H * scale)))
    for pose in POSES:
        big = _draw_pose(pose, pal)
        im = big.resize((w, h), Image.LANCZOS)
        out[(pose, 1)] = im
        out[(pose, -1)] = im.transpose(Image.FLIP_LEFT_RIGHT)
    # with a pea in the beak: only the poses of standing up and flying away
    for pea in PEA_COLOURS:
        for pose in ("stand", "crouch", "glide", "flap_up", "flap_down"):
            im = _draw_pose(pose, pal, pea=pea).resize((w, h), Image.LANCZOS)
            out[(pose, 1, pea)] = im
            out[(pose, -1, pea)] = im.transpose(Image.FLIP_LEFT_RIGHT)
    return out


# ---------------------------------------------------------------------------
# One bird's visit
# ---------------------------------------------------------------------------
class Bird:
    def __init__(self, mgr, species="crow", target=None, stay=None):
        """target: {"tile", "pea", "on_take", "on_safe"} — a plot with a sown
        pea the crow goes for at the end of its visit (see
        BirdManager.visit)."""
        self.mgr = mgr
        self.species = species
        self.alive = True
        self.target = target
        self.carrying = None            # "yellow" / "green": a pea in its beak
        self._seen = set()              # plants it has visited (counted once a visit)
        self.items = {}                 # tile -> canvas item (drawn on every plot it overlaps)
        self.facing = 1
        self.pose = "flap_up"
        self.X = self.Y = 0.0            # feet, in screen coordinates
        self._job = None
        self.rects = mgr.tile_rects()
        if not self.rects:
            self.alive = False
            return
        self.ts = max(r[3] for r in self.rects)
        self.photos = mgr.photos(species, self.ts)
        self.pw, self.ph = self.photos[("stand", 1)].width(), self.photos[("stand", 1)].height()
        self.arrived = mgr.now()
        # the pea it came for: only that one (a pea sown after it came is
        # not its business)
        self._target_plant = getattr((target or {}).get("tile"), "plant", None)
        self.until = mgr.now() + (random.uniform(*stay) if stay else
                                  random.uniform(*TARGET_STAY_S) if target
                                  else _visit_length())
        self._fly_in()

    # -- where things are
    def _bounds(self):
        xs = [r[1] for r in self.rects] + [r[1] + r[3] for r in self.rects]
        ys = [r[2] for r in self.rects] + [r[2] + r[4] for r in self.rects]
        return min(xs), min(ys), max(xs), max(ys)

    def _ground_spot(self, near=None, reach=None):
        """A spot on the ground of a plot (screen coordinates): the lower
        part of a plot, in front of a plant if there is one; not on the
        beehive / weather station."""
        cands = [r for r in self.rects if getattr(r[0], "special_object", None) is None]
        if near is not None and reach is not None:
            close = [r for r in cands
                     if abs(r[1] + r[3] / 2 - near[0]) < reach and abs(r[2] + r[4] / 2 - near[1]) < reach]
            cands = close or cands
        if not cands:
            return None
        t, rx, ry, rw, rh = random.choice(cands)
        x = rx + rw * random.uniform(0.22, 0.78)
        y = ry + rh * random.uniform(0.5, 0.8)
        if near is not None and reach is not None:
            # (a hop: not too far)
            dx, dy = x - near[0], y - near[1]
            dist = math.hypot(dx, dy)
            if dist > reach:
                x, y = near[0] + dx / dist * reach, near[1] + dy / dist * reach
        return x, y

    # -- drawing on the plots it overlaps
    def _draw(self):
        if not self.alive:
            return
        img = None
        if self.carrying:
            img = self.photos.get((self.pose, self.facing, self.carrying))
        if img is None:
            img = self.photos[(self.pose, self.facing)]
        x0, x1 = self.X - self.pw / 2, self.X + self.pw / 2
        y0, y1 = self.Y - self.ph * FEET_Y / BOX_H, self.Y + self.ph * (BOX_H - FEET_Y) / BOX_H
        keep = set()
        # The plot it stands on: there it is behind that plot's plant (it
        # hops about at the plant's foot); on every other plot it overlaps,
        # and in the air, it is in front of the plants.
        home = None
        if self.pose not in AIR_POSES:
            for t, rx, ry, rw, rh in self.rects:
                if rx <= self.X < rx + rw and ry <= self.Y - 1 < ry + rh:
                    home = t
                    break
        for t, rx, ry, rw, rh in self.rects:
            if x1 > rx and x0 < rx + rw and y1 > ry and y0 < ry + rh:
                keep.add(t)
                it = self.items.get(t)
                cx, cy = self.X - rx, self.Y - ry + self.ph * (BOX_H - FEET_Y) / BOX_H
                try:
                    if it is None:
                        # (not tagged "wildlife": the bees raise that tag on
                        # every wing beat, which would lift it over the plant)
                        it = t.create_image(cx, cy, image=img, anchor="s", tags=("bird",))
                        self.items[t] = it
                        # a hand over it: it can be scared away with a click
                        t.tag_bind(it, "<Enter>", lambda e, t=t: t.configure(cursor="hand2"))
                        t.tag_bind(it, "<Leave>", lambda e, t=t: t.configure(cursor=""))
                    else:
                        t.coords(it, cx, cy)
                        t.itemconfig(it, image=img)
                    t.tag_raise("bird")                 # in front of the plant ...
                    if t is home and t.find_withtag("plant_img"):
                        t.tag_lower(it, "plant_img")    # ... but its own plot's
                except Exception:
                    pass
        for t in list(self.items):
            if t not in keep:
                try:
                    t.delete(self.items[t])
                    t.configure(cursor="")
                except Exception:
                    pass
                self.items.pop(t, None)

    def _later(self, ms, fn):
        try:
            self._job = self.mgr.root.after(int(ms), fn)
        except Exception:
            self.remove()

    def _step_ms(self):
        try:
            import wildlife as _wl
            return max(STEP_MS, _wl._fly_step_ms())
        except Exception:
            return STEP_MS

    def _ok(self):
        if not self.alive:
            return False
        if not self.mgr.allowed():
            self.remove()
            return False
        return True

    # -- moving
    def _move(self, x1, y1, dur_ms, poses, arc=0.0, then=None, ease=True):
        """From here to (x1, y1) in dur_ms; `poses(t)` picks the pose at
        t (0..1); `arc` lifts the path in the middle (a hop / a flight)."""
        x0, y0 = self.X, self.Y
        if abs(x1 - x0) > 0.5:
            self.facing = 1 if x1 > x0 else -1
        step = self._step_ms()
        n = max(2, int(dur_ms / step))
        st = {"i": 0}

        def tick():
            if not self._ok():
                return
            st["i"] += 1
            t = min(1.0, st["i"] / n)
            if ease == "out":                   # coming in: slowing down to land
                e = 1.0 - (1.0 - t) ** 1.7
            elif ease:
                e = t * t * (3 - 2 * t)
            else:
                e = t
            self.X = x0 + (x1 - x0) * e
            self.Y = y0 + (y1 - y0) * e - math.sin(math.pi * t) * arc
            self.pose = poses(t)
            self._draw()
            if st["i"] < n:
                self._later(step, tick)
            elif then:
                then()

        tick()

    def _fly_in(self):
        """From outside the garden, down onto a plot."""
        bx0, by0, bx1, by1 = self._bounds()
        land = None
        r = self._target_rect() if self.target else None
        if r is not None:                       # a crow after a sown pea lands near it
            land = self._ground_spot(near=(r[1] + r[3] / 2, r[2] + r[4] / 2),
                                     reach=self.ts * 1.6)
        if land is None:
            land = self._ground_spot()
        if land is None:
            self.remove()
            return
        # Where it comes in from: any edge of the garden, the nearer ones
        # more often (it used to be always the left or right edge, so most
        # crows crossed half the garden before they landed)
        ts = self.ts
        starts = [
            (bx0 - self.pw, land[1] - random.uniform(0.8, 1.4) * ts),            # left
            (bx1 + self.pw, land[1] - random.uniform(0.8, 1.4) * ts),            # right
            (land[0] + random.uniform(-2.5, 2.5) * ts, by0 - self.ph * 0.4),     # top
            (land[0] + random.uniform(-2.5, 2.5) * ts, by1 + self.ph),           # bottom
        ]
        weights = [1.0 / (math.hypot(land[0] - x, land[1] - y) + ts) for x, y in starts]
        weights[3] *= 0.6                      # (from below: a little rarer)
        self.X, self.Y = random.choices(starts, weights=weights)[0]
        dist = math.hypot(land[0] - self.X, land[1] - self.Y)
        dur = max(900, dist / 0.28)                             # px per ms
        # it glides in (the longer the way, the longer the glide), beats
        # its wings a few times just before the ground, then brakes
        beats_ms = random.choice((3, 4, 5)) * FLAP_MS
        t_beat = max(0.45, 1.0 - (beats_ms + 260) / dur)
        t_land = max(t_beat + 0.05, 1.0 - 260 / dur)

        def poses(t):
            if t >= t_land:
                return "land"
            if t >= t_beat:
                return "flap_down" if int((t - t_beat) * dur / FLAP_MS) % 2 == 0 else "flap_up"
            if t < 0.06:                                        # one beat as it appears
                return "flap_down"
            return "glide"
        self._move(land[0], land[1], dur, poses, arc=self.ts * 0.12,
                   then=lambda: self._settle(), ease="out")

    def _note_visit(self):
        """Count a visit to the plant of the plot it stands on (once per
        visit and plant): the Wildlife table of the Inspect window."""
        try:
            for t, x, y, w, h in self.rects:
                if x <= self.X < x + w and y <= self.Y < y + h:
                    p = getattr(t, "plant", None)
                    if p is not None and id(p) not in self._seen:
                        self._seen.add(id(p))
                        rec = getattr(self.mgr.app, "_record_wildlife_visit", None)
                        if rec is not None:
                            rec(p, "crow", self.species)
                    return
        except Exception:
            log.debug("bird visit", exc_info=True)

    def _settle(self):
        self.mgr.caw(0.35)                      # (landed: sometimes a call)
        self.pose = "stand"
        self._note_visit()
        self._draw()
        self._later(random.randint(300, 700), self._next)

    def _next(self):
        """What next: hop, peck, look round — or leave."""
        if not self._ok():
            return
        if self.mgr.now() > self.until:
            if self.target and not self.carrying:
                self._go_for_pea()
                return
            self._take_off()
            return
        worm = self._worm_near()
        if worm is not None and random.random() < WORM_CHANCE:
            self._go_for_worm(worm)
            return
        r = random.random()
        if r < LINE_HOP_CHANCE:
            if self._line_hops():
                return
        if r < 0.45:
            self._hops(random.choice((1, 1, 2, 2, 3, 4, 5)))
        elif r < 0.75:
            self._peck(random.choice((1, 2, 2, 3, 4, 6)))
        else:
            self._look()

    def _hops(self, n):
        if n <= 0 or not self._ok():
            self._later(random.randint(200, 600), self._next)
            return
        spot = self._ground_spot(near=(self.X, self.Y), reach=self.ts * random.uniform(0.25, 0.7))
        if spot is None:
            self._later(300, self._next)
            return
        self.pose = "crouch"
        if abs(spot[0] - self.X) > 0.5:
            self.facing = 1 if spot[0] > self.X else -1
        self._draw()

        def go():
            if not self._ok():
                return
            self._move(spot[0], spot[1], random.randint(260, 360),
                       lambda t: "hop" if t < 0.92 else "crouch",
                       arc=self.ts * random.uniform(0.06, 0.11),
                       then=lambda: self._landed_hop(n - 1))
        self._later(110, go)

    def _landed_hop(self, n_left):
        self.pose = "stand"
        self._note_visit()
        self._draw()
        self._later(random.randint(120, 260), lambda: self._hops(n_left))

    def _peck(self, n):
        if n <= 0 or not self._ok():
            self.pose = "stand"
            self._draw()
            self._later(random.randint(400, 900), self._next)
            return
        self.pose = "peck"
        self._draw()

        def up():
            if not self._ok():
                return
            self.pose = "stand"
            self._draw()
            self._later(random.randint(250, 500), lambda: self._peck(n - 1))
        self._later(random.randint(180, 320), up)

    def _look(self):
        self.pose = "look"
        self._draw()
        self.mgr.caw(0.4)

        def back():
            if not self._ok():
                return
            self.pose = "stand"
            if random.random() < 0.5:
                self.facing = -self.facing              # turned round
            self._draw()
            self._later(random.randint(400, 2200), self._next)
        self._later(random.randint(400, 1800), back)

    def _target_rect(self):
        t = (self.target or {}).get("tile")
        for r in self.rects:
            if r[0] is t:
                return r
        return None

    def _target_still_there(self):
        """The pea it came for is still in that plot (not removed, nor
        replaced by one sown after it came)."""
        t = (self.target or {}).get("tile")
        if t is None:
            return False
        p = getattr(t, "plant", None)
        if p is None:
            return False
        if self._target_plant is not None and p is not self._target_plant:
            return False
        return True

    # -- a straight line of hops over 2-4 plots
    def _line_hops(self):
        """Hops in a straight line, one plot each, over 2-4 plots (along a
        row, a column or a diagonal). False if there is no room."""
        cands = [r for r in self.rects if getattr(r[0], "special_object", None) is None]
        if not cands:
            return False
        rw = sum(r[3] for r in cands) / len(cands)
        rh = sum(r[4] for r in cands) / len(cands)

        def on_plot(x, y):
            return any(rx <= x < rx + w and ry + h * 0.35 <= y < ry + h * 0.92
                       for _t, rx, ry, w, h in cands)
        dirs = [(1, 0), (-1, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1),
                (1, -1), (-1, -1)]
        random.shuffle(dirs)
        for dx, dy in dirs:
            n = random.randint(2, 4)
            while n >= 2:
                pts = [(self.X + dx * rw * k, self.Y + dy * rh * k) for k in range(1, n + 1)]
                if all(on_plot(x, y) for x, y in pts):
                    self._hop_along(pts)
                    return True
                n -= 1
        return False

    def _hop_along(self, pts):
        if not pts or not self._ok():
            self._later(random.randint(200, 500), self._next)
            return
        x, y = pts[0]
        self.pose = "crouch"
        if abs(x - self.X) > 0.5:
            self.facing = 1 if x > self.X else -1
        self._draw()

        def go():
            if not self._ok():
                return
            self._move(x, y, random.randint(330, 430),
                       lambda t: "hop" if t < 0.92 else "crouch",
                       arc=self.ts * random.uniform(0.12, 0.18), ease=False,
                       then=lambda: self._landed_line(pts[1:]))
        self._later(90, go)

    def _landed_line(self, rest):
        self.pose = "stand"
        self._note_visit()
        self._draw()
        self._later(random.randint(90, 200), lambda: self._hop_along(rest))

    # -- earthworms (worms.py)
    def _worm_near(self):
        wm = getattr(self.mgr.app, "worms", None)
        if wm is None or self.target is not None:
            return None
        best, bd = None, None
        for w in wm.visible():
            pos = w.screen_pos()
            if pos is None:
                continue
            d = math.hypot(pos[0] - self.X, pos[1] - self.Y)
            if d < self.ts * 12 and (bd is None or d < bd):
                best, bd = w, d
        return best

    def _go_for_worm(self, worm):
        """To a worm (a hop when close, a short flight when not), a few
        pecks, and it is eaten. Nothing happens to the plants."""
        pos = worm.screen_pos()
        if pos is None:
            self._later(200, self._next)
            return
        x, y = pos[0] - self.facing * self.ts * 0.04, pos[1] + 1
        dist = math.hypot(x - self.X, y - self.Y)
        self.pose = "crouch"
        self._draw()

        def go():
            if not self._ok():
                return
            if dist < self.ts * 0.9:
                self._move(x, y, random.randint(260, 360),
                           lambda tt: "hop" if tt < 0.92 else "crouch",
                           arc=self.ts * 0.08, then=lambda: self._peck_worm(worm, random.randint(2, 4)))
            else:
                dur = max(650, dist / 0.30)
                self._move(x, y, dur,
                           lambda tt: ("land" if tt > 0.85 else
                                       ("flap_down" if int(tt * dur / FLAP_MS) % 2 == 0
                                        else "flap_up")),
                           arc=self.ts * 0.22,
                           then=lambda: self._peck_worm(worm, random.randint(2, 4)), ease="out")
        self._later(110, go)

    def _peck_worm(self, worm, n):
        if not self._ok():
            return
        if not worm.alive or worm.leaving:
            self.pose = "stand"
            self._draw()
            self._later(random.randint(300, 700), self._next)     # (it got away)
            return
        if n <= 0:
            worm.eat()
            self.pose = "stand"
            self._draw()
            self.mgr.caw(0.25)
            self._later(random.randint(400, 900), self._next)
            return
        self.pose = "peck"
        self._draw()

        def up():
            if not self._ok():
                return
            self.pose = "crouch"
            self._draw()
            self._later(random.randint(160, 300), lambda: self._peck_worm(worm, n - 1))
        self._later(random.randint(220, 380), up)

    def _go_for_pea(self):
        """To the plot with the sown pea: a hop when it is close, a short
        flight when not; there it pecks, and flies off with the pea."""
        r = self._target_rect()
        if r is None or not self._target_still_there():
            self._miss("gone")
            self._later(random.randint(300, 700), self._take_off)
            return
        t, rx, ry, rw, rh = r
        x = rx + rw * random.uniform(0.40, 0.60)
        y = ry + rh * random.uniform(0.62, 0.74)
        dist = math.hypot(x - self.X, y - self.Y)
        self.pose = "crouch"
        self._draw()

        def go():
            if not self._ok():
                return
            if dist < self.ts * 0.8:
                self._move(x, y, random.randint(280, 380),
                           lambda tt: "hop" if tt < 0.92 else "crouch",
                           arc=self.ts * 0.09, then=lambda: self._dig(3))
            else:
                dur = max(700, dist / 0.30)
                self._move(x, y, dur,
                           lambda tt: ("land" if tt > 0.85 else
                                       ("flap_down" if int(tt * dur / FLAP_MS) % 2 == 0
                                        else "flap_up")),
                           arc=self.ts * 0.25, then=lambda: self._dig(3), ease="out")
        self._later(120, go)

    def _dig(self, n):
        """Pecking at the soil where the pea lies; the last peck takes it."""
        if not self._ok():
            return
        self._note_visit()
        if not self._target_still_there():
            # (dug up / replaced meanwhile: a new pea is not its business)
            self._miss("gone")
            self.pose = "stand"
            self._draw()
            self._later(random.randint(400, 800), self._take_off)
            return
        if n <= 0:
            self.carrying = (self.target or {}).get("pea") or "yellow"
            self.pose = "stand"
            self._draw()
            self.mgr.caw(0.6)
            fn = (self.target or {}).get("on_take")
            self.target = None
            if callable(fn):
                try:
                    fn()
                except Exception:
                    log.debug("crow took a pea", exc_info=True)
            self._later(random.randint(350, 600), self._take_off)
            return
        self.pose = "peck"
        self._draw()

        def up():
            if not self._ok():
                return
            self.pose = "crouch"
            self._draw()
            self._later(random.randint(180, 320), lambda: self._dig(n - 1))
        self._later(random.randint(260, 420), up)

    def _miss(self, reason="gone"):
        """It did not get the pea (scared off, or gone): the seed is safe
        for now. reason: "scared" (clicked away) or "gone"."""
        tg, self.target = self.target, None
        if tg and callable(tg.get("on_safe")):
            try:
                tg["on_safe"](reason)
            except Exception:
                log.debug("crow missed", exc_info=True)

    def _take_off(self):
        self.pose = "crouch"
        self._draw()

        def go():
            if not self.alive:
                return
            bx0, by0, bx1, by1 = self._bounds()
            side = self.facing if random.random() < 0.7 else -self.facing
            tx = (bx1 + self.pw * 2) if side > 0 else (bx0 - self.pw * 2)
            ty = self.Y - random.uniform(1.0, 2.0) * self.ts
            dist = math.hypot(tx - self.X, ty - self.Y)
            dur = max(900, dist / 0.25)

            def poses(t):                       # beating hard, then gliding away
                if t > 0.55:
                    return "glide" if int(t * dur / FLAP_MS) % 6 else "flap_down"
                return "flap_down" if int(t * dur / FLAP_MS) % 2 == 0 else "flap_up"
            self._move(tx, ty, dur, poses, arc=self.ts * 0.15, then=self.remove, ease=False)
        self._later(140, go)

    def hit(self, tile, x, y):
        """True if the canvas point (x, y) on `tile` is on this bird."""
        it = self.items.get(tile)
        if it is None:
            return False
        try:
            x0, y0, x1, y1 = tile.bbox(it)
        except Exception:
            return False
        m = 3
        return x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m

    def shoo(self, from_x=None):
        """Scared (clicked): straight up and away, fast, away from the click."""
        if not self.alive or getattr(self, "_scared", False):
            return
        self._scared = True
        self.mgr.caw(0.85)
        if self.target and not self.carrying:
            self._miss("scared")        # (scared off in time: the pea stays)
        try:
            if self._job is not None:
                self.mgr.root.after_cancel(self._job)
        except Exception:
            pass
        self._job = None
        if from_x is not None and abs(from_x - self.X) > 1:
            self.facing = 1 if self.X > from_x else -1
        bx0, by0, bx1, by1 = self._bounds()
        tx = (bx1 + self.pw * 2) if self.facing > 0 else (bx0 - self.pw * 2)
        ty = by0 - self.ts * 1.5
        dist = math.hypot(tx - self.X, ty - self.Y)
        self.pose = "flap_up"
        self._draw()

        dur = max(700, dist / 0.45)

        def poses(t):                           # scared: fast, hard beats
            return "flap_down" if int(t * dur / (FLAP_MS * 0.7)) % 2 == 0 else "flap_up"
        self._move(tx, ty, dur, poses, arc=self.ts * 0.2,
                   then=self.remove, ease=False)

    def remove(self):
        if self.target and not self.carrying:
            self._miss()                # (rain, a faster speed ...: not this time)
        self.alive = False
        try:
            if self._job is not None:
                self.mgr.root.after_cancel(self._job)
        except Exception:
            pass
        for t, it in list(self.items.items()):
            try:
                t.delete(it)
                t.configure(cursor="")
            except Exception:
                pass
        self.items = {}
        self.mgr._gone(self)


# ---------------------------------------------------------------------------
# Manager
# ---------------------------------------------------------------------------
class BirdManager:
    """Attach once to the game: BirdManager(app, root). It checks every
    few seconds whether a bird may come (see allowed())."""

    def __init__(self, app, root):
        self.app = app
        self.root = root
        self.enabled = True
        self.birds = []
        self._photo_cache = {}
        try:
            self.root.after(CHECK_MS, self._check)
        except Exception:
            pass

    def now(self):
        import time
        return time.monotonic()

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        if not self.enabled:
            self.remove_all()

    def remove_all(self):
        for b in list(self.birds):
            b.remove()
        self.birds = []

    def _gone(self, bird):
        try:
            self.birds.remove(bird)
        except ValueError:
            pass
        if not self.birds:
            self._forced = False        # (a scripted visit is over)

    def photos(self, species, ts):
        key = (species, int(ts))
        ph = self._photo_cache.get(key)
        if ph is None:
            ims = pose_images(species, ts / 85.0)
            ph = {k: ImageTk.PhotoImage(v) for k, v in ims.items()}
            self._photo_cache = {key: ph}           # (only the present plot size)
        return ph

    def tile_rects(self):
        out = []
        try:
            for t in list(self.app.tiles):
                try:
                    if not t.winfo_ismapped():
                        continue
                    out.append((t, t.winfo_rootx(), t.winfo_rooty(), t.winfo_width(), t.winfo_height()))
                except Exception:
                    pass
        except Exception:
            pass
        return out

    def scripted_visit(self, target, stay=None):
        """A crow the tutorial sends (target: see Bird): it comes whatever
        the speed, weather or settings, and stays until its errand is done."""
        if not _PIL:
            return None
        for other in list(self.birds):          # (one crow at a time: the others fly off)
            if not getattr(other, "target", None):
                try:
                    other.shoo()
                except Exception:
                    other.remove()
        self._forced = True
        b = Bird(self, "crow", target=target, stay=stay)
        if b.alive:
            self.birds.append(b)
        else:
            self._forced = False
            if target and callable(target.get("on_safe")):
                try:
                    target["on_safe"]("gone")
                except Exception:
                    pass
        return b

    def caw(self, chance=1.0):
        """The crow's call, with probability `chance`; never within
        CAW_GAP_S of the last one (ten crows must not make a racket)."""
        import sys, time
        if random.random() >= chance:
            return
        now = time.monotonic()
        if now - getattr(self, "_last_caw", -99.0) < CAW_GAP_S:
            return
        self._last_caw = now
        try:
            mod = sys.modules.get(type(self.app).__module__)
            play = getattr(mod, "_play_sound_variant", None)
            if play is not None:
                vol = float(getattr(mod, "_sfx_volume", 1.0)) * CAW_VOLUME
                play("crow_caw*.ogg", volume=vol)
        except Exception:
            pass

    def swarm_visit(self, target, stay=None):
        """One crow of a flock (the mission Crow Patrol): like
        scripted_visit, but the other crows stay; it comes whatever the
        speed, weather or settings."""
        if not _PIL:
            return None
        self._forced = True
        b = Bird(self, "crow", target=target, stay=stay)
        if b.alive:
            self.birds.append(b)
        else:
            if not self.birds:
                self._forced = False
            if target and callable(target.get("on_safe")):
                try:
                    target["on_safe"]("gone")
                except Exception:
                    pass
        return b

    def allowed(self):
        """Birds come only when they can be watched: slow game speed,
        daylight, no rain, not in Fast Forward, the wildlife switched on."""
        app = self.app
        if getattr(self, "_forced", False) and _PIL:
            return True
        if not (self.enabled and _PIL):
            return False
        try:
            wl = getattr(app, "_wildlife_enabled_var", None)
            if wl is not None and not wl.get():
                return False
            bv = getattr(app, "_birds_enabled", True)
            if not bv:
                return False
            if getattr(app, "fast_forward", False):
                return False
            if float(getattr(app, "day_length_s", 1.0) or 1.0) < BIRDS_MIN_SECS:
                return False
            g = getattr(app, "garden", None)
            if g is not None and getattr(g, "weather", None) in ("🌧", "⛈"):
                return False
            wm = getattr(app, "wildlife", None)
            if wm is not None and not wm._is_daytime():
                return False
        except Exception:
            return False
        return True

    def _check(self):
        try:
            if (not getattr(self, "_forced", False)
                    and self.allowed() and getattr(self.app, "running", False) and not self.birds
                    and random.random() < VISIT_CHANCE):
                self.visit()
        except Exception:
            log.debug("Bird check", exc_info=True)
        try:
            self.root.after(CHECK_MS, self._check)
        except Exception:
            pass

    def shoo_at(self, tile, x, y):
        """A click at (x, y) on `tile`: a bird there flies off. True if
        there was one (the click is then used up)."""
        for b in list(self.birds):
            if b.alive and b.hit(tile, x, y):
                try:
                    sx = tile.winfo_rootx() + x
                except Exception:
                    sx = None
                b.shoo(sx)
                return True
        return False

    def visit(self, species="crow", target=None):
        """A bird comes now (also for testing). target: see Bird."""
        b = Bird(self, species, target=target)
        if b.alive:
            self.birds.append(b)
        elif target and callable(target.get("on_safe")):
            try:
                target["on_safe"]("gone")
            except Exception:
                pass
        return b

    def can_show(self, tile):
        """True if a crow can be watched going for a pea on `tile` now:
        birds allowed, none about yet, the clock running, the plot on screen."""
        try:
            return (self.allowed() and getattr(self.app, "running", False) and not self.birds
                    and tile.winfo_ismapped())
        except Exception:
            return False
