"""
Diagrams for the missions' »Details« tab, drawn with the game's own pea
pictures (plant_export.seed_pil):

  diagram_segregation   one trait (seed colour) from the parents through
                        the hybrids to the F2: 3 : 1 — after the diagram
                        in Robin Marantz Henig, »The Monk in the Garden«
                        (2000), credited under it
  diagram_one_two_one   the same, with the F2's 1 : 2 : 1 and arrows to
                        what each F2 pea's own peas will be (»?«), and
                        how Mendel wrote it (A + 2Aa + a)
  diagram_hybrid_fade   Mendel's table: the offspring of one hybrid, all
                        selfed, generation after generation — the hybrids
                        fade, 1 in 2, 1 in 4, … 1 in 32 by the F6
  hybrid_line_picture   (the Keep the Hybrid Alive aim) the line kept going
                        through a hybrid found in each generation
  diagram_four_generations  (Four Generations) two selfed lines, thirty
                        plants in each generation: the hidden white
                        shows in the purple line, the white line stays white
  diagram_dihybrid      two traits (seed shape and colour): the four kinds
                        the hybrid passes on, the sixteen combinations of
                        its own peas, 9 : 3 : 3 : 1

Each returns a Tk Canvas (or None without PIL).
"""
import tkinter as tk
import inheritance_diagram as _IDG

INK = "#3b2f1e"
MUTED = "#7a6a50"
LINE = "#8a7a5e"
TINT = {"YY": "#f3ecd2", "YG": "#e6efd6", "GY": "#f1e3cf", "GG": "#dfe8d4"}

_PEAS = {}


def _pea(color, shape, size):
    """A pea (PhotoImage), kept."""
    key = (color, shape, size)
    ph = _PEAS.get(key)
    if ph is None:
        from PIL import ImageTk
        import plant_export as _pe
        ph = _PEAS[key] = ImageTk.PhotoImage(_pe.seed_pil(color, shape, size))
    return ph


def _L(size, *style):
    """The serif font for allele letters (a sans-serif I looks like an l)."""
    return (_IDG.letter_family(), size) + style


def _gamete(c, x, y, text, r=13):
    c.create_oval(x - r, y - r, x + r, y + r, outline=INK, width=1.5, fill="")
    c.create_text(x, y, text=text, font=_L(12, "bold"), fill=INK)


def _smooth_lines(c, curves, w, h):
    """The connecting lines: soft curves, anti-aliased, under everything."""
    try:
        from PIL import ImageTk
        ph = ImageTk.PhotoImage(_IDG.lines_pil(curves, w, h, LINE), master=c)
        c._lines_ph = ph
        c.tag_lower(c.create_image(0, 0, image=ph, anchor="nw"))
    except Exception:
        for x1, y1, x2, y2, _d in curves:
            _IDG.curve_tk(c, x1, y1, x2, y2, LINE)


def _f3_row(c, xs, y, S=20, short=False):
    """Each F2 pea's own peas (F3) under it, with words (short: »3 : 1«
    for the hybrids, where the plots stand close)."""
    Y, G = ("yellow", "round"), ("green", "round")
    for x, name in zip(xs, ("II", "Ii", "Ii", "ii")):
        if name == "II":
            peas, words = [Y, Y, Y], "all yellow"
        elif name == "ii":
            peas, words = [G, G, G], "all green"
        else:
            peas, words = [Y, Y, Y, G], ("3 : 1" if short else "3 yellow : 1 green")
        x0 = x - (len(peas) - 1) * (S + 2) / 2
        for i, p_ in enumerate(peas):
            c.create_image(x0 + i * (S + 2), y, image=_pea(*p_, S))
        c.create_text(x, y + 24, text=words, font=("Segoe UI", 10), fill=INK)


