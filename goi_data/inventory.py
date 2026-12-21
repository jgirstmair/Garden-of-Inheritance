"""
Inventory Module

Manages the inventory system for seeds and pollen in the Pea Garden simulation.
Provides dataclasses for inventory items and a popup UI for browsing/managing them.
"""

from collections import defaultdict
from dataclasses import dataclass, field
import re
from typing import List, Literal, Optional, Callable

import tkinter as tk
from tkinter import Toplevel, ttk

from plant import Plant, STAGE_NAMES
from icon_loader import *


class _FlatIconButton(tk.Label):
    """
    Local copy of Garden-of-Inheritance.py's _FlatIconButton (same
    reasoning applies here: on macOS, tk.Button ignores bg/fg/relief/
    activebackground styling entirely and always shows native chrome —
    a visible box — regardless of what's configured; tk.Label doesn't
    have that problem). Duplicated here rather than imported, since
    Garden-of-Inheritance.py imports FROM this module (PollenChooserPopup
    etc.), so importing the other way would be circular.
    """
    def __init__(self, parent, text="", image=None, compound=None,
                 command=None, bg="#F4F4F4", fg="black", hover_bg="#E4E4E4",
                 disabled_bg="#F4F4F4", disabled_fg="#999999",
                 font=("Segoe UI", 12), padx=12, pady=6, **kwargs):
        self._base_bg = bg
        self._base_fg = fg
        self._hover_bg = hover_bg
        self._disabled_bg = disabled_bg
        self._disabled_fg = disabled_fg
        self._command = command
        self._enabled = True

        super().__init__(parent, text=text, image=image, compound=compound,
                          bg=bg, fg=fg, font=font, padx=padx, pady=pady,
                          cursor="hand2", relief="flat", bd=0,
                          highlightthickness=0, anchor="w", **kwargs)
        if image is not None:
            self.image = image  # keep a reference so it isn't garbage-collected

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, event=None):
        if self._enabled:
            tk.Label.configure(self, bg=self._hover_bg)

    def _on_leave(self, event=None):
        if self._enabled:
            tk.Label.configure(self, bg=self._base_bg)

    def _on_click(self, event=None):
        if self._enabled and self._command:
            self._command()

    def configure(self, cnf=None, **kwargs):
        if cnf:
            kwargs.update(cnf)
        if "state" in kwargs:
            state = kwargs.pop("state")
            self._enabled = (state != "disabled")
            if self._enabled:
                tk.Label.configure(self, bg=self._base_bg, fg=self._base_fg,
                                    cursor="hand2")
            else:
                tk.Label.configure(self, bg=self._disabled_bg, fg=self._disabled_fg,
                                    cursor="arrow")
        if "activebackground" in kwargs:
            self._hover_bg = kwargs.pop("activebackground")
        kwargs.pop("activeforeground", None)
        # Keep _base_bg/_base_fg in sync with any explicit bg/fg change —
        # without this, the next <Leave> would revert to whatever
        # _base_bg was at construction time, undoing this call's color.
        if "bg" in kwargs:
            self._base_bg = kwargs["bg"]
        if "fg" in kwargs:
            self._base_fg = kwargs["fg"]
        if kwargs:
            tk.Label.configure(self, **kwargs)

    config = configure


# ============================================================================
# Inventory Item Classes
# ============================================================================

@dataclass
class InventoryItem:
    """Base class for inventory items."""
    name: str
    id: int


@dataclass
class Seed(InventoryItem):
    """
    Represents a harvested seed.
    
    Contains genetic information and lineage data for planting.
    """
    source_id: int  # Maternal plant ID
    donor_id: Optional[int]  # Paternal plant ID (None for selfed seeds)
    traits: dict
    generation: int
    pod_index: int
    genotype: dict
    ancestry: List

    def __repr__(self):
        return f"Seed({self.label}, Traits: {self.traits})"

    def is_selfed(self) -> bool:
        """Check if this seed is from self-pollination."""
        return self.donor_id is None

    def get(self, key, default=None):
        """Get attribute value with fallback."""
        return getattr(self, key, default)


