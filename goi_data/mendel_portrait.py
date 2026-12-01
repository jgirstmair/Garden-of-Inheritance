"""
Animated Mendel portrait for the left panel.

Replaces the single static mendel.png with the expression images in
icons/mendel/ (mendel_<mood>_<season>.png):

  * the image always matches the current season,
  * watering the plants shows the "watering" image for a few seconds,
  * otherwise the expression changes at random about every 30 seconds,
  * when the player has been idle for a while, thinking / eyes-closed
    expressions are preferred.

When Mendel is away (19:00-05:59, the hours the game's "night gate" blocks
actions), the portrait shows a garden scene without him instead: a night
image once it is dark, or an empty daytime image while it is still light.
Scene files are recognised by name in icons/mendel/ (see _scan_scenes).

While the tutorial owns the portrait (app._tutorial_active), this stays
out of the way; call refresh() when the tutorial hands it back.
"""

import os
import random
import sys
import time

from icon_loader import ICONS_DIR, safe_image

MENDEL_DIR = os.path.join(ICONS_DIR, "mendel")

_SEASONS = ("spring", "summer", "autumn", "winter")

# (mood file-name part, weight)
_ACTIVE_MOODS = (("looking", 4), ("noting", 2))  # "smiling" removed for now
_IDLE_MOODS = (("thinking", 3), ("eyes-closed", 4))
# "thinking2" is Mendel's worried look: only used while some plant is
# overwatered or drying out (same water limits as Plant._update_health_from_water).
_WORRY_MOOD = "thinking2"
_WORRY_CHANCE = 0.6         # chance a change picks the worried look while stressed
_DRY_AT_OR_BELOW = 25
_OVERWATERED_ABOVE = 90

CHANGE_EVERY_S = 30.0      # random expression change interval
IDLE_AFTER_S = 45.0        # no input for this long -> idle expressions
WATERING_SHOW_S = 1.5
PLANTING_SHOW_S = 1.0      # ... and the planting image
TICK_MS = 1000


_KNOWN_MOODS = {"looking", "smiling", "noting", "thinking", "thinking2",
                "eyes-closed", "watering", "planting", "planting2"}
_ACTION_MOODS = ("watering", "planting")
_DARK_ENTER = 0.40         # garden brightness (0-1) below which the portrait goes to night
_DARK_LEAVE = 0.60         # ... and above which it returns to day
_DARK_BELOW = 0.25         # light factor under which the scene counts as dark


def _scan_scenes():
    """Finds the Mendel-less scene images in icons/mendel/.

    Any <something>_<season>.png whose <something> is not one of Mendel's
    expressions is a scene: if it contains "night" it is a night scene,
    anything else (empty, day, away, ...) is an empty daytime scene.
    Returns {"night": {season: [paths]}, "day": {season: [paths]}}.
    """
    scenes = {"night": {}, "day": {}, "rain": {}}
    try:
        names = sorted(os.listdir(MENDEL_DIR))
    except Exception:
        return scenes
    for fn in names:
        stem, ext = os.path.splitext(fn)
        if ext.lower() != ".png":
            continue
        parts = stem.lower().split("_")
        season = parts[-1].split("-")[0] if parts else ""
        if season in _SEASONS:
            mood = "_".join(parts[:-1])
        elif parts and parts[0] in _SEASONS:      # e.g. spring_night.png
            season, mood = parts[0], "_".join(parts[1:])
        else:
            continue
        if mood.startswith("mendel_"):
            mood = mood[len("mendel_"):]
        if mood in _KNOWN_MOODS:
            continue
        kind = ("rain" if "rain" in mood else
                "night" if "night" in mood else "day")
        scenes[kind].setdefault(season, []).append(os.path.join(MENDEL_DIR, fn))
    return scenes


_NIGHT_STEPS = 8
_night_cache = {}


_TWILIGHT_PEAK = 0.35    # how far into dusk (0..1) the golden light is strongest
_TWILIGHT_END = 0.75     # past this it is plain night blue


def _twilight_amount(d):
    """0..1 strength of the sunset/sunrise colouring at darkness d (0..1)."""
    if d <= 0 or d >= _TWILIGHT_END:
        return 0.0
    if d <= _TWILIGHT_PEAK:
        return d / _TWILIGHT_PEAK
    return (_TWILIGHT_END - d) / (_TWILIGHT_END - _TWILIGHT_PEAK)