def _segregation(parent, bg, full, done=False):
    """Yellow × green peas: P, the hybrids (F1) pollinating themselves, the
    four ways their elements meet (F2) — with the game's own letters for
    seed colour (I yellow, i green). full: also the 1 : 2 : 1 and arrows
    from each F2 pea to what its own peas will be: a question mark while
    the Hidden Hybrids mission is open, its answer (the F3, and Mendel's
    A + 2Aa + a) once it is done; else it ends with the F2 (3 : 1)."""
    W = 680
    H = (626 if done else 576) if full else 490
    c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
    P = 34                      # pea size
    Y, G = ("yellow", "round"), ("green", "round")
    f = ("Segoe UI", 11)
    fb = ("Segoe UI", 12, "bold")
    xs2 = (200, 310, 420, 530)                  # F2
    curves = []                 # (drawn smoothly at the end, underneath)
    # generation labels on the left
    for y, t in ((40, "P"), (200, "F1\nself-pollinated"),
                 (372, "F2\nself-pollinated" if full else "F2")):
        c.create_text(14, y, text=t, font=fb, fill=MUTED, anchor="w")
    # P
    c.create_image(265, 34, image=_pea(*Y, P))
    c.create_image(465, 34, image=_pea(*G, P))
    c.create_text(365, 34, text="\u00d7", font=("Segoe UI", 16, "bold"), fill=INK)
    for x_, w_, g_ in ((265, "yellow", "II"), (465, "green", "ii")):
        c.create_text(x_ - 4, 66, text=w_, font=f, fill=INK, anchor="e")
        c.create_text(x_ + 4, 66, text=g_, font=_L(12), fill=INK, anchor="w")
    curves += [(265, 78, 265, 100, False), (465, 78, 465, 100, False)]
    _gamete(c, 265, 114, "I")
    _gamete(c, 465, 114, "i")
    # F1: the hybrid pollinating itself (drawn twice: the flower and its
    # own pollen)
    f1 = (300, 470)
    for gx in (265, 465):
        curves.append((gx, 127, f1[0], 178, False))
    for x in f1:
        c.create_image(x, 196, image=_pea(*Y, P))
        c.create_text(x, 226, text="Ii", font=_L(13, "bold"), fill=INK)
    c.create_text(385, 196, text="\u00d7", font=("Segoe UI", 16, "bold"), fill=INK)
    c.create_text(385, 172, text="(its own pollen)", font=("Segoe UI", 9, "italic"),
                  fill=MUTED)
    g2 = {("L", "I"): 250, ("L", "i"): 350, ("R", "I"): 420, ("R", "i"): 520}
    for (side, a), x in g2.items():
        fx = f1[0] if side == "L" else f1[1]
        curves.append((fx, 238, x, 265, False))
        _gamete(c, x, 278, a)
    # F2: every pairing of the two sides
    kinds = (("I", "I", "II", Y), ("I", "i", "Ii", Y), ("i", "I", "Ii", Y), ("i", "i", "ii", G))
    for x, (l, r, name, pea) in zip(xs2, kinds):
        curves.append((g2[("L", l)], 291, x, 352, False))
        curves.append((g2[("R", r)], 291, x, 352, False))
        c.create_image(x, 370, image=_pea(*pea, P))
        c.create_text(x, 400, text=name, font=_L(13, "bold"), fill=INK)
    if full:
        rows = ((344, "Genotype (kinds)", ("Segoe UI", 9), MUTED),
                (360, "1 : 2 : 1", fb, INK),
                (384, "Phenotype (looks)", ("Segoe UI", 9), MUTED),
                (400, "3 : 1", fb, INK))
    else:
        rows = ()
        # (under the F2, centred: at the right it was squeezed against the green pea)
        mid = (xs2[0] + xs2[3]) / 2
        c.create_text(mid - 6, 438, text="Phenotype (looks):", font=("Segoe UI", 11),
                      fill=MUTED, anchor="e")
        c.create_text(mid + 6, 438, text="3 yellow : 1 green", font=fb, fill=INK, anchor="w")
    for y, t, fnt, col in rows:
        c.create_text(W - 4, y, text=t, font=fnt, fill=col, anchor="e")
    if full:
        # each F2 plant pollinates itself: what will its own peas be?
        for x in xs2:
            c.create_line(x, 414, x, 452, fill=LINE, width=1.5, arrow="last",
                          arrowshape=(9, 10, 4))
        if done:
            c.create_text(14, 478, text="F3\ntheir own peas", font=fb, fill=MUTED, anchor="w")
            _f3_row(c, xs2, 470, short=True)
            c.create_line(xs2[0] - 40, 512, xs2[0] - 40, 518, xs2[3] + 40, 518, xs2[3] + 40, 512,
                          fill=INK, width=1.5)
            c.create_text((xs2[0] + xs2[3]) / 2, 538, text="II  +  2 Ii  +  ii",
                          font=_L(14, "bold"), fill=INK)
            c.create_text(W / 2, 566, text=("One yellow F2 pea in three breeds true, two in three "
                                            "are hybrids: the 3 : 1 is really 1 : 2 : 1."),
                          font=("Segoe UI", 11, "italic"), fill=INK)
            c.create_text(W / 2, 588, text=("Mendel wrote it  A + 2Aa + a :  A, a constant "
                                            "(true-breeding),  Aa the hybrid."),
                          font=_L(11, "italic"), fill=MUTED)
        else:
            for x in xs2:
                c.create_text(x, 476, text="?", font=("Segoe UI", 22, "bold"), fill="#8B4226")
            c.create_text(14, 478, text="F3\ntheir own peas", font=fb, fill=MUTED, anchor="w")
            c.create_text(W / 2, 516, text=("The yellow F2 peas all look alike. Which of them "
                                            "breed true? Only their own peas can tell."),
                          font=("Segoe UI", 11, "italic"), fill=INK)
            c.create_text(W / 2, 540, text=("Mendel wrote the F2 as  A + 2Aa + a,  here  "
                                            "II + 2 Ii + ii."),
                          font=_L(11, "italic"), fill=MUTED)
    # (the source of this diagram)
    c.create_text(W - 4, H - 14, text=("Diagram after Robin Marantz Henig, The Monk in the "
                                       "Garden (2000)"),
                  font=("Segoe UI", 9), fill=MUTED, anchor="e")
    _smooth_lines(c, curves, W, H)
    return c


