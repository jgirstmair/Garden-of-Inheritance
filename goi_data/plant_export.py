"""
plant_export.py — a plant as a beautiful, self-contained HTML page.

»Export Plant« in the TIE writes one .html file: everything known about one
plant, laid out in tabs (Overview, Family tree, Pods & siblings, Offspring,
Genotype, Chromosome map, Life story, About). It opens in any browser,
offline: icons and pictures are inside the file.

The page shows only what the player has seen in the garden: traits not yet
discovered stay »?«, and the alleles (Genotype, Chromosome map) only if they
were shown in that garden (»Show alleles«).

The file also carries the plant itself, for »Import plant…« (the Plant
button's seed window): its genotype and the records of its whole family,
packed (zlib + base64) and signed, so an edited file is refused.
"""

import base64
import datetime as _dt
import hashlib
import hmac
import html as _html
import io
import json
import zlib

FORMAT = "goi-plant"
FORMAT_VERSION = 1
_SIGN_KEY = b"Garden-of-Inheritance/plant-file/Brno-1856"

# the seven traits: key, name, dominant, recessive, loci (as in the game)
TRAITS = [
    ("seed_shape", "Seed shape", "round", "wrinkled", ("R",)),
    ("seed_color", "Seed colour", "yellow", "green", ("I",)),
    ("flower_color", "Flower colour", "purple", "white", ("A",)),
    ("plant_height", "Plant height", "tall", "dwarf", ("Le",)),
    ("pod_shape", "Pod shape", "inflated", "constricted", ("P", "V")),
    ("pod_color", "Pod colour", "green", "yellow", ("Gp",)),
    ("flower_position", "Flower position", "axial", "terminal", ("Fa", "Mfa")),
]
SEED_TRAITS = ("seed_shape", "seed_color")
TREE_DEPTH = 8          # generations of ancestors shown in the family tree


def _norm(v):
    v = str(v or "").strip().lower()
    return {"short": "dwarf"}.get(v, v)


# --------------------------------------------------------------------------
# the plant's records
# --------------------------------------------------------------------------
def _plants(app):
    """{str(id): record} — the archive with the plants growing now laid over
    it (missions._all_plants: also "mom" / "dad" and "_plant")."""
    import missions as _ms
    out = _ms._all_plants(app, include_imported=True)
    arch = ((getattr(app, "archive", {}) or {}).get("plants") or {})
    for k, rec in out.items():
        old = arch.get(k) or arch.get(int(k)) if str(k).isdigit() else arch.get(k)
        old = old if isinstance(old, dict) else {}
        for f in ("generation", "genotype", "ancestry", "paternal_ancestry"):
            if rec.get(f) in (None, "", {}, []) and old.get(f) not in (None, ""):
                rec[f] = old[f]
        p = rec.get("_plant")
        if p is not None:
            if not rec.get("generation") and getattr(p, "generation", None):
                rec["generation"] = p.generation
            g = getattr(p, "genotype", None)
            if isinstance(g, dict) and g:
                rec["genotype"] = {loc: list(a) for loc, a in g.items()}
    return out


def _known(snap, trait):
    """The form the player has seen (seed traits: on the pea it grew from)."""
    if not isinstance(snap, dict):
        return None
    tr = snap.get("traits") or {}
    if trait not in SEED_TRAITS:
        rt = snap.get("revealed_traits")
        if isinstance(rt, dict) and trait not in rt:
            return None
    v = _norm(tr.get(trait))
    return v or None


def _clean_snapshot(s):
    """A record as stored in the file's import data (no live objects)."""
    keep = ("id", "generation", "mother_id", "father_id", "seed_parent_id",
            "pollen_parent_id", "traits", "revealed_traits", "genotype", "ancestry",
            "paternal_ancestry", "source_pod_index")
    out = {k: s.get(k) for k in keep if k in s}
    out["id"] = s.get("id")
    return json.loads(json.dumps(out, default=str))


def _ancestors(plants, pid, depth=40):
    out, todo = set(), [(str(pid), 0)]
    while todo:
        p, d = todo.pop()
        s = plants.get(p)
        if s is None or d > depth:
            continue
        for q in (s.get("mom"), s.get("dad")):
            if q not in (None, "", "None") and str(q) not in out:
                out.add(str(q))
                todo.append((str(q), d + 1))
    return out


def _when_now(app):
    g = getattr(app, "garden", None)
    try:
        return _dt.date(int(g.year), int(g.month), int(g.day_of_month))
    except Exception:
        return None


def _date_text(d):
    return f"{d.day} {d.strftime('%B')} {d.year}" if d else ""