@dataclass
class Pollen(InventoryItem):
    """
    Represents collected pollen from a plant.
    
    Contains genetic information and expiration tracking.
    """
    source_plant: Plant
    collection_time: int

    # Metadata fields
    source_id: int = 0
    collected_day: int = 0
    expires_day: int = 0
    genotype: dict = field(default_factory=dict)
    traits: dict = field(default_factory=dict)

    def __post_init__(self):
        """Derive metadata from source plant."""
        # Set source ID
        # (a brush loaded from a save has no plant any more: keep its id)
        try:
            if self.source_plant is not None or not self.source_id:
                self.source_id = int(getattr(self.source_plant, "id", 0) or self.source_id or 0)
        except Exception:
            self.source_id = int(self.source_id or 0) if str(self.source_id or 0).isdigit() else 0
        
        # Copy genotype
        try:
            if not self.genotype:
                genotype = getattr(self.source_plant, "genotype", None)
                if isinstance(genotype, dict):
                    self.genotype = dict(genotype)
        except Exception:
            pass
        
        # Copy traits
        try:
            if not self.traits:
                traits = getattr(self.source_plant, "traits", None)
                if isinstance(traits, dict):
                    self.traits = dict(traits)
        except Exception:
            pass

    def __repr__(self):
        return (f"Pollen(source_id={self.source_id}, "
                f"collected_day={self.collected_day}, "
                f"expires_day={self.expires_day})")

    def get(self, key, default=None):
        """
        Get attribute value with fallback to source plant.
        
        Args:
            key: Attribute name
            default: Default value if not found
            
        Returns:
            Attribute value or default
        """
        if hasattr(self, key):
            return getattr(self, key, default)
        try:
            return getattr(self.source_plant, key, default)
        except Exception:
            return default


# ============================================================================
# Inventory Container
# ============================================================================

class Inventory:
    """
    Container for managing inventory items.
    
    Organizes items into categories: misc, seeds, and pollen.
    """
    
    def __init__(self):
        """Initialize empty inventory."""
        self._items_misc: List[InventoryItem] = []
        self._items_seeds: List[Seed] = []
        self._items_pollen: List[Pollen] = []

    def add(self, item: InventoryItem):
        """
        Add an item to the appropriate category.
        
        Args:
            item: Item to add (Seed, Pollen, or other InventoryItem)
        """
        if isinstance(item, Seed):
            self._items_seeds.append(item)
        elif isinstance(item, Pollen):
            self._items_pollen.append(item)
        else:
            self._items_misc.append(item)
    
    def remove(self, item: InventoryItem):
        """
        Remove an item from inventory.

        Uses identity (is) matching rather than equality (==) to avoid
        issues with dataclass __eq__ on complex fields like Plant objects.

        Args:
            item: Item to remove
        """
        if isinstance(item, Seed):
            self._items_seeds = [x for x in self._items_seeds if x is not item]
        elif isinstance(item, Pollen):
            self._items_pollen = [x for x in self._items_pollen if x is not item]
        else:
            self._items_misc = [x for x in self._items_misc if x is not item]


    def get_all(self, item_type: Literal['misc', 'seeds', 'pollen']) -> List[InventoryItem]:
        """
        Get all items of a specific type.
        
        Args:
            item_type: Type of items to retrieve
            
        Returns:
            List of items of the specified type
            
        Raises:
            ValueError: If item_type is invalid
        """
        if item_type == 'misc':
            return self._items_misc
        elif item_type == 'seeds':
            return self._items_seeds
        elif item_type == 'pollen':
            return self._items_pollen
        else:
            raise ValueError("Invalid inventory type. Choose from 'misc', 'seeds', or 'pollen'.")


# ============================================================================
# Standalone Pollen Chooser
# ============================================================================

# The Choose Pollen window's colours (the cream of the inspection window)
_PC_CARD = "#FBF7EE"
_PC_EDGE = "#D9CDB4"
_PC_INK = "#3b2a1a"
_PC_MUTED = "#7a6a52"
_PC_BTN = "#E8E0CF"
_PC_BTN_HOVER = "#DCD2BC"
_PC_GREEN = "#7A9A3C"
_PC_GREEN_HOVER = "#6A8A2E"