def diagram_segregation(app, parent, bg):
    """The Law of Segregation (3 : 1): from the parents to the F2."""
    try:
        return _segregation(parent, bg, full=False)
    except Exception:
        import logging
        logging.debug("segregation diagram", exc_info=True)
        return None


def diagram_one_two_one(app, parent, bg):
    """Hidden Hybrids: the F2 as 1 : 2 : 1, and what each F2 pea's
    own peas will be — left open (question marks) until the mission is
    done; then the F3 and Mendel's A + 2Aa + a."""
    try:
        try:
            done = "mission_one_two_one" in (app._load_achievements() or {})
        except Exception:
            done = False
        return _segregation(parent, bg, full=True, done=done)
    except Exception:
        import logging
        logging.debug("one-two-one diagram", exc_info=True)
        return None


class F2F3Picture:
    """The picture at the top of Cyril's two questions (Hidden Hybrids):
    the four F2 peas, an arrow from each to its own peas (F3).
      stage 0: a dashed box round the three yellow F2 peas (question 1),
               their own peas still question marks
      stage 1: the F3 shown, the dashed box round the whole F3 row
               (question 2)"""

    W, H = 680, 180
    XS = (215, 345, 475, 605)

    def __init__(self, parent, bg, stage=0, reveal_at=1):
        self.bg = bg
        self.reveal_at = reveal_at          # (the question from which on the F3 shows)
        self.canvas = tk.Canvas(parent, width=self.W, height=self.H, bg=bg,
                                highlightthickness=0, bd=0)
        self.set_stage(stage)

    def pack(self, **kw):
        self.canvas.pack(**kw)

    def set_stage(self, stage):
        stage = 1 if stage >= self.reveal_at else 0
        c = self.canvas
        c.delete("all")
        fb = ("Segoe UI", 12, "bold")
        Y, G = ("yellow", "round"), ("green", "round")
        xs = self.XS
        c.create_text(10, 34, text="F2", font=fb, fill=MUTED, anchor="w")
        c.create_text(10, 124, text="F3\ntheir own peas", font=fb, fill=MUTED, anchor="w")
        for x, pea in zip(xs, (Y, Y, Y, G)):
            c.create_image(x, 34, image=_pea(*pea, 34))
            c.create_line(x, 60, x, 92, fill=LINE, width=1.5, arrow="last",
                          arrowshape=(9, 10, 4))
        BOX = "#8B4226"
        if stage == 0:
            for x in xs:
                c.create_text(x, 118, text="?", font=("Segoe UI", 22, "bold"), fill=BOX)
            # the three yellow ones, together (the green one apart)
            c.create_rectangle(xs[0] - 34, 8, xs[2] + 34, 60, outline=BOX, width=2,
                               dash=(6, 4))
        else:
            _f3_row(c, xs, 114, short=False)
            c.create_rectangle(xs[0] - 60, 96, xs[3] + 60, 152, outline=BOX, width=2,
                               dash=(6, 4))
        c.create_text(self.W / 2, 168, text="(each F2 pea grown, and left to pollinate itself)",
                      font=("Segoe UI", 9, "italic"), fill=MUTED)


