"""
gene_workshop.py — the Gene Workshop window of the Curiosity Garden.

The selected plant (budding or later), the mutation points, the price and
the chance, the part of the plant to aim at, and the seven pea chromosomes
with Mendel's genes as landmarks and every gene made so far. The genetics
are in curiosity.py.
"""
import sys
import tkinter as tk

try:
    from PIL import Image, ImageTk
except Exception:          # pragma: no cover
    Image = ImageTk = None

import curiosity as cu

BG = "#f5eee0"
CARD = "#fbf7ee"
EDGE = "#d9cdb4"
INK = "#3b2a1a"
MUTED = "#7a6a55"
PURPLE = "#5a3478"
PURPLE_BG = "#F4ECFA"
GREEN = "#4f7d3a"
RUST = "#a0522d"
CHROM_FILL = ["#F6C8C2", "#F8DDB0", "#F3EAA8", "#CDE8B5", "#BFE3E0", "#C9D4F2", "#E2CDEE"]
CHROM_EDGE = ["#C98F86", "#C9A46E", "#BFAE5C", "#8FB878", "#7FB2AE", "#8E9CC8", "#A98BBF"]


def _tip(widget, text):
    try:
        sys.modules["__main__"]._attach_tooltip(widget, text)
    except Exception:
        try:
            for mod in sys.modules.values():
                f = getattr(mod, "_attach_tooltip", None)
                if f:
                    f(widget, text)
                    return
        except Exception:
            pass


def _click(w, fn):
    w.bind("<Button-1>", lambda e: fn())
    try:
        w.configure(cursor="hand2")
    except Exception:
        pass


class _CellTip:
    """One tooltip for a group of widgets (a catalogue entry: its picture,
    its name, its status): moving from one to the other keeps the one
    tooltip, it isn't shown twice."""

    def __init__(self, widgets, text, delay=350):
        self.ws, self.text, self.delay = list(widgets), text, delay
        self.top = self._job = self._hide_job = None
        for w in self.ws:
            w.bind("<Enter>", self._enter, add="+")
            w.bind("<Leave>", self._leave, add="+")
        self.ws[0].bind("<Destroy>", lambda e: self._hide(), add="+")

    def _enter(self, e=None):
        w = self.ws[0]
        if self._hide_job is not None:
            w.after_cancel(self._hide_job)
            self._hide_job = None
        if self.top is None and self._job is None:
            self._job = w.after(self.delay, self._show)

    def _leave(self, e=None):
        w = self.ws[0]
        if self._hide_job is None:
            self._hide_job = w.after(60, self._hide)

    def _show(self):
        self._job = None
        w = self.ws[0]
        try:
            if not w.winfo_exists():
                return
            x, y = w.winfo_pointerxy()
            t = tk.Toplevel(w)
            t.wm_overrideredirect(True)
            try:
                t.attributes("-topmost", True)
            except Exception:
                pass
            tk.Label(t, text=self.text, justify="left", bg="#FFFDE7", fg=INK,
                     font=("Segoe UI", 11), padx=8, pady=4, relief="solid", bd=1,
                     wraplength=380).pack()
            t.wm_geometry(f"+{x + 14}+{y + 18}")
            self.top = t
        except Exception:
            self.top = None

    def _hide(self):
        self._hide_job = None
        if self._job is not None:
            try:
                self.ws[0].after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        if self.top is not None:
            try:
                self.top.destroy()
            except Exception:
                pass
            self.top = None


def _selected_plant(app):
    try:
        idx = app.selected_index
        if idx is None:
            return None
        return app.tiles[idx].plant
    except Exception:
        return None


def next_step_text(m, info=None):
    if m["id"] == "silent":
        return ("No visible effect, like most real mutations. It is on the chromosome map all "
                "the same, and is inherited like any gene.")
    t = {
        "R": ("Recessive: the plant that grows from this pea will look normal (one copy). "
              "Self-pollinate it: about one in four of its offspring get two copies and show it."),
        "D": ("Dominant: the plant that grows from this pea shows it already. Self-pollinate "
              "it: about three in four of its offspring show it, one in four don't."),
        "I": ("Intermediate: one copy shows half way, so the plant from this pea already shows "
              "a little of it. Self-pollinate it: 1 : 2 : 1 (none, half, full)."),
        "L": ("One copy does no harm, so the plant from this pea is normal. Self-pollinate it: "
              "one in four seedlings gets two copies and dies, so the survivors are two carriers "
              "to every normal plant (2 : 1)."),
    }[m["inh"]]
    if m.get("rule") == "A":
        t += " It shows only on purple-flowered plants (its pigment needs gene A)."
    elif m.get("rule") == "a":
        t += " It shows only on white-flowered plants (purple covers it)."
    if m["part"] == "pea":
        t += " A pea's own colour and size show on the pea itself: look at it as it is sown."
    return t


# ---------------------------------------------------------------------------
# the catalogue: every mutation, a small picture once it was seen on a plant
# ---------------------------------------------------------------------------
DEX_PARTS = [("flower", "Flowers"), ("pea", "Peas"), ("leaf", "Leaves"),
             ("stem", "Stem and growth"), ("pod", "Pods")]
_THUMBS = {}
_BASE = dict(plant_height="tall", flower_position="axial", flower_color="purple",
             pod_color="green", pod_shape="inflated", seed_color="yellow", seed_shape="round")


def _fit(im, size):
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    im = im.copy()
    im.thumbnail((size, size), Image.LANCZOS)
    out.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def _variant(m):
    """Seed and age of a mutation's picture: each its own plant, a little
    older or younger (they shouldn't look like clones)."""
    try:
        i = [x["id"] for x in cu.MUTATIONS].index(m["id"])
    except Exception:
        i = 0
    seed = 1011 + i * 37
    if m["part"] == "pod":
        age = 41.5 + (i % 3) * 0.8              # (pods on all of them)
    else:
        age = 33.0 + (i * 7 % 5) * 1.1
    if m["id"] == "flowerless":
        age = 20.0                               # (leaves only)
    elif m["id"] == "late":
        age = 28.0                               # (still in bud)
    return seed, age


