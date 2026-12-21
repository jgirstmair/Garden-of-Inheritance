"""
Missions — goals a player can pursue in Mendel's garden besides the laws.

Each mission is a small description (title, aim, Mendel's own experiment,
how to do it) plus a check function that reads the garden's records — the
archive of every plant (its mother, its father, the traits seen so far),
the plants growing now and the seeds harvested — and reports the progress
as a checklist.

A mission is accepted on the missions board; accepting starts a new
garden for it (app._active_mission, saved with the garden). Only the
active mission is checked, and it completes by itself (an achievement and
Abbot Cyril's congratulations) once its check passes. The active mission
is shown in the main window's side bar; clicking it opens its card.

Only plain observation counts: in a garden where the genotype was revealed
no mission can be completed (as with the laws and achievements), and
Abbot Cyril's practice garden (the tutorial) never counts.

To add a mission: write a check function returning a Progress, add an
entry to MISSIONS, and an achievement of the same key to
GardenApp.ACHIEVEMENTS (group "Missions").
"""

import math
import tkinter as tk

# (trait key, name, dominant form, recessive form)
TRAITS = [
    ("flower_color", "flower colour", "purple", "white"),
    ("seed_shape", "seed shape", "round", "wrinkled"),
    ("seed_color", "seed colour", "yellow", "green"),
    ("plant_height", "plant height", "tall", "short"),
    ("pod_shape", "pod shape", "inflated", "constricted"),
    ("pod_color", "pod colour", "green", "yellow"),
    ("flower_position", "flower position", "axial", "terminal"),
]
SEED_TRAITS = ("seed_shape", "seed_color")
_TRAIT_NAME = {k: n for k, n, _d, _r in TRAITS}

# offspring needed in each direction of a reciprocal cross
RECIPROCAL_NEED_PLANTS = 5     # offspring plants grown from the crossed seeds
                               # (each must have shown the trait)
RECIPROCAL_NEED_SEEDS = 10     # or harvested seeds, for seed shape / colour

WATCH_MS = 4000                # how often the missions are checked


def _click(app, widget, fn):
    """A click that acts when the mouse button is released over the widget
    (the game's _bind_click): rebuilding or closing the window while the
    button is still pressed over it crashed Tk on the Mac."""
    b = getattr(app, "_bind_click", None)
    if b is not None:
        b(widget, fn)
    else:
        widget.bind("<Button-1>", lambda e: fn())


def _click_area(app, area, fn):
    """`area` and everything inside it act as one button: pressed anywhere
    in it, released anywhere in it (after Tk has handled the release, as
    with _click)."""
    st = {"armed": False}

    def _press(e=None):
        st["armed"] = True

    def _release(e=None):
        if not st["armed"]:
            return
        st["armed"] = False
        try:
            x0, y0 = area.winfo_rootx(), area.winfo_rooty()
            inside = (x0 <= e.x_root < x0 + area.winfo_width()
                      and y0 <= e.y_root < y0 + area.winfo_height())
        except Exception:
            inside = True
        if inside:
            try:
                area.after_idle(fn)
            except Exception:
                fn()

    def _walk(w):
        w.bind("<Button-1>", _press)
        w.bind("<ButtonRelease-1>", _release)
        try:
            w.configure(cursor="hand2")
        except Exception:
            pass
        for c in w.winfo_children():
            _walk(c)
    _walk(area)


def _norm(v):
    v = str(v or "").strip().lower()
    return {"dwarf": "short"}.get(v, v)


class Progress:
    """What a mission's check found: done, a checklist of (text, ticked),
    and an optional hint for what to do next."""

    def __init__(self, done=False, items=None, hint=""):
        self.done = bool(done)
        self.items = list(items or [])
        self.hint = hint
        self.failed = False          # the mission can't succeed any more (see check_all)


# ---------------------------------------------------------------------------
# Reading the garden
# ---------------------------------------------------------------------------

def _imported(app):
    """{str(id)}: imported plants and all their offspring (plant_export.py),
    which count for no mission."""
    try:
        import plant_export as _pe
        return _pe.app_imported_ids(app)
    except Exception:
        return set()


def _pod_seeds(app):
    """archive["pod_seeds"] without the pods of imported plants and the peas
    an imported plant fathered."""
    store = (getattr(app, "archive", {}) or {}).get("pod_seeds") or {}
    imp = _imported(app)
    if not imp:
        return store
    out = {}
    for mom, recs in store.items():
        if str(mom) in imp:
            continue
        out[mom] = [r for r in (recs or []) if not (isinstance(r, dict)
                    and r.get("donor") not in (None, "", -1) and str(r.get("donor")) in imp)]
    return out


def _all_plants(app, include_imported=False):
    """{str(id): snapshot dict} — the archive, with the plants growing now
    laid over it (their traits and discoveries are the newest). Each entry
    also gets "mom" / "dad": the plant that bore the seed and the one that
    gave the pollen (mother_id / father_id are stored in id order, so they
    can't tell a cross from its reverse; older records only have those)."""
    out = {}
    try:
        for k, s in ((getattr(app, "archive", {}) or {}).get("plants", {}) or {}).items():
            if isinstance(s, dict):
                out[str(k)] = dict(s)
    except Exception:
        pass
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    for t in tiles:
        p = getattr(t, "plant", None)
        if p is None or getattr(p, "id", None) is None:
            continue
        old = out.get(str(p.id)) or {}
        rt = dict(old.get("revealed_traits") or {})
        rt.update(getattr(p, "revealed_traits", None) or {})
        out[str(p.id)] = {
            "id": p.id,
            "mother_id": getattr(p, "mother_id", None),
            "father_id": getattr(p, "father_id", None),
            "seed_parent_id": getattr(p, "seed_parent_id", old.get("seed_parent_id")),
            "pollen_parent_id": getattr(p, "pollen_parent_id", old.get("pollen_parent_id")),
            "traits": dict(getattr(p, "traits", {}) or {}),
            "revealed_traits": rt,
            "source_pod_index": getattr(p, "source_pod_index", old.get("source_pod_index")),
            "_tile": t,
            "_plant": p,
        }
    for s in out.values():
        m = s.get("seed_parent_id")
        f = s.get("pollen_parent_id")
        if m in (None, "", -1):
            m, f = s.get("mother_id"), s.get("father_id")
        s["mom"] = None if m in (None, "", -1) else str(m)
        s["dad"] = None if f in (None, "", -1) else str(f)
    if not include_imported:
        imp = _imported(app)
        if imp:
            out = {k: v for k, v in out.items() if k not in imp}
    return out


def _known(snap, trait):
    """The form of `trait` the player has seen on this plant, or None.
    Seed shape and colour were seen on the pea it grew from."""
    if not isinstance(snap, dict):
        return None
    tr = snap.get("traits") or {}
    if trait not in SEED_TRAITS:
        rt = snap.get("revealed_traits")
        if isinstance(rt, dict) and trait not in rt:
            return None
    v = _norm(tr.get(trait))
    return v or None


def _crossed(mid, fid):
    return mid not in (None, "", -1) and fid not in (None, "", -1) and str(mid) != str(fid)


def _is_cross(s):
    return bool(s) and _crossed(s.get("mom"), s.get("dad"))


def _is_selfed(s):
    """Grown from a seed of its mother's own pollen."""
    if not s or s.get("mom") is None:
        return False
    return s.get("dad") in (None, s.get("mom"))


def _form_label(key, form):
    form = _norm(form)
    if key == "plant_height":
        return "dwarf" if form == "short" else "tall"
    noun = {"flower_color": "flowers", "flower_position": "flowers", "seed_color": "seeds",
            "seed_shape": "seeds", "pod_color": "pods", "pod_shape": "pods"}.get(key, "")
    return f"{form} {noun}".strip()


def _recessive(key):
    return next((r for k, _n, _d, r in TRAITS if k == key), None)


def _dominant(key):
    return next((d for k, _n, d, _r in TRAITS if k == key), None)


def _counts_line(c):
    return " · ".join(f"{v} {k}" for k, v in c.most_common())


def _clean_pods(app):
    """{(mother id, pod): True/False} — was this harvested pod cleanly
    crossed: its flower emasculated in time and every pea from the other
    plant's pollen? (Older harvests, without that note: every pea of the pod
    from one and the same other plant.)"""
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    out = {}
    for m, recs in store.items():
        pods = {}
        for r in recs or []:
            pods.setdefault(str(r.get("pod")), []).append(r)
        for pod, rs in pods.items():
            if any("clean" in r for r in rs):
                ok = all(r.get("clean") for r in rs)
            else:
                ds = {str(r.get("donor")) for r in rs}
                ok = len(ds) == 1 and _crossed(m, rs[0].get("donor"))
            out[(str(m), pod)] = ok
    return out


def _cross_families(app, clean_only=False):
    """{(seed parent, pollen parent): {trait: Counter of forms}} for every
    cross (two different parents) in the garden: plant traits from the
    offspring that were sown and have shown them while growing; seed shape
    and colour from every harvested seed (they show on the pea itself).
    `clean_only`: only seeds of cleanly crossed pods (see _clean_pods), and
    only plants grown from such seeds."""
    from collections import Counter, defaultdict
    plants = _all_plants(app)
    clean = _clean_pods(app) if clean_only else {}
    fam = defaultdict(lambda: defaultdict(Counter))
    for s in plants.values():
        if not _is_cross(s):
            continue
        if clean_only:
            pk = (s["mom"], str(s.get("source_pod_index")))
            if clean.get(pk) is False:
                continue                 # (its pod was not cleanly crossed)
        for key, *_ in TRAITS:
            if key in SEED_TRAITS:
                continue
            v = _known(s, key)
            if v:
                fam[(s["mom"], s["dad"])][key][v] += 1
    # every harvested crossed seed: kept under the plant that bore it, with
    # the plant that gave the pollen ("donor")
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    for m, recs in store.items():
        for r in recs or []:
            f = r.get("donor")
            if not _crossed(m, f):
                continue
            if clean_only and not clean.get((str(m), str(r.get("pod")))):
                continue
            for key in SEED_TRAITS:
                v = _norm(r.get(key))
                if v:
                    fam[(str(m), str(f))][key][v] += 1
    return plants, fam


def _selfed_children(plants):
    """{parent id: [snapshots of its selfed offspring]}"""
    out = {}
    for s in plants.values():
        if _is_selfed(s):
            out.setdefault(s["mom"], []).append(s)
    return out


def _filial(plants, pid, memo=None, depth=0):
    """Generations since the last cross in this plant's line: 1 = grown
    from a crossed seed, 2 = from that plant's own seed, ... None: no cross
    in its line."""
    memo = {} if memo is None else memo
    pid = str(pid)
    if pid in memo:
        return memo[pid]
    memo[pid] = None
    s = plants.get(pid)
    if s is None or depth > 60:
        return None
    if _is_cross(s):
        r = 1
    elif _is_selfed(s):
        up = _filial(plants, s["mom"], memo, depth + 1)
        r = None if up is None else up + 1
    else:
        r = None
    memo[pid] = r
    return r


# ---------------------------------------------------------------------------
# EASY 1 — Pure lines
# ---------------------------------------------------------------------------

# One rule for proving a true breeder, here and in the »Unlock Laws«
# wizard (the laws need proven parents): LAW1_PROOF_MIN offspring, all alike
try:
    from traitinheritanceexplorer import LAW1_PROOF_MIN as PURE_NEED
except Exception:
    PURE_NEED = 15     # selfed offspring that showed the trait, all like the parent


PURE_KEY = "mission_pure_line"
PURE_TRAITS = ("seed_shape", "seed_color")      # the choice: a seed trait only


def pure_line_trait(app):
    """The trait the player chose for True Breeders (None: not chosen). A
    mission already running keeps the trait it was started with."""
    if getattr(app, "_active_mission", None) == PURE_KEY:
        k = (getattr(app, "_active_mission_params", None) or {}).get("trait")
        return k if k in _TRAIT_NAME else None
    k = (getattr(app, "_mission_choice", None) or {}).get(PURE_KEY)
    return k if k in PURE_TRAITS else None


# The seed merchant's peas: three of each form of the chosen seed trait.
# The first one of the dominant form is a hybrid (it looks the same but its
# own peas are mixed): the lesson of the mission, found in the first
# season, while the two others of its form still breed true.
MERCHANT_LOCUS = {"seed_shape": ("R", "r"), "seed_color": ("I", "i")}
MERCHANT_EXTRA = 2          # peas Cyril brings when a form has run out


def _merchant_pea(key, form, hybrid=False):
    big, small = MERCHANT_LOCUS[key]
    if form == _dominant(key):
        pair = [big, small] if hybrid else [big, big]
    else:
        pair = [small, small]
    return {"form": form, "locus": big, "pair": pair}


def setup_pure_line(app):
    k = (getattr(app, "_mission_choice", None) or {}).get(PURE_KEY)
    k = k if k in PURE_TRAITS else "seed_shape"
    dom, rec = _dominant(k), _recessive(k)
    peas = [_merchant_pea(k, dom, hybrid=True), _merchant_pea(k, rec),
            _merchant_pea(k, dom), _merchant_pea(k, rec),
            _merchant_pea(k, dom), _merchant_pea(k, rec)]
    app.available_seeds = len(peas)
    try:
        app._refresh_seed_counter_var()
    except Exception:
        pass
    return {"trait": k, "merchant": peas, "told": [], "recorded": {}}


def next_merchant_pea(app):
    """The next pea from the seed merchant (True Breeders), for a starter
    seed being sown: {"trait", "form", "locus", "pair"} — or, for »The
    Magnificent Seven«, a pea of last year's harvest: {"traits", "flag",
    "toast"} — or None."""
    bag = _seven_bag(app)
    if bag:
        t = bag.pop(0)
        return {"traits": dict(t), "flag": "last_harvest",
                "toast": "A pea from last year's harvest planted."}
    am = getattr(app, "_active_mission", None)
    if am == WRINKLED_KEY:
        q = (getattr(app, "_active_mission_params", None) or {}).get("merchant")
        key = _wrinkled_trait(app)
        if not q:
            return None
        e = q.pop(0)
        return {"trait": key, "form": e["form"], "locus": e["locus"], "pair": list(e["pair"])}
    if am != PURE_KEY:
        return None
    par = _pure_params(app)
    q = par.get("merchant")
    key = pure_line_trait(app)
    if not q or key not in PURE_TRAITS:
        return None
    e = q.pop(0)
    return {"trait": key, "form": e["form"], "locus": e["locus"], "pair": list(e["pair"])}


def merchant_label(app):
    """The seed store's name for the merchant's peas (None: ordinary starters)."""
    if _seven_bag(app):
        return "Last year's harvest"
    am = getattr(app, "_active_mission", None)
    if am == WRINKLED_KEY:
        q = (getattr(app, "_active_mission_params", None) or {}).get("merchant") or []
        key = _wrinkled_trait(app)
    elif am == PURE_KEY:
        q = _pure_params(app).get("merchant") or []
        key = pure_line_trait(app)
    else:
        return None
    if not q:
        return None
    from collections import Counter
    c = Counter(e["form"] for e in q)
    parts = [f"{c[f]} {f}" for f in (_dominant(key), _recessive(key)) if c.get(f)]
    return "Seed merchant's peas (" + ", ".join(parts) + ")"


def _pure_seed_lines(app, key):
    """For a seed trait: {form: (parent id, Counter of the forms of its own
    peas)} — the best parent of each form (most of its own peas, all like it
    first). Seed shape and colour show on the peas themselves: the harvest
    is the offspring, nothing needs sowing."""
    from collections import Counter
    plants = _all_plants(app)
    best = {}
    for pid, recs in _selfed_seeds(app).items():
        form = _known(plants.get(str(pid)) or plants.get(pid), key)
        if not form:
            continue
        c = Counter(v for v in (_norm(r.get(key)) for r in recs) if v)
        if not c:
            continue
        ok = set(c) == {form}
        score = (ok and sum(c.values()) >= PURE_NEED, ok, min(sum(c.values()), PURE_NEED))
        cur = best.get(form)
        if cur is None or score > cur[0]:
            best[form] = (score, pid, c)
    return best


def check_pure_line(app):
    """Two true-breeding lines of the chosen trait, one for each form (e.g. a purple
    and a white line): each a parent whose PURE_NEED selfed offspring showed
    the trait, all like it. (Without a chosen trait — older saves — the
    trait closest to it counts.)"""
    from collections import Counter
    plants = _all_plants(app)
    kids = _selfed_children(plants)
    chosen = pure_line_trait(app)
    if chosen in PURE_TRAITS:
        return _check_pure_seeds(app, chosen)
    # (older games: a plant trait, its selfed offspring raised)
    # best line per (trait, form): (score, parent, Counter)
    lines = {}
    for pid, ch in kids.items():
        par = plants.get(pid)
        for key, *_ in TRAITS:
            if chosen is not None and key != chosen:
                continue
            if chosen is None and key in SEED_TRAITS:
                continue
            form = _known(par, key)
            if not form:
                continue
            c = Counter(v for v in (_known(k, key) for k in ch) if v)
            if not c:
                continue
            ok = set(c) == {form}
            score = (ok and sum(c.values()) >= PURE_NEED, ok, min(sum(c.values()), PURE_NEED))
            cur = lines.get((key, form))
            if cur is None or score > cur[0]:
                lines[(key, form)] = (score, pid, c)

    def line_text(key, form):
        got = lines.get((key, form))
        lbl = _form_label(key, form).capitalize()
        if got is None:
            return (f"{lbl}: no selfed offspring raised yet", False)
        (done, ok, _n), pid, c = got
        tot = sum(c.values())
        txt = (f"{lbl} (plant {pid}): {min(tot, PURE_NEED)}/{PURE_NEED} offspring showing their "
               f"{_TRAIT_NAME[key]}  ({_counts_line(c)})")
        if not ok:
            txt += " \u2014 not a true breeder"
        return (txt, done)

    # the chosen trait (else the one closest to two true-breeding lines)
    best_key, best_score = chosen, None
    for key, _n, dom, rec in TRAITS:
        if chosen is not None:
            break
        if key in SEED_TRAITS:
            continue
        sc = tuple(sum(x) for x in zip(*[(lines[(key, f)][0][0], lines[(key, f)][0][1],
                                          lines[(key, f)][0][2]) if (key, f) in lines
                                         else (0, 0, 0) for f in (dom, rec)]))
        if best_score is None or sc > best_score:
            best_key, best_score = key, sc
    key = best_key
    dom, rec = _dominant(key), _recessive(key)
    if not lines:
        n = sum(len(v) for v in kids.values())
        if chosen is not None:
            items = [("Let plants pollinate themselves and sow their seeds", n > 0),
                     line_text(key, dom), line_text(key, rec)]
            return Progress(False, items,
                            (f"Wait until the young plants show their {_TRAIT_NAME[key]}." if n else
                             f"Harvest the seeds of a plant with {_form_label(key, dom)} and of one "
                             f"with {_form_label(key, rec)}, and sow them."))
        items = [("Let plants pollinate themselves and sow their seeds", n > 0),
                 (f"A true breeder of one form: {PURE_NEED} offspring all like their parent", False),
                 ("A true breeder of the other form of the same trait", False)]
        return Progress(False, items,
                        ("Wait until the young plants show their traits." if n else
                         "Harvest the seeds of a purple and of a white plant, and sow them."))
    a, b = line_text(key, dom), line_text(key, rec)
    done = a[1] and b[1]
    items = [a, b]
    hint = ""
    if not done:
        bad = [f for f in (dom, rec) if (key, f) in lines and not lines[(key, f)][0][1]]
        if bad:
            hint = (f"The parent with {_form_label(key, bad[0])} is a hybrid: some offspring "
                    "differ. Try the seeds of another plant of that form.")
        elif (key, dom) not in lines or (key, rec) not in lines:
            hint = (f"Now raise the selfed offspring of a plant with "
                    f"{_form_label(key, rec if (key, rec) not in lines else dom)}.")
        else:
            hint = f"Raise more offspring: {PURE_NEED} of each line that show the trait."
    return Progress(done, items, hint)


def _pure_live(app, key):
    """The living plants of the chosen seed trait: [(plant, its form)]."""
    out = []
    imp = _imported(app)
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    for t in tiles:
        p = getattr(t, "plant", None)
        if p is None or not getattr(p, "alive", True) or str(getattr(p, "id", "")) in imp:
            continue
        form = _norm((getattr(p, "traits", None) or {}).get(key))
        if form:
            out.append((p, form))
    return out


def _days_to_ripe(p):
    try:
        th = p.stage_thresholds()
        left = th[7] + float(getattr(p, "germination_delay", 0) or 0) \
            - float(getattr(p, "days_since_planting", 0) or 0)
        return max(1, int(left + 0.999))
    except Exception:
        return None


def _stage_words(p):
    """Where a plant is, in a few words, and what comes next."""
    st = int(getattr(p, "stage", 0) or 0)
    try:
        ripe = p.ripe_pods()
    except Exception:
        ripe = 0
    if ripe:
        return f"{ripe} ripe pod{'s' if ripe != 1 else ''}: select it and press S", "ripe"
    words = {1: "sown, not up yet", 2: "a seedling", 3: "a young plant", 4: "in bud",
             5: "in flower: it pollinates itself", 6: "its pods are growing"}.get(st)
    if st >= 7:
        return "all its pods harvested", "done"
    d = _days_to_ripe(p)
    if d:
        words += f" \u00b7 ripe pods in about {d} day{'s' if d != 1 else ''}"
    return words, "grow"


def _pure_verdicts(app, key):
    """{parent id: (form, Counter of its own peas, "true"/"hybrid")} for
    every plant of the trait whose own peas already tell."""
    from collections import Counter
    plants = _all_plants(app)
    out = {}
    for pid, recs in _selfed_seeds(app).items():
        form = _known(plants.get(str(pid)) or plants.get(pid), key)
        if not form:
            continue
        c = Counter(v for v in (_norm(r.get(key)) for r in recs) if v)
        if any(f != form for f in c):
            out[str(pid)] = (form, c, "hybrid")
        elif sum(c.values()) >= PURE_NEED:
            out[str(pid)] = (form, c, "true")
    return out


def _pure_auto_record(app, key):
    """True Breeders: a plant whose own peas tell (enough of them, all like
    it: a true breeder; or mixed: a hybrid) goes into the notebook by
    itself, as a note on the plant (its golden quill), and Abbot Cyril says
    his word on it."""
    if getattr(app, "_active_mission", None) != PURE_KEY:
        return
    par = _pure_params(app)
    rec = par.setdefault("recorded", {})
    verdicts = _pure_verdicts(app, key)
    tn = _TRAIT_NAME.get(key, key)
    first = None
    for pid in _pure_recordable_ids(app, key, verdicts, par):
        form, counts, kind = verdicts[pid]
        rec[pid] = kind
        n = sum(counts.values())
        if kind == "true":
            text = (f"True breeder for {tn}: {n} of its own peas, all {form}.")
        else:
            text = (f"Not a true breeder for {tn}: its own peas {_counts_line(counts)}.")
        try:
            app._add_auto_note(pid, text)
            app._toast(f"Into your notebook (plant {pid}): {text}", level="info")
        except Exception:
            pass
        if first is None:
            first = (pid, form, counts, kind)
    if first is not None and not getattr(app, "fast_forward", False):
        pid, form, counts, kind = first
        try:
            app.root.after(400, lambda: open_pure_verdict(app, pid, key, form, counts, kind))
        except Exception:
            pass


def _check_pure_seeds(app, key):
    _pure_auto_record(app, key)
    dom, rec = _dominant(key), _recessive(key)
    lines = _pure_seed_lines(app, key)
    par = _pure_params(app)
    verdicts = _pure_verdicts(app, key)
    live = _pure_live(app, key)
    hybrids = {pid for pid, v in verdicts.items() if v[2] == "hybrid"}
    ripe_ids = []
    to_record = []
    active_rec = getattr(app, "_active_mission", None) == PURE_KEY

    recorded = par.setdefault("recorded", {}) if active_rec else None

    def line_text(form):
        got = lines.get(form)
        lbl = _form_label(key, form).capitalize()
        # (a true breeder counts once it is recorded in the notebook)
        if isinstance(recorded, dict):
            done_pid = next((pid for pid, v in verdicts.items()
                             if v[2] == "true" and v[0] == form and recorded.get(pid)), None)
            if done_pid is not None:
                c = verdicts[done_pid][1]
                return (f"{lbl} (plant {done_pid}): a true breeder \u2014 {sum(c.values())} of its "
                        f"own peas, all {form}", True)
            wait = next((pid for pid, v in verdicts.items()
                         if v[2] == "true" and v[0] == form and not recorded.get(pid)), None)
            if wait is not None:
                to_record.append(wait)
                return (f"{lbl} (plant {wait}): {sum(verdicts[wait][1].values())} of its own peas "
                        "are in", False)
        elif got is not None and got[0][0]:
            (_d, _ok, _n), pid, c = got
            return (f"{lbl} (plant {pid}): a true breeder \u2014 {sum(c.values())} of its own "
                    f"peas, all {form}", True)
        # a plant still on its way (not a hybrid), furthest first
        grow = [p for p, f in live if f == form and str(p.id) not in hybrids]
        grow.sort(key=lambda p: -int(getattr(p, "stage", 0) or 0))
        if got is not None and got[1][0][1]:
            # its own peas so far all like it, not yet enough
            (_d, _ok, _n), pid, c = got
            tot = sum(c.values())
            txt = (f"{lbl} (plant {pid}): {tot}/{PURE_NEED} of its own peas, all {form}")
            gp = next((p for p in grow if str(p.id) == str(pid)), None)
            if gp is not None:
                w, kind = _stage_words(gp)
                if kind == "ripe":
                    ripe_ids.append(str(pid))
                    txt += " \u2014 harvest another pod"
            return (txt, False)
        if grow:
            p = grow[0]
            w, kind = _stage_words(p)
            if kind == "ripe":
                ripe_ids.append(str(p.id))
            return (f"{lbl} (plant {p.id}, from a {form} pea): {w}", False)
        if got is not None:
            (_d, _ok, _n), pid, c = got
            return (f"{lbl} (plant {pid}): a hybrid, its own peas {_counts_line(c)}", False)
        return (f"{lbl}: sow a {form} pea", False)

    a, b = line_text(dom), line_text(rec)
    both = a[1] and b[1]
    answered = bool(par.get("quiz_ok"))
    items = [(a[0], a[1], [(key, dom, a[1])]), (b[0], b[1], [(key, rec, b[1])]),
             ("Abbot Cyril's questions answered", answered)]
    done = both and answered

    # a form run out (no pea left, no plant on its way): Cyril brings two more
    active = getattr(app, "_active_mission", None) == PURE_KEY
    q = par.get("merchant")
    if active and isinstance(q, list) and not done:
        for form, line in ((dom, a), (rec, b)):
            if line[1]:
                continue
            on_way = any(f == form and str(p.id) not in hybrids for p, f in live)
            if on_way or any(e.get("form") == form for e in q):
                continue
            q.extend(_merchant_pea(key, form) for _ in range(MERCHANT_EXTRA))
            app.available_seeds = int(getattr(app, "available_seeds", 0) or 0) + MERCHANT_EXTRA
            try:
                app._refresh_seed_counter_var()
                app._toast(f"Abbot Cyril brings {MERCHANT_EXTRA} more {form} peas from the "
                           "seed merchant.", level="info")
            except Exception:
                pass

    if done:
        hint = ""
    elif both:
        hint = "Abbot Cyril has a few questions for you about your true breeders."
    elif _pure_recordable_ids(app, key, verdicts, par):
        pid = _pure_recordable_ids(app, key, verdicts, par)[0]
        hint = (f"The own peas of plant {pid} are in: they go into your notebook (the quill "
                "on its plot).")
    elif ripe_ids:
        hint = (f"The pods of plant {ripe_ids[0]} are ripe: select it and press S (Shift+S "
                "harvests all its pods). Its own peas show their look at once.")
    elif not live and par.get("merchant"):
        hint = ("Sow all six peas from the seed merchant: press Plant, choose »Seed "
                "merchant's peas« and click six plots.")
    elif live:
        ff_water = False
        try:
            ff_water = bool(app.auto_water_ff.get())
        except Exception:
            pass
        left = len(par.get("merchant") or [])
        if left:
            hint = (f"{left} of the seed merchant's peas are still in your store: sow them too. "
                    "A pea can look right and still be a hybrid.")
        else:
            hint = ("Nothing to do now but water: the peas pollinate themselves in their "
                    "closed flowers. Skip ahead with \u25b6\u25b6 (Fast Forward)"
                    + ("; auto-water keeps them moist meanwhile." if ff_water else "."))
    else:
        hint = (f"Sow a {dom} and a {rec} pea, let them pollinate themselves and harvest "
                f"their pods: {PURE_NEED} of each one's own peas, all like their parent's pea.")

    # Cyril's word on a plant comes after its notebook entry (see
    # open_pure_record); his questions wait while one is open
    note_open = _pure_notes_waiting(app, key)
    pending = []
    if (both and not answered and active and not note_open and not pending
            and not getattr(app, "fast_forward", False)):
        import time as _t
        w = getattr(app, "_pure_q_win", None)
        try:
            is_open = w is not None and w.winfo_exists()
        except Exception:
            is_open = False
        if not is_open and _t.time() - float(getattr(app, "_pure_q_closed", 0) or 0) > _q_wait(app, "pure", 45):
            try:
                app.root.after(600, lambda: open_pure_quiz(app))
            except Exception:
                pass
    if active:
        update_marks(app)
    return Progress(done, items, hint)


def _pure_recordable_ids(app, key, verdicts=None, par=None):
    """Plants of this garden whose own peas tell (a true breeder or a
    hybrid) and which are not in the notebook yet."""
    if getattr(app, "_active_mission", None) != PURE_KEY:
        return []
    par = par if par is not None else _pure_params(app)
    rec = par.setdefault("recorded", {})
    verdicts = verdicts if verdicts is not None else _pure_verdicts(app, key)
    # (a form that has its true breeder in the notebook needs no second one;
    # every hybrid is worth an entry)
    have = {verdicts[p][0] for p in rec if p in verdicts and verdicts[p][2] == "true"}
    return [pid for pid in sorted(verdicts, key=lambda x: int(x) if x.isdigit() else 0)
            if not rec.get(pid)
            and not (verdicts[pid][2] == "true" and verdicts[pid][0] in have)]


def pure_recordable(app, plant):
    """(form, own peas Counter, "true"/"hybrid") if `plant` can go into the
    notebook now (True Breeders), else None."""
    if getattr(app, "_active_mission", None) != PURE_KEY:
        return None
    key = pure_line_trait(app)
    if key not in PURE_TRAITS:
        return None
    pid = str(getattr(plant, "id", ""))
    if pid not in _pure_recordable_ids(app, key):
        return None
    return _pure_verdicts(app, key).get(pid)


def open_pure_record(app, plant, near=None, on_done=None):
    """The notebook: what are this plant's own peas? »all round«, »all
    wrinkled« or »round and wrinkled, mixed«. Right: written down, and Cyril
    says his word on the plant; wrong: look again."""
    v = pure_recordable(app, plant)
    if v is None:
        return None
    form, counts, kind = v
    key = pure_line_trait(app)
    dom, rec = _dominant(key), _recessive(key)
    pid = str(plant.id)
    old = getattr(app, "_pure_rec_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.destroy()
    except Exception:
        pass
    right = ("all", form) if kind == "true" else ("mixed", None)
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    app._pure_rec_win = win
    win.title("Your notebook")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text=f"Plant {pid}: its own peas", font=("Segoe UI", 18, "bold"), bg=bg,
             fg=INK).pack(anchor="w")
    tk.Label(outer, text=(f"It grew from a {form} pea and pollinated itself. Look at "
                          "»harvested seeds« in its Inspect window: what are its own peas?"),
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED, wraplength=440,
             justify="left").pack(anchor="w", pady=(4, 12))
    opts = tk.Frame(outer, bg=bg)
    opts.pack(fill="x")
    msg = tk.Label(outer, text="", font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d",
                   wraplength=440, justify="left")
    msg.pack(anchor="w", pady=(10, 0))
    choices = [("all", dom), ("all", rec), ("mixed", None)]
    cards = {}

    def _pick(ch):
        c = cards[ch]
        if c.cget("cursor") == "":
            return
        if ch != right:
            for w_ in [c] + list(c.winfo_children()):
                try:
                    w_.configure(bg="#eadcd2", cursor="")
                except Exception:
                    pass
            n_f, n_o = counts.get(form, 0), sum(counts.values()) - counts.get(form, 0)
            msg.configure(text=("Sorry, Gregor, that's not it. Count again: »harvested "
                                "seeds« in its Inspect window shows each kind of pea it gave."))
            return
        par = _pure_params(app)
        par.setdefault("recorded", {})[pid] = kind
        try:
            win.destroy()
        except Exception:
            pass
        try:
            check_all(app)
        except Exception:
            pass
        update_marks(app)
        if on_done is not None:
            try:
                on_done()
            except Exception:
                pass
        app._pure_v_due = True

        def _show():
            app._pure_v_due = False
            open_pure_verdict(app, pid, key, form, counts, kind)
        app.root.after(150, _show)

    for ch in choices:
        mode, f = ch
        card = tk.Frame(opts, bg=CARD, padx=12, pady=7, cursor="hand2",
                        highlightthickness=2, highlightbackground=EDGE)
        card.pack(fill="x", pady=(0, 6))
        icons = [dom, rec] if mode == "mixed" else [f]
        for ff in icons:
            try:
                _photo_label(card, row_icon(key, ff, 30), CARD).pack(side="left", padx=(0, 4))
            except Exception:
                pass
        word = (f"{dom} and {rec}, mixed" if mode == "mixed" else f"all {f}")
        tk.Label(card, text=word, font=("Segoe UI", 14, "bold"), bg=CARD, fg=INK,
                 cursor="hand2").pack(side="left", padx=(6, 0))
        cards[ch] = card
        for w_ in [card] + list(card.winfo_children()):
            _click(app, w_, lambda ch=ch: _pick(ch))
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(10, 0))
    later = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right")
    _click(app, later, lambda: win.destroy())
    win.protocol("WM_DELETE_WINDOW", win.destroy)
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        if near is not None:
            x = near.winfo_rootx() + near.winfo_width() // 2 - ww // 2
            y = near.winfo_rooty() + near.winfo_height() + 8
        else:
            x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
            y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 3
        x = max(0, min(x, win.winfo_screenwidth() - ww - 10))
        y = max(0, min(y, win.winfo_screenheight() - wh - 60))
        win.geometry(f"+{x}+{y}")
    except Exception:
        pass
    win.deiconify()
    return win


def note_needs_mark(app, plant):
    """The quill on a plot: a notebook entry waits for this plant (The
    Magnificent Seven, True Breeders)."""
    # (both missions now write a regular note on the plant by themselves,
    # shown by its golden quill: see _pure_auto_record, _seven_auto_record)
    return False


def update_marks(app):
    seven_update_marks(app)


def open_note_for(app, plant, near=None, on_done=None):
    """What the quill opens directly (True Breeders: the notebook question)."""
    if getattr(app, "_active_mission", None) == PURE_KEY and pure_recordable(app, plant):
        return open_pure_record(app, plant, near=near, on_done=on_done)
    return None


def open_pure_verdict(app, pid, key, form, counts, kind):
    """Abbot Cyril on one plant whose own peas tell: a true breeder, or a
    hybrid that looked just like the others."""
    try:
        old = getattr(app, "_pure_v_win", None)
        if old is not None and old.winfo_exists():
            return old
    except Exception:
        pass
    other = _recessive(key) if form == _dominant(key) else _dominant(key)
    n_same, n_other = counts.get(form, 0), counts.get(other, 0)
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    app._pure_v_win = win
    win.title("Abbot Cyril Napp")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    if kind == "true":
        head = f"Plant {pid}: a true breeder!"
        text = (f"Plant {pid} grew from a {form} pea and pollinated itself. Its own peas: "
                f"{n_same} {form}, not a single {other} one. It breeds true, Gregor.")
    else:
        head = f"Plant {pid}: a hybrid in disguise"
        text = (f"Plant {pid} grew from a {form} pea, just like the others. Yet among its own "
                f"peas are {n_other} {other} ones: it carried {other} hidden inside. A hybrid, "
                f"not a true breeder. How a {form} pea can hide {other}, the Law of Dominance "
                "will show you.")
    # (it opens only after a right answer in the notebook)
    tk.Label(outer, text=("\u2714  Correct, Gregor!" if kind == "true" else
                          "\u2714  Well spotted, Gregor!"),
             font=("Segoe UI", 14, "bold"), bg=bg, fg="#4f7a28").pack(anchor="w", pady=(0, 4))
    tk.Label(outer, text=head, font=("Segoe UI", 18, "bold"), bg=bg, fg=INK).pack(anchor="w")
    # the plant's pea, and its own peas
    row = tk.Frame(outer, bg=bg)
    row.pack(anchor="w", pady=(10, 6))
    try:
        _photo_label(row, row_icon(key, form, 44), bg).pack(side="left")
        tk.Label(row, text="  \u2192  ", font=("Segoe UI", 16, "bold"), bg=bg,
                 fg=MUTED).pack(side="left")
        for f, n in ((form, n_same), (other, n_other)):
            if not n:
                continue
            tk.Label(row, text=f"{n} \u00d7", font=("Segoe UI", 15, "bold"), bg=bg,
                     fg=INK).pack(side="left", padx=(6, 2))
            _photo_label(row, row_icon(key, f, 34), bg).pack(side="left")
        # (a word, not a red cross: the player's answer was right)
        tk.Label(row, text=("    true breeder" if kind == "true" else "    hybrid"),
                 font=("Segoe UI", 14, "bold italic"), bg=bg,
                 fg=("#4f7a28" if kind == "true" else "#a0522d")).pack(side="left")
    except Exception:
        pass
    tk.Label(outer, text=text, font=("Segoe UI", 13), bg=bg, fg=INK, wraplength=520,
             justify="left").pack(anchor="w")
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(14, 0))

    def _close():
        try:
            win.destroy()
        except Exception:
            pass
        try:
            check_all(app)
        except Exception:
            pass
    ok = tk.Label(bar, text="Continue",
                  font=("Segoe UI", 14, "bold"), bg="#7A9A3C", fg="white", padx=14, pady=5,
                  cursor="hand2")
    ok.pack(side="right")
    _click(app, ok, _close)
    win.protocol("WM_DELETE_WINDOW", _close)
    win.bind("<Return>", lambda e: _close())
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    win.deiconify()
    try:
        _play = getattr(app, "_play_ui_sound", None)
        if callable(_play):
            _play("notify")
    except Exception:
        pass
    return win


def _pure_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == PURE_KEY:
            app._active_mission_params = par
    return par


def pure_quiz_pending(app):
    """Cyril's questions (True Breeders) are due: both lines found."""
    if getattr(app, "_active_mission", None) != PURE_KEY:
        return False
    try:
        key = pure_line_trait(app)
        if key not in PURE_TRAITS or _pure_params(app).get("quiz_ok"):
            return False
        # both true breeders found AND written into the notebook
        if not all(_pure_recorded_form(app, key, f) for f in (_dominant(key), _recessive(key))):
            return False
        return not _pure_notes_waiting(app, key)
    except Exception:
        return False


def _pure_recorded_form(app, key, form):
    """A true breeder of `form` is in the notebook (its plant id), or None."""
    rec = _pure_params(app).setdefault("recorded", {})
    for pid, v in _pure_verdicts(app, key).items():
        if v[2] == "true" and v[0] == form and rec.get(pid):
            return pid
    return None


def _pure_notes_waiting(app, key):
    """True while one of Cyril's notes about a plant is open, due, or still
    to come: his questions wait for them."""
    if getattr(app, "_pure_v_due", False):
        return True
    try:
        w = getattr(app, "_pure_v_win", None)
        if w is not None and w.winfo_exists():
            return True
    except Exception:
        pass
    if getattr(app, "_active_mission", None) == PURE_KEY and \
            isinstance(_pure_params(app).get("recorded"), dict):
        return False                     # (notes follow notebook entries now)
    par = _pure_params(app)
    return bool(_pure_note_queue(_pure_verdicts(app, key), list(par.get("told") or []),
                                 list(par.get("praised") or []), commit=False))


def _pure_note_queue(verdicts, told, praised, commit=False):
    """The plants Cyril still has a word for, in order: every hybrid, and
    the first true breeder of each form not yet praised. (commit: the other
    true breeders are marked as told, silently.)"""
    out, coming = [], set(praised)
    for pid in sorted(verdicts, key=lambda x: int(x) if x.isdigit() else 0):
        if pid in told:
            continue
        form, _c, kind = verdicts[pid]
        if kind == "true":
            if form in coming:
                if commit:
                    told.append(pid)         # (one praise per form is enough)
                continue
            coming.add(form)
        out.append(pid)
    return out


def _pure_questions(app, key):
    """Three questions: (question, [answers], index of the right one,
    what Cyril says to a wrong one). About the player's own lines first."""
    dom, rec = _dominant(key), _recessive(key)
    lines = _pure_seed_lines(app, key)
    pd, pr = lines[dom][1], lines[rec][1]
    # (what its own peas looked like, the notebook asked already: here, how
    # a hybrid gives itself away — with the player's own one, if found)
    hyb = sorted((p_ for p_, k_ in (_pure_params(app).get("recorded") or {}).items()
                  if k_ == "hybrid"), key=lambda x: int(x) if str(x).isdigit() else 0)
    if hyb:
        q1 = (f"Plant {hyb[0]} grew from a {dom} pea, just like your true breeder plant {pd}. "
              f"How could you tell that plant {hyb[0]} was a hybrid?")
        why1 = (f"The pea that plant {hyb[0]} grew from looked just like the others. Only its own "
                f"peas told: {rec} ones among them.")
    else:
        q1 = (f"A plant grows from a {dom} pea. How can you tell whether it is a true "
              "breeder or a hybrid?")
        why1 = (f"A hybrid's pea looks just like a true breeder's. Only its own peas tell: "
                f"a hybrid gives some {rec} ones.")
    return [
        (q1,
         [(f"Only by its own peas: some of them were {rec}" if hyb else
           f"Only by its own peas: a hybrid gives some {rec} ones"),
          f"By the pea it grew from: a hybrid's pea looks a little different",
          "By its leaves: a hybrid's leaves are paler"], 0,
         why1),
        (f"Another plant from a {dom} pea pollinates itself and gives 21 {dom} and 7 {rec} "
         "peas. Is it a true breeder?",
         ["Yes: most of its peas are like it",
          "No: a true breeder's peas are all like it",
          f"Yes: {rec} peas don't count"], 1,
         f"A true breeder gives only its own form. A plant with {rec} peas among its own is a "
         "hybrid: it carries the other form hidden."),
        # (in Mendel's own terms: »constant differentiating characters«, chosen
        # »to avoid from the outset every risk of questionable results«)
        ("Why did Mendel insist on plants with constant characters (true breeders) before "
         "crossing them?",
         ["So his results could be trusted: any difference in the offspring had to come "
          "from the cross",
          "Because constant plants give more seeds",
          # (tempting: a mule can't breed, so why should a hybrid pea?)
          "Because hybrids can't be crossed again: like mules, they set no seed"], 0,
         "Think of Mendel's two years of testing: with plants that change by themselves, "
         "nobody could say what a cross did, and his results would have been questionable."),
    ]


def open_pure_quiz(app):
    """»A few questions, Gregor« — what a true breeder is, about the
    player's own two lines. All right: the mission is completed."""
    if not pure_quiz_pending(app):
        return None
    old = getattr(app, "_pure_q_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    import time as _t
    key = pure_line_trait(app)
    # the answers in an order of their own (the same each time it opens:
    # an answer chosen before »Later« stays where it was)
    import random as _rnd
    rng = _rnd.Random("pure:" + "|".join(str(v) for v in sorted(
        str(l[1]) for l in _pure_seed_lines(app, key).values())))
    qs = []
    for q, answers, right, why in _pure_questions(app, key):
        order = list(range(len(answers)))
        rng.shuffle(order)
        qs.append((q, [answers[i] for i in order], order.index(right), why))
    try:
        import sys
        mod = sys.modules.get(type(app).__module__)
        app._set_day_length(float(getattr(mod, "SPEED_REAL_TIME_SECS", 3600.0)))
    except Exception:
        pass
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()          # shown once placed (below)
    app._pure_q_win = win
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="True breeders, Gregor! A few questions.", font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text="Answer all three rightly, and the mission is yours.",
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED).pack(anchor="w", pady=(2, 10))
    choice = {}
    draft = _pure_params(app).get("quiz_draft") or {}
    marks = []
    for qi, (q, answers, _right, _why) in enumerate(qs):
        box = tk.Frame(outer, bg=bg)
        box.pack(fill="x", pady=(6, 2))
        head = tk.Frame(box, bg=bg)
        head.pack(fill="x")
        mark = tk.Label(head, text="", font=("Segoe UI", 14, "bold"), bg=bg, width=2)
        mark.pack(side="left", anchor="n")
        marks.append(mark)
        tk.Label(head, text=f"{qi + 1}.  {q}", font=("Segoe UI", 14, "bold"), bg=bg, fg=INK,
                 wraplength=560, justify="left").pack(side="left", anchor="w")
        v = tk.IntVar(win, value=int(draft.get(str(qi), -1)))
        choice[qi] = v
        for ai, a in enumerate(answers):
            tk.Radiobutton(box, text=a, variable=v, value=ai, font=("Segoe UI", 13), bg=bg,
                           fg=INK, activebackground=bg, selectcolor="#fffdf7",
                           anchor="w", justify="left", wraplength=540, cursor="hand2",
                           highlightthickness=0).pack(anchor="w", padx=(34, 0))
    msg = tk.Label(outer, text="", font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d",
                   wraplength=580, justify="left")
    msg.pack(anchor="w", pady=(10, 0))
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(12, 0))

    def _keep():
        try:
            _pure_params(app)["quiz_draft"] = {str(i): v.get() for i, v in choice.items()}
        except Exception:
            pass

    def _close():
        _keep()
        app._pure_q_closed = _t.time()
        app._pure_q_wait = 45
        try:
            win.destroy()
        except Exception:
            pass

    def _answer():
        _keep()
        wrong = []
        for qi, (_q, _a, right, why) in enumerate(qs):
            ok = choice[qi].get() == right
            marks[qi].configure(text=("\u2713" if ok else "\u2717"),
                                fg=("#4f7a28" if ok else "#B0102C"))
            if not ok:
                wrong.append((qi, why))
        if wrong:
            qi, why = wrong[0]
            msg.configure(text=(f"Not quite, Gregor. Question {qi + 1}: {why}"
                                if choice[qi].get() >= 0 else
                                f"Question {qi + 1} still needs an answer."))
            return
        _pure_params(app)["quiz_ok"] = True
        try:
            win.destroy()
        except Exception:
            pass
        try:
            check_all(app)
        except Exception:
            pass

    ok_btn = tk.Label(bar, text="My answers", font=("Segoe UI", 14, "bold"),
                      bg="#7A9A3C", fg="white", padx=14, pady=5, cursor="hand2")
    ok_btn.pack(side="right")
    _click(app, ok_btn, _answer)
    later = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right", padx=(0, 8))
    _click(app, later, lambda: _later_choice(app, win, bar, bg, "pure", keep=_keep))
    win.protocol("WM_DELETE_WINDOW", _close)
    try:
        win.update_idletasks()
        ww = win.winfo_reqwidth()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + 110
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    # shown only now, in its place (the Mac showed it at the left first)
    try:
        win.deiconify()
    except Exception:
        pass
    return win


# ---------------------------------------------------------------------------
# EASY 2 — Seven characters
# ---------------------------------------------------------------------------

SEVEN_KEY = "mission_seven"

# Each form as the notebook offers it: (word, how it looks — after Mendel's
# own descriptions, 1866) and what Cyril adds once it is named correctly.
SEVEN_FORMS = {
    ("seed_shape", "round"): ("round", "smooth and round, at most with shallow dents",
                              "Round peas keep their shape as they dry: they store mostly starch."),
    ("seed_shape", "wrinkled"): ("wrinkled", "angular and deeply wrinkled",
                                 "Wrinkled peas hold more sugar and water, so they shrink and "
                                 "crease as they dry."),
    ("seed_color", "yellow"): ("yellow", "the seed leaves inside the pea are pale to bright yellow",
                               "In yellow peas the green fades from the seed leaves as they ripen."),
    ("seed_color", "green"): ("green", "the seed leaves inside the pea are a clear green",
                              "Green peas keep their green even when they are fully ripe."),
    ("flower_color", "purple"): ("purple", "violet standard and purple wings",
                                 "Purple-flowered plants have grey or brown seed coats, too, and "
                                 "often a reddish spot where the leaves join the stem."),
    ("flower_color", "white"): ("white", "all petals white",
                                "White-flowered plants have white seed coats as well: one element "
                                "colours both."),
    ("plant_height", "tall"): ("tall", "a long stem: the plant grows high",
                               "Mendel's tall plants climbed six to seven feet high."),
    ("plant_height", "short"): ("dwarf", "a short stem: the plant stays low and compact",
                                "Mendel's dwarf plants stayed at three quarters of a foot to a "
                                "foot and a half."),
    ("pod_shape", "inflated"): ("inflated", "smoothly arched, not pinched between the seeds (a smooth outline)",
                                "An inflated pod has a stiff, papery inner layer that keeps it taut."),
    ("pod_shape", "constricted"): ("constricted", "deeply pinched in between the seeds (a wavy outline)",
                                   "A constricted pod lacks the stiff inner layer, so it shrinks "
                                   "around the seeds."),
    ("pod_color", "green"): ("green", "light to dark green while unripe",
                             "Green pods stay green until they ripen and dry."),
    ("pod_color", "yellow"): ("yellow", "a vivid yellow while still unripe",
                              "Yellow pods are yellow even while young and full of life; the "
                              "stalks and leaf veins often are, too."),
    ("flower_position", "axial"): ("axial", "the flowers spread along the stem, where the "
                                   "leaves join it",
                                   "Axial flowers open one after another, up along the stem."),
    ("flower_position", "terminal"): ("terminal", "the flowers bunched together at the top "
                                      "of the stem",
                                      "With terminal flowers the top of the stem is often "
                                      "broadened, too."),
}


def seven_active(app):
    m = active_mission(app)
    return m is not None and m.get("key") == SEVEN_KEY


def _sparams(app):
    """The notebook of »The Magnificent Seven«: recorded {trait: {form: plant
    id}} and wrong answers {"id:trait": day} (saved with the garden)."""
    p = getattr(app, "_active_mission_params", None)
    if not isinstance(p, dict):
        p = {}
        app._active_mission_params = p
    if not isinstance(p.get("recorded"), dict):
        p["recorded"] = {}
    if not isinstance(p.get("wrong"), dict):
        p["wrong"] = {}
    return p


def _seven_today(app):
    try:
        return int(app._today())
    except Exception:
        return 0


SEVEN_BAG_N = 12            # peas of »last year's harvest«


def setup_seven(app):
    """A bag of last year's harvest: twelve peas whose forms are mixed so
    that every one of the fourteen turns up (each recessive form in four of
    them, in changing company). They count as Gregor's own harvest."""
    import random as _r
    order = list(range(SEVEN_BAG_N))
    _r.shuffle(order)
    bag = []
    for i in order:
        t = {}
        for j, (key, _n, dom, rec) in enumerate(TRAITS):
            t[key] = rec if (i + 2 * j) % 3 == 0 else dom
        bag.append(t)
    app.available_seeds = len(bag)
    try:
        app._refresh_seed_counter_var()
    except Exception:
        pass
    return {"recorded": {}, "wrong": {}, "bag": bag}


def _seven_bag(app):
    if not seven_active(app):
        return None
    b = _sparams(app).get("bag")
    return b if isinstance(b, list) else None


def seven_needs_mark(app, plant):
    """True if the plant shows a form that can go into the notebook now."""
    try:
        return any(seven_status(app, plant, k) == "record" for k, *_ in TRAITS)
    except Exception:
        return False


def seven_update_marks(app):
    """The quill on every plot brought up to date."""
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    for t in tiles:
        try:
            t.update_note_badge()
        except Exception:
            pass


def _plant_counts(plant):
    """Grown from a seed harvested in this garden (not a starter), or from
    the bag of last year's harvest."""
    if getattr(plant, "last_harvest", False):
        return True
    m = getattr(plant, "seed_parent_id", None)
    if m in (None, "", -1):
        m = getattr(plant, "mother_id", None)
    return m not in (None, "", -1)


def _plant_form(plant, trait):
    """The form of `trait` the plant shows (None while it is not discovered)."""
    if trait in SEED_TRAITS:
        v = (getattr(plant, "traits", {}) or {}).get(trait)
    else:
        rt = getattr(plant, "revealed_traits", None) or {}
        if trait not in rt:
            return None
        v = (getattr(plant, "traits", {}) or {}).get(trait) or rt.get(trait)
    v = _norm(v)
    return v if (trait, v) in SEVEN_FORMS else None


def seven_status(app, plant, trait):
    """How the inspection window shows this trait of the plant while the
    mission runs: None (nothing to record here: no mission, a starter, not
    discovered), "recorded" (this form is in the notebook), "locked" (named
    wrongly today) or "record"."""
    if plant is None or not seven_active(app) or not _plant_counts(plant):
        return None
    form = _plant_form(plant, trait)
    if form is None:
        return None
    p = _sparams(app)
    if form in (p["recorded"].get(trait) or {}):
        return "recorded"
    if p["wrong"].get(f"{getattr(plant, 'id', '')}:{trait}") == _seven_today(app):
        return "locked"
    return "record"


def _seven_why(trait, form, wrong_word):
    """What Cyril says after a wrong name: what the plant really shows."""
    word, desc, _x = SEVEN_FORMS[(trait, form)]
    what = {"seed_shape": "This pea is", "seed_color": "Inside, this pea is",
            "flower_color": "Its flowers are", "plant_height": "This plant is",
            "pod_shape": "Its pods are", "pod_color": "Its pods are",
            "flower_position": "Its flowers are"}.get(trait, "It is")
    return f"{what} {word}, not {wrong_word}: {desc}."


def open_seven_record(app, plant, trait, on_done=None, near=None):
    """Asks which of the two forms the plant shows. Named correctly, the
    form goes into the notebook; named wrongly, this plant can't record
    this trait again until tomorrow."""
    if seven_status(app, plant, trait) != "record":
        return None
    old = getattr(app, "_seven_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.destroy()
    except Exception:
        pass
    import random as _r
    form = _plant_form(plant, trait)
    pid = getattr(plant, "id", "?")
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()          # shown once placed (below)
    app._seven_win = win
    win.title("Your notebook")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=22, pady=16)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text=f"{_TRAIT_NAME[trait].capitalize()} of plant {pid}",
             font=("Segoe UI", 18, "bold"), bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text="Look at the plant closely. Which form does it show?",
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED).pack(anchor="w", pady=(2, 10))
    opts = tk.Frame(outer, bg=bg)
    opts.pack(fill="x")
    forms = [f for (k, f) in SEVEN_FORMS if k == trait]
    _r.shuffle(forms)
    result = tk.Frame(outer, bg=bg)
    result.pack(fill="x", pady=(12, 0))
    state = {"done": False}
    cards = []

    def _close():
        try:
            win.destroy()
        except Exception:
            pass

    def _answer(f):
        if state["done"]:
            return
        state["done"] = True
        p = _sparams(app)
        ok = (f == form)
        if ok:
            p["recorded"].setdefault(trait, {})[form] = str(pid)
        for c, cf in cards:
            on = (cf == f)
            colr = (SEL_BG if on else CARD)
            c.configure(bg=colr, highlightbackground=(SEL_EDGE if on else EDGE), cursor="")
            for w_ in c.winfo_children():
                w_.configure(bg=colr, cursor="")
        word = SEVEN_FORMS[(trait, form)][0]
        if ok:
            tk.Label(result, text=f"\u2713  Recorded: {_form_label(trait, form)}",
                     font=("Segoe UI", 15, "bold"), bg=bg, fg=GREEN).pack(anchor="w")
            tk.Label(result, text="Abbot Cyril: \u201c" + SEVEN_FORMS[(trait, form)][2] + "\u201d",
                     font=("Segoe UI", 13, "italic"), bg=bg, fg=INK, wraplength=520,
                     justify="left").pack(anchor="w", pady=(4, 0))
            try:
                app._toast(f"Into your notebook: {word} ({_TRAIT_NAME[trait]}, plant {pid}).",
                           level="info")
            except Exception:
                pass
        else:
            wrong_word = SEVEN_FORMS[(trait, f)][0]
            tk.Label(result, text="Not quite, Gregor. Look again.",
                     font=("Segoe UI", 15, "bold"), bg=bg, fg="#a0522d").pack(anchor="w")
            tk.Label(result, text=("Abbot Cyril: \u201c" + _seven_why(trait, form, wrong_word)
                                   + "\u201d"),
                     font=("Segoe UI", 13, "italic"), bg=bg, fg=INK, wraplength=520,
                     justify="left").pack(anchor="w", pady=(4, 0))
            tk.Label(result, text="Look at the plant once more, then record it again.",
                     font=("Segoe UI", 12), bg=bg, fg=MUTED).pack(anchor="w", pady=(4, 0))
        btn = tk.Label(result, text="Close", font=("Segoe UI", 14, "bold"), bg="#e8e0cf",
                       fg=INK, padx=14, pady=4, cursor="hand2")
        btn.pack(anchor="e", pady=(10, 0))
        _click(app, btn, _close)
        try:
            check_all(app)
        except Exception:
            pass
        _refresh_indicator(app)
        seven_update_marks(app)
        if on_done is not None:
            try:
                on_done()
            except Exception:
                pass

    for i, f in enumerate(forms):
        word, desc, _x = SEVEN_FORMS[(trait, f)]
        c = tk.Frame(opts, bg=CARD, cursor="hand2", padx=12, pady=8, highlightthickness=2,
                     highlightbackground=EDGE)
        c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
        opts.grid_columnconfigure(i, weight=1, uniform="o")
        tk.Label(c, text=word, font=("Segoe UI", 16, "bold"), bg=CARD, fg=INK,
                 cursor="hand2").pack(anchor="w")
        tk.Label(c, text=desc, font=("Segoe UI", 13), bg=CARD, fg=MUTED, wraplength=230,
                 justify="left", cursor="hand2").pack(anchor="w", pady=(2, 0))
        cards.append((c, f))

        def _hov(on, c=c):
            if state["done"]:
                return
            colr = HOVER_BG if on else CARD
            c.configure(bg=colr)
            for w_ in c.winfo_children():
                w_.configure(bg=colr)
        for w_ in [c] + list(c.winfo_children()):
            _click(app, w_, lambda f=f: _answer(f))
            w_.bind("<Enter>", lambda e, h=_hov: h(True))
            w_.bind("<Leave>", lambda e, h=_hov, c=c: (
                None if c.winfo_containing(e.x_root, e.y_root) in [c] + list(c.winfo_children())
                else h(False)))
    win.protocol("WM_DELETE_WINDOW", _close)
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        if near is not None and near.winfo_exists():
            x = near.winfo_rootx() + near.winfo_width() // 2 - ww // 2
            y = near.winfo_rooty() + near.winfo_height() + 8
        else:
            x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
            y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 2
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        x = max(0, min(x, sw - ww - 10))
        y = max(0, min(y, sh - wh - 60))
        win.geometry(f"+{x}+{y}")
    except Exception:
        pass
    # shown only now, in its place (the Mac showed it at the left first)
    try:
        win.deiconify()
    except Exception:
        pass
    return win


def _seven_auto_record(app):
    """The Magnificent Seven: a plant that shows a form not yet in the
    notebook is written down by itself, as a note on the plant (its golden
    quill)."""
    if not seven_active(app):
        return
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    p = _sparams(app)
    for t in tiles:
        pl = getattr(t, "plant", None)
        if pl is None or not getattr(pl, "alive", True):
            continue
        for k, *_r in TRAITS:
            if seven_status(app, pl, k) != "record":
                continue
            form = _plant_form(pl, k)
            if form is None or form in (p["recorded"].get(k) or {}):
                continue
            p["recorded"].setdefault(k, {})[form] = str(pl.id)
            word = SEVEN_FORMS[(k, form)][0]
            text = f"The Magnificent Seven: {_form_label(k, form)} ({_TRAIT_NAME[k]})."
            try:
                app._add_auto_note(pl.id, text)
                app._toast(f"Into your notebook: {word} ({_TRAIT_NAME[k]}, plant {pl.id}).",
                           level="info")
            except Exception:
                pass


def check_seven(app):
    _seven_auto_record(app)
    rec = _sparams(app)["recorded"] if seven_active(app) else (
        (getattr(app, "_active_mission_params", None) or {}).get("recorded") or {})
    seen = {k: set((rec.get(k) or {}).keys()) for k, *_ in TRAITS}
    items = []
    n_done = 0
    for key, name, dom, rec_ in TRAITS:
        both = dom in seen[key] and rec_ in seen[key]
        n_done += both
        missing = [_form_label(key, f) for f in (dom, rec_) if f not in seen[key]]
        text = (f"{name.capitalize()}: both forms recorded" if both else
                f"{name.capitalize()}: still missing {' and '.join(missing)}")
        items.append((text, both,
                      [(key, dom, dom in seen[key]), (key, rec_, rec_ in seen[key])]))
    hint = "" if n_done == 7 else _seven_hint(app, seen)
    if seven_active(app):
        seven_update_marks(app)
    return Progress(n_done == 7, items, hint)


_SEVEN_WHEN = {"plant_height": "as it grows", "flower_color": "when it buds",
               "flower_position": "when it buds", "pod_color": "once its pods form",
               "pod_shape": "once its pods are full"}


def _seven_hint(app, seen):
    """Names what is missing and where it can be found."""
    missing = [(k, f) for k, _n, d, r in TRAITS for f in (d, r) if f not in seen[k]]
    if not missing:
        return ""
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    plants = [t.plant for t in tiles
              if getattr(t, "plant", None) is not None and getattr(t.plant, "alive", True)
              and _plant_counts(t.plant)]
    # shown now: record it
    now = []
    for p in plants:
        for k, f in missing:
            if seven_status(app, p, k) == "record" and _plant_form(p, k) == f:
                now.append((p, k, f))
    if now:
        p, k, f = now[0]
        more = len({(k_, f_) for _p, k_, f_ in now}) - 1
        return (f"Plant {p.id} shows {_form_label(k, f)}: it goes into your notebook "
                f"(the quill on its plot)." + (f" {more} more form{'s' if more != 1 else ''} "
                                               f"too." if more > 0 else ""))
    # still to come on a growing plant
    for k, f in missing:
        for p in plants:
            if _norm((getattr(p, "traits", None) or {}).get(k)) == f and _plant_form(p, k) is None:
                names = ", ".join(_form_label(k_, f_) for k_, f_ in missing[:4])
                if len(missing) > 4:
                    names += " \u2026"
                return (f"Still missing: {names}. "
                        f"Plant {p.id} will show {_form_label(k, f)} {_SEVEN_WHEN.get(k, 'soon')}.")
    bag = _seven_bag(app)
    if bag:
        return (f"Sow last year's harvest: press Plant, choose \u00bbLast year's harvest\u00ab "
                f"and click the plots ({len(bag)} peas left).")
    k, f = missing[0]
    return (f"No plant here has {_form_label(k, f)}: harvest the peas of your plants and sow "
            "them, and their children may show it.")


# ---------------------------------------------------------------------------
# EASY — A Season in the Garden (five plants from seed to ripe pods)
# ---------------------------------------------------------------------------

SEASON_NEED = 5
# (stage reached, checklist words)
SEASON_STAGES = ((2, "sprouted"), (4, "in bud"), (5, "in flower"), (6, "with pods"),
                 (7, "with ripe pods"))


SEASON_KEY = "mission_season"
SEASON_MISTAKES = 2          # wrong stage names allowed in the whole season
# What Cyril says once a stage is named correctly
SEASON_NOTES = {
    2: "The first leaves are out, and the store in the seed is nearly used up.",
    4: "Buds already! Inside them the flowers pollinate themselves, before they even open.",
    5: "Open flowers. For a pea the pollination is already done: now the pods begin.",
    6: "The pods swell, and inside them the peas are growing.",
    7: "Ripe and dry: these peas can be harvested and planted again.",
}


def _season_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == SEASON_KEY:
            app._active_mission_params = par
    par.setdefault("max_stage", {})
    par.setdefault("lost", [])
    par.setdefault("named", [])
    return par


def _season_scan(app):
    """Updates each plant's furthest stage; returns (params, stages of the
    living plants, furthest first)."""
    par = _season_params(app)
    best, lost = par["max_stage"], par["lost"]
    alive = []
    imp = _imported(app)
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    for t in tiles:
        p = getattr(t, "plant", None)
        if p is None or getattr(p, "id", None) is None or str(p.id) in imp:
            continue
        k = str(p.id)
        if k in (par.get("replaced") or ()):
            continue                          # (a seed that never came up, replaced)
        st = int(getattr(p, "stage", 0) or 0)
        # (a dead plant keeps the stage it died in: one that withered with
        # ripe pods, e.g. during Fast Forward, still counts)
        if st > int(best.get(k, 0) or 0):
            best[k] = st
        if getattr(p, "alive", True):
            alive.append(st)
        elif getattr(p, "failed_to_sprout", False):
            # a seed that never came up is no one's fault: Cyril gives
            # another one (once per seed), and it doesn't count as lost
            gone = par.setdefault("replaced", [])
            if k not in gone and getattr(app, "_active_mission", None) == SEASON_KEY:
                gone.append(k)
                best.pop(k, None)
                app.available_seeds = int(getattr(app, "available_seeds", 0) or 0) + 1
                try:
                    app._refresh_seed_counter_var()
                    app._toast("That seed never came up. Abbot Cyril gives you another one.",
                               level="info")
                except Exception:
                    pass
        elif int(best.get(k, 0) or 0) < 7 and k not in lost:
            lost.append(k)
    alive.sort(reverse=True)
    return par, alive


def setup_season(app):
    """Five seeds, no more: each of them counts."""
    app.available_seeds = SEASON_NEED
    try:
        app._refresh_seed_counter_var()
    except Exception:
        pass
    return {"max_stage": {}, "lost": [], "named": []}


def season_pending(app):
    """The stage five plants have just reached and the player still has to
    name (None: nothing to ask)."""
    if getattr(app, "_active_mission", None) != SEASON_KEY:
        return None
    par, alive = _season_scan(app)
    if len(alive) < SEASON_NEED:
        return None
    common = alive[SEASON_NEED - 1]           # the five furthest plants are all this far
    named = set(int(x) for x in par["named"])
    due = [st for st, _w in SEASON_STAGES if st <= common and st not in named]
    if not due:
        return None
    # a stage passed unseen (time hurried on somehow): not asked any more,
    # but it shows as skipped and counts as a wrong answer
    for st in due[:-1]:
        par["named"].append(st)
        par.setdefault("skipped", []).append(st)
        par["mistakes"] = int(par.get("mistakes", 0) or 0) + 1
    return due[-1]


def wrinkled_pending(app):
    """Cyril's counting question (The Hidden Form Breeds True) is due."""
    if getattr(app, "_active_mission", None) != WRINKLED_KEY:
        return False
    try:
        k = _wrinkled_trait(app)
        st = _wrinkled_state(app)
        par = _wparams_w(app)
        return (not par.get("answered")
                and all(f in st and st[f][4] >= WRINKLED_NEED
                        for f in (_dominant(k), _recessive(k))))
    except Exception:
        return False


LATER_MINUTES = (1, 2, 5)       # »Later«: when Cyril comes back, the player's choice


def _q_wait(app, name, default):
    """Seconds until Cyril asks again after his window `name` was closed:
    what the player chose with »Later« (else `default`)."""
    try:
        return float(getattr(app, f"_{name}_q_wait", default) or default)
    except Exception:
        return default


def _later_choice(app, win, bar, bg, name, keep=None, default=45, words=None):
    """»Later« pressed: Cyril says he'll come back, and the player picks
    when (1, 2 or 5 minutes). Replaces the window's buttons; picking closes
    the window. (Hurrying time brings him back at once, as before.)"""
    import time as _t
    try:
        wrap = max(260, int(bar.winfo_width()) - 10)    # (as wide as the window already is)
    except Exception:
        wrap = 520
    for c in bar.winfo_children():
        c.destroy()
    tk.Label(bar, text=words or ("Abbot Cyril: \u201cTake your time, Gregor, have a look at your "
                                 "plants. I shall come back to you in \u2026\u201d"),
             font=("Segoe UI", 13, "italic"), bg=bg, fg=INK, wraplength=wrap,
             justify="left").pack(anchor="w")
    row = tk.Frame(bar, bg=bg)
    row.pack(anchor="e", pady=(8, 0))

    def _go(mins):
        if keep is not None:
            try:
                keep()
            except Exception:
                pass
        setattr(app, f"_{name}_q_closed", _t.time())
        setattr(app, f"_{name}_q_wait", 60.0 * mins)
        try:
            win.destroy()
        except Exception:
            pass
        try:
            app._toast(f"Abbot Cyril will come back in {mins} minute{'s' if mins != 1 else ''}.",
                       level="info")
        except Exception:
            pass
    for mins in LATER_MINUTES:
        b = tk.Label(row, text=f"{mins} minute{'s' if mins != 1 else ''}",
                     font=("Segoe UI", 14, "bold"), bg="#7A9A3C", fg="white", padx=14, pady=5,
                     cursor="hand2")
        b.pack(side="left", padx=(8, 0))
        _click(app, b, lambda m=mins: _go(m))
    try:
        win.update_idletasks()
    except Exception:
        pass


def time_blocked(app):
    """True while one of Cyril's questions waits (the stage question of A
    Season in the Garden, the counting question of The Hidden Form Breeds
    True): Fast Forward, the hour button and a faster speed are refused,
    and the question comes back at once."""
    if crow_time_blocked(app):
        try:
            import random as _r
            app._toast(_r.choice(CROW_NO_HURRY), level="info")
        except Exception:
            pass
        return True
    try:
        season = season_pending(app) is not None
        count = (not season) and wrinkled_pending(app)
        quiz = (not season and not count) and pure_quiz_pending(app)
    except Exception:
        return False
    if not (season or count or quiz):
        return False
    try:
        if season:
            app._season_q_closed = 0
            app.root.after(50, lambda: open_season_question(app))
        elif count:
            app._wrinkled_q_closed = 0
            app.root.after(50, lambda: open_wrinkled_question(app))
        else:
            app._pure_q_closed = 0
            app.root.after(50, lambda: open_pure_quiz(app))
    except Exception:
        pass
    try:
        app._toast("Cyril is waiting for your answer first.", level="info")
    except Exception:
        pass
    return True


# Missions during which Fast Forward (and »Skip to sunny day«) can't be used
NO_FF_MISSIONS = ("mission_season",)


def ff_blocked(app):
    """True (with a word from Cyril) while a mission without Fast Forward is
    active: A Season in the Garden is meant to be lived through hour by
    hour, the plants watched and watered."""
    try:
        m = active_mission(app)
    except Exception:
        return False
    if not m or m.get("key") not in NO_FF_MISSIONS:
        return False
    try:
        app._toast(f"No Fast Forward during »{m['short']}«, Gregor: the plants need you "
                   "every day.", level="info")
    except Exception:
        pass
    return True


def ff_should_stop(app):
    """Fast Forward stops for a question of the active mission."""
    try:
        return (season_pending(app) is not None or wrinkled_pending(app)
                or pure_quiz_pending(app))
    except Exception:
        return False


def check_season(app):
    par, alive = _season_scan(app)
    best, lost = par["max_stage"], par["lost"]
    named = set(int(x) for x in par["named"])
    alive_best = {k: v for k, v in best.items() if k not in lost}
    items = [(f"Seeds sown: {min(len(best), SEASON_NEED)}/{SEASON_NEED}",
              len(best) >= SEASON_NEED)]
    for st, words in SEASON_STAGES:
        n = sum(1 for v in alive_best.values() if int(v) >= st)
        skipped = st in (par.get("skipped") or ())
        items.append((f"Plants {words}: {min(n, SEASON_NEED)}/{SEASON_NEED}"
                      + (", skipped: counts as a wrong answer" if skipped else
                         ", stage named" if st in named else ""),
                      st in named and not skipped))
    mistakes = int(par.get("mistakes", 0) or 0)
    items.append((f"Wrong or skipped stage names: {mistakes} (at most {SEASON_MISTAKES})",
                  mistakes <= SEASON_MISTAKES))
    # the season ends when the ripe seeds are named: passed only with few
    # wrong answers (Cyril says so then, not before)
    done = 7 in named and mistakes <= SEASON_MISTAKES
    too_many = 7 in named and mistakes > SEASON_MISTAKES
    par["fail_why"] = "mistakes" if too_many else "lost"
    pend = season_pending(app)
    # too few left to raise five: plants still growing, seeds still to sow
    left = len(alive) + int(getattr(app, "available_seeds", 0) or 0) + len(
        getattr(app, "harvest_inventory", None) or [])
    failed = (not done and getattr(app, "_active_mission", None) == SEASON_KEY
              and (left < SEASON_NEED or too_many))
    if failed and not too_many:
        par["fail_why"] = "lost"
    if done:
        hint = ""
    elif pend is not None:
        hint = "Your plants have reached a new stage: Cyril asks which one."
    elif lost:
        hint = (f"{len(lost)} plant{'s' if len(lost) != 1 else ''} lost on the way. Watch the "
                "blue bar under each plant: neither dry nor soaking wet.")
    elif len(best) < SEASON_NEED:
        hint = f"Sow {SEASON_NEED - len(best)} more seed{'s' if SEASON_NEED - len(best) != 1 else ''}."
    else:
        hint = ("Water when the soil gets dry, and keep an eye on the weather. Whenever all "
                "five reach a new stage, time stops and Cyril asks which stage it is.")
    if pend is not None and not getattr(app, "fast_forward", False):
        # (a window still open from the stage before, answered but not yet
        # closed with »Continue«, doesn't count: the new question replaces it)
        is_open = _season_win_asking(app, pend)
        import time as _t
        if not is_open and _t.time() - float(getattr(app, "_season_q_closed", 0) or 0) > _q_wait(app, "season", 30):
            try:
                app.root.after(300, lambda: open_season_question(app))
            except Exception:
                pass
    prog = Progress(done, items, hint)
    prog.failed = failed
    return prog


def _season_win_asking(app, st):
    """True while Cyril's window is open and still asks about stage `st`."""
    w = getattr(app, "_season_q_win", None)
    try:
        return (w is not None and w.winfo_exists()
                and getattr(w, "_season_stage", None) == st
                and not getattr(w, "_season_done", False))
    except Exception:
        return False


def _season_restore_speed(app):
    """After a stage is named: the game speed from before Cyril asked
    (unless the player has changed it meanwhile, or he asks again)."""
    prev = getattr(app, "_season_prev_speed", None)
    if prev is None or season_pending(app) is not None:
        return
    app._season_prev_speed = None
    try:
        import sys
        mod = sys.modules.get(type(app).__module__)
        rt = float(getattr(mod, "SPEED_REAL_TIME_SECS", 3600.0))
        if abs(float(getattr(app, "day_length_s", rt) or rt) - rt) < 1e-6:
            app._set_day_length(float(prev))
    except Exception:
        pass


def open_season_question(app):
    """»Which stage are they in?« — all stages to choose from at first, only
    the later ones after each stage named. Time runs at real time while
    Cyril asks."""
    st = season_pending(app)
    if st is None:
        return None
    old = getattr(app, "_season_q_win", None)
    try:
        if old is not None and old.winfo_exists():
            if _season_win_asking(app, st):
                old.lift()
                return old
            # the window of the stage before, answered but left open (no
            # »Continue«): it makes way for the new question
            old.destroy()
    except Exception:
        pass
    # real time: nothing races on while the player looks (the speed before
    # is kept, and comes back once the stage is named)
    try:
        import sys
        mod = sys.modules.get(type(app).__module__)
        rt = float(getattr(mod, "SPEED_REAL_TIME_SECS", 3600.0))
        cur = float(getattr(app, "day_length_s", rt) or rt)
        if cur < rt - 1e-6:
            app._season_prev_speed = cur
        app._set_day_length(rt)
    except Exception:
        pass
    try:
        from plant import STAGE_NAMES
    except Exception:
        STAGE_NAMES = {1: "Seed", 2: "Seedling", 3: "Young plant", 4: "Budding",
                       5: "Flowering", 6: "Pod development", 7: "Mature seeds"}
    par = _season_params(app)
    last = max([int(x) for x in par["named"]] or [0])
    choices = [k for k in range(2, 8) if k > last]
    import random as _r
    _r.shuffle(choices)                      # (in a new order every time)
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()          # shown once placed (below)
    app._season_q_win = win
    win._season_stage = st
    win._season_done = False
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="Look at your plants,\nGregor!", font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK, justify="left").pack(anchor="w")
    tk.Label(outer, text=((f"All {SEASON_NEED} of them have now reached the same stage. "
                           "Which stage is it?") if len(choices) > 1 else
                          (f"All {SEASON_NEED} of them have now reached the last stage of "
                           "their season.")),
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED, wraplength=280,
             justify="left").pack(anchor="w", pady=(4, 12))
    opts = tk.Frame(outer, bg=bg)
    opts.pack(fill="x")
    msg = tk.Label(outer, text="", font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d",
                   wraplength=280, justify="left")
    msg.pack(anchor="w", pady=(10, 0))
    note = tk.Label(outer, text="", font=("Segoe UI", 13, "italic"), bg=bg, fg=INK,
                    wraplength=280, justify="left")
    note.pack(anchor="w")
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(12, 0))
    state = {"done": False}
    btns = {}

    def _close():
        if not state["done"]:
            import time as _t
            app._season_q_closed = _t.time()     # (asked again a little later)
            app._season_q_wait = 30
        try:
            win.destroy()
        except Exception:
            pass
        if state["done"]:
            try:
                app.root.after(100, lambda: _season_restore_speed(app))
            except Exception:
                pass

    def _pick(k):
        if state["done"] or btns[k].cget("state") == "disabled":
            return
        if k != st:
            btns[k].configure(bg="#eadcd2", fg="#b0a090", cursor="", state="disabled")
            par["mistakes"] = int(par.get("mistakes", 0) or 0) + 1
            n = par["mistakes"]
            msg.configure(text=("Not quite. Look again: select one of the five plants (Inspect "
                                "shows its stage)."
                                + (f" ({n} wrong answer{'s' if n != 1 else ''}: Cyril allows "
                                   f"{SEASON_MISTAKES} in the whole season.)"
                                   if n <= SEASON_MISTAKES else
                                   " (More wrong answers than Cyril allows: this season "
                                   "won't pass.)")))
            return
        state["done"] = True
        win._season_done = True
        if st not in par["named"]:
            par["named"].append(st)
        btns[k].configure(bg="#7A9A3C", fg="white")
        msg.configure(text=f"✓  {STAGE_NAMES.get(st, st)}, quite right!", fg=GREEN)
        text = SEASON_NOTES.get(st, "")
        note.configure(text="Abbot Cyril: “" + text + "”")
        try:
            check_all(app)
        except Exception:
            pass
        # it closes by itself once Cyril's remark has had time to be read
        # (a second per ~14 letters, 4 to 10 s), counting down on the button
        left = {"s": max(4, min(10, round(len(text) / 14)))}

        def _tick():
            try:
                if not win.winfo_exists():
                    return
            except Exception:
                return
            if left["s"] <= 0:
                _close()
                return
            ok.configure(text=f"Continue ({left['s']})")
            left["s"] -= 1
            win.after(1000, _tick)
        _tick()

    for i, k in enumerate(choices):
        b = tk.Label(opts, text=STAGE_NAMES.get(k, str(k)), font=("Segoe UI", 14, "bold"),
                     bg=CARD, fg=INK, padx=12, pady=7, cursor="hand2", anchor="w",
                     highlightthickness=2, highlightbackground=EDGE)
        b.pack(fill="x", pady=(0, 6))
        _click(app, b, lambda k=k: _pick(k))
        btns[k] = b
    ok = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                  padx=14, pady=5, cursor="hand2")
    ok.pack(side="right")
    # »Later«: Cyril comes back when the player says; »Continue« (answered): closes
    _click(app, ok, lambda: (_close() if state["done"] else
                             _later_choice(app, win, bar, bg, "season", default=30)))
    win.protocol("WM_DELETE_WINDOW", _close)
    # placed like the »Traits only« window: at the right of the garden, its
    # top level with the garden's top (the plants stay in view)
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        try:
            plots = [t for t in app._all_plot_tiles() if t.winfo_ismapped()]
            right = max(t.winfo_rootx() + t.winfo_width() for t in plots)
            top = min(t.winfo_rooty() for t in plots)
            x, y = right + 12 - ww, top
        except Exception:
            x = app.root.winfo_rootx() + app.root.winfo_width() - ww - 20
            y = app.root.winfo_rooty() + 120
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    # shown only now, in its place (the Mac showed it at the left first)
    try:
        win.deiconify()
    except Exception:
        pass
    return win


# ---------------------------------------------------------------------------
# MEDIUM — The Hidden Form Breeds True (seed shape or seed colour, chosen: a
# harvested pea of each form, selfed, its peas counted in the TIE, and what
# was seen told to Cyril)
# ---------------------------------------------------------------------------

WRINKLED_NEED = 6          # own (selfed) pods harvested from each plant (about 35 peas:
                           # a hidden form shows almost surely)
WRINKLED_KEY = "mission_wrinkled"
WRINKLED_TRAITS = ("seed_shape", "seed_color")
# the TIE's »Trait shown« for each (see traitinheritanceexplorer.trait_mode)
_TIE_MODE = {"seed_shape": "seed shape", "seed_color": "seed color"}
_TIE_LABEL = {"seed_shape": "Seed shape", "seed_color": "Seed color"}


def setup_wrinkled(app):
    """The seed merchant's peas: two of the recessive form, four that look
    dominant - three of them secretly hybrids, so the hidden form can come
    back in their pods."""
    k = (getattr(app, "_mission_choice", None) or {}).get(WRINKLED_KEY)
    k = k if k in WRINKLED_TRAITS else "seed_shape"
    dom, rec = _dominant(k), _recessive(k)
    peas = [_merchant_pea(k, rec), _merchant_pea(k, dom, hybrid=True),
            _merchant_pea(k, dom, hybrid=True), _merchant_pea(k, rec),
            _merchant_pea(k, dom), _merchant_pea(k, dom, hybrid=True)]
    app.available_seeds = len(peas)
    try:
        app._refresh_seed_counter_var()
    except Exception:
        pass
    return {"trait": k, "tie": [], "merchant": peas,
            "first_id": int(getattr(app, "next_plant_id", 1) or 1)}


def _wrinkled_trait(app):
    k = chosen_trait(app, WRINKLED_KEY)
    return k if k in WRINKLED_TRAITS else "seed_shape"


def _selfed_seeds(app):
    """{mother id: [seed records from her own pollen]} from every harvest."""
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    out = {}
    for m, recs in store.items():
        for r in recs or []:
            if _crossed(m, r.get("donor")):
                continue
            out.setdefault(str(m), []).append(r)
    return out


def _wparams_w(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == WRINKLED_KEY:
            app._active_mission_params = par
    par.setdefault("tie", [])          # mothers whose peas were looked at in the TIE
    return par


def _wrinkled_merchant_plant(app, pid):
    """Grown from one of the seed merchant's peas in this mission (sown
    after it began)."""
    par = getattr(app, "_active_mission_params", None) or {}
    start = par.get("first_id")
    try:
        return start is not None and int(pid) >= int(start)
    except Exception:
        return False


def _wrinkled_state(app):
    """{dominant/recessive form: (plant id, n dominant, n recessive (its own
    peas), (n dominant, n recessive) of all its harvested peas, pods)} — for
    each form the best plant grown from a HARVESTED pea of that form (not a
    starting seed: its pea was never seen)."""
    _wparams_w(app)                    # (the mission's own record exists)
    k = _wrinkled_trait(app)
    dom, rec = _dominant(k), _recessive(k)
    plants = _all_plants(app)
    own = _selfed_seeds(app)
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    best = {}
    for pid, snap in plants.items():
        # (a pea of the merchant's, or of your own harvest: its look is
        # known; an ordinary starting seed's was never seen)
        if snap.get("mom") is None and not _wrinkled_merchant_plant(app, pid):
            continue
        form = _norm((snap.get("traits") or {}).get(k))
        if form not in (dom, rec):
            continue
        recs = own.get(pid) or []
        n_d = sum(1 for r in recs if _norm(r.get(k)) == dom)
        n_r = sum(1 for r in recs if _norm(r.get(k)) == rec)
        n_pods = len({str(r.get("pod")) for r in recs})
        # every pea harvested from it, crossed ones too (as the inspection
        # window's »harvested seeds« counts them)
        allr = store.get(str(pid)) or []
        tot = (sum(1 for r in allr if _norm(r.get(k)) == dom),
               sum(1 for r in allr if _norm(r.get(k)) == rec))
        if form == dom:
            # the dominant-looking one that let its hidden form show first
            key = (n_r > 0, n_pods, n_d + n_r)
        else:
            key = (n_pods >= WRINKLED_NEED and n_d == 0, n_pods, n_d + n_r)
        cur = best.get(form)
        if cur is None or key > cur[0]:
            best[form] = (key, pid, n_d, n_r, tot, n_pods)
    return {f: v[1:] for f, v in best.items()}


def check_wrinkled(app):
    k = _wrinkled_trait(app)
    dom, rec = _dominant(k), _recessive(k)
    st = _wrinkled_state(app)
    par = _wparams_w(app)
    items, ok = [], {}
    icons = _pair_icons(k)
    # 1) the recessive form breeds true: its own pods, all of its form
    b = st.get(rec)
    if b is None:
        items.append((f"A {rec} pea sown: its own peas show whether it breeds true", False,
                      icons))
        ok[rec] = False
    else:
        pid, n_d, n_r, _seen, n_pods = b
        ok[rec] = n_pods >= WRINKLED_NEED and n_d == 0
        items.append((f"{rec.capitalize()} breeds true: plant {pid}, "
                      f"{min(n_pods, WRINKLED_NEED)}/{WRINKLED_NEED} of its own pods"
                      + ("" if not n_pods else (f", all {rec}" if not n_d else
                                                f", but {n_d} {dom} among them")),
                      ok[rec], icons))
    # 2) the hidden form comes back: a dominant-looking plant whose own
    #    peas include recessive ones
    b = st.get(dom)
    if b is None:
        items.append((f"A {dom}-looking pea sown: does it hide the {rec} form?", False, icons))
        ok[dom] = False
    else:
        pid, n_d, n_r, _seen, n_pods = b
        ok[dom] = n_r > 0
        items.append(((f"The hidden form is back: plant {pid} looked {dom}, and {n_r} of its own "
                       f"peas are {rec}") if n_r else
                      (f"Plant {pid} ({dom}): {n_pods} of its own pods so far, all {dom} — "
                       f"keep harvesting, or self another {dom} one"), ok[dom], icons))
    both = ok[rec] and ok[dom]
    seen = both
    # a form run out (no pea left, no plant of it growing): Cyril brings
    # two more from the seed merchant (dominant-looking ones: hybrids)
    q = par.get("merchant") if isinstance(par, dict) else None
    if getattr(app, "_active_mission", None) == WRINKLED_KEY and isinstance(q, list) and not both:
        live = []
        for t_ in getattr(app, "tiles", None) or []:
            p_ = getattr(t_, "plant", None)
            if p_ is None or not getattr(p_, "alive", True):
                continue
            live.append(_norm((getattr(p_, "traits", None) or {}).get(k)))
        for form in (rec, dom):
            if ok[form] or form in live or any(e.get("form") == form for e in q):
                continue
            q.extend(_merchant_pea(k, form, hybrid=(form == dom))
                     for _ in range(MERCHANT_EXTRA))
            app.available_seeds = int(getattr(app, "available_seeds", 0) or 0) + MERCHANT_EXTRA
            try:
                app._refresh_seed_counter_var()
                app._toast(f"Abbot Cyril brings {MERCHANT_EXTRA} more {form} peas from the "
                           "seed merchant.", level="info")
            except Exception:
                pass
    answered = bool(par.get("answered"))
    items.append(("Cyril's question answered: how many of each did they give?", answered))
    done = both and seen and answered
    if done:
        hint = ""
    elif not ok[rec]:
        hint = (f"Sow the seed merchant's {rec} peas (Plant › Seed merchant's peas), let "
                f"them pollinate themselves and harvest {WRINKLED_NEED} of their own pods.")
    elif not ok[dom]:
        hint = (f"Now the {dom}-looking peas: sow them, let them pollinate themselves and "
                f"harvest their own pods until {rec} peas appear in one of them.")
    else:
        hint = ("Cyril has a question for you. Count the peas of both: the inspection "
                "window shows them under »harvested seeds«.")
    # Cyril asks once all is ready (again a little later if the window was
    # closed without an answer)
    if (both and seen and not answered and getattr(app, "_active_mission", None) == WRINKLED_KEY
            and not getattr(app, "fast_forward", False)):
        import time as _t
        w = getattr(app, "_wrinkled_q_win", None)
        try:
            is_open = w is not None and w.winfo_exists()
        except Exception:
            is_open = False
        if not is_open and _t.time() - float(getattr(app, "_wrinkled_q_closed", 0) or 0) > _q_wait(app, "wrinkled", 45):
            try:
                app.root.after(600, lambda: open_wrinkled_question(app))
            except Exception:
                pass
    return Progress(done, items, hint)


def open_wrinkled_question(app):
    """»What did you see?« — how many peas of each form each of the two
    plants gave (as the TIE shows them)."""
    if getattr(app, "_active_mission", None) != WRINKLED_KEY:
        return None
    old = getattr(app, "_wrinkled_q_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    k = _wrinkled_trait(app)
    dom, rec = _dominant(k), _recessive(k)
    st = _wrinkled_state(app)
    if dom not in st or rec not in st:
        return None
    import time as _t
    # real time: nothing races on while the player counts
    try:
        import sys
        mod = sys.modules.get(type(app).__module__)
        app._set_day_length(float(getattr(mod, "SPEED_REAL_TIME_SECS", 3600.0)))
    except Exception:
        pass
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()          # shown once placed (below)
    app._wrinkled_q_win = win
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="What did you see, Gregor?", font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text=(f"How many {dom} and how many {rec} peas did each plant give? "
                          "Count each plant's own peas: in its Inspect window under "
                          "»harvested seeds«, or in the TIE: Pod Seeds, "
                          f"»Show … own harvest ▶«, under »{_TIE_LABEL[k]}«."),
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED, wraplength=520,
             justify="left").pack(anchor="w", pady=(4, 12))
    grid = tk.Frame(outer, bg=bg)
    grid.pack(anchor="w")
    vcmd = (win.register(lambda v: v == "" or (v.isdigit() and len(v) <= 4)), "%P")
    entries = {}
    for r, form in enumerate((rec, dom)):
        pid = st[form][0]
        tk.Label(grid, text=f"Plant {pid}, from a {form} pea:", font=("Segoe UI", 14, "bold"),
                 bg=bg, fg=INK).grid(row=r, column=0, sticky="w", pady=6, padx=(0, 14))
        for c, f in enumerate((dom, rec)):
            try:
                ic = _photo_label(grid, _trait_pil(k, f, 30), bg)
                ic.grid(row=r, column=1 + c * 3, padx=(8, 2))
            except Exception:
                pass
            tk.Label(grid, text=f, font=("Segoe UI", 13), bg=bg, fg=INK).grid(
                row=r, column=2 + c * 3, sticky="w")
            e = tk.Entry(grid, width=5, font=("Segoe UI", 14), justify="center",
                         validate="key", validatecommand=vcmd)
            e.grid(row=r, column=3 + c * 3, padx=(6, 10))
            # what was typed last time (»Later« keeps it)
            v = str((_wparams_w(app).get("draft") or {}).get(f"{form}:{f}", "") or "")
            if v.isdigit():
                e.insert(0, v)
            entries[(form, f)] = e
    msg = tk.Label(outer, text="", font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d",
                   wraplength=520, justify="left")
    msg.pack(anchor="w", pady=(10, 0))
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(12, 0))

    def _keep():
        try:
            _wparams_w(app)["draft"] = {f"{a}:{b}": e.get() for (a, b), e in entries.items()}
        except Exception:
            pass

    def _close():
        _keep()
        app._wrinkled_q_closed = _t.time()
        app._wrinkled_q_wait = 45
        try:
            win.destroy()
        except Exception:
            pass

    def _answer():
        _keep()
        cur = _wrinkled_state(app)
        wrong = []
        for form in (rec, dom):
            pid, n_d, n_r, tot = cur[form][:4]
            try:
                a_d = int(entries[(form, dom)].get() or -1)
                a_r = int(entries[(form, rec)].get() or -1)
            except Exception:
                a_d = a_r = -1
            # its own peas (TIE) or all its harvested peas (inspection window)
            if (a_d, a_r) not in ((n_d, n_r), tuple(tot)):
                wrong.append(f"plant {pid}")
        if wrong:
            msg.configure(text=(f"Not quite: count again for {' and '.join(wrong)}. Select it "
                                "and inspect it: »harvested seeds« shows how many of each it "
                                "gave."))
            return
        par = _wparams_w(app)
        par["answered"] = {f: [cur[f][1], cur[f][2]] for f in (rec, dom)}
        try:
            win.destroy()
        except Exception:
            pass
        try:
            check_all(app)
        except Exception:
            pass

    ok_btn = tk.Label(bar, text="That is what I saw", font=("Segoe UI", 14, "bold"),
                      bg="#7A9A3C", fg="white", padx=14, pady=5, cursor="hand2")
    ok_btn.pack(side="right")
    _click(app, ok_btn, _answer)
    later = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right", padx=(0, 8))
    _click(app, later, lambda: _later_choice(app, win, bar, bg, "wrinkled", keep=_keep))
    win.protocol("WM_DELETE_WINDOW", _close)
    win.bind("<Return>", lambda e: _answer())
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 2
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    # shown only now, in its place (the Mac showed it at the left first)
    try:
        win.deiconify()
        entries[(rec, dom)].focus_set()
    except Exception:
        pass
    return win


def congrats_pictures_wrinkled(app):
    """The two forms in Cyril's window: which one is dominant, which recessive."""
    k = _wrinkled_trait(app)
    out = []
    for f, role in ((_dominant(k), "dominant"), (_recessive(k), "recessive")):
        try:
            out.append((_trait_pil(k, f, 48), f"{f}\n{role}"))
        except Exception:
            pass
    return out


def congrats_wrinkled(app):
    k = _wrinkled_trait(app)
    dom, rec = _dominant(k), _recessive(k)
    par = getattr(app, "_active_mission_params", None) or {}
    ans = par.get("answered") if isinstance(par, dict) else None
    st = _wrinkled_state(app)
    r_ = (ans or {}).get(rec) or (list(st[rec][1:3]) if rec in st else [0, 0])
    d_ = (ans or {}).get(dom) or (list(st[dom][1:3]) if dom in st else [0, 0])
    head = (f"{r_[1]} {rec} peas from the {rec} plant, and not one {dom}: the hidden form "
            "always breeds true. ")
    if d_[1] > 0:
        return head + (f"And your {dom} plant gave {d_[0]} {dom} and {d_[1]} {rec} ones! It "
                       f"carried the {rec} form without showing it, Gregor.")
    return head + (f"Your {dom} plant gave only {dom} peas ({d_[0]}): perhaps a true "
                   f"breeder. Yet a {dom} pea may carry the {rec} form unseen. A {rec} one "
                   f"never hides a {dom} one.")


# ---------------------------------------------------------------------------
# EASY — A Mixed Pod (one pod, two kinds of pea)
# ---------------------------------------------------------------------------

def _pods(app):
    """{(mother id, pod): [seed records]} of every harvested pod."""
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    out = {}
    for m, recs in store.items():
        for r in recs or []:
            out.setdefault((str(m), r.get("pod")), []).append(r)
    return out


MIXED_KEY = "mission_mixed_pod"


def _mixed_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == MIXED_KEY:
            app._active_mission_params = par
    return par


def _mixed_donor(rec, mom):
    d = rec.get("donor") if isinstance(rec, dict) else None
    return "self" if d in (None, "", -1) or str(d) == str(mom) else str(d)


def _mixed_ratio_answer(app):
    """(n dominant, n recessive, the ratio as the TIE writes it, its value)
    of all the peas the mixed pod's plant gave, all its pods together."""
    rs = _mixed_params(app).get("ratio_set") or {}
    m, key, dom, rec = rs.get("mom"), rs.get("key"), rs.get("dom"), rs.get("rec")
    if not m or not key:
        return None
    try:
        store = _pod_seeds(app)
        recs = store.get(str(m)) or store.get(m) or []
    except Exception:
        recs = []
    dn = rs.get("donor")
    if dn is not None:          # siblings: same mother, same father (as the TIE)
        recs = [r for r in recs if _mixed_donor(r, m) == dn]
    n_d = sum(1 for r in recs if _norm(r.get(key)) == dom)
    n_r = sum(1 for r in recs if _norm(r.get(key)) == rec)
    if not n_d or not n_r:
        return None
    # the TIE puts the larger number first
    big, small = (n_d, n_r) if n_d >= n_r else (n_r, n_d)
    x = round(big / small, 2)
    return n_d, n_r, f"{x:.2f}".replace(".", ",") + ":1", x


def open_mixed_ratio_question(app):
    """»What is the ratio?« Of all the peas the plant with the mixed pod
    gave (its pods together): read in the TIE, written as it writes it
    (e.g. 2,31 : 1). The TIE stays usable while it is open."""
    if getattr(app, "_active_mission", None) != MIXED_KEY:
        return None
    old = getattr(app, "_mixed_q_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    ans = _mixed_ratio_answer(app)
    if ans is None:
        return None
    rs = _mixed_params(app)["ratio_set"]
    m, key, dom, rec = rs["mom"], rs["key"], rs["dom"], rs["rec"]
    if ans[1] > ans[0]:                  # more of the recessive: ask it that way round
        dom, rec = rec, dom
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    app._mixed_q_win = win
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="One more question, Gregor", font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text=(f"Plant {m} gave {dom} and {rec} peas. Taking all the peas of its "
                          f"pods together, how many {dom} ones are there for each {rec} one?"),
             font=("Segoe UI", 14), bg=bg, fg=INK, wraplength=520, justify="left"
             ).pack(anchor="w", pady=(6, 2))
    tk.Label(outer, text=(f"Open the TIE for one of its children: \u00bbPod Seeds\u00ab shows "
                          f"them all, siblings of every pod, and their ratio (e.g. 30 : 13 "
                          f"is 2,31 : 1)."),
             font=("Segoe UI", 12, "italic"), bg=bg, fg=MUTED, wraplength=520,
             justify="left").pack(anchor="w", pady=(0, 10))
    row = tk.Frame(outer, bg=bg)
    row.pack(anchor="w")
    for f_ in (dom,):
        try:
            _photo_label(row, _trait_pil(key, f_, 30), bg).pack(side="left", padx=(0, 4))
        except Exception:
            pass
    var = tk.StringVar()
    ent = tk.Entry(row, textvariable=var, width=7, font=("Segoe UI", 16), justify="center")
    ent.pack(side="left")
    tk.Label(row, text=" : 1", font=("Segoe UI", 16, "bold"), bg=bg, fg=INK).pack(side="left")
    try:
        _photo_label(row, _trait_pil(key, rec, 30), bg).pack(side="left", padx=(6, 0))
    except Exception:
        pass
    msg = tk.Label(outer, text="", font=("Segoe UI", 13, "italic"), bg=bg, fg="#a0522d",
                   wraplength=520, justify="left")
    msg.pack(anchor="w", pady=(10, 0))
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(12, 0))

    def _close():
        app._mixed_q_closed = __import__("time").time()
        try:
            win.destroy()
        except Exception:
            pass

    def _check(e=None):
        a_ = _mixed_ratio_answer(app)
        if a_ is None:
            return
        n_d, n_r, txt, x = a_
        raw = var.get().strip().replace(" ", "")
        if raw.endswith(":1"):
            raw = raw[:-2]
        try:
            val = float(raw.replace(",", "."))
        except ValueError:
            msg.configure(text="Write it as a number, Gregor, e.g. 2,5 (for 2,5 : 1).")
            return
        if abs(val - x) <= 0.0051:
            _mixed_params(app)["ratio_ok"] = True
            _nb, _ns = (n_d, n_r) if n_d >= n_r else (n_r, n_d)
            msg.configure(fg=GREEN, text=(f"Quite right: {_nb} {dom} and {_ns} {rec}, "
                                          f"{txt.replace(':', ' : ')}."))
            try:
                check_all(app)
            except Exception:
                pass
            win.after(1600, _close)
        else:
            msg.configure(fg="#a0522d", text=(f"Not quite. Count all of plant {m}'s peas "
                                              "again in the TIE, every pod together."))
    ok_b = tk.Label(bar, text="Answer", font=("Segoe UI", 14, "bold"), bg="#7A9A3C", fg="white",
                    padx=16, pady=5, cursor="hand2")
    ok_b.pack(side="right")
    _click(app, ok_b, _check)
    later = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right", padx=(0, 8))
    _click(app, later, _close)
    ent.bind("<Return>", _check)
    win.protocol("WM_DELETE_WINDOW", _close)
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    win.deiconify()
    try:
        ent.focus_set()
    except Exception:
        pass
    return win


def check_mixed_pod(app):
    """A pod with two kinds of pea — and a pea of each kind from that plant
    sown again (the seed picker sorts seeds by the plant that bore them,
    not by pod, so any pod of that plant will do)."""
    pods = _pods(app)
    plants = _all_plants(app)
    mixed = []
    for (m, k), recs in pods.items():
        for key, a, b in (("seed_shape", "round", "wrinkled"), ("seed_color", "yellow", "green")):
            vals = {_norm(r.get(key)) for r in recs}
            if a in vals and b in vals:
                na = sum(1 for r in recs if _norm(r.get(key)) == a)
                mixed.append((m, k, key, na, len(recs) - na, a, b))
    best = None
    for (m, k, key, na, nb, a, b) in mixed:
        sown = {_norm((s_.get("traits") or {}).get(key)) for s_ in plants.values()
                if s_.get("mom") == str(m)}
        score = (a in sown) + (b in sown)
        if best is None or score > best[0]:
            best = (score, (m, k, key, na, nb, a, b), sown)
    items = [(f"Pods opened: {len(pods)}", len(pods) > 0)]
    done = False
    if best:
        score, (m, k, key, na, nb, a, b), sown = best
        items.append((f"A mixed pod: plant {m}, pod {int(k or 0) + 1}: {na} {a} and {nb} {b} peas",
                      True))
        miss = [f for f in (a, b) if f not in sown]
        sown_ok = not miss
        items.append(((f"A {a} and a {b} pea of plant {m} sown again" if not miss else
                       f"Sow a {a} and a {b} pea of plant {m} again (still: {' and '.join(miss)})"),
                      sown_ok))
        # Cyril's last question: the ratio of all of plant m's peas (its
        # pods together, as the TIE shows them), worked out in the TIE
        par = _mixed_params(app)
        if not par.get("ratio_ok"):
            _dn = {_mixed_donor(r, m) for r in pods.get((m, k)) or []}
            par["ratio_set"] = {"mom": str(m), "key": key, "dom": a, "rec": b,
                                "donor": next(iter(_dn)) if len(_dn) == 1 else None}
        answered = bool(par.get("ratio_ok"))
        items.append(("Abbot Cyril's question answered: the ratio of all its peas", answered,
                      _pair_icons(key)))
        done = sown_ok and answered
        if done:
            hint = ""
        elif not sown_ok:
            hint = (f"Plant \u203a seeds of plant {m}: with \u00bbSeed look\u00ab under Filter you "
                    f"pick a {a} and a {b} one.")
        else:
            hint = (f"Abbot Cyril asks for the ratio of all of plant {m}'s peas: open the TIE for "
                    f"one of its children, Pod Seeds, and read it there.")
            if (getattr(app, "_active_mission", None) == MIXED_KEY
                    and not getattr(app, "fast_forward", False)):
                import time as _t
                w = getattr(app, "_mixed_q_win", None)
                try:
                    is_open = w is not None and w.winfo_exists()
                except Exception:
                    is_open = False
                if (not is_open and _t.time() - float(getattr(app, "_mixed_q_closed", 0) or 0)
                        > _q_wait(app, "mixed", 45)):
                    try:
                        app.root.after(600, lambda: open_mixed_ratio_question(app))
                    except Exception:
                        pass
    else:
        items.append(("A pod with round and wrinkled peas, or with yellow and green ones", False))
        items.append(("A pea of each kind from it sown again", False))
        hint = ("Harvest ripe pods one by one (Inspect \u203a Harvest shows the peas of each "
                "pod). Plants from different kinds of seed give mixed pods sooner or later.")
    return Progress(done, items, hint)


# ---------------------------------------------------------------------------
# EASY — Just in Time (emasculating buds, not open flowers)
# ---------------------------------------------------------------------------

JUST_NEED = 3


def check_just_in_time(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == "mission_just_in_time":
            app._active_mission_params = par
    seen = par.setdefault("emasc", {})            # "plant:flower" -> "bud" / "open"
    imp = _imported(app)
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    for t in tiles:
        p = getattr(t, "plant", None)
        if p is None or getattr(p, "id", None) is None or str(p.id) in imp:
            continue
        for i, f in enumerate(getattr(p, "flowers", None) or []):
            e = f.get("emasc") if isinstance(f, dict) else None
            if isinstance(e, dict) and e.get("as") in ("bud", "open"):
                seen.setdefault(f"{p.id}:{i}", e["as"])
    # counted by plant: a bud emasculated on each of three plants (several
    # buds of one plant count once)
    bud_plants = {k.split(":")[0] for k, v in seen.items() if v == "bud"}
    n_bud = len(bud_plants)
    n_open = sum(1 for v in seen.values() if v == "open")
    # a single open flower emasculated ends the mission (Cyril says so)
    done = n_bud >= JUST_NEED and not n_open
    items = [(f"Plants with a bud emasculated: {min(n_bud, JUST_NEED)}/{JUST_NEED}", done),
             (("No flower emasculated too late" if not n_open else
               f"Emasculated too late, already open: {n_open}"), not n_open)]
    if done:
        hint = ""
    elif n_open:
        hint = ("An open flower has already dusted its own stigma: the anthers burst while it "
                "is still a closed bud. Take the next one earlier, as a bud.")
    else:
        hint = ("Wait for the first buds, select the plant and click »Emasculate«: "
                "a flower still marked as a bud."
                + (" Cyril has stopped you once: the next open flower ends the mission."
                   if par.get("warned") else " Not an open one!"))
    prog = Progress(done, items, hint)
    prog.failed = bool(n_open) and getattr(app, "_active_mission", None) == "mission_just_in_time"
    return prog


def before_emasculate(app, plant, k, state):
    """Just in Time: the first time an open flower is chosen, Abbot Cyril
    stops Gregor (nothing is done to the flower) and shows him a bud. Only
    the next open flower ends the mission. False: leave the flower alone.
    (Other open flowers of the same batch are left alone too.)"""
    if state != "open" or getattr(app, "_active_mission", None) != "mission_just_in_time":
        return True
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = app._active_mission_params = {}
    import time as _t
    now = _t.time()
    if not par.get("warned"):
        par["warned"] = True
        app._jit_warned_at = now
        try:
            app.root.after(50, lambda: _open_jit_warning(app, plant, k))
        except Exception:
            pass
        return False
    if now - float(getattr(app, "_jit_warned_at", 0) or 0) < 3.0:
        return False            # (the rest of the batch the warning stopped)
    return True


def _open_jit_warning(app, plant, k):
    old = getattr(app, "_jit_warn_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    app._jit_warn_win = win
    win.title("Abbot Cyril Napp")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="Gregor, that flower is already open!",
             font=("Segoe UI", 18, "bold"), bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text=(f"Flower {k + 1} of plant {getattr(plant, 'id', '?')} has opened: "
                          "its anthers burst while it was still a closed bud, and its own "
                          "pollen may well be on the stigma. A cross from it would be spoiled. "
                          "Take a bud instead."),
             font=("Segoe UI", 13), bg=bg, fg=INK, wraplength=520,
             justify="left").pack(anchor="w", pady=(8, 10))
    _bud_open_panel(outer, bg, size=56).pack()
    tk.Label(outer, text="This time I stopped you. The next open flower ends the mission.",
             font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d", wraplength=520,
             justify="left").pack(anchor="w", pady=(12, 0))
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(14, 0))

    def _close():
        try:
            win.destroy()
        except Exception:
            pass
    ok = tk.Label(bar, text="I'll take a bud", font=("Segoe UI", 14, "bold"), bg="#7A9A3C",
                  fg="white", padx=14, pady=5, cursor="hand2")
    ok.pack(side="right")
    _click(app, ok, _close)
    win.protocol("WM_DELETE_WINDOW", _close)
    win.bind("<Return>", lambda e: _close())
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    win.deiconify()
    return win


# ---------------------------------------------------------------------------
# EASY — Weevil Patrol (a garden in full bloom, and its weevils)
# ---------------------------------------------------------------------------

WEEVIL_NEED = 10
WEEVIL_KEY = "mission_weevils"


def weevil_patrol(app):
    """True while Weevil Patrol runs (the garden then gets many more weevils,
    see wildlife.py)."""
    return (getattr(app, "_active_mission", None) == WEEVIL_KEY
            and not getattr(app, "_tutorial_active", False))


def _wparams(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        app._active_mission_params = par
    par.setdefault("caught", 0)
    par.setdefault("crept", 0)
    return par


def note_weevil_caught(app):
    if weevil_patrol(app):
        if weevil_patrol_over(app):
            return                        # (the patrol is over: not counted)
        _wparams(app)["caught"] += 1
        _patrol_score(app)
        try:
            check_all(app)
        except Exception:
            pass


def note_weevil_in_flower(app):
    if weevil_patrol(app) and not weevil_patrol_over(app):
        par = _wparams(app)
        par["crept"] += 1
        by_day = par.setdefault("in_by_day", {})
        dk = _today_key(app)
        by_day[dk] = int(by_day.get(dk, 0) or 0) + 1
        _patrol_score(app)
        try:
            app.root.after(200, lambda: check_all(app))      # (too many: the patrol fails)
        except Exception:
            pass


def _patrol_score(app):
    try:
        app._refresh_jar_chip()
    except Exception:
        pass


def patrol_score_text(app):
    """Weevil Patrol's scoreboard: caught n/need, got in m (None when no
    patrol runs)."""
    if not weevil_patrol(app):
        return None
    par = _wparams(app)
    n, need = int(par.get("caught", 0) or 0), _weevil_need(par)
    return min(n, need), need, int(par.get("crept", 0) or 0), _weevil_fail_in(par)


WEEVIL_HARD_NEED = 15             # on Realistic (and more weevils, quicker: wildlife.py)


def _weevil_need(par):
    return int(par.get("need", WEEVIL_NEED) or WEEVIL_NEED)


# Weevil Patrol's bed: this share of the flowers open, the rest buds (it
# holds still until enough weevils are caught: see garden.py)
WEEVIL_OPEN_SHARE = 0.25


# At most this many weevils get into a bud or flower on one day (the rest
# that reach one turn away); the patrol fails once this many got in.
WEEVIL_IN_PER_DAY = 3
WEEVIL_FAIL_IN = 4
WEEVIL_HARD_FAIL_IN = 2


def setup_weevils(app):
    hard = _realistic(app)
    return {"caught": 0, "crept": 0,
            "need": WEEVIL_HARD_NEED if hard else WEEVIL_NEED,
            "fail_in": WEEVIL_HARD_FAIL_IN if hard else WEEVIL_FAIL_IN}


def _weevil_fail_in(par):
    try:
        return int(par.get("fail_in") or WEEVIL_FAIL_IN)
    except Exception:
        return WEEVIL_FAIL_IN


def _today_key(app):
    try:
        return str(int(getattr(app.garden, "day", 0) or 0))
    except Exception:
        return "0"


def weevil_may_creep_in(app):
    """False while Weevil Patrol is on and today's weevils that got in are
    used up (WEEVIL_IN_PER_DAY): a weevil that reaches a flower then turns
    away. True otherwise (also outside the patrol)."""
    if not weevil_lesson_due(app):
        return True
    by_day = _wparams(app).get("in_by_day") or {}
    return int(by_day.get(_today_key(app), 0) or 0) < WEEVIL_IN_PER_DAY


def weevil_failed_text(app):
    par = getattr(app, "_active_mission_params", None) or {}
    crept = int(par.get("crept", 0) or 0)
    return (f"{crept} weevils got into the buds and flowers, Gregor: too many. Each of them "
            "may have carried pollen from one flower to another, and a cross from such a "
            "bed could no longer be trusted. Try again, and be quicker!")


# In Weevil Patrol every weevil that gets into a flower really spoils it
# (elsewhere in missions weevils do no harm). Each such plant gets a quill
# note; once enough weevils are caught, no more come, and Abbot Cyril sends
# Gregor to pick the spoiled flowers off (or their pods).

def weevil_patrol_over(app):
    """Weevil Patrol, and enough weevils caught."""
    if not weevil_patrol(app):
        return False
    par = _wparams(app)
    return int(par.get("caught", 0) or 0) >= _weevil_need(par)


def weevil_lesson_due(app):
    """True while Weevil Patrol is still on: a weevil that gets in spoils a
    flower."""
    return weevil_patrol(app) and not weevil_patrol_over(app)


def _spoiled_list(par):
    """[[plant id, flower index], ...] — every flower spoiled in the patrol
    (an older garden's single »spoiled« included)."""
    lst = par.get("spoiled_list")
    if not isinstance(lst, list):
        lst = []
        old = par.get("spoiled")
        if old:
            lst.append([str(old[0]), int(old[1])])
        par["spoiled_list"] = lst
    return lst


def weevil_spoiled(app, plant, k):
    """A weevil laid its eggs in flower k of plant (Weevil Patrol): the plant
    gets a quill note saying so, and a short message."""
    if not weevil_patrol(app):
        return
    par = _wparams(app)
    lst = _spoiled_list(par)
    pid = str(getattr(plant, "id", ""))
    if [pid, int(k)] in lst:
        return
    lst.append([pid, int(k)])
    par["spoiled"] = lst[0]                       # (older code reads the first)
    try:
        day = getattr(app.garden, "day", None)
        app._add_auto_note(pid, (f"Weevil Patrol: a weevil got into flower {k + 1} and laid its "
                                 f"eggs there" + (f" (day {day})" if day is not None else "")
                                 + ". Remove that flower (or its pod) in the Inspect window: "
                                 "it is marked with a little beetle."))
    except Exception:
        pass
    try:
        app._toast(f"A weevil got into plant {pid}: marked with a quill.", level="warn")
    except Exception:
        pass


def drop_weevil_notes(app, plant):
    """A spoiled flower (or its pod) was picked off: its Weevil Patrol line
    leaves the plant's note (the quill goes once nothing is left)."""
    import re
    try:
        fl = plant.ensure_flowers()
    except Exception:
        return
    pid = str(getattr(plant, "id", ""))
    for k, f in enumerate(fl):
        if f.get("removed") or f.get("harvested"):
            try:
                app._remove_auto_note(pid, re.compile(
                    r"^Weevil Patrol: a weevil got into flower " + str(k + 1) + r" and .*$",
                    re.M))
            except Exception:
                pass
    try:
        check_all(app)
    except Exception:
        pass


def _spoiled_flowers(app, par):
    """[(plant id, plant or None, k, picked off?), ...] for every spoiled flower."""
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    by_id = {}
    for t in tiles:
        p = getattr(t, "plant", None)
        if p is not None:
            by_id[str(getattr(p, "id", ""))] = p
    out = []
    for pid, k in _spoiled_list(par):
        p = by_id.get(str(pid))
        if p is None or not getattr(p, "alive", True):
            out.append((str(pid), p, int(k), True))       # (the plant is gone)
            continue
        try:
            f = p.ensure_flowers()[int(k)]
            gone = bool(f.get("removed"))
        except Exception:
            gone = True
        out.append((str(pid), p, int(k), gone))
    return out


def _spoiled_flower(app, par):
    """(plant, k, picked off?) for the first spoiled flower still there (or
    the first of all): for older callers."""
    lst = _spoiled_flowers(app, par)
    if not lst:
        return None
    left = [x for x in lst if not x[3]]
    pid, p, k, gone = (left or lst)[0]
    return (p, k, gone)


def _open_weevil_lesson(app):
    """Enough weevils caught: Abbot Cyril lists the plants weevils got into
    (each marked with a quill) for the spoiled flowers to be picked off."""
    old = getattr(app, "_weevil_lesson_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    par = _wparams(app)
    left = [x for x in _spoiled_flowers(app, par) if not x[3] and x[1] is not None]
    if not left:
        return None
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    app._weevil_lesson_win = win
    win.title("Abbot Cyril Napp")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    n = _weevil_need(par)
    tk.Label(outer, text=f"{n} weevils caught, Gregor! But some got in.",
             font=("Segoe UI", 18, "bold"), bg=bg, fg=INK).pack(anchor="w")
    plants_ = sorted({x[0] for x in left}, key=lambda v: int(v) if str(v).isdigit() else 0)
    tk.Label(outer, text=(f"A weevil laid its eggs in a flower of "
                          + (f"plant {plants_[0]}" if len(plants_) == 1 else
                             "plants " + ", ".join(plants_[:-1]) + " and " + plants_[-1])
                          + ". Each is marked with a quill: its note says which flower."),
             font=("Segoe UI", 13), bg=bg, fg=INK, wraplength=520,
             justify="left").pack(anchor="w", pady=(8, 6))
    tk.Label(outer, text=("Pick those flowers off now, Gregor, before their eggs hatch! The grub "
                          "eats the peas in the pod, and the weevil may have brought pollen "
                          "from another flower: a pea from such a flower could spoil a cross."),
             font=("Segoe UI", 13), bg=bg, fg=INK, wraplength=520,
             justify="left").pack(anchor="w", pady=(2, 6))
    tk.Label(outer, text=("Open the plant's Inspect window and remove the flower (or its pod) "
                          "marked with a little beetle. The mission is done when every one is "
                          "gone, and the quill goes with it."),
             font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d", wraplength=520,
             justify="left").pack(anchor="w", pady=(4, 0))
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(14, 0))

    def _close():
        try:
            win.destroy()
        except Exception:
            pass

    def _show():
        _close()
        try:
            app._select_plant_by_number(left[0][0])
            app._on_inspect_unified()
        except Exception:
            try:
                app._toast(f"Select plant {left[0][0]} and press I.", level="info")
            except Exception:
                pass
    show = tk.Label(bar, text=f"Show me plant {left[0][0]}", font=("Segoe UI", 14, "bold"),
                    bg="#7A9A3C", fg="white", padx=14, pady=5, cursor="hand2")
    show.pack(side="right")
    _click(app, show, _show)
    later = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right", padx=(0, 8))
    _click(app, later, _close)
    win.protocol("WM_DELETE_WINDOW", _close)
    win.bind("<Return>", lambda e: _show())
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    win.deiconify()
    return win


def check_weevils(app):
    par = _wparams(app) if weevil_patrol(app) else (
        getattr(app, "_active_mission_params", None) or {})
    n = int(par.get("caught", 0) or 0)
    crept = int(par.get("crept", 0) or 0)
    need = _weevil_need(par)
    items = [(f"Pea weevils caught: {min(n, need)}/{need}", n >= need)]
    sp = _spoiled_flowers(app, par) if isinstance(par, dict) else []
    left = [x for x in sp if not x[3]]
    clean = not left
    if sp:
        plants_ = ", ".join(sorted({x[0] for x in left},
                                   key=lambda v: int(v) if str(v).isdigit() else 0))
        items.append((f"Spoiled flowers removed: {len(sp) - len(left)}/{len(sp)}"
                       + (f" (still: plant{'s' if len({x[0] for x in left}) > 1 else ''} "
                          f"{plants_})" if left else ""), clean))
    fail_in = _weevil_fail_in(par)
    items.insert(1, (f"Weevils that got in: {crept} (the patrol fails at {fail_in})",
                     crept < fail_in))
    if crept >= fail_in and weevil_patrol(app):
        prog = Progress(False, items, "")
        prog.failed = True
        return prog
    done = n >= need and clean
    if done:
        hint = ""
    elif n >= need:
        hint = (f"No more weevils come. Now the spoiled flowers: plant {left[0][0]} first "
                "(marked with a quill) — select it (Ctrl+F), press I and remove the flower "
                "(or pod) with the little beetle.")
        # Abbot Cyril comes once, when the last weevil was caught
        if weevil_patrol(app) and not par.get("lesson_shown"):
            par["lesson_shown"] = True
            try:
                app.root.after(500, lambda: _open_weevil_lesson(app))
            except Exception:
                pass
    else:
        hint = ("Click a weevil to catch it, before it creeps into a flower."
                + (f" {crept} {'has' if crept == 1 else 'have'} slipped in so far: each such "
                   "plant is marked with a quill." if crept else ""))
    return Progress(done, items, hint)


def _helix_pattern(rows, cols):
    """A DNA double helix across the bed: {(row, col): "purple"/"white"} —
    one strand purple, the other white, twisting round each other (where
    they cross, the one in front shows)."""
    import math
    out = {}
    mid = (rows - 1) / 2.0
    amp = (rows - 1) / 2.0
    per = 12.0                                    # a full turn every 12 columns
    for c in range(cols):
        a_rows, b_rows = set(), set()
        for k in range(11):                       # the strand's run across this column
            s = math.sin(2 * math.pi * (c - 0.5 + k / 10.0) / per)
            a_rows.add(int(round(mid + amp * s)))
            b_rows.add(int(round(mid - amp * s)))
        front = "purple" if int(math.floor(c / (per / 2) + 0.5)) % 2 == 0 else "white"
        for r in b_rows:
            if 0 <= r < rows:
                out[(r, c)] = "white"
        for r in a_rows:
            if 0 <= r < rows:
                out[(r, c)] = "purple"
        for r in a_rows & b_rows:
            if 0 <= r < rows:
                out[(r, c)] = front
    return out


def build_weevil_garden(app):
    """Weevil Patrol: early June, a sunny morning, and the bed in full bloom:
    purple and white plants laid out as a DNA double helix."""
    import random, sys
    mod = sys.modules.get(type(app).__module__)
    rows = getattr(mod, "ROWS", 7)
    cols = getattr(mod, "TILES_PER_ROW", 10)
    try:
        if getattr(app, "active_plot_index", 0) != 0:
            app._switch_to_plot(0)
    except Exception:
        pass
    # the calendar: 2 June 1856, 8:00, sunny
    try:
        g = app.garden
        g.day = 63
        g.month, g.day_of_month, g.year = 6, 2, 1856
        g.clock_hour = 8
        g.weather = "☀️"
        g.temp = 19.0
        try:
            g.target_temps = g._generate_day_temperatures()
        except Exception:
            pass
        app._bg_current_season = app._bg_last_season = "summer"
        app._last_temp_check_hour = 8
    except Exception:
        pass
    from plant import Plant
    try:
        from plant import get_lifecycle_settings
    except Exception:
        get_lifecycle_settings = None
    for (r, c), col in sorted(_helix_pattern(rows, cols).items()):
        idx = r * cols + c
        try:
            t = app.tiles[idx]
        except Exception:
            continue
        if getattr(t, "special_object", None) or getattr(t, "plant", None) is not None:
            continue
        a = ("A", "A") if col == "purple" else ("a", "a")
        geno = {"R": ("R", "R"), "I": ("I", "I"), "A": a, "Le": ("Le", "Le"),
                "Gp": ("Gp", "Gp"), "P": ("P", "P"), "Fa": ("Fa", "Fa"),
                "V": ("V", "V"), "Mfa": ("Mfa", "Mfa")}
        try:
            traits = dict(mod.phenotype_from_genotype(geno))
            p = Plant(id=app._next_id(), env=app.garden, stage=1, generation="F0",
                      traits=dict(traits))
            p.genotype = {k: tuple(v) for k, v in geno.items()}
            p.health, p.water = 100, 75
            p.germination_delay = 0
            p.stage = 5
            if get_lifecycle_settings is not None:
                try:
                    th = p.stage_thresholds()
                except Exception:
                    th = get_lifecycle_settings(p.difficulty)["base_thresholds"]
                # just into flowering: about one flower in four open, the
                # rest still buds (the buds are what crosses are made from)
                try:
                    n = (sum(1 for f in p.ensure_flowers() if f.get("born") is None)
                         or int(getattr(p, "pods_total", 0) or 0))
                except Exception:
                    n = 0
                n = max(1, n)
                o = max(1, int(round(WEEVIL_OPEN_SHARE * n)))
                f5 = max(0.0, (o / float(n) - 0.2) / 0.8)
                p.days_since_planting = th[5] + f5 * (th[6] - th[5]) + 0.001
            try:
                p.reveal_all_available()
            except Exception:
                pass
            t.plant = p
            try:
                app._force_tile_soil(idx)
            except Exception:
                pass
            try:
                app.archive_snapshot(p)
            except Exception:
                pass
        except Exception:
            import logging
            logging.exception("Weevil Patrol: plant failed")
    try:
        app.render_all()
    except Exception:
        pass
    # The pace: 1 sec = 1 hour. (At real time the wildlife is checked only
    # every few minutes, and hardly a weevil came.)
    try:
        app._set_day_length(1.0)
        app.day_length_s = 1.0
    except Exception:
        pass
    try:
        app._toast("A sunny morning, the garden in full bloom, and the weevils are coming! "
                   "(1 sec = 1 hour)", level="info")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# EASY (bonus) — Crow Patrol (sown peas in a pattern, and ever more crows)
# ---------------------------------------------------------------------------
# A fresh spring garden with the same number of sown peas every time, laid
# out in a pattern of its own (rings, stars, waves, a spiral, a heart ...,
# never the same twice in a row). Then the crows come in waves: one, then
# two, three ... up to ten at once, each after a pea of its own. A click
# scares a crow off. The score is the number of peas left after the tenth
# wave: always out of the same number, so every attempt is comparable.

CROW_KEY = "mission_crows"
CROW_WAVES = 10
CROW_PASS_SHARE = 0.5            # peas to save (of all sown) to pass
CROW_WAVE_PAUSE_MS = 2600        # between two waves
CROW_STAY_S = (1.0, 2.6)         # how long a crow looks round before it digs
# On Realistic: two thirds of the peas to save, bolder crows, shorter breaks
CROW_HARD_PASS_SHARE = 2 / 3
CROW_HARD_WAVE_PAUSE_MS = 1800
CROW_HARD_STAY_S = (0.7, 1.8)


def _realistic(app):
    return getattr(app, "_season_mode", "off") == "enforce"


def crow_patrol(app):
    """True while Crow Patrol runs."""
    return (getattr(app, "_active_mission", None) == CROW_KEY
            and not getattr(app, "_tutorial_active", False))


def _cparams(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        app._active_mission_params = par
    return par


def _crow_peas_for(rows, cols):
    """How many peas are sown (the same for every attempt in a garden of
    this size)."""
    return max(12, min(40, int(round(rows * cols * 0.32))))


def _crow_need(par):
    share = float(par.get("share", CROW_PASS_SHARE) or CROW_PASS_SHARE)
    return int(-(-int(par.get("total", 0) or 0) * share // 1))


def setup_crows(app):
    hard = _realistic(app)
    return {"wave": 0, "total": 0, "left": 0, "taken": 0, "scared": 0,
            "finished": False, "pattern": "", "hard": hard,
            "share": CROW_HARD_PASS_SHARE if hard else CROW_PASS_SHARE}


# -- the patterns -----------------------------------------------------------

def _pat_rings(rows, cols, rng):
    R = max(1.6, (rows - 1) / 2.0 - rng.uniform(0.0, 0.7))
    step = 2 * R + rng.uniform(1.0, 2.2)
    n = max(1, int((cols + 1) // step))
    x0 = (cols - 1) / 2.0 - (n - 1) * step / 2.0
    cy = (rows - 1) / 2.0
    out = set()
    for i in range(n):
        cx = x0 + i * step
        for r in range(rows):
            for c in range(cols):
                if abs(math.hypot(c - cx, r - cy) - R) <= 0.55:
                    out.add((r, c))
        if rng.random() < 0.5:
            out.add((int(round(cy)), int(round(cx))))        # (a pea in the middle)
    return out


def _pat_stars(rows, cols, rng):
    """Starbursts: rays in eight directions."""
    L = max(2, (rows - 1) // 2)
    step = 2 * L + rng.choice((2, 3))
    n = max(1, (cols + 1) // step)
    x0 = (cols - 1) / 2.0 - (n - 1) * step / 2.0
    cy = (rows - 1) // 2
    out = set()
    for i in range(n):
        cx = int(round(x0 + i * step))
        out.add((cy, cx))
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            for k in range(1, L + 1):
                out.add((cy + dr * k, cx + dc * k))
    return out


def _pat_diamonds(rows, cols, rng):
    R = max(2, (rows - 1) // 2)
    step = 2 * R + rng.choice((0, 1, 2))
    n = max(1, (cols + 1) // max(1, step))
    x0 = (cols - 1) / 2.0 - (n - 1) * step / 2.0
    cy = (rows - 1) // 2
    out = set()
    for i in range(n):
        cx = int(round(x0 + i * step))
        for r in range(rows):
            for c in range(cols):
                d = abs(r - cy) + abs(c - cx)
                if d == R or d == R - 2 or d == 0:
                    out.add((r, c))
    return out


def _pat_waves(rows, cols, rng):
    A = (rows - 1) / 2.0 - rng.uniform(0.3, 1.0)
    P = rng.uniform(6.0, 10.0)
    phi = rng.uniform(0, 2 * math.pi)
    cy = (rows - 1) / 2.0
    out = set()
    for shift in (0.0, math.pi):
        prev = None
        for c in range(cols):
            r = int(round(cy + A * math.sin(2 * math.pi * c / P + phi + shift)))
            out.add((r, c))
            if prev is not None:                # (no gaps where it climbs)
                for rr in range(min(prev, r) + 1, max(prev, r)):
                    out.add((rr, c))
            prev = r
    return out


def _pat_spiral(rows, cols, rng):
    cy, cx = (rows - 1) / 2.0, (cols - 1) / 2.0
    sx = cols / float(max(1, rows))             # (stretched to the garden's width)
    turns = rng.uniform(2.2, 2.8)
    rmax = (rows - 1) / 2.0
    out = set()
    sgn = rng.choice((-1, 1))
    for i in range(1200):
        t = turns * 2 * math.pi * i / 1200.0
        rad = rmax * i / 1200.0
        out.add((int(round(cy + rad * math.sin(t))), int(round(cx + sgn * sx * 0.9 * rad * math.cos(t)))))
    return out


def _pat_hearts(rows, cols, rng):
    """Hearts: (x² + y² − 1)³ − x²y³ ≤ 0."""
    h = rows / 2.0
    w = h * 1.15
    step = 2 * w + rng.uniform(0.5, 1.5)
    n = max(1, int((cols + 1) // step))
    x0 = (cols - 1) / 2.0 - (n - 1) * step / 2.0
    cy = (rows - 1) / 2.0

    def inside(c, r, cx):
        x = (c - cx) / (w * 0.85)
        y = (cy - r) / (h * 0.85) + 0.15
        return (x * x + y * y - 1) ** 3 - x * x * y ** 3 <= 0

    out = set()
    for i in range(n):
        cx = x0 + i * step
        for r in range(rows):
            for c in range(cols):
                if inside(c, r, cx):
                    out.add((r, c))
    return out


def _pat_smileys(rows, cols, rng):
    R = (rows - 1) / 2.0
    step = 2 * R + rng.uniform(2.0, 3.5)
    n = max(1, int((cols + 1) // step))
    x0 = (cols - 1) / 2.0 - (n - 1) * step / 2.0
    cy = (rows - 1) / 2.0
    out = set()
    for i in range(n):
        cx = x0 + i * step
        for r in range(rows):
            for c in range(cols):
                d = math.hypot(c - cx, r - cy)
                if abs(d - R) <= 0.5:
                    out.add((r, c))
        e = max(1, int(round(R * 0.45)))
        out.add((int(round(cy - e)), int(round(cx - e))))     # eyes
        out.add((int(round(cy - e)), int(round(cx + e))))
        for dc in range(-e, e + 1):                             # the smile
            out.add((int(round(cy + e - (abs(dc) == e))), int(round(cx + dc))))
    return out


def _pat_zigzag(rows, cols, rng):
    out = set()
    amp = rows - 1
    for line, off in ((0, 0), (1, rng.choice((2, 3)))):
        for c in range(cols):
            k = (c + off) % (2 * amp)
            r = k if k <= amp else 2 * amp - k
            if line:
                r = amp - r
            out.add((r, c))
    return out


def _pat_frames(rows, cols, rng):
    out = set()
    for inset in (0, 2):
        r0, r1, c0, c1 = inset, rows - 1 - inset, inset, cols - 1 - inset
        if r0 > r1 or c0 > c1:
            continue
        for c in range(c0, c1 + 1):
            out.add((r0, c))
            out.add((r1, c))
        for r in range(r0, r1 + 1):
            out.add((r, c0))
            out.add((r, c1))
    return out


def _pat_flowers(rows, cols, rng):
    """Little flowers: a pea in the middle and four (or eight) round it."""
    out = set()
    diag = rng.random() < 0.5
    for r0 in range(1, rows - 1, 3):
        for c0 in range(1 + (r0 // 3) % 2 * 2, cols - 1, 4):
            out.add((r0, c0))
            for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                out.add((r0 + dr, c0 + dc))
            if diag and rng.random() < 0.3:
                out.add((r0 + 1, c0 + 1))
    return out


def _pat_arrows(rows, cols, rng):
    """Chevrons »»» (or «««)."""
    out = set()
    cy = (rows - 1) // 2
    right = rng.random() < 0.5
    gap = rng.choice((3, 4))
    for c0 in range(-cy, cols, gap):
        for r in range(rows):
            d = abs(r - cy)
            out.add((r, c0 + (cy - d if right else d)))
    return out


def _pat_checker(rows, cols, rng):
    out = set()
    par = rng.choice((0, 1))
    band = rng.choice((1, 2))
    for r in range(band, rows - band):
        for c in range(cols):
            if (r + c) % 2 == par:
                out.add((r, c))
    return out


CROW_PATTERNS = {
    "rings": ("rings", _pat_rings),
    "stars": ("starbursts", _pat_stars),
    "diamonds": ("diamonds", _pat_diamonds),
    "waves": ("two waves", _pat_waves),
    "spiral": ("a spiral", _pat_spiral),
    "hearts": ("hearts", _pat_hearts),
    "smileys": ("smiling faces", _pat_smileys),
    "zigzag": ("a zigzag", _pat_zigzag),
    "frames": ("two frames", _pat_frames),
    "flowers": ("little flowers", _pat_flowers),
    "arrows": ("arrows", _pat_arrows),
    "checker": ("a chessboard", _pat_checker),
}


def _fit_count(cells, n, rows, cols, blocked, rng):
    """Exactly n cells. Too many: the pea with the most neighbours goes,
    one at a time (dense spots thin out, lines become dotted lines, the
    shape stays). Too few: a pea is added next to the pattern where it is
    least crowded."""
    have = {c for c in cells if 0 <= c[0] < rows and 0 <= c[1] < cols and c not in blocked}

    def crowd(cell):
        r, c = cell
        return sum((r + dr, c + dc) in have for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                   if dr or dc)

    while len(have) > n:
        cand = list(have)
        rng.shuffle(cand)
        have.remove(max(cand, key=crowd))
    while len(have) < n:
        ring = list({(r + dr, c + dc) for r, c in have
                     for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0))
                     if 0 <= r + dr < rows and 0 <= c + dc < cols
                     and (r + dr, c + dc) not in have and (r + dr, c + dc) not in blocked})
        if not ring:
            ring = [(r, c) for r in range(rows) for c in range(cols)
                    if (r, c) not in have and (r, c) not in blocked]
            if not ring:
                break
        rng.shuffle(ring)
        have.add(min(ring, key=crowd))
    return sorted(have)


def crow_pattern(rows, cols, n, blocked=(), last=None, rng=None):
    """(key, name, cells): a pattern for this garden, not `last`, with
    exactly n cells (fewer only if the garden has no room)."""
    import random as _r
    rng = rng or _r.Random()
    keys = [k for k in CROW_PATTERNS if k != last
            and not (k == "spiral" and rows < 9)] or list(CROW_PATTERNS)
    rng.shuffle(keys)
    blocked = set(blocked)
    for key in keys:
        name, fn = CROW_PATTERNS[key]
        cells = None
        for _try in range(8):               # (its sizes and spacings are random)
            try:
                cc = {c for c in fn(rows, cols, rng) if 0 <= c[0] < rows and 0 <= c[1] < cols}
            except Exception:
                break
            # too thin or far too full for this garden: try again
            if 0.85 * n <= len(cc - blocked) <= 2.0 * n:
                cells = cc
                break
        if cells is None:
            continue
        if rng.random() < 0.5:                                  # mirrored
            cells = {(r, cols - 1 - c) for r, c in cells}
        if rng.random() < 0.5:
            cells = {(rows - 1 - r, c) for r, c in cells}
        return key, name, _fit_count(cells, n, rows, cols, blocked, rng)
    # (a tiny garden: anywhere)
    free = [(r, c) for r in range(rows) for c in range(cols) if (r, c) not in blocked]
    rng.shuffle(free)
    return "scatter", "a scatter", free[:n]


def _crow_best_path(app):
    import os
    p = _records_path(app)
    return os.path.join(os.path.dirname(p), "crow_patrol.json") if p else None


def crow_best(app):
    """{"best": peas saved, "total": of, "tries": n} (best result so far)."""
    import json
    p = _crow_best_path(app)
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _crow_save_best(app, saved, total, pattern):
    import json, os
    p = _crow_best_path(app)
    if not p:
        return False
    d = crow_best(app)
    new = int(saved) > int(d.get("best", -1) if d.get("total") == total else -1)
    d["tries"] = int(d.get("tries", 0) or 0) + 1
    d["last_pattern"] = pattern
    if new:
        d.update({"best": int(saved), "total": int(total)})
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
    except Exception:
        pass
    return new


def build_crow_garden(app):
    """Crow Patrol: a sunny April morning, and the peas sown in a pattern."""
    import random, sys
    mod = sys.modules.get(type(app).__module__)
    rows = getattr(mod, "ROWS", 7)
    cols = getattr(mod, "TILES_PER_ROW", 10)
    try:
        if getattr(app, "active_plot_index", 0) != 0:
            app._switch_to_plot(0)
    except Exception:
        pass
    try:
        g = app.garden
        g.day = 15
        g.month, g.day_of_month, g.year = 4, 15, 1856
        g.clock_hour = 9
        g.weather = "☀️"
        g.temp = 13.0
        try:
            g.target_temps = g._generate_day_temperatures()
        except Exception:
            pass
        app._bg_current_season = app._bg_last_season = "spring"
        app._last_temp_check_hour = 9
    except Exception:
        pass
    blocked = set()
    for i, t in enumerate(app.tiles):
        if getattr(t, "special_object", None) or getattr(t, "plant", None) is not None:
            blocked.add((i // cols, i % cols))
    n = _crow_peas_for(rows, cols)
    key, name, cells = crow_pattern(rows, cols, n, blocked,
                                    last=crow_best(app).get("last_pattern"))
    from plant import Plant
    sown = 0
    for r, c in cells:
        idx = r * cols + c
        try:
            t = app.tiles[idx]
            traits = dict(app._starter_traits_for_next_seed())
            geno = mod.infer_genotype_from_traits(traits, random)
            p = Plant(id=app._next_id(), env=app.garden, stage=1, generation="F0",
                      traits=traits)
            p.genotype = dict(geno)
            p.germination_delay = 30         # (they stay peas while the crows come)
            p.health, p.water = 100, 75
            t.plant = p
            app._force_tile_soil(idx)
            sown += 1
        except Exception:
            import logging
            logging.exception("Crow Patrol: sowing failed")
    par = _cparams(app)
    par.update({"total": sown, "left": sown, "pattern": key, "pattern_name": name,
                "wave": 0, "taken": 0, "scared": 0, "finished": False})
    try:
        app.render_all()
    except Exception:
        pass
    # real time: the peas stay peas (and no hurrying the clock, see time_blocked)
    try:
        app._set_day_length(mod.SPEED_REAL_TIME_SECS)
    except Exception:
        pass
    try:
        app._toast(f"{sown} peas sown as {name}. Here come the crows: click them away!",
                   level="info")
    except Exception:
        pass
    _crow_schedule(app, 3500, lambda: _crow_wave(app, 1))


def _crow_schedule(app, ms, fn):
    old = getattr(app, "_crow_job", None)
    if old is not None:
        try:
            app.root.after_cancel(old)
        except Exception:
            pass

    def run():
        app._crow_job = None
        fn()
    try:
        app._crow_job = app.root.after(ms, run)
    except Exception:
        app._crow_job = None


def _crow_peas(app):
    """The plots of Crow Patrol's garden that still hold a sown pea."""
    out = []
    for t in app.tiles:
        p = getattr(t, "plant", None)
        if (p is not None and getattr(p, "alive", True)
                and int(getattr(p, "stage", 0) or 0) == 1):
            out.append(t)
    return out


_NUM_WORDS = {1: "one crow", 2: "two crows", 3: "three crows", 4: "four crows",
              5: "five crows", 6: "six crows", 7: "seven crows", 8: "eight crows",
              9: "nine crows", 10: "ten crows"}


def _crow_wave(app, n):
    """Wave n: n crows, one after the other, each after a pea of its own."""
    if not crow_patrol(app):
        return
    try:
        if n == 1 and getattr(app, "birds", None) is not None:
            app.birds.remove_all()              # (none left over from before)
    except Exception:
        pass
    par = _cparams(app)
    if par.get("finished"):
        return
    if not getattr(app, "running", True):
        _crow_schedule(app, 700, lambda: _crow_wave(app, n))    # (paused: waits)
        return
    birds = getattr(app, "birds", None)
    if birds is None:
        return
    import random
    par["wave"] = n
    peas = _crow_peas(app)
    random.shuffle(peas)
    targets = peas[:n]
    state = {"open": len(targets)}
    app._crow_wave_state = state
    try:
        app._toast(f"Wave {n} of {CROW_WAVES}: {_NUM_WORDS.get(n, f'{n} crows')}! "
                   f"Peas left: {par.get('left', 0)} of {par.get('total', 0)}.",
                   level="warn" if n >= 6 else "info")
    except Exception:
        pass
    if not targets:
        _crow_wave_done(app, n)
        return

    def one_done():
        state["open"] -= 1
        if _cparams(app) is not par:
            return                                  # (an earlier attempt's crow)
        if state["open"] <= 0 and getattr(app, "_crow_wave_state", None) is state:
            _crow_wave_done(app, n)

    def send(tile):
        if not crow_patrol(app) or par.get("finished") or _cparams(app) is not par:
            return                                  # (finished, or a new attempt)
        p = tile.plant
        if p is None:
            one_done()
            return
        col = str((getattr(p, "traits", None) or {}).get("seed_color", "yellow")).lower()
        done = {"x": False}

        def took(t=tile, pl=p):
            if done["x"] or _cparams(app) is not par:
                return
            done["x"] = True
            _crow_take_pea(app, t, pl)
            one_done()

        def safe(reason):
            if done["x"]:
                return
            done["x"] = True
            if reason == "scared":
                par["scared"] = int(par.get("scared", 0) or 0) + 1
            one_done()
        birds.swarm_visit({"tile": tile, "pea": col if col in ("yellow", "green") else "yellow",
                           "on_take": took, "on_safe": safe},
                          stay=(CROW_HARD_STAY_S if par.get("hard") else CROW_STAY_S))

    delay = 0
    for t in targets:
        try:
            app.root.after(delay, lambda _t=t: send(_t))
        except Exception:
            pass
        delay += random.randint(350, 900)


def _crow_take_pea(app, tile, p):
    par = _cparams(app)
    if getattr(tile, "plant", None) is not p:
        return
    p.alive = False
    p.taken_by_crow = True
    tile.plant = None
    try:
        if p in app.garden.plants:
            app.garden.plants.remove(p)
    except Exception:
        pass
    try:
        tile._render_state = None
        tile.render()
    except Exception:
        pass
    par["taken"] = int(par.get("taken", 0) or 0) + 1
    par["left"] = len(_crow_peas(app))


def _crow_release_peas(app):
    """After Crow Patrol (done, failed or abandoned): the peas left in the
    ground come up like any sown pea, in a few days (during the waves
    they were held back, see build_crow_garden)."""
    import random
    for t in _crow_peas(app):
        p = t.plant
        try:
            if int(getattr(p, "germination_delay", 0) or 0) > 3:
                p.germination_delay = random.randint(1, 3)
                p.days_since_planting = 0
        except Exception:
            pass


def _crow_wave_done(app, n):
    par = _cparams(app)
    par["left"] = len(_crow_peas(app))
    if n >= CROW_WAVES:
        par["finished"] = True
        if par["left"] >= int(par.get("total", 0) or 0) > 0:
            # every pea saved: an achievement of its own
            try:
                par["all_saved_new"] = bool(app._award_achievement("crows_all"))
            except Exception:
                par["all_saved_new"] = False
        _crow_release_peas(app)
        _crow_save_best(app, par["left"], par.get("total", 0), par.get("pattern", ""))
        try:
            check_all(app)
        except Exception:
            pass
        return
    _crow_schedule(app, (CROW_HARD_WAVE_PAUSE_MS if par.get("hard") else CROW_WAVE_PAUSE_MS),
                   lambda: _crow_wave(app, n + 1))


def _crow_resume(app):
    """(A garden saved and loaded during the waves: they go on.)"""
    par = _cparams(app)
    if par.get("finished") or getattr(app, "_crow_job", None) is not None:
        return
    st = getattr(app, "_crow_wave_state", None)
    if st is not None and st.get("open", 0) > 0 and getattr(app, "birds", None) \
            and app.birds.birds:
        return                                          # a wave is under way
    if not par.get("total"):
        return
    _crow_schedule(app, 2000, lambda: _crow_wave(app, max(1, int(par.get("wave", 0) or 0))))


# Said when the player tries to hurry the clock during Crow Patrol
CROW_NO_HURRY = (
    "No time for that, Gregor: the crows won't wait while you fiddle with the clock. Shoo!",
    "Hurrying the clock won't scare a single crow, Gregor. Waving your arms might!",
    "The crows are not fooled by a faster clock, Gregor. Keep them off your peas!",
    "Eyes on the peas, Gregor, not on the clock! A crow is already eyeing one.",
)


def crow_time_blocked(app):
    """While the crows come: no faster clock (the peas would sprout)."""
    return crow_patrol(app) and not _cparams(app).get("finished")


def check_crows(app):
    par = _cparams(app) if crow_patrol(app) else (
        getattr(app, "_active_mission_params", None) or {})
    total = int(par.get("total", 0) or 0)
    left = int(par.get("left", 0) or 0)
    wave = int(par.get("wave", 0) or 0)
    need = _crow_need(par)
    fin = bool(par.get("finished"))
    items = [(f"Crow waves: {min(wave if fin else max(0, wave - 1), CROW_WAVES)}/{CROW_WAVES}", fin),
             (f"Peas saved: {left} of {total} (at least {need})", fin and left >= need)]
    best = crow_best(app)
    if fin:
        prog = Progress(left >= need, items, "")
        prog.failed = left < need
        return prog
    if crow_patrol(app):
        try:
            _crow_resume(app)
        except Exception:
            pass
    hint = (f"Wave {wave} of {CROW_WAVES}: click a crow to scare it off before it digs up a pea."
            if wave else "The crows are coming: click a crow to scare it off.")
    if best.get("total") == total and best.get("best") is not None:
        hint += f" Your best: {best['best']} of {total} peas saved."
    return Progress(False, items, hint)


def crow_congrats(app):
    par = _cparams(app)
    left, total = int(par.get("left", 0) or 0), int(par.get("total", 0) or 0)
    best = crow_best(app)
    rec = (" A new best!" if best.get("best") == left and best.get("total") == total else
           f" Your best so far: {best.get('best')} of {total}." if best.get("total") == total else "")
    if total and left >= total:
        return ("Ten waves of crows, and not a single pea lost! Not one crow got past you, "
                "Gregor: the boys who scare the birds from the fields could learn from you. "
                "And now your peas may grow."
                + ("\n\n\u2605  Achievement unlocked: Not a Pea Lost"
                   if par.get("all_saved_new") else ""))
    return (f"Ten waves of crows, and {left} of {total} peas still in the ground!{rec} "
            "In Mendel's day boys were paid to scare the birds from the fields: "
            "you would have earned your penny, Gregor. And the peas you saved may grow now.")


def crow_failed(app):
    par = _cparams(app)
    left, total = int(par.get("left", 0) or 0), int(par.get("total", 0) or 0)
    return (f"The crows had a feast, Gregor: only {left} of {total} peas are left, and at "
            f"least {_crow_need(par)} had to be saved. Try again: the peas will lie in a "
            "new pattern, but there are just as many. (The ones left may grow in the "
            "meantime.)")


# ---------------------------------------------------------------------------
# EASY — Contrasting characters (one cross of the two forms of a trait)
# ---------------------------------------------------------------------------

def chosen_trait(app, key):
    """The trait chosen for a mission with a choice (None: not chosen)."""
    if getattr(app, "_active_mission", None) == key:
        k = (getattr(app, "_active_mission_params", None) or {}).get("trait")
    else:
        k = (getattr(app, "_mission_choice", None) or {}).get(key)
    return k if k in _TRAIT_NAME else None


def setup_contrast(app):
    return {"trait": (getattr(app, "_mission_choice", None) or {}).get("mission_contrast")}


def check_contrast(app):
    """A plant of one form of the chosen trait crossed with a plant of the
    other form: pollinated, then the crossed pod harvested."""
    k = chosen_trait(app, "mission_contrast")
    if k is None:
        return Progress(False, [("Choose a trait", False)], "")
    a, b = _dominant(k), _recessive(k)
    plants = _all_plants(app)
    form = {pid: _known(s, k) for pid, s in plants.items()}
    has_a = any(v == a for v in form.values())
    has_b = any(v == b for v in form.values())

    def _opposite(m, f):
        fm, ff = form.get(str(m)), form.get(str(f))
        return bool(fm and ff and fm != ff)

    # pollinated: a flower carrying pollen of a plant of the other form
    pollinated = False
    for s in plants.values():
        p = s.get("_plant")
        if p is None:
            continue
        for fl in (getattr(p, "flowers", None) or []):
            for d in (fl.get("pollen") or []):
                did = d.get("donor_id") if isinstance(d, dict) else d
                if _crossed(p.id, did) and _opposite(p.id, did):
                    pollinated = True
    # harvested: crossed seeds of the two forms in the store (or grown)
    harvested = False
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    for m, recs in store.items():
        for r in recs or []:
            if _crossed(m, r.get("donor")) and _opposite(m, r.get("donor")):
                harvested = True
    if not harvested:
        harvested = any(_is_cross(s) and _opposite(s["mom"], s["dad"]) for s in plants.values())
    pollinated = pollinated or harvested
    la, lb = _form_label(k, a), _form_label(k, b)
    answered = bool(_cparams(app).get("quiz_ok"))
    items = [(f"A plant with {la}", has_a),
             (f"A plant with {lb}", has_b),
             ("Pollen of the one on an emasculated flower of the other", pollinated),
             ("The crossed pod harvested", harvested),
             ("Abbot Cyril's three questions answered", answered)]
    if harvested and answered:
        hint = ""
    elif harvested:
        hint = "Abbot Cyril has three questions for you about your cross."
        # he asks (again a little later, or when the player said, if the
        # window was closed or an answer was wrong)
        if (getattr(app, "_active_mission", None) == CONTRAST_KEY
                and not getattr(app, "fast_forward", False)):
            import time as _t
            w = getattr(app, "_contrast_q_win", None)
            try:
                is_open = w is not None and w.winfo_exists()
            except Exception:
                is_open = False
            if (not is_open and _t.time() - float(getattr(app, "_contrast_q_closed", 0) or 0)
                    > _q_wait(app, "contrast", 45)):
                try:
                    app.root.after(600, lambda: open_contrast_quiz(app))
                except Exception:
                    pass
    elif pollinated:
        hint = "Let the crossed pod ripen, then harvest it."
    elif has_a and has_b:
        hint = ("Emasculate a flower of the one while it is still a bud, then collect pollen "
                "from the other and pollinate it.")
    else:
        hint = (f"Grow plants until you know which show {la} and which {lb}."
                if k not in SEED_TRAITS else
                f"Sow a {a} and a {b} pea: the plants show the form of the pea they grew from.")
    return Progress(harvested and answered, items, hint)


CONTRAST_KEY = "mission_contrast"
CONTRAST_ICON_PX = 48     # the trait pictures in Cyril's answers


def _cparams(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == CONTRAST_KEY:
            app._active_mission_params = par
    return par


def _contrast_cross(app, k):
    """The player's harvested cross of the two forms: (mother, father,
    Counter of the forms of its peas — seed traits only). The one Cyril
    asked about first stays the one he asks about."""
    from collections import Counter
    plants = _all_plants(app)
    form = {pid: _known(s, k) for pid, s in plants.items()}

    def _opp(m, f):
        fm, ff = form.get(str(m)), form.get(str(f))
        return bool(fm and ff and fm != ff)
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    pairs = []
    for m, recs in store.items():
        for r in recs or []:
            dn = r.get("donor")
            if _crossed(m, dn) and _opp(m, dn) and (str(m), str(dn)) not in pairs:
                pairs.append((str(m), str(dn)))
    for s in plants.values():
        if _is_cross(s) and _opp(s["mom"], s["dad"]) and (s["mom"], s["dad"]) not in pairs:
            pairs.append((s["mom"], s["dad"]))
    if not pairs:
        return None
    par = _cparams(app)
    was = tuple(par.get("quiz_cross") or ())
    m, d = was if was in pairs else pairs[0]
    par["quiz_cross"] = [m, d]
    c = Counter()
    if k in SEED_TRAITS:
        for r in store.get(m) or store.get(int(m) if m.isdigit() else m) or []:
            if str(r.get("donor")) == d:
                v = _norm(r.get(k))
                if v:
                    c[v] += 1
        if not c:        # (no harvest record: the peas that were sown)
            for s in plants.values():
                if s.get("mom") == m and s.get("dad") == d:
                    v = _known(s, k)
                    if v:
                        c[v] += 1
    return m, d, c, form.get(m), form.get(d)


def _ratio_options(k, nd, nr):
    """The five answers to »what did they show?« (all / most of the one,
    as many of each, most / all of the other) and the right one."""
    dom, rec = _dominant(k), _recessive(k)
    right = ("all_dom" if nr == 0 else "all_rec" if nd == 0 else "same" if nd == nr
             else "more_dom" if nd > nr else "more_rec")
    return ([("all_dom", [("i", dom), ("t", "all")], f"all {dom}"),
             ("more_dom", [("i", dom), ("t", ">"), ("i", rec)], f"most {dom}"),
             ("same", [("i", dom), ("t", "="), ("i", rec)], "as many of each"),
             ("more_rec", [("i", rec), ("t", ">"), ("i", dom)], f"most {rec}"),
             ("all_rec", [("i", rec), ("t", "all")], f"all {rec}")], right)


def _contrast_questions(app, k):
    """Cyril's three questions: [(question, [(id, parts, words)], right id)];
    parts: ("i", form) a picture of the form, ("t", text) a word or sign."""
    got = _contrast_cross(app, k)
    if got is None:
        return []
    m, d, c, fm, fd = got
    dom, rec = _dominant(k), _recessive(k)
    ld, lr = _form_label(k, dom), _form_label(k, rec)
    qs = []
    if k in SEED_TRAITS:
        nd, nr = c.get(dom, 0), c.get(rec, 0)
        right = ("all_dom" if nr == 0 else "all_rec" if nd == 0 else "same" if nd == nr
                 else "more_dom" if nd > nr else "more_rec")
        qs.append((f"Your cross: plant {m} \u2640 \u00d7 plant {d} \u2642. What peas did it give?",
                   [("all_dom", [("i", dom), ("t", "all")], f"all {dom}"),
                    ("more_dom", [("i", dom), ("t", ">"), ("i", rec)], f"most {dom}"),
                    ("same", [("i", dom), ("t", "="), ("i", rec)], "as many of each"),
                    ("more_rec", [("i", rec), ("t", ">"), ("i", dom)], f"most {rec}"),
                    ("all_rec", [("i", rec), ("t", "all")], f"all {rec}")], right))
    else:
        tn = _TRAIT_NAME[k]
        qs.append((f"Your cross: plant {m} \u2640 \u00d7 plant {d} \u2642. Can you already see in its "
                   f"peas which {tn} the children will have?",
                   [("no", [("t", "No")], "it shows only once they have grown"),
                    ("mother", [("t", "Yes")], "all like the mother's"),
                    ("mixed", [("t", "Yes")], "some like the mother's, some like the father's")],
                   "no"))
    _tn = _TRAIT_NAME.get(k, "form")
    qs.append((f"The mother, plant {m}: the plant whose flower you emasculated and pollinated. "
               f"Which {_tn} did it have?",
               [(dom, [("i", dom)], ld), (rec, [("i", rec)], lr)], fm))
    qs.append((f"And the father, plant {d}, whose pollen you brought: which {_tn} did it have?",
               [(dom, [("i", dom)], ld), (rec, [("i", rec)], lr)], fd))
    return qs


def contrast_quiz_pending(app):
    """Cyril's questions (Contrasting Characters) are due: the crossed pod
    is harvested, the questions not yet answered rightly."""
    if getattr(app, "_active_mission", None) != CONTRAST_KEY:
        return False
    try:
        k = chosen_trait(app, CONTRAST_KEY)
        if k is None or _cparams(app).get("quiz_ok"):
            return False
        return _contrast_cross(app, k) is not None
    except Exception:
        return False


def _open_cyril_quiz(app, name, k, qs_fn, par_fn, title, intro, staged=False, top_pic=None):
    """Abbot Cyril's questions (a few, answered by clicking pictures or
    words; see _contrast_questions for their form). All right: par["quiz_ok"]
    and the missions are checked; one wrong: »Not quite«, and Cyril comes
    back when the player says. `name`: the app attributes _<name>_q_win /
    _q_closed / _q_wait. staged: one question at a time — the next appears
    once the one before is answered rightly (and stays locked);
    top_pic(parent, bg): a picture above the questions, with set_stage(i)
    for the question shown."""
    old = getattr(app, f"_{name}_q_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    import time as _t
    qs = qs_fn()
    if not qs:
        return None
    try:
        import sys
        mod = sys.modules.get(type(app).__module__)
        app._set_day_length(float(getattr(mod, "SPEED_REAL_TIME_SECS", 3600.0)))
    except Exception:
        pass
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()          # shown once placed (below)
    setattr(app, f"_{name}_q_win", win)
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text=title, font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text=intro,
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED, wraplength=640,
             justify="left").pack(anchor="w", pady=(2, 8))
    par = par_fn()
    draft = par.get("quiz_draft") or {}
    chosen = {}
    stage = [min(int(par.get("quiz_stage", 0) or 0), len(qs) - 1) if staged else 0]
    locked, boxes = {}, []
    pic = None
    if top_pic is not None:
        try:
            pic = top_pic(outer, bg)
            pic.pack(anchor="w", pady=(0, 6))
            pic.set_stage(stage[0])
        except Exception:
            pic = None

    def _lock(qi):
        locked[qi] = True

        def _off(w):
            for ch in w.winfo_children():
                if isinstance(ch, tk.Spinbox):
                    try:
                        ch.configure(state="disabled")
                    except Exception:
                        pass
                _off(ch)
        try:
            _off(boxes[qi])
        except Exception:
            pass
        try:
            boxes[qi].configure(highlightbackground="#4f7d3a", highlightthickness=2)
            tk.Label(boxes[qi], text="\u2714  Right!", font=("Segoe UI", 12, "bold"),
                     bg=CARD, fg="#2e7d32").pack(anchor="e")
        except Exception:
            pass
    for qi, qt in enumerate(qs):
        q, opts, _right = qt[:3]
        box = tk.Frame(outer, bg=CARD, highlightbackground=EDGE, highlightthickness=1,
                       padx=12, pady=8)
        boxes.append(box)
        if not staged or qi <= stage[0]:
            box.pack(fill="x", pady=4)
        tk.Label(box, text=f"{qi + 1}.  {q}", font=("Segoe UI", 14, "bold"), bg=CARD, fg=INK,
                 wraplength=620, justify="left").pack(anchor="w")
        # (a question may bring a picture to look at: a 4th part, a
        # function (parent, bg) -> widget)
        if len(qt) > 3 and callable(qt[3]):
            try:
                qpic = qt[3](box, CARD)
                if qpic is not None:
                    qpic.pack(anchor="w", pady=(6, 0))
            except Exception:
                pass
        if isinstance(opts, dict):
            # numbers to fill in: opts {"fields": [(id, label, (trait, form) or None)]};
            # the answer is "id=n;id=n" (see _number_answer)
            v = tk.StringVar(win, value=str(draft.get(str(qi), "") or ""))
            chosen[qi] = v
            try:
                prev = dict(x.split("=", 1) for x in v.get().split(";") if "=" in x)
            except Exception:
                prev = {}
            nrow = tk.Frame(box, bg=CARD)
            nrow.pack(anchor="w", pady=(10, 4))
            evs = []

            def _sync(*_a, v=v, evs=evs):
                vals = []
                for fid, ev in evs:
                    t = ev.get().strip()
                    if not t:
                        v.set("")
                        return
                    vals.append(f"{fid}={int(t) if t.isdigit() else t}")
                v.set(";".join(vals))
            for fid, label, icon in opts.get("fields") or []:
                cell = tk.Frame(nrow, bg=CARD)
                cell.pack(side="left", padx=(0, 28))
                if icon:
                    try:
                        _photo_label(cell, row_icon(icon[0], icon[1], 30), CARD).pack(
                            side="left", padx=(0, 6))
                    except Exception:
                        pass
                tk.Label(cell, text=label, font=("Segoe UI", 13), bg=CARD,
                         fg=INK).pack(side="left")
                ev = tk.StringVar(win, value=prev.get(fid, ""))
                sp = tk.Spinbox(cell, from_=0, to=99, width=3, textvariable=ev,
                                font=("Segoe UI", 15, "bold"), justify="center")
                sp.pack(side="left", padx=(8, 0))
                ev.set(prev.get(fid, ""))           # (a Spinbox starts at its »from«: empty)
                evs.append((fid, ev))
                ev.trace_add("write", _sync)
            continue
        row = tk.Frame(box, bg=CARD)
        row.pack(anchor="w", pady=(6, 0))
        v = tk.StringVar(win, value=str(draft.get(str(qi), "") or ""))
        chosen[qi] = v
        cells = {}

        def _paint(v=v, cells=cells):
            for oid, (cell, ws) in cells.items():
                on = v.get() == oid
                hov = getattr(cell, "_hover", False)
                colr = SEL_BG if on else (HOVER_BG if hov else CARD)
                cell.configure(bg=colr, highlightbackground=(SEL_EDGE if on else CARD))
                for w_ in ws:
                    try:
                        w_.configure(bg=colr)
                        for ww in w_.winfo_children():      # (a picture's own label)
                            ww.configure(bg=colr)
                    except Exception:
                        pass

        for oi, (oid, parts, words) in enumerate(opts):
            cell = tk.Frame(row, bg=CARD, cursor="hand2", padx=8, pady=4,
                            highlightthickness=2, highlightbackground=CARD)
            cell.grid(row=0, column=2 * oi, sticky="n")
            if oi < len(opts) - 1:
                tk.Frame(row, bg=EDGE, width=1).grid(row=0, column=2 * oi + 1, sticky="ns",
                                                     padx=6, pady=4)
            pics = tk.Frame(cell, bg=CARD)
            pics.pack()
            ws = [pics]
            for kind, val in parts:
                if kind == "i":
                    try:
                        w_ = _photo_label(pics, _trait_pil(k, val, CONTRAST_ICON_PX, grow=True), CARD)
                    except Exception:
                        w_ = tk.Label(pics, text=val, font=("Segoe UI", 13), bg=CARD, fg=INK)
                elif kind == "ik":                  # (trait, form): any trait's picture
                    try:
                        w_ = _photo_label(pics, _trait_pil(val[0], val[1], 36, grow=True), CARD)
                    except Exception:
                        w_ = tk.Label(pics, text=str(val[1]), font=("Segoe UI", 13), bg=CARD,
                                      fg=INK)
                elif kind == "L":                   # allele letters: a serif face (I ≠ l)
                    try:
                        import inheritance_diagram as _idg
                        fam = _idg.letter_family()
                    except Exception:
                        fam = "Times"
                    w_ = tk.Label(pics, text=val, font=(fam, 17, "bold"), bg=CARD, fg=INK)
                else:
                    w_ = tk.Label(pics, text=val, font=("Segoe UI", 16, "bold"), bg=CARD, fg=INK)
                w_.pack(side="left", padx=2)
                ws.append(w_)
            cap = tk.Label(cell, text=words, font=("Segoe UI", 12), bg=CARD, fg=INK,
                           wraplength=150, justify="center")
            cap.pack(pady=(2, 0))
            ws.append(cap)
            cells[oid] = (cell, ws)

            def _pick(e=None, v=v, oid=oid, paint=_paint, qi=qi):
                if locked.get(qi):
                    return                      # (answered rightly: stays)
                v.set(oid)
                paint()

            def _hover(e, on, cell=cell, paint=_paint):
                if not on:
                    try:
                        w_ = cell.winfo_containing(e.x_root, e.y_root)
                        while w_ is not None:
                            if w_ is cell:
                                return
                            w_ = w_.master
                    except Exception:
                        pass
                if getattr(cell, "_hover", False) != on:
                    cell._hover = on
                    paint()
            for ww in [cell] + ws + [x for w_ in ws for x in w_.winfo_children()]:
                _click(app, ww, _pick)
                ww.bind("<Enter>", lambda e, h=_hover: h(e, True), add="+")
                ww.bind("<Leave>", lambda e, h=_hover: h(e, False), add="+")
                try:
                    ww.configure(cursor="hand2")
                except Exception:
                    pass
        _paint()
    if staged:
        for qi in range(stage[0]):
            _lock(qi)
    msg = tk.Label(outer, text="", font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d",
                   wraplength=640, justify="left")      # (shown when it has something to say)
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(12, 0))

    def _keep():
        try:
            par_fn()["quiz_draft"] = {str(i): v.get() for i, v in chosen.items()}
        except Exception:
            pass

    def _close():
        _keep()
        setattr(app, f"_{name}_q_closed", _t.time())
        setattr(app, f"_{name}_q_wait", 45)
        try:
            win.destroy()
        except Exception:
            pass

    def _answer():
        _keep()
        if staged:
            st = stage[0]
            if not chosen[st].get():
                msg.configure(text=f"Question {st + 1} still needs an answer.")
                msg.pack(anchor="w", pady=(10, 0), before=bar)
                return
            cur = qs_fn()
            if chosen[st].get() == cur[st][2] and st < len(cur) - 1:
                # right: this one stays, the next question comes
                _lock(st)
                stage[0] = st + 1
                par_fn()["quiz_stage"] = st + 1
                msg.pack_forget()
                boxes[st + 1].pack(fill="x", pady=4, after=boxes[st])
                if pic is not None:
                    try:
                        pic.set_stage(st + 1)
                    except Exception:
                        pass
                return
            if chosen[st].get() == cur[st][2]:
                par_fn()["quiz_ok"] = True
                try:
                    win.destroy()
                except Exception:
                    pass
                try:
                    check_all(app)
                except Exception:
                    pass
                return
            msg.pack_forget()
            _later_choice(app, win, bar, bg, name, keep=_keep,
                          words=("Abbot Cyril: \u201cNot quite, Gregor. Inspect the plants for "
                                 "a bit longer and then tell me again. I shall come back to you "
                                 "in \u2026\u201d"))
            return
        missing = [i for i, v in chosen.items() if not v.get()]
        if missing:
            msg.configure(text=f"Question {missing[0] + 1} still needs an answer.")
            msg.pack(anchor="w", pady=(10, 0), before=bar)
            return
        cur = qs_fn()                         # (as the garden is now)
        if all(chosen[i].get() == qt[2] for i, qt in enumerate(cur)):
            par_fn()["quiz_ok"] = True
            try:
                win.destroy()
            except Exception:
                pass
            try:
                check_all(app)
            except Exception:
                pass
            return
        msg.pack_forget()
        _later_choice(app, win, bar, bg, name, keep=_keep,
                      words=("Abbot Cyril: \u201cNot quite, Gregor. Inspect the plants for a "
                             "bit longer and then tell me again. I shall come back to you "
                             "in \u2026\u201d"))

    ok_btn = tk.Label(bar, text="My answers", font=("Segoe UI", 14, "bold"),
                      bg="#7A9A3C", fg="white", padx=14, pady=5, cursor="hand2")
    ok_btn.pack(side="right")
    _click(app, ok_btn, _answer)
    later = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right", padx=(0, 8))
    _click(app, later, lambda: _later_choice(app, win, bar, bg, name, keep=_keep))
    win.protocol("WM_DELETE_WINDOW", _close)
    try:
        win.update_idletasks()
        ww = win.winfo_reqwidth()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + 110
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    try:
        win.deiconify()
    except Exception:
        pass
    return win


def open_contrast_quiz(app):
    """»About your cross, Gregor« — what its peas looked like, which form
    the mother and the father had. All right: the mission is done; one
    wrong: »Not quite«, and Cyril comes back when the player says."""
    if not contrast_quiz_pending(app):
        return None
    k = chosen_trait(app, CONTRAST_KEY)
    return _open_cyril_quiz(
        app, "contrast", k, lambda: _contrast_questions(app, k), lambda: _cparams(app),
        "Your cross, Gregor! Three questions.",
        "Inspect the mother plant (its harvested seeds) or look at the cross in the TIE. "
        "Answer all three rightly, and the mission is yours.")


def contrast_congrats(app):
    k = chosen_trait(app, CONTRAST_KEY)
    if k in SEED_TRAITS:
        return ("Your first planned cross, Gregor: the two forms joined in one pod, and its "
                "peas already showed you what the cross gave. Sow them and see what their "
                "own pods bring.")
    return ("Your first planned cross, Gregor: the two forms joined in one pod! Sow those "
            "seeds and see which form the children show.")


# ---------------------------------------------------------------------------
# EASY — Four generations of self-pollination
# ---------------------------------------------------------------------------

SELF_GENERATIONS = 4


def _self_generation(plants, pid, memo, depth=0):
    """1 = grown from a starting seed (no parents), 2 = from that plant's own
    seed, and so on. None: a cross lies in the line."""
    pid = str(pid)
    if pid in memo:
        return memo[pid]
    memo[pid] = None
    s = plants.get(pid)
    if s is None or depth > 60:
        return None
    if s.get("mom") is None:
        r = 1
    elif _is_selfed(s):
        up = _self_generation(plants, s["mom"], memo, depth + 1)
        r = None if up is None else up + 1
    else:
        r = None
    memo[pid] = r
    return r


GENS_KEY = "mission_self_generations"
GENS_COLORS = ("purple", "white")


def _gens_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == GENS_KEY:
            app._active_mission_params = par
    return par


def setup_self_generations(app):
    return {}


def _gens_chain(plants, pid):
    """The plant's line, from its starting plant on: [generation 1, ..., pid]."""
    chain, cur = [], str(pid)
    for _ in range(80):
        s = plants.get(cur)
        if s is None:
            break
        chain.append(cur)
        if s.get("mom") is None:
            break
        cur = s["mom"]
    return list(reversed(chain))


GENS_SIBLINGS = 30     # plants that must flower in each generation (2, 3, 4) of a line


def _gens_starters(app, plants, memo=None):
    """Each selfed line by its starting plant: {starter id: {"color": its
    flower colour as seen (or None), "flowered": {generation: n},
    "growing": {generation: n} (alive, not flowered yet), "alive":
    {generation: [ids]}, "done": the last generation complete in a row
    (1 = the starter has flowered; 2..: GENS_SIBLINGS flowered each)}}."""
    memo = {} if memo is None else memo
    out = {}
    for pid, s in plants.items():
        g = _self_generation(plants, pid, memo)
        if not g:
            continue
        ch = _gens_chain(plants, pid)
        if not ch:
            continue
        st = out.setdefault(ch[0], {"color": _known(plants.get(ch[0]), "flower_color"),
                                    "flowered": {}, "growing": {}, "alive": {}, "done": 0})
        p = s.get("_plant")
        alive = p is not None and getattr(p, "alive", False)
        if alive:
            st["alive"].setdefault(g, []).append(pid)
        if _known(s, "flower_color"):
            st["flowered"][g] = st["flowered"].get(g, 0) + 1
        elif alive:
            st["growing"][g] = st["growing"].get(g, 0) + 1
    for st in out.values():
        d = 0
        for g in range(1, SELF_GENERATIONS + 1):
            need = 1 if g == 1 else GENS_SIBLINGS
            if st["flowered"].get(g, 0) >= need:
                d = g
            else:
                break
        st["done"] = d
    return out


def _gens_first_short(st):
    """The first generation (2..4) of a line with too few flowered plants,
    or None when all have enough."""
    for g in range(2, SELF_GENERATIONS + 1):
        if st["flowered"].get(g, 0) < GENS_SIBLINGS:
            return g
    return None


def _gens_lines(app):
    """The two lines, by the flower colour of their starting plant (as the
    player saw it flower): {colour: {"best": generation reached, "best_pid",
    "starter": the starting plant of its most advanced line (or None),
    "stats": that line's counts (see _gens_starters), "ready": generation-4
    plants of a complete line (GENS_SIBLINGS flowered in each generation)
    that set their own pods}}, and the plants."""
    plants = _all_plants(app)
    memo = {}
    starters = _gens_starters(app, plants, memo)
    out = {c: {"best": 0, "best_pid": None, "ready": [], "starter": None, "stats": None}
           for c in GENS_COLORS}
    for pid, s in plants.items():
        p = s.get("_plant")
        if p is not None and int(getattr(p, "stage", 0) or 0) < 1:
            continue                  # (sown, not yet up)
        g = _self_generation(plants, pid, memo)
        if not g:
            continue
        chain = _gens_chain(plants, pid)
        col = _known(plants.get(chain[0]), "flower_color") if chain else None
        if col not in out:
            continue                  # (its starting plant hasn't flowered yet)
        L = out[col]
        if g > L["best"] or (g == L["best"] and p is not None):
            L["best"], L["best_pid"] = g, pid
        if g >= SELF_GENERATIONS and (starters.get(chain[0]) or {}).get("done", 0) >= SELF_GENERATIONS:
            podded = (p is not None and int(getattr(p, "stage", 0) or 0) >= 6) or bool(
                (_pod_seeds(app)).get(str(pid)))
            if podded:
                L["ready"].append(pid)
    for c, L in out.items():
        L["ready"].sort(key=lambda x: (len(x), x))
        best, bkey = None, None
        for sid, st in starters.items():
            if st["color"] != c:
                continue
            nxt = st["done"] + 1
            k = (st["done"], st["flowered"].get(nxt, 0) + st["growing"].get(nxt, 0),
                 sum(len(v) for v in st["alive"].values()), -len(sid))
            if bkey is None or k > bkey:
                best, bkey = sid, k
        L["starter"] = best
        L["stats"] = starters.get(best) if best else None
    return out, plants


def _gens_families(app, lines, plants):
    """For each colour, the line(s) that reached generation 4: their
    starting plants, every plant grown from them by self-pollination (any
    generation), and those of them that flowered in the other colour."""
    memo = {}
    out = {}
    for c in GENS_COLORS:
        starters = []
        for pid in lines[c]["ready"]:
            ch = _gens_chain(plants, pid)
            if ch and ch[0] not in starters:
                starters.append(ch[0])
        members, odd = [], []
        for pid, s_ in plants.items():
            if not _self_generation(plants, pid, memo):
                continue
            ch = _gens_chain(plants, pid)
            if not ch or ch[0] not in starters:
                continue
            members.append(pid)
            col = _known(s_, "flower_color")
            if col and col != c:
                odd.append(pid)
        key = lambda x: (len(x), x)
        out[c] = {"starters": sorted(starters, key=key), "members": sorted(members, key=key),
                  "odd": sorted(odd, key=key)}
    return out


def _gens_still_possible(app, plants, c):
    """Can a {c} line still be carried on to generation 4, with
    GENS_SIBLINGS flowering plants in each generation? Yes while there are
    starting seeds left, a young starting plant that hasn't flowered yet,
    or a line whose first short generation can still be filled: a plant of
    the generation before alive, or enough plants growing and own seeds of
    that generation in hand."""
    if int(getattr(app, "available_seeds", 0) or 0) > 0:
        return True
    memo = {}
    starters = _gens_starters(app, plants, memo)
    inv = []
    for sd in getattr(app, "harvest_inventory", None) or []:
        try:
            m = sd.get("source_id")
            d = sd.get("donor_id")
        except Exception:
            continue
        if m in (None, "") or (d not in (None, "", -1) and str(d) != str(m)):
            continue                   # (a crossed seed starts no generation)
        inv.append(str(m))

    def _line_can_finish(sid, st):
        """Can this line still get GENS_SIBLINGS flowering plants into each
        generation and a generation-4 plant setting pods?"""
        N = SELF_GENERATIONS
        g = _gens_first_short(st)
        if g is None:                         # only the pods are missing: a plant of
            if any(st["alive"].get(h) for h in range(N - 1, N + 3)):
                return True                   # generation 4 (or after) alive, or seeds
            return any(_gens_chain(plants, m)[:1] == [sid]   # that make one
                       and (_self_generation(plants, m, memo) or 0) >= N - 1 for m in inv)
        if st["alive"].get(g - 1):
            return True                       # (it can still give seeds)
        seeds = sum(1 for m in inv if _gens_chain(plants, m)[:1] == [sid]
                    and _self_generation(plants, m, memo) == g - 1)
        return st["flowered"].get(g, 0) + st["growing"].get(g, 0) + seeds >= GENS_SIBLINGS

    for sid, st in starters.items():
        if st["color"] == c and _line_can_finish(sid, st):
            return True
        if st["color"] is None:               # (a starting plant that hasn't flowered)
            p0 = (plants.get(sid) or {}).get("_plant")
            if p0 is not None and getattr(p0, "alive", False):
                return True
    return False


def gens_quiz_pending(app):
    if getattr(app, "_active_mission", None) != GENS_KEY:
        return False
    try:
        par = _gens_params(app)
        if par.get("quiz_ok") or par.get("quiz_wrong") or par.get("line_lost"):
            return False
        lines, _pl = _gens_lines(app)
        return all(lines[c]["ready"] for c in GENS_COLORS)
    except Exception:
        return False


def check_self_generations(app):
    N, SIB = SELF_GENERATIONS, GENS_SIBLINGS
    par = _gens_params(app)
    lines, _plants = _gens_lines(app)
    items = []
    for c in GENS_COLORS:
        L = lines[c]
        st, sid = L["stats"], L["starter"]
        icons = [("flower_color", c, True)]
        if not st:
            items.append((f"{c.capitalize()} line: no {c}-flowered starting plant yet", False,
                          icons))
            continue
        g = _gens_first_short(st)
        head = f"{c.capitalize()} line (from plant {sid}): "
        if g is None:
            txt = head + f"generations 2\u2013{N}, {SIB} plants each" + (
                ", setting its own pods" if L["ready"] else
                f"; now a generation-{N} plant must set its pods")
        else:
            done = (f"generation{'s 2' + chr(8211) + str(g - 1) if g > 3 else ' 2'} \u2714, "
                    if g > 2 else "")
            txt = head + done + f"generation {g}: {st['flowered'].get(g, 0)} of {SIB} flowered"
        items.append((txt, bool(L["ready"]), icons))
    both = all(lines[c]["ready"] for c in GENS_COLORS)
    answered = bool(par.get("quiz_ok"))
    items.append(("Abbot Cyril's question answered", answered))
    done = both and answered
    if done:
        hint = ""
    elif both:
        hint = ("Abbot Cyril has a question about your two lines: look at each one's family "
                "tree in the TIE first.")
    else:
        todo = [c for c in GENS_COLORS if not lines[c]["ready"]]
        c = todo[0]
        L = lines[c]
        st, sid = L["stats"], L["starter"]
        if not st:
            hint = (f"Sow starting seeds until one grows into a {c}-flowered plant: it starts "
                    f"the {c} line.")
        else:
            g = _gens_first_short(st)
            if g is None:
                hint = (f"All {N} generations of the {c} line are grown: let a generation-{N} "
                        "plant set its own pods.")
            else:
                n, k = st["flowered"].get(g, 0), st["growing"].get(g, 0)
                if n + k >= SIB:
                    hint = (f"{c.capitalize()} line, generation {g}: {n} of {SIB} have "
                            f"flowered and {k} more are growing. Wait for them to flower.")
                else:
                    more = SIB - n - k
                    par_ids = st["alive"].get(g - 1) or []
                    src = (f" (from plant {sid})" if g == 2 else
                           (f", e.g. plant {par_ids[0]}" if par_ids else ""))
                    grow = f", {k} growing" if k else ""
                    hint = (f"{c.capitalize()} line, generation {g}: {n} of {SIB} flowered{grow}. "
                            f"Sow {more}{' more' if n + k else ''} of the own seeds of "
                            f"generation {g - 1}{src}. "
                            "A seed from a cross starts no generation here.")
    # a line not yet at generation 4 that can't be carried on any more:
    # no starting seeds left, no plant of it alive, no seeds of its own
    if not par.get("quiz_wrong") and getattr(app, "_active_mission", None) == GENS_KEY:
        for c in GENS_COLORS:
            if not lines[c]["ready"] and not _gens_still_possible(app, _plants, c):
                st_ = lines[c]["stats"]
                g_ = _gens_first_short(st_) if st_ else None
                par["line_lost"] = {"color": c, "best": lines[c]["best"],
                                    "best_pid": lines[c]["best_pid"],
                                    "short_gen": g_,
                                    "short_n": (st_["flowered"].get(g_, 0) if g_ else None)}
                break
    prog = Progress(done, items, hint)
    prog.failed = bool(par.get("quiz_wrong") or par.get("line_lost"))
    if (both and not answered and not prog.failed
            and getattr(app, "_active_mission", None) == GENS_KEY
            and not getattr(app, "fast_forward", False)):
        import time as _t
        w = getattr(app, "_gens_q_win", None)
        try:
            is_open = w is not None and w.winfo_exists()
        except Exception:
            is_open = False
        if not is_open and _t.time() - float(getattr(app, "_gens_q_closed", 0) or 0) > _q_wait(app, "gens", 45):
            try:
                app.root.after(600, lambda: open_gens_quiz(app))
            except Exception:
                pass
    return prog


def gens_failed_text(app):
    par = _gens_params(app)
    lost = par.get("line_lost")
    if lost:
        c = lost.get("color")
        far = (f" It got as far as generation {lost.get('best')} (plant {lost.get('best_pid')})."
               if lost.get("best") else "")
        g = lost.get("short_gen")
        if g and lost.get("best"):
            return (f"Your {c} line can't get {GENS_SIBLINGS} flowering plants into generation "
                    f"{g} any more, Gregor: "
                    + (f"only {lost.get('short_n')} flowered there" if lost.get("short_n")
                       else "none has flowered there") + ", no "
                    f"plant of generation {g - 1} is left to give more seeds, and no starting "
                    f"seed to begin a new line. Keep enough of each generation's own seeds: "
                    f"{GENS_SIBLINGS} must flower in every one.")
        return (f"Your {c} line can't go on, Gregor: no plant of it is left, no seed of its "
                f"own, and no starting seed to begin a new one.{far} A line needs every "
                "generation's own seeds: harvest them and keep some to sow.")
    w = par.get("quiz_wrong") or {}
    col, odd, starters = w.get("color"), w.get("odd") or [], w.get("starters") or []
    other = "white" if col == "purple" else "purple"
    frm = " and ".join(f"plant {x}" for x in starters) or "?"
    look = ("Next time, open the family trees in the TIE and look at every generation "
            "before you answer.")
    if odd:
        ids = [f"plant {x}" for x in odd[:4]]
        some = (", ".join(ids[:-1]) + " and " + ids[-1]) if len(ids) > 1 else ids[0]
        if len(odd) > 4:
            some = ", ".join(ids) + " and others"
        return (f"Not quite, Gregor. In your {col} line (from {frm}), {some} flowered "
                f"{other}. A {col} plant can carry the other colour hidden and pass it on, "
                f"even when it only pollinates itself. {look}")
    return (f"Not quite, Gregor. Your {col} line (from {frm}) flowered {col} in every "
            f"generation: not one {other} flower. {look}")


def gens_congrats(app):
    res = (_gens_params(app).get("quiz_result") or {})
    base = ("Four generations in two lines, each from its own seeds, and you "
            "read them rightly! ")
    pur = res.get("purple")
    if pur is False:
        return base + ("White flowers appeared in your purple line: its purple starter was "
                       "a hybrid, carrying white hidden. Your white line could never do that: "
                       "white hides nothing. That is why Mendel tested his peas for two years "
                       "before he crossed them.")
    return base + ("Both kept their colour: true breeders. A pea keeps its line going all by "
                   "itself, Gregor, and stays true to it. That is why Mendel chose it.")


def open_gens_quiz(app):
    """»Your two lines, Gregor«: for each line, did any of its plants (any
    generation) flower in the other colour? Both right: the mission is
    done; one wrong: it fails."""
    if not gens_quiz_pending(app):
        return None
    old = getattr(app, "_gens_q_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    import time as _t
    lines, plants = _gens_lines(app)
    try:
        import sys
        mod = sys.modules.get(type(app).__module__)
        app._set_day_length(float(getattr(mod, "SPEED_REAL_TIME_SECS", 3600.0)))
    except Exception:
        pass
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()          # shown once placed (below)
    app._gens_q_win = win
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="Four generations, Gregor! One question.",
             font=("Segoe UI", 18, "bold"), bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text=("Look at every plant of each line, siblings included, in every "
                          "generation: did any of them flower in the other colour? The family "
                          "trees in the TIE show them all. A wrong answer, and the mission is "
                          "lost."),
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED, wraplength=600,
             justify="left").pack(anchor="w", pady=(2, 8))
    par = _gens_params(app)
    draft = par.get("quiz_draft") or {}
    fam = _gens_families(app, lines, plants)
    ans, marks = {}, {}
    for c in GENS_COLORS:
        other = "white" if c == "purple" else "purple"
        box = tk.Frame(outer, bg=bg)
        box.pack(fill="x", pady=(8, 2))
        head = tk.Frame(box, bg=bg)
        head.pack(fill="x")
        mk = tk.Label(head, text="", font=("Segoe UI", 14, "bold"), bg=bg, width=2)
        mk.pack(side="left", anchor="n")
        marks[c] = mk
        try:
            _photo_label(head, _trait_pil("flower_color", c, 26), bg).pack(side="left", padx=(0, 6))
        except Exception:
            pass
        frm = " and ".join(f"plant {x}" for x in fam[c]["starters"])
        tk.Label(head, text=f"The {c} line" + (f" (from {frm})" if frm else ""),
                 font=("Segoe UI", 14, "bold"), bg=bg, fg=INK).pack(side="left")
        tk.Label(box, text=f"Did any of its plants flower {other}, in any generation?",
                 font=("Segoe UI", 13), bg=bg, fg=INK).pack(anchor="w", padx=(34, 0), pady=(2, 0))
        av = tk.IntVar(win, value=int(draft.get(f"{c}:ans", -1)))
        ans[c] = av
        for ai, a in enumerate((f"No: {c} in every generation",
                                f"Yes: {other} flowers appeared along the way")):
            tk.Radiobutton(box, text=a, variable=av, value=ai, font=("Segoe UI", 13), bg=bg,
                           fg=INK, activebackground=bg, selectcolor="#fffdf7", anchor="w",
                           cursor="hand2", highlightthickness=0).pack(anchor="w", padx=(34, 0))
    msg = tk.Label(outer, text="", font=("Segoe UI", 13, "bold"), bg=bg, fg="#a0522d",
                   wraplength=600, justify="left")
    msg.pack(anchor="w", pady=(10, 0))
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(12, 0))

    def _keep():
        try:
            _gens_params(app)["quiz_draft"] = {f"{c}:ans": ans[c].get() for c in GENS_COLORS}
        except Exception:
            pass

    def _close():
        _keep()
        app._gens_q_closed = _t.time()
        app._gens_q_wait = 45
        try:
            win.destroy()
        except Exception:
            pass

    def _answer():
        _keep()
        missing = [c for c in GENS_COLORS if ans[c].get() < 0]
        if missing:
            msg.configure(text=f"The {missing[0]} line still needs an answer.")
            return
        _lines, pl = _gens_lines(app)
        fam_ = _gens_families(app, _lines, pl)
        result, wrong = {}, None
        for c in GENS_COLORS:
            kept = not fam_[c]["odd"]
            result[c] = kept
            ok = (ans[c].get() == 0) == kept
            marks[c].configure(text=("✓" if ok else "✗"),
                               fg=("#4f7a28" if ok else "#B0102C"))
            if not ok and wrong is None:
                wrong = {"color": c, "starters": fam_[c]["starters"], "odd": fam_[c]["odd"]}
        par_ = _gens_params(app)
        par_["quiz_result"] = result
        if wrong:
            par_["quiz_wrong"] = wrong
        else:
            par_["quiz_ok"] = True
        try:
            win.destroy()
        except Exception:
            pass
        try:
            check_all(app)
        except Exception:
            pass

    ok_btn = tk.Label(bar, text="My answers", font=("Segoe UI", 14, "bold"),
                      bg="#7A9A3C", fg="white", padx=14, pady=5, cursor="hand2")
    ok_btn.pack(side="right")
    _click(app, ok_btn, _answer)
    later = tk.Label(bar, text="Later", font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right", padx=(0, 8))
    _click(app, later, lambda: _later_choice(app, win, bar, bg, "gens", keep=_keep))
    win.protocol("WM_DELETE_WINDOW", _close)
    try:
        win.update_idletasks()
        ww = win.winfo_reqwidth()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + 110
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    # shown only now, in its place
    try:
        win.deiconify()
    except Exception:
        pass
    return win


# ---------------------------------------------------------------------------
# EASY 3 — White islands (a little garden design)
# ---------------------------------------------------------------------------

ISLANDS_NEED = 3


def _flowering(app, p):
    """In bud or in flower: the colour shows from the first buds on."""
    try:
        if int(getattr(p, "stage", 0) or 0) == 4:
            return True
        st = app._flower_states(p) or []
        return "open" in st or "bud" in st
    except Exception:
        return False


def _colour_shown(p):
    rt = getattr(p, "revealed_traits", None) or {}
    if "flower_color" not in rt:
        return None
    return _norm((getattr(p, "traits", {}) or {}).get("flower_color"))


_ICON_CACHE = {}


def _trait_pil(trait, form, size, grow=False):
    """The game's icon for one form of a trait (PIL image, `size` px), or a
    plain coloured dot if the icon file is missing. grow: a small picture
    (the seeds are drawn only ~36 px) is enlarged to about the size too."""
    from PIL import Image, ImageDraw
    key = (trait, form, size, grow)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key].copy()
    im = None
    try:
        import icon_loader as il
        f_ = _norm(form)
        # the same pictures as the TIE: pods drawn as pods, flower
        # position as a flower on its stalk
        if trait == "flower_position":
            pth = (il.flower_icon_path_hi(f_, "purple") or il.flower_icon_path(f_, "purple")
                   or il.trait_icon_path(trait, f_))
        elif trait == "pod_shape":
            pth = il.pod_shape_icon_path(f_, "green") or il.trait_icon_path(trait, f_)
        elif trait == "pod_color":
            pth = il.pod_shape_icon_path("inflated", f_) or il.trait_icon_path(trait, f_)
        else:
            pth = il.trait_icon_path(trait, f_)
        if pth:
            im = Image.open(pth).convert("RGBA")
            bb = im.getbbox()
            if bb:
                im = im.crop(bb)
            im.thumbnail((size, size), Image.LANCZOS)
            if grow and max(im.size) < size * 0.8:
                f = size * 0.8 / float(max(im.size))
                im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))),
                               Image.LANCZOS)
    except Exception:
        im = None
    if im is None:
        colours = {"purple": (146, 92, 170), "white": (250, 250, 245), "yellow": (236, 200, 60),
                   "green": (110, 160, 70), "round": (236, 200, 60), "wrinkled": (200, 170, 70)}
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((2, 2, size - 2, size - 2),
                                   fill=colours.get(_norm(form), (180, 160, 130)) + (255,),
                                   outline=(90, 70, 50, 255))
    _ICON_CACHE[key] = im
    return im.copy()


def row_icon(trait, form, size):
    """A trait icon for a checklist line: every icon in the same square
    box, the peas drawn smaller (a full round pea looks much bigger than a
    flower, a pod or a plant of the same width)."""
    from PIL import Image
    im = _trait_pil(trait, form, size)
    if trait in SEED_TRAITS:
        s = max(1, round(size * 0.8))
        im = im.resize((s, s), Image.LANCZOS) if max(im.size) > s else im
    box = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    box.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return box


def _faded(im):
    """A form not seen yet: grey and faint."""
    from PIL import ImageOps
    g = ImageOps.grayscale(im).convert("RGBA")
    a = im.split()[3].point(lambda v: int(v * 0.35))
    g.putalpha(a)
    return g


def _photo_label(parent, im, bg, caption=None):
    from PIL import ImageTk
    photo = ImageTk.PhotoImage(im, master=parent)
    box = tk.Frame(parent, bg=bg)
    lbl = tk.Label(box, image=photo, bg=bg)
    lbl.image = photo
    lbl.pack()
    if caption:
        tk.Label(box, text=caption, font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED).pack()
    return box


def seven_example(app, parent, bg):
    """The seven characters, one column each: the dominant form above, the
    recessive one below."""
    from PIL import Image
    cell, gap = 28, 3
    keys = [k for k, *_ in TRAITS]
    im = Image.new("RGBA", (len(keys) * (cell + gap) + gap, 2 * (cell + gap) + gap), (0, 0, 0, 0))
    for c, (k, _n, d, r) in enumerate(TRAITS):
        for row, f in enumerate((d, r)):
            ic = _trait_pil(k, f, cell)
            im.alpha_composite(ic, (gap + c * (cell + gap) + (cell - ic.width) // 2,
                                    gap + row * (cell + gap) + (cell - ic.height) // 2))
    return _photo_label(parent, im, bg, "the 14 forms")


def _forms_strip(parent, bg, which, caption):
    from PIL import Image
    cell, gap = 28, 3
    im = Image.new("RGBA", (len(TRAITS) * (cell + gap) + gap, cell + 2 * gap), (0, 0, 0, 0))
    for c, (k, _n, d, r) in enumerate(TRAITS):
        ic = _trait_pil(k, r if which == "rec" else d, cell)
        im.alpha_composite(ic, (gap + c * (cell + gap) + (cell - ic.width) // 2,
                                gap + (cell - ic.height) // 2))
    return _photo_label(parent, im, bg, caption)


def pure_line_example(app, parent, bg):
    """Two true-breeding lines of the chosen seed trait (round and wrinkled
    peas, unless seed colour is chosen), each parent pea with its own peas
    all like it — and a hybrid: a pea that looks the same, its own peas
    mixed."""
    from PIL import Image, ImageDraw
    big, small, gap, n = 34, 22, 4, 5
    w = big + 22 + n * (small + gap) + 40
    h = 3 * (big + 8)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    key = pure_line_trait(app) or "seed_shape"
    if key not in PURE_TRAITS:
        key = "seed_shape"
    dom, rec = _dominant(key), _recessive(key)
    rows = ((dom, [dom] * n, True), (rec, [rec] * n, True),
            (dom, [dom, rec, dom, dom, rec], False))
    for row, (col, kids, ok) in enumerate(rows):
        y = row * (big + 8) + 4
        par = row_icon(key, col, big - 6)
        edge = (217, 165, 32, 255) if ok else (176, 16, 44, 255)
        dr.rounded_rectangle((0, y, big, y + big), 6, outline=edge, width=2)
        im.alpha_composite(par, ((big - par.width) // 2, y + (big - par.height) // 2))
        ay = y + big // 2
        dr.line((big + 4, ay, big + 16, ay), fill=(122, 106, 85, 255), width=2)
        dr.polygon([(big + 16, ay - 4), (big + 21, ay), (big + 16, ay + 4)], fill=(122, 106, 85, 255))
        for i, kf in enumerate(kids):
            ch = row_icon(key, kf, small)
            x = big + 24 + i * (small + gap)
            im.alpha_composite(ch, (x, y + (big - ch.height) // 2))
        xe = big + 24 + n * (small + gap)
        dr.text((xe, ay - 6), "\u2026", fill=(122, 106, 85, 255))
        cx, cy, r = xe + 26, ay, 7
        if ok:
            dr.line((cx - r, cy, cx - 2, cy + r - 1), fill=(79, 122, 40, 255), width=3)
            dr.line((cx - 2, cy + r - 1, cx + r, cy - r), fill=(79, 122, 40, 255), width=3)
        else:
            dr.line((cx - r, cy - r, cx + r, cy + r), fill=(176, 16, 44, 255), width=3)
            dr.line((cx - r, cy + r, cx + r, cy - r), fill=(176, 16, 44, 255), width=3)
    return _photo_label(parent, im, bg,
                        "two true breeders \u2714, and a hybrid \u2717: it looks the same, "
                        "but its own peas are mixed")


def island_example(app, parent, bg):
    """A small picture of one island: a white flower with purple ones on
    all eight plots around it (the game's flower icons, or plain dots)."""
    from PIL import Image, ImageDraw, ImageTk
    cell, gap = 40, 3
    size = 3 * cell + 4 * gap
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    icons = {}
    try:
        from icon_loader import trait_icon_path
        for col in ("white", "purple"):
            pth = trait_icon_path("flower_color", col)
            if pth:
                ic = Image.open(pth).convert("RGBA")
                bb = ic.getbbox()
                if bb:
                    ic = ic.crop(bb)
                ic.thumbnail((cell - 8, cell - 8), Image.LANCZOS)
                icons[col] = ic
    except Exception:
        icons = {}
    for r in range(3):
        for c in range(3):
            x, y = gap + c * (cell + gap), gap + r * (cell + gap)
            col = "white" if (r, c) == (1, 1) else "purple"
            # the plot: brown soil, the middle one framed
            dr.rounded_rectangle((x, y, x + cell, y + cell), 6, fill=(150, 112, 76, 255),
                                 outline=((217, 165, 32, 255) if col == "white"
                                          else (120, 88, 60, 255)),
                                 width=(3 if col == "white" else 1))
            ic = icons.get(col)
            if ic is not None:
                im.alpha_composite(ic, (x + (cell - ic.width) // 2, y + (cell - ic.height) // 2))
            else:
                fill = (250, 250, 245, 255) if col == "white" else (146, 92, 170, 255)
                dr.ellipse((x + 9, y + 9, x + cell - 9, y + cell - 9), fill=fill,
                           outline=(90, 70, 50, 255))
    photo = ImageTk.PhotoImage(im, master=parent)
    box = tk.Frame(parent, bg=bg)
    lbl = tk.Label(box, image=photo, bg=bg)
    lbl.image = photo
    lbl.pack()
    tk.Label(box, text="one island", font=("Segoe UI", 13, "italic"), bg=bg,
             fg=MUTED).pack()
    return box


def check_islands(app):
    import sys
    cols = getattr(sys.modules.get(type(app).__module__), "TILES_PER_ROW", None) or 16
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    grid = {}
    for t in tiles:
        grid[(getattr(t, "plot_idx", 0), getattr(t, "idx", None))] = t

    imp = _imported(app)

    def plant_at(plot, idx):
        t = grid.get((plot, idx))
        p = getattr(t, "plant", None) if t is not None else None
        return p if (p is not None and getattr(p, "alive", True)
                     and str(getattr(p, "id", "")) not in imp) else None

    islands, best_partial, fading = [], 0, []
    for (plot, idx), t in grid.items():
        p = plant_at(plot, idx)
        if p is None or idx is None or _colour_shown(p) != "white":
            continue
        r, c = divmod(idx, cols)
        nbs = []
        for dr, dc in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
            rr, cc = r + dr, c + dc
            if rr < 0 or cc < 0 or cc >= cols:
                nbs.append(None)
                continue
            nbs.append(plant_at(plot, rr * cols + cc))
        purple = [q for q in nbs if q is not None and _colour_shown(q) == "purple"]
        best_partial = max(best_partial, len(purple))
        # (each one has shown its colour - from its first buds on - and is
        # alive; the flowers need not be open at the same time: wilted ones
        # or ones already turned into pods count too)
        if len(purple) == 8:
            islands.append(idx)
            # its plants ripening off (seeds mature): it won't count for long
            ring = [p] + purple
            if any(int(getattr(q, "stage", 0) or 0) >= 7 for q in ring):
                fading.append(str(getattr(p, "id", "?")))
    n = len(islands)
    items = [(f"White-flowering plants completely surrounded by purple ones: {min(n, ISLANDS_NEED)}"
              f"/{ISLANDS_NEED}", n >= ISLANDS_NEED),
             ("Each plant has shown its flower colour and is still alive (all in the same "
              "season)", n >= ISLANDS_NEED)]
    hint = "" if n >= ISLANDS_NEED else (
        (f"{n} island{'s' if n != 1 else ''} ready: make {ISLANDS_NEED - n} more"
         + (f" this season. Hurry: the island around white plant "
            f"{', '.join(sorted(fading, key=lambda v: int(v) if v.isdigit() else 0))} is "
            "ripening its seeds, and once its plants die it no longer counts."
            if fading else " in the same season (peas die once their seeds are ripe).")) if n else
        f"So far at most {best_partial} of the 8 plots around a white plant hold a purple one "
        "(the corners count too). Plants grown from the seeds of "
        "a true-breeding white or purple plant come true." if best_partial else
        "Sow seeds of true-breeding white and purple plants in a pattern: "
        "a white one in the middle, purple ones around it.")
    return Progress(n >= ISLANDS_NEED, items, hint)


# ---------------------------------------------------------------------------
# MEDIUM 1 — Reciprocal crosses
# ---------------------------------------------------------------------------

def setup_reciprocal(app):
    k = (getattr(app, "_mission_choice", None) or {}).get(RECIP_KEY)
    return {"trait": k if k in _TRAIT_NAME else "flower_color"}


def _recip_trait(app):
    """The trait chosen for Equal Partners (it stays the whole mission)."""
    k = (getattr(app, "_active_mission_params", None) or {}).get("trait") \
        if getattr(app, "_active_mission", None) == RECIP_KEY else None
    return k if k in _TRAIT_NAME else None


def check_reciprocal(app):
    """Both ways round: ♀A × ♂B and ♀B × ♂A (A, B of contrasting forms of
    the chosen trait), each with enough offspring, all alike — and alike in
    both directions."""
    chosen = _recip_trait(app)
    plants, fam = _cross_families(app, clean_only=True)
    # crossed pods that don't count: their flower wasn't emasculated (in
    # time), so some peas are the plant's own, or a weevil brought the pollen
    _store = _pod_seeds(app)
    unclean = sorted({m for (m, pod), ok in _clean_pods(app).items()
                      if not ok and any(_crossed(m, r.get("donor"))
                                        and str(r.get("pod")) == pod
                                        for r in (_store.get(m) or []))},
                     key=lambda x: (len(x), x))
    # (mother, father) of those pods
    unclean_pairs = {(m, str(r.get("donor"))) for m in unclean for r in (_store.get(m) or [])
                     if _crossed(m, r.get("donor"))}
    unclean_note = (f"Not counted: a crossed pod of plant {unclean[0]} — its flower was not "
                    "emasculated in time, so some of its peas are its own. Emasculate the "
                    "bud while it is still closed. " if unclean else "")

    def need(trait):
        return RECIPROCAL_NEED_SEEDS if trait in SEED_TRAITS else RECIPROCAL_NEED_PLANTS

    # families by (trait, mother's form, father's form)
    by_dir = {}
    for (m, f), traits in fam.items():
        for key, *_ in TRAITS:
            if chosen and key != chosen:
                continue                 # only the trait chosen for the mission
            cnt = traits.get(key)
            if not cnt:
                continue
            a, b = _known(plants.get(m), key), _known(plants.get(f), key)
            if not a or not b or a == b:
                continue
            by_dir.setdefault((key, a, b), []).append(((m, f), cnt))

    def best(key, a, b):
        """The most convincing family of ♀a × ♂b: uniform and large first."""
        fams = by_dir.get((key, a, b)) or []
        if not fams:
            return None
        return max(fams, key=lambda x: (len(x[1]) == 1, sum(x[1].values())))

    candidates = []
    for key, _name, dom, rec in TRAITS:
        if chosen and key != chosen:
            continue
        for a, b in ((rec, dom), (dom, rec)):
            if a > b:
                continue                 # each pair once (the two directions below)
            d1, d2 = best(key, a, b), best(key, b, a)
            if d1 is None and d2 is None:
                continue
            n = need(key)

            def score(d):
                if d is None:
                    return 0
                c = d[1]
                return min(sum(c.values()), n) * (2 if len(c) == 1 else 1)
            candidates.append((score(d1) + score(d2), key, a, b, d1, d2))

    if not candidates:
        n_sown = sum(1 for sn in plants.values() if _is_cross(sn))
        if chosen:
            dom_, rec_ = _dominant(chosen), _recessive(chosen)
            tn = _TRAIT_NAME[chosen]
            icons = _pair_icons(chosen)
            when = ("shows on the harvested peas" if chosen in SEED_TRAITS else
                    f"shows only once the young plants have grown ({_SEVEN_WHEN.get(chosen, 'later')})")
            if n_sown:
                return Progress(False, [
                    (f"{n_sown} plant{'s' if n_sown != 1 else ''} grown from crossed seeds", True),
                    (f"Their {tn} {when}", False, icons),
                    ("The offspring look alike in both directions", False),
                ], f"Raise the young plants until they show their {tn}.")
            return Progress(False, [
                (f"Cross a {rec_} and a {dom_} plant (♀ {rec_} × ♂ {dom_})", False,
                 icons),
                (f"Cross them the other way round (♀ {dom_} × ♂ {rec_})", False,
                 icons),
                (f"Raise their offspring until their {tn} shows", False),
                ("The offspring look alike in both directions", False),
            ], unclean_note or f"Start with two true-breeding plants of the two forms of {tn}.")
        if n_sown:
            return Progress(False, [
                (f"{n_sown} plant{'s' if n_sown != 1 else ''} grown from crossed seeds", True),
                ("Their traits show as they grow", False),
                ("The offspring look alike in both directions", False),
            ], "Raise the young plants until they show the trait (flower colour shows "
               "when they flower).")
        return Progress(False, [
            ("Cross two plants of contrasting forms (e.g. ♀ white × ♂ purple)", False),
            ("Cross them the other way round (♀ purple × ♂ white)", False),
            ("Raise their offspring until the trait shows", False),
            ("The offspring look alike in both directions", False),
        ], unclean_note or "Start with two true-breeding plants that differ in one trait "
                           "you can see.")

    candidates.sort(key=lambda c: -c[0])
    done_any = None
    for _s, key, a, b, d1, d2 in candidates:
        n = need(key)
        if (d1 and d2 and len(d1[1]) == 1 and len(d2[1]) == 1
                and sum(d1[1].values()) >= n and sum(d2[1].values()) >= n
                and set(d1[1]) == set(d2[1])):
            done_any = (key, a, b, d1, d2)
            break
    _s, key, a, b, d1, d2 = candidates[0] if done_any is None else (0,) + done_any
    n = need(key)
    unit = "seeds" if key in SEED_TRAITS else "plants"
    shown = "harvested" if key in SEED_TRAITS else "showing their " + _TRAIT_NAME[key]

    # offspring of each cross sown so far (shown the trait or not yet)
    from collections import Counter as _C
    sown = _C()
    for sn in plants.values():
        if _is_cross(sn):
            sown[(sn["mom"], sn["dad"])] += 1

    def line(mf, ff, d):
        title = f"♀ {mf} × ♂ {ff}"
        if d is None:
            if any(_known(plants.get(mm), key) == mf and _known(plants.get(ff_), key) == ff
                   for mm, ff_ in unclean_pairs):
                return (f"{title}: crossed, but no cleanly crossed pod yet", False)
            n_sown = sum(n for (mm, ff_), n in sown.items()
                         if _known(plants.get(mm), key) == mf
                         and _known(plants.get(ff_), key) == ff)
            if n_sown:
                return (f"{title}: {n_sown} plant{'s' if n_sown != 1 else ''} sown, "
                        f"not showing their {_TRAIT_NAME[key]} yet", False)
            return (f"{title}: not crossed yet", False)
        c = d[1]
        tot = sum(c.values())
        ok = tot >= n and len(c) == 1
        return (f"{title} (♀{d[0][0]} × ♂{d[0][1]}): {min(tot, n)}/{n} {unit} {shown}  "
                f"({_counts_line(c)})", ok)

    items = [line(a, b, d1) + (_pair_icons(key),), line(b, a, d2) + (_pair_icons(key),)]
    same = bool(d1 and d2 and len(d1[1]) == 1 and len(d2[1]) == 1 and set(d1[1]) == set(d2[1]))
    items.append(("The offspring look alike in both directions", same and all(t for _x, t in items)))
    par = _recip_params(app)
    if done_any and not par.get("quiz_set"):
        par["quiz_set"] = {"key": key, "d1": list(d1[0]), "d2": list(d2[0])}
    answered = bool(par.get("quiz_ok"))
    items.append(("Abbot Cyril's three questions answered", answered))

    mixed = [d for d in (d1, d2) if d is not None and len(d[1]) > 1]
    if done_any and answered:
        hint = ""
    elif done_any:
        hint = "Abbot Cyril has three questions for you about your two crosses."
        if (getattr(app, "_active_mission", None) == RECIP_KEY
                and not getattr(app, "fast_forward", False)):
            import time as _t
            w = getattr(app, "_recip_q_win", None)
            try:
                is_open = w is not None and w.winfo_exists()
            except Exception:
                is_open = False
            if (not is_open and _t.time() - float(getattr(app, "_recip_q_closed", 0) or 0)
                    > _q_wait(app, "recip", 45)):
                try:
                    app.root.after(600, lambda: open_recip_quiz(app))
                except Exception:
                    pass
    elif mixed:
        hint = ("Mixed offspring: one parent was not true-breeding. Choose parents whose "
                "own selfed offspring all look like them, and cross again.")
    elif (d1 is None or d2 is None) and unclean_note:
        hint = "Then cross that way again."
    elif d1 is None or d2 is None:
        hint = "Now make the same cross the other way round: swap mother and father."
    else:
        hint = f"Raise more offspring: {n} {unit} in each direction."
    if hint and unclean_note and not done_any:
        hint = unclean_note + hint
    return Progress(done_any is not None and answered, items, hint)


RECIP_KEY = "mission_reciprocal"


def _recip_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == RECIP_KEY:
            app._active_mission_params = par
    return par


def _recip_questions(app):
    """»♀A × ♂B: what did its offspring show?«, the same the other way
    round, and »who has the greater share: mother, father, or both
    equally?«"""
    qset = _recip_params(app).get("quiz_set") or {}
    k = qset.get("key")
    if not k:
        return []
    plants, fam = _cross_families(app, clean_only=True)
    unit = "peas" if k in SEED_TRAITS else "plants"
    qs = []
    for d in ("d1", "d2"):
        m, f = (qset.get(d) or [None, None])[:2]
        c = (fam.get((str(m), str(f))) or {}).get(k) or {}
        fm, ff = _known(plants.get(str(m)), k), _known(plants.get(str(f)), k)
        opts, right = _ratio_options(k, c.get(_dominant(k), 0), c.get(_recessive(k), 0))
        qs.append((f"\u2640 plant {m} ({fm}) \u00d7 \u2642 plant {f} ({ff}): what did the {unit} of "
                   "this cross show?", opts, right))
    qs.append(("So, who has the greater share in the offspring, Gregor?",
               [("mother", [("t", "\u2640")], "the mother"),
                ("father", [("t", "\u2642")], "the father"),
                ("equal", [("t", "\u2640 = \u2642")], "both equally")], "equal"))
    return qs


def recip_quiz_pending(app):
    if getattr(app, "_active_mission", None) != RECIP_KEY:
        return False
    par = _recip_params(app)
    return bool(par.get("quiz_set")) and not par.get("quiz_ok")


def open_recip_quiz(app):
    """Equal Partners: Cyril asks about the two crosses (see _recip_questions)."""
    if not recip_quiz_pending(app):
        return None
    k = (_recip_params(app).get("quiz_set") or {}).get("key")
    return _open_cyril_quiz(
        app, "recip", k, lambda: _recip_questions(app), lambda: _recip_params(app),
        "Both ways round, Gregor! Three questions.",
        "Look at the offspring of each cross: the mother plant's harvested seeds, or the "
        "cross in the TIE. Answer all three rightly, and the mission is yours.")


# ---------------------------------------------------------------------------
# EASY (last) — The Law of Dominance
# ---------------------------------------------------------------------------

try:
    from traitinheritanceexplorer import LAW1_MIN_F1 as DOM_NEED, LAW1_PROOF_MIN as PROOF_NEED
except Exception:
    DOM_NEED, PROOF_NEED = 16, 15    # (the »Unlock Laws« wizard's numbers)


def _constancy(app, plants, pid, key, memo=None):
    """Forms seen among a plant's own offspring: Counter. Seed traits: its
    own harvested peas; other traits: its selfed offspring raised. (`memo`:
    keeps the indexes for a whole check.)"""
    from collections import Counter
    c = Counter()
    if key in SEED_TRAITS:
        if memo is not None:
            if "__selfed" not in memo:
                memo["__selfed"] = _selfed_seeds(app)
            sel = memo["__selfed"]
        else:
            sel = _selfed_seeds(app)
        for r in sel.get(str(pid), []):
            v = _norm(r.get(key))
            if v:
                c[v] += 1
    else:
        if memo is not None:
            if "__kids" not in memo:
                kids = {}
                for s in plants.values():
                    if _is_selfed(s):
                        kids.setdefault(str(s.get("mom")), []).append(s)
                memo["__kids"] = kids
            kids_of = memo["__kids"].get(str(pid), [])
        else:
            kids_of = [s for s in plants.values()
                       if _is_selfed(s) and str(s.get("mom")) == str(pid)]
        for s in kids_of:
            v = _known(s, key)
            if v:
                c[v] += 1
    return c


_LOCUS = {"flower_color": "A", "pod_color": "Gp", "seed_color": "I", "seed_shape": "R",
          "plant_height": "Le"}


def _hidden_mixed(s, key):
    """True when this plant secretly carries both forms of `key`
    (heterozygous). Used only so the missions count what the »Unlock Laws«
    wizard counts — never shown to the player as such."""
    loc = _LOCUS.get(key)
    if not loc or not isinstance(s, dict):
        return False
    g = s.get("genotype") or getattr(s.get("_plant"), "genotype", None) or {}
    pr = g.get(loc) if isinstance(g, dict) else None
    return isinstance(pr, (list, tuple)) and len(pr) >= 2 and pr[0] != pr[1]


def _proven(app, plants, pid, key, form, memo, _depth=0):
    """Proven true-breeding (as the wizard decides it): PROOF_NEED own
    offspring all of its form — or, by selfing, from a proven plant of the
    same form (a proven line stays proven). Nothing in the line may ever
    have shown the other form."""
    if not form or _depth > 300:
        return False
    rk = ("proven", str(pid), key, form)
    if rk in memo:
        return memo[rk]
    memo[rk] = r = _proven_(app, plants, pid, key, form, memo, _depth)
    return r


def _proven_(app, plants, pid, key, form, memo, _depth):
    k = (str(pid), key)
    if k not in memo:
        memo[k] = _constancy(app, plants, pid, key, memo)
    c = memo[k]
    if c and set(c) != {form}:
        return False
    if sum(c.values()) >= PROOF_NEED:
        return True
    s = plants.get(str(pid)) or plants.get(pid)
    if not _is_selfed(s):
        return False
    anc = plants.get(s["mom"])
    return (_known(anc, key) == form
            and _proven(app, plants, s["mom"], key, form, memo, _depth + 1))


def _pair_icons(*keys):
    """The two forms of each trait as icons for a checklist line (dominant,
    recessive), so it is clear which trait the line is about."""
    out = []
    for k in keys:
        if k:
            out += [(k, _dominant(k), True), (k, _recessive(k), True)]
    return out


def _law_item(app, n, text):
    """The »unlocked with the wizard« line, with the trait(s) it was
    unlocked with as icons (the law may have been claimed with another
    trait than the one the mission counts)."""
    law = bool(getattr(app, f"law{n}_ever_discovered", False))
    keys = []
    try:
        lst = (getattr(app, "law_unlock_traits", None) or {}).get(str(n)) or []
        if lst:
            keys = [k for k in lst[-1] if k in _TRAIT_NAME]
    except Exception:
        keys = []
    if law and keys:
        return (text, law, _pair_icons(*keys))
    return (text, law)


DOM_KEY = "mission_dominance"


def setup_dominance(app):
    k = (getattr(app, "_mission_choice", None) or {}).get(DOM_KEY)
    return {"trait": k if k in _TRAIT_NAME else "flower_color"}


def check_dominance(app):
    """As the »Unlock Laws« wizard counts it: hybrids of crosses whose two
    parents (contrasting forms of a trait) each PROVED first that they breed
    true — selfed, PROOF_NEED offspring all alike. The hybrids of all such
    crosses are pooled; a family showing both forms is set aside. DOM_NEED
    of them in the dominant form, then the law unlocked with the wizard."""
    from collections import Counter
    plants = _all_plants(app)
    law = bool(getattr(app, "law1_ever_discovered", False))
    memo = {}
    # per trait: {family (sorted parent ids): Counter}, and crosses waiting
    # for a parent's proof: {trait: {(pid, form)}}
    fams, waiting = {}, {}
    young = {}       # families whose impurity hasn't shown yet (see _hidden_mixed)
    for s in plants.values():
        if not _is_cross(s):
            continue
        pm, pf = plants.get(s["mom"]), plants.get(s["dad"])
        for key, *_ in TRAITS:
            a, b = _known(pm, key), _known(pf, key)
            if not a or not b or a == b:
                continue
            ok_m = _proven(app, plants, s["mom"], key, a, memo)
            ok_f = _proven(app, plants, s["dad"], key, b, memo)
            if not (ok_m and ok_f):
                w = waiting.setdefault(key, set())
                if not ok_m:
                    w.add((str(s["mom"]), a))
                if not ok_f:
                    w.add((str(s["dad"]), b))
                continue
            v = _known(s, key)
            if v:
                fam = tuple(sorted((str(s["mom"]), str(s["dad"]))))
                fams.setdefault(key, {}).setdefault(fam, Counter())[v] += 1
                if _hidden_mixed(pm, key) or _hidden_mixed(pf, key):
                    young.setdefault(key, set()).add(fam)

    def pooled(key):
        tot, impure = Counter(), []
        for fam, c in (fams.get(key) or {}).items():
            if len(c) > 1:
                impure.append(fam)
            elif fam not in young.get(key, ()):
                tot.update(c)
        return tot, impure

    # the first step: true breeders proven, one of each form of a trait
    proven = {}                     # {trait: {form: [plant ids]}}
    for pid, s in plants.items():
        for key_, *_ in TRAITS:
            f = _known(s, key_)
            if f and _proven(app, plants, pid, key_, f, memo):
                proven.setdefault(key_, {}).setdefault(f, []).append(str(pid))

    def breeders_item(key_):
        got = proven.get(key_) or {}
        if key_ is None:
            return ("True breeders proven, one of each form: 0/2", False)
        forms = (_dominant(key_), _recessive(key_))
        n_ = sum(1 for f in forms if got.get(f))
        have = ", ".join(_form_label(key_, f) for f in forms if got.get(f))
        return (f"True breeders proven, one of each form ({_TRAIT_NAME[key_]}): {n_}/2"
                + (f" \u2014 {have}" if 0 < n_ < 2 else ""), n_ >= 2)

    keys = set(fams) | set(waiting)
    chosen = None
    if getattr(app, "_active_mission", None) == DOM_KEY:
        chosen = (getattr(app, "_active_mission_params", None) or {}).get("trait")
        chosen = chosen if chosen in _TRAIT_NAME else None
    if chosen:
        keys &= {chosen}
    if not keys:
        # (concise: the count and the law; what is missing, Cyril says below)
        best = chosen
        if best is None and proven:
            order = [k_ for k_, *_ in TRAITS]
            best = max(proven, key=lambda k_: (len(proven[k_]), -order.index(k_)))
        items = [breeders_item(best),
                 (f"Hybrids of proven true breeders, all in the dominant form"
                  + (f" ({_TRAIT_NAME[chosen]})" if chosen else "") + f": 0/{DOM_NEED}", False)
                 + ((_pair_icons(chosen),) if chosen else ()),
                 _law_item(app, 1, "Law of Dominance unlocked with the wizard (\u00bbUnlock\u00ab)")]
        bi = items[0]
        if chosen and not (proven.get(chosen) or {}):
            hint = (f"Begin by proving your parents: let a plant of each form of "
                    f"{_TRAIT_NAME[chosen]} pollinate itself and look at its offspring.")
        elif best is not None and bi[1]:
            hint = ("You have a true breeder of each form: now cross them, the pollen of the "
                    "one on an emasculated flower of the other.")
        elif best is not None:
            hint = ("One form is proven. Now prove a plant of the other form: let it pollinate "
                    "itself and look at its offspring.")
        else:
            hint = ("Begin by proving your parents: let a plant of each form pollinate itself "
                    "and look at its offspring.")
        return Progress(False, items, hint)

    def score(key):
        tot, _imp = pooled(key)
        n = sum(tot.values())
        return (n >= DOM_NEED, n, -len(waiting.get(key, ())))
    key = max(keys, key=score)
    tot, impure = pooled(key)
    n = sum(tot.values())
    dom = _dominant(key)
    pure = n > 0 and set(tot) == {dom}
    done = n >= DOM_NEED and pure
    wait = sorted(waiting.get(key, ()))
    # (concise: the count and the law; what is missing, Cyril says below)
    items = [breeders_item(key),
             (f"Hybrids of proven true breeders, all in the dominant form "
              f"({_TRAIT_NAME[key]}): {min(n, DOM_NEED)}/{DOM_NEED}", done, _pair_icons(key)),
             _law_item(app, 1, "Law of Dominance unlocked with the wizard (\u00bbUnlock\u00ab)")]
    set_aside = ""
    yng = sorted(f for f in young.get(key, ()) if f not in impure)
    if yng and not done:
        a, b = yng[0]
        bad = next((x for x in (a, b) if _hidden_mixed(plants.get(x), key)), b)
        set_aside = (f"Fortune's trick: plant {bad} passed its test, yet it is impure \u2014 it "
                     f"carries the other form hidden. The hybrids of plants {a} \u00d7 {b} can't "
                     "count. ")
    if impure and not done:
        fam_ = ", ".join(f"plants {a} \u00d7 {b}" for a, b in impure[:2])
        set_aside = (f"The hybrids of {fam_} show both forms: a parent was not pure after "
                     "all, so that family is set aside. ")
    if done and law:
        hint = ""
    elif wait and not n:
        p, f = wait[0]
        hint = (f"Has plant {p} shown that it breeds true? Let it pollinate itself: {PROOF_NEED} of its "
                f"own offspring{' (its own peas)' if key in SEED_TRAITS else ''}, all "
                f"{_form_label(key, f)}.")
    elif n < DOM_NEED:
        hint = set_aside + f"Raise more hybrids of proven parents: {DOM_NEED} that show the trait."
    elif not pure:
        hint = "Some hybrids show the other form: check which parent did not breed true."
    else:
        hint = ("Now claim it: select one of your hybrids, click \u00bbUnlock\u00ab below the garden "
                "and unlock the Law of Dominance.")
    return Progress(done and law, items, hint)


# ---------------------------------------------------------------------------
# MEDIUM 2 — Three to one (the hidden form returns)
# ---------------------------------------------------------------------------

# The »Unlock Laws« wizard's numbers (the mission needs the law as well)
try:
    from traitinheritanceexplorer import (LAW2_MIN_N as F2_NEED, LAW2_DOM_FRAC_MIN as _L2A,
                                          LAW2_DOM_FRAC_MAX as _L2B)
    F2_REC_RANGE = (round(1.0 - _L2B, 3), round(1.0 - _L2A, 3))
except Exception:
    F2_NEED = 65                 # F2 that showed the trait
    F2_REC_RANGE = (0.204, 0.323)  # share of the recessive form (3 : 1 is 0.25)


def _f1_differs(plants, f1, key):
    """Did the two parents of this hybrid differ in `key`?"""
    gm, gf = plants.get(f1["mom"]), plants.get(f1["dad"])
    a, b = _known(gm, key), _known(gf, key)
    return bool(a and b and a != b)


def _clean_f1(app, plants, f1, key, memo, notes=None):
    """Is this hybrid (F1) from a clean cross for `key`? Its two parents
    show contrasting forms and each PROVED that it breeds true (selfed,
    PROOF_NEED offspring all alike), and their F1 family shows one form
    only. `notes` (dict): why not — "unproven": {(pid, form)},
    "impure": {(a, b)}."""
    from collections import Counter
    if not _is_cross(f1):
        return False
    gm, gf = plants.get(f1["mom"]), plants.get(f1["dad"])
    a, b = _known(gm, key), _known(gf, key)
    if not (a and b and a != b):
        return False
    ok = True
    for pid, form in ((f1["mom"], a), (f1["dad"], b)):
        if not _proven(app, plants, pid, key, form, memo):
            ok = False
            if notes is not None:
                notes.setdefault("unproven", set()).add((str(pid), form, key))
    if ok and (_hidden_mixed(gm, key) or _hidden_mixed(gf, key)):
        ok = False                       # (as the wizard: not yet shown, not counted)
        if notes is not None:
            notes.setdefault("young", set()).add(tuple(sorted((str(f1["mom"]), str(f1["dad"])))))
    fk = ("fam", tuple(sorted((str(f1["mom"]), str(f1["dad"])))), key)
    if fk not in memo:
        c = Counter()
        for s in plants.values():
            if _is_cross(s) and {str(s["mom"]), str(s["dad"])} == set(fk[1]):
                v = _known(s, key)
                if v:
                    c[v] += 1
        memo[fk] = c
    if len(memo[fk]) > 1:
        ok = False
        if notes is not None:
            notes.setdefault("impure", set()).add(fk[1])
    return ok


def _unclean_hint(app, plants, memo, notes):
    """Cyril's word on what keeps a line from counting (None: nothing)."""
    unp = sorted((notes or {}).get("unproven", ()))
    if unp:
        pid, form, key = unp[0]
        c = memo.get((str(pid), key))
        n = sum(c.values()) if c else 0
        return (f"Has the grandparent {pid} shown that it breeds true? Let it pollinate itself: "
                f"{PROOF_NEED} of its own offspring, all {_form_label(key, form)} "
                f"({n} so far). Only then do its grandchildren count.")
    yng = sorted((notes or {}).get("young", ()))
    if yng and not (notes or {}).get("impure"):
        a, b = yng[0]
        bad = next((x for x in (a, b)
                    if any(_hidden_mixed(plants.get(x), k) for k in _LOCUS)), b)
        return (f"Fortune's trick: the grandparent {bad} passed its test, yet it is impure "
                f"\u2014 it carries the other form hidden. The line of plants {a} \u00d7 {b} can't "
                "count.")
    imp = sorted((notes or {}).get("impure", ()))
    if imp:
        a, b = imp[0]
        return (f"The hybrids of plants {a} \u00d7 {b} show both forms: a parent did not breed "
                "true, so that family's grandchildren can't count.")
    return None


def _f2_counts(plants, app=None, memo=None, notes=None):
    """{trait key: Counter} over the F2 of crosses whose two parents
    differed in that trait: the selfed offspring of the hybrids (F1). Plant
    traits from the grandchildren raised that showed them; seed shape and
    colour from every seed the hybrids bore by themselves (they show on the
    pea, as Mendel counted them)."""
    from collections import Counter
    out = {}
    memo = {} if memo is None else memo
    for s in plants.values():
        if not _is_selfed(s):
            continue
        f1 = plants.get(s["mom"])
        if not _is_cross(f1):
            continue
        for key, *_ in TRAITS:
            # (only from a clean line: proven grandparents, a clean F1 family)
            if key in SEED_TRAITS or not _f1_differs(plants, f1, key):
                continue
            if not _clean_f1(app, plants, f1, key, memo, notes):
                continue
            v = _known(s, key)
            if v:
                out.setdefault(key, Counter())[v] += 1
    try:
        store = _pod_seeds(app) if app else {}
    except Exception:
        store = {}
    for m, recs in store.items():
        f1 = plants.get(str(m))
        if not _is_cross(f1):
            continue
        for key in SEED_TRAITS:
            if not _f1_differs(plants, f1, key):
                continue
            if not _clean_f1(app, plants, f1, key, memo, notes):
                continue
            for r in recs or []:
                d = r.get("donor")
                if d not in (None, "") and str(d) != str(m):
                    continue                     # crossed again: not the F2
                v = _norm(r.get(key))
                if v:
                    out.setdefault(key, Counter())[v] += 1
    return out


def check_three_to_one(app):
    plants = _all_plants(app)
    memo, notes = {}, {}
    counts = _f2_counts(plants, app, memo, notes)
    n_f1 = sum(1 for s in plants.values() if _is_cross(s))
    why = _unclean_hint(app, plants, memo, notes)
    if not counts:
        n_f2 = sum(1 for s in plants.values()
                   if _is_selfed(s) and _is_cross(plants.get(s["mom"])))
        items = [(f"Grandchildren (F2) of clean lines showing the trait: 0/{F2_NEED}", False),
                 ("Both forms are back, about three to one", False),
                 _law_item(app, 2, "Law of Segregation unlocked with the wizard (\u00bbUnlock\u00ab)")]
        hint = (why if why else
                "Wait until the grandchildren show the trait." if n_f2 else
                "Harvest the seeds of the young hybrids and sow them." if n_f1 else
                "Begin by proving two plants of contrasting forms breed true, e.g. purple "
                "and white: let each pollinate itself first.")
        return Progress(False, items, hint)

    def score(item):
        key, c = item
        tot = sum(c.values())
        rec = c.get(_recessive(key), 0) / tot if tot else 0
        ok = tot >= F2_NEED and F2_REC_RANGE[0] <= rec <= F2_REC_RANGE[1]
        return (ok, min(tot, F2_NEED), tot)
    key, c = max(counts.items(), key=score)
    tot = sum(c.values())
    rec = c.get(_recessive(key), 0)
    share = rec / tot if tot else 0
    ok_ratio = F2_REC_RANGE[0] <= share <= F2_REC_RANGE[1]
    done = tot >= F2_NEED and ok_ratio
    law = bool(getattr(app, "law2_ever_discovered", False))
    # every trait under investigation on a line of its own (several may be
    # studied at once; the first to get there counts), the leading one first
    items = []
    for k2, c2 in sorted(counts.items(), key=score, reverse=True):
        t2 = sum(c2.values())
        r2 = c2.get(_recessive(k2), 0)
        ok2 = t2 >= F2_NEED and F2_REC_RANGE[0] <= (r2 / t2 if t2 else 0) <= F2_REC_RANGE[1]
        rt2 = f"{(t2 - r2) / r2:.2f} : 1" if r2 else f"no {_recessive(k2)} yet"
        items.append((f"{_TRAIT_NAME[k2].capitalize()}: {min(t2, F2_NEED)}/{F2_NEED} "
                      f"grandchildren (F2) of clean lines, both forms back about 3 : 1 "
                      f"(now {rt2})", ok2, _pair_icons(k2)))
    items.append(_law_item(app, 2, "Law of Segregation unlocked with the wizard (\u00bbUnlock\u00ab)"))
    hint = "" if (done and law) else (
        (why or f"Raise more grandchildren: {F2_NEED} that show their {_TRAIT_NAME[key]}.")
        if tot < F2_NEED else
        "The ratio is still far from 3 : 1: raise more plants, the numbers even out."
        if not done else
        "Now claim it: select one of the hybrids (or a grandchild), click \u00bbUnlock\u00ab below the "
        "garden and unlock the Law of Segregation.")
    return Progress(done and law, items, hint)


# ---------------------------------------------------------------------------
# MEDIUM 3 — The test cross
# ---------------------------------------------------------------------------

TEST_NEED = 12
TEST_REC_RANGE = (0.3, 0.7)        # 1 : 1 is 0.5


def _test_hybrid(plants, s, key):
    """Is `s` a hybrid for `key` as the Test Cross counts it: grown from a
    cross of the two forms, and showing the dominant one?"""
    if not _is_cross(s) or _known(s, key) != _dominant(key):
        return False
    gm, gf = plants.get(s["mom"]), plants.get(s["dad"])
    return {_known(gm, key), _known(gf, key)} == {_dominant(key), _recessive(key)}


def _test_pairs(plants, m, f):
    """[(trait, hybrid id, other id)] — the traits for which the cross of
    m and f is a test cross (a hybrid × a plant of the recessive form)."""
    out = []
    pm, pf = plants.get(str(m)), plants.get(str(f))
    for key, *_ in TRAITS:
        for hyb, other in ((pm, pf), (pf, pm)):
            if hyb and other and _test_hybrid(plants, hyb, key) \
                    and _known(other, key) == _recessive(key):
                out.append((key, str(hyb["id"]), str(other["id"])))
                break
    return out


def _test_pollinated(plants):
    """Test crosses made but not harvested yet: {trait: (hybrid, other)},
    from the pollen put on the flowers of the plants growing now."""
    out = {}
    for pid, s in plants.items():
        p = s.get("_plant")
        if p is None:
            continue
        for f in list(getattr(p, "flowers", None) or []):
            for d in (f.get("pollen") or []) if isinstance(f, dict) else []:
                if d.get("weevil"):
                    continue
                dn = d.get("donor_id")
                if not _crossed(pid, dn):
                    continue
                for key, h, o in _test_pairs(plants, pid, dn):
                    out.setdefault(key, (h, o))
    return out


TESTX_KEY = "mission_test_cross"


def _testx_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == TESTX_KEY:
            app._active_mission_params = par
    return par


def check_test_cross(app):
    """A hybrid (grown from a cross of contrasting parents, showing the
    dominant form) crossed with a plant of the recessive form: about half
    of the offspring show the recessive form. Then Abbot Cyril's three
    questions."""
    plants, fam = _cross_families(app)
    from collections import Counter
    pooled, pairs_of = {}, {}
    started = set()          # test crosses made for a trait, offspring or not yet
    for (m, f), traits in fam.items():
        for key, h, o in _test_pairs(plants, m, f):
            started.add(key)
            c = traits.get(key)
            if not c:
                continue
            pooled.setdefault(key, Counter()).update(c)
            pairs_of.setdefault(key, (h, o))
    pollinated = _test_pollinated(plants)
    started.update(pollinated)
    if not pooled:
        n_f1 = sum(1 for s in plants.values() if _is_cross(s))
        crossed = bool(pollinated)
        if crossed:
            key_, (h_, o_) = next(iter(pollinated.items()))
        items = [("Raise a hybrid: a plant grown from a cross of two contrasting plants", n_f1 > 0),
                 (("Cross it with a plant of the recessive form"
                   + (f" (plants {h_} \u00d7 {o_}, {_TRAIT_NAME[key_]})" if crossed else
                      " (e.g. white flowers)")), crossed),
                 (f"Raise {TEST_NEED} offspring until the trait shows", False),
                 ("About half of them show the recessive form", False),
                 ("Abbot Cyril's three questions answered", False)]
        hint = ("Harvest the crossed pod once it is ripe (seed shape or colour show on the "
                "peas), or sow its seeds and raise the offspring." if crossed else
                "Cross one of your hybrids with a recessive plant, and raise the offspring."
                if n_f1 else "First raise hybrids: cross two true-breeding plants of "
                             "contrasting forms.")
        return Progress(False, items, hint)

    def score(item):
        key, c = item
        tot = sum(c.values())
        share = c.get(_recessive(key), 0) / tot if tot else 0
        ok = tot >= TEST_NEED and TEST_REC_RANGE[0] <= share <= TEST_REC_RANGE[1]
        return (ok, min(tot, TEST_NEED), tot)
    par = _testx_params(app)
    pk_ = par.get("quiz_trait_picked")
    # (the trait the player chose for Cyril's questions leads; else the best)
    key, c = (pk_, pooled[pk_]) if pk_ in pooled else max(pooled.items(), key=score)
    tot = sum(c.values())
    rec = c.get(_recessive(key), 0)
    share = rec / tot if tot else 0
    data_ok = tot >= TEST_NEED and TEST_REC_RANGE[0] <= share <= TEST_REC_RANGE[1]
    answered = bool(par.get("quiz_ok"))
    # every trait whose test cross is complete: Cyril's questions are about
    # one of them, the player's choice when there are several (see
    # open_testx_quiz). Until answered, it may still change.
    qual = [k_ for k_, c_ in pooled.items() if score((k_, c_))[0]]
    if not answered:
        par["quiz_pairs"] = {k_: list(pairs_of[k_]) for k_ in qual}
        # (a trait crossed for but with no offspring showing it yet counts
        # too: 0/12, e.g. flower colour while its peas are still unsown)
        par["quiz_pending"] = {
            k_: f"{min(sum((pooled.get(k_) or {}).values()), TEST_NEED)}/{TEST_NEED} offspring"
            for k_ in started if k_ not in qual}
        cur_ = (par.get("quiz_set") or {}).get("key")
        if qual and cur_ not in qual:
            pick_ = par.get("quiz_trait_picked")
            k_ = pick_ if pick_ in qual else key if key in qual else qual[0]
            h_, o_ = pairs_of[k_]
            par["quiz_set"] = {"key": k_, "hyb": h_, "other": o_}
        elif not qual:
            par.pop("quiz_set", None)
    answered = bool(par.get("quiz_ok"))
    h, o = pairs_of[key]
    items = [(f"Hybrid crossed with a recessive plant (plants {h} \u00d7 {o})", True),
             (f"Offspring showing their {_TRAIT_NAME[key]}: {min(tot, TEST_NEED)}/{TEST_NEED}  "
              f"({_counts_line(c)})", tot >= TEST_NEED),
             (f"About half show the recessive form (now {round(share * 100)} %)", data_ok),
             ("Abbot Cyril's three questions answered", answered)]
    # other traits under way at the same time (any one of them may do)
    for k2, c2 in sorted(pooled.items(), key=lambda kv: -sum(kv[1].values())):
        if k2 == key:
            continue
        t2 = sum(c2.values())
        sh2 = round(100 * c2.get(_recessive(k2), 0) / t2) if t2 else 0
        items.append((f"Also under way, {_TRAIT_NAME[k2]}: {min(t2, TEST_NEED)}/{TEST_NEED} "
                      f"offspring, {sh2} % recessive", None, _pair_icons(k2)))
    if data_ok and answered:
        hint = ""
    elif data_ok:
        hint = "Abbot Cyril has three questions for you about your test cross."
        if (getattr(app, "_active_mission", None) == TESTX_KEY
                and not getattr(app, "fast_forward", False)):
            import time as _t
            w = getattr(app, "_testx_q_win", None)
            try:
                is_open = w is not None and w.winfo_exists()
            except Exception:
                is_open = False
            if (not is_open and _t.time() - float(getattr(app, "_testx_q_closed", 0) or 0)
                    > _q_wait(app, "testx", 45)):
                try:
                    app.root.after(600, lambda: open_testx_quiz(app))
                except Exception:
                    pass
    else:
        hint = (f"Raise more offspring: {TEST_NEED} that show the trait." if tot < TEST_NEED
                else "Still far from half and half: raise more plants.")
    return Progress(data_ok and answered, items, hint)


def _testx_questions(app):
    """»For which trait was your hybrid a hybrid?«, »which form did the
    plant you crossed it with show?«, »what did their offspring show?«"""
    q = _testx_params(app).get("quiz_set") or {}
    k = q.get("key")
    if not k:
        return []
    h, o = q.get("hyb"), q.get("other")
    plants, fam = _cross_families(app)
    from collections import Counter
    c = Counter()
    for (m, f), traits in fam.items():
        if any(kk == k for kk, *_x in _test_pairs(plants, m, f)):
            c.update(traits.get(k) or {})
    nd, nr = c.get(_dominant(k), 0), c.get(_recessive(k), 0)
    tot = nd + nr
    share = nr / tot if tot else 0
    right3 = ("all_dom" if nr == 0 else "all_rec" if nd == 0
              else "half" if TEST_REC_RANGE[0] <= share <= TEST_REC_RANGE[1]
              else "three" if share < TEST_REC_RANGE[0] else "more_rec")
    dom, rec = _dominant(k), _recessive(k)
    unit = "peas" if k in SEED_TRAITS else "plants"
    return [
        (f"Your hybrid plant {h}: for which trait was it a hybrid?",
         [(t, [("ik", (t, d_)), ("ik", (t, r_))], name) for t, name, d_, r_ in TRAITS], k),
        (f"And plant {o}, the plant you crossed it with: which form did it show?",
         [(f"{t}:{r_}", [("ik", (t, r_))], r_) for t, _n, _d, r_ in TRAITS], f"{k}:{rec}"),
        (f"What did the {unit} of this cross show?",
         [("all_dom", [("i", dom), ("t", "all")], f"all {dom}"),
          ("three", [("i", dom), ("t", "3 : 1"), ("i", rec)], "about three to one"),
          ("half", [("i", dom), ("t", "1 : 1"), ("i", rec)], "about half and half"),
          ("all_rec", [("i", rec), ("t", "all")], f"all {rec}")], right3),
    ]


def testx_quiz_pending(app):
    if getattr(app, "_active_mission", None) != TESTX_KEY:
        return False
    par = _testx_params(app)
    return bool(par.get("quiz_set")) and not par.get("quiz_ok")


def open_testx_quiz(app):
    """The Test Cross: Cyril asks what was done and what came of it. With
    more than one trait's test cross complete, the player first says which
    one the questions shall be about."""
    if not testx_quiz_pending(app):
        return None
    par = _testx_params(app)
    pairs = par.get("quiz_pairs") or {}
    pending = par.get("quiz_pending") or {}
    # several traits complete, or one complete and another still under way:
    # the player chooses (or waits for the other)
    if ((len(pairs) > 1 or (pairs and pending))
            and par.get("quiz_trait_picked") not in pairs):
        return _open_testx_trait_choice(app, pairs, pending)
    k = (par.get("quiz_set") or {}).get("key")
    return _open_cyril_quiz(
        app, "testx", k, lambda: _testx_questions(app), lambda: _testx_params(app),
        "Your test cross, Gregor! Three questions.",
        "Tell me what you did and what came of it. The TIE shows the hybrid's family and "
        "the offspring of the cross. Answer all three rightly, and the mission is yours.")


def _open_testx_trait_choice(app, pairs, pending=None):
    """»Which of your test crosses shall we talk about?« — one button for
    each trait whose test cross is complete; the ones still under way shown
    faint, to wait for."""
    def _set(par, k):
        h, o = (pairs.get(k) or [None, None])[:2]
        par["quiz_set"] = {"key": k, "hyb": h, "other": o}
    return _open_quiz_trait_choice(
        app, "testx", _testx_params, list(pairs), _set, lambda: open_testx_quiz(app),
        "Your test cross, Gregor!",
        {k: f"plants {(pairs.get(k) or ['?', '?'])[0]} \u00d7 {(pairs.get(k) or ['?', '?'])[1]}"
         for k in pairs}, pending=pending)


def _open_quiz_trait_choice(app, name, par_fn, keys, set_fn, reopen, title, captions=None,
                            pending=None):
    """Before Abbot Cyril's questions, when the player's results are
    complete for more than one trait: »Which one shall we talk about?«
    One card per trait; the choice is kept (par["quiz_trait_picked"])."""
    old = getattr(app, f"_{name}_q_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    import time as _t
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    setattr(app, f"_{name}_q_win", win)
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text=title, font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK).pack(anchor="w")
    pending = {k: v for k, v in (pending or {}).items() if k not in keys}
    tk.Label(outer, text=(("Your results are complete for more than one trait. Which "
                           "one shall we talk about?") if len(keys) > 1 else
                          (f"Your {_TRAIT_NAME.get(keys[0], keys[0])} results are complete. "
                           "Shall we talk about them now? If you would rather go on with "
                           "another trait still under way, wait for it.")),
             font=("Segoe UI", 14), bg=bg, fg=INK, wraplength=560, justify="left"
             ).pack(anchor="w", pady=(6, 12))
    row = tk.Frame(outer, bg=bg)
    row.pack(anchor="w")

    def _close():
        setattr(app, f"_{name}_q_closed", _t.time())
        setattr(app, f"_{name}_q_wait", 45)
        try:
            win.destroy()
        except Exception:
            pass

    def _pick(k):
        par = par_fn(app)
        if par.get("quiz_trait_picked") != k:
            par.pop("quiz_draft", None)          # (answers for another trait go)
            par.pop("quiz_stage", None)
        par["quiz_trait_picked"] = k
        set_fn(par, k)
        try:
            win.destroy()
        except Exception:
            pass
        try:
            app.root.after(150, reopen)
        except Exception:
            pass
    order = [t for t, *_r in TRAITS]
    for k in sorted(keys, key=lambda t: order.index(t) if t in order else 99):
        card = tk.Frame(row, bg=CARD, highlightthickness=1, highlightbackground="#d8ccb0",
                        padx=12, pady=8, cursor="hand2")
        card.pack(side="left", padx=(0, 10))
        pics = tk.Frame(card, bg=CARD)
        pics.pack()
        for f_ in (_dominant(k), _recessive(k)):
            try:
                _photo_label(pics, _trait_pil(k, f_, 34), CARD).pack(side="left", padx=2)
            except Exception:
                pass
        tk.Label(card, text=_TRAIT_NAME.get(k, k).capitalize(), font=("Segoe UI", 13, "bold"),
                 bg=CARD, fg=INK).pack()
        if (captions or {}).get(k):
            tk.Label(card, text=captions[k], font=("Segoe UI", 11), bg=CARD,
                     fg=MUTED).pack()
        for w_ in [card, pics] + list(card.winfo_children()) + list(pics.winfo_children()):
            _click(app, w_, lambda e=None, k=k: _pick(k))
    # traits still under way: faint, not to choose yet
    for k in sorted(pending, key=lambda t: order.index(t) if t in order else 99):
        card = tk.Frame(row, bg=bg, highlightthickness=1, highlightbackground="#e2d9c4",
                        padx=12, pady=8)
        card.pack(side="left", padx=(0, 10))
        pics = tk.Frame(card, bg=bg)
        pics.pack()
        for f_ in (_dominant(k), _recessive(k)):
            try:
                im_ = _trait_pil(k, f_, 34)
                if im_ is not None:
                    a_ = im_.getchannel("A").point(lambda v: int(v * 0.35))
                    im_ = im_.copy()
                    im_.putalpha(a_)
                _photo_label(pics, im_, bg).pack(side="left", padx=2)
            except Exception:
                pass
        tk.Label(card, text=_TRAIT_NAME.get(k, k).capitalize(), font=("Segoe UI", 13, "bold"),
                 bg=bg, fg=MUTED).pack()
        tk.Label(card, text=f"still under way: {pending[k]}", font=("Segoe UI", 11, "italic"),
                 bg=bg, fg=MUTED).pack()
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(14, 0))
    later = tk.Label(bar, text=("Wait for it" if pending and len(keys) == 1 else "Later"),
                     font=("Segoe UI", 14), bg="#e8e0cf", fg=INK,
                     padx=14, pady=5, cursor="hand2")
    later.pack(side="right")
    _click(app, later, _close)
    win.protocol("WM_DELETE_WINDOW", _close)
    try:
        win.update_idletasks()
        ww, wh = win.winfo_reqwidth(), win.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - ww) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - wh) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    win.deiconify()
    return win


# ---------------------------------------------------------------------------
# HARD — Mendel's numbers: a close 3 : 1 over many plants
# ---------------------------------------------------------------------------

CLOSE_NEED = 101                 # more than 100
CLOSE_RANGE = (2.9, 3.1)


def check_close_ratio(app):
    plants = _all_plants(app)
    counts = _f2_counts(plants, app)
    if not counts:
        return Progress(False, [
            ("Cross two true-breeding lines and let their hybrids pollinate themselves", False),
            (f"More than {CLOSE_NEED - 1} grandchildren (F2) counted for one trait", False),
            (f"Their ratio between {CLOSE_RANGE[0]:.1f} : 1 and {CLOSE_RANGE[1]:.1f} : 1", False),
        ], "Seed shape and colour count on every pea the hybrids bear: the quickest way "
           "to large numbers.")

    def ratio(c, key):
        rec = c.get(_recessive(key), 0)
        return (sum(c.values()) - rec) / rec if rec else None

    def score(item):
        key, c = item
        tot = sum(c.values())
        r = ratio(c, key)
        ok = tot >= CLOSE_NEED and r is not None and CLOSE_RANGE[0] <= r <= CLOSE_RANGE[1]
        return (ok, min(tot, CLOSE_NEED), -abs((r or 0) - 3))
    key, c = max(counts.items(), key=score)
    tot = sum(c.values())
    r = ratio(c, key)
    ok_r = r is not None and CLOSE_RANGE[0] <= r <= CLOSE_RANGE[1]
    done = tot >= CLOSE_NEED and ok_r
    rtxt = f"{r:.2f} : 1" if r is not None else "no recessive form yet"
    items = [("Hybrids selfed, grandchildren counted", True)]
    # each trait counted on a line of its own, the closest first
    for k2, c2 in sorted(counts.items(), key=score, reverse=True):
        t2 = sum(c2.values())
        r2 = ratio(c2, k2)
        ok2 = t2 >= CLOSE_NEED and r2 is not None and CLOSE_RANGE[0] <= r2 <= CLOSE_RANGE[1]
        rt2 = f"{r2:.2f} : 1" if r2 is not None else f"no {_recessive(k2)} yet"
        items.append((f"{_TRAIT_NAME[k2].capitalize()}: {t2} counted (more than "
                      f"{CLOSE_NEED - 1} needed), ratio {rt2} (between {CLOSE_RANGE[0]:.1f} and "
                      f"{CLOSE_RANGE[1]:.1f})", ok2, _pair_icons(k2)))
    hint = "" if done else (
        "Count more: the more plants, the closer the numbers come to 3 : 1." if tot < CLOSE_NEED
        else f"{rtxt} is not close enough yet: keep counting, chance evens out.")
    return Progress(done, items, hint)


# ---------------------------------------------------------------------------
# HARD 1 — True to type (a random combination of three traits)
# ---------------------------------------------------------------------------

TRUE_NEED = 8


def setup_true_to_type(app):
    import random
    keys = random.sample([k for k, *_ in TRAITS], 3)
    order = [k for k, *_ in TRAITS]
    keys.sort(key=order.index)
    target = []
    for k in keys:
        _k, _n, dom, rec = next(t for t in TRAITS if t[0] == k)
        target.append([k, random.choice([dom, rec])])
    # at least one dominant form: those take the real work (a true-breeding line)
    if all(f == _recessive(k) for k, f in target):
        target[0][1] = _dominant(target[0][0])
    return {"target": target}


def _targets(app):
    p = getattr(app, "_active_mission_params", None) or {}
    return [(k, f) for k, f in (p.get("target") or [])]


def _target_text(target):
    return ", ".join(_form_label(k, f) for k, f in target)


def check_true_to_type(app):
    target = _targets(app)
    if not target:
        return Progress(False, [("Accept the mission to receive your three traits", False)], "")
    plants = _all_plants(app)
    kids = _selfed_children(plants)

    def has_all(s):
        return all(_known(s, k) == f for k, f in target)

    def all_known(s):
        return all(_known(s, k) for k, _f in target)

    cands = [pid for pid, s in plants.items() if has_all(s)]
    best = None
    for pid in cands:
        ch = [k for k in kids.get(pid, []) if all_known(k)]
        good = sum(1 for k in ch if has_all(k))
        bad = len(ch) - good
        score = (bad == 0 and good >= TRUE_NEED, bad == 0, min(good, TRUE_NEED), -bad)
        if best is None or score > best[0]:
            best = (score, pid, good, bad)
    items = [(f"A plant with {_target_text(target)}", bool(cands))]
    if best is None:
        items += [(f"{TRUE_NEED} of its selfed offspring showing all three traits", False),
                  ("Every one of them like their parent", False)]
        hint = ("Cross plants that together have all three traits, then select among their "
                "offspring and grandchildren. Recessive forms breed true at once; a dominant "
                "form only when its seeds never bring up the other form.")
        return Progress(False, items, hint)
    _s, pid, good, bad = best
    done = bad == 0 and good >= TRUE_NEED
    items += [(f"Plant {pid}: {min(good + bad, TRUE_NEED)}/{TRUE_NEED} selfed offspring showing all "
               f"three traits", good + bad >= TRUE_NEED),
              ("Every one of them like their parent" + (f" ({bad} differ)" if bad else ""), done)]
    hint = "" if done else (
        f"Plant {pid} still carries a hidden form: some of its offspring differ. Take the seeds "
        "of one of its offspring that looks right and test that one." if bad else
        "Raise more of its selfed offspring until all three traits show.")
    return Progress(done, items, hint)


# ---------------------------------------------------------------------------
# HARD 2 — Keep the Hybrid Alive
# ---------------------------------------------------------------------------
# A cross of the two forms gives a hybrid (F1). Left to themselves, its
# selfed descendants turn true-breeding: in the n-th generation Mendel's
# 2^n - 1 : 2 : 2^n - 1, so by the F6 only one plant in 32 is a hybrid.
# Here the player keeps one going: each generation, a plant of the
# dominant form whose own offspring (or own peas) show the recessive form
# is a hybrid — its seeds make the next generation. Needed: a hybrid of
# the F6, proven by its own offspring. (A hybrid from a selfed seed can
# only come from a hybrid mother, so the whole line up to it was hybrid.)

HYB_NEED = 6                     # the generation to reach (F6)
HYB_KEY = "mission_hybrid_alive"


def _hyb_lines(app):
    """{trait: {"hyb": {gen: [ids]}, "tested": {gen: (n hybrid, n true)},
    "top": (gen, id), "open": [ids]}} for the selfed lines that start
    from a cross of the trait's two forms."""
    from collections import Counter
    plants = _all_plants(app)
    kids = _selfed_children(plants)
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    memo = {}
    roots = {}                   # pid -> its line's F1 (a cross)

    def root(pid, depth=0):
        if pid in roots:
            return roots[pid]
        s = plants.get(pid)
        r = None
        if s is not None and depth < 60:
            if _is_cross(s):
                r = pid
            elif _is_selfed(s):
                r = root(s["mom"], depth + 1)
        roots[pid] = r
        return r

    def judged(pid, key):
        """"hyb", "pure", "open" (some offspring, all dominant) or None."""
        c = Counter()
        if key in SEED_TRAITS:
            for r in store.get(str(pid)) or []:
                d = r.get("donor")
                if d not in (None, "") and str(d) != str(pid):
                    continue                     # (crossed: not its own)
                v = _norm(r.get(key))
                if v:
                    c[v] += 1
            need = OTO_PURE_SEEDS
        else:
            for k_ in kids.get(str(pid), []):
                v = _known(k_, key)
                if v:
                    c[v] += 1
            need = OTO_PURE_PLANTS
        n = sum(c.values())
        if c.get(_recessive(key)):
            return "hyb"
        if n >= need:
            return "pure"
        return "open" if n else None

    out = {}
    for key, *_ in TRAITS:
        dom = _dominant(key)
        hyb, status = {}, {}
        for pid, s in plants.items():
            r = root(pid)
            if r is None or not _test_hybrid(plants, plants[r], key):
                continue
            g = _filial(plants, pid, memo)
            if not g or _known(s, key) != dom:
                continue
            st = "hyb" if g == 1 else judged(pid, key)
            status[pid] = (g, st)
            if st == "hyb":
                hyb[pid] = g
        if not status:
            continue
        # the mothers of hybrids were hybrids too (a selfed hybrid needs one)
        for pid in list(hyb):
            cur = plants[pid]
            while _is_selfed(cur) and cur["mom"] in plants:
                m = cur["mom"]
                if m not in hyb:
                    hyb[m] = _filial(plants, m, memo)
                cur = plants[m]
        by_gen = {}
        for pid, g in hyb.items():
            if g:
                by_gen.setdefault(g, []).append(pid)
        # tested siblings: dominant offspring of a hybrid, judged by theirs
        tested = {}
        for pid, (g, st) in status.items():
            s = plants[pid]
            if g < 2 or not _is_selfed(s) or s["mom"] not in hyb:
                continue
            nh, np_ = tested.get(g, (0, 0))
            if st == "hyb" or pid in hyb:
                nh += 1
            elif st == "pure":
                np_ += 1
            tested[g] = (nh, np_)
        top = max(((g, pid) for pid, g in hyb.items() if g), default=(0, None),
                  key=lambda t: (t[0], -int(t[1]) if str(t[1]).isdigit() else 0))
        opn = [pid for pid, (g, st) in status.items()
               if st in (None, "open") and plants[pid].get("mom") == top[1]]
        out[key] = {"hyb": by_gen, "tested": tested, "top": top, "open": opn}
    return out


def check_hybrid_alive(app):
    lines = _hyb_lines(app)
    if not lines:
        items = [("A cross of a trait's two forms: its seeds are the hybrids (F1)", False)]
        items += [(f"F{g}: a hybrid, proven by its own offspring", False)
                  for g in range(2, HYB_NEED + 1)]
        return Progress(False, items,
                        "Cross a purple-flowered plant with a white-flowered one (or the two "
                        "forms of any other trait): its seeds grow into the hybrids.")

    def score(item):
        _k, e = item
        return (e["top"][0], sum(sum(v) for v in e["tested"].values()))
    key, e = max(lines.items(), key=score)
    dom, rec = _dominant(key), _recessive(key)
    top_g, top_id = e["top"]
    items = [(f"A cross of {dom} and {rec}: its seeds are the hybrids (F1)", True,
              [(key, dom, True), (key, rec, True)])]
    for g in range(2, HYB_NEED + 1):
        ids = sorted(e["hyb"].get(g, []), key=lambda x: int(x) if str(x).isdigit() else 0)
        nh, np_ = e["tested"].get(g, (0, 0))
        tested = ""
        if nh or np_:
            tested = (f"  (tested: {nh} hybrid{'s' if nh != 1 else ''}, "
                      f"{np_} true-breeding)")
        txt = (f"F{g}: hybrid plant {ids[0]}" if ids else f"F{g}: no hybrid proven yet") + tested
        items.append((txt, bool(ids), [(key, dom, bool(ids))]))
    done = top_g >= HYB_NEED
    if done:
        hint = ""
    elif top_id is None:
        hint = "Sow the hybrids' (F1) own seeds: the F2."
    else:
        nxt = top_g + 1
        tell = ("its own peas tell at once" if key in SEED_TRAITS
                else "its offspring, once grown, tell")
        hint = (f"Sow several {dom} plants from the own seeds of hybrid plant {top_id} "
                f"(F{top_g}): only about 2 in 3 of them are hybrids. One whose own offspring "
                f"show {rec} is the hybrid of the F{nxt}: {tell}.")
        if e["open"]:
            hint += " Waiting for the offspring of " + ", ".join(
                f"plant {x}" for x in sorted(e["open"])[:6]) + "."
    return Progress(done, items, hint)


# ---------------------------------------------------------------------------
# HARD 3 — Two traits at once (9 : 3 : 3 : 1)
# ---------------------------------------------------------------------------

try:
    from traitinheritanceexplorer import LAW3_MIN_N as DI_NEED, LAW3_CHI2_MAX as DI_CHI2_MAX
except Exception:
    DI_NEED, DI_CHI2_MAX = 80, 4.0   # (the »Unlock Laws« wizard's numbers)


# trait pairs whose genes lie close on one chromosome (Le-V, R-Gp): they
# don't assort independently, so they can't show 9:3:3:1 (the TIE's law
# test skips them too)
_LINKED_TRAITS = ({"plant_height", "pod_shape"}, {"seed_shape", "pod_color"})


def check_dihybrid(app):
    from collections import Counter
    plants = _all_plants(app)
    best = None
    pairs = {}
    memo, notes = {}, {}
    for s in plants.values():
        if not _is_selfed(s):
            continue
        f1 = plants.get(s["mom"])
        if not _is_cross(f1):
            continue
        gm, gf = plants.get(f1["mom"]), plants.get(f1["dad"])
        diff = [k for k, *_ in TRAITS
                if _known(gm, k) and _known(gf, k) and _known(gm, k) != _known(gf, k)]
        for i in range(len(diff)):
            for j in range(i + 1, len(diff)):
                k1, k2 = diff[i], diff[j]
                if k1 in SEED_TRAITS and k2 in SEED_TRAITS:
                    continue            # counted on the peas themselves, below
                if {k1, k2} in _LINKED_TRAITS:
                    continue            # (linked genes: no 9:3:3:1, as in the TIE)
                # (only from a clean line for both traits)
                if not (_clean_f1(app, plants, f1, k1, memo, notes)
                        and _clean_f1(app, plants, f1, k2, memo, notes)):
                    continue
                v1, v2 = _known(s, k1), _known(s, k2)
                if v1 and v2:
                    pairs.setdefault((k1, k2), Counter())[
                        (v1 == _dominant(k1), v2 == _dominant(k2))] += 1
    # seed shape with seed colour: every pea the hybrids bore by themselves
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    k1, k2 = "seed_shape", "seed_color"
    for m, recs in store.items():
        f1 = plants.get(str(m))
        if not _is_cross(f1) or not (_f1_differs(plants, f1, k1) and _f1_differs(plants, f1, k2)):
            continue
        if not (_clean_f1(app, plants, f1, k1, memo, notes)
                and _clean_f1(app, plants, f1, k2, memo, notes)):
            continue
        for r in recs or []:
            d = r.get("donor")
            if d not in (None, "") and str(d) != str(m):
                continue
            v1, v2 = _norm(r.get(k1)), _norm(r.get(k2))
            if v1 and v2:
                pairs.setdefault((k1, k2), Counter())[
                    (v1 == _dominant(k1), v2 == _dominant(k2))] += 1
    for (k1, k2), c in pairs.items():
        n = sum(c.values())
        exp = {(True, True): 9 / 16, (True, False): 3 / 16, (False, True): 3 / 16,
               (False, False): 1 / 16}
        chi2 = sum((c.get(cl, 0) - n * p) ** 2 / (n * p) for cl, p in exp.items()) if n else 99
        ok = n >= DI_NEED and all(c.get(cl, 0) for cl in exp) and chi2 <= DI_CHI2_MAX
        score = (ok, min(n, DI_NEED), -chi2)
        if best is None or score > best[0]:
            best = (score, k1, k2, c, n, chi2)
    law = bool(getattr(app, "law3_ever_discovered", False))
    if best is None:
        items = [(f"Grandchildren (F2) of clean lines showing both traits: 0/{DI_NEED}", False),
                 ("All four combinations, about 9 : 3 : 3 : 1", False),
                 _law_item(app, 3, "Law of Independent Assortment unlocked with the wizard (\u00bbUnlock\u00ab)")]
        why = _unclean_hint(app, plants, memo, notes)
        return Progress(False, items, why or (
            "Round yellow × wrinkled green is Mendel's own pair: first let each pollinate "
            "itself to prove it breeds true; seed traits show on the peas."))
    (ok, _g, _c), k1, k2, c, n, chi2 = best
    d1, r1, d2, r2 = _dominant(k1), _recessive(k1), _dominant(k2), _recessive(k2)
    classes = " : ".join(str(c.get(cl, 0)) for cl in ((True, True), (True, False),
                                                       (False, True), (False, False)))
    items = [(f"Grandchildren (F2) of clean lines showing {_TRAIT_NAME[k1]} and "
              f"{_TRAIT_NAME[k2]}: {min(n, DI_NEED)}/{DI_NEED}", n >= DI_NEED),
             (f"{d1}+{d2} : {d1}+{r2} : {r1}+{d2} : {r1}+{r2} = {classes}  "
              f"(close to 9 : 3 : 3 : 1? {'yes' if chi2 <= DI_CHI2_MAX else 'not yet'})", ok,
              _pair_icons(k1, k2)),
             _law_item(app, 3, "Law of Independent Assortment unlocked with the wizard (\u00bbUnlock\u00ab)")]
    hint = "" if (ok and law) else (
        f"Raise more grandchildren: {DI_NEED} that show both traits." if n < DI_NEED else
        "Not close to 9 : 3 : 3 : 1 yet: raise more plants." if not ok else
        "Now claim it: select one of the hybrids (or a grandchild), click \u00bbUnlock\u00ab below the "
        "garden and unlock the Law of Independent Assortment.")
    return Progress(ok and law, items, hint)


# ---------------------------------------------------------------------------
# HARD (opens with the hard missions, after the Law of Segregation) —
# One in three breeds true (1 : 2 : 1)
# ---------------------------------------------------------------------------
# The F2 plants that show the dominant form look alike, but one in three
# carries only the dominant element (AA) and two in three are hybrids (Aa):
# let each pollinate itself — a plant whose own offspring show even one
# recessive form is a hybrid; one whose offspring all show the dominant
# form (Mendel took ten seeds) breeds true. Mendel: of 565 round plants
# 193 bred true, of 519 yellow ones 166: "2 to 1".

OTO_KEY = "mission_one_two_one"
OTO_NEED = 9                     # dominant F2 plants tested
OTO_PURE_SEEDS = 10              # own peas, all of the dominant form (Mendel's ten)
OTO_PURE_PLANTS = 10             # or own offspring raised, for the other traits (Mendel's ten)


def _oto_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == OTO_KEY:
            app._active_mission_params = par
    return par


def setup_one_two_one(app):
    return {}


def _oto_tests(app):
    """{trait: {"pure": [ids], "hyb": [ids], "open": [(id, n so far)]}} for
    the F2 plants showing the dominant form (selfed offspring of a hybrid
    that surely is one: it shows the dominant form and one of its parents
    the recessive), by what their own offspring showed."""
    from collections import Counter
    plants = _all_plants(app)
    kids = _selfed_children(plants)
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    out = {}
    for pid, s in plants.items():
        if not _is_selfed(s):
            continue
        f1 = plants.get(s["mom"])
        if not f1:
            continue
        for key, *_ in TRAITS:
            if not _test_hybrid(plants, f1, key) or _known(s, key) != _dominant(key):
                continue
            c = Counter()
            if key in SEED_TRAITS:
                for r in store.get(str(pid)) or []:
                    d = r.get("donor")
                    if d not in (None, "") and str(d) != str(pid):
                        continue                 # (crossed: not its own)
                    v = _norm(r.get(key))
                    if v:
                        c[v] += 1
                need = OTO_PURE_SEEDS
            else:
                for k_ in kids.get(str(pid), []):
                    v = _known(k_, key)
                    if v:
                        c[v] += 1
                need = OTO_PURE_PLANTS
            ent = out.setdefault(key, {"pure": [], "hyb": [], "open": []})
            n = sum(c.values())
            if c.get(_recessive(key)):
                ent["hyb"].append(str(pid))
            elif n >= need:
                ent["pure"].append(str(pid))
            elif n:
                ent["open"].append((str(pid), n))
    return out


def check_one_two_one(app):
    par = _oto_params(app)
    guess = par.get("guess")
    tests = _oto_tests(app)
    # (the wager before the test, open_oto_guess, is left out for now)
    active = getattr(app, "_active_mission", None) == OTO_KEY
    if not tests:
        items = [(f"{OTO_NEED} plants of the F2 showing the dominant form, each pollinating "
                  "itself", False),
                 ("Each one's own offspring looked at: true-breeding or hidden hybrid?", False),
                 ("Abbot Cyril's three questions answered", False)]
        hint = ("Sow peas from your hybrids' own pods (the F2). Let the plants that show the "
                "dominant form pollinate themselves: their own offspring tell whether they "
                "breed true.")
        return Progress(False, items, hint)

    def score(item):
        _k, e = item
        n = len(e["pure"]) + len(e["hyb"])
        return (n >= OTO_NEED and e["pure"] and e["hyb"], min(n, OTO_NEED), len(e["open"]))
    pk_ = par.get("quiz_trait_picked")
    # (the trait the player chose for Cyril's questions leads; else the best)
    key, e = (pk_, tests[pk_]) if pk_ in tests else max(tests.items(), key=score)
    pure, hyb, opn = e["pure"], e["hyb"], e["open"]
    n = len(pure) + len(hyb)
    dom, rec = _dominant(key), _recessive(key)
    data_ok = n >= OTO_NEED and bool(pure) and bool(hyb)
    answered = bool(par.get("quiz_ok"))
    if not answered:
        # every trait tested enough: the questions are about one of them,
        # the player's choice when there are several (open_oto_quiz)
        qual = [k_ for k_, e_ in tests.items() if score((k_, e_))[0]]
        par["quiz_traits"] = qual
        par["quiz_pending"] = {
            k_: f"{min(len(e_['pure']) + len(e_['hyb']), OTO_NEED)}/{OTO_NEED} tested"
            for k_, e_ in tests.items()
            if k_ not in qual and (e_["pure"] or e_["hyb"] or e_["open"])}
        cur_ = (par.get("quiz_set") or {}).get("key")
        if qual and cur_ not in qual:
            par["quiz_set"] = {"key": pk_ if pk_ in qual else key if key in qual else qual[0]}
        elif not qual:
            par.pop("quiz_set", None)
    need = OTO_PURE_SEEDS if key in SEED_TRAITS else OTO_PURE_PLANTS
    unit = "peas" if key in SEED_TRAITS else "offspring"

    def ids(lst):
        return ", ".join(f"plant {x}" for x in lst[:8]) + (" …" if len(lst) > 8 else "")
    items = [(f"{dom.capitalize()} F2 plants tested: {min(n, OTO_NEED)}/{OTO_NEED}", n >= OTO_NEED,
              [(key, dom, True)]),
             (f"Breed true (only {dom} {unit}): {len(pure)}" + (f"  ({ids(pure)})" if pure else ""),
              bool(pure), [(key, dom, bool(pure))]),
             (f"Hidden hybrids ({rec} {unit} among theirs): {len(hyb)}"
              + (f"  ({ids(hyb)})" if hyb else ""), bool(hyb), [(key, rec, bool(hyb))]),
             ("Abbot Cyril's three questions answered", answered)]
    for k2, e2 in tests.items():
        if k2 == key:
            continue
        n2 = len(e2["pure"]) + len(e2["hyb"])
        if not (n2 or e2["open"]):
            continue
        items.append((f"Also tested, {_TRAIT_NAME[k2]}: {min(n2, OTO_NEED)}/{OTO_NEED} "
                      f"({len(e2['pure'])} breed true, {len(e2['hyb'])} hidden hybrids)",
                      None, _pair_icons(k2)))
    if data_ok and answered:
        hint = ""
    elif data_ok:
        hint = "Abbot Cyril has three questions for you about your F2 plants."
        if active and not getattr(app, "fast_forward", False):
            import time as _t
            w = getattr(app, "_oto_q_win", None)
            try:
                is_open = w is not None and w.winfo_exists()
            except Exception:
                is_open = False
            if (not is_open and _t.time() - float(getattr(app, "_oto_q_closed", 0) or 0)
                    > _q_wait(app, "oto", 45)):
                try:
                    app.root.after(600, lambda: open_oto_quiz(app))
                except Exception:
                    pass
    elif n >= OTO_NEED:
        hint = ("All of them came out alike so far: test more plants, the other kind will "
                "show up.")
    elif opn:
        pid, k_ = opn[0]
        hint = (f"Plant {pid} has shown {k_} {unit}, all {dom}: not enough to tell yet. A true-breeding one "
                f"needs {need}, a hybrid needs only one {rec}.")
    else:
        hint = (f"Test more: let {OTO_NEED - n} more {dom} plants of the F2 pollinate "
                "themselves.")
    return Progress(data_ok and answered, items, hint)


def open_oto_guess(app):
    """Before the test: Cyril asks for a wager — how many of six dominant
    F2 plants will breed true? (Any answer is fine: it is a guess.)"""
    par = _oto_params(app)
    if par.get("guess") is not None:
        return None
    old = getattr(app, "_oto_g_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    import time as _t
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    app._oto_g_win = win
    win.title("Abbot Cyril Napp asks")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=24, pady=18)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="A wager first, Gregor!", font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text=("Picture six yellow peas from your hybrids' own pods: your F2, the "
                          "grandchildren. Sown, they grow into six plants that look exactly "
                          "alike. Now let each of them pollinate itself and look at its peas."),
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED, wraplength=560,
             justify="left").pack(anchor="w", pady=(2, 8))
    tk.Label(outer, text=("How many of the six will give only yellow peas, not a single green "
                          "one among them? Those breed true."),
             font=("Segoe UI", 13, "bold"), bg=bg, fg=INK, wraplength=560,
             justify="left").pack(anchor="w", pady=(0, 12))
    row = tk.Frame(outer, bg=bg)
    row.pack(anchor="w")

    def pick(n):
        _oto_params(app)["guess"] = int(n)
        try:
            win.destroy()
        except Exception:
            pass
        try:
            check_all(app)
        except Exception:
            pass
    for n in range(OTO_NEED + 1):
        b = tk.Label(row, text=str(n), font=("Segoe UI", 16, "bold"), width=3, pady=6,
                     bg=CARD, fg=INK, cursor="hand2", highlightthickness=1,
                     highlightbackground=EDGE)
        b.pack(side="left", padx=3)
        b.bind("<Enter>", lambda e, b=b: b.configure(bg=HOVER_BG))
        b.bind("<Leave>", lambda e, b=b: b.configure(bg=CARD))
        _click(app, b, lambda n=n: pick(n))
    tk.Label(outer, text="of six", font=("Segoe UI", 12), bg=bg, fg=MUTED).pack(anchor="w",
                                                                               pady=(4, 0))
    tk.Label(outer, text=("Only a guess: any answer is fine. Then your garden will show the real "
                          "number. (Yellow peas are just my example: any trait with a dominant "
                          "form will do, tall plants or purple flowers too.)"),
             font=("Segoe UI", 11), bg=bg, fg=MUTED, wraplength=560,
             justify="left").pack(anchor="w", pady=(10, 0))

    def _close():
        app._oto_g_closed = _t.time()
        try:
            win.destroy()
        except Exception:
            pass
    win.protocol("WM_DELETE_WINDOW", _close)
    try:
        win.update_idletasks()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - win.winfo_reqwidth()) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - win.winfo_reqheight()) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
    except Exception:
        pass
    win.deiconify()
    return win


def _oto_letters(k):
    """The game's letters for the trait (seed colour: II, Ii, ii)."""
    try:
        import inheritance_diagram as _idg
        _loc, d, r = _idg.GENES[k][:3]
    except Exception:
        d, r = "A", "a"
    return d + d, d + r, r + r


def _oto_questions(app):
    """Cyril's three questions, one after the other: how many of each the
    player found, then about the picture above
    them (mission_diagrams.F2F3Picture): first the three yellow F2 peas in
    the dashed box, then (the F3 shown) the whole F2."""
    q = _oto_params(app).get("quiz_set") or {}
    k = q.get("key")
    if not k:
        return []
    DD, Dr, rr = _oto_letters("seed_color")
    dom, rec = _dominant(k), _recessive(k)
    e = _oto_tests(app).get(k) or {"pure": [], "hyb": []}
    n_pure, n_hyb = len(e["pure"]), len(e["hyb"])
    n = n_pure + n_hyb
    unit = "peas" if k in SEED_TRAITS else "offspring"
    count_q = (
        f"You tested {n} {dom} F2 plants. How many turned out hidden hybrids (a {rec} one among "
        f"their own {unit}), and how many seem to breed true (only {dom} {unit})? Count them in "
        "your garden.",
        {"fields": [("hyb", "hidden hybrids", (k, rec)),
                    ("pure", "seem to breed true", (k, dom))]},
        f"hyb={n_hyb};pure={n_pure}")
    return [
        count_q,
        ("These three yellow F2 peas look exactly alike. As a rule, what do three such peas "
         "carry? Your own tests in the garden point the way.",
         [("all", [("L", f"{DD}  {DD}  {DD}")], "three true-breeders"),
          ("two", [("L", f"{DD}  {DD}  {Dr}")], "two true-breeders, one hybrid"),
          ("one", [("L", f"{DD}  {Dr}  {Dr}")], "one true-breeder, two hybrids"),
          ("hyb", [("L", f"{Dr}  {Dr}  {Dr}")], "three hybrids")],
         "one"),
        ("Now their own peas are shown (F3). So what is really behind the 3 : 1 of the F2?",
         [("right", [("t", "1 : 2 : 1")], "one true-breeding yellow, two hybrids, one green"),
          ("two", [("t", "2 : 1 : 1")], "two true-breeding yellow, one hybrid, one green"),
          ("same", [("t", "3 : 1")], "three yellow, all alike inside, and one green"),
          ("four", [("t", "1 : 1 : 1 : 1")], "four different kinds, one of each")],
         "right"),
    ]


def oto_quiz_pending(app):
    if getattr(app, "_active_mission", None) != OTO_KEY:
        return False
    par = _oto_params(app)
    return bool(par.get("quiz_set")) and not par.get("quiz_ok")


def open_oto_quiz(app):
    if not oto_quiz_pending(app):
        return None
    par = _oto_params(app)
    qual = par.get("quiz_traits") or []
    pending = par.get("quiz_pending") or {}
    if ((len(qual) > 1 or (qual and pending))
            and par.get("quiz_trait_picked") not in qual):
        return _open_quiz_trait_choice(
            app, "oto", _oto_params, qual, lambda p, k: p.__setitem__("quiz_set", {"key": k}),
            lambda: open_oto_quiz(app), "Your F2 plants, Gregor!", pending=pending)
    k = (par.get("quiz_set") or {}).get("key")
    def _pic(parent, bg):
        import mission_diagrams as _md
        return _md.F2F3Picture(parent, bg, reveal_at=2)
    return _open_cyril_quiz(
        app, "oto", k, lambda: _oto_questions(app), lambda: _oto_params(app),
        "True-breeding or hybrid, Gregor? Three questions.",
        "Your plants have shown what their looks could not. One question at a time: answer "
        "all three rightly, and the mission is yours.", staged=True, top_pic=_pic)


def congrats_one_two_one(app):
    par = _oto_params(app)
    guess = par.get("guess")
    tests = _oto_tests(app)
    k = (par.get("quiz_set") or {}).get("key")
    e = tests.get(k) or {"pure": [], "hyb": []}
    p_, h_ = len(e["pure"]), len(e["hyb"])
    dom = _dominant(k) if k else "dominant"
    txt = (f"{p_} true-breeding and {h_} hybrids among your {dom} plants, though every one looked the "
           "same! ")
    if guess is not None:
        txt += (f"You wagered {guess} of {OTO_NEED} would breed true; Mendel would have said "
                "two. ")
    DD, Dr, rr = _oto_letters(k) if k else ("AA", "Aa", "aa")
    txt += ("One in three carries only the dominant element, two in three hide the other one: "
            f"1 {DD} : 2 {Dr} : 1 {rr}, which looks like 3 : 1. Mendel found the same: of 565 "
            "plants from round peas 193 bred true and 372 were hybrids, of 519 from yellow ones "
            "166 and 353.")
    return txt


# ---------------------------------------------------------------------------
# HARD — The double backcross (1 : 1 : 1 : 1)
# ---------------------------------------------------------------------------
# A hybrid for two traits (grown from a cross of plants that differ in
# both) crossed with a plant showing both recessive forms: its offspring
# show the four combinations about equally often — the hybrid passes on
# every combination of its elements alike (Mendel, 1866: 31 round yellow,
# 26 round green, 27 wrinkled yellow, 26 wrinkled green seeds).

BACK_NEED = 40
BACK_CHI2_MAX = 7.8              # 1 : 1 : 1 : 1, three degrees of freedom (5 %)
BACKX_KEY = "mission_backcross"
_BACK_CLASSES = ((True, True), (True, False), (False, True), (False, False))


def _double_hybrid(plants, s, k1, k2):
    return _test_hybrid(plants, s, k1) and _test_hybrid(plants, s, k2)


def _double_recessive(s, k1, k2):
    return _known(s, k1) == _recessive(k1) and _known(s, k2) == _recessive(k2)


def _back_pairs():
    """The trait pairs a backcross can use: not linked (see _LINKED_TRAITS)."""
    keys = [k for k, *_ in TRAITS]
    out = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            if {keys[i], keys[j]} not in _LINKED_TRAITS:
                out.append((keys[i], keys[j]))
    return out


def _back_roles(plants, m, f, k1, k2):
    """(hybrid id, other id) if the cross of m and f is a double backcross
    for k1 and k2, else None."""
    pm, pf = plants.get(str(m)), plants.get(str(f))
    for hyb, other in ((pm, pf), (pf, pm)):
        if hyb and other and _double_hybrid(plants, hyb, k1, k2) and _double_recessive(other, k1, k2):
            return str(hyb["id"]), str(other["id"])
    return None


def _backcross_counts(app):
    """{(k1, k2): [Counter of (k1 dominant?, k2 dominant?), (hybrid, other)]}
    over every double backcross in the garden: plants grown from its seeds
    that showed both traits; for seed shape with seed colour every harvested
    pea of its pods."""
    from collections import Counter
    plants = _all_plants(app)
    pairs = _back_pairs()
    out = {}
    roles = {}

    def role(m, f, k1, k2):
        key = (str(m), str(f), k1, k2)
        if key not in roles:
            roles[key] = _back_roles(plants, m, f, k1, k2)
        return roles[key]

    for s in plants.values():
        if not _is_cross(s):
            continue
        for k1, k2 in pairs:
            if k1 in SEED_TRAITS and k2 in SEED_TRAITS:
                continue                    # (counted on the peas, below)
            v1, v2 = _known(s, k1), _known(s, k2)
            if not (v1 and v2):
                continue
            r = role(s["mom"], s["dad"], k1, k2)
            if r is None:
                continue
            ent = out.setdefault((k1, k2), [Counter(), r])
            ent[0][(v1 == _dominant(k1), v2 == _dominant(k2))] += 1
    try:
        store = _pod_seeds(app)
    except Exception:
        store = {}
    k1, k2 = "seed_shape", "seed_color"
    for m, recs in store.items():
        for rr in recs or []:
            f = rr.get("donor")
            if not _crossed(m, f):
                continue
            v1, v2 = _norm(rr.get(k1)), _norm(rr.get(k2))
            if not (v1 and v2):
                continue
            r = role(m, f, k1, k2)
            if r is None:
                continue
            ent = out.setdefault((k1, k2), [Counter(), r])
            ent[0][(v1 == _dominant(k1), v2 == _dominant(k2))] += 1
    return out


def _back_chi2(c):
    n = sum(c.get(cl, 0) for cl in _BACK_CLASSES)
    if not n:
        return 99.0
    e = n / 4.0
    return sum((c.get(cl, 0) - e) ** 2 / e for cl in _BACK_CLASSES)


def _backx_params(app):
    par = getattr(app, "_active_mission_params", None)
    if not isinstance(par, dict):
        par = {}
        if getattr(app, "_active_mission", None) == BACKX_KEY:
            app._active_mission_params = par
    return par


def _any_double_hybrid(plants):
    for s in plants.values():
        if not _is_cross(s):
            continue
        for k1, k2 in _back_pairs():
            if _double_hybrid(plants, s, k1, k2):
                return True
    return False


def check_backcross(app):
    """A double hybrid crossed with a double recessive plant: the four
    combinations about 1 : 1 : 1 : 1. Then Abbot Cyril's three questions."""
    counts = _backcross_counts(app)
    if not counts:
        plants = _all_plants(app)
        have_h = _any_double_hybrid(plants)
        items = [("A hybrid for two traits: grown from a cross of plants that differ in both "
                  "(e.g. round yellow × wrinkled green)", have_h),
                 ("Crossed with a plant showing both recessive forms (e.g. wrinkled green)", False),
                 (f"{BACK_NEED} offspring counted for both traits", False),
                 ("All four combinations, about 1 : 1 : 1 : 1", False),
                 ("Abbot Cyril's three questions answered", False)]
        hint = ("Now cross the hybrid with a plant showing both recessive forms. With seed "
                "shape and colour, every pea of the crossed pods counts." if have_h else
                "First raise a double hybrid: cross two plants that differ in two traits, "
                "e.g. round yellow and wrinkled green seeds.")
        return Progress(False, items, hint)

    def score(item):
        (_k1, _k2), (c, _r) = item
        n = sum(c.values())
        chi = _back_chi2(c)
        ok = n >= BACK_NEED and all(c.get(cl, 0) for cl in _BACK_CLASSES) and chi <= BACK_CHI2_MAX
        return (ok, min(n, BACK_NEED), -chi)
    (k1, k2), (c, (h, o)) = max(counts.items(), key=score)
    n = sum(c.values())
    chi = _back_chi2(c)
    four = all(c.get(cl, 0) for cl in _BACK_CLASSES)
    data_ok = n >= BACK_NEED and four and chi <= BACK_CHI2_MAX
    par = _backx_params(app)
    if data_ok and not par.get("quiz_set"):
        par["quiz_set"] = {"k1": k1, "k2": k2, "hyb": h, "other": o}
    answered = bool(par.get("quiz_ok"))
    d1, r1, d2, r2 = _dominant(k1), _recessive(k1), _dominant(k2), _recessive(k2)
    classes = " : ".join(str(c.get(cl, 0)) for cl in _BACK_CLASSES)
    unit = "peas" if k1 in SEED_TRAITS and k2 in SEED_TRAITS else "offspring"
    items = [(f"Double hybrid plant {h} crossed with plant {o} ({r1}, {r2})", True),
             (f"{unit.capitalize()} counted for {_TRAIT_NAME[k1]} and {_TRAIT_NAME[k2]}: "
              f"{min(n, BACK_NEED)}/{BACK_NEED}", n >= BACK_NEED),
             (f"{d1}+{d2} : {d1}+{r2} : {r1}+{d2} : {r1}+{r2} = {classes}  "
              f"(about 1 : 1 : 1 : 1? {'yes' if data_ok else 'not yet'})", data_ok),
             ("Abbot Cyril's three questions answered", answered)]
    if data_ok and answered:
        hint = ""
    elif data_ok:
        hint = "Abbot Cyril has three questions for you about your backcross."
        if (getattr(app, "_active_mission", None) == BACKX_KEY
                and not getattr(app, "fast_forward", False)):
            import time as _t
            w = getattr(app, "_backx_q_win", None)
            try:
                is_open = w is not None and w.winfo_exists()
            except Exception:
                is_open = False
            if (not is_open and _t.time() - float(getattr(app, "_backx_q_closed", 0) or 0)
                    > _q_wait(app, "backx", 45)):
                try:
                    app.root.after(600, lambda: open_backx_quiz(app))
                except Exception:
                    pass
    elif n < BACK_NEED:
        hint = (f"Count more: {BACK_NEED} {unit} that show both traits."
                + (" Every pea of the crossed pods counts." if unit == "peas" else ""))
    elif not four:
        hint = "One of the four combinations has not appeared yet: count more."
    else:
        hint = "Not close to 1 : 1 : 1 : 1 yet: count more, chance evens out."
    return Progress(data_ok and answered, items, hint)


def _backx_questions(app):
    """»Which was the hybrid?«, »which kinds of peas / plants did the cross
    give?«, »in what proportion?«"""
    q = _backx_params(app).get("quiz_set") or {}
    k1, k2 = q.get("k1"), q.get("k2")
    if not (k1 and k2):
        return []
    h, o = q.get("hyb"), q.get("other")
    d1, r1, d2, r2 = _dominant(k1), _recessive(k1), _dominant(k2), _recessive(k2)
    unit = "peas" if k1 in SEED_TRAITS and k2 in SEED_TRAITS else "plants"
    first = [(f"Plant {h}", [("ik", (k1, d1)), ("ik", (k2, d2))], f"Plant {h}"),
             (f"Plant {o}", [("ik", (k1, r1)), ("ik", (k2, r2))], f"Plant {o}")]
    if str(h) > str(o):
        first.reverse()
    return [
        (f"You crossed plant {h} with plant {o}. Which of the two was the hybrid?", first, f"Plant {h}"),
        (f"Which kinds of {unit} did this cross give?",
         [("hyb", [("ik", (k1, d1)), ("ik", (k2, d2))], "only like the hybrid"),
          ("par", [("ik", (k1, d1)), ("ik", (k2, d2)), ("t", "+"), ("ik", (k1, r1)),
                   ("ik", (k2, r2))], "only like the two parents"),
          ("four", [("ik", (k1, d1)), ("ik", (k2, r2)), ("t", "+"), ("ik", (k1, r1)),
                    ("ik", (k2, d2)), ("t", "…")], "all four combinations")], "four"),
        ("And in what proportion?",
         [("9331", [("t", "9 : 3 : 3 : 1")], "nine, three, three, one"),
          ("31", [("t", "3 : 1")], "three to one"),
          ("1111", [("t", "1 : 1 : 1 : 1")], "about equally many of each"),
          ("same", [("t", "all alike")], "all the same")], "1111"),
    ]


def backx_quiz_pending(app):
    if getattr(app, "_active_mission", None) != BACKX_KEY:
        return False
    par = _backx_params(app)
    return bool(par.get("quiz_set")) and not par.get("quiz_ok")


def open_backx_quiz(app):
    """The double backcross: Cyril asks what was done and what came of it."""
    if not backx_quiz_pending(app):
        return None
    k = (_backx_params(app).get("quiz_set") or {}).get("k1")
    return _open_cyril_quiz(
        app, "backx", k, lambda: _backx_questions(app), lambda: _backx_params(app),
        "Your backcross, Gregor! Three questions.",
        "Tell me what you crossed and what came of it. The TIE shows the families. "
        "Answer all three rightly, and the mission is yours.")


# ---------------------------------------------------------------------------
# HARD — The hidden seven (all seven recessive forms in one plant)
# MEDIUM — The dominant seven (all seven dominant forms in one plant)
# ---------------------------------------------------------------------------

SEVEN_CLAIM_KEYS = {"mission_hidden_seven": "rec", "mission_dominant_seven": "dom"}


def _seven_forms(kind):
    return [(k, _recessive(k) if kind == "rec" else _dominant(k)) for k, *_ in TRAITS]


def _seven_claimed(app, kind):
    """The plant shown to Cyril for this mission, if it still fulfils it."""
    p = getattr(app, "_active_mission_params", None) or {}
    pid = p.get("claimed")
    if pid is None:
        return None
    s = _all_plants(app).get(str(pid))
    if s is None or s.get("mom") is None:
        return None
    if all(_known(s, k) == f for k, f in _seven_forms(kind)):
        return str(pid)
    return None


def _seven_claim_progress(app, kind, pid, found, forms, shown, items):
    """The Hidden / Dominant Seven: done only once the player has shown the
    plant to Cyril (»All seven …« in its inspection window)."""
    claimed = _seven_claimed(app, kind)
    word = "recessive" if kind == "rec" else "dominant"
    items = list(items) + [(f"Shown to Abbot Cyril (»All seven {word}« in the plant's "
                            "inspection window)", claimed is not None)]
    if claimed is not None:
        return Progress(True, items, "")
    if found:
        hint = (f"Plant {pid} looks like the one! Open its inspection window and press "
                f"»All seven {word}« to show it to Abbot Cyril.")
    else:
        missing = [_form_label(k, f) for k, f in forms if shown.get(k) != f]
        hint = ("Still missing on this plant: " + ", ".join(missing) + ". Some may only not "
                "have shown yet (flowers, pods).")
    return Progress(False, items, hint)


def seven_claim_kind(app):
    """"rec" / "dom" while The Hidden / Dominant Seven is the active mission."""
    m = active_mission(app)
    return SEVEN_CLAIM_KEYS.get(m["key"]) if m else None


def claim_seven(app, plant, parent=None):
    """The player says: this plant shows all seven forms. Cyril looks — and
    either the mission is complete, or he kindly says what is still
    missing."""
    kind = seven_claim_kind(app)
    if kind is None or plant is None:
        return
    word = "recessive" if kind == "rec" else "dominant"
    forms = _seven_forms(kind)
    s = _all_plants(app).get(str(getattr(plant, "id", "")))
    title = "The Hidden Seven" if kind == "rec" else "The Dominant Seven"

    def say(text):
        try:
            app._show_cyril_congrats(title, text, header="Let me see, Gregor\u2026",
                                     button_text="I shall keep looking")
        except Exception:
            app._toast(text, level="info")

    if s is None:
        return
    if s.get("mom") is None:
        say("A handsome plant, Gregor! But it grew from one of the seeds you started with. "
            "The mission asks for a plant you bred yourself: sow seeds from your own harvest.")
        return
    unknown = [_form_label(k, f) for k, f in forms if not _known(s, k)]
    wrong = [k for k, f in forms if _known(s, k) and _known(s, k) != f]
    if wrong:
        if len(wrong) >= 4:
            say(f"Not yet, Gregor: only {7 - len(wrong)} of its seven forms are the {word} "
                "ones. Keep breeding and choosing, the right plant will come.")
            return
        def _has(k):
            v = _known(s, k)
            if k == "plant_height":
                return "a dwarf stem" if v == "short" else "a tall stem"
            return _form_label(k, v)
        has = [_has(k) for k in wrong]
        lst = has[0] if len(has) == 1 else ", ".join(has[:-1]) + " and " + has[-1]
        say(f"Not quite, Gregor. Look again: this one has {lst}. "
            f"All seven forms must be the {word} ones. Keep at it, you are on the right track!")
        return
    if unknown:
        what = []
        if any(k in ("flower_color", "flower_position") for k, _f in forms if not _known(s, k)):
            what.append("its flowers")
        if any(k in ("pod_color", "pod_shape") for k, _f in forms if not _known(s, k)):
            what.append("its pods")
        if any(k == "plant_height" for k, _f in forms if not _known(s, k)):
            what.append("its height")
        shown = (what[0] if len(what) == 1 else ", ".join(what[:-1]) + " and " + what[-1]
                 ) if what else "every trait"
        say(f"Patience, Gregor! So far all is well, but it has not shown {shown} yet. "
            "Show it to me again once it has.")
        return
    p = dict(getattr(app, "_active_mission_params", None) or {})
    p["claimed"] = str(plant.id)
    app._active_mission_params = p
    check_all(app)


def check_dominant_seven(app):
    """One plant bred in this garden showing all seven dominant forms."""
    plants = _all_plants(app)
    best = None
    for pid, s in plants.items():
        if s.get("mom") is None:
            continue                     # bred in this garden, not a starter
        shown = [(k, _known(s, k)) for k, *_ in TRAITS]
        n_dom = sum(1 for k, v in shown if v == _dominant(k))
        n_known = sum(1 for _k, v in shown if v)
        score = (n_dom, n_known)
        if best is None or score > best[0]:
            best = (score, pid, dict(shown))
    dom_forms = [(k, _dominant(k)) for k, *_ in TRAITS]
    if best is None:
        icons = [(k, f, False) for k, f in dom_forms]
        return Progress(False, [("A plant bred in this garden with all seven dominant forms",
                                 False, icons)],
                        "Sow seeds you harvested yourself: a plant from your own harvest "
                        "counts, one from the starting seeds does not.")
    (n_dom, _n), pid, shown = best
    icons = [(k, f, shown.get(k) == f) for k, f in dom_forms]
    found = n_dom == 7
    items = [(f"Plant {pid}: {n_dom} of the 7 dominant forms", found, icons)]
    return _seven_claim_progress(app, "dom", pid, found, dom_forms, shown, items)


def check_hidden_seven(app):
    plants = _all_plants(app)
    best = None
    for pid, s in plants.items():
        if s.get("mom") is None:
            continue                     # bred in this garden, not a starter
        shown = [(k, _known(s, k)) for k, *_ in TRAITS]
        n_rec = sum(1 for k, v in shown if v == _recessive(k))
        n_known = sum(1 for _k, v in shown if v)
        score = (n_rec, n_known)
        if best is None or score > best[0]:
            best = (score, pid, dict(shown))
    rec_forms = [(k, _recessive(k)) for k, *_ in TRAITS]
    if best is None:
        icons = [(k, f, False) for k, f in rec_forms]
        return Progress(False, [("A plant bred in this garden with all seven recessive forms",
                                 False, icons)],
                        "Cross plants that carry the recessive forms, then let their offspring "
                        "pollinate themselves: hidden forms come out in the grandchildren.")
    (n_rec, _n), pid, shown = best
    icons = [(k, f, shown.get(k) == f) for k, f in rec_forms]
    found = n_rec == 7
    items = [(f"Plant {pid}: {n_rec} of the 7 recessive forms", found, icons)]
    return _seven_claim_progress(app, "rec", pid, found, rec_forms, shown, items)


# ---------------------------------------------------------------------------
# MEDIUM — Plant roulette: predict the offspring from the family tree
# ---------------------------------------------------------------------------

ROULETTE_NEED_PLANTS = 12        # offspring showing a plant trait
ROULETTE_NEED_SEEDS = 12         # or harvested seeds (seed shape / colour)

# one locus per trait for the roulette's plant (the others fixed so every
# trait follows a plain 3 : 1): pod shape uses P (V fixed VV), flower
# position Fa (Mfa fixed MfaMfa)
_LOCUS = {"seed_shape": "R", "seed_color": "I", "flower_color": "A", "plant_height": "Le",
          "pod_color": "Gp", "pod_shape": "P", "flower_position": "Fa"}
_FIXED = {"V": ("V", "V"), "Mfa": ("Mfa", "Mfa")}

# the four predictions per trait
PREDICT = (("all_dom", "only {dom}"), ("more_dom", "more {dom} than {rec}"),
           ("more_rec", "more {rec} than {dom}"), ("all_rec", "only {rec}"))


def _rparams(app):
    return getattr(app, "_active_mission_params", None) or {}


def _pred_text(key, choice):
    d, r = _form_label(key, _dominant(key)), _form_label(key, _recessive(key))
    for c, t in PREDICT:
        if c == choice:
            return t.format(dom=d, rec=r)
    return "?"


def _pred_ok(key, choice, c):
    d, r = c.get(_dominant(key), 0), c.get(_recessive(key), 0)
    return {"all_dom": d > 0 and r == 0, "all_rec": r > 0 and d == 0,
            "more_dom": d > r and r > 0, "more_rec": r > d and d > 0}.get(choice, False)


def _roulette_counts(app, plants, xid, key):
    """The selfed offspring of the roulette plant: harvested seeds for seed
    shape / colour, raised plants that showed it for the others."""
    from collections import Counter
    c = Counter()
    if key in SEED_TRAITS:
        try:
            recs = (_pod_seeds(app)).get(str(xid)) or []
        except Exception:
            recs = []
        for r in recs:
            dn = r.get("donor")
            if dn not in (None, "") and str(dn) != str(xid):
                continue
            v = _norm(r.get(key))
            if v:
                c[v] += 1
    else:
        for s in plants.values():
            if _is_selfed(s) and s["mom"] == str(xid):
                v = _known(s, key)
                if v:
                    c[v] += 1
    return c


def check_roulette(app):
    p = _rparams(app)
    traits = p.get("traits") or []
    xid = p.get("x")
    if len(traits) < 3 or xid is None:
        return Progress(False, [("Spin the wheel three times", False)],
                        "The wheel opens when you accept the mission.")
    preds = p.get("predictions") or {}
    plants = _all_plants(app)
    items = [(f"Study plant {xid} and its family tree in the TIE", bool(preds)),
             ("Seal your predictions (before the first pod is opened)", bool(preds))]
    all_counted, all_ok = True, True
    for key in traits:
        c = _roulette_counts(app, plants, xid, key)
        need = ROULETTE_NEED_SEEDS if key in SEED_TRAITS else ROULETTE_NEED_PLANTS
        tot = sum(c.values())
        counted = tot >= need
        ok = counted and preds.get(key) is not None and _pred_ok(key, preds.get(key), c)
        all_counted &= counted
        all_ok &= ok
        said = _pred_text(key, preds[key]) if key in preds else "no prediction yet"
        unit = "seeds" if key in SEED_TRAITS else "plants"
        verdict = "" if not counted else ("  ✔ right" if ok else "  ✘ wrong")
        items.append((f"{_TRAIT_NAME[key].capitalize()}: you said »{said}« — "
                      f"{min(tot, need)}/{need} {unit}"
                      + (f" ({_counts_line(c)})" if tot else "") + verdict, ok,
                      [(key, _dominant(key), True), (key, _recessive(key), True)]))
    prog = Progress(bool(preds) and all_counted and all_ok, items)
    prog.failed = bool(preds) and all_counted and not all_ok
    if roulette_questions_due(app) and not getattr(app, "fast_forward", False):
        import time as _t
        w = getattr(app, "_roulette_pred_win", None)
        try:
            is_open = w is not None and w.winfo_exists()
        except Exception:
            is_open = False
        if (not is_open and _t.time() - float(getattr(app, "_roulette_q_closed", 0) or 0)
                > _q_wait(app, "roulette", 45)):
            try:
                app.root.after(600, lambda: open_prediction(app))
            except Exception:
                pass
    if not preds:
        prog.hint = (f"Open the TIE for plant {xid}: its parents and grandparents tell you what "
                     "its seeds will grow into. Your predictions are asked for when you "
                     "harvest its first pod.")
    elif not all_counted:
        prog.hint = ("Harvest all its pods, sow the seeds and raise the young plants until "
                     "the traits show.")
    return prog


def roulette_failed_text(app):
    """Abbot Cyril Napp's words when the predictions missed: which traits
    were wrong, what Gregor said and what the seeds did."""
    p = _rparams(app)
    xid, preds = p.get("x"), p.get("predictions") or {}
    plants = _all_plants(app)
    wrong, right = [], []
    for key in p.get("traits") or []:
        c = _roulette_counts(app, plants, xid, key)
        if key in preds and _pred_ok(key, preds[key], c):
            right.append(_TRAIT_NAME[key])
            continue
        d, r = _dominant(key), _recessive(key)
        got = f"{c.get(d, 0)} {d} : {c.get(r, 0)} {r}"
        said = _pred_text(key, preds[key]) if key in preds else "nothing"
        wrong.append(f"{_TRAIT_NAME[key].capitalize()}: you said »{said}«, but the count was {got}")
    if not wrong:
        return "Not this time, Gregor. The seeds had other plans than your predictions."
    head = ("Not this time, Gregor. " + ("This one" if len(wrong) == 1 else "These")
            + " went another way than you said:")
    tail = ""
    if right:
        tail = ("\nYour " + " and ".join(right) + (" was" if len(right) == 1 else " were")
                + " right, though.")
    return head + "\n• " + "\n• ".join(wrong) + tail


def tie_family_only(app):
    """The TIE shows only the family tree and its Pod Seeds while Plant
    Roulette is played (the Punnett and ratio views would give the answer
    away; the plant's own pods are only there once its first pod is
    harvested, when the predictions are sealed)."""
    am = active_mission(app)
    return bool(am is not None and am["key"] == "mission_roulette"
                and _rparams(app).get("x") is not None)


def roulette_window_spot(win, placed=True):
    """Plant Roulette: where the plant window (TIE, Inspect, Genotype)
    should stand so that plant X stays visible: on its right, its top level
    with the garden's top. None: not the roulette, or (placed) the window
    already leaves the plant free."""
    app = None
    try:
        import plant_window as _pw
        app = _pw._APP
    except Exception:
        pass
    if app is None:
        return None
    if not tie_family_only(app):
        return None
    try:
        tiles = list(app.tiles)
        x_id = str(_rparams(app).get("x"))
        tile = next((t for t in tiles
                     if getattr(t, "plant", None) is not None and str(t.plant.id) == x_id), None)
        if tile is None or not tile.winfo_ismapped():
            return None
        win.update_idletasks()
        tx, ty = tile.winfo_rootx(), tile.winfo_rooty()
        tw, th = tile.winfo_width(), tile.winfo_height()
        ww = max(win.winfo_width(), win.winfo_reqwidth())
        wh = max(win.winfo_height(), win.winfo_reqheight())
        if placed:
            wx, wy = win.winfo_rootx(), win.winfo_rooty()
            covers = not (wx >= tx + tw or wx + ww <= tx or wy >= ty + th or wy + wh <= ty)
            if not covers:
                return None
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        top = min(t.winfo_rooty() for t in tiles if t.winfo_ismapped())
        ww = min(ww, win.winfo_width() if win.winfo_ismapped() and win.winfo_width() > 1 else ww)
        nx = min(tx + tw + 12, max(0, sw - ww))
        ny = max(0, min(top, sh - wh - 40))
        return int(nx), int(ny)
    except Exception:
        return None


def keep_roulette_plant_visible(win):
    """Plant Roulette: the plant window stands to the right of plant X —
    moved there should it (grown, or dragged) cover the plant."""
    spot = roulette_window_spot(win, placed=True)
    if spot is not None:
        try:
            win.geometry(f"+{spot[0]}+{spot[1]}")
        except Exception:
            pass


_APP_REF = {}


def before_harvest(app, plant, action=None):
    """Called before a pod is harvested: the roulette plant's first pod
    waits for the player's predictions. False = don't harvest now; the
    harvest (`action`) is done once the predictions are sealed."""
    m = active_mission(app)
    if m is None or m["key"] != "mission_roulette":
        return True
    p = _rparams(app)
    if str(getattr(plant, "id", "")) != str(p.get("x")) or p.get("predictions"):
        return True
    app._roulette_pending_harvest = action
    open_prediction(app)
    return False


PREDICT_ICON_PX = 56     # the trait pictures in the answers (was 34)


def roulette_questions_due(app):
    """Plant Roulette: Cyril has asked for the predictions (the first pod
    of plant X was to be opened), and they are not sealed yet."""
    m = active_mission(app)
    if m is None or m["key"] != "mission_roulette":
        return False
    p = _rparams(app)
    return bool(p.get("asked")) and not p.get("predictions")


def open_prediction(app):
    """The predictions for the three traits: one of four answers each,
    sealed with one button (they can't be changed afterwards)."""
    old = getattr(app, "_roulette_pred_win", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            return old
    except Exception:
        pass
    p = _rparams(app)
    traits = p.get("traits") or []
    # (asked once: from now on the TIE offers »Answer Abbot Cyril's
    # questions«, and Cyril comes back after »Later«)
    if not p.get("asked"):
        p = dict(p)
        p["asked"] = True
        app._active_mission_params = p
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    try:
        app._hide_until_placed(win)   # (shown once centred: _center_on_screen)
    except Exception:
        pass
    app._roulette_pred_win = win
    win.title("Your predictions")
    win.configure(bg=bg)
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    outer = tk.Frame(win, bg=bg, padx=22, pady=16)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text="Before you open the first pod…", font=("Segoe UI", 18, "bold"),
             bg=bg, fg=INK).pack(anchor="w")
    tk.Label(outer, text=f"What will the seeds of plant {p.get('x')} grow into? Choose for each "
                         "trait. Once sealed, the predictions can't be changed.",
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED, wraplength=640,
             justify="left").pack(anchor="w", pady=(2, 10))
    vars_ = {}
    all_cells = []
    for key in traits:
        box = tk.Frame(outer, bg=CARD, highlightbackground=EDGE, highlightthickness=1,
                       padx=12, pady=8)
        box.pack(fill="x", pady=4)
        tk.Label(box, text=_TRAIT_NAME[key].capitalize(), font=("Segoe UI", 15, "bold"),
                 bg=CARD, fg=INK).pack(anchor="w")
        v = tk.StringVar(value=str((p.get("pred_draft") or {}).get(key, "") or ""))
        vars_[key] = v
        opts = tk.Frame(box, bg=CARD)
        opts.pack(fill="x", pady=(4, 0))
        d_, r_ = _dominant(key), _recessive(key)
        # each answer as pictures: [form] 100 %  or  [form] > [form]
        shapes = {"all_dom": (d_, "100 %", None), "more_dom": (d_, ">", r_),
                  "more_rec": (r_, ">", d_), "all_rec": (r_, "100 %", None)}
        # chosen like a bud in the inspection window: click it, it lights up
        # (one answer per trait)
        cells = {}

        def _paint(v=v, cells=cells):
            for c_, (cl, ws) in cells.items():
                on = (v.get() == c_)
                hov = getattr(cl, "_hover", False)
                colr = SEL_BG if on else (HOVER_BG if hov else CARD)
                cl.configure(bg=colr, highlightbackground=(SEL_EDGE if on else CARD))
                for w_ in ws:
                    try:
                        w_.configure(bg=colr)
                        for ww in w_.winfo_children():
                            ww.configure(bg=colr)
                    except Exception:
                        pass

        for i, (c, _t) in enumerate(PREDICT):
            a, sign, b = shapes[c]
            cell = tk.Frame(opts, bg=CARD, cursor="hand2", padx=8, pady=4,
                            highlightthickness=2, highlightbackground=CARD)
            cell.grid(row=0, column=2 * i, sticky="w")
            if i < len(PREDICT) - 1:
                # a thin line between the answers
                tk.Frame(opts, bg=EDGE, width=1).grid(row=0, column=2 * i + 1, sticky="ns",
                                                      padx=8, pady=4)
            parts = [_photo_label(cell, _trait_pil(key, a, PREDICT_ICON_PX, grow=True), CARD),
                     tk.Label(cell, text=sign, font=("Segoe UI", 18, "bold"), bg=CARD, fg=INK)]
            if b is not None:
                parts.append(_photo_label(cell, _trait_pil(key, b, PREDICT_ICON_PX, grow=True), CARD))
            for w_ in parts:
                w_.pack(side="left", padx=2)
            cells[c] = (cell, parts)

            def _pick(e=None, v=v, c=c, paint=_paint):
                v.set(c)
                paint()
                _upd()

            def _hover(e, on, cell=cell, paint=_paint):
                # icons and signs are one answer: moving between them inside
                # it is no leaving (only the pointer leaving the whole answer is)
                if not on:
                    try:
                        w_ = cell.winfo_containing(e.x_root, e.y_root)
                        while w_ is not None:
                            if w_ is cell:
                                return
                            w_ = w_.master
                    except Exception:
                        pass
                if getattr(cell, "_hover", False) == on:
                    return
                cell._hover = on
                paint()
                # the answer in words, under it, while the pointer is on it
                tip = getattr(cell, "_tip", None)
                if tip is not None:
                    try:
                        tip.destroy()
                    except Exception:
                        pass
                    cell._tip = None
                if on:
                    try:
                        # (a window of its own, not the answer's child: the
                        # pointer moving onto it is no »still inside«)
                        t = tk.Toplevel(win)
                        t.overrideredirect(True)
                        t.attributes("-topmost", True)
                        tk.Label(t, text=cell._words, font=("Segoe UI", 12), bg="#ffffe0",
                                 relief="solid", borderwidth=1, padx=4, pady=2).pack()
                        t.geometry(f"+{cell.winfo_rootx() + 8}+"
                                   f"{cell.winfo_rooty() + cell.winfo_height() + 4}")
                        cell._tip = t
                    except Exception:
                        pass
            for ww in [cell] + parts + [x for w_ in parts for x in w_.winfo_children()]:
                _click(app, ww, _pick)
                ww.bind("<Enter>", lambda e, h=_hover: h(e, True))
                ww.bind("<Leave>", lambda e, h=_hover: h(e, False))
                try:
                    ww.configure(cursor="hand2")
                except Exception:
                    pass
            cell._words = _pred_text(key, c)
            cell._hover_fn = _hover
            all_cells.append(cell)
        _paint()                 # (an answer chosen before »Later« shows at once)
    bar = tk.Frame(outer, bg=bg)
    bar.pack(fill="x", pady=(12, 0))
    note = tk.Label(bar, text="", font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED)
    note.pack(side="left")

    def _seal():
        if not all(v.get() for v in vars_.values()):
            note.configure(text="Choose an answer for every trait first.")
            return
        p["predictions"] = {k: v.get() for k, v in vars_.items()}
        app._active_mission_params = p
        try:
            win.destroy()
        except Exception:
            pass
        try:
            app._toast("Predictions sealed. Now harvest the pods, sow the seeds and see.",
                       level="info", duration=5000)
        except Exception:
            pass
        _refresh_board(app)
        # the harvest that was waiting for the predictions goes ahead now
        act = getattr(app, "_roulette_pending_harvest", None)
        app._roulette_pending_harvest = None
        if callable(act):
            try:
                app.root.after(150, act)
            except Exception:
                pass

    def _upd():
        note.configure(text="")
    mk = getattr(app, "_make_flat_button", None)
    btn = (mk(bar, "Seal predictions", _seal, bg="#7A9A3C", fg="white",
              font=("Segoe UI", 14, "bold")) if mk else
           tk.Button(bar, text="Seal predictions", command=_seal))
    btn.pack(side="right")
    def _keep():
        try:
            q = dict(_rparams(app))
            q["pred_draft"] = {k: v.get() for k, v in vars_.items()}
            app._active_mission_params = q
        except Exception:
            pass

    def _later():
        _later_choice(app, win, bar, bg, "roulette", keep=_keep)

    def _closed():
        import time as _t
        _keep()
        app._roulette_q_closed = _t.time()
        app._roulette_q_wait = 45
        try:
            win.destroy()
        except Exception:
            pass
    win.protocol("WM_DELETE_WINDOW", _closed)

    class _E:
        pass

    def _sweep(e=None):
        try:
            x, y = win.winfo_pointerxy()
        except Exception:
            return
        for cl in all_cells:
            if not getattr(cl, "_hover", False):
                continue
            try:
                inside = (cl.winfo_rootx() <= x < cl.winfo_rootx() + cl.winfo_width()
                          and cl.winfo_rooty() <= y < cl.winfo_rooty() + cl.winfo_height())
            except Exception:
                inside = False
            if not inside:
                ev = _E()
                ev.x_root, ev.y_root = -10000, -10000
                cl._hover_fn(ev, False)
    win.bind("<Motion>", _sweep, add="+")
    win.bind("<Leave>", lambda e: win.after(30, _sweep), add="+")
    later = (mk(bar, "Later", _later, bg="#e0dccf", fg="#333333", font=("Segoe UI", 13))
             if mk else tk.Button(bar, text="Later", command=_later))
    later.pack(side="right", padx=(0, 8))
    try:
        app._center_on_screen(win)
    except Exception:
        pass
    win.lift()
    return win


ROULETTE_PODS = 2                 # pods per cross in the family tree...
ROULETTE_PER_POD = 5              # ...peas each (the tree plant one of them)
_R_HIDDEN = ("pod_shape", "pod_color")   # what plant X (budding) can't show yet


def _r_pair(a, b, loc):
    """A genotype pair, dominant allele first (as the game sorts them)."""
    return tuple(sorted((a, b), key=lambda x: (0 if x == loc else 1, x)))


def _r_dom(pair, loc):
    return loc in pair


def _r_kids(pa, pb, loc):
    return {_r_pair(a, b, loc) for a in pa for b in pb}


def _r_phens(pa, pb, loc):
    return {_r_dom(k, loc) for k in _r_kids(pa, pb, loc)}


def _r_answer(pair, loc):
    if pair[0] != pair[1]:
        return "more_dom"
    return "all_dom" if pair[0] == loc else "all_rec"


def _r_solve(loc, obs, sib_phens, x_seen, selfed=None):
    """The answers (all_dom / more_dom / all_rec) that fit everything the
    player can see for one trait: every ancestor's form, X's own form (if it
    shows), and the forms among each cross's pod-mates (every form a cross
    can give appears among them: the pods are big enough)."""
    G = [(loc, loc), (loc, loc.lower()), (loc.lower(), loc.lower())]
    out = set()
    sf = selfed or {}

    def _self_ok(k, gg):
        return k not in sf or _r_phens(gg, gg, loc) == sf[k]
    for mm in G:
        if _r_dom(mm, loc) != obs["mm"] or not _self_ok("mm", mm):
            continue
        for mf in G:
            if _r_dom(mf, loc) != obs["mf"] or not _self_ok("mf", mf):
                continue
            if _r_phens(mm, mf, loc) != sib_phens["m"]:
                continue
            for fm in G:
                if _r_dom(fm, loc) != obs["fm"] or not _self_ok("fm", fm):
                    continue
                for ff in G:
                    if _r_dom(ff, loc) != obs["ff"] or not _self_ok("ff", ff):
                        continue
                    if _r_phens(fm, ff, loc) != sib_phens["f"]:
                        continue
                    for M in _r_kids(mm, mf, loc):
                        if _r_dom(M, loc) != obs["m"]:
                            continue
                        for F in _r_kids(fm, ff, loc):
                            if _r_dom(F, loc) != obs["f"]:
                                continue
                            if _r_phens(M, F, loc) != sib_phens["x"]:
                                continue
                            for X in _r_kids(M, F, loc):
                                if x_seen and _r_dom(X, loc) != obs["x"]:
                                    continue
                                out.add(_r_answer(X, loc))
    return out


def _r_family(loc, rng, deep):
    """One trait's genotypes for the seven plants of the tree, and the
    pod-mates of each cross ({cross: [pairs]}, the tree plant first).
    deep (Realistic): any grandparents, hybrids included; else true-breeding
    lines (as before)."""
    dom, rec = (loc, loc), (loc.lower(), loc.lower())
    het = (loc, loc.lower())
    n = ROULETTE_PODS * ROULETTE_PER_POD
    if deep:
        G = [dom, het, rec]
        g = {k: rng.choices(G, weights=(3, 4, 3))[0] for k in ("mm", "mf", "fm", "ff")}
        g["m"] = _r_pair(rng.choice(g["mm"]), rng.choice(g["mf"]), loc)
        g["f"] = _r_pair(rng.choice(g["fm"]), rng.choice(g["ff"]), loc)
    else:
        kind = rng.choices(("hybrid", "pure_dom", "pure_rec"), weights=(5, 3, 2))[0]
        if kind == "hybrid":
            a, b = (dom, rec) if rng.random() < 0.5 else (rec, dom)
        elif kind == "pure_dom":
            a = b = dom
        else:
            a = b = rec
        g = {"mm": a, "mf": a, "m": a, "fm": b, "ff": b, "f": b}
    g["x"] = _r_pair(rng.choice(g["m"]), rng.choice(g["f"]), loc)
    sibs = {}
    for cross, (pa, pb, child) in {"m": ("mm", "mf", "m"), "f": ("fm", "ff", "f"),
                                   "x": ("m", "f", "x")}.items():
        want = _r_phens(g[pa], g[pb], loc)
        for _ in range(60):
            others = [_r_pair(rng.choice(g[pa]), rng.choice(g[pb]), loc) for _ in range(n - 1)]
            if {_r_dom(k, loc) for k in others} == want:
                break
        else:
            return None
        sibs[cross] = [g[child]] + others
    # each starting plant's own selfed pod (its line tested, as Mendel did)
    for k in ("mm", "mf", "fm", "ff"):
        want = _r_phens(g[k], g[k], loc)
        for _ in range(60):
            peas = [_r_pair(rng.choice(g[k]), rng.choice(g[k]), loc)
                    for _ in range(ROULETTE_PER_POD)]
            if {_r_dom(x, loc) for x in peas} == want:
                break
        else:
            return None
        sibs["self_" + k] = peas
    return g, sibs


def _r_pure_family(loc, rng):
    pair = (loc, loc) if rng.random() < 0.5 else (loc.lower(), loc.lower())
    n = ROULETTE_PODS * ROULETTE_PER_POD
    g = {k: pair for k in ("mm", "mf", "fm", "ff", "m", "f", "x")}
    out = {c: [pair] * n for c in ("m", "f", "x")}
    for k in ("mm", "mf", "fm", "ff"):
        out["self_" + k] = [pair] * ROULETTE_PER_POD
    return g, out


def _roulette_families(traits, rng, deep):
    """{locus: (genotypes, pod-mates)} for every trait. On Realistic each
    drawn trait is redrawn until its answer follows from what the player
    can see (and, for one of them at least, a hybrid hides in the tree)."""
    for _ in range(400):
        fam, hidden_hybrid = {}, False
        ok = True
        for key, loc in _LOCUS.items():
            if key not in traits:
                fam[loc] = _r_pure_family(loc, rng)
                continue
            target = rng.choice(("all_dom", "more_dom", "all_rec"))
            for _ in range(3000):
                r = _r_family(loc, rng, deep)
                if r is None:
                    continue
                g, sibs = r
                if not deep:
                    break
                obs = {k: _r_dom(v, loc) for k, v in g.items()}
                sp = {c: {_r_dom(k, loc) for k in sibs[c][1:]} for c in ("m", "f", "x")}
                sf = {k: {_r_dom(x, loc) for x in sibs["self_" + k]}
                      for k in ("mm", "mf", "fm", "ff")}
                ans = _r_solve(loc, obs, sp, key not in _R_HIDDEN, sf)
                if ans == {target}:
                    break
            else:
                ok = False
                break
            fam[loc] = (g, sibs)
            if deep and any(g[k][0] != g[k][1] and k in ("mm", "mf", "fm", "ff", "m", "f")
                            for k in g):
                hidden_hybrid = True
        if ok and (hidden_hybrid or not deep):
            return fam
    return fam


def _roulette_genotypes(traits, rng, deep=False):
    """Genotypes for the roulette plant X, its parents M (seed) and F
    (pollen) and their parents, plus the pod-mates of each cross. Casual:
    true-breeding lines (each grandparent like its child), X a hybrid or a
    pure line for each trait drawn. Realistic (deep): hybrids may be
    anywhere; every answer still follows from the tree and its pods.
    Every other trait: one pure form for the whole family."""
    fam = _roulette_families(traits, rng, deep)
    gen = {k: {} for k in ("mm", "mf", "fm", "ff", "m", "f", "x")}
    n = ROULETTE_PODS * ROULETTE_PER_POD
    sibs = {c: [{} for _ in range(n)] for c in ("m", "f", "x")}
    for k in ("mm", "mf", "fm", "ff"):
        sibs["self_" + k] = [{} for _ in range(ROULETTE_PER_POD)]
    for loc, (g, sb) in fam.items():
        for k in gen:
            gen[k][loc] = g[k]
        for c in sibs:
            for i, pair in enumerate(sb[c]):
                sibs[c][i][loc] = pair
    for d in list(gen.values()) + [x for lst in sibs.values() for x in lst]:
        for loc, pair in _FIXED.items():
            d[loc] = pair
    return gen, sibs


def build_roulette_garden(app, traits):
    """The roulette's garden: a single plant, left in the middle row (budding, so
    it flowers and pollinates itself), with its parents and grandparents
    in the archive for the TIE's family tree — and each cross's pods, so its
    Pod Seeds show the plants' pod-mates."""
    import random, sys
    mod = sys.modules.get(type(app).__module__)
    pheno = getattr(mod, "phenotype_from_genotype")
    rows = getattr(mod, "ROWS", 7)
    cols = getattr(mod, "TILES_PER_ROW", 16)
    rng = random.Random()
    deep = _realistic(app)
    gen, sibs = _roulette_genotypes(traits, rng, deep=deep)
    gm, gf, gx = gen["m"], gen["f"], gen["x"]

    def traits_of(g):
        t = dict(pheno(g))
        return t

    arch = app.archive.setdefault("plants", {})
    ids = {}
    for name in ("mm", "mf", "fm", "ff", "m", "f"):
        ids[name] = app._next_id()

    def snap(pid, g, mom, dad, gen_, pod=None):
        t = traits_of(g)
        s = {"id": pid, "generation": gen_, "traits": t, "revealed_traits": dict(t),
             "genotype": {k: tuple(v) for k, v in g.items()},
             "seed_parent_id": mom, "pollen_parent_id": dad,
             "ancestry": [], "paternal_ancestry": []}
        if pod is not None:
            s["source_pod_index"] = pod
        if mom is not None and dad is not None:
            s["mother_id"], s["father_id"] = (min(mom, dad), max(mom, dad)) if mom != dad else (mom, dad)
        else:
            s["mother_id"] = s["father_id"] = None
        arch[str(pid)] = s

    def pods_of(n_):
        """Pod numbers for the peas of one cross (the tree plant's first)."""
        out = [1 + i // ROULETTE_PER_POD for i in range(n_)]
        rng.shuffle(out)
        return out
    pod_m = pods_of(len(sibs["m"]))
    pod_f = pods_of(len(sibs["f"]))
    pod_x = pods_of(len(sibs["x"]))
    # grandparents (Casual: true-breeding lines, like their child)
    snap(ids["mm"], gen["mm"], None, None, "F0")
    snap(ids["mf"], gen["mf"], None, None, "F0")
    snap(ids["fm"], gen["fm"], None, None, "F0")
    snap(ids["ff"], gen["ff"], None, None, "F0")
    snap(ids["m"], gm, ids["mm"], ids["mf"], "F1", pod_m[0])
    snap(ids["f"], gf, ids["fm"], ids["ff"], "F1", pod_f[0])
    # the parents' pod-mates, and X's (grown and gone: in the archive only)
    for g_, mom, dad, gen_, pods in ((sibs["m"], ids["mm"], ids["mf"], "F1", pod_m),
                                     (sibs["f"], ids["fm"], ids["ff"], "F1", pod_f)):
        for i in range(1, len(g_)):
            snap(app._next_id(), g_[i], mom, dad, gen_, pods[i])
    # each starting plant's own selfed pod (its »own harvest« in Pod Seeds)
    for k in ("mm", "mf", "fm", "ff"):
        for g_ in sibs["self_" + k]:
            snap(app._next_id(), g_, ids[k], ids[k], "F1", 1)

    # the plant itself, on the left of garden 1's middle row
    from plant import Plant
    xid = app._next_id()
    for i in range(1, len(sibs["x"])):
        snap(app._next_id(), sibs["x"][i], ids["m"], ids["f"], "F2", pod_x[i])
    xt = traits_of(gx)
    p = Plant(id=xid, env=app.garden, stage=1, generation="F2", traits=dict(xt))
    p.genotype = {k: tuple(v) for k, v in gx.items()}
    p.mother_id, p.father_id = min(ids["m"], ids["f"]), max(ids["m"], ids["f"])
    p.seed_parent_id, p.pollen_parent_id = ids["m"], ids["f"]
    p.source_pod_index = pod_x[0]
    p.selfed = False
    p.health = 100
    p.water = 70
    try:
        from plant import get_lifecycle_settings
        th = get_lifecycle_settings(p.difficulty)["base_thresholds"]
        p.germination_delay = 0
        p.stage = 4
        p.days_since_planting = th[4] + 0.2 * (th[5] - th[4])
    except Exception:
        pass
    # what a budding plant has shown: its seed (sown), its height, and in
    # the bud its flowers' colour and where they sit
    for k in ("seed_shape", "seed_color", "plant_height", "flower_color", "flower_position"):
        p.revealed_traits[k] = xt[k]
    # the middle plot — or the nearest one that is a plain plot (not the
    # beehive or the measuring station)
    # (on the left of the middle row, in the 2nd column: the TIE then fits
    # next to it)
    mid = (rows // 2) * cols + min(1, cols - 1)

    def _plain(i):
        try:
            t = app.tiles[i]
            return (not getattr(t, "special_object", None) and not getattr(t, "locked", False)
                    and getattr(t, "plant", None) is None)
        except Exception:
            return False
    r0, c0 = divmod(mid, cols)
    cands = sorted(range(rows * cols), key=lambda i: (abs(i // cols - r0) + abs(i % cols - c0),
                                                      abs(i % cols - c0)))
    idx = next((i for i in cands if _plain(i)), mid)
    try:
        if getattr(app, "active_plot_index", 0) != 0:
            app._switch_to_plot(0)
    except Exception:
        pass
    app.tiles[idx].plant = p
    try:
        app._force_tile_soil(idx)
    except Exception:
        pass
    try:
        app.archive_snapshot(p)
    except Exception:
        pass
    # nothing else to sow: this plant is the whole garden
    app.available_seeds = 0
    app.harvest_inventory = []
    try:
        app._refresh_seed_counter_var()
    except Exception:
        pass
    app.selected_index = idx
    try:
        app.render_all()
    except Exception:
        pass
    return xid


def roulette_state(app):
    """The wheel's state, kept while the board is rebuilt or reopened."""
    st = getattr(app, "_roulette_state", None)
    if not isinstance(st, dict):
        st = app._roulette_state = {"angle": 90.0, "picked": [], "spinning": False}
    return st


def roulette_panel(app, parent, bg):
    """The wheel, inside the mission card's »Roulette« tab: seven traits,
    spun three times; a trait drawn is locked (it can't come again). Then
    the garden with the single plant opens."""
    import math, random
    outer = tk.Frame(parent, bg=bg)
    tk.Label(outer, text="Spin three times: the three traits you will have to predict.",
             font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED).pack(pady=(0, 6))
    S = 340
    R = 150
    # the wheel on the left, the three places for what it draws on the right
    mid = tk.Frame(outer, bg=bg)
    mid.pack(fill="x")
    wheel_col = tk.Frame(mid, bg=bg)                 # the wheel, its button centred below
    wheel_col.pack(side="left", anchor="n")
    cv = tk.Canvas(wheel_col, width=S, height=S + 14, bg=bg, highlightthickness=0)
    cv.pack()
    keys = [k for k, *_ in TRAITS]
    n = len(keys)
    COLS = ("#c9a3d6", "#e8d27a", "#a9cf7f", "#9fc6a0", "#d9b98a", "#b7d47e", "#d7a7b8")
    st = roulette_state(app)
    picked_box = tk.Frame(mid, bg=bg, width=290)
    picked_box.pack(side="left", fill="y", padx=(24, 0))
    bar = tk.Frame(wheel_col, bg=bg)
    bar.pack(pady=(10, 0))
    cx, cy = S / 2, S / 2 + 12

    def draw():
        cv.delete("all")
        ext = 360.0 / n
        for i, k in enumerate(keys):
            start = st["angle"] + i * ext
            locked = k in st["picked"]
            cv.create_arc(cx - R, cy - R, cx + R, cy + R, start=start, extent=ext,
                          fill=("#d8d2c4" if locked else COLS[i % len(COLS)]),
                          outline="#6b5a44", width=2)
            mid = math.radians(start + ext / 2)
            tx, ty = cx + math.cos(mid) * R * 0.64, cy - math.sin(mid) * R * 0.64
            label = _TRAIT_NAME[k].replace(" ", "\n", 1)
            cv.create_text(tx, ty, text=("\U0001F512\n" if locked else "") + label,
                           font=("Segoe UI", 13, "bold"),
                           fill=("#9a9080" if locked else INK), justify="center")
        cv.create_oval(cx - 18, cy - 18, cx + 18, cy + 18, fill="#8B4226", outline="#5C2810",
                       width=2)
        # the pointer at the top
        cv.create_polygon(cx - 13, 2, cx + 13, 2, cx, 30, fill="#B02A2A", outline="#5C2810",
                          width=2)


    def spin():
        if st["spinning"] or len(st["picked"]) >= 3:
            return
        free = [i for i, k in enumerate(keys) if k not in st["picked"]]
        target = random.choice(free)
        ext = 360.0 / n
        # final angle: the target sector's middle under the pointer
        want = (90.0 - (target * ext + ext / 2)) % 360.0
        cur = st["angle"] % 360.0
        delta = (want - cur) % 360.0 + 360.0 * random.randint(3, 5)
        frames = 70
        st["spinning"] = True
        start_angle = st["angle"]
        try:
            pnl0 = getattr(app, "_roulette_panel", None)
            if pnl0 is not None and pnl0.winfo_exists():
                pnl0._arrows(False)
        except Exception:
            pass

        def live():
            # the panel shown now (the board may have been rebuilt or closed
            # while the wheel turns; the spin goes on all the same)
            pnl = getattr(app, "_roulette_panel", None)
            try:
                return pnl if (pnl is not None and pnl.winfo_exists()) else None
            except Exception:
                return None

        def step(i=0):
            t = (i + 1) / frames
            ease = 1 - (1 - t) ** 3
            st["angle"] = start_angle + delta * ease
            pnl = live()
            if pnl is not None:
                pnl._draw()
            if i + 1 < frames:
                app.root.after(25, lambda: step(i + 1))
            else:
                st["spinning"] = False
                st["picked"].append(keys[target])
                if pnl is not None:
                    pnl._show_picked()
                    pnl._draw()
                    if len(st["picked"]) >= 3:
                        pnl._ready()
                    pnl._arrows(True, delay_ms=1000)
                # the bell rings each time the wheel comes to rest
                try:
                    import sys as _sys
                    _sys.modules.get(type(app).__module__)._play_sound_variant(
                        "bell[12].ogg", volume=1.0)
                except Exception:
                    pass
        step()

    def show_picked():
        """Three places, 1. ? 2. ? 3. ?, filled one by one with the trait
        drawn: its two forms as large icons, its name below."""
        for w in picked_box.winfo_children():
            w.destroy()
        tk.Frame(picked_box, bg=bg, height=16).pack()
        for i in range(3):
            k = st["picked"][i] if i < len(st["picked"]) else None
            slot = tk.Frame(picked_box, bg=bg, width=270, height=100)
            slot.pack(anchor="w", pady=2)
            slot.pack_propagate(False)
            tk.Label(slot, text=f"{i + 1}.", font=("Segoe UI", 20, "bold"),
                     bg=bg, fg=INK, width=2, anchor="e").pack(side="left", anchor="center")
            if k is None:
                tk.Label(slot, text="?", font=("Segoe UI", 34, "bold"), bg=bg,
                         fg="#c9bfa8").pack(side="left", padx=(28, 0))
            else:
                # (a column of fixed width, each picture in a box of the
                # same size: the three pairs line up, whatever the trait)
                col = tk.Frame(slot, bg=bg, width=190, height=96)
                col.pack(side="left", padx=(10, 0))
                col.pack_propagate(False)
                icons = tk.Frame(col, bg=bg)
                icons.pack()
                for f in (_dominant(k), _recessive(k)):
                    cell = tk.Frame(icons, bg=bg, width=58, height=58)
                    cell.pack(side="left", padx=5)
                    cell.pack_propagate(False)
                    try:
                        _photo_label(cell, _trait_pil(k, f, 54, grow=True), bg).pack(expand=True)
                    except Exception:
                        pass
                tk.Label(col, text=_TRAIT_NAME[k].capitalize(), font=("Segoe UI", 14, "bold"),
                         bg=bg, fg=INK).pack()
            if i < 2:
                tk.Frame(picked_box, bg="#e2d8c4", height=1, width=250).pack(anchor="w",
                                                                            padx=(10, 0))

    def go():
        p = dict(_rparams(app))
        p["traits"] = list(st["picked"])
        try:
            p["x"] = build_roulette_garden(app, p["traits"])
        except Exception:
            import logging
            logging.error("Roulette garden failed", exc_info=True)
        app._active_mission_params = p
        app._roulette_state = None
        # the missions board closes: the garden is what matters now
        try:
            bw = getattr(app, "_missions_win", None)
            if bw is not None and bw.winfo_exists():
                bw.destroy()
        except Exception:
            pass
        # real time: one second is one second (the plant grows while you
        # study its family tree; Fast Forward is there when you want it)
        try:
            import sys as _sys
            rt = getattr(_sys.modules.get(type(app).__module__), "SPEED_REAL_TIME_SECS", 3600.0)
            app._set_day_length(rt)
            app.day_length_s = rt
            app.running = True
            app._update_pause_button()
        except Exception:
            pass
        _refresh_board(app)
        try:
            app._toast(f"Plant {p.get('x')} waits on the left of your garden. Study its "
                       "family tree in the TIE.", level="info", duration=6000)
        except Exception:
            pass
        # the TIE opens with plant X's family tree (selected in the garden)
        try:
            app.root.after(400, app._open_tie_for_selected)
        except Exception:
            pass

    mk = getattr(app, "_make_flat_button", None)
    spin_btn = (mk(bar, "Spin the wheel", spin, bg="#7A9A3C", fg="white",
                   font=("Segoe UI", 15, "bold")) if mk else
                tk.Button(bar, text="Spin the wheel", command=spin))
    go_btn = (mk(bar, "Enter the garden", go, bg="#7A9A3C", fg="white",
                 font=("Segoe UI", 15, "bold")) if mk else
              tk.Button(bar, text="Enter the garden", command=go))
    # two green arrows point at »Spin the wheel«, then at »Enter the
    # garden« (they nudge gently towards it)
    arr_l = tk.Label(bar, text="\u25B6", font=("Segoe UI", 20, "bold"), bg=bg, fg="#7A9A3C")
    arr_r = tk.Label(bar, text="\u25C0", font=("Segoe UI", 20, "bold"), bg=bg, fg="#7A9A3C")

    arrows = {"on": not st.get("spinning"), "gen": 0}

    def _arrows(on, delay_ms=0):
        """The arrows shown (green, nudging) or hidden (no animation): while
        the wheel turns they rest, and come back a second after it stops."""
        arrows["gen"] += 1
        g = arrows["gen"]

        def _apply():
            if g != arrows["gen"]:
                return
            arrows["on"] = on
            try:
                for w_ in (arr_l, arr_r):
                    w_.configure(fg=("#7A9A3C" if on else bg))
                if on:
                    _nudge()
                else:
                    arr_l.pack_configure(padx=(0, 4))
                    arr_r.pack_configure(padx=(4, 0))
            except Exception:
                pass
        if delay_ms:
            outer.after(delay_ms, _apply)
        else:
            _apply()

    def _nudge(i=0):
        try:
            if not arr_l.winfo_exists() or not arr_l.winfo_manager() or not arrows["on"]:
                return
            d = 6 if i % 2 else 0
            arr_l.pack_configure(padx=(0, 4 + d))
            arr_r.pack_configure(padx=(4 + d, 0))
            arr_l.after(450, lambda: _nudge(i + 1))
        except Exception:
            pass

    def _show_between(btn):
        """The button, an arrow either side pointing at it."""
        for w_ in (arr_l, spin_btn, go_btn, arr_r):
            w_.pack_forget()
        arr_l.pack(side="left", padx=(0, 4))
        btn.pack(side="left")
        arr_r.pack(side="left", padx=(4, 0))
        _arrows(arrows["on"])
    if len(st["picked"]) >= 3:
        _show_between(go_btn)
    else:
        _show_between(spin_btn)
    draw()
    show_picked()
    def ready():
        _show_between(go_btn)
    outer._arrows = _arrows
    outer._draw = draw
    outer._show_picked = show_picked
    outer._ready = ready
    outer._spin = spin
    outer._go = go
    outer._st = st
    app._roulette_panel = outer
    return outer


def open_roulette(app):
    """After accepting Plant Roulette: the board shows the mission's
    »Roulette« tab with the wheel."""
    tabs = getattr(app, "_missions_tabs", None)
    if not isinstance(tabs, dict):
        tabs = app._missions_tabs = {}
    already = tabs.get("mission_roulette") == "Roulette"
    tabs["mission_roulette"] = "Roulette"
    win = getattr(app, "_missions_win", None)
    try:
        if win is not None and win.winfo_exists():
            if already and getattr(win, "_shown_key", None) == "mission_roulette":
                return win          # the board shows the wheel already
            app._missions_tier = "medium"
            idxs = dict(getattr(app, "_missions_idx", None) or {})
            idxs["medium"] = tier_missions("medium").index(mission_by_key("mission_roulette"))
            app._missions_idx = idxs
            win._fill()
            return win
    except Exception:
        pass
    return open_board(app, focus="mission_roulette", tab="Roulette")


# ---------------------------------------------------------------------------
# Example pictures (below each mission's aim): the game's icons and plants
# ---------------------------------------------------------------------------

EX_ICON = 44                     # icon size in the pictures
EX_ICON_SIZES = (54, 48, 42, 36)   # tried in turn: the largest whose picture fits the card
_EX_SIZE = None                  # while a picture is drawn: every icon at this size


# The plants in the missions' pictures, a little smaller than asked for
_PLANT_EX_SCALE = 0.8


def _is_classic(app):
    return str(getattr(app, "_plant_style", "") or "") == "classic"


def _classic_pil(traits, stage, height):
    """The plant's classic stage picture (as on the plots in the "Classic
    pictures" style): the whole picture `height` px tall — so a seedling
    keeps its size next to a grown plant — trimmed only at the sides."""
    try:
        import types
        from PIL import Image
        from icon_loader import stage_icon_path, stage_icon_path_for_plant
        fake = types.SimpleNamespace(
            stage=stage, alive=True, traits=dict(traits), revealed_traits=dict(traits),
            genotype={}, health=100, pods_remaining=(5 if stage >= 6 else 0), pods_total=5,
            flipped_horizontally=False, fully_harvested=False, emasculated=False,
            days_since_planting=0, stage_thresholds=lambda: [0, 0, 4, 8, 13, 18, 25, 30])
        try:
            path = stage_icon_path_for_plant(fake)
        except Exception:
            path = stage_icon_path(stage)
        im = Image.open(path).convert("RGBA")
        sc = height / float(max(1, im.height))
        im = im.resize((max(1, int(round(im.width * sc))), height), Image.LANCZOS)
        bb = im.getbbox()
        if bb:
            im = im.crop((bb[0], 0, bb[2], im.height))
        return im
    except Exception:
        return None


def _plant_pil(app, traits, stage=6, frac=0.6, height=150):
    """A plant drawn in the player's plant style (pea_render, or the
    classic pictures), as a PIL image about `height` px tall; None if it
    can't be drawn."""
    height = max(16, int(round(height * _PLANT_EX_SCALE)))
    key = ("plant", tuple(sorted(traits.items())), stage, frac, height,
           str(getattr(app, "_plant_style", "grown")))
    if key in _ICON_CACHE:
        return _ICON_CACHE[key].copy()
    if _is_classic(app):
        im = _classic_pil(traits, stage, height)
        if im is not None:
            _ICON_CACHE[key] = im
            return im.copy()
    im = None
    try:
        import pea_render as _pr
        style = str(getattr(app, "_plant_style", "grown") or "grown")
        age = _pr.model_age(stage, frac, 6.0 if stage >= 7 else 0.0)
        im = _pr.plant_image(dict(traits), 7, age, painterly=("painted" in style),
                             staked=("staked" in style), size=max(128, height * 2))
        bb = im.getbbox()
        if bb:
            im = im.crop(bb)
        s = height / float(im.height)
        from PIL import Image
        im = im.resize((max(1, int(im.width * s)), height), Image.LANCZOS)
    except Exception:
        im = None
    if im is not None:
        _ICON_CACHE[key] = im
        return im.copy()
    return None


def _plant_pils_same_scale(app, traits, steps, height=150):
    """Several plants (`steps`: (stage, frac) pairs) drawn at ONE scale,
    standing on the same ground: the tallest is `height` px, a seedling
    stays as small next to it as it is on the garden's plots."""
    key = ("plants_same", tuple(sorted(traits.items())), tuple(steps), height,
           str(getattr(app, "_plant_style", "grown")))
    if key in _ICON_CACHE:
        return [im.copy() if im is not None else None for im in _ICON_CACHE[key]]
    if _is_classic(app):
        # (the classic pictures share one scale already: each whole picture)
        return [_plant_pil(app, traits, stage=st, frac=fr, height=height) for st, fr in steps]
    h0 = height
    height = max(16, int(round(height * _PLANT_EX_SCALE)))
    try:
        import pea_render as _pr
        from PIL import Image
        style = str(getattr(app, "_plant_style", "grown") or "grown")
        raw = []
        for stage, frac in steps:
            age = _pr.model_age(stage, frac, 6.0 if stage >= 7 else 0.0)
            raw.append(_pr.plant_image(dict(traits), 7, age, painterly=("painted" in style),
                                       staked=("staked" in style), size=max(128, height * 2)))
        boxes = [im.getbbox() for im in raw]
        ys = [b for b in boxes if b]
        top, bot = min(b[1] for b in ys), max(b[3] for b in ys)
        s = height / float(max(1, bot - top))
        out = []
        for im, bb in zip(raw, boxes):
            if not bb:
                out.append(None)
                continue
            im = im.crop((bb[0], top, bb[2], bot))
            out.append(im.resize((max(1, int(round(im.width * s))), height), Image.LANCZOS))
    except Exception:
        return [_plant_pil(app, traits, stage=st, frac=fr, height=h0) for st, fr in steps]
    _ICON_CACHE[key] = out
    return [im.copy() if im is not None else None for im in out]


_FULL_DOM = {"flower_color": "purple", "seed_shape": "round", "seed_color": "yellow",
             "plant_height": "tall", "pod_shape": "inflated", "pod_color": "green",
             "flower_position": "axial"}
_FULL_REC = {"flower_color": "white", "seed_shape": "wrinkled", "seed_color": "green",
             "plant_height": "dwarf", "pod_shape": "constricted", "pod_color": "yellow",
             "flower_position": "terminal"}


def _ex_frame(parent, bg):
    return tk.Frame(parent, bg=bg)


def _ex_row(parent, bg, parts, size=EX_ICON):
    """One line of a picture: ("i", trait, form) an icon, ("t", text) a
    word or sign, ("p", PIL image) any picture."""
    row = tk.Frame(parent, bg=bg)
    for part in parts:
        kind = part[0]
        if kind == "i":
            sz = _EX_SIZE or (part[3] if len(part) > 3 else size)
            try:
                _photo_label(row, _trait_pil(part[1], part[2], sz), bg).pack(side="left", padx=2)
            except Exception:
                pass
        elif kind == "f":                 # faded icon
            sz = _EX_SIZE or (part[3] if len(part) > 3 else size)
            try:
                _photo_label(row, _faded(_trait_pil(part[1], part[2], sz)), bg).pack(
                    side="left", padx=2)
            except Exception:
                pass
        elif kind == "p":
            if part[1] is not None:
                _photo_label(row, part[1], bg).pack(side="left", padx=4, anchor="s")
        elif kind == "c":                 # a coloured sign: ("c", text, colour)
            tk.Label(row, text=part[1], font=("Segoe UI", 17, "bold"), bg=bg,
                     fg=part[2]).pack(side="left", padx=4)
        else:
            big = part[2] if len(part) > 2 else 17
            tk.Label(row, text=part[1], font=("Segoe UI", big, "bold"), bg=bg,
                     fg=MUTED).pack(side="left", padx=4)
    return row


def _caption(parent, bg, text):
    tk.Label(parent, text=text, font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED).pack()


def ex_pure_line(app, parent, bg):
    """Two true breeders, each one's own peas all like it, and a hybrid
    that looks the same but whose own peas are mixed."""
    f = _ex_frame(parent, bg)
    k = pure_line_trait(app) or "seed_shape"
    dom, rec = _dominant(k), _recessive(k)
    rows = ((dom, [dom] * 6, True), (rec, [rec] * 6, True),
            (dom, [dom, rec, dom, dom, rec, dom], False))
    for col, kids, ok in rows:
        _ex_row(f, bg, [("i", k, col, 54), ("t", "\u2192 selfed \u2192", 14)]
                + [("i", k, kf, 36) for kf in kids] + [("t", "\u2026")]
                + [("c", "\u2714" if ok else "\u2717", "#4f7a28" if ok else "#B0102C")]
                ).pack(anchor="w", pady=2)
    _caption(f, bg, "\u2714 two true breeders: every child like its parent")
    _caption(f, bg, "\u2717 a hybrid: it looks the same, but its own peas are mixed")
    return f


def ex_seven(app, parent, bg):
    from PIL import Image
    cell, gap = 54, 5
    im = Image.new("RGBA", (len(TRAITS) * (cell + gap) + gap, 2 * (cell + gap) + gap), (0, 0, 0, 0))
    for c, (k, _n, d, r) in enumerate(TRAITS):
        for row, form in enumerate((d, r)):
            ic = _trait_pil(k, form, cell, grow=True)
            im.alpha_composite(ic, (gap + c * (cell + gap) + (cell - ic.width) // 2,
                                    gap + row * (cell + gap) + (cell - ic.height) // 2))
    f = _ex_frame(parent, bg)
    _photo_label(f, im, bg).pack()
    _caption(f, bg, "the seven characters: dominant forms above, recessive below")
    return f


def ex_islands(app, parent, bg):
    from PIL import Image, ImageDraw
    cell, gap = 54, 4
    size = 3 * cell + 4 * gap
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    for r in range(3):
        for c in range(3):
            x, y = gap + c * (cell + gap), gap + r * (cell + gap)
            col = "white" if (r, c) == (1, 1) else "purple"
            dr.rounded_rectangle((x, y, x + cell, y + cell), 7, fill=(150, 112, 76, 255),
                                 outline=((217, 165, 32, 255) if col == "white"
                                          else (120, 88, 60, 255)),
                                 width=(3 if col == "white" else 1))
            ic = _trait_pil("flower_color", col, cell - 10)
            im.alpha_composite(ic, (x + (cell - ic.width) // 2, y + (cell - ic.height) // 2))
    f = _ex_frame(parent, bg)
    _photo_label(f, im, bg).pack()
    _caption(f, bg, f"one island: make {ISLANDS_NEED}")
    return f


def ex_reciprocal(app, parent, bg):
    f = _ex_frame(parent, bg)
    for m_, d_ in (("white", "purple"), ("purple", "white")):
        _ex_row(f, bg, [("t", "♀", 20), ("i", "flower_color", m_), ("t", "×", 20),
                        ("t", "♂", 20), ("i", "flower_color", d_), ("t", "→", 20)]
                + [("i", "flower_color", "purple", 36)] * 4).pack(anchor="w", pady=2)
    _caption(f, bg, "both ways round: the same children")
    return f


def ex_dominance(app, parent, bg):
    f = _ex_frame(parent, bg)
    k = chosen_trait(app, DOM_KEY) or "flower_color"
    dom, rec = _dominant(k), _recessive(k)
    _ex_row(f, bg, [("t", "P ", 15), ("i", k, dom), ("t", "\u00d7", 20),
                    ("i", k, rec), ("t", "\u2192 F1", 15)]
            + [("i", k, dom)] * 4).pack(anchor="w", pady=2)
    _caption(f, bg, "every hybrid shows the dominant form")
    return f


def ex_three_to_one(app, parent, bg):
    f = _ex_frame(parent, bg)
    _ex_row(f, bg, [("t", "P ", 15), ("i", "seed_color", "yellow"), ("t", "\u00d7", 20),
                    ("i", "seed_color", "green"), ("t", "\u2192 F1", 15)]).pack(anchor="w", pady=2)
    _ex_row(f, bg, [("t", "F1", 15), ("i", "seed_color", "yellow"),
                    ("t", "\u2192 selfed \u2192 F2", 15)]).pack(anchor="w", pady=2)
    _ex_row(f, bg, [("t", "F2", 15)] + [("i", "seed_color", "yellow")] * 3
            + [("i", "seed_color", "green"), ("t", "3 : 1", 18)]).pack(anchor="w", pady=2)
    _caption(f, bg, "the green comes back in one of four grandchildren")
    return f


def ex_test_cross(app, parent, bg):
    f = _ex_frame(parent, bg)
    _ex_row(f, bg, [("t", "hybrid", 14), ("i", "flower_color", "purple"), ("t", "×", 20),
                    ("i", "flower_color", "white"), ("t", "→", 20),
                    ("i", "flower_color", "purple"), ("i", "flower_color", "purple"),
                    ("i", "flower_color", "white"), ("i", "flower_color", "white"),
                    ("t", "1 : 1", 18)]).pack(anchor="w", pady=2)
    _caption(f, bg, "a hybrid crossed with the recessive form: half and half")
    return f


def ex_dominant_seven(app, parent, bg):
    """All seven dominant forms, as large as in ex_hidden_seven."""
    from PIL import Image
    cell, gap = 54, 5
    im = Image.new("RGBA", (len(TRAITS) * (cell + gap) + gap, cell + 2 * gap), (0, 0, 0, 0))
    for c, (k, _n, d, r) in enumerate(TRAITS):
        ic = _trait_pil(k, d, cell, grow=True)
        im.alpha_composite(ic, (gap + c * (cell + gap) + (cell - ic.width) // 2,
                                gap + (cell - ic.height) // 2))
    f = _ex_frame(parent, bg)
    _photo_label(f, im, bg).pack()
    _caption(f, bg, "all seven dominant forms in one plant")
    return f


def ex_hidden_seven(app, parent, bg):
    from PIL import Image
    cell, gap = 54, 5
    im = Image.new("RGBA", (len(TRAITS) * (cell + gap) + gap, cell + 2 * gap), (0, 0, 0, 0))
    for c, (k, _n, d, r) in enumerate(TRAITS):
        ic = _trait_pil(k, r, cell, grow=True)
        im.alpha_composite(ic, (gap + c * (cell + gap) + (cell - ic.width) // 2,
                                gap + (cell - ic.height) // 2))
    f = _ex_frame(parent, bg)
    row = tk.Frame(f, bg=bg)
    row.pack()
    _photo_label(row, im, bg).pack(side="left")
    _caption(f, bg, "all seven recessive forms in one plant")
    return f


def _wheel_pil(size=150):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (size, size + 14), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    cols = [(201, 163, 214), (232, 210, 122), (169, 207, 127), (159, 198, 160),
            (217, 185, 138), (183, 212, 126), (215, 167, 184)]
    n = len(cols)
    box = (6, 18, size - 6, size + 6)
    for i, c in enumerate(cols):
        dr.pieslice(box, -90 + i * 360 / n, -90 + (i + 1) * 360 / n, fill=c + (255,),
                    outline=(107, 90, 68, 255), width=2)
    cx, cy = size / 2, (box[1] + box[3]) / 2
    dr.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), fill=(139, 66, 38, 255))
    dr.polygon([(cx - 9, 2), (cx + 9, 2), (cx, 22)], fill=(176, 42, 42, 255),
               outline=(92, 40, 16, 255))
    return im


def ex_roulette(app, parent, bg):
    f = _ex_frame(parent, bg)
    pl = _plant_pil(app, _FULL_DOM, stage=4, frac=0.5, height=120)
    _ex_row(f, bg, [("p", _wheel_pil(140)), ("t", "→", 20), ("p", pl), ("t", "→", 20),
                    ("i", "flower_color", "purple", 40), ("t", "?", 24),
                    ("i", "flower_color", "white", 40)]).pack()
    _caption(f, bg, "spin, study the family tree, predict the offspring")
    return f


def ex_close_ratio(app, parent, bg):
    f = _ex_frame(parent, bg)
    _ex_row(f, bg, [("i", "seed_shape", "round"), ("t", "5474", 17), ("t", ":", 17),
                    ("i", "seed_shape", "wrinkled"), ("t", "1850", 17),
                    ("t", "= 2.96 : 1", 17)]).pack(anchor="w", pady=2)
    _ex_row(f, bg, [("i", "seed_color", "yellow"), ("t", "6022", 17), ("t", ":", 17),
                    ("i", "seed_color", "green"), ("t", "2001", 17),
                    ("t", "= 3.01 : 1", 17)]).pack(anchor="w", pady=2)
    _caption(f, bg, "Mendel's own counts")
    return f


def ex_true_to_type(app, parent, bg):
    f = _ex_frame(parent, bg)
    target = _targets(app) if active_mission(app) is mission_by_key("mission_true_to_type") else []
    if target:
        parts = []
        for k, form in target:
            parts.append(("i", k, form))
        tr = dict(_FULL_DOM)
        tr.update({k: form for k, form in target})
        pl = _plant_pil(app, tr, stage=6, frac=0.7, height=120)
        _ex_row(f, bg, parts + [("t", "→", 20), ("p", pl)]).pack()
        _caption(f, bg, "your three traits, bred true")
    else:
        _ex_row(f, bg, [("t", "?", 28), ("t", "+", 20), ("t", "?", 28), ("t", "+", 20),
                        ("t", "?", 28), ("t", "→", 20),
                        ("p", _plant_pil(app, _FULL_DOM, stage=6, frac=0.7, height=110))]).pack()
        _caption(f, bg, "three traits drawn when you accept, bred into one true-breeding line")
    return f


def ex_contrast(app, parent, bg):
    f = _ex_frame(parent, bg)
    k = chosen_trait(app, "mission_contrast") or "seed_color"
    a, b = _dominant(k), _recessive(k)
    _ex_row(f, bg, [("i", k, a, 54), ("t", "\u00d7", 22), ("i", k, b, 54),
                    ("t", "\u2192", 22), ("t", "?", 30)]).pack()
    _caption(f, bg, "the two forms of one trait, crossed")
    return f


def ex_self_generations(app, parent, bg):
    f = _ex_frame(parent, bg)
    for col in GENS_COLORS:
        parts = []
        for g in range(1, SELF_GENERATIONS + 1):
            if g > 1:
                parts.append(("t", "\u2192", 15))
            parts += [("t", str(g), 15), ("i", "flower_color", col, 36)]
            if g > 1:
                parts.append(("t", f"\u00d7{GENS_SIBLINGS}", 11))
        parts.append(("t", "?", 17))
        _ex_row(f, bg, parts).pack(anchor="w")
    _caption(f, bg, f"two lines, each from its own seeds, {GENS_SIBLINGS} plants a generation: "
                    "did each keep its colour?")
    return f


def ex_season(app, parent, bg):
    f = _ex_frame(parent, bg)
    tr = dict(_FULL_DOM)
    parts = []
    # (one scale for all five: the seedling as small as on a plot)
    pics = _plant_pils_same_scale(app, tr, [(st, 0.5) for st in (2, 4, 5, 6, 7)],
                                  height=_EX_SIZE * 2 if _EX_SIZE else 96)
    for i, pic in enumerate(pics):
        if i:
            parts.append(("t", "→", 18))
        parts.append(("p", pic))
    _ex_row(f, bg, parts).pack()
    _caption(f, bg, "from seed to ripe pods, five plants")
    return f


def ex_wrinkled(app, parent, bg):
    f = _ex_frame(parent, bg)
    k = chosen_trait(app, "mission_wrinkled")
    k = k if k in ("seed_shape", "seed_color") else "seed_shape"
    d, r = _dominant(k), _recessive(k)
    # one grid: the parents in one column, the peas of both rows in the
    # same columns, every pea the same size. The round (yellow) parent may
    # hide the other form: its pea that could come up so is shown faded.
    grid = tk.Frame(f, bg=bg)
    grid.pack(pady=2)
    PARENT, PEA = 46, 36
    rows = ((r, [r] * 6, ()), (d, [d, d, d, r, d, d], (3,)))
    for y, (par, peas, maybe) in enumerate(rows):
        try:
            _photo_label(grid, _trait_pil(k, par, PARENT, grow=True), bg).grid(
                row=y, column=0, padx=(0, 4), pady=3)
        except Exception:
            pass
        tk.Label(grid, text="\u2192 selfed \u2192", font=("Segoe UI", 14, "bold"), bg=bg,
                 fg=MUTED).grid(row=y, column=1, padx=4)
        for x, form in enumerate(peas):
            try:
                im = _trait_pil(k, form, PEA, grow=True)
                if x in maybe:
                    # (see-through, in its own colour: it may come up)
                    a_ = im.getchannel("A").point(lambda v: int(v * 0.4))
                    im.putalpha(a_)
                _photo_label(grid, im, bg).grid(row=y, column=2 + x, padx=3, pady=3)
            except Exception:
                pass
    _caption(f, bg, f"the {r} form always breeds true; a {d} pea may hide it")
    return f


def ex_mixed_pod(app, parent, bg):
    f = _ex_frame(parent, bg)
    rows = tk.Frame(f, bg=bg)             # (the two rows aligned on the left)
    rows.pack()
    _ex_row(rows, bg, [("i", "pod_shape", "inflated", 54), ("t", "→", 20),
                       ("i", "seed_shape", "round", 40), ("i", "seed_shape", "wrinkled", 40),
                       ("i", "seed_shape", "round", 40), ("i", "seed_shape", "round", 40),
                       ("i", "seed_shape", "wrinkled", 40)]).pack(anchor="w")
    # a dotted line between the two traits
    dl = tk.Canvas(rows, width=1, height=7, bg=bg, highlightthickness=0, bd=0)
    dl.pack(fill="x", pady=(4, 0))
    dl.bind("<Configure>", lambda e: (dl.delete("all"),
                                      dl.create_line(4, 3, e.width - 4, 3, fill="#c9bb9c",
                                                     dash=(2, 4), width=2)))
    _ex_row(rows, bg, [("i", "pod_shape", "inflated", 54), ("t", "→", 20),
                    ("i", "seed_color", "yellow", 40), ("i", "seed_color", "green", 40),
                    ("i", "seed_color", "yellow", 40), ("i", "seed_color", "yellow", 40),
                    ("i", "seed_color", "green", 40)]).pack(anchor="w", pady=(2, 0))
    _caption(f, bg, "one pod, two kinds of pea")
    return f


def _bud_open_pics(size):
    """The flower row's own pictures: a purple bud and an open purple
    flower (PIL, size high) — or (None, None)."""
    from PIL import Image
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    out = []
    for nm in ("bud_purple.png", "flower_color_purple.png"):
        try:
            im = Image.open(os.path.join(here, "icons", nm)).convert("RGBA")
            bb = im.getchannel("A").getbbox()
            if bb:
                im = im.crop(bb)
            k = size / max(im.size)
            out.append(im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))),
                                 Image.LANCZOS))
        except Exception:
            out.append(None)
    return out[0], out[1]


def _bud_open_panel(parent, bg, size=64, tops=None):
    """Bud ✔ (emasculate now) beside open flower ✗ (too late); tops: a
    picture above each (the plants they sit on)."""
    bud, opn = _bud_open_pics(size)
    row = tk.Frame(parent, bg=bg)
    tops = list(tops or [None, None])
    for col, (im, mark, colr, line1, line2) in enumerate((
            (bud, "\u2714", "#4f7a28", "a bud", "emasculate now"),
            (opn, "\u2717", "#B0102C", "open", "too late: it has pollinated itself"))):
        cell = tk.Frame(row, bg=bg)
        cell.grid(row=0, column=col, padx=22, sticky="n")
        if tops[col] is not None:
            _photo_label(cell, tops[col], bg).pack()
        box = tk.Frame(cell, bg=bg, height=size + 8, width=size + 30)
        box.pack()
        box.pack_propagate(False)
        if im is not None:
            _photo_label(box, im, bg).place(relx=0.5, rely=0.5, anchor="center")
        head = tk.Frame(cell, bg=bg)
        head.pack(pady=(4, 0))
        tk.Label(head, text=mark, font=("Segoe UI", 17, "bold"), bg=bg, fg=colr).pack(side="left")
        tk.Label(head, text=line1, font=("Segoe UI", 14, "bold"), bg=bg, fg=INK).pack(side="left",
                                                                                     padx=(4, 0))
        tk.Label(cell, text=line2, font=("Segoe UI", 12, "italic"), bg=bg, fg=MUTED,
                 wraplength=170, justify="center").pack()
    return row


def ex_just_in_time(app, parent, bg):
    """What the flower row shows: a bud (in time) and an open flower (too
    late), with the plants they sit on above them."""
    f = _ex_frame(parent, bg)
    tr = dict(_FULL_DOM)
    h = _EX_SIZE * 2 if _EX_SIZE else 100
    try:
        tops = [_plant_pil(app, tr, stage=4, frac=0.0, height=h),
                _plant_pil(app, tr, stage=5, frac=0.4, height=h)]
    except Exception:
        tops = None
    _bud_open_panel(f, bg, tops=tops).pack(pady=(2, 0))
    _caption(f, bg, "in the flower row of the Inspect window: take only buds")
    return f


def ex_weevils(app, parent, bg):
    f = _ex_frame(parent, bg)
    from PIL import Image
    import os, sys
    parts = []
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        pth = None
        for d in (os.path.join(here, "icons", "wildlife"),
                  os.path.join(getattr(sys.modules.get(type(app).__module__), "ICONS_DIR",
                                       here), "wildlife")):
            cand = os.path.join(d, "bruchus_pisi_frame1.png")
            if os.path.exists(cand):
                pth = cand
                break
        if pth:
            b = Image.open(pth).convert("RGBA")
            bb = b.getbbox()
            if bb:
                b = b.crop(bb)
            sz = _EX_SIZE or 48
            k = sz / float(max(b.width, b.height))
            b = b.resize((max(1, int(b.width * k)), max(1, int(b.height * k))),
                         Image.NEAREST if k >= 2 else Image.LANCZOS)
            parts = [("p", b)] * 3 + [("t", "→", 18)]
    except Exception:
        parts = []
    # the helix in small: purple and white flowers
    _ex_row(f, bg, parts + [("i", "flower_color", "purple", 40), ("i", "flower_color", "white", 40),
                            ("i", "flower_color", "purple", 40)]).pack()
    _caption(f, bg, f"catch {WEEVIL_NEED} weevils ({WEEVIL_HARD_NEED} on Realistic) before "
                    "they creep into the flowers")
    return f


def crow_pil(pose="stand", h=48, pea=None, flip=False):
    """A crow of birds.py as a PIL picture, h pixels tall (cropped to it)."""
    try:
        import birds as _b
        from PIL import Image
        big = _b._draw_pose(pose, _b.CROW, K=4, pea=pea)
        bb = big.getbbox()
        if bb:
            big = big.crop(bb)
        k = h / float(big.height)
        im = big.resize((max(1, int(big.width * k)), max(1, int(h))), Image.LANCZOS)
        return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im
    except Exception:
        return None


def ex_crows(app, parent, bg):
    """Crows coming in, one digging, one off with a pea."""
    f = _ex_frame(parent, bg)
    h = int((_EX_SIZE or 44) * 0.6)            # (the crows half as tall as they were)
    parts = [("p", crow_pil("glide", int(h * 0.8))),
             ("p", crow_pil("flap_down", int(h * 0.85), flip=True)),
             ("p", crow_pil("peck", h)),
             ("p", crow_pil("stand", h, pea="yellow", flip=True))]
    _ex_row(f, bg, parts).pack()
    _caption(f, bg, "one crow, then two, … up to ten at once: click them away, save the peas")
    return f


def ex_hybrid_alive(app, parent, bg):
    """The line kept alive: in each generation the ringed plant, a hybrid
    found by its own offspring, gives the next one (mission_diagrams)."""
    f = _ex_frame(parent, bg)
    try:
        import mission_diagrams as _md
        c = _md.hybrid_line_picture(f, bg)
        if c is not None:
            c.pack()
    except Exception:
        import logging
        logging.debug("hybrid line picture", exc_info=True)
    _caption(f, bg, "ringed: a hybrid, found by its own offspring; its seeds make the next generation")
    return f


def ex_dihybrid(app, parent, bg):
    f = _ex_frame(parent, bg)
    parts = []
    for sh, co, n in (("round", "yellow", "9"), ("round", "green", "3"),
                      ("wrinkled", "yellow", "3"), ("wrinkled", "green", "1")):
        if parts:
            parts.append(("t", ":", 20))
        parts += [("i", "seed_shape", sh, 38), ("i", "seed_color", co, 38), ("t", n, 18)]
    _ex_row(f, bg, parts).pack()
    _caption(f, bg, "two traits, each going its own way: 9 : 3 : 3 : 1")
    return f


def ex_one_two_one(app, parent, bg):
    """The F2 of a yellow × green cross, 3 : 1 — the three yellow peas look
    alike, and an arrow from each to its own peas: question marks."""
    from PIL import ImageTk
    f = _ex_frame(parent, bg)
    W, H, S = 470, 178, 30
    c = tk.Canvas(f, width=W, height=H, bg=bg, highlightthickness=0, bd=0)
    c.pack(anchor="w")
    keep = []

    def pea(x, y, form):
        ph = ImageTk.PhotoImage(_trait_pil("seed_color", form, S), master=c)
        keep.append(ph)
        c.create_image(x, y, image=ph)
    ys, yq = 62, 140                      # the F2 row, the question marks
    xs = (190, 230, 270)                  # the yellow ones; the green one apart
    xg = 345
    lx = 150                              # the labels on the left end here
    big = ("Segoe UI", 16, "bold")
    lab = ("Segoe UI", 13, "bold")
    c.create_text(xs[1], 12, text="3", font=big, fill=INK)
    c.create_text((xs[2] + xg) / 2, 12, text=":", font=big, fill=INK)
    c.create_text(xg, 12, text="1", font=big, fill=INK)
    c.create_text(xs[1], 35, text="(all alike to look at)", font=("Segoe UI", 11, "bold"),
                  fill=MUTED)
    c.create_text(lx, ys, text="F2", font=("Segoe UI", 15, "bold"), fill=MUTED, anchor="e")
    c.create_text(lx, (ys + 20 + yq - 18) / 2, text="selfed", font=("Segoe UI", 12, "italic"),
                  fill=MUTED, anchor="e")
    c.create_text(lx, yq, text="F3", font=("Segoe UI", 15, "bold"), fill=MUTED, anchor="e")
    c.create_text(lx, yq + 22, text="their own peas", font=("Segoe UI", 11, "bold"),
                  fill=MUTED, anchor="e")
    for x in xs:
        pea(x, ys, "yellow")
        c.create_line(x, ys + 20, x, yq - 18, fill=MUTED, width=2, arrow="last",
                      arrowshape=(9, 10, 4))
        c.create_text(x, yq, text="?", font=("Segoe UI", 20, "bold"), fill="#8B4226")
    pea(xg, ys, "green")
    c._keep = keep
    _caption(f, bg, "Which of them breed true? Only their own peas can tell.")
    return f


def ex_backcross(app, parent, bg):
    """The double backcross as in Mendel's own experiment: the hybrid round
    yellow × wrinkled green, and the four kinds of peas it gives."""
    f = _ex_frame(parent, bg)
    _ex_row(f, bg, [("t", "hybrid", 14), ("i", "seed_shape", "round", 38),
                    ("i", "seed_color", "yellow", 38), ("t", "\u00d7", 20),
                    ("i", "seed_shape", "wrinkled", 38), ("i", "seed_color", "green", 38),
                    ("t", "recessive parent", 14)]).pack(anchor="center", pady=2)
    parts = []
    for sh, co, n in (("round", "yellow", "1"), ("round", "green", "1"),
                      ("wrinkled", "yellow", "1"), ("wrinkled", "green", "1")):
        if parts:
            parts.append(("t", ":", 20))
        parts += [("i", "seed_shape", sh, 38), ("i", "seed_color", co, 38), ("t", n, 18)]
    _ex_row(f, bg, [("t", "\u2192", 20)] + parts).pack(anchor="center", pady=2)
    _caption(f, bg, "every combination the hybrid carries, equally often: 1 : 1 : 1 : 1")
    return f


EXAMPLES = {
    "mission_pure_line": ex_pure_line, "mission_seven": ex_seven,
    "mission_contrast": ex_contrast, "mission_self_generations": ex_self_generations,
    "mission_season": ex_season, "mission_wrinkled": ex_wrinkled,
    "mission_mixed_pod": ex_mixed_pod, "mission_just_in_time": ex_just_in_time,
    "mission_weevils": ex_weevils, CROW_KEY: ex_crows,
    "mission_islands": ex_islands, "mission_reciprocal": ex_reciprocal,
    "mission_dominance": ex_dominance,
    "mission_three_to_one": ex_three_to_one, "mission_test_cross": ex_test_cross,
    "mission_hidden_seven": ex_hidden_seven, "mission_roulette": ex_roulette,
    "mission_dominant_seven": ex_dominant_seven,
    "mission_close_ratio": ex_close_ratio, "mission_true_to_type": ex_true_to_type,
    HYB_KEY: ex_hybrid_alive, "mission_dihybrid": ex_dihybrid,
    "mission_backcross": ex_backcross, "mission_one_two_one": ex_one_two_one,
}


# ---------------------------------------------------------------------------
# The missions
# ---------------------------------------------------------------------------

TIERS = ("easy", "medium", "hard")
TIER_NAMES = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}

MISSIONS = [
    # ---------------- easy ----------------
    {
        "key": "mission_season",
        "tier": "easy",
        "title": "A Season in the Garden",
        "short": "A Season in the Garden",
        "aim": (f"Raise {SEASON_NEED} pea plants from the seed to ripe pods: sprouting, buds, "
                "flowers, pods, ripe seeds."),
        "background": (
            "Before Mendel counted a single pea, he was a gardener. A pea needs about three "
            "months from sowing to ripe seed, and in that time it wants water but not wet "
            "feet, sun but not drought."),
        "steps": [
            f"You get {SEASON_NEED} seeds, one for each plant: sow them all (Plant). Lose "
            "one, and the mission is lost too.",
            "Water them when the soil gets dry (the blue bar under each plant), but not too "
            "much: soaking-wet soil harms them too.",
            f"Whenever all {SEASON_NEED} reach a new stage (sprouting, buds, flowers, pods, "
            "ripe seeds), time stops and Cyril asks which stage it is.",
            f"Needed: {SEASON_NEED} plants with ripe pods, every stage named, with at most "
            f"{SEASON_MISTAKES} names wrong or skipped.",
            "Fast Forward and \u00bbSkip to sunny day\u00ab are off during this mission: "
            "live through the season with your plants. A faster speed is allowed.",
        ],
        "setup": setup_season,
        "check": check_season,
        "failed_text": lambda app: (
            ("Your plants made it through the whole season, Gregor, but you named their "
             "stages wrongly too often. A gardener must know what he sees. Start again "
             "and look closely each time.")
            if ((getattr(app, "_active_mission_params", None) or {}).get("fail_why")
                == "mistakes") else
            ("A plant lost, Gregor, and no seed left to take its place. Every one of the "
             "five needed you. Start again and try once more: water when the "
             "soil is dry, and not too much.")),
        "achievement": "A Season in the Garden",
        "congrats": ("Ripe pods on every one of them! That is a whole season of a pea's life, "
                     "Gregor: from a dry seed to a dry seed again."),
    },
    {
        "key": "mission_pure_line",
        "tier": "easy",
        "title": "True Breeders",
        "short": "True Breeders",
        "aim": ("Sow the seed merchant's peas and find two true breeders, one for each form "
                "of seed shape (or seed colour): plants whose own peas all look like the pea "
                "they grew from. Then answer Abbot Cyril's questions."),
        "aim_active": ("Sow the seed merchant's peas and find two true breeders for {trait}, "
                       "one for each form: plants whose own peas all look like the pea they "
                       "grew from. Then answer Abbot Cyril's questions."),
        "choose_trait": True,
        "choose_from": PURE_TRAITS,
        "choose_default": "seed_shape",
        "setup": setup_pure_line,
        "background": (
            "Before any crossing, Mendel tested his peas. He obtained 34 varieties from "
            "seed merchants and grew them for two years, keeping only those that bred true "
            "year after year; 22 of them became his experimental plants."),
        "quote": ("\u201cThe experimental plants must necessarily possess constant "
                  "differentiating characters.\u201d"),
        "quote_src": "Gregor Mendel, Experiments in Plant Hybridisation (1866)",
        "steps": [
            "Sow all six peas from the seed merchant: press Plant, choose »Seed merchant's "
            "peas« and click six plots. Three are of each form, e.g. round and wrinkled.",
            "Peas pollinate themselves, inside the closed flower: just water and wait. "
            "\u25b6\u25b6 (Fast Forward) skips ahead.",
            "When a plant's pods are ripe, select it and press S (Shift+S for all its pods). "
            "Its own peas are its offspring, and their look shows at once: no need to sow them.",
            f"A true breeder: {PURE_NEED} of its own peas (about three pods), all like the pea "
            "it grew from. Needed: one for each form.",
            "Once a plant's own peas tell, it goes into your notebook by itself: a note on the "
            "plant, with the golden quill on its plot (point at it to read, click it for its "
            "traits).",
            "Watch out: a pea can look right and still be a hybrid. Your notebook will show it.",
            "Then Abbot Cyril asks three questions about true breeders: answer all of them "
            "rightly to complete the mission.",
            "Your two true breeders (and the plants grown from their own peas) count as "
            "proven for Mendel's laws later on.",
        ],
        "check": check_pure_line,
        "example": pure_line_example,
        "achievement": "True Breeders",
        "congrats": ("Every child just like its parent, in both lines! True breeders, Gregor: "
                     "material you can trust. Mendel spent two whole years making sure of his."),
    },
    {
        "key": "mission_just_in_time",
        "tier": "easy",
        "title": "Just in Time",
        "short": "Just in Time",
        "aim": (f"Emasculate a bud on each of {JUST_NEED} plants, before the flowers open."),
        "background": (
            "A pea flower dusts its own stigma before it even opens. Whoever wants to cross "
            "it must remove the anthers early, from the closed bud, as Mendel did, or the "
            "flower has already pollinated itself."),
        "steps": [
            "Grow plants until the first buds appear.",
            "Select a plant, click \u00bbEmasculate\u00ab and choose a flower that is still "
            "a bud.",
            f"Needed: at least one bud emasculated on each of {JUST_NEED} plants (several "
            "buds of one plant count once). Choose an open flower and Abbot Cyril stops you "
            "once; the next open flower ends the mission.",
        ],
        "check": check_just_in_time,
        "failed_text": ("Sorry, Gregor: that flower was already open. Its own pollen was on the "
                        "stigma before you came, so a cross from it would be spoiled. You will "
                        "have to start the mission again, and take only buds this time."),
        "achievement": "Just in Time",
        "congrats": ("Three buds, all in good time! An open flower would have been too late: "
                     "its own pollen would already be on the stigma."),
    },
    {
        "key": "mission_weevils",
        "tier": "easy",
        "title": "Weevil Patrol",
        "short": "Weevil Patrol",
        "aim": (f"A garden coming into flower, laid out as a double helix, and pea weevils "
                f"everywhere: catch {WEEVIL_NEED} of them ({WEEVIL_HARD_NEED} on Realistic, "
                "where they come in greater numbers and faster) before they creep into the "
                "flowers."),
        "background": (
            "Mendel feared the pea weevil, Bruchus pisi: it creeps into the flowers to eat "
            "the pollen and may carry pollen from one flower to another, spoiling a careful "
            "cross. He named it in his paper; in his garden it rarely did harm, but he kept "
            "watch."),
        "steps": [
            "The new garden starts on a sunny June morning, purple and white, at a pace of "
            "1 sec = 1 hour: mostly buds (three in four), the first flowers open. The buds "
            "are what your crosses are made from, so they matter most. The bed holds still "
            "until the patrol is done.",
            "Click a weevil to catch it, before it creeps into a bud or flower. The jar on "
            "Mendel's picture counts the weevils caught, the bud beside it those that got in.",
            "Every plant a weevil got into is marked with a quill. Once you have caught "
            "enough, no more come: then remove the spoiled flowers in the Inspect window "
            "(each is marked with a little beetle).",
            f"Needed: {WEEVIL_NEED} weevils caught, {WEEVIL_HARD_NEED} on Realistic, and every "
            "spoiled flower removed.",
            f"At most {WEEVIL_IN_PER_DAY} weevils get in on one day, but the patrol fails "
            f"once {WEEVIL_FAIL_IN} have got in ({WEEVIL_HARD_FAIL_IN} on Realistic). Time "
            "can't be paused while the weevils come.",
            "Tip: watch for the weevils walking towards a bud, and catch those first. If the "
            "patrol fails, the marked plants keep their quills: remove the spoiled flowers "
            "all the same.",
            f"On Realistic the weevils come more often, up to seven at once, and they are "
            "quicker on their feet.",
        ],
        "setup": setup_weevils,
        "after_accept": build_weevil_garden,
        "check": check_weevils,
        "failed_text": weevil_failed_text,
        "achievement": "Weevil Patrol",
        "congrats": (lambda app: f"{_weevil_need(getattr(app, '_active_mission_params', None) or {})} "
                     "weevils caught! Not one of your crosses will be spoiled by them. Keeping "
                     "your experiments clean is half the work, Gregor."),
    },
    {
        "key": CROW_KEY,
        "tier": "easy",
        "bonus": True,              # (a game: the Law of Dominance doesn't wait for it)
        "title": "Crow Patrol",
        "short": "Crow Patrol",
        "aim": ("Freshly sown peas, laid out in a pattern, and hungry crows: first one, then "
                f"two, up to {CROW_WAVES} at once. Scare them off and save at least half "
                "of the peas (two thirds on Realistic)."),
        "background": (
            "Crows and rooks follow the sower: a freshly sown pea lies just under the "
            "soil, and a crow finds it at once. In Mendel's day boys were paid a few "
            "kreuzer to keep the birds off the newly sown fields."),
        "steps": [
            "The new garden starts on a sunny April morning, the peas already sown in a "
            "pattern (a new one every time, always with the same number of peas).",
            f"The crows come in {CROW_WAVES} waves: one crow, then two, three ... up to "
            f"{CROW_WAVES}. Each one is after a pea of its own.",
            "Click a crow to scare it off, before it has dug up its pea.",
            f"Needed: at least half of the peas still in the ground after wave {CROW_WAVES}. "
            "Your best result is kept.",
            "On Realistic: two thirds of the peas to save, and the crows are bolder (they "
            "dig sooner) and come with shorter breaks between the waves.",
        ],
        "diagram": "diagram_crow_waves",
        "setup": setup_crows,
        "after_accept": build_crow_garden,
        "check": check_crows,
        "failed_text": crow_failed,
        "achievement": "Crow Patrol",
        "congrats": crow_congrats,
    },
    {
        "key": "mission_seven",
        "tier": "easy",
        "title": "The Magnificent Seven",
        "short": "Magnificent Seven",
        "aim": ("Sow last year's harvest, find both forms of each of Mendel's seven characters "
                "among its plants and name each one in your notebook: fourteen forms in all."),
        "background": (
            "Out of the many differences between his pea varieties Mendel chose seven that "
            "come in two clearly distinct forms: the shape and colour of the seed, the "
            "colour of the flower, the shape and colour of the pod, where the flowers sit "
            "and the length of the stem."),
        "setup": setup_seven,
        "steps": [
            "Sow last year's harvest: press Plant, choose \u00bbLast year's harvest\u00ab and "
            "click twelve plots. Every one of the fourteen forms is among them.",
            "Seed shape and colour you see on the pea at once; the height shows as the plants "
            "grow, the flowers when they bud, the pods last.",
            "A plant that shows a form new to your notebook is written down by itself: a note "
            "on the plant, with the golden quill on its plot (point at it to read, click it for "
            "its traits).",
            "Needed: both forms of all seven traits in your notebook.",
        ],
        "check": check_seven,
        "example": seven_example,
        "achievement": "The Magnificent Seven",
        "congrats": ("Round and wrinkled, yellow and green, purple and white, tall and dwarf, "
                     "and all the rest! Now you know the alphabet the peas write in, Gregor."),
    },
    {
        "key": "mission_contrast",
        "tier": "easy",
        "title": "Contrasting Characters",
        "short": "Contrasting Characters",
        "aim": ("Choose a trait and cross its two forms (e.g. yellow and green seeds): pollen "
                "of a plant of the one form on a flower of a plant of the other. Seed colour or "
                "shape is quickest: it shows in the crossed pod itself."),
        "aim_active": ("Cross the two forms of {trait}: pollen of a plant of the one form on "
                       "a flower of a plant of the other, and harvest the crossed pod."),
        "choose_trait": True,
        "setup": setup_contrast,
        "background": (
            "Mendel chose seven characters that each come in two clearly different forms. "
            "For every one of them he crossed a plant of the one form with a plant of the "
            "other: round with wrinkled, yellow with green, purple with white. He opened the "
            "bud before its time, removed the anthers and dusted the stigma with the pollen "
            "of the other plant. The seed characters were the easiest to begin with: the "
            "shape and colour of the peas show right in the crossed pod, the same summer, "
            "while plant height or pod colour only show once the seeds have been sown and "
            "have grown."),
        "steps": [
            "Find a plant of each form of your trait (e.g. one grown from a yellow pea and "
            "one from a green pea).",
            "Emasculate a flower of the one while it is still a bud. Collect pollen from the "
            "other and pollinate the emasculated flower.",
            "Harvest the crossed pod once it is ripe: one crossed pod is all you need.",
            "Then Abbot Cyril asks three questions about your cross: what its peas looked "
            "like, and which form the mother and the father had. Inspect your plants well: "
            "while an answer is wrong, the mission is not done.",
        ],
        "check": check_contrast,
        "achievement": "Contrasting Characters",
        "congrats": contrast_congrats,
    },
    {
        "key": "mission_self_generations",
        "tier": "easy",
        "title": "Four Generations",
        "short": "Four Generations",
        "aim": (f"Let two lines of peas pollinate themselves for {SELF_GENERATIONS} "
                "generations, one from a purple-flowered and one from a white-flowered "
                f"plant, with {GENS_SIBLINGS} plants flowering in each generation. Then tell "
                "Abbot Cyril whether each line kept its flower colour."),
        "background": (
            "A pea pollinates itself before its flower even opens, so a line left to itself "
            "needs no help and no brush. Mendel chose the pea for this: his lines kept "
            "going, generation after generation, without strange pollen getting in. But "
            "does a line always stay the way it started?"),
        "steps": [
            "Sow starting seeds until you have a purple-flowered and a white-flowered plant: "
            "generation 1 of each line. Let them pollinate themselves (they do it on their "
            "own) and harvest their seeds.",
            "Sow those seeds: generation 2. Then sow the own seeds of generation 2 (from "
            "one plant or several): generation 3, and so on.",
            f"Why so many? One plant can hide the other colour and pass it on. Among "
            f"{GENS_SIBLINGS} of its offspring it shows: a hybrid's own peas flower in the "
            "hidden colour about one in four. A single plant per generation may never show it.",
            f"Needed: in each line, {GENS_SIBLINGS} flowering plants in each of generations "
            f"2 to {SELF_GENERATIONS}, and a plant of generation {SELF_GENERATIONS} that sets "
            "its own pods. A seed from a cross (by hand or by a pea weevil) starts no "
            "generation here.",
            "Keep enough seeds of each generation: once a line can't get "
            f"{GENS_SIBLINGS} plants into a generation any more, and no starting seed is left "
            "to begin a new one, the mission is lost.",
            "Then Abbot Cyril asks about each line: did any of its plants, siblings included, "
            "in any generation, flower in the other colour? Look at the family trees in the "
            "TIE first: a wrong answer, and the mission is lost.",
        ],
        "setup": setup_self_generations,
        "check": check_self_generations,
        "failed_text": gens_failed_text,
        "diagram": "diagram_four_generations",
        "achievement": "Four Generations",
        "congrats": gens_congrats,
    },
    {
        "key": "mission_dominance",
        "requires_true": ("Both parents of your cross must be proven true breeders for the "
                          "trait you choose: one of each form."),
        "tier": "easy",
        "last_of_tier": True,      # opens once the other easy missions are completed
        "title": "The Law of Dominance",
        "short": "Law of Dominance",
        "aim": ("Choose a trait. Prove that two plants with its contrasting forms breed true, "
                "cross them, show that all their hybrids look like one parent, and unlock the "
                "Law of Dominance with it."),
        "aim_active": ("Prove that two plants with contrasting forms of {trait} breed true, "
                       "cross them, show that all their hybrids look like one parent, and "
                       "unlock the Law of Dominance with it."),
        "choose_trait": True,
        "choose_default": "flower_color",
        "setup": setup_dominance,
        "background": (
            "When Mendel crossed purple- with white-flowering peas, every hybrid flowered "
            "purple: the white form seemed gone. He called the form that shows in the "
            "hybrids dominant, and the hidden one recessive. A cross is only as clean as its "
            "parents: had his purple plants carried white hidden, his hybrids would not all "
            "have flowered purple. Strictly, flower colour was not one of Mendel's seven "
            "characters: he described the colour of the seed coat (grey-brown or white). "
            "But the two go hand in hand: a grey-brown seed coat always comes with violet "
            "flowers, a white one with white flowers, as Mendel himself noted."),
        "quote": ("“Those characters which are transmitted entire, or almost unchanged in "
                  "the hybridization, … are termed the dominant, and those which become "
                  "latent in the process recessive.”"),
        "quote_src": "Gregor Mendel, Experiments in Plant Hybridisation (1866)",
        "steps": [
            "Prove your parents breed true: let a plant of each form pollinate itself (a pea "
            f"does that on its own) and look at its offspring: {PROOF_NEED} of them, all like "
            "the parent, make a true breeder. (Seed shape or colour: its own harvested peas.) A plant grown by "
            "selfing from a proven true breeder is proven too: its line breeds true. Mendel "
            "tested his varieties for two years before he crossed them.",
            "Cross two proven true breeders: remove the stamens of the mother first, then "
            "pollinate.",
            "Sow the cross's bag and raise the hybrids (F1).",
            f"Needed: {DOM_NEED} hybrids from proven parents showing the trait, every one in "
            "the same form. Hybrids of several clean crosses count together.",
            "Then claim the law: select one of the hybrids, click \u00bbUnlock\u00ab (next to the "
            "Mendelian laws, below the garden) and unlock the Law of Dominance.",
        ],
        "diagram": "diagram_dominance",
        "check": check_dominance,
        "achievement": "The Law of Dominance",
        "congrats": ("Every hybrid alike, the other form nowhere to be seen! One form rules "
                     "over the other, Gregor. But is the white truly gone? We shall see."),
    },
    # ---------------- medium ----------------
    {
        "key": "mission_wrinkled",
        "tier": "medium",
        "title": "The Hidden Form Breeds True",
        "short": "Hidden Form Breeds True",
        "aim": ("Choose seed shape or seed colour. Show that the recessive form breeds true, "
                "then find a dominant-looking plant that hides it: selfed, its own pods bring "
                "the recessive form back."),
        "aim_active": ("Show that the recessive form of {trait} breeds true, then find a "
                       "dominant-looking plant that hides it: selfed, its own pods bring the "
                       "recessive form back."),
        "choose_trait": True,
        "choose_from": WRINKLED_TRAITS,
        "setup": setup_wrinkled,
        "background": (
            "Wrinkled and green are the forms Mendel called recessive: they hide in the "
            "hybrid. A wrinkled (or green) pea can carry nothing else, so its children are "
            "all like it; a round (or yellow) pea may hide the other form. Seed shape and "
            "colour show on the peas the same summer, in the pods: no need to sow them "
            "first. That is why Mendel's first two experiments, on seed shape and seed "
            "colour, gave him their answers soonest."),
        "steps": [
            "The seed merchant brings six peas: two of the recessive form (e.g. wrinkled) "
            "and four that look dominant (e.g. round). Peas from your own harvest count too.",
            f"First the recessive form: let a plant from a recessive pea pollinate itself and "
            f"harvest {WRINKLED_NEED} of its own pods. All its peas are like it: it breeds true.",
            "Then the dominant-looking ones: let them pollinate themselves and harvest their "
            "own pods until the recessive form appears in one of them. It was hidden there.",
            "Tip: inspect the two new plants and use \u00bbMake note\u00ab, the quill button (e.g. "
            "\u201cmy wrinkled one\u201d): you'll find them again easily, in the garden and "
            "in Choose Seeds.",
            "Count them: the inspection window shows each plant's \u00bbharvested "
            "seeds\u00ab. How many of each form? Then answer Cyril's question.",
        ],
        "check": check_wrinkled,
        "achievement": "The Hidden Form Breeds True",
        "congrats": congrats_wrinkled,
        "congrats_pictures": congrats_pictures_wrinkled,
    },
    {
        "key": "mission_mixed_pod",
        "tier": "medium",
        "title": "A Mixed Pod",
        "short": "A Mixed Pod",
        "aim": ("Find a pod that holds two kinds of pea: round and wrinkled, or yellow and "
                "green, side by side. Then sow a pea of each kind again, and tell Abbot Cyril "
                "the ratio of all that plant's peas."),
        "background": (
            "Seed shape and colour show on the pea itself, so Mendel could count them as "
            "soon as he opened a pod, a whole generation sooner than flowers or height. He "
            "chose these two characters for his first experiments, and he saw that round "
            "and wrinkled peas often lay side by side in one pod: every pea is a child of "
            "its own."),
        "steps": [
            "Grow plants from different kinds of seed and let them set pods.",
            "Harvest ripe pods one by one: the inspection window shows the peas of each pod.",
            "Found a pod with two kinds of pea? Sow one pea of each kind from that plant "
            "again (Plant, then Filter \u203a Seed look).",
            "Then Abbot Cyril asks for the ratio of all the plant's peas, its pods "
            "together: the TIE's \u00bbPod Seeds\u00ab view shows it (e.g. 30 round and 13 "
            "wrinkled are 2,31 : 1).",
            "Needed: a mixed pod, both its kinds of pea in the ground again, and the ratio.",
        ],
        "check": check_mixed_pod,
        "achievement": "A Mixed Pod",
        "congrats": ("One pod, two kinds of pea! Siblings from one mother, and yet not alike: "
                     "each pea got its own share of what its parents carried."),
    },
    {
        "key": "mission_islands",
        "tier": "medium",
        "title": "White Islands",
        "short": "White Islands",
        "aim": (f"Design a flower bed: {ISLANDS_NEED} white-flowering plants, each completely "
                "surrounded by purple-flowering ones (all eight plots around it, corners too). "
                "All three must stand in the same season: every plant flowered and still alive."),
        "background": (
            "The abbey garden was not only a laboratory. To plan a bed like this you must "
            "know what colour a seed will flower before it is sown, and only seeds of a "
            "true-breeding line can promise that."),
        "steps": [
            "Collect seeds of true-breeding white and purple plants (their offspring all flower "
            "like them).",
            "Sow a white seed and purple seeds in all eight plots around it, the corners "
            f"included. Make {ISLANDS_NEED} such islands (their rings may share plots; each "
            "island lies within one garden plot, Plot 1 or Plot 2).",
            "Wait until each of them has flowered (from its first buds, its colour shows). "
            "They need not flower at the same time, but all three islands must stand in the "
            "same season: peas die once their seeds are ripe, and an island whose plants have "
            "died no longer counts.",
        ],
        "check": check_islands,
        "example": island_example,
        "achievement": "White Islands",
        "congrats": ("What a sight: white islands in a purple sea! Planned before a single "
                     "seed was sown. You know your lines, Gregor."),
    },
    {
        "key": "mission_reciprocal",
        "tier": "medium",
        "title": "Equal Partners",
        "short": "Equal Partners",
        "experiment": "Reciprocal Crosses",    # (Details: »Mendel's experiment: …«)
        "choose_trait": True,
        "choose_default": "flower_color",
        "setup": setup_reciprocal,
        "aim": ("Choose a trait and show that mother and father pass it on equally: a cross "
                "gives the same offspring, whichever of the two parents provides the pollen."),
        "aim_active": ("Show that mother and father pass on their {trait} equally: a cross "
                       "gives the same offspring, whichever of the two parents provides the "
                       "pollen."),
        "background": (
            "In Mendel's day many naturalists believed that one parent, the mother or "
            "the father, had the greater share in the offspring. Mendel put it to the "
            "test: he crossed each pair of his varieties both ways, A as the mother with "
            "pollen of B, and B as the mother with pollen of A. His verdict:"),
        "quote": ("“It is perfectly immaterial whether the dominant character belongs "
                  "to the seed plant or to the pollen plant; the form of the hybrid "
                  "remains identical in both cases.”"),
        "quote_src": "Gregor Mendel, Experiments in Plant Hybridisation (1866)",
        "steps": [
            "Choose the trait when you accept the mission; it stays the same to the end. Then "
            "pick two plants with its two forms, for example white and purple flowers, or "
            "round and wrinkled seeds. They must be true-breeding: "
            "plants whose own selfed offspring all look like them. A parent that carries "
            "the other form hidden gives mixed offspring, and the cross can't count.",
            "Emasculate a bud of plant A and pollinate it with pollen of plant B.",
            "Then the reverse: emasculate a bud of plant B and pollinate it with pollen of A.",
            "Only cleanly crossed pods count: the bud emasculated while still closed, so "
            "that every pea of the pod comes from the other plant's pollen. Seeds of the "
            "plants' own pods are left out.",
            "Harvest the crossed pods. Seed shape and colour show on the peas at once; for "
            "every other trait, sow the seeds and raise the young plants until it shows.",
            f"Needed in each direction: {RECIPROCAL_NEED_SEEDS} harvested seeds (seed shape "
            f"or colour) or {RECIPROCAL_NEED_PLANTS} offspring plants (any other trait), all "
            "alike, and alike in both directions.",
            "Then Abbot Cyril asks what the offspring of each cross showed, and who has the "
            "greater share in them. While an answer is wrong, the mission is not done.",
        ],
        "check": check_reciprocal,
        "achievement": "Equal Partners",
        "congrats": (
            "Whichever plant gave the pollen, the children are the same! Mother and father "
            "have an equal share in their offspring, Gregor. Many learned men would have "
            "wagered otherwise."),
    },
    {
        "key": "mission_test_cross",
        "tier": "medium",
        "title": "The Test Cross",
        "short": "Test Cross",
        "aim": ("Cross a hybrid with a plant of the recessive form and show that half of the "
                "offspring are hybrids again and half show the recessive form: 1 : 1."),
        "background": (
            "To learn what the hybrids pass on, Mendel crossed them back with their parents. "
            "Crossed with the recessive parent, half the offspring showed the recessive form: "
            "so the hybrids form two kinds of egg and pollen cells, in equal numbers."),
        "steps": [
            "Raise hybrids (F1) from a cross of two true-breeding lines, e.g. purple × white.",
            "Cross a hybrid with a plant of the recessive form (white flowers, dwarf, "
            "terminal flowers, constricted or yellow pods). "
            "It makes no difference which of the two is the mother and which gives the "
            "pollen.",
            f"Needed: {TEST_NEED} offspring showing the trait (seed shape or colour: "
            f"{TEST_NEED} peas of the crossed pods), the recessive form in 30 to 70 of every "
            "hundred.",
            "Then Abbot Cyril asks what you did: for which trait your plant was a hybrid, "
            "which form the other plant showed, and what their offspring showed.",
        ],
        "check": check_test_cross,
        "achievement": "The Test Cross",
        "congrats": ("Half and half! The hybrid hides two kinds of elements and passes on "
                     "each of them equally often. You have looked into the hybrid itself, Gregor."),
    },
    {
        "key": "mission_dominant_seven",
        "tier": "medium",
        "title": "The Dominant Seven",
        "short": "Dominant Seven",
        "aim": ("Breed one plant that shows all seven dominant forms at once: round yellow "
                "seeds, purple flowers along the stem, inflated green pods, tall."),
        "background": (
            "A dominant form shows as soon as a plant has received it from one parent, "
            "so it is common and easy to keep: many of your plants already show most of "
            "them. Its hidden partner may still be carried, unseen."),
        "steps": [
            "Look for plants that show many dominant forms (the inspection window lists them).",
            "Cross or self them and sow the seeds you harvest.",
            "Needed: one plant bred in this garden (not a starter) that shows all seven. "
            "Flower and pod forms show only once it flowers and sets pods.",
            "Found it? Press »All seven dominant« in its inspection window to show it "
            "to Abbot Cyril.",
        ],
        "check": check_dominant_seven,
        "example": lambda app, parent, bg: ex_dominant_seven(app, parent, bg),
        "achievement": "The Dominant Seven",
        "congrats": ("Round, yellow, purple, axial, inflated, green and tall, all in one! The "
                     "dominant forms are easy to bring together, Gregor. Whether this plant "
                     "breeds true is another question: a hidden form may sit behind any of them."),
    },
    # ---------------- hard ----------------
    {
        "key": "mission_one_two_one",
        "tier": "hard",
        "title": "Hidden Hybrids",
        "short": "Hidden Hybrids",
        "heading": "Looks Can Deceive",
        "aim": ("Raise an F2 from a hybrid's own seeds and test at least "
                f"{OTO_NEED} of its plants of the dominant form by their own offspring: which "
                "breed true, and which are hidden hybrids? Any trait will do."),
        "background": (
            "Here Mendel took the first step toward an idea only fully worked out some fifty "
            "years later: the difference between how a plant looks, its phenotype, and what it "
            "carries inside, its genotype. A green pea shows everything it has: the recessive "
            "form can't hide, so a green pea carries only green. A yellow pea, though, may carry "
            "only yellow, or hide green as well, and no one can tell by looking. Only further "
            "breeding shows it. So Mendel let hundreds of his dominant-looking F2 plants "
            "pollinate themselves. For seed shape and colour, each plant's own peas told him at "
            "once; for the other traits he sowed ten seeds of each and raised the plants. He "
            "kept on for six generations. "
            "Plants whose offspring all looked like them he called constant (today: "
            "true-breeding), the others hybrids. How many of each did he find? Your own F2 "
            "plants will tell you.\n(After Robin Marantz Henig, The Monk in the Garden, 2000.)"),
        "quote": ("\u201cThe average ratio of 2 to 1 appears, therefore, as fixed with "
                  "certainty.\u201d"),
        "quote_src": "Gregor Mendel, Experiments in Plant Hybridisation (1866)",
        "steps": [
            "First the F2, as in the Law of Segregation: cross two true-breeding plants of "
            "contrasting forms of any trait, e.g. yellow \u00d7 green seeds or purple \u00d7 white "
            "flowers, and let their hybrid (F1) pollinate itself. Its seeds are your F2: about "
            "3 dominant : 1 recessive.",
            "The question: which of the dominant-looking F2 plants carry only the dominant "
            "form, and which hide the recessive one? You can't see it, so you test them, as "
            "Mendel did.",
            f"Sow at least {OTO_NEED} of them (for seed colour or shape: F2 peas of the dominant "
            "form, e.g. yellow ones). Starting seeds don't count.",
            "Let each pollinate itself. Seed colour and shape show on its own peas; for other "
            "traits, sow its seeds and raise the offspring.",
            f"Even one recessive among its own offspring (a green pea, a white flower, \u2026): a "
            f"hidden hybrid. Only dominant ones, at least {OTO_PURE_SEEDS} peas (for other "
            f"traits: {OTO_PURE_PLANTS} offspring): it breeds true. A single pod may not be "
            "enough to tell.",
            f"Needed: {OTO_NEED} plants tested, both kinds found. Then Abbot Cyril's three "
            "questions.",
        ],
        "diagram": "diagram_one_two_one",
        "setup": setup_one_two_one,
        "check": check_one_two_one,
        "achievement": "From Phenotype to Genotype",
        "congrats": congrats_one_two_one,
    },
    {
        "key": "mission_hidden_seven",
        "tier": "hard",
        "title": "The Hidden Seven",
        "short": "Hidden Seven",
        "aim": ("Breed one plant that shows all seven recessive forms at once: wrinkled green "
                "seeds, white flowers at the top of the stem, constricted yellow pods, dwarf."),
        "background": (
            "Recessive forms hide in hybrids and only show when a plant has received the "
            "hidden element from both parents. Bringing all seven together means crossing "
            "the right plants and letting their offspring sort themselves out."),
        "steps": [
            "Grow the starting seeds and note which recessive forms each plant shows. "
            "A form a plant shows, it keeps: its own seeds breed true for it.",
            "Sow the seeds of the plants with the most recessive forms (peas pollinate "
            "themselves). In Choose Seeds, »Seed look« takes only wrinkled green peas: "
            "two of the seven for free. A form hidden in the parent comes back in about "
            "one plant in four.",
            "Still missing a form? Cross your best plant with one that shows it, let the "
            "hybrids pollinate themselves and look among their offspring.",
            "Dwarf plants are rare among the starting seeds, and terminal flowers come back "
            "less often after a cross with an axial plant: keep a dwarf and a terminal "
            "plant as parents.",
            "Needed: one plant bred in this garden (not a starter) that shows all seven.",
            "Found it? Press »All seven recessive« in its inspection window to show it "
            "to Abbot Cyril.",
        ],
        "check": check_hidden_seven,
        "example": lambda app, parent, bg: _forms_strip(parent, bg, "rec", "all seven recessive forms"),
        "achievement": "The Hidden Seven",
        "congrats": ("Wrinkled, green, white, terminal, constricted, yellow and dwarf, all in "
                     "one! Every hidden element brought into the light, Gregor."),
    },
    {
        "key": "mission_roulette",
        "tier": "medium",
        "title": "Plant Roulette",
        "short": "Plant Roulette",
        "aim": ("Spin the wheel for three traits. A single plant waits in your garden: read "
                "its family tree and its pods in the TIE and predict what its seeds will grow "
                "into."),
        "background": (
            "Mendel's laws let you predict before you sow. A plant from two true-breeding lines of "
            "the same form breeds true; a hybrid of two contrasting true-breeding lines gives both "
            "forms again, three of the dominant to one of the recessive. And a plant is known by "
            "its pods: one that gave both forms has two parents that carry the recessive form."),
        "steps": [
            "Accept, then spin the wheel three times: three traits are drawn.",
            "A single plant grows in the middle of your new garden. Open the TIE for it "
            "and study its parents and grandparents. Click a plant in the tree: Pod Seeds "
            "shows the pods it grew from, with its brothers and sisters. A grandparent's "
            "\u00bbown harvest\u00ab is a pod it gave by selfing: does its line breed true?",
            "On Casual the tree starts with true-breeding lines. On Realistic hybrids can be "
            "anywhere in it, but every answer follows from the tree and its pods (each pod is "
            "big enough to show every form its parents can give).",
            "When you harvest its first pod, you seal one prediction per trait: only one "
            "form, more of one than the other, or the other way round.",
            "Harvest all its pods, sow the seeds and raise them: "
            f"{ROULETTE_NEED_PLANTS} plants per trait ({ROULETTE_NEED_SEEDS} seeds for seed "
            "shape or colour) reveal whether you were right. All three right: mission complete.",
        ],
        "check": check_roulette,
        "after_accept": open_roulette,
        "achievement": "Plant Roulette",
        "congrats": ("Three for three! You read the family tree like a book and the seeds "
                     "did exactly as you said. That is what a law is for, Gregor."),
        "failed_text": roulette_failed_text,
    },
    {
        "key": "mission_three_to_one",
        "requires_true": ("The two plants you cross must be proven true breeders for the "
                          "trait you count, one of each form: only then do their "
                          "grandchildren count."),
        "tier": "medium",
        "last_of_tier": True,      # opens once the other medium missions are completed
        "title": "The Law of Segregation",
        "short": "Law of Segregation",
        "heading": "Three to One (3 : 1)",
        "challenge": ("How close can you get to 3\u00a0:\u00a01? Mendel's best was "
                      "3.01\u00a0:\u00a01. For an extra challenge, hit 3.00\u00a0:\u00a01 "
                      "exactly with more than 100 plants!"),
        "aim": ("Cross two proven true-breeding lines, let their hybrids pollinate themselves, "
                "show that the hidden form returns in the grandchildren, in about one of four, "
                "and unlock the Law of Segregation with it."),
        "background": (
            "The hybrids of a cross all looked like one parent: the other form seemed lost. "
            "But in their offspring it came back. In the pods of his hybrids of yellow and "
            "green peas Mendel counted 6022 yellow and 2001 green peas: 3.01 to 1."),
        "quote": ("“… the recessive ones with their peculiarities fully developed, "
                  "and this occurs in the definitely expressed average proportion of three "
                  "to one …”"),
        "quote_src": "Gregor Mendel, Experiments in Plant Hybridisation (1866)",
        "steps": [
            "Prove your grandparents breed true: let a plant of each form pollinate itself "
            f"and look at its offspring ({PROOF_NEED} all like it; seed shape or colour: its "
            "own peas).",
            "Cross the two proven true breeders, e.g. purple and white flowers. Raise the "
            "hybrids (F1): they all look alike.",
            "Let the hybrids pollinate themselves and harvest their peas. Seed shape and "
            "colour count on those peas themselves, as Mendel counted them; for other "
            "traits, sow them and raise the grandchildren (F2).",
            f"Needed: {F2_NEED} grandchildren showing the trait, with the recessive form in "
            f"{round(F2_REC_RANGE[0] * 100)} to {round(F2_REC_RANGE[1] * 100)} of every hundred "
            "(3 : 1 is 25).",
            "Then claim the law: select one of the hybrids (or a grandchild), click "
            "\u00bbUnlock\u00ab (next to the Mendelian laws, below the garden) and unlock the "
            "Law of Segregation in this garden.",
        ],
        "diagram": "diagram_segregation",
        "check": check_three_to_one,
        "achievement": "The Law of Segregation",
        "congrats": ("There it is again, the form that had vanished! Hidden in the hybrids, "
                     "returning in one of four grandchildren. That is the heart of it, Gregor.\n\n"
                     "Now look at your yellow peas. They look the same, every one. But some of "
                     "them may still carry the hidden green element, just as their hybrid parent "
                     "did. Which ones? Their looks won't tell you. Only their own peas will."),
    },
    {
        "key": "mission_close_ratio",
        "requires_true": ("The grandchildren count only from a cross of two proven true "
                          "breeders for that trait, one of each form."),
        "tier": "hard",
        "title": "Mendel's Numbers",
        "short": "Mendel's Numbers",
        "aim": (f"Count more than {CLOSE_NEED - 1} grandchildren (F2) of a cross of two proven "
                f"true breeders for one trait and come as close to 3 : 1 as Mendel did: between {CLOSE_RANGE[0]:.1f} : 1 "
                f"and {CLOSE_RANGE[1]:.1f} : 1."),
        "background": (
            "Single families can stray far from 3 : 1; only large numbers show the rule. "
            "Mendel counted thousands of plants and seeds: 5474 round to 1850 wrinkled "
            "seeds, 6022 yellow to 2001 green. Taking all his experiments together:"),
        "quote": ("“… there is found, as between the number of forms with the "
                  "dominant and recessive characters, an average ratio of 2.98 to 1, or "
                  "3 to 1.”"),
        "quote_src": "Gregor Mendel, Experiments in Plant Hybridisation (1866)",
        "steps": [
            "Cross two true-breeding lines that differ in one trait and raise the hybrids (F1).",
            "Let the hybrids pollinate themselves. For seed shape or colour, every pea they "
            "bear counts; for any other trait, sow the seeds and raise the grandchildren.",
            f"Needed: more than {CLOSE_NEED - 1} counted for one trait, the ratio between "
            f"{CLOSE_RANGE[0]:.1f} : 1 and {CLOSE_RANGE[1]:.1f} : 1.",
        ],
        "check": check_close_ratio,
        "achievement": "Mendel's Numbers",
        "congrats": ("Three to one, near enough to make Mendel nod! Large numbers, patient "
                     "counting, and the rule appears out of chance."),
    },
    {
        "key": "mission_true_to_type",
        "tier": "hard",
        "title": "True to Type",
        "short": "True to Type",
        "aim": ("Breed a true-breeding line with three traits chosen at random when you accept: a "
                "plant that shows all three, whose own offspring all show them too."),
        "aim_active": "Breed a true-breeding line with {target}: a plant that shows all three, whose "
                      "own selfed offspring all show them too.",
        "background": (
            "Combining the best of two varieties in one plant that breeds true is what "
            "breeders have done ever since. Mendel's laws tell how: cross, let the hybrids "
            "pollinate themselves, then select in the following generations."),
        "steps": [
            "Find plants that between them have the three traits and cross them.",
            "Let the offspring pollinate themselves; among the grandchildren some show all "
            "three traits.",
            "Test them: a plant breeds true when all its selfed offspring look like it. "
            "Recessive forms breed true at once; a dominant form must be tested.",
            f"Needed: a plant with all three traits and {TRUE_NEED} plants raised from its "
            "own seeds, all showing them.",
        ],
        "setup": setup_true_to_type,
        "check": check_true_to_type,
        "achievement": "True to Type",
        "congrats": ("A new true-breeding line, made by your own hand! Three traits brought together "
                     "and fixed for good. That is breeding, Gregor, not luck."),
    },
    {
        "key": HYB_KEY,
        "tier": "hard",
        "title": "Keep the Hybrid Alive",
        "short": "Keep the Hybrid Alive",
        "aim": ("Cross two plants that differ in one trait and keep their hybrid line alive "
                "for six generations: in each one, find a plant that is still a hybrid and sow "
                "its seeds, up to a hybrid of the F6."),
        "background": (
            "Mendel did not stop at the grandchildren. He let the offspring of his hybrids "
            "pollinate themselves for up to six generations and saw the hybrids grow rarer "
            "in each one: half of a hybrid's offspring breed true, and they stay true. In "
            "the n-th generation he wrote the offspring of one hybrid as 2\u207f \u2212 1 "
            ": 2 : 2\u207f \u2212 1, so by the F6 only one plant in 32 is still a hybrid. "
            "Left to itself, a hybrid line soon fades. But you can choose."),
        "diagram": "diagram_hybrid_fade",
        "steps": [
            "Cross two plants that differ in a trait (purple \u00d7 white, say): its seeds grow "
            "into the F1, every one a hybrid.",
            "Sow the F1's own seeds (the F2) and keep several plants of the dominant form. "
            "Only about 2 in 3 of them are hybrids, and they look just like the "
            "true-breeding ones.",
            "Let them pollinate themselves. A plant whose own offspring show the recessive "
            "form, even in a single one, is a hybrid: its seeds make the next generation. "
            "Do the same again in each one.",
            "Seed shape and seed colour are quickest: the peas in a plant's own pods tell at "
            "once. For the other traits its offspring have to grow first.",
            f"Needed: a plant of the F{HYB_NEED} proven a hybrid by its own offspring.",
        ],
        "check": check_hybrid_alive,
        "achievement": "Keep the Hybrid Alive",
        "congrats": ("A hybrid in the F6, Gregor! Left to themselves, only one plant in 32 "
                     "would still be one: you found it by its offspring, generation after "
                     "generation. Its own offspring will split once more, 1 : 2 : 1."),
    },
    {
        "key": "mission_backcross",
        "tier": "hard",
        "title": "The Double Backcross",
        "short": "Double Backcross",
        "aim": ("Cross a hybrid for two traits with a plant showing both recessive forms, and "
                "show that the four combinations come out about equally often: "
                "1 : 1 : 1 : 1."),
        "background": (
            "Mendel crossed his round yellow hybrids back with the wrinkled green parent. "
            "The recessive parent hides nothing, so each pea shows what the hybrid passed on. "
            "He counted 31 round yellow, 26 round green, 27 wrinkled yellow and 26 wrinkled "
            "green seeds: the hybrid passes on every combination of its elements, all of "
            "them equally often."),
        "steps": [
            "Raise a hybrid for two traits: cross two plants that differ in both, e.g. round "
            "yellow \u00d7 wrinkled green seeds. (Not plant height with pod shape, nor seed "
            "shape with pod colour: their genes lie close together on one chromosome and are "
            "inherited together.)",
            "Cross the hybrid with a plant that shows both recessive forms, e.g. wrinkled "
            "green. Either may be the mother.",
            f"Needed: {BACK_NEED} offspring showing both traits, all four combinations, "
            "about 1 : 1 : 1 : 1. With seed shape and colour every pea of the crossed pods "
            "counts; for other traits, sow the seeds and raise the plants.",
            "Then Abbot Cyril asks which plant was the hybrid, which kinds the cross gave, "
            "and in what proportion.",
        ],
        "check": check_backcross,
        "achievement": "The Double Backcross",
        "congrats": ("One, one, one, one! The hybrid carries every combination of its elements "
                     "and passes each of them on alike. You have looked right into it, Gregor."),
    },
    {
        "key": "mission_dihybrid",
        "requires_true": ("Both parents of your cross must be proven true breeders for both "
                          "traits: each one breeding true for its two forms."),
        "tier": "hard",
        "title": "Two Traits at Once",
        "short": "Two Traits",
        "aim": ("Cross proven true breeders differing in two traits, raise their grandchildren, "
                "show the "
                "four combinations in about 9 : 3 : 3 : 1, and unlock the Law of Independent "
                "Assortment with it."),
        "background": (
            "Mendel crossed round yellow with wrinkled green peas. Among the 556 seeds of "
            "the second generation he counted 315 round yellow, 101 wrinkled yellow, 108 "
            "round green and 32 wrinkled green: each trait goes its own way."),
        "steps": [
            "Prove your grandparents breed true for both traits: let each pollinate itself "
            f"({PROOF_NEED} offspring all like it; seed shape and colour: its own peas).",
            "Cross the two proven true breeders that differ in two traits, e.g. round yellow "
            "and wrinkled green seeds. (Not plant height with pod shape, nor seed shape with "
            "pod colour: their genes lie close together on one chromosome and are inherited "
            "together, so they can't show 9 : 3 : 3 : 1.)",
            "Let the hybrids pollinate themselves. Seed shape and colour count on every pea "
            "they bear; for other traits, sow the seeds and raise the grandchildren (F2).",
            f"Needed: {DI_NEED} grandchildren showing both traits, all four combinations, "
            "close to 9 : 3 : 3 : 1.",
            "Then claim the law: select one of the hybrids (or a grandchild), click "
            "\u00bbUnlock\u00ab (next to the Mendelian laws, below the garden) and unlock the "
            "Law of Independent Assortment in this garden.",
        ],
        "diagram": "diagram_dihybrid",
        "check": check_dihybrid,
        "achievement": "Two Traits at Once",
        "congrats": ("Nine, three, three, one! Each trait goes its own way, combined anew in "
                     "every grandchild. Brother Abbot will want to hear of this."),
    },
]


def mission_by_key(key):
    return next((m for m in MISSIONS if m["key"] == key), None)


def tier_missions(tier):
    return [m for m in MISSIONS if m["tier"] == tier]


def tier_unlocked(app, tier, got=None):
    """Easy missions are open from the start; the next tier opens once all
    missions of the tier before it are completed (in any order)."""
    if got is None:
        try:
            got = app._load_achievements()
        except Exception:
            got = {}
    i = TIERS.index(tier)
    if i == 0 or all(m["key"] in got for m in tier_missions(TIERS[i - 1])
                     if not m.get("bonus")):
        return True
    # the tier before is done once its last mission (the Law of Dominance)
    # is: a mission moved into that tier later locks nothing again
    if any(m.get("last_of_tier") and m["key"] in got for m in tier_missions(TIERS[i - 1])):
        return True
    # a tier stays open once a mission of it (or of a later one) is
    # completed: missions added to a tier later lock nothing again
    return any(m["key"] in got for t in TIERS[i:] for m in tier_missions(t))


def mission_unlocked(app, m, got=None):
    """Its tier is open, and a mission marked "last_of_tier" (the Law of
    Dominance) waits until the other missions of its tier are completed."""
    if got is None:
        try:
            got = app._load_achievements()
        except Exception:
            got = {}
    if not tier_unlocked(app, m["tier"], got):
        return False
    if m.get("last_of_tier") and m["key"] not in got:
        return all(o["key"] in got for o in tier_missions(m["tier"])
                   if o is not m and not o.get("bonus"))
    return True


def mission_aim(app, m):
    if m.get("choose_trait") and m.get("aim_active") and active_mission(app) is m:
        k = (getattr(app, "_active_mission_params", None) or {}).get("trait")
        if k in _TRAIT_NAME:
            return m["aim_active"].format(trait=_TRAIT_NAME[k])
        return m["aim"]
    if m.get("aim_active") and active_mission(app) is m:
        target = _targets(app)
        if target:
            return m["aim_active"].format(target=_target_text(target))
    return m["aim"]


def _blocked_reason(app):
    if getattr(app, "_tutorial_active", False):
        return "Missions are not counted in Abbot Cyril's practice garden."
    if getattr(app, "_genotype_revealed", False):
        return ("The genotype was revealed in this garden: no mission can be completed "
                "here any more.")
    return ""


def evaluate(app, mission):
    try:
        return mission["check"](app)
    except Exception:
        import logging
        logging.exception("mission check failed: %s", mission.get("key"))
        return Progress(False, [], "")


def active_mission(app):
    """The mission accepted for this garden (None if there is none)."""
    if getattr(app, "_tutorial_active", False):
        return None
    return mission_by_key(getattr(app, "_active_mission", None))


# ---------------------------------------------------------------------------
# Accepting a mission
# ---------------------------------------------------------------------------

def restart(app, key):
    """A mission not passed, straight away again: a fresh garden for it (the
    garden of the failed attempt is not kept as "Before the mission")."""
    ok = accept(app, key, save_before=False)
    _refresh_board(app)
    return ok


def restart_asked(app, key, parent=None):
    """»Restart mission« on the card of the running mission: after a
    question, the mission starts again in a fresh garden (this attempt's
    garden is not kept)."""
    m = mission_by_key(key)
    if m is None:
        return False
    try:
        yes = app._silent_askyesno(
            "Restart mission?",
            f"Start »{m.get('short') or m['title']}« again from the beginning?\n\n"
            "The garden of this attempt is not kept.", parent=parent)
    except Exception:
        yes = False
    if not yes:
        return False
    try:
        if getattr(app, "birds", None) is not None:
            app.birds.remove_all()              # (Crow Patrol: the flock goes too)
    except Exception:
        pass
    return restart(app, key)


# ---------------------------------------------------------------------------
# »Play on: Casual | Realistic« on the mission card
# ---------------------------------------------------------------------------

PLAY_ON_KEY = "__play_on__"           # in missions_record.json: the last choice

# what Realistic changes, for the missions where it is more than growth
PLAY_ON_NOTES = {
    "mission_weevils": "Realistic: 15 weevils, more of them at once, and faster; it fails once 2 got in.",
    "mission_crows": "Realistic: save two thirds of the peas; bolder crows, shorter breaks.",
    "mission_roulette": "Realistic: hybrids can hide anywhere in the family tree; its pods show where.",
}


def play_on_mode(app):
    """The difficulty a mission is started on: the card's choice, else the
    garden's own."""
    m = getattr(app, "_play_on_mode", None)
    if m in ("off", "enforce"):
        return m
    try:
        m = load_records(app).get(PLAY_ON_KEY)
    except Exception:
        m = None
    if m in ("off", "enforce"):
        app._play_on_mode = m
        return m
    m = getattr(app, "_season_mode", "off")
    return m if m in ("off", "enforce") else "off"


def _remember_play_on(app, mode):
    import json, os
    app._play_on_mode = mode
    p = _records_path(app)
    if not p:
        return
    data = load_records(app)
    data[PLAY_ON_KEY] = mode
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
    except Exception:
        pass


def _difficulty_panel(app, parent, cbg, key, is_active, refill):
    """The card's Difficulty tab: Casual or Realistic for the mission's
    garden, each with what it means; the choice is kept for every mission.
    While the mission runs: on which it is being played."""
    W = 760                                   # (the board's card width)
    if is_active:
        on_real = getattr(app, "_season_mode", "off") == "enforce"
        tk.Label(parent, text=("This mission is being played on Realistic."
                               if on_real else "This mission is being played on Casual."),
                 font=("Segoe UI", 14, "bold"), bg=cbg, fg=INK).pack(anchor="w")
        tk.Label(parent, text=("Its achievement gets the gold laurel wreath, as long as the "
                               "garden stays on Realistic." if on_real else
                               "To play it on Realistic, restart it after choosing Realistic "
                               "here — or accept it again later."),
                 font=F_TEXT, bg=cbg, fg=MUTED, wraplength=W - 80, justify="left"
                 ).pack(anchor="w", pady=(4, 0))
        if not on_real:
            is_active = False                     # (the choice below, for next time)
        else:
            return
    tk.Label(parent, text="Play this mission on:", font=("Segoe UI", 14, "bold"), bg=cbg,
             fg=INK).pack(anchor="w", pady=(0 if not is_active else 10, 8))
    row = tk.Frame(parent, bg=cbg)
    row.pack(fill="x")
    cur = play_on_mode(app)
    opts = (
        ("off", "Casual",
         "Quick growth: ripe pods after about 30 days. No frost, heat or weak plants; "
         "you can sow any time except in the frozen winter."),
        ("enforce", "Realistic",
         "Mendel's own conditions in Brno: the seasons and the weather count, frost and heat "
         "can harm, some plants are weak, ripe pods after about 85 days. Achievements earned "
         "here get a gold laurel wreath."),
    )
    for mode, name, text in opts:
        on = mode == cur
        card = tk.Frame(row, bg=("#EEF3E2" if on else cbg), cursor="hand2",
                        highlightthickness=(3 if on else 1),
                        highlightbackground=("#7A9A3C" if on else "#d8ccb0"), padx=12, pady=10)
        card.pack(side="left", fill="both", expand=True, padx=(0, 10))
        head = tk.Frame(card, bg=card["bg"])
        head.pack(anchor="w")
        tk.Label(head, text=("\u25c9" if on else "\u25cb"), font=("Segoe UI", 15),
                 bg=card["bg"], fg=("#4f7d3a" if on else MUTED)).pack(side="left", padx=(0, 6))
        if mode == "enforce":
            try:
                ph_ = app._laurel_photo(26)
                if ph_ is not None:
                    tk.Label(head, image=ph_, bg=card["bg"]).pack(side="left", padx=(0, 4))
            except Exception:
                pass
        tk.Label(head, text=name, font=("Segoe UI", 15, "bold"), bg=card["bg"],
                 fg=INK).pack(side="left")
        tk.Label(card, text=text, font=("Segoe UI", 12), bg=card["bg"], fg=INK,
                 wraplength=(W - 140) // 2, justify="left").pack(anchor="w", pady=(6, 0))
        note = PLAY_ON_NOTES.get(key) if mode == "enforce" else None
        if note:
            tk.Label(card, text=note.replace("Realistic: ", "In this mission: "),
                     font=("Segoe UI", 12, "italic"), bg=card["bg"], fg="#8a6a10",
                     wraplength=(W - 140) // 2, justify="left").pack(anchor="w", pady=(6, 0))

        def _set(e=None, md=mode):
            _remember_play_on(app, md)
            refill()
        for w_ in [card, head] + list(card.winfo_children()) + list(head.winfo_children()):
            _click(app, w_, _set)
    tk.Label(parent, text="Your choice is kept for the next missions too. The garden you "
                          "leave behind keeps its own difficulty.",
             font=F_SMALL, bg=cbg, fg=MUTED, wraplength=W - 80, justify="left"
             ).pack(anchor="w", pady=(10, 0))


def accept(app, key, parent=None, save_before=True):
    """Accepting a mission starts a new garden for it (the current one is
    saved as "Before the mission" first)."""
    m = mission_by_key(key)
    if m is None:
        return False
    if not tier_unlocked(app, m["tier"]):
        app._toast("Complete the missions before it first.", level="info")
        return False
    if not mission_unlocked(app, m):
        app._toast(f"Complete the other {TIER_NAMES[m['tier']].lower()} missions first.",
                   level="info")
        return False
    if getattr(app, "_tutorial_active", False):
        # a mission is played in the player's own garden: leave Abbot
        # Cyril's practice garden first (the tutorial keeps its progress)
        try:
            yes = app._silent_askyesno(
                "Leave the practice garden?",
                f"»{m['short']}« is played in a garden of your own.\n\n"
                "Leave Abbot Cyril's practice garden now? You can come back to the "
                "tutorial later from the Friar's quarters.", parent=parent)
        except Exception:
            yes = False
        if not yes:
            return False
        try:
            import tutorial as _tut
            _tut.exit_tutorial(app)
        except Exception:
            import logging
            logging.error("Leaving the tutorial for a mission failed", exc_info=True)
            return False
        if getattr(app, "_tutorial_active", False):
            return False
    # (no question: the current garden is kept as a save of its own first)
    if save_before:
        _save_before_mission(app)
    fresh = getattr(app, "_fresh_state", None)
    if not fresh:
        app._silent_showerror("Mission", "Could not start a new garden.")
        return False
    try:
        try:
            data = app._fresh_garden_copy()     # (with weather of its own)
        except Exception:
            data = None
        if data is None:
            import copy
            data = copy.deepcopy(fresh)
        app._deserialize_garden_state(data)
        app._winter_prompted_key = None
    except Exception as e:
        import logging
        logging.error(f"Mission garden failed: {e}", exc_info=True)
        app._silent_showerror("Mission", f"Could not start a new garden:\n{e}")
        return False
    app._active_mission = key
    reset_progress_messages(app)
    app._tie_views = set()              # (a new garden: its plant ids start anew)
    app._roulette_state = None          # (a fresh wheel)
    try:
        app._active_mission_params = m["setup"](app) if m.get("setup") else None
    except Exception:
        app._active_mission_params = None
    try:
        app._remember_realm("garden")
    except Exception:
        pass
    _refresh_indicator(app)
    try:
        app._toast(f"Mission accepted: {m['short']}. A new garden begins.", level="info")
    except Exception:
        pass
    if m.get("after_accept"):
        try:
            app.root.after(200, lambda: m["after_accept"](app))
        except Exception:
            pass
    return True


def _save_before_mission(app):
    """Keeps the garden a mission replaces: saved as "Before the mission"
    (listed in File > Load). Nothing to keep in a garden never sown."""
    import sys, os, json, datetime, logging
    try:
        plants = [t for t in app._all_plot_tiles() if getattr(t, "plant", None) is not None]
        archived = ((getattr(app, "archive", {}) or {}).get("plants") or {})
        if not plants and not archived:
            return None
        base = getattr(sys.modules.get(type(app).__module__), "_PG_BASE_DIR", None)
        if not base:
            return None
        try:
            app._eager_seed_and_backfill()
        except Exception:
            pass
        data = app._serialize_garden_state()
        data["garden_name"] = "Before the mission"
        data["realm"] = "garden"
        data_dir = os.path.join(base, "data")
        os.makedirs(data_dir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(data_dir, f"garden_Before_the_mission_{stamp}.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        return path
    except Exception:
        logging.error("Saving the garden before the mission failed", exc_info=True)
        return None


def abandon(app, parent=None):
    m = active_mission(app)
    if m is None:
        return
    if m.get("key") == CROW_KEY:
        _crow_release_peas(app)                 # (the garden stays: its peas may grow)
        try:
            if getattr(app, "birds", None) is not None:
                app.birds.remove_all()
        except Exception:
            pass
    app._active_mission = None
    app._active_mission_params = None
    _refresh_indicator(app)
    try:
        app._toast(f"Mission abandoned: {m.get('short') or m['title']}. Your garden stays as it is.",
                   level="info")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Watching the garden
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Progress in the message bar (»White Islands: … 1/2«)
# ---------------------------------------------------------------------------

PROGRESS_MSG_MS = 3500         # how long one progress line stays in the bar
PROGRESS_MSG_MAX = 3           # more changes at once: one summary line


def reset_progress_messages(app):
    """Forgets what was last announced (a new mission, another garden):
    the next check only takes note, it announces nothing."""
    app._mission_prog_seen = {}
    app._mission_msg_queue = []


def _announce_progress(app, m, prog):
    """Puts each checklist line that changed since the last check into the
    message bar, one after another. Several at once (e.g. a harvest that
    counts for many lines) are queued; more than PROGRESS_MSG_MAX become
    one summary line, so nothing floods the bar."""
    snap = [(str(it[0]), bool(it[1])) for it in prog.items]
    seen = getattr(app, "_mission_prog_seen", None)
    if not isinstance(seen, dict):
        seen = app._mission_prog_seen = {}
    old = seen.get(m["key"])
    seen[m["key"]] = snap
    if old is None or len(old) != len(snap) or prog.done or getattr(prog, "failed", False):
        return                       # (first look, or the congratulations follow)
    changes = []
    for i, ((t, ok), (ot, ook)) in enumerate(zip(snap, old)):
        if t == ot and ok == ook:
            continue
        mark = "\u2713 " if (ok and not ook) else ("\u2717 " if (ook and not ok) else "")
        changes.append((i, f"{mark}{m['short']}: {t}"))
    if not changes:
        return
    changes.sort(key=lambda c: not c[1].startswith("\u2713"))    # a line done first
    if len(changes) > PROGRESS_MSG_MAX:
        done = sum(1 for _t, ok in snap if ok)
        changes = [(-1, f"{m['short']}: {len(changes)} steps changed, {done} of {len(snap)} "
                        "done (see Missions)")]
    q = getattr(app, "_mission_msg_queue", None)
    if not isinstance(q, list):
        q = app._mission_msg_queue = []
    for i, msg in changes:
        # a line that changes again before it was shown: only the newest
        for j, (k, ii, _old) in enumerate(q):
            if k == m["key"] and ii == i and i >= 0:
                q[j] = (k, i, msg)
                break
        else:
            q.append((m["key"], i, msg))
    if not getattr(app, "_mission_msg_running", False):
        app._mission_msg_running = True
        try:
            # a moment's delay: a message of the action itself shows first
            app.root.after(1200, lambda: _next_progress_message(app))
        except Exception:
            app._mission_msg_running = False


def _next_progress_message(app):
    q = getattr(app, "_mission_msg_queue", None) or []
    if not q:
        app._mission_msg_running = False
        return
    if getattr(app, "fast_forward", False) or getattr(app, "_tutorial_active", False):
        try:
            app.root.after(1000, lambda: _next_progress_message(app))   # (later)
        except Exception:
            app._mission_msg_running = False
        return
    key, _i, msg = q.pop(0)
    if key != getattr(app, "_active_mission", None):
        _next_progress_message(app)          # (that mission is over)
        return
    try:
        app._toast(msg, duration=PROGRESS_MSG_MS, level="info")
    except Exception:
        pass
    try:
        app.root.after(PROGRESS_MSG_MS + 250, lambda: _next_progress_message(app))
    except Exception:
        app._mission_msg_running = False


def check_all(app, announce=True):
    """Completes the active mission once its check passes (achievement,
    bell, Abbot Cyril's congratulations); a step forward shows in the
    message bar (see _announce_progress)."""
    m = active_mission(app)
    if m is None or _blocked_reason(app):
        return
    prog = evaluate(app, m)
    if announce:
        try:
            _announce_progress(app, m, prog)
        except Exception:
            pass
    if getattr(prog, "failed", False):
        # (the words first: they may depend on the mission's state, which
        # ends right here)
        try:
            ftext = (m["failed_text"](app) if callable(m.get("failed_text"))
                     else m.get("failed_text", "Not this time, Gregor."))
        except Exception:
            ftext = "Not this time, Gregor."
        # (e.g. a wrong prediction: the mission ends without the achievement)
        app._active_mission = None
        app._active_mission_params = None
        _refresh_indicator(app)
        if announce:
            try:
                app.root.after(300, lambda: app._show_cyril_congrats(
                    m["title"], ftext,
                    header="\u2718  Mission not passed",
                    button_text="Not now",
                    actions=[("\u21bb  Start the mission again", lambda: restart(app, m["key"])),
                             ("Another mission", lambda: _open_next(app))]))
            except Exception:
                pass
        _refresh_board(app)
        return
    if not prog.done:
        return
    try:
        before = app._load_achievements()
    except Exception:
        before = {}
    new = app._award_achievement(m["key"])
    _save_record(app, m, prog)
    # (Cyril's words and pictures first: they may depend on the mission's
    # state, which ends right here)
    try:
        ctext = m["congrats"](app) if callable(m["congrats"]) else m["congrats"]
    except Exception:
        ctext = "Well done, Gregor!"
    try:
        pics = m["congrats_pictures"](app) if m.get("congrats_pictures") else None
    except Exception:
        pics = None
    app._active_mission = None
    app._active_mission_params = None
    # (the garden is still this mission's: kept under its name when a new
    # Free Play garden begins, see _leave_mission_for_free_play)
    app._garden_mission_short = str(m.get("short") or m.get("title") or "")
    _refresh_indicator(app)
    if announce:
        extra = ([] if not new else
                 [f"\u2605  Earned again, on Realistic: {m['achievement']} (a gold laurel wreath)"]
                 if m["key"] in (before or {}) else
                 [f"\u2605  Achievement unlocked: {m['achievement']}"
                  + (" \u2014 on Realistic, with a gold laurel wreath"
                     if app._earns_realistic(m["key"]) else "")])
        try:
            after = app._load_achievements()
        except Exception:
            after = {}
        # the last mission of a tier opens the next one (not the tier of
        # this mission itself: playing one of its missions keeps it open)
        own = TIERS.index(m["tier"]) if m.get("tier") in TIERS else 0
        for t in TIERS[own + 1:]:
            if not tier_unlocked(app, t, before) and tier_unlocked(app, t, after):
                extra.append(f"\U0001F513  {TIER_NAMES[t]} missions are open now")
        # Cyril asks about the next one: straight to the missions board
        # (on the next mission still open), instead of an empty garden
        try:
            app.root.after(300, lambda: app._show_cyril_congrats(
                m["title"], ctext + "\n\nShall we take on another mission, Gregor?",
                header="\u2714  Mission complete", extra=extra, pictures=pics,
                button_text="Not now",
                actions=[("Choose another mission", lambda: _open_next(app))]))
        except Exception:
            pass
    _refresh_board(app)


def _next_open_mission(app):
    """The first mission that is open and not completed yet (None: none)."""
    try:
        got = app._load_achievements()
    except Exception:
        got = {}
    for t in TIERS:
        for mm in tier_missions(t):
            if mm["key"] not in got and mission_unlocked(app, mm, got):
                return mm
    return None


def _open_next(app):
    """The missions board, on the next mission still to do."""
    try:
        nxt = _next_open_mission(app)
        open_board(app, focus=(nxt["key"] if nxt else None))
    except Exception:
        try:
            app._open_missions()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# How each mission was completed (kept for good, like the achievements)
# ---------------------------------------------------------------------------

def _records_path(app=None):
    import sys, os
    mods = []
    if app is not None:
        mods.append(sys.modules.get(type(app).__module__))
    mods += [sys.modules.get("__main__")] + list(sys.modules.values())
    for mod in mods:
        base = getattr(mod, "_PG_BASE_DIR", None)
        if isinstance(base, str) and base:
            return os.path.join(base, "data", "missions_record.json")
    return None


def load_records(app=None):
    import json
    p = _records_path(app)
    if not p:
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_record(app, m, prog):
    """The finished checklist (with the traits and numbers it was won
    with), shown on the card's Progress tab afterwards."""
    import json, os, datetime
    p = _records_path(app)
    if not p:
        return
    data = load_records(app)
    old = data.get(m["key"]) or {}
    items = []
    for it in prog.items:
        row = [str(it[0]), bool(it[1])]
        if len(it) > 2:
            row.append([list(x) for x in it[2]])
        items.append(row)
    mode = getattr(app, "_season_mode", "off")
    data[m["key"]] = {"date": datetime.datetime.now().strftime("%d %b %Y"),
                      "times": int(old.get("times", 0) or 0) + 1,
                      "items": items,
                      "params": getattr(app, "_active_mission_params", None),
                      "mode": mode,
                      # (once on Realistic, always shown so)
                      "realistic": bool(old.get("realistic")) or mode == "enforce",
                      # the first time it was done: on Realistic? (only that
                      # earns the Realistic mutation point: a replay earns none)
                      "first_realistic": (bool(old.get("first_realistic", old.get("realistic")))
                                          if old else mode == "enforce")}
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
    except Exception:
        pass


def start_watch(app):
    """Checks the active mission every few seconds (not during Fast Forward)."""
    old = getattr(app, "_missions_job", None)
    if old is not None:
        try:
            app.root.after_cancel(old)
        except Exception:
            pass

    def _tick():
        app._missions_job = None
        try:
            if not getattr(app, "fast_forward", False):
                check_all(app)
        except Exception:
            pass
        try:
            app._missions_job = app.root.after(WATCH_MS, _tick)
        except Exception:
            app._missions_job = None

    app._missions_job = app.root.after(WATCH_MS, _tick)


# ---------------------------------------------------------------------------
# The side bar: the active mission
# ---------------------------------------------------------------------------

def _refresh_indicator(app):
    try:
        app._refresh_mission_indicator()
    except Exception:
        pass
    _refresh_board(app)


# ---------------------------------------------------------------------------
# The missions board
# ---------------------------------------------------------------------------

BG = "#F4EFE3"
CARD = "#fbf7ee"
EDGE = "#d9cdb4"
INK = "#3b2a1a"
MUTED = "#7a6a55"
DONE_BG = "#FBF3D9"
DONE_EDGE = "#D9A520"
ACTIVE_EDGE = "#4f7d3a"
GREEN = "#4f7d3a"
TAB_ON = "#4f7d3a"
TAB_OFF = "#e8e0cf"

F_TITLE = ("Segoe UI", 17, "bold")
F_TEXT = ("Segoe UI", 14)
F_BOLD = ("Segoe UI", 14, "bold")
F_SMALL = ("Segoe UI", 13, "italic")
F_QUOTE = ("Georgia", 15, "italic")
TABS = ("Aim", "Details", "Progress")
SEL_BG = "#f2d48a"            # a chosen answer: the inspection window's selected bud
SEL_EDGE = "#d4a017"
HOVER_BG = "#f6e2b0"
PAGE_MIN_H = 150              # a tab's page: at least this tall (a full checklist)


def _refresh_board(app):
    win = getattr(app, "_missions_win", None)
    try:
        if win is not None and win.winfo_exists():
            win._fill()
    except Exception:
        pass


def open_board(app, focus=None, tab=None):
    """The missions board: one card per mission, with tabs for its aim,
    the details (Mendel's own experiment, how to do it) and the progress.
    `focus`: a mission key whose card opens on `tab`."""
    tabs = getattr(app, "_missions_tabs", None)
    if not isinstance(tabs, dict):
        tabs = app._missions_tabs = {}
    if focus and tab:
        tabs[focus] = tab
    fm = mission_by_key(focus) if focus else None
    app._missions_tier = fm["tier"] if fm else None     # (None: the default tier)
    if fm:
        app._missions_idx = dict(getattr(app, "_missions_idx", None) or {})
        app._missions_idx[fm["tier"]] = tier_missions(fm["tier"]).index(fm)
    old = getattr(app, "_missions_win", None)
    try:
        if old is not None and old.winfo_exists():
            old._fill()
            old.deiconify()
            old.lift()
            old.focus_force()
            return old
    except Exception:
        pass
    bg = getattr(app, "INSPECTOR_BG", BG)
    win = tk.Toplevel(app.root)
    win.withdraw()
    win.title("Missions")
    win.configure(bg=bg)
    win.resizable(False, True)
    app._missions_win = win
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass

    # (the title sits in the row of the Easy / Medium / Hard tabs, see _fill;
    # its explanation shows when the mouse is over it)
    tk.Frame(win, bg=bg, height=8).pack(fill="x")
    warn = tk.Label(win, text="", font=("Segoe UI", 13, "bold"), bg=bg, fg="#a33",
                    padx=22, anchor="w", justify="left", wraplength=700)
    warn.pack(fill="x")

    body = tk.Frame(win, bg=bg)
    body.pack(fill="both", expand=True, padx=(22, 8), pady=(6, 0))
    canvas = tk.Canvas(body, bg=bg, highlightthickness=0, bd=0)
    sb = tk.Scrollbar(body, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=sb.set)
    canvas.pack(side="left", fill="both", expand=True)
    inner = tk.Frame(canvas, bg=bg)
    inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")

    W = 760

    def _explain(widget, text):
        """A note under the mouse while it is over `widget`."""
        tip = {"w": None}

        def _show(e):
            if tip["w"] is not None:
                return
            t = tk.Toplevel(win)
            t.overrideredirect(True)
            try:
                t.attributes("-topmost", True)
            except Exception:
                pass
            tk.Label(t, text=text, font=("Segoe UI", 13, "italic"), bg="#FFFDF2", fg=INK,
                     wraplength=420, justify="left", padx=10, pady=6,
                     highlightbackground=EDGE, highlightthickness=1).pack()
            t.geometry(f"+{e.x_root + 14}+{e.y_root + 18}")
            tip["w"] = t

        def _hide(e=None):
            if tip["w"] is not None:
                try:
                    tip["w"].destroy()
                except Exception:
                    pass
                tip["w"] = None
        widget.bind("<Enter>", _show)
        widget.bind("<Leave>", _hide)
        widget.bind("<Destroy>", _hide, add="+")

    def _fill():
        # built off-screen and swapped in when complete (no flicker of a
        # half-built page)
        nonlocal inner
        old_inner = inner
        inner = tk.Frame(canvas, bg=bg)
        try:
            got = app._load_achievements()
        except Exception:
            got = {}
        warn.configure(text=("You are in Abbot Cyril's practice garden: accepting a mission "
                             "takes you back to your own garden first."
                             if getattr(app, "_tutorial_active", False) else
                             _blocked_reason(app) if active_mission(app) else ""))
        n_done = sum(1 for m in MISSIONS if m["key"] in got)
        # one tier at a time: Easy | Medium | Hard (locked ones with a lock)
        cur_tier = getattr(app, "_missions_tier", None)
        if cur_tier not in TIERS:
            am = active_mission(app)
            cur_tier = am["tier"] if am else max(
                (t for t in TIERS if tier_unlocked(app, t, got)), key=TIERS.index)
        tierbar = tk.Frame(inner, bg=bg)
        tierbar.pack(fill="x", pady=(0, 2))
        ttl = tk.Label(tierbar, text="Missions", font=("Segoe UI", 20, "bold"), bg=bg, fg=INK,
                       cursor="question_arrow")
        ttl.pack(side="left", padx=(0, 14))
        _explain(ttl, "Experiments to pursue. Accept one to play it in a garden of its own; "
                      "it completes by itself once your garden shows the result. Complete all "
                      "missions of a level to unlock the next one.")
        tk.Label(tierbar, text=f"{n_done} of {len(MISSIONS)} completed",
                 font=("Segoe UI", 13, "italic"), bg=bg, fg=MUTED).pack(side="right")
        for t in TIERS:
            open_ = tier_unlocked(app, t, got)
            n_t = sum(1 for m in tier_missions(t) if m["key"] in got)
            on = (t == cur_tier)
            txt = f"{TIER_NAMES[t]}  {n_t}/{len(tier_missions(t))}" if open_ else \
                f"\U0001F512 {TIER_NAMES[t]}"
            lb = tk.Label(tierbar, text=txt, font=("Segoe UI", 14, "bold"), padx=16, pady=5,
                          bg=(TAB_ON if on else TAB_OFF),
                          fg=("white" if on else (INK if open_ else "#9a9080")), cursor="hand2")
            lb.pack(side="left", padx=(0, 6))
            _click(app, lb, lambda t=t: (setattr(app, "_missions_tier", t), _fill()))
        tk.Frame(inner, height=1, bg="#c8c0ac", width=W).pack(fill="x", pady=(4, 6))
        locked = not tier_unlocked(app, cur_tier, got)
        if locked:
            prev = TIERS[TIERS.index(cur_tier) - 1]
            tk.Label(inner, text=f"\U0001F512  Complete all {TIER_NAMES[prev].lower()} missions "
                                 f"(in any order) to unlock these.",
                     font=("Segoe UI", 14, "italic"), bg=bg, fg="#8a5a20", wraplength=W,
                     justify="left").pack(anchor="w", pady=(0, 6))
        # one mission at a time: ◀ n / N ▶ circles through the tier
        ms = tier_missions(cur_tier)
        idxs = getattr(app, "_missions_idx", None)
        if not isinstance(idxs, dict):
            idxs = app._missions_idx = {}
        if cur_tier not in idxs:
            am = active_mission(app)
            idxs[cur_tier] = ms.index(am) if am in ms else 0
        i = idxs[cur_tier] % len(ms)

        def _step(d, t=cur_tier, n=len(ms)):
            idxs[t] = (idxs.get(t, 0) + d) % n
            _fill()
        win._step = _step
        nav = tk.Frame(inner, bg=bg)
        nav.pack(fill="x", pady=(0, 4))
        for sym, d, side in (("\u25C0", -1, "left"), ("\u25B6", 1, "right")):
            a = tk.Label(nav, text=sym, font=("Segoe UI", 18, "bold"), bg=TAB_OFF, fg=INK,
                         padx=14, pady=2, cursor="hand2")
            a.pack(side=side)
            _click(app, a, lambda d=d: _step(d))
            a.bind("<Enter>", lambda e, a=a: a.configure(bg="#ddd3be"))
            a.bind("<Leave>", lambda e, a=a: a.configure(bg=TAB_OFF))
        dots = tk.Frame(nav, bg=bg)
        dots.pack(expand=True)
        tk.Label(dots, text=f"{i + 1} / {len(ms)}", font=("Segoe UI", 14, "bold"), bg=bg,
                 fg=MUTED).pack(side="left", padx=(0, 10))
        for j, mm in enumerate(ms):
            c = ("\u25CF" if j == i else "\u25CB")
            col = ("#B8860B" if mm["key"] in got else (GREEN if active_mission(app) is mm else MUTED))
            d_ = tk.Label(dots, text=c, font=("Segoe UI", 14), bg=bg, fg=col, cursor="hand2")
            d_.pack(side="left", padx=2)
            _click(app, d_, lambda j=j, t=cur_tier: (idxs.__setitem__(t, j), _fill()))
        _card(ms[i], got, locked or not mission_unlocked(app, ms[i], got),
              why=("" if locked else
                   f"\U0001F512  Complete the other {TIER_NAMES[cur_tier].lower()} missions "
                   f"to unlock this one."))
        win._shown_key = ms[i]["key"]
        # the new page measured while still hidden, the window sized for it,
        # and only then swapped in: one calm change, not the page first and
        # the window after. The height only grows while the board is open
        # (paging through the missions doesn't make it jump up and down).
        inner.update_idletasks()
        need_h = inner.winfo_reqheight()
        need_w = max(W + 20, inner.winfo_reqwidth())
        max_h = int(win.winfo_screenheight() * 0.92) - 120
        view_h = min(max(need_h, getattr(win, "_view_h", 0)), max_h)
        win._view_h = view_h
        canvas.configure(width=need_w, height=view_h,
                         scrollregion=(0, 0, need_w, max(need_h, view_h)))
        if need_h > view_h:
            if not sb.winfo_manager():
                sb.pack(side="right", fill="y")
        elif sb.winfo_manager():
            sb.pack_forget()
        canvas.yview_moveto(0)
        canvas.itemconfigure(inner_id, window=inner)
        try:
            old_inner.destroy()
        except Exception:
            pass
        try:
            win._sig = win._signature()      # (no second rebuild by the live refresh)
        except Exception:
            pass

    def _btn(parent, text, cmd, primary=False):
        mk = getattr(app, "_make_flat_button", None)
        if mk is not None:
            try:
                return mk(parent, text, cmd,
                          bg=("#7A9A3C" if primary else "#e0dccf"),
                          fg=("white" if primary else "#333333"),
                          font=("Segoe UI", 13, "bold" if primary else "normal"))
            except Exception:
                pass
        return tk.Button(parent, text=text, command=cmd, font=("Segoe UI", 13))

    def _card(m, got, locked=False, why=""):
        key = m["key"]
        done = key in got
        is_active = active_mission(app) is m
        cbg = DONE_BG if (done and not is_active) else CARD
        edge = ACTIVE_EDGE if is_active else (DONE_EDGE if done else EDGE)
        card = tk.Frame(inner, bg=cbg, highlightbackground=edge,
                        highlightthickness=(2 if is_active else 1), padx=16, pady=12)
        card.pack(fill="x", pady=5)

        # title row: star, title, state
        top = tk.Frame(card, bg=cbg)
        top.pack(fill="x")
        tk.Label(top, text=("\u2605" if done else "\u2606"), font=("Segoe UI", 20), bg=cbg,
                 fg=("#B8860B" if done else "#b5ab95")).pack(side="left", padx=(0, 8))
        tk.Label(top, text=m["title"], font=F_TITLE, bg=cbg,
                 fg=("#9a9080" if locked else INK)).pack(side="left")
        # completed on Realistic: the laurel wreath beside the title
        try:
            if done and (load_records(app).get(m["key"]) or {}).get("realistic"):
                ph_ = app._laurel_photo(24)
                if ph_ is not None:
                    lw_ = tk.Label(top, image=ph_, bg=cbg)
                    lw_.pack(side="left", padx=(8, 0))
                    import sys as _sys
                    _tt = getattr(_sys.modules.get("__main__"), "_attach_tooltip", None)
                    if _tt is not None:
                        _tt(lw_, "Completed on Realistic")
        except Exception:
            pass
        if locked:
            # a locked mission: its title and aim only (and why, if only it is locked)
            tk.Label(card, text=m["aim"], font=F_TEXT, bg=cbg, fg="#9a9080",
                     wraplength=W - 60, justify="left").pack(anchor="w", pady=(6, 0))
            if why:
                tk.Label(card, text=why, font=("Segoe UI", 13, "italic"), bg=cbg,
                         fg="#8a5a20", wraplength=W - 60, justify="left"
                         ).pack(anchor="w", pady=(8, 0))
            return
        if is_active:
            tk.Label(top, text="  ACTIVE  ", font=("Segoe UI", 13, "bold"), bg=GREEN,
                     fg="white").pack(side="right")
        elif done:
            tk.Label(top, text=f"completed {got.get(key, '')}", font=F_SMALL, bg=cbg,
                     fg="#8a7a50").pack(side="right")

        # tabs
        # Plant Roulette: while its wheel hasn't been spun to the end, the
        # wheel is a tab of its own (and the one shown)
        wheel_tab = (is_active and key == "mission_roulette"
                     and _rparams(app).get("x") is None)
        card_tabs = (TABS + (("Roulette",) if wheel_tab else ())
                     + (() if getattr(app, "_tutorial_active", False) else ("Difficulty",)))
        cur = tabs.get(key) or ("Roulette" if wheel_tab else
                                ("Progress" if is_active else "Aim"))
        if cur not in card_tabs:
            cur = "Roulette" if wheel_tab else ("Progress" if is_active else "Aim")
        tabbar = tk.Frame(card, bg=cbg)
        tabbar.pack(fill="x", pady=(10, 0))
        for t in card_tabs:
            on = (t == cur)
            lb = tk.Label(tabbar, text=t, font=("Segoe UI", 13, "bold"), padx=14, pady=4,
                          bg=(TAB_ON if on else TAB_OFF), fg=("white" if on else INK),
                          cursor="hand2")
            lb.pack(side="left", padx=(0, 4))
            _click(app, lb, lambda k=key, t=t: (tabs.__setitem__(k, t), _fill()))
        def _heading(p):
            # a mission's own heading (e.g. »Three to One (3 : 1)« for the
            # Law of Segregation)
            if m.get("heading"):
                tk.Label(p, text=m["heading"], font=F_BOLD, bg=cbg, fg=INK
                         ).pack(anchor="w", pady=(0, 4))

        def _requires_box(p):
            """Missions that build on proven true breeders say so plainly:
            in bold, with the trait's two forms as icons (once a trait is
            chosen), and what »proven« means."""
            box = tk.Frame(p, bg="#F6E9C8", padx=10, pady=7, highlightthickness=1,
                           highlightbackground="#D9A520")
            box.pack(fill="x", pady=(10, 0))
            head = tk.Frame(box, bg="#F6E9C8")
            head.pack(anchor="w", fill="x")
            tk.Label(head, text="\u2691  Needs proven true breeders", font=("Segoe UI", 13, "bold"),
                     bg="#F6E9C8", fg=INK).pack(side="left")
            from PIL import ImageTk
            ics = tk.Frame(head, bg="#F6E9C8")
            ics.pack(side="left")

            def _fill():
                # the chosen trait's two forms (they follow the trait picker)
                for c_ in ics.winfo_children():
                    c_.destroy()
                k_ = ((getattr(app, "_active_mission_params", None) or {}).get("trait")
                      if is_active else None) or (getattr(app, "_mission_choice", None) or {}).get(key)
                if not (m.get("choose_trait") and k_ in _TRAIT_NAME):
                    return
                for f_ in (_dominant(k_), _recessive(k_)):
                    try:
                        ph = ImageTk.PhotoImage(row_icon(k_, f_, 24), master=ics)
                        lb = tk.Label(ics, image=ph, bg="#F6E9C8")
                        lb.image = ph
                        lb.pack(side="left", padx=(6, 0))
                    except Exception:
                        pass
                tk.Label(ics, text=_TRAIT_NAME[k_], font=("Segoe UI", 12, "bold"), bg="#F6E9C8",
                         fg=INK).pack(side="left", padx=(4, 0))
            _fill()
            win._req_refresh = _fill
            tk.Label(box, text=m["requires_true"], font=F_TEXT, bg="#F6E9C8", fg=INK,
                     wraplength=W - 84, justify="left").pack(anchor="w", pady=(3, 0))
            tk.Label(box, text=(f"Proven: at least {PROOF_NEED} of its own offspring (from "
                                "pollinating itself) all show its form, or it comes by selfing "
                                "from such a proven plant. True Breeders teaches it."),
                     font=("Segoe UI", 11, "italic"), bg="#F6E9C8", fg=MUTED,
                     wraplength=W - 84, justify="left").pack(anchor="w", pady=(3, 0))

        def _aim(p):
            # the aim, and a picture of it below
            _heading(p)
            tk.Label(p, text=mission_aim(app, m), font=F_TEXT, bg=cbg, fg=INK,
                     wraplength=W - 60, justify="left").pack(anchor="w")
            if m.get("requires_true"):
                _requires_box(p)
            picker = None
            if m.get("choose_trait") and not is_active:
                picker = _trait_picker(p)
            ex = EXAMPLES.get(m["key"]) or m.get("example")
            if ex is not None:
                holder = tk.Frame(p, bg=cbg)
                holder.pack(pady=(10, 0))

                def _draw_pic():
                    # every icon as large as the card allows (all the same
                    # size: the children as big as their parents)
                    global _EX_SIZE
                    for c in holder.winfo_children():
                        c.destroy()
                    try:
                        pic = None
                        for _sz in EX_ICON_SIZES:
                            _EX_SIZE = _sz
                            if pic is not None:
                                pic.destroy()
                            pic = ex(app, holder, cbg)
                            pic.update_idletasks()
                            if pic.winfo_reqwidth() <= W - 60:
                                break
                        pic.grid(row=0, column=0)
                        return pic.winfo_reqheight()
                    except Exception:
                        import logging
                        logging.exception("mission picture failed: %s", m["key"])
                    finally:
                        _EX_SIZE = None
                    return 0
                if picker is not None:
                    # the picture's place as tall as the tallest trait's
                    # picture: choosing another trait moves nothing below it
                    ch = app._mission_choice
                    had, was = key in ch, ch.get(key)
                    tallest = 0
                    try:
                        for tk_, *_r in [t for t in TRAITS if not m.get("choose_from")
                                         or t[0] in m["choose_from"]]:
                            ch[key] = tk_
                            tallest = max(tallest, _draw_pic())
                    finally:
                        if had:
                            ch[key] = was
                        else:
                            ch.pop(key, None)
                    holder.grid_rowconfigure(0, minsize=tallest)
                    picker["redraw"] = _draw_pic
                _draw_pic()

        def _trait_picker(p):
            """The seven traits to click: the chosen one is the mission's.
            A click changes the boxes and the picture in place (no rebuild
            of the card: the window keeps its size and stays calm)."""
            choice = getattr(app, "_mission_choice", None)
            if not isinstance(choice, dict):
                choice = app._mission_choice = {}
            if not choice.get(key) and m.get("choose_default"):
                choice[key] = m["choose_default"]       # a beginner need not choose
            warn = getattr(win, "_pick_warn", None) == key and not choice.get(key)
            head = tk.Label(p, text=("Choose a trait first:" if warn else "Your trait:"),
                            font=F_BOLD, bg=cbg, fg=("#B0102C" if warn else MUTED))
            head.pack(anchor="w", pady=(10, 4))
            row = tk.Frame(p, bg=cbg)
            row.pack(anchor="w")
            info = {"cells": []}

            def _paint(widget, colr):
                try:
                    widget.configure(bg=colr)
                except Exception:
                    pass
                for c in widget.winfo_children():
                    _paint(c, colr)

            def _show(cur_k, warn_=False):
                for tkey_, cell_, name_ in info["cells"]:
                    on = (tkey_ == cur_k)
                    _paint(cell_, SEL_BG if on else cbg)
                    cell_.configure(highlightbackground=(SEL_EDGE if on else
                                                         ("#B0102C" if warn_ else "#ddd3be")))
                    name_.configure(font=("Segoe UI", 11, "bold" if on else "normal"))

            # all boxes the same size (one grid row, equal columns), the
            # pictures in a band of fixed height and the names at the bottom
            _offer = [t for t in TRAITS if not m.get("choose_from") or t[0] in m["choose_from"]]
            for i, (tkey, tname, dom, rec) in enumerate(_offer):
                cell = tk.Frame(row, bg=cbg, cursor="hand2", padx=4, pady=3,
                                highlightthickness=2, highlightbackground="#ddd3be")
                cell.grid(row=0, column=i, sticky="nsew", padx=(0, 5))
                row.grid_columnconfigure(i, uniform="trait")
                name = tk.Label(cell, text=tname.capitalize().replace(" ", "\n"),
                                font=("Segoe UI", 11, "bold"), bg=cbg, fg=INK)
                name.pack(side="bottom")
                band = tk.Frame(cell, bg=cbg, height=36, width=74)
                band.pack(side="top", fill="x")
                band.pack_propagate(False)
                ics = tk.Frame(band, bg=cbg)
                ics.place(relx=0.5, rely=0.5, anchor="center")
                for fm in (dom, rec):
                    try:
                        _photo_label(ics, _trait_pil(tkey, fm, 30), cbg).pack(side="left", padx=1)
                    except Exception:
                        pass
                info["cells"].append((tkey, cell, name))

                def _pick(e=None, tk_=tkey):
                    if choice.get(key) == tk_:
                        return
                    choice[key] = tk_
                    win._pick_warn = None
                    head.configure(text="Your trait:", fg=MUTED)
                    _show(tk_)
                    # the picture redrawn where it is (the same height for
                    # every trait: nothing below it moves)
                    redraw = info.get("redraw")
                    if redraw is not None:
                        redraw()
                    rr = getattr(win, "_req_refresh", None)
                    if rr is not None:
                        try:
                            rr()
                        except Exception:
                            pass
                # the whole box is one button: its pictures included (they
                # sit in labels inside frames, which had no click of their
                # own), and a release anywhere inside the box counts
                _click_area(app, cell, _pick)
            _show(choice.get(key), warn)
            return info

        def _details(p):
            _heading(p)
            tk.Label(p, text=("Mendel's experiment" + (f": {m['experiment']}"
                                                         if m.get("experiment") else "")),
                     font=F_BOLD, bg=cbg, fg=MUTED
                     ).pack(anchor="w")
            tk.Label(p, text=m["background"], font=F_TEXT, bg=cbg, fg=INK,
                     wraplength=W - 80, justify="left").pack(anchor="w")
            if m.get("quote"):
                tk.Label(p, text=m["quote"], font=F_QUOTE, bg=cbg, fg="#5a4a20",
                         wraplength=W - 110, justify="left"
                         ).pack(anchor="w", padx=(18, 0), pady=(6, 0))
                tk.Label(p, text="\u2014 " + m.get("quote_src", ""), font=("Segoe UI", 13),
                         bg=cbg, fg=MUTED).pack(anchor="w", padx=(18, 0))
            # a diagram of the experiment, in the game's own peas
            # (mission_diagrams.py)
            if m.get("diagram"):
                try:
                    import mission_diagrams as _md
                    dg = getattr(_md, m["diagram"])(app, p, cbg)
                    if dg is not None:
                        dg.pack(anchor="w", pady=(10, 0))
                except Exception:
                    import logging
                    logging.debug("mission diagram", exc_info=True)
            # a little challenge after Mendel's own numbers (e.g. »How close
            # can you get?«)
            if m.get("challenge"):
                tk.Label(p, text=m["challenge"], font=("Segoe UI", 13, "bold italic"), bg=cbg,
                         fg="#8B4226", wraplength=W - 80, justify="left"
                         ).pack(anchor="w", pady=(10, 0))
            tk.Label(p, text="How to do it", font=F_BOLD, bg=cbg, fg=MUTED
                     ).pack(anchor="w", pady=(10, 2))
            for i, st in enumerate(m["steps"], 1):
                row = tk.Frame(p, bg=cbg)
                row.pack(fill="x", anchor="w", pady=1)
                tk.Label(row, text=f"{i}.", font=F_BOLD, bg=cbg, fg=INK,
                         width=2, anchor="ne").pack(side="left", anchor="n")
                tk.Label(row, text=st, font=F_TEXT, bg=cbg, fg=INK,
                         wraplength=W - 110, justify="left").pack(side="left", anchor="w")

        def _rows(p, items):
            for it in items:
                    text, ok = it[0], it[1]
                    row = tk.Frame(p, bg=cbg)
                    row.pack(fill="x", anchor="w", pady=1)
                    # (ok None: a line for information, e.g. another trait under way)
                    tk.Label(row, text=("\u2022" if ok is None else "\u2611" if ok else "\u2610"),
                             font=("Segoe UI", 16), bg=cbg,
                             fg=(GREEN if ok else MUTED)).pack(side="left", anchor="n")
                    # the forms as icons (faint while not seen yet)
                    for (tk_, fm, seen_) in (it[2] if len(it) > 2 else []):
                        try:
                            ic = row_icon(tk_, fm, 22)
                            _photo_label(row, ic if seen_ else _faded(ic), cbg).pack(
                                side="left", padx=(4, 0))
                        except Exception:
                            pass
                    n_ic = len(it[2]) if len(it) > 2 else 0
                    tk.Label(row, text=text, font=F_TEXT, bg=cbg,
                             fg=(INK if ok else "#6b5a44"), wraplength=W - 90 - 30 * n_ic,
                             justify="left").pack(side="left", anchor="w", padx=(6, 0))

        def _progress(p):
            if is_active:
                prog = evaluate(app, m)
                _rows(p, prog.items)
                if prog.hint:
                    tk.Label(p, text="\u2192 " + prog.hint, font=("Segoe UI", 14, "italic"),
                             bg=cbg, fg="#8a5a20", wraplength=W - 60, justify="left"
                             ).pack(anchor="w", pady=(6, 0))
            elif done:
                rec = load_records(app).get(key)
                if rec and rec.get("items"):
                    tk.Label(p, text=f"How you completed it ({rec.get('date', '')}"
                                     + (", on Realistic" if rec.get("mode") == "enforce" else
                                        ", on Casual" if rec.get("mode") == "off" else "")
                                     + (f", {rec.get('times')} times" if int(rec.get("times", 1) or 1) > 1
                                        else "") + "):",
                             font=F_BOLD, bg=cbg, fg=MUTED).pack(anchor="w", pady=(0, 4))
                    _rows(p, [tuple(x) if not isinstance(x, tuple) else x for x in rec["items"]])
                    tk.Label(p, text="Accept it again for another go.", font=F_SMALL, bg=cbg,
                             fg=MUTED).pack(anchor="w", pady=(6, 0))
                else:
                    tk.Label(p, text="Completed. You may accept it again for another go "
                                     "(with a different trait, perhaps).",
                             font=F_TEXT, bg=cbg, fg=INK, wraplength=W - 60, justify="left"
                             ).pack(anchor="w")
            else:
                tk.Label(p, text="Accept the mission to follow your progress here.",
                         font=F_TEXT, bg=cbg, fg=MUTED, wraplength=W - 60, justify="left"
                         ).pack(anchor="w")

        # Every tab has the same height: enough for the aim and the
        # progress (with room for a full checklist); the longer details
        # scroll inside it.
        def _measure(build):
            f = tk.Frame(card, bg=cbg)
            build(f)
            f.update_idletasks()
            h = f.winfo_reqheight()
            f.destroy()
            return h
        PAD = 10
        # ...and the details too, as far as the screen allows (only what
        # doesn't fit then scrolls)
        try:
            cap = max(220, int(win.winfo_screenheight() * 0.92) - 330)
        except Exception:
            cap = 420

        # as tall as the aim (with its picture) or the progress needs — no
        # more; the longer details scroll inside it
        page_h = max(_measure(_aim), _measure(_progress),
                     240) + 2 * PAD + 8
        page_h = min(page_h, cap)
        if cur == "Difficulty":
            page_h = max(page_h, _measure(lambda f: _difficulty_panel(
                app, tk.Frame(f, bg=cbg, padx=14, pady=PAD), cbg, key, is_active, _fill)
                or [c.pack() for c in f.winfo_children()]) + 2 * PAD + 4)
        if cur == "Roulette":
            # the wheel needs its full height
            page_h = max(page_h, _measure(lambda f: roulette_panel(app, f, cbg).pack())
                         + 2 * PAD + 4)
            app._roulette_panel = None
        page = tk.Frame(card, bg=cbg, highlightbackground=EDGE, highlightthickness=1,
                        height=page_h)
        page.pack(fill="x")
        page.pack_propagate(False)

        if cur == "Details":
            dc = tk.Canvas(page, bg=cbg, highlightthickness=0, bd=0)
            dsb = tk.Scrollbar(page, orient="vertical", command=dc.yview)
            dc.configure(yscrollcommand=dsb.set)
            dsb.pack(side="right", fill="y")
            dc.pack(side="left", fill="both", expand=True)
            dinner = tk.Frame(dc, bg=cbg, padx=14, pady=PAD)
            dc.create_window((0, 0), window=dinner, anchor="nw")
            _details(dinner)
            dinner.update_idletasks()
            dc.configure(scrollregion=(0, 0, dinner.winfo_reqwidth(), dinner.winfo_reqheight()))
            dc._is_details = True
            win._details_canvas = dc
        else:
            body = tk.Frame(page, bg=cbg, padx=14, pady=PAD)
            body.pack(fill="both", expand=True)
            if cur == "Roulette":
                roulette_panel(app, body, cbg).pack(anchor="n")
            elif cur == "Difficulty":
                _difficulty_panel(app, body, cbg, key, is_active, _fill)
            else:
                (_aim if cur == "Aim" else _progress)(body)

        # buttons
        bar = tk.Frame(card, bg=cbg)
        bar.pack(fill="x", pady=(10, 0))
        # the words of heredity explained (Help ▸ Glossary), at hand in a mission
        try:
            gl = tk.Label(bar, text="\U0001F4D6 Glossary", font=("Segoe UI", 12, "underline"),
                          bg=cbg, fg="#4f7d3a", cursor="hand2")
            gl.pack(side="left")
            gl.bind("<Button-1>", lambda e: app._show_help("Glossary"))
        except Exception:
            pass
        if is_active:
            _btn(bar, "Abandon mission", lambda: abandon(app, parent=win)).pack(side="right")
            _btn(bar, "Restart mission",
                 lambda k=key: restart_asked(app, k, parent=win)).pack(side="right", padx=(0, 8))
        else:
            def _acc(k=key, m=m):
                # a mission with a choice (a trait) needs it first
                if (m.get("choose_trait") and m.get("choose_default")
                        and not (getattr(app, "_mission_choice", None) or {}).get(k)):
                    if not isinstance(getattr(app, "_mission_choice", None), dict):
                        app._mission_choice = {}
                    app._mission_choice[k] = m["choose_default"]
                if m.get("choose_trait") and not (
                        getattr(app, "_mission_choice", None) or {}).get(k):
                    tabs[k] = "Aim"
                    win._pick_warn = k
                    _fill()
                    return
                # the tab to show is set first: accepting rebuilds the board
                # once, already on it
                before = tabs.get(k)
                tabs[k] = "Roulette" if k == "mission_roulette" else "Progress"
                # the mission's garden on the difficulty chosen on the card
                # (»Play on«); the garden left behind keeps its own
                app._next_garden_mode = (None if getattr(app, "_tutorial_active", False)
                                         else play_on_mode(app))
                try:
                    ok_ = accept(app, k, parent=win)
                finally:
                    app._next_garden_mode = None
                if not ok_:
                    if before is None:
                        tabs.pop(k, None)
                    else:
                        tabs[k] = before
                    return
                # accepted: off to the new garden. The Monastery map and the
                # board close (Plant Roulette: the board stays, its wheel
                # is spun there)
                for w_ in (getattr(app, "_monastery_win", None),
                           None if k == "mission_roulette" else win):
                    try:
                        if w_ is not None and w_.winfo_exists():
                            w_.destroy()
                    except Exception:
                        pass
            acc_b = _btn(bar, "Accept mission" if not done else "Accept again", _acc,
                         primary=True)
            acc_b.pack(side="right")
            # (what accepting does to the garden: a hover tip, not a line)
            try:
                import sys as _sys
                _tt = getattr(_sys.modules.get("__main__"), "_attach_tooltip", None)
                if _tt is not None:
                    _tt(acc_b, ("Leaves the practice garden and saves your own garden."
                                if getattr(app, "_tutorial_active", False) else
                                "Saves your current garden, then starts a new one for "
                                "the mission."))
            except Exception:
                pass
            if not getattr(app, "_tutorial_active", False):
                # which difficulty it starts on (chosen on the Difficulty tab)
                md_ = play_on_mode(app)
                pl = tk.Frame(bar, bg=cbg, cursor="hand2")
                pl.pack(side="right", padx=(0, 12))
                if md_ == "enforce":
                    try:
                        ph_ = app._laurel_photo(18)
                        if ph_ is not None:
                            tk.Label(pl, image=ph_, bg=cbg, cursor="hand2").pack(side="left",
                                                                              padx=(0, 3))
                    except Exception:
                        pass
                tk.Label(pl, text=("on Realistic" if md_ == "enforce" else "on Casual"),
                         font=("Segoe UI", 12, "underline"), bg=cbg, fg="#4f7d3a",
                         cursor="hand2").pack(side="left")
                for w_ in (pl,) + tuple(pl.winfo_children()):
                    _click(app, w_, lambda k=key: (tabs.__setitem__(k, "Difficulty"), _fill()))

    win._fill = _fill

    bar = tk.Frame(win, bg=bg, padx=22, pady=12)
    bar.pack(fill="x")
    _btn(bar, "Close", win.destroy).pack(side="right")

    def _on_wheel(e):
        if getattr(e, "num", None) == 4:
            step = -1
        elif getattr(e, "num", None) == 5:
            step = 1
        else:
            d = int(getattr(e, "delta", 0) or 0)
            if d == 0:
                return
            step = -int(d / 120) if abs(d) >= 120 else (-1 if d > 0 else 1)
        # over a card's details: they scroll, not the board
        try:
            w = win.winfo_containing(e.x_root, e.y_root)
            while w is not None and w is not win:
                if getattr(w, "_is_details", False):
                    w.yview_scroll(step * 2, "units")
                    return
                w = w.master
        except Exception:
            pass
        canvas.yview_scroll(step * 2, "units")
    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        win.bind(seq, _on_wheel)        # (the window's tag: every widget in it)
    win.bind("<Escape>", lambda e: win.destroy())
    # the arrow keys go through the missions of the tier shown
    win.bind("<Left>", lambda e: getattr(win, "_step", lambda d: None)(-1))
    win.bind("<Right>", lambda e: getattr(win, "_step", lambda d: None)(1))

    # live progress while the board is open (rebuilt only when it changed)
    def _signature():
        try:
            got = app._load_achievements()
        except Exception:
            got = {}
        m = active_mission(app)
        p = evaluate(app, m) if m is not None else None
        return (tuple(sorted(got)), getattr(app, "_active_mission", None),
                tuple(p.items) if p else (), p.hint if p else "", _blocked_reason(app))

    win._signature = _signature

    def _live():
        try:
            if not win.winfo_exists():
                return
        except Exception:
            return
        try:
            sig = _signature()
            spinning = (getattr(app, "_roulette_state", None) or {}).get("spinning")
            if sig != getattr(win, "_sig", None) and not spinning:
                win._sig = sig
                y = canvas.yview()[0]
                _fill()
                canvas.yview_moveto(y)
        except Exception:
            pass
        win.after(3000, _live)

    _fill()
    try:
        win._sig = _signature()
    except Exception:
        pass
    # centred, at the top of the screen
    try:
        win.update_idletasks()
        x = max(0, (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2)
        win.geometry(f"+{x}+{12}")
    except Exception:
        pass
    win.deiconify()
    win.lift()
    win.after(3000, _live)
    return win