def diagram_f2_f3(app, parent, bg, stage=1):
    """The four F2 peas and their own peas (F3), as one Canvas."""
    try:
        return F2F3Picture(parent, bg, stage).canvas
    except Exception:
        import logging
        logging.debug("f2-f3 diagram", exc_info=True)
        return None


_ICONS = {}


def _icon(trait, form, size):
    """A trait's icon (PhotoImage), kept."""
    key = (trait, form, size)
    ph = _ICONS.get(key)
    if ph is None:
        from PIL import ImageTk
        import missions as _ms
        ph = _ICONS[key] = ImageTk.PhotoImage(_ms._trait_pil(trait, form, size, grow=True))
    return ph


def diagram_dominance(app, parent, bg):
    """The Law of Dominance, what to do: 1 prove each parent breeds true
    (its own offspring all like it), 2 cross them, 3 the hybrids (F1) all
    show one form — with flower colour as the example (A purple, a white)."""
    try:
        try:
            from traitinheritanceexplorer import LAW1_PROOF_MIN as _PM, LAW1_MIN_F1 as _MN
        except Exception:
            _PM, _MN = 15, 16
        W, H = 680, 480
        c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
        P, S = 40, 24                              # parent and offspring icon sizes
        fb = ("Segoe UI", 12, "bold")
        f = ("Segoe UI", 11)
        it = ("Segoe UI", 10, "italic")
        PU, WH = ("flower_color", "purple"), ("flower_color", "white")
        curves = []

        def step(y, n, text):
            c.create_text(14, y, text=f"{n}", font=("Segoe UI", 15, "bold"), fill=MUTED,
                          anchor="w")
            c.create_text(36, y, text=text, font=fb, fill=INK, anchor="w")

        # ---- 1: each parent proves it breeds true ------------------------
        step(20, 1, "Prove that each parent breeds true")
        for x0, form, letters, word in ((70, PU, "AA", "purple"), (380, WH, "aa", "white")):
            c.create_image(x0, 78, image=_icon(*form, P))
            c.create_text(x0 - 4, 112, text=word, font=f, fill=INK, anchor="e")
            c.create_text(x0 + 4, 112, text=letters, font=_L(12), fill=INK, anchor="w")
            # its own offspring: all like it
            c.create_line(x0 + 26, 78, x0 + 58, 78, fill=LINE, width=1.5, arrow="last",
                          arrowshape=(8, 9, 4))
            c.create_text(x0 + 42, 64, text="selfed", font=it, fill=MUTED)
            for i in range(5):
                c.create_image(x0 + 78 + i * 27, 78, image=_icon(*form, S))
            c.create_text(x0 + 78 + 5 * 27, 80, text="\u2026", font=fb, fill=MUTED)
            c.create_text(x0 + 140, 112, text=f"its own offspring: all {word}", font=f,
                          fill=INK)
            c.create_text(x0 + 140, 130, text=f"({_PM} or more)", font=it, fill=MUTED)

        # ---- 2: cross them -----------------------------------------------
        step(170, 2, "Cross them: pollen of one on the emasculated flower of the other")
        c.create_text(14, 222, text="P", font=fb, fill=MUTED, anchor="w")
        for x0, form, letters, word, g in ((265, PU, "AA", "purple", "A"),
                                           (465, WH, "aa", "white", "a")):
            c.create_image(x0, 216, image=_icon(*form, P))
            c.create_text(x0 - 4, 250, text=word, font=f, fill=INK, anchor="e")
            c.create_text(x0 + 4, 250, text=letters, font=_L(12), fill=INK, anchor="w")
            curves.append((x0, 262, x0, 283, False))
            _gamete(c, x0, 296, g)
        c.create_text(365, 216, text="\u00d7", font=("Segoe UI", 16, "bold"), fill=INK)
        c.create_text(14, 372, text="F1", font=fb, fill=MUTED, anchor="w")

        # ---- 3: the hybrids ----------------------------------------------
        xs = [215 + i * 38 for i in range(8)]
        for gx in (265, 465):
            for x in (xs[3], xs[4]):
                curves.append((gx, 309, x, 354, False))
        for x in xs:
            c.create_image(x, 372, image=_icon(*PU, 30))
        c.create_text(xs[-1] + 26, 374, text="\u2026", font=fb, fill=MUTED)
        c.create_text(365, 402, text="Aa", font=_L(13, "bold"), fill=INK)
        c.create_text(365, 424, text=f"the hybrids: {_MN} or more, every one purple",
                      font=f, fill=INK)
        c.create_text(W - 4, 362, text="Phenotype (looks)", font=("Segoe UI", 9), fill=MUTED,
                      anchor="e")
        c.create_text(W - 4, 380, text="all purple", font=fb, fill=INK, anchor="e")
        step(462, 3, "Select a hybrid \u25b8 Unlock Laws \u25b8 Law of Dominance")
        c.create_text(W - 4, 20, text="(flower colour as the example: any trait works)",
                      font=it, fill=MUTED, anchor="e")
        _smooth_lines(c, curves, W, H)
        return c
    except Exception:
        import logging
        logging.debug("dominance diagram", exc_info=True)
        return None


