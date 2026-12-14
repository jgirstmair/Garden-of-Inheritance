"""
Mendelian Law Unlock Wizard

A step-by-step dialog that guides the player through specifying which traits
demonstrate a Mendelian law, then validates their claim against the archive.

Usage:
    from mendelian_law_wizard import MendelianLawWizard
    MendelianLawWizard(parent_window, app)
"""

import tkinter as tk
from tkinter import ttk
import platform


class MendelianLawWizard(tk.Toplevel):
    """
    Step-by-step wizard for unlocking Mendelian laws.

    Page 1 – Law selection: three large radio-card buttons, each showing the
              law name and a short description.
    Page 2 – Trait selection: the player picks a dominant/recessive value icon
              for each trait pair required by the chosen law.

    After confirming selections the wizard calls test_mendelian_laws and checks
    whether the player's chosen trait(s) match the detected evidence.
    """

    # ── colour palette — inspired by Mendel's handwritten notebook ───────────
    # Warm aged parchment background, sepia ink, rust/terracotta accent.
    BG            = "#F2E6C8"   # aged parchment
    BG_CARD       = "#FAF4E0"   # lighter cream for cards
    BG_CARD_SEL   = "#E8D9B0"   # slightly darker parchment for selected card
    BORDER        = "#5C3D1E"   # dark sepia ink
    BORDER_LIGHT  = "#B89B72"   # warm medium brown
    ACCENT        = "#7D3C1A"   # terracotta / rust (replaces generic green)
    GOLD          = "#A07830"   # warm amber
    GOLD_LIGHT    = "#F5E8C0"   # pale warm cream
    SILVER        = "#7A6850"   # muted warm brown (replaces cold grey)
    SILVER_LIGHT  = "#EDE4D0"   # light warm beige
    TEXT_DARK     = "#2D1A0A"   # near-black sepia ink
    TEXT_MUTED    = "#7A6040"   # faded sepia
    BTN_BG        = "#E8D9B8"   # warm parchment button
    BTN_ACTIVE    = "#D8C8A0"   # slightly darker on hover
    BTN_PRIMARY   = "#7D3C1A"   # terracotta primary action
    BTN_PRIMARY_FG= "#FAF4E0"   # cream text on primary button

    FONT          = ("Segoe UI", 11)
    FONT_BOLD     = ("Segoe UI", 11, "bold")
    FONT_HEADING  = ("Segoe UI", 12, "bold")
    FONT_TITLE    = ("Segoe UI", 14, "bold")
    FONT_SMALL    = ("Segoe UI", 11)
    FONT_TINY     = ("Segoe UI", 10)

    # ── law definitions ───────────────────────────────────────────────────────
    LAWS = [
        {
            "num": 1,
            "name": "Law of Dominance",
            "pairs_needed": 1,
            "pair_label": ["Trait pair"],
            "desc": (
                "When two true-breeding plants with contrasting traits are crossed, "
                "all F1 offspring show only one trait — the dominant one. The other "
                "trait (recessive) seems to vanish but is still carried silently."
            ),
        },
        {
            "num": 2,
            "name": "Law of Segregation",
            "pairs_needed": 1,
            "pair_label": ["Trait pair"],
            "desc": (
                "Each plant carries two alleles per trait. These separate during "
                "gamete formation. In F2 offspring (after F1 self-pollination) the "
                "recessive trait reappears — about 1 in 4 plants shows it (~3:1 ratio)."
            ),
        },
        {
            "num": 3,
            "name": "Law of Independent Assortment",
            "pairs_needed": 2,
            "pair_label": ["First trait pair", "Second trait pair"],
            "desc": (
                "Alleles for different traits segregate independently. Crossing "
                "F1 dihybrids produces four phenotype combinations in F2 offspring "
                "at an approximately 9:3:3:1 ratio."
            ),
        },
    ]

    # ── observable traits (key, label, dominant value, recessive value) ───────
    TRAITS = [
        ("flower_color",    "Flower\nColor",    "purple",   "white"),
        ("flower_position", "Flower\nPosition", "axial",    "terminal"),
        ("pod_color",       "Pod\nColor",       "green",    "yellow"),
        ("pod_shape",       "Pod\nShape",       "inflated", "constricted"),
        ("seed_color",      "Seed\nColor",      "yellow",   "green"),
        ("seed_shape",      "Seed\nShape",      "round",    "wrinkled"),
        ("plant_height",    "Plant\nHeight",    "tall",     "short"),
    ]

    # ── how each trait value is displayed ────────────────────────────────────
    VALUE_LABELS = {
        "purple":       "Purple",
        "white":        "White",
        "axial":        "Axial",
        "terminal":     "Terminal",
        "green":        "Green",
        "yellow":       "Yellow",
        "inflated":     "Inflated",
        "constricted":  "Constricted",
        "round":        "Round",
        "wrinkled":     "Wrinkled",
        "tall":         "Tall",
        "short":        "Dwarf",
    }

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app   = app
        self._imgs = {}          # keep PhotoImage references alive

        # ── macOS compatibility ──────────────────────────────────────────────
        self._is_mac = (platform.system() == "Darwin")
        self._wiz_style = ttk.Style(self)
        if self._is_mac:
            try:
                self._wiz_style.theme_use("clam")
            except tk.TclError:
                pass
        # Neutral parchment button
        self._wiz_style.configure("Wiz.TButton",
            padding=(14, 6), foreground=self.TEXT_DARK, background=self.BTN_BG)
        self._wiz_style.map("Wiz.TButton",
            foreground=[("active", self.TEXT_DARK)],
            background=[("active", self.BTN_ACTIVE)])
        # Primary terracotta action button
        self._wiz_style.configure("Wiz.Primary.TButton",
            padding=(14, 6), foreground=self.BTN_PRIMARY_FG, background=self.BTN_PRIMARY)
        self._wiz_style.map("Wiz.Primary.TButton",
            foreground=[("active", self.BTN_PRIMARY_FG), ("disabled", "#8a6050")],
            background=[("active", "#5C2810"), ("disabled", "#6a4030")])
        # Success green
        self._wiz_style.configure("Wiz.Success.TButton",
            padding=(14, 6), foreground="#FFFFFF", background="#3AB050")
        self._wiz_style.map("Wiz.Success.TButton",
            foreground=[("active", "#FFFFFF")],
            background=[("active", "#2A8040")])
        # Danger red
        self._wiz_style.configure("Wiz.Danger.TButton",
            padding=(14, 6), foreground="#FFFFFF", background="#D04040")
        self._wiz_style.map("Wiz.Danger.TButton",
            foreground=[("active", "#FFFFFF")],
            background=[("active", "#A02020")])

        self.title("Mendelian Law Discovery")
        self.resizable(False, False)
        self.configure(bg=self.BG)

        # ── runtime state ────────────────────────────────────────────────────
        self._law_var  = tk.IntVar(value=1)   # selected law number (1/2/3)
        # selections[pair_idx] = {"dominant": (trait_key, value) | None,
        #                         "recessive": (trait_key, value) | None}
        self._sels = [{"dominant": None, "recessive": None},
                      {"dominant": None, "recessive": None}]
        self._mode     = "dominant"  # which slot the next click fills
        self._pair_idx = 0           # which pair (Law 3 only)

        # ── revealed-genotype notice ─────────────────────────────────────────
        # Packed BEFORE the two page frames below (and outside the
        # page-swap machinery in _show_page, so it's never pack_forget()'d)
        # — stays visible across both Page 1 and Page 2 rather than only
        # surfacing as a result message after the player has already
        # picked a law, picked traits, and hit submit. _on_unlock's
        # own genotype-revealed guard still runs at submit time too (see
        # its own comment) — that's the actual gate; this is just making
        # the same fact visible from the moment the wizard opens, instead
        # of a surprise at the very end of a flow the player had no way
        # to know was already pointless.
        if getattr(self.app, "_genotype_revealed", False):
            notice = tk.Frame(self, bg="#D04040", pady=8)
            notice.pack(fill="x", side="top")
            tk.Label(
                notice,
                text=("Genotype already revealed — Mendelian "
                      "laws can no longer be unlocked."),
                font=self.FONT_BOLD, bg="#D04040", fg="white",
                wraplength=760, justify="center",
            ).pack()

        # ── pages (Frames, only one shown at a time) ─────────────────────────
        self._page1 = tk.Frame(self, bg=self.BG)
        self._page2 = tk.Frame(self, bg=self.BG)
        self._build_page1()
        self._build_page2()
        self._show_page(1)

        # ── centre on parent ─────────────────────────────────────────────────
        self.update_idletasks()
        W, H = 820, 740
        # Page 1's law cards got noticeably taller once their fonts were
        # scaled up 1.5x — rather than guess a fixed pixel bump (which
        # would need re-guessing again if the content ever changes),
        # measure both pages' actual required height directly and grow
        # the fixed window to fit whichever is taller, so nothing clips.
        try:
            content_h = max(self._page1.winfo_reqheight(), self._page2.winfo_reqheight())
            H = max(H, content_h + 40)
        except Exception:
            pass
        if getattr(self.app, "_genotype_revealed", False):
            # Extra room for the notice banner above — otherwise it just
            # eats into the same fixed height the page content already
            # needed, cramping page 2's trait-selection area in
            # particular.
            H += 60
        px = parent.winfo_rootx() + max(0, (parent.winfo_width()  - W) // 2)
        py = parent.winfo_rooty() + max(0, (parent.winfo_height() - H) // 2)
        self.geometry(f"{W}x{H}+{px}+{py}")
        self.transient(parent)
        self.grab_set()

    # ── page helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _autowrap(label, container, margin=40, min_w=200, use_window=False):
        """Lets `label` use the full width available in `container`: its
        wraplength follows the container's width instead of a fixed
        number, so text only wraps when it genuinely runs out of room.
        use_window=True measures the whole window instead — needed when the
        container's own width comes from the label (the result banner):
        otherwise every narrower wrap made the container narrower, which
        wrapped the text narrower again, until it was squeezed to min_w."""
        src = label.winfo_toplevel() if use_window else container

        def _upd(event=None):
            try:
                if not label.winfo_exists():
                    return
                w = src.winfo_width()
                if use_window:
                    # the window may not be laid out yet: use the widest
                    # size we know (never wrap narrower than the screen allows)
                    w = max(w, src.winfo_reqwidth())
                    if w <= 1:
                        w = min(900, label.winfo_screenwidth())
                    # Text that fits on its lines is never wrapped at all
                    # (wraplength 0) — only a truly too-long line wraps.
                    import tkinter.font as _tkf
                    f = _tkf.Font(font=label.cget("font"))
                    longest = max((f.measure(ln) for ln in str(label.cget("text")).split("\n")),
                                  default=0)
                    avail = max(min_w, w - margin)
                    label.configure(wraplength=0 if longest <= avail else avail)
                elif w > 1:
                    label.configure(wraplength=max(min_w, w - margin))
            except Exception:
                pass
        src.bind("<Configure>", _upd, add="+")
        _upd()
        label.after(50, _upd)

    def _show_page(self, n):
        self._page1.pack_forget()
        self._page2.pack_forget()
        if n == 1:
            self._page1.pack(fill="both", expand=True)
        else:
            self._page2.pack(fill="both", expand=True)
            self._refresh_page2()

    # =========================================================================
    # Page 1 – Law selection
    # =========================================================================

    def _build_page1(self):
        p = self._page1

        # Page 1 specifically uses its own 1.35x-scaled font sizes rather
        # than the shared FONT_*/self.FONT constants directly — those
        # are also used on Page 2, which wasn't asked for here, so
        # scaling them at the class level would've enlarged text there
        # too. _make_law_card (below) is only ever called from this one
        # page, so its fonts are scaled the same way, right there.
        font_title_p1   = (self.FONT_TITLE[0], int(round(self.FONT_TITLE[1] * 1.35)), self.FONT_TITLE[2])
        font_heading_p1 = (self.FONT_HEADING[0], int(round(self.FONT_HEADING[1] * 1.35)), self.FONT_HEADING[2])
        font_bold_p1    = (self.FONT_BOLD[0], int(round(self.FONT_BOLD[1] * 1.35)), self.FONT_BOLD[2])

        # title bar
        hdr = tk.Frame(p, bg=self.ACCENT, pady=10)
        hdr.pack(fill="x")
        tk.Label(hdr, text="Mendelian Law Discovery",
                 font=font_title_p1, bg=self.ACCENT, fg="white").pack()

        tk.Label(p, text="Which Mendelian law would you like to test?",
                 font=font_heading_p1, bg=self.BG, fg=self.TEXT_DARK
                 ).pack(pady=(14, 6), padx=20, anchor="w")

        # cards for each law
        cards_frame = tk.Frame(p, bg=self.BG)
        cards_frame.pack(fill="x", padx=20)
        self._p1_cards = []
        for law in self.LAWS:
            self._p1_cards.append(
                self._make_law_card(cards_frame, law))

        self._refresh_law_cards()

        # separator
        tk.Frame(p, height=1, bg=self.BORDER_LIGHT).pack(fill="x", padx=20, pady=(14, 0))

        # navigation
        nav = tk.Frame(p, bg=self.BG)
        nav.pack(fill="x", padx=20, pady=14)
        if self._is_mac:
            ttk.Button(nav, text="Cancel", style="Wiz.TButton",
                       command=self.destroy).pack(side="right", padx=(8, 0))
            ttk.Button(nav, text="Next  \u2192", style="Wiz.Primary.TButton",
                       command=lambda: self._show_page(2)).pack(side="right")
        else:
            tk.Button(nav, text="Cancel",
                      font=font_bold_p1, bg=self.BTN_BG,
                      activebackground=self.BTN_ACTIVE,
                      relief="flat", bd=0, padx=14, pady=6,
                      command=self.destroy).pack(side="right", padx=(8, 0))
            tk.Button(nav, text="Next  \u2192",
                      font=font_bold_p1,
                      bg=self.BTN_PRIMARY, fg=self.BTN_PRIMARY_FG,
                      activebackground="#5C2810",
                      activeforeground="white",
                      relief="flat", bd=0, padx=14, pady=6,
                      command=lambda: self._show_page(2)).pack(side="right")

    def _make_law_card(self, parent, law):
        """Create a clickable card for one law. Returns the outer frame."""
        # 1.35x-scaled versions of FONT_HEADING/FONT, same reasoning as
        # _build_page1 above (this is only ever called from there).
        font_heading_p1 = (self.FONT_HEADING[0], int(round(self.FONT_HEADING[1] * 1.35)), self.FONT_HEADING[2])
        font_body_p1    = (self.FONT[0], int(round(self.FONT[1] * 1.35)))

        outer = tk.Frame(parent, bg=self.BG, pady=4)
        outer.pack(fill="x")

        card = tk.Frame(outer, bg=self.BG_CARD, padx=12, pady=10,
                        highlightthickness=2)
        card.pack(fill="x")

        row = tk.Frame(card, bg=self.BG_CARD)
        row.pack(fill="x")

        rb = tk.Radiobutton(row, variable=self._law_var, value=law["num"],
                            bg=self.BG_CARD, activebackground=self.BG_CARD,
                            command=self._refresh_law_cards)
        rb.pack(side="left")

        name_lbl = tk.Label(row, text=law["name"],
                            font=font_heading_p1, bg=self.BG_CARD,
                            fg=self.TEXT_DARK, cursor="hand2")
        name_lbl.pack(side="left")

        desc_lbl = tk.Label(card, text=law["desc"],
                            font=font_body_p1, bg=self.BG_CARD,
                            fg=self.TEXT_MUTED, wraplength=480,
                            justify="left", anchor="w")
        desc_lbl.pack(fill="x", pady=(4, 0))
        self._autowrap(desc_lbl, card, margin=40)

        # clicking anywhere on card selects the radio
        for w in (card, row, name_lbl, desc_lbl):
            w.bind("<Button-1>", lambda e, n=law["num"]: self._select_law(n))

        return (card, law["num"])

    def _select_law(self, num):
        self._law_var.set(num)
        self._refresh_law_cards()

    def _refresh_law_cards(self):
        sel = self._law_var.get()
        for card, num in self._p1_cards:
            if num == sel:
                card.configure(
                    highlightbackground=self.ACCENT,
                    bg=self.BG_CARD_SEL)
                for w in card.winfo_children():
                    try:
                        w.configure(bg=self.BG_CARD_SEL)
                    except Exception:
                        pass
                    for ww in w.winfo_children():
                        try:
                            ww.configure(bg=self.BG_CARD_SEL)
                        except Exception:
                            pass
            else:
                card.configure(
                    highlightbackground=self.BORDER_LIGHT,
                    bg=self.BG_CARD)
                for w in card.winfo_children():
                    try:
                        w.configure(bg=self.BG_CARD)
                    except Exception:
                        pass
                    for ww in w.winfo_children():
                        try:
                            ww.configure(bg=self.BG_CARD)
                        except Exception:
                            pass

    # =========================================================================
    # Page 2 – Trait selection
    # =========================================================================

    def _p1size(self, font):
        """Page 2 (and the result banner) use the same, larger text size as
        the law-choice page (1.35x the base fonts)."""
        return (font[0], int(round(font[1] * 1.35))) + tuple(font[2:])

    def _build_page2(self):
        """Build the static skeleton of page 2 (dynamic parts rebuilt in _refresh_page2)."""
        p = self._page2

        # title bar
        self._p2_hdr = tk.Frame(p, bg=self.ACCENT, pady=10)
        self._p2_hdr.pack(fill="x")
        self._p2_title = tk.Label(self._p2_hdr, text="",
                                  font=self._p1size(self.FONT_TITLE), bg=self.ACCENT, fg="white")
        self._p2_title.pack()

        # nav bar (static at bottom, packed before canvas so it stays fixed)
        sep = tk.Frame(p, height=1, bg=self.BORDER_LIGHT)
        sep.pack(fill="x", side="bottom")
        nav = tk.Frame(p, bg=self.BG)
        nav.pack(fill="x", padx=20, pady=10, side="bottom")
        if self._is_mac:
            self._p2_back_btn = ttk.Button(nav, text="\u2190  Back",
                                           style="Wiz.TButton",
                                           command=self._go_back)
            self._p2_back_btn.pack(side="left")
            ttk.Button(nav, text="Cancel", style="Wiz.TButton",
                       command=self.destroy).pack(side="right", padx=(8, 0))
            self._p2_unlock_btn = ttk.Button(nav, text="Unlock",
                                             style="Wiz.Primary.TButton",
                                             command=self._on_unlock)
            self._p2_unlock_btn.pack(side="right")
            try:
                self._p2_unlock_btn.state(["disabled"])
            except Exception:
                pass
        else:
            self._p2_back_btn = tk.Button(nav, text="\u2190  Back",
                      font=self._p1size(self.FONT_BOLD), bg=self.BTN_BG,
                      activebackground=self.BTN_ACTIVE,
                      relief="flat", bd=0, padx=14, pady=6,
                      command=self._go_back)
            self._p2_back_btn.pack(side="left")
            tk.Button(nav, text="Cancel",
                      font=self._p1size(self.FONT_BOLD), bg=self.BTN_BG,
                      activebackground=self.BTN_ACTIVE,
                      relief="flat", bd=0, padx=14, pady=6,
                      command=self.destroy).pack(side="right", padx=(8, 0))
            self._p2_unlock_btn = tk.Button(
                nav, text="Unlock",
                font=self._p1size(self.FONT_BOLD),
                bg=self.BTN_PRIMARY, fg=self.BTN_PRIMARY_FG,
                activebackground="#5C2810", activeforeground=self.BTN_PRIMARY_FG,
                relief="flat", bd=0, padx=14, pady=6,
                state="disabled",
                command=self._on_unlock)
            self._p2_unlock_btn.pack(side="right")

        # scrollable canvas for the body content
        self._p2_canvas_frame = tk.Frame(p, bg=self.BG)
        self._p2_canvas_frame.pack(fill="both", expand=True)

        self._p2_canvas = tk.Canvas(self._p2_canvas_frame, bg=self.BG,
                                    highlightthickness=0)
        scrollbar = tk.Scrollbar(self._p2_canvas_frame, orient="vertical",
                                 command=self._p2_canvas.yview)
        self._p2_canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        self._p2_canvas.pack(side="left", fill="both", expand=True)

        # inner frame that holds all dynamic content
        self._p2_body = tk.Frame(self._p2_canvas, bg=self.BG)
        self._p2_canvas_window = self._p2_canvas.create_window(
            (0, 0), window=self._p2_body, anchor="nw")

        def _on_body_configure(e):
            self._p2_canvas.configure(
                scrollregion=self._p2_canvas.bbox("all"))

        def _on_canvas_configure(e):
            self._p2_canvas.itemconfig(
                self._p2_canvas_window, width=e.width)

        self._p2_body.bind("<Configure>", _on_body_configure)
        self._p2_canvas.bind("<Configure>", _on_canvas_configure)

        # mouse-wheel scrolling (Windows + Linux + macOS)
        def _on_mousewheel(e):
            if e.num == 4:
                self._p2_canvas.yview_scroll(-1, "units")
            elif e.num == 5:
                self._p2_canvas.yview_scroll(1, "units")
            else:
                self._p2_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

        self._p2_canvas.bind("<MouseWheel>", _on_mousewheel)
        self._p2_canvas.bind("<Button-4>", _on_mousewheel)
        self._p2_canvas.bind("<Button-5>", _on_mousewheel)
        self._p2_body.bind("<MouseWheel>", _on_mousewheel)
        self._p2_body.bind("<Button-4>", _on_mousewheel)
        self._p2_body.bind("<Button-5>", _on_mousewheel)

    def _go_back(self):
        # Clear any lingering result banner
        for w in self._page2.winfo_children():
            if getattr(w, "_is_result_panel", False):
                w.destroy()
        # Restore nav buttons to default state
        try:
            self._p2_back_btn.pack(side="left")
            if self._is_mac:
                self._p2_unlock_btn.configure(
                    text="Unlock",
                    command=self._on_unlock,
                    style="Wiz.Primary.TButton")
                try:
                    self._p2_unlock_btn.state(["disabled"])
                except Exception:
                    pass
            else:
                self._p2_unlock_btn.configure(
                    text="Unlock",
                    command=self._on_unlock,
                    bg=self.BTN_PRIMARY, fg=self.BTN_PRIMARY_FG,
                    state="disabled")
        except Exception:
            pass
        # Reset selections when going back
        self._sels = [{"dominant": None, "recessive": None},
                      {"dominant": None, "recessive": None}]
        self._mode     = "dominant"
        self._pair_idx = 0
        self._show_page(1)

    def _refresh_page2(self):
        """Rebuild the dynamic body of page 2 for the currently selected law."""
        # clear body
        for w in self._p2_body.winfo_children():
            w.destroy()

        law_num  = self._law_var.get()
        law_info = self.LAWS[law_num - 1]

        self._p2_title.configure(text=law_info['name'])

        body = self._p2_body
        pairs_needed = law_info["pairs_needed"]

        # reset state
        self._sels = [{"dominant": None, "recessive": None},
                      {"dominant": None, "recessive": None}]
        self._mode     = "dominant"
        self._pair_idx = 0
        self._pairs_needed = pairs_needed

        # ── instruction banner ───────────────────────────────────────────────
        inst_frame = tk.Frame(body, bg="#EDE0C0", padx=14, pady=8,
                              highlightbackground="#B89B72", highlightthickness=1)
        inst_frame.pack(fill="x", padx=20, pady=(12, 0))
        self._p2_inst_lbl = tk.Label(inst_frame, text="",
                                     font=self._p1size(self.FONT_BOLD), bg="#EDE0C0",
                                     fg=self.ACCENT, wraplength=480, justify="left")
        self._p2_inst_lbl.pack(anchor="w")
        self._autowrap(self._p2_inst_lbl, inst_frame, margin=40)

        # ── selection slots ──────────────────────────────────────────────────
        slots_outer = tk.Frame(body, bg=self.BG)
        slots_outer.pack(fill="x", padx=20, pady=(12, 0))
        self._slot_frames = []

        is_law2 = (law_num == 2)
        is_law3 = (law_num == 3)

        # ── for Law 3: 4 compact boxes matching Law 2's visual style ────────
        if is_law3:
            self._law3_box_labels = []
            self._slot_frames     = []

            # num, pct, box-bg, box-border, a_role, b_role
            BOX_DEFS = [
                ("9", "~56%", "#F0E8D0", self.ACCENT,       "a_dom", "b_dom"),
                ("3", "~19%", "#EDE0C0", self.GOLD,          "a_dom", "b_rec"),
                ("3", "~19%", "#E8D8B8", self.BORDER,        "a_rec", "b_dom"),
                ("1",  "~6%", "#F5EDD8", self.SILVER,        "a_rec", "b_rec"),
            ]

            boxes_row = tk.Frame(slots_outer, bg=self.BG)
            boxes_row.pack(fill="x", pady=(0, 2))

            for num_txt, pct_txt, bg_c, bd_c, a_role, b_role in BOX_DEFS:
                col = tk.Frame(boxes_row, bg=self.BG)
                col.pack(side="left", padx=(0, 10))

                # Number label above box
                tk.Label(col, text=f"{num_txt}  ({pct_txt})",
                         font=self._p1size(self.FONT_TINY), bg=self.BG,
                         fg=bd_c).pack()

                # The card – contents rebuilt dynamically in _refresh_slots.
                # Icons match the trait-picker size below (72px each) —
                # width fits two 72px icons + divider + padding
                # (72+4 + 1 + 4+72 ≈ 153px content) plus the 2px border.
                # Kept to 158px (not the ~168px the content alone suggests)
                # since the wizard window is a fixed 720px wide — 4 boxes at
                # full size would overflow past the right edge.
                # The card – contents rebuilt dynamically in _refresh_slots.
                # Icons match the trait-picker size below (72px each).
                # The wizard window is now 820px wide specifically to give
                # this room without squeezing padding/spacing to fit.
                card = tk.Frame(col, bg=bg_c,
                                highlightbackground=bd_c,
                                highlightthickness=2,
                                width=172, height=94)
                card.pack_propagate(False)
                card.pack()

                # Placeholder: big number centred in the empty card
                tk.Label(card, text=num_txt,
                         font=("Segoe UI", 28, "bold"),
                         bg=bg_c, fg=bd_c).pack(expand=True)

                # Value text below card
                ab_val_lbl = tk.Label(col, text="— / —",
                                      font=self._p1size(self.FONT_TINY), bg=self.BG,
                                      fg=self.TEXT_MUTED)
                ab_val_lbl.pack()

                self._law3_box_labels.append({
                    "bg": bg_c, "bd": bd_c,
                    "num_txt": num_txt,
                    "a_role": a_role, "b_role": b_role,
                    "ab_val": ab_val_lbl,
                    "card":  card,
                })

            # No room beside the four boxes: Clear sits under them, on the right.
            self._clear_button(slots_outer, None).pack(anchor="e", pady=(4, 0))

        else:
            # ── Law 1 / Law 2: original pair-row layout ───────────────────────
            self._law3_box_labels = []

            # Slot label text / placeholder numbers vary per law
            if is_law2:
                dom_label_text, dom_label_fg = "3  (75%)", self.ACCENT
                rec_label_text, rec_label_fg = "1  (25%)", self.SILVER
                dom_ph, rec_ph = "3", "1"
            else:
                dom_label_text, dom_label_fg = "Dominant",  self.GOLD
                rec_label_text, rec_label_fg = "Recessive", self.SILVER
                dom_ph, rec_ph = "D", "R"

            for i in range(pairs_needed):
                pair_row = tk.Frame(slots_outer, bg=self.BG)
                pair_row.pack(fill="x", pady=(0, 8))

                # dominant slot
                dom_outer = tk.Frame(pair_row, bg=self.BG)
                dom_outer.pack(side="left", padx=(0, 4))
                tk.Label(dom_outer, text=dom_label_text, font=self._p1size(self.FONT_TINY),
                         bg=self.BG, fg=dom_label_fg).pack()
                dom_card = tk.Frame(dom_outer, bg=self.GOLD_LIGHT,
                                    highlightbackground=self.GOLD if not is_law2 else self.ACCENT,
                                    highlightthickness=2, width=72, height=72)
                dom_card.pack_propagate(False)
                dom_card.pack()
                dom_img_lbl = tk.Label(dom_card, bg=self.GOLD_LIGHT,
                                       text=dom_ph, font=("Segoe UI", 26, "bold"),
                                       fg="#C8A830")
                dom_img_lbl.pack(expand=True)
                dom_val_lbl = tk.Label(dom_outer, text="-",
                                       font=self._p1size(self.FONT_TINY), bg=self.BG, fg=self.TEXT_MUTED)
                dom_val_lbl.pack()

                # separator
                if is_law2:
                    tk.Label(pair_row, text=":", font=("Segoe UI", 28, "bold"),
                             bg=self.BG, fg=self.TEXT_DARK).pack(side="left", padx=6)
                else:
                    tk.Label(pair_row, text="->", font=("Segoe UI", 16),
                             bg=self.BG, fg=self.BORDER_LIGHT).pack(side="left", padx=4)

                # recessive slot
                rec_outer = tk.Frame(pair_row, bg=self.BG)
                rec_outer.pack(side="left", padx=(4, 8))
                tk.Label(rec_outer, text=rec_label_text, font=self._p1size(self.FONT_TINY),
                         bg=self.BG, fg=rec_label_fg).pack()
                rec_card = tk.Frame(rec_outer, bg=self.SILVER_LIGHT,
                                    highlightbackground=self.SILVER,
                                    highlightthickness=2, width=72, height=72)
                rec_card.pack_propagate(False)
                rec_card.pack()
                rec_img_lbl = tk.Label(rec_card, bg=self.SILVER_LIGHT,
                                       text=rec_ph, font=("Segoe UI", 26, "bold"),
                                       fg="#999999")
                rec_img_lbl.pack(expand=True)
                rec_val_lbl = tk.Label(rec_outer, text="-",
                                       font=self._p1size(self.FONT_TINY), bg=self.BG, fg=self.TEXT_MUTED)
                rec_val_lbl.pack()

                self._slot_frames.append(
                    (dom_card, rec_card, dom_val_lbl, rec_val_lbl,
                     dom_img_lbl, rec_img_lbl))

                self._clear_button(pair_row, i).pack(side="left", padx=(6, 0))

        # ── separator ────────────────────────────────────────────────────────
        tk.Frame(body, height=1, bg=self.BORDER_LIGHT).pack(
            fill="x", padx=20, pady=(8, 6))

        tk.Label(body, text="Click a trait icon to assign it:",
                 font=self._p1size(self.FONT_BOLD), bg=self.BG, fg=self.TEXT_DARK
                 ).pack(padx=20, anchor="w")

        # ── trait icon grid ──────────────────────────────────────────────────
        grid_outer = tk.Frame(body, bg=self.BG)
        grid_outer.pack(fill="x", padx=20, pady=(8, 0))

        self._trait_btn_refs = {}   # (trait_key, value) -> (outer_frame, img_lbl, name_lbl)
        for col_i, (tkey, tlabel, dom_val, rec_val) in enumerate(self.TRAITS):
            col_frame = tk.Frame(grid_outer, bg=self.BG)
            col_frame.grid(row=0, column=col_i, padx=4)

            tk.Label(col_frame, text=tlabel,
                     font=self._p1size(self.FONT_TINY), bg=self.BG,
                     fg=self.TEXT_MUTED, wraplength=80,
                     justify="center").pack(pady=(0, 2))

            for val, is_dom in [(dom_val, True), (rec_val, False)]:
                btn_outer = tk.Frame(col_frame, bg=self.BG,
                                     highlightbackground=self.BORDER_LIGHT,
                                     highlightthickness=1,
                                     padx=2, pady=2,
                                     cursor="hand2")
                btn_outer.pack(pady=2)

                img = self._load_trait_img(tkey, val, size=72)
                img_lbl = tk.Label(btn_outer, image=img,
                                   bg=self.BG, cursor="hand2",
                                   width=72, height=72)
                img_lbl.pack()

                val_lbl = tk.Label(btn_outer,
                                   text=self.VALUE_LABELS.get(val, val),
                                   font=self._p1size(self.FONT_TINY), bg=self.BG,
                                   fg=self.TEXT_DARK, cursor="hand2")
                val_lbl.pack()

                # bind click
                for w in (btn_outer, img_lbl, val_lbl):
                    w.bind("<Button-1>",
                           lambda e, k=tkey, v=val: self._on_trait_click(k, v))
                    # propagate scroll to canvas
                    w.bind("<MouseWheel>", lambda e: self._p2_canvas.yview_scroll(
                        int(-1 * (e.delta / 120)), "units"))
                    w.bind("<Button-4>", lambda e: self._p2_canvas.yview_scroll(-1, "units"))
                    w.bind("<Button-5>", lambda e: self._p2_canvas.yview_scroll(1, "units"))

                self._trait_btn_refs[(tkey, val)] = (btn_outer, img_lbl, val_lbl)

        self._update_instruction()
        self._update_unlock_btn()

    # ── trait icon loading ────────────────────────────────────────────────────

    def _load_trait_img(self, trait_key, value, size=72):
        """Load trait icon scaled to size×size; cache result."""
        cache_key = (trait_key, value, size)
        if cache_key in self._imgs:
            return self._imgs[cache_key]

        try:
            from icon_loader import trait_icon_path, safe_image_scaled
            # ── pod_shape needs pod_shape_icon_path (takes shape + color) ────
            # Load the coloured asset then desaturate so icons are always grey.
            if trait_key == "pod_shape":
                try:
                    from icon_loader import pod_shape_icon_path
                    from PIL import Image, ImageTk, ImageOps
                    for pod_color in ("yellow", "green"):
                        path = pod_shape_icon_path(value, pod_color)
                        if path:
                            pil_img = Image.open(path).convert("RGBA")
                            grey = ImageOps.grayscale(pil_img)
                            grey_rgba = grey.convert("RGBA")
                            grey_rgba.putalpha(pil_img.split()[3])
                            pil_img = grey_rgba.resize((size, size), Image.LANCZOS)
                            img = ImageTk.PhotoImage(pil_img)
                            self._imgs[cache_key] = img
                            return img
                except Exception:
                    pass

            # ── flower_position: try the composed hi-res icon first ────────
            if trait_key == "flower_position":
                try:
                    from icon_loader import flower_icon_path_hi
                    path = flower_icon_path_hi(value, None)   # position only, no specific colour
                    if not path:
                        path = flower_icon_path_hi(value, "purple")
                    if path:
                        img = safe_image_scaled(path, 1, 1)
                        w = img.width(); h = img.height()
                        if w > 0 and h > 0:
                            sx = max(1, round(w / size))
                            sy = max(1, round(h / size))
                            if sx > 1 or sy > 1:
                                img = img.subsample(sx, sy)
                        self._imgs[cache_key] = img
                        return img
                except Exception:
                    pass   # fall through to trait_icon_path below
            path = trait_icon_path(trait_key, value)
            if path:
                img = safe_image_scaled(path, 1, 1)   # natural size first
                # subsample/zoom to approx size
                w = img.width()
                h = img.height()
                if w > 0 and h > 0:
                    sx = max(1, round(w / size))
                    sy = max(1, round(h / size))
                    if sx > 1 or sy > 1:
                        img = img.subsample(sx, sy)
                self._imgs[cache_key] = img
                return img
        except Exception:
            pass

        # fallback blank image
        try:
            img = tk.PhotoImage(width=size, height=size)
            self._imgs[cache_key] = img
            return img
        except Exception:
            return None

    # ── instruction label ─────────────────────────────────────────────────────

    def _update_instruction(self):
        law_num  = self._law_var.get()
        pairs_n  = self.LAWS[law_num - 1]["pairs_needed"]

        if pairs_n == 1:
            if self._mode == "dominant":
                txt = "Step 1: Choose the DOMINANT trait."
            else:
                txt = "Step 2: Select RECESSIVE trait."
        else:
            # Law 3: just 2 steps – clicking any icon of a trait fills both slots
            if self._mode == "done":
                txt = "Both traits selected! Click Unlock to test."
            elif self._pair_idx == 0:
                txt = ("Step 1: Choose the first trait. ")
            else:
                txt = ("Step 2: Select a second trait. "
                       "It must be different from the first.")

        if hasattr(self, "_p2_inst_lbl"):
            self._p2_inst_lbl.configure(text=txt)

    # ── trait click handler ───────────────────────────────────────────────────

    def _on_trait_click(self, trait_key, value):
        """Assign clicked trait value to current slot."""
        law_num  = self._law_var.get()
        pairs_n  = self.LAWS[law_num - 1]["pairs_needed"]
        pair_idx = self._pair_idx

        if pairs_n == 2:
            # ── Law 3: one click selects the whole trait (dom + rec auto-filled) ──
            if self._mode == "done":
                return  # already complete

            # Reject if this trait is already used by the other pair
            other_pair_idx = 1 - pair_idx
            for role in ("dominant", "recessive"):
                existing = self._sels[other_pair_idx][role]
                if existing and existing[0] == trait_key:
                    return

            # Look up canonical dom/rec values from TRAITS definition
            trait_info = next((t for t in self.TRAITS if t[0] == trait_key), None)
            if not trait_info:
                return
            _, _, dom_val, rec_val = trait_info

            self._sels[pair_idx]["dominant"]  = (trait_key, dom_val)
            self._sels[pair_idx]["recessive"] = (trait_key, rec_val)

            # Advance to next pair or mark done
            next_pair = pair_idx + 1
            if next_pair < pairs_n:
                self._pair_idx = next_pair
            else:
                self._mode = "done"

        else:
            # ── Law 1 / Law 2: original step-by-step logic ────────────────────
            mode       = self._mode
            other_mode = "recessive" if mode == "dominant" else "dominant"

            # Don't allow the exact same icon in both slots of this pair
            other_sel = self._sels[pair_idx][other_mode]
            if other_sel and other_sel == (trait_key, value):
                return

            self._sels[pair_idx][mode] = (trait_key, value)

            if mode == "dominant":
                self._mode = "recessive"
            else:
                next_pair = pair_idx + 1
                if next_pair < pairs_n:
                    self._pair_idx = next_pair
                    self._mode     = "dominant"
                else:
                    self._mode = "done"

        self._refresh_slots()
        self._highlight_used_traits()
        self._update_instruction()
        self._update_unlock_btn()

    def _clear_button(self, parent, pair_idx):
        """A small "Clear" button next to the chosen traits, to pick them
        again before pressing Unlock (pair_idx None = all pairs)."""
        b = tk.Label(parent, text="\u21ba  Clear", font=self._p1size(self.FONT_TINY),
                     bg="#EDE0C0", fg=self.TEXT_DARK, padx=10, pady=4,
                     cursor="hand2", highlightbackground=self.BORDER_LIGHT,
                     highlightthickness=1)
        b.bind("<Button-1>", lambda e: self._clear_selection(pair_idx))
        b.bind("<Enter>", lambda e: b.configure(bg="#E2D2AC"))
        b.bind("<Leave>", lambda e: b.configure(bg="#EDE0C0"))
        return b

    def _clear_selection(self, pair_idx=None):
        """Empties the chosen traits (one pair, or all) so they can be
        picked again; the next pick goes into the first empty slot."""
        law_num = self._law_var.get()
        pairs_n = self.LAWS[law_num - 1]["pairs_needed"]
        targets = range(len(self._sels)) if pair_idx is None else [pair_idx]
        for i in targets:
            if 0 <= i < len(self._sels):
                self._sels[i]["dominant"] = None
                self._sels[i]["recessive"] = None
        self._pair_idx, self._mode = 0, "done"
        for i in range(pairs_n):
            if not self._sels[i]["dominant"]:
                self._pair_idx, self._mode = i, "dominant"
                break
            if not self._sels[i]["recessive"]:
                self._pair_idx, self._mode = i, "recessive"
                break
        self._refresh_slots()
        self._highlight_used_traits()
        self._update_instruction()
        self._update_unlock_btn()

    def _refresh_slots(self):
        """Update slot cards to show current selections."""
        law_num = self._law_var.get()

        # ── Law 3: rebuild each box's interior based on fill state ─────────
        if law_num == 3 and getattr(self, "_law3_box_labels", None):
            role_to_sel = {
                "a_dom": self._sels[0]["dominant"],
                "a_rec": self._sels[0]["recessive"],
                "b_dom": self._sels[1]["dominant"],
                "b_rec": self._sels[1]["recessive"],
            }
            for box_info in self._law3_box_labels:
                bg   = box_info["bg"]
                bd   = box_info["bd"]
                num  = box_info["num_txt"]
                card = box_info["card"]
                a_sel = role_to_sel.get(box_info["a_role"])
                b_sel = role_to_sel.get(box_info["b_role"])

                # Clear current card contents
                for w in card.winfo_children():
                    w.destroy()

                if not a_sel and not b_sel:
                    # ── Empty: big number fills the whole card ────────────────
                    tk.Label(card, text=num,
                             font=("Segoe UI", 28, "bold"),
                             bg=bg, fg=bd).pack(expand=True)

                elif a_sel and b_sel:
                    # ── Both traits selected: two icons side by side ──────────
                    inner = tk.Frame(card, bg=bg)
                    inner.place(relx=0.5, rely=0.5, anchor="center")

                    img_a = self._load_trait_img(*a_sel, size=72)
                    a_lbl = tk.Label(inner, bg=bg, width=72, height=72)
                    if img_a:
                        a_lbl.configure(image=img_a, text="")
                    else:
                        a_lbl.configure(text="A", font=("Segoe UI", 13, "bold"), fg=bd)
                    a_lbl.pack(side="left", padx=2)

                    tk.Frame(inner, width=1, bg=bd).pack(side="left", fill="y", pady=4)

                    img_b = self._load_trait_img(*b_sel, size=72)
                    b_lbl = tk.Label(inner, bg=bg, width=72, height=72)
                    if img_b:
                        b_lbl.configure(image=img_b, text="")
                    else:
                        b_lbl.configure(text="B", font=("Segoe UI", 13, "bold"), fg=self.BORDER)
                    b_lbl.pack(side="left", padx=2)

                else:
                    # ── One trait selected: icon on filled side, small num on empty ──
                    inner = tk.Frame(card, bg=bg)
                    inner.place(relx=0.5, rely=0.5, anchor="center")

                    if a_sel:
                        img_a = self._load_trait_img(*a_sel, size=72)
                        a_lbl = tk.Label(inner, bg=bg, width=72, height=72)
                        if img_a:
                            a_lbl.configure(image=img_a, text="")
                        else:
                            a_lbl.configure(text="A", font=("Segoe UI", 13, "bold"), fg=bd)
                        a_lbl.pack(side="left", padx=2)
                        tk.Frame(inner, width=1, bg=bd).pack(side="left", fill="y", pady=4)
                        tk.Label(inner, text=num, font=("Segoe UI", 28, "bold"),
                                 bg=bg, fg=self.BORDER, width=2).pack(side="left", padx=2)
                    else:
                        tk.Label(inner, text=num, font=("Segoe UI", 28, "bold"),
                                 bg=bg, fg=bd, width=2).pack(side="left", padx=2)
                        tk.Frame(inner, width=1, bg=bd).pack(side="left", fill="y", pady=4)
                        img_b = self._load_trait_img(*b_sel, size=72)
                        b_lbl = tk.Label(inner, bg=bg, width=72, height=72)
                        if img_b:
                            b_lbl.configure(image=img_b, text="")
                        else:
                            b_lbl.configure(text="B", font=("Segoe UI", 13, "bold"), fg=self.BORDER)
                        b_lbl.pack(side="left", padx=2)

                # Value label below card
                a_name = self.VALUE_LABELS.get(a_sel[1], a_sel[1]) if a_sel else "—"
                b_name = self.VALUE_LABELS.get(b_sel[1], b_sel[1]) if b_sel else "—"
                box_info["ab_val"].configure(text=f"{a_name} / {b_name}")
            return

        # ── Law 1 / Law 2: update the original dominant/recessive slots ───────
        is_law2 = (law_num == 2)
        dom_ph  = "3" if is_law2 else "?"
        rec_ph  = "1" if is_law2 else "?"

        for i, (dom_card, rec_card,
                dom_val_lbl, rec_val_lbl,
                dom_img_lbl, rec_img_lbl) in enumerate(self._slot_frames):

            dom_sel = self._sels[i]["dominant"]
            rec_sel = self._sels[i]["recessive"]

            # dominant slot
            if dom_sel:
                img = self._load_trait_img(*dom_sel, size=52)
                if img:
                    dom_img_lbl.configure(image=img, text="")
                dom_val_lbl.configure(
                    text=self.VALUE_LABELS.get(dom_sel[1], dom_sel[1]),
                    fg=self.GOLD)
                dom_card.configure(bg="#F5E8C0")
                dom_img_lbl.configure(bg="#F5E8C0")
            else:
                dom_img_lbl.configure(text=dom_ph, image="", fg=self.GOLD)
                dom_val_lbl.configure(text="—", fg=self.TEXT_MUTED)
                dom_card.configure(bg=self.GOLD_LIGHT)
                dom_img_lbl.configure(bg=self.GOLD_LIGHT)

            # recessive slot
            if rec_sel:
                img = self._load_trait_img(*rec_sel, size=52)
                if img:
                    rec_img_lbl.configure(image=img, text="")
                rec_val_lbl.configure(
                    text=self.VALUE_LABELS.get(rec_sel[1], rec_sel[1]),
                    fg=self.SILVER)
                rec_card.configure(bg="#EDE4D0")
                rec_img_lbl.configure(bg="#EDE4D0")
            else:
                rec_img_lbl.configure(text=rec_ph, image="", fg=self.SILVER)
                rec_val_lbl.configure(text="—", fg=self.TEXT_MUTED)
                rec_card.configure(bg=self.SILVER_LIGHT)
                rec_img_lbl.configure(bg=self.SILVER_LIGHT)

    def _highlight_used_traits(self):
        """Dim trait buttons that have already been selected."""
        used = set()
        for sel in self._sels:
            for role in ("dominant", "recessive"):
                v = sel[role]
                if v:
                    used.add(v)

        for (tkey, val), (outer, img_lbl, val_lbl) in self._trait_btn_refs.items():
            if (tkey, val) in used:
                outer.configure(bg="#D8C8A8",
                                highlightbackground="#B8A888")
                img_lbl.configure(bg="#D8C8A8")
                val_lbl.configure(bg="#D8C8A8", fg="#9A8060")
            else:
                outer.configure(bg=self.BG,
                                highlightbackground=self.BORDER_LIGHT)
                img_lbl.configure(bg=self.BG)
                val_lbl.configure(bg=self.BG, fg=self.TEXT_DARK)

    def _update_unlock_btn(self):
        """Enable Unlock button only when all required slots are filled."""
        law_num  = self._law_var.get()
        pairs_n  = self.LAWS[law_num - 1]["pairs_needed"]
        ready = all(
            self._sels[i]["dominant"] and self._sels[i]["recessive"]
            for i in range(pairs_n)
        )
        if hasattr(self, "_p2_unlock_btn"):
            if self._is_mac:
                try:
                    if ready:
                        self._p2_unlock_btn.state(["!disabled"])
                    else:
                        self._p2_unlock_btn.state(["disabled"])
                except Exception:
                    pass
            else:
                self._p2_unlock_btn.configure(
                    state="normal" if ready else "disabled",
                    bg=self.BTN_PRIMARY if ready else "#B8A888",
                    fg="white")

    # =========================================================================
    # Unlock action
    # =========================================================================

    def _sel_traits(self, law_num):
        try:
            if law_num == 3:
                return frozenset((self._sels[0]["dominant"][0], self._sels[1]["dominant"][0]))
            return self._sels[0]["dominant"][0]
        except Exception:
            return None

    def _law1_other_trait_msg(self, res, sel_trait, valid_pairs):
        """Why the chosen trait doesn't prove the Law of Dominance here, and
        which traits of the same evidence do (the hybrids may show several
        traits at once; only some had parents that proved they breed true)."""
        name = lambda t: str(t or "").replace("_", " ").replace("color", "colour")
        try:
            from traitinheritanceexplorer import LAW1_PROOF_MIN as _PM, LAW1_MIN_F1 as _MN
        except Exception:
            _PM, _MN = 15, 16
        why = ""
        unp = (res.get("law1_unproven") or {}).get(sel_trait) or []
        imp = (res.get("law1_impure") or {}).get(sel_trait) or []
        if unp:
            parts = []
            for pid_, form_, seen_, mixed_ in unp:
                if mixed_:
                    parts.append(f"Plant {pid_} ({form_}) has shown the other form among its own "
                                 "offspring: it does not breed true")
                else:
                    parts.append(f"Plant {pid_} ({form_}) has not yet shown that it breeds true: "
                                 f"{seen_} of its own offspring seen, {_PM} needed, all {form_}")
            why = ("For " + name(sel_trait) + ", a parent isn't proven yet:\n\u2022 "
                   + "\n\u2022 ".join(parts) + "\n\n")
        elif imp:
            why = (f"For {name(sel_trait)}, the hybrids of this cross show both forms: its "
                   "parents weren't both true-breeding.\n\n")
        else:
            why = (f"For {name(sel_trait)}, this garden has no cross of two proven true "
                   f"breeders of contrasting forms with {_MN} hybrids yet.\n\n")
        ok = sorted({name(t) for t, _d in valid_pairs})
        tail = ""
        if ok:
            tail = ("The same hybrids do prove it for: " + ", ".join(ok)
                    + ". Choose one of those, or prove the parent first and try again.")
        return why + tail

    def _sel_matches(self, law_num, res):
        """Does this test result prove the law for the trait(s) chosen?"""
        if not isinstance(res, dict) or not res.get(f"law{law_num}"):
            return False
        sel = self._sel_traits(law_num)
        if sel is None:
            return False
        if law_num == 3:
            pairs = res.get("law3_all_valid_pairs") or []
            if not pairs and res.get("law3_traits"):
                pairs = [res.get("law3_traits")]
            return any(frozenset(p) == sel for p in pairs if p)
        valid = res.get(f"law{law_num}_all_valid") or []
        if not valid and res.get(f"law{law_num}_trait"):
            valid = [(res.get(f"law{law_num}_trait"), None)]
        return any(v[0] == sel for v in valid)

    def _find_evidence(self, app, law_num, skip=None):
        """(plant id, test result) of the first family in the garden whose
        plants prove the law for the chosen trait(s); (None, None) if none.
        One plant per family (the one that has shown the most traits)."""
        try:
            from traitinheritanceexplorer import test_mendelian_laws
        except Exception:
            return None, None
        plants = ((getattr(app, "archive", {}) or {}).get("plants") or {})
        sel = self._sel_traits(law_num)
        sel_keys = set(sel) if isinstance(sel, frozenset) else {sel}

        def parents(s):
            m = s.get("seed_parent_id")
            f = s.get("pollen_parent_id")
            if m in (None, "", -1):
                m, f = s.get("mother_id"), s.get("father_id")
            return m, f

        def snap(i):
            return plants.get(str(i)) if i not in (None, "", -1) else None

        def differ(a, b):
            """The two plants differ in every chosen trait."""
            ta = (a or {}).get("traits") or {}
            tb = (b or {}).get("traits") or {}
            return all(ta.get(k) and tb.get(k) and ta.get(k) != tb.get(k) for k in sel_keys)
        fams = {}
        for k, s in plants.items():
            if not isinstance(s, dict):
                continue
            m, f = parents(s)
            if m in (None, "", -1):
                continue
            # only families that could prove this law at all (each test runs
            # through the whole garden):
            if law_num == 1:
                # dominance: hybrids of two parents differing in the trait
                if f in (None, "", -1) or str(f) == str(m) or not differ(snap(m), snap(f)):
                    continue
            else:
                # segregation / assortment: the selfed offspring (F2) of a
                # hybrid whose parents differed in the trait(s)
                if f not in (None, "", -1) and str(f) != str(m):
                    continue
                gm, gf = parents(snap(m) or {})
                if gm in (None, "", -1) or gf in (None, "", -1) or str(gm) == str(gf):
                    continue
                if not differ(snap(gm), snap(gf)):
                    continue
            key = tuple(sorted((str(m), str(f))))
            n_seen = len(s.get("revealed_traits") or {})
            if key not in fams or n_seen > fams[key][0]:
                fams[key] = (n_seen, k)
        for _n, k in sorted(fams.values(), key=lambda v: -v[0]):
            if skip is not None and str(k) == str(skip):
                continue
            try:
                r = test_mendelian_laws(app, archive=getattr(app, "archive", None), pid=k,
                                        allow_credit=False, toast=False, target_law=law_num)
            except Exception:
                continue
            if self._sel_matches(law_num, r):
                try:
                    return int(k), r
                except Exception:
                    return k, r
        return None, None

    def _on_unlock(self):
        app     = self.app
        law_num = self._law_var.get()

        # ── sync archive — use the fuller eager backfill so that ancestor
        # genotype data (grandparents etc.) is present for law 3 detection ──
        try:
            if hasattr(app, "_eager_seed_and_backfill"):
                app._eager_seed_and_backfill()
            elif hasattr(app, "_seed_archive_safe"):
                app._seed_archive_safe()
        except Exception:
            pass

        # ── get selected plant pid ────────────────────────────────────────────
        idx   = getattr(app, "selected_index", None)
        plant = None
        if idx is not None:
            try:
                plant = app.tiles[idx].plant
            except Exception:
                pass

        if not plant:
            self._show_result(False,
                "No plant selected.\n\nSelect a plant in the garden first.")
            return

        # (the selected plant is tried first; when it hasn't shown the chosen
        # trait yet, its relatives and the other families of the garden are
        # tried, see _find_evidence below)
        pid = getattr(plant, "id", None)
        if pid is None:
            self._show_result(False, "Selected plant has no ID. Try selecting a different plant.")
            return

        # ── genotype reveal blocks law detection outright ─────────────────────
        # test_mendelian_laws() itself gates its detection logic (not just
        # crediting) behind "if not revealed:" in several places once
        # self.app._genotype_revealed is True — so once genotype's been
        # peeked at, ANY law test run afterward would always come back with
        # discovered=False for every law, and this wizard would fall through
        # to the generic "not enough evidence yet" message below, which
        # reads exactly like a normal, legitimate failure. It isn't one —
        # the player did nothing wrong, the rule is simply that seeing the
        # true genotype in advance would trivialize inferring it from
        # ratios, so law discovery is disabled for the rest of the session
        # once that's happened. Checked here, before the test even runs,
        # so the wizard still opens and lets the player pick a law/traits
        # normally, but explains the real reason plainly instead of
        # presenting it as "you don't have enough evidence yet."
        if getattr(app, "_genotype_revealed", False):
            self._show_result(False,
                "Genotype has already been revealed.\n\n"
                "Once you've peeked at a plant's true genotype, Mendelian "
                "laws can no longer be unlocked.")
            return

        # ── run the law test ──────────────────────────────────────────────────
        try:
            from traitinheritanceexplorer import test_mendelian_laws
            res = test_mendelian_laws(
                app,
                archive=getattr(app, "archive", None),
                pid=pid,
                allow_credit=False,   # wizard validates first; credits manually below
                toast=False,      # wizard handles feedback
                target_law=law_num,  # only credit the law the player is testing
            )
        except Exception as e:
            self._show_result(False, f"Test failed with an error:\n{e}")
            return

        # The evidence doesn't depend on which plant happens to be selected
        # (e.g. one of the hybrids whose flowers haven't opened yet): when
        # this one doesn't show the chosen trait(s), every other family of
        # the garden is tried, and the first that does counts.
        if not self._sel_matches(law_num, res):
            alt_pid, alt_res = self._find_evidence(app, law_num, skip=pid)
            if alt_res is not None:
                pid, res = alt_pid, alt_res
        law_key = f"law{law_num}"
        discovered = bool(res.get(law_key, False))

        # ── Fallback for law 3: if fresh detection failed but the law was
        # already credited, re-run from the plant that originally demonstrated it.
        # That plant's ancestry in the archive is guaranteed to be complete.
        if not discovered and law_num == 3 and getattr(app, "law3_ever_discovered", False):
            fallback_pid = getattr(app, "law3_first_plant", None)
            if fallback_pid is not None and str(fallback_pid) != str(pid):
                try:
                    res2 = test_mendelian_laws(
                        app,
                        archive=getattr(app, "archive", None),
                        pid=fallback_pid,
                        allow_credit=False,
                        toast=False,
                        target_law=3,
                    )
                    if res2.get("law3"):
                        res = res2
                        discovered = True
                except Exception:
                    pass
            # Last resort: scan archive snaps for stored law3_all_valid_pairs
            if not discovered:
                try:
                    all_snaps = list(
                        (getattr(app, "archive", {}) or {}).get("plants", {}).values()
                    )
                    for s in all_snaps:
                        vp = s.get("law3_all_valid_pairs") if isinstance(s, dict) else None
                        if vp:
                            res = dict(res)
                            res["law3"] = True
                            res["law3_all_valid_pairs"] = vp
                            discovered = True
                            break
                except Exception:
                    pass

        if not discovered:
            # Pod Shape special case: if the player picked it and it's the two
            # underlying genes (P, V) both still segregating in this cross,
            # give the specific epistasis explanation instead of the generic
            # "not enough evidence" message — the ratio can look close to
            # 3:1 by chance even though it isn't a valid single-gene test.
            sel_traits_now = set()
            try:
                if law_num in (1, 2):
                    sel_traits_now = {self._sels[0]["dominant"][0]}
                elif law_num == 3:
                    sel_traits_now = {self._sels[0]["dominant"][0], self._sels[1]["dominant"][0]}
            except Exception:
                sel_traits_now = set()

            # Epistasis ratio ACTUALLY observed (9:7 pod shape, 13:3 flower
            # position) — checked BEFORE the pod_shape_note explanation
            # below, since that note only ever explains why the trait can't
            # demonstrate Law 2 itself; when the true dihybrid ratio genuinely
            # fits, that's a real, separate discovery and deserves crediting
            # as one, not a "here's why this didn't work" message. Only
            # applies when testing Law 2 with exactly one of these two traits
            # selected — Law 1 (true-breeding parents) and Law 3 (a trait
            # PAIR) don't correspond to what this test actually checks.
            if law_num == 2 and len(sel_traits_now) == 1:
                epi_trait = next(iter(sel_traits_now))
                epi = (res.get("epistasis") or {}).get(epi_trait)
                if epi and epi.get("discovered"):
                    flag = f"epistasis_{epi_trait}_ever_discovered"
                    if not getattr(app, flag, False):
                        setattr(app, flag, True)
                        setattr(app, f"epistasis_{epi_trait}_first_plant", pid)
                    try:
                        app._toast(f"{epi['law_name']} unlocked! ({epi['ratio_str']})", level="info")
                        app._ring_bell()
                    except Exception:
                        pass
                    trait_label = dict((k, lbl) for k, lbl, *_ in self.TRAITS).get(epi_trait, epi_trait)
                    self._show_result(True,
                        f"{epi['law_name']} discovered!\n\n"
                        f"{trait_label.replace(chr(10), ' ')} is controlled by two separate "
                        f"genes here, not one — this cross shows both still segregating, "
                        f"producing the {epi['ratio_str']} ratio characteristic of this kind "
                        f"of gene interaction, first described by Bateson and Punnett (not one "
                        f"of Mendel's own three laws, which this test's other traits still "
                        f"demonstrate).\n\n"
                        f"Source: Feng et al., \"Genomic and genetic insights into Mendel's "
                        f"pea genes,\" Nature (2025).")
                    return

            pod_note = res.get("pod_shape_note")
            if pod_note and "pod_shape" in sel_traits_now:
                self._show_result(False, pod_note)
                return

            # Segregation / Independent Assortment: this plant's line isn't
            # clean yet — a grandparent hasn't proven that it breeds true,
            # or the F1 family shows both forms. Said plainly.
            _nt = None
            if law_num == 2 and len(sel_traits_now) == 1:
                _nt = (res.get("law2_unproven") or {}).get(next(iter(sel_traits_now)))
            elif law_num == 3 and len(sel_traits_now) == 2:
                _nt = (res.get("law3_unproven") or {}).get(frozenset(sel_traits_now))
            if _nt:
                try:
                    from traitinheritanceexplorer import LAW1_PROOF_MIN as _PM
                except Exception:
                    _PM = 15
                lines_ = []
                seen_ = set()
                for gp, ff, n_, mixed in _nt.get("unproven", []):
                    if (gp, ff) in seen_:
                        continue
                    seen_.add((gp, ff))
                    if mixed:
                        lines_.append(f"\u2022 Grandparent {gp} ({ff}): its own offspring show both "
                                      f"forms \u2014 it does not breed true.")
                    else:
                        lines_.append(f"\u2022 Grandparent {gp} ({ff}): has not proven yet that it "
                                      f"breeds true ({n_}/{_PM} of its own offspring seen).")
                for a_, b_ in sorted(set(_nt.get("impure", []))):
                    lines_.append(f"\u2022 The hybrids of plants {a_} \u00d7 {b_} show both forms: "
                                  f"that family isn't clean.")
                self._show_result(False,
                    "This line isn't a clean experiment yet.\n\n"
                    "Its grandparents must first prove that they breed true (each "
                    f"pollinated itself, {_PM} offspring all like it, or came by selfing from "
                    "a plant that proved it), and their hybrids "
                    "(F1) must all look alike. Only then do the grandchildren count.\n\n"
                    + "\n".join(lines_))
                return

            # Same idea, but for the "ratio looks right, lineage unconfirmed"
            # case: the raw sibling pool (what the Punnett Square tab shows)
            # passed the numeric threshold, but this family can't be
            # confirmed to trace back to true-breeding grandparents.
            if law_num == 2 and len(sel_traits_now) == 1:
                note = (res.get("law2_lineage_notes") or {}).get(next(iter(sel_traits_now)))
                if note:
                    self._show_result(False, note)
                    return
            elif law_num == 3 and len(sel_traits_now) == 2:
                note = (res.get("law3_lineage_notes") or {}).get(frozenset(sel_traits_now))
                if note:
                    self._show_result(False, note)
                    return

            # Fortune's trick: a parent passed its proof (15 own offspring,
            # all alike) by pure chance — it carries the other form hidden,
            # so its crosses can't count. Rare (about 1 in 75): said plainly,
            # with an achievement for the bad luck.
            _lucky = res.get("lucky") or {}
            _lk = [(pp, ff, tk_) for tk_ in sorted(sel_traits_now)
                   for pp, ff in (_lucky.get(tk_) or [])]
            if _lk:
                try:
                    from traitinheritanceexplorer import LAW1_PROOF_MIN as _PMx
                except Exception:
                    _PMx = 15
                who = ", ".join(f"plant {pp} ({ff})" for pp, ff, _t in _lk[:3])
                self._show_result(False,
                    "Fortune played a trick on you, Gregor!\n\n"
                    f"{who} passed its test: {_PMx} of its own offspring, all alike. And yet it "
                    "carries the other form hidden. With "
                    f"{_PMx} offspring that happens only about once in 75 times \u2014 the very "
                    "reason Mendel counted so many plants.\n\n"
                    "Its crosses can't prove the law. Raise more of its hybrids: the hidden "
                    "form will show. Or prove another plant and cross that one.")
                try:
                    if app._award_achievement("lucky_proof"):
                        app.root.after(500, lambda: app._show_cyril_congrats(
                            "Fortune's Trick",
                            "A plant passed its test of true breeding by pure chance and still "
                            "carried the other form hidden. About one in 75! Even Mendel's "
                            "careful counting could not rule it out entirely."))
                except Exception:
                    pass
                return

            # Law of Dominance: a parent that hasn't proven that it breeds
            # true, or a family that turned out not clean — said plainly
            if law_num == 1 and len(sel_traits_now) == 1:
                tk_ = next(iter(sel_traits_now))
                unp = (res.get("law1_unproven") or {}).get(tk_) or []
                if unp:
                    try:
                        from traitinheritanceexplorer import LAW1_PROOF_MIN as _PM
                    except Exception:
                        _PM = 15
                    lines_ = []
                    for pp, ff, n_, mixed in unp:
                        if mixed:
                            lines_.append(f"\u2022 Plant {pp} ({ff}): its own offspring show both forms "
                                          f"\u2014 it does not breed true. Its crosses can't count.")
                        else:
                            lines_.append(f"\u2022 Plant {pp} ({ff}): has not proven yet that it breeds "
                                          f"true ({n_}/{_PM} of its own offspring seen).")
                    self._show_result(False,
                        "This cross isn't a clean experiment yet.\n\n"
                        "Both parents must first prove that they breed true: let each "
                        "pollinate itself and show at least "
                        f"{_PM} offspring, all like itself (for seed shape or colour: its own "
                        "harvested peas). A plant grown by selfing from a proven true breeder "
                        "is proven too: its line breeds true.\n\n" + "\n".join(lines_) +
                        "\n\nMendel tested his varieties for two years before he crossed them.")
                    return
                imp = (res.get("law1_impure") or {}).get(tk_) or []
                if imp:
                    fam_ = ", ".join(f"plants {a} \u00d7 {b}" for a, b in imp)
                    extra_ = ("\n\nThe hybrids of " + fam_ + " show both forms: a parent did "
                              "not breed true after all, so that family is set aside. ")
                else:
                    extra_ = ""
            else:
                extra_ = ""

            # Build a helpful explanation
            try:
                from traitinheritanceexplorer import LAW1_MIN_F1 as _L1N, LAW1_PROOF_MIN as _PM1
            except Exception:
                _L1N, _PM1 = 16, 15
            msgs = {
                1: (
                    "No evidence for the Law of Dominance found yet." + extra_ + "\n\n"
                    f"You need {_L1N} hybrids (F1) showing the same, dominant form, from "
                    "crosses of parents with contrasting forms that each proved first that "
                    f"they breed true ({_PM1} of their own offspring, all like them). Hybrids "
                    "of several clean crosses count together."
                ),
                2: (
                    "The Law of Segregation hasn't been demonstrated yet.\n\n"
                    "You need 65 grandchildren (F2) showing a ~3:1 ratio of "
                    "dominant to recessive phenotype, from hybrids of grandparents that "
                    "each proved first that they breed true."
                ),
                3: (
                    "No evidence for the Law of Independent Assortment found.\n\n"
                    "You need 80 grandchildren (F2) showing a ~9:3:3:1 "
                    "ratio for two independent traits, from hybrids of grandparents that "
                    "each proved first that they breed true."
                ),
            }
            self._show_result(False, msgs.get(law_num, "The law conditions were not met yet."))
            return

        # ── validate player's trait selection ─────────────────────────────────
        trait_mismatch = False
        mismatch_msg   = ""

        n  = self._norm_val   # shorthand

        if law_num in (1, 2):
            sel_dom_trait = self._sels[0]["dominant"][0]    # trait key e.g. "flower_color"
            sel_dom_value = self._sels[0]["dominant"][1]    # value    e.g. "purple"
            sel_rec_trait = self._sels[0]["recessive"][0]

            # Both slots must belong to the same trait
            if sel_dom_trait != sel_rec_trait:
                trait_mismatch = True
                mismatch_msg = (
                    "Your two selections belong to different traits.\n"
                    "Both values must come from the same trait "
                    "(e.g. purple and white Flower Color)."
                )

            elif law_num == 1:
                valid_pairs = res.get("law1_all_valid") or []
                # fall back to legacy single fields if list is empty
                if not valid_pairs:
                    t = res.get("law1_trait") or ""
                    d = res.get("law1_dominant_value") or ""
                    if t and d:
                        valid_pairs = [(t, d)]

                if valid_pairs:
                    # player's selection must match one of the qualifying (trait, dominant_value) pairs
                    match = any(
                        sel_dom_trait == vt and n(sel_dom_value) == n(vd)
                        for vt, vd in valid_pairs
                    )
                    if not match:
                        # check if they got the trait right but swapped dom/rec
                        trait_match = any(sel_dom_trait == vt for vt, _ in valid_pairs)
                        if not trait_match:
                            trait_mismatch = True
                            mismatch_msg = self._law1_other_trait_msg(res, sel_dom_trait,
                                                                      valid_pairs)
                        else:
                            trait_mismatch = True
                            mismatch_msg = (
                                "You have the right trait, but check if dominant and "
                                "recessive traits are swapped!\n\n"
                                "Try again!"
                            )

            elif law_num == 2:
                valid_pairs = res.get("law2_all_valid") or []
                if not valid_pairs:
                    t = res.get("law2_trait") or ""
                    d = res.get("law2_dominant_value") or ""
                    if t and d:
                        valid_pairs = [(t, d)]

                if valid_pairs:
                    match = any(
                        sel_dom_trait == vt and n(sel_dom_value) == n(vd)
                        for vt, vd in valid_pairs
                    )
                    if not match:
                        trait_match = any(sel_dom_trait == vt for vt, _ in valid_pairs)
                        if not trait_match:
                            trait_mismatch = True
                            mismatch_msg = (
                                "The 3:1 ratio was not observed for this trait.\n\n"
                                "Hint: look where roughly 75% of one trait and 25% of "
                                "the other are present in your F2 plants.\n\n"
                                "Try again!"
                            )
                        else:
                            trait_mismatch = True
                            mismatch_msg = (
                                "You are close, but not quite correct."
                            )

        elif law_num == 3:
            tk1 = self._sels[0]["dominant"][0]
            tk2 = self._sels[1]["dominant"][0]
            if tk1 == tk2:
                trait_mismatch = True
                mismatch_msg = (
                    "Both trait pairs belong to the same trait.\n"
                    "Independent Assortment requires two different traits."
                )
            else:
                sel_set = frozenset({tk1, tk2})
                valid_pairs = res.get("law3_all_valid_pairs") or []
                valid_sets  = [frozenset(p) for p in valid_pairs]
                # also fall back to legacy single-pair field if new list is empty
                if not valid_sets:
                    detected = res.get("law3_traits")
                    if detected:
                        valid_sets = [frozenset({detected[0], detected[1]})]
                if valid_sets and sel_set not in valid_sets:
                    trait_mismatch = True
                    mismatch_msg = (
                        "The 9:3:3:1 ratio was not observed for this trait pair.\n\n"
                        "Try again!"
                    )

        if trait_mismatch:
            # If the mismatch involves Pod Shape specifically and we have a
            # diagnostic for why it can't be credited (two genes still
            # segregating), show that instead of the generic "wrong trait"
            # message — it's the actually useful explanation here.
            try:
                mismatch_traits = set()
                if law_num in (1, 2):
                    mismatch_traits = {self._sels[0]["dominant"][0]}
                elif law_num == 3:
                    mismatch_traits = {self._sels[0]["dominant"][0], self._sels[1]["dominant"][0]}
                pod_note = res.get("pod_shape_note")
                if pod_note and "pod_shape" in mismatch_traits:
                    mismatch_msg = pod_note
                elif law_num == 2 and len(mismatch_traits) == 1:
                    note = (res.get("law2_lineage_notes") or {}).get(next(iter(mismatch_traits)))
                    if note:
                        mismatch_msg = note
                elif law_num == 3 and len(mismatch_traits) == 2:
                    note = (res.get("law3_lineage_notes") or {}).get(frozenset(mismatch_traits))
                    if note:
                        mismatch_msg = note
            except Exception:
                pass
            self._show_result(False, mismatch_msg)
            return

        # ── success! ──────────────────────────────────────────────────────────
        law_name = self.LAWS[law_num - 1]["name"]

        # Credit the law manually (allow_credit=False was passed so it wasn't auto-credited)
        attr = f"law{law_num}_ever_discovered"
        if not getattr(app, attr, False):
            setattr(app, attr, True)
            setattr(app, f"law{law_num}_first_plant", pid)
        # which trait(s) it was unlocked with (the mission card shows them as
        # icons; a law may be unlocked again with other traits)
        try:
            n_sel = 2 if law_num == 3 else 1
            keys = [self._sels[i]["dominant"][0] for i in range(n_sel)
                    if self._sels[i].get("dominant")]
            if keys:
                rec = getattr(app, "law_unlock_traits", None)
                if not isinstance(rec, dict):
                    rec = {}
                lst = [k for k in rec.get(str(law_num), []) if list(k) != keys]
                lst.append(keys)                    # (the latest last)
                rec[str(law_num)] = lst[-7:]
                app.law_unlock_traits = rec
        except Exception:
            pass

        try:
            app._toast(f"{law_name} unlocked!", level="info")
            app._ring_bell()
        except Exception:
            pass
        try:
            app._update_law_status_label()
        except Exception:
            pass

        # Collect selected trait names for the success message
        dom_val_str = self.VALUE_LABELS.get(self._sels[0]["dominant"][1],
                                             self._sels[0]["dominant"][1])
        rec_val_str = self.VALUE_LABELS.get(self._sels[0]["recessive"][1],
                                             self._sels[0]["recessive"][1])
        # (the labels carry a line break for the two-line buttons)
        trait_name  = dict((k, lbl) for k, lbl, *_ in self.TRAITS).get(
            self._sels[0]["dominant"][0], self._sels[0]["dominant"][0]).replace("\n", " ")

        if law_num == 2:
            # Update ratio UI to the player-chosen trait, not just the first detected one
            chosen_tk = self._sels[0]["dominant"][0]
            all_ratios = res.get("law2_all_valid_ratios") or {}
            chosen_ratio = all_ratios.get(chosen_tk)
            if chosen_ratio:
                try:
                    app.law2_ratio_ui = chosen_ratio
                    app._update_law_status_label()
                except Exception:
                    pass
            extra = f"\n\nTrait: {dom_val_str} > {rec_val_str}  ({trait_name})"

        elif law_num == 3:
            dom2_val_str = self.VALUE_LABELS.get(self._sels[1]["dominant"][1],
                                                  self._sels[1]["dominant"][1])
            rec2_val_str = self.VALUE_LABELS.get(self._sels[1]["recessive"][1],
                                                  self._sels[1]["recessive"][1])
            trait_name2  = dict((k, lbl) for k, lbl, *_ in self.TRAITS).get(
                self._sels[1]["dominant"][0], self._sels[1]["dominant"][0]).replace("\n", " ")
            extra = (f"\n\nTrait 1: {dom_val_str} > {rec_val_str}  ({trait_name})"
                     f"\nTrait 2: {dom2_val_str} > {rec2_val_str}  ({trait_name2})")

            # Update ratio UI for the chosen pair
            chosen_pair = frozenset({self._sels[0]["dominant"][0],
                                     self._sels[1]["dominant"][0]})
            all_pairs_ratios = res.get("law3_all_valid_pairs_ratios") or {}
            chosen_ratio = all_pairs_ratios.get(chosen_pair)
            if chosen_ratio:
                try:
                    app.law3_ratio_ui = chosen_ratio
                    app._update_law_status_label()
                except Exception:
                    pass

        else:
            extra = f"\n\nTrait: {dom_val_str} > {rec_val_str}  ({trait_name})"

        self._show_result(True,
            f"{law_name} confirmed!{extra}")


    # ── result popup ──────────────────────────────────────────────────────────

    # ── value normaliser (wizard uses "short", plants store "dwarf") ─────────

    @staticmethod
    def _norm_val(v):
        """Normalise a trait value so wizard strings and TIE strings compare equal."""
        v = (v or "").strip().lower()
        return {"dwarf": "short", "swollen": "inflated"}.get(v, v)

    # ── result popup ──────────────────────────────────────────────────────────

    def _show_result(self, success, message, close_after=False):
        """Show a result banner between the title bar and the scrollable body."""
        # remove any previous result banner
        for w in self._page2.winfo_children():
            if getattr(w, "_is_result_panel", False):
                w.destroy()

        color  = "#1E4D2A" if success else "#4A1818"   # deep forest green / soft dark red
        border = "#3AB050" if success else "#D04040"   # vivid green / vivid red
        fg     = "#FFFFFF"   # white text on both banners

        panel = tk.Frame(self._page2, bg=color,
                         highlightbackground=border,
                         highlightthickness=2,
                         padx=16, pady=10)
        panel._is_result_panel = True
        # pack between the title bar and the scrollable canvas frame
        panel.pack(fill="x", padx=0, pady=0,
                   before=self._p2_canvas_frame)

        _msg_lbl = tk.Label(panel, text=message,
                            font=self._p1size(self.FONT_BOLD), bg=color, fg=fg,
                            wraplength=0, justify="left")
        _msg_lbl.pack(anchor="w", padx=4)
        # Use the whole banner width — wrap only if it truly doesn't fit.
        self._autowrap(_msg_lbl, panel, margin=90, use_window=True)

        # ── swap nav button on outcome ────────────────────────────────────
        try:
            if self._is_mac:
                if success:
                    self._p2_unlock_btn.configure(
                        text="\u2714  Close",
                        command=self.destroy,
                        style="Wiz.Success.TButton")
                    try:
                        self._p2_unlock_btn.state(["!disabled"])
                    except Exception:
                        pass
                else:
                    self._p2_unlock_btn.configure(
                        text="\u21ba  Try Again",
                        command=self._go_back,
                        style="Wiz.Danger.TButton")
                    try:
                        self._p2_unlock_btn.state(["!disabled"])
                    except Exception:
                        pass
            else:
                if success:
                    self._p2_unlock_btn.configure(
                        text="\u2714  Close",
                        command=self.destroy,
                        bg="#3AB050",
                        fg="#FFFFFF",
                        activebackground="#2A8040",
                        activeforeground="#FFFFFF",
                        state="normal",
                    )
                else:
                    self._p2_unlock_btn.configure(
                        text="\u21ba  Try Again",
                        command=self._go_back,
                        bg="#D04040",
                        fg="#FFFFFF",
                        activebackground="#A02020",
                        activeforeground="#FFFFFF",
                        state="normal",
                    )
        except Exception:
            pass