# --------------------------------------------------------------------------
# pictures
# --------------------------------------------------------------------------
def _png_uri(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _icons():
    """Every form's picture, as in the game (64 px)."""
    import missions as _ms
    out = {}
    for key, _n, d, r, _l in TRAITS:
        for form in (d, r):
            try:
                im = _ms._trait_pil(key, "short" if form == "dwarf" else form, 64, grow=True)
                out[f"{key}:{form}"] = _png_uri(im)
            except Exception:
                pass
    return out


def _plant_picture(app, s, px=200):
    """The plant as drawn in the garden (growing ones), or flowering, when
    every trait is known (a picture would give away hidden ones)."""
    try:
        from PIL import Image
        import pea_render as _pr
        p = s.get("_plant")
        im = None
        gargs = getattr(p, "__dict__", {}).get("_grown_args") if p is not None else None
        if p is not None and gargs and getattr(p, "alive", True):
            im = app._grown_pil_render(p, gargs, 200)
        elif all(_known(s, k) for k, *_x in TRAITS):
            ph = {k: ("short" if _known(s, k) == "dwarf" else _known(s, k)) for k, *_x in TRAITS}
            im = _pr.plant_image(ph, _pr.variant_seed(int(s.get("id") or 0)),
                                 _pr.model_age(5, 0.4), painterly=True, size=200)
        if im is None:
            return None
        im = im.convert("RGBA")
        bb = im.getbbox()
        if bb:
            im = im.crop(bb)
        im.thumbnail((px, px), Image.LANCZOS)
        return _png_uri(im)
    except Exception:
        return None


# --------------------------------------------------------------------------
# what the page shows
# --------------------------------------------------------------------------
def _view_plant(s, revealed):
    known = {k: _known(s, k) for k, *_x in TRAITS}
    v = {"id": s.get("id"), "gen": s.get("generation") or "",
         "mom": s.get("mom"), "dad": s.get("dad"),
         "known": {k: f for k, f in known.items() if f}}
    p = s.get("_plant")
    if p is not None:
        v["alive"] = bool(getattr(p, "alive", True))
        v["stage"] = int(getattr(p, "stage", 0) or 0)
    if revealed and isinstance(s.get("genotype"), dict):
        v["alleles"] = {loc: list(a) for loc, a in s["genotype"].items()}
    return v


def _pods_of(app, plants, mother, father=None, selfed=False):
    """The harvested pods of `mother` (from this father, or selfed): for
    each pod its peas — seed traits as harvested, and for each pea sown the
    plant it became (its other traits, as far as seen)."""
    try:
        store = (getattr(app, "archive", {}) or {}).get("pod_seeds") or {}
    except Exception:
        store = {}
    recs = store.get(str(mother)) or store.get(mother) or []
    pods = {}
    for r in recs:
        d = r.get("donor")
        if father is not None:
            if selfed:
                if d not in (None, "", -1) and str(d) != str(mother):
                    continue
            elif str(d) != str(father):
                continue
        pods.setdefault(str(r.get("pod")), {"donor": d, "peas": []})["peas"].append(r)
    # the plants grown from them, by pod
    grown = {}
    for pid, s in plants.items():
        if str(s.get("mom")) != str(mother):
            continue
        if father is not None and str(s.get("dad")) != str(father):
            continue
        grown.setdefault(str(s.get("source_pod_index")), []).append(s)
    out = []
    for pod in sorted(set(pods) | set(grown), key=lambda x: (len(x), x)):
        peas = pods.get(pod, {}).get("peas", [])
        kids = sorted(grown.get(pod, []), key=lambda s: int(s.get("id") or 0))
        items = []
        n = max(len(peas), len(kids))
        for i in range(n):
            it = {}
            if i < len(peas):
                it["seed"] = {k: _norm(peas[i].get(k)) for k in SEED_TRAITS if peas[i].get(k)}
            if i < len(kids):
                it["plant"] = kids[i].get("id")
            items.append(it)
        donor = pods.get(pod, {}).get("donor")
        out.append({"pod": pod, "donor": donor, "items": items})
    return out


def _timeline(app, plants, s):
    """The plant's life, as far as the game kept it."""
    ev = []
    p = s.get("_plant")
    today = _when_now(app)
    pid = str(s.get("id"))
    if p is not None:
        try:
            days = int(getattr(p, "days_since_planting", 0) or 0)
            if today is not None:
                ev.append({"when": _date_text(today - _dt.timedelta(days=days)),
                           "what": "Sown", "icon": "sow"})
        except Exception:
            pass
        names = {0: "seed", 1: "seedling", 2: "young plant", 3: "growing", 4: "budding",
                 5: "flowering", 6: "pods forming", 7: "ripe pods"}
        try:
            for f in list(getattr(p, "flowers", None) or []):
                if not isinstance(f, dict):
                    continue
                em = f.get("emasc")
                if isinstance(em, dict) and em.get("when"):
                    ev.append({"when": em["when"], "what": f"Flower {f.get('i')} emasculated "
                               f"(as a {em.get('as', 'bud')})", "icon": "emasc"})
                for d in f.get("pollen") or []:
                    if d.get("weevil"):
                        ev.append({"when": d.get("when", ""), "what": f"Flower {f.get('i')}: "
                                   "pollen brought by a pea weevil", "icon": "weevil"})
                    elif d.get("donor_id") not in (None, "", -1) and str(d.get("donor_id")) != pid:
                        ev.append({"when": d.get("when", ""), "what": f"Flower {f.get('i')} "
                                   f"pollinated with pollen of plant {d.get('donor_id')}",
                                   "icon": "pollen"})
                if f.get("harvested"):
                    ev.append({"when": "", "what": f"Pod of flower {f.get('i')} harvested",
                               "icon": "harvest"})
        except Exception:
            pass
        st = int(getattr(p, "stage", 0) or 0)
        ev.append({"when": _date_text(today) if today else "",
                   "what": ("Now: " + names.get(st, f"stage {st}")
                            if getattr(p, "alive", True) else "Withered"),
                   "icon": "now"})
    vis = (getattr(app, "wildlife_visits", None) or {}).get(pid) or {}
    if vis:
        kinds = {}
        for k, n in vis.items():
            kind = str(k).split(":")[0]
            kinds[kind] = kinds.get(kind, 0) + int(n)
        label = {"bee": ("bee", "bees"), "butterfly": ("butterfly", "butterflies"),
                 "bruchus": ("pea weevil", "pea weevils")}
        txt = ", ".join(f"{n} {label.get(k, (k, k + 's'))[0 if n == 1 else 1]}"
                        for k, n in kinds.items())
        ev.append({"when": "", "what": "Visitors: " + txt, "icon": "visit"})
    return ev


def _notes(app, pid):
    n = (getattr(app, "plant_notes", None) or {}).get(str(pid))
    if not n:
        return []
    if isinstance(n, dict):
        txt = n.get("text") or n.get("note") or ""
        when = n.get("when") or n.get("date") or ""
        return [{"when": str(when), "text": str(txt)}] if txt else []
    if isinstance(n, list):
        out = []
        for x in n:
            if isinstance(x, dict):
                out.append({"when": str(x.get("when", "")), "text": str(x.get("text", ""))})
            else:
                out.append({"when": "", "text": str(x)})
        return out
    return [{"when": "", "text": str(n)}]


def _chromosome_data(app):
    cls = type(app)
    chroms = getattr(cls, "_CHROMS", None) or {}
    loci = getattr(cls, "_MENDEL_LOCI", None) or []
    return {"chroms": {str(k): list(v) for k, v in chroms.items()},
            "loci": [list(x) for x in loci],
            "paper": getattr(cls, "_CHROM_PAPER", ""),
            "links": [{"a": a, "b": b, "text": t}
                      for (a, b), t in (getattr(cls, "_LINKS", None) or {}).items()]}


# --------------------------------------------------------------------------
# the import data (packed, signed)
# --------------------------------------------------------------------------
def _curio_view(app, s, revealed):
    """A Curiosity Garden plant's invented genes (curiosity.py): what it
    shows, and — once the genotype was revealed — its genes and alleles
    (mutant allele: the gene's symbol; normal allele: +). None elsewhere."""
    geno = s.get("genotype")
    p = s.get("_plant")
    if p is not None and isinstance(getattr(p, "genotype", None), dict):
        geno = p.genotype
    if not (getattr(app, "_curiosity", False) or (isinstance(geno, dict) and "_curio" in geno)):
        return None
    try:
        import curiosity as cu
    except Exception:
        return None
    reg = cu.registry()
    looks, fx, rows = cu.effects(geno, reg)
    shows = [{"name": m["name"], "what": m["what"]} for m, n, sh, gid in rows
             if sh and m["id"] != "silent"]
    genes = []
    if revealed:
        c = cu.curio(geno) or {"genes": {}}
        for gid, e in c["genes"].items():
            info = reg.get(gid) or {}
            m = cu.MUT.get(info.get("mut"), cu.SILENT)
            if cu.copies(e) == 0:
                continue
            sym = str(info.get("sym", "?"))
            al = "/".join(sym if a not in ("+", None, "") else "+" for a in e[:2])
            genes.append({"sym": sym, "name": m["name"], "what": m["what"],
                          "inh": cu.INH_NAME.get(m["inh"], ""), "chrom": info.get("chrom"),
                          "mb": info.get("mb"), "landmark": info.get("landmark"),
                          "r": info.get("r"), "alleles": al})
    return {"shows": shows, "genes": genes, "revealed": bool(revealed)}


def pack_payload(data):
    raw = json.dumps(data, separators=(",", ":"), default=str).encode("utf-8")
    body = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
    sig = hmac.new(_SIGN_KEY, body.encode("ascii"), hashlib.sha256).hexdigest()
    return body, sig


NOT_A_PLANT = ("This is not a plant page. Choose an .html file made with »Export Plant« "
               "in the TIE.")


def seed_pil(color="yellow", shape="round", out=96):
    """The pea of a seed, in the game's own pictures: the seed-shape icon
    (round / wrinkled) in the colour of the seed-colour icon (PIL image)."""
    from PIL import Image
    import icon_loader as il
    color = color if color in ("yellow", "green") else "yellow"
    shape = shape if shape in ("round", "wrinkled") else "round"

    def body(im):
        px = [p for p in im.convert("RGBA").getdata() if p[3] > 200]
        if not px:
            return (200, 190, 150)
        lum = sorted(0.3 * r + 0.59 * g + 0.11 * b for r, g, b, _a in px)
        med = lum[len(lum) // 2]
        sel = [p[:3] for p in px if 0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] >= med]
        return tuple(sorted(c)[len(c) // 2] for c in zip(*sel))
    sh = Image.open(il.trait_icon_path("seed_shape", shape)).convert("RGBA")
    target = body(Image.open(il.trait_icon_path("seed_color", color)))
    base = body(sh)
    r, g, b, a = sh.split()
    ch = [c.point(lambda v, t=t, bs=bs: max(0, min(255, int(v * t / max(bs, 1)))))
          for c, t, bs in zip((r, g, b), target, base)]
    im = Image.merge("RGBA", (*ch, a))
    im = im.crop(im.getbbox())
    k = out / max(im.size)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def unpack_payload(body, sig):
    """The import data of a plant file, or raises ValueError (edited or
    broken)."""
    want = hmac.new(_SIGN_KEY, body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, str(sig or "")):
        raise ValueError("This plant file has been changed: it can't be imported.")
    data = json.loads(zlib.decompress(base64.b64decode(body)).decode("utf-8"))
    if data.get("format") != FORMAT:
        raise ValueError(NOT_A_PLANT)
    return data


def read_plant_file(path):
    """The import data of an exported plant .html file."""
    import re
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except Exception:
        text = ""
    m = re.search(r'<script type="application/x-goi-plant" id="goi-plant" '
                  r'data-sig="([0-9a-f]+)">\s*([A-Za-z0-9+/=\s]+?)\s*</script>', text)
    if not m:
        raise ValueError(NOT_A_PLANT)
    return unpack_payload(re.sub(r"\s+", "", m.group(2)), m.group(1))


# --------------------------------------------------------------------------
# the page
# --------------------------------------------------------------------------
def _inheritance_svgs(app, plants, pid):
    """{trait: SVG} — the plant's inheritance diagram for every trait (the
    TIE's »Inheritance« view; only once the genotype was revealed)."""
    out = {}
    try:
        import inheritance_diagram as _idg
    except Exception:
        return out
    s = plants.get(str(pid)) or {}
    p = s.get("_plant")
    live = (getattr(p, "genotype", None) or {}) if p is not None else None
    get = lambda i: plants.get(str(i))
    for key in _idg.ORDER:
        seen = {}
        try:
            # its own (self-pollinated) offspring in the garden
            if key in SEED_TRAITS:
                import missions as _ms
                for r in (_ms._pod_seeds(app).get(str(pid)) or []):
                    d = r.get("donor")
                    if d in (None, "") or str(d) == str(pid):
                        v = r.get(key)
                        if v:
                            seen[v] = seen.get(v, 0) + 1
            else:
                for q in plants.values():
                    if str(q.get("mom")) == str(pid) and q.get("dad") in (None, "", str(pid)):
                        v = _known(q, key)
                        if v:
                            v = "dwarf" if v == "short" else v
                            seen[v] = seen.get(v, 0) + 1
        except Exception:
            seen = {}
        try:
            spec = _idg.build_spec(get, pid, key, live_geno=live, seen=seen)
            if spec is not None:
                out[key] = _idg.svg(spec)
        except Exception:
            pass
    return out


def build(app, pid):
    """(html text, suggested file name) for plant `pid`."""
    plants = _plants(app)
    s = plants.get(str(pid))
    if s is None:
        raise ValueError(f"No record of plant {pid}.")
    revealed = bool(getattr(app, "_genotype_revealed", False))
    anc = _ancestors(plants, pid)
    mom, dad = s.get("mom"), s.get("dad")
    selfed = mom not in (None, "") and str(mom) == str(dad)
    sibs = [q for q, t in plants.items() if q != str(pid) and mom not in (None, "")
            and str(t.get("mom")) == str(mom) and str(t.get("dad")) == str(dad)]
    kids = [q for q, t in plants.items()
            if str(t.get("mom")) == str(pid) or str(t.get("dad")) == str(pid)]
    # (siblings' and children's ancestors are this plant's family too)
    shown = {str(pid)} | anc | set(sibs) | set(kids)
    view_plants = {q: _view_plant(plants[q], revealed) for q in shown if q in plants}

    garden = getattr(app, "garden_name", None) or getattr(app, "_garden_name", None) or ""
    if not garden:
        try:
            import os
            garden = os.path.splitext(os.path.basename(getattr(app, "current_save_path", "")
                                                       or ""))[0]
        except Exception:
            garden = ""
    today = _when_now(app)

    pics = {}
    for q in [str(pid), str(mom), str(dad)]:
        if q in plants and q not in pics:
            u = _plant_picture(app, plants[q], 220 if q == str(pid) else 120)
            if u:
                pics[q] = u

    p = s.get("_plant")
    imp = s.get("imported") or (((getattr(app, "archive", {}) or {}).get("plants") or {})
                                .get(str(pid)) or {}).get("imported")
    if not imp and p is not None:
        imp = getattr(p, "imported", None)
    focus = {
        "imported": (imp if isinstance(imp, dict) else ({"kin": True} if
                     str(pid) in imported_ids(plants) else None)),
        "id": s.get("id"), "gen": s.get("generation") or "",
        "mom": mom, "dad": dad, "selfed": selfed,
        "alive": bool(getattr(p, "alive", True)) if p is not None else None,
        "stage": int(getattr(p, "stage", 0) or 0) if p is not None else None,
        "health": int(getattr(p, "health", 0) or 0) if p is not None else None,
        "water": int(getattr(p, "water", 0) or 0) if p is not None else None,
        "age": int(getattr(p, "days_since_planting", 0) or 0) if p is not None else None,
        "pods_total": int(getattr(p, "pods_total", 0) or 0) if p is not None else None,
        "pods_left": int(getattr(p, "pods_remaining", 0) or 0) if p is not None else None,
    }
    view = {
        "garden": garden, "date": _date_text(today),
        "exported": _dt.datetime.now().strftime("%d %b %Y, %H:%M"),
        "revealed": revealed,
        "traits": [{"key": k, "name": n, "dom": d, "rec": r, "loci": list(l)}
                   for k, n, d, r, l in TRAITS],
        "seed_traits": list(SEED_TRAITS),
        "icons": _icons(), "pics": pics,
        "focus": focus, "plants": view_plants,
        "siblings_pods": (_pods_of(app, plants, mom, dad, selfed)
                          if mom not in (None, "") else []),
        "own_pods": _pods_of(app, plants, pid),
        "fathered": sorted({str(plants[q].get("mom")) for q in kids
                            if str(plants[q].get("dad")) == str(pid)
                            and str(plants[q].get("mom")) != str(pid)},
                           key=lambda x: (len(x), x)),
        "timeline": _timeline(app, plants, s),
        "notes": _notes(app, pid),
        "chrom": _chromosome_data(app),
        "inherit": _inheritance_svgs(app, plants, pid) if revealed else {},
        "curio": _curio_view(app, s, revealed),
    }
    # the import data: the plant and the records of its whole family
    family = {q: _clean_snapshot(plants[q]) for q in ({str(pid)} | anc) if q in plants}
    payload = {"format": FORMAT, "version": FORMAT_VERSION, "id": s.get("id"),
               "garden": garden, "date": _date_text(today),
               "exported": view["exported"], "plants": family}
    body, sig = pack_payload(payload)
    page = _PAGE.replace("{{TITLE}}", _html.escape(f"Plant {s.get('id')}"
                                                   + (f" — {garden}" if garden else "")))
    page = page.replace("{{VIEW}}", json.dumps(view, separators=(",", ":"))
                        .replace("</", "<\\/"))
    wrapped = "\n".join(body[i:i + 100] for i in range(0, len(body), 100))
    page = page.replace("{{SIG}}", sig).replace("{{PAYLOAD}}", wrapped)
    name = f"Plant_{s.get('id')}" + (f"_{garden}" if garden else "")
    name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name) + ".html"
    return page, name


_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<style>
:root{--bg:#f5f0e6;--card:#fbf7ee;--ink:#2d1a0a;--muted:#7a6040;--rust:#8B4226;
--green:#7A9A3C;--line:#e2d8c4;--edge:#d9ccae;--pink:#f6dadd;--orange:#f3c98b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 "Segoe UI",system-ui,
-apple-system,"Helvetica Neue",Arial,sans-serif}
header{display:flex;gap:22px;align-items:center;padding:22px 28px 14px;flex-wrap:wrap}
.pic{width:150px;height:150px;border-radius:14px;background:var(--card);border:1px solid
var(--edge);display:flex;align-items:center;justify-content:center;overflow:hidden}
.pic img{max-width:92%;max-height:92%}
.pic .none{font-size:54px;color:#c9bfa8;font-weight:700}
h1{margin:0;font-size:30px;letter-spacing:.2px}
.sub{color:var(--muted);font-size:15px;margin-top:2px}
.origin{margin-top:8px;font-size:16px}
.origin a{color:var(--rust);font-weight:700;text-decoration:none;cursor:pointer}
.glance{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
.chip{background:var(--card);border:1px solid var(--edge);border-radius:10px;padding:4px 8px;
display:flex;align-items:center;gap:6px;font-size:13px}
.chip img{width:30px;height:30px;object-fit:contain}
.chip .q{width:30px;height:30px;display:flex;align-items:center;justify-content:center;
font-weight:800;color:#b3a78f;font-size:20px}
nav{display:flex;gap:6px;padding:0 28px;flex-wrap:wrap;border-bottom:1px solid var(--edge)}
nav button{font:700 14px "Segoe UI",system-ui,sans-serif;border:0;background:#e8e0cf;color:#3b2a1a;
padding:8px 14px;border-radius:8px 8px 0 0;cursor:pointer}
nav button:hover{background:#ddd3be}
nav button.on{background:var(--rust);color:#fff}
nav button.locked{opacity:.55}
main{padding:20px 28px 40px}
section{display:none}section.on{display:block}
.card{background:var(--card);border:1px solid var(--edge);border-radius:12px;padding:16px 18px;
margin-bottom:16px}
h2{margin:0 0 10px;font-size:19px}
h3{margin:14px 0 6px;font-size:15px;color:var(--muted)}
table{border-collapse:collapse;width:100%}
td,th{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:middle}
th{color:var(--muted);font-size:13px;font-weight:700}
td img{width:34px;height:34px;object-fit:contain;vertical-align:middle}
.al{font:700 17px "Segoe UI",system-ui,sans-serif;letter-spacing:.5px}
.muted{color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
.stat{background:#fff8ea;border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.stat b{display:block;font-size:20px}
.traitbar{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.traitbar button{border:1px solid var(--edge);background:var(--card);border-radius:8px;
padding:4px 10px;font:600 13px "Segoe UI",system-ui,sans-serif;cursor:pointer;display:flex;
align-items:center;gap:6px}
.traitbar button img{width:22px;height:22px;object-fit:contain}
.traitbar button.on{background:var(--rust);color:#fff;border-color:var(--rust)}
#treewrap{position:relative;height:620px;background:#fbf7ee;border:1px solid var(--edge);
border-radius:12px;overflow:hidden;cursor:grab}
#treewrap.drag{cursor:grabbing}
#tree{width:100%;height:100%}
.tools{position:absolute;right:10px;top:10px;display:flex;gap:6px}
.tools button{width:34px;height:34px;border:1px solid var(--edge);background:#fff;border-radius:8px;
font-size:18px;cursor:pointer}
#nodecard{position:absolute;left:12px;bottom:12px;max-width:340px;display:none}
.legend{display:flex;gap:16px;font-size:13px;color:var(--muted);margin:8px 2px 0;flex-wrap:wrap}
.legend span i{display:inline-block;width:26px;height:4px;border-radius:2px;vertical-align:middle;
margin-right:6px}
.pods{display:flex;gap:10px;flex-direction:column;align-items:flex-start}
.pod{background:#f2e2a6;border:2px solid #d7c37a;border-radius:44px;padding:6px 18px 6px 14px;
display:flex;flex-direction:row;align-items:center;gap:6px;min-height:58px}
.pod .n:first-child{min-width:30px}
.pod .n{font-weight:800;font-size:13px;color:#6b5a2e}
.pea{width:42px;height:42px;display:flex;align-items:center;justify-content:center;
border-radius:50%;background:#fbf3d0;cursor:default}
.pea img{width:36px;height:36px;object-fit:contain}
.pea.q{color:#b3a78f;font-weight:800;font-size:18px}
.pea.dot{color:#c9b98a;font-size:24px}
.pea.me{outline:3px solid #d4a017;outline-offset:1px}
.ratio{display:flex;align-items:center;gap:10px;margin-top:12px;flex-wrap:wrap}
.bar{display:flex;height:16px;border-radius:8px;overflow:hidden;min-width:240px;flex:1;
max-width:420px;border:1px solid var(--edge)}
.bar div{height:100%}
.punnett{border-collapse:separate;border-spacing:4px;width:auto;margin-top:8px}
.punnett td,.punnett th{border:0;text-align:center;border-radius:8px;width:84px;height:54px}
.punnett th{background:#efe6d2}
.dom{background:#E3EFCF}.rec{background:#F6E3C4}
.tl{list-style:none;margin:0;padding:0 0 0 18px;border-left:3px solid var(--edge)}
.tl li{position:relative;margin:0 0 14px;padding-left:12px}
.tl li:before{content:"";position:absolute;left:-26px;top:5px;width:13px;height:13px;
border-radius:50%;background:var(--green);border:2px solid #fff;box-shadow:0 0 0 1px var(--edge)}
.tl li.now:before{background:var(--rust)}
.tl .w{font-size:12px;color:var(--muted)}
.lock{padding:26px;text-align:center;color:var(--muted)}
.lock b{display:block;font-size:17px;color:var(--ink);margin-bottom:4px}
#chrom{width:100%;height:560px}
.tip{position:fixed;pointer-events:none;background:#fffbe6;border:1px solid #c9b98a;border-radius:8px;
padding:8px 10px;font-size:13px;max-width:320px;box-shadow:0 2px 8px rgba(0,0,0,.12);display:none;
z-index:9}
footer{color:var(--muted);font-size:12px;padding:0 28px 26px}
a.lnk{color:var(--rust);font-weight:700;cursor:pointer;text-decoration:none}
@media (max-width:640px){header{padding:16px}main{padding:14px}nav{padding:0 12px}
#treewrap{height:480px}}
</style>
</head>
<body>
<header>
  <div class="pic" id="pic"></div>
  <div style="flex:1;min-width:260px">
    <h1 id="title"></h1>
    <div class="sub" id="sub"></div>
    <div class="origin" id="origin"></div>
    <div class="glance" id="glance"></div>
  </div>
</header>
<nav id="nav"></nav>
<main>
  <section id="s-overview"></section>
  <section id="s-tree">
    <div class="traitbar" id="treetraits"></div>
    <div id="treewrap"><svg id="tree"></svg>
      <div class="tools"><button id="zin" title="Zoom in">+</button><button id="zout"
        title="Zoom out">&minus;</button><button id="zfit" title="Fit">&#8634;</button></div>
      <div class="card" id="nodecard"></div></div>
    <div class="legend"><span><i style="background:#c0392b"></i>mother (seed parent)</span>
      <span><i style="background:#2e86c1"></i>father (pollen)</span>
      <span><i style="background:#8a7a52"></i>selfed (one parent)</span>
      <span>Drag to move · wheel to zoom · click a plant</span></div>
  </section>
  <section id="s-pods"></section>
  <section id="s-offspring"></section>
  <section id="s-genotype"></section>
  <section id="s-inherit"></section>
  <section id="s-chrom"></section>
  <section id="s-life"></section>
  <section id="s-about"></section>
</main>
<footer id="foot"></footer>
<div class="tip" id="tip"></div>
<script id="goi-view" type="application/json">{{VIEW}}</script>
<script type="application/x-goi-plant" id="goi-plant" data-sig="{{SIG}}">
{{PAYLOAD}}
</script>
<script>
(function(){
const V = JSON.parse(document.getElementById('goi-view').textContent);
const F = V.focus, P = V.plants, T = V.traits;
const TN = {}; T.forEach(t=>TN[t.key]=t);
const $ = id=>document.getElementById(id);
const esc = s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function icon(k,f,cls){const u=V.icons[k+':'+f];return u?`<img src="${u}" alt="${esc(f)}" class="${cls||''}">`:esc(f);}
function known(p,k){return p && p.known ? p.known[k] : null;}
function isDom(k,f){return TN[k] && TN[k].dom===f;}
const STAGES=['seed','seedling','young plant','growing','budding','flowering','pods forming','ripe pods'];
const tip=$('tip');
function showTip(e,html){tip.innerHTML=html;tip.style.display='block';moveTip(e);}
function moveTip(e){tip.style.left=Math.min(e.clientX+14,innerWidth-340)+'px';tip.style.top=(e.clientY+14)+'px';}
function hideTip(){tip.style.display='none';}

// ---------- header ----------
$('title').textContent='Plant '+F.id;
$('sub').textContent=[F.gen, V.garden, V.date].filter(Boolean).join(' · ')
  + (F.imported ? (F.imported.orig_id!=null ? ` · imported: plant ${F.imported.orig_id} from »${F.imported.garden}«` : ' · descended from an imported plant') : '');
$('pic').innerHTML = V.pics[String(F.id)] ? `<img src="${V.pics[String(F.id)]}" alt="">`
  : '<span class="none">?</span>';
const link = id => id==null?'?':`<a class="lnk" data-go="${id}">plant ${id}</a>`;
$('origin').innerHTML = F.mom==null ? 'A starter seed: its parents are not known.'
  : F.selfed ? `Selfed: grown from a seed of ${link(F.mom)}'s own pollen.`
  : `♀ ${link(F.mom)} &times; ♂ ${link(F.dad)}`;
$('glance').innerHTML = T.map(t=>{const f=known(P[String(F.id)],t.key);
  return `<div class="chip" title="${esc(t.name)}">${f?icon(t.key,f):'<span class="q">?</span>'}<span>${f?esc(f):esc(t.name)}</span></div>`;}).join('');

// ---------- tabs ----------
const TABS=[['overview','Overview'],['tree','Family tree'],['pods','Pods & siblings'],
 ['offspring','Offspring'],['genotype','Genotype'],['inherit','Inheritance'],['chrom','Chromosome map'],['life','Life story'],['about','About']];
$('nav').innerHTML=TABS.map(([k,n])=>`<button data-tab="${k}" class="${(!V.revealed&&(k==='genotype'||k==='chrom'||k==='inherit'))?'locked':''}">${n}</button>`).join('');
function tab(k){document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.tab===k));
  document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id==='s-'+k));
  if(k==='tree') fitTree(); history.replaceState(null,'','#'+k);}
$('nav').addEventListener('click',e=>{const b=e.target.closest('button');if(b)tab(b.dataset.tab);});
document.addEventListener('click',e=>{const a=e.target.closest('[data-go]');if(a){treeRoot=String(a.dataset.go);tab('tree');drawTree();}});

// ---------- overview ----------
(function(){
  const me=P[String(F.id)];
  let rows=T.map(t=>{const f=known(me,t.key);
    return `<tr><td style="width:46px">${f?icon(t.key,f):'<span class="muted" style="font-weight:800;font-size:20px">?</span>'}</td>
    <td><b>${esc(t.name)}</b></td><td>${f?esc(f)+(isDom(t.key,f)?' <span class="muted">(dominant form)</span>':' <span class="muted">(recessive form)</span>'):'<span class="muted">not seen yet</span>'}</td></tr>`;}).join('');
  const st=[];
  if(F.stage!=null) st.push(['Stage', F.alive===false?'withered':STAGES[F.stage]||('stage '+F.stage)]);
  if(F.age!=null) st.push(['Age', F.age+' days']);
  if(F.health!=null) st.push(['Health', F.health+' %']);
  if(F.water!=null) st.push(['Water', F.water+' %']);
  if(F.pods_total) st.push(['Pods', (F.pods_total-(F.pods_left||0))+' of '+F.pods_total+' harvested']);
  const nSib=V.siblings_pods.reduce((a,p)=>a+p.items.length,0);
  st.push(['Siblings (peas of the same cross)', nSib||'—']);
  const nKids=Object.values(P).filter(p=>String(p.mom)===String(F.id)||String(p.dad)===String(F.id)).length;
  st.push(['Offspring grown', nKids||'—']);
  $('s-overview').innerHTML=`<div class="card"><h2>The seven characters</h2><table>${rows}</table></div>
   <div class="card"><h2>At a glance</h2><div class="grid">${st.map(([a,b])=>`<div class="stat"><span class="muted">${esc(a)}</span><b>${esc(b)}</b></div>`).join('')}</div></div>`;
})();

// ---------- family tree ----------
let treeRoot=String(F.id), treeTrait='flower_color';
const svgNS='http://www.w3.org/2000/svg';
const tsvg=$('tree'); let vb={x:0,y:0,w:1000,h:600}, treeBox=null;
function traitButtons(el,cur,cb){el.innerHTML=T.map(t=>`<button data-k="${t.key}" class="${t.key===cur?'on':''}">${icon(t.key,t.dom)}${esc(t.name)}</button>`).join('');
  el.onclick=e=>{const b=e.target.closest('button');if(!b)return;el.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));cb(b.dataset.k);};}
traitButtons($('treetraits'),treeTrait,k=>{treeTrait=k;drawTree(true);});
function el(n,a,parent){const e=document.createElementNS(svgNS,n);for(const k in a)e.setAttribute(k,a[k]);if(parent)parent.appendChild(e);return e;}
function drawTree(keepView){
  tsvg.innerHTML='';
  // build: root at the bottom, parents above
  const nodes=[], edges=[];
  function build(id,depth){
    const p=P[id]; const n={id,depth,kids:[]}; nodes.push(n);
    if(p && depth<__DEPTH__ && p.mom!=null){
      const par = String(p.mom)===String(p.dad) ? [[p.mom,'self']] : [[p.mom,'mom'],[p.dad,'dad']];
      par.forEach(([q,kind])=>{ if(q==null) return; const c=build(String(q),depth+1); n.kids.push(c); edges.push([n,c,kind]); });
    }
    return n;
  }
  const root=build(treeRoot,0);
  // x by leaves
  let leaf=0; const GX=118, GY=130;
  (function place(n){ if(!n.kids.length){n.x=leaf++*GX;} else {n.kids.forEach(place); n.x=(n.kids[0].x+n.kids[n.kids.length-1].x)/2;} })(root);
  const maxD=Math.max(...nodes.map(n=>n.depth));
  nodes.forEach(n=>n.y=(maxD-n.depth)*GY);
  const g=el('g',{},tsvg);
  // generation bands
  for(let d=0; d<=maxD; d++){
    const y=(maxD-d)*GY; const any=nodes.find(n=>n.depth===d); const p=P[any.id]||{};
    if(d===0) el('rect',{x:-90,y:y-46,width:Math.max(leaf*GX,GX)+120,height:92,rx:14,fill:'#f6dadd'},g);
    const t=el('text',{x:-80,y:y+5,'font-size':15,'font-weight':700,fill:'#7a6040'},g); t.textContent=p.gen||'';
  }
  const COL={mom:'#c0392b',dad:'#2e86c1',self:'#8a7a52'};
  edges.forEach(([a,b,kind])=>{
    const y0=a.y-28, y1=b.y+28, my=(y0+y1)/2;
    el('path',{d:`M${a.x},${y0} C${a.x},${my} ${b.x},${my} ${b.x},${y1}`,fill:'none',stroke:COL[kind],'stroke-width':3.2,'stroke-linecap':'round'},g);
  });
  nodes.forEach(n=>{
    const p=P[n.id]; const f=known(p,treeTrait);
    const ng=el('g',{transform:`translate(${n.x},${n.y})`,style:'cursor:pointer'},g);
    el('circle',{r:28,fill:'#efe6d2',stroke:n.id===String(F.id)?'#d4a017':'#8B4226','stroke-width':n.id===String(F.id)?4:2.4},ng);
    const al = p && p.alleles ? allelesText(p, treeTrait) : null;
    if(f && V.icons[treeTrait+':'+f]) el('image',{href:V.icons[treeTrait+':'+f],x:-21,y:-21,width:42,height:42},ng);
    else { const t=el('text',{y:8,'text-anchor':'middle','font-size':22,'font-weight':800,fill:'#b3a78f'},ng); t.textContent=p?'?':'·'; }
    const lb=el('text',{x:34,y:al&&V.revealed?-2:6,'font-size':14,'font-weight':700,fill:'#2d1a0a'},ng); lb.textContent=String(n.id);
    if(V.revealed && al){ const t=el('text',{x:34,y:16,'font-size':13,'font-weight':800,fill:'#8B4226'},ng); t.textContent=al; }
    ng.addEventListener('click',ev=>{ev.stopPropagation();nodeCard(n.id);});
  });
  // (measured from the layout: a hidden tab has no bounding box)
  const xs=nodes.map(n=>n.x), ys=nodes.map(n=>n.y);
  const x0=Math.min(...xs)-110, x1=Math.max(...xs)+90, y0=Math.min(...ys)-60, y1=Math.max(...ys)+60;
  treeBox={x:x0,y:y0,w:Math.max(x1-x0,420),h:Math.max(y1-y0,260)};
  if(treeBox.w===420) treeBox.x=(x0+x1)/2-210;
  if(!keepView) fitTree();
  else applyVB();
}
function allelesText(p,k){const t=TN[k];if(!p.alleles)return null;return t.loci.map(l=>p.alleles[l]?p.alleles[l].join('/'):'?').join(' ');}
function applyVB(){tsvg.setAttribute('viewBox',`${vb.x} ${vb.y} ${vb.w} ${vb.h}`);}
function fitTree(){ if(!treeBox) return; const r=tsvg.getBoundingClientRect(); if(!r.width) return; const ar=r.width/r.height;
  let w=treeBox.w,h=treeBox.h; if(w/h<ar) w=h*ar; else h=w/ar;
  vb={x:treeBox.x-(w-treeBox.w)/2,y:treeBox.y-(h-treeBox.h)/2,w,h}; applyVB(); }
function zoom(f,cx,cy){ const nx=cx==null?vb.x+vb.w/2:cx, ny=cy==null?vb.y+vb.h/2:cy;
  vb={x:nx-(nx-vb.x)*f,y:ny-(ny-vb.y)*f,w:vb.w*f,h:vb.h*f}; applyVB(); }
$('zin').onclick=()=>zoom(0.8); $('zout').onclick=()=>zoom(1.25); $('zfit').onclick=()=>{treeRoot=String(F.id);drawTree();$('nodecard').style.display='none';};
const wrap=$('treewrap'); let drag=null;
wrap.addEventListener('wheel',e=>{e.preventDefault(); const r=tsvg.getBoundingClientRect();
  const cx=vb.x+(e.clientX-r.left)/r.width*vb.w, cy=vb.y+(e.clientY-r.top)/r.height*vb.h; zoom(e.deltaY<0?0.88:1.14,cx,cy);},{passive:false});
wrap.addEventListener('mousedown',e=>{if(e.target.closest('.tools,#nodecard'))return;drag={x:e.clientX,y:e.clientY,vx:vb.x,vy:vb.y};wrap.classList.add('drag');});
addEventListener('mousemove',e=>{if(!drag)return;const r=tsvg.getBoundingClientRect();
  vb.x=drag.vx-(e.clientX-drag.x)/r.width*vb.w; vb.y=drag.vy-(e.clientY-drag.y)/r.height*vb.h; applyVB();});
addEventListener('mouseup',()=>{drag=null;wrap.classList.remove('drag');});
wrap.addEventListener('click',e=>{if(!e.target.closest('#nodecard'))$('nodecard').style.display='none';});
function nodeCard(id){
  const p=P[id]; const c=$('nodecard'); c.style.display='block';
  if(!p){c.innerHTML=`<h2>Plant ${esc(id)}</h2><div class="muted">No record in this file.</div>`;return;}
  const par = p.mom==null?'starter seed':(String(p.mom)===String(p.dad)?`selfed (${link(p.mom)})`:`♀ ${link(p.mom)} × ♂ ${link(p.dad)}`);
  c.innerHTML=`<h2>Plant ${esc(id)} <span class="muted" style="font-size:14px">${esc(p.gen)}</span></h2>
   <div style="margin-bottom:8px">${par}</div>
   <div style="display:flex;gap:6px;flex-wrap:wrap">${T.map(t=>{const f=known(p,t.key);return `<span class="chip" title="${esc(t.name)}">${f?icon(t.key,f):'<span class="q">?</span>'}${(V.revealed&&p.alleles)?'<b>'+esc(allelesText(p,t.key))+'</b>':''}</span>`;}).join('')}</div>
   ${id!==treeRoot?`<div style="margin-top:10px"><a class="lnk" data-go="${id}">Show its own family tree</a></div>`:''}`;
}

// ---------- pods ----------
function podsView(pods, title, mark, trait){
  if(!pods.length) return `<div class="lock"><b>No harvested pods</b>${esc(title)}</div>`;
  let dom=0, rec=0;
  const html=pods.map(pd=>{
    const peas=pd.items.map(it=>{
      let f=null; const p=it.plant!=null?P[String(it.plant)]:null;
      if(V.seed_traits.includes(trait)) f=it.seed?it.seed[trait]:null;
      else f=p?known(p,trait):null;
      if(f){ if(isDom(trait,f)) dom++; else rec++; }
      const me = mark!=null && it.plant!=null && String(it.plant)===String(mark);
      const cls = 'pea'+(me?' me':'')+(f?'':(it.plant!=null?' q':' dot'));
      const tt = it.plant!=null?`plant ${it.plant}`:'a pea not sown';
      return `<div class="${cls}" title="${esc(tt)}">${f?icon(trait,f):(it.plant!=null?'?':'•')}</div>`;
    }).join('');
    const who = pd.donor==null?'':`<span class="muted" style="font-size:11px">${pd.donor==null?'':'♂ #'+esc(pd.donor)}</span>`;
    return `<div class="pod"><span class="n">#${esc(pd.pod)}</span>${peas}<span class="n" style="margin-left:6px">${pd.items.length} peas</span>${who}</div>`;
  }).join('');
  const tot=dom+rec, t=TN[trait];
  const ratio = rec? (dom/rec).toFixed(2)+' : 1' : (dom? 'all '+t.dom : '');
  const bar = tot?`<div class="ratio"><b>${dom} ${esc(t.dom)} : ${rec} ${esc(t.rec)}</b>
     <div class="bar"><div style="width:${100*dom/tot}%;background:#9bc46b"></div><div style="width:${100*rec/tot}%;background:#e9b87a"></div></div>
     <span class="muted">${ratio}</span></div>`:'<div class="ratio muted">This trait has not shown yet in these peas or plants.</div>';
  return `<div class="pods">${html}</div>${bar}`;
}
let podTrait='flower_color', offTrait='flower_color';
function drawPods(){
  const has = V.siblings_pods.length;
  $('s-pods').innerHTML=`<div class="card"><h2>Pods & siblings</h2>
   <div class="muted" style="margin-bottom:10px">${F.mom==null?'A starter seed has no recorded pod.':
   `The pods of ${link(F.mom)} from this ${F.selfed?'selfing':'cross'}: every pea, and the plant each one became (if sown). Plant ${esc(F.id)} is framed in gold.`}</div>
   <div class="traitbar" id="podtraits"></div><div id="podsbox"></div></div>`;
  traitButtons($('podtraits'),podTrait,k=>{podTrait=k;$('podsbox').innerHTML=podsView(V.siblings_pods,'',F.id,podTrait);});
  $('podsbox').innerHTML=podsView(V.siblings_pods,' — none recorded for this cross.',F.id,podTrait);
}
function drawOffspring(){
  const fath = V.fathered.length?`<h3>As a father</h3><div>Its pollen went to ${V.fathered.map(link).join(', ')}: open their files, or click to see their family.</div>`:'';
  $('s-offspring').innerHTML=`<div class="card"><h2>Its own pods</h2>
   <div class="traitbar" id="offtraits"></div><div id="offbox"></div>${fath}</div>`;
  traitButtons($('offtraits'),offTrait,k=>{offTrait=k;$('offbox').innerHTML=podsView(V.own_pods,'',null,offTrait);});
  $('offbox').innerHTML=podsView(V.own_pods,' — this plant has not given seeds yet.',null,offTrait);
}

// ---------- genotype ----------
const LOCKED = `<div class="card lock"><b>The alleles were not shown in this garden.</b>
  They appear here once »Show alleles« is ticked in the game (TIE or Genotype Viewer) — and then no laws or achievements can be won in that garden any more.</div>`;
let gTrait='flower_color';
function gametes(a){return a?[a[0],a[1]]:['?','?'];}
function drawGenotype(){
  if(!V.revealed){ $('s-genotype').innerHTML=LOCKED+curioCard(); return; }
  const me=P[String(F.id)], mo=F.mom!=null?P[String(F.mom)]:null, fa=F.dad!=null&&!F.selfed?P[String(F.dad)]:null;
  const cols=[['This plant',me],[F.selfed?'Parent (selfed) #'+F.mom:'Mother #'+(F.mom??'?'),mo]];
  if(!F.selfed) cols.push(['Father #'+(F.dad??'?'),fa]);
  const head=cols.map(([n])=>`<th>${esc(n)}</th>`).join('');
  const rows=T.map(t=>`<tr data-k="${t.key}" style="cursor:pointer${t.key===gTrait?';background:#f3ead6':''}"><td><b>${esc(t.name)}</b></td>${cols.map(([n,p])=>{
    const f=known(p,t.key); return `<td>${f?icon(t.key,f):'<span class="muted">?</span>'} <span class="al">${p&&p.alleles?esc(allelesText(p,t.key)):'–'}</span></td>`;}).join('')}</tr>`).join('');
  // Punnett square of the parents' cross, one gene at a time
  const t=TN[gTrait]; let pun='';
  if(mo && mo.alleles){
    const fat = F.selfed? mo : fa;
    if(fat && fat.alleles){
      pun = t.loci.map(l=>{
        const m=gametes(mo.alleles[l]), f=gametes(fat.alleles[l]);
        const cell=(x,y)=>{const pair=[x,y].sort((a,b)=>(a===a.toUpperCase()?0:1)-(b===b.toUpperCase()?0:1)||0);
          const domC = /^[A-Z]/.test(pair[0]); return `<td class="${domC?'dom':'rec'}"><span class="al">${esc(pair.join('/'))}</span></td>`;};
        return `<h3>Gene ${esc(l)}</h3><table class="punnett"><tr><th></th><th>♂ ${esc(f[0])}</th><th>♂ ${esc(f[1])}</th></tr>
          <tr><th>♀ ${esc(m[0])}</th>${cell(m[0],f[0])}${cell(m[0],f[1])}</tr>
          <tr><th>♀ ${esc(m[1])}</th>${cell(m[1],f[0])}${cell(m[1],f[1])}</tr></table>`;}).join('');
    }
  }
  $('s-genotype').innerHTML=`<div class="card"><h2>Alleles</h2><table><tr><th>Trait</th>${head}</tr>${rows}</table>
   <div class="muted" style="margin-top:8px">Capital letter: dominant allele (e.g. A) · small letter: recessive (e.g. a). Click a trait for its Punnett square.</div></div>
   <div class="card"><h2>Punnett square of the parents' cross: ${esc(t.name)}</h2>${pun||'<div class="muted">The parents\' alleles are not in this file (a starter seed).</div>'}
   <div class="muted" style="margin-top:6px">Green: the dominant form shows · orange: the recessive form.</div></div>`;
  $('s-genotype').querySelectorAll('tr[data-k]').forEach(r=>r.onclick=()=>{gTrait=r.dataset.k;drawGenotype();});
  $('s-genotype').insertAdjacentHTML('beforeend', curioCard());
}
// ---------- the Curiosity Garden's invented genes ----------
function curioCard(){
  const C=V.curio; if(!C) return '';
  const sh=C.shows.length?C.shows.map(x=>`<li><b>${esc(x.name)}</b>: ${esc(x.what)}</li>`).join(''):'<li class="muted">no invented gene shows on it</li>';
  const g=C.genes.length?`<table><tr><th>Gene</th><th>Mutation</th><th>Inheritance</th><th>Where</th><th>This plant</th></tr>${C.genes.map(x=>`<tr><td><b>${esc(x.sym)}</b></td><td>${esc(x.name)}</td><td>${esc(x.inh)}</td><td>chromosome ${esc(x.chrom)}, ${esc(x.mb)} Mb${x.landmark?' (near '+esc(x.landmark)+', about '+Math.round((x.r||0.5)*100)+' % recombination)':''}</td><td><span class="al">${esc(x.alleles)}</span></td></tr>`).join('')}</table><div class="muted" style="margin-top:6px">Mutant allele: the gene's symbol · normal allele: +</div>`
    :(C.revealed?'<div class="muted">It carries no invented gene.</div>':'<div class="muted">Its invented genes are hidden like all its genes (»Show alleles« in the game).</div>');
  return `<div class="card"><h2>✦ Curiosity Garden: invented genes</h2><p>These genes were made up in the game's Gene Workshop; they follow the real rules of inheritance.</p><h3>It shows</h3><ul>${sh}</ul><h3>Its invented genes</h3>${g}</div>`;
}

// ---------- inheritance (the TIE's diagram, one trait at a time) ----------
let iTrait=null;
function drawInherit(){
  if(!V.revealed){ $('s-inherit').innerHTML=LOCKED; return; }
  const keys=T.map(t=>t.key).filter(k=>V.inherit&&V.inherit[k]);
  if(!keys.length){ $('s-inherit').innerHTML='<div class="card muted">No genotype recorded for this plant.</div>'; return; }
  if(!iTrait||!V.inherit[iTrait]){
    const me=P[String(F.id)];
    iTrait=keys.find(k=>{const t=TN[k]; const a=me&&me.alleles&&me.alleles[t.loci[0]]; return a&&a[0]!==a[1];})||keys[0];
  }
  const btns=keys.map(k=>`<button class="${k===iTrait?'on':''}" data-it="${k}">${esc(TN[k].name)}</button>`).join('');
  $('s-inherit').innerHTML=`<div class="card"><h2>How it inherits: ${esc(TN[iTrait].name)}</h2>
   <div class="traitbar">${btns}</div>${V.inherit[iTrait]}
   <div class="muted" style="margin-top:8px">From its parents to this plant, and the four ways its own elements meet in its seeds when it pollinates itself: genotype (the kinds) and phenotype (the looks).</div></div>`;
  $('s-inherit').querySelectorAll('[data-it]').forEach(b=>b.onclick=()=>{iTrait=b.dataset.it;drawInherit();});
}

// ---------- chromosome map ----------
function drawChrom(){
  if(!V.revealed){ $('s-chrom').innerHTML=LOCKED; return; }
  const C=V.chrom, me=P[String(F.id)];
  const nums=Object.keys(C.chroms).sort((a,b)=>a-b);
  const maxL=Math.max(...nums.map(n=>C.chroms[n][0]));
  const W=980, H=540, top=78, len=400, gap=W/(nums.length+0.6);
  const PASTEL=["#F6C8C2","#F8DDB0","#F3EAA8","#CDE8B5","#BFE3E0","#C9D4F2","#E2CDEE"];
  let s=`<svg id="chrom" viewBox="0 0 ${W} ${H}">`;
  nums.forEach((n,i)=>{
    const [L,cen,lg]=C.chroms[n]; const x=gap*(i+0.7), h=len*L/maxL, th=34;
    const yc=top+cen*h;
    s+=`<rect x="${x-th/2}" y="${top}" width="${th}" height="${yc-top-6}" rx="${th/2}" fill="${PASTEL[i%7]}" stroke="#8a7a52" stroke-width="2"/>`;
    s+=`<rect x="${x-th/2}" y="${yc+6}" width="${th}" height="${top+h-yc-6}" rx="${th/2}" fill="${PASTEL[i%7]}" stroke="#8a7a52" stroke-width="2"/>`;
    s+=`<circle cx="${x}" cy="${yc}" r="12" fill="#8a7a52"/>`;
    s+=`<text x="${x}" y="${top-38}" text-anchor="middle" font-size="16" font-weight="800" fill="#2d1a0a">Chr ${n}</text>`;
    s+=`<text x="${x}" y="${top-18}" text-anchor="middle" font-size="12" fill="#7a6040">${esc(lg)} · ${L} Mb</text>`;
    let lastY=-1e9;
    C.loci.filter(l=>String(l[0])===n).sort((p,q)=>p[1]-q[1]).forEach((l,j)=>{
      const yg=top+h*l[1]/L; const y=Math.max(yg,lastY+40); lastY=y;
      const a=me&&me.alleles&&me.alleles[l[2]]?me.alleles[l[2]].join('/'):'';
      const info=`<b>${esc(l[4])}</b> — gene <b>${esc(l[2])}</b> at ${l[1]} Mb<br>${esc(l[5])}<br><i>${esc(l[6])}</i>${a?'<br>This plant: <b>'+esc(a)+'</b>':''}`;
      s+=`<g class="locus" data-info="${esc(info)}" style="cursor:help"><polyline points="${x+th/2},${yg} ${x+th/2+8},${yg} ${x+th/2+14},${y} ${x+th/2+18},${y}" fill="none" stroke="#8B4226" stroke-width="2"/>
       <circle cx="${x}" cy="${yg}" r="7" fill="#8B4226" stroke="#fff" stroke-width="2"/>
       <text x="${x+th/2+22}" y="${y+5}" font-size="14" font-weight="800" fill="#8B4226">${esc(l[2])}</text>
       <text x="${x+th/2+22}" y="${y+21}" font-size="13" font-weight="700" fill="#2d1a0a">${esc(a)}</text></g>`;
    });
  });
  // the Curiosity Garden's invented genes this plant carries, on the left
  if(V.curio&&V.curio.genes.length){
    nums.forEach((n,i)=>{
      const [L]=C.chroms[n]; const x=gap*(i+0.7), h=len*L/maxL, th=34;
      V.curio.genes.filter(gq=>String(gq.chrom)===n).forEach(gq=>{
        const yg=top+h*gq.mb/L;
        const info=`<b>✦ ${esc(gq.name)}</b> — invented gene <b>${esc(gq.sym)}</b> at ${esc(gq.mb)} Mb<br>${esc(gq.what)} (${esc(gq.inh)})<br>This plant: <b>${esc(gq.alleles)}</b>`;
        s+=`<g class="locus" data-info="${esc(info)}" style="cursor:help"><line x1="${x-th/2}" y1="${yg}" x2="${x-th/2-14}" y2="${yg}" stroke="#5a3478" stroke-width="2"/>
          <circle cx="${x}" cy="${yg}" r="6" fill="#5a3478" stroke="#fff" stroke-width="2"/>
          <text x="${x-th/2-18}" y="${yg+5}" text-anchor="end" font-size="13" font-weight="800" fill="#5a3478">${esc(gq.sym)}</text></g>`;
      });
    });
  }
  s+='</svg>';
  const links=(C.links||[]).map(x=>`<li>${esc(x.text)}</li>`).join('');
  $('s-chrom').innerHTML=`<div class="card"><h2>The seven pea chromosomes</h2>
    <div class="muted" style="margin-bottom:6px">Where the genes of Mendel's seven characters sit, with this plant's alleles. Rest the mouse on a gene for more.</div>${s}
    ${links?'<h3>Linked genes</h3><ul>'+links+'</ul>':''}<div class="muted" style="font-size:12px">After ${esc(C.paper)}</div></div>`;
  $('s-chrom').querySelectorAll('.locus').forEach(g=>{g.addEventListener('mousemove',e=>showTip(e,g.dataset.info));g.addEventListener('mouseleave',hideTip);});
}

// ---------- life story ----------
function drawLife(){
  const ICON={sow:'🌱',emasc:'✂️',pollen:'🖌️',weevil:'🐞',harvest:'🫛',visit:'🐝',now:'📍'};
  const li=V.timeline.map(e=>`<li class="${e.icon==='now'?'now':''}"><div class="w">${esc(e.when)}</div>${ICON[e.icon]||''} ${esc(e.what)}</li>`).join('');
  const notes=V.notes.length?`<div class="card"><h2>Notes</h2>${V.notes.map(n=>`<p><span class="muted">${esc(n.when)}</span><br>${esc(n.text)}</p>`).join('')}</div>`:'';
  $('s-life').innerHTML=`<div class="card"><h2>Life story</h2>${li?`<ul class="tl">${li}</ul>`:'<div class="muted">This plant\'s life was not recorded in detail (it grew before this file was made, or in an older version of the game).</div>'}</div>${notes}`;
}

// ---------- about ----------
$('s-about').innerHTML=`<div class="card"><h2>About this file</h2>
 <p>This page was exported from <b>Garden of Inheritance</b>, a game about Gregor Mendel's pea experiments in the garden of St Thomas's Abbey in Brno (1856–1863).
 It shows what was seen of plant ${esc(F.id)} in the garden${V.garden?' »'+esc(V.garden)+'«':''}: traits not discovered yet stay »?«.</p>
 <h3>The seven characters</h3><p>Mendel followed seven pairs of contrasting characters: the shape and colour of the seeds, the colour of the flowers (with the seed coat), the form and colour of the pods, the position of the flowers and the length of the stem. In each pair one form is <b>dominant</b>: the hybrids all show it, while the other, <b>recessive</b> form returns in their offspring, about one in four.</p>
 <h3>Growing this plant again</h3><p>In Garden of Inheritance, choose <b>File &rarr; Import Plant (.html)…</b> (or <b>Import plant (.html)…</b> in the seed window of the Plant button) and pick this file. A seed of exactly this plant appears in your seed bags, and its whole family comes with it into the TIE. (An edited file can't be imported.) Plants brought in this way don't count for missions and achievements.</p></div>`;
$('foot').textContent=`Exported ${V.exported} · Garden of Inheritance`;

drawPods(); drawOffspring(); drawGenotype(); drawInherit(); drawChrom(); drawLife();
drawTree();
const start=(location.hash||'#overview').slice(1); tab(TABS.some(t=>t[0]===start)?start:'overview');
addEventListener('resize',()=>{ if($('s-tree').classList.contains('on')) fitTree(); });
})();
</script>
</body>
</html>
""".replace("__DEPTH__", str(TREE_DEPTH)).replace("__SHOWAL__", "true")


# --------------------------------------------------------------------------
# imported plants: they and all their offspring stay out of missions and
# achievements (whichever side, mother or father, the import came in on)
# --------------------------------------------------------------------------
_PARENT_KEYS = ("mother_id", "father_id", "seed_parent_id", "pollen_parent_id")


def imported_ids(plants):
    """{str(id)} of the imported plants in `plants` ({id: record}) and of
    every plant descended from one (on the mother's or the father's side)."""
    out = {str(k) for k, s in (plants or {}).items()
           if isinstance(s, dict) and s.get("imported")}
    if not out:
        return out
    changed = True
    while changed:
        changed = False
        for k, s in plants.items():
            if str(k) in out or not isinstance(s, dict):
                continue
            for pk in _PARENT_KEYS + ("mom", "dad"):
                v = s.get(pk)
                if v not in (None, "", -1) and str(v) in out:
                    out.add(str(k))
                    changed = True
                    break
    return out


def app_imported_ids(app):
    """imported_ids for the garden: the archive and the plants growing now."""
    plants = dict(((getattr(app, "archive", {}) or {}).get("plants") or {}))
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    for t in tiles:
        p = getattr(t, "plant", None)
        if p is None or getattr(p, "id", None) is None:
            continue
        rec = dict(plants.get(str(p.id)) or {})
        for k in _PARENT_KEYS:
            if getattr(p, k, None) is not None:
                rec[k] = getattr(p, k)
        if getattr(p, "imported", None):
            rec["imported"] = p.imported
        plants[str(p.id)] = rec
    return imported_ids(plants)


def without_imported(plants, imp=None):
    """`plants` ({id: record}) without the imported plants and their kin."""
    imp = imported_ids(plants) if imp is None else imp
    if not imp:
        return plants
    return {k: s for k, s in plants.items() if str(k) not in imp}


def import_plant_file(app, path):
    """Brings the plant of an exported file into the garden: one seed of it
    (a clone: the same alleles), in a seed bag of its own, and its family
    into the archive (new numbers, each noted with its old one and its
    garden). Returns the seed. Raises ValueError for a file that isn't a
    plant file or was changed."""
    from inventory import Seed
    data = read_plant_file(path)
    plants = data.get("plants") or {}
    focus = str(data.get("id"))
    if focus not in plants:
        raise ValueError("The plant is missing from this file.")
    garden = str(data.get("garden") or "").strip() or "another garden"
    when = data.get("exported") or ""

    def _key(k):
        try:
            return (0, int(k))
        except Exception:
            return (1, str(k))
    idmap = {}
    for oid in sorted(plants, key=_key):
        if oid != focus:
            idmap[oid] = app._next_id()

    def m(v):
        if v in (None, "", -1):
            return None
        return idmap.get(str(v))

    arch = app.archive.setdefault("plants", {})
    for oid, s in plants.items():
        if oid == focus:
            continue
        ns = json.loads(json.dumps(s))
        nid = idmap[oid]
        ns["id"] = nid
        for k in _PARENT_KEYS:
            ns[k] = m(s.get(k))
        a, b = ns.get("mother_id"), ns.get("father_id")
        if a is not None and b is not None and a != b:
            ns["mother_id"], ns["father_id"] = min(a, b), max(a, b)
        for k in ("ancestry", "paternal_ancestry"):
            ns[k] = [m(x) for x in (s.get(k) or []) if m(x) is not None]
        ns["imported"] = {"garden": garden, "orig_id": s.get("id"), "exported": when}
        arch[str(nid)] = ns

    fs = plants[focus]
    sp = fs.get("seed_parent_id")
    pp = fs.get("pollen_parent_id")
    if sp in (None, "", -1):
        sp, pp = fs.get("mother_id"), fs.get("father_id")
    selfed = sp not in (None, "", -1) and str(sp) == str(pp)
    gen = str(fs.get("generation") or "F0")
    try:
        prev = f"F{max(0, int(gen.lstrip('Ff')) - 1)}"
    except Exception:
        prev = "F0"
    tag = f"imp-{focus}-{garden}-{when}"
    import time as _time
    seed = Seed(name=f"Plant {fs.get('id')} from {garden}",
                id=f"IMP{_time.strftime('%Y%m%d%H%M%S')}{len(idmap):03d}",
                source_id=m(sp), donor_id=None if selfed else m(pp),
                traits=dict(fs.get("traits") or {}), generation=prev,
                pod_index=int(fs.get("source_pod_index") or 0),
                genotype={k: list(v) for k, v in (fs.get("genotype") or {}).items()},
                ancestry=[m(x) for x in (fs.get("ancestry") or []) if m(x) is not None])
    seed.import_info = {"garden": garden, "orig_id": fs.get("id"), "exported": when,
                        "generation": gen, "tag": tag}
    try:
        app.inventory._items_seeds.append(seed)
    except Exception:
        pass
    app.harvest_inventory.append(seed)
    return seed