def diagram_dihybrid(app, parent, bg):
    """Round yellow × wrinkled green: the hybrid's four kinds of pollen and
    egg cells meet in sixteen ways in its own pods: 9 : 3 : 3 : 1."""
    try:
        W, H = 680, 520
        c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
        fb = ("Segoe UI", 12, "bold")
        f = ("Segoe UI", 11)
        RY, WG = ("yellow", "round"), ("green", "wrinkled")
        # P and F1
        c.create_text(14, 32, text="P", font=fb, fill=MUTED, anchor="w")
        c.create_image(80, 30, image=_pea(*RY, 32))
        c.create_text(80, 52, text="round yellow", font=("Segoe UI", 10), fill=INK)
        c.create_text(80, 68, text="RRII", font=_L(11), fill=INK)
        c.create_text(150, 30, text="×", font=("Segoe UI", 16, "bold"), fill=INK)
        c.create_image(220, 30, image=_pea(*WG, 32))
        c.create_text(220, 52, text="wrinkled green", font=("Segoe UI", 10), fill=INK)
        c.create_text(220, 68, text="rrii", font=_L(11), fill=INK)
        c.create_text(275, 30, text="→", font=("Segoe UI", 16, "bold"), fill=INK)
        c.create_text(296, 32, text="F1", font=fb, fill=MUTED, anchor="w")
        c.create_image(344, 30, image=_pea(*RY, 32))
        c.create_text(344, 58, text="RrIi", font=_L(13, "bold"), fill=INK)
        c.create_text(390, 24, text="pollinates itself:", font=f, fill=INK, anchor="w")
        c.create_text(390, 44, text="it passes on four kinds,", font=f, fill=INK, anchor="w")
        c.create_text(546, 44, text="RI, Ri, rI, ri,", font=_L(12), fill=INK, anchor="w")
        c.create_text(390, 64, text="each equally often, and they meet", font=f, fill=INK,
                      anchor="w")
        c.create_text(390, 84, text="in sixteen ways in its pods (F2):", font=f, fill=INK,
                      anchor="w")
        # the 4 x 4 square
        gam = ("RI", "Ri", "rI", "ri")
        cell = 62
        gx0, gy0 = 205, 150
        for i, g in enumerate(gam):
            _gamete(c, gx0 + i * cell + cell / 2, gy0 - 22, g, r=15)
            _gamete(c, gx0 - 26, gy0 + i * cell + cell / 2, g, r=15)
        for r_, g1 in enumerate(gam):
            for k, g2 in enumerate(gam):
                a = "".join(sorted(g1[0] + g2[0]))          # e.g. "Rr"
                b = "".join(sorted(g1[1] + g2[1]))
                round_ = "R" in a
                yellow = "I" in b
                x0, y0 = gx0 + k * cell, gy0 + r_ * cell
                key = ("Y" if round_ else "G") + ("Y" if yellow else "G")
                tint = TINT[key]
                c.create_rectangle(x0, y0, x0 + cell, y0 + cell, fill=tint, outline=LINE)
                c.create_image(x0 + cell / 2, y0 + cell / 2 - 7,
                               image=_pea("yellow" if yellow else "green",
                                          "round" if round_ else "wrinkled", 30))
                c.create_text(x0 + cell / 2, y0 + cell - 10, text=a + b,
                              font=_L(10), fill=INK)
        # the four kinds of peas, counted
        y = gy0 + 4 * cell + 40
        classes = ((RY, "round yellow", 9, 315), (("green", "round"), "round green", 3, 108),
                   (("yellow", "wrinkled"), "wrinkled yellow", 3, 101), (WG, "wrinkled green", 1, 32))
        for i, (pea, name, n, mendel) in enumerate(classes):
            x = 115 + i * 150
            c.create_image(x, y, image=_pea(*pea, 30))
            c.create_text(x + 22, y - 8, text=f"{n}", font=("Segoe UI", 15, "bold"), fill=INK,
                          anchor="w")
            c.create_text(x + 22, y + 10, text=name, font=("Segoe UI", 9), fill=MUTED, anchor="w")
            c.create_text(x, y + 34, text=f"Mendel: {mendel}", font=("Segoe UI", 10, "italic"),
                          fill=MUTED)
        c.create_text(W / 2, y + 64, text=("Each trait goes its own way: round : wrinkled is "
                                           "still 3 : 1, and so is yellow : green."),
                      font=("Segoe UI", 10, "italic"), fill=MUTED)
        return c
    except Exception:
        import logging
        logging.debug("dihybrid diagram", exc_info=True)
        return None