def _twilight_grade(rgb, amount):
    """Dawn / dusk look for any garden picture (with or without Mendel):
    sky in violet-rose-orange, warm light on bright parts, violet shadows
    and a low golden sun from the right. `amount` 0..1 blends it in."""
    from PIL import Image, ImageChops, ImageFilter
    W, H = rgb.size
    r, g, b = rgb.split()
    lum = rgb.convert("L")
    # --- sky: bright, bluish pixels in the upper half
    blueish = ImageChops.subtract(b, r).point(lambda v: 255 if v > 12 else 0)
    bright = lum.point(lambda v: 255 if v > 135 else 0)
    upper = Image.linear_gradient("L").resize((W, H)).point(
        lambda v: 255 if v < 115 else max(0, 255 - (v - 115) * 6))
    sky = ImageChops.multiply(ImageChops.multiply(blueish, bright), upper)
    sky = sky.filter(ImageFilter.GaussianBlur(1.2))

    def grad(stops):
        col = Image.new("RGB", (1, H))
        px = col.load()
        for y in range(H):
            t = y / max(1, H - 1)
            for i in range(len(stops) - 1):
                (t0, c0), (t1, c1) = stops[i], stops[i + 1]
                if t0 <= t <= t1:
                    k = (t - t0) / max(1e-6, t1 - t0)
                    px[0, y] = tuple(int(c0[j] + (c1[j] - c0[j]) * k) for j in range(3))
                    break
            else:
                px[0, y] = stops[-1][1]
        return col.resize((W, H))

    sky_grad = grad([(0.0, (97, 77, 140)), (0.28, (219, 133, 140)), (0.5, (255, 178, 107)), (1.0, (255, 178, 107))])
    texture = Image.merge("RGB", [lum.point(lambda v: min(255, int(175 + v * 0.38)))] * 3)
    sky_col = ImageChops.multiply(sky_grad, texture)
    # --- land: dimmer, warm highlights, violet shadows, low sun from the right
    warm = ImageChops.multiply(rgb, Image.new("RGB", (W, H), (255, 214, 178)))
    warm = Image.eval(warm, lambda v: int(v * 0.80))
    shade = lum.point(lambda v: max(0, min(255, int((150 - v) * 2.2))))
    land = Image.composite(Image.blend(warm, Image.new("RGB", (W, H), (58, 50, 112)), 0.35), warm, shade)
    sun = Image.linear_gradient("L").rotate(90, expand=True).resize((W, H)).point(
        lambda v: int(max(0, 255 - v) * 0.55))         # strongest at the right edge
    sun = ImageChops.multiply(sun, lum)
    land = ImageChops.add(land, Image.merge("RGB", (sun.point(lambda v: int(v * 0.32)),
                                                    sun.point(lambda v: int(v * 0.14)),
                                                    sun.point(lambda v: 0))))
    graded = Image.composite(sky_col, land, sky)
    return Image.blend(rgb, graded, max(0.0, min(1.0, amount)))


def _night_image(path, step):
    """Mendel's daylight portrait darkened and tinted blue by `step`
    (1.._NIGHT_STEPS; _NIGHT_STEPS = full night), so he can stand in the
    dark garden too. Cached per (file, step). Returns a PhotoImage, or
    None if anything goes wrong (the plain daylight image is used then)."""
    key = (path, step)
    if key in _night_cache:
        return _night_cache[key]
    try:
        from PIL import Image, ImageEnhance, ImageTk
        d = step / float(_NIGHT_STEPS)
        im = Image.open(path).convert("RGBA")
        r, g, b, a = im.split()
        rgb = Image.merge("RGB", (r, g, b))
        tw = _twilight_amount(d)
        if tw > 0:
            try:
                rgb = _twilight_grade(rgb, tw)
            except Exception:
                pass
        rgb = ImageEnhance.Brightness(rgb).enhance(1.0 - 0.58 * d)
        tint = Image.new("RGB", rgb.size, (28, 44, 96))
        rgb = Image.blend(rgb, tint, 0.22 * d)
        r, g, b = rgb.split()
        photo = ImageTk.PhotoImage(Image.merge("RGBA", (r, g, b, a)))
    except Exception:
        photo = None
    _night_cache[key] = photo
    return photo


