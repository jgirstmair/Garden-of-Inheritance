"""
Inheritance diagram for one plant and one trait (TIE ▸ »Inheritance«,
and the HTML plant page): in the style of the »One trait« diagram of the
missions (after Robin Marantz Henig, The Monk in the Garden):

    its parents (look + genotype) → the elements they passed on
    → the plant itself × itself (self-pollinated) → its elements
    → the four ways they meet in its own seeds → genotype and phenotype
      ratios (and, if any, what its own offspring showed in the garden)

Only for gardens where the genotype was revealed (the TIE shows the tab
locked otherwise; the HTML page leaves it out).

build_spec(...)  the plain data (a dict)
draw_tk(parent, spec, bg)  a Tk Canvas
svg(spec)  an SVG string (pictures embedded), for the HTML page
"""
import base64
import io

INK = "#3b2f1e"
MUTED = "#7a6a50"
LINE = "#8a7a5e"
HILITE = "#c9962c"
# The allele letters in a serif face: in a sans-serif one a capital I (seed
# colour) looks just like a small l (»RrIi« read »Rrli«).
SVG_LETTER_FONT = "Georgia, 'Times New Roman', serif"
_LETTER_FAMILY = []


def letter_family():
    """A serif font for allele letters that this Tk has (Georgia on Windows
    and the Mac)."""
    if _LETTER_FAMILY:
        return _LETTER_FAMILY[0]
    fam = "Times"
    try:
        import tkinter.font as tkf
        have = set(tkf.families())
        for f in ("Georgia", "Cambria", "Times New Roman", "DejaVu Serif", "Liberation Serif",
                  "Times"):
            if f in have:
                fam = f
                break
    except Exception:
        pass
    _LETTER_FAMILY.append(fam)
    return fam

# trait → (main gene, dominant allele, recessive allele, dominant form, recessive form, name)
GENES = {
    "seed_shape":      ("R",  "R",  "r",  "round",    "wrinkled",    "seed shape"),
    "seed_color":      ("I",  "I",  "i",  "yellow",   "green",       "seed colour"),
    "flower_color":    ("A",  "A",  "a",  "purple",   "white",       "flower colour"),
    "plant_height":    ("Le", "Le", "le", "tall",     "dwarf",       "plant height"),
    "pod_shape":       ("P",  "P",  "p",  "inflated", "constricted", "pod shape"),
    "pod_color":       ("Gp", "Gp", "gp", "green",    "yellow",      "pod colour"),
    "flower_position": ("Fa", "Fa", "fa", "axial",    "terminal",    "flower position"),
}
ORDER = ("seed_shape", "seed_color", "flower_color", "plant_height", "pod_shape", "pod_color",
         "flower_position")
SEED_TRAITS = ("seed_shape", "seed_color")


def _get(snap, k, d=None):
    if snap is None:
        return d
    if isinstance(snap, dict):
        return snap.get(k, d)
    return getattr(snap, k, d)


def _geno(snap):
    g = _get(snap, "genotype") or {}
    return g if isinstance(g, dict) else {}


def _pair(snap, loc, live_geno=None):
    g = _geno(snap) or (live_geno or {})
    p = g.get(loc)
    if p and len(p) >= 2:
        return (str(p[0]), str(p[1]))
    return None


def gtext(pair, key):
    """The pair as written: dominant first; Aa, AA, aa — Le/le for the
    two-letter genes."""
    if not pair:
        return "?"
    dom = GENES[key][1]
    a, b = sorted(pair, key=lambda x: (0 if x == dom else 1, x))
    return (a + b) if len(a) == 1 and len(b) == 1 else f"{a}/{b}"


def _form(key, pair, other_geno):
    """The look from the main gene's pair (and the plant's second gene for
    pod shape / flower position)."""
    if not pair:
        return None
    g, dom, rec, fd, fr, _n = GENES[key]
    has_dom = dom in pair
    if key == "pod_shape":
        v = (other_geno or {}).get("V")
        vv = bool(v) and all(str(x) == "v" for x in v)
        return fr if (not has_dom or vv) else fd
    if key == "flower_position":
        m = (other_geno or {}).get("Mfa")
        mm = bool(m) and all(str(x) == "mfa" for x in m)
        return fd if (has_dom or mm) else fr
    return fd if has_dom else fr