def hybrid_line_picture(parent, bg):
    """Purple × white, the hybrid (F1), and families of its selfed
    offspring (F2, F3, …, F6): in each, the ringed one is a hybrid — found
    by its own offspring — whose seeds make the next family."""
    try:
        W, H, S = 540, 300, 28
        c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
        fb = ("Segoe UI", 13, "bold")
        f = ("Segoe UI", 11)
        it = ("Segoe UI", 10, "italic")
        PU, WH = ("flower_color", "purple"), ("flower_color", "white")
        RING = "#c8962e"
        lx = 60                                   # the labels end here
        xs = [150 + i * 40 for i in range(4)]     # a family of four
        cx = (xs[1] + xs[2]) / 2
        curves = []

        def ring(x, y):
            r = S / 2 + 5
            c.create_oval(x - r, y - r, x + r, y + r, outline=RING, width=2.5)

        def label(y, t):
            c.create_text(lx, y, text=t, font=fb, fill=MUTED, anchor="e")

        # P and the F1
        label(24, "P")
        c.create_image(cx - 30, 24, image=_icon(*PU, S))
        c.create_text(cx, 24, text="\u00d7", font=("Segoe UI", 15, "bold"), fill=INK)
        c.create_image(cx + 30, 24, image=_icon(*WH, S))
        y1 = 80
        label(y1, "F1")
        curves += [(cx - 30, 42, cx, y1 - 22, False), (cx + 30, 42, cx, y1 - 22, False)]
        c.create_image(cx, y1, image=_icon(*PU, S))
        ring(cx, y1)
        c.create_text(xs[3] + 40, y1, text="the hybrid", font=f, fill=INK, anchor="w")
        # families: (generation, its four, the ringed one)
        fams = (("F2", 140, ("purple", "purple", "purple", "white"), 1),
                ("F3", 200, ("purple", "white", "purple", "purple"), 2),
                ("F6", 276, ("white", "purple", "purple", "purple"), 3))
        prev = (cx, y1)
        for gen, y, forms, k in fams:
            label(y, gen)
            if gen == "F6":
                curves.append((prev[0], prev[1] + S / 2 + 6, cx, 226, False))
                c.create_text(cx, 240, text="\u22ee", font=("Segoe UI", 16, "bold"), fill=MUTED)
                c.create_text(lx, 238, text="\u22ee", font=fb, fill=MUTED, anchor="e")
            else:
                curves.append((prev[0], prev[1] + S / 2 + 6, cx, y - 22, False))
            for x, fm in zip(xs, forms):
                c.create_image(x, y, image=_icon("flower_color", fm, S))
            ring(xs[k], y)
            prev = (xs[k], y)
        c.create_text(cx + 8, 106, text="selfed", font=it, fill=MUTED, anchor="w")
        c.create_text(xs[3] + 40, 140, text="which purple one is a hybrid?", font=f,
                      fill=INK, anchor="w")
        c.create_text(xs[3] + 40, 158, text="only its own offspring tell", font=it,
                      fill=MUTED, anchor="w")
        c.create_text(xs[3] + 40, 276, text="still a hybrid in the F6!", font=fb,
                      fill=INK, anchor="w")
        _smooth_lines(c, curves, W, H)
        return c
    except Exception:
        import logging
        logging.debug("hybrid line picture", exc_info=True)
        return None


