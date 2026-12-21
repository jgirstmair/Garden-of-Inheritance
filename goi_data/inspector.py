"""
inspector.py — the plant Inspect window of the Garden of Inheritance.

Holds everything that builds and refreshes the Inspect window: the header
with stage / health / water, the four fold-out sections (Traits, Harvest,
Crossing, Wildlife), the "Show traits only" window, and the helpers that
keep it on top of other windows and up to date while it is open.

The methods live on InspectorMixin, which the game's main class inherits
(class GardenApp(InspectorMixin)), so they are called exactly as before
(self._open_plant_inspector(...), app._INSPECTOR_SECTIONS, ...).

A few helpers are defined in the game file itself; the game hands them
over at start-up with install(globals()) — see GAME_NAMES.
"""
import logging
import os
import random
import tkinter as tk

from PIL import Image, ImageTk

from plant import STAGE_NAMES
from icon_loader import (ICONS_DIR, budding_icon_path_hi, flower_icon_path_hi,
                         pod_shape_icon_path, trait_icon_path)
from icon_loader import safe_image as _safe_image_full

# The game's screen fit (Garden-of-Inheritance.py, _fit_ui_to_screen): on
# small screens the pictures in the Inspect window shrink with the text.
_UI_SCALE = 1.0
_scaled_cache = {}


def set_ui_scale(u):
    global _UI_SCALE
    try:
        _UI_SCALE = max(0.5, min(1.0, float(u)))
    except Exception:
        _UI_SCALE = 1.0
    _scaled_cache.clear()


def _isc(px):
    """A picture size in the Inspect window, scaled for the screen."""
    return max(1, int(round(px * _UI_SCALE)))


def safe_image(path):
    """icon_loader.safe_image, shrunk by the screen fit."""
    if _UI_SCALE >= 0.999 or not path:
        return _safe_image_full(path)
    key = (path, _UI_SCALE)
    hit = _scaled_cache.get(key)
    if hit is not None:
        return hit
    try:
        im = Image.open(path).convert("RGBA")
        w, h = max(1, _isc(im.width)), max(1, _isc(im.height))
        img = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
    except Exception:
        return _safe_image_full(path)
    _scaled_cache[key] = img
    return img

# Defined in Garden-of-Inheritance.py (filled in by install()).
GAME_NAMES = ("_attach_tooltip", "_load_display_settings", "_save_display_settings")


def _not_installed(*_a, **_k):
    raise RuntimeError("inspector.install() was not called")


_attach_tooltip = _load_display_settings = _save_display_settings = _not_installed


def install(game_globals):
    """Called once by the game file: hands over its helper functions."""
    g = globals()
    for name in GAME_NAMES:
        if name in game_globals:
            g[name] = game_globals[name]
        else:
            logging.warning("inspector: game helper %s is missing", name)