def _parents(snap):
    m = _get(snap, "seed_parent_id")
    f = _get(snap, "pollen_parent_id")
    if m in (None, "", -1):
        m, f = _get(snap, "mother_id"), _get(snap, "father_id")
    m = None if m in (None, "", -1) else str(m)
    f = None if f in (None, "", -1) else str(f)
    return m, f


def best_trait(get_snap, pid, live_geno=None):
    """A trait worth showing: the first the plant is a hybrid for, else
    seed colour."""
    s = get_snap(pid)
    for key in ORDER:
        p = _pair(s, GENES[key][0], live_geno)
        if p and p[0] != p[1]:
            return key
    return "seed_color"


def build_spec(get_snap, pid, key, live_geno=None, seen=None):
    """The diagram's data for plant `pid` and trait `key`. get_snap(id) ->
    record (archive dict or plant). live_geno: the genotype of the plant
    on the plot when its record has none. seen: Counter of the forms its
    own (self-pollinated) offspring showed in the garden."""
    snap = get_snap(pid)
    if snap is None or key not in GENES:
        return None
    loc, dom, rec, fd, fr, name = GENES[key]
    me = _pair(snap, loc, live_geno)
    if me is None:
        return None
    my_geno = _geno(snap) or (live_geno or {})
    mid, fid = _parents(snap)
    selfed_from = mid is not None and fid in (None, mid)

    def person(i):
        if i is None:
            return None
        s = get_snap(i)
        p = _pair(s, loc)
        return {"id": str(i), "geno": p, "text": gtext(p, key) if p else "?",
                "form": _form(key, p, _geno(s)) if p else None}

    mom = person(mid)
    dad = None if selfed_from else person(fid)
    # which element came from which parent (if that can be told)
    came = []
    if mom and mom["geno"]:
        other = (mom if dad is None else dad)
        if other and other["geno"]:
            for x in set(mom["geno"]):
                for y in set(other["geno"]):
                    if sorted((x, y)) == sorted(me):
                        came.append((x, y))
    sure = len(came) == 1
    # its own seeds (self-pollinated): every pairing of its two elements
    kids = []
    for x in me:
        for y in me:
            pr = (x, y)
            kids.append({"pair": pr, "text": gtext(pr, key), "form": _form(key, pr, my_geno),
                         "from": (x, y)})
    from collections import Counter
    gc = Counter(k["text"] for k in kids)
    pc = Counter(k["form"] for k in kids)
    gorder = [gtext((dom, dom), key), gtext((dom, rec), key), gtext((rec, rec), key)]
    gl = [g for g in gorder if gc.get(g)]
    geno_ratio = (f"all {gl[0]}" if len(gl) == 1 else
                  " : ".join(f"{gc[g]} {g}" for g in gl))
    pl = [f for f in (fd, fr) if pc.get(f)]
    pheno_ratio = (f"all {pl[0]}" if len(pl) == 1 else
                   " : ".join(f"{pc[f]} {f}" for f in pl))
    note = ""
    if key == "pod_shape":
        v = my_geno.get("V")
        if v and len(set(v)) > 1:
            note = "Pod shape also depends on a second gene (V), which splits here too: not shown."
    if key == "flower_position":
        m = my_geno.get("Mfa")
        if m and len(set(m)) > 1:
            note = ("Flower position also depends on a second gene (Mfa), which splits here too: "
                    "not shown.")
    return {"key": key, "name": name, "dom": dom, "rec": rec, "fd": fd, "fr": fr,
            "plant": {"id": str(pid), "geno": me, "text": gtext(me, key),
                      "form": _form(key, me, my_geno)},
            "mom": mom, "dad": dad, "selfed_from": selfed_from,
            "came": came, "sure": sure,
            "kids": kids, "geno_ratio": geno_ratio, "pheno_ratio": pheno_ratio,
            "seen": dict(seen or {}), "note": note}


# ---------------------------------------------------------------------------
# pictures
# ---------------------------------------------------------------------------

def icon_pil(key, form, size):
    """The game's picture of one form (a pea for the seed traits)."""
    try:
        if key == "seed_color":
            import plant_export as _pe
            return _pe.seed_pil(form, "round", size)
        if key == "seed_shape":
            import plant_export as _pe
            return _pe.seed_pil("yellow", form, size)
        import missions as _ms
        return _ms._trait_pil(key, form, size, grow=True)
    except Exception:
        from PIL import Image, ImageDraw
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((2, 2, size - 2, size - 2), fill=(200, 180, 120, 255),
                                   outline=(90, 70, 50, 255))
        return im