def diagram_hybrid_fade(app, parent, bg):
    """Mendel's table: the offspring of one hybrid, every plant selfed,
    generation after generation — AA : Aa : aa as 2^n - 1 : 2 : 2^n - 1,
    a bar for each, the hybrids' share beside it."""
    try:
        W, H = 680, 340
        c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
        fb = ("Segoe UI", 12, "bold")
        f = ("Segoe UI", 11)
        it = ("Segoe UI", 10, "italic")
        COL = {"AA": "#9b7fc6", "Aa": "#e3b54a", "aa": "#efe9de"}
        c.create_text(14, 18, text="Left to themselves, the hybrids fade", font=fb,
                      fill=INK, anchor="w")
        c.create_text(14, 40, text=("the offspring of one hybrid, every plant pollinating "
                                    "itself (Mendel's table)"), font=it, fill=MUTED,
                      anchor="w")
        x0, x1 = 230, 530                       # the bars
        hy = 72
        c.create_text(140, hy, text="AA : Aa : aa", font=_L(12, "bold"), fill=MUTED)
        c.create_text(x1 + 16, hy, text="hybrids (Aa)", font=("Segoe UI", 10, "bold"),
                      fill=MUTED, anchor="w")
        for i in range(5):
            n = i + 1
            y = 104 + i * 38
            c.create_text(14, y, text=f"F{n + 1}", font=fb, fill=MUTED, anchor="w")
            a = 2 ** n - 1
            c.create_text(140, y, text=f"{a} : 2 : {a}", font=_L(13), fill=INK)
            tot = 2 * a + 2
            x = x0
            for part, k in ((a, "AA"), (2, "Aa"), (a, "aa")):
                w = (x1 - x0) * part / tot
                c.create_rectangle(x, y - 11, x + w, y + 11, fill=COL[k],
                                   outline=("#b9ae9c" if k == "aa" else COL[k]))
                x += w
            c.create_text(x1 + 16, y, text=f"1 in {2 ** n}", font=f, fill=INK, anchor="w")
        # the legend
        ly = 104 + 4 * 38 + 34
        x = 60
        for k, word in (("AA", "true-breeding, dominant"), ("Aa", "hybrid"),
                        ("aa", "true-breeding, recessive")):
            c.create_rectangle(x, ly - 7, x + 14, ly + 7, fill=COL[k],
                               outline=("#b9ae9c" if k == "aa" else COL[k]))
            t = c.create_text(x + 20, ly, text=f"{k}  {word}", font=("Segoe UI", 10),
                              fill=INK, anchor="w")
            x = c.bbox(t)[2] + 16
        c.create_text(14, H - 20, text=("In your line you choose a hybrid each time: its own "
                                         "offspring split again, 1 AA : 2 Aa : 1 aa."),
                      font=it, fill=MUTED, anchor="w")
        return c
    except Exception:
        import logging
        logging.debug("hybrid fade diagram", exc_info=True)
        return None


