"""One window for a plant: the Inspect window, the Trait Inheritance
Explorer (TIE) and the Genotype Viewer as tabs of a single window, switched
by tabs down its left side; an »X« tab at the bottom left closes it.

Each of the three is still built by its own code, as before — but into a
PlantPane instead of a window of its own. A PlantPane is a frame inside the
shared PlantWindow that answers the window calls those builders make
(title, geometry, withdraw, deiconify, protocol, attributes, ...) on behalf
of the shared window:

  * geometry("WxH+X+Y") sets the window's size for this tab (plus the tab
    bar); the window stays where it is once it is on screen,
  * withdraw / deiconify hide or show the whole window (deiconify also
    switches to this tab),
  * protocol("WM_DELETE_WINDOW", f) is called when the window is closed,
  * destroy() removes this tab's content (the window closes when nothing
    is left).
"""

import os
import re
import tkinter as tk

_APP = None
_HOST = None

BG = "#f5f0e6"
BAR = "#e8e0cf"
BAR_ON = "#f5f0e6"
INK = "#3b2a1a"
MUTED = "#7a6a55"
ACCENT = "#8a7a52"

# the tabs: rounded cards, a little narrower than the bar used to be
TAB_PADX = 4          # space beside the widest label
TAB_PADY = 7
TAB_RADIUS = 10
TAB_GAP = 4           # around each card
TAB = "#ddd4bf"       # a tab not in front (a shade darker than the bar)
PAGE_EDGE = "#b8aa8a" # the page's left edge (and the outline of the tab in front)
TAB_HOVER = "#d1c6ac"

# (key, label, icon file, opens it when it is not there yet)
TABS = [
    ("inspect", "Inspect", "inspect.png", lambda app: app._on_inspect_unified()),
    ("tie", "TIE", "TIE.png", lambda app: app._open_tie_for_selected()),
    ("genotype", "Genotype", "genetics.png", lambda app: app._on_genetics()),
    # (a Curiosity Garden's Gene Workshop: greyed out anywhere else)
    ("workshop", "Workshop", "\u2726", lambda app: app._open_gene_workshop()),
]
WORKSHOP_INK = "#5a3478"
GREYED = "#a89c84"


def install(app):
    global _APP
    _APP = app


def _scale(n):
    try:
        import sys
        m = sys.modules.get("__main__")
        f = getattr(m, "_uf", None)
        if callable(f):
            return f(n)
    except Exception:
        pass
    return n


def host(create=True):
    """The shared window (made when first needed)."""
    global _HOST
    try:
        if _HOST is not None and _HOST.winfo_exists():
            return _HOST
    except Exception:
        pass
    _HOST = None
    if create and _APP is not None:
        _HOST = PlantWindow(_APP)
    return _HOST