class InspectorMixin:
    """The plant Inspect window (inherited by GardenApp)."""

    def _on_inspect_button(self):
        """The »Inspect« button: Plant Roulette opens the TIE (the family
        tree is what that mission is about); otherwise the Inspect window.
        (Its tab in the plant window still opens the Inspect window.)"""
        try:
            import missions as _ms
            if _ms.tie_family_only(self):
                self._open_tie_for_selected()
                return
        except Exception:
            pass
        self._on_inspect_unified()

    def _on_inspect_unified(self):
        idx = getattr(self, "selected_index", None)
        plant = self.tiles[idx].plant if (idx is not None and 0 <= idx < len(self.tiles)) else None

        if not plant:
            self._toast("Select a plant first.", level="info")
            return
        alive = getattr(plant, "alive", True)

        # Keep original behavior: reveal one trait (a dead plant can still
        # be looked at, but nothing new is learned from it)
        if alive:
            try:
                plant.reveal_trait()
                self._sel_traits_sig = None  # force sidebar refresh
            except Exception:
                pass

            # Do the biological anther check (only matters at stage 5)
            self._ensure_anther_check_today(plant)

        rows = self._build_inspector_status_rows(plant)

        self._open_plant_inspector(plant, rows)
        self._tutorial_inspected = True   # lets the tutorial know (see tutorial.py)
        self.render_all()
        self._raise_inspector()
        try:
            self._nudge_auto_loop()
        except Exception:
            pass

        # Start the smooth day/night animation loop
        try:
            self._start_daynight_animation()
        except Exception:
            pass

    def _raise_inspector(self):
        """Inspect pressed while the window is already open (perhaps behind
        other windows or minimised): bring it to the very front. Not while a
        dialog has it stepped aside (it comes back by itself then)."""
        w = getattr(self, "_inspector_win", None)
        try:
            if w is None or not w.winfo_exists():
                return
            if getattr(self, "_reopen_inspector_after_dialog", False) and not w.winfo_viewable():
                return
            if w.state() in ("iconic", "withdrawn"):
                w.deiconify()
            w.lift()
            # re-assert "always on top" so it also comes above other
            # on-top windows (e.g. the traits-only window)
            w.attributes("-topmost", False)
            w.attributes("-topmost", True)
            w.lift()
        except Exception:
            pass

    def _build_inspector_status_rows(self, plant):
        """
        Build the inspector's structured status rows from the plant's
        CURRENT state — no side effects (no trait reveal, no anther
        check). Split out of _on_inspect_unified so passively refreshing
        the inspector (e.g. when the player selects a different plant
        while it's open) doesn't also silently reveal a new trait or run
        the daily anther check, the way the explicit "Inspect" action does.
        """
        rows = []

        # Emasculate / Pollinate: per flower, in the flower list below
        # the header (see _build_flower_panel).

        # (pollen, buds and flowers: shown in the Flowers section)

        # pods / harvest
        if getattr(plant, "stage", 0) >= 6:
            pods = int(getattr(plant, "pods_remaining", 0) or 0)
            is_emasculated = int(getattr(plant, "n_emasculated", 0) or 0) > 0

            if is_emasculated and pods == 0 and not any(
                    f.get("harvested") for f in (self._plant_flowers(plant))):
                rows.append({"text": "No pods (emasculated flowers not pollinated)",
                             "action_label": None, "action_cmd": None})
            elif getattr(plant, "stage", 0) >= 7 and pods > 0:
                rows.append({"text": f"Pods: {pods}", "action_label": "Harvest All",
                             "action_cmd": self._on_harvest_all_selected, "live": "pods"})
            elif pods > 0:
                rows.append({"text": f"Pods: {pods}", "action_label": None, "action_cmd": None,
                             "live": "pods"})
            elif pods == 0:
                rows.append({"text": "No pods", "action_label": None, "action_cmd": None})

        if len(rows) == 0 and int(getattr(plant, "stage", 0) or 0) < 6:
            # (from budding on, the Flowers section says what's going on —
            # the label just goes blank, updated in place)
            rows.append({"text": "Growing" if int(getattr(plant, "stage", 0) or 0) < 4 else "",
                         "action_label": None, "action_cmd": None, "live": "growing"})

        # Fully harvested override
        if getattr(plant, "fully_harvested", False):
            rows = [{"text": "Fully harvested — no pods remain", "action_label": None, "action_cmd": None}]

        # Prepend weak note (short, first in line)
        if getattr(plant, "is_weak", False):
            rows.insert(0, {"text": "⚠ Weak plant", "action_label": None, "action_cmd": None})
        if getattr(plant, "fruit_fails", False) and int(getattr(plant, "stage", 0) or 0) >= 6:
            rows.insert(0, {"text": "⚠ Set no fruit — the flowers dropped", "action_label": None, "action_cmd": None})

        return rows

    def _compute_inspector_sig(self, idx, plant):
        """
        Shared signature computation used by _refresh_inspector_if_open
        (to decide whether a rebuild is needed) and by smooth in-place
        updates (to keep the cache in sync after a surgical update, so a
        later refresh doesn't see stale-vs-real state and force an
        unnecessary rebuild right after).

        health/water deliberately NOT included — they change on
        essentially every simulation tick, and were previously causing a
        full inspector rebuild (visibly flashing the whole window) for
        every single point of fluctuation. Those two are now handled by
        a separate, lightweight in-place label update instead — see
        _update_inspector_health_water — called unconditionally whenever
        the inspector is open, independently of whether this signature
        changed enough to warrant a full rebuild for anything else.
        """
        if plant is None:
            return ("none",)
        try:
            # Only a different plant rebuilds the window; everything else
            # in it (stage, flowers, pods, traits, counts) changes in place
            # — see _open_plant_inspector / self._insp_live.
            return (idx, getattr(plant, "id", None), bool(getattr(plant, "alive", True)))
        except Exception:
            return None

    def _close_inspector_no_selection(self, win):
        """Closes the Inspect window because no plant is selected — the
        same way its Close button does (win.destroy)."""
        try:
            win.destroy()
        except Exception:
            pass

    def _note_inspected(self, plant):
        """Remembers which traits were seen on this plant in the inspection
        window (or Traits only) — missions.py's »The Magnificent Seven«
        counts only those. Saved with the garden."""
        if plant is None:
            return
        try:
            seen = self.__dict__.setdefault("_inspected_traits", {})
            keys = set((getattr(plant, "revealed_traits", None) or {}).keys())
            keys |= {"seed_shape", "seed_color"}          # the pea it grew from
            cur = seen.setdefault(str(getattr(plant, "id", "")), [])
            for k in keys:
                if k not in cur:
                    cur.append(k)
        except Exception:
            pass

    def _refresh_inspector_if_open(self):
        """
        If the plant inspector is currently open, refresh it to reflect
        whatever's selected right now — called whenever selection changes
        (see _render_selection_panel) so switching plants while it's open
        updates it instantly, without needing to close and reopen it.

        Selecting a NEW plant while the inspector is open behaves like
        pressing Inspect directly on it — same trait-reveal roll, same
        daily anther/pollen-availability check — so pollen discovery still
        happens naturally while browsing plants with the window open,
        rather than the window just passively mirroring whatever state
        already happened to exist. This is gated to fire only once per
        actual SELECTION CHANGE (see _inspector_last_selected_idx below),
        not on every render_all() tick the same plant stays selected —
        render_all() (and this) can run several times a second during
        active simulation, and reveal_trait() has no per-day throttle the
        way the anther check does, so calling it unconditionally on every
        tick would burn through every trait almost instantly.
        """
        try:
            self._refresh_traits_only_if_open()
        except Exception:
            logging.debug("traits-only refresh failed", exc_info=True)
        if getattr(self, "_suppress_inspector_refresh", False):
            # Set around calls like _on_harvest_selected(), which trigger
            # their own internal render_all() — without this, that
            # internal call could sneak in a full rebuild in the middle of
            # a caller's own controlled update sequence (e.g. a smooth
            # in-place pod removal), corrupting it (removing a second pod
            # cell on top of an already-rebuilt, already-one-shorter row).
            return
        try:
            win = getattr(self, "_inspector_win", None)
            if win is None or not win.winfo_exists():
                return
        except Exception:
            return

        idx = getattr(self, "selected_index", None)
        plant = self.tiles[idx].plant if (idx is not None and 0 <= idx < len(self.tiles)) else None
        if plant is None:
            # No plant selected (nothing, or an empty plot): the window closes.
            self._close_inspector_no_selection(win)
            return

        _unset = object()
        if (getattr(plant, "alive", True)
                and idx != getattr(self, "_inspector_last_selected_idx", _unset)):
            try:
                plant.reveal_trait()
                self._sel_traits_sig = None
            except Exception:
                pass
            try:
                self._ensure_anther_check_today(plant)
            except Exception:
                pass
        self._inspector_last_selected_idx = idx
        self._note_inspected(plant)

        # Health/water are updated in-place here, unconditionally,
        # regardless of whether anything else below triggers a full
        # rebuild — deliberately excluded from the signature check just
        # below (see _compute_inspector_sig's docstring) specifically so
        # their near-constant fluctuation doesn't force one. If a full
        # rebuild DOES happen for some other reason, _open_plant_inspector
        # recreates these labels fresh anyway, so this update is harmless
        # either way, not just when a rebuild is skipped.
        self._update_inspector_health_water(plant)
        self._update_inspector_live_counts(plant)
        self._update_inspector_growth_bits(plant)
        if plant is not None and getattr(self, "_inspector_last_sig", (None, None))[1:2] == (getattr(plant, "id", None),):
            for fn in list(getattr(self, "_insp_live", None) or []):
                try:
                    fn()
                except Exception:
                    logging.debug("inspector live update failed", exc_info=True)

        sig = self._compute_inspector_sig(idx, plant)

        if sig is not None and sig == getattr(self, "_inspector_last_sig", None):
            return
        self._inspector_last_sig = sig

        if plant is None:
            self._open_plant_inspector(None, [])
        else:
            rows = self._build_inspector_status_rows(plant)
            self._open_plant_inspector(plant, rows)

    def _flower_trait_icon_path(self, plant, k, v, revealed=None):
        """Discovered-trait picture for flower colour / position: buds while
        the plant is budding (stage < 5), flowers from flowering on."""
        revealed = revealed if revealed is not None else (getattr(plant, "revealed_traits", {}) or {})
        budding = int(getattr(plant, "stage", 0) or 0) < 5
        path = None
        if k == "flower_position":
            col = revealed.get("flower_color") or getattr(plant, "traits", {}).get("flower_color")
            if v and col:
                if budding:
                    path = budding_icon_path_hi(v, col)
                if not path:
                    path = flower_icon_path_hi(v, col)
        elif k == "flower_color" and budding and v:
            for nm in (f"bud_{str(v).lower()}.png", f"bud_{str(v).lower()}_64.png"):
                bp = os.path.join(ICONS_DIR, nm)
                if os.path.exists(bp):
                    path = bp
                    break
        if not path:
            path = trait_icon_path(k, v)
        return path

    def _update_inspector_growth_bits(self, plant):
        """In place, while the Inspect window stays open: the Flowers row,
        the Stage line, bud -> flower trait pictures and the plant picture."""
        if plant is None:
            return
        live = getattr(self, "_flower_panel_live", None)
        if live and live[0] == getattr(plant, "id", None):
            try:
                live[1]()
            except Exception:
                logging.debug("flower panel update failed", exc_info=True)
        lbl = getattr(self, "_inspector_stage_label", None)
        try:
            if lbl is not None and lbl.winfo_exists():
                st = getattr(plant, "stage", None)
                txt = (f"Stage: {STAGE_NAMES.get(st, f'Stage {st}')}"
                       if getattr(plant, "alive", True) else "Stage: dead")
                if lbl.cget("text") != txt:
                    lbl.configure(text=txt)
        except Exception:
            pass
        for i, (tl, k, v, old) in enumerate(list(getattr(self, "_inspector_flower_trait_lbls", None) or [])):
            try:
                if not tl.winfo_exists():
                    continue
                path = self._flower_trait_icon_path(plant, k, v)
                if path and path != old:
                    img = safe_image(path)
                    tl.configure(image=img)
                    tl.image = img
                    self._inspector_flower_trait_lbls[i] = (tl, k, v, path)
            except Exception:
                pass
        por = getattr(self, "_inspector_portrait", None)
        try:
            if por and por[0].winfo_exists() and getattr(plant, "_icon_key", None) != por[1]:
                ph = self._inspect_portrait_photo(plant)
                if ph is not None:
                    por[0].configure(image=ph)
                    por[0].image = ph
                self._inspector_portrait = (por[0], getattr(plant, "_icon_key", None))
        except Exception:
            pass

    def _update_inspector_live_counts(self, plant):
        """Pods and buds/flowers numbers in the open inspector, changed in
        place like Health/Water (no rebuild, no flashing). A rebuild still
        happens when a row appears or goes away (e.g. last pod harvested)."""
        labels = getattr(self, "_inspector_live_labels", None)
        if not labels or plant is None:
            return
        try:
            rows = self._build_inspector_status_rows(plant)
        except Exception:
            return
        for r in rows:
            key = r.get("live")
            lbl = labels.get(key) if key else None
            if lbl is None:
                continue
            try:
                if lbl.winfo_exists() and lbl.cget("text") != r["text"]:
                    lbl.configure(text=r["text"])
            except Exception:
                pass

    def _paint_inspector_hearts(self, plant):
        """The hearts under the plant in the Inspect window: as many red as
        on its plot (tile.health_heart_count: 1-4), the rest pale; none
        red once it has died."""
        hearts = [h for h in (getattr(self, "_inspector_hearts", None) or [])]
        if not hearts:
            return
        try:
            from tile import health_heart_count, HEALTH_HEART_FILLED_COLOR
        except Exception:
            health_heart_count, HEALTH_HEART_FILLED_COLOR = (lambda p: 4), "#e53935"
        try:
            hp = float(getattr(plant, "health", 0) or 0)
            n = 0 if not getattr(plant, "alive", True) else health_heart_count(hp)
        except Exception:
            n = 0
        for i, h in enumerate(hearts):
            try:
                col = HEALTH_HEART_FILLED_COLOR if i < n else "#cfc6b4"
                if h.winfo_exists() and h.cget("fg") != col:
                    h.configure(fg=col)
            except Exception:
                pass

    def _update_inspector_health_water(self, plant):
        """
        Reconfigures the inspector's Health/Water labels' text and color
        in place, without touching anything else in the window — see
        _refresh_inspector_if_open, which calls this unconditionally,
        every time, specifically because these two values change on
        nearly every simulation tick, and previously forced a full
        inspector rebuild (visibly flashing the whole window) for every
        single point of fluctuation. Same color thresholds as
        _open_plant_inspector's own initial creation of these labels —
        kept in sync deliberately, not derived from a shared helper, so
        double-check both places if these thresholds ever change.
        """
        health_lbl = getattr(self, "_inspector_health_label", None)
        water_lbl = getattr(self, "_inspector_water_label", None)
        if health_lbl is None and water_lbl is None:
            return
        try:
            if not health_lbl.winfo_exists():
                return
        except Exception:
            return

        health = getattr(plant, "health", None) if plant is not None else None
        water = getattr(plant, "water", None) if plant is not None else None

        try:
            if health_lbl is not None and health is not None:
                h_color = "#c0392b" if health < 30 else ("#b8860b" if health < 60 else "#2e7d32")
                health_lbl.configure(text=f"Health: {int(health)}%", fg=h_color)
        except Exception:
            pass
        self._paint_inspector_hearts(plant)

        try:
            if water_lbl is not None and water is not None:
                w = float(water)
                if w < 20 or w > 95:
                    w_color, w_note = "#c0392b", "  ⚠ CRITICAL"
                elif w < 30 or w > 85:
                    w_color, w_note = "#b8860b", "  ⚠ low/high"
                else:
                    w_color, w_note = "#2e7d32", ""
                water_lbl.configure(text=f"Water: {int(w)}%{w_note}", fg=w_color)
        except Exception:
            pass

    # Trait icon order used by the plant inspector's bottom row — every
    # trait shown in one line, revealed or not. seed_color is deliberately
    # NOT here — it's handled separately (see _open_plant_inspector),
    # split into the always-known "seed this plant grew from" on the far
    # left and the harvested-seed-color tally on the far right, since
    # neither is a simple single revealed-or-not value like these are.
    # (seed shape, like seed colour, belongs to the planted seed: it is
    # shown there, known from sowing)
    _INSPECTOR_TRAIT_ORDER = ("plant_height", "flower_position", "flower_color",
                              "pod_shape", "pod_color")

    def _small_trait_icon(self, key, value, px):
        """A trait icon scaled to fit px x px (cached), or None."""
        cache = self.__dict__.setdefault("_small_trait_icons", {})
        px = _isc(px)
        k = (key, value, px)
        if k in cache:
            return cache[k]
        img = None
        try:
            path = trait_icon_path(key, value)
            if path and os.path.exists(path):
                im = Image.open(path).convert("RGBA")
                im.thumbnail((px, px), Image.LANCZOS)
                img = ImageTk.PhotoImage(im)
        except Exception:
            img = None
        cache[k] = img
        return img

    def _build_wildlife_table(self, parent, plant, BG):
        """Compact table of every garden visitor — garden-size picture,
        name, months it comes, and how often it visited `plant`. Used as
        the fold-out panel at the bottom of the plant inspector."""
        INK = "#3b2a1a"
        MUTED = "#6b5a44"
        wl = getattr(self, "wildlife", None)
        pools = getattr(wl, "_pools", {}) if wl is not None else {}
        try:
            import wildlife as _wl
            defs = {d[0]: d for d in _wl.CREATURE_DEFS}
        except Exception:
            defs = {}
        pvis = self._plant_visits(plant)

        def _months(kind):
            if kind == "crow":
                return "all year"
            if kind == "worm":
                return "Mar\u2013Nov"
            d = defs.get(kind)
            if not d:
                return ""
            m = sorted(d[4])
            return f"{self._MONTH_ABBR[m[0] - 1]}\u2013{self._MONTH_ABBR[m[-1] - 1]}"

        def _name(label, kind):
            base = label or ""
            for pre in ("butterfly", "bruchus_pisi", "bee"):
                if base.lower().startswith(pre):
                    base = base[len(pre):]
                    break
            base = base.strip("_- ").replace("_", " ").strip()
            if kind == "bee":
                return "Honey bee"
            if kind == "bruchus":
                return "Pea weevil"
            if not base or base.isdigit():
                return f"Butterfly {base}".strip()
            return base.title()

        ids = self._load_species_ids()
        _generic = {"butterfly": "Butterfly", "bee": "Bee", "bruchus": "Beetle", "crow": "Bird",
                    "worm": "Worm"}

        def _aspect(v):
            try:
                import wildlife as _wl
                return (10 if _wl._is_top_view(v) else 0) + _wl._visible_aspect(v._refs[0])
            except Exception:
                return 0

        # One row per species: several pictures of the same butterfly (open
        # and folded wings) share a row; the open-winged one is shown.
        rows = []          # (kind, picture variant, species key)
        by_species = {}
        for kind in ("butterfly", "bee", "bruchus"):
            for v in (pools.get(kind) or []):
                sp = self._species_for_variant(kind, v)
                if sp is None:
                    rows.append((kind, v, None))
                elif sp not in by_species:
                    by_species[sp] = len(rows)
                    rows.append((kind, v, sp))
                elif kind == "butterfly" and _aspect(v) > _aspect(rows[by_species[sp]][1]):
                    rows[by_species[sp]] = (kind, v, sp)
        # the crow (birds.py): drawn by the game, not a picture file
        rows.append(("crow", None, "crow"))
        # the earthworm (worms.py): drawn by the game too
        rows.append(("worm", None, "earthworm"))
        # Only the species the player has found (clicked in the garden, a
        # weevil caught, a crow scared off) are listed: collect them all.
        all_rows = rows
        found = self._load_species_found()
        if getattr(self, "_tutorial_active", False):
            found = set(found) | {"peaweevil"}     # (Cyril shows it to Gregor)
        rows = [r for r in all_rows
                if self._wildlife_key(r[0], r[1], r[2]) in found]
        visits_by_species = {}
        for k, n in pvis.items():
            sp = self._visit_key_species(k)
            visits_by_species[sp or k] = visits_by_species.get(sp or k, 0) + int(n)

        frame = tk.Frame(parent, bg=BG)
        total = sum(pvis.values())
        head = tk.Frame(frame, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text=(f"Visitors \u2014 {total} visit{'s' if total != 1 else ''} "
                             f"to plant {getattr(plant, 'id', '?')}"),
                 font=("Segoe UI", 14, "bold"), bg=BG, fg=INK).pack(side="left", anchor="w")
        tk.Label(head, text=f"   Species found: {len(rows)} of {len(all_rows)}",
                 font=("Segoe UI", 12, "italic"), bg=BG, fg=MUTED).pack(side="left", anchor="w")
        # the weevil jar, always at hand: a small picture, click to open it
        try:
            import beetle_jar as _bj
            n_jar = int(getattr(self, "_bruchus_caught", 0) or 0)
            pil = _bj.jar_icon(n_jar, os.path.join(ICONS_DIR, "wildlife",
                                                   "bruchus_pisi_frame1.png"), bg=BG)
            ph = ImageTk.PhotoImage(pil) if pil is not None else None
            jb = tk.Label(head, image=ph, text=f" {n_jar}", compound="left",
                          font=("Segoe UI", 13, "bold"), bg=BG, fg=INK, cursor="hand2")
            jb.image = ph
            jb.pack(side="right", padx=(12, 0))
            jb.bind("<Button-1>", lambda e: self._open_weevil_jar(
                parent=frame.winfo_toplevel()))
            _attach_tooltip(jb, "Your weevil jar: click to look at it")
        except Exception:
            pass
        tbl = tk.Frame(frame, bg=BG)
        tbl.pack(anchor="w", pady=(4, 0))
        HF = ("Segoe UI", 13, "bold")
        F = ("Segoe UI", 13)          # same size as the other inspector sections
        PER_COL = 4                    # rows per block; blocks sit side by side
        n_blocks = max(1, (len(rows) + PER_COL - 1) // PER_COL)
        for b in range(n_blocks):
            if b:
                tk.Frame(tbl, width=1, bg="#c8c0ac").grid(
                    row=0, column=b * 6 - 1, rowspan=PER_COL + 1, sticky="ns", padx=(4, 18))
            for c, h in enumerate(("", "Visitor", "Species identification", "Season", "Visits")):
                tk.Label(tbl, text=h, font=HF, bg=BG, fg=MUTED).grid(
                    row=0, column=b * 6 + c, sticky="w", padx=(0, 14))
        info = tk.Frame(frame, bg="#FBF3D9", padx=8, pady=6)
        info_txt = tk.Label(info, text="", font=("Segoe UI", 12), bg="#FBF3D9", fg="#5a4a20",
                            wraplength=420, justify="left")
        info_txt.pack(side="left", anchor="n", fill="x", expand=True)
        jar_box = tk.Frame(info, bg="#FBF3D9")
        jar_box.pack(side="right", anchor="n", padx=(12, 0))

        def _weevil_info(e=None):
            n = int(getattr(self, "_bruchus_caught", 0) or 0)
            info_txt.configure(text=(
                "\u2691  This little beetle comes when the plants carry pods. "
                "It can carry pollen from flower to flower and, now and then, spoil "
                "a cross. You can catch it: when you see one on a plant, click it!"
                + ("\n\nYour jar is still empty." if n == 0 else
                   f"\n\nYour jar: {n} pea weevil{'s' if n != 1 else ''} caught in this "
                   "garden.")))
            # the jar with every weevil caught in this garden
            for c in jar_box.winfo_children():
                c.destroy()
            try:
                import beetle_jar as _bj
                _bj.BeetleJar(jar_box, n, os.path.join(ICONS_DIR, "wildlife",
                                                       "bruchus_pisi_frame1.png"),
                              bg="#FBF3D9", width=120, height=155).pack()
            except Exception:
                pass
            if not info.winfo_ismapped():
                info.pack(fill="x", pady=(6, 0))
                try:
                    top = frame.winfo_toplevel()
                    top.update_idletasks()
                    top.geometry(f"{top.winfo_reqwidth()}x{top.winfo_reqheight()}")
                except Exception:
                    pass

        def _worm_info(e=None):
            info_txt.configure(text=(
                "\u2691  The common earthworm lives in the soil and comes up when the ground is "
                "wet: in the rain, after it, and on mild nights. It eats dead leaves and "
                "earth, loosens and airs the soil, and its castings make it rich. It does no "
                "harm to the peas, quite the opposite. The lighter band (the saddle, or "
                "clitellum) shows a grown-up worm. Crows like to peck them up."))
            for c in jar_box.winfo_children():
                c.destroy()
            try:
                import worms as _wm
                pil = _wm.worm_picture(170, 80)
                ph = ImageTk.PhotoImage(pil)
                lb = tk.Label(jar_box, image=ph, bg="#FBF3D9")
                lb.image = ph
                lb.pack()
                tk.Label(jar_box, text="Lumbricus terrestris", font=("Segoe UI", 11, "italic"),
                         bg="#FBF3D9", fg="#6b5a44").pack()
            except Exception:
                pass
            if not info.winfo_ismapped():
                info.pack(fill="x", pady=(6, 0))
                try:
                    top = frame.winfo_toplevel()
                    top.update_idletasks()
                    top.geometry(f"{top.winfo_reqwidth()}x{top.winfo_reqheight()}")
                except Exception:
                    pass

        for idx, (kind, v, sp) in enumerate(rows):
            r = idx % PER_COL + 1
            col0 = (idx // PER_COL) * 6
            n = visits_by_species.get(sp if sp else f"{kind}:{getattr(v, 'label', '')}", 0)
            img = None
            try:
                img = (v.frame(0) if v is not None else
                       self._worm_row_photo() if kind == "worm" else self._crow_row_photo())
            except Exception:
                pass
            cells = [
                tk.Label(tbl, image=img, bg=BG) if img is not None else tk.Label(tbl, text="", bg=BG),
                tk.Label(tbl, text=_generic.get(kind, kind.title()), font=F, bg=BG, fg=INK),
                self._species_cell(tbl, sp, ids, BG),
                tk.Label(tbl, text=_months(kind), font=F, bg=BG, fg=MUTED),
                tk.Label(tbl, text=(str(n) if n else "\u2013"),
                         font=(("Segoe UI", 13, "bold") if n else F), bg=BG,
                         fg=("#2e6b2e" if n else MUTED)),
            ]
            for c, w in enumerate(cells):
                w.grid(row=r, column=col0 + c, sticky="w", padx=(0, 14), pady=0)
            if kind in ("bruchus", "worm"):
                fn = _weevil_info if kind == "bruchus" else _worm_info
                for w in (cells[0], cells[1], cells[3], cells[4]):
                    w.configure(cursor="hand2")
                    w.bind("<Button-1>", fn)
                try:
                    _attach_tooltip(cells[0], "Click to learn more")
                except Exception:
                    pass
        if not rows:
            tk.Label(tbl, text=("No species found yet. Click a butterfly or a bee in the "
                                "garden to add it here."),
                     font=("Segoe UI", 13, "italic"),
                     bg=BG, fg=MUTED).grid(row=1, column=0, columnspan=5, sticky="w")
        self._present_species = {sp for _kd, _vv, sp in rows if sp}
        return frame

    def _worm_row_photo(self):
        """The earthworm, small: for its row in the Wildlife table."""
        ph = getattr(self, "_worm_row_ph", None)
        if ph is not None:
            return ph
        import worms as _wm
        pil = _wm.worm_picture(58, 28)
        ph = self._worm_row_ph = ImageTk.PhotoImage(pil, master=self.root)
        return ph

    def _crow_row_photo(self):
        """The crow, standing, small: for its row in the Wildlife table."""
        ph = getattr(self, "_crow_row_ph", None)
        if ph is not None:
            return ph
        import birds as _bd
        pil = _bd.pose_images("crow", 0.8)[("stand", 1)]
        bb = pil.getbbox()
        if bb:
            pil = pil.crop(bb)
        ph = self._crow_row_ph = ImageTk.PhotoImage(pil, master=self.root)
        return ph

    def _species_cell(self, parent, key, ids, BG):
        """The Species cell: the name the player found, or a box to type one."""
        F = ("Segoe UI", 13)
        if not key:
            return tk.Label(parent, text="", bg=BG)
        def _known(master, typed):
            """The name the player found, plus the Latin name."""
            box = tk.Frame(master, bg=BG)
            common, latin = self.SPECIES[key][:2]
            lbl = tk.Label(box, text=typed, font=("Segoe UI", 13, "bold"),
                           bg=BG, fg="#2e6b2e")
            lbl.pack(side="left")
            tk.Label(box, text=f" ({latin})", font=("Segoe UI", 13, "italic"),
                     bg=BG, fg="#6b5a44").pack(side="left")
            try:
                _attach_tooltip(lbl, f"{common} \u2014 {latin}")
            except Exception:
                pass
            return box

        if key in ids:
            return _known(parent, ids[key])
        holder = tk.Frame(parent, bg=BG)
        ent = tk.Entry(holder, width=16, font=F, bd=1, relief="solid",
                       bg="#FFFDF6", fg="#3b2a1a", insertbackground="#3b2a1a")
        ent.pack()
        drafts = getattr(self, "_species_drafts", None)
        if drafts is None:
            drafts = self._species_drafts = {}
        if drafts.get(key):
            ent.insert(0, drafts[key])     # survives an inspector refresh
        ent.bind("<KeyRelease>", lambda e: drafts.__setitem__(key, ent.get()), add="+")

        def _check(event=None, quiet=False):
            typed = ent.get().strip()
            if not typed:
                return
            if self._name_matches_species(key, typed):
                for w in holder.winfo_children():
                    w.destroy()
                _known(holder, typed).pack(anchor="w")
                drafts.pop(key, None)
                self._on_species_identified(key, typed)
            elif not quiet:
                ent.configure(bg="#F6D5CC")
                ent.after(700, lambda: ent.winfo_exists() and ent.configure(bg="#FFFDF6"))
            return "break"

        ent.bind("<Return>", _check)
        ent.bind("<KP_Enter>", _check)
        ent.bind("<FocusOut>", lambda e: _check(quiet=True))
        return holder

    def _inspector_home_pos(self, ww, wh):
        """Where a new Inspect window opens: its top left corner on the top
        left corner of the garden's first plot (kept on the screen). Falls
        back to the middle of the screen."""
        try:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
        except Exception:
            sw, sh = 1920, 1080
        # the plant window puts its tabs (Close / Inspect / TIE ...) left of
        # the content: the whole window, tabs included, starts at the garden
        # (it reached over Mendel's portrait)
        try:
            import plant_window as _pw
            _h = _pw.host(create=False)
            bar = int(_h._bar_w()) if _h is not None else int(_pw._scale(84))
        except Exception:
            bar = 0
        try:
            t = self.tiles[0]
            t.update_idletasks()
            x, y = int(t.winfo_rootx()) + bar, int(t.winfo_rooty())
            if t.winfo_ismapped() and x >= 0 and y >= 0:
                x = max(0, min(x, sw - ww))
                y = max(0, min(y, sh - wh - 48))     # room for the taskbar / dock
                return x, y
        except Exception:
            pass
        return max(0, (sw - ww) // 2), max(0, (sh - wh) // 2)

    def _let_window_go_above_inspector(self, other_win):
        """
        Let another window (Genotype Explorer, Trait Inheritance Explorer,
        ...) appear above the plant inspector, which is normally always
        on top of everything (see _open_plant_inspector) — restores the
        inspector's topmost status once `other_win` closes. Bound via
        <Destroy> on that specific window rather than overriding its own
        close handling, so this works regardless of how it actually gets
        closed (a Close button, the window's own X, Escape, ...).
        """
        insp = getattr(self, "_inspector_win", None)
        try:
            if insp is None or not insp.winfo_exists():
                insp = None
        except Exception:
            insp = None

        if insp is None:
            return
        # Both tabs of the one plant window (Inspect, TIE, Genotype share a
        # window): yielding the inspector's "always on top" would take it
        # from that shared window, and the TIE then fell behind the garden
        # as soon as the main window was clicked (e.g. Cyril's ▶). Nothing
        # to yield then: the tab shows in the same, still-on-top window.
        try:
            h1 = getattr(insp, "_host", None) or insp.winfo_toplevel()
            h2 = getattr(other_win, "_host", None) or other_win.winfo_toplevel()
            if h1 is h2 or str(h1) == str(h2):
                return
        except Exception:
            pass

        def _yield_and_raise():
            # Turning off the inspector's topmost doesn't, by itself,
            # raise anything else above it — it only stops the inspector
            # from forcing itself back to the front. other_win still needs
            # to be explicitly lifted. Deferred (rather than done
            # immediately after construction) because windows like TIE do
            # their own maximize/positioning setup via their own delayed
            # after() calls — acting immediately here could race that and
            # get overridden by it.
            try:
                if insp.winfo_exists():
                    insp.attributes('-topmost', False)
            except Exception:
                pass
            try:
                other_win.lift()
                other_win.focus_force()
            except Exception:
                pass

        try:
            other_win.after(150, _yield_and_raise)
        except Exception:
            _yield_and_raise()

        def _restore(event=None):
            try:
                if insp.winfo_exists():
                    insp.attributes('-topmost', True)
            except Exception:
                pass

        try:
            other_win.bind("<Destroy>", _restore, add="+")
        except Exception:
            pass

    # Which Inspect-window sections are open (remembered between windows
    # and game sessions, see _inspector_sections)
    _INSPECTOR_SECTIONS = (("traits", "Traits"), ("harvest", "Harvest"),
                           ("crossing", "Crossing"), ("wildlife", "Wildlife"))

    # "Traits only": a small window with just the selected plant's traits,
    # stacked vertically, for browsing quickly through the garden. It
    # follows the selection; the arrow goes back to the full Inspect window.
    # Icons and text the same size as in the Inspect window.
    _TRAITS_ONLY_ICON = 64

    _INSPECTOR_SECTIONS_DEFAULT = {"crossing": True, "traits": True,
                                   "harvest": True, "wildlife": False}

    def _inspector_sections(self):
        # The tutorial can open the window with its own choice for a while
        # (then nothing is saved).
        ov = getattr(self, "_tut_insp_sections", None)
        if ov is not None:
            return ov
        st = getattr(self, "_insp_sections_state", None)
        if st is None:
            st = dict(self._INSPECTOR_SECTIONS_DEFAULT)
            try:
                saved = _load_display_settings().get("inspector_sections") or {}
                for k in st:
                    if k in saved:
                        st[k] = bool(saved[k])
            except Exception:
                pass
            self._insp_sections_state = st
        return st

    def _save_inspector_sections(self):
        if getattr(self, "_tut_insp_sections", None) is not None:
            return                               # the tutorial's choice, not the player's
        try:
            s = _load_display_settings()
            s["inspector_sections"] = dict(self._inspector_sections())
            _save_display_settings(s)
        except Exception:
            pass

    def _open_plant_inspector(self, plant, status_rows=None):
        """
        The Inspect window: a header (picture, number, stage, health/water,
        note) with section buttons — Crossing (flowers: emasculate,
        pollinate, collect pollen), Traits, Harvest (pods) and Wildlife —
        that fold their sections in and out (remembered for next time).

        Built once per selected plant. While it stays open everything in
        it changes in place (self._insp_live, called from
        _refresh_inspector_if_open): buds appearing and opening, stage,
        pods, traits being discovered, harvested-seed counts — the window
        is not rebuilt for those.
        """
        self._note_inspected(plant)
        BG = "#f5f0e6"
        existing = getattr(self, "_inspector_win", None)
        reuse = False
        try:
            reuse = existing is not None and bool(existing.winfo_exists())
        except Exception:
            reuse = False

        if reuse:
            win = existing
            for w in win.winfo_children():
                w.destroy()
        else:
            # a tab of the shared plant window (with the TIE and the
            # Genotype Viewer) — see plant_window.py
            try:
                import plant_window as _pw
                _pw.install(self)
                win = _pw.PlantPane(self.root, key="inspect")
            except Exception:
                win = tk.Toplevel(self.root)
            win.withdraw()   # hidden until fully built and positioned — see below
            self._inspector_win = win
            # the garden's shortcuts work here too (S / Shift+S harvest,
            # W water, E, C, P ...); not while typing (e.g. in the note box)
            try:
                self._forward_hotkeys(win)
            except Exception:
                pass
        self._insp_live = []
        self._flower_panel_live = None
        self._inspector_flower_trait_lbls = []
        self._inspector_live_labels = {}

        try:
            win.attributes('-topmost', True)
        except Exception:
            pass

        if plant is None:
            win.title("Inspect")
            win.configure(bg=BG)
            win.resizable(False, False)
            msg_frame = tk.Frame(win, bg=BG)
            msg_frame.place(relx=0.5, rely=0.5, anchor="center")
            tk.Label(msg_frame, text="No plant selected", font=("Segoe UI", 18, "italic"),
                     bg=BG, fg="#999").pack()
            if not reuse:
                win.update_idletasks()
                ww, wh = 420, 220
                x, y = self._inspector_home_pos(ww, wh)
                win.geometry(f"{ww}x{wh}+{x}+{y}")
                win.deiconify()
            return

        pid = getattr(plant, "id", "?")
        gen = getattr(plant, "generation", "?")
        win.title(f"Inspect — Plant {pid}")
        win.configure(bg=BG)
        win.resizable(False, False)

        def _fit_window():
            try:
                win.update_idletasks()
                win.geometry(f"{win.winfo_reqwidth()}x{win.winfo_reqheight()}")
            except Exception:
                pass

        def _run_action(cmd):
            cmd()
            self._refresh_inspector_if_open()

        def _run_action_close_first(cmd):
            # Dialogs (emasculation, pollination, anthers): the inspector
            # steps aside (hidden, not closed) and comes back afterwards
            # exactly as it was — updated in place, not rebuilt.
            try:
                if getattr(self, "_inspector_win", None) is not None:
                    # remembered, so it comes back at exactly the same place
                    self._inspector_geom = self._inspector_win.geometry()
                    self._inspector_win.withdraw()
            except Exception:
                pass
            self._reopen_inspector_after_dialog = True
            cmd()
            self.root.after(800, self._inspector_dialog_watch)

        # ================= header =================
        header = tk.Frame(win, bg=BG, padx=16, pady=10)
        header.pack(fill="x")

        portrait_img = self._inspect_portrait_photo(plant)
        self._inspector_hearts = []
        if portrait_img is not None:
            # the plant, and under it its health as up to 4 hearts (as on
            # its plot), the plant a little raised so the header keeps its height
            pcol = tk.Frame(header, bg=BG)
            pcol.pack(side="left", padx=(0, 12))
            portrait = tk.Label(pcol, image=portrait_img, bg=BG, bd=0)
            portrait.image = portrait_img
            portrait.pack(side="top")
            self._inspector_portrait = (portrait, getattr(plant, "_icon_key", None))
            if getattr(plant, "health", None) is not None:
                hrow = tk.Frame(pcol, bg=BG)
                hrow.pack(side="top", pady=(0, 0))
                for _i in range(4):
                    lh = tk.Label(hrow, text="\u2665", font=("Segoe UI Symbol", 14, "bold"),
                                  bg=BG, fg="#cfc6b4", bd=0, padx=0, pady=0)
                    lh.pack(side="left", padx=1)
                    self._inspector_hearts.append(lh)
                self._paint_inspector_hearts(plant)

        id_box = tk.Frame(header, bg=BG)
        id_box.pack(side="left", anchor="w", padx=(0, 20))
        title_row = tk.Frame(id_box, bg=BG)
        title_row.pack(anchor="w")
        tk.Label(title_row, text=f"Plant {pid}", font=("Segoe UI", 14, "bold"),
                 bg=BG).pack(side="left")
        # a mutated plant (Curiosity Garden): \u2726, hovered: the mutation
        try:
            import curiosity as _cu
            _mtip = _cu.mark_tip(plant, revealed=_cu.revealed(self), grown=True)
            if _mtip:
                _cu.tk_mark(title_row, _mtip, bg=BG, size=14).pack(side="left", padx=(4, 0))
        except Exception:
            pass
        tk.Label(title_row, text=f"   Generation: {gen}", font=("Segoe UI", 14),
                 bg=BG, fg="#555").pack(side="left")
        stage_name = STAGE_NAMES.get(getattr(plant, "stage", None), f"Stage {getattr(plant, 'stage', '?')}")
        if not getattr(plant, "alive", True):
            stage_name = "dead"
        self._inspector_stage_label = tk.Label(id_box, text=f"Stage: {stage_name}",
                                               font=("Segoe UI", 14, "bold"), bg=BG, fg="#333")
        self._inspector_stage_label.pack(anchor="w")

        # emasculated / pollinated counts and plant status (live)
        tags_row = tk.Frame(id_box, bg=BG)
        tags_row.pack(anchor="w")
        lbl_e = tk.Label(tags_row, text="", font=("Segoe UI", 14, "bold"), bg=BG, fg="#6a4fb3")
        lbl_p = tk.Label(tags_row, text="", font=("Segoe UI", 14, "bold"), bg=BG, fg="#2e7d32")
        lbl_s = tk.Label(id_box, text="", font=("Segoe UI", 13), bg=BG, fg="#8a5a20")

        def _upd_tags():
            try:
                fl = plant.ensure_flowers()
            except Exception:
                fl = []
            n_e = sum(1 for f in fl if f.get("emasc"))
            n_p = sum(1 for f in fl if f.get("pollen"))
            for lbl, txt, padx in ((lbl_e, f"✓ Emasculated: {n_e} of {len(fl)} flowers" if n_e else "", (0, 12)),
                                   (lbl_p, f"✓ Pollinated: {n_p}" if n_p else "", 0)):
                if txt:
                    if lbl.cget("text") != txt:
                        lbl.configure(text=txt)
                    if not lbl.winfo_ismapped():
                        lbl.pack(side="left", padx=padx)
                elif lbl.winfo_ismapped():
                    lbl.pack_forget()
            bits = []
            if getattr(plant, "is_weak", False):
                bits.append("⚠ Weak plant")
            if getattr(plant, "fruit_fails", False) and int(getattr(plant, "stage", 0) or 0) >= 6:
                bits.append("⚠ Set no fruit — the flowers dropped")
            if not getattr(plant, "alive", True):
                bits = ["This plant has died."]
            elif getattr(plant, "fully_harvested", False):
                bits.append("Fully harvested — no pods remain")
            elif int(getattr(plant, "stage", 0) or 0) < 4:
                bits.append("Growing")
            txt = "   ·   ".join(bits)
            if lbl_s.cget("text") != txt:
                lbl_s.configure(text=txt)
            if txt and not lbl_s.winfo_ismapped():
                lbl_s.pack(anchor="w", before=hw_row)
            elif not txt and lbl_s.winfo_ismapped():
                lbl_s.pack_forget()

        # health / water (updated in place by _update_inspector_health_water)
        health = getattr(plant, "health", None)
        water = getattr(plant, "water", None)
        hw_row = tk.Frame(id_box, bg=BG)
        hw_row.pack(anchor="w", pady=(4, 0))
        self._inspector_health_label = None
        self._inspector_water_label = None
        if health is not None:
            h_color = "#c0392b" if health < 30 else ("#b8860b" if health < 60 else "#2e7d32")
            self._inspector_health_label = tk.Label(
                hw_row, text=f"Health: {int(health)}%", font=("Segoe UI", 14, "bold"),
                bg=BG, fg=h_color)
            self._inspector_health_label.pack(side="left", padx=(0, 16))
        if water is not None:
            w = float(water)
            if w < 20 or w > 95:
                w_color, w_note = "#c0392b", "  ⚠ CRITICAL"
            elif w < 30 or w > 85:
                w_color, w_note = "#b8860b", "  ⚠ low/high"
            else:
                w_color, w_note = "#2e7d32", ""
            self._inspector_water_label = tk.Label(
                hw_row, text=f"Water: {int(w)}%{w_note}", font=("Segoe UI", 14, "bold"),
                bg=BG, fg=w_color)
            self._inspector_water_label.pack(side="left")
        _upd_tags()
        self._insp_live.append(_upd_tags)

        # right: the note
        right = tk.Frame(header, bg=BG)
        right.pack(side="right", anchor="ne", padx=(12, 0))
        bar = tk.Frame(right, bg=BG)
        bar.pack(anchor="e")
        # The section buttons get their own row on the left, under the
        # header: the window's left edge never moves, so they stay exactly
        # where they are when a section opens or closes and the window
        # changes its width.
        tabs = tk.Frame(win, bg=BG, padx=16)
        tabs.pack(fill="x", pady=(0, 2))
        sections = self._inspector_sections()
        slots, btns = {}, {}
        self._inspector_section_btns = btns      # the tutorial points at "Harvest"

        def _style_btn(key):
            on = sections.get(key, False)
            b = btns.get(key)
            if b is not None:
                b.configure(bg="#8a7a52" if on else "#e8e0cf", fg="white" if on else "#3b2a1a")

        def _toggle(key):
            sections[key] = not sections.get(key, False)
            self._save_inspector_sections()
            _show_section(key)
            _style_btn(key)
            _fit_window()

        def _open_section(key):
            # (the tutorial opens a section for the player, e.g. Crossing
            # while Cyril shows the buds)
            if not sections.get(key, False):
                _toggle(key)
        self._inspector_open_section = _open_section

        for key, label in self._INSPECTOR_SECTIONS:
            b = tk.Label(tabs, text=label, font=("Segoe UI", 12, "bold"), padx=10, pady=4,
                         cursor="hand2", relief="flat")
            b.pack(side="left", padx=(0, 6))
            self._bind_click(b, lambda k=key: _toggle(k))
            btns[key] = b
            _style_btn(key)

        # The note: button in the button row (right), preview box at the
        # top right. Changed in place after editing the note (no rebuild).
        # Same box as the section buttons: same font and padding, and its
        # holder is exactly as tall as they are (the quill picture is sized
        # to the text, and the holder fixes the height anyway).
        note_hold = tk.Frame(tabs, bg=BG)
        note_hold.pack(side="right")
        _quill = self._pencil_icon(20)
        note_btn = tk.Label(note_hold, text=(" Make note" if _quill else "\u270e  Make note"),
                            image=_quill or "", compound="left",
                            font=("Segoe UI", 12, "bold"),
                            padx=10, pady=4, cursor="hand2", relief="flat",
                            bg="#e8e0cf", fg="#3b2a1a")
        note_btn.image = _quill
        note_btn._is_flat_button = True          # keeps its colour (inspector theme)
        note_btn.place(x=0, y=0, relwidth=1, relheight=1)
        note_btn.bind("<Enter>", lambda e: note_btn.configure(bg="#d0c8b7"))
        note_btn.bind("<Leave>", lambda e: note_btn.configure(bg="#e8e0cf"))
        note_btn.bind("<Button-1>", lambda e, p=plant: self._edit_plant_note(p, parent=win))
        self._inspector_note_btn = note_btn       # the tutorial points at it
        note_box = [None]

        def _size_note_btn():
            try:
                ref = btns.get("wildlife") or next(iter(btns.values()))
                note_hold.configure(width=note_btn.winfo_reqwidth(), height=ref.winfo_reqheight())
            except Exception:
                pass

        def _upd_note():
            try:
                if not win.winfo_exists():
                    return
            except Exception:
                return
            note_txt = self._plant_note(pid)
            try:
                _q = " " if note_btn.image else "\u270e  "
                note_btn.configure(text=(_q + "Edit note" if note_txt else _q + "Make note"))
                _size_note_btn()
            except Exception:
                pass
            if note_box[0] is not None:
                try:
                    note_box[0].destroy()
                except Exception:
                    pass
                note_box[0] = None
            if note_txt:
                lines = [ln for ln in note_txt.splitlines() if ln.strip()] or [note_txt]
                preview = []
                for ln in lines[:2]:
                    preview.append(ln if len(ln) <= 38 else ln[:37].rstrip() + "…")
                if len(lines) > 2 and not preview[-1].endswith("…"):
                    preview[-1] += " …"
                nbox = tk.Frame(right, bg="#FBF3D9", highlightbackground="#D9A520",
                                highlightthickness=1, padx=8, pady=4, cursor="hand2")
                nbox.pack(anchor="e")
                nlbl = tk.Label(nbox, text="⚑  " + "\n".join(preview),
                                font=("Segoe UI", 11, "italic"), bg="#FBF3D9", fg="#5a4a20",
                                justify="left", cursor="hand2")
                nlbl.pack(anchor="w")
                for w_ in (nbox, nlbl):
                    w_.bind("<Button-1>", lambda e, p=plant: self._edit_plant_note(p, parent=win))
                _attach_tooltip(nlbl, "Click to read the whole note")
                note_box[0] = nbox

        _upd_note()
        self._insp_update_note = (str(pid), _upd_note)

        # ================= sections (fixed order, each in its own slot) =================
        for key, _label in self._INSPECTOR_SECTIONS:
            slot = tk.Frame(win, bg=BG)
            slot.pack(fill="x")
            slots[key] = slot
        contents = {}

        def _show_section(key):
            c = contents.get(key)
            if c is None:
                return
            if sections.get(key, False):
                c.pack(fill="x")
                if key == "wildlife":
                    self._check_popular_plant(plant)
            else:
                c.pack_forget()
                # an emptied Tk frame keeps its old size — shrink it by hand
                try:
                    slots[key].configure(height=1, width=1)
                except Exception:
                    pass

        def _section_frame(key):
            fr = tk.Frame(slots[key], bg=BG)
            tk.Frame(fr, height=1, bg="#c8c0ac").pack(fill="x", padx=16, pady=(4, 6))
            contents[key] = fr
            return fr

        # --- Crossing: the flowers ---
        try:
            self._build_flower_panel(_section_frame("crossing"), plant, BG,
                                     _run_action_close_first, _run_action)
        except Exception:
            logging.debug("Flower panel failed", exc_info=True)

        # --- Traits ---
        try:
            self._build_traits_section(_section_frame("traits"), plant, BG)
        except Exception:
            logging.debug("Traits section failed", exc_info=True)

        # --- Harvest: the pods ---
        try:
            self._build_harvest_section(_section_frame("harvest"), plant, BG, _run_action)
        except Exception:
            logging.debug("Harvest section failed", exc_info=True)

        # --- Wildlife ---
        try:
            wl = _section_frame("wildlife")
            self._build_wildlife_table(wl, plant, BG).pack(anchor="w", padx=16, pady=(0, 8))
            self._wildlife_panel = (wl, plant, BG)     # (rebuilt on a new species)
        except Exception as e:
            logging.debug(f"Wildlife panel failed: {e}")

        for key, _label in self._INSPECTOR_SECTIONS:
            _show_section(key)

        # ================= bottom buttons =================
        bottom_row = tk.Frame(win, bg=BG)
        bottom_row.pack(pady=(8, 12))
        # (Close, the Genotype Viewer and the TIE are tabs of the shared
        # plant window now — see plant_window.py; the laws are unlocked with
        # »Unlock« beside them in the main window, or a plot's right-click menu)

        # The Hidden / Dominant Seven: the player shows the plant to Cyril
        try:
            import missions as _ms
            _kind = _ms.seven_claim_kind(self)
        except Exception:
            _kind = None
        if _kind:
            _word = "recessive" if _kind == "rec" else "dominant"
            self._make_flat_button(
                bottom_row, f"All seven {_word}",
                lambda p=plant: _ms.claim_seven(self, p, parent=win),
                bg="#d9c27a", fg="#3b2a1a",
                font=("Segoe UI", 14, "bold")).pack(side="left", padx=6)
        if not bottom_row.winfo_children():
            bottom_row.pack_forget()         # (nothing to show: no empty gap)

        self._insp_fit = _fit_window
        try:
            self._inspector_last_sig = self._compute_inspector_sig(getattr(self, "selected_index", None), plant)
        except Exception:
            pass
        win.update_idletasks()
        ww = win.winfo_reqwidth()
        wh = win.winfo_reqheight()
        if reuse:
            win.geometry(f"{ww}x{wh}")
        else:
            x, y = self._inspector_home_pos(ww, wh)
            win.geometry(f"{ww}x{wh}+{x}+{y}")
            win.deiconify()

    def _build_traits_section(self, parent, plant, BG):
        """Planted seed | discovered traits | harvested seeds — the
        discovered cells and the seed counts update in place."""
        bar = tk.Frame(parent, bg=BG, padx=16)
        bar.pack(fill="x")
        self._make_flat_button(bar, "Show traits only", self._open_traits_only,
                               bg="#e8e0cf", fg="#3b2a1a",
                               font=("Segoe UI", 11, "bold")).pack(side="right")
        row = tk.Frame(parent, bg=BG, padx=16, pady=4)
        row.pack(fill="x")

        def _vsep():
            tk.Frame(row, width=2, bg="#c8c0ac").pack(side="left", fill="y", padx=10)

        # The planted pea: its colour and its shape (round / wrinkled) are
        # both seen before sowing.
        _tr = getattr(plant, "traits", {}) or {}
        own_seed_color = _tr.get("seed_color")
        own_seed_shape = _tr.get("seed_shape")
        own_cell = tk.Frame(row, bg=BG)
        own_cell.pack(side="left", padx=6)
        tk.Label(own_cell, text="planted seed", font=("Segoe UI", 14), bg=BG, fg="#999").pack()
        own_slots = tk.Frame(own_cell, bg=BG)
        own_slots.pack()
        # »The Magnificent Seven«: each form is named in the notebook, so
        # the seed's two forms get a caption (or »Record«) of their own
        seven_own = self._seven_mode(plant)
        own_caps = []
        for _key, _val in (("seed_color", own_seed_color), ("seed_shape", own_seed_shape)):
            own_col = tk.Frame(own_slots, bg=BG)
            own_col.pack(side="left", padx=(0, 4) if seven_own else 0)
            own_slot = tk.Frame(own_col, bg=BG, height=64, width=64)
            own_slot.pack_propagate(False)
            own_slot.pack()
            if seven_own:
                _oc = tk.Label(own_col, text=str(_val or ""), font=("Segoe UI", 14), bg=BG,
                               fg="#555")
                _oc.pack()
                self._seven_cap_bind(_oc, plant, _key)
                own_caps.append((_oc, _key, str(_val or ""), [None]))
            img = None
            if _val:
                try:
                    p = trait_icon_path(_key, _val)
                    img = safe_image(p) if p else None
                except Exception:
                    img = None
            if img:
                ic = tk.Label(own_slot, image=img, bg=BG)
                ic.image = img
                ic.place(relx=0.5, rely=0.5, anchor="center")
            else:
                tk.Label(own_slot, text="?", font=("Segoe UI", 34, "bold"),
                         bg=BG, fg="#888888").place(relx=0.5, rely=0.5, anchor="center")
        _own_txt = ", ".join(str(v) for v in (own_seed_color, own_seed_shape) if v)
        if _own_txt and not seven_own:
            tk.Label(own_cell, text=_own_txt, font=("Segoe UI", 14), bg=BG, fg="#555").pack()
        if own_caps:
            def _upd_own():
                for _oc, _k, _t, _last in own_caps:
                    try:
                        if _oc.winfo_exists():
                            _last[0] = self._seven_cap_paint(_oc, plant, _k, _t, BG, _last[0])
                    except Exception:
                        pass
            _upd_own()
            self._insp_live.append(_upd_own)
        _vsep()

        group = tk.Frame(row, bg=BG)
        group.pack(side="left")
        tk.Label(group, text="discovered traits", font=("Segoe UI", 14), bg=BG, fg="#999").pack()
        drow = tk.Frame(group, bg=BG)
        drow.pack()
        cells = {}
        for k in self._INSPECTOR_TRAIT_ORDER:
            cell = tk.Frame(drow, bg=BG)
            cell.pack(side="left", padx=6)
            slot = tk.Frame(cell, bg=BG, height=64, width=64)
            slot.pack_propagate(False)
            slot.pack()
            ic = tk.Label(slot, bg=BG)
            ic.place(relx=0.5, rely=0.5, anchor="center")
            cap = tk.Label(cell, text="", font=("Segoe UI", 14), bg=BG)
            cap.pack()
            cells[k] = (ic, cap, [None])
            self._seven_cap_bind(cap, plant, k)

        def _icon_path(k, v, revealed):
            path = None
            try:
                if k in ("flower_position", "flower_color"):
                    path = self._flower_trait_icon_path(plant, k, v, revealed)
                elif k == "pod_shape":
                    col = revealed.get("pod_color")
                    if v and col:
                        path = pod_shape_icon_path(v, col)
                elif k == "pod_color":
                    shp = (revealed.get("pod_shape")
                           or (getattr(plant, "traits", {}) or {}).get("pod_shape"))
                    if v and shp:
                        path = pod_shape_icon_path(shp, v)
                if not path:
                    path = trait_icon_path(k, v)
            except Exception:
                path = None
            return path

        def _upd_traits():
            revealed = getattr(plant, "revealed_traits", {}) or {}
            for k, (ic, cap, last) in cells.items():
                if k in revealed:
                    v = revealed[k]
                    path = _icon_path(k, v, revealed)
                    key = ("v", v, path, self._seven_state(plant, k))
                    if last[0] != key:
                        img = None
                        try:
                            img = safe_image(path) if path else None
                        except Exception:
                            img = None
                        ic.configure(image=img or "", text="" if img else "?",
                                     font=("Segoe UI", 14), fg="#555")
                        ic.image = img
                        cap.configure(text=str(v), fg="#555")
                        self._seven_cap_paint(cap, plant, k, str(v), BG)
                        last[0] = key
                else:
                    if last[0] != "?":
                        ic.configure(image="", text="?", font=("Segoe UI", 34, "bold"), fg="#888888")
                        ic.image = None
                        cap.configure(text=k.replace("_", " "), fg="#999", bg=BG, cursor="",
                                      padx=0)
                        last[0] = "?"
        _upd_traits()
        self._insp_live.append(_upd_traits)
        _vsep()

        tg = tk.Frame(row, bg=BG)
        tg.pack(side="left", padx=6)
        tk.Label(tg, text="harvested seeds", font=("Segoe UI", 14), bg=BG, fg="#999").pack()
        # Colour and shape of the harvested peas — both seen in the peas
        # themselves, right at harvest (the next generation's seed traits).
        grid_ = tk.Frame(tg, bg=BG)
        grid_.pack(pady=(2, 0))
        self._inspector_tally_labels = {}
        for r_, (key, values) in enumerate((("seed_color", ("yellow", "green")),
                                            ("seed_shape", ("round", "wrinkled")))):
            for c_, val in enumerate(values):
                one = tk.Frame(grid_, bg=BG)
                one.grid(row=r_, column=c_, sticky="w", padx=(0, 14), pady=1)
                img = self._small_trait_icon(key, val, 30)
                if img:
                    ic = tk.Label(one, image=img, bg=BG)
                    ic.image = img
                    ic.pack(side="left")
                cnt = tk.Label(one, text=f"0 {val}", font=("Segoe UI", 14), bg=BG, fg="#555",
                               width=11, anchor="w")
                cnt.pack(side="left", padx=(4, 0))
                self._inspector_tally_labels[(key, val)] = cnt

        # True Breeders: »Record« (with the quill) once the plant's own peas tell
        _pen = self._pencil_icon(20)
        rec_btn = tk.Label(tg, text=(" Record" if _pen else "\u270e Record"), image=_pen,
                           compound="left", fg="#3b2a1a", bg="#e8e0cf", cursor="hand2",
                           padx=8, pady=2, font=("Segoe UI", 13, "bold"))
        rec_btn.image = _pen
        rec_state = {"shown": False}

        def _rec_click():
            try:
                import missions as _ms
                _ms.open_pure_record(self, plant, near=rec_btn,
                                     on_done=lambda: _upd_tally())
            except Exception:
                pass
        try:
            import missions as _ms
            _ms._click(self, rec_btn, _rec_click)
        except Exception:
            pass

        def _upd_tally():
            counts = self._harvest_counts(plant)
            for (key, val), lbl in (getattr(self, "_inspector_tally_labels", None) or {}).items():
                try:
                    t = f"{counts[key].get(val, 0)} {val}"
                    if lbl.winfo_exists() and lbl.cget("text") != t:
                        lbl.configure(text=t)
                except Exception:
                    pass
            try:
                import missions as _ms
                show = _ms.pure_recordable(self, plant) is not None
            except Exception:
                show = False
            try:
                if show != rec_state["shown"] and rec_btn.winfo_exists():
                    rec_state["shown"] = show
                    if show:
                        rec_btn.pack(pady=(6, 0))
                    else:
                        rec_btn.pack_forget()
            except Exception:
                pass
        _upd_tally()
        self._insp_live.append(_upd_tally)

    def _harvest_counts(self, plant):
        """{"seed_color": {form: n}, "seed_shape": {form: n}}: every pea
        harvested from this plant, from the archive's record of each pod
        (the same record the TIE and the missions count) — so the numbers
        agree everywhere, older saves included. The plant's own tally only
        if the archive has nothing for it."""
        out = {"seed_color": {}, "seed_shape": {}}
        try:
            recs = ((getattr(self, "archive", {}) or {}).get("pod_seeds") or {}).get(
                str(getattr(plant, "id", ""))) or []
        except Exception:
            recs = []
        for r in recs:
            if not isinstance(r, dict):
                continue
            for k in ("seed_color", "seed_shape"):
                v = r.get(k)
                if v:
                    out[k][v] = out[k].get(v, 0) + 1
        if not recs:
            out = {"seed_color": dict(getattr(plant, "_seed_color_counts", None) or {}),
                   "seed_shape": dict(getattr(plant, "_seed_shape_counts", None) or {})}
        return out

    # »The Magnificent Seven«, traits-only view: a form still to be named
    # (the quill picture follows it)
    _RECORD_HINT = "? \u2014 record it in Inspect"

    def _pencil_icon(self, size):
        """The notebook quill (icons/quill.png), as a PhotoImage, or None."""
        cache = self.__dict__.setdefault("_pencil_cache", {})
        if size in cache:
            return cache[size]
        try:
            im = Image.open(os.path.join(ICONS_DIR, "quill.png")).convert("RGBA")
            ph = ImageTk.PhotoImage(im.resize((size, size), Image.LANCZOS))
        except Exception:
            ph = None
        cache[size] = ph
        return ph

    # ---- »The Magnificent Seven«: naming each form in the notebook -------
    def _seven_mode(self, plant):
        """The mission runs and this plant counts (grown from a harvested seed)."""
        try:
            import missions as _ms
            return bool(_ms.seven_active(self) and _ms._plant_counts(plant))
        except Exception:
            return False

    def _seven_state(self, plant, trait):
        try:
            import missions as _ms
            return _ms.seven_status(self, plant, trait)
        except Exception:
            return None

    def _seven_cap_bind(self, cap, plant, trait):
        """A click on the caption opens the notebook question (only while the
        form still waits to be named)."""
        def _go():
            try:
                import missions as _ms
                if _ms.seven_status(self, plant, trait) == "record":
                    _ms.open_seven_record(self, plant, trait, on_done=self._seven_refresh,
                                          near=cap)
            except Exception:
                pass
        try:
            import missions as _ms
            _ms._click(self, cap, _go)
        except Exception:
            pass

    def _seven_cap_paint(self, cap, plant, trait, text, BG, last=None):
        """The caption under a trait: its name, or »Record« (with the quill) while the form
        waits to be named (the name stays hidden until then)."""
        st = self._seven_state(plant, trait)
        if st == last and last is not None:
            return st
        if st == "record":
            _pen = self._pencil_icon(18)
            cap.configure(text=(" Record" if _pen else "\u270e Record"), image=_pen or "",
                          compound="left", fg="#3b2a1a", bg="#e8e0cf", cursor="hand2",
                          padx=6, font=("Segoe UI", 13, "bold"))
            cap.image = _pen
        elif st == "locked":
            _pen = self._pencil_icon(16)
            cap.configure(image=_pen or "", compound="left",
                          text=(" tomorrow" if _pen else "\u270e tomorrow"), fg="#b0a48c", bg=BG,
                          cursor="", padx=0, font=("Segoe UI", 13, "italic"))
            cap.image = _pen
        elif st == "recorded":
            cap.configure(image="", text=f"{text} \u2713", fg="#4f7d3a", bg=BG, cursor="", padx=0,
                          font=("Segoe UI", 14))
        else:
            cap.configure(image="", text=text, fg="#555", bg=BG, cursor="", padx=0, font=("Segoe UI", 14))
        return st

    def _seven_refresh(self):
        for fn in list(getattr(self, "_insp_live", None) or []):
            try:
                fn()
            except Exception:
                pass
        try:
            self._refresh_traits_only_if_open(force=True)
        except Exception:
            pass

    def _open_traits_only(self):
        pos = None
        try:
            w = getattr(self, "_inspector_win", None)
            if w is not None and w.winfo_exists():
                pos = (w.winfo_rootx(), w.winfo_rooty())
                w.destroy()
            self._inspector_win = None
        except Exception:
            pass
        BG = "#f5f0e6"
        tw = getattr(self, "_traits_only_win", None)
        try:
            if tw is not None and tw.winfo_exists():
                tw.lift()
                return
        except Exception:
            pass
        tw = tk.Toplevel(self.root)
        tw.withdraw()
        tw.title("Traits")
        tw.configure(bg=BG)
        tw.resizable(False, False)
        try:
            tw.attributes("-topmost", True)
        except Exception:
            pass
        self._traits_only_win = tw
        self._traits_only_sig = None
        try:
            self._forward_hotkeys(tw)        # the garden's shortcuts work here too
        except Exception:
            pass
        top = tk.Frame(tw, bg=BG, padx=10, pady=6)
        top.pack(fill="x")

        def _back():
            try:
                self._traits_only_pos = (tw.winfo_rootx(), tw.winfo_rooty())
                tw.destroy()
            except Exception:
                pass
            self._traits_only_win = None
            self._on_inspect_unified()

        # "Return to" + the magnifier of the Inspect button
        mag = None
        try:
            _ip = os.path.join(ICONS_DIR, "inspect.png")
            if os.path.exists(_ip):
                _im = Image.open(_ip).convert("RGBA")
                _im.thumbnail((_isc(28), _isc(28)), Image.LANCZOS)
                mag = ImageTk.PhotoImage(_im)
        except Exception:
            mag = None
        back = tk.Label(top, text="Return to" + ("" if mag else "  \U0001F50D"), image=mag or "",
                        compound="right", font=("Segoe UI", 12, "bold"), bg="#e8e0cf",
                        fg="#3b2a1a", padx=8, pady=2, cursor="hand2")
        back.image = mag
        back.pack(side="left")
        # on mouse-up, so the click can't fall through to the garden
        back.bind("<ButtonRelease-1>", lambda e: _back())
        _attach_tooltip(back, "Back to the full Inspect window")
        self._traits_only_title = tk.Label(top, text="", font=("Segoe UI", 14, "bold"), bg=BG)
        tk.Frame(tw, width=360, height=1, bg=BG).pack()     # a comfortable minimum width
        self._traits_only_title.pack(side="left", padx=(10, 0))
        self._traits_only_body = tk.Frame(tw, bg=BG, padx=10, pady=4)
        self._traits_only_body.pack(fill="both", expand=True)
        def _close():
            try:
                self._traits_only_pos = (tw.winfo_rootx(), tw.winfo_rooty())
            except Exception:
                pass
            tw.destroy()
            self._traits_only_win = None
        tw.protocol("WM_DELETE_WINDOW", _close)
        self._refresh_traits_only_if_open(force=True)
        tw.update_idletasks()
        # Where it was last time; the first time it snaps to the right of
        # the garden: its right edge just past the last plot, its top level
        # with the top of the garden.
        pos = getattr(self, "_traits_only_pos", None)
        if pos is None:
            try:
                plots = [t for t in self._all_plot_tiles() if t.winfo_ismapped()]
                right = max(t.winfo_rootx() + t.winfo_width() for t in plots)
                top = min(t.winfo_rooty() for t in plots)
                pos = (max(0, right + 12 - tw.winfo_reqwidth()), max(0, top))
            except Exception:
                pos = (max(0, (tw.winfo_screenwidth() - tw.winfo_reqwidth()) // 2), 120)
        tw.geometry(f"+{pos[0]}+{pos[1]}")
        tw.deiconify()

    def _traits_only_harvest_buttons(self, parent, plant, BG):
        """Harvest | All next to the pods, like Water | All in the garden:
        one ripe pod, or all ripe pods of the selected plant."""
        box = tk.Frame(parent, bg="#e8e0cf")
        box.pack(side="right", padx=(6, 0))
        img = None
        try:
            hp = os.path.join(ICONS_DIR, "harvest.png")
            if os.path.exists(hp):
                im = Image.open(hp).convert("RGBA")
                im.thumbnail((_isc(30), _isc(30)), Image.LANCZOS)
                img = ImageTk.PhotoImage(im)
        except Exception:
            img = None
        try:
            ripe = int(plant.ripe_pods())
        except Exception:
            ripe = int(getattr(plant, "pods_remaining", 0) or 0) if int(getattr(plant, "stage", 0) or 0) >= 7 else 0
        fg = "#3b2a1a" if ripe else "#a09a8c"

        def one():
            self._suppress_inspector_refresh = True
            try:
                rec = self._on_harvest_selected()      # (counts its peas itself)
            finally:
                self._suppress_inspector_refresh = False
            self._refresh_inspector_if_open()

        def all_():
            self._on_harvest_all_selected()
            self._refresh_inspector_if_open()

        b1 = tk.Label(box, image=img or "", text="" if img else "Harvest", bg="#e8e0cf", fg=fg,
                      font=("Segoe UI", 12, "bold"), padx=8, pady=4, cursor="hand2")
        b1.image = img
        b1.pack(side="left")
        tk.Frame(box, width=1, bg="#9A9A9A").pack(side="left", fill="y", pady=3)
        b2 = tk.Label(box, text="All", bg="#e8e0cf", fg=fg, font=("Segoe UI", 12, "bold"),
                      padx=8, pady=4, cursor="hand2")
        b2.pack(side="left")
        b1.bind("<ButtonRelease-1>", lambda e: one())
        b2.bind("<ButtonRelease-1>", lambda e: all_())
        def _tip():
            try:
                n = int(plant.ripe_pods())
            except Exception:
                n = int(getattr(plant, "pods_remaining", 0) or 0) if int(getattr(plant, "stage", 0) or 0) >= 7 else 0
            return f"Harvest one ripe pod ({n} ripe)"
        _attach_tooltip(b1, _tip)        # worked out when hovering, so always current
        _attach_tooltip(b2, "Harvest all ripe pods")

    def _traits_only_icon(self, path, faded=False):
        cache = self.__dict__.setdefault("_traits_only_icons", {})
        key = (path, faded)
        if key in cache:
            return cache[key]
        ph = None
        try:
            im = Image.open(path).convert("RGBA")
            im.thumbnail((_isc(self._TRAITS_ONLY_ICON), _isc(self._TRAITS_ONLY_ICON)), Image.LANCZOS)
            ph = ImageTk.PhotoImage(im)
        except Exception:
            ph = None
        cache[key] = ph
        return ph

    def _refresh_traits_only_if_open(self, force=False):
        tw = getattr(self, "_traits_only_win", None)
        if tw is None:
            return
        try:
            if not tw.winfo_exists():
                self._traits_only_win = None
                return
        except Exception:
            return
        idx = getattr(self, "selected_index", None)
        plant = self.tiles[idx].plant if (idx is not None and 0 <= idx < len(self.tiles)) else None
        if plant is not None and not getattr(plant, "alive", True):
            plant = None
        # a newly selected plant is inspected (one trait may be discovered,
        # like in the full Inspect window)
        if plant is not None and idx != getattr(self, "_traits_only_last_idx", object()):
            try:
                plant.reveal_trait()
                self._sel_traits_sig = None
            except Exception:
                pass
        self._traits_only_last_idx = idx
        self._note_inspected(plant)
        revealed = dict(getattr(plant, "revealed_traits", {}) or {}) if plant else {}
        _hc = self._harvest_counts(plant) if plant else {}
        counts = dict(_hc.get("seed_color") or {})
        counts.update(_hc.get("seed_shape") or {})
        try:
            ripe_n = int(plant.ripe_pods()) if plant else 0
        except Exception:
            ripe_n = 0
        sig = (getattr(plant, "id", None), tuple(sorted(revealed.items())),
               tuple(sorted(counts.items())), int(getattr(plant, "stage", 0) or 0) < 5 if plant else None,
               ripe_n)
        if not force and sig == getattr(self, "_traits_only_sig", None):
            return
        self._traits_only_sig = sig
        BG = "#f5f0e6"
        body = self._traits_only_body
        for w in body.winfo_children():
            w.destroy()
        if plant is None:
            # keep the window's size; the message sits in its middle
            self._traits_only_title.configure(text="")
            tk.Label(body, text="No plant selected", font=("Segoe UI", 14, "italic"),
                     bg=BG, fg="#999").place(relx=0.5, rely=0.5, anchor="center")
            return
        self._traits_only_title.configure(text=f"Plant {getattr(plant, 'id', '?')}   {getattr(plant, 'generation', '')}")

        def row(path, value, caption, unknown=False, path2=None):
            r = tk.Frame(body, bg=BG)
            r.pack(anchor="w", fill="x", pady=1)
            slot = tk.Frame(r, bg=BG, width=_isc(self._TRAITS_ONLY_ICON) + 4, height=_isc(self._TRAITS_ONLY_ICON) + 2)
            slot.pack_propagate(False)
            slot.pack(side="left")
            img = self._traits_only_icon(path) if (path and not unknown) else None
            if img:
                tk.Label(slot, image=img, bg=BG).place(relx=0.5, rely=0.5, anchor="center")
            else:
                tk.Label(slot, text="?", font=("Segoe UI", 30, "bold"), bg=BG,
                         fg="#888").place(relx=0.5, rely=0.5, anchor="center")
            txt = tk.Frame(r, bg=BG)
            txt.pack(side="left", padx=(8, 12))
            tk.Label(txt, text=caption, font=("Segoe UI", 12), bg=BG, fg="#999").pack(anchor="w")
            _q = self._pencil_icon(18) if value == self._RECORD_HINT else None
            vl = tk.Label(txt, text=(value + " " if _q else value),
                          font=("Segoe UI", 14, "bold" if not unknown else "normal"),
                          bg=BG, fg="#444" if not unknown else "#999",
                          image=_q or "", compound="right")
            vl.image = _q
            vl.pack(anchor="w")
            img2 = self._traits_only_icon(path2) if (path2 and not unknown) else None
            if img2:
                # a second picture (the planted seed's shape), after the text
                tk.Label(r, image=img2, bg=BG).pack(side="left")
            return r

        def _hide(k, v, short=True):
            # »The Magnificent Seven«: a form not yet named in the notebook
            # keeps its name hidden here, too
            if self._seven_state(plant, k) in ("record", "locked"):
                return "?" if short else self._RECORD_HINT
            return v

        own = (getattr(plant, "traits", {}) or {}).get("seed_color")
        own_shape = (getattr(plant, "traits", {}) or {}).get("seed_shape")
        row(trait_icon_path("seed_color", own) if own else None,
            ", ".join(str(_hide(k_, v)) for k_, v in (("seed_color", own), ("seed_shape", own_shape))
                      if v) or "?", "planted seed",
            unknown=not own,
            path2=trait_icon_path("seed_shape", own_shape) if own_shape else None)
        tk.Frame(body, height=1, bg="#c8c0ac").pack(fill="x", pady=3)
        for k in self._INSPECTOR_TRAIT_ORDER:
            name = k.replace("_", " ")
            if k == "pod_color":
                continue                      # shown together with the pod shape
            if k == "pod_shape":
                shp, colr = revealed.get("pod_shape"), revealed.get("pod_color")
                path = None
                try:
                    if shp and colr:
                        path = pod_shape_icon_path(shp, colr)
                    elif shp:
                        path = trait_icon_path("pod_shape", shp)
                    elif colr:
                        path = trait_icon_path("pod_color", colr)
                except Exception:
                    path = None
                known = bool(shp or colr)
                r = row(path, f"{_hide('pod_shape', shp, False) if shp else '?'}",
                        "pod" if known else "pod — not discovered yet",
                        unknown=not known)
                self._traits_only_harvest_buttons(r, plant, BG)
                continue
            if k in revealed:
                v = revealed[k]
                path = None
                try:
                    if k in ("flower_position", "flower_color"):
                        path = self._flower_trait_icon_path(plant, k, v, revealed)
                    elif k == "pod_shape" and revealed.get("pod_color"):
                        path = pod_shape_icon_path(v, revealed.get("pod_color"))
                    elif k == "pod_color":
                        shp = revealed.get("pod_shape") or (getattr(plant, "traits", {}) or {}).get("pod_shape")
                        path = pod_shape_icon_path(shp, v) if shp else None
                    path = path or trait_icon_path(k, v)
                except Exception:
                    path = None
                row(path, str(_hide(k, v, False)), name)
            else:
                row(None, name, "not discovered yet", unknown=True)
        tk.Frame(body, height=1, bg="#c8c0ac").pack(fill="x", pady=3)
        for key, val in (("seed_color", "yellow"), ("seed_color", "green"),
                         ("seed_shape", "round"), ("seed_shape", "wrinkled")):
            row(trait_icon_path(key, val), f"n = {counts.get(val, 0)}",
                f"harvested {val} seeds")
        try:
            tw.update_idletasks()
            tw.geometry(f"{tw.winfo_reqwidth()}x{tw.winfo_reqheight()}")
        except Exception:
            pass

    def _build_harvest_section(self, parent, plant, BG, run_action):
        """Pods: count, Harvest All, one icon per pod (click = harvest that
        pod). Its content is redrawn in place whenever the pods change."""
        box = tk.Frame(parent, bg=BG, padx=16, pady=2)
        box.pack(fill="x")
        last = {"key": None}

        def _harvest_one(lbl=None):
            # the tutorial's first harvest: only the pod Cyril marked
            _want = getattr(self, "_tut_one_pod_k", None) if getattr(self, "_tutorial_active", False) else None
            if _want is not None and getattr(lbl, "_flower_k", None) != _want:
                self._toast("Cyril: Not that one, Gregor: the marked pod first.", level="warn")
                return
            last["clicked"] = lbl           # this exact pod icon goes away
            self._suppress_inspector_refresh = True
            try:
                pod_record = self._on_harvest_selected(getattr(lbl, "_flower_k", None))
            except Exception:
                pod_record = None
            finally:
                self._suppress_inspector_refresh = False
            # (its peas are counted inside _on_harvest_selected)
            self._sel_traits_sig = None
            self._refresh_inspector_if_open()

        def _upd():
            try:
                if not box.winfo_exists():
                    return
            except Exception:
                return
            stage = int(getattr(plant, "stage", 0) or 0)
            fls = self._plant_flowers(plant)
            harvested = sum(1 for f in fls if f.get("harvested"))
            # one entry per pod still on the plant: ripe (harvestable) or not
            # (pods form one after another, from late flowering on)
            _sts = self._flower_states(plant) if stage >= 5 else []
            pod_ks = [k for k, f in enumerate(fls)
                      if k < len(_sts) and _sts[k] in ("pod", "ripe")
                      and plant.flower_sets_pod(f) and not f.get("harvested")]
            pod_list = [plant.pod_is_ripe(fls[k]) for k in pod_ks]
            ripe = sum(1 for r in pod_list if r)
            # (a little secret of 20 July: see birthday.py)
            try:
                import birthday as _bd
                _ripe_x = [k for r, k in zip(pod_list, pod_ks) if r and fls[k].get("pollen")]
                bday_k = _bd.birthday_pod(self, fls, _ripe_x)
            except Exception:
                _bd, bday_k = None, None
            wv_ks = tuple(k for k in pod_ks if fls[k].get("weevil"))
            key = (stage >= 6, tuple(pod_list), tuple(pod_ks), harvested,
                   bool(getattr(plant, "fully_harvested", False)), bday_k, wv_ks)
            if key == last["key"]:
                return
            # A pod (or a few) harvested and nothing else changed: take that
            # many ripe pods away from random places in the row, in place.
            growing_now = len(pod_list) - ripe
            labs = last.get("labels") or []
            old_ripe = sum(1 for _l, r in labs if r)
            if (labs and last.get("growing") == growing_now and 0 < ripe < old_ripe
                    and last.get("stage6") == (stage >= 6)):
                try:
                    ripe_labs = [x for x in labs if x[1]]
                    gone = []
                    clicked = last.pop("clicked", None)
                    for x in ripe_labs:
                        if clicked is not None and x[0] is clicked:
                            gone.append(x)              # the pod that was clicked
                    rest = [x for x in ripe_labs if x not in gone]
                    need = (old_ripe - ripe) - len(gone)
                    if need > 0:
                        # harvested elsewhere (S key, Harvest All): exactly
                        # those pods whose flower is gone now
                        exact = [x for x in rest if getattr(x[0], "_flower_k", None) not in pod_ks]
                        gone += exact[:need]
                        need -= len(exact[:need])
                    if need > 0:
                        rest = [x for x in ripe_labs if x not in gone]
                        gone += random.sample(rest, need)
                    for x in gone:
                        # leave an empty slot exactly where the pod was, so
                        # the others don't slide left (with identical icons
                        # that would look like the rightmost one vanished)
                        cell = x[0].master
                        cw, ch = cell.winfo_width(), cell.winfo_height()
                        for _w in list(cell.winfo_children()):
                            _w.destroy()           # the pod and its »P« badge
                        if cw > 1 and ch > 1:
                            cell.configure(width=cw, height=ch)
                            cell.pack_propagate(False)
                        labs.remove(x)
                    txt = f"{ripe} ripe" + (f",  {growing_now} growing" if growing_now else "")
                    last["count_lbl"].configure(text=txt)
                    last["key"] = key
                    return
                except Exception:
                    pass
            last["key"] = key
            last["labels"] = []
            self._inspector_cross_pod_lbls = []     # (the tutorial glows them)
            self._inspector_pod_labels = last["labels"]   # the tutorial lets them glow
            last["growing"] = growing_now
            last["stage6"] = stage >= 6
            for w in box.winfo_children():
                w.destroy()
            self._inspector_harvest_btn = None
            head = tk.Frame(box, bg=BG)
            head.pack(anchor="w")
            tk.Label(head, text="Pods", font=("Segoe UI", 14, "bold"), bg=BG).pack(side="left", padx=(0, 10))
            if stage < 6 and not pod_list:
                tk.Label(head, text="No pods yet — they form after flowering.",
                         font=("Segoe UI", 12, "italic"), bg=BG, fg="#888").pack(side="left")
                return
            if not pod_list:
                n_e = int(getattr(plant, "n_emasculated", 0) or 0)
                txt = ("Fully harvested — no pods remain" if harvested
                       else ("No pods (emasculated flowers not pollinated)" if n_e else "No pods"))
                tk.Label(head, text=txt, font=("Segoe UI", 12), bg=BG, fg="#777").pack(side="left")
                return
            growing = len(pod_list) - ripe
            txt = f"{ripe} ripe" + (f",  {growing} growing" if growing else "")
            last["count_lbl"] = tk.Label(head, text=txt, font=("Segoe UI", 13), bg=BG, fg="#555")
            last["count_lbl"].pack(side="left")
            if ripe > 0:
                hb = self._make_flat_button(head, "Harvest All",
                                            lambda: run_action(self._on_harvest_all_selected),
                                            font=("Segoe UI", 13, "bold"))
                hb.pack(side="left", padx=(12, 0))
                self._inspector_harvest_btn = hb    # the tutorial points at it
            icon_path = None
            tr = getattr(plant, "traits", {}) or {}
            if tr.get("pod_shape") and tr.get("pod_color"):
                try:
                    icon_path = pod_shape_icon_path(tr["pod_shape"], tr["pod_color"])
                except Exception:
                    icon_path = None
            prow = tk.Frame(box, bg=BG)
            prow.pack(anchor="w", pady=(4, 0))
            # pod info on hover (which flower, emasculated / crossed with whom)
            info = tk.Label(box, text="", font=("Segoe UI", 11), bg=BG, fg="#5a4a20",
                            justify="left", anchor="w")
            hint_txt = ("Click a ripe pod to harvest it and reveal its seed colors." if ripe
                        else "Seeds aren't mature yet.")

            def _pod_hover(k, on):
                try:
                    if on and k is not None:
                        info.configure(text=self._flower_info_text(
                            plant, [k], self._flower_states(plant)))
                    else:
                        info.configure(text="")
                except Exception:
                    pass

            for can, k in sorted(zip(pod_list, pod_ks), key=lambda t: (not t[0], t[1])):  # ripe first
                img = None
                if icon_path:
                    try:
                        img = (safe_image(icon_path) if can else
                               self._greyscale_icon_from_path(icon_path, fade_to_bg=BG, opacity=0.4))
                        if can and k == bday_k and _bd is not None:
                            img = _bd.pod_photo(icon_path, master=box) or img
                    except Exception:
                        img = None
                pcell = tk.Frame(prow, bg=BG)          # keeps its place when the pod is gone
                pcell.pack(side="left", padx=4)
                lbl = tk.Label(pcell, image=img or "", text="" if img else "Pod", bg=BG,
                               font=("Segoe UI", 14), fg="#555" if can else "#999",
                               cursor="hand2" if can else "arrow")
                lbl.image = img
                lbl.pack()
                lbl._flower_k = k
                # pollinated by hand (a cross): the same »P« badge as on
                # the garden plots
                try:
                    if any(not d.get("weevil") for d in (fls[k].get("pollen") or [])):
                        self.__dict__.setdefault("_inspector_cross_pod_lbls", []).append(lbl)
                        tk.Label(pcell, text="P", font=("Segoe UI", 11, "bold"),
                                 bg="#FFD54F", fg="#000000", bd=1, relief="solid",
                                 padx=2, pady=0).place(relx=1.0, rely=0.0, anchor="ne")
                except Exception:
                    pass
                lbl.bind("<Enter>", lambda e, k=k: _pod_hover(k, True), add="+")
                lbl.bind("<Leave>", lambda e, k=k: _pod_hover(k, False), add="+")
                last["labels"].append((lbl, can))
                if k in wv_ks:
                    # spoiled by a pea weevil: the beetle, bottom left; a
                    # click asks to pick it off (or, if ripe, harvest anyway)
                    try:
                        _b = self._weevil_badge(16)
                        if _b is not None:
                            _bp = ImageTk.PhotoImage(_b)
                            _bl = tk.Label(pcell, image=_bp, bg=BG, bd=0)
                            _bl.image = _bp
                            _bl.place(relx=0.0, rely=1.0, anchor="sw")
                            _bl.bind("<Enter>", lambda e, k=k: _pod_hover(k, True), add="+")
                            _bl.bind("<Leave>", lambda e, k=k: _pod_hover(k, False), add="+")
                    except Exception:
                        pass
                    lbl.configure(cursor="hand2")
                    self._bind_click(lbl, lambda l=lbl, k=k, c=can: _weevil_pod(l, k, c))
                elif can:
                    self._bind_click(lbl, lambda l=lbl: _harvest_one(l))
            tk.Label(box, text=hint_txt,
                     font=("Segoe UI", 12, "italic"), fg="#888", bg=BG).pack(anchor="w", pady=(2, 0))
            info.pack(anchor="w")

        def _weevil_pod(lbl, k, ripe):
            """A pod from a flower a weevil spoiled: pick it off, or (ripe)
            harvest it anyway."""
            wv = (self._plant_flowers(plant)[k].get("weevil") or {})
            body = (f"A pea weevil laid its eggs in this flower. It may have brought pollen "
                    f"from plant {wv.get('donor_id', '?')}, so the seeds of this pod may be a "
                    "cross you did not make.\n\nRemove the pod?")
            # (the game's own question window, as »Winter has come«)
            ans = self._ask_styled(f"Weevil eggs in pod {k + 1}", body, "Remove the pod",
                                   no_text="Keep it", parent=lbl.winfo_toplevel(),
                                   alt_text=("Harvest anyway" if ripe else None))
            if ans is True:
                if self._remove_weevil_pod(plant, k):
                    self._toast(f"Pod {k + 1} picked off: no weevil cross in your seeds.")
                    last["key"] = None
                    _upd_and_fit()
            elif ans == "alt" and ripe:
                _harvest_one(lbl)

        def _upd_and_fit():
            before = last["key"]
            _upd()
            if last["key"] != before:
                fit = getattr(self, "_insp_fit", None)
                if fit:
                    fit()

        _upd()
        self._insp_live.append(_upd_and_fit)

    def _inspect_portrait_photo(self, plant):
        """Twice the tile size for the Inspect window: the drawn plant is
        rendered again at 128 px (real extra detail); classic pictures are
        enlarged 2x."""
        try:
            self._ensure_tile_icon(plant)
        except Exception:
            pass
        small = getattr(plant, "img_obj", None)
        try:
            import tile as _tm
            small = _tm.day_photo(small)          # (in daylight here)
        except Exception:
            pass
        args = getattr(plant, "_grown_args", None)
        key = getattr(plant, "_icon_key", None)
        if (args and isinstance(key, tuple) and key and key[0] == "grown"):
            try:
                return ImageTk.PhotoImage(self._grown_pil_render(plant, args, _isc(128)))
            except Exception:
                logging.debug("Big plant portrait failed", exc_info=True)
        if small is None:
            return None
        try:
            return small.zoom(2, 2)
        except Exception:
            try:
                big = ImageTk.getimage(small).resize(
                    (small.width() * 2, small.height() * 2), Image.NEAREST)
                return ImageTk.PhotoImage(big)
            except Exception:
                return small

    def _build_flower_panel(self, win, plant, BG, run_close_first, run_action=None):
        """The flowers in the Inspect window as a row of bud / flower icons.
        Click one to select it; the forceps emasculate it and the pollinate
        icon pollinates it. Its history shows below the row. Everything
        here is updated in place (self._flower_panel_live) as buds appear
        and open — the window is not rebuilt for that."""
        pid = getattr(plant, "id", None)
        color = str((getattr(plant, "traits", {}) or {}).get("flower_color", "purple")).lower()
        if color not in ("purple", "white"):
            color = "purple"
        selmap = self.__dict__.setdefault("_flower_sel", {})
        sel = selmap.setdefault(pid, set())
        SEL_BG, CELL_BG = "#f2d48a", BG

        def _blend(c1, c2, a):
            try:
                r1, g1, b1 = (int(c1[i:i + 2], 16) for i in (1, 3, 5))
                r2, g2, b2 = (int(c2[i:i + 2], 16) for i in (1, 3, 5))
                return "#%02x%02x%02x" % (round(r1 * a + r2 * (1 - a)),
                                          round(g1 * a + g2 * (1 - a)),
                                          round(b1 * a + b2 * (1 - a)))
            except Exception:
                return "#f6e2b0"
        # hovered bud / flower: the selection colour, a little fainter
        HOVER_BG = _blend(SEL_BG, str(BG), 0.7)

        box = tk.Frame(win, bg=BG, padx=16)
        box.pack(fill="x")
        inner = tk.Frame(box, bg=BG, pady=2)
        row = tk.Frame(inner, bg=BG)
        row.pack(anchor="w")
        tk.Label(row, text="Flowers/buds", font=("Segoe UI", 14, "bold"), bg=BG).pack(side="left", padx=(0, 10))
        icons = tk.Frame(row, bg=BG)
        icons.pack(side="left")
        self._inspector_flower_icons = icons        # (the tutorial puts a box round them)
        tools = tk.Frame(row, bg=BG)
        tools.pack(side="left")
        pollen_box = tk.Frame(row, bg=BG)
        pollen_box.pack(side="left")
        # Emasculate | Collect Pollen | Pollinate (the order of the work)
        tools_p = tk.Frame(row, bg=BG)
        tools_p.pack(side="left")
        pollen_note = tk.Frame(row, bg=BG)       # "no flower has ripe anthers today"
        pollen_note.pack(side="left")
        info = tk.Label(inner, text="", font=("Segoe UI", 11), bg=BG, fg="#5a4a20",
                        justify="left", anchor="w")
        info.pack(anchor="w", pady=(2, 0))
        if getattr(self, "_tutorial_active", False):
            # (room below the buttons for the tutorial's arrow pointing up
            # at »Pollinate« / »Emasculate«)
            tk.Frame(inner, bg=BG, height=40).pack(fill="x")

        st_ = {"cells": [], "looks": [], "pollen_key": None, "shown": False,
               "states": [], "fl": [], "can_poll": False, "hover": None}

        def can_emasc(k):
            stage = int(getattr(plant, "stage", 0) or 0)
            return (stage in (4, 5, 6) and st_["states"][k] in ("bud", "open")
                    and not st_["fl"][k].get("emasc"))

        def can_pol(k):
            return st_["can_poll"] and st_["states"][k] == "open"

        def _hover(k, leaving=None):
            if k is None and st_.get("hover") != leaving:
                return              # already over another one
            if st_.get("hover") != k:
                st_["hover"] = k
                update()

        def toggle(k):
            # add it to the selection, or take it out again
            if k in sel:
                sel.discard(k)
            else:
                sel.add(k)
            update()

        # the inspection window itself (the panel sits in one of its sections)
        top = win.winfo_toplevel()

        def _multi_mod(e):
            # Shift, Control (or ⌘ on the Mac) held
            st = int(getattr(e, "state", 0) or 0)
            return bool(st & 0x0001 or st & 0x0004 or st & 0x0008 or st & 0x0010)

        def _flower_of(w):
            while w is not None:
                if hasattr(w, "_flower_k"):
                    return w._flower_k
                w = getattr(w, "master", None)
            return None

        def _press(e):
            # anywhere in the inspection window (not in a text box or on a
            # scroll bar): a click on a bud / flower, or the start of a drag
            if isinstance(e.widget, (tk.Entry, tk.Text, tk.Scrollbar, tk.Scale, tk.Spinbox)):
                st_.pop("drag", None)
                return
            try:
                if not box.winfo_exists():
                    return
            except Exception:
                return
            st_["drag"] = {"start": _flower_of(e.widget), "moved": False,
                           "add": _multi_mod(e), "base": set(sel),
                           "x0": e.x_root, "y0": e.y_root}

        # the blue drag rectangle, like the one over the garden's plots:
        # four thin bars (a Tk frame can't be see-through)
        def _show_band(x1, y1, x2, y2):
            edges = st_.get("band")
            if not edges or not all(b.winfo_exists() for b in edges):
                edges = st_["band"] = [tk.Frame(top, bg="#4FC3F7") for _ in range(4)]
            try:
                wx, wy = top.winfo_rootx(), top.winfo_rooty()
            except Exception:
                return
            l, t = min(x1, x2) - wx, min(y1, y2) - wy
            w, h = max(1, abs(x2 - x1)), max(1, abs(y2 - y1))
            th = 3
            for b, (bx, by, bw, bh) in zip(edges, ((l, t, w, th), (l, t + h - th, w, th),
                                                   (l, t, th, h), (l + w - th, t, th, h))):
                try:
                    b.place(x=bx, y=by, width=max(1, bw), height=max(1, bh))
                    b.lift()
                except Exception:
                    pass

        def _hide_band():
            for b in st_.get("band") or []:
                try:
                    b.place_forget()
                except Exception:
                    pass

        def _drag(e):
            d = st_.get("drag")
            if not d:
                return
            x0, y0, x1, y1 = d["x0"], d["y0"], e.x_root, e.y_root
            if not d["moved"] and abs(x1 - x0) < 5 and abs(y1 - y0) < 5:
                return                      # still a click, not a drag
            d["moved"] = True
            _show_band(x0, y0, x1, y1)
            # every bud / flower the rectangle touches
            lx, rx, ty, by = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            span = set()
            for k, (cell, _ic) in (st_.get("cells") or {}).items():
                try:
                    cx, cy = cell.winfo_rootx(), cell.winfo_rooty()
                    cw, ch = cell.winfo_width(), cell.winfo_height()
                except Exception:
                    continue
                if cx <= rx and cx + cw >= lx and cy <= by and cy + ch >= ty:
                    span.add(k)
            new = (d["base"] | span) if d["add"] else span
            if new != sel:
                sel.clear()
                sel.update(new)
                update()

        def _release(e):
            d = st_.pop("drag", None)
            _hide_band()
            if not d or d["moved"]:
                return
            k = d["start"]
            if k is None:
                return                       # a click beside the flowers
            if d and d["add"]:
                toggle(k)                    # Shift + click: add / remove
            elif sel == {k}:
                sel.clear()                  # click the only selected one: off
                update()
            else:
                sel.clear()                  # click: just this one
                sel.add(k)
                update()


        # bound once per window; each new flower panel (another plant, or
        # the window rebuilt) takes over the handlers
        top._flower_drag = {"press": _press, "drag": _drag, "release": _release}
        if not getattr(top, "_flower_drag_bound", False):
            top._flower_drag_bound = True
            for _seq, _name in (("<Button-1>", "press"), ("<B1-Motion>", "drag"),
                                ("<ButtonRelease-1>", "release")):
                top.bind(_seq, lambda e, n=_name: (getattr(top, "_flower_drag", None) or {})
                         .get(n, lambda _e: None)(e), add="+")

        def _ask(title, text, yes_text="Yes", yes_icon=None):
            # the game's own question window (like Save / Load), Yes / Cancel;
            # Enter = Yes, Escape = Cancel
            try:
                return bool(self._ask_confirm(title, text, yes_text=yes_text, parent=win,
                                              yes_icon=yes_icon))
            except Exception:
                return True

        def _several(kind, targets):
            """Several flowers for one action: Realistic goes one after the
            other (each its own window), the other difficulties do them
            simultaneously (one window counts for all). Returns "seq",
            "all" or None (cancelled)."""
            n = len(targets)
            emasc = kind == "emasc"
            act = "Emasculate" if emasc else "Pollinate"
            what = "buds / flowers" if emasc else "flowers"
            if not self._breed_dialogs_on():
                return "all"
            heading = f"{act} {n} {what}?"
            seq = str(getattr(self, "_season_mode", "off")) == "enforce"
            if seq:
                body = (f"Each one gets its own {'forceps' if emasc else 'brush'} window, "
                        "one after the other.")
            elif emasc:
                body = "One forceps window counts for all of them."
            else:
                body = "One brush stroke counts for all of them."
            try:
                ok = self._ask_styled(heading, body, f"{act} all {n}", parent=win)
            except Exception:
                ok = True
            if not ok:
                return None
            return "seq" if seq else "all"

        def run(kind):
            ks = sorted(sel)
            if not ks:
                self._toast("Select a flower first (click its icon).", level="info")
                return
            states = st_["states"]
            if kind == "emasc":
                # buds and open flowers alike
                targets = [k for k in ks if can_emasc(k)] or ks[:1]
            elif kind == "pollen":
                ready = [k for k in ks if self._flower_anthers_ready(plant, k, states)]
                targets = (ready or ks)[:1]          # one flower's anthers per brush
            else:
                targets = [k for k in ks if can_pol(k)] or ks[:1]
            # Check everything BEFORE the window closes for the dialog, so
            # a refusal leaves the Inspect window open.
            if not self._flower_action_ok(plant, targets[0], kind, states):
                return
            self._flower_queue = None
            if kind == "emasc":
                if len(targets) > 1:
                    how = _several("emasc", targets)
                    if how is None:
                        return
                    rest = list(targets[1:])
                    if how == "all":
                        sel.clear()
                        if not self._breed_dialogs_on():
                            self._emasculate_many(plant, targets)
                            update()
                            return
                        run_close_first(lambda: self._on_emasculate_selected(
                            targets[0] + 1, also=rest))
                        return
                    self._flower_queue = {"kind": "emasc", "pid": pid, "ks": rest}
                run_close_first(lambda: self._on_emasculate_selected(targets[0] + 1))
            elif kind == "pollen":
                run_close_first(lambda: self._on_collect_pollen(targets[0] + 1))
            else:
                if len(targets) > 1:
                    how = _several("poll", targets)
                    if how is None:
                        return
                    rest = list(targets[1:])
                    if how == "all":
                        sel.clear()
                        run_close_first(lambda: self._on_pollinate(targets[0] + 1, also=rest))
                        return
                    self._flower_queue = {"kind": "poll", "pid": pid, "ks": rest}
                run_close_first(lambda: self._on_pollinate(targets[0] + 1))

        def remove_selected():
            ks = [k for k in sorted(sel) if k < len(st_["states"])
                  and st_["states"][k] in ("bud", "open")]
            if not ks:
                self._toast("Select the buds or flowers to remove first.", level="info")
                return
            nb = sum(1 for k in ks if st_["states"][k] == "bud")
            no = len(ks) - nb
            parts = ([f"{nb} bud{'s' if nb != 1 else ''}"] if nb else []) + \
                    ([f"{no} flower{'s' if no != 1 else ''}"] if no else [])
            if not _ask("Remove", f"Remove {' and '.join(parts)}?", yes_text="Remove",
                        yes_icon="remove.png"):
                return
            n = self._remove_flowers(plant, ks)
            sel.clear()
            if n:
                self._toast(f"Removed {' and '.join(parts)}.")
            update()

        def action_btn(names, fallback, tip, cmd, padl, parent=None, label=None):
            img = self._action_icon(names)
            # label: text shown next to the picture (e.g. "Pollinate")
            b = tk.Label(parent or tools, image=img,
                         text=(f" {label}" if (img and label) else ("" if img else fallback)),
                         compound=("left" if (img and label) else "center"),
                         font=("Segoe UI", 12, "bold"), bg="#e8e0cf", padx=6, pady=3,
                         relief="flat", cursor="hand2")
            b.image = img
            b.pack(side="left", padx=(padl, 0))
            self._bind_click(b, cmd)
            try:
                _attach_tooltip(b, tip)
            except Exception:
                pass
            return b

        btn_e = action_btn(("pollen.png",), "Emasculate",          # forceps
                           "Emasculate: Remove anthers", lambda: run("emasc"), 12)
        btn_p = action_btn(("pollinate.png",), "Pollinate",
                           "Pollinate flower (morning / noon)",
                           lambda: run("poll"), 4, parent=tools_p, label="Pollinate")
        # bin: pick off the selected buds / flowers (after the crossing tools)
        btn_r = action_btn(("remove.png", "bin.png", "trash.png"), "Remove",
                           "Remove the selected buds / flowers", remove_selected, 14,
                           parent=tools_p)
        self._inspector_remove_flower_btn = btn_r
        # the tutorial points at these (forceps, Pollinate, the flower cells,
        # "Collect Pollen")
        self._inspector_emasc_btn = btn_e
        self._inspector_pollinate_btn = btn_p
        self._inspector_flower_panel_st = (pid, st_)

        def update():
            try:
                if not box.winfo_exists():
                    return
            except Exception:
                return
            states = self._flower_states(plant)
            fl = plant.ensure_flowers() if states else []
            st_["states"], st_["fl"] = states, fl
            # an open Inspect window counts as inspecting: today's anther
            # check is done by itself (also when a new day starts meanwhile)
            if "open" in states:
                try:
                    self._ensure_anther_check_today(plant)
                except Exception:
                    pass
            st_["can_poll"] = self._can_pollinate_now(plant)
            fit = getattr(self, "_insp_fit", None)
            if not states:
                if st_["shown"]:
                    inner.pack_forget()
                    st_["shown"] = False
                    try:
                        box.configure(height=1)
                    except Exception:
                        pass
                    if fit:
                        fit()
                return
            grew = False
            if not st_["shown"]:
                inner.pack(fill="x")
                st_["shown"] = True
                grew = True
            for k in list(sel):
                if k >= len(fl):
                    sel.discard(k)
            # Only buds and open flowers are listed — flowers that have
            # turned into pods (or dropped / been harvested) leave the row.
            vis = [k for k, st in enumerate(states) if st in ("bud", "open")]
            for k in list(sel):
                if k not in vis:
                    sel.discard(k)
            if vis != st_.get("vis"):
                for w in icons.winfo_children():
                    w.destroy()
                st_["cells"], st_["looks"], st_["vis"] = {}, {}, list(vis)
                for k in vis:
                    cell = tk.Frame(icons, bg=CELL_BG, padx=1, pady=1, cursor="hand2")
                    cell.pack(side="left", padx=1)
                    ic = tk.Label(cell, bg=CELL_BG, cursor="hand2")
                    ic.pack()
                    for w in (cell, ic):
                        w._flower_k = k
                        # like the garden's plots: click = this one, Shift
                        # (Ctrl / ⌘) + click = add or remove it, drag across
                        # several = all of them
                        # (press, drag and release: see _press / _drag /
                        # _release, bound on the whole window)
                        for _seq in ("<Shift-Button-3>", "<Shift-Button-2>"):
                            w.bind(_seq, lambda e, k=k: toggle(k))
                        w.bind("<Enter>", lambda e, k=k: _hover(k))
                        w.bind("<Leave>", lambda e, k=k: _hover(None, k))
                    st_["cells"][k] = (cell, ic)
                    st_["looks"][k] = None
                if not vis:
                    tk.Label(icons, text="no buds or open flowers at the moment",
                             font=("Segoe UI", 11, "italic"), bg=BG, fg="#888").pack(side="left")
                grew = True
            for k in vis:
                f, st = fl[k], states[k]
                look = ({"open": "open", "bud": "bud"}.get(st, "open"),
                        bool(f.get("emasc")),
                        any(not d.get("weevil") for d in (f.get("pollen") or [])),
                        bool(f.get("weevil")))
                cell, ic = st_["cells"][k]
                if st_["looks"][k] != look:
                    img = self._flower_row_icon(color, *look)
                    ic.configure(image=img or "", text="" if img else "\u2022")
                    ic.image = img
                    st_["looks"][k] = look
                bgc = (SEL_BG if k in sel else
                       HOVER_BG if k == st_.get("hover") else CELL_BG)
                if str(cell.cget("bg")) != bgc:
                    cell.configure(bg=bgc)
                    ic.configure(bg=bgc)
            if grew and fit:
                self.root.after_idle(fit)
            ks = sorted(sel)
            # details of the bud / flower under the mouse (not of the selection)
            hv = st_.get("hover")
            if hv is not None and hv not in vis:
                hv = st_["hover"] = None
            _today_ = self._today()
            _note = ("No flower has ripe anthers today."
                     if ("open" in states
                         and getattr(plant, "last_anther_check_day", None) == _today_
                         and not bool(getattr(plant, "anthers_available_today", False)))
                     else "")
            if hv is not None:
                txt = self._flower_info_text(plant, [hv], states)
                if _note:
                    txt += "   \u00b7   " + _note
            else:
                txt = (_note if _note else "" if ks else
                       "Click a bud or flower to select it; Shift + click, or drag across them, "
                       "to select several.")
            if info.cget("text") != txt:
                info.configure(text=txt)
            en_e = any(can_emasc(k) for k in ks)
            en_p = any(can_pol(k) for k in ks)
            en_r = any(k < len(states) and states[k] in ("bud", "open") for k in ks)
            for btn, en in ((btn_e, en_e), (btn_r, en_r)):
                # always clickable (a click explains why not), only dimmed
                btn.configure(bg="#e8e0cf" if en else "#ece8de",
                              fg="#3b2a1a" if en else "#a09a8c")
            # Pollinate: green like »Collect« when the selected flowers can
            # be pollinated now
            btn_p.configure(bg="#7A9A3C" if en_p else "#ece8de",
                            fg="white" if en_p else "#a09a8c")
            # pollen of this plant (anthers checked once a day from flowering on)
            today = self._today()
            if "open" in states:
                checked = getattr(plant, "last_anther_check_day", None) == today
                pk = ("collect" if (checked and bool(getattr(plant, "anthers_available_today", False)))
                      else ("none" if checked else "unchecked"))
            else:
                pk = None
            ok_pollen = any(self._flower_anthers_ready(plant, k, st_["states"]) for k in ks)
            if pk != st_["pollen_key"]:
                st_["pollen_key"] = pk
                for w in (pollen_box.winfo_children() + pollen_note.winfo_children()):
                    w.destroy()
                st_["pollen_btn"] = None
                if pk:
                    # the same small brush icon as the »Collect pollen«
                    # button in the main window's left column (pollinate.png)
                    _bimg = self.__dict__.get("_collect_brush_img")
                    if _bimg is None:
                        try:
                            _bimg = self._action_icon(("pollinate.png",)) or ""
                        except Exception:
                            _bimg = ""
                        self._collect_brush_img = _bimg
                    pbn = tk.Label(pollen_box, text=" Collect", image=_bimg or "",
                                   compound="left", font=("Segoe UI", 12, "bold"),
                                   bg="#7A9A3C", fg="white", padx=8, pady=3, cursor="hand2")
                    pbn.pack(side="left", padx=(4, 0))
                    self._bind_click(pbn, lambda: run("pollen"))
                    try:
                        _attach_tooltip(pbn, "Collect pollen with a camel-hair brush from the "
                                             "selected open flower")
                    except Exception:
                        pass
                    st_["pollen_btn"] = pbn
                    # (no ripe anthers today: said in the info line below)
            if st_.get("pollen_btn") is not None:
                st_["pollen_btn"].configure(bg="#7A9A3C" if (ok_pollen and pk == "collect") else "#c9cfbd")

        self._flower_panel_live = (pid, update)
        update()

    def _restore_inspector_after_dialog(self):
        """Shows the inspector again after a dialog — the same window,
        refreshed in place (only rebuilt if it was really closed)."""
        w = getattr(self, "_inspector_win", None)
        try:
            if w is not None and w.winfo_exists():
                # update it while still hidden, so it reappears already
                # showing the change (no visible re-layout afterwards)
                self._refresh_inspector_if_open()
                w.update_idletasks()
                geom = getattr(self, "_inspector_geom", None)
                if geom:
                    try:
                        w.geometry(geom)
                    except Exception:
                        pass
                    fit = getattr(self, "_insp_fit", None)
                    if fit:
                        fit()                 # height may have changed (e.g. a tag line)
                w.deiconify()
                w.lift()
                return
        except Exception:
            pass
        self._on_inspect_unified()

    def _inspector_dialog_watch(self):
        """Safety net: if the inspector is still hidden but no dialog is
        open any more (e.g. the pollen chooser was simply closed), bring
        it back."""
        if not getattr(self, "_reopen_inspector_after_dialog", False):
            return
        w = getattr(self, "_inspector_win", None)
        try:
            if w is None or not w.winfo_exists() or w.winfo_viewable():
                return
        except Exception:
            return
        busy = False
        try:
            for c in self.root.winfo_children():
                if (isinstance(c, tk.Toplevel) and c is not w
                        and c is not getattr(self, "_traits_only_win", None)
                        and c.winfo_viewable() and not c.overrideredirect()):
                    busy = True
                    break
        except Exception:
            busy = False
        if busy:
            self.root.after(800, self._inspector_dialog_watch)
            return
        self._reopen_inspector_after_dialog = False
        self._restore_inspector_after_dialog()