def _pea_pil(m, size):
    """The pea alone (no soil crumbs), drawn by the game's own pea painter
    with the mutation's look; one scale for all, so Jumbo looks big."""
    import pea_render as pr
    from PIL import ImageDraw

    class _P:
        seed_color = "yellow"
    W = 220
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    keep = (pr.SS, pr.OW)
    lk = pr._apply_looks(pr.parse_looks(cu.looks_text(m["looks"]) if m.get("looks") else ""))
    try:
        pr.SS = 8
        pr.OW = max(2, int(round(2 * pr.SS / 3.0)))
        pr._draw_seed(ImageDraw.Draw(img), _P(), W / 2, W / 2 + 20)
    finally:
        pr._restore_looks(lk)
        pr.SS, pr.OW = keep
    bb = img.getbbox() or (0, 0, W, W)
    crop = img.crop(bb)
    k = (size * 0.25) / (2 * 3.4 * 8)          # a normal pea: a quarter of the picture wide
    crop = crop.resize((max(1, int(crop.width * k)), max(1, int(crop.height * k))),
                       Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(crop, ((size - crop.width) // 2, (size - crop.height) // 2))
    return out


def dex_thumb(m, size=64):
    """A small picture of a mutation (PIL RGBA, size x size): the plant
    with its look, a sown pea for a pea's own, cached."""
    key = (m["id"], size)
    if key in _THUMBS:
        return _THUMBS[key]
    import pea_render as pr
    tr = dict(_BASE)
    if m.get("rule") == "a":
        tr["flower_color"] = "white"
    if m.get("looks"):
        tr["_looks"] = cu.looks_text(m["looks"])
    if m["part"] == "pea":
        im = _pea_pil(m, size)
    else:
        seed, age = _variant(m)
        im = _fit(pr.plant_image(tr, seed, age, size=size * 2), size)
    if m["id"] == "weevilshy":
        try:
            import os
            from PIL import ImageDraw
            p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "wildlife",
                             "bruchus_pisi_frame1.png")
            w = Image.open(p).convert("RGBA")
            w.thumbnail((size // 3, size // 3), Image.LANCZOS)
            x0, y0 = size - w.width - 1, size - w.height - 1
            im.alpha_composite(w, (x0, y0))
            d = ImageDraw.Draw(im)
            d.line((x0, y0 + w.height, x0 + w.width, y0), fill=(176, 42, 42, 255),
                   width=max(2, size // 24))
        except Exception:
            pass
    _THUMBS[key] = im
    return im


def dex_ghost(size=64, m=None):
    """A pale shadow of a plant (its own, without the look): a mutation not
    seen yet."""
    key = ("_ghost", m["id"] if m else "", size)
    if key in _THUMBS:
        return _THUMBS[key]
    import pea_render as pr
    seed, age = _variant(m) if m else (1017, 35.5)
    im = _fit(pr.plant_image(dict(_BASE), seed, age, size=size * 2), size)
    a = im.getchannel("A").point(lambda v: int(v * 0.32))
    g = Image.new("RGBA", im.size, (150, 138, 118, 255))
    g.putalpha(a)
    _THUMBS[key] = g
    return g


class GeneWorkshop:
    def __init__(self, app):
        self.app = app
        self.extra = 0
        self.part = None
        self.plant = None
        self.last = None          # the last roll's result
        self.view = "make"        # "make" or "list" (the mutations made so far)
        self._imgs = []
        self._show_genes = False
        try:
            # a tab of the plant window (Inspect, TIE, Genotype, Workshop)
            import plant_window as _pw
            _pw.install(app)
            win = self.win = _pw.PlantPane(app.root, key="workshop")
        except Exception:
            win = self.win = tk.Toplevel(app.root)
        win.withdraw()
        win.title("Gene Workshop")
        win.configure(bg=BG)
        win.resizable(False, False)
        try:
            win.transient(app.root)
        except Exception:
            pass
        app._gene_workshop = self
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.build()
        self.refresh()
        try:
            win.update_idletasks()
            ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
            x = app.root.winfo_rootx() + max(0, (app.root.winfo_width() - ww) // 2)
            y = app.root.winfo_rooty() + max(0, (app.root.winfo_height() - wh) // 4)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass
        win.deiconify()
        self._poll()

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        if getattr(self.app, "_gene_workshop", None) is self:
            self.app._gene_workshop = None

    def _poll(self):
        """Follows the selection in the garden."""
        try:
            if not self.win.winfo_exists():
                return
        except Exception:
            return
        p = _selected_plant(self.app)
        if p is not self.plant:
            self.last = None
            self.refresh()
        self.win.after(700, self._poll)

    # ------------------------------------------------------------------
    def build(self):
        w = self.win
        head = tk.Frame(w, bg=BG)
        head.pack(fill="x", padx=20, pady=(10, 4))
        tk.Label(head, text="\u2726 Gene Workshop", font=("Segoe UI", 18, "bold"), bg=BG,
                 fg=PURPLE).pack(side="left")
        self.pts = tk.Label(head, font=("Segoe UI", 12, "bold"), bg=PURPLE_BG, fg=PURPLE,
                            padx=12, pady=4)
        self.pts.pack(side="right")
        self.list_btn = tk.Label(head, font=("Segoe UI", 11, "bold"), bg="#ece4d2", fg=INK,
                                 padx=10, pady=4)
        self.list_btn.pack(side="right", padx=(0, 10))
        _click(self.list_btn, self._toggle_view)
        self.dex_btn = tk.Label(head, font=("Segoe UI", 11, "bold"), bg="#ece4d2", fg=INK,
                                padx=10, pady=4)
        self.dex_btn.pack(side="right", padx=(0, 6))
        _click(self.dex_btn, self._toggle_dex)
        _tip(self.dex_btn, "Every mutation there is: the ones you made, and a picture of "
                           "each one once a plant showed it.")
        self.help_btn = tk.Label(head, text="Help", font=("Segoe UI", 11, "bold"),
                                 bg="#ece4d2", fg=INK, padx=10, pady=4)
        self.help_btn.pack(side="right", padx=(0, 6))
        _click(self.help_btn, self._toggle_help)
        _tip(self.pts, lambda: getattr(self, "_pts_tip", "Mutation points"))
        self.sub = tk.Label(w, text=("One pea of the selected plant gets a new, invented gene. "
                                     "Mutation is blind: points make it likelier to show, never "
                                     "likelier to be good."),
                            font=("Segoe UI", 11, "italic"), bg=BG, fg=MUTED, wraplength=900,
                            justify="left")
        self.sub.pack(anchor="w", padx=20)
        body = self.body = tk.Frame(w, bg=BG)
        body.pack(fill="x", padx=20, pady=8)
        # the help: in place of everything below the header
        self.helpf = tk.Frame(w, bg=CARD, highlightbackground=EDGE, highlightthickness=1,
                              padx=20, pady=14)
        # left: the plant
        self.left = tk.Frame(body, bg=CARD, highlightbackground=EDGE, highlightthickness=1,
                             padx=12, pady=10, width=270)
        self.left.pack(side="left", fill="y")
        # middle: the controls / the result
        self.mid = tk.Frame(body, bg=CARD, highlightbackground=EDGE, highlightthickness=1,
                            padx=16, pady=10)
        self.mid.pack(side="left", fill="both", expand=True, padx=(12, 0))
        # bottom: the chromosomes
        cm = self.cm = tk.Frame(w, bg=CARD, highlightbackground=EDGE, highlightthickness=1,
                                padx=10, pady=8)
        cm.pack(fill="x", padx=20, pady=(0, 10))
        top = tk.Frame(cm, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text="The seven pea chromosomes", font=("Segoe UI", 12, "bold"),
                 bg=CARD, fg=INK).pack(side="left")
        tk.Label(top, text="   grey: Mendel's genes   \u25cb: genes made in the workshop   "
                           "\u25cf: carried by this plant (when revealed)", font=("Segoe UI", 10),
                 bg=CARD, fg=MUTED).pack(side="left")
        self.cv = tk.Canvas(cm, width=900, height=214, bg=CARD, highlightthickness=0)
        self.cv.pack()
        # (room for two lines: a gene's description is never cut off, and
        # the window doesn't change its height while the mouse moves)
        self.cv_tip = tk.Label(cm, text="Rest the mouse on a gene.", font=("Segoe UI", 10),
                               bg=CARD, fg=MUTED, anchor="nw", justify="left", wraplength=880,
                               height=2)
        self.cv_tip.pack(fill="x")

    # ------------------------------------------------------------------
    def _photo(self, pil):
        ph = ImageTk.PhotoImage(pil)
        self._imgs.append(ph)
        return ph

    def _plant_pil(self, plant, traits=None, age=None, size=160):
        import pea_render as pr
        tr = traits if traits is not None else cu.render_traits(plant)
        if age is None:
            try:
                age = self.app._grown_model_age(plant)
            except Exception:
                age = pr.model_age(5, 0.4)
        return pr.plant_image(tr, pr.variant_seed(getattr(plant, "id", 0)), age,
                              painterly=True, size=size)

    def refresh(self):
        self._imgs = []
        self.plant = _selected_plant(self.app)
        earned, spent, left = cu.points(self.app)
        self.pts.configure(text=f"\u2726 {left}")
        self._pts_tip = (f"Mutation points: {left} to spend ({earned} earned, {spent} spent). "
                         "Missions (the first time), achievements, species identified and pea "
                         "weevils earn them.")
        try:
            self.app._refresh_mpoints_label()
        except Exception:
            pass
        for f in (self.left, self.mid, self.helpf):
            for c in f.winfo_children():
                c.destroy()
        # the help takes the whole window below the header
        if self.view == "help":
            # (as tall as the workshop below the header: the window keeps its size)
            try:
                if self.body.winfo_ismapped():
                    self._below_h = (self.sub.winfo_height() + self.body.winfo_height()
                                     + self.cm.winfo_height() + 8 + 16 + 10)
            except Exception:
                pass
            for f in (self.sub, self.body, self.cm):
                f.pack_forget()
            self.helpf.pack(fill="both", expand=True, padx=20, pady=(8, 12))
        elif not self.body.winfo_ismapped():
            self.helpf.pack_forget()
            self.sub.pack(anchor="w", padx=20)
            self.body.pack(fill="x", padx=20, pady=8)
            self.cm.pack(fill="x", padx=20, pady=(0, 10))
        self._build_left()
        n_made = sum(1 for i in cu.registry().values() if i.get("mut") != "silent")
        self.list_btn.configure(text=("\u25c0 Make a mutation" if self.view == "list" else
                                      f"Your mutations ({n_made})"))
        self.help_btn.configure(text=("\u25c0 Back" if self.view == "help" else "Help"))
        try:
            dx = cu.dex()
            n_dex = sum(1 for m in cu.MUTATIONS if (dx.get(m["id"]) or {}).get("made"))
        except Exception:
            n_dex = 0
        self.dex_btn.configure(text=("\u25c0 Back" if self.view == "dex" else
                                     f"Catalogue ({n_dex}/{len(cu.MUTATIONS)})"))
        if self.view == "help":
            self._build_help()
        elif self.view == "dex":
            self._build_dex()
        elif self.view == "list":
            self._build_list(left)
        elif self.last is not None:
            self._build_result()
        else:
            self._build_controls(left)
        self._draw_map()
        # (as a tab of the plant window: the window follows the new size)
        try:
            h = getattr(self.win, "_host", None)
            if h is not None:
                self.win.update_idletasks()
                self.win._want_size = None
                h.pane_resized(self.win)
        except Exception:
            pass

    def _build_left(self):
        p = self.plant
        L = self.left
        if p is None:
            tk.Label(L, text="No plant selected", font=("Segoe UI", 13, "bold"), bg=CARD,
                     fg=INK).pack(anchor="w")
            tk.Label(L, text="Click a plant in the garden: it needs buds or open flowers.", font=("Segoe UI", 11), bg=CARD, fg=MUTED,
                     wraplength=240, justify="left").pack(anchor="w", pady=(6, 0))
            return
        tk.Label(L, text=f"Plant {p.id}", font=("Segoe UI", 14, "bold"), bg=CARD,
                 fg=INK).pack(anchor="w")
        try:
            pil = self._plant_pil(p)
            tk.Label(L, image=self._photo(pil), bg=CARD).pack(pady=4)
        except Exception:
            pass
        looks, fx, rows = cu.effects(getattr(p, "genotype", None))
        shown = [r for r in rows if r[2] and r[0]["id"] != "silent"]
        txt = ("Shows: " + ", ".join(r[0]["name"] for r in shown)) if shown else \
              "Shows no invented gene."
        tk.Label(L, text=txt, font=("Segoe UI", 11), bg=CARD, fg=INK, wraplength=240,
                 justify="left").pack(anchor="w")
        # the mutated pea it is nourishing (the gene is in that pea, not in the plant)
        k = cu.pending(p)
        if k is not None:
            try:
                info = cu.registry().get(p.ensure_flowers()[k]["curio_mut"].get("gene")) or {}
                m = cu.MUT.get(info.get("mut"), cu.SILENT)
                nm = "a silent mutation" if m["id"] == "silent" else f"{m['name']} ({info.get('sym')})"
                tk.Label(L, text=(f"\u2726 Nourishing a mutant pea in flower {k + 1}: {nm}. "
                                  "The new gene is in that pea, not in this plant."),
                         font=("Segoe UI", 10, "bold"), bg=CARD, fg=GREEN, wraplength=240,
                         justify="left").pack(anchor="w", pady=(6, 0))
            except Exception:
                pass
        # Its genes are hidden, like all genes in the game: one can only see what a
        # plant shows. Revealing them tells whether a normal-looking plant carries
        # a hidden (recessive) copy — what crosses are meant to find out.
        box = "\u2611" if self._show_genes else "\u2610"
        lnk = tk.Label(L, text=f"{box} Reveal its hidden genes", font=("Segoe UI", 11),
                       bg=CARD, fg=PURPLE)
        lnk.pack(anchor="w", pady=(8, 0))
        _click(lnk, self._toggle_genes)
        _tip(lnk, "Genes can't be seen, only what a plant shows. Ticked: which invented genes "
                  "this plant carries, and how many copies (one copy of a recessive gene "
                  "doesn't show). Finding that out by crossing is the riddle.")
        if not self._show_genes:
            # (a line all the same, so the window keeps its size)
            tk.Label(L, text="Its genes stay hidden.", font=("Segoe UI", 10), bg=CARD,
                     fg=MUTED, justify="left").pack(anchor="w")
        else:
            reg = cu.registry()
            c = cu.curio(getattr(p, "genotype", None))
            lines = []
            for gid, e in ((c or {}).get("genes") or {}).items():
                info = reg.get(gid) or {}
                m = cu.MUT.get(info.get("mut"), cu.SILENT)
                n = cu.copies(e)
                lines.append(f"{info.get('sym', '?')}: {m['name']}, {n} cop{'y' if n == 1 else 'ies'}")
            tk.Label(L, text="\n".join(lines) or "It carries no invented gene.",
                     font=("Segoe UI", 10), bg=CARD, fg=MUTED, justify="left").pack(anchor="w")

    def _toggle_genes(self):
        self._show_genes = not self._show_genes
        self.refresh()

    def _build_controls(self, left):
        M = self.mid
        p = self.plant
        tk.Label(M, text="Make a mutation", font=("Segoe UI", 14, "bold"), bg=CARD,
                 fg=INK).pack(anchor="w")
        why = cu.why_not(self.app, p) if p is not None else "Select a plant first."
        if why:
            tk.Label(M, text=why, font=("Segoe UI", 12), bg=CARD, fg=RUST, wraplength=520,
                     justify="left").pack(anchor="w", pady=(8, 0))
        else:
            k, st = cu.eligible_flower(self.app, p)
            what = ("a bud: one of its egg cells mutates" if st == "bud" else
                    "an open flower: one egg, just fertilised, mutates before it first divides")
            tk.Label(M, text=(f"Into one pea of flower {k + 1}, {what}. So only that pea carries "
                              "the new gene, once."),
                     font=("Segoe UI", 11), bg=CARD, fg=INK, wraplength=520,
                     justify="left").pack(anchor="w", pady=(6, 8))
        # extra points
        row = tk.Frame(M, bg=CARD)
        row.pack(anchor="w", pady=4)
        tk.Label(row, text="Extra points:", font=("Segoe UI", 12), bg=CARD,
                 fg=INK).pack(side="left")
        for txt, d in (("\u2212", -1), ("+", 1)):
            b = tk.Label(row, text=txt, font=("Segoe UI", 13, "bold"), bg="#e8e0cf", fg=INK,
                         width=2)
            b.pack(side="left", padx=(8 if d < 0 else 2, 2))
            _click(b, lambda d=d: self._set_extra(self.extra + d))
            if d < 0:
                tk.Label(row, text=str(self.extra), font=("Segoe UI", 13, "bold"), bg=CARD,
                         fg=INK, width=2).pack(side="left")
        tk.Label(row, text=(f"   chance of a visible mutation: {cu.chance(self.extra) * 100:.0f} %"
                            "   (otherwise a silent one)"),
                 font=("Segoe UI", 11), bg=CARD, fg=MUTED).pack(side="left")
        # part
        tk.Label(M, text=f"Aim at a part of the plant (+{cu.PART_COST} points):",
                 font=("Segoe UI", 12), bg=CARD, fg=INK).pack(anchor="w", pady=(10, 4))
        prow = tk.Frame(M, bg=CARD)
        prow.pack(anchor="w")
        for key, name in [(None, "Anywhere")] + cu.PARTS:
            on = key == self.part
            b = tk.Label(prow, text=name, font=("Segoe UI", 11, "bold" if on else "normal"),
                         bg=(PURPLE if on else "#ece4d2"), fg=("white" if on else INK),
                         padx=10, pady=4)
            b.pack(side="left", padx=(0, 6))
            _click(b, lambda k_=key: self._set_part(k_))
        if self.part:
            tk.Label(M, text=("It can still be a harmful one there (as in nature)."),
                     font=("Segoe UI", 10, "italic"), bg=CARD, fg=MUTED).pack(anchor="w",
                                                                               pady=(4, 0))
        # price and button
        c = cu.cost(self.extra, self.part)
        bar = tk.Frame(M, bg=CARD)
        bar.pack(fill="x", pady=(16, 0))
        tk.Label(bar, text=f"Cost: {c} point{'s' if c != 1 else ''}", font=("Segoe UI", 13, "bold"),
                 bg=CARD, fg=INK).pack(side="left")
        ok = (not why) and c <= left
        go = tk.Label(bar, text="\u2726 Mutate", font=("Segoe UI", 14, "bold"),
                      bg=(PURPLE if ok else "#c9bfd2"), fg="white", padx=18, pady=6)
        go.pack(side="right")
        if ok:
            _click(go, self._do_roll)
        elif not why:
            tk.Label(bar, text="Not enough points: complete more missions.",
                     font=("Segoe UI", 11), bg=CARD, fg=RUST).pack(side="right", padx=10)

    def _toggle_help(self):
        self.view = "make" if self.view == "help" else "help"
        self.last = None
        self.refresh()

    def _build_help(self):
        """The workshop in a few words, and where the points come from: the
        whole window below the header."""
        H = self.helpf
        cols = tk.Frame(H, bg=CARD)
        cols.pack(fill="both", expand=True)
        M = tk.Frame(cols, bg=CARD)
        M.pack(side="left", fill="both", expand=True, anchor="n")
        R = tk.Frame(cols, bg=CARD)
        R.pack(side="left", fill="y", anchor="n", padx=(30, 0))
        tk.Label(M, text="How the Gene Workshop works", font=("Segoe UI", 14, "bold"),
                 bg=CARD, fg=INK).pack(anchor="w")
        txt = [
            ("One pea, one copy.",
             "Select a plant with buds or open flowers. One of its egg cells mutates, so one pea "
             "carries the new gene once. Keep the plant healthy until that pod is ripe, harvest "
             "it, and sow the \u00bbMutant pea\u00ab."),
            ("Blind luck.",
             "1 point: 20 % chance of a visible mutation, each extra point +15 % (up to 80 %); "
             "else a silent one. Aiming at a part of the plant costs 2 more. About a third of "
             "the visible ones do harm, as in nature."),
            ("Real rules.",
             "Recessive: shows with two copies (self the plant: 1 in 4). Dominant: with one. "
             "Intermediate: one copy shows half way (1 : 2 : 1). Lethal: two copies kill the "
             "seedling (2 : 1 among the living). Pigment mutations show only on purple-flowered "
             "plants; Primrose only on white ones."),
            ("Chromosomes.",
             "Each gene sits on one of the seven pea chromosomes; one of Mendel's genes nearby "
             "is inherited with it, the more often the closer it is."),
            ("Recall.",
             f"A mutation made before, in one pea again: {cu.RECALL_COST} points, always works."),
            ("Partners.",
             "A plant you need for a cross (a purple-flowered partner, a true-breeding line) "
             "can be raised in Free Play, saved with \u00bbExport Plant\u00ab in the TIE, and "
             "brought in here with \u00bbImport plant (.html)\u2026\u00ab in the seed bag: one seed, "
             "a clone of it."),
            ("Catalogue.",
             "Every mutation there is: made ones named in colour, with a small picture once a "
             "plant has shown it. Kept for good."),
        ]
        grid = tk.Frame(M, bg=CARD)
        grid.pack(anchor="w", fill="x")
        for r_, (head, body) in enumerate(txt):
            tk.Label(grid, text=head, font=("Segoe UI", 11, "bold"), bg=CARD, fg=PURPLE,
                     anchor="nw", justify="left").grid(row=r_, column=0, sticky="nw",
                                                       pady=(5, 0))
            tk.Label(grid, text=body, font=("Segoe UI", 11), bg=CARD, fg=INK, wraplength=520,
                     justify="left").grid(row=r_, column=1, sticky="nw", padx=(8, 0),
                                          pady=(5, 0))
        tk.Label(R, text="Where your mutation points come from", font=("Segoe UI", 12, "bold"),
                 bg=CARD, fg=INK).pack(anchor="w", pady=(2, 4))
        box = tk.Frame(R, bg=CARD)
        box.pack(anchor="w")
        for r_, (what, n, pts) in enumerate(cu.points_breakdown(self.app)):
            tk.Label(box, text=what, font=("Segoe UI", 10), bg=CARD, fg=INK
                     ).grid(row=r_, column=0, sticky="w", padx=(0, 16))
            tk.Label(box, text=n, font=("Segoe UI", 10), bg=CARD, fg=MUTED
                     ).grid(row=r_, column=1, sticky="e", padx=(0, 16))
            tk.Label(box, text=f"{pts}", font=("Segoe UI", 10, "bold"), bg=CARD, fg=PURPLE
                     ).grid(row=r_, column=2, sticky="e")
        try:
            H.update_idletasks()
            want = int(getattr(self, "_below_h", 0) or 0) - 20 - 28 - 2
            have = cols.winfo_reqheight()
            if want > have:
                tk.Frame(H, bg=CARD, height=want - have).pack(fill="x")
        except Exception:
            pass

    def _toggle_dex(self):
        self.view = "make" if self.view == "dex" else "dex"
        self.last = None
        self.refresh()

    def _build_dex(self):
        """The catalogue: every mutation the workshop can make, by part of
        the plant. Made ones in colour; a small picture once a plant showed
        it, a pale shadow until then."""
        M = self.mid
        dx = cu.dex()
        n_made = sum(1 for m in cu.MUTATIONS if (dx.get(m["id"]) or {}).get("made"))
        n_seen = sum(1 for m in cu.MUTATIONS if (dx.get(m["id"]) or {}).get("seen"))
        top = tk.Frame(M, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text="Catalogue of mutations", font=("Segoe UI", 14, "bold"), bg=CARD,
                 fg=INK).pack(side="left")
        tk.Label(top, text=f"   {n_made} of {len(cu.MUTATIONS)} made, {n_seen} seen",
                 font=("Segoe UI", 11), bg=CARD, fg=MUTED).pack(side="left")
        tk.Label(M, text=("Made: its name in colour. Seen: a plant showed it, and its picture "
                          "appears. Kept for good, even when a new Curiosity Garden starts."),
                 font=("Segoe UI", 10, "italic"), bg=CARD, fg=MUTED, wraplength=560,
                 justify="left").pack(anchor="w", pady=(0, 4))
        outer = tk.Frame(M, bg=CARD)
        outer.pack(fill="both", expand=True)
        cv = tk.Canvas(outer, bg=CARD, highlightthickness=0, width=580, height=300)
        sb = tk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        inner = tk.Frame(cv, bg=CARD)
        cv.create_window(0, 0, anchor="nw", window=inner)
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))

        def _wheel(e):
            try:
                d_ = -1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1
                cv.yview_scroll(d_, "units")
            except Exception:
                pass
        for w_ in (cv, inner):
            w_.bind("<MouseWheel>", _wheel)
            w_.bind("<Button-4>", _wheel)
            w_.bind("<Button-5>", _wheel)
        COLS, SZ = 6, 56
        ghost = self._photo(dex_ghost(SZ))
        r_ = 0
        for part, title in DEX_PARTS:
            ms = [m for m in cu.MUTATIONS if m["part"] == part]
            if not ms:
                continue
            k_made = sum(1 for m in ms if (dx.get(m["id"]) or {}).get("made"))
            tk.Label(inner, text=f"{title}  ({k_made}/{len(ms)})", font=("Segoe UI", 11, "bold"),
                     bg=CARD, fg=PURPLE).grid(row=r_, column=0, columnspan=COLS, sticky="w",
                                             pady=(6 if r_ else 0, 2))
            r_ += 1
            for i, m in enumerate(ms):
                e = dx.get(m["id"]) or {}
                made, seen = bool(e.get("made")), bool(e.get("seen"))
                cell = tk.Frame(inner, bg=CARD, width=92, height=92)
                cell.grid(row=r_ + i // COLS, column=i % COLS, padx=2, pady=2, sticky="n")
                try:
                    ph = self._photo(dex_thumb(m, SZ) if seen else dex_ghost(SZ, m))
                except Exception:
                    ph = ghost
                pic = tk.Label(cell, image=ph, bg=CARD, bd=0)
                pic.pack()
                col = (RUST if m["harm"] else PURPLE) if made else "#a89c86"
                nm = tk.Label(cell, text=m["name"], font=("Segoe UI", 9, "bold"), bg=CARD,
                              fg=col, wraplength=90, justify="center")
                nm.pack()
                st = ("\u2714 seen" if seen else "made" if made else "")
                if st:
                    tk.Label(cell, text=st, font=("Segoe UI", 8), bg=CARD,
                             fg=GREEN if seen else MUTED).pack()
                tip = (f"{m['name']} ({cu.INH_NAME.get(m['inh'], '')}): {m['what']}."
                       + (f"\nInspired by: {m['real']}." if m.get("real") else "")
                       + ("" if made else "\nNot made yet.") +
                       ("" if seen or not made else "\nMade, but no plant has shown it yet."))
                _CellTip([cell] + list(cell.winfo_children()), tip)
                for w_ in [cell] + list(cell.winfo_children()):
                    w_.bind("<MouseWheel>", _wheel)
                    w_.bind("<Button-4>", _wheel)
                    w_.bind("<Button-5>", _wheel)
            r_ += (len(ms) + COLS - 1) // COLS

    def _toggle_view(self):
        self.view = "make" if self.view == "list" else "list"
        self.last = None
        self.refresh()

    def _build_list(self, left):
        """Every mutation made so far: made, harvested (its pea), seen (its
        effect on a plant), and »Recall« to make it once more."""
        M = self.mid
        tk.Label(M, text="Your mutations", font=("Segoe UI", 14, "bold"), bg=CARD,
                 fg=INK).pack(anchor="w")
        tk.Label(M, text=(f"Recall: the same mutation (the same gene) in one pea of the selected "
                          f"plant, for {cu.RECALL_COST} points. It always works."),
                 font=("Segoe UI", 10, "italic"), bg=CARD, fg=MUTED, wraplength=540,
                 justify="left").pack(anchor="w", pady=(0, 6))
        reg = cu.registry()
        rows = [(gid, i) for gid, i in reg.items() if i.get("mut") != "silent"]
        silent = sum(1 for i in reg.values() if i.get("mut") == "silent")
        if not rows:
            tk.Label(M, text="None yet.", font=("Segoe UI", 11), bg=CARD,
                     fg=MUTED).pack(anchor="w")
        why = cu.why_not(self.app, self.plant) if self.plant is not None else "Select a plant."
        can = (not why) and left >= cu.RECALL_COST
        box = tk.Frame(M, bg=CARD)
        box.pack(anchor="w", fill="x")
        hdr = ("", "Mutation", "Inheritance", "Pea harvested", "Seen", "")
        for c, t in enumerate(hdr):
            tk.Label(box, text=t, font=("Segoe UI", 10, "bold"), bg=CARD, fg=MUTED
                     ).grid(row=0, column=c, sticky="w", padx=(0, 10))
        for r_, (gid, info) in enumerate(sorted(rows, key=lambda x: int(x[0][1:]) if x[0][1:].isdigit() else 0),
                                         start=1):
            if r_ > 14:
                tk.Label(box, text=f"\u2026 and {len(rows) - 14} more", font=("Segoe UI", 10),
                         bg=CARD, fg=MUTED).grid(row=r_, column=1, sticky="w")
                break
            m = cu.MUT.get(info.get("mut"), cu.SILENT)
            col = RUST if m["harm"] else PURPLE
            tk.Label(box, text=info.get("sym", "?"), font=("Segoe UI", 11, "bold"), bg=CARD,
                     fg=col).grid(row=r_, column=0, sticky="w", padx=(0, 10))
            nm = tk.Label(box, text=m["name"], font=("Segoe UI", 11), bg=CARD, fg=INK)
            nm.grid(row=r_, column=1, sticky="w", padx=(0, 10))
            _tip(nm, f"{m['name']}: {m['what']}.")
            tk.Label(box, text=cu.INH_NAME.get(m["inh"], ""), font=("Segoe UI", 10), bg=CARD,
                     fg=MUTED).grid(row=r_, column=2, sticky="w", padx=(0, 10))
            h = int(info.get("harvested", 0) or 0)
            tk.Label(box, text=("\u2714" + (f" \u00d7{h}" if h > 1 else "")) if h else "\u2013",
                     font=("Segoe UI", 11), bg=CARD, fg=GREEN if h else MUTED
                     ).grid(row=r_, column=3, sticky="w", padx=(0, 10))
            tk.Label(box, text="\u2714" if info.get("seen") else "\u2013", font=("Segoe UI", 11),
                     bg=CARD, fg=GREEN if info.get("seen") else MUTED
                     ).grid(row=r_, column=4, sticky="w", padx=(0, 10))
            b = tk.Label(box, text=f"Recall ({cu.RECALL_COST})", font=("Segoe UI", 10, "bold"),
                         bg=(PURPLE if can else "#d6cfe0"), fg="white", padx=8, pady=1)
            b.grid(row=r_, column=5, sticky="w", pady=1)
            if can:
                _click(b, lambda g_=gid: self._do_recall(g_))
            else:
                _tip(b, why or f"A recall costs {cu.RECALL_COST} points.")
        if silent:
            tk.Label(M, text=f"(and {silent} silent mutation{'s' if silent != 1 else ''})",
                     font=("Segoe UI", 10), bg=CARD, fg=MUTED).pack(anchor="w", pady=(6, 0))

    def _do_recall(self, gid):
        res = cu.recall(self.app, self.plant, gid)
        if res.get("error"):
            try:
                self.app._toast(res["error"], level="warn")
            except Exception:
                pass
            self.refresh()
            return
        self.view = "make"
        self.last = res
        try:
            self.app.render_all()
        except Exception:
            pass
        self.refresh()
        try:
            cu.on_made(self.app, res, 0, None)
        except Exception:
            pass

    def _set_extra(self, v):
        self.extra = max(0, min(cu.MAX_EXTRA, int(v)))
        self.refresh()

    def _set_part(self, k):
        self.part = k
        self.refresh()

    def _do_roll(self):
        res = cu.roll(self.app, self.plant, self.extra, self.part)
        if res.get("error"):
            try:
                self.app._toast(res["error"], level="warn")
            except Exception:
                pass
            self.refresh()
            return
        self.last = res
        try:
            self.app.render_all()
        except Exception:
            pass
        self.refresh()
        try:
            cu.on_made(self.app, res, self.extra, self.part)
        except Exception:
            pass

    def _build_result(self):
        M = self.mid
        r = self.last
        m, info = r["mut"], r["info"]
        silent = m["id"] == "silent"
        tk.Label(M, text=("A silent mutation" if silent else f"\u2726 {m['name']} ({info['sym']})"),
                 font=("Segoe UI", 16, "bold"), bg=CARD,
                 fg=(MUTED if silent else (RUST if m["harm"] else PURPLE))).pack(anchor="w")
        if not silent:
            tags = [cu.INH_NAME[m["inh"]], cu.RARITY_NAME[m["rarity"]],
                    "harmful" if m["harm"] else ""]
            tk.Label(M, text=" \u00b7 ".join(t for t in tags if t) + f": {m['what']}.",
                     font=("Segoe UI", 11), bg=CARD, fg=INK, wraplength=540,
                     justify="left").pack(anchor="w", pady=(2, 0))
            if m.get("real"):
                tk.Label(M, text=f"Inspired by: {m['real']}", font=("Segoe UI", 10, "italic"),
                         bg=CARD, fg=MUTED).pack(anchor="w")
        _, pos, lk = cu.describe_gene(r["gene"], info)
        tk.Label(M, text=f"Where: {pos} ({lk}).", font=("Segoe UI", 11), bg=CARD, fg=INK,
                 wraplength=540, justify="left").pack(anchor="w", pady=(6, 0))
        row = tk.Frame(M, bg=CARD)
        row.pack(fill="x", pady=(6, 0))
        txt = tk.Frame(row, bg=CARD)
        txt.pack(side="left", fill="both", expand=True)
        tk.Label(txt, text=(f"The pea grows in flower {r['flower'] + 1} of plant {self.plant.id if self.plant else '?'}. "
                            "Keep the plant healthy until that pod is ripe, then harvest it: "
                            "the pea is in your seed bag as \u00bbMutant pea\u00ab."),
                 font=("Segoe UI", 11, "bold"), bg=CARD, fg=GREEN, wraplength=330,
                 justify="left").pack(anchor="w")
        tk.Label(txt, text=next_step_text(m, info), font=("Segoe UI", 11), bg=CARD, fg=INK,
                 wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))
        # a pigment mutation on a white-flowered plant (or Primrose on a
        # purple one): it can't show in this line — said plainly
        hid = self._masked_here(m)
        if hid:
            tk.Label(txt, text=hid, font=("Segoe UI", 11, "bold"), bg=CARD, fg=RUST,
                     wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))
        if not silent and (m["looks"] or m["fx"]):
            pic = tk.Frame(row, bg=CARD)
            pic.pack(side="right", padx=(8, 0))
            try:
                pil = self._preview(m, r["gene"])
                if pil is not None:
                    tk.Label(pic, image=self._photo(pil), bg=CARD).pack()
                    tk.Label(pic, text=getattr(self, "_preview_note", "with two copies"),
                             font=("Segoe UI", 10, "italic"), bg=CARD, fg=MUTED,
                             wraplength=170).pack()
            except Exception:
                pass
        bar = tk.Frame(M, bg=CARD)
        bar.pack(fill="x", pady=(12, 0))
        b = tk.Label(bar, text="Done", font=("Segoe UI", 13, "bold"), bg=GREEN, fg="white",
                     padx=16, pady=5)
        b.pack(side="right")
        _click(b, self.close)
        b2 = tk.Label(bar, text="Another plant\u2026", font=("Segoe UI", 12), bg="#e8e0cf",
                      fg=INK, padx=12, pady=5)
        b2.pack(side="right", padx=8)
        _click(b2, self._again)

    def _masked_here(self, m):
        """Why this mutation can't show in the selected plant's line, or None."""
        p = self.plant
        if p is None or not m.get("rule"):
            return None
        g = getattr(p, "genotype", None) or {}
        hasA = any(str(a) == "A" for a in (g.get("A") or ()))
        if m["rule"] == "A" and not hasA:
            return (f"Plant {p.id} is white-flowered (a/a): {m['name']} can't show in its line, "
                    "however many copies. Cross a carrier with a purple-flowered plant: their "
                    "offspring get A, and the mutation shows.")
        if m["rule"] == "a" and hasA:
            return (f"Plant {p.id} carries A (purple flowers): {m['name']} stays hidden under the "
                    "purple. It shows in white-flowered (a/a) offspring.")
        return None

    def _again(self):
        self.last = None
        self.refresh()

    def _preview(self, m, gid):
        """The selected plant drawn as if it had two copies (pea looks: the
        pea itself)."""
        import pea_render as pr
        p = self.plant
        if p is None:
            return None
        g = dict(getattr(p, "genotype", None) or {})
        c = dict(cu.curio(g) or {"genes": {}})
        genes = dict(c.get("genes") or {})
        info = cu.registry().get(gid) or {}
        genes[gid] = ["m", "m", info.get("landmark"), None]
        c["genes"] = genes
        g["_curio"] = c
        # (masked in this plant: drawn on a plant where it shows)
        trs = dict(getattr(p, "traits", {}) or {})
        if m.get("rule") == "A" and not any(str(a) == "A" for a in (g.get("A") or ())):
            g["A"] = ("A", "a")
            trs["flower_color"] = "purple"
            self._preview_note = "with two copies, on a purple-flowered plant"
        elif m.get("rule") == "a" and any(str(a) == "A" for a in (g.get("A") or ())):
            g["A"] = ("a", "a")
            trs["flower_color"] = "white"
            self._preview_note = "with two copies, on a white-flowered plant"
        else:
            self._preview_note = "with two copies"
        tr = cu.render_traits(None, traits=trs, geno=g)
        if m["part"] == "pea":
            return pr.plant_image(tr, pr.variant_seed(getattr(p, "id", 0)), 1.0, size=150)
        if m["fx"].get("lethal"):
            return pr.plant_image(tr, pr.variant_seed(getattr(p, "id", 0)), 6.0, size=170)
        age = pr.model_age(6, 0.3) if m["part"] == "pod" else pr.model_age(5, 0.5)
        return pr.plant_image(tr, pr.variant_seed(getattr(p, "id", 0)), age, size=150)

    # ------------------------------------------------------------------
    def _draw_map(self):
        cv = self.cv
        cv.delete("all")
        ch = cu.chroms()
        longest = max(v[0] for v in ch.values())
        x0, x1 = 40, 860
        reg = cu.registry()
        mine = {}
        p = self.plant
        if p is not None and self._show_genes:
            c = cu.curio(getattr(p, "genotype", None))
            for gid, e in ((c or {}).get("genes") or {}).items():
                mine[gid] = cu.copies(e)
        new_gid = (self.last or {}).get("gene")
        for i, k in enumerate(sorted(ch)):
            length = ch[k][0]
            y = 20 + i * 29
            xe = x0 + (x1 - x0) * length / float(longest)
            fill, edge = CHROM_FILL[i % 7], CHROM_EDGE[i % 7]
            cv.create_text(x0 - 14, y, text=str(k), font=("Segoe UI", 11, "bold"), fill=INK)
            cv.create_rectangle(x0, y - 7, xe, y + 7, fill=fill, outline=edge, width=2)
            cen = x0 + (xe - x0) * ch[k][1]
            cv.create_oval(cen - 5, y - 6, cen + 5, y + 6, fill=edge, outline=edge)

            def X(mb, xe=xe, length=length):
                return x0 + (xe - x0) * float(mb) / float(length)
            for c_, mb, g in cu.mendel_loci():
                if c_ != k:
                    continue
                xx = X(mb)
                it = cv.create_line(xx, y - 10, xx, y + 10, fill="#6b5a44", width=3)
                tx = cv.create_text(xx, y - 16, text=g, font=("Segoe UI", 9, "bold"),
                                    fill="#6b5a44")
                for t in (it, tx):
                    cv.tag_bind(t, "<Enter>", lambda e, g=g, k=k, mb=mb: self.cv_tip.configure(
                        text=f"{g}: one of Mendel's genes, chromosome {k} at {mb:g} Mb."))
            for gid, info in reg.items():
                if int(info.get("chrom", 0) or 0) != k:
                    continue
                m = cu.MUT.get(info.get("mut"), cu.SILENT)
                xx = X(info.get("mb", 0))
                n = mine.get(gid, 0)
                col = PURPLE if n else ("#b9a8c8" if m["id"] != "silent" else "#c8c0b0")
                r = 6 if gid == new_gid else 5
                it = cv.create_oval(xx - r, y + 9 - r, xx + r, y + 9 + r,
                                    fill=(col if n else CARD), outline=col, width=2)
                tx = cv.create_text(xx + 12, y + 9, text=info.get("sym", "?"), anchor="w",
                                    font=("Segoe UI", 9, "bold" if gid == new_gid else "normal"),
                                    fill=(PURPLE if (n or gid == new_gid) else MUTED))
                if gid == new_gid:
                    cv.create_oval(xx - 9, y, xx + 9, y + 18, outline=RUST, width=2)

                def _desc(e, gid=gid, info=info, n=n):
                    m_, pos, lk = cu.describe_gene(gid, info)
                    h = ("silent (no visible effect)" if m_["id"] == "silent" else
                         f"{m_['name']}: {m_['what']} ({cu.INH_NAME[m_['inh']]})")
                    own = (f" This plant: {n} cop{'y' if n == 1 else 'ies'}."
                           if self._show_genes and p is not None else "")
                    # (second line kept short: it fits on one line)
                    try:
                        where = f"Chromosome {info.get('chrom')}, {float(info.get('mb')):g} Mb"
                        if info.get("landmark"):
                            d_ = abs(float(info["mb"]) - float(info["landmark_mb"]))
                            where += (f", {d_:.0f} Mb from Mendel's {info['landmark']} "
                                      f"(they recombine in about "
                                      f"{float(info.get('r', 0.5)) * 100:.0f} %)")
                        else:
                            where += ", inherited independently of Mendel's genes"
                    except Exception:
                        where = f"{pos}; {lk}"
                    self.cv_tip.configure(text=f"{info.get('sym')}: {h}.\n{where}.{own}")
                for t in (it, tx):
                    cv.tag_bind(t, "<Enter>", _desc)


def open_workshop(app):
    old = getattr(app, "_gene_workshop", None)
    try:
        if old is not None and old.win.winfo_exists():
            old.win.lift()
            old.refresh()
            return old
    except Exception:
        pass
    try:
        if getattr(app, "_plant_style", "grown_painted") == "classic":
            app._toast("Invented genes show only in the drawn plant styles "
                       "(View \u25b8 Plant style).", level="info")
    except Exception:
        pass
    return GeneWorkshop(app)