class PlantWindow(tk.Toplevel):
    def __init__(self, app):
        tk.Toplevel.__init__(self, app.root)
        self.withdraw()
        self.app = app
        self.configure(bg=BG)
        self.panes = {}
        self.active = None
        self._placed = False
        self._closing = False
        self._icons = {}
        self.title("Plant")
        try:
            self._forward = app._forward_hotkeys
            app._forward_hotkeys(self)          # the garden's shortcuts work here too
        except Exception:
            pass
        self.bar = tk.Frame(self, bg=BAR)
        self.bar.pack(side="left", fill="y")
        self.content = tk.Frame(self, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        # Close first, at the top; then the three tabs — each a little
        # card with rounded corners, all as wide as the widest
        self.close_tab = self._make_tab("close", "Close", None, text_icon="\u2715")
        self.tabs = {}
        for key, label, icon, _open in TABS:
            if icon.endswith(".png"):
                self.tabs[key] = self._make_tab(key, label, icon)
            else:
                self.tabs[key] = self._make_tab(key, label, None, text_icon=icon)
        tw = max(t._content_w for t in [self.close_tab] + list(self.tabs.values()))
        tw += 2 * _scale(TAB_PADX)
        for t in [self.close_tab] + list(self.tabs.values()):
            t._finish(tw)
        # The page's left edge: a thin line down the bar's right side; the
        # tabs stick out of it like index tabs (rounded on the left only),
        # and the one in front opens into the page (no line there).
        self._edge = tk.Frame(self.bar, bg=PAGE_EDGE, width=1)
        self._edge.place(relx=1.0, x=-1, y=0, relheight=1.0, width=1)
        self.close_tab.pack(side="top", anchor="e", padx=(TAB_GAP, 0), pady=(TAB_GAP + 6, 0))
        # (a little more room after Close)
        tk.Frame(self.bar, bg=BAR, height=TAB_GAP * 3).pack(side="top")
        self._layout_tabs()
        self.after(700, self._tick)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self._publish()

    # ---- the tab bar -------------------------------------------------------
    def _make_tab(self, key, label, icon, text_icon=None):
        """A tab: a canvas showing a rounded card (drawn smoothly with PIL)
        with the icon and the label on it. _finish(width) gives all tabs
        the same width once they are all made."""
        import tkinter.font as tkfont
        c = tk.Canvas(self.bar, bg=BAR, highlightthickness=0, bd=0, cursor="hand2")
        img = None
        if icon:
            # the same picture, at the same size, as on the main window's buttons
            try:
                import icon_loader
                p = os.path.join(icon_loader.ICONS_DIR, icon)
                img = tk.PhotoImage(file=p, master=self)
                self._icons[key] = img
            except Exception:
                img = None
        f_lab = tkfont.Font(family="Segoe UI", size=11, weight="bold")
        f_ico = tkfont.Font(family="Segoe UI", size=(22 if text_icon == "\u2726" else 15),
                            weight="bold")
        if img is not None:
            iw, ih = img.width(), img.height()
        elif text_icon:
            iw, ih = f_ico.measure(text_icon), f_ico.metrics("linespace")
        else:
            iw, ih = 0, 0
        lw, lh = f_lab.measure(label), f_lab.metrics("linespace")
        c._content_w = max(iw, lw)
        pady = _scale(TAB_PADY)
        c._h = pady + ih + _scale(2) + lh + pady
        c._fill = None
        c._bgs = {}

        def _finish(w, c=c):
            c._tw = w
            c.configure(width=w, height=c._h)
            c.create_image(0, 0, anchor="nw", tags="bg")
            if img is not None:
                c.create_image(w // 2, pady, image=img, anchor="n")
            elif text_icon:
                c.create_text(w // 2, pady, text=text_icon, font=f_ico, fill=INK, anchor="n",
                              tags="ico")
            c.create_text(w // 2, pady + ih + _scale(2), text=label, font=f_lab, fill=INK,
                          anchor="n", tags="lab")
            self._paint(c, TAB)
        c._finish = _finish

        def _click(e=None, k=key):
            self.close() if k == "close" else self.open_tab(k)

        def _hover(on, w=c, k=key):
            if k == self.active:
                return
            self._paint(w, TAB_HOVER if on else TAB)
        c.bind("<Button-1>", _click)
        c.bind("<Enter>", lambda e, w_=c: _hover(True, w_))
        c.bind("<Leave>", lambda e, w_=c: _hover(False, w_))
        return c

    @staticmethod
    def _tab_image(w, h, fill, edge, master):
        """An index tab: rounded on the left, straight on the right where it
        meets the page. `edge` given: the tab in front — outlined on top,
        left and bottom, open to the page on the right; otherwise the
        page's edge line runs down its right side."""
        from PIL import Image, ImageDraw, ImageTk
        S = 4
        r = _scale(TAB_RADIUS) * S
        W, H = w * S, h * S
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        lw = S                                       # 1 px lines
        if edge:
            # drawn wider than the tab and cut: no right side, no corners there
            d.rounded_rectangle((lw // 2, lw // 2, W + r + lw, H - 1 - lw // 2),
                                radius=r, fill=fill, outline=edge, width=lw)
        else:
            d.rounded_rectangle((0, 0, W + r, H - 1), radius=r, fill=fill)
            d.rectangle((W - lw, 0, W - 1, H - 1), fill=PAGE_EDGE)
        return ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS), master=master)

    @classmethod
    def _paint(cls, w, bg, edge=None):
        """The card's colour (and an outline for the tab in front)."""
        try:
            if not hasattr(w, "_bgs"):
                return
            key = (bg, edge)
            if getattr(w, "_fill", None) == key:
                return
            img = w._bgs.get(key)
            if img is None:
                img = w._bgs[key] = cls._tab_image(w._tw, w._h, bg, edge, w)
            w.itemconfigure("bg", image=img)
            w._fill = key
        except Exception:
            pass

    def _allowed(self, key):
        try:
            if key == "tie":
                return bool(self.app._tie_allowed())
            if key == "genotype":
                return bool(self.app._genotype_allowed())
        except Exception:
            return True
        return True

    def _layout_tabs(self):
        """Which tabs there are (TIE only where it is allowed — in the
        tutorial from part 5 on), and which one is in front. The tabs are
        only re-packed when that set changes (no flicker; and a glow lying
        on a tab stays where it is)."""
        want = tuple(k for k, _l, _i, _o in TABS if self._allowed(k))
        if want != getattr(self, "_shown_tabs", None):
            for key, _l, _i, _o in TABS:
                self.tabs[key].pack_forget()
            for key in want:
                self.tabs[key].pack(side="top", anchor="e", padx=(TAB_GAP, 0),
                                    pady=(TAB_GAP, 0))
            self._shown_tabs = want
        for key, _l, _i, _o in TABS:
            t = self.tabs[key]
            if key == self.active:
                self._paint(t, BAR_ON, PAGE_EDGE)   # in front: part of the page
            else:
                self._paint(t, TAB)
        # the Gene Workshop: only in a Curiosity Garden (greyed out elsewhere)
        try:
            on = bool(getattr(self.app, "_curiosity", False))
            t = self.tabs["workshop"]
            if getattr(t, "_on", None) != on:
                t._on = on
                t.itemconfigure("ico", fill=WORKSHOP_INK if on else GREYED)
                t.itemconfigure("lab", fill=INK if on else GREYED)
                t.configure(cursor="hand2" if on else "arrow")
        except Exception:
            pass

    def _tick(self):
        """Every so often: the TIE tab appears as soon as it is allowed
        (the tutorial's part 5 may allow it while the window is open)."""
        try:
            if not self.winfo_exists():
                return
            want = tuple(k for k, _l, _i, _o in TABS if self._allowed(k))
            if (want != getattr(self, "_shown_tabs", None)
                    or getattr(self.tabs.get("workshop"), "_on", None)
                    != bool(getattr(self.app, "_curiosity", False))):
                self._layout_tabs()
        except Exception:
            return
        self.after(700, self._tick)

    def _publish(self):
        """The tutorial's glow targets: the tabs stand in for the old
        buttons that linked the windows."""
        a = self.app
        a._inspector_genotype_btn = self.tabs["genotype"]
        a._inspector_tie_btn = self.tabs["tie"]
        a._inspector_close_btn = self.close_tab

    def open_tab(self, key):
        p = self.panes.get(key)
        try:
            alive = p is not None and p.winfo_exists()
        except Exception:
            alive = False
        if alive:
            self.show(key)
            return
        for k, _l, _i, opener in TABS:
            if k == key:
                try:
                    opener(self.app)
                except Exception:
                    import logging
                    logging.error("Opening the %s tab failed", key, exc_info=True)

    # ---- panes ---------------------------------------------------------------
    def attach(self, key, pane):
        """A tab's (new) content. It comes to the front if it was asked for,
        or if it replaces the content that was in front; content rebuilt in
        the background (the Genotype Viewer following the selected plant
        while another tab is shown) stays behind."""
        old = self.panes.get(key)
        was_front = self.active == key
        if old is not None and old is not pane:
            try:
                if old.winfo_exists():
                    old._detaching = True
                    old.destroy()
            except Exception:
                pass
        self.panes[key] = pane
        quiet = bool(getattr(self.app, "_pw_quiet", False))
        if was_front:
            self.active = None                 # (so that show() puts the new one in)
        pane._want_show = was_front or not quiet or self.active is None

    def detach(self, pane):
        if getattr(pane, "_detaching", False):
            # replaced by new content for the same tab (see attach)
            try:
                pane.pack_forget()
            except Exception:
                pass
            return
        for k, p in list(self.panes.items()):
            if p is pane:
                del self.panes[k]
                if self.active == k:
                    self.active = None
                    try:
                        pane.pack_forget()
                    except Exception:
                        pass
                    if not self._closing:
                        self.after_idle(self._after_detach)

    def _after_detach(self):
        if self._closing:
            return
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        if self.active is not None:
            return
        for k, _l, _i, _o in TABS:
            p = self.panes.get(k)
            if p is not None:
                self.show(k)
                return
        self.destroy()                        # nothing left to show

    def lift(self, *a):
        """Raise the window. When it raises itself (a refresh, a pane
        shown) rather than being clicked, a questionnaire, congratulation or
        other on-top dialog that is open stays in front of it."""
        try:
            tk.Toplevel.lift(self, *a)
        except Exception:
            return
        if getattr(self, "_user_raise", False):
            return
        try:
            self.after_idle(self._dialogs_back_on_top)
        except Exception:
            pass

    tkraise = lift

    def _dialogs_back_on_top(self):
        try:
            root = self._root()
            names = root.tk.splitlist(root.tk.call("wm", "stackorder", "."))
        except Exception:
            return
        for n in names:
            try:
                w = root.nametowidget(n)
            except Exception:
                continue
            if (not isinstance(w, tk.Toplevel) or isinstance(w, PlantWindow)
                    or getattr(w, "_tool_window", False)):
                continue
            try:
                if (int(w.wm_overrideredirect() or 0) or not w.winfo_viewable()
                        or not int(w.attributes("-topmost"))):
                    continue
                w.lift()
            except Exception:
                pass

    def show(self, key):
        p = self.panes.get(key)
        if p is None:
            return
        if self.active != key:
            cur = self.panes.get(self.active) if self.active else None
            if cur is not None:
                try:
                    cur.pack_forget()
                except Exception:
                    pass
            p.pack(fill="both", expand=True)
            self.active = key
        self._layout_tabs()
        self._apply_size(p)
        try:
            self.title(p._title or "Plant")
        except Exception:
            pass
        # Plant Roulette only: the window appears calmly right of plant X: it
        # stays invisible until its content has settled its
        # size, then is placed there and shown — no appearing elsewhere
        # first, no jump. (Once open, it stays where the player puts it.)
        try:
            import missions as _ms
            if (self.state() == "withdrawn"
                    and _ms.roulette_window_spot(self, placed=False) is not None):
                self._placed = True
                try:
                    self.attributes("-alpha", 0.0)
                except Exception:
                    pass
                self.deiconify()
                self._roulette_reveal_job = getattr(self, "_roulette_reveal_job", 0) + 1
                job = self._roulette_reveal_job

                def _reveal():
                    if job != getattr(self, "_roulette_reveal_job", 0):
                        return
                    try:
                        spot = _ms.roulette_window_spot(self, placed=False)
                        if spot is not None:
                            self.geometry(f"+{spot[0]}+{spot[1]}")
                        self.update_idletasks()
                    except Exception:
                        pass
                    try:
                        self.attributes("-alpha", 1.0)
                        self.lift()
                    except Exception:
                        pass
                self.after(600, _reveal)
                return
        except Exception:
            pass
        if not self._placed:
            self._place_first(p)
        if self.state() == "withdrawn":
            self.deiconify()
        try:
            self.lift()
        except Exception:
            pass
        # Plant Roulette: the window opens to the right of plant X, never
        # over it (see missions.roulette_window_spot)
        try:
            import missions as _ms
            for ms_ in (80, 500, 1500):             # (the TIE settles its size late)
                self.after(ms_, lambda: _ms.keep_roulette_plant_visible(self))
        except Exception:
            pass

    def _bar_w(self):
        try:
            self.bar.update_idletasks()
            return max(self.bar.winfo_reqwidth(), _scale(84))
        except Exception:
            return _scale(84)

    def _apply_size(self, p):
        try:
            w, h = p._want_size or (p.winfo_reqwidth(), p.winfo_reqheight())
        except Exception:
            return
        if w <= 1 or h <= 1:
            try:
                p.update_idletasks()
                w, h = p.winfo_reqwidth(), p.winfo_reqheight()
            except Exception:
                return
        try:
            if self.state() == "zoomed":          # (the TIE may have maximised it)
                self.state("normal")
        except Exception:
            pass
        W = int(w) + self._bar_w()
        try:
            self.bar.update_idletasks()
            H = max(int(h), self.bar.winfo_reqheight())
        except Exception:
            H = int(h)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        W, H = min(W, sw), min(H, sh - 40)
        if self._placed:
            x, y = self.winfo_x(), self.winfo_y()
            # keep it on the screen
            x = max(0, min(x, sw - W))
            y = max(0, min(y, sh - H - 40))
            self.geometry(f"{W}x{H}+{x}+{y}")
        else:
            self.geometry(f"{W}x{H}")

    def _place_first(self, p):
        try:
            self.update_idletasks()
            W, H = self.winfo_reqwidth(), self.winfo_reqheight()
            try:
                W = max(W, int(self.geometry().split("x")[0]))
                H = max(H, int(self.geometry().split("x")[1].split("+")[0]))
            except Exception:
                pass
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            if p._want_pos is not None:
                x, y = p._want_pos
                x -= self._bar_w()
            else:
                x, y = (sw - W) // 2, (sh - H) // 2 - 20
            x = max(0, min(int(x), sw - W))
            y = max(0, min(int(y), sh - H - 40))
            self.geometry(f"+{x}+{y}")
            self._placed = True
        except Exception:
            self._placed = True

    def pane_resized(self, pane):
        if self.panes.get(self.active) is pane:
            self._apply_size(pane)

    def close(self):
        """The »X«: everything closes (each tab's own close handling runs)."""
        if self._closing:
            return
        self._closing = True
        for k, p in list(self.panes.items()):
            try:
                if not p.winfo_exists():
                    continue
                f = p._protocols.get("WM_DELETE_WINDOW")
                if f:
                    f()
                if p.winfo_exists():
                    p.destroy()
            except Exception:
                pass
        self.panes.clear()
        try:
            self.destroy()
        except Exception:
            pass


_GEOM = re.compile(r"^(?:(\d+)x(\d+))?(?:([+-]-?\d+)([+-]-?\d+))?$")


class PlantPane(tk.Frame):
    """A tab's content, standing in for the window it used to have."""

    def __init__(self, master=None, key="pane", cnf=None, **kw):
        h = host(create=True)
        tk.Frame.__init__(self, h.content, bg=kw.pop("bg", BG), **kw)
        self._host = h
        self._key = key
        self._title = ""
        self._protocols = {}
        self._want_size = None
        self._want_pos = None
        self._hold = False            # withdraw() before it was shown
        self._detaching = False
        self._want_show = True
        h.attach(key, self)
        self.after_idle(self._first_show)

    def _first_show(self):
        try:
            if (self.winfo_exists() and not self._hold and self._want_show
                    and self._host.panes.get(self._key) is self):
                self._host.show(self._key)
        except Exception:
            pass

    def _is_active(self):
        try:
            return self._host.active == self._key and self._host.panes.get(self._key) is self
        except Exception:
            return False

    # ---- window calls, answered for the shared window -------------------------
    def title(self, s=None):
        if s is None:
            return self._title
        self._title = str(s)
        if self._is_active():
            try:
                self._host.title(self._title)
            except Exception:
                pass
    wm_title = title

    def geometry(self, g=None):
        h = self._host
        if g is None:
            try:
                bw = h._bar_w()
                if self._is_active():
                    return f"{max(1, h.winfo_width() - bw)}x{h.winfo_height()}+{h.winfo_x() + bw}+{h.winfo_y()}"
                w, hh = self._want_size or (self.winfo_reqwidth(), self.winfo_reqheight())
                return f"{w}x{hh}+{h.winfo_x() + bw}+{h.winfo_y()}"
            except Exception:
                return "1x1+0+0"
        m = _GEOM.match(str(g).strip())
        if not m:
            return ""
        if m.group(1):
            self._want_size = (int(m.group(1)), int(m.group(2)))
        if m.group(3):
            try:
                self._want_pos = (int(m.group(3).replace("+-", "-")), int(m.group(4).replace("+-", "-")))
            except Exception:
                pass
        if self._is_active():
            h.pane_resized(self)
        return ""
    wm_geometry = geometry

    def withdraw(self):
        if self._is_active():
            try:
                self._host.withdraw()
            except Exception:
                pass
        else:
            self._hold = True
    wm_withdraw = withdraw

    def deiconify(self):
        self._hold = False
        try:
            self._host.show(self._key)
            self._host.deiconify()
        except Exception:
            pass
    wm_deiconify = deiconify

    def iconify(self):
        try:
            self._host.iconify()
        except Exception:
            pass
    wm_iconify = iconify

    def state(self, newstate=None):
        if newstate is None:
            if not self._is_active():
                return "withdrawn"
            try:
                return self._host.state()
            except Exception:
                return "normal"
        if newstate == "withdrawn":
            self.withdraw()
        elif newstate == "normal":
            self.deiconify()
        else:
            try:
                self._host.state(newstate)
            except Exception:
                pass
        return ""
    wm_state = state

    def attributes(self, *args):
        # transparency and window type belong to the shared window, which
        # the other tabs share: only "-topmost" is passed on
        if not args:
            return ""
        if len(args) == 1:
            try:
                return self._host.attributes(*args)
            except Exception:
                return ""
        it = iter(args)
        for name, val in zip(it, it):
            if str(name) in ("-topmost",):
                try:
                    self._host.attributes(name, val)
                except Exception:
                    pass
        return ""
    wm_attributes = attributes

    def protocol(self, name=None, func=None):
        if name is None:
            return tuple(self._protocols)
        if func is None:
            return self._protocols.get(name, "")
        self._protocols[name] = func
        return ""
    wm_protocol = protocol

    def resizable(self, *a):
        return (True, True) if not a else ""
    wm_resizable = resizable

    def minsize(self, *a):
        return (1, 1) if not a else ""
    wm_minsize = minsize

    def maxsize(self, *a):
        return (10000, 10000) if not a else ""
    wm_maxsize = maxsize

    def transient(self, *a):
        return ""
    wm_transient = transient

    def overrideredirect(self, *a):
        return False if not a else ""
    wm_overrideredirect = overrideredirect

    def iconphoto(self, *a):
        return ""
    wm_iconphoto = iconphoto

    def iconbitmap(self, *a):
        return ""
    wm_iconbitmap = iconbitmap

    def lift(self, *a):
        try:
            self._host.lift()
        except Exception:
            pass
    tkraise = lift

    def focus_force(self):
        try:
            if self._is_active():
                self._host.focus_force()
                tk.Frame.focus_set(self)
        except Exception:
            pass

    def destroy(self):
        try:
            self._host.detach(self)
        except Exception:
            pass
        tk.Frame.destroy(self)