# ---- Rain: dimmed picture with slanted streaks falling ---------------------
_RAIN_FRAMES = 20              # one loop = 1 s (20 frames of 50 ms)
_WINTER_HOURS = (6, 14, 22)    # winter: Mendel only appears at the weather measurements
_RAIN_LEAVE_DELAY_S = 5.0       # real seconds of rain before Gregor goes indoors
                                # (real time, so it works at every speed)
_RAIN_FRAME_MS = 50
_SNOW_FRAME_MS = 67             # (snow: 72 frames, a 4.8 s loop)
_RAIN_STYLES = {            # name -> (streaks per 158x265 px, dimming 0-1)
    "rain": (130, 0.85),
    "storm": (230, 1.0),
    "snow": (70, 0.30),
}
_SNOW_FRAMES = 72               # snow falls slowly, so its loop is longer


def _slow_tk():
    """A Mac with the old Tk 8.6: every new picture repaints far more of the
    window there, so the rain and snow move in fewer, bigger steps (as fast
    as everywhere else, just less fluid). Tk 9 swaps pictures cheaply."""
    try:
        import tkinter
        return sys.platform == "darwin" and float(tkinter.TkVersion) < 9.0
    except Exception:
        return False


def _frame_step(style):
    """Frames moved on per tick: 1, or several on a slow Tk."""
    if not _slow_tk():
        return 1
    return 3 if style == "snow" else 4          # ~5 pictures a second


def _frame_ms(style):
    base = _SNOW_FRAME_MS if style == "snow" else _RAIN_FRAME_MS
    return base * _frame_step(style)


def _anim_on(app):
    """Game Settings > "Animate rain and snow in Mendel's picture"."""
    return bool(getattr(app, "_portrait_weather_anim", True))


def _nframes(style):
    return _SNOW_FRAMES if style == "snow" else _RAIN_FRAMES
_rain_overlays = {}         # (size, style) -> [RGBA overlay per frame]
_rain_photos = {}           # (path, style, frame) -> PhotoImage (current picture only)
_rain_photos_for = [None]


def _rain_overlay_frames(size, style):
    key = (size, style)
    if key in _rain_overlays:
        return _rain_overlays[key]
    from PIL import Image, ImageDraw
    w, h = size
    count = int(_RAIN_STYLES[style][0] * (w * h) / (158 * 265.0))
    rnd = random.Random(7)
    drops = []
    for _ in range(count):
        drops.append((rnd.uniform(-20, w + 20), rnd.uniform(0, h),
                      rnd.choice((1, 2)),            # speed (whole laps -> seamless loop)
                      rnd.randint(9, 17), rnd.randint(70, 140)))
    frames = []
    if style == "snow":
        import math
        flakes = []
        for _ in range(count):
            flakes.append((rnd.uniform(0, w), rnd.uniform(0, h),
                           rnd.choice((1, 1, 2)),         # radius
                           rnd.uniform(0, 6.283),         # sway phase
                           rnd.uniform(3, 8),             # sway width
                           rnd.randint(170, 240)))
        n = _SNOW_FRAMES
        for f in range(n):
            layer = Image.new("RGBA", size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            for x0, y0, rad, ph, sw, a in flakes:
                y = (y0 + (f / float(n)) * h) % h
                x = x0 + sw * math.sin(6.283 * f / n + ph)
                d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=(250, 252, 255, a))
            frames.append(layer)
        _rain_overlays[key] = frames
        return frames
    slant = 0.32
    for f in range(_RAIN_FRAMES):
        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for x, y0, sp, ln, a in drops:
            y = (y0 + (f / float(_RAIN_FRAMES)) * h * sp) % (h + ln) - ln
            d.line([(x, y), (x - ln * slant, y + ln)], fill=(205, 220, 240, a), width=1)
        frames.append(layer)
    _rain_overlays[key] = frames
    return frames