# ---------------------------------------------------------------------------
# soft connecting lines: a cubic curve that leaves and arrives vertically,
# so two lines meeting at a pea merge into one smooth »funnel«
# ---------------------------------------------------------------------------

def curve_ctrl(x1, y1, x2, y2):
    k = (y2 - y1) * 0.42
    return (x1, y1 + k), (x2, y2 - k)


def curve_pts(x1, y1, x2, y2, n=18):
    """Points along the curve (for Tk, which draws polylines)."""
    if abs(x2 - x1) < 0.5:
        return [x1, y1, x2, y2]
    (cx1, cy1), (cx2, cy2) = curve_ctrl(x1, y1, x2, y2)
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        pts += [a * x1 + b * cx1 + c * cx2 + d * x2, a * y1 + b * cy1 + c * cy2 + d * y2]
    return pts


def curve_tk(c, x1, y1, x2, y2, fill, dash=None, width=1):
    return c.create_line(*curve_pts(x1, y1, x2, y2), fill=fill, dash=dash, width=width,
                         capstyle="round", joinstyle="round")


def lines_pil(lines, w, h, colour, width=1.3, ss=3):
    """All connecting lines as one smooth (anti-aliased) picture — Tk on
    Windows draws its own lines without smoothing. lines: [(x1, y1, x2,
    y2, dashed)]."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if isinstance(colour, str):
        colour = tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
    lw = max(1, int(round(width * ss)))
    for x1, y1, x2, y2, dashed in lines:
        pts = curve_pts(x1, y1, x2, y2, n=28)
        pts = [(pts[i] * ss, pts[i + 1] * ss) for i in range(0, len(pts), 2)]
        if not dashed:
            d.line(pts, fill=colour, width=lw, joint="curve")
            continue
        on, off, pos, draw = 4 * ss, 3 * ss, 0.0, True
        cur = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
            t = 0.0
            while seg - t > 1e-6:
                left = (on if draw else off) - pos
                step = min(left, seg - t)
                t += step
                pos += step
                px, py = ax + (bx - ax) * t / seg, ay + (by - ay) * t / seg
                if draw:
                    cur.append((px, py))
                if pos >= (on if draw else off) - 1e-6:
                    if draw and len(cur) > 1:
                        d.line(cur, fill=colour, width=lw, joint="curve")
                    draw, pos, cur = not draw, 0.0, [(px, py)]
        if draw and len(cur) > 1:
            d.line(cur, fill=colour, width=lw, joint="curve")
    return im.resize((w, h), Image.LANCZOS)


def curve_svg(x1, y1, x2, y2, stroke, dashed=False, width=1.2):
    (cx1, cy1), (cx2, cy2) = curve_ctrl(x1, y1, x2, y2)
    dash = ' stroke-dasharray="4 3"' if dashed else ""     # (no backslash in the f-string: Python 3.10)
    return (f'<path d="M{x1:.1f} {y1:.1f} C{cx1:.1f} {cy1:.1f} {cx2:.1f} {cy2:.1f} '
            f'{x2:.1f} {y2:.1f}" fill="none" stroke="{stroke}" stroke-width="{width}" '
            f'stroke-linecap="round"{dash}/>')


# ---------------------------------------------------------------------------
# layout (shared by the Tk and the SVG drawing)
# ---------------------------------------------------------------------------
W, H = 660, 520
P = 36          # picture size


def _layout(spec):
    """[(kind, args...)] in canvas coordinates: "img" (x, y, key, form,
    size, ring), "text" (x, y, text, size, bold, colour, anchor), "line"
    (x1, y1, x2, y2, dashed), "circle" (x, y, letter)."""
    out = []
    key = spec["key"]
    T = lambda *a: out.append(("text",) + a)
    pl = spec["plant"]
    mom, dad = spec["mom"], spec["dad"]
    # left labels
    T(14, 40, "Parents", 12, True, MUTED, "w")
    T(14, 196, "This plant\nself-pollinated", 12, True, MUTED, "w")
    T(14, 380, "Its own\nseeds", 12, True, MUTED, "w")
    # parents
    if mom is None:
        T(360, 40, "a starting seed: its parents are not known", 11, False, MUTED, "center")
        top_g = []
    elif spec["selfed_from"]:
        out.append(("img", 360, 34, key, mom["form"], P, False))
        T(360, 66, f"plant {mom['id']}  {mom['text']}", 11, False, INK, "center", "L")
        T(360 + 70, 34, "(pollinated itself)", 9, False, MUTED, "w")
        gs = sorted(set(mom["geno"] or ()), key=lambda a: (a != spec["dom"], a))
        top_g = [(360 + (i - (len(gs) - 1) / 2) * 50, a, "m") for i, a in enumerate(gs)]
    else:
        for x, who in ((260, mom), (460, dad)):
            if who is None:
                continue
            if who["form"]:
                out.append(("img", x, 34, key, who["form"], P, False))
            T(x, 66, f"plant {who['id']}  {who['text']}", 11, False, INK, "center", "L")
        T(360, 34, "×", 16, True, INK, "center")
        top_g = []
        for x, who, tag in ((260, mom, "m"), (460, dad, "f")):
            if who is None or not who["geno"]:
                continue
            gs = sorted(set(who["geno"]), key=lambda a: (a != spec["dom"], a))
            top_g += [(x + (i - (len(gs) - 1) / 2) * 44, a, tag) for i, a in enumerate(gs)]
    for x, a, tag in top_g:
        px = 360 if spec["selfed_from"] else (260 if tag == "m" else 460)
        out.append(("line", px, 78, x, 101, False))
        out.append(("circle", x, 114, a))
    # the plant, and itself again (its own pollen)
    f1 = (300, 470)
    for x in f1:
        out.append(("img", x, 196, key, pl["form"], P, x == f1[0]))
        T(x, 228, pl["text"], 13, True, INK, "center", "L")
    T(f1[0], 244, f"plant {pl['id']}", 10, False, MUTED, "center")
    T(385, 196, "×", 16, True, INK, "center")
    T(385, 172, "(its own pollen)", 9, False, MUTED, "center")
    # lines from the parents' elements that made it
    used = set()
    for x_m, x_f in spec["came"]:
        used.add(("m", x_m))
        used.add(("f" if not spec["selfed_from"] else "m", x_f))
    for x, a, tag in top_g:
        hit = (tag, a) in used
        if hit or not spec["came"]:
            out.append(("line", x, 127, f1[0], 178, not spec["sure"]))
            # pollinated itself: both copies may come from the same kind
            # of element (le + le) — then two lines arrive at the plant
            if spec["selfed_from"] and any(m == a and f == a for m, f in spec["came"]):
                out.append(("line", x, 127, f1[0] + 9, 180, not spec["sure"]))
    # its elements (each copy)
    g2 = {("L", 0): 250, ("L", 1): 350, ("R", 0): 420, ("R", 1): 520}
    for (side, i), x in g2.items():
        fx = f1[0] if side == "L" else f1[1]
        out.append(("line", fx, 251, x, 268, False))
        out.append(("circle", x, 281, pl["geno"][i]))
    # the four pairings
    xs = (200, 310, 420, 530)
    for x, kid, (i, j) in zip(xs, spec["kids"], ((0, 0), (0, 1), (1, 0), (1, 1))):
        out.append(("line", g2[("L", i)], 294, x, 358, False))
        out.append(("line", g2[("R", j)], 294, x, 358, False))
        out.append(("img", x, 378, key, kid["form"], P, False))
        T(x, 410, kid["text"], 13, True, INK, "center", "L")
    # ratios
    T(14, 446, "Genotype (kinds):", 12, True, INK, "w")
    T(160, 446, spec["geno_ratio"], 13, True, INK, "w", "L")
    T(14, 468, "Phenotype (looks):", 12, True, INK, "w")
    T(160, 468, spec["pheno_ratio"], 12, True, INK, "w")
    seen = spec.get("seen") or {}
    if seen:
        txt = ", ".join(f"{n} {f}" for f, n in sorted(seen.items(), key=lambda t: -t[1]))
        T(W - 6, 446, f"Its own offspring in your garden: {txt}", 10, False, MUTED, "e")
    if spec.get("note"):
        T(14, 492, spec["note"], 9, False, MUTED, "w")
    if not spec["sure"] and spec["came"]:
        T(W - 6, 468, "(dashed: which parent gave which element can't be told)", 9, False,
          MUTED, "e")
    T(W - 6, 512, "In the style of a diagram in Robin Marantz Henig, The Monk in the Garden",
      8, False, MUTED, "e")
    return out


# ---------------------------------------------------------------------------
# Tk
# ---------------------------------------------------------------------------
_PH = {}


def draw_tk(parent, spec, bg):
    import tkinter as tk
    from PIL import ImageTk
    c = tk.Canvas(parent, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
    keep = []
    items = _layout(spec)
    try:
        from PIL import ImageTk as _ITk
        ph = _ITk.PhotoImage(lines_pil([it[1:] for it in items if it[0] == "line"], W, H, LINE),
                             master=c)
        c.create_image(0, 0, image=ph, anchor="nw")
        keep.append(ph)
        items = [it for it in items if it[0] != "line"]
    except Exception:
        pass
    for item in items:
        kind = item[0]
        if kind == "text":
            _k, x, y, t, sz, bold, col, anc = item[:8]
            fam = letter_family() if item[8:] == ("L",) else "Segoe UI"
            c.create_text(x, y, text=t, font=(fam, sz, "bold" if bold else "normal"),
                          fill=col, anchor=anc, justify="left")
        elif kind == "line":
            _k, x1, y1, x2, y2, dashed = item
            curve_tk(c, x1, y1, x2, y2, LINE, dash=(4, 3) if dashed else None)
        elif kind == "circle":
            _k, x, y, a = item
            r = 13 if len(a) == 1 else 16
            c.create_oval(x - r, y - r, x + r, y + r, outline=INK, width=1.5)
            c.create_text(x, y, text=a, font=(letter_family(), 12, "bold"), fill=INK)
        elif kind == "img":
            _k, x, y, key, form, size, ring = item
            if not form:
                continue
            k = (key, form, size)
            ph = _PH.get(k)
            if ph is None:
                ph = _PH[k] = ImageTk.PhotoImage(icon_pil(key, form, size))
            if ring:
                c.create_oval(x - size / 2 - 6, y - size / 2 - 6, x + size / 2 + 6, y + size / 2 + 6,
                              outline=HILITE, width=3)
            c.create_image(x, y, image=ph)
            keep.append(ph)
    c._keep = keep
    return c


# ---------------------------------------------------------------------------
# SVG (the HTML plant page)
# ---------------------------------------------------------------------------

def _data_uri(key, form, size):
    im = icon_pil(key, form, size * 2)            # (twice as sharp)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def svg(spec, bg="#fbf7ee"):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
             f'height="{H}" style="max-width:100%;height:auto;background:{bg};'
             'font-family:Segoe UI,Helvetica,Arial,sans-serif">']
    uris = {}
    for item in _layout(spec):
        kind = item[0]
        if kind == "text":
            _k, x, y, t, sz, bold, col, anc = item[:8]
            ff = (f' font-family="{SVG_LETTER_FONT}"' if item[8:] == ("L",) else "")
            a = {"w": "start", "e": "end", "center": "middle"}.get(anc, "start")
            lines = str(t).split("\n")
            y0 = y - (len(lines) - 1) * (sz + 3) / 2
            for i, ln in enumerate(lines):
                parts.append(f'<text x="{x}" y="{y0 + i * (sz + 3) + sz * 0.35:.1f}" '
                             f'font-size="{sz + 2}" font-weight="{"bold" if bold else "normal"}" '
                             f'fill="{col}" text-anchor="{a}"{ff}>{_esc(ln)}</text>')
        elif kind == "line":
            _k, x1, y1, x2, y2, dashed = item
            parts.append(curve_svg(x1, y1, x2, y2, LINE, dashed))
        elif kind == "circle":
            _k, x, y, a = item
            r = 13 if len(a) == 1 else 16
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{INK}" '
                         f'stroke-width="1.5"/><text x="{x}" y="{y + 4.5}" font-size="14" '
                         f'font-weight="bold" fill="{INK}" text-anchor="middle" '
                         f'font-family="{SVG_LETTER_FONT}">{_esc(a)}</text>')
        elif kind == "img":
            _k, x, y, key, form, size, ring = item
            if not form:
                continue
            k = (key, form, size)
            if k not in uris:
                try:
                    uris[k] = _data_uri(key, form, size)
                except Exception:
                    uris[k] = None
            if ring:
                parts.append(f'<circle cx="{x}" cy="{y}" r="{size / 2 + 6}" fill="none" '
                             f'stroke="{HILITE}" stroke-width="3"/>')
            if uris[k]:
                parts.append(f'<image href="{uris[k]}" x="{x - size / 2}" y="{y - size / 2}" '
                             f'width="{size}" height="{size}"/>')
    parts.append("</svg>")
    return "".join(parts)
