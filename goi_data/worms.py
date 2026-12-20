"""Earthworms: tiny worms that come up on the plots, most of all while it
rains and soon after (wet ground, the puddles), now and then on a dry day
too. They wriggle a little, crawl a few millimetres and go down again. A
crow that comes by may peck one up (see birds.Bird._go_for_worm); they do
no harm to the plants. A click on one notes the species (Common earthworm,
Lumbricus terrestris) for the Wildlife table.

Drawn as small smooth lines on the plot canvases (no picture files).
Attach once: WormManager(app, root)."""

import math
import random
import logging

log = logging.getLogger(__name__)

CHECK_MS = 2500                 # how often a new worm is considered
STEP_MS = 120                   # wriggle step
MAX_WORMS_RAIN = 9              # at most this many at once in the rain
MAX_WORMS_WET = 5               # ... on wet ground after rain
MAX_WORMS_DRY = 2               # ... on a dry day
CHANCE_RAIN = 0.55              # per check
CHANCE_WET = 0.25               # (scaled by how wet the ground still is)
CHANCE_DRY = 0.012
STAY_S = (14.0, 40.0)           # how long one stays up (real seconds)
SEGMENTS = 7                    # points along its body
BODY = "#b8746a"                # pinkish brown
BELLY = "#8e5248"               # its darker edge
CLITELLUM = "#c98b7c"           # the saddle, a little lighter

RAIN_ICONS = ("\U0001F327", "\u26C8")   # 🌧 ⛈


class Worm:
    def __init__(self, mgr, tile, x, y, size):
        self.mgr = mgr
        self.tile = tile
        self.x, self.y = float(x), float(y)
        self.size = float(size)                 # body length in px
        self.heading = random.uniform(0, 2 * math.pi)
        self.phase = random.uniform(0, 2 * math.pi)
        self.emerge = 0.0                       # 0 (in the ground) .. 1 (all out)
        self.leaving = False
        self.alive = True
        self.eaten = False
        self.items = []
        self.until = mgr.now() + random.uniform(*STAY_S)
        self.speed = size * random.uniform(0.004, 0.010)   # px per step
        self._job = None
        self._draw()
        self._tick()

    # -- shape
    def _points(self):
        L = self.size * max(0.15, self.emerge)
        n = SEGMENTS
        ch, sh = math.cos(self.heading), math.sin(self.heading)
        pts = []
        for i in range(n):
            s = i / (n - 1)                       # 0 head .. 1 tail
            along = -s * L
            amp = self.size * 0.07 * math.sin(self.phase + s * 4.2) * (0.4 + 0.6 * s)
            px = self.x + ch * along - sh * amp
            py = self.y + sh * along * 0.55 + ch * amp * 0.55     # (seen a bit from above)
            pts += [px, py]
        return pts

    def _draw(self):
        t = self.tile
        try:
            if not t.winfo_exists():
                self.remove()
                return
        except Exception:
            self.remove()
            return
        pts = self._points()
        w = max(1.6, self.size * 0.16)
        try:
            if not self.items:
                edge = t.create_line(*pts, fill=BELLY, width=w + 1.0, smooth=True,
                                     capstyle="round", joinstyle="round", tags=("worm",))
                body = t.create_line(*pts, fill=BODY, width=w, smooth=True,
                                     capstyle="round", joinstyle="round", tags=("worm",))
                k = 2 * 2                         # the saddle, a third along the body
                band = t.create_line(*pts[k:k + 4], fill=CLITELLUM, width=w + 0.4,
                                     capstyle="round", tags=("worm",))
                self.items = [edge, body, band]
                for it in self.items:
                    # on the ground: behind the plant
                    if t.find_withtag("plant_img"):
                        t.tag_lower(it, "plant_img")
            else:
                t.coords(self.items[0], *pts)
                t.coords(self.items[1], *pts)
                k = 2 * 2
                t.coords(self.items[2], *pts[k:k + 4])
        except Exception:
            log.debug("worm draw", exc_info=True)

    def _tick(self):
        if not self.alive:
            return
        if not self.mgr.allowed():
            self.leaving = True
        try:
            if not self.tile.winfo_ismapped():
                self.remove()
                return
        except Exception:
            self.remove()
            return
        self.phase += random.uniform(0.25, 0.45)
        if self.leaving:
            self.emerge -= 0.06
            if self.emerge <= 0.05:
                self.remove()
                return
        elif self.emerge < 1.0:
            self.emerge = min(1.0, self.emerge + 0.05)
        else:
            # a slow crawl, turning now and then, kept on its plot
            self.heading += random.uniform(-0.18, 0.18)
            nx = self.x + math.cos(self.heading) * self.speed
            ny = self.y + math.sin(self.heading) * self.speed * 0.55
            try:
                w, h = self.tile.winfo_width(), self.tile.winfo_height()
            except Exception:
                w = h = 100
            if not (w * 0.12 < nx < w * 0.88 and h * 0.45 < ny < h * 0.92):
                self.heading += math.pi * random.uniform(0.6, 1.4)
            else:
                self.x, self.y = nx, ny
            if self.mgr.now() > self.until:
                self.leaving = True
        self._draw()
        try:
            self._job = self.mgr.root.after(STEP_MS, self._tick)
        except Exception:
            self.remove()

    def screen_pos(self):
        try:
            return self.tile.winfo_rootx() + self.x, self.tile.winfo_rooty() + self.y
        except Exception:
            return None

    def hit(self, tile, x, y):
        if tile is not self.tile or not self.alive:
            return False
        r = max(6.0, self.size * 0.55)
        hx = self.x - math.cos(self.heading) * self.size * 0.4
        hy = self.y - math.sin(self.heading) * self.size * 0.22
        return math.hypot(x - hx, y - hy) <= r

    def go_down(self):
        """Back into the ground (startled)."""
        self.leaving = True
        self.until = 0

    def eat(self):
        """Pecked up by a crow."""
        self.eaten = True
        self.remove()

    def remove(self):
        if not self.alive:
            return
        self.alive = False
        try:
            if self._job is not None:
                self.mgr.root.after_cancel(self._job)
        except Exception:
            pass
        for it in self.items:
            try:
                self.tile.delete(it)
            except Exception:
                pass
        self.items = []
        self.mgr._gone(self)


