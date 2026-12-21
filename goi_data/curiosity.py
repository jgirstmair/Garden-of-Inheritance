"""
curiosity.py — the Curiosity Garden and the genetics of its Gene Workshop.

The Curiosity Garden is a garden of its own, kept strictly apart from the
real simulation: missions, achievements and found species are not earned
there, and its plants can't be exported. In it, the Gene Workshop spends
mutation points (earned with missions) on a mutation in ONE pea of a bud
or open flower of the selected plant: an egg cell mutates, so only that
pea carries it, once (one copy). The plant has to nourish the pod
until it is ripe; the pea is harvested like any other (»Mutant pea« in the
seed bag), sown, and passed on by the real rules.

Everything a mutation does is invented (»curiosity genes«), but it follows
the rules of real genes:
  - recessive (R): shows with two copies; dominant (D): with one;
    intermediate (I): one copy shows half way (pink between red and white);
    lethal (L): two copies kill the seedling (an albino) — a 2 : 1 ratio.
  - some only show on purple-flowered plants (rule "A": the plant's own
    pigments need gene A, as all anthocyanins of the pea do) or only on
    white-flowered ones (rule "a": purple covers the pale yellow).
  - every gene lies somewhere on one of the seven real pea chromosomes; the
    nearest of Mendel's genes on the same chromosome is linked to it, by the
    distance (about 0.35 cM per Mb, Haldane's map function).
  - nothing of this touches the real genotype: the genes are kept in the
    genotype under "_curio", a key the game's own genetics never reads (keys
    with "_" are never inherited by it): this module passes them on.

Data (data/curiosity.json): the points spent and the registry of genes made
(where each lies, what it does).
"""
import json
import math
import os
import random
import sys

# ---------------------------------------------------------------------------
# points and chances
# ---------------------------------------------------------------------------
TIER_POINTS = {"easy": 1, "medium": 2, "hard": 3}
REALISTIC_BONUS = 1
ACHIEVEMENT_POINTS = 1        # every achievement unlocked
TUTORIAL_BONUS = 3            # the whole tutorial done (besides its parts' achievements)
RECALL_COST = 5               # a mutation made before, made again (it always works)
LETHAL_MIN_OFFSPRING = 30     # "A Fatal Quarter": offspring of two carriers, at least
BASE_COST = 1                 # a random mutation
BASE_CHANCE = 0.20            # ... works this often (visible); else a silent one
STEP_CHANCE = 0.15            # each extra point
MAX_EXTRA = 4                 # (up to 80 %)
PART_COST = 2                 # choosing the part of the plant
HARM_SHARE = 0.35             # of the visible mutations, this many do harm
RARITY_W = {"C": 60, "U": 30, "R": 10}
RARITY_NAME = {"C": "common", "U": "uncommon", "R": "rare"}
CM_PER_MB = 0.35              # rough average for the pea genome

PARTS = [("flower", "Flowers"), ("pea", "Peas"), ("leaf", "Leaves"),
         ("stem", "Stem & growth"), ("pod", "Pods")]
INH_NAME = {"R": "recessive", "D": "dominant", "I": "intermediate",
            "L": "lethal when double"}


def _m(id, name, sym, part, inh, rarity, looks=None, fx=None, rule=None, harm=False,
       what="", real=""):
    return {"id": id, "name": name, "sym": sym, "part": part, "inh": inh,
            "rarity": rarity, "looks": dict(looks or {}), "fx": dict(fx or {}),
            "rule": rule, "harm": harm, "what": what, "real": real}


MUTATIONS = [
    # ---- flowers: colour (the plant's own pigments: on purple plants) ----
    _m("blush", "Blush", "bl", "flower", "R", "C", {"fl_pink": 1}, rule="A",
       what="pink flowers", real="real pea gene b gives pink flowers"),
    _m("crimson", "Crimson", "Cr", "flower", "I", "U", {"fl_crimson": 1}, rule="A",
       what="deep red flowers (one copy: rose)", real="sweet peas"),
    _m("sky", "Sky", "sk", "flower", "R", "U", {"fl_sky": 1}, rule="A",
       what="pale blue flowers", real="blue sweet peas"),
    _m("maroon", "Maroon", "mr", "flower", "R", "R", {"fl_maroon": 1}, rule="A",
       what="almost black flowers", real="the sweet pea 'Matucana'"),
    _m("salmon", "Salmon", "sa", "flower", "R", "U", {"fl_salmon": 1}, rule="A",
       what="salmon-orange flowers", real="sweet peas"),
    _m("primrose", "Primrose", "pr", "flower", "R", "R", {"fl_yellow": 1}, rule="a",
       what="pale yellow flowers (only white-flowered plants: purple covers it)",
       real="yellow wild peas (Lathyrus chloranthus)"),
    # ---- flowers: pattern and size ----
    _m("painted", "Painted", "Pt", "flower", "D", "U", {"fl_painted": 1}, rule="A",
       what="coloured banner, white wings", real="the sweet pea 'Painted Lady'"),
    _m("picotee", "Picotee", "Pc", "flower", "D", "R", {"fl_picotee": 1}, rule="A",
       what="white petals with a coloured edge", real="carnations, sweet peas"),
    _m("flake", "Flake", "Fk", "flower", "I", "R", {"fl_flake": 1}, rule="A",
       what="coloured flecks and streaks", real="striped tulips"),
    _m("veined", "Veined", "vn", "flower", "R", "U", {"fl_stripe": 1}, rule="A",
       what="bold dark veins on the petals", real="veined sweet peas"),
    _m("giantbloom", "Giant Bloom", "Gb", "flower", "I", "U", {"fl_giant": 1},
       what="flowers half as big again", real="large-flowered sweet peas"),
    _m("tinybloom", "Tiny Bloom", "tb", "flower", "R", "C", {"fl_tiny": 1},
       what="small flowers", real="wild peas"),
    # ---- peas (the pea's own colour, like yellow / green) ----
    _m("ruby", "Ruby", "rb", "pea", "R", "U", {"ps_ruby": 1},
       what="red peas", real="red beans"),
    _m("coal", "Coal", "co", "pea", "R", "R", {"ps_coal": 1},
       what="black peas", real="black beans and chickpeas"),
    _m("bluegreen", "Blue-green", "bg", "pea", "R", "C", {"ps_blue": 1},
       what="blue-green peas", real="blue-green field peas"),
    _m("gold", "Gold", "go", "pea", "R", "R", {"ps_gold": 1},
       what="glossy gold peas", real="(made up)"),
    _m("freckle", "Freckle", "Fr", "pea", "D", "C", {"ps_speckle": 1},
       what="speckled peas", real="speckled beans"),
    _m("twotone", "Two-tone", "Tt", "pea", "I", "U", {"ps_twotone": 1},
       what="peas half one colour, half another", real="'Yin-Yang' beans"),
    _m("jumbo", "Jumbo", "Jb", "pea", "I", "U", {"ps_jumbo": 1},
       what="big peas", real="broad beans"),
    _m("mini", "Mini", "mi", "pea", "I", "C", {"ps_mini": 1},
       what="small peas", real="lentils"),
    # ---- leaves ----
    _m("goldleaf", "Gold Leaf", "gl", "leaf", "R", "C", {"lf_gold": 1},
       what="yellow-green leaves", real="golden garden plants"),
    _m("wine", "Wine", "Wn", "leaf", "D", "U", {"lf_wine": 1}, rule="A",
       what="purple-red leaves", real="red-leaved beech, red lettuce"),
    _m("silver", "Silver", "Sv", "leaf", "D", "U", {"lf_silver": 1},
       what="silvery blue-grey leaves", real="blue-leaved cabbage"),
    _m("stripe", "Stripe", "st", "leaf", "R", "C", {"lf_stripe": 1},
       what="a pale stripe down each leaf", real="variegated hostas"),
    _m("margin", "Margin", "mg", "leaf", "R", "R", {"lf_margin": 1},
       what="pale leaf edges", real="variegated pelargoniums"),
    _m("spotted", "Spotted", "sp", "leaf", "R", "U", {"lf_spots": 1},
       what="pale spots on the leaves", real="lungwort"),
    _m("bigleaf", "Big Leaf", "Bl", "leaf", "I", "U", {"lf_big": 1},
       what="large leaves", real=""),
    _m("smallleaf", "Small Leaf", "sl", "leaf", "R", "C", {"lf_small": 1},
       what="small leaves", real=""),
    _m("redtendril", "Red Tendril", "Rt", "leaf", "D", "C", {"td_red": 1}, rule="A",
       what="red tendrils", real=""),
    # ---- stem and growth ----
    _m("purplestem", "Purple Stem", "Ps", "stem", "D", "U", {"st_purple": 1}, rule="A",
       what="a purple stem", real="purple basil"),
    _m("redring", "Red Ring", "Rr", "stem", "D", "C", {"st_ring": 1}, rule="A",
       what="a red ring where each leaf sits", real="real pea gene D"),
    _m("giant", "Giant", "Gi", "stem", "I", "U", {"ht_giant": 1},
       what="a big, lush plant", real="giant sunflowers"),
    _m("bush", "Bush", "bu", "stem", "R", "C", {"ht_bush": 1},
       what="a small, compact plant", real="bush beans"),
    # ---- pods (the mother's tissue: they show on the plant that has them) ----
    _m("purplepod", "Purple Pod", "Pp", "pod", "D", "C", {"pd_purple": 1}, rule="A",
       what="purple pods", real="real purple-podded peas"),
    _m("redpod", "Red Pod", "rp", "pod", "R", "R", {"pd_red": 1}, rule="A",
       what="red pods", real="red runner-bean pods"),
    _m("blackpod", "Black Pod", "bp", "pod", "R", "R", {"pd_black": 1}, rule="A",
       what="almost black pods", real=""),
    _m("tiger", "Tiger", "Tg", "pod", "I", "R", {"pd_tiger": 1},
       what="striped pods", real="'Dragon Tongue' beans"),
    _m("speckpod", "Speckled Pod", "Sk", "pod", "D", "U", {"pd_speckle": 1},
       what="speckled pods", real="borlotti beans"),
    _m("longpod", "Long Pod", "Lp", "pod", "I", "U", {"pd_long": 1},
       what="long pods", real="yard-long beans"),
    _m("stubby", "Stubby", "sb", "pod", "R", "C", {"pd_stubby": 1},
       what="short pods", real=""),
    # ---- hardiness (helpful, with a small price) ----
    _m("frosthardy", "Frost-hardy", "Fh", "leaf", "D", "U",
       {"lf_hairs": 1, "lf_small": 0.35}, {"frost": True},
       what="frost hurts it much less; smaller, fine-haired leaves",
       real="cold-adapted plants are compact and hairy"),
    _m("heathardy", "Heat-hardy", "Hh", "leaf", "I", "U",
       {"lf_narrow": 1, "lf_silver": 0.45}, {"heat": True},
       what="heat hurts it much less; narrow leaves with a blue-grey bloom",
       real="wax reflects sunlight; narrow leaves lose less water"),
    _m("weevilshy", "Weevil-shy", "ws", "pod", "R", "U", {}, {"weevil_shy": True},
       what="pea weevils leave its flowers alone",
       real="seed-pest resistance is bred for in real legumes"),
    # ---- harmful ----
    _m("flowerless", "Flowerless", "fl", "flower", "R", "U", {}, {"cap": 3}, harm=True,
       what="never flowers (so no bees, no weevils, no seeds)",
       real="non-flowering mutants"),
    _m("late", "Late Bloomer", "lb", "flower", "R", "C", {}, {"late": 14}, harm=True,
       what="flowers about two weeks later", real="real late-flowering pea genes"),
    _m("podless", "Podless", "pl", "pod", "R", "U", {}, {"podless": True}, harm=True,
       what="flowers, but no pods form (female sterile)", real="female-sterile mutants"),
    _m("sterile", "Sterile", "ste", "flower", "R", "R", {"fl_pale": 1},
       {"podless": True, "no_pollen": True}, harm=True,
       what="pale flowers: no pollen and no pods", real="sterile mutants"),
    _m("nopollen", "No Pollen", "np", "flower", "R", "U", {}, {"no_pollen": True},
       harm=True, what="empty anthers: it can't pollinate itself (no emasculation "
                       "needed: a ready-made mother for crosses)",
       real="male sterility, used to make hybrid seed"),
    _m("stunted", "Stunted", "su", "stem", "R", "U", {"ht_stunt": 1}, {"pace": 1.6},
       harm=True, what="stays tiny and grows slowly", real="dwarfing mutants"),
    _m("weakling", "Weakling", "wk", "leaf", "R", "C", {"lf_pale": 1}, {"weak": True},
       harm=True, what="a weak plant: loses water and health faster", real=""),
    _m("tender", "Tender", "te", "leaf", "R", "C", {"lf_pale": 0.5}, {"tender": True},
       harm=True, what="frost, heat and drought hurt it twice as much", real=""),
    _m("albino", "Albino", "alb", "leaf", "L", "U", {"lf_albino": 1}, {"lethal": True},
       harm=True, what="two copies: a white seedling without chlorophyll, which dies; "
                       "one copy: a normal plant", real="real chlorophyll mutants"),
]
SILENT = _m("silent", "Silent", "s", "", "R", "C",
            what="no visible effect (most real mutations are like that)")
