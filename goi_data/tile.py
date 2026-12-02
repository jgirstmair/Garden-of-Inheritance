"""
Tile Canvas Module

Provides the TileCanvas widget for displaying individual garden plots.
Each tile shows a plant's icon, health bar, water bar, and status badges.
"""

import math
import random
import tkinter as tk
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


_STATIC_TAGS = frozenset({"plant_img", "badge_group", "p_badge", "e_badge",
                          "bang_badge", "sel_border", "water_items",
                          "health_items", "tile_label", "bg"})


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
        
        self._icon_default_xy = (self.w // 2 + self.water_thick // 2,
                                 self.w // 2 - (self.health_thick // 2) - icon_lift + icon_drop)
        self.img_item = self.create_image(
            *self._icon_default_xy,
            image=None,
            tags="plant_img"
        )
    
    def _place_plant_icon(self):
        """Drawn ("Grown") plants stand on the health bar / hearts: their
        picture is anchored at the bottom, so tall plants never grow out of
        the top of the plot. Classic pictures keep their centred spot."""
        try:
            key = getattr(self.plant, "_icon_key", None) if self.plant is not None else None
            grown = isinstance(key, tuple) and bool(key) and key[0] == "grown"
            x0, y0 = self._icon_default_xy
            if grown:
                hearts = bool(getattr(self.app, "_health_hearts_enabled", False))
                top = getattr(self, "_hearts_top_y", None) if hearts else None
                base_y = (top if top is not None else self.hb_y_start) + 3
                if hearts and top is not None:
                    base_y = top + 3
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

    # Snow lying ON a sown seed / young seedling (drawn above its picture):
    # the seed is under the snow, a seedling pokes out of it.
    _SNOW_TOP_CACHE = {}

    def _snow_top_photo(self, w, h, level):
        key = (w, h, level)
        ph = self._SNOW_TOP_CACHE.get(key)
        if ph is not None or not _PIL_AVAILABLE:
            return ph
        try:
            import random as _r
            from PIL import ImageDraw as _D, ImageFilter as _F
            S = 3
            # transparent snow colour (not black): no dark fringe when blurred
            im = _PilImage.new("RGBA", (w * S, h * S), (238, 243, 249, 0))
            d = _D.Draw(im)
            a = int(245 * min(1.0, 0.35 + level / 7.0))
            rng = _r.Random(w * 31 + h)
            # a low drift: a few overlapping soft mounds
            for i in range(7):
                cx = rng.uniform(0.15, 0.85) * w * S
                rx = rng.uniform(0.18, 0.34) * w * S
                ry = rng.uniform(0.45, 0.8) * h * S
                d.ellipse((cx - rx, h * S - ry, cx + rx, h * S + ry * 0.6),
                          fill=(238, 243, 249, a))
            im = im.filter(_F.GaussianBlur(S * 1.2)).resize((w, h), _PilImage.LANCZOS)
            ph = _PilImageTk.PhotoImage(im)
        except Exception:
            ph = None
        self._SNOW_TOP_CACHE[key] = ph
        return ph

    def _update_snow_top(self):
        """A sown seed (not yet come up) lies under the snow: its picture
        is hidden while the plot is snowed over."""
        try:
            p = self.plant
            cover = float(getattr(self, "snow_cover", 0.0) or 0.0)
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

        # Allele reveal-on-hover — only shows once _genotype_revealed has
        # been set (via the Genotype Viewer's own Reveal button on any
        # plant; see GardenApp._format_plant_alleles_for_hover), and only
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
        return self.plant is None or not getattr(self.plant, 'alive', True)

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

    def _render_empty(self):
        """Render an empty plot — label only, no icon (seedling is the first stage)."""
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
                self.itemconfig(self.img_item, image=img)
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
        """Plant number (or "dead"): only on hover (or when the game wants
        all numbers shown)."""
        try:
            if self.plant is None:
                self._id_sign_sync()
                return
            text = str(self.itemcget(self.label_item, "text"))
            always = bool(getattr(self.app, "_always_show_plant_ids", False))
            show = always or getattr(self, "_mouse_over", False) or text.endswith("!")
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
            if shown:
                x1, y1, x2, y2 = self.bbox(self.label_item)
                left = x1 - 3
                self.coords(self.label_bg, left, -1, self.w + 1, y2 + 1)
                self.itemconfig(self.label_bg, state="normal")
                self._stack_raise("tile_label")
            else:
                self.itemconfig(self.label_bg, state="hidden")
        except Exception:
            pass

    def _render_alive(self):
        """Render a living plant with all UI elements."""
        # Label
        try:
            plant_id = getattr(self.plant, 'id', '')
            self.itemconfig(self.label_item, text=f"#{plant_id}", state="normal")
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
                self.itemconfig(self.img_item, image=img_obj)
            else:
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
                show_bang = False
            
            # (Pollen ready used to be shown as "#89!" on the plot; the
            # Inspect window shows it now, so the plot keeps its plain number.)
            self.itemconfig("bang_badge", state="hidden")
            try:
                pid = getattr(self.plant, "id", "")
                self.itemconfig(self.label_item, text=f"#{pid}")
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

    _BADGE_LEFT = 1      # x of the first badge (the plot's very top-left)
    _BADGE_GAP = 2

    def _place_badges(self, e_shown):
        """E (emasculated) in the very top-left corner of the plot and P
        (pollinated) right next to it — or in the corner itself when there
        is no E — so neither covers the plant number (top-right)."""
        try:
            s = getattr(self, "badge_size", 18)
            e_x = self._BADGE_LEFT
            p_x = self._BADGE_LEFT + ((s + self._BADGE_GAP) if e_shown else 0)
            for tag, attr, x in (("e_badge", "_e_badge_x", e_x),
                                 ("p_badge", "_p_badge_x", p_x),
                                 ("bang_badge", "_bang_badge_x", p_x)):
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

    def _try_set_bg_image(self) -> bool:
        """
        Look up (or lazily bake) the PhotoImage for the current
        (mode, season, variant, lighting_bucket, snow_bucket) and swap it
        onto bg_img_item.  Returns True on success, False if not ready.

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
            snow_bkt    = min(7, round(self.snow_cover * 7))

            # Winter always shows autumn textures as its base — winter textures
            # only appear when it's actually snowing (on any season).
            base_season = 'autumn' if season == 'winter' else season

            # When winter falls back to autumn, limit to grass_autumn1-5 /
            # soil_autumn1-5 so the heavier autumn variants don't appear
            # in winter. Cap vi to 4 (0-indexed → files 1-5).
            if season == 'winter':
                vi = min(vi, 4)

            bucket = self._lighting_bucket

            key = (mode, base_season, vi, bucket, snow_bkt)
            if key == self._bg_cache_key:
                return True   # nothing changed — zero tkinter calls

            # ── Lazily bake PhotoImage ────────────────────────────────────
            if cache is None:
                cache = {}
                app._bg_photo_cache = cache

            if key not in cache:
                base = _find_base_image(pil_imgs, mode, base_season, vi, bucket)
                if base is None:
                    return False

                if snow_bkt > 0:
                    # Snow on any season blends from base toward winter textures.
                    t = (snow_bkt / 7.0) ** 0.75
                    winter_tex = _find_base_image(pil_imgs, mode, 'winter', vi, bucket)
                    if winter_tex is not None:
                        img = _PilImage.blend(
                            base.convert('RGBA'),
                            winter_tex.convert('RGBA'), t)
                    else:
                        img = base
                else:
                    img = base
                # Soil and grass are opaque: without an alpha channel the
                # picture is copied rather than blended when drawn (cheaper,
                # above all on the Mac).
                try:
                    if img.mode == "RGBA" and img.getchannel("A").getextrema()[0] >= 255:
                        img = img.convert("RGB")
                except Exception:
                    pass
                cache[key] = _PilImageTk.PhotoImage(img)

            self.itemconfig(self.bg_img_item, image=cache[key])
            self._bg_cache_key = key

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
                    self.itemconfig(self._bg_img_item2, image=cache[key])
                except Exception:
                    pass

            return True

        except Exception:
            return False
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
        cover = self.snow_cover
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

    def set_snow_cover(self, cover: float):
        """
        Update snow coverage (0.0–1.0) and refresh tile colours.

        Called each simulated hour by the garden app.  Uses the last colour
        the day/night system passed to set_soil_color() so snow blends
        correctly on top of whatever lighting is active.
        """
        cover = max(0.0, min(1.0, float(cover)))
        if abs(cover - self.snow_cover) < 0.004:
            return                                 # skip trivial updates
        self.snow_cover = cover
        self._update_snow_top()                    # snow over a seed / seedling
        self._bg_cache_key = None                  # force image rebake with new snow level
        last = getattr(self, "_last_applied_hex", self.soil.lstrip("#") and self.soil)
        self.set_soil_color(last)                  # re-composite with new cover