def _rain_image(path, style, frame, step=0, flash=False, whole_loop=True):
    """The picture at `path`, dimmed, with rain streaks (animation frame
    `frame`). PhotoImages are kept only for the picture currently shown,
    so memory stays small; the overlays themselves are built once."""
    if _rain_photos_for[0] != (path, style, step):
        _rain_photos.clear()
        _rain_photos_for[0] = (path, style, step)
    key = (path, style, step, frame, flash)
    if key in _rain_photos:
        return _rain_photos[key]
    if not _rain_photos and not flash and whole_loop:               # first frame of this picture:
        for f in range(_nframes(style)):               # build the whole loop now so
            if f != frame % _nframes(style):              # the animation never stalls
                _rain_image_build(path, style, f, step, False)
    return _rain_image_build(path, style, frame, step, flash)


_rain_bases = {}            # (path, style, step, flash) -> the dimmed picture (RGBA)


def _rain_image_build(path, style, frame, step, flash=False):
    key = (path, style, step, frame, flash)
    try:
        from PIL import Image, ImageTk
        bkey = (path, style, step, flash)
        im = _rain_bases.get(bkey)
        if im is None:
            if len(_rain_bases) > 8:
                _rain_bases.clear()
            im = _rain_bases[bkey] = _rain_base(path, style, step, flash)
        im = Image.alpha_composite(im, _rain_overlay_frames(im.size, style)[frame % _nframes(style)])
        photo = ImageTk.PhotoImage(im)
    except Exception:
        photo = None
    _rain_photos[key] = photo
    return photo


def _rain_base(path, style, step, flash):
    """The picture dimmed for the weather (and the hour), without drops."""
    from PIL import Image, ImageEnhance
    amt = _RAIN_STYLES[style][1]
    im = Image.open(path).convert("RGBA")
    r, g, b, a = im.split()
    rgb = Image.merge("RGB", (r, g, b))
    if step > 0:                                  # dusk/night as well
        dn = step / float(_NIGHT_STEPS)
        rgb = ImageEnhance.Brightness(rgb).enhance(1.0 - 0.58 * dn)
        rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (28, 44, 96)), 0.22 * dn)
    rgb = ImageEnhance.Brightness(rgb).enhance(1 - 0.40 * amt)
    rgb = ImageEnhance.Color(rgb).enhance(1 - 0.30 * amt)
    rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (70, 84, 110)), 0.16 * amt)
    r, g, b = rgb.split()
    if flash:                                     # lightning: bright, bluish-white
        rgb = ImageEnhance.Brightness(Image.merge("RGB", (r, g, b))).enhance(2.3)
        rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (225, 235, 255)), 0.30)
        r, g, b = rgb.split()
    return Image.merge("RGBA", (r, g, b, a))


def _pick(pool, avoid=None):
    choices = [(m, w) for m, w in pool if m != avoid] or list(pool)
    total = sum(w for _, w in choices)
    r = random.uniform(0, total)
    for mood, w in choices:
        r -= w
        if r <= 0:
            return mood
    return choices[-1][0]


def IDLE_OR_ACTIVE(p):
    return _IDLE_MOODS if p._idle else _ACTIVE_MOODS