MUT = {m["id"]: m for m in MUTATIONS}
MUT["silent"] = SILENT


# ---------------------------------------------------------------------------
# where things are kept
# ---------------------------------------------------------------------------
def _base_dir():
    for mod in [sys.modules.get("__main__")] + list(sys.modules.values()):
        base = getattr(mod, "_PG_BASE_DIR", None)
        if isinstance(base, str) and base:
            return base
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _data_path():
    return os.path.join(_base_dir(), "data", "curiosity.json")


_DATA = {"cache": None}


def load_data():
    if _DATA["cache"] is not None:
        return _DATA["cache"]
    d = {}
    try:
        with open(_data_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("spent", 0)
    d.setdefault("genes", {})
    d.setdefault("next", 1)
    _DATA["cache"] = d
    return d


def save_data():
    d = load_data()
    try:
        os.makedirs(os.path.dirname(_data_path()), exist_ok=True)
        with open(_data_path(), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


GARDEN_FILE = "garden_Curiosity_Garden.json"


def garden_path():
    """The one Curiosity Garden's save (kept whenever it is left)."""
    return os.path.join(_base_dir(), "data", GARDEN_FILE)


def started():
    return bool(load_data().get("started"))


def mark_started(when=""):
    d = load_data()
    if not d.get("started"):
        d["started"] = str(when or True)
        save_data()


def dex():
    """The catalogue of every mutation ever made, kept for the profile (a
    new Curiosity Garden doesn't clear it): {mutation id: {"made": True,
    "seen": True}}. Kept up to date from the registry."""
    d = load_data()
    x = d.get("dex")
    if not isinstance(x, dict):
        x = d["dex"] = {}
    changed = False
    for info in (d.get("genes") or {}).values():
        mid = info.get("mut")
        if not mid or mid == "silent":
            continue
        e = x.get(mid)
        if not isinstance(e, dict):
            e = x[mid] = {}
        if not e.get("made"):
            e["made"] = True
            changed = True
        if info.get("seen") and not e.get("seen"):
            e["seen"] = True
            changed = True
    if changed:
        save_data()
    return x


def wipe(when=""):
    """A new Curiosity Garden: every invented gene is forgotten (the
    registry emptied). The points spent stay spent; the achievements
    earned and the catalogue of mutations stay too."""
    dex()
    d = load_data()
    d["genes"] = {}
    d["wipes"] = int(d.get("wipes", 0) or 0) + 1
    d["started"] = str(when or True)
    save_data()


def forget_cache():
    _DATA["cache"] = None


def registry():
    return load_data()["genes"]


def is_on(app):
    return bool(getattr(app, "_curiosity", False))


# ---------------------------------------------------------------------------
# mutation points
# ---------------------------------------------------------------------------
SPECIES_POINTS = 1          # every visitor species identified (named in Wildlife)


def _first_realistic(rec):
    """Whether a mission was done on Realistic the first time: only that
    earns the Realistic point (a replay earns nothing). Older records
    (before this was kept): on Realistic at all."""
    rec = rec or {}
    if "first_realistic" in rec:
        return bool(rec.get("first_realistic"))
    return bool(rec.get("realistic"))


def _species_identified():
    try:
        with open(os.path.join(_base_dir(), "data", "species_identified.json"), "r",
                  encoding="utf-8") as f:
            d = json.load(f)
        return list(d) if isinstance(d, dict) else []
    except Exception:
        return []


def points(app=None):
    """(earned, spent, left)."""
    earned = 0
    try:
        import missions as _ms
        rec = _ms.load_records(app)
        for m in _ms.MISSIONS:
            r = rec.get(m["key"])
            if not r:
                continue
            earned += TIER_POINTS.get(m.get("tier"), 1)
            if _first_realistic(r):
                earned += REALISTIC_BONUS
    except Exception:
        pass
    ach = _achievements()
    earned += ACHIEVEMENT_POINTS * len(ach)
    if "tutorial_6" in ach:
        earned += TUTORIAL_BONUS
    earned += int(load_data().get("weevil_points", 0) or 0)
    earned += SPECIES_POINTS * len(_species_identified())
    spent = int(load_data().get("spent", 0) or 0)
    return earned, spent, max(0, earned - spent)


# ---------------------------------------------------------------------------
# pea weevils for mutation points: every weevil caught in a garden of one's
# own or a mission (never in Weevil Patrol, the tutorial or the Curiosity
# Garden) goes to a tally kept for the whole profile; in the weevil jar it is
# traded, WEEVILS_PER_POINT for one mutation point
# ---------------------------------------------------------------------------
WEEVILS_PER_POINT = 3


def weevils():
    """Weevils caught and not traded yet (all gardens)."""
    return int(load_data().get("weevils", 0) or 0)


def add_weevil(n=1):
    d = load_data()
    d["weevils"] = int(d.get("weevils", 0) or 0) + int(n)
    save_data()


def trade_weevils():
    """Every full WEEVILS_PER_POINT weevils become a mutation point; the
    points gained."""
    d = load_data()
    k = int(d.get("weevils", 0) or 0) // WEEVILS_PER_POINT
    if k <= 0:
        return 0
    d["weevils"] = int(d.get("weevils", 0) or 0) - k * WEEVILS_PER_POINT
    d["weevil_points"] = int(d.get("weevil_points", 0) or 0) + k
    save_data()
    return k


def _achieved():
    try:
        with open(os.path.join(_base_dir(), "data", "achievements.json"), "r",
                  encoding="utf-8") as f:
            d = json.load(f)
        return set(d) if isinstance(d, dict) else set()
    except Exception:
        return set()


def _achievements():
    try:
        with open(os.path.join(_base_dir(), "data", "achievements.json"), "r",
                  encoding="utf-8") as f:
            d = json.load(f)
        return [k for k in d if not str(k).startswith("_")] if isinstance(d, dict) else []
    except Exception:
        return []


def points_breakdown(app=None):
    """[(where from, how many, points)] for the workshop's help."""
    rows = []
    try:
        import missions as _ms
        rec = _ms.load_records(app)
        for tier in ("easy", "medium", "hard"):
            done = [m for m in _ms.MISSIONS if m.get("tier") == tier and rec.get(m["key"])]
            real = [m for m in done if _first_realistic(rec.get(m["key"]))]
            tot = sum(1 for m in _ms.MISSIONS if m.get("tier") == tier)
            rows.append((f"{tier.capitalize()} missions ({TIER_POINTS[tier]} each)",
                         f"{len(done)} of {tot}", len(done) * TIER_POINTS[tier]))
            if real:
                rows.append((f"  on Realistic (+{REALISTIC_BONUS} each)", f"{len(real)}",
                             len(real) * REALISTIC_BONUS))
    except Exception:
        pass
    ach = _achievements()
    tut = [k for k in ach if str(k).startswith("tutorial")]
    cur = [k for k in ach if str(k).startswith("curio_")]
    other = len(ach) - len(tut) - len(cur)
    rows.append(("Tutorial parts (achievements)", f"{len(tut)}", len(tut) * ACHIEVEMENT_POINTS))
    rows.append(("The whole tutorial done", "\u2714" if "tutorial_6" in ach else "\u2013",
                 TUTORIAL_BONUS if "tutorial_6" in ach else 0))
    rows.append(("Other achievements (1 each)", f"{other}", other * ACHIEVEMENT_POINTS))
    rows.append(("Curiosity Garden achievements (1 each)", f"{len(cur)}",
                 len(cur) * ACHIEVEMENT_POINTS))
    sp = len(_species_identified())
    rows.append((f"Visitor species identified ({SPECIES_POINTS} each)", f"{sp}",
                 sp * SPECIES_POINTS))
    wp = int(load_data().get("weevil_points", 0) or 0)
    rows.append((f"Pea weevils traded ({WEEVILS_PER_POINT} for 1)",
                 f"{wp * WEEVILS_PER_POINT}", wp))
    return rows


def points_table():
    """[(mission title, tier, points, realistic bonus, done?, on realistic?)]."""
    out = []
    try:
        import missions as _ms
        rec = _ms.load_records(None)
        for m in _ms.MISSIONS:
            r = rec.get(m["key"]) or {}
            out.append((m.get("title", m["key"]), m.get("tier"), TIER_POINTS.get(m.get("tier"), 1),
                        REALISTIC_BONUS, bool(r), _first_realistic(r) if r else False))
    except Exception:
        pass
    return out


def cost(extra, part):
    return BASE_COST + max(0, int(extra or 0)) + (PART_COST if part else 0)


def chance(extra):
    return min(BASE_CHANCE + STEP_CHANCE * max(0, min(MAX_EXTRA, int(extra or 0))), 0.80)


# ---------------------------------------------------------------------------
# the chromosomes (Mendel's genes as landmarks)
# ---------------------------------------------------------------------------
def _app_cls():
    for mod in [sys.modules.get("__main__")] + list(sys.modules.values()):
        c = getattr(mod, "GardenApp", None)
        if c is not None and hasattr(c, "_CHROMS"):
            return c
    return None


def chroms():
    c = _app_cls()
    if c is not None:
        return dict(c._CHROMS)
    return {1: (508, 0.42, ""), 2: (508, 0.58, ""), 3: (538, 0.89, ""), 4: (515, 0.75, ""),
            5: (643, 0.62, ""), 6: (546, 0.43, ""), 7: (566, 0.77, "")}


def mendel_loci():
    """[(chromosome, Mb, gene)]."""
    c = _app_cls()
    if c is None:
        return [(1, 381, "P"), (2, 498, "I"), (3, 105, "R"), (3, 288, "Gp"), (4, 19, "Fa"),
                (5, 628, "V"), (5, 640, "Le"), (6, 97, "A"), (6, 289, "Mfa")]
    return [(int(x[0]), float(x[1]), str(x[2])) for x in c._MENDEL_LOCI]


def recomb(d_mb):
    """Recombination fraction for a distance in Mb (Haldane)."""
    cm = abs(float(d_mb)) * CM_PER_MB
    return 0.5 * (1.0 - math.exp(-2.0 * cm / 100.0))


def landmark(chrom, mb):
    """(gene, its Mb, recombination) of the nearest of Mendel's genes on the
    same chromosome, or (None, None, 0.5)."""
    best = None
    for c, pos, g in mendel_loci():
        if c == chrom and (best is None or abs(pos - mb) < abs(best[1] - mb)):
            best = (g, pos)
    if best is None:
        return None, None, 0.5
    return best[0], best[1], recomb(best[1] - mb)


def place_gene(rng=random):
    ch = chroms()
    keys = sorted(ch)
    tot = sum(ch[k][0] for k in keys)
    r = rng.random() * tot
    for k in keys:
        r -= ch[k][0]
        if r <= 0:
            break
    length = ch[k][0]
    return k, round(rng.uniform(4, length - 4), 1)


# ---------------------------------------------------------------------------
# a plant's curiosity genes
# ---------------------------------------------------------------------------
def curio(geno):
    """The "_curio" part of a genotype: {"genes": {gid: [a0, a1, L, l0]}, ...}
    (a0 / a1 the two copies, "+" normal; L the landmark gene, l0 its allele
    on the chromosome that carries a0), or None."""
    if not isinstance(geno, dict):
        return None
    c = geno.get("_curio")
    if not isinstance(c, dict) or not isinstance(c.get("genes"), dict):
        return None
    return c


def copies(entry):
    try:
        return sum(1 for a in entry[:2] if a not in ("+", None, ""))
    except Exception:
        return 0


def _has_A(geno):
    try:
        return any("A" == str(a) for a in (geno.get("A") or ()))
    except Exception:
        return True


def _pair(geno, loc):
    p = (geno or {}).get(loc)
    if isinstance(p, (list, tuple)) and len(p) == 2:
        return p
    return None


def effects(geno, reg=None):
    """(looks {code: strength}, fx {...}, [(mutation, copies, shown)])."""
    c = curio(geno)
    looks, fx, rows = {}, {}, []
    if c is None:
        return looks, fx, rows
    reg = registry() if reg is None else reg
    hasA = _has_A(geno)
    for gid, e in c["genes"].items():
        info = reg.get(gid)
        if not info:
            continue
        m = MUT.get(info.get("mut"))
        if m is None:
            continue
        n = copies(e)
        if n == 0:
            continue
        inh = m["inh"]
        shown = (n >= 1) if inh in ("D", "I") else (n == 2)
        if shown and m.get("rule") == "A" and not hasA:
            shown = False
        if shown and m.get("rule") == "a" and hasA:
            shown = False
        rows.append((m, n, shown, gid))
        if not shown:
            continue
        s = 0.5 if (inh == "I" and n == 1) else 1.0
        for code, full in m["looks"].items():
            looks[code] = max(looks.get(code, 0.0), round(s * float(full), 2))
        for k, v in m["fx"].items():
            if k == "cap":
                fx[k] = min(int(fx.get(k, 7)), int(v))
            elif k in ("late",):
                fx[k] = int(fx.get(k, 0)) + int(v)
            elif k == "pace":
                fx[k] = max(float(fx.get(k, 1.0)), float(v))
            else:
                fx[k] = v
    if "lethal" in fx:
        looks = {"lf_albino": 1.0}
    return looks, fx, rows


def looks_text(looks):
    return ",".join(f"{k}:{v:g}" for k, v in sorted(looks.items()))


def render_traits(plant=None, traits=None, geno=None):
    """The traits dict for pea_render: the plant's own, plus "_looks"."""
    tr = dict(traits if traits is not None else (getattr(plant, "traits", {}) or {}))
    g = geno if geno is not None else getattr(plant, "genotype", None)
    if curio(g) is None:
        return tr
    looks, fx, rows = effects(g)
    if looks:
        tr["_looks"] = looks_text(looks)
    return tr


def mark(geno):
    """The label of the Gene Workshop's own mutant pea ("Stripe"), or None."""
    c = curio(geno)
    return c.get("mark") if c else None


# ---------------------------------------------------------------------------
# the \u2726 mark: a mutated plant wherever it is shown (TIE, seed bag, ...)
# ---------------------------------------------------------------------------
MARK = "\u2726"
MARK_FG = "#7a4f9a"


def geno_of(obj):
    """The genotype of a plant, a seed or an archive snapshot (dict)."""
    if isinstance(obj, dict):
        g = obj.get("genotype")
        if isinstance(g, dict):
            return g
        return obj if "_curio" in obj else None
    g = getattr(obj, "genotype", None)
    return g if isinstance(g, dict) else None


def _alleles(sym, e):
    a = [sym if x not in ("+", None, "") else "+" for x in e[:2]]
    a.sort(key=lambda x: x == "+")
    return "/".join(a)


def mark_tip(obj, revealed=False, grown=None, parts=None):
    """The tooltip of a plant's \u2726 mark, or None when it gets none.
    Marked: the Gene Workshop's own mutant pea (and the plant grown from
    it), and every plant that shows an invented gene. With the genes
    revealed, the plants that only carry one are marked as well. A seed
    not sown yet (grown False) shows nothing yet: only the mutant pea and,
    revealed, what it carries. parts: only the mutations of these parts of
    the plant (the TIE's trait pictures: see TRAIT_PARTS); silent ones in
    every view."""
    if grown is None:
        grown = not (isinstance(obj, dict) and obj.get("_unsown"))
    g = geno_of(obj)
    c = curio(g)
    if c is None:
        return None
    reg = registry()
    lines = []
    # the mutant pea (a seed: "mark_gene"), or the plant grown from it ("mutant")
    mg = (c.get("mark_gene") if c.get("mark") else None) or c.get("mutant")
    if mg:
        info = reg.get(mg) or {}
        m = MUT.get(info.get("mut")) or SILENT
        if parts is not None and m["id"] != "silent" and m["part"] not in parts:
            pass
        elif m["id"] == "silent":
            lines.append("Mutant pea from the Gene Workshop: a silent mutation "
                         "(no visible effect)")
        else:
            lines.append(f"Mutant pea from the Gene Workshop: {m['name']} "
                         f"({INH_NAME.get(m['inh'], '')})")
        if lines and not c.get("mark"):
            lines[-1] = lines[-1].replace("Mutant pea from the Gene Workshop",
                                          "Grown from the Gene Workshop's mutant pea")
    try:
        looks, fx, rows = effects(g, reg)
    except Exception:
        rows = []
    for m, n, shown, gid in rows:
        if parts is not None and m["id"] != "silent" and m["part"] not in parts:
            continue
        if m["id"] == "silent":
            if revealed and gid != mg:
                e = c["genes"].get(gid) or []
                lines.append(f"Carries a silent mutation ({_alleles(m['sym'], e)})")
            continue
        e = c["genes"].get(gid) or []
        al = f" ({_alleles(m['sym'], e)})" if revealed else ""
        if shown and grown:
            lines.append(f"{m['name']}{al}: {m['what']}" if m.get("what") else
                         f"{m['name']}{al}")
        elif revealed and shown:
            lines.append(f"Carries {m['name']}{al}, will show")
        elif revealed:
            lines.append(f"Carries {m['name']}{al}, not shown")
    if not lines:
        return None
    return MARK + " " + "\n".join(lines)


# The parts each of the TIE's trait pictures stands for (the plant's height:
# the whole plant, its stem and leaves)
TRAIT_PARTS = {
    "flower_color": {"flower"}, "flower_position": {"flower"},
    "pod_color": {"pod"}, "pod_shape": {"pod"},
    "seed_color": {"pea"}, "seed_shape": {"pea"},
    "plant_height": {"stem", "leaf"},
}


class _MarkTip:
    """A small tooltip for a mark (a widget, or a canvas item by tag)."""

    def __init__(self, widget, text, tag=None):
        self.w, self.text, self.top = widget, text, None
        if tag is None:
            widget.bind("<Enter>", self.show, add="+")
            widget.bind("<Leave>", self.hide, add="+")
        else:
            widget.tag_bind(tag, "<Enter>", self.show, add="+")
            widget.tag_bind(tag, "<Leave>", self.hide, add="+")

    def show(self, e=None):
        self.hide()
        try:
            import tkinter as tk
            t = tk.Toplevel(self.w)
            t.wm_overrideredirect(True)
            try:
                t.attributes("-topmost", True)
            except Exception:
                pass
            tk.Label(t, text=self.text, justify="left", bg="#F4ECFA", fg="#3d2452",
                     font=("Segoe UI", 11), padx=8, pady=4, relief="solid", bd=1,
                     wraplength=360).pack()
            x = (e.x_root if e is not None else self.w.winfo_rootx()) + 12
            y = (e.y_root if e is not None else self.w.winfo_rooty()) + 16
            t.wm_geometry(f"+{x}+{y}")
            self.top = t
        except Exception:
            self.top = None

    def hide(self, e=None):
        if self.top is not None:
            try:
                self.top.destroy()
            except Exception:
                pass
            self.top = None


def tk_mark(parent, tip, bg=None, size=12):
    """A \u2726 label with the tooltip (the caller packs or places it)."""
    import tkinter as tk
    kw = {"bg": bg} if bg else {}
    lbl = tk.Label(parent, text=MARK, fg=MARK_FG, font=("Segoe UI", size, "bold"),
                   padx=0, pady=0, bd=0, cursor="question_arrow", **kw)
    lbl._mark_tip = _MarkTip(lbl, tip)
    return lbl


_CMARK_N = 0


def canvas_mark(canvas, x, y, tip, size=12, anchor="center", tags=()):
    """A \u2726 drawn on a canvas at (x, y), with the tooltip."""
    global _CMARK_N
    _CMARK_N += 1
    tag = f"cmark_{_CMARK_N}"
    canvas.create_text(x, y, text=MARK, fill=MARK_FG, anchor=anchor,
                       font=("Segoe UI", size, "bold"), tags=tuple(tags) + (tag, "cmark"))
    keep = canvas.__dict__.setdefault("_cmark_tips", [])
    keep.append(_MarkTip(canvas, tip, tag=tag))
    return tag


# ---------------------------------------------------------------------------
# inheritance
# ---------------------------------------------------------------------------
def _gamete(geno, gam, rng, stats=None):
    """{gid: (allele, landmark allele)} for the curiosity genes of one
    gamete, given the real gamete `gam` that came out of the same meiosis.
    stats: {gid: "rec" / "par"} for the informative meioses (both genes
    heterozygous: one can tell a recombinant)."""
    c = curio(geno)
    out = {}
    if c is None:
        return out
    reg = registry()
    for gid, e in c["genes"].items():
        try:
            a0, a1 = e[0], e[1]
            L = e[2] if len(e) > 2 else None
            l0 = e[3] if len(e) > 3 else None
        except Exception:
            continue
        if a0 == a1:
            allele = a0
        else:
            h = rng.randrange(2)
            lp = _pair(geno, L) if L else None
            if L and lp is not None and lp[0] != lp[1] and L in gam and l0 is not None:
                h = 0 if str(gam[L]) == str(l0) else 1
                r = float((reg.get(gid) or {}).get("r", 0.5) or 0.5)
                recombined = rng.random() < r
                if recombined:
                    h = 1 - h
                if stats is not None and r < 0.5:
                    stats[gid] = "rec" if recombined else "par"
            allele = a0 if h == 0 else a1
        out[gid] = (allele, gam.get(L) if L else None)
    return out


def inherit(child, mother_geno, egg, father_geno, pollen, rng=random):
    """Writes the child's curiosity genes (from the egg and the pollen)."""
    if curio(mother_geno) is None and curio(father_geno) is None:
        return child
    st_e, st_p = {}, {}
    ge = _gamete(mother_geno, egg or {}, rng, st_e)
    gp = _gamete(father_geno, pollen or {}, rng, st_p)
    reg = registry()
    genes = {}
    for gid in set(ge) | set(gp):
        L = (reg.get(gid) or {}).get("landmark")
        ae, le = ge.get(gid, ("+", (egg or {}).get(L) if L else None))
        ap, lp_ = gp.get(gid, ("+", (pollen or {}).get(L) if L else None))
        if ae == "+" and ap == "+":
            continue
        genes[gid] = [ae, ap, L, le]
    # (linkage: informative gametes counted; a recombinant marked on the child)
    recomb = []
    changed = False
    for st in (st_e, st_p):
        for gid, kind in st.items():
            info = reg.get(gid)
            if info is None:
                continue
            info["inf"] = int(info.get("inf", 0) or 0) + 1
            if kind == "rec":
                info["rec"] = int(info.get("rec", 0) or 0) + 1
                recomb.append(gid)
            changed = True
    if changed:
        save_data()
    if genes or recomb:
        child["_curio"] = {"genes": genes}
        if recomb:
            child["_curio"]["recomb"] = sorted(set(recomb))
    else:
        child.pop("_curio", None)
    return child


# ---------------------------------------------------------------------------
# what a plant does (set on the plant: growth, health, pods, pollen)
# ---------------------------------------------------------------------------
def apply_plant_fx(plant):
    """Sets the plant's attributes from its curiosity genes (on sowing and
    on loading a garden)."""
    looks, fx, rows = effects(getattr(plant, "genotype", None))
    plant.curio_fx = dict(fx)
    plant.curio_cap = int(fx.get("cap", 7))
    if fx.get("lethal"):
        plant.curio_cap = 2              # (an albino seedling grows no further)
    plant.curio_late = int(fx.get("late", 0))
    if fx.get("pace"):
        try:
            plant.growth_pace = max(float(getattr(plant, "growth_pace", 1.0) or 1.0),
                                    float(fx["pace"]))
        except Exception:
            pass
    if fx.get("podless"):
        plant.fruit_fails = True
        try:
            for f in plant.ensure_flowers():
                f["no_fruit"] = True
        except Exception:
            pass
    if fx.get("weak"):
        plant.is_weak = True
    if fx.get("tender"):
        plant.hardiness = 0.55
    return fx


def fx_of(plant):
    fx = getattr(plant, "curio_fx", None)
    return fx if isinstance(fx, dict) else {}


def damage_factor(plant, cause=""):
    """How much of a weather blow this plant takes (1 = normal)."""
    fx = fx_of(plant)
    if not fx:
        return 1.0
    f = 1.0
    c = str(cause or "").lower()
    if fx.get("frost") and ("frost" in c or "freez" in c or "cold" in c):
        f *= 0.35
    if fx.get("heat") and ("heat" in c or "hot" in c):
        f *= 0.35
    if fx.get("tender"):
        f *= 2.0
    return f


def cold_bonus(plant):
    """Degrees by which a frost must be harder to kill it."""
    fx = fx_of(plant)
    return (3.0 if fx.get("frost") else 0.0) - (2.0 if fx.get("tender") else 0.0)


# ---------------------------------------------------------------------------
# the Gene Workshop: one mutated pea
# ---------------------------------------------------------------------------
def eligible_flower(app, plant):
    """(index, state) of the flower whose pea will carry the mutation: a bud
    (its egg cells not yet fertilised) first, then an open flower (an egg
    just fertilised, before it first divides) — not a pod: its peas are
    already many-celled embryos, and a mutation there would reach only part
    of the plant. None if there is none (or the plant can't nourish one)."""
    try:
        states = app._flower_states(plant)
        fl = plant.ensure_flowers()
    except Exception:
        return None
    if getattr(plant, "fruit_fails", False):
        return None
    best = None
    for want in ("bud", "open"):
        for k, st in enumerate(states):
            if st != want or k >= len(fl):
                continue
            f = fl[k]
            if f.get("curio_mut") or f.get("removed") or f.get("harvested"):
                continue
            if f.get("emasc") and not f.get("pollen") and want != "bud":
                continue
            best = (k, want)
            break
        if best:
            break
    return best


def why_not(app, plant):
    """Why this plant can't take a mutation now (text), or None."""
    if not is_on(app):
        return "The Gene Workshop works only in a Curiosity Garden."
    if plant is None or not getattr(plant, "alive", False):
        return "Select a living plant."
    if pending(plant):
        return "This plant already nourishes a mutated pea: harvest that pod first."
    st = int(getattr(plant, "stage", 0) or 0)
    if st < 4:
        return ("A mutation goes into one egg cell, so the plant needs buds or flowers: "
                "wait until it buds.")
    if eligible_flower(app, plant) is None:
        return ("This plant has no bud or open flower left (in a pod, the peas are already "
                "growing embryos: too late for the whole pea to carry a new gene).")
    return None


def pending(plant):
    try:
        for k, f in enumerate(plant.ensure_flowers()):
            if f.get("curio_mut") and not f.get("harvested") and not f.get("removed"):
                return k
    except Exception:
        pass
    return None


def _pick_mutation(rng, part, visible):
    if not visible:
        return SILENT
    harm = rng.random() < HARM_SHARE
    pool = [m for m in MUTATIONS if (not part or m["part"] == part) and m["harm"] == harm]
    if not pool:
        pool = [m for m in MUTATIONS if (not part or m["part"] == part)]
    w = [RARITY_W.get(m["rarity"], 10) for m in pool]
    return rng.choices(pool, weights=w, k=1)[0]


def _symbol(sym):
    used = {str(g.get("sym")) for g in registry().values()}
    if sym not in used:
        return sym
    n = 2
    while f"{sym}{n}" in used:
        n += 1
    return f"{sym}{n}"


def roll(app, plant, extra=0, part=None, rng=random):
    """Spends the points and makes the mutation in one pea of the plant.
    Returns a result dict (or {"error": text})."""
    why = why_not(app, plant)
    if why:
        return {"error": why}
    c = cost(extra, part)
    earned, spent, left = points(app)
    if c > left:
        return {"error": f"That costs {c} point{'s' if c != 1 else ''}; you have {left}."}
    tgt = eligible_flower(app, plant)
    if tgt is None:
        return {"error": "No bud or open flower to take the mutation."}
    k, state = tgt
    visible = rng.random() < chance(extra)
    m = _pick_mutation(rng, part, visible)
    d = load_data()
    gid = f"g{int(d.get('next', 1) or 1)}"
    d["next"] = int(d.get("next", 1) or 1) + 1
    ch, mb = place_gene(rng)
    L, lmb, r = landmark(ch, mb)
    when = ""
    try:
        when = app._sim_when()
    except Exception:
        pass
    d["genes"][gid] = {"mut": m["id"], "sym": _symbol(m["sym"]), "chrom": ch, "mb": mb,
                       "landmark": L, "landmark_mb": lmb, "r": round(r, 4),
                       "plant": str(getattr(plant, "id", "")), "when": str(when),
                       "harvested": 0, "seen": None}
    d["spent"] = int(d.get("spent", 0) or 0) + c
    save_data()
    fl = plant.ensure_flowers()
    fl[k]["curio_mut"] = {"gene": gid}
    info = d["genes"][gid]
    try:
        app._add_auto_note(str(getattr(plant, "id", "")), note_text(k, info, m))
    except Exception:
        pass
    return {"gene": gid, "info": info, "mut": m, "flower": k, "state": state, "cost": c,
            "visible": visible}


def note_text(k, info, m):
    nm = "silent" if m["id"] == "silent" else m["name"]
    return f"Mutant pea in flower {k + 1}: {nm} ({info['sym']}). Harvest when ripe."


def on_pod_harvested(app, plant, flower, seeds):
    """After a pod was harvested: its mutated pea (if any) is the first of
    its seeds. Returns the mutant seed or None (lost: no seed)."""
    mu = flower.get("curio_mut") if isinstance(flower, dict) else None
    if not mu:
        return None
    gid = mu.get("gene")
    info = registry().get(gid) or {}
    m = MUT.get(info.get("mut"), SILENT)
    k = int(flower.get("i", 1) or 1) - 1
    try:
        app._remove_auto_note(str(getattr(plant, "id", "")), note_text(k, info, m))
    except Exception:
        pass
    flower["curio_mut"] = dict(mu, done=True)
    if not seeds:
        try:
            app._toast("The mutated pea did not develop: the pod had no peas.", level="warn")
        except Exception:
            pass
        return None
    s = seeds[0]
    geno = getattr(s, "genotype", None)
    if not isinstance(geno, dict):
        geno = {}
        try:
            s.genotype = geno
        except Exception:
            pass
    c = geno.get("_curio") if isinstance(geno.get("_curio"), dict) else {"genes": {}}
    c.setdefault("genes", {})
    L = info.get("landmark")
    lp = _pair(geno, L) if L else None
    l0 = random.choice(list(lp)) if lp else None
    c["genes"][gid] = ["m", "+", L, l0]
    c["mark"] = "Mutant pea" if m["id"] == "silent" else f"Mutant pea: {m['name']}"
    c["mark_gene"] = gid
    if gid in registry():
        registry()[gid]["harvested"] = int(registry()[gid].get("harvested", 0) or 0) + 1
        save_data()
    award(app, "curio_nourished")
    geno["_curio"] = c
    try:
        s.label = f"\u2726 {c['mark']} ({info.get('sym')}) from plant {getattr(plant, 'id', '?')}"
    except Exception:
        pass
    try:
        app._toast(f"\u2726 The mutated pea is in your seed bag: "
                   f"\u00bb{c['mark']}\u00ab.", level="info")
    except Exception:
        pass
    return s


def check_lost(app, plant):
    """A plant's mutated pea is lost when the plant dies or that flower (or
    its pod) is removed before the harvest: says so once."""
    try:
        fl = plant.ensure_flowers()
    except Exception:
        return
    for k, f in enumerate(fl):
        mu = f.get("curio_mut")
        if not mu or mu.get("done") or f.get("harvested"):
            continue
        if getattr(plant, "alive", True) and not f.get("removed") and not f.get("no_fruit"):
            continue
        why = ("the plant died" if not getattr(plant, "alive", True) else
               "that flower or pod was removed" if f.get("removed") else
               "that flower set no pod")
        info = registry().get(mu.get("gene")) or {}
        m = MUT.get(info.get("mut"), SILENT)
        f["curio_mut"] = dict(mu, lost=True, done=True)
        try:
            app._remove_auto_note(str(getattr(plant, "id", "")), note_text(k, info, m))
        except Exception:
            pass
        try:
            app._toast(f"The mutated pea of plant {getattr(plant, 'id', '?')} is lost: "
                       f"{why} before the pod was ripe.", level="warn")
        except Exception:
            pass


def describe_gene(gid, info=None):
    info = info or registry().get(gid) or {}
    m = MUT.get(info.get("mut"), SILENT)
    pos = f"chromosome {info.get('chrom')}, at {info.get('mb'):g} Mb"
    if info.get("landmark"):
        lk = (f"{abs(float(info['mb']) - float(info['landmark_mb'])):.0f} Mb from "
              f"Mendel's gene {info['landmark']}: they recombine in about "
              f"{float(info.get('r', 0.5)) * 100:.0f} % of the gametes")
    else:
        lk = "no gene of Mendel's on that chromosome: inherited independently"
    return m, pos, lk


# ---------------------------------------------------------------------------
# recalling a mutation made before
# ---------------------------------------------------------------------------
def recall(app, plant, gid):
    """The same mutation (the same gene, at the same place) once more, in one
    pea of the plant: for RECALL_COST points, and it always works."""
    why = why_not(app, plant)
    if why:
        return {"error": why}
    info = registry().get(gid)
    if not info or info.get("mut") == "silent":
        return {"error": "That mutation can't be recalled."}
    earned, spent, left = points(app)
    if RECALL_COST > left:
        return {"error": f"A recall costs {RECALL_COST} points; you have {left}."}
    tgt = eligible_flower(app, plant)
    if tgt is None:
        return {"error": "No bud or open flower to take the mutation."}
    k, state = tgt
    d = load_data()
    d["spent"] = int(d.get("spent", 0) or 0) + RECALL_COST
    info["recalled"] = int(info.get("recalled", 0) or 0) + 1
    save_data()
    m = MUT.get(info.get("mut"), SILENT)
    plant.ensure_flowers()[k]["curio_mut"] = {"gene": gid}
    try:
        app._add_auto_note(str(getattr(plant, "id", "")), note_text(k, info, m))
    except Exception:
        pass
    return {"gene": gid, "info": info, "mut": m, "flower": k, "state": state,
            "cost": RECALL_COST, "visible": True, "recall": True}


# ---------------------------------------------------------------------------
# what the player has seen (for the workshop's list) and "A Fatal Quarter"
# ---------------------------------------------------------------------------
_SEEN_STAGE = {"flower": 4, "pod": 6, "leaf": 2, "stem": 2, "pea": 1}


def _seen_now(plant, m):
    """Can the player see this (shown) mutation on the plant now?"""
    st = int(getattr(plant, "stage", 0) or 0)
    fx = m.get("fx") or {}
    if fx.get("cap"):                      # flowerless: when it should have budded
        try:
            th = plant.stage_thresholds()
            return (float(getattr(plant, "days_since_planting", 0) or 0)
                    >= th[4] + 3 + float(getattr(plant, "germination_delay", 0) or 0))
        except Exception:
            return False
    if fx.get("podless"):
        return st >= 6
    if fx.get("late"):
        return st >= 4
    if fx.get("weevil_shy") or fx.get("no_pollen"):
        return st >= 5
    return st >= _SEEN_STAGE.get(m.get("part"), 3)


def daily_scan(app):
    """Once a game day or so: marks the mutations whose effect can now be
    seen, and looks for »A Fatal Quarter«."""
    try:
        day = int(getattr(app.garden, "day", 0) or 0)
    except Exception:
        day = 0
    if getattr(app, "_curio_scan_day", None) == day:
        return
    app._curio_scan_day = day
    reg = registry()
    changed = False
    try:
        tiles = app._all_plot_tiles()
    except Exception:
        tiles = list(getattr(app, "tiles", []) or [])
    for t in tiles:
        p = getattr(t, "plant", None)
        if p is None or curio(getattr(p, "genotype", None)) is None:
            continue
        for m, n, shown, gid in effects(p.genotype, reg)[2]:
            info = reg.get(gid)
            if info is None or not shown or info.get("seen"):
                continue
            if _seen_now(p, m):
                when = ""
                try:
                    when = app._sim_when()
                except Exception:
                    pass
                info["seen"] = str(when or day)
                changed = True
    if changed:
        save_data()
    try:
        check_lethal(app)
    except Exception:
        pass
    try:
        scan_achievements(app)
    except Exception:
        pass


def lethal_families(app):
    """[(gene id, parents, offspring sown, of them with two copies, still
    alive with two copies)] for every family whose two parents both carry a
    lethal gene."""
    reg = registry()
    lethal = {gid for gid, i in reg.items()
              if (MUT.get(i.get("mut")) or {}).get("fx", {}).get("lethal")}
    if not lethal:
        return []
    arch = ((getattr(app, "archive", None) or {}).get("plants") or {})

    def g(o, k):
        return o.get(k) if isinstance(o, dict) else getattr(o, k, None)
    alive = set()
    live = {}
    try:
        for t in app._all_plot_tiles():
            p = getattr(t, "plant", None)
            if p is not None:
                live[str(p.id)] = p
                if getattr(p, "alive", True):
                    alive.add(str(p.id))
    except Exception:
        pass
    plants = dict(arch)
    plants.update(live)

    def geno(pid):
        o = plants.get(str(pid))
        return g(o, "genotype") if o is not None else None
    fams = {}
    for pid, o in plants.items():
        mom = g(o, "seed_parent_id") or g(o, "mother_id")
        dad = g(o, "pollen_parent_id") or g(o, "father_id") or mom
        if mom in (None, "", -1):
            continue
        fams.setdefault((str(mom), str(dad)), []).append(str(pid))
    out = []
    for (mom, dad), kids in fams.items():
        cm, cd = curio(geno(mom)), curio(geno(dad))
        if cm is None or cd is None:
            continue
        for gid in lethal:
            if copies(cm["genes"].get(gid, ["+", "+"])) < 1 or copies(cd["genes"].get(gid, ["+", "+"])) < 1:
                continue
            two = [k for k in kids
                   if copies((curio(geno(k)) or {"genes": {}})["genes"].get(gid, ["+", "+"])) == 2]
            out.append((gid, (mom, dad), len(kids), len(two),
                        sum(1 for k in two if k in alive)))
    return out


def check_lethal(app):
    """»A Fatal Quarter«: a lethal gene carried by both parents killed its
    share of their offspring — at least LETHAL_MIN_OFFSPRING of them sown,
    and every seedling with two copies has died."""
    for gid, parents, n, dead, still in lethal_families(app):
        if n < LETHAL_MIN_OFFSPRING or dead < 1 or still:
            continue
        try:
            if "curio_lethal" in _achieved():
                return
        except Exception:
            return
        info = registry().get(gid) or {}
        if not info.get("seen"):
            info["seen"] = "albino seedlings"
            save_data()
        m = MUT.get(info.get("mut"), SILENT)
        mom, dad = parents
        par = (f"plant {mom}, pollinated by itself" if mom == dad else
               f"plants {mom} and {dad}")
        text = (f"Of {n} seedlings from {par}, both carriers of {m['name']} "
                f"({info.get('sym')}), {dead} died and {n - dead} lived: 1 in "
                f"{n / float(dead):.1f} died. "
                "Mendel's rule says one in four gets two copies, and here two copies "
                "kill. So among the plants that live, carriers outnumber the normal ones "
                "two to one, not the three to one of a harmless gene.")
        award(app, "curio_lethal", text=text)
        return


# ---------------------------------------------------------------------------
# the Curiosity Garden's achievements (earned only there; each gives a
# mutation point like any other achievement)
# ---------------------------------------------------------------------------
ACHIEVEMENTS = [
    # first steps
    ("curio_first", "A Spark of Change", "Made your first mutation in the Gene Workshop."),
    ("curio_nourished", "Nourished", "Harvested your first mutant pea."),
    ("curio_shows", "It Shows!", "Saw a mutation's effect on a plant for the first time."),
    ("curio_silent5", "Mostly Nothing",
     "Made five silent mutations: most real mutations are like that."),
    ("curio_bad_luck", "Bad Luck", "Your first harmful mutation."),
    ("curio_jackpot", "Jackpot",
     "A rare mutation from a plain one-point attempt (no extra points, no part chosen)."),
    ("curio_recall", "Second Chance", "Recalled a mutation for the first time."),
    # colour and size
    ("curio_colour", "A New Colour", "Saw a flower-colour mutation."),
    ("curio_painter", "The Painter's Bed",
     "Saw all six flower colours: Blush, Crimson, Sky, Maroon, Salmon and Primrose."),
    ("curio_petals", "Patterned Petals",
     "Saw all four flower patterns: Painted, Picotee, Flake and Veined."),
    ("curio_jewels", "Jewel Peas", "Saw three pea colours (Ruby, Coal, Blue-green, Gold)."),
    ("curio_leaves", "Leaf Collector", "Saw three leaf colours or patterns."),
    ("curio_pods", "Pod Fashion", "Saw three pod colours or patterns."),
    ("curio_giants", "Giants and Dwarfs", "Saw a Giant and a Bush."),
    ("curio_sizes", "Bigger and Smaller",
     "Saw a size change on four parts of the plant (flower, leaf, pod, pea, height)."),
    ("curio_red", "Red All Over", "Red flowers, red pods and red tendrils on one plant."),
    # genetics lessons
    ("curio_hidden_copy", "The Hidden Copy",
     "A recessive mutation came back: a plant with one copy pollinated itself, and an "
     "offspring with two copies shows it."),
    ("curio_halfway", "Halfway There",
     "Intermediate inheritance: none, half and full in one family (1 : 2 : 1, at least 12 "
     "offspring)."),
    ("curio_masked", "Masked",
     "A pigment mutation hidden on a white-flowered plant showed again in its purple offspring."),
    ("curio_covered", "Covered in Purple",
     "Primrose hidden under purple on a plant showed again in its white offspring."),
    ("curio_true", "Breeds True",
     "A mutant line: a plant with two copies pollinated itself, and all of at least 10 "
     "offspring show the mutation."),
    ("curio_linked", "Linked",
     "An invented gene inherited together with the gene of Mendel's it lies close to (at "
     "least 30 offspring, few recombinants)."),
    ("curio_crossover", "Crossing Over",
     "A recombinant: an invented gene and the gene of Mendel's it is linked to, separated "
     "in one offspring."),
    ("curio_lethal", "A Fatal Quarter",
     "A lethal mutation carried by both parents killed its share of their offspring, about "
     "one seedling in four (at least 30 of them sown)."),
    # using what you made
    ("curio_mother", "Ready-made Mother", "A plant without pollen set seed from a cross."),
    ("curio_weathered", "Weathered It",
     "A frost-hardy plant lived through a frost that killed a plant beside it."),
    ("curio_left_alone", "Left Alone",
     "Weevils came to the bed, but none went into the weevil-shy plant."),
    ("curio_three", "Three in One", "One plant showing three invented mutations at once."),
    ("curio_five", "Five in One", "One plant showing five invented mutations at once."),
    # collector
    ("curio_seen10", "Curiosity Cabinet", "Saw 10 different mutations."),
    ("curio_seen25", "Natural History", "Saw 25 different mutations."),
    ("curio_seen_all", "The Complete Catalogue", "Saw every mutation the workshop can make."),
]
ACH_KEYS = tuple(a[0] for a in ACHIEVEMENTS)
_ACH_TITLE = {a[0]: a[1] for a in ACHIEVEMENTS}
_ACH_TEXT = {a[0]: a[2] for a in ACHIEVEMENTS}

FLOWER_COLOURS = ("blush", "crimson", "sky", "maroon", "salmon", "primrose")
FLOWER_PATTERNS = ("painted", "picotee", "flake", "veined")
PEA_COLOURS = ("ruby", "coal", "bluegreen", "gold")
LEAF_LOOKS = ("goldleaf", "wine", "silver", "stripe", "margin", "spotted")
POD_LOOKS = ("purplepod", "redpod", "blackpod", "tiger", "speckpod")
SIZES = {"flower": ("giantbloom", "tinybloom"), "leaf": ("bigleaf", "smallleaf"),
         "pod": ("longpod", "stubby"), "pea": ("jumbo", "mini"),
         "height": ("giant", "bush", "stunted")}


def award(app, *keys, text=None):
    """Awards the achievements that are new, with one word from Cyril for
    them all. True if any was new."""
    new = []
    for k in keys:
        try:
            if app._award_achievement(k):
                new.append(k)
        except Exception:
            pass
    if not new:
        return False
    try:
        app._refresh_mpoints_label()
    except Exception:
        pass
    first = new[0]
    body = text or _ACH_TEXT.get(first, "")
    extra = [f"\u2605  Achievement unlocked: {_ACH_TITLE.get(k, k)}" for k in new[1:]]
    try:
        app.root.after(400, lambda: app._show_cyril_congrats(
            _ACH_TITLE.get(first, first), body, extra=extra or None))
    except Exception:
        pass
    return True


def _seen_ids():
    return {i.get("mut") for i in registry().values() if i.get("seen")}


def on_made(app, res, extra, part):
    """After a roll (or a recall): the first-steps achievements."""
    m = res.get("mut") or SILENT
    keys = ["curio_first"]
    if res.get("recall"):
        keys.append("curio_recall")
    if m["id"] == "silent":
        n = sum(1 for i in registry().values() if i.get("mut") == "silent")
        if n >= 5:
            keys.append("curio_silent5")
    if m.get("harm") and not res.get("recall"):
        keys.append("curio_bad_luck")
    if (m.get("rarity") == "R" and not res.get("recall") and not extra and not part):
        keys.append("curio_jackpot")
    award(app, *keys)


def _plants_all(app):
    """{id: plant or archive record} — the archive, and the living plants."""
    arch = ((getattr(app, "archive", None) or {}).get("plants") or {})
    out = {str(k): v for k, v in arch.items()}
    try:
        for t in app._all_plot_tiles():
            p = getattr(t, "plant", None)
            if p is not None:
                out[str(p.id)] = p
    except Exception:
        pass
    return out


def _g(o, k):
    return o.get(k) if isinstance(o, dict) else getattr(o, k, None)


def _families(plants):
    """{(seed parent, pollen parent): [child ids]}."""
    fams = {}
    for pid, o in plants.items():
        mom = _g(o, "seed_parent_id") or _g(o, "mother_id")
        dad = _g(o, "pollen_parent_id") or _g(o, "father_id") or mom
        if mom in (None, "", -1):
            continue
        fams.setdefault((str(mom), str(dad)), []).append(pid)
    return fams


def _shows(o, gid, reg):
    """(copies, shown) of gene gid in a plant or record."""
    geno = _g(o, "genotype")
    c = curio(geno)
    if c is None or gid not in c["genes"]:
        return 0, False
    for m, n, shown, g_ in effects(geno, reg)[2]:
        if g_ == gid:
            return n, shown
    return copies(c["genes"][gid]), False


def scan_achievements(app):
    """The achievements that come from what grows in the garden (part of
    the daily scan)."""
    reg = registry()
    seen = _seen_ids()
    keys = []
    if seen - {"silent"}:
        keys.append("curio_shows")
    if seen & set(FLOWER_COLOURS):
        keys.append("curio_colour")
    if set(FLOWER_COLOURS) <= seen:
        keys.append("curio_painter")
    if set(FLOWER_PATTERNS) <= seen:
        keys.append("curio_petals")
    if len(seen & set(PEA_COLOURS)) >= 3:
        keys.append("curio_jewels")
    if len(seen & set(LEAF_LOOKS)) >= 3:
        keys.append("curio_leaves")
    if len(seen & set(POD_LOOKS)) >= 3:
        keys.append("curio_pods")
    if {"giant", "bush"} <= seen:
        keys.append("curio_giants")
    if sum(1 for v in SIZES.values() if seen & set(v)) >= 4:
        keys.append("curio_sizes")
    n_seen = len(seen - {"silent"})
    if n_seen >= 10:
        keys.append("curio_seen10")
    if n_seen >= 25:
        keys.append("curio_seen25")
    if {m["id"] for m in MUTATIONS} <= seen:
        keys.append("curio_seen_all")
    plants = _plants_all(app)
    live = [o for o in plants.values() if not isinstance(o, dict)
            and getattr(o, "alive", True)]
    # one plant, many mutations
    for p in live:
        rows = [r for r in effects(getattr(p, "genotype", None), reg)[2]
                if r[2] and r[0]["id"] != "silent" and _seen_now(p, r[0])]
        if len({r[0]["id"] for r in rows}) >= 3:
            keys.append("curio_three")
        if len({r[0]["id"] for r in rows}) >= 5:
            keys.append("curio_five")
        ids = {r[0]["id"] for r in rows}
        if {"crimson", "redpod", "redtendril"} <= ids:
            keys.append("curio_red")
    # the genetics lessons, family by family
    fams = _families(plants)
    for (mom, dad), kids in fams.items():
        mo, da = plants.get(mom), plants.get(dad)
        if mo is None:
            continue
        cm = curio(_g(mo, "genotype"))
        if cm is None:
            continue
        selfed = mom == dad
        kid_objs = [plants[k] for k in kids if k in plants]
        live_kids = [k for k in kid_objs if not isinstance(k, dict) and getattr(k, "alive", True)]
        for gid in cm["genes"]:
            info = reg.get(gid) or {}
            m = MUT.get(info.get("mut"))
            if m is None or m["id"] == "silent":
                continue
            n_m, sh_m = _shows(mo, gid, reg)
            if selfed and m["inh"] == "R" and n_m == 1:
                if any(_shows(k, gid, reg) == (2, True) and _seen_now(k, m) for k in live_kids):
                    keys.append("curio_hidden_copy")
            if m["inh"] == "I" and len(kid_objs) >= 12:
                cls = {_shows(k, gid, reg)[0] for k in kid_objs}
                if {0, 1, 2} <= cls and any(_shows(k, gid, reg)[0] in (1, 2) and _seen_now(k, m)
                                             for k in live_kids):
                    keys.append("curio_halfway")
            if selfed and n_m == 2 and m["inh"] != "L" and m["looks"]:
                seen_kids = [k for k in live_kids if _seen_now(k, m)]
                if len(seen_kids) >= 10 and all(_shows(k, gid, reg)[1] for k in seen_kids):
                    keys.append("curio_true")
            if m.get("rule") in ("A", "a") and n_m == 2 and not sh_m:
                if any(_shows(k, gid, reg)[1] and _seen_now(k, m) for k in live_kids):
                    keys.append("curio_masked" if m["rule"] == "A" else "curio_covered")
    # linkage: informative gametes counted as the seeds were made
    for gid, info in reg.items():
        inf = int(info.get("inf", 0) or 0)
        rec = int(info.get("rec", 0) or 0)
        if info.get("landmark") and inf >= 30 and rec <= 0.25 * inf:
            keys.append("curio_linked")
    for p in live:
        c = curio(getattr(p, "genotype", None))
        if c and c.get("recomb") and int(getattr(p, "stage", 0) or 0) >= 2:
            keys.append("curio_crossover")
    if keys:
        award(app, *dict.fromkeys(keys))


def on_weevil_in(app):
    """A weevil went into a flower: weevil-shy plants in flower around?"""
    try:
        for t in app._all_plot_tiles():
            p = getattr(t, "plant", None)
            if (p is not None and getattr(p, "alive", True) and fx_of(p).get("weevil_shy")
                    and "open" in (app._flower_states(p) or [])):
                award(app, "curio_left_alone")
                return
    except Exception:
        pass


def on_frost_death(app, dead):
    """A plant was killed by frost: a frost-hardy plant lived through it?"""
    try:
        for t in app._all_plot_tiles():
            p = getattr(t, "plant", None)
            if (p is not None and p is not dead and getattr(p, "alive", True)
                    and fx_of(p).get("frost")):
                award(app, "curio_weathered")
                return
    except Exception:
        pass


def revealed(app):
    """Alleles shown (the genotype revealed and »Show alleles« on): the
    plants that only carry an invented gene get the mark too."""
    return bool(getattr(app, "_genotype_revealed", False)
                and getattr(app, "_show_alleles", False))


def backfill_mutants(app):
    """Older Curiosity saves: the plant grown from a mutant pea is found
    again (it carries a gene neither of its parents had) and marked."""
    try:
        arch = ((getattr(app, "archive", {}) or {}).get("plants", {})) or {}
    except Exception:
        arch = {}

    def _g(pid):
        sn = arch.get(str(pid)) if pid not in (None, "", "?") else None
        return geno_of(sn) if sn else None

    items = []
    try:
        for t in app._all_plot_tiles():
            pl = getattr(t, "plant", None)
            if pl is not None:
                items.append((getattr(pl, "id", None), geno_of(pl),
                              getattr(pl, "mother_id", None), getattr(pl, "father_id", None)))
    except Exception:
        pass
    for pid, sn in list(arch.items()):
        if isinstance(sn, dict):
            items.append((pid, geno_of(sn), sn.get("mother_id"), sn.get("father_id")))
    for pid, g, mid, fid in items:
        c = curio(g)
        if c is None or c.get("mutant") or c.get("mark"):
            continue
        pg = [x for x in (_g(mid), _g(fid)) if x is not None]
        for gid, e in c["genes"].items():
            if copies(e) == 0:
                continue
            if all(copies(((curio(x) or {}).get("genes") or {}).get(gid) or []) == 0
                   for x in pg):
                c["mutant"] = gid
                break