def diagram_four_generations(app, parent, bg):
    """Two lines, each pollinating itself for four generations, thirty
    plants in each (eight drawn): a purple starter carrying white hidden,
    whose families show white now and then, and a white one that stays
    white. The ringed plant's own seeds make the next generation."""
    try:
        import missions as _ms
        SIB = getattr(_ms, "GENS_SIBLINGS", 30)
        W, H, S, DX = 680, 372, 22, 27
        c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
        fb = ("Segoe UI", 12, "bold")
        f = ("Segoe UI", 11)
        it = ("Segoe UI", 10, "italic")
        RING = "#c8962e"
        c.create_text(14, 18, text=f"{SIB} plants in every generation", font=fb, fill=INK,
                      anchor="w")
        c.create_text(14, 40, text=("every plant pollinates itself; the ringed one's own "
                                    "seeds grow the next generation"), font=it, fill=MUTED,
                      anchor="w")
        ys = (104, 164, 224, 284)
        c.create_text(30, 72, text="gen.", font=("Segoe UI", 10, "bold"), fill=MUTED)
        for g, y in enumerate(ys, 1):
            c.create_text(30, y, text=str(g), font=fb, fill=MUTED)
        P, Wh = "purple", "white"
        lines = (
            (66, "purple starter, white hidden in it",
             ([P] * 8, [P, P, Wh, P, P, Wh, P, P], [P, P, P, Wh, P, P, P, P], [P] * 8),
             (None, 3, 1, None), "white shows up in its families"),
            (376, "white starter", ([Wh] * 8,) * 4, (None, 2, 5, None),
             "white hides nothing: always white"),
        )
        curves = []
        for x0, head, rows, rings, foot in lines:
            c.create_image(x0 + 10, 72, image=_icon("flower_color",
                                                    "purple" if "purple" in head else "white",
                                                    18))
            c.create_text(x0 + 24, 72, text=head, font=f, fill=INK, anchor="w")
            mid = x0 + 10 + 3.5 * DX
            prev = None
            for g, (y, forms, rk) in enumerate(zip(ys, rows, rings), 1):
                if g == 1:
                    xs = [mid]
                    forms = forms[:1]
                    rk = 0
                else:
                    xs = [x0 + 10 + i * DX for i in range(8)]
                    c.create_text(xs[-1] + 20, y, text=f"\u2026 \u00d7{SIB}", font=f,
                                  fill=MUTED, anchor="w")
                if prev is not None:
                    curves.append((prev[0], prev[1] + S / 2 + 6, mid, y - S / 2 - 5, False))
                for x, fm in zip(xs, forms):
                    c.create_image(x, y, image=_icon("flower_color", fm, S))
                if rk is not None and g < len(ys):
                    r = S / 2 + 4
                    x = xs[rk]
                    c.create_oval(x - r, y - r, x + r, y + r, outline=RING, width=2.2)
                    prev = (x, y)
            c.create_text(x0, 322, text=foot, font=it, fill=MUTED, anchor="w")
        c.create_text(14, H - 18, text=(f"One plant a generation may never show the hidden "
                                         f"colour; among {SIB}, it has nowhere to hide."),
                      font=it, fill=INK, anchor="w")
        _smooth_lines(c, curves, W, H)
        return c
    except Exception:
        import logging
        logging.debug("four generations diagram", exc_info=True)
        return None


def diagram_crow_waves(app, parent, bg):
    """Crow Patrol: the ten waves, a column of crows each (1, 2, ... 10),
    55 crows in all."""
    try:
        import missions as _ms
        from PIL import ImageTk
    except Exception:
        return None
    S = 15                                   # one crow
    DY = 14                                  # (stacked a little overlapping)
    im = _ms.crow_pil("glide", S)
    if im is None:
        return None
    ph = ImageTk.PhotoImage(im)
    ph2 = ImageTk.PhotoImage(im.transpose(0))  # (facing the other way)
    waves = getattr(_ms, "CROW_WAVES", 10)
    colw = max(im.width + 8, 30)
    top, lab = 22, 22
    W = colw * waves + 70
    H = top + S + DY * (waves - 1) + 6 + lab
    c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0)
    c._imgs = [ph, ph2]
    c.create_text(4, 4, text=f"the crows, wave by wave: {waves * (waves + 1) // 2} in all",
                  anchor="nw",
                  font=("Segoe UI", 12, "italic"), fill=MUTED)
    base = top + S + DY * (waves - 1)
    for n in range(1, waves + 1):
        x = 40 + (n - 1) * colw + colw // 2
        for k in range(n):
            c.create_image(x + (3 if k % 2 else -3), base - k * DY, anchor="s",
                           image=ph if k % 2 else ph2)
        c.create_text(x, base + 6, text=str(n), anchor="n",
                      font=("Segoe UI", 12, "bold"), fill=INK)
    c.create_text(4, base + 6, text="wave", anchor="nw", font=("Segoe UI", 11), fill=MUTED)
    return c