class MendelPortrait:
    def __init__(self, app, label):
        self.app = app
        self.label = label
        self.mood = "looking"
        self._shown = None            # (mood, season) currently displayed
        self._next_change = time.monotonic() + CHANGE_EVERY_S
        self._watering_until = 0.0
        self._last_input = time.monotonic()
        self._idle = False
        self._stressed = False
        self._job = None
        self._tutorial_owned = False
        self._scenes = _scan_scenes()
        self._scene_choice = {}       # (kind, season) -> chosen path
        self._dark_state = None       # follows the garden's day/night level
        self._garden_level = None
        self._night_step = 0          # 0 = day ... _NIGHT_STEPS = full night
        self._rain_frame = 0
        self._lightning = False
        self._rain_ctx = None       # (path, style, step, key_base) of the picture raining
        self._rain_ticks = 0
        self._rain_started = None     # sim hour the current rain began
        self._rain_job = None

    # ------------------------------------------------------------------
    def start(self):
        try:
            for seq in ("<Motion>", "<Key>", "<Button>"):
                self.app.root.bind_all(seq, self._on_input, add="+")
        except Exception:
            pass
        self._apply()
        self._job = self.app.root.after(TICK_MS, self._tick)

    def _tut_owns(self):
        """True while the tutorial owns the portrait (Cyril, or Mendel on
        the dialogue's own lines). Between lectures the tutorial hands it
        back (app._tutorial_portrait_free) and this class takes over."""
        return (bool(getattr(self.app, "_tutorial_active", False))
                and not getattr(self.app, "_tutorial_portrait_free", False))

    def _on_input(self, event=None):
        self._last_input = time.monotonic()

    # ------------------------------------------------------------------
    def _season(self):
        s = getattr(self.app, "_bg_current_season", None)
        return s if s in _SEASONS else "spring"

    def _path(self, mood, season):
        # Planting has a second picture per season for some variety; the
        # one for the current planting is chosen in _show_action.
        if mood == "planting" and getattr(self, "_planting_variant", ""):
            alt = os.path.join(MENDEL_DIR,
                               f"mendel_planting{self._planting_variant}_{season}.png")
            if os.path.isfile(alt):
                return alt
        return os.path.join(MENDEL_DIR, f"mendel_{mood}_{season}.png")

    def _garden_stressed(self):
        """True if any living plant is overwatered or nearly dried out."""
        try:
            for tile in self.app._all_plot_tiles():
                p = tile.plant
                if p is None or not getattr(p, "alive", True):
                    continue
                w = getattr(p, "water", 50)
                if w <= _DRY_AT_OR_BELOW or w > _OVERWATERED_ABOVE:
                    return True
        except Exception:
            pass
        return False

    def _next_mood(self, pool, avoid=None):
        if self._stressed and random.random() < _WORRY_CHANCE:
            return _WORRY_MOOD
        return _pick(pool, avoid)

    def _raining(self):
        try:
            # Also in the tutorial: his pictures go indoors in the rain
            # (planting etc. there is still allowed — those rules check
            # the tutorial themselves).
            return self.app.garden.weather in ("🌧", "⛈")
        except Exception:
            return False

    def _winter_now(self):
        try:
            if getattr(self.app, "_tutorial_active", False):
                return False
            return int(self.app.garden.month) in (12, 1, 2)
        except Exception:
            return False

    def _mendel_away(self):
        """True during the hours Mendel is at dinner, studying or asleep
        (same window as GardenApp._night_gate) — and whenever it rains,
        since he stays indoors then."""
        try:
            hour = int(getattr(self.app.garden, "clock_hour", 8)) % 24
        except Exception:
            return False
        # Evaluated every time (not short-circuited) so the rain timer
        # also runs through the night: rain that began at 3 a.m. has
        # already lasted long enough when Gregor would appear at 6.
        rain_away = self._rain_away()
        if self._winter_now():
            # In winter he only comes out for the weather measurements.
            return hour not in _WINTER_HOURS
        # Garden hours 6:00-19:00.
        return hour >= 19 or hour < 6 or rain_away

    def _sim_hours(self):
        """The simulated time as a running hour count (None if unknown)."""
        try:
            import datetime as dt
            g = self.app.garden
            d = dt.date(int(g.year), int(g.month), int(g.day_of_month))
            return d.toordinal() * 24 + int(g.clock_hour)
        except Exception:
            return None

    def _rain_away(self):
        """True once it has been raining for _RAIN_LEAVE_DELAY_S seconds —
        Gregor doesn't run indoors the instant the first drop falls, but
        doesn't stay out for long either (real seconds, not game hours,
        so it is the same at every speed, Real Time included)."""
        import time as _t
        if not self._raining():
            self._rain_started = None
            return False
        now = _t.monotonic()
        if self._rain_started is None:
            self._rain_started = now
            # look again once the time is up, even if nothing else changes
            try:
                self.label.after(int(_RAIN_LEAVE_DELAY_S * 1000) + 150, self.refresh)
            except Exception:
                pass
        return now - self._rain_started >= _RAIN_LEAVE_DELAY_S

    def _rain_style(self):
        """"rain" / "storm" while it rains (never in the tutorial or while
        fast-forwarding), else None."""
        try:
            # In the tutorial only while Cyril has the portrait — Mendel's
            # own pictures between the lectures do show the rain.
            if self._tut_owns() or getattr(self.app, "fast_forward", False):
                return None
            w = self.app.garden.weather
            if "❄" in str(w):
                return "snow"
            return "storm" if w == "⛈" else ("rain" if w == "🌧" else None)
        except Exception:
            return None

    def set_lightning(self, on):
        """Lightning flash on/off (only has an effect during a storm)."""
        on = bool(on) and self._rain_style() == "storm"
        if on != self._lightning:
            self._lightning = on
            if not self._tut_owns():
                self._apply()

    def _rain_anim_tick(self):
        self._rain_job = None
        try:
            if not (self._shown and "rain" in self._shown):
                return
            style = self._rain_style()
            # Not on screen (minimised / other tab): don't redraw, just look again later.
            try:
                if not self.label.winfo_viewable():
                    self._rain_job = self.app.root.after(500, self._rain_anim_tick)
                    return
            except Exception:
                pass
            if not _anim_on(self.app):
                # still picture: no frames, only a look once a second
                # whether the weather or the picture has changed
                self._apply()
                if self._shown and "rain" in self._shown and self._rain_job is None:
                    self._rain_job = self.app.root.after(1000, self._rain_anim_tick)
                return
            self._rain_ticks += 1
            self._rain_frame = ((self._rain_frame + _frame_step(style or "rain"))
                                % _nframes(style or "rain"))
            ctx = self._rain_ctx
            locked = time.monotonic() < getattr(self.app, "_portrait_locked_until", 0.0)
            # Fast path: same picture, same weather -> just swap in the next
            # prepared frame. A full re-check (_apply) once a second.
            if (style and ctx and ctx[1] == style and not locked
                    and not self._tut_owns()
                    and self._rain_ticks % max(1, 1000 // _frame_ms(style))):
                path, _st, step, base = ctx
                img = _rain_image(path, style, self._rain_frame, step, self._lightning)
                if img is not None:
                    self.label.configure(image=img)
                    self.label.image = img
                    self._shown = base + (step, "rain", style, self._rain_frame,
                                          self._lightning and style == "storm")
                    self._rain_job = self.app.root.after(_frame_ms(style), self._rain_anim_tick)
                    return
            self._apply()
        except Exception:
            pass

    def _scene_order(self):
        """Scene kinds to try, best first: a rainy-day scene while it
        rains (if there is one), then night or day by the garden's light."""
        dark = self._is_dark()
        order = ("night", "day") if dark else ("day", "night")
        if self._raining() and not dark:
            order = ("rain",) + order
        return order

    def on_light_changed(self, level):
        """Called by the garden every time it works out its day/night
        brightness (0 = night, 1 = full day, before any rain dimming).
        The portrait follows the same value, with a little hysteresis so
        it doesn't flicker around the half-way point, and redraws as soon
        as it flips."""
        try:
            self._garden_level = float(level)
            was = self._dark_state
            if self._garden_level < _DARK_ENTER:
                self._dark_state = True
            elif self._garden_level > _DARK_LEAVE:
                self._dark_state = False
            elif self._dark_state is None:
                self._dark_state = self._garden_level < 0.5
            step = self._current_night_step()
            changed_step = step != self._night_step
            self._night_step = step
            if (self._dark_state != was or changed_step) and not self._tut_owns():
                self._apply()
        except Exception:
            pass

    def _current_night_step(self):
        """How far into the night the garden is, in whole steps, so
        Mendel's portrait darkens in step with the tiles."""
        try:
            if (self._garden_level is None
                    or not getattr(self.app, "enable_daynight", True)):
                return 0
            return max(0, min(_NIGHT_STEPS,
                              int(round((1.0 - self._garden_level) * _NIGHT_STEPS))))
        except Exception:
            return 0

    def _is_dark(self):
        # Same brightness the garden tiles are showing right now.
        if (self._dark_state is not None
                and getattr(self.app, "enable_daynight", True)):
            return bool(self._dark_state)
        try:
            import datetime as dt
            g = self.app.garden
            d = dt.date(int(g.year), int(g.month), int(g.day_of_month))
            light = self.app._compute_light_factor(d, float(g.clock_hour))
            return light < _DARK_BELOW
        except Exception:
            hour = int(getattr(self.app.garden, "clock_hour", 8)) % 24
            return hour >= 21 or hour < 5

    def _garden_only(self):
        return bool(getattr(self.app, "_garden_only_portrait", False))

    def _garden_scene_path(self):
        """The Mendel-less garden image for the current season: the night
        one when it is dark, else the day one (each falls back to the
        other kind); None if there are no scene images at all."""
        season = self._season()
        order = self._scene_order()
        for kind in order:
            files = self._scenes.get(kind, {}).get(season)
            if files:
                key = (kind, season)
                if self._scene_choice.get(key) not in files:
                    self._scene_choice[key] = random.choice(files)
                return self._scene_choice[key]
        return None

    def _scene_path(self):
        """Path of the Mendel-less scene to show right now, or None."""
        if not self._mendel_away():
            return None
        season = self._season()
        order = self._scene_order()
        for kind in order:
            files = self._scenes.get(kind, {}).get(season)
            if files:
                key = (kind, season)
                if self._scene_choice.get(key) not in files:
                    self._scene_choice[key] = random.choice(files)
                return self._scene_choice[key]
        return None

    def _apply(self, force=False):
        # The tutorial's own picture (Cyril...) is never to be overwritten.
        # (refresh() clears the tutorial flag first, so it still works.)
        if self._tut_owns():
            return
        # While an action image (watering / planting) has priority, only it
        # may be shown.
        if (time.monotonic() < getattr(self.app, "_portrait_locked_until", 0.0)
                and self.mood not in _ACTION_MOODS):
            return
        season = self._season()
        scene = self._garden_scene_path() if self._garden_only() else self._scene_path()
        if scene:
            key = ("scene", scene)
            path = scene
        else:
            key = (self.mood, season)
            path = self._path(self.mood, season)
        is_night_scene = bool(scene) and any(
            scene in files for files in self._scenes.get("night", {}).values())
        step = 0 if is_night_scene else self._night_step
        if not getattr(self.app, "enable_daynight", True):
            step = 0
        # 20 July: the birthday hat, once its pod was harvested (birthday.py)
        hat = False
        if not scene:
            try:
                import birthday as _bd
                hat = _bd.hat_on(self.app)
            except Exception:
                hat = False
        rain = self._rain_style()
        if rain:
            self._rain_ctx = (path, rain, step, key)
            key = key + (step, "rain", rain, self._rain_frame, self._lightning and rain == "storm")
        else:
            key = key + (step,)
        if hat:
            key = key + ("hat",)
        if key == self._shown and not force:
            return
        if not os.path.isfile(path):
            return
        try:
            img = None
            if rain:
                img = _rain_image(path, rain, self._rain_frame, step, self._lightning,
                                  whole_loop=_anim_on(self.app))
            if img is None:
                img = _night_image(path, step) if step > 0 else None
            if img is None:
                img = safe_image(path)
            if hat:
                img = self._with_hat(img, key) or img
            self.label.configure(image=img)
            self.label.image = img
            self._shown = key
            # Keep the rain falling (about 10 swaps a second between
            # pictures that are already built — very cheap).
            if rain and self._rain_job is None:
                self._rain_job = self.app.root.after(
                    _frame_ms(rain) if _anim_on(self.app) else 1000, self._rain_anim_tick)
        except Exception:
            pass

    _hat_cache = {}

    def _with_hat(self, img, key):
        """The picture with Mendel's birthday hat on (cached per picture)."""
        hit = MendelPortrait._hat_cache.get(key)
        if hit is not None:
            return hit
        try:
            from PIL import ImageTk
            import birthday as _bd
            pil = _bd.portrait_with_hat(ImageTk.getimage(img), self.mood)
            out = ImageTk.PhotoImage(pil, master=self.label)
        except Exception:
            return None
        if len(MendelPortrait._hat_cache) > 40:
            MendelPortrait._hat_cache.clear()
        MendelPortrait._hat_cache[key] = out
        return out

    def refresh(self):
        """Re-apply the current expression (e.g. after the tutorial ended)."""
        if self._tut_owns():
            return
        self._tutorial_owned = False
        self._apply(force=True)

    # ------------------------------------------------------------------
    def show_watering(self):
        self._show_action("watering", WATERING_SHOW_S)

    def show_planting(self):
        self._show_action("planting", PLANTING_SHOW_S)

    def _show_action_in_tutorial(self, mood, secs):
        """During the tutorial the portrait belongs to Cyril (or Mendel on
        the "your turn" lines): flash the action image for `secs`, then
        put back whatever the dialogue was showing."""
        if getattr(self, "_tut_action", False):
            return
        path = self._path(mood, self._season())
        if not os.path.isfile(path):
            return
        try:
            self._tut_prev = getattr(self.label, "image", None)
            img = safe_image(path)
            self.label.configure(image=img)
            self.label.image = img
            self._tut_action = True
            # Nothing (Cyril, Mendel's tutorial image...) may overwrite it
            # until it is over (see tutorial._portrait_locked).
            self.app._portrait_locked_until = time.monotonic() + secs
            self.app.root.after(int(secs * 1000), self._end_tutorial_action)
        except Exception:
            self._tut_action = False

    def _end_tutorial_action(self):
        self._tut_action = False
        try:
            if not self._tut_owns():
                self.refresh()          # tutorial ended meanwhile
                return
            dlg = getattr(self.app, "_tutorial_dialogue", None)
            if dlg is not None and getattr(dlg, "_speaker", None):
                if getattr(dlg, "_mendel_shown", False):
                    dlg._show_mendel_portrait()
                else:
                    dlg._caption_speaker = None     # force a redraw
                    dlg._apply_speaker_caption(dlg._speaker)
            elif getattr(self, "_tut_prev", None) is not None:
                self.label.configure(image=self._tut_prev)
                self.label.image = self._tut_prev
        except Exception:
            pass

    def _show_action(self, mood, secs):
        if mood == "planting" and not getattr(self, "_tut_action", False) \
                and self.mood not in _ACTION_MOODS:
            self._planting_variant = random.choice(("", "2"))
        if self._garden_only():
            return          # no Mendel in "garden view only"
        if self._tut_owns():
            self._show_action_in_tutorial(mood, secs)
            return
        # Repeated actions don't extend the display; one exact timer
        # (not the 1 s tick) ends it. An action image that is already
        # showing (watering or planting) is left alone.
        if self.mood in _ACTION_MOODS:
            return
        # Missing image for this season -> leave the portrait as it is.
        if not os.path.isfile(self._path(mood, self._season())):
            return
        self.mood = mood
        self._apply()
        self.app._portrait_locked_until = time.monotonic() + secs
        try:
            self.app.root.after(int(secs * 1000), self._end_action)
        except Exception:
            self._watering_until = time.monotonic() + secs

    def _end_action(self):
        if self.mood not in _ACTION_MOODS:
            return
        self.mood = self._next_mood(IDLE_OR_ACTIVE(self))
        self._next_change = time.monotonic() + CHANGE_EVERY_S
        self._apply()

    _end_watering = _end_action

    def _tick(self):
        self._job = None
        try:
            if self._tut_owns():
                # The tutorial swaps in Cyril's portrait — hands off.
                self._tutorial_owned = True
                self._job = self.app.root.after(TICK_MS, self._tick)
                return
            if self._tutorial_owned:
                self.refresh()

            now = time.monotonic()
            stressed = self._garden_stressed()
            if stressed != self._stressed:
                self._stressed = stressed
                if self.mood not in _ACTION_MOODS:
                    # Worry sets in (or passes) right away.
                    self.mood = (_WORRY_MOOD if stressed
                                 else _pick(_IDLE_MOODS if self._idle else _ACTIVE_MOODS))
                    self._next_change = now + CHANGE_EVERY_S
            if self.mood in _ACTION_MOODS:
                if self._watering_until and now >= self._watering_until:
                    self._watering_until = 0.0
                    self.mood = self._next_mood(_ACTIVE_MOODS)
                    self._next_change = now + CHANGE_EVERY_S
            else:
                idle = (now - self._last_input) >= IDLE_AFTER_S
                if idle != self._idle:
                    # Switched between active and idle: change right away.
                    self._idle = idle
                    self.mood = self._next_mood(_IDLE_MOODS if idle else _ACTIVE_MOODS, self.mood)
                    self._next_change = now + CHANGE_EVERY_S
                elif now >= self._next_change:
                    pool = _IDLE_MOODS if idle else _ACTIVE_MOODS
                    self.mood = self._next_mood(pool, self.mood)
                    self._next_change = now + CHANGE_EVERY_S + random.uniform(-5, 5)
            self._apply()
        except Exception:
            pass
        try:
            self._job = self.app.root.after(TICK_MS, self._tick)
        except Exception:
            pass