class WormManager:
    def __init__(self, app, root):
        self.app = app
        self.root = root
        self.worms = []
        self.enabled = True
        try:
            self.root.after(CHECK_MS, self._check)
        except Exception:
            pass

    def now(self):
        import time
        return time.monotonic()

    def _gone(self, w):
        try:
            self.worms.remove(w)
        except ValueError:
            pass

    def remove_all(self):
        for w in list(self.worms):
            w.remove()

    # -- when they come
    def _raining(self):
        g = getattr(self.app, "garden", None)
        return g is not None and getattr(g, "weather", None) in RAIN_ICONS

    def _wet(self):
        try:
            return max(0.0, min(1.0, float(getattr(self.app, "_wet_level", 0.0) or 0.0)))
        except Exception:
            return 0.0

    def allowed(self):
        app = self.app
        if not self.enabled:
            return False
        try:
            wl = getattr(app, "_wildlife_enabled_var", None)
            if wl is not None and not wl.get():
                return False
            if getattr(app, "fast_forward", False):
                return False
            if getattr(app, "_perf_mode", False):
                return False
            if app.__dict__.get("_flakes_on"):
                return False                    # (snow falling)
            g = getattr(app, "garden", None)
            if g is not None and int(getattr(g, "month", 6) or 6) in (12, 1, 2):
                return False                    # (frozen ground)
        except Exception:
            return False
        return True

    def _check(self):
        try:
            if self.allowed() and getattr(self.app, "running", False):
                rain, wet = self._raining(), self._wet()
                if rain:
                    cap, p = MAX_WORMS_RAIN, CHANCE_RAIN
                elif wet > 0.08:
                    cap, p = MAX_WORMS_WET, CHANCE_WET * min(1.0, wet * 1.6)
                else:
                    cap, p = MAX_WORMS_DRY, CHANCE_DRY
                if len(self.worms) < cap and random.random() < p:
                    self.spawn()
            else:
                for w in list(self.worms):
                    w.go_down()
        except Exception:
            log.debug("worm check", exc_info=True)
        try:
            self.root.after(CHECK_MS, self._check)
        except Exception:
            pass

    def spawn(self, tile=None):
        """A worm comes up on a plot on screen: grass, an empty plot, a
        plot with a plant or a shallow puddle (not on the beehive or the
        weather station, not under snow)."""
        tiles = []
        try:
            for t in list(self.app.tiles):
                try:
                    if (t.winfo_ismapped() and getattr(t, "special_object", None) is None
                            and not (getattr(t, "snowed_in", None) and t.snowed_in())):
                        tiles.append(t)
                except Exception:
                    pass
        except Exception:
            pass
        if tile is None:
            if not tiles:
                return None
            tile = random.choice(tiles)
        try:
            w, h = tile.winfo_width(), tile.winfo_height()
        except Exception:
            return None
        if w < 20 or h < 20:
            return None
        size = max(10.0, min(w, h) * random.uniform(0.13, 0.17))
        x = w * random.uniform(0.25, 0.75)
        y = h * random.uniform(0.55, 0.85)
        wm = Worm(self, tile, x, y, size)
        self.worms.append(wm)
        return wm

    # -- for the crows and the clicks
    def visible(self):
        return [w for w in self.worms
                if w.alive and not w.leaving and w.emerge >= 0.6]

    def touch_at(self, tile, x, y):
        """A click on a worm: it goes down again. True if there was one."""
        for w in list(self.worms):
            if w.hit(tile, x, y):
                w.go_down()
                return True
        return False