class PollenChooserPopup(Toplevel):
    """Standalone pollen chooser window opened when the player pollinates.

    Mirrors the card layout of choose_seed_for_tiles: a 3-column paginated
    grid where each card shows the source flower icon, the anther_small.png icon,
    viability info, and a Use button.  No notebook tabs.
    """

    MAX_PER_PAGE = 9
    ICON_SIZE    = 64   # display size for both icons (pixels)

    def __init__(self, master, app):
        super().__init__(master)

        self.app   = app
        self.page  = 0
        self._img_refs = []

        self.title("Choose Pollen")
        # Same size as choose_seed_for_tiles's picker (760x640) — this
        # used to be a different, larger 800x700, and also forced itself
        # "always on top" (-topmost) with an internal lift() on top of
        # the caller's own lift()/focus_force() — neither of which the
        # seed picker does; it just relies on Toplevel's normal above-
        # its-parent behavior. Matched here so the two pickers actually
        # look and behave the same way, not just similarly.
        self.geometry("780x740")
        self.resizable(True, True)
        # Should never open maximized just because the main window
        # happens to be — see GardenApp._force_window_not_maximized's
        # docstring for why this needs an explicit call on macOS.
        try:
            self.app._force_window_not_maximized(self)
        except Exception:
            pass

        self._build()

    # ── Build ────────────────────────────────────────────────────────────────

    def _build(self):
        bstyle = self.app.button_style if self.app else {}

        outer = tk.Frame(self, padx=10, pady=10)
        outer.pack(fill="both", expand=True)

        # ── Header ──────────────────────────────────────────────────────────
        header = tk.Frame(outer)
        header.pack(fill="x", pady=(0, 6))

        # flat buttons (on the Mac, tk.Button shows its own grey chrome)
        btn_prev = _FlatIconButton(header, text="\u25c0 Prev", command=self._prev,
                                   bg=_PC_BTN, hover_bg=_PC_BTN_HOVER, fg=_PC_INK,
                                   font=("Segoe UI", 12), padx=12, pady=4)
        btn_next = _FlatIconButton(header, text="Next \u25b6", command=self._next,
                                   bg=_PC_BTN, hover_bg=_PC_BTN_HOVER, fg=_PC_INK,
                                   font=("Segoe UI", 12), padx=12, pady=4)
        self._btn_prev, self._btn_next = btn_prev, btn_next

        self._page_lbl = tk.Label(header, text="", font=("Segoe UI", 12, "bold"))

        btn_close = _FlatIconButton(header, text="Close", command=self.destroy,
                                    bg=_PC_BTN, hover_bg=_PC_BTN_HOVER, fg=_PC_INK,
                                    font=("Segoe UI", 12), padx=12, pady=4)

        self._page_lbl.pack(side="left", padx=(2, 12))
        btn_prev.pack(side="left")
        btn_next.pack(side="left", padx=(6, 0))
        btn_close.pack(side="right")

        # ── Card grid ───────────────────────────────────────────────────────
        self._grid = tk.Frame(outer)
        self._grid.pack(fill="both", expand=True)
        for c in range(3):
            self._grid.grid_columnconfigure(c, weight=1, uniform="col")
        for r in range(3):
            self._grid.grid_rowconfigure(r, weight=0)

        # the cream look of the inspection window, for the frame of the
        # window; the cards bring their own colours
        try:
            if self.app is not None:
                self.app._apply_inspector_theme(self)
        except Exception:
            pass
        try:
            self._grid_bg = self._grid.cget("bg")
        except Exception:
            self._grid_bg = None

        self._render()

    # ── Render ───────────────────────────────────────────────────────────────

    def _get_items_and_today(self):
        """Return (pollen_list, today_int) from the app's inventory."""
        try:
            items = self.app.inventory.get_all("pollen")
        except Exception:
            items = []
        try:
            today = int(self.app._today())       # unique game day (same as the game uses)
        except Exception:
            try:
                today = int(getattr(self.app.garden, "day_of_month",
                                    getattr(self.app.garden, "day", 0)))
            except Exception:
                today = 0
        return items, today

    def _render(self):
        # Discard stale image refs and clear grid
        self._img_refs = []
        for w in self._grid.winfo_children():
            try:
                w.destroy()
            except Exception:
                pass

        items, today = self._get_items_and_today()

        # One card per brush (each pollen packet is one prepared brush),
        # ordered by the plant the pollen came from.
        brushes = sorted(items, key=lambda p_: (int(getattr(p_, "source_id", 0) or 0),
                                                int(getattr(p_, "source_flower", 0) or 0)))
        total = len(brushes)

        # Clamp page
        if total > 0:
            max_page = (total - 1) // self.MAX_PER_PAGE
            self.page = min(self.page, max_page)
        else:
            self.page = 0

        start = self.page * self.MAX_PER_PAGE
        end   = min(total, start + self.MAX_PER_PAGE)

        if total:
            self._page_lbl.configure(text=(f"Brushes {start+1}\u2013{end} of {total}"
                                           if total > 1 else "1 brush"))
        else:
            self._page_lbl.configure(text="No brush carries pollen yet")
        # Prev / Next only where there is somewhere to go
        try:
            self._btn_prev.configure(state=("normal" if self.page > 0 else "disabled"))
            self._btn_next.configure(state=("normal" if end < total else "disabled"))
            for b_ in (self._btn_prev, self._btn_next):
                if total <= self.MAX_PER_PAGE:
                    b_.pack_forget()
        except Exception:
            pass

        shown = brushes[start:end]

        if not shown:
            f = tk.Frame(self._grid, borderwidth=1, relief="groove", padx=10, pady=10)
            f.grid(row=1, column=1, padx=8, pady=8, sticky="nsew")
            tk.Label(f, text="No brush carries pollen yet.",
                     fg="#666666", font=("Segoe UI", 12, "italic")).pack()
            self._theme()
            return

        for idx, pkt in enumerate(shown):
            source_id = int(getattr(pkt, "source_id", 0) or 0)
            self._render_card(idx, source_id, [pkt], today, number=start + idx + 1)
        self._theme()

    def _theme(self):
        """(The window was themed once when built: the cards keep their
        own colours.)"""
        return

    def _render_card(self, idx, source_id, packets, today, number=None):
        r, c   = idx // 3, idx % 3

        # No fixed size — let content determine height so Use button is never clipped
        card = tk.Frame(self._grid, bg=_PC_CARD, padx=10, pady=8,
                        highlightthickness=1, highlightbackground=_PC_EDGE)
        card.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
        card._img_refs = []
        card._pc_keep_bg = True

        # ── Header: »Brush N« on the left, cleaning it (the bin) on the right
        hdr = tk.Frame(card, bg=_PC_CARD)
        hdr.pack(fill="x")

        def _discard(sid=source_id):
            # cleans this one brush
            try:
                inv = self.app.inventory
                for pkt in list(packets):
                    inv.remove(pkt)
                if hasattr(self.app, "_toast"):
                    self.app._toast(f"Brush cleaned (pollen of plant {sid}).")
            except Exception:
                pass
            self._render()

        tk.Label(hdr, text=(f"Brush {number}" if number else "Brush"), bg=_PC_CARD, fg=_PC_INK,
                 font=("Segoe UI", 13, "bold")).pack(side="left")
        try:
            _remove_img = safe_image(os.path.join(ICONS_DIR, "remove.png"))
        except Exception:
            _remove_img = None
        btn_x = _FlatIconButton(
            hdr, text="" if _remove_img is not None else "\u2715", image=_remove_img,
            compound="center", bg=_PC_CARD, fg="#a03020", hover_bg="#eadfc9",
            disabled_bg=_PC_CARD, font=("Segoe UI", 12), padx=4, pady=2, command=_discard)
        btn_x.configure(anchor="center")
        if _remove_img is not None:
            btn_x.image = _remove_img
        btn_x.pack(side="right")
        self._pc_tip(btn_x, lambda: "Clean this brush (its pollen is thrown away)")

        # ── The donor: plant icon and number, its flower, and its quill
        # with the note (if it has one), as on its plot
        _fl = getattr(packets[0], "source_flower", None) if packets else None
        _mix = getattr(packets[0], "mix", None) if packets else None
        donors = ([str(m.get("source_id")) for m in _mix] if (_mix and len(_mix) > 1)
                  else [str(source_id)])
        drow = tk.Frame(card, bg=_PC_CARD)
        drow.pack(anchor="w", pady=(4, 0))
        if len(donors) > 1:
            tk.Label(drow, text="Pollen of", bg=_PC_CARD, fg=_PC_MUTED,
                     font=("Segoe UI", 11)).pack(side="left", padx=(0, 4))
        for k_, did in enumerate(donors):
            if k_:
                tk.Label(drow, text="+", bg=_PC_CARD, fg=_PC_MUTED,
                         font=("Segoe UI", 11)).pack(side="left", padx=2)
            self._pc_plant_label(drow, did, card)
        if len(donors) == 1 and _fl:
            tk.Label(drow, text=f"flower {_fl}", bg=_PC_CARD, fg=_PC_MUTED,
                     font=("Segoe UI", 11)).pack(side="left", padx=(6, 0))

        # ── Icon row: flower icon + anther icon ──────────────────────────────
        icon_row = tk.Frame(card, bg=_PC_CARD)
        icon_row.pack(anchor="w", pady=(4, 2))

        sz = self.ICON_SIZE

        # Gather traits from first packet that has them
        flower_pos   = None
        flower_color = None
        for pkt in packets:
            t = getattr(pkt, "traits", {}) or {}
            if isinstance(t, dict):
                flower_pos   = flower_pos   or t.get("flower_position")
                flower_color = flower_color or t.get("flower_color")
            if flower_pos and flower_color:
                break

        # Flower icon: drawn like the garden's plants in the drawn styles,
        # the classic picture otherwise (hi-res first, then standard)
        flower_loaded = False
        _style = str(getattr(self.app, "_plant_style", "classic") or "classic") if self.app else "classic"
        if flower_color and _style != "classic":
            try:
                import pea_render as _pr
                from PIL import ImageTk as _ITk2, Image as _PImg
                # the source plant as it stands in the garden (drawn styles)
                _pim = None
                _src = None
                try:
                    _src = next((t.plant for t in getattr(self.app, "tiles", []) or []
                                 if getattr(t, "plant", None) is not None
                                 and str(getattr(t.plant, "id", "")) == str(source_id)), None)
                except Exception:
                    _src = None
                if _src is not None:
                    try:
                        self.app._ensure_tile_icon(_src)
                    except Exception:
                        pass
                    _pim = _src.__dict__.get("_grown_pil")
                if _pim is None:
                    # plant no longer on the plots: drawn in flower from its traits
                    _tr = {}
                    for pkt in packets:
                        _tr.update(getattr(pkt, "traits", {}) or {})
                    _pim = _pr.plant_image(_tr, 7, _pr.model_age(5, 0.5),
                                           painterly=("painted" in _style),
                                           staked=("staked" in _style), size=128)
                _pim = _pim.convert("RGBA")
                _bb = _pim.getbbox()
                if _bb:
                    _pim = _pim.crop(_bb)
                _ph = int(sz * 1.5)
                _sc = _ph / float(max(_pim.size))
                _pim = _pim.resize((max(1, int(_pim.width * _sc)), max(1, int(_pim.height * _sc))),
                                   _PImg.LANCZOS)
                img = _ITk2.PhotoImage(_pim)
                tk.Label(icon_row, image=img, bg=_PC_CARD).pack(side="left", padx=(0, 4))
                self._img_refs.append(img)
                card._img_refs.append(img)
                flower_loaded = True
            except Exception:
                flower_loaded = False
        if flower_pos and flower_color and not flower_loaded:
            for path_fn in (flower_icon_path_hi, flower_icon_path):
                try:
                    p = path_fn(flower_pos, flower_color)
                    if p:
                        raw = safe_image(p)
                        if raw:
                            img = raw.subsample(
                                max(1, raw.width()  // sz),
                                max(1, raw.height() // sz),
                            )
                            lbl = tk.Label(icon_row, image=img, bg=_PC_CARD)
                            lbl.pack(side="left", padx=(0, 4))
                            self._img_refs.append(img)
                            card._img_refs.append(img)
                            flower_loaded = True
                            break
                except Exception:
                    pass

        if not flower_loaded:
            # Fallback: coloured square placeholder
            tk.Label(icon_row, text="🌸", font=("Segoe UI", sz // 2)).pack(
                side="left", padx=(0, 4))

        # The brush (pollinate_64.png), its tip yellow with pollen
        try:
            from emasculation_dialog import brush_image
            from PIL import ImageTk as _ITk
            _bim, _tip = brush_image(sz, 1.0)
            img = _ITk.PhotoImage(_bim)
            lbl = tk.Label(icon_row, image=img, bg=_PC_CARD)
            lbl.pack(side="left", padx=(0, 4))
            self._img_refs.append(img)
            card._img_refs.append(img)
        except Exception:
            tk.Label(icon_row, text="🖌", font=("Segoe UI", sz // 2)).pack(side="left")

        # ── Viability ────────────────────────────────────────────────────────
        def _exp(pkt):
            try:
                return int(getattr(pkt, "expires_day", -999999))
            except Exception:
                return -999999

        viable = [p for p in packets if _exp(p) == today]
        viable_count = len(viable)

        # ── Info + Use row (Use aligned right under the ✕ discard button) ──
        pkt_placeholder = [None]  # must be defined before _use closure captures it
        pkt = viable[0] if viable else None
        pkt_placeholder[0] = pkt

        def _use():
            p = pkt_placeholder[0]
            if p and self.app and callable(getattr(self.app, "_apply_pollen", None)):
                applied = self.app._apply_pollen(p)
                if applied:
                    # Pollen was accepted (recipient valid, in season, viable) and
                    # handed off to the pollination flow — close the picker so the
                    # player isn't left staring at a stale list.
                    try:
                        self.destroy()
                    except Exception:
                        pass
                else:
                    # Validation rejected it (e.g. recipient not flowering, wrong
                    # phase, pollen expired) — keep the picker open, just refresh
                    # so any now-stale packets drop out of the list.
                    try:
                        self._render()
                    except Exception:
                        pass

        info_row = tk.Frame(card, bg=_PC_CARD)
        info_row.pack(fill="x", side="bottom", pady=(6, 0))

        # Use: the game's green flat button (right)
        btn_use = _FlatIconButton(info_row, text="Use", command=_use if pkt else None,
                                  bg=_PC_GREEN, hover_bg=_PC_GREEN_HOVER, fg="white",
                                  disabled_bg="#d6d0c2", disabled_fg="#8a8070",
                                  font=("Segoe UI", 12, "bold"), padx=16, pady=4)
        btn_use.configure(anchor="center")
        if not pkt:
            btn_use.configure(state="disabled")
        btn_use.pack(side="right")

        # fresh or dried out (left), with a coloured dot
        fresh = not (viable_count == 0 and packets)
        tk.Label(info_row, text=("\u25cf fresh (today)" if fresh else "\u25cf dried out"),
                 font=("Segoe UI", 11), bg=_PC_CARD,
                 fg=("#5E8A2C" if fresh else "#b45309")).pack(side="left")

    def _pc_plant_label(self, parent, pid, card):
        """The plant icon and number of a pollen donor, and its golden
        quill when it has a note: pointing at the quill shows the note."""
        try:
            import plant_id as _pid
            ph = _pid.photo(self, 16)
        except Exception:
            ph = None
        lbl = tk.Label(parent, text=str(pid), image=ph, compound="left", bg=_PC_CARD, fg=_PC_INK,
                       font=("Segoe UI", 12, "bold"), padx=0)
        if ph is not None:
            card._img_refs.append(ph)
        lbl.pack(side="left")
        # a mutated donor (Curiosity Garden): \u2726, hovered: the mutation
        try:
            import curiosity as _cu
            _src = next((t.plant for t in getattr(self.app, "tiles", []) or []
                         if getattr(t, "plant", None) is not None
                         and str(getattr(t.plant, "id", "")) == str(pid)), None)
            if _src is None:
                _src = ((getattr(self.app, "archive", {}) or {}).get("plants", {}) or {}).get(str(pid))
            _mtip = _cu.mark_tip(_src, revealed=_cu.revealed(self.app), grown=True) if _src else None
            if _mtip:
                _cu.tk_mark(parent, _mtip, bg=_PC_CARD, size=12).pack(side="left", padx=(3, 0))
        except Exception:
            pass
        note = ""
        try:
            note = self.app._plant_note(pid) if self.app else ""
        except Exception:
            note = ""
        if note:
            q = None
            try:
                from PIL import Image as _I, ImageTk as _T
                im = _I.open(os.path.join(ICONS_DIR, "quill.png")).convert("RGBA")
                bb = im.getbbox()
                if bb:
                    im = im.crop(bb)
                sc = 18.0 / max(im.size)
                im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), _I.LANCZOS)
                q = _T.PhotoImage(im, master=self)
                card._img_refs.append(q)
            except Exception:
                q = None
            ql = tk.Label(parent, image=q, text=("" if q else "\u270e"), bg=_PC_CARD,
                          fg="#B8860B", cursor="question_arrow")
            ql.pack(side="left", padx=(3, 0))
            self._pc_tip(ql, lambda pid=pid: (self.app._plant_note(pid) if self.app else ""),
                         note=True)
        return lbl

    def _pc_tip(self, widget, text_fn, note=False):
        """A tooltip, built a moment after the hover (on the Mac a tip built
        inside the mouse event came out empty); a note looks like the
        quill's bubble in the garden."""
        st = {"tip": None, "job": None}

        def _hide(e=None):
            if st["job"]:
                try:
                    widget.after_cancel(st["job"])
                except Exception:
                    pass
                st["job"] = None
            if st["tip"] is not None:
                try:
                    st["tip"].destroy()
                except Exception:
                    pass
                st["tip"] = None

        def _show_now():
            st["job"] = None
            txt = text_fn() or ""
            if not txt or not widget.winfo_exists():
                return
            import textwrap
            lines = []
            for para in txt.splitlines() or [txt]:
                lines.extend(textwrap.wrap(para, 40) or [""])
            if len(lines) > 6:
                lines = lines[:6]
                lines[-1] = lines[-1].rstrip() + " \u2026"
            tip = tk.Toplevel(widget)
            tip.wm_overrideredirect(True)
            x = widget.winfo_rootx() + 10
            y = widget.winfo_rooty() + widget.winfo_height() + 4
            tip.wm_geometry(f"+{x}+{y}")
            try:
                tip.attributes("-topmost", True)
            except Exception:
                pass
            if note:
                fr = tk.Frame(tip, bg="#FBF3D9", highlightbackground="#D9A520",
                              highlightthickness=1, padx=8, pady=5)
                fr.pack()
                tk.Label(fr, text="\n".join(lines), font=("Segoe UI", 12, "italic"),
                         bg="#FBF3D9", fg="#5a4a20", justify="left").pack(anchor="w")
            else:
                tk.Label(tip, text="\n".join(lines), justify="left", relief="solid",
                         borderwidth=1, font=("Segoe UI", 12), bg="#ffffe0").pack(ipadx=4, ipady=2)
            st["tip"] = tip

        def _show(e=None):
            _hide()
            try:
                st["job"] = widget.after(40, _show_now)
            except Exception:
                _show_now()
        widget.bind("<Enter>", _show, add="+")
        widget.bind("<Leave>", _hide, add="+")
        widget.bind("<ButtonPress>", _hide, add="+")
        widget.bind("<Destroy>", _hide, add="+")

    # ── Pagination ────────────────────────────────────────────────────────────

    def _prev(self):
        if self.page > 0:
            self.page -= 1
            self._render()

    def _next(self):
        items, _ = self._get_items_and_today()
        if (self.page + 1) * self.MAX_PER_PAGE < len(items):
            self.page += 1
            self._render()