# ---------------------------------------------------------------------------
# The illustration for the Wildlife table (drawn, no picture file)
# ---------------------------------------------------------------------------

def worm_picture(width=150, height=70, bg=None):
    """A common earthworm, side view: pink-brown, ringed, with its saddle
    (clitellum) a third of the way from the head. A PIL image (RGBA)."""
    from PIL import Image, ImageDraw
    S = 4
    W, H = width * S, height * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0) if bg is None else bg)
    d = ImageDraw.Draw(im)
    n = 90
    pts = []
    for i in range(n):
        s = i / (n - 1)
        x = W * (0.08 + 0.84 * s)
        y = H * (0.52 + 0.20 * math.sin(s * 2 * math.pi * 1.1 + 0.4))
        pts.append((x, y))

    def thick(s):                     # head (s=0) rounded, tail thinner and blunt
        base = H * (0.095 + 0.03 * math.sin(math.pi * min(1.0, s * 1.4)) - 0.03 * s)
        if 0.24 < s < 0.36:                                # the saddle stands out a little
            base *= 1.12
        if s < 0.04:
            base *= 0.7 + 0.3 * (s / 0.04)
        return base

    def colour(s):
        a = (172, 92, 90)                 # front: darker, redder
        b = (212, 152, 140)               # back: paler
        c = tuple(int(a[k] + (b[k] - a[k]) * s) for k in range(3))
        if 0.24 < s < 0.36:
            c = (220, 150, 128)
        return c

    edge = (128, 70, 64)
    for i, (x, y) in enumerate(pts):
        s = i / (n - 1)
        r = thick(s)
        d.ellipse([x - r - S, y - r - S, x + r + S, y + r + S], fill=edge + (255,))
    for i, (x, y) in enumerate(pts):
        s = i / (n - 1)
        r = thick(s)
        d.ellipse([x - r, y - r, x + r, y + r], fill=colour(s) + (255,))
    # the rings (fainter on the saddle)
    for i in range(2, n - 1, 2):
        s = i / (n - 1)
        x, y = pts[i]
        r = thick(s)
        x0, y0 = pts[i - 1]
        ang = math.atan2(y - y0, x - x0) + math.pi / 2
        dx, dy = math.cos(ang) * r * 0.92, math.sin(ang) * r * 0.92
        a = 50 if 0.24 < s < 0.36 else 95
        d.line([x - dx, y - dy, x + dx, y + dy], fill=edge + (a,), width=max(1, S // 2))
    # a soft shine along the back
    shine = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shine)
    line = []
    for i in range(3, n - 3):
        s = i / (n - 1)
        x, y = pts[i]
        line.append((x, y - thick(s) * 0.5))
    sd.line(line, fill=(246, 210, 200, 110), width=int(H * 0.035), joint="curve")
    im = Image.alpha_composite(im, shine)
    return im.resize((width, height), Image.LANCZOS)
