"""
Trait Inheritance Explorer Module

Provides the Trait Inheritance Explorer interface for browsing plant breeding
history, visualizing family trees, and detecting Mendelian laws.

Features:
- Plant archive browsing and visualization
- Family tree rendering with trait inheritance  
- Mendelian law detection (Dominance, Segregation, Independent Assortment)
- Pedigree analysis and sibling comparison
- CSV export of breeding experiments
- Genotype-phenotype relationship exploration

The module contains:
1. Standalone law-testing functions for integration with main app
2. TraitInheritanceExplorer class for the visual interface
"""

# ============================================================================
# Imports
# ============================================================================

# Standard library
import functools
import math
import os
import platform
import re
import time
import traceback
from collections import Counter
from itertools import combinations

# Third-party
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter import font as tkfont
try:
    from PIL import Image, ImageOps, ImageTk as _PILImageTk
    _PIL_AVAILABLE = True
except ImportError:
    _PIL_AVAILABLE = False

# Local
from icon_loader import *


# ============================================================================
# Configuration
# ============================================================================

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORT_DIR = os.path.join(ROOT_DIR, "export")

# Create export directory
try:
    os.makedirs(EXPORT_DIR, exist_ok=True)
except Exception:
    pass


# ============================================================================
# Standalone Mendelian Law Testing Functions
# ============================================================================


import functools
import math
import os
import re
import traceback
from collections import Counter
from itertools import combinations
import platform

import tkinter as tk
from tkinter import messagebox, ttk

from icon_loader import *

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORT_DIR = os.path.join(ROOT_DIR, "export")

# The game's screen fit (Garden-of-Inheritance.py, _fit_ui_to_screen): on
# small screens the TIE's pictures, tree and pods shrink with the text.
_UI_SCALE = 1.0


def set_ui_scale(u):
    global _UI_SCALE
    try:
        _UI_SCALE = max(0.5, min(1.0, float(u)))
    except Exception:
        _UI_SCALE = 1.0


def _tsc(px):
    """A size in the TIE (pixels), scaled for the screen."""
    return max(1, int(round(px * _UI_SCALE)))
try:
    os.makedirs(EXPORT_DIR, exist_ok=True)
except Exception:
    pass
    
def _test_mendelian_laws_now(self):
    try:
        # keep archive in sync (same prep as TIE)
        if hasattr(self, "_seed_archive_safe"):
            self._seed_archive_safe()
        # backfill helper exists on TraitInheritanceExplorer, not on the dict archive
        try:
            if hasattr(self, "_archive_backfill_cross_parents"):
                self._archive_backfill_cross_parents()
        except Exception:
            pass

        # call the shared law-testing function
        from traitinheritanceexplorer import test_mendelian_laws
        test_mendelian_laws(self, archive=getattr(self, "archive", None), pid=getattr(self, "law_context_pid", None), allow_credit=True, toast=True)

    except Exception as e:
        try:
            self._toast(f"Law test failed: {e}", level="warn")
        except Exception:
            print("Law test failed:", e)

def test_mendelian_laws(app, archive=None, pid=None, allow_credit=True, toast=True, target_law=None):
    """Run Mendelian-law detection using the *exact same rules* as the Trait Inheritance Explorer.

    This is the single shared entry point used by:
      - the main UI "Unlock" button (GardenApp)
      - the Trait Inheritance Explorer export/test button

    Returns: {"law1": bool, "law2": bool, "law3": bool, "new": ["law1","law2","law3"]}
    Also updates app.law*_ever_discovered and app.law2_ratio_ui / app.law3_ratio_ui, and refreshes
    app._update_law_status_label() when present.
    """

    # Use existing archive unless provided
    archive = archive if archive is not None else getattr(app, "archive", None)
    if not isinstance(archive, dict):
        return {"law1": False, "law2": False, "law3": False, "new": []}
    plants = archive.get("plants", {})
    if not isinstance(plants, dict) or not plants:
        return {"law1": False, "law2": False, "law3": False, "new": []}
    # imported plants and their offspring (plant_export.py) prove no law
    try:
        import plant_export as _pe
        _imp = _pe.app_imported_ids(app)
        if _imp:
            plants = _pe.without_imported(plants, _imp)
            archive = dict(archive, plants=plants)
    except Exception:
        pass

    # Respect genotype reveal session rule (no credit once alleles were revealed)
    revealed = bool(getattr(app, "_genotype_revealed", False))
    if revealed and allow_credit:
        # Genotype was peeked — can still detect for display but don't credit
        allow_credit = False

    # If pid wasn't provided, try to infer it like the main UI would.
    if pid in (None, "", -1):
        pid = getattr(app, "law_context_pid", None)

    # Robust snapshot fetch (string/int keys)
    def _get_snap_local(pid_):
        if pid_ in (None, "", -1):
            return None
        # try exact
        if pid_ in plants:
            return plants.get(pid_)
        # try str/int forms
        try:
            si = str(pid_)
            if si in plants:
                return plants.get(si)
        except Exception:
            pass
        try:
            ii = int(pid_)
            if ii in plants:
                return plants.get(ii)
        except Exception:
            pass
        return None

    snap = _get_snap_local(pid)
    if not snap:
        return {"law1": False, "law2": False, "law3": False, "new": []}

    # ---- helper: parent extraction (same as TraitInheritanceExplorer._parents_from_snapshot) ----
    def _parents_from_snapshot(snap_obj):
        if not isinstance(snap_obj, dict):
            return (getattr(snap_obj, "mother_id", None), getattr(snap_obj, "father_id", None))

        MOTHER_KEYS = [
            "mother_id","mother","maternal_id","mom_id",
            "female_parent","female_id","dam_id",
            "seed_parent_id","seed_parent","maternal_pid","female",
        ]
        FATHER_KEYS = [
            "father_id","father","paternal_id","dad_id",
            "male_parent","male_id","sire_id",
            "pollen_donor_id","pollen_source_id","pollen_parent_id","pollinator_id",
            "pollen_donor","pollen_source","pollen",
        ]
        NESTED = ["pollination","cross","cross_info","seed_source","source_pod","source_cross","repro","reproduction"]

        def pick(dct, keys):
            for k in keys:
                if isinstance(dct, dict) and k in dct and dct[k] not in (None, "", -1):
                    return dct[k]
            return None

        mid_ = pick(snap_obj, MOTHER_KEYS)
        fid_ = pick(snap_obj, FATHER_KEYS)
        if mid_ is None or fid_ is None:
            for nk in NESTED:
                nd = snap_obj.get(nk)
                if isinstance(nd, dict):
                    if mid_ is None:
                        mid_ = pick(nd, MOTHER_KEYS)
                    if fid_ is None:
                        fid_ = pick(nd, FATHER_KEYS)
        return (mid_, fid_)

    # ---- helpers used by the TIE law logic ----
    def _g(s, key, default=None):
        if isinstance(s, dict):
            return s.get(key, default)
        try:
            return getattr(s, key, default)
        except Exception:
            return default

    try:
        mid, fid = _parents_from_snapshot(snap)
    except Exception:
        mid, fid = (_g(snap, "mother_id", None), _g(snap, "father_id", None))

    try:
        traits = dict(snap.get("traits", {}) or {}) if isinstance(snap, dict) else dict(getattr(snap, "traits", {}) or {})
    except Exception:
        traits = {}

    # Snapshot lookup helper for IDs
    def _get_arch_snap(pid_):
        return _get_snap_local(pid_)

    # ---------------------- BEGIN: copied TIE law-test logic ----------------------
    # (This block is intentionally mirrored from TraitInheritanceExplorer._export_selected_traits)

    def _geno_from_snap_law2(s):
        try:
            if isinstance(s, dict):
                g = s.get("genotype") or {}
            else:
                g = getattr(s, "genotype", None) or {}
        except Exception:
            g = {}
        return dict(g) if isinstance(g, dict) else {}

    def _law1_cross_signature_for_trait(m_snap, f_snap, locus):
        """Canonical cross signature (order-independent) for Law 1 tests."""
        m_geno = _geno_from_snap_law2(m_snap)
        f_geno = _geno_from_snap_law2(f_snap)
        if not isinstance(m_geno, dict) or not isinstance(f_geno, dict):
            return None

        m_pair = m_geno.get(locus)
        f_pair = f_geno.get(locus)
        if not (isinstance(m_pair, (list, tuple)) and len(m_pair) >= 2):
            return None
        if not (isinstance(f_pair, (list, tuple)) and len(f_pair) >= 2):
            return None

        m_a1, m_a2 = m_pair[0], m_pair[1]
        f_a1, f_a2 = f_pair[0], f_pair[1]

        if not (m_a1 == m_a2 and f_a1 == f_a2):
            return None
        if m_a1 == f_a1:
            return None

        def _canon(pair):
            a1, a2 = pair[0], pair[1]
            return "".join(sorted([str(a1), str(a2)]))

        return tuple(sorted([_canon(m_pair), _canon(f_pair)]))

    # ---- Pod Shape special case: two-gene (P, V) duplicate-recessive epistasis ----
    # Pod shape isn't governed by a single gene like the other traits: a plant
    # shows 'inflated' only with a dominant allele at BOTH P and V, and shows
    # 'constricted' if it's homozygous recessive at EITHER one (see
    # phenotype_from_genotype in Garden-of-Inheritance.py). True dihybrid
    # segregation of both genes gives ~9:7 in F2, not the classic 3:1 — so it
    # can only be tested as an ordinary single-locus trait for Law 1/2/3 when
    # one of the two genes happens to be fixed homozygous-dominant across the
    # relevant cross (leaving only the other gene actually varying).
    def _pod_shape_effective_locus(m_snap, f_snap):
        """Return 'P' or 'V' if pod shape behaves as a single-locus trait for
        this specific cross (one gene fixed homozygous-dominant in both
        parents), or None if both genes are still segregating (true
        epistasis — not a valid single-locus test)."""
        m_geno = _geno_from_snap_law2(m_snap)
        f_geno = _geno_from_snap_law2(f_snap)
        if not isinstance(m_geno, dict) or not isinstance(f_geno, dict):
            return None

        def _fixed_dominant(locus):
            mp, fp = m_geno.get(locus), f_geno.get(locus)
            if not (isinstance(mp, (list, tuple)) and len(mp) >= 2):
                return False
            if not (isinstance(fp, (list, tuple)) and len(fp) >= 2):
                return False
            return mp[0] == mp[1] == locus and fp[0] == fp[1] == locus

        p_fixed = _fixed_dominant('P')
        v_fixed = _fixed_dominant('V')
        if p_fixed and not v_fixed:
            return 'V'
        if v_fixed and not p_fixed:
            return 'P'
        return None   # both segregating (true epistasis), or neither varying

    def _pod_shape_epistasis_note(m_snap, f_snap):
        """Short explanation for the wizard when Pod Shape can't be credited.

        Two distinct cases, told apart explicitly rather than collapsed into
        one message:
          - genotype data IS available and shows both genes (P, V) still
            segregating → explain the true 9:7 epistasis.
          - genotype data is missing entirely (common for ancestors from
            older saves, or plants archived before genotype was captured)
            → say so plainly instead of silently falling back to the
            generic "not enough evidence" message, which looked identical
            to this feature simply not existing. We deliberately do NOT
            guess a genotype from phenotype here: a 'constricted' plant
            could be pp__, __vv, or ppvv, and there's no way to tell which
            from phenotype alone — inventing one would just be a coin flip
            dressed up as an explanation.
        """
        m_geno = _geno_from_snap_law2(m_snap)
        f_geno = _geno_from_snap_law2(f_snap)
        have_full_geno = bool(m_geno.get('P') and m_geno.get('V') and f_geno.get('P') and f_geno.get('V'))

        if not have_full_geno:
            return (
                "Pod Shape can't be tested here because this cross doesn't have "
                "recorded genotype data for both underlying genes (P and V) — "
                "likely because these plants are from before genotype tracking, "
                "or an older saved garden. Try again with a more recent cross; "
                "plants bred from now on will have this recorded."
            )

        if _pod_shape_effective_locus(m_snap, f_snap) is not None:
            return None

        return (
            "Pod Shape is controlled by two separate genes here, not one — a pod "
            "is only 'inflated' if it carries a dominant copy of BOTH genes, and "
            "'constricted' if it's fully recessive at EITHER one. In this cross "
            "both genes are still varying, so the expected ratio is closer to "
            "9:7, not 3:1 — that's why it won't demonstrate simple single-gene "
            "segregation even if the numbers look close to 3:1.\n\n"
            "Source: Feng et al., \"Genomic and genetic insights into Mendel's "
            "pea genes,\" Nature (2025)."
        )

    revealed = bool(getattr(app, "_genotype_revealed", False))

    # ---- Recognizing the TRUE two-gene epistasis ratio itself ----
    # _pod_shape_epistasis_note above only ever explains why pod shape
    # (or flower position, the other two-gene trait — see
    # phenotype_from_genotype in Garden-of-Inheritance.py) can't
    # demonstrate Law 1/2/3 when both underlying genes are segregating.
    # It never actually recognizes or credits the real phenomenon that
    # IS happening in that case. Historically that's backwards: Mendel's
    # three laws don't cover epistasis at all — the 9:7 (pod shape,
    # duplicate recessive epistasis) and 13:3 (flower position, dominant
    # epistasis) ratios were described later, by Bateson and Punnett —
    # so this is deliberately its own separate discovery, not folded
    # into "Law 2", even though the underlying detection mechanics
    # (family signature from grandparents, counting F2 phenotypes) are
    # the same shape.
    #
    # flower_position's dominance structure is NOT symmetric the way
    # pod_shape's is (a dominant Fa allele alone always gives axial
    # regardless of Mfa; but when Fa is recessive, Mfa's own state
    # decides the outcome) — so unlike pod_shape, this deliberately does
    # NOT attempt an "effective single locus" reduction for flower
    # position (getting that asymmetric case right would need separate,
    # carefully-verified logic of its own). What IS implemented here is
    # the core, most valuable piece: recognizing the true dihybrid ratio
    # itself when both genes are genuinely segregating.
    EPISTASIS_TRAIT_INFO = {
        "pod_shape": {
            "loci": ("P", "V"), "dominant_value": "inflated",
            "expected_frac": 9.0 / 16.0, "ratio_label": "9:7",
            "law_name": "Complementary Gene Interaction",
        },
        "flower_position": {
            "loci": ("Fa", "Mfa"), "dominant_value": "axial",
            "expected_frac": 13.0 / 16.0, "ratio_label": "13:3",
            "law_name": "Dominant Epistasis",
        },
    }
    EPISTASIS_FRAC_TOLERANCE = 0.08   # same-shape tolerance band as LAW2_DOM_FRAC_MIN/MAX's ~±0.07-0.08 around 3:1
    EPISTASIS_MIN_N = 65              # same as LAW2_MIN_N (defined later in this file, but as a plain int here too)

    def _epistasis_family_signature(parent_snap_, gp_m_, gp_f_, loci):
        """Like _law2_family_signature, but requires BOTH loci to
        independently show a heterozygous parent bred from homozygous-
        opposite grandparents — a genuine double-heterozygous (AaBb)
        parent at both genes simultaneously, not just one."""
        sigs = []
        for locus in loci:
            sig = _law2_family_signature(parent_snap_, gp_m_, gp_f_, locus)
            if sig is None:
                return None
            sigs.append(sig)
        return tuple(sigs)

    def _test_epistasis_ratio(trait_key, parent_snap_, gp_m_, gp_f_):
        """
        Checks whether this plant's family shows the TRUE two-gene
        epistasis ratio (9:7 for pod_shape, 13:3 for flower_position) —
        both underlying genes actually segregating in a genuine double-
        heterozygous family, with the observed F2 fraction genuinely
        fitting the trait's own expected ratio (not 3:1).

        Returns (discovered: bool, reason: str, ratio_str: str,
        law_name: str) — discovered is False (with a plain-language
        reason) when the family or sample size doesn't qualify yet,
        never when it's simply the wrong trait for this test.
        """
        info = EPISTASIS_TRAIT_INFO.get(trait_key)
        if info is None or revealed or not (parent_snap_ and gp_m_ and gp_f_):
            return (False, "", "", "")

        loci = info["loci"]
        fam_sig = _epistasis_family_signature(parent_snap_, gp_m_, gp_f_, loci)
        if fam_sig is None:
            return (False, "Both underlying genes aren't in a clean double-heterozygous family here.", "", "")

        dom_pheno = info["dominant_value"]
        counts = {"dom": 0, "rec": 0}
        total = 0

        for _cid2, csnap2 in arch_plants.items():
            if isinstance(csnap2, dict) and not csnap2.get("alive", True):
                continue
            smid2, sfid2 = _parents_from_snapshot(csnap2 if isinstance(csnap2, dict) else {})
            if smid2 in (None, "", -1) or sfid2 in (None, "", -1):
                continue
            pm = _get_arch_snap(smid2)
            pf = _get_arch_snap(sfid2)
            if not pm or not pf:
                continue

            # Both parents must be heterozygous at BOTH loci
            pgm = _geno_from_snap_law2(pm)
            pgf = _geno_from_snap_law2(pf)
            ok = True
            for locus in loci:
                pair_m = pgm.get(locus)
                pair_f = pgf.get(locus)
                if not (isinstance(pair_m, (list, tuple)) and len(pair_m) >= 2
                        and isinstance(pair_f, (list, tuple)) and len(pair_f) >= 2):
                    ok = False
                    break
                if len(set(pair_m[:2])) != 2 or len(set(pair_f[:2])) != 2:
                    ok = False
                    break
            if not ok:
                continue

            gp_m2, gp_f2 = _get_grandparents_for_parent(pm)
            gp_m3, gp_f3 = _get_grandparents_for_parent(pf)
            sig_m = _epistasis_family_signature(pm, gp_m2, gp_f2, loci) if (gp_m2 and gp_f2) else None
            sig_f = _epistasis_family_signature(pf, gp_m3, gp_f3, loci) if (gp_m3 and gp_f3) else None
            if sig_m != fam_sig or sig_f != fam_sig:
                continue

            try:
                ctraits2 = csnap2.get("traits", {}) if isinstance(csnap2, dict) else getattr(csnap2, "traits", {}) or {}
            except Exception:
                ctraits2 = {}
            ph = str(ctraits2.get(trait_key, "")).strip().lower()
            if not ph:
                continue

            total += 1
            if ph == dom_pheno:
                counts["dom"] += 1
            else:
                counts["rec"] += 1

        if total < EPISTASIS_MIN_N:
            return (False, f"Not enough F2 offspring yet for a reliable test (need {EPISTASIS_MIN_N}+, have {total}).", "", "")

        dom_frac = counts["dom"] / float(total)
        expected = info["expected_frac"]
        if abs(dom_frac - expected) <= EPISTASIS_FRAC_TOLERANCE:
            ratio_str = f"{counts['dom']}:{counts['rec']} (~{info['ratio_label']})"
            return (True, "", ratio_str, info["law_name"])

        return (False, f"Observed ratio ({counts['dom']}:{counts['rec']}) doesn't fit the expected {info['ratio_label']}.", "", "")


    law1_discovered = False
    law1_reason = ""
    law1_trait_name = ""
    law1_dominant_value = ""  # the phenotype value that is dominant
    law1_all_valid = []       # all (trait_key, dominant_value) pairs that qualify
    # trait_key -> the pool of hybrids (F1) this plant's cross belongs to,
    # whether or not it unlocks yet: {"form", "parents", "n", "families",
    # "impure"} — shown in the TIE's Pooled Ratio tab
    law1_pool = {}

    law2_discovered = False
    law2_reason = ""
    law2_ratio_str = ""
    law2_trait_name = ""
    law2_dominant_value = ""  # the phenotype value that appears ~75% of the time
    law2_all_valid = []       # all (trait_key, dominant_value) pairs that qualify
    # trait_key -> the counts of the right kind of F2 family that did NOT
    # (yet) unlock: {"dom_value", "rec_value", "dom", "rec", "total"} — the
    # law wizard explains with them what is still missing
    law2_near = {}
    # trait_key -> the pooled F2 of this plant's kind of cross, whether or
    # not it unlocks yet: {"dom_value", "rec_value", "dom", "rec", "total",
    # "fams": {(mother, father): {"dom", "rec", "unknown"}}} (TIE's tab)
    law2_pool = {}
    law2_all_valid_ratios = {}  # trait_key -> ratio_str for the qualifying traits

    law3_discovered = False
    law3_reason = ""
    law3_ratio_str = ""
    law3_trait_pair = ()
    law3_all_valid_pairs = []   # all (tk1, tk2) pairs that pass the chi-square test
    law3_all_valid_pairs_ratios = {}  # frozenset({tk1,tk2}) -> ratio string
    # frozenset({tk1, tk2}) -> the pooled dihybrid F2 of this plant's family,
    # whether or not it unlocks yet: {"traits", "dom", "counts" (DD, Dr, rD,
    # rr), "total", "chi2" (None while a combination is missing)}
    law3_pool = {}

    trait_to_locus = {
        "flower_color":  "A",
        "pod_color":     "Gp",
        "seed_color":    "I",
        "seed_shape":    "R",
        "plant_height":  "Le",
    }
    law_trait_keys = ["flower_color", "pod_color", "seed_color", "seed_shape", "plant_height", "pod_shape"]

    arch_plants = plants

    # Hoisted so they're safely available later (note computation) even when
    # the Law 1 block below is skipped (revealed=True or parents missing).
    mother_snap = father_snap = None

    # ---------------- Law 1 (Dominance) ----------------
    # Only a clean experiment counts, as Mendel did it: both parents must
    # first have PROVEN that they breed true — they pollinated themselves
    # and at least LAW1_PROOF_MIN offspring all showed the parent's form
    # (seed shape / colour: its own harvested peas). Hybrids of all such
    # crosses are pooled; a family whose hybrids show both forms is set
    # aside. Only forms the player has seen count (revealed traits).
    law1_unproven = {}      # trait -> [(parent id, its form, offspring seen, mixed?)]
    law1_impure = {}        # trait -> [(mother id, father id)] families with both forms
    _SEED_TK = ("seed_shape", "seed_color")
    try:
        _pod_store = (archive or {}).get("pod_seeds") or {}
    except Exception:
        _pod_store = {}

    def _l1_shown(snap, tk):
        """The form of tk the player has seen on this plant ('' if not)."""
        try:
            tr = (snap.get("traits") if isinstance(snap, dict) else getattr(snap, "traits", None)) or {}
            if tk not in _SEED_TK:
                rt = (snap.get("revealed_traits") if isinstance(snap, dict)
                      else getattr(snap, "revealed_traits", None))
                if isinstance(rt, dict) and tk not in rt:
                    return ""
            return str(tr.get(tk, "") or "").strip().lower()
        except Exception:
            return ""

    _l1_const_cache = {}

    def _l1_constancy(pid_, tk):
        """(forms seen among the plant's own offspring: Counter) — selfed
        plants raised, or for seed traits its own harvested peas."""
        from collections import Counter
        key_ = (str(pid_), tk)
        if key_ in _l1_const_cache:
            return _l1_const_cache[key_]
        c = Counter()
        if tk in _SEED_TK:
            recs = _pod_store.get(str(pid_)) or _pod_store.get(pid_) or []
            for r in recs:
                d = r.get("donor") if isinstance(r, dict) else None
                if d not in (None, "") and str(d) != str(pid_):
                    continue                    # a crossed pea: not its own
                v = str((r or {}).get(tk, "") or "").strip().lower()
                if v:
                    c[v] += 1
        else:
            for _cid, cs in arch_plants.items():
                cm, cf = _parents_from_snapshot(cs if isinstance(cs, dict) else {})
                if cm in (None, "", -1) or str(cm) != str(pid_):
                    continue
                if cf not in (None, "", -1) and str(cf) != str(pid_):
                    continue                    # crossed: not its own
                v = _l1_shown(cs, tk)
                if v:
                    c[v] += 1
        _l1_const_cache[key_] = c
        return c

    def _l1_proven(pid_, tk, form, _depth=0):
        """Proven true-breeding for tk: its own offspring (LAW1_PROOF_MIN,
        all of its form) — or it comes, by selfing, from a proven plant of
        the same form: a proven LINE stays proven (a selfed AA gives only
        AA), as Mendel's varieties did. Nothing in the line may ever have
        shown the other form."""
        form = str(form or "").strip().lower()
        if not form or _depth > 40:
            return False
        c = _l1_constancy(pid_, tk)
        if c and set(c) != {form}:
            return False                        # the other form showed: not pure
        if sum(c.values()) >= LAW1_PROOF_MIN:
            return True
        s_ = _get_arch_snap(pid_)
        if not s_:
            return False
        am, af = _parents_from_snapshot(s_ if isinstance(s_, dict) else {})
        if am in (None, "", -1):
            return False
        if af not in (None, "", -1) and str(af) != str(am):
            return False                        # from a cross: no line to inherit
        anc = _get_arch_snap(am)
        return bool(anc) and _l1_shown(anc, tk) == form and _l1_proven(am, tk, form, _depth + 1)

    if not revealed:
        mother_snap = _get_arch_snap(mid)
        father_snap = _get_arch_snap(fid)

        if mother_snap and father_snap and mid not in (None, "", -1) and fid not in (None, "", -1) and str(mid) != str(fid):
            m_geno = _geno_from_snap_law2(mother_snap)
            f_geno = _geno_from_snap_law2(father_snap)

            dominant_candidates = []

            for tk in law_trait_keys:
                # (forms the player has seen: this plant and its parents)
                cv = _l1_shown(snap, tk) if snap is not None else ""
                mv = _l1_shown(mother_snap, tk)
                fv = _l1_shown(father_snap, tk)

                if not (cv and mv and fv and mv != fv and (cv == mv or cv == fv)):
                    continue

                # both parents must have proven that they breed true
                _unp = [(pp, ff, sum(_l1_constancy(pp, tk).values()),
                         len(_l1_constancy(pp, tk)) > 1)
                        for pp, ff in ((mid, mv), (fid, fv)) if not _l1_proven(pp, tk, ff)]
                if _unp:
                    law1_unproven[tk] = _unp
                    continue

                loc = trait_to_locus.get(tk)
                if not loc and tk == "pod_shape":
                    loc = _pod_shape_effective_locus(mother_snap, father_snap)
                if not loc:
                    continue

                cross_sig = _law1_cross_signature_for_trait(mother_snap, father_snap, loc)
                if cross_sig is None:
                    continue

                m_pair = m_geno.get(loc)
                f_pair = f_geno.get(loc)
                if not (isinstance(m_pair, (list, tuple)) and len(m_pair) >= 2 and isinstance(f_pair, (list, tuple)) and len(f_pair) >= 2):
                    continue

                m_a1, m_a2 = m_pair[0], m_pair[1]
                f_a1, f_a2 = f_pair[0], f_pair[1]
                if not (m_a1 == m_a2 and f_a1 == f_a2):
                    continue
                if m_a1 == f_a1:
                    continue

                # Pool: the hybrids of every cross of two PROVEN true
                # breeders of contrasting forms; a family showing both
                # forms is set aside whole (its parents weren't pure)
                from collections import Counter as _Ctr
                fams = {}
                _fam_dir = {}           # family -> (mother, father) as first seen
                for _cid, csnap in arch_plants.items():
                    if isinstance(csnap, dict) and not csnap.get("alive", True):
                        continue

                    smid, sfid = _parents_from_snapshot(csnap if isinstance(csnap, dict) else {})
                    if smid in (None, "", -1) or sfid in (None, "", -1) or str(smid) == str(sfid):
                        continue

                    m_snap2 = _get_arch_snap(smid)
                    f_snap2 = _get_arch_snap(sfid)
                    if not m_snap2 or not f_snap2:
                        continue

                    sig2 = _law1_cross_signature_for_trait(m_snap2, f_snap2, loc)
                    if sig2 is None or sig2 != cross_sig:
                        continue
                    mv2, fv2 = _l1_shown(m_snap2, tk), _l1_shown(f_snap2, tk)
                    if not (mv2 and fv2 and mv2 != fv2):
                        continue
                    if not (_l1_proven(smid, tk, mv2) and _l1_proven(sfid, tk, fv2)):
                        continue
                    sv = _l1_shown(csnap, tk)
                    if sv:
                        _fk = tuple(sorted((str(smid), str(sfid))))
                        fams.setdefault(_fk, _Ctr())[sv] += 1
                        _fam_dir.setdefault(_fk, (str(smid), str(sfid)))
                same_pheno_total = 0
                _clean_fams = 0
                for fam, cnt in fams.items():
                    if len(cnt) > 1:
                        law1_impure.setdefault(tk, []).append(fam)
                        continue
                    same_pheno_total += cnt.get(cv, 0)
                    if cnt.get(cv, 0):
                        _clean_fams += 1
                law1_pool[tk] = {"form": cv, "parents": (mv, fv), "n": same_pheno_total,
                                 "families": _clean_fams,
                                 "impure": list(law1_impure.get(tk, [])),
                                 # one row per family: (mother, father, {form: n})
                                 "fams": [(_fam_dir.get(f_, f_)[0], _fam_dir.get(f_, f_)[1],
                                           dict(c_)) for f_, c_ in fams.items()]}

                if same_pheno_total < LAW1_MIN_F1:
                    continue

                dominant_candidates.append((tk, cv, mv, fv, same_pheno_total))

            if dominant_candidates:
                law1_discovered = True
                tk, cv, mv, fv, sib_count = dominant_candidates[0]
                law1_trait_name = tk
                law1_dominant_value = cv  # cv is the child's phenotype = the dominant value
                # store ALL valid (trait_key, dominant_value) pairs for wizard validation
                law1_all_valid = [(t, c) for t, c, *_ in dominant_candidates]
                trait_label = tk.replace("_", " ")
                law1_reason = (
                    f"Observed in cross {mid} × {fid} for trait '{trait_label}': "
                    f"parents {mv} × {fv} → offspring {cv} "
                    f"in {sib_count} hybrids (F1) of clean crosses, pooled — every parent "
                    f"proved first that it breeds true."
                )

    # ---------------- Law 2 (Segregation) ----------------
    try:
        has_parents = (mid not in (None, "", -1) and fid not in (None, "", -1))
    except Exception:
        has_parents = False

    parent_snap_m = _get_arch_snap(mid) if has_parents else None
    parent_snap_f = _get_arch_snap(fid) if has_parents else None

    def _law2_family_signature(parent_snap, gp_m, gp_f, locus):
        parent_geno = _geno_from_snap_law2(parent_snap)
        if not isinstance(parent_geno, dict):
            return None
        p_pair = parent_geno.get(locus)
        if not (isinstance(p_pair, (list, tuple)) and len(p_pair) >= 2):
            return None
        pa1, pa2 = p_pair[0], p_pair[1]
        if pa1 == pa2:
            return None

        gm_geno = _geno_from_snap_law2(gp_m)
        gf_geno = _geno_from_snap_law2(gp_f)
        if not isinstance(gm_geno, dict) or not isinstance(gf_geno, dict):
            return None

        m_pair = gm_geno.get(locus)
        f_pair = gf_geno.get(locus)
        if not (isinstance(m_pair, (list, tuple)) and len(m_pair) >= 2):
            return None
        if not (isinstance(f_pair, (list, tuple)) and len(f_pair) >= 2):
            return None

        m_a1, m_a2 = m_pair[0], m_pair[1]
        f_a1, f_a2 = f_pair[0], f_pair[1]
        if not (m_a1 == m_a2 and f_a1 == f_a2):
            return None
        # REMOVED: if m_a1 == f_a1: return None
        # This check was too restrictive - it rejected selfed true-breeding lines.
        # Mendel used selfing to establish homozygous lines, then crossed them.
        # As long as grandparents are homozygous and parent is heterozygous,
        # we have valid Mendelian segregation regardless of whether grandparents
        # came from AA × aa or from selfed AA × AA lines.

        def _canon(pair):
            a1, a2 = pair[0], pair[1]
            return "".join(sorted([str(a1), str(a2)]))

        return tuple(sorted([_canon(m_pair), _canon(f_pair)]))

    def _get_grandparents_for_parent(parent_snap):
        try:
            pmid, pfid = _parents_from_snapshot(parent_snap)
        except Exception:
            pmid, pfid = (_g(parent_snap, "mother_id", None), _g(parent_snap, "father_id", None))
        gp_m = _get_arch_snap(pmid)
        gp_f = _get_arch_snap(pfid)
        return gp_m, gp_f

    # A clean line (Segregation, Independent Assortment): the F1 plant
    # comes from a cross of two grandparents that each PROVED they breed
    # true for the trait (as for the Law of Dominance), and its F1 family
    # shows one form only.
    _l2_fam_cache = {}

    def _l2_family_forms(a, b, tk):
        from collections import Counter as _C
        key_ = (tuple(sorted((str(a), str(b)))), tk)
        if key_ not in _l2_fam_cache:
            c = _C()
            for _cid, cs in arch_plants.items():
                cm, cf = _parents_from_snapshot(cs if isinstance(cs, dict) else {})
                if {str(cm), str(cf)} == {str(a), str(b)}:
                    v = _l1_shown(cs, tk)
                    if v:
                        c[v] += 1
            _l2_fam_cache[key_] = c
        return _l2_fam_cache[key_]

    def _l2_clean_line(f1_snap, tk, notes=None):
        """True when the F1 plant's line is clean for tk. `notes` (dict):
        filled with why not — 'unproven': [(gp, form, n, mixed)],
        'impure': [(gp_m, gp_f)]."""
        try:
            a, b = _parents_from_snapshot(f1_snap if isinstance(f1_snap, dict) else {})
        except Exception:
            return False
        if a in (None, "", -1) or b in (None, "", -1) or str(a) == str(b):
            return False
        sa, sb = _get_arch_snap(a), _get_arch_snap(b)
        fa, fb = _l1_shown(sa, tk) if sa else "", _l1_shown(sb, tk) if sb else ""
        if not (fa and fb and fa != fb):
            return False
        ok = True
        for gp, ff in ((a, fa), (b, fb)):
            if not _l1_proven(gp, tk, ff):
                ok = False
                if notes is not None:
                    c = _l1_constancy(gp, tk)
                    notes.setdefault("unproven", []).append(
                        (str(gp), ff, sum(c.values()), len(c) > 1))
        if len(_l2_family_forms(a, b, tk)) > 1:
            ok = False
            if notes is not None:
                notes.setdefault("impure", []).append(tuple(sorted((str(a), str(b)))))
        return ok

    def _f2_peas(fam_ok, need_keys, with_family=False):
        """Seed shape / colour of the F2, counted as Mendel did: on the peas
        the hybrids (F1) bore by themselves (their own pollen, or a sister
        hybrid's of the same family) — not on grandchildren sown, which
        are the same peas once more. fam_ok(f1 snap) -> bool picks the F1.
        Yields one tuple of forms per pea (need_keys order)."""
        for f1id, f1s in arch_plants.items():
            if not fam_ok(f1s):
                continue
            recs = _pod_store.get(str(f1id)) or _pod_store.get(f1id) or []
            for r in recs:
                if not isinstance(r, dict):
                    continue
                d = r.get("donor")
                if d not in (None, "") and str(d) != str(f1id):
                    ds = _get_arch_snap(d)
                    if not (ds and fam_ok(ds)):
                        continue            # crossed with an outsider: not the F2
                vals = tuple(str(r.get(k, "") or "").strip().lower() for k in need_keys)
                if all(vals):
                    if with_family:
                        dd = str(d) if d not in (None, "") else str(f1id)
                        yield vals, (str(f1id), dd)
                    else:
                        yield vals

    def _lucky_parents():
        """{trait: [(pid, form)]} — parents that PASSED the visible proof
        (15 own offspring, all alike) and whose crosses look clean so far,
        yet carry the other form hidden (heterozygous): fortune's trick, a
        chance of about (3/4)^15. Their crosses never count for a law (the
        hidden-gene check), and the wizard tells the player so."""
        out = {}
        seen = set()
        try:
            for _cid, cs in arch_plants.items():
                a, b = _parents_from_snapshot(cs if isinstance(cs, dict) else {})
                if a in (None, "", -1) or b in (None, "", -1) or str(a) == str(b):
                    continue
                fam = tuple(sorted((str(a), str(b))))
                if fam in seen:
                    continue
                seen.add(fam)
                sa, sb = _get_arch_snap(a), _get_arch_snap(b)
                if not (sa and sb):
                    continue
                for tk in law_trait_keys:
                    loc = trait_to_locus.get(tk)
                    if not loc:
                        continue
                    fa, fb = _l1_shown(sa, tk), _l1_shown(sb, tk)
                    if not (fa and fb and fa != fb):
                        continue
                    if not (_l1_proven(a, tk, fa) and _l1_proven(b, tk, fb)):
                        continue
                    if len(_l2_family_forms(a, b, tk)) > 1:
                        continue            # it showed already: no trick, just impure
                    for pp, sp, ff in ((a, sa, fa), (b, sb, fb)):
                        g = _geno_from_snap_law2(sp).get(loc)
                        if isinstance(g, (list, tuple)) and len(g) >= 2 and g[0] != g[1]:
                            out.setdefault(tk, set()).add((str(pp), ff))
        except Exception:
            pass
        return {k: sorted(v) for k, v in out.items()}

    law2_unproven = {}   # trait -> {"unproven": [...], "impure": [...]} (this plant's line)
    law3_unproven = {}   # frozenset({tk1, tk2}) -> the same, for either trait

    gp_m = gp_f = None
    parent_snap = None
    parent_traits = None

    # Choose a representative "F1 parent" for Law2/3: prefer selfing if possible else sib-mating
    if not revealed and parent_snap_m and parent_snap_f:
        # If selfed: mother==father -> parent is that plant
        if str(mid) == str(fid):
            parent_snap = parent_snap_m
        else:
            # otherwise pick mother as "parent" reference; Law2/3 code uses family signatures anyway
            parent_snap = parent_snap_m

        try:
            parent_traits = dict(parent_snap.get("traits", {}) or {}) if isinstance(parent_snap, dict) else dict(getattr(parent_snap, "traits", {}) or {})
        except Exception:
            parent_traits = {}

        gp_m, gp_f = _get_grandparents_for_parent(parent_snap)

    # The selected plant may itself be the hybrid (F1) whose own harvested
    # peas are the F2 (seed shape / colour, counted on the peas): then it is
    # the reference, and its parents the grandparents.
    if (not revealed and snap is not None and mid not in (None, "", -1)
            and fid not in (None, "", -1) and str(mid) != str(fid)
            and (_pod_store.get(str(pid)) or _pod_store.get(pid))):
        _self_snap = _get_arch_snap(pid) or snap
        _gm, _gf = _get_grandparents_for_parent(_self_snap)
        if _gm and _gf:
            parent_snap = _self_snap
            gp_m, gp_f = _gm, _gf
            try:
                parent_traits = dict(parent_snap.get("traits", {}) or {}) if isinstance(parent_snap, dict) else dict(getattr(parent_snap, "traits", {}) or {})
            except Exception:
                parent_traits = {}

    if not revealed and parent_snap and gp_m and gp_f:
        parent_geno = _geno_from_snap_law2(parent_snap)
        # need a valid heterozygous locus with opposite homozygous grandparents and enough F2
        for tk in law_trait_keys:
            loc = trait_to_locus.get(tk)
            if not loc and tk == "pod_shape":
                loc = _pod_shape_effective_locus(gp_m, gp_f)
            if not loc:
                continue

            fam_sig = _law2_family_signature(parent_snap, gp_m, gp_f, loc)
            if fam_sig is None:
                continue

            # this plant's own line must be clean (proven grandparents)
            _nt = {}
            if not _l2_clean_line(parent_snap, tk, _nt):
                if _nt:
                    law2_unproven[tk] = _nt
                continue

            # collect F2 offspring for this family
            dom_pheno = _l1_shown(parent_snap, tk) or str(parent_traits.get(tk, "")).strip().lower()
            counts = {"dom": 0, "rec": 0}
            total = 0
            _l2fams = {}
            for _cid2, csnap2 in arch_plants.items():
                if isinstance(csnap2, dict) and not csnap2.get("alive", True):
                    continue

                smid2, sfid2 = _parents_from_snapshot(csnap2 if isinstance(csnap2, dict) else {})
                if smid2 in (None, "", -1) or sfid2 in (None, "", -1):
                    continue

                # F2 must come from Aa×Aa parents belonging to this family signature
                pm = _get_arch_snap(smid2)
                pf = _get_arch_snap(sfid2)
                if not pm or not pf:
                    continue

                # parent pair must be heterozygous at loc
                pgm = _geno_from_snap_law2(pm)
                pgf = _geno_from_snap_law2(pf)
                pair_m = pgm.get(loc)
                pair_f = pgf.get(loc)
                if not (isinstance(pair_m, (list, tuple)) and len(pair_m) >= 2 and isinstance(pair_f, (list, tuple)) and len(pair_f) >= 2):
                    continue
                if len(set(pair_m[:2])) != 2 or len(set(pair_f[:2])) != 2:
                    continue

                # grandparents for each parent must match family signature
                gp_m2, gp_f2 = _get_grandparents_for_parent(pm)
                gp_m3, gp_f3 = _get_grandparents_for_parent(pf)
                sig_m = _law2_family_signature(pm, gp_m2, gp_f2, loc) if (gp_m2 and gp_f2) else None
                sig_f = _law2_family_signature(pf, gp_m3, gp_f3, loc) if (gp_m3 and gp_f3) else None
                if sig_m != fam_sig or sig_f != fam_sig:
                    continue
                # both F1 parents from clean lines (proven grandparents)
                if not (_l2_clean_line(pm, tk) and _l2_clean_line(pf, tk)):
                    continue

                # classify phenotype (only what the player has seen)
                ph = _l1_shown(csnap2, tk)
                _fr = _l2fams.setdefault((str(smid2), str(sfid2)), {"dom": 0, "rec": 0, "unknown": 0})
                if not ph:
                    _fr["unknown"] += 1
                    continue
                total += 1
                if ph == dom_pheno:
                    counts["dom"] += 1
                    _fr["dom"] += 1
                else:
                    counts["rec"] += 1
                    counts["rec_value"] = ph
                    _fr["rec"] += 1

            if tk in _SEED_TK:
                # seed shape / colour: on the hybrids' own peas (see _f2_peas)
                def _fam_ok2(f1s, _loc=loc, _sig=fam_sig, _tk=tk):
                    try:
                        g_ = _geno_from_snap_law2(f1s).get(_loc)
                        if not (isinstance(g_, (list, tuple)) and len(set(g_[:2])) == 2):
                            return False
                        a_, b_ = _get_grandparents_for_parent(f1s)
                        if not (a_ and b_):
                            return False
                        return (_law2_family_signature(f1s, a_, b_, _loc) == _sig
                                and _l2_clean_line(f1s, _tk))
                    except Exception:
                        return False
                counts = {"dom": 0, "rec": 0}
                total = 0
                _l2fams = {}
                for (ph,), _fk in _f2_peas(_fam_ok2, (tk,), with_family=True):
                    total += 1
                    _fr = _l2fams.setdefault(_fk, {"dom": 0, "rec": 0, "unknown": 0})
                    if ph == dom_pheno:
                        counts["dom"] += 1
                        _fr["dom"] += 1
                    else:
                        counts["rec"] += 1
                        counts["rec_value"] = ph
                        _fr["rec"] += 1
            law2_pool[tk] = {"dom_value": dom_pheno, "rec_value": counts.get("rec_value", ""),
                             "dom": counts["dom"], "rec": counts["rec"], "total": total,
                             "fams": _l2fams}

            if total and (tk not in law2_near or total > law2_near[tk]["total"]):
                law2_near[tk] = {"dom_value": dom_pheno, "rec_value": counts.get("rec_value", ""),
                                 "dom": counts["dom"], "rec": counts["rec"], "total": total}

            if total < LAW2_MIN_N:
                continue

            dom_frac = counts["dom"] / float(total) if total else 0.0
            if LAW2_DOM_FRAC_MIN <= dom_frac <= LAW2_DOM_FRAC_MAX:
                law2_discovered = True
                trait_label = tk.replace("_", " ")
                law2_trait_name = tk  # store raw key so wizard can compare directly
                law2_dominant_value = dom_pheno

                # ratio string: dominant:recessive, scaled so recessive=1 if possible
                try:
                    d = counts["dom"]
                    r = counts["rec"]
                    if r > 0:
                        x = d / float(r)
                        x_str = (f"{x:.2f}").replace(".", ",")
                        law2_ratio_str = f"{x_str}:1"
                    else:
                        law2_ratio_str = f"{d}:{r}"
                except Exception:
                    law2_ratio_str = ""

                law2_reason = (
                    f"Observed in F2 offspring (N = {total}) for trait '{trait_label}': "
                    f"dominant vs recessive phenotypes appear close to 3:1 — from hybrids of "
                    f"grandparents that each proved first that they breed true."
                )
                law2_all_valid.append((tk, dom_pheno))
                law2_all_valid_ratios[tk] = law2_ratio_str
                # don't break — collect all valid traits

    def _raw_sibling_phenotypes(mid_, fid_, keys):
        """Collect phenotype value(s) for every direct child of (mid_, fid_) —
        the exact same simple rule the Punnett Square tab uses (same
        immediate parents, no verification that those parents themselves
        trace back to true-breeding founders). Used only for the diagnostic
        notes below, never for crediting a law.

        keys: a single trait key (str) or a tuple of trait keys — returns a
        list of single values or a list of tuples to match.
        """
        single = isinstance(keys, str)
        key_tuple = (keys,) if single else tuple(keys)
        out = []
        if mid_ in (None, "", -1) or fid_ in (None, "", -1):
            return out
        for _cid, cs in arch_plants.items():
            if isinstance(cs, dict) and not cs.get("alive", True):
                continue
            cm, cf = _parents_from_snapshot(cs if isinstance(cs, dict) else {})
            if not (str(cm) == str(mid_) and str(cf) == str(fid_)):
                continue
            try:
                ctraits = cs.get("traits", {}) if isinstance(cs, dict) else getattr(cs, "traits", {}) or {}
            except Exception:
                ctraits = {}
            vals = tuple(str(ctraits.get(k, "")).strip().lower() for k in key_tuple)
            if any(not v for v in vals):
                continue
            out.append(vals[0] if single else vals)
        return out

    law2_lineage_notes = {}   # trait_key -> note (raw ratio looked right, lineage unconfirmed)
    law3_lineage_notes = {}   # frozenset({tk1,tk2}) -> note

    # ---------------- Law 2 diagnostic: raw sibling ratio vs. lineage ------
    # For any trait that DIDN'T get credited above, check the same simple
    # sibling pool the Punnett Square tab uses (no true-breeding-lineage
    # check). If that raw ratio would actually pass, the reason it didn't
    # unlock isn't the numbers — it's that this family can't be confirmed
    # to trace back to true-breeding grandparents. Surfacing that avoids the
    # confusing "looks right in the Punnett tab, wizard still says no" gap.
    if not revealed and mid not in (None, "", -1) and fid not in (None, "", -1):
        credited_law2 = {t for t, _ in law2_all_valid}
        for tk in law_trait_keys:
            if tk in credited_law2:
                continue
            raw_vals = _raw_sibling_phenotypes(mid, fid, tk)
            raw_n = len(raw_vals)
            if raw_n < LAW2_MIN_N:
                continue
            uniq = set(raw_vals)
            if len(uniq) != 2:
                continue
            counts = {v: raw_vals.count(v) for v in uniq}
            top_val, top_n = max(counts.items(), key=lambda kv: kv[1])
            frac = top_n / float(raw_n)
            if LAW2_DOM_FRAC_MIN <= frac <= LAW2_DOM_FRAC_MAX:
                trait_label = tk.replace("_", " ")
                law2_lineage_notes[tk] = (
                    f"Your direct siblings for '{trait_label}' show a ratio close to 3:1 "
                    f"(N = {raw_n}), but this family can't be confirmed to trace back to "
                    f"true-breeding grandparents (homozygous, opposite alleles). Segregation "
                    f"requires a controlled cross starting from pure-breeding parental lines — "
                    f"not just any siblings that happen to show the right numbers."
                )

    # ---------------- Law 3 (Independent Assortment) ----------------
    if not revealed and parent_snap and gp_m and gp_f and arch_plants and not law3_discovered:
        parent_geno = _geno_from_snap_law2(parent_snap)

        def _law3_family_signature(parent_snap_, gp_m_, gp_f_, loc1, loc2):
            parent_geno_ = _geno_from_snap_law2(parent_snap_)
            if not isinstance(parent_geno_, dict):
                return None
            p1 = parent_geno_.get(loc1)
            p2 = parent_geno_.get(loc2)
            if not (isinstance(p1, (list, tuple)) and len(p1) >= 2 and isinstance(p2, (list, tuple)) and len(p2) >= 2):
                return None
            if len(set(p1[:2])) != 2 or len(set(p2[:2])) != 2:
                return None

            gm = _geno_from_snap_law2(gp_m_)
            gf = _geno_from_snap_law2(gp_f_)
            if not isinstance(gm, dict) or not isinstance(gf, dict):
                return None

            def _canon(pair):
                a1, a2 = pair[0], pair[1]
                return "".join(sorted([str(a1), str(a2)]))

            key1 = tuple(sorted([_canon(gm.get(loc1, ('?','?'))), _canon(gf.get(loc1, ('?','?')))]))
            key2 = tuple(sorted([_canon(gm.get(loc2, ('?','?'))), _canon(gf.get(loc2, ('?','?')))]))
            return tuple(sorted([(loc1, key1), (loc2, key2)]))

        from itertools import combinations
        from collections import Counter

        candidate_traits = [
            tk for tk in law_trait_keys
            if tk in (parent_traits or {}) and (
                trait_to_locus.get(tk) or
                (tk == "pod_shape" and _pod_shape_effective_locus(gp_m, gp_f))
            )
        ]

        for tk1, tk2 in combinations(candidate_traits, 2):
            if {"pod_color", "seed_shape"} == {tk1, tk2}:
                continue

            loc1 = trait_to_locus.get(tk1)
            if not loc1 and tk1 == "pod_shape":
                loc1 = _pod_shape_effective_locus(gp_m, gp_f)
            loc2 = trait_to_locus.get(tk2)
            if not loc2 and tk2 == "pod_shape":
                loc2 = _pod_shape_effective_locus(gp_m, gp_f)
            if not loc1 or not loc2:
                continue
            # V (one of pod shape's two genes) is genetically linked to Le
            # (plant height) in this model — not independently assorting,
            # so this pairing can't demonstrate Law 3 even when it resolves.
            if {loc1, loc2} == {'V', 'Le'}:
                continue

            pair1 = parent_geno.get(loc1)
            pair2 = parent_geno.get(loc2)
            if not (isinstance(pair1, (list, tuple)) and len(pair1) >= 2 and isinstance(pair2, (list, tuple)) and len(pair2) >= 2):
                continue
            if len(set(pair1[:2])) != 2 or len(set(pair2[:2])) != 2:
                continue

            fam_sig = _law3_family_signature(parent_snap, gp_m, gp_f, loc1, loc2)
            if fam_sig is None:
                continue

            # this plant's line must be clean for both traits
            _nt = {}
            _ok1 = _l2_clean_line(parent_snap, tk1, _nt)
            _ok2 = _l2_clean_line(parent_snap, tk2, _nt)
            if not (_ok1 and _ok2):
                if _nt:
                    law3_unproven[frozenset({tk1, tk2})] = _nt
                continue

            combo_counts = Counter()
            _l3fams = {}
            dom1 = _l1_shown(parent_snap, tk1) or str((parent_traits or {}).get(tk1, "")).strip().lower()
            dom2 = _l1_shown(parent_snap, tk2) or str((parent_traits or {}).get(tk2, "")).strip().lower()

            for _cid2, csnap2 in arch_plants.items():
                if isinstance(csnap2, dict) and not csnap2.get("alive", True):
                    continue

                smid2, sfid2 = _parents_from_snapshot(csnap2 if isinstance(csnap2, dict) else {})
                if smid2 in (None, "", -1) or sfid2 in (None, "", -1):
                    continue

                pm = _get_arch_snap(smid2)
                pf = _get_arch_snap(sfid2)
                if not pm or not pf:
                    continue

                # both parents must belong to same dihybrid family signature
                gp_m2, gp_f2 = _get_grandparents_for_parent(pm)
                gp_m3, gp_f3 = _get_grandparents_for_parent(pf)
                sig_m = _law3_family_signature(pm, gp_m2, gp_f2, loc1, loc2) if (gp_m2 and gp_f2) else None
                sig_f = _law3_family_signature(pf, gp_m3, gp_f3, loc1, loc2) if (gp_m3 and gp_f3) else None
                if sig_m != fam_sig or sig_f != fam_sig:
                    continue
                if not all(_l2_clean_line(pp, tt) for pp in (pm, pf) for tt in (tk1, tk2)):
                    continue

                ph1 = _l1_shown(csnap2, tk1)
                ph2 = _l1_shown(csnap2, tk2)
                if not ph1 or not ph2:
                    continue

                a = "D" if ph1 == dom1 else "r"
                b = "D" if ph2 == dom2 else "r"
                combo_counts[(a, b)] += 1
                _l3fams.setdefault((str(smid2), str(sfid2)), Counter())[a + b] += 1

            if tk1 in _SEED_TK and tk2 in _SEED_TK:
                # both on the hybrids' own peas (see _f2_peas)
                def _fam_ok3(f1s, _l1=loc1, _l2=loc2, _sig=fam_sig, _t1=tk1, _t2=tk2):
                    try:
                        a_, b_ = _get_grandparents_for_parent(f1s)
                        if not (a_ and b_):
                            return False
                        return (_law3_family_signature(f1s, a_, b_, _l1, _l2) == _sig
                                and _l2_clean_line(f1s, _t1) and _l2_clean_line(f1s, _t2))
                    except Exception:
                        return False
                combo_counts = Counter()
                _l3fams = {}
                for (ph1, ph2), _fk in _f2_peas(_fam_ok3, (tk1, tk2), with_family=True):
                    _k = ("D" if ph1 == dom1 else "r", "D" if ph2 == dom2 else "r")
                    combo_counts[_k] += 1
                    _l3fams.setdefault(_fk, Counter())[_k[0] + _k[1]] += 1

            needed_keys = [("D","D"), ("D","r"), ("r","D"), ("r","r")]
            total = sum(combo_counts.values())
            try:
                _chi = None
                if total > 0 and all(combo_counts[k] for k in needed_keys):
                    _exp = {("D","D"): 9, ("D","r"): 3, ("r","D"): 3, ("r","r"): 1}
                    _chi = sum((combo_counts[k] - _exp[k] * total / 16.0) ** 2
                               / (_exp[k] * total / 16.0) for k in needed_keys)
                law3_pool[frozenset({tk1, tk2})] = {
                    "traits": (tk1, tk2), "dom": (dom1, dom2),
                    "counts": {a + b: int(combo_counts[(a, b)]) for a, b in needed_keys},
                    "total": int(total), "chi2": _chi,
                    "fams": {k_: dict(v_) for k_, v_ in _l3fams.items()}}
            except Exception:
                pass
            if total < LAW3_MIN_N:
                continue
            if any(combo_counts[k] == 0 for k in needed_keys):
                continue

            expected_ratios = {("D","D"): 9, ("D","r"): 3, ("r","D"): 3, ("r","r"): 1}
            chi2 = 0.0
            for k in needed_keys:
                obs = combo_counts[k]
                exp = expected_ratios[k] * (total / 16.0)
                if exp <= 0:
                    continue
                diff = obs - exp
                chi2 += (diff * diff) / exp

            if chi2 <= LAW3_CHI2_MAX:
                law3_discovered = True
                trait_label1 = tk1.replace("_", " ")
                trait_label2 = tk2.replace("_", " ")

                try:
                    vals = [combo_counts[k] for k in needed_keys]
                    total2 = sum(vals)
                    if total2 > 0:
                        scaled = [(v / total2) * 16.0 for v in vals]
                        pretty_parts = [f"{x:.1f}".replace(".", ",") for x in scaled]
                        law3_ratio_str = " : ".join(pretty_parts) + " (scaled to 16)"
                    else:
                        law3_ratio_str = ""
                    law3_trait_pair = (trait_label1, trait_label2)
                except Exception:
                    law3_ratio_str = ""
                    law3_trait_pair = (trait_label1, trait_label2)

                # accumulate ALL valid pairs (for wizard validation)
                law3_all_valid_pairs.append((tk1, tk2))
                law3_all_valid_pairs_ratios[frozenset({tk1, tk2})] = law3_ratio_str

                try:
                    cross_label = f"selfed F1 plant {mid}" if str(mid) == str(fid) else f"F1 cross {mid} × {fid}"
                except Exception:
                    cross_label = "F1 cross #?"

                law3_reason = (
                    f"Observed in dihybrid F2 offspring of {cross_label} "
                    f"for traits '{trait_label1}' and '{trait_label2}': "
                    f"the four phenotype combinations appear in an approximately 9:3:3:1 ratio (N = {total})."
                )

                # don't break — keep scanning to collect all valid pairs

    # ---------------- Law 3 diagnostic: raw sibling ratio vs. lineage ------
    # Same idea as the Law 2 diagnostic above: check the simple sibling pool
    # (same immediate parents, no true-breeding-lineage verification — what
    # the Punnett Square tab shows) for any pair that didn't get credited.
    # If the raw chi-square would actually pass, the block is the unconfirmed
    # lineage, not the ratio — worth saying so explicitly.
    if not revealed and mid not in (None, "", -1) and fid not in (None, "", -1):
        from itertools import combinations as _combinations
        from collections import Counter as _Counter
        try:
            f1_traits = dict((_get_arch_snap(mid) or {}).get("traits", {}) or {})
        except Exception:
            f1_traits = {}
        credited_pairs = {frozenset(p) for p in law3_all_valid_pairs}
        for tk1, tk2 in _combinations(law_trait_keys, 2):
            if {"pod_color", "seed_shape"} == {tk1, tk2}:
                continue
            if frozenset({tk1, tk2}) in credited_pairs:
                continue
            dom1 = str(f1_traits.get(tk1, "")).strip().lower()
            dom2 = str(f1_traits.get(tk2, "")).strip().lower()
            if not dom1 or not dom2:
                continue
            raw_pairs = _raw_sibling_phenotypes(mid, fid, (tk1, tk2))
            total = len(raw_pairs)
            if total < LAW3_MIN_N:
                continue
            combo_counts = _Counter()
            for ph1, ph2 in raw_pairs:
                a = "D" if ph1 == dom1 else "r"
                b = "D" if ph2 == dom2 else "r"
                combo_counts[(a, b)] += 1
            needed_keys = [("D", "D"), ("D", "r"), ("r", "D"), ("r", "r")]
            if any(combo_counts[k] == 0 for k in needed_keys):
                continue
            expected_ratios = {("D", "D"): 9, ("D", "r"): 3, ("r", "D"): 3, ("r", "r"): 1}
            chi2 = 0.0
            for k in needed_keys:
                obs = combo_counts[k]
                exp = expected_ratios[k] * (total / 16.0)
                if exp > 0:
                    chi2 += ((obs - exp) ** 2) / exp
            if chi2 <= LAW3_CHI2_MAX:
                label1 = tk1.replace("_", " ")
                label2 = tk2.replace("_", " ")
                law3_lineage_notes[frozenset({tk1, tk2})] = (
                    f"Your direct siblings for '{label1}' and '{label2}' show a ratio close "
                    f"to 9:3:3:1 (N = {total}), but this family can't be confirmed to trace "
                    f"back to true-breeding grandparents (homozygous, opposite alleles at "
                    f"both genes). Independent Assortment requires a controlled cross "
                    f"starting from pure-breeding parental lines — not just any siblings "
                    f"that happen to show the right numbers."
                )

    # ---------------- Apply discoveries to app + UI ----------------
    # NOTE: gated on `allow_credit` (in addition to `revealed`) so that callers
    # which only want to *detect* laws for display/export purposes -- without
    # unlocking them -- can pass allow_credit=False and get a side-effect-free
    # result. Without this, any call (including the wizard's pre-check call)
    # would silently credit the law before the player confirmed their trait
    # selection.
    new = []

    if not revealed and allow_credit:
        if law1_discovered and not getattr(app, "law1_ever_discovered", False) \
                and (target_law is None or target_law == 1):
            setattr(app, "law1_ever_discovered", True)
            setattr(app, "law1_first_plant", pid)
            new.append("law1")
            if toast and hasattr(app, "_toast"):
                try:
                    app._toast(f"Law 1 (Dominance) discovered from plant {pid}!", level="info")
                except Exception:
                    pass

        if law2_discovered and not getattr(app, "law2_ever_discovered", False) \
                and (target_law is None or target_law == 2):
            setattr(app, "law2_ever_discovered", True)
            setattr(app, "law2_first_plant", pid)
            new.append("law2")
            if toast and hasattr(app, "_toast"):
                try:
                    app._toast(f"Law 2 (Segregation) discovered from plant {pid}!", level="info")
                except Exception:
                    pass

        if law3_discovered and not getattr(app, "law3_ever_discovered", False) \
                and (target_law is None or target_law == 3):
            setattr(app, "law3_ever_discovered", True)
            setattr(app, "law3_first_plant", pid)
            new.append("law3")
            if toast and hasattr(app, "_toast"):
                try:
                    app._toast(f"Law 3 (Independent Assortment) discovered from plant {pid}!", level="info")
                except Exception:
                    pass

    # Push ratio info to the main app for the top-bar UI
    try:
        if not revealed and allow_credit:
            if law2_discovered:
                if not law2_ratio_str:
                    # best-effort fallback
                    law2_ratio_str = "Ratio __:__"
                setattr(app, "law2_ratio_ui", law2_ratio_str)
            if law3_discovered and law3_ratio_str:
                setattr(app, "law3_ratio_ui", law3_ratio_str)
            if hasattr(app, "_update_law_status_label"):
                app._update_law_status_label()
    except Exception:
        pass

    # Stash law ratio info into the archive snapshot
    try:
        if not revealed and allow_credit and isinstance(snap, dict):
            if law2_discovered and law2_ratio_str:
                snap["law2_ratio"] = law2_ratio_str
                if law2_trait_name:
                    snap["law2_trait"] = law2_trait_name
            if law3_discovered and law3_ratio_str:
                snap["law3_ratio"] = law3_ratio_str
                if law3_trait_pair:
                    snap["law3_traits"] = f"{law3_trait_pair[0]} × {law3_trait_pair[1]}"
    except Exception:
        pass

    # Pod Shape diagnostic: only meaningful when the player is actually
    # testing pod_shape and it didn't qualify. Use whichever cross is
    # relevant to the law being tested — grandparents (founding true-breeding
    # lines) for Law 2/3, immediate parents for Law 1 or when no target law
    # was specified.
    pod_shape_note = None
    try:
        if not revealed:
            if target_law in (2, 3) and gp_m and gp_f:
                pod_shape_note = _pod_shape_epistasis_note(gp_m, gp_f)
            elif mother_snap and father_snap:
                pod_shape_note = _pod_shape_epistasis_note(mother_snap, father_snap)
    except Exception:
        pod_shape_note = None

    # Epistasis ratio discoveries (9:7 pod shape, 13:3 flower position) —
    # uses the same "representative F1 parent + grandparents" family
    # Law 2/3 already established above, since a true dihybrid epistasis
    # test needs exactly that same double-heterozygous-parent-from-true-
    # breeding-grandparents shape, just checked at two loci instead of one.
    epistasis_results = {}
    try:
        if not revealed and parent_snap and gp_m and gp_f:
            for tk in ("pod_shape", "flower_position"):
                disc, reason, ratio_str, law_name = _test_epistasis_ratio(tk, parent_snap, gp_m, gp_f)
                epistasis_results[tk] = {
                    "discovered": disc, "reason": reason,
                    "ratio_str": ratio_str, "law_name": law_name,
                }
    except Exception:
        epistasis_results = {}

    # Credit newly-discovered epistasis ratios — same "ever discovered"
    # persistence pattern as law2/law3 above, just under their own flag
    # names (epistasis_pod_shape_ever_discovered /
    # epistasis_flower_position_ever_discovered) since these are their
    # own separate discoveries, not Law 2 or Law 3 themselves.
    try:
        if allow_credit:
            for tk, res in epistasis_results.items():
                if not res.get("discovered"):
                    continue
                flag = f"epistasis_{tk}_ever_discovered"
                if not getattr(app, flag, False):
                    setattr(app, flag, True)
                    setattr(app, f"epistasis_{tk}_first_plant", pid)
                    new.append(f"epistasis_{tk}")
                    if toast and hasattr(app, "_toast"):
                        try:
                            app._toast(
                                f"{res['law_name']} discovered from plant {pid}! "
                                f"({res['ratio_str']})", level="info")
                        except Exception:
                            pass
    except Exception:
        pass

    return {
        "law1": bool(law1_discovered),
        "law2": bool(law2_discovered),
        "law3": bool(law3_discovered),
        "new": new,
        # expose which specific trait/pair triggered each law (used by wizard)
        "law1_trait": law1_trait_name if law1_discovered else None,
        "law1_dominant_value": law1_dominant_value if law1_discovered else None,
        "law1_all_valid": law1_all_valid if law1_discovered else [],
        "lucky": _lucky_parents(),
        "law1_unproven": law1_unproven,
        "law1_impure": law1_impure,
        "law1_pool": law1_pool,
        "law2_pool": law2_pool,
        "law3_pool": law3_pool,
        "revealed": bool(revealed),
        "law2_unproven": law2_unproven,
        "law3_unproven": law3_unproven,
        "law1_reason": law1_reason if law1_discovered else "",
        "law2_trait": law2_trait_name if law2_discovered else None,
        "law2_dominant_value": law2_dominant_value if law2_discovered else None,
        "law2_all_valid": law2_all_valid if law2_discovered else [],
        "law2_all_valid_ratios": law2_all_valid_ratios if law2_discovered else {},
        "law2_reason": law2_reason if law2_discovered else "",
        "law3_traits": tuple(law3_trait_pair) if (law3_discovered and law3_trait_pair) else None,
        "law3_all_valid_pairs": law3_all_valid_pairs if law3_discovered else [],
        "law3_all_valid_pairs_ratios": law3_all_valid_pairs_ratios if law3_discovered else {},
        "law3_reason": law3_reason if law3_discovered else "",
        # short explanation for the wizard when the player picked Pod Shape
        # and it failed because both underlying genes (P, V) are still
        # segregating in this cross (true 9:7 epistasis, not 3:1) — None
        # when not applicable (different trait, or pod shape did qualify).
        "pod_shape_note": pod_shape_note,
        # trait_key -> {"discovered", "reason", "ratio_str", "law_name"} —
        # the actual epistasis-ratio discoveries themselves (see above),
        # for "pod_shape" and "flower_position".
        "epistasis": epistasis_results,
        # trait_key -> explanation when raw sibling ratio looked right but
        # the true-breeding-lineage requirement is what actually blocked it
        "law2_lineage_notes": law2_lineage_notes,
        "law2_near": law2_near,
        # frozenset({tk1,tk2}) -> same idea, for Law 3 trait pairs
        "law3_lineage_notes": law3_lineage_notes,
    }

# =============================================================================
# Mendelian law unlock thresholds (single source of truth)
# =============================================================================

# Law 1 (Dominance): how many phenotype-only F1 offspring (same phenotype) needed
LAW1_MIN_F1 = 16
# Law of Dominance: a parent has proven that it breeds true when at least
# this many of its own (selfed) offspring showed the trait, all in its form
LAW1_PROOF_MIN = 15

# Law 2 (Segregation, ~3:1): minimum F2 sample size and acceptable dominant fraction band
LAW2_MIN_N = 65
LAW2_DOM_FRAC_MIN = 0.677  # 2.1:1  (2.1/3.1)
LAW2_DOM_FRAC_MAX = 0.796  # 3.9:1  (3.9/4.9)

# Law 3 (Independent Assortment, ~9:3:3:1): minimum dihybrid F2 sample size and chi-square threshold
LAW3_MIN_N = 80
LAW3_CHI2_MAX = 4.0

# Trait names and order as in the Genotype Viewer
TRAIT_LABELS = {
    "flower_color": "Flower color", "plant_height": "Plant height",
    "pod_shape": "Pod shape", "pod_color": "Pod color",
    "seed_shape": "Seed shape", "seed_color": "Seed color",
    "flower_position": "Flower position",
}
TRAIT_ORDER = ("seed_shape", "seed_color", "flower_color", "plant_height",
               "pod_shape", "pod_color", "flower_position")
# Genes behind each trait (pod shape and flower position have two)
TRAIT_LOCI = {
    "seed_shape": ("R",), "seed_color": ("I",), "flower_color": ("A",),
    "plant_height": ("Le",), "height": ("Le",), "pod_color": ("Gp",),
    "pod_shape": ("P", "V"), "flower_position": ("Fa", "Mfa"),
}
# The planted pea's colour and shape are seen at sowing
SEED_TRAITS = ("seed_color", "seed_shape")


try:                                     # a tab of the shared plant window
    from plant_window import PlantPane as _TIEBase
except Exception:
    _TIEBase = tk.Toplevel


_TIE_DEBUG = False   # True: the window-layout steps are printed to the console


class TraitInheritanceExplorer(_TIEBase):
    BG = "#f5f0e6"
    PANEL = "#efe8d8"
    CARD = "#fbf7ee"
    FG = "#3b2a1a"
    MUTED = "#7a6a55"
    ACCENT = "#8B4226"
    PAD = 10

    # --- Background tints for pods (applied to whole pod card) ---
    POD_TINT_GREEN = "#dde8cb"   # slightly less green
    POD_TINT_YELLOW = "#f0e2a6"  # strong yellow/olive

    def _pod_tint_from_color(self, color_str):
        s = str(color_str or "").lower()
        if "green" in s:
            return self.POD_TINT_GREEN
        if "yellow" in s:
            return self.POD_TINT_YELLOW
        return self.CARD

    def _on_canvas_node_click(self, event=None, source_canvas=None):
        # the tutorial: the family tree is only shown (no other plant picked
        # from it — one plant at a time is enough to begin with)
        if getattr(self.app, "_tutorial_active", False):
            return
        c = source_canvas if source_canvas is not None else getattr(event, "widget", None) or self.canvas
        # Whatever lies on top (allele letters, the picture, the ring):
        # every item of a node carries its "node_<id>" tag. Canvas (scrolled)
        # coordinates, not window ones.
        pid = None
        try:
            cx, cy = c.canvasx(event.x), c.canvasy(event.y)
            items = list(c.find_withtag("current")) + list(
                reversed(c.find_overlapping(cx - 2, cy - 2, cx + 2, cy + 2)))
            for it in items:
                for t in c.gettags(it):
                    if t.startswith("node_"):
                        pid = t[5:]
                        break
                if pid is not None:
                    break
        except Exception:
            return
        if pid is None:
            return
        # sync list selection
        try:
            ids = [str(x) for x in self._ids]
            if str(pid) in ids:
                idx = ids.index(str(pid))
                self.listbox.selection_clear(0, "end")
                self.listbox.selection_set(idx)
                self.listbox.see(idx)
        except Exception:
            pass
        if str(pid) == str(getattr(self, 'current_pid', None)):
            self._render_pid(str(pid))
        else:
            self._render_preview(str(pid))

    # ── Sections (as in the Inspect window) ─────────────────────────────────
    _SECTION_LIST = (("plant", "Traits"), ("archive", "Archive"), ("tree", "Family tree"),
                     ("pods", "Pod Seeds"), ("ratio", "Pooled Ratio"), ("punnett", "Punnett Square"),
                     ("diagram", "Inheritance"))
    _SECTION_TAB = {"pods": 0, "punnett": 1, "ratio": 2, "diagram": 3}
    _SECTIONS_DEFAULT = {"plant": False, "archive": False, "tree": True, "tab": 0}

    @staticmethod
    def _settings_io():
        """The game's display-settings load/save (same file as the Inspect
        window's sections), or (None, None) when run on its own."""
        import sys as _sys
        for name in ("__main__", "Garden-of-Inheritance"):
            m = _sys.modules.get(name)
            ld = getattr(m, "_load_display_settings", None)
            sv = getattr(m, "_save_display_settings", None)
            if callable(ld) and callable(sv):
                return ld, sv
        return None, None

    def _family_only(self):
        """Plant Roulette (missions.py): only the family tree is shown."""
        try:
            import missions as _ms
            return bool(_ms.tie_family_only(self.app))
        except Exception:
            return False

    def _load_sections(self):
        st = dict(self._SECTIONS_DEFAULT)
        if self._family_only():
            # (Plant Roulette: the family tree and its Pod Seeds, nothing else)
            st.update({"plant": False, "archive": False, "tree": True, "tab": 0})
            return st
        ov = getattr(self.app, "_tut_tie_sections", None)     # the tutorial's own choice
        if isinstance(ov, dict):
            st.update(ov)
            return st
        # The TIE always opens the same way: family tree and Pod Seeds
        # (the other sections are opened when wanted, not remembered).
        return st
        ld, _ = self._settings_io()
        try:
            saved = (ld() or {}).get("tie_sections") if ld else None
            if isinstance(saved, dict):
                for k in ("plant", "archive", "tree"):
                    if k in saved:
                        st[k] = bool(saved[k])
                if "tab" in saved:
                    t = saved["tab"]
                    st["tab"] = int(t) if t in (0, 1, 2, 3) else None
        except Exception:
            pass
        if not (st["plant"] or st["archive"] or st["tree"] or st["tab"] is not None):
            st = dict(self._SECTIONS_DEFAULT)
        return st

    def _save_sections(self):
        if getattr(self.app, "_tutorial_active", False):
            return                                   # the tutorial's choice, not the player's
        ld, sv = self._settings_io()
        if not (ld and sv):
            return
        try:
            s = ld() or {}
            s["tie_sections"] = dict(self._sections)
            sv(s)
        except Exception:
            pass

    def _section_on(self, key):
        st = self._sections
        if key in self._SECTION_TAB:
            return st.get("tab") == self._SECTION_TAB[key]
        return bool(st.get(key))

    def _style_section_btns(self):
        revealed = bool(getattr(self.app, "_genotype_revealed", False))
        for key, b in (getattr(self, "_section_btns", None) or {}).items():
            if key == "diagram":
                # (locked until the genotype was revealed)
                try:
                    b.configure(text="Inheritance" if revealed else "Inheritance \U0001F512")
                except Exception:
                    pass
            on = self._section_on(key)
            # Pod Seeds / Punnett Square / Pooled Ratio (one view at a time)
            # are green when open, the other sections brown
            on_bg = "#4f7d3a" if key in self._SECTION_TAB else "#8a7a52"
            try:
                b.configure(bg=on_bg if on else "#e8e0cf", fg="white" if on else "#3b2a1a")
            except Exception:
                pass

    def _toggle_section(self, key):
        if self._family_only():
            return                                   # the family tree only
        st = dict(self._sections)
        if key in self._SECTION_TAB:
            idx = self._SECTION_TAB[key]
            if st.get("tab") is not None and st.get("tab") != idx:
                # from one of the three views to another: the window keeps
                # its size (only grows if the new view needs more room)
                self._follow_until = time.time() + 1.5
            st["tab"] = None if st.get("tab") == idx else idx
        else:
            st[key] = not st.get(key)
        if not (st["plant"] or st["archive"] or st["tree"] or st["tab"] is not None):
            return                                   # one section always stays open
        self._sections = st
        self._save_sections()
        self._apply_sections()

    def set_sections(self, **kw):
        """Opens / closes sections (the tutorial): plant, archive, tree
        (True/False) and tab (0 Pod Seeds, 1 Punnett Square, 2 Pooled Ratio,
        None = none of them)."""
        st = dict(self._sections)
        st.update(kw)
        if not (st["plant"] or st["archive"] or st["tree"] or st["tab"] is not None):
            st["tree"] = True
        self._sections = st
        self._apply_sections()

    def open_tab(self, idx):
        self.set_sections(tab=int(idx))

    def _active_tab(self):
        """0 Pod Seeds, 1 Punnett Square, 2 Pooled Ratio; -1 when that part
        of the window is closed (then it is not drawn at all)."""
        st = getattr(self, "_sections", None)
        if st is not None and st.get("tab") is None:
            return -1
        return self.tie_notebook.index(self.tie_notebook.select())

    @staticmethod
    def _pane_in(paned, child):
        try:
            return str(child) in [str(x) for x in paned.panes()]
        except Exception:
            return False

    def _apply_sections(self, initial=False):
        """Shows exactly the open sections and fits the window to them."""
        st = self._sections
        self._style_section_btns()
        try:
            # left: traits and/or the archive list
            for w in (self._traits_box, self._list_box):
                w.pack_forget()
            if st.get("plant"):
                self._traits_box.pack(fill="x", expand=False, padx=self.PAD, pady=(self.PAD, self.PAD))
            if st.get("archive"):
                self._list_box.pack(fill="both", expand=True, padx=self.PAD,
                                    pady=((self.PAD if not st.get("plant") else 0), self.PAD))
            want_left = bool(st.get("plant") or st.get("archive"))
            want_right = bool(st.get("tree") or st.get("tab") is not None)
            pw = self.pw
            if want_left and not self._pane_in(pw, self._left_pane):
                pw.insert(0, self._left_pane, weight=1)
            elif not want_left and self._pane_in(pw, self._left_pane):
                pw.forget(self._left_pane)
            if want_right and not self._pane_in(pw, self._right_pane):
                pw.add(self._right_pane, weight=5)
            elif not want_right and self._pane_in(pw, self._right_pane):
                pw.forget(self._right_pane)
            # right: family tree and/or one of the three views
            rs = self._right_split
            have_tree = self._pane_in(rs, self._lineage_pane)
            have_tabs = self._pane_in(rs, self._tabs_pane)
            if st.get("tree") and not have_tree:
                if have_tabs:
                    rs.add(self._lineage_pane, before=self._tabs_pane, width=500)
                else:
                    rs.add(self._lineage_pane, width=500)
            elif not st.get("tree") and have_tree:
                rs.forget(self._lineage_pane)
            tab = st.get("tab")
            if tab is not None and not have_tabs:
                rs.add(self._tabs_pane, width=700)
            elif tab is None and have_tabs:
                rs.forget(self._tabs_pane)
            if tab is not None:
                if self.tie_notebook.index(self.tie_notebook.select()) != tab:
                    self.tie_notebook.select(tab)
                # drawn right here — not left to the notebook's
                # <<NotebookTabChanged>> signal, which on the Mac did not
                # always arrive: the view then showed nothing new until
                # Family tree or Archive was clicked
                self._on_tab_changed()
        except Exception as e:
            print(f"[TIE _apply_sections] {e!r}")
        self._schedule_auto_resize(40 if not initial else 10)

    def _is_maximized(self):
        """
        Cross-platform "is this window currently maximized" check.
        'zoomed' is a Windows-only Tk state string, so self.state() ==
        'zoomed' is always False on macOS even when actually maximized —
        Mac uses the '-zoomed' window attribute instead, queried the same
        way it's set (attributes('-zoomed') with no second arg returns the
        current value rather than setting it).
        """
        try:
            if self.state() == 'zoomed':
                return True
            if platform.system() == "Darwin":
                # Aqua has no "-zoomed" attribute: a window filling the
                # screen counts as maximized
                sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
                return self.winfo_width() >= sw * 0.92 and self.winfo_height() >= sh * 0.8
            return False
        except Exception:
            return False


    def _reveal_when_ready(self):
        """The window is built invisibly (all its size adjustments happen
        unseen) and only shown once it has stopped changing size."""
        import time as _time
        t0 = _time.monotonic()
        self._last_cfg_t = t0

        def _on_cfg(e=None):
            if e is None or e.widget is self:
                self._last_cfg_t = _time.monotonic()
        try:
            self.bind("<Configure>", _on_cfg, add="+")
        except Exception:
            pass

        def _poll():
            try:
                if not self.winfo_exists():
                    return
                now = _time.monotonic()
                quiet = now - getattr(self, "_last_cfg_t", t0)
                if (now - t0 >= 0.6 and quiet >= 0.35) or now - t0 >= 3.0:
                    self.attributes("-alpha", 1.0)
                    self.lift()
                    return
                self.after(100, _poll)
            except Exception:
                try:
                    self.attributes("-alpha", 1.0)
                except Exception:
                    pass
        self.after(150, _poll)

    def __init__(self, parent_window, app, default_pid=None):
        if _TIEBase is tk.Toplevel:
            tk.Toplevel.__init__(self, parent_window)
        else:
            _TIEBase.__init__(self, parent_window, key="tie")
        # invisible until it has settled (see _reveal_when_ready)
        try:
            self.attributes("-alpha", 0.0)
        except Exception:
            pass
        self.app = app
        self.title("Trait Inheritance Explorer (TIE)")
        self.configure(bg=self.BG)
        self.minsize(420, 320)

        # ── Auto-resize debouncing ──────────────────────────────────────────
        # Several render paths (lineage tree, Pod Seeds cards, Punnett square)
        # each independently ask for a window resize once their content is
        # ready, via self._schedule_auto_resize(delay). A single plant/tab
        # switch can trigger 2+ of these in quick succession (tree redraw +
        # active-tab redraw), which used to mean the window visibly resized
        # more than once per selection as each pass re-measured content and
        # called self.geometry(...). _schedule_auto_resize cancels any
        # still-pending resize before scheduling a new one, so only the last
        # request in a burst actually runs — one resize, using the most
        # up-to-date measurements, instead of several stacked ones.
        self._resize_after_id = None

        if not hasattr(self.app, "archive") or not isinstance(getattr(self.app, "archive", None), dict):
            self.app.archive = {"plants": {}}
        elif "plants" not in self.app.archive or not isinstance(self.app.archive["plants"], dict):
            self.app.archive["plants"] = dict(self.app.archive.get("plants") or {})

        tb = tk.Frame(self, bg=self.BG)
        tb.pack(fill="x", padx=self.PAD, pady=(self.PAD, 4))

        # --- Cross-platform button styling: macOS Aqua ignores tk.Button colors ---
        IS_MAC = (platform.system() == "Darwin")
        self._is_mac = IS_MAC

        # Force a theme that allows us to control button colors on macOS
        self._style = ttk.Style(self)
        if IS_MAC:
            try:
                self._style.theme_use("clam")
            except tk.TclError:
                pass

        # Toolbar button style (neutral, matches dark panel) — font
        # bumped slightly (was the ttk default, ~9-10pt) so these read
        # more comfortably next to the rest of this window's text.
        self._style.configure(
            "Toolbar.TButton",
            padding=(10, 4),
            foreground=self.FG,
            background=self.CARD,
            font=("Segoe UI", 11),
        )
        self._style.map(
            "Toolbar.TButton",
            foreground=[("active", self.FG), ("pressed", self.FG)],
            background=[("active", self.CARD), ("pressed", self.CARD)],
        )

        # Action button style (blue accent — Best Fit, etc.)
        self._style.configure(
            "Action.TButton",
            padding=(10, 4),
            foreground=self.FG,
            background="#e0dccf",
            font=("Segoe UI", 11),
        )
        self._style.map(
            "Action.TButton",
            foreground=[("active", self.FG), ("pressed", self.FG)],
            background=[("active", "#d0c8b7"), ("pressed", "#c8bfa8")],
        )

        # Nav button style (slightly lighter blue — pagination ◀ ▶)
        self._style.configure(
            "Nav.TButton",
            padding=(8, 3),
            foreground="#3b2a1a",
            background="#e0dccf",
            font=("Segoe UI", 11),
        )
        self._style.map(
            "Nav.TButton",
            foreground=[("active", "#3b2a1a"), ("pressed", "#3b2a1a"),
                        ("disabled", "#a09a8c")],
            background=[("active", "#d0c8b7"), ("pressed", "#c8bfa8"),
                        ("disabled", "#ece8de")],
        )

        def _mkbtn(parent, text, command, **extra):
            if IS_MAC:
                # On macOS use ttk + styled theme (reliable)
                style = extra.pop("style", "Toolbar.TButton")
                return ttk.Button(parent, text=text, command=command, style=style)
            else:
                # On Windows/Linux classic tk.Button styling is fine
                kw = dict(bg=self.CARD, fg=self.FG, relief="groove", font=("Segoe UI", 11))
                kw.update(extra)
                kw.pop("style", None)
                return tk.Button(parent, text=text, command=command, **kw)


        def _reveal_genotype():
            # Same effect as the Genotype Viewer's own Reveal button
            # (self.app._genotype_revealed — see GardenApp._on_genetics
            # and _format_plant_alleles_for_hover in Garden-of-
            # Inheritance.py): a persistent, session-wide flag, not
            # specific to this window or this plant, so using it here
            # also reveals alleles in the Genotype Viewer and the
            # tile-hover tooltip, and vice versa. Re-renders whichever
            # plant (or previewed ancestor) is currently showing so the
            # allele suffixes in _render_traits appear immediately,
            # without needing to reselect the plant.
            try:
                if not self.app._confirm_genotype_reveal(parent=self):
                    return
            except Exception:
                pass
            self.app._genotype_revealed = True
            self.app._show_alleles = True
            try:
                self._show_alleles_var.set(True)
                self._sync_allele_toggle()
            except Exception:
                pass

            # Actively widen the left panel NOW, not just next time this
            # window happens to open fresh — _fix_sash_once (which normally
            # sets this) only ever runs once, at construction, so without
            # this an already-open window would just keep wrapping
            # revealed text into more lines rather than the panel itself
            # ever getting the extra room _desired_left_panel_w() says it
            # should have once reveal has actually happened.
            try:
                new_left_w = self._desired_left_panel_w()
                old_left_w = getattr(self, "_left_panel_w", None)
                if old_left_w is not None and new_left_w > old_left_w:
                    if not self._is_maximized():
                        # Grow the WINDOW by the same amount the panel
                        # needs to grow by — otherwise sashpos() below
                        # just clamps back to whatever the window's
                        # current (still-too-narrow) width actually
                        # allows.
                        grow_by = new_left_w - old_left_w
                        cur_w = self.winfo_width()
                        cur_h = self.winfo_height()
                        self.geometry(f"{cur_w + grow_by}x{cur_h}")
                        self.update_idletasks()
                    self.pw.sashpos(0, new_left_w)
                    self._left_panel_w = new_left_w
            except Exception:
                pass

            pid = self.preview_pid or self.current_pid
            if pid is not None:
                snap = self._get_snap(pid)
                if snap:
                    self._render_traits(snap)
            # every trait is now known: redraw the tree, pods and ratios
            try:
                self._refresh_views()
            except Exception:
                pass
            # the Inheritance view is open now
            try:
                self._style_section_btns()
                if self._active_tab() == 3:
                    self._on_tab_changed()
            except Exception:
                pass

        # The plant shown, at the very left (so it stays visible whichever
        # sections are open), then its parents; the buttons on the right,
        # »Close« at the very right.
        _title_box = tk.Frame(tb, bg=self.BG)
        _title_box.pack(side="left")
        self.lbl_left_title = tk.Label(_title_box, text="—", bg=self.BG, fg=self.FG,
                                       font=("Segoe UI", 14, "bold"))
        self.lbl_left_title.pack(side="left")
        self.lbl_left_parents = tk.Label(_title_box, text="", bg=self.BG, fg=self.MUTED,
                                         font=("Segoe UI", 12))
        self.lbl_left_parents.pack(side="left", padx=(10, 0))
        self._title_box = _title_box

        # (closed with the shared plant window's »X« tab)
        # Export: a small picture, its name on hover
        self._export_btn = self._make_export_button(tb)
        self._export_btn.pack(side="right", padx=(6, 6))
        self._reveal_cmd = _reveal_genotype
        self._reveal_btn = None
        # »Show alleles«: left, after the plant's name (off at first): the
        # tree and the pods show allele letters instead of pictures (one
        # switch for this window and the Genotype Viewer). Ticked the first
        # time, it reveals the genotype — after a short question.
        self._show_alleles_var = tk.BooleanVar(
            value=bool(getattr(self.app, "_genotype_revealed", False)
                       and getattr(self.app, "_show_alleles", False)))

        def _toggle_alleles():
            want = bool(self._show_alleles_var.get())
            if want and not getattr(self.app, "_genotype_revealed", False):
                try:
                    ok = self.app._confirm_genotype_reveal(parent=self)
                except Exception:
                    ok = True
                if not ok:
                    self._show_alleles_var.set(False)
                    return
                self.app._genotype_revealed = True
                self._reveal_cmd()                 # (the rest: wider panel, redraw)
            try:
                self.app._show_alleles = want
            except Exception:
                pass
            self._refresh_views()
        self._alleles_cb = tk.Checkbutton(
            tb, text="Show alleles", variable=self._show_alleles_var,
            bg=self.BG, fg=self.ACCENT, selectcolor=self.CARD,
            activebackground=self.BG, activeforeground=self.ACCENT,
            font=("Segoe UI", 12, "bold"), cursor="hand2", command=_toggle_alleles)

        # ── Section buttons (as in the Inspect window): each one opens or
        # closes its part of the window, which then fits itself to what is
        # open. Pod Seeds / Punnett Square / Pooled Ratio show one at a time
        # (clicking the open one closes it). Remembered for next time.
        self._sections = self._load_sections()
        secbar = tk.Frame(self, bg=self.BG)
        secbar.pack(fill="x", padx=self.PAD, pady=(0, 2))
        self._section_bar = secbar
        self._section_btns = {}
        for key, label in self._SECTION_LIST:
            if key == "pods":
                tk.Frame(secbar, bg=self.BG, width=14).pack(side="left")   # gap: the analysis group
            b = tk.Label(secbar, text=label, font=("Segoe UI", 12, "bold"), padx=10, pady=4,
                         cursor="hand2", relief="flat")
            b.pack(side="left", padx=(0, 6))
            b.bind("<Button-1>", lambda e, k=key: self._toggle_section(k))
            self._section_btns[key] = b
        self._style_section_btns()
        self._sync_allele_toggle()
        if self._family_only():
            # Plant Roulette: no other sections, no genotype to reveal
            secbar.pack_forget()
            try:
                self._alleles_cb.pack_forget()
            except Exception:
                pass

        # ── Trait shown by the tree, the pods and the ratios (one choice for all) ──
        self.trait_mode = tk.StringVar(value="Flowers")
        # the tutorial may ask for another trait first (see tutorial.py, "tie_trait")
        try:
            _tt = getattr(self.app, "_tut_tie_trait", None)
            if _tt and getattr(self.app, "_tutorial_active", False):
                self.trait_mode.set(_tt)
        except Exception:
            pass
        try:
            self.trait_mode.trace_add('write', lambda *a: self._refresh_views())
        except Exception:
            pass
        trait_bar = tk.Frame(self, bg=self.BG)
        trait_bar.pack(fill="x", padx=self.PAD, pady=(0, 2))
        self._trait_bar = trait_bar
        tk.Label(trait_bar, text="Trait shown:", bg=self.BG, fg=self.MUTED,
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 8))
        # value = internal mode name; text = Genotype Viewer name and order
        _modes = [("Seed shape", "Seed shape"), ("Seed color", "Seed color"),
                  ("Flowers", "Flower color"), ("Height", "Plant height"),
                  ("Pod shape", "Pod shape"), ("Pod color", "Pod color")]
        if self._family_only():
            _modes.append(("Flower position", "Flower position"))   # (tree only)
        # Plant Roulette: the three traits drawn by the wheel stand out (an
        # orange background), and the tree starts with the first of them
        _MODE_KEY = {"Seed shape": "seed_shape", "Seed color": "seed_color",
                     "Flowers": "flower_color", "Height": "plant_height",
                     "Pod shape": "pod_shape", "Pod color": "pod_color",
                     "Flower position": "flower_position"}
        _drawn = []
        if self._family_only():
            try:
                _drawn = list((getattr(self.app, "_active_mission_params", None) or {})
                              .get("traits") or [])
            except Exception:
                _drawn = []
            for label, _txt in _modes:
                if _drawn and _MODE_KEY.get(label) == _drawn[0]:
                    self.trait_mode.set(label)
        for label, _txt in _modes:
            hi = _MODE_KEY.get(label) in _drawn
            _bg = "#f3c98b" if hi else self.BG
            rb = tk.Radiobutton(trait_bar, text=_txt, variable=self.trait_mode, value=label,
                                bg=_bg, fg=self.FG, selectcolor=self.CARD, activebackground=_bg,
                                indicatoron=True, font=("Segoe UI", 12, "bold" if hi else "normal"),
                                padx=(4 if hi else 1),
                                command=lambda: self._refresh_views())
            rb.pack(side="left", padx=(0, 6))
            self.__dict__.setdefault("_trait_rbs", {})[label] = rb    # (the tutorial lets one glow)

        # Close via Escape or "Q" — skip closing if focus is in a text entry
        # (e.g. the Find # box), so typing "q" there doesn't accidentally
        # close the window.
        def _maybe_close_on_key(event):
            if isinstance(event.widget, (tk.Entry, tk.Text)):
                return
            self.destroy()
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<q>", _maybe_close_on_key)
        self.bind("<Q>", _maybe_close_on_key)

        pw = ttk.Panedwindow(self, orient="horizontal")
        self.pw = pw  # stored so _render_traits can query the sash's
                       # actual current position live (self.pw.sashpos(0))
                       # — the most directly authoritative source for the
                       # left panel's real width, and the only one of the
                       # options here that also stays correct if the user
                       # drags the sash to resize it later, not just at
                       # initial open.
        pw.pack(fill="both", expand=True, padx=self.PAD, pady=(4, self.PAD))


        left = tk.Frame(pw, bg=self.PANEL, highlightthickness=1, highlightbackground="#d9cdb4")
        pw.add(left, weight=1)
        self._left_pane = left

        # ✅ Proper traits box for the explorer
        # expand=False — this box's content is a fixed handful of trait
        # rows, so letting it expand=True (as before) meant it claimed
        # all the extra vertical space in a maximized window regardless,
        # pushing "Archived plants" right below it far down toward the
        # bottom. That list benefits from the extra room far more (it's
        # a scrollable list of however many plants), so it's the one
        # that now gets expand=True instead.
        traits_box = tk.LabelFrame(left, text="Traits", bg=self.PANEL, fg=self.FG, labelanchor="nw",
                                   font=("Segoe UI", 12, "bold"))
        traits_box.pack(fill="x", expand=False, padx=self.PAD, pady=(self.PAD, self.PAD))
        self._traits_box = traits_box

        self.traits_container = tk.Frame(traits_box, bg=self.PANEL)
        self.traits_container.pack(fill="both", expand=True, padx=6, pady=6)

        list_box = tk.LabelFrame(left, text="Archived plants", bg=self.PANEL, fg=self.FG, labelanchor="nw",
                                 font=("Segoe UI", 12, "bold"))
        list_box.pack(fill="both", expand=True, padx=self.PAD, pady=(0, self.PAD))
        self._list_box = list_box
        # Find a plant by its number: at the bottom of the list
        find_row = tk.Frame(list_box, bg=self.PANEL)
        self._find_row = find_row
        find_row.pack(side="bottom", fill="x", padx=6, pady=(0, 6))
        tk.Label(find_row, text="Find #", bg=self.PANEL, fg=self.FG,
                 font=("Segoe UI", 11)).pack(side="left", padx=(0, 4))
        self.find_entry = tk.Entry(find_row, width=5)
        self.find_entry.pack(side="left", ipadx=3)
        self.find_entry.bind("<Return>", lambda e: self._find_and_select())
        if IS_MAC:
            ttk.Button(find_row, text="Go", command=self._find_and_select,
                       style="Toolbar.TButton").pack(side="left", padx=(4, 0))
        else:
            tk.Button(find_row, text="Go", command=self._find_and_select, bg=self.CARD,
                      fg=self.FG, relief="groove", font=("Segoe UI", 11)
                      ).pack(side="left", padx=(4, 0))
        list_wrap = tk.Frame(list_box, bg=self.PANEL)
        list_wrap.pack(fill="both", expand=True, padx=6, pady=6)
        self.listbox = tk.Listbox(list_wrap, height=10, width=6, font=("Segoe UI", 12),
                                  bg=self.CARD, fg=self.FG, relief="flat",
                                  highlightthickness=1, highlightbackground="#d9cdb4",
                                  selectbackground="#8B4226", selectforeground="#ffffff")
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        sb = tk.Scrollbar(list_wrap, command=self.listbox.yview)
        sb.pack(side="right", fill="y")
        self.listbox.config(yscrollcommand=sb.set)

        # ── Right pane: fixed lineage (left) + switching tabs (right) ───────
        right_pane = tk.Frame(pw, bg=self.PANEL, highlightthickness=1, highlightbackground="#d9cdb4")
        pw.add(right_pane, weight=5)
        self._right_pane = right_pane

        # Horizontal split: lineage always-visible on left, tab switcher on right
        right_split = tk.PanedWindow(right_pane, orient="horizontal", bg=self.PANEL,
                                     sashwidth=4, sashrelief="flat", handlesize=0)
        right_split.pack(fill="both", expand=True)
        self._right_split = right_split   # saved so _auto_resize_window can adjust sash

        # ── Fixed lineage pane (left — always visible) ────────────────────────
        lineage_pane = tk.Frame(right_split, bg="#fbf7ee", highlightthickness=0)
        right_split.add(lineage_pane, width=500)
        self._lineage_pane = lineage_pane

        canvas_frame = tk.Frame(lineage_pane, bg="#fbf7ee", highlightthickness=0)
        # Tighter horizontal padding specifically here (not self.PAD, which
        # is shared with every other panel) — this is the pane people asked
        # to have less wasted margin around, not the whole UI.
        canvas_frame.pack(fill="both", expand=True, padx=(4, self.PAD), pady=self.PAD)
        self._tree_canvas_frame = canvas_frame

        # Plant Roulette: once Abbot Cyril has asked for the predictions, a
        # button below the family tree brings his questions back
        self._cyril_bar = tk.Frame(lineage_pane, bg="#fbf7ee")
        self._cyril_btn = tk.Label(self._cyril_bar, text="Answer Abbot Cyril's questions",
                                   font=("Segoe UI", 13, "bold"), bg="#7A9A3C", fg="white",
                                   padx=16, pady=6, cursor="hand2")
        self._cyril_btn.pack(pady=(0, 10))
        self._cyril_btn.bind("<Button-1>", lambda e: self._answer_cyril())
        self._cyril_btn.bind("<Enter>", lambda e: self._cyril_btn.configure(bg="#6a8a30"))
        self._cyril_btn.bind("<Leave>", lambda e: self._cyril_btn.configure(bg="#7A9A3C"))
        self.after(300, self._poll_cyril_btn)

        self.canvas = tk.Canvas(canvas_frame, bg="#fbf7ee", highlightthickness=0)
        # Trees can keep growing across generations indefinitely, so
        # auto-resizing the window can never fully keep up forever —
        # scrolling has to carry the rest. A default tk.Scrollbar against
        # this dark background renders as a thin, pale sliver that's easy
        # to miss or hard to grab precisely, so style it to actually stand
        # out and be comfortably grabbable.
        _sb_opts = dict(troughcolor="#fbf7ee", bg="#c8bfa8",
                         activebackground="#a89f8a", highlightthickness=0,
                         bd=0, width=14, elementborderwidth=0)
        _tree_vscroll = tk.Scrollbar(canvas_frame, orient="vertical",   command=self.canvas.yview, **_sb_opts)
        _tree_hscroll = tk.Scrollbar(canvas_frame, orient="horizontal", command=self.canvas.xview, **_sb_opts)
        self.canvas.configure(yscrollcommand=_tree_vscroll.set, xscrollcommand=_tree_hscroll.set)
        _tree_vscroll.pack(side="right",  fill="y")
        _tree_hscroll.pack(side="bottom", fill="x")
        self.canvas.pack(fill="both", expand=True)

        def _tree_mousewheel(event):
            try:
                if event.state & 0x1:
                    self.canvas.xview_scroll(int(-1 * (event.delta / 120)), "units")
                else:
                    self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass
        self.canvas.bind("<MouseWheel>", _tree_mousewheel)
        self.canvas.bind("<Button-4>",   lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Button-5>",   lambda e: self.canvas.yview_scroll( 1, "units"))

        # ── Tab switcher pane (right — Pod Seeds / Punnett Square / Pooled Ratio) ──
        tabs_pane = tk.Frame(right_split, bg=self.PANEL, highlightthickness=0)
        right_split.add(tabs_pane, width=700)
        self._tabs_pane = tabs_pane

        # ── Notebook tab styling ──────────────────────────────────────────────
        nb_style = ttk.Style()
        nb_style.theme_use("clam")
        nb_style.configure(
            "TIE.TNotebook",
            background=self.PANEL,
            borderwidth=0,
            tabmargins=[0, 0, 0, 0],
        )
        nb_style.configure(
            "TIE.TNotebook.Tab",
            background="#e8dfc9",
            foreground="#6b5a44",
            padding=[10, 4],
            font=("Segoe UI", 12, "bold"),     # as the Inspect window's section buttons
            borderwidth=0,
            focuscolor="#8B4226",
            focusthickness=0,
            relief="flat",
        )
        nb_style.map(
            "TIE.TNotebook.Tab",
            background=[("selected", "#8B4226"), ("active", "#d9cdb4")],
            foreground=[("selected", "#ffffff"),  ("active",  "#3b2a1a")],
            padding=[("selected", [10, 4])],
            font=[("selected", ("Segoe UI", 12, "bold"))],
            expand=[("selected", [0, 0, 0, 2])],
            focuscolor=[("selected", "#8B4226"), ("active", "#d9cdb4")],
            relief=[("selected", "flat"), ("active", "flat")],
        )

        # Style for Punnett title trait selectors (macOS uses ttk.Menubutton)
        _title_font = ("Helvetica Neue", 15, "bold") if getattr(self, "_is_mac", False) else ("Segoe UI", 14, "bold")
        nb_style.configure("TraitTitle.TMenubutton",
                            font=_title_font,
                            padding=[10, 5],
                            relief="flat")
        nb_style.map("TraitTitle.TMenubutton",
                     background=[("active", "#8B4226"), ("!active", "#e0dccf")],
                     foreground=[("active", "#ffffff"), ("!active", "#3b2a1a")],
                     relief=[("active", "flat"), ("!active", "flat")])

        # Holds which of Pod Seeds / Punnett Square / Pooled Ratio is chosen;
        # its own tab row is not shown (the section buttons do that now).
        self.tie_notebook = ttk.Notebook(tabs_pane, style="TIE.TNotebook")
        self.tie_notebook.bind("<<NotebookTabChanged>>", lambda e: self._on_tab_event())

        # ── Small toolbar of the open view (its size buttons) ─────────────────
        shared_toolbar = tk.Frame(tabs_pane, bg=self.PANEL)
        shared_toolbar.pack(side="top", fill="x", padx=self.PAD, pady=(6, 4))
        self._shared_toolbar = shared_toolbar

        self.after_idle(self._sync_allele_toggle)

        # Pod size toggle — on the Pod Seeds' own line (next to the page
        # arrows). Large pods are the default again (with 5-6 peas a pod
        # stays short enough).
        self._pods_icon_small = False
        def _toggle_pods_size():
            self._pods_icon_small = not self._pods_icon_small
            self._pods_size_btn.config(text="Maximize" if self._pods_icon_small else "Minimize")
            # the cards change their layout (two columns when small):
            # throw the built cards away so they are made anew
            try:
                fr = self.pods_row
                fc = getattr(fr, "_pod_family_cache", None)
                for cs in ((fc or {}).get("cards") or {}).values():
                    try:
                        cs["card_canvas"].destroy()
                    except Exception:
                        pass
                for cs in (getattr(fr, "_pod_cards", None) or {}).values():
                    try:
                        cs["card_canvas"].destroy()
                    except Exception:
                        pass
                fr._pod_family_cache = None
                fr._pod_cards = None
                fr._pod_sig = None
            except Exception:
                pass
            pid_ = (getattr(self, "preview_pid", None)
                    or getattr(self, "_pods_pid", None)
                    or getattr(self, "current_pid", None))
            if pid_:
                self._render_siblings(pid_)
        self._toggle_pods_size = _toggle_pods_size     # (its button is made with the Pod Seeds view)

        # Ratio font-size toggle — also lives in the shared toolbar, shown only on Pooled Ratio tab
        self._ratio_font_large = False
        self._ratio_size_btn = tk.Button(
            shared_toolbar, text="＋",
            bg="#e0dccf", fg=self.FG, relief="flat", bd=0,
            font=("Segoe UI", 11, "bold"), padx=8, pady=0,
            command=lambda: self._toggle_ratio_font_size())
        # Packed/unpacked by _on_tab_changed; shown only on Pooled Ratio tab

        # ── Content switcher — each tab's body frame lives here ───────────────
        tab_content = tk.Frame(tabs_pane, bg=self.PANEL)
        tab_content.pack(side="top", fill="both", expand=True, padx=4, pady=(0, 4))
        self._tab_content = tab_content

        # ── Tab 0: Pod Seeds (parents + siblings) ─────────────────────────────
        self.tie_notebook.add(tk.Frame(self.tie_notebook, bg=self.PANEL, height=1), text="  Pod Seeds  ")
        right = tk.Frame(tab_content, bg=self.PANEL)
        self._tab_frames = [right]
        right.pack(fill="both", expand=True)  # default visible tab

        pods_body = tk.Frame(right, bg=self.PANEL)
        pods_body.pack(fill="both", expand=True, padx=self.PAD, pady=(0, self.PAD))

        # Grid layout: col 0 = pods canvas, col 1 = v-scrollbar
        pods_body.columnconfigure(0, weight=1)
        pods_body.rowconfigure(2, weight=1)

        # Row 0: whose pods these are (»Pods of plant 131: plant 228 and its
        # 61 siblings grew from these«), and the switch to the selected
        # plant's own pods and back (_update_pods_caption)
        self._pods_caption = tk.Frame(pods_body, bg=self.PANEL)
        self._pods_caption.grid(row=0, column=0, sticky="we", pady=(2, 0))
        self._pods_own = None          # plant id whose own pods are shown, or None

        # Row 1: the page arrows (only when there is more than one page)
        # and the Minimize / Maximize button, on one line
        pods_head = tk.Frame(pods_body, bg=self.PANEL)
        pods_head.grid(row=1, column=0, sticky="w", pady=(2, 4))
        self._pods_head = pods_head
        self.pods_nav_frame = tk.Frame(pods_head, bg=self.PANEL)
        self._pods_size_btn = tk.Button(
            pods_head, text=("Maximize" if getattr(self, "_pods_icon_small", False)
                             else "Minimize"),
            bg="#e0dccf", fg=self.FG, relief="flat", bd=0,
            font=("Segoe UI", 11, "bold"), padx=10, pady=1,
            command=self._toggle_pods_size)
        self._pods_size_btn.pack(side="left")

        # Vertical scrollbar for pods (col 1)
        _pods_vscroll = tk.Scrollbar(pods_body, orient="vertical")
        _pods_vscroll.grid(row=0, column=1, rowspan=3, sticky="ns")

        # Pods canvas row 2, col 0
        self.pods_scroll_canvas = tk.Canvas(pods_body, bg=self.PANEL, highlightthickness=0,
                                             yscrollcommand=_pods_vscroll.set)
        self.pods_scroll_canvas.grid(row=2, column=0, sticky="nsew")
        _pods_vscroll.config(command=self.pods_scroll_canvas.yview)
        self.pods_hscroll = None

        # pods_tab_ratio_frame: rendered inline in pods_row after last pod card
        self.pods_tab_ratio_frame = None

        # pods_row = permanent content frame inside canvas
        self.pods_row = tk.Frame(self.pods_scroll_canvas, bg=self.PANEL)
        self._pods_win = self.pods_scroll_canvas.create_window((0, 0), window=self.pods_row, anchor="nw")
        self.pods_row.bind("<Configure>",
            lambda e: self.pods_scroll_canvas.configure(
                scrollregion=self.pods_scroll_canvas.bbox("all")))
        # Horizontal scroll on plain scroll, vertical on Shift+scroll or plain scroll
        def _pods_wheel(event):
            try:
                if event.state & 0x1:   # Shift held → horizontal
                    self.pods_scroll_canvas.xview_scroll(int(-1*(event.delta/120)), "units")
                else:
                    self.pods_scroll_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            except Exception:
                pass
        self.pods_scroll_canvas.bind("<MouseWheel>", _pods_wheel)
        self.pods_scroll_canvas.bind("<Button-4>", lambda e: self.pods_scroll_canvas.yview_scroll(-1, "units"))
        self.pods_scroll_canvas.bind("<Button-5>", lambda e: self.pods_scroll_canvas.yview_scroll(1, "units"))

        self.sibs_inner = self.pods_row   # compat: _render_siblings clears this
        self.pods_ratio_frame = self.sibs_inner
        self._pods_page = 0
        self._pods_first_page = True      # a new window opens on page 1 (see _render_siblings)

        # ── Tab 1: Punnett Square ─────────────────────────────────────────────
        self.tie_notebook.add(tk.Frame(self.tie_notebook, bg=self.PANEL, height=1), text="  Punnett Square  ")
        cross_outer = tk.Frame(tab_content, bg=self.PANEL)
        self._tab_frames.append(cross_outer)

        # ── Tab 2: Pooled Ratio ────────────────────────────────────────────────
        self.tie_notebook.add(tk.Frame(self.tie_notebook, bg=self.PANEL, height=1), text="  Pooled Ratio  ")
        ratio_tab_body = tk.Frame(tab_content, bg=self.PANEL)
        self._tab_frames.append(ratio_tab_body)

        self.ratio_tab_frame = tk.Frame(ratio_tab_body, bg=self.PANEL)
        self.ratio_tab_frame.pack(fill="both", expand=True, padx=self.PAD, pady=(0, self.PAD))

        # ── Tab 3: Inheritance (the plant's diagram; locked until the
        # genotype was revealed — see inheritance_diagram.py) ────────────
        self.tie_notebook.add(tk.Frame(self.tie_notebook, bg=self.PANEL, height=1), text="  Inheritance  ")
        self.diagram_tab_frame = tk.Frame(tab_content, bg=self.PANEL)
        self._tab_frames.append(self.diagram_tab_frame)

        cross_ctrl = tk.Frame(cross_outer, bg=self.PANEL)
        cross_ctrl.pack(side="top", fill="x", padx=self.PAD, pady=(self.PAD, 4))
        self._cross_ctrl = cross_ctrl          # (its width: the least the tab needs)

        self._cross_mode = tk.StringVar(value="Monohybrid")
        tk.Label(cross_ctrl, text="Type:", bg=self.PANEL, fg=self.FG,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        for _cm, _cv in (("Monohybrid  3:1", "Monohybrid"), ("Dihybrid  9:3:3:1", "Dihybrid")):
            tk.Radiobutton(cross_ctrl, text=_cm, variable=self._cross_mode, value=_cv,
                           bg=self.PANEL, fg=self.FG, selectcolor=self.CARD,
                           activebackground=self.PANEL, activeforeground=self.FG,
                           font=("Segoe UI", 11),
                           command=lambda: self.after(10, self._on_cross_settings_changed)
                           ).pack(side="left", padx=(10, 0))

        # Genotype Viewer names and order
        _CROSS_TRAITS = [(TRAIT_LABELS[k], k) for k in TRAIT_ORDER]
        self._cross_trait_labels = [t[0] for t in _CROSS_TRAITS]
        self._cross_trait_keys   = [t[1] for t in _CROSS_TRAITS]

        # "Best fit" button
        if getattr(self, "_is_mac", False):
            self._cross_best_btn = ttk.Button(
                cross_ctrl, text="\u27f3 Best fit",
                style="Action.TButton",
                command=self._cross_auto_detect)
        else:
            self._cross_best_btn = tk.Button(
                cross_ctrl, text="\u27f3 Best fit", bg="#e0dccf", fg=self.FG,
                relief="flat", bd=0, font=("Segoe UI", 11), padx=10,
                command=self._cross_auto_detect)
        self._cross_best_btn.pack(side="left", padx=(16, 0))
        # what »Best fit« found (or didn't): shown right here, as the game's
        # message bar is hidden behind this window
        self._cross_note = tk.Label(cross_ctrl, text="", bg=self.PANEL, fg="#7a5a20",
                                    font=("Segoe UI", 12, "italic"), wraplength=380,
                                    justify="left")
        self._cross_note.pack(side="left", padx=(10, 0))

        # ── Dihybrid cell-size toggle (+ = enlarge, – = shrink back) ─────────
        self._punnett_large = False
        def _toggle_punnett_size():
            self._punnett_large = not self._punnett_large
            _punnett_size_btn.config(
                text="－" if self._punnett_large else "＋")
            pid_ = self._punnett_pid()
            if pid_:
                self._render_cross_tab(pid_)
        _punnett_size_btn = tk.Button(
            cross_ctrl, text="＋",
            bg="#e0dccf", fg=self.FG, relief="flat", bd=0,
            font=("Segoe UI", 11, "bold"), padx=10, pady=1,
            command=_toggle_punnett_size)
        self._punnett_size_btn = _punnett_size_btn
        # packed/unpacked dynamically in _on_cross_settings_changed; shown only for Dihybrid

        # Title frame: NOT packed here — embedded on the canvas via create_window in draw methods
        # MUST be created AFTER cross_canvas so it can be a child of the canvas
        _cross_scroll_wrap = tk.Frame(cross_outer, bg=self.PANEL)
        _cross_scroll_wrap.pack(fill="both", expand=True, padx=self.PAD, pady=(0, self.PAD))
        _cross_vsb = tk.Scrollbar(_cross_scroll_wrap, orient="vertical")
        _cross_vsb.pack(side="right", fill="y")
        _cross_hsb = tk.Scrollbar(_cross_scroll_wrap, orient="horizontal")
        _cross_hsb.pack(side="bottom", fill="x")
        self.cross_canvas = tk.Canvas(_cross_scroll_wrap, bg="#fbf7ee",
                                       highlightthickness=0,
                                       xscrollcommand=_cross_hsb.set,
                                       yscrollcommand=_cross_vsb.set)
        self.cross_canvas.pack(fill="both", expand=True)
        _cross_hsb.config(command=self.cross_canvas.xview)
        _cross_vsb.config(command=self.cross_canvas.yview)
        self._cross_img_refs = []

        # Title frame is a child of cross_canvas so create_window works reliably
        _CANVAS_BG = "#fbf7ee"
        cross_title_frame = tk.Frame(self.cross_canvas, bg=_CANVAS_BG)
        self._cross_title_frame = cross_title_frame
        _title_inner = cross_title_frame

        _is_mac = getattr(self, "_is_mac", False)
        _tf    = ("Segoe UI", 14, "bold")
        _bg_n  = "#e0dccf"
        _bg_h  = "#d0c8b7"
        _hl_n  = "#d0c8b7"
        _hl_h  = "#a0522d"

        def _make_trait_btn(parent, var):
            """Return a Menubutton that looks like a title-style button."""
            if _is_mac:
                btn = ttk.Menubutton(parent, textvariable=var,
                                     style="TraitTitle.TMenubutton")
            else:
                btn = tk.Menubutton(parent, textvariable=var,
                                    bg=_bg_n, fg=self.FG,
                                    activebackground=_bg_h, activeforeground=self.FG,
                                    font=_tf, relief="flat", bd=0,
                                    padx=12, pady=5, cursor="hand2",
                                    highlightthickness=1,
                                    highlightbackground=_hl_n,
                                    highlightcolor=_hl_h)
                btn.bind("<Enter>",
                         lambda e, b=btn: b.config(bg=_bg_h, highlightbackground=_hl_h))
                btn.bind("<Leave>",
                         lambda e, b=btn: b.config(bg=_bg_n, highlightbackground=_hl_n))
            return btn

        def _build_menu(btn, var):
            m = tk.Menu(btn, tearoff=0, bg=self.CARD, fg=self.FG,
                        activebackground="#8B4226", activeforeground="#ffffff",
                        font=("Segoe UI", 11))
            for _lbl in self._cross_trait_labels:
                m.add_command(
                    label=_lbl,
                    command=lambda v=_lbl: (var.set(v),
                                            self.after(10, self._on_cross_settings_changed)))
            btn["menu"] = m

        self._cross_t1 = tk.StringVar(value=TRAIT_LABELS["seed_color"])
        self._cross_t1_menu = _make_trait_btn(_title_inner, self._cross_t1)
        _build_menu(self._cross_t1_menu, self._cross_t1)
        self._cross_t1_menu.pack(side="left")

        self._cross_x_lbl = tk.Label(_title_inner, text=" × ", bg=_CANVAS_BG, fg=self.MUTED,
                                      font=("Segoe UI", 14, "bold"))

        self._cross_t2 = tk.StringVar(value=TRAIT_LABELS["seed_shape"])
        self._cross_t2_menu = _make_trait_btn(_title_inner, self._cross_t2)
        _build_menu(self._cross_t2_menu, self._cross_t2)
        # _cross_x_lbl and _cross_t2_menu packed/unpacked by _on_cross_settings_changed

        # (the window is not opened maximized: it fits itself to the open
        # sections, see _apply_sections / _auto_resize_window)
        self._reveal_when_ready()

        # ── Initial window sizing (one-shot) ──────────────────────────────────
        def _fix_sash_once():
            try:
                self._left_panel_w = self._desired_left_panel_w()
                self._apply_sections(initial=True)
            except Exception as e:
                print(f"[TIE sections] {e!r}")
            self._layout_done = True
        self.after(50, _fix_sash_once)

        # Stub out removed combo attributes so any residual references don't crash
        self.combo_pw = None
        self._combo_sizing_pending = False
        self.combo_canvas = self.canvas          # fallback: alias to the always-visible lineage canvas
        self.combo_sibs_inner = None
        self.combo_ratio_frame = None
        self.combo_nav_frame = None
        self.combo_pods_canvas = None
        self._combo_right = None
        self._ratio_font_large = False

        self._img_refs = []
        # Cache for _icon_for_snap/_greyscale_icon_from_path's PIL-based
        # icon loading — those previously re-decoded and re-resized the
        # same icon file from disk via PIL on every single call, even for
        # the exact same (path, size) pair requested moments earlier by
        # the previous row/render. Keyed by whatever each caller finds
        # natural (path+size, or path+size+"grey"); persists across
        # renders (unlike _img_refs, which is deliberately cleared before
        # each one) so repeated selections of plants sharing common trait
        # values — the common case — hit this cache instead of re-hitting
        # disk and PIL every time.
        self._icon_pil_cache = {}
        self._all_ids, self._ids = [], []
        self.current_pid = None
        self._pods_pid = None
        self._saved_preview_pid = None
        self.preview_pid = None  # preview of an ancestor without switching selection
        # Icon scales (1 = native size)
        _u = 1 if _UI_SCALE >= 0.999 else float(_UI_SCALE)
        self.SCALE_NODE = _u
        self.SCALE_TRAIT = _u
        self.SCALE_SIB = _u
        # Vertical spacing scale for tree (1.0 = default)
        self.SPACING_SCALE_Y = 0.75
        # Visual style
        self.NODE_OUTER_W = 2
        self.LINK_W = 3
        self.NODE_LABEL_DX = _tsc(40)
        self.NODE_LABEL_FONT = ("Segoe UI", 12, "bold")
        self._seed_from_live()
        self._reload_ids()

        # Make sure geometry is fully laid out so canvas width/height are correct
        try:
            self.update_idletasks()
        except Exception:
            pass

        if default_pid is not None and str(default_pid) in [str(x) for x in self._ids]:
            idx = [str(x) for x in self._ids].index(str(default_pid))
            self.listbox.selection_set(idx); self.listbox.see(idx)
            self._render_pid(str(default_pid))
        elif self._ids:
            self.listbox.selection_set(0)
            self._render_pid(self._ids[0])
        else:
            self._clear_render()

    def _seed_from_live(self):
        self.app.seed_archive_from_live()

    def follow_plant(self, pid):
        """Another plant selected in the garden: shown in THIS window, in
        place (as a click in its own plant list does) — no new window, no
        new layout. While it follows the selection the window keeps its
        size and only grows where the new plant needs more room, so it
        stays calm. Returns False if the plant can't be shown here."""
        key = str(pid)
        try:
            ids = [str(x) for x in self._ids]
            if key not in ids:
                # a plant the list doesn't know yet (sown since it opened)
                self._seed_from_live()
                self._reload_ids()
                ids = [str(x) for x in self._ids]
            if key not in ids:
                return False
            if str(getattr(self, "current_pid", None)) == key:
                return True
            i = ids.index(key)
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(i)
            self.listbox.see(i)
            self._follow_until = time.time() + 1.5
            self._render_pid(self._ids[i])
            self._schedule_settle_resize()
            return True
        except Exception:
            return False

    def _reload_ids(self):
        self.listbox.delete(0, "end")
        self._all_ids.clear(); self._ids.clear()
        arch_plants = {}
        try:
            arch_plants = (self.app.archive or {}).get("plants", {}) if isinstance(
                getattr(self.app, "archive", {}), dict) else {}
        except Exception:
            arch_plants = {}
        # --- helpers for ancestry / lineage tree -------------------------
        EMPTY_PID = (None, "", -1)

        def _get_arch_snap(pid_val):
            """Return archive snapshot for a plant id (string/int), or None."""
            if pid_val in EMPTY_PID:
                return None
            key = str(pid_val)
            # direct key as string
            try:
                if key in arch_plants:
                    return arch_plants[key]
            except Exception:
                pass
            # try as int
            try:
                ikey = int(key)
                if ikey in arch_plants:
                    return arch_plants[ikey]
            except Exception:
                pass
            # fallback: string match on any key
            for k, v in arch_plants.items():
                try:
                    if str(k) == key:
                        return v
                except Exception:
                    continue
            return None

        def _genotype_string_from_snap(snap_obj):
            """Flatten genotype dict of a snapshot to 'A/a; I/I; ...'."""
            if snap_obj is None:
                return ""
            try:
                if isinstance(snap_obj, dict):
                    g = snap_obj.get("genotype")
                else:
                    g = getattr(snap_obj, "genotype", None)
            except Exception:
                g = None
            if not isinstance(g, dict):
                return ""

            loci = [loc for loc in g.keys() if not str(loc).startswith("_")]
            loci = sorted(loci, key=str)
            parts = []
            for loc in loci:
                try:
                    pair = g.get(loc, ("?", "?")) or ("?", "?")
                    a1 = pair[0] if len(pair) > 0 else "?"
                    a2 = pair[1] if len(pair) > 1 else "?"
                    parts.append(f"{a1}/{a2}")
                except Exception:
                    continue
            return "; ".join(parts)

        def _generation_from_snap(snap_obj):
            """Get generation string like 'F3' from snapshot."""
            if snap_obj is None:
                return ""
            if isinstance(snap_obj, dict):
                return snap_obj.get("generation", "")
            try:
                return getattr(snap_obj, "generation", "")
            except Exception:
                return ""

        def _build_lineage_chain(root_pid, max_depth=6):
            """
            Walk up ancestors starting from root_pid (current plant),
            following mother (if present) else father, up to max_depth.
            Returns a list of dicts; oldest ancestor first.
            """
            chain = []
            cur = root_pid
            depth = 0
            seen = set()
            while cur not in EMPTY_PID and depth < max_depth:
                if cur in seen:
                    break
                seen.add(cur)
                snap_obj = _get_arch_snap(cur)
                if not snap_obj:
                    break
                try:
                    m_id, f_id = self._parents_from_snapshot(snap_obj)
                except Exception:
                    m_id, f_id = (None, None)

                mother_snap = _get_arch_snap(m_id) if m_id not in EMPTY_PID else None
                father_snap = _get_arch_snap(f_id) if f_id not in EMPTY_PID else None

                node = {
                    "pid": cur,
                    "gen": _generation_from_snap(snap_obj),
                    "mother": m_id,
                    "father": f_id,
                    "geno": _genotype_string_from_snap(snap_obj),
                    "geno_m": _genotype_string_from_snap(mother_snap) if mother_snap else "",
                    "geno_f": _genotype_string_from_snap(father_snap) if father_snap else "",
                }
                chain.append(node)

                # go "up": prefer mother if available, else father
                nxt = m_id if m_id not in EMPTY_PID else f_id
                if nxt in EMPTY_PID or nxt == cur:
                    break
                cur = nxt
                depth += 1

            # collected from leaf → root, so reverse to oldest → leaf
            chain.reverse()
            return chain

        def _lineage_tree_lines(root_pid):
            """
            Produce a visually nicer ASCII mini-tree with alleles and cross info,
            ending at root_pid (this plant). If a node is a cross (♀ != ♂),
            show parental alleles directly under that node.
            """
            chain = _build_lineage_chain(root_pid)
            if not chain:
                return []

            lines_local = []
            indent = ""
            root_str = str(root_pid)

            for idx, node in enumerate(chain):
                pid_str = str(node["pid"])
                gen_str = node["gen"] or ""
                is_leaf = (pid_str == root_str)
                m_id = node["mother"]
                f_id = node["father"]

                # cross information
                cross_info = ""
                if m_id not in EMPTY_PID or f_id not in EMPTY_PID:
                    if m_id == f_id and m_id not in EMPTY_PID:
                        # selfing
                        if is_leaf:
                            cross_info = f"(this plant, selfed from plant {m_id})"
                        else:
                            cross_info = f"(selfed from plant {m_id})"
                    else:
                        # proper cross
                        cross_info = f"(♀{m_id} × ♂{f_id})"
                elif is_leaf:
                    cross_info = "(this plant)"

                # main line: first ancestor uses a bullet, children use connectors
                if idx == 0:
                    base = f"{indent}# {pid_str}"
                else:
                    base = f"{indent}└─ # {pid_str}"

                if gen_str:
                    base += f" [{gen_str}]"
                if cross_info:
                    base += f" {cross_info}"

                lines_local.append(base.rstrip())

                # own alleles
                if node["geno"]:
                    lines_local.append(f"{indent}   alleles: {node['geno']}")

                # if real cross (two distinct parents), show parental alleles
                have_cross = (
                    m_id not in EMPTY_PID
                    and f_id not in EMPTY_PID
                    and m_id != f_id
                )
                if have_cross:
                    if node["geno_m"]:
                        lines_local.append(
                            f"{indent}   ♀{m_id} alleles: {node['geno_m']}"
                        )
                    if node["geno_f"]:
                        lines_local.append(
                            f"{indent}   ♂{f_id} alleles: {node['geno_f']}"
                        )

                # connector downwards, except for last (leaf)
                if idx < len(chain) - 1:
                    lines_local.append(f"{indent}   │")
                    indent += "   "

            return lines_local

        ls_plants = {}
        try:
            ls_plants = (getattr(self.app, "lineage_store", {}) or {}).get("plants", {})
        except Exception:
            ls_plants = {}
        keys = set()
        for k in getattr(arch_plants, "keys", lambda: [])():
            keys.add(str(k))
        for k in getattr(ls_plants, "keys", lambda: [])():
            keys.add(str(k))
        def _key(k):
            try: return (0, int(k))
            except Exception: return (1, str(k))
        for ks in sorted(keys, key=_key):
            self._all_ids.append(ks); self._ids.append(ks)
            # a mutated plant (Curiosity Garden): \u2726 after its number
            _mk = ""
            try:
                if self._mark_tip(self._get_snap(ks)):
                    _mk = "  \u2726"
            except Exception:
                _mk = ""
            self.listbox.insert("end", f"Plant {ks}{_mk}")
        if not self._ids:
            self.listbox.insert("end", "(archive empty)")


    def _find_and_select(self):
        val = (self.find_entry.get() or "").strip()
        if not val:
            return
        target = None
        try:
            vi = int(val)
            if str(vi) in [str(x) for x in self._ids]:
                target = str(vi)
        except Exception:
            pass
        if target is None:
            for pid in self._ids:
                if str(pid) == val:
                    target = str(pid); break
        if target is None:
            return
        idx = [str(x) for x in self._ids].index(str(target))
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(idx); self.listbox.see(idx)
        self._render_pid(target)

    def _on_select(self, event=None):
        sel = self.listbox.curselection()
        if not sel: return
        idx = sel[0]
        if 0 <= idx < len(self._ids):
            self._render_pid(self._ids[idx])

    def _get_snap(self, pid):
        # Archive + lineage_store aware; robust id matching
        if pid is None:
            return None
        key = str(pid)
        app = getattr(self, "app", None)
        try:
            arch = getattr(app, "archive", {}) or {}
            plants = arch.get("plants", {}) if isinstance(arch, dict) else {}
            if key in plants: 
                return plants[key]
            for k, v in plants.items():
                try:
                    if str(k) == key: return v
                except Exception:
                    continue
        except Exception:
            pass
        try:
            ls = getattr(app, "lineage_store", {}) or {}
            plants = ls.get("plants", {})
            if key in plants:
                return plants[key]
            for k, v in plants.items():
                try:
                    if str(k) == key: return v
                except Exception:
                    continue
        except Exception:
            pass
        try:
            if hasattr(app, "_archive_get_ultra"):
                return app._archive_get_ultra(key)
        except Exception:
            pass
        try:
            if hasattr(app, "_archive_get"):
                return app._archive_get(key)
        except Exception:
            pass
        return None

    def _clear_render(self):
        self.lbl_left_title.config(text="—")
        self.lbl_left_parents.config(text="")
        pass  # parents_right removed
        for w in self.traits_container.winfo_children(): w.destroy()
        for w in self.pods_row.winfo_children(): w.destroy()
        for w in self.pods_nav_frame.winfo_children(): w.destroy()
        self.canvas.delete("all")
        self.canvas.create_text(20, 20, anchor="nw", text="Archive-only canvas (waiting for selection)", fill=self.MUTED, font=("Segoe UI", 12))

    def _parents_from_snapshot(self, snap):
        """Return (mother_id, father_id) by scanning common cross/emasculation keys, including nested dicts."""
        if not isinstance(snap, dict):
            return (getattr(snap, "mother_id", None), getattr(snap, "father_id", None))

        MOTHER_KEYS = [
            "mother_id","mother","maternal_id","mom_id",
            "female_parent","female_id","dam_id",
            "seed_parent_id","seed_parent","maternal_pid","female",
        ]
        FATHER_KEYS = [
            "father_id","father","paternal_id","dad_id",
            "male_parent","male_id","sire_id",
            "pollen_donor_id","pollen_source_id","pollen_parent_id","pollinator_id",
            "pollen_donor","pollen_source","pollen",
        ]
        NESTED = ["pollination","cross","cross_info","seed_source","source_pod","source_cross","repro","reproduction"]

        def pick(dct, keys):
            for k in keys:
                if isinstance(dct, dict) and k in dct and dct[k] not in (None, "", -1):
                    return dct[k]
            return None

        mid = pick(snap, MOTHER_KEYS)
        fid = pick(snap, FATHER_KEYS)
        if mid is None or fid is None:
            for nk in NESTED:
                nd = snap.get(nk)
                if isinstance(nd, dict):
                    if mid is None: mid = pick(nd, MOTHER_KEYS)
                    if fid is None: fid = pick(nd, FATHER_KEYS)
        return (mid, fid)

    def _archive_backfill_cross_parents(self):
        """Fill missing father_id/mother_id from alternate fields (flat + nested). Non-destructive if already set."""
        arch = getattr(self.app, "archive", {})
        plants = arch.get("plants", {})
        if not isinstance(plants, dict):
            return 0

        MOTHER_KEYS = ["mother_id","mother","maternal_id","mom_id","female_parent","female_id","dam_id","seed_parent_id","seed_parent","maternal_pid","female"]
        FATHER_KEYS = ["father_id","father","paternal_id","dad_id","male_parent","male_id","sire_id","pollen_donor_id","pollen_source_id","pollen_parent_id","pollinator_id","pollen_donor","pollen_source","pollen"]
        NESTED = ["pollination","cross","cross_info","seed_source","source_pod","source_cross","repro","reproduction"]

        def pick(dct, keys):
            for k in keys:
                if isinstance(dct, dict) and k in dct and dct[k] not in (None, "", -1):
                    return dct[k]
            return None

        changes = 0
        for pid, snap in plants.items():
            if not isinstance(snap, dict):
                continue
            if snap.get("father_id") in (None, "", -1):
                cand = pick(snap, FATHER_KEYS)
                if cand is None:
                    for nk in NESTED:
                        nd = snap.get(nk)
                        if isinstance(nd, dict):
                            cand = pick(nd, FATHER_KEYS)
                            if cand is not None: break
                if cand is not None:
                    snap["father_id"] = cand; changes += 1
            if snap.get("mother_id") in (None, "", -1):
                cand = pick(snap, MOTHER_KEYS)
                if cand is None:
                    for nk in NESTED:
                        nd = snap.get(nk)
                        if isinstance(nd, dict):
                            cand = pick(nd, MOTHER_KEYS)
                            if cand is not None: break
                if cand is not None:
                    snap["mother_id"] = cand; changes += 1
        return changes

    def _export_selected_traits(self):
        """»Export Plant«: the selected plant as an interactive HTML page
        (plant_export.py), saved where the player chooses and opened in
        the browser. The page also carries the plant for »Import Plant«."""

        # Determine selection (fallback to currently rendered plant)
        pid = None
        try:
            sel = self.listbox.curselection()
        except Exception:
            sel = ()

        if sel:
            idx = sel[0]
            try:
                if 0 <= idx < len(self._ids):
                    pid = self._ids[idx]
            except Exception:
                pid = None

        # Fallback: use currently rendered plant id
        if pid is None:
            pid = getattr(self, "current_pid", None)

        if pid in (None, "", -1):
            try:
                messagebox.showinfo("Export traits", "Please select a plant in the list first.")
            except Exception:
                pass
            return

        snap = self._get_snap(pid)
        if not snap:
            # sync live plants into archive first (catches the most recently bred plant)
            try:
                app_ref = getattr(self, "app", None)
                if app_ref and hasattr(app_ref, "_seed_archive_safe"):
                    app_ref._seed_archive_safe()
            except Exception:
                pass
            snap = self._get_snap(pid)
        if not snap:
            try:
                messagebox.showerror("Export traits", f"No archive snapshot found for plant {pid}.")
            except Exception:
                pass
            return

        # The plant as an interactive HTML page (plant_export.py): tabs for
        # the traits, family tree, pods, offspring, genotype, chromosome map
        # and life story — and the plant itself, to import as a seed.
        try:
            import plant_export as _pe
            page, fname = _pe.build(self.app, pid)
        except Exception as e:
            import logging
            logging.error("Plant export failed", exc_info=True)
            try:
                messagebox.showerror("Export Plant", f"The plant could not be exported:\n{e}")
            except Exception:
                pass
            return
        try:
            os.makedirs(EXPORT_DIR, exist_ok=True)
        except Exception:
            pass
        try:
            from tkinter import filedialog as _fd
            out_path = _fd.asksaveasfilename(
                parent=self.winfo_toplevel(), title="Export Plant", initialdir=EXPORT_DIR,
                initialfile=fname, defaultextension=".html",
                filetypes=[("Plant page", "*.html")])
        except Exception:
            out_path = os.path.join(EXPORT_DIR, fname)
        if not out_path:
            return
        try:
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(page)
        except Exception as e:
            try:
                messagebox.showerror("Export Plant", f"Failed to write the file:\n{e}")
            except Exception:
                pass
            return
        try:
            self.app._toast(f"Plant {pid} exported: {os.path.basename(out_path)}", level="info")
        except Exception:
            pass
        # (the page is not opened: the player stays in the garden and can
        # open the file later from the Exports folder)

    def _build_layers_archive(self, root):

        plants = {}
        try:
            arch = getattr(self.app, "archive", {})
            plants = arch.get("plants", {})
            if not isinstance(plants, dict):
                plants = {}
        except Exception:
            plants = {}

        def get_snap(pid):
            if str(pid) in plants:
                return plants[str(pid)]
            try:
                return plants.get(int(str(pid)))
            except Exception:
                return None

        def parents(pid):
            s = get_snap(pid)
            return self._parents_from_snapshot(s or {})

        def generation(pid):
            s = get_snap(pid) or {}
            if isinstance(s, dict):
                return s.get("generation", "F?")
            return getattr(s, "generation", "F?")

        def _parse_F(s):
            try:
                s = str(s or "")
                if s.startswith("F") and s[1:].isdigit():
                    return int(s[1:])
            except Exception:
                pass
            return None

        # ── Step 1: BFS upward to collect all ancestor nodes ─────────────────
        # Each node is visited at most once; parent_map stores its parents.
        to_visit = [str(root)]
        visited   = {str(root)}
        parent_map = {}   # pid_str → (m_str | None, f_str | None)
        while to_visit:
            pid = to_visit.pop(0)
            m, f = parents(pid)
            m_s = str(m) if m is not None and get_snap(str(m)) is not None else None
            f_s = str(f) if f is not None and get_snap(str(f)) is not None else None
            parent_map[pid] = (m_s, f_s)
            for par in (m_s, f_s):
                if par is not None and par not in visited:
                    visited.add(par)
                    to_visit.append(par)

        # ── Step 2: Assign each node to a unique display row ─────────────────
        # Primary key: actual generation number Fn (higher n → lower in tree).
        # Fallback for unknown generation: structural depth from root.
        g0 = _parse_F(generation(str(root)))

        struct_depth = {str(root): 0}
        queue = [str(root)]
        while queue:
            pid = queue.pop(0)
            for par in parent_map.get(pid, (None, None)):
                if par is not None and par not in struct_depth:
                    struct_depth[par] = struct_depth[pid] + 1
                    queue.append(par)

        # display_row: larger value = higher in tree (older ancestor)
        node_row = {}
        for pid_s in visited:
            gn = _parse_F(generation(pid_s))
            if gn is not None and g0 is not None:
                node_row[pid_s] = g0 - gn           # e.g. F0 plant → g0-0 = g0 (top)
            elif gn is not None:
                node_row[pid_s] = gn                 # no g0 fallback
            else:
                node_row[pid_s] = struct_depth.get(pid_s, 0)

        # ── Step 3: Ensure every parent is strictly above its child ──────────
        # Iteratively push parents one row higher if they sit at or below a child.
        # This handles same-generation parent-child (e.g. #386 F4 → #444 F4).
        changed = True
        MAX_ITER = len(visited) + 2
        iters    = 0
        while changed and iters < MAX_ITER:
            changed = False
            iters  += 1
            for pid_s in list(visited):
                child_row = node_row[pid_s]
                for par in parent_map.get(pid_s, (None, None)):
                    if par is not None and node_row.get(par, 0) <= child_row:
                        node_row[par] = child_row + 1
                        changed = True

        # ── Step 4: Group nodes into rows, sort top-down ─────────────────────
        rows = {}
        for pid_s, rn in node_row.items():
            rows.setdefault(rn, []).append(pid_s)

        layers = []
        for rn in sorted(rows.keys(), reverse=True):   # largest row → oldest ancestor → top
            row = rows[rn]
            # Label from actual generation of nodes in this row
            label = None
            for p in row:
                gn = _parse_F(generation(p))
                if gn is not None:
                    label = f"F{gn}"
                    break
            if label is None:
                # Fallback: derive from root's generation and offset
                if g0 is not None:
                    offset = g0 - rn
                    label  = f"F{max(0, offset)}" if offset >= 0 else "F0"
                else:
                    label = "F?"
            # Sort nodes within a row by their plant id for a stable left-to-right order
            row_sorted = sorted(row, key=lambda s: (int(s) if s.isdigit() else float("inf"), s))
            layers.append((label, row_sorted))

        # Root always last (bottom of tree)
        if str(root) not in {p for _, row in layers for p in row}:
            layers.append((f"F{g0}" if g0 is not None else "F?", [str(root)]))

        return layers

    # ── What the player has discovered ──────────────────────────────────────
    @staticmethod
    def _norm_trait_key(key):
        k = str(key or "").strip().lower().replace(" ", "_")
        return {"flowers": "flower_color", "flower": "flower_color",
                "height": "plant_height"}.get(k, k)

    def _live_revealed_map(self):
        """{plant id: revealed_traits} for plants still on the plots — newer
        than the archive copy. Cached for half a second."""
        import time as _time
        now = _time.monotonic()
        cache = getattr(self, "_live_rev_cache", None)
        if cache and now - cache[0] < 0.5:
            return cache[1]
        m = {}
        try:
            try:
                tiles = self.app._all_plot_tiles()      # (every garden, not only the one shown)
            except Exception:
                tiles = getattr(self.app, "tiles", []) or []
            for t in tiles:
                pl = getattr(t, "plant", None)
                rt = getattr(pl, "revealed_traits", None) if pl is not None else None
                if isinstance(rt, dict):
                    m[str(getattr(pl, "id", ""))] = rt
        except Exception:
            pass
        self._live_rev_cache = (now, m)
        return m

    def _trait_hidden(self, snap, key):
        """True if the player has not yet discovered `key` on this plant.
        Seed colour/shape (the planted pea) are always known; everything is
        known once the genotype was revealed; snapshots without discovery
        records (old saves, made-up examples) count as fully known."""
        key = self._norm_trait_key(key)
        if key in SEED_TRAITS or snap is None:
            return False
        if getattr(self.app, "_genotype_revealed", False):
            return False
        if isinstance(snap, dict):
            if snap.get("_unsown"):
                return True
            pid, rt = snap.get("id"), snap.get("revealed_traits")
        else:
            pid, rt = getattr(snap, "id", None), getattr(snap, "revealed_traits", None)
        live = self._live_revealed_map().get(str(pid)) if pid is not None else None
        if live is not None:
            rt = live
        if not isinstance(rt, dict):
            return False
        return key not in rt

    def _visible_traits(self, snap):
        """The snapshot's traits without the undiscovered ones."""
        try:
            traits = (snap.get("traits") if isinstance(snap, dict)
                      else getattr(snap, "traits", None)) or {}
        except Exception:
            traits = {}
        return {k: v for k, v in traits.items() if not self._trait_hidden(snap, k)}

    def _unsown_seed_snaps(self, mid, fid, planted, any_donor=False):
        """Harvested seeds of the cross mid × fid that were not sown, as
        small snapshots {id, traits (seed colour/shape), source_pod_index,
        _unsown}. Pod contents come from app.archive["pod_seeds"]; sown
        seeds are matched against `planted` (same pod, same seed look)."""
        from collections import Counter as _C, defaultdict as _dd
        try:
            store = (getattr(self.app, "archive", {}) or {}).get("pod_seeds") or {}
        except Exception:
            store = {}
        if not store or mid in (None, "", -1):
            return []
        fid = mid if fid in (None, "", -1) else fid
        selfed = str(mid) == str(fid)
        if any_donor:                       # (a plant's own pods, whatever pollen)
            selfed = True

        def _n(v):
            return str(v or "").strip().lower()

        by_pod = _dd(list)
        bearers = [(mid, fid)] if selfed else [(mid, fid), (fid, mid)]
        for bearer, other in bearers:
            for r in store.get(str(bearer)) or []:
                d = r.get("donor")
                ok = any_donor or \
                     (selfed and (d in (None, "") or str(d) == str(bearer))) or \
                     (not selfed and d not in (None, "") and str(d) == str(other))
                if ok:
                    by_pod[str(r.get("pod"))].append(r)
        if not by_pod:
            return []
        sown = _dd(_C)
        for sn in planted or []:
            try:
                t = (sn.get("traits") if isinstance(sn, dict) else getattr(sn, "traits", None)) or {}
                pidx = sn.get("source_pod_index") if isinstance(sn, dict) else getattr(sn, "source_pod_index", None)
                sown[str(pidx)][(_n(t.get("seed_color")), _n(t.get("seed_shape")))] += 1
            except Exception:
                pass
        out = []
        for pod, recs in by_pod.items():
            left = sown.get(pod, _C())
            for r in recs:
                k = (_n(r.get("seed_color")), _n(r.get("seed_shape")))
                if left.get(k, 0) > 0:
                    left[k] -= 1
                    continue
                out.append({"id": f"seed {r.get('id')}", "_unsown": True,
                            "source_pod_index": r.get("pod"),
                            "mother_id": mid, "father_id": fid,
                            "traits": {"seed_color": r.get("seed_color"),
                                       "seed_shape": r.get("seed_shape")}})
        return out

    def _inline(self, parent, parts, font, fg, bg, click=None, padx=0, pady=0):
        """A line of text with plant numbers shown as the plant-number icon
        and the number: parts are strings and ("id", n) items. With `click`
        it is a flat button (the whole line reacts)."""
        row = tk.Frame(parent, bg=bg, padx=padx, pady=pady,
                       cursor=("hand2" if click else ""))
        try:
            import plant_id as _pidm
            ph = _pidm.photo(row, 16)
        except Exception:
            ph = None
        widgets = [row]
        for part in parts:
            if isinstance(part, tuple) and part and part[0] == "id":
                if ph is not None:
                    il = tk.Label(row, image=ph, bg=bg, bd=0, padx=0)
                    il.image = ph
                    il.pack(side="left")
                    widgets.append(il)
                    t = str(part[1])
                else:
                    t = f"plant {part[1]}"
            else:
                t = str(part)
            if t:
                lb = tk.Label(row, text=t, bg=bg, fg=fg, font=font, bd=0, padx=0)
                lb.pack(side="left")
                widgets.append(lb)
        if click:
            for w in widgets:
                w.bind("<Button-1>", lambda e: click())
        return row

    def _update_pods_caption(self, pid, sel, mid, fid, pods, own):
        """Above the pods: whose pods they are, and the switch between the
        pods the plant grew from and the pods it bore itself. Plant numbers
        with the plant-number icon (plant_id.py)."""
        cap = getattr(self, "_pods_caption", None)
        if cap is None:
            return
        for w in cap.winfo_children():
            w.destroy()

        def g(s_, k):
            return s_.get(k) if isinstance(s_, dict) else getattr(s_, k, None)
        n = sum(len(v) for v in (pods or {}).values())
        P = ("id", pid)
        if own:
            parts = ([P, f"'s own harvest: the {n} pea{'s' if n != 1 else ''} it bore "
                         "(harvested, sown or not)."] if n else [P, "'s own harvest."])
            if self._family_only() and n:
                parts = [P, f"'s own pod, selfed: {n} peas (its line, tested)."]
            btn_parts, target = ["\u25c0  Back to the pods ", P, " grew from"], None
        else:
            m, f = g(sel, "mother_id"), g(sel, "father_id")
            if getattr(self, "_starter_pod", False) or m in (None, "", -1):
                parts = [P, " is a starting plant: nobody knows the pod it came from."]
            else:
                src = ([" (selfed)"] if f in (None, "", -1) or str(f) == str(m)
                       else [" (pollen from ", ("id", f), ")"])
                sibs = max(0, n - 1)
                parts = (["Pods of ", ("id", m)] + src +
                         [": ", P, f" and its {sibs} sibling{'s' if sibs != 1 else ''} "
                                   "grew from these."])
            has_own = False
            try:
                store = (getattr(self.app, "archive", {}) or {}).get("pod_seeds") or {}
                has_own = bool(store.get(str(pid)))
            except Exception:
                pass
            if not has_own:
                plants = (getattr(self.app, "archive", {}) or {}).get("plants", {}) or {}
                if self._family_only():
                    # (Plant Roulette: only a starting plant's own selfed pod)
                    has_own = any(str(g(c_, "mother_id")) == str(pid)
                                  and str(g(c_, "father_id")) == str(pid)
                                  for c_ in plants.values())
                else:
                    has_own = any(str(g(c_, "mother_id")) == str(pid) for c_ in plants.values())
            btn_parts, target = ((["Show ", P, "'s own harvest  \u25b6"], str(pid)) if has_own
                                 else (None, None))
        self._inline(cap, parts, ("Segoe UI", 11), self.FG, self.PANEL).pack(side="left", anchor="w")
        # the switch sits in the row below, beside Minimize (room enough there)
        old = getattr(self, "_pods_own_btn", None)
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass
            self._pods_own_btn = None
        if btn_parts and getattr(self, "_pods_head", None) is not None:
            def _go(t=target):
                self._pods_own = t
                self._pods_page = 0
                self._render_siblings(pid)
            self._pods_own_btn = self._inline(self._pods_head, btn_parts,
                                              ("Segoe UI", 11, "bold"), self.FG, "#d9e6c3",
                                              click=_go, padx=10, pady=1)
            self._pods_own_btn.pack(side="left", padx=(10, 0))

    OWN_BAG_COLS = 12

    def _render_own_bag(self, pid, pods, tkey, frame, val, _norm, _lookup_trait,
                        unsown_total=0):
        """A plant's own harvest in the Pod Seeds view: a seed bag (all
        green, all yellow or mixed, from the peas' colour), the total
        below it, every pea as a small icon of the chosen trait in neat
        rows (sorted by form), and the ratio box."""
        from collections import Counter
        snaps = [sn for lst in (pods or {}).values() for _c, sn in lst]
        n = len(snaps)
        cnt = Counter(val(sn) for sn in snaps)
        colours = {_norm(_lookup_trait(sn, "seed_color")) for sn in snaps}
        colours &= {"green", "yellow"}
        kind = (colours.pop() if len(colours) == 1 else "mixed") if colours else "mixed"
        row = tk.Frame(frame, bg=self.PANEL)
        row.pack(side="left", anchor="n", padx=(10, 0), pady=8)
        # the bag, its total below
        bag_col = tk.Frame(row, bg=self.PANEL)
        bag_col.pack(side="left", anchor="n", padx=(0, 14))
        img = None
        try:
            img = self.app._seed_bag_image(kind, f"own-{pid}", height=_tsc(92))
        except Exception:
            img = None
        if img is not None:
            lb = tk.Label(bag_col, image=img, bg=self.PANEL)
            lb.image = img
            lb.pack(anchor="center")
        _seedish = tkey in ("seed_color", "seed_shape")
        tk.Label(bag_col, text=(f"{n} pea{'s' if n != 1 else ''}" if _seedish else
                                f"{n} sown"), bg=self.PANEL, fg=self.FG,
                 font=("Segoe UI", 13, "bold")).pack(anchor="center", pady=(4, 0))
        npods = len([k for k in (pods or {}) if k is not None]) or len(pods or {})
        tk.Label(bag_col, text=f"from {npods} pod{'s' if npods != 1 else ''}",
                 bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 11)
                 ).pack(anchor="center")
        # the peas, one small icon each, grouped by form
        card = tk.Frame(row, bg=self.CARD, highlightthickness=1,
                        highlightbackground="#d8ccb0", padx=10, pady=8)
        card.pack(side="left", anchor="n")
        order = sorted(cnt.items(), key=lambda kv: (kv[0] == "?", -kv[1], str(kv[0])))
        px = _tsc(24)
        cols = self.OWN_BAG_COLS
        for form, c in order:
            grp = tk.Frame(card, bg=self.CARD)
            grp.pack(anchor="w", pady=(0, 6))
            sample = next((sn for sn in snaps if val(sn) == form), None)
            im = None
            try:
                im = (self._icon_for_snap(tkey, sample, target_px=px) if sample is not None
                      else None)
            except Exception:
                im = None
            if im is None and form == "?":
                im = self._unknown_icon(px)
            hdr = tk.Label(grp, text=f"{c} {form if form != '?' else 'not yet known'}",
                           bg=self.CARD, fg=self.MUTED, font=("Segoe UI", 10, "bold"))
            hdr.grid(row=0, column=0, columnspan=cols, sticky="w")
            _form_snaps = [sn for sn in snaps if val(sn) == form]
            for i in range(c):
                l_ = tk.Label(grp, image=im, bg=self.CARD, bd=0) if im is not None else \
                    tk.Label(grp, text="\u2022", bg=self.CARD)
                if im is not None:
                    l_.image = im
                _pad = self._mark_pad(px)
                l_.grid(row=1 + i // cols, column=i % cols, padx=(1, 1 + _pad), pady=1)
                # a mutated pea: \u2726 beside its corner
                _mtip = self._mark_tip(_form_snaps[i], tkey) if i < len(_form_snaps) else None
                if _mtip:
                    try:
                        import curiosity as _cu
                        _cu.tk_mark(grp, _mtip, bg=self.CARD, size=8).place(
                            in_=l_, relx=1.0, rely=0.5, x=1, anchor="w")
                    except Exception:
                        pass
        # the ratio, as everywhere in the TIE
        ratio_inline = tk.Frame(row, bg=self.PANEL)
        ratio_inline.pack(side="left", anchor="n", padx=(16, 10))
        unknown = cnt.pop("?", 0)
        ordered = sorted(cnt.items(), key=lambda kv: (-kv[1], str(kv[0])))
        notes = []
        if unsown_total and tkey not in ("seed_color", "seed_shape"):
            notes.append(f"{unsown_total} not sown yet: their {tkey.replace('_', ' ')} is "
                         "not known.")
        try:
            self._render_ratio_box(ratio_inline, tkey, ordered, sum(cnt.values()), [],
                                   compact=True, unknown=unknown, notes=notes, plants=snaps)
        except Exception:
            pass
        frame._ratio_inline = ratio_inline
        try:
            frame.update_idletasks()
            self._pods_content_w = min(row.winfo_reqwidth() + 60, 5 * 190 + 260)
            self._pods_content_h = row.winfo_reqheight() + 120
            self.pods_scroll_canvas.configure(height=max(row.winfo_reqheight() + 40,
                                                         self.pods_scroll_canvas.winfo_height()))
        except Exception:
            pass

    def _unknown_icon(self, px, h=None):
        """A grey "?" picture, px wide and h (default px) tall — the size of
        the icon it stands in for — with the "?" itself centred (cached)."""
        px = max(12, int(px or 40))
        h = max(12, int(h or px))
        cache = self.__dict__.setdefault("_unknown_icon_cache", {})
        if (px, h) in cache:
            return cache[(px, h)]
        im = None
        try:
            from PIL import Image as _I, ImageDraw as _D, ImageFont as _F, ImageTk as _T
            img = _I.new("RGBA", (px, h), (0, 0, 0, 0))
            d = _D.Draw(img)
            fsz = int(min(px, h) * 0.72)
            font = None
            for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf",
                         "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                         "/Library/Fonts/Arial Bold.ttf",
                         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
                try:
                    font = _F.truetype(name, fsz)
                    break
                except Exception:
                    continue
            if font is None:
                try:
                    font = _F.load_default(size=fsz)
                except Exception:
                    font = _F.load_default()
            # centre the glyph's own ink box (anchor "mm" sits it a little high)
            try:
                bx0, by0, bx1, by1 = d.textbbox((0, 0), "?", font=font)
                d.text(((px - (bx1 - bx0)) / 2 - bx0, (h - (by1 - by0)) / 2 - by0), "?",
                       fill=(136, 128, 112, 255), font=font)
            except Exception:
                d.text((px / 2, h / 2), "?", fill=(136, 128, 112, 255), font=font, anchor="mm")
            im = _T.PhotoImage(img)
        except Exception:
            im = None
        cache[(px, h)] = im
        return im

    def _alleles_for(self, snap, key):
        """[(a1, a2), ...] for the trait's gene(s), or [] if unknown."""
        key = self._norm_trait_key(key)
        try:
            geno = (snap.get("genotype") if isinstance(snap, dict)
                    else getattr(snap, "genotype", None)) or {}
        except Exception:
            geno = {}
        if not geno and snap is not None:
            # archive copy without genotype: ask the plant on the plot
            try:
                pid = snap.get("id") if isinstance(snap, dict) else getattr(snap, "id", None)
                live = next((t.plant for t in getattr(self.app, "tiles", []) or []
                             if getattr(t, "plant", None) is not None
                             and str(getattr(t.plant, "id", "")) == str(pid)), None)
                geno = (getattr(live, "genotype", None) or {}) if live is not None else {}
            except Exception:
                geno = {}
        out = []
        for loc in TRAIT_LOCI.get(key, ()):
            pair = geno.get(loc) if isinstance(geno, dict) else None
            if pair and len(pair) >= 2:
                out.append((str(pair[0]), str(pair[1])))
        return out


    def _icon_for_snap(self, trait_key, snap, sx=3, sy=3, target_px=None):
        """Trait picture — a "?" while the trait is still undiscovered."""
        try:
            hidden = self._trait_hidden(snap, trait_key)
        except Exception:
            hidden = False
        if not hidden:
            return self._icon_for_snap_raw(trait_key, snap, sx, sy, target_px)
        px, ph = target_px, target_px
        if not px:
            k = self._norm_trait_key(trait_key)
            sample = {"flower_color": "purple", "plant_height": "tall",
                      "pod_color": "green", "pod_shape": "inflated",
                      "flower_position": "axial"}.get(k, "purple")
            ref = self._icon_for_snap_raw(trait_key, {"traits": {k: sample}}, sx, sy, None)
            try:
                px, ph = (ref.width(), ref.height()) if ref is not None else (0, 0)
            except Exception:
                px = ph = 0
            px = px or int(48 * float(sx or 1))
            ph = ph or px
        return self._unknown_icon(px, ph)

    def _pil_scaled(self, path, sx=1, sy=1):
        """Like safe_image_scaled (an int shrinks by that factor, a float
        scales by it) but resized smoothly with PIL instead of Tk's
        pixel-dropping zoom/subsample, which gave jagged edges."""
        key = ("smooth", path, sx, sy)
        cache = self.__dict__.setdefault("_icon_pil_cache", {})
        if key in cache:
            return cache[key]
        im = None
        try:
            from PIL import Image as _PILImg, ImageTk as _PILTk
            fx = (1.0 / sx) if isinstance(sx, int) and sx else float(sx or 1)
            fy = (1.0 / sy) if isinstance(sy, int) and sy else float(sy or 1)
            pil = _PILImg.open(path).convert("RGBA")
            if (fx, fy) != (1.0, 1.0):
                pil = pil.resize((max(1, round(pil.size[0] * fx)),
                                  max(1, round(pil.size[1] * fy))), _PILImg.LANCZOS)
            im = _PILTk.PhotoImage(pil)
        except Exception:
            try:
                im = safe_image_scaled(path, sx, sy)
            except Exception:
                im = None
        if im is not None:
            cache[key] = im
        return im

    def _icon_for_snap_raw(self, trait_key, snap, sx=3, sy=3, target_px=None):
        """
        Return a tk/PIL PhotoImage for the given trait.
        When target_px is set, ALL icons are loaded via PIL and resized to
        exactly target_px × target_px — giving consistent sizes across all
        trait types regardless of the native icon dimensions.
        """
        def _pil_load(path, px):
            """Load any icon via PIL and resize to px × px — cached by
            (path, px) on self._icon_pil_cache so repeated requests for
            the same icon reuse the same PhotoImage instead of re-
            decoding and re-resizing from disk every single time."""
            cache_key = ("pil", path, px)
            cached = self._icon_pil_cache.get(cache_key)
            if cached is not None:
                return cached
            try:
                from PIL import Image as _PILImg, ImageTk as _PILTk
                _pil = _PILImg.open(path).convert("RGBA")
                # fit inside px × px keeping the proportions, smooth edges
                if max(_pil.size) > px:
                    _pil.thumbnail((px, px), _PILImg.LANCZOS)
                elif max(_pil.size) < px:
                    _f = px / float(max(_pil.size))
                    _pil = _pil.resize((max(1, round(_pil.size[0] * _f)),
                                        max(1, round(_pil.size[1] * _f))), _PILImg.LANCZOS)
                # small pictures (the minimised pods) lose their outlines when
                # shrunk: sharpen the colours a little (not the edge's alpha)
                if px <= 40:
                    try:
                        from PIL import ImageFilter as _PILF
                        _a = _pil.getchannel("A")
                        _rgb = _pil.convert("RGB").filter(
                            _PILF.UnsharpMask(radius=0.7, percent=110, threshold=1))
                        _pil = _rgb.convert("RGBA")
                        _pil.putalpha(_a)
                    except Exception:
                        pass
                _sq = _PILImg.new("RGBA", (px, px), (0, 0, 0, 0))
                _sq.paste(_pil, ((px - _pil.size[0]) // 2, (px - _pil.size[1]) // 2), _pil)
                result = _PILTk.PhotoImage(_sq)
            except Exception:
                result = None
            if result is not None:
                self._icon_pil_cache[cache_key] = result
            return result

        try:
            traits = (snap.get("traits", {}) if isinstance(snap, dict) else getattr(snap, "traits", {}) or {})
            val = str(traits.get(trait_key, "")).strip().lower()
            
            # If traits are completely empty, try to derive from genotype
            if not traits or not any(traits.values()):
                try:
                    genotype = snap.get("genotype", {}) if isinstance(snap, dict) else getattr(snap, "genotype", {})
                    if genotype and trait_key in ("flowers", "flower", "flower_color"):
                        # Derive flower color from A locus
                        a_alleles = genotype.get("A", [])
                        if a_alleles and len(a_alleles) >= 2:
                            # If has at least one A allele → purple (dominant)
                            # If aa → white (recessive)
                            has_A = any(str(a).upper() == "A" for a in a_alleles)
                            val = "purple" if has_A else "white"
                            traits = {"flower_color": val}  # Update traits for fallthrough
                except Exception:
                    pass

            # Flowers: if the requested trait is color (or generic "flowers"), use color-only icon
            if trait_key in ("flowers", "flower", "flower_color"):
                col = str(traits.get("flower_color", val)).lower()
                try:
                    p = trait_icon_path("flower_color", col)
                except Exception:
                    p = ""
                if p:
                    if target_px:
                        im = _pil_load(p, target_px)
                    else:
                        im = self._pil_scaled(p, sx, sy)
                    if im is not None:
                        return im

            # Flower position: only when explicitly requested
            if trait_key in ("flower_position",):
                pos = str(traits.get("flower_position", val)).lower()
                col = str(traits.get("flower_color", "")).lower()
                _fp_candidates = []
                for _col in ([col] if col else []) + ["purple", "white"]:
                    try:
                        _fp_candidates.append(flower_icon_path_hi(pos, _col))
                    except Exception:
                        pass
                    try:
                        _fp_candidates.append(flower_icon_path(pos, _col))
                    except Exception:
                        pass
                try:
                    _fp_candidates.append(trait_icon_path("flower_position", pos))
                except Exception:
                    pass
                for p in _fp_candidates:
                    if not p:
                        continue
                    px = target_px if target_px else max(1, int(round(64 * float(sx))))
                    im = _pil_load(p, px)
                    if im is not None:
                        return im

            # Combined pod color/shape when asked for either half of this
            # trait pair — "pod_color" used to fall through to the
            # generic, shape-agnostic lookup below instead, which always
            # returned some default-shape icon for that color regardless
            # of the plant's ACTUAL pod shape (e.g. showing an inflated
            # yellow pod for a plant that's actually constricted yellow,
            # even though a correctly-shaped constricted-yellow icon
            # exists) — correlating shape with color here for both keys
            # avoids that mismatch.
            if trait_key in ("pod_shape", "pod_color", "pod_color_shape", "pod"):
                c = str(traits.get("pod_color", "")).lower()
                s = str(traits.get("pod_shape", "")).lower()
                c = "green" if "green" in c else ("yellow" if "yellow" in c else c)
                s = "constricted" if "constrict" in s else ("inflated" if "inflate" in s else s)
                for _pc in ([c] if c else []) + ["green", "yellow"]:
                    try:
                        p = pod_shape_icon_path(s, _pc)
                    except Exception:
                        p = ""
                    if p:
                        px = target_px if target_px else max(1, int(round(64 * float(sx))))
                        im = _pil_load(p, px)
                        if im is not None:
                            return im

            # Generic trait icon
            try:
                p = trait_icon_path(trait_key, val)
            except Exception:
                p = ""
            if p:
                if target_px:
                    im = _pil_load(p, target_px)
                else:
                    im = self._pil_scaled(p, sx, sy)
                if im is not None:
                    return im

            # Height synonyms
            if trait_key in ("height","plant_height"):
                try:
                    p = trait_icon_path("plant_height", val or traits.get("plant_height",""))
                except Exception:
                    p = ""
                if p:
                    if target_px:
                        im = _pil_load(p, target_px)
                    else:
                        im = self._pil_scaled(p, sx, sy)
                    if im is not None:
                        return im
        except Exception:
            pass
        return None

    def _mark_tip(self, snap, trait=None):
        """The \u2726 tooltip of a mutated plant (Curiosity Garden), or None.
        With a trait: only the mutations of the parts that trait's picture
        shows (pod colour: the pods...)."""
        try:
            import curiosity as _cu
            parts = None
            if trait is not None:
                parts = _cu.TRAIT_PARTS.get(self._norm_trait_key(trait), set())
            return _cu.mark_tip(snap, revealed=_cu.revealed(self.app), parts=parts)
        except Exception:
            return None

    def _tree_marks(self, c, nodes, icon_key):
        """\u2726 after the number of each mutated plant in the lineage, for
        the trait shown (redrawn when the trait changes)."""
        try:
            c.delete("cmark")
        except Exception:
            pass
        try:
            import curiosity as _cu
        except Exception:
            return
        for pid_str, items in (nodes or {}).items():
            tip = self._mark_tip(self._get_snap(pid_str), icon_key)
            if not tip:
                continue
            try:
                x_ = items.get("label_x") or (items["center"][0] + 60)
                _cu.canvas_mark(c, x_, items["center"][1], tip, size=12, anchor="w",
                                tags=(f"node_{pid_str}", "node"))
            except Exception:
                pass

    def _mark_pad(self, px):
        """Room beside a pea's picture for its \u2726 (Curiosity Garden only)."""
        if not getattr(self.app, "_curiosity", False):
            return 0
        return 11 if px < 44 else 15

    def _title_mark(self, snap):
        """\u2726 after the plant's number in the title, for a mutated plant."""
        old = getattr(self, "_title_mark_lbl", None)
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass
            self._title_mark_lbl = None
        tip = self._mark_tip(snap)
        if not tip:
            return
        try:
            import curiosity as _cu
            lbl = _cu.tk_mark(self._title_box, tip, bg=self.BG, size=14)
            lbl.pack(side="left", padx=(4, 0), after=self.lbl_left_title)
            self._title_mark_lbl = lbl
        except Exception:
            pass

    def _render_preview(self, pid):
        """Preview an ancestor's details without switching the main selection or recalculating the tree root."""
        snap = self._get_snap(pid)
        if not snap:
            return
        self.preview_pid = str(pid)
        self._cross_pid = None
        def g(k, default=None): return snap.get(k, default) if isinstance(snap, dict) else getattr(snap, k, default)
        self._set_title_id(g('id', pid), g('generation', 'F?'))
        self._title_mark(snap)
        self.lbl_left_parents.config(text=f"Parents: ♀ {g('mother_id','?')}  |  ♂ {g('father_id','?')}")
        self._render_traits(snap)

        root_id = getattr(self, "current_pid", None)
        # Lineage is always visible — redraw it rooted at root_id (or preview)
        tgt = root_id if root_id is not None else pid
        self._draw_canvas_family(tgt)
        # Update the active right-side tab to the clicked node — was previously
        # only wired up for Pod Seeds, so clicking a lineage node while on
        # Punnett Square or Pooled Ratio left those tabs showing stale content
        # until you switched tabs (or picked from the list) to force a redraw.
        try:
            tab_idx = self._active_tab()
        except Exception:
            tab_idx = 0
        if tab_idx == 0:   # Pod Seeds
            self._render_siblings(g('id', pid))
        elif tab_idx == 1:  # Punnett Square
            self._render_cross_tab(g('id', pid))
        elif tab_idx == 2:  # Pooled Ratio
            self._render_ratio_tab(g('id', pid))
        elif tab_idx == 3:  # Inheritance
            self._render_diagram_tab(g('id', pid))

    # ── Smooth (anti-aliased) tree on Windows/Linux ─────────────────────────
    # Tk's canvas draws lines and circles without anti-aliasing there (macOS
    # does it itself), so the rings and connectors are drawn with PIL at 4×
    # size and scaled down instead.
    _SMOOTH_TREE = platform.system() != "Darwin"

    @staticmethod
    def _rgba(color):
        try:
            from PIL import ImageColor as _IC
            return _IC.getrgb(color) + ((255,) if len(_IC.getrgb(color)) == 3 else ())
        except Exception:
            return (0, 0, 0, 255)

    def _aa_node_image(self, outer, inner, ow, r1=None, r2=None):
        r1 = _tsc(28) if r1 is None else r1
        r2 = _tsc(24) if r2 is None else r2
        cache = self.__dict__.setdefault("_aa_node_cache", {})
        key = (outer, inner, ow, r1, r2)
        if key in cache:
            return cache[key]
        im = None
        try:
            from PIL import Image as _I, ImageDraw as _D, ImageTk as _T
            S = 4
            half = r1 + ow + 2
            size = 2 * half
            big = _I.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
            d = _D.Draw(big)
            c = size * S / 2.0
            R, W = r1 * S, ow * S
            d.ellipse((c - R - W / 2, c - R - W / 2, c + R + W / 2, c + R + W / 2),
                      fill=self._rgba(outer))
            # opaque inside, so the lineage lines run below the circle
            d.ellipse((c - R + W / 2, c - R + W / 2, c + R - W / 2, c + R - W / 2),
                      fill=self._rgba("#fbf7ee"))
            R2 = r2 * S
            d.ellipse((c - R2, c - R2, c + R2, c + R2), fill=self._rgba(inner))
            im = _T.PhotoImage(big.resize((size, size), _I.LANCZOS))
        except Exception:
            im = None
        cache[key] = im
        return im

    @staticmethod
    def _bezier_pts(x1, y1, x2, y2, ctrl, n=40):
        """Points of the vertical S-curve (cubic Bézier) from (x1, y1) down
        to (x2, y2): leaves and arrives vertically, `ctrl` below / above."""
        pts = []
        for i in range(n + 1):
            t = i / float(n)
            u = 1 - t
            bx = u ** 3 * x1 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x2
            by = (u ** 3 * y1 + 3 * u * u * t * (y1 + ctrl)
                  + 3 * u * t * t * (y2 - ctrl) + t ** 3 * y2)
            pts.append((bx, by))
        return pts

    @staticmethod
    def _tree_link_pts(x1, y1, x2, y2, n=14, gap=None, node_r=0):
        """A family-tree line from a parent (x1, y1) down to a child (x2, y2):
        straight down to halfway, across, and straight down again, with wide
        round corners. Straight down when the two are one above the other.
        gap (the distance between two generations): a line over more than
        one generation runs down on its own side and turns in only just
        above its child, so it doesn't cross the plants in between (nor
        seem to join one of them)."""
        import math as _m
        if abs(x2 - x1) < 1.5:
            return [(x1, y1), (x2, y2)]
        span = max(1.0, y2 - y1)
        ym = y1 + span * 0.5
        if gap and span > gap * 1.5:
            # straight down, then one symmetrical S (vertical at both ends,
            # nearly level in the middle) that meets the child's circle at
            # its top; from there down to its centre, hidden by the circle
            ys = y2 - gap * 0.9
            xe = x2
            ye = y2 - (node_r or 0)
            h = max(1.0, ye - ys)
            k = 0.9
            pts = [(x1, y1)]
            m_ = max(32, n * 3)
            for i in range(m_ + 1):
                t = i / float(m_)
                u = 1 - t
                bx = u ** 3 * x1 + 3 * u * u * t * x1 + 3 * u * t * t * xe + t ** 3 * xe
                by = (u ** 3 * ys + 3 * u * u * t * (ys + h * k)
                      + 3 * u * t * t * (ye - h * k) + t ** 3 * ye)
                pts.append((bx, by))
            pts.append((x2, y2))
            return pts
        sgn = 1 if x2 > x1 else -1
        r = max(4.0, min(span * 0.2, abs(x2 - x1) / 2.0, span * 0.5))
        pts = [(x1, y1), (x1, ym - r)]
        for i in range(n + 1):                      # down, turning across
            a = _m.pi / 2 * i / n
            pts.append((x1 + sgn * r * (1 - _m.cos(a)), ym - r + r * _m.sin(a)))
        pts.append((x2 - sgn * r, ym))
        for i in range(n + 1):                      # across, turning down
            a = _m.pi / 2 * i / n
            pts.append((x2 - sgn * r + sgn * r * _m.sin(a), ym + r * (1 - _m.cos(a))))
        pts.append((x2, y2))
        return pts

    def _aa_draw_curve(self, c, x1, y1, x2, y2, ctrl, color, width, tags, pts=None):
        """Vertical S-curve (cubic Bézier) from (x1, y1) down to (x2, y2) —
        or the given points — drawn smooth. Returns the canvas item or None."""
        try:
            from PIL import Image as _I, ImageDraw as _D, ImageTk as _T
            if pts is None:
                pts = self._bezier_pts(x1, y1, x2, y2, ctrl)
            m = width + 3
            ox = min(x1, x2) - m
            oy = min(y1, y2) - m
            w = int(abs(x2 - x1) + 2 * m) + 1
            h = int(abs(y2 - y1) + 2 * m) + 1
            S = 4
            big = _I.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
            d = _D.Draw(big)
            col = self._rgba(color)
            sp = [((px - ox) * S, (py - oy) * S) for px, py in pts]
            d.line(sp, fill=col, width=int(width * S), joint="curve")
            rr = width * S / 2.0
            for ex, ey in (sp[0], sp[-1]):
                d.ellipse((ex - rr, ey - rr, ex + rr, ey + rr), fill=col)
            im = _T.PhotoImage(big.resize((w, h), _I.LANCZOS))
            if not hasattr(c, "_aa_refs"):
                c._aa_refs = []
            c._aa_refs.append(im)
            return c.create_image(ox, oy, anchor="nw", image=im, tags=tags)
        except Exception:
            return None

    def _make_export_button(self, parent):
        """»Export Plant«: its name and a small picture (a sheet with an arrow
        leaving it), one button."""
        img = None
        try:
            from PIL import Image as _I, ImageDraw as _D
            k, px = 6, 22
            S = px * k
            im = _I.new("RGBA", (S, S), (0, 0, 0, 0))
            d = _D.Draw(im)
            ink = (59, 42, 26, 255)
            lw = int(1.9 * k)
            # the sheet (a folded corner)
            x0, y0, x1, y1 = 2.5 * k, 4.5 * k, 15.5 * k, 20 * k
            d.polygon([(x0, y0), (x1 - 4 * k, y0), (x1, y0 + 4 * k), (x1, y1), (x0, y1)],
                      fill=(255, 253, 246, 255), outline=ink, width=lw)
            d.line([(x1 - 4 * k, y0), (x1 - 4 * k, y0 + 4 * k), (x1, y0 + 4 * k)], fill=ink,
                   width=lw)
            for yy in (11 * k, 14 * k, 17 * k):
                d.line([(x0 + 2.5 * k, yy), (x0 + 7 * k, yy)], fill=(150, 130, 100, 255),
                       width=int(1.3 * k))
            # the arrow, out to the upper right
            green = (110, 140, 50, 255)
            d.line([(9.5 * k, 13 * k), (19 * k, 3.5 * k)], fill=green, width=int(2.4 * k))
            d.polygon([(20.5 * k, 2 * k), (13 * k, 2.6 * k), (19.9 * k, 9.5 * k)], fill=green)
            im = im.resize((px, px), _I.LANCZOS)
            img = _PILImageTk.PhotoImage(im)
        except Exception:
            img = None
        # »Export Plant«, then the picture: one button (both clickable)
        box = tk.Frame(parent, bg=self.BG, cursor="hand2", padx=4, pady=2)
        words = tk.Label(box, text="Export Plant", bg=self.BG, fg=self.FG, cursor="hand2",
                         font=("Segoe UI", 11, "bold"))
        words.pack(side="left", padx=(0, 4))
        if img is not None:
            pic = tk.Label(box, image=img, bg=self.BG, cursor="hand2")
            pic.image = img
        else:
            pic = tk.Label(box, text="\u2b08", bg=self.BG, fg=self.FG, cursor="hand2",
                           font=("Segoe UI", 14))
        pic.pack(side="left")

        def _hover(on):
            for w_ in (box, words, pic):
                try:
                    w_.configure(bg=self.CARD if on else self.BG)
                except Exception:
                    pass

        def _inside(e):
            try:
                w_ = box.winfo_containing(e.x_root, e.y_root)
                while w_ is not None:
                    if w_ is box:
                        return True
                    w_ = w_.master
            except Exception:
                pass
            return False
        for w_ in (box, words, pic):
            w_.bind("<Button-1>", lambda e: self._export_selected_traits())
            w_.bind("<Enter>", lambda e: _hover(True), add="+")
            w_.bind("<Leave>", lambda e: (None if _inside(e) else _hover(False)), add="+")
        return box

    def _sync_allele_toggle(self):
        """Show the "Show alleles" switch once the genotype is revealed."""
        try:
            cb = getattr(self, "_alleles_cb", None)
            if cb is None:
                return
            revealed = bool(getattr(self.app, "_genotype_revealed", False))
            box = getattr(self, "_title_box", None)
            if self._family_only():                 # (Plant Roulette: no switch)
                if cb.winfo_manager():
                    cb.pack_forget()
            elif not cb.winfo_manager():
                cb.pack(side="left", padx=(16, 0), after=box)
            # the switch as the game has it (also set in the Genotype Viewer)
            want = bool(revealed and getattr(self.app, "_show_alleles", False))
            if bool(self._show_alleles_var.get()) != want:
                self._show_alleles_var.set(want)
            # revealed elsewhere (Genotype Viewer) while this window is open:
            # the trait list loses its "?" too
            if revealed != getattr(self, "_reveal_seen", revealed):
                pid = getattr(self, "preview_pid", None) or getattr(self, "current_pid", None)
                snap = self._get_snap(pid) if pid is not None else None
                if snap:
                    self.after_idle(lambda s=snap: self._render_traits(s))
            self._reveal_seen = revealed
        except Exception:
            pass

    def _alleles_on_tree(self):
        return (bool(getattr(self.app, "_genotype_revealed", False))
                and bool(getattr(self, "_show_alleles_var", None) is not None
                         and self._show_alleles_var.get()))

    def _draw_allele_pairs(self, c, cx, cy, pairs, tags):
        """Allele letters centred on (cx, cy), one line per gene;
        dominant (capital) letters in bold."""
        n = len(pairs)
        size = 14 if n == 1 else 11
        fonts = self.__dict__.setdefault("_allele_fonts", {})
        if size not in fonts:
            fonts[size] = (tkfont.Font(family="Segoe UI", size=size, weight="bold"),
                           tkfont.Font(family="Segoe UI", size=size))
        f_b, f_n = fonts[size]
        line_h = f_b.metrics("linespace")
        y0 = cy - (n - 1) * line_h / 2.0
        for i, (a, b) in enumerate(pairs):
            pieces = [(a, a[:1].isupper()), ("/", False), (b, b[:1].isupper())]
            widths = [(f_b if bold else f_n).measure(t) for t, bold in pieces]
            x = cx - sum(widths) / 2.0
            y = y0 + i * line_h
            for (t, bold), w in zip(pieces, widths):
                c.create_text(x, y, text=t, anchor="w", font=f_b if bold else f_n,
                              fill=self.FG, tags=tags)       # dark: easy to read
                x += w

    ALLELE_ICON_ALPHA = 0.20      # how strongly the trait picture shows

    def _faded_icon(self, photo):
        """The trait picture made faint, to sit beneath allele letters."""
        if photo is None:
            return None
        cache = self.__dict__.setdefault("_faded_icon_cache", {})
        key = str(photo)
        if key in cache:
            return cache[key]
        im = None
        try:
            from PIL import ImageTk as _T
            pil = _T.getimage(photo).convert("RGBA")
            a = pil.getchannel("A").point(lambda v: int(v * self.ALLELE_ICON_ALPHA))
            pil.putalpha(a)
            im = _T.PhotoImage(pil, master=self)
        except Exception:
            im = None
        cache[key] = im
        return im

    def _sib_mark(self, c, csnap, w, trait=None):
        """\u2726 right beside a mutated pea or plant, centred on its picture,
        for the trait shown. It lies over the pod's own margin (placed on
        the pod's canvas), so the pod keeps its width."""
        old = getattr(c, "_mark_lbl", None)
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass
            c._mark_lbl = None
        try:
            c.delete("cmark")
            tip = self._mark_tip(csnap, trait)
            if not tip:
                return
            import curiosity as _cu
            host = getattr(c, "_mark_host", None)
            if host is None:
                _cu.canvas_mark(c, w - 1, 1, tip, size=9, anchor="ne")
                return
            small = w < 44
            lbl = _cu.tk_mark(host, tip, bg=getattr(c, "_mark_bg", None), size=(7 if small else 10))
            lbl.place(in_=c, relx=1.0, rely=0.5, x=0 if small else 1, anchor="w")
            c._mark_lbl = lbl
        except Exception:
            pass

    def _sib_alleles(self, c, csnap, key, w, h):
        """A pea or plant in the Pod Seeds: its allele letters instead of
        its picture, like the family tree (when »Show alleles« is on and
        its genotype is known)."""
        try:
            c.delete("sib_allele")
            pairs = []
            if self._alleles_on_tree():
                pairs = self._alleles_for(csnap, key)
            r = max(10, min(w, h) // 2 - 3)
            for it in c.find_withtag("icon") + c.find_withtag("fallback"):
                c.itemconfig(it, state="hidden" if pairs else "normal")
            if not pairs:
                return
            cx, cy = w / 2.0, h / 2.0
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#f3ecdf",
                          outline="#8B4226", width=2, tags=("sib_allele",))
            # the picture shows faintly through, as in the family tree
            for it in c.find_withtag("icon"):
                try:
                    name = c.itemcget(it, "image")
                    ph = next((p for p in getattr(self, "_img_refs", [])
                               if str(p) == name), None)
                    ghost = self._faded_icon(ph)
                    if ghost is not None:
                        x0, y0 = c.coords(it)[:2]
                        c.create_image(x0, y0, image=ghost, anchor=c.itemcget(it, "anchor"),
                                       tags=("sib_allele",))
                except Exception:
                    pass
            self._draw_allele_pairs(c, cx, cy, pairs, tags=("sib_allele",))
            try:
                c.tag_raise("hl")
            except Exception:
                pass
        except Exception:
            pass

    def _apply_tree_alleles(self, c, nodes, icon_key):
        """Swap node pictures for allele letters (when switched on) and
        set up the allele hover label."""
        try:
            c.delete("allele")
            c.delete("tip")
        except Exception:
            pass
        show = self._alleles_on_tree()
        for pid_str, items in (nodes or {}).items():
            pairs = []
            if show:
                try:
                    pairs = self._alleles_for(self._get_snap(pid_str), icon_key)
                except Exception:
                    pairs = []
            icon = items.get("icon")
            if icon is not None:
                try:
                    c.itemconfig(icon, state="normal")
                except Exception:
                    pass
            if not pairs:
                continue
            try:
                cx, cy = items["center"]
                # the trait picture still shows faintly through a wash in the
                # node's own colour, so the letters read well but stay tied
                # to the trait
                ghost = self._faded_icon(items.get("icon_img"))
                if icon is not None:
                    c.itemconfig(icon, state="hidden")
                    if ghost is not None:
                        c.create_image(cx, cy, image=ghost,
                                       tags=("allele", f"node_{pid_str}", "node"))
                self._draw_allele_pairs(c, cx, cy, pairs,
                                        tags=("allele", f"node_{pid_str}", "node"))
            except Exception:
                pass
        # (no allele overlay on hover any more: »Show alleles« shows them)


    def _answer_cyril(self):
        try:
            import missions as _ms
            _ms.open_prediction(self.app)
        except Exception:
            pass

    def _poll_cyril_btn(self):
        """Show »Answer Abbot Cyril's questions« while they are due."""
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        try:
            import missions as _ms
            due = bool(_ms.roulette_questions_due(self.app))
        except Exception:
            due = False
        try:
            bar = self._cyril_bar
            if due and not bar.winfo_manager():
                bar.pack(side="bottom", fill="x", before=self._tree_canvas_frame)
            elif not due and bar.winfo_manager():
                bar.pack_forget()
            if due:
                # centred under the family tree as drawn (not the pane)
                c = self.canvas
                bb = c.bbox("node") or c.bbox("all")     # (the plants, not the band)
                if bb:
                    cx = (bb[0] + bb[2]) / 2.0 - c.canvasx(0)
                    cx += c.winfo_rootx() - bar.winfo_rootx()
                    bw = self._cyril_btn.winfo_reqwidth()
                    left = int(max(0, min(cx - bw / 2.0, bar.winfo_width() - bw)))
                    if self._cyril_btn.pack_info().get("padx") != left:
                        self._cyril_btn.pack_configure(anchor="w", padx=(left, 0))
        except Exception:
            pass
        try:
            self.after(1000, self._poll_cyril_btn)
        except Exception:
            pass

    _MODE_KEY = {"Seed shape": "seed_shape", "Seed color": "seed_color",
                 "Flowers": "flower_color", "Height": "plant_height",
                 "Pod shape": "pod_shape", "Pod color": "pod_color",
                 "Flower position": "flower_position"}

    def _style_trait_rbs(self):
        """Plant Roulette: the three traits drawn by the wheel stand out in
        »Trait shown« (orange) — checked at every redraw, so a TIE opened
        before the wheel was spun (or before a save was loaded) shows them
        too; »Flower position« is offered there as well."""
        rbs = getattr(self, "__dict__", {}).get("_trait_rbs") or {}
        bar = getattr(self, "_trait_bar", None)
        if not rbs or bar is None:
            return
        fam = self._family_only()
        drawn = []
        if fam:
            try:
                drawn = list((getattr(self.app, "_active_mission_params", None) or {})
                             .get("traits") or [])
            except Exception:
                drawn = []
        try:
            if fam and "Flower position" not in rbs:
                rb = tk.Radiobutton(bar, text="Flower position", variable=self.trait_mode,
                                    value="Flower position", bg=self.BG, fg=self.FG,
                                    selectcolor=self.CARD, activebackground=self.BG,
                                    indicatoron=True, font=("Segoe UI", 11),
                                    command=lambda: self._refresh_views())
                rb.pack(side="left", padx=(0, 6))
                rbs["Flower position"] = rb
            fp = rbs.get("Flower position")
            if fp is not None:
                if fam and not fp.winfo_manager():
                    fp.pack(side="left", padx=(0, 6))
                elif not fam and fp.winfo_manager():
                    fp.pack_forget()
            for label, rb in rbs.items():
                hi = self._MODE_KEY.get(label) in drawn
                bg_ = "#f3c98b" if hi else self.BG
                if rb.cget("bg") != bg_:
                    rb.configure(bg=bg_, activebackground=bg_, padx=(4 if hi else 1),
                                 font=("Segoe UI", 10, "bold" if hi else "normal"))
        except Exception:
            pass

    def _refresh_views(self):
        """Re-render tree and sibling pods on trait-mode change or other triggers."""
        self._sync_allele_toggle()
        self._style_trait_rbs()
        try:
            self._img_refs = []
            root_id = getattr(self, "current_pid", None)
            prev    = getattr(self, "preview_pid", None)
            try:
                tab_idx = self._active_tab()
            except Exception:
                tab_idx = 0

            # Always use current_pid so we never jump to a different plant.
            # For pods use _pods_pid if set (e.g. a previewed ancestor), else root.
            if tab_idx == 0:   # Pod Seeds
                pid = getattr(self, "_pods_pid", None) or root_id
            else:
                pid = prev or root_id

            # Guard: never render with None — that could trigger unwanted fallbacks
            if root_id is None:
                return
            # what the player has looked at, per plant and trait (missions ask)
            try:
                _seen = self.app.__dict__.setdefault("_tie_views", set())
                _mode = (self.trait_mode.get() or "").lower()
                for _p in {root_id, prev, getattr(self, "_pods_pid", None)}:
                    if _p not in (None, ""):
                        _seen.add((str(_p), _mode))
            except Exception:
                pass

            # Lineage is always visible — always refresh it
            self._draw_canvas_family(root_id)

            if tab_idx == 0 and pid is not None:    # Pod Seeds
                self._render_siblings(pid)
            elif tab_idx == 2 and root_id is not None:  # Pooled Ratio
                self._render_ratio_tab(root_id)
            elif tab_idx == 3 and pid is not None:  # Inheritance
                self._render_diagram_tab(pid)
        except Exception:
            pass

    # Edge-color palette — one per unique PARENT NODE.
    # Coloring by individual parent (not parent-pair) makes it immediately clear
    # which lines originate from which plant.  When two parents each connect to
    # two children, the four lines form a visual × with each "arm" in its own color.
    # Palette is perceptually distinct on dark backgrounds.
    _EDGE_PALETTE = [
        "#2b6f9e",   # vivid sky-blue
        "#d4662a",   # warm orange
        "#1f8a68",   # teal-green
        "#c45a9a",   # rose-purple
        "#b08a14",   # golden-yellow
        "#6a4ac4",   # violet
        "#2a9a48",   # grass-green
        "#c42a2a",   # red
        "#2a6ac4",   # mid-blue
        "#a87a14",   # amber
    ]

    def _draw_canvas_family(self, pid, target_canvas=None):
            try:
                c = target_canvas if target_canvas is not None else self.canvas

                try:
                    c.update_idletasks()
                except Exception:
                    pass

                vp_w = max(c.winfo_width(),  480)
                vp_h = max(c.winfo_height(), 400)

                node_outer = "#8B4226"
                node_fill  = "#efe8d8"

                layers = self._build_layers_archive(pid)
                if not layers:
                    # Was c.delete("all") unconditionally at the very top of this
                    # function, before layout was even computed — now that a
                    # fast reuse path (further down) needs to run the layout
                    # first and only clear the canvas when it actually decides
                    # to redraw, this early-return branch clears it explicitly
                    # itself instead.
                    c.delete("all")
                    c.create_text(vp_w // 2, vp_h // 2, text="No archive data",
                                  fill=self.MUTED, font=("Segoe UI", 12, "bold"))
                    c.configure(scrollregion=(0, 0, vp_w, vp_h))
                    return

                # ── Vertical spacing — fixed generous step, canvas scrolls ────────
                L = len(layers)
                try:
                    title_h = tk.font.Font(family="Segoe UI", size=16).metrics("linespace")
                except Exception:
                    title_h = 24
                top_margin  = 12 + title_h + 20
                y_step      = _tsc(max(100, int(130 * (getattr(self, "SPACING_SCALE_Y", 0.75) or 0.75))) + 15)
                y_positions = [top_margin + i * y_step for i in range(L)]

                # ── Helpers ───────────────────────────────────────────────────────
                def parents_of(sid):
                    s = self._get_snap(sid)
                    return self._parents_from_snapshot(s) if s else (None, None)

                def is_selfed(sid):
                    m, f = parents_of(sid)
                    return (m is not None and f is not None and str(m) == str(f))

                child_map = {}
                for _lbl, row in layers:
                    for p in row:
                        m, f = parents_of(p)
                        for par in (m, f):
                            if par is not None:
                                sp = str(par)
                                child_map.setdefault(sp, [])
                                if p not in child_map[sp]:
                                    child_map[sp].append(p)

                # ── Uniform grid horizontal layout ────────────────────────────────
                # All nodes live on a shared column grid.  Column index is a float
                # so a single node centred between two others sits at e.g. col 0.5.
                # Minimum spacing between siblings in the same row: 1.0 column.
                # The widest layer is anchored first; every other layer is derived
                # by cascading outward (upward toward ancestors, downward toward
                # offspring), always centering a node over the mean column of its
                # adjacent-layer relatives.
                # Tightened from 60 -> 28: this is a flat offset added equally to
                # every node's x position (see x_of below), so shrinking it just
                # narrows the left margin before F0 without touching relative
                # node spacing or alignment.
                x_pad       = _tsc(28)
                GEN_LABEL_W = _tsc(48)
                NODE_STEP   = _tsc(120)   # pixels per column unit

                n_max = max(len(row) for _, row in layers)

                def _cx(col_f):
                    """Float column index → pixel x, centred within its slot."""
                    return GEN_LABEL_W + x_pad + (col_f + 0.5) * NODE_STEP

                col = {}   # str(pid) → float column index

                def _place_layer(row, desired):
                    """
                    Assign final column indices to all nodes in `row`.

                    1. Sort nodes by desired column (left to right).
                    2. Enforce a minimum gap of 1.0 column between neighbours.
                    3. Re-centre the whole row around the mean desired column so
                       the group stays over its children / parents.
                    """
                    ordered = sorted([str(p) for p in row],
                                     key=lambda sp: desired.get(sp, (n_max - 1) / 2.0))
                    mid_ref = (n_max - 1) / 2.0
                    cs = [desired.get(sp, mid_ref) for sp in ordered]
                    # enforce minimum 1-column gap
                    for j in range(1, len(cs)):
                        if cs[j] - cs[j - 1] < 1.0:
                            cs[j] = cs[j - 1] + 1.0
                    # re-centre around the mean of the desired (pre-push) positions
                    if len(cs) > 1:
                        desired_mid = sum(desired.get(sp, mid_ref) for sp in ordered) / len(ordered)
                        current_mid = (cs[0] + cs[-1]) / 2.0
                        shift = desired_mid - current_mid
                        cs = [c + shift for c in cs]
                    for sp, c in zip(ordered, cs):
                        col[sp] = c

                # 1. Anchor the widest layer at evenly-spaced integer columns.
                widest_idx  = max(range(len(layers)), key=lambda i: len(layers[i][1]))
                _, wide_row = layers[widest_idx]
                n_wide      = len(wide_row)
                start_col   = (n_max - n_wide) / 2.0   # centre within the grid
                for i, p in enumerate(wide_row):
                    col[str(p)] = start_col + float(i)

                # 2. Cascade UPWARD: centre each ancestor over its children's columns.
                for i in range(widest_idx - 1, -1, -1):
                    _, row     = layers[i]
                    _, adj_row = layers[i + 1]
                    adj_set    = set(adj_row)
                    desired    = {}
                    for p in row:
                        sp   = str(p)
                        kids = [k for k in child_map.get(sp, [])
                                if k in col and k in adj_set]
                        if not kids:
                            kids = [k for k in child_map.get(sp, []) if k in col]
                        desired[sp] = (sum(col[k] for k in kids) / len(kids)
                                       if kids else (n_max - 1) / 2.0)
                    _place_layer(row, desired)

                # 3. Cascade DOWNWARD: centre each offspring below its parents' columns.
                for i in range(widest_idx + 1, len(layers)):
                    _, row     = layers[i]
                    _, adj_row = layers[i - 1]
                    adj_set    = set(adj_row)
                    desired    = {}
                    for p in row:
                        sp   = str(p)
                        m, f = parents_of(sp)
                        pcols = [col[str(par)] for par in (m, f)
                                 if par is not None and str(par) in col
                                 and str(par) in adj_set]
                        if not pcols:
                            pcols = [col[str(par)] for par in (m, f)
                                     if par is not None and str(par) in col]
                        desired[sp] = (sum(pcols) / len(pcols)
                                       if pcols else (n_max - 1) / 2.0)
                    _place_layer(row, desired)

                # 4. Convert column indices → pixel positions.
                pos = {}
                for li, (_, row) in enumerate(layers):
                    for p in row:
                        sp = str(p)
                        if sp in col:
                            pos[sp] = (_cx(col[sp]), y_positions[li])

                # ── Snap selfed-only parents to exactly their child's x ───────────
                for i in range(len(layers) - 2, -1, -1):
                    _, row = layers[i]
                    _, nxt = layers[i + 1]
                    adj    = set(nxt)
                    for p in row:
                        sp       = str(p)
                        adj_kids = [k for k in child_map.get(sp, [])
                                    if k in pos and k in adj]
                        if len(adj_kids) == 1:
                            ck = adj_kids[0]
                            cm, cf = parents_of(ck)
                            if (cm is not None and cf is not None
                                    and str(cm) == sp and str(cf) == sp):
                                pos[sp] = (pos[ck][0], pos[sp][1])

                # ── Prune orphans ─────────────────────────────────────────────────
                # Keep a node only if it has at least one child that is also in pos.
                # The bottom row is always kept.  Repeat until stable (handles chains).
                _, bottom_row = layers[-1]
                for _ in range(len(layers)):   # max passes = depth of tree
                    has_child = set(bottom_row)
                    for idx in range(1, len(layers)):
                        _, row = layers[idx]
                        for sid in row:
                            if sid not in pos:
                                continue
                            m, f = parents_of(sid)
                            for ppid in (m, f):
                                if ppid is not None and str(ppid) in pos:
                                    has_child.add(str(ppid))
                    new_pos = {p: xy for p, xy in pos.items() if p in has_child}
                    if new_pos == pos:
                        break
                    pos = new_pos
                # Rebuild layers to match pruned pos
                layers = [(lbl, [p for p in row if p in pos]) for lbl, row in layers]
                layers = [(lbl, row) for lbl, row in layers if row]
                if not layers:
                    c.delete("all")
                    c.create_text(vp_w // 2, vp_h // 2, text="No archive data",
                                  fill=self.MUTED, font=("Segoe UI", 12, "bold"))
                    c.configure(scrollregion=(0, 0, vp_w, vp_h))
                    return

                # ── Recompute y_positions for the (possibly smaller) pruned layer set ──
                # The original y_positions were based on pre-prune layer count.  Any
                # removed rows would leave a gap, so we recompute from scratch and
                # re-synchronise every node's y-coordinate in pos.
                L_pruned    = len(layers)
                y_positions = [top_margin + i * y_step for i in range(L_pruned)]
                for li, (_, row) in enumerate(layers):
                    for pid_str in row:
                        if pid_str in pos:
                            pos[pid_str] = (pos[pid_str][0], y_positions[li])

                # Actual bounding box → scrollregion
                all_xs = [x for x, _ in pos.values()]
                all_ys = [y for _, y in pos.values()]
                # Use actual rightmost node position — don't pad with full content_w
                actual_max_x = (max(all_xs) if all_xs else 0)
                real_w = actual_max_x + x_pad + 80
                # Use actual content height (not clamped to viewport) so tall F3/F4
                # trees correctly drive the auto-resize.
                content_h = (max(all_ys) if all_ys else 0) + 120
                real_h    = max(content_h, vp_h)
                c.configure(scrollregion=(0, 0, real_w, real_h))

                # ── Store raw content size for auto-resize (no vp_h floor) ────────
                is_combo = (target_canvas is not None)
                if is_combo:
                    self._combo_tree_w = int(actual_max_x + x_pad + 80)
                    self._combo_tree_h = int(content_h)
                    try:
                        # Size the tree canvas exactly to its content
                        self.combo_canvas.configure(
                            width=self._combo_tree_w,
                            height=self._combo_tree_h)
                        self._update_combo_scrollregion()
                    except Exception:
                        pass
                else:
                    self._tree_content_w = int(actual_max_x + x_pad + 80)
                    self._tree_content_h = int(content_h)
                    # Resize window to fit the tree — lineage tab has no other resize trigger
                    self._schedule_auto_resize(80)

                # ── Highlight logic ───────────────────────────────────────────────
                # Preview active → previewed node = gold, bottom plant = plain
                # No preview     → bottom (current) plant = gold
                cur_id         = str(getattr(self, "current_pid", "") or "")
                prev_id        = str(getattr(self, "preview_pid", "") or "")
                gold_id        = prev_id if prev_id else cur_id

                def _node_colors(pid_str):
                    if pid_str == gold_id:
                        return "#d4a017", "#f6e3a1", self.NODE_OUTER_W + 1
                    return node_outer, node_fill, self.NODE_OUTER_W

                # ── Trait icon key ────────────────────────────────────────────────
                try:
                    mode = (self.trait_mode.get() or "Flowers").lower()
                except Exception:
                    mode = "flowers"
                icon_key = {
                    "flowers":    "flower_color",
                    "pod color":  "pod_color",
                    "pod shape":  "pod_shape",
                    "seed color": "seed_color",
                    "seed shape": "seed_shape",
                    "height":     "plant_height",
                    "flower position": "flower_position",
                }.get(mode, "flower_color")

                # ── Reuse check ───────────────────────────────────────────────────
                # The tree's STRUCTURE (which nodes exist, their positions, the
                # parent-child edges) depends only on pid and the archive data —
                # never on trait_mode or which node is highlighted. But this
                # function used to redraw everything from scratch (c.delete("all")
                # + full rebuild) on every call, including the two triggers that
                # DON'T change the structure at all: switching the trait-mode
                # radio (_refresh_views) and changing which node is highlighted.
                # Signature is (pid, positions) only — icon_key/gold_id are
                # exactly the "values" the fast path below updates in place, so
                # they're deliberately NOT part of what decides fast vs. full
                # rebuild (a change in either is what the fast path exists for).
                _struct_sig  = (str(pid), tuple(sorted(pos.items())))
                _prev_state  = getattr(c, "_tree_state", None)

                if _prev_state is not None and _prev_state.get("struct_sig") == _struct_sig:
                    # ---- FAST PATH: same tree, only icons/highlight may differ ----
                    for pid_str, items in _prev_state["nodes"].items():
                        snap = self._get_snap(pid_str)
                        outer_color, inner_color, outer_w = _node_colors(pid_str)
                        items["inner_color"] = inner_color
                        try:
                            if items.get("aa"):
                                _ring = self._aa_node_image(outer_color, inner_color, outer_w)
                                if _ring is not None:
                                    c.itemconfig(items["outer"], image=_ring)
                            else:
                                c.itemconfig(items["outer"], outline=outer_color, width=outer_w)
                                c.itemconfig(items["inner"], fill=inner_color)
                        except Exception:
                            pass
                        try:
                            im = self._icon_for_snap(icon_key, snap,
                                                     sx=self.SCALE_NODE, sy=self.SCALE_NODE)
                        except Exception:
                            im = None
                        if im is not None:
                            # Re-append even when the icon object itself is
                            # unchanged (same trait value as last render, same
                            # cached PhotoImage by identity) — self._img_refs was
                            # reset to [] by _refresh_views before this ran, and
                            # a canvas item's own internal reference to a
                            # PhotoImage isn't reliably enough to keep it alive
                            # on its own (a well-known Tk gotcha); skipping this
                            # for "unchanged" icons would risk them silently
                            # disappearing after a trait-mode switch.
                            self._img_refs.append(im)
                            if items.get("icon") is not None and items.get("icon_img") is not im:
                                try:
                                    c.itemconfig(items["icon"], image=im)
                                    items["icon_img"] = im
                                except Exception:
                                    pass
                    _prev_state["icon_key"] = icon_key
                    _prev_state["gold_id"] = gold_id
                    self._apply_tree_alleles(c, _prev_state["nodes"], icon_key)
                    self._tree_marks(c, _prev_state["nodes"], icon_key)
                    self._paint_sel_band(c, _prev_state["nodes"], gold_id)
                    return

                # ---- FULL REBUILD: genuinely different tree (or first draw) ----
                c.delete("all")
                c._aa_refs = []
                _tree_node_items = {}

                # ── Title ─────────────────────────────────────────────────────────
                c.create_text(12, 12, anchor="nw", text="Lineage",
                              fill=self.MUTED, font=("Segoe UI", 16))

                # ── Build per-parent-node color map ──────────────────────────────
                # Each unique parent node gets its own color from the palette.
                # Edges are then drawn in the color of their source (parent) node,
                # so you can instantly see which lines come from which plant.
                # When two parents connect to two children the four curves cross and
                # each "arm" of the X is in the parent's individual color.
                node_color_map = {}   # str(parent_pid) → hex color
                palette = self._EDGE_PALETTE
                palette_idx = [0]

                def _node_color(pid_str):
                    if pid_str not in node_color_map:
                        node_color_map[pid_str] = palette[palette_idx[0] % len(palette)]
                        palette_idx[0] += 1
                    return node_color_map[pid_str]

                # Pre-assign colors top-down so the assignment is deterministic.
                for _lbl, row in layers:
                    for p in row:
                        m, f = parents_of(p)
                        for par in (m, f):
                            if par is not None:
                                _node_color(str(par))

                # ── Draw connectors ───────────────────────────────────────────────
                # Style: cubic S-curve that departs *vertically* from the parent node
                # and arrives *vertically* at the child node.  The two Bezier control
                # points stay at the same x as their respective endpoints, so the curve
                # is smooth and tree-like but still sweeps diagonally between nodes at
                # different x positions.  When two parents each connect to two children
                # (a cross), the two curves physically intersect mid-way, forming a
                # graceful × that makes the breeding event immediately readable.
                #
                # Approximation via tkinter smooth=True spline with 4 points:
                #   P0 = (x1, y1+r)                          — parent bottom
                #   P1 = (x1, y1+r + span*0.45)              — upper ctrl, x locked to parent
                #   P2 = (x2, y2-r - span*0.45)              — lower ctrl, x locked to child
                #   P3 = (x2, y2-r)                          — child top
                r_connect = 0    # lines start at the node centre, hidden below the circle

                def seed_mother(sid, m):
                    """The plant that bore the seed (mother_id is only the
                    smaller of the two ids; seed_parent_id is the real one)."""
                    snp = self._get_snap(sid)
                    sp_ = (snp.get("seed_parent_id") if isinstance(snp, dict)
                           else getattr(snp, "seed_parent_id", None))
                    return str(sp_) if sp_ not in (None, "", -1) else (
                        None if m is None else str(m))

                # Style: a family tree, every line with wide round corners;
                # the fathers' lines first, the mothers' on top: the stretch
                # down into each child is always its mother's colour.
                edges, drawn_edges = [], set()
                for idx in range(1, len(layers)):
                    _, row = layers[idx]
                    for sid in row:
                        m, f = parents_of(sid)
                        mom = seed_mother(sid, m)
                        for ppid in (m, f):
                            if ppid is None:
                                continue
                            sp = str(ppid)
                            if (sp, sid) in drawn_edges or sp not in pos or sid not in pos:
                                continue
                            drawn_edges.add((sp, sid))
                            edges.append((sp == mom, sp, sid))
                edges.sort(key=lambda e: e[0])          # fathers first, mothers last
                try:
                    _ys = sorted(set(float(v) for v in y_positions))
                    _gap = min(b - a for a, b in zip(_ys, _ys[1:])) if len(_ys) > 1 else None
                except Exception:
                    _gap = None
                for _is_mom, sp, sid in edges:
                    color = _node_color(sp)
                    x1, y1 = pos[sp]
                    x2, y2 = pos[sid]
                    pts = self._tree_link_pts(x1, y1 + r_connect, x2, y2 - r_connect,
                                              gap=_gap, node_r=_tsc(28))
                    if self._SMOOTH_TREE and self._aa_draw_curve(
                            c, x1, y1, x2, y2, 0, color, self.LINK_W, ("edge",),
                            pts=pts) is not None:
                        continue
                    # (a Mac draws lines smoothly itself)
                    c.create_line(*[v for p_ in pts for v in p_],
                                  width=self.LINK_W, fill=color,
                                  capstyle="round", joinstyle="round", tags=("edge",))
                try:
                    c.tag_lower("edge")
                except Exception:
                    pass

                # ── Draw nodes ────────────────────────────────────────────────────
                for (label, row), y in zip(layers, y_positions):
                    c.create_text(14, y, anchor="w", text=str(label),
                                  fill=self.MUTED, font=("Segoe UI", 12, "bold"))
                    for pid_str in row:
                        if pid_str not in pos:
                            continue
                        x, y    = pos[pid_str]
                        snap    = self._get_snap(pid_str)
                        r1, r2  = _tsc(28), _tsc(24)
                        outer_color, inner_color, outer_w = _node_colors(pid_str)

                        _ring = (self._aa_node_image(outer_color, inner_color, outer_w, r1, r2)
                                 if self._SMOOTH_TREE else None)
                        if _ring is not None:
                            outer_item = inner_item = c.create_image(
                                x, y, image=_ring, tags=(f"node_{pid_str}", "node"))
                        else:
                            outer_item = c.create_oval(x - r1, y - r1, x + r1, y + r1,
                                          outline=outer_color, width=outer_w,
                                          fill="#fbf7ee",   # lines run below
                                          tags=(f"node_{pid_str}", "node"))
                            inner_item = c.create_oval(x - r2, y - r2, x + r2, y + r2,
                                          fill=inner_color, outline="",
                                          tags=(f"node_{pid_str}", "node"))
                        icon_item = None
                        icon_img = None
                        try:
                            im = self._icon_for_snap(icon_key, snap,
                                                     sx=self.SCALE_NODE, sy=self.SCALE_NODE)
                            if im is not None:
                                icon_item = c.create_image(x, y, image=im,
                                               tags=(f"node_{pid_str}", "node"))
                                icon_img = im
                                self._img_refs.append(im)
                        except Exception:
                            pass
                        _lx = x + r1 + 4
                        try:
                            import plant_id as _pid
                            _ph = _pid.photo(c, 16)
                        except Exception:
                            _ph = None
                        if _ph is not None:
                            c.create_image(_lx, y, anchor="w", image=_ph,
                                           tags=(f"node_{pid_str}", "node"))
                            _lx += 17
                        _tid = c.create_text(_lx, y, anchor="w",
                                      text=(str(pid_str) if _ph is not None else f"plant {pid_str}"),
                                      fill=self.FG, font=self.NODE_LABEL_FONT,
                                      tags=(f"node_{pid_str}", "node"))
                        try:
                            _bb = c.bbox(_tid)
                            _label_x = (_bb[2] if _bb else _lx + 30) + 3
                        except Exception:
                            _label_x = _lx + 30
                        # Tracked here (rather than only via the "node_{pid}"
                        # canvas tag) so the fast-reuse path above can update
                        # exactly the outer ring / inner fill / icon items for
                        # this node directly by id, without a find_withtag
                        # lookup-and-filter on every call.
                        _tree_node_items[pid_str] = {
                            "outer": outer_item, "inner": inner_item,
                            "icon": icon_item, "icon_img": icon_img,
                            "aa": _ring is not None, "center": (x, y), "r1": r1,
                            "r2": r2, "inner_color": inner_color,
                            "label_x": _label_x,
                        }

                try:
                    c.tag_bind("node", "<Button-1>", self._on_canvas_node_click)
                except Exception:
                    pass

                c._tree_state = {
                    "struct_sig": _struct_sig,
                    "icon_key": icon_key,
                    "gold_id": gold_id,
                    "nodes": _tree_node_items,
                }
                self._apply_tree_alleles(c, _tree_node_items, icon_key)
                self._tree_marks(c, _tree_node_items, icon_key)
                self._paint_sel_band(c, _tree_node_items, gold_id)

            except Exception as e:
                c.create_text(20, 20, anchor="nw", text=f"Tree error: {e}",
                              fill="#b02a2a", font=("Segoe UI", 12, "bold"))
                traceback.print_exc()

    SEL_BAND_FILL = "#f6dadd"      # a light crimson behind the selected plant's row

    def _paint_sel_band(self, c, nodes, gold_id):
        """A light crimson band across the family tree behind the selected
        plant's generation row (its F-label and its node), so the line of
        the selected plant stands out. Lies below the lines and nodes."""
        try:
            c.delete("selband")
            it = nodes.get(str(gold_id)) if gold_id else None
            if not it:
                return
            _x, y = it["center"]
            h = int(it.get("r1", 28)) + 8
            try:
                w = max(int(c.winfo_width()), int(float(c.cget("width"))))
            except Exception:
                w = 400
            try:
                bb = c.bbox("node")
                if bb:
                    w = max(w, bb[2] + 16)
            except Exception:
                pass
            x0, x1, y0, y1, r = 4, w - 4, max(38, y - h), y + h, 12   # (below the title)
            pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
                   x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
            c.create_polygon(pts, smooth=True, fill=self.SEL_BAND_FILL, outline="",
                             tags=("selband",))
            c.tag_lower("selband")
        except Exception:
            pass
        self._paint_sel_halo(c, nodes, gold_id)

    SEL_HALO_COLOR = "#E8A317"
    _HALO_STEPS = 12

    def _sel_halo_frames(self, r):
        """Frames of a soft gold glow round a node of radius r, from faint
        to full (made once per size)."""
        cache = self.__dict__.setdefault("_sel_halo_cache", {})
        if r in cache:
            return cache[r]
        frames = []
        try:
            from PIL import Image as _I, ImageDraw as _D, ImageFilter as _F, ImageTk as _T
            pad = 16
            size = 2 * (r + pad)
            base = _I.new("L", (size, size), 0)
            d = _D.Draw(base)
            c0 = size / 2.0
            d.ellipse((c0 - r - 7, c0 - r - 7, c0 + r + 7, c0 + r + 7), fill=255)
            glow = base.filter(_F.GaussianBlur(5))
            rgb = self._rgba(self.SEL_HALO_COLOR)[:3]
            for k in range(self._HALO_STEPS):
                f = 0.45 + 0.55 * k / (self._HALO_STEPS - 1)
                im = _I.new("RGBA", (size, size), rgb + (0,))
                im.putalpha(glow.point(lambda v, f=f: int(v * 0.85 * f)))
                frames.append(_T.PhotoImage(im, master=self))
        except Exception:
            frames = []
        cache[r] = frames
        return frames

    def _paint_sel_halo(self, c, nodes, gold_id):
        """A soft gold glow behind the selected plant's node that slowly
        brightens and fades, so the eye finds the plant being looked at."""
        try:
            c.delete("selhalo")
            it = nodes.get(str(gold_id)) if gold_id else None
            if not it:
                return
            x, y = it["center"]
            frames = self._sel_halo_frames(int(it.get("r1", 28)))
            if not frames:
                return
            item = c.create_image(x, y, image=frames[-1], tags=("selhalo",))
            try:
                c.tag_lower("selhalo", "node")
            except Exception:
                pass
            c.tag_lower("selband")
            tok = object()
            c._halo_tok = tok
            n = len(frames)
            seq = list(range(n)) + list(range(n - 2, 0, -1))     # up, then down

            def step(i=0):
                try:
                    if getattr(c, "_halo_tok", None) is not tok or not c.winfo_exists():
                        return
                    if not c.find_withtag("selhalo"):
                        return
                    c.itemconfig(item, image=frames[seq[i % len(seq)]])
                    c.after(90, step, i + 1)
                except Exception:
                    pass
            c.after(90, step)
        except Exception:
            pass

    def _desired_left_panel_w(self):
        """
        Left panel's target sash width — driven by the actual measured
        content width of the currently-shown plant's trait rows
        (self._traits_content_w, set by _render_traits via real font-
        metric measurement — see its own comment), not a fixed guess.
        This used to return one of two hardcoded constants (350 normal,
        560 once genotype is revealed) regardless of what the actual
        rows needed, which was often noticeably less than that, leaving
        a large empty gap on the right of this panel — the same class
        of bug the lineage pane's own fixed-floor issue was. Falls back
        to a modest floor only before the very first _render_traits call
        this session has actually measured anything yet (e.g. right at
        initial window construction).
        """
        st = getattr(self, "_sections", None) or dict(self._SECTIONS_DEFAULT)
        if st.get("archive") and not st.get("plant"):
            # only the list of archived plants: as wide as its longest entry
            # (plant numbers are short — no need for a wide empty box)
            try:
                f = tkfont.Font(font=self.listbox.cget("font"))
                items = self.listbox.get(0, "end") or ("#0000",)
                w = max(f.measure(str(x)) for x in items) + 70     # + scrollbar, margins
                lf = tkfont.Font(font=self._list_box.cget("font"))
                w = max(w, lf.measure(self._list_box.cget("text")) + 44)
                fr = getattr(self, "_find_row", None)           # »Find #« below the list
                if fr is not None:
                    fr.update_idletasks()
                    w = max(w, fr.winfo_reqwidth() + 40)
                return max(150, min(320, w))
            except Exception:
                return 170
        return max(300, getattr(self, "_traits_content_w", 0))

    def _build_trait_icon_widget(self, row, im, name, icon_w, icon_h):
        """
        Builds either an image Label (icon found) or a fallback Canvas
        (drawn placeholder circle + first letter, when no icon exists
        for this trait/value) for one traits-panel row. Factored out of
        _render_traits so both the fresh-row path and the row-reuse
        path (when a row's icon MODE flips between these two — rare,
        but possible) can build one without duplicating the two
        branches. Does not pack the returned widget — the caller does,
        since fresh rows and swapped-in-place rows pack it differently
        (appended vs. placed before an existing sibling).
        """
        if im is not None:
            lbl = tk.Label(row, image=im, bg=self.PANEL)
            lbl.image = im
            return lbl, False
        ico = tk.Canvas(
            row,
            width=icon_w, height=icon_h,
            bg=self.PANEL,
            highlightthickness=0
        )
        r = icon_w // 2 - 4
        cx = cy = icon_w // 2
        ico.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            fill="#efe8d8", outline="#8B4226"
        )
        ico.create_text(
            cx, cy,
            text=str(name)[:1].upper(),
            fill=self.FG,
            font=("Segoe UI", 11, "bold")
        )
        return ico, True

    def _render_traits(self, snap):
        traits = {}
        try:
            traits = snap.get("traits", {}) if isinstance(snap, dict) else getattr(snap, "traits", {}) or {}
        except Exception:
            traits = {}

        if not traits:
            # No traits to show — clear whatever's there (including any
            # previously-built reusable rows, so a LATER render with
            # real traits rebuilds cleanly rather than trying to reuse
            # rows that no longer correspond to anything) and show the
            # placeholder.
            for w in self.traits_container.winfo_children():
                w.destroy()
            self._trait_row_widgets = {}
            self._trait_wrap_labels = []
            tk.Label(
                self.traits_container,
                text="No traits recorded in archive.",
                bg=self.PANEL,
                fg=self.MUTED
            ).pack(anchor="w")
            return

        # Allele suffix next to each value (e.g. "purple (A/a)") — only
        # while the alleles are shown (»Show alleles«, here or in the
        # Genotype Viewer). trait_name -> locus mapping matches
        # infer_genotype_from_traits/_on_genetics in Garden-of-Inheritance.py
        # — pod_shape and flower_position are each controlled by two loci.
        _show_alleles = bool(getattr(self.app, "_genotype_revealed", False)
                             and getattr(self.app, "_show_alleles", False))
        _geno = {}
        if _show_alleles:
            try:
                _geno = (snap.get("genotype") if isinstance(snap, dict)
                         else getattr(snap, "genotype", None)) or {}
            except Exception:
                _geno = {}
        _trait_loci = {
            "seed_shape":      ("R",),
            "seed_color":      ("I",),
            "flower_color":    ("A",),
            "plant_height":    ("Le",),
            "height":          ("Le",),
            "pod_color":       ("Gp",),
            "pod_shape":       ("P", "V"),
            "flower_position":  ("Fa", "Mfa"),
        }

        def _allele_suffix(trait_name):
            if not _show_alleles or not _geno:
                return ""
            loci = _trait_loci.get(trait_name)
            if not loci:
                return ""
            parts = []
            for loc in loci:
                pair = _geno.get(loc)
                if not pair:
                    continue
                a1 = pair[0] if len(pair) > 0 else "?"
                a2 = pair[1] if len(pair) > 1 else "?"
                # No "Fa:"/"Mfa:" locus prefix even for two-locus traits —
                # the trait label ("Flower position:") already gives the
                # context, so naming each locus again here was redundant.
                parts.append(f"{a1}/{a2}")
            return f" ({'; '.join(parts)})" if parts else ""

        # Genotype Viewer order and names; undiscovered traits show "?"
        priority = list(TRAIT_ORDER)
        ordered = sorted(
            ((k, ("?" if self._trait_hidden(snap, k) else v)) for k, v in traits.items()),
            key=lambda kv: (priority.index(kv[0]) if kv[0] in priority else 999, kv[0])
        )

        def _label(k):
            return TRAIT_LABELS.get(k, str(k).replace("_", " ").capitalize())

        # 🔧 compact layout knobs
        row_pad = 0          # was 4
        icon_w = icon_h = 32 # was effectively 40 via canvas 40×40
        label_font = ("Segoe UI", 11, "bold")
        value_font = ("Segoe UI", 11)

        # Actual content-driven width this panel needs to show every
        # row on ONE line — measured directly via font metrics
        # (tkfont.Font(...).measure(text)), not inferred from a widget's
        # current winfo_reqwidth() (which would already reflect
        # whatever wraplength happens to be in effect at the moment,
        # not the text's true natural width). Used by
        # _desired_left_panel_w() as the actual target sash width — that
        # used to be two fixed, guessed constants (350/560 depending on
        # reveal state) regardless of what the content actually needed,
        # which for THIS panel's actual rows was often noticeably less,
        # leaving a large empty gap on the right (the same class of bug
        # as the lineage pane's own fixed-floor issue, just here it was
        # a fixed target rather than a fixed floor).
        _name_font_obj = tkfont.Font(font=label_font)
        _value_font_obj = tkfont.Font(font=value_font)
        _max_row_text_w = 0
        for _name, _value in ordered:
            _name_w = _name_font_obj.measure(f"{_label(_name)}:")
            _value_w = _value_font_obj.measure(f"{_value}{_allele_suffix(_name)}")
            _max_row_text_w = max(_max_row_text_w, _name_w, _value_w)
        # icon + its own gap (8) + text_col's own right padding (4)
        self._traits_content_w = icon_w + 8 + _max_row_text_w + 4

        # wraplength derived from the left panel's actual width, in order
        # of preference:
        #   1. self.pw.sashpos(0) — a live query of the Panedwindow's own
        #      authoritative sash position. Most reliable: it's the
        #      source of truth the pane's width is actually driven by,
        #      not a derived measurement of some descendant widget that
        #      depends on geometry propagation having already finished —
        #      and it stays correct even if the user drags the sash to
        #      resize the panel later, not just at initial open.
        #   2. self._left_panel_w — the known width _fix_sash_once sets
        #      the sash to sit at, if the live query above isn't
        #      available yet for some reason.
        #   3. A live winfo_width() measurement of traits_container
        #      itself, as a last resort — this was the original approach
        #      and is the most timing-sensitive of the three (Tk's pack/
        #      Panedwindow geometry propagation isn't guaranteed to have
        #      settled by the moment a render happens to run), which is
        #      why it was still producing cropped text intermittently
        #      despite being "correct" in principle.
        _left_w = None
        try:
            _sp = self.pw.sashpos(0)
            if _sp and _sp > 80:
                _left_w = _sp
        except Exception:
            pass
        if not _left_w:
            _left_w = getattr(self, "_left_panel_w", None)

        if _left_w:
            _overhead = (2 * self.PAD) + (2 * 6) + icon_w + 12 + 10  # +10 safety margin
            _text_wrap = max(80, _left_w - _overhead)
        else:
            try:
                self.traits_container.update_idletasks()
                _container_w = self.traits_container.winfo_width()
            except Exception:
                _container_w = 0
            if _container_w < 80:
                _container_w = 300
            _text_wrap = max(80, _container_w - icon_w - 8 - 4)

        # Reuse existing row widgets when the set of trait names is
        # exactly the same as last render (the normal case — every plant
        # has the same 7 traits, just different values) instead of
        # destroying and rebuilding the whole panel on every single
        # selection. Only a genuinely new/changed trait KEY set (first
        # render, or coming back from the "no traits" placeholder above)
        # triggers a full rebuild; everything else just updates each
        # row's icon/text in place. self._img_refs (which keeps
        # PhotoImage objects alive) is intentionally left alone here —
        # it accumulates across renders already and reusing the same
        # rows doesn't change that.
        _existing = getattr(self, "_trait_row_widgets", None)
        _same_keys = (_existing is not None and
                      set(_existing.keys()) == set(name for name, _ in ordered))

        if not _same_keys:
            for w in self.traits_container.winfo_children():
                w.destroy()
            self._trait_row_widgets = {}
            self._trait_wrap_labels = []

        for name, value in ordered:
            im = self._icon_for_snap(name, snap, sx=0.8 * _UI_SCALE, sy=0.8 * _UI_SCALE)  # was self.SCALE_TRAIT
            value_text = f"{value}{_allele_suffix(name)}"
            if value == "?":
                value_text = "(not yet discovered)"     # the icon shows the "?"
            name_text = f"{_label(name)}:"

            existing_row = self._trait_row_widgets.get(name) if _same_keys else None

            if existing_row is not None:
                # Reuse: update text always; update the icon only if it
                # actually changed (icons are already cached/reused by
                # identity in _icon_for_snap for the same trait+value, so
                # an identity check is a cheap, correct way to detect
                # "nothing to do here").
                try:
                    existing_row["name_lbl"].configure(text=name_text)
                    existing_row["value_lbl"].configure(text=value_text)
                    self._trait_wrap_labels.append(existing_row["name_lbl"])
                    self._trait_wrap_labels.append(existing_row["value_lbl"])

                    was_canvas = existing_row["is_canvas"]
                    needs_canvas = (im is None)
                    if was_canvas == needs_canvas:
                        # Same icon MODE as before (both real image, or
                        # both fallback canvas) — reuse the existing
                        # icon widget itself, only swapping the image if
                        # it's actually different from what's currently
                        # shown.
                        if im is not None and existing_row.get("icon_img") is not im:
                            existing_row["icon_widget"].configure(image=im)
                            existing_row["icon_widget"].image = im
                            existing_row["icon_img"] = im
                            self._img_refs.append(im)
                        elif im is None:
                            # Fallback canvas mode — the letter shown
                            # depends only on the trait name, which is
                            # fixed for this row, so nothing to update.
                            pass
                        continue
                    else:
                        # Icon mode flipped (image now available where
                        # there wasn't one before, or vice versa) — rare,
                        # but rebuild just THIS row's icon widget rather
                        # than falling back to a full-panel rebuild over
                        # one row's edge case.
                        existing_row["icon_widget"].destroy()
                        row = existing_row["row"]
                        icon_widget, is_canvas = self._build_trait_icon_widget(
                            row, im, name, icon_w, icon_h)
                        icon_widget.pack(side="left", before=existing_row["text_col"])
                        existing_row["icon_widget"] = icon_widget
                        existing_row["is_canvas"] = is_canvas
                        existing_row["icon_img"] = im
                        if im is not None:
                            self._img_refs.append(im)
                        continue
                except Exception:
                    # Something about the existing row is in a bad state
                    # (shouldn't normally happen) — fall through and
                    # rebuild this one row fresh instead of leaving a
                    # broken one on screen.
                    try:
                        existing_row["row"].destroy()
                    except Exception:
                        pass
                    self._trait_row_widgets.pop(name, None)

            # Fresh row (first time this trait's been shown, or the
            # reuse path above fell through) — same construction as the
            # original always-rebuild version.
            row = tk.Frame(self.traits_container, bg=self.PANEL)
            row.pack(fill="x", pady=row_pad)

            icon_widget, is_canvas = self._build_trait_icon_widget(row, im, name, icon_w, icon_h)
            icon_widget.pack(side="left")
            if im is not None:
                self._img_refs.append(im)

            text_col = tk.Frame(row, bg=self.PANEL)
            text_col.pack(side="left", padx=(8, 4))
            # wraplength — without it, long text (especially once the
            # allele suffix is showing, e.g. "axial (fa/fa; Mfa/Mfa)")
            # just overflowed this panel's fixed sash-constrained width
            # instead of wrapping to a second line, getting visually
            # cropped at the pane's edge rather than fully shown. The
            # value used here at creation is only a starting estimate —
            # _on_traits_container_configure (bound below) corrects it
            # to the real value once the container's actual settled
            # size is known, and keeps it correct afterward too.
            name_lbl = tk.Label(
                text_col,
                text=name_text,
                bg=self.PANEL,
                fg=self.FG,
                font=label_font,
                wraplength=_text_wrap,
                justify="left",
            )
            name_lbl.pack(anchor="w")
            value_lbl = tk.Label(
                text_col,
                text=value_text,
                bg=self.PANEL,
                fg=self.FG,
                font=value_font,
                wraplength=_text_wrap,
                justify="left",
            )
            value_lbl.pack(anchor="w")
            self._trait_wrap_labels.append(name_lbl)
            self._trait_wrap_labels.append(value_lbl)

            self._trait_row_widgets[name] = {
                "row": row,
                "icon_widget": icon_widget,
                "is_canvas": is_canvas,
                "icon_img": im,
                "text_col": text_col,
                "name_lbl": name_lbl,
                "value_lbl": value_lbl,
            }

        # Bound once (not per-render — _traits_configure_bound guards
        # against re-binding on every _render_traits call) so wraplength
        # tracks traits_container's REAL, live width going forward,
        # rather than relying on a single upfront estimate computed
        # before layout necessarily settled. event.width in a <Configure>
        # callback is Tk's own authoritative report of the widget's
        # actual current size — the standard, robust pattern for
        # responsive wrapping, and immune to the timing guesswork that
        # made the sashpos/winfo_width estimate above still occasionally
        # wrong. Fires whenever the container's size changes for any
        # reason (initial layout settling, sash dragged, window resized),
        # and reapplies the corrected wraplength to whatever labels are
        # currently tracked in self._trait_wrap_labels — repopulated
        # fresh at the top of every _render_traits call above.
        if not getattr(self, "_traits_configure_bound", False):
            self._traits_configure_bound = True

            def _on_traits_container_configure(event):
                new_wrap = max(80, event.width - icon_w - 8 - 4 - 12)
                for lbl in getattr(self, "_trait_wrap_labels", []):
                    try:
                        if lbl.winfo_exists():
                            lbl.configure(wraplength=new_wrap)
                    except Exception:
                        pass

            self.traits_container.bind("<Configure>", _on_traits_container_configure)

    def _refresh_pod_card_values(self, cs, sibling_pairs, sib_trait_key,
                                  highlight_id, is_combo, _norm, _lookup_trait,
                                  reduced_ratio):
        """
        Updates one already-built pod card's icons, highlight border, and
        ratio label in place — no widgets created or destroyed. Shared by
        both reuse paths in _render_siblings: the same-page fast path
        (trait-mode/highlight changed, cards untouched) and the page-
        navigation cache-reuse path (a previously-built card is being
        re-shown after being hidden, and may need the same kind of
        refresh if trait_mode changed while it was off-screen).
        """
        local_counter = Counter()
        for (cid, csnap), sib in zip(sibling_pairs, cs["siblings"]):
            tval = _norm(_lookup_trait(csnap, sib_trait_key))
            local_counter[tval] += 1
            _target_px = _tsc(32) if (self._pods_icon_small and not is_combo) else _tsc(56)
            im = self._icon_for_snap(sib_trait_key, csnap,
                                     sx=self.SCALE_SIB, sy=self.SCALE_SIB,
                                     target_px=_target_px)
            c = sib["canvas"]
            if im is not sib.get("icon_img"):
                # Trait mode changed (or first pass) — icon itself needs
                # swapping, which can also change the canvas's own size
                # (different trait icons aren't guaranteed the same
                # pixel dimensions).
                try:
                    if im is not None:
                        canvas_w, canvas_h = im.width(), im.height()
                    else:
                        canvas_w = canvas_h = _target_px
                    c.configure(width=canvas_w, height=canvas_h)
                    c.delete("icon", "fallback")
                    if im is not None:
                        img_id = c.create_image(canvas_w // 2, canvas_h // 2,
                                                image=im, tags="icon")
                        self._img_refs.append(im)
                    else:
                        r = min(canvas_w, canvas_h) // 2 - 6
                        img_id = c.create_oval(
                            canvas_w // 2 - r, canvas_h // 2 - r,
                            canvas_w // 2 + r, canvas_h // 2 + r,
                            outline="#8B4226", width=1, tags="fallback")
                    sib["icon_img"] = im
                    sib["img_id"] = img_id
                    sib["canvas_w"] = canvas_w
                    sib["canvas_h"] = canvas_h
                    # the dashed frame of a seed not sown: the new size too
                    if c.find_withtag("unsown"):
                        c.delete("unsown")
                        c.create_rectangle(1, 1, canvas_w - 2, canvas_h - 2,
                                           outline="#9a8a6e", width=1, dash=(3, 3),
                                           tags="unsown")
                except Exception:
                    pass
            # Highlight border — re-evaluated every pass regardless of
            # whether the icon itself changed, since it's which plant is
            # SELECTED that moves, not necessarily the icon.
            try:
                c.delete("hl")
                if str(cid) == highlight_id and sib.get("img_id") is not None:
                    rect_id = c.create_rectangle(
                        2, 2, sib["canvas_w"] - 2, sib["canvas_h"] - 2,
                        outline="#d4a017", width=3, tags="hl")
                    c.tag_lower(rect_id, sib["img_id"])
            except Exception:
                pass
            self._sib_alleles(c, csnap, sib_trait_key, sib["canvas_w"], sib["canvas_h"])
            self._sib_mark(c, csnap, sib["canvas_w"], sib_trait_key)
        try:
            _unk = local_counter.pop("?", 0)
            if local_counter:
                ordered_local = sorted(local_counter.items(), key=lambda kv: (-kv[1], str(kv[0])))
                counts_local = [cnt for _name, cnt in ordered_local]
                # one kind only: how many (a ratio would just say "1")
                ratio_local = (str(counts_local[0]) if len(counts_local) == 1
                               else reduced_ratio(counts_local))
            else:
                ratio_local = "—"
            if _unk:
                ratio_local += f" +{_unk}?"
            if any(isinstance(sn, dict) and sn.get("_mystery") for _c, sn in sibling_pairs):
                ratio_local = "?"
            cs["ratio_lbl"].configure(text=ratio_local)
            cs["ratio_lbl"]._count_text = self._pod_count_text(local_counter, _unk)
        except Exception:
            pass

    # ── Pod-shaped card outline ────────────────────────────────────────────
    def _pod_geometry(self, iw, ih, pad):
        """Sizes for a pod around content iw × ih: the content sits in the
        straight middle; the ends taper to a point."""
        side = pad
        W = iw + 2 * side
        T = int(max(_tsc(28), min(_tsc(40), W * 0.62)))     # length of each tapered end (holds
                                                # the pod's number / its ratio)
        stalk, beak = _tsc(13), _tsc(10)        # dried sepals on top, tip below
        top = stalk
        H = ih + 2 * T
        return {"w": W + 8, "h": top + H + beak, "W": W, "T": T, "x0": 4,
                "top": top, "bot": top + H, "cx0": 4 + side, "cy0": top + T,
                "beak": beak}

    def _pod_points(self, geo, scale=1.0):
        import math as _m
        W, T, x0 = geo["W"], geo["T"], geo["x0"]
        top, bot = geo["top"], geo["bot"]
        cx, hw = x0 + W / 2.0, W / 2.0
        n = 24

        def half(u):            # u: 0 at the tip … 1 at the shoulder (ogive)
            return hw * (1 - (1 - u) ** 2)

        right, left = [], []
        for i in range(n + 1):                      # upper end
            u = i / float(n)
            hu = half(u)
            right.append((cx + hu, top + T * u)); left.append((cx - hu, top + T * u))
        for i in range(n, -1, -1):                  # lower end
            u = i / float(n)
            hu = half(u)
            right.append((cx + hu, bot - T * u)); left.append((cx - hu, bot - T * u))
        pts = right + left[::-1]
        return [(px * scale, py * scale) for px, py in pts]

    def _pod_sepals(self, geo):
        """Three small dried leaves (the old flower's sepals) at the top tip,
        as polygons."""
        import math as _m
        cx = geo["x0"] + geo["W"] / 2.0
        ty = geo["top"] + 5
        L = geo["top"] + 3
        out = []
        for ang, ln in ((-62, 0.85), (-24, 1.0), (14, 0.9), (52, 0.95)):
            a = _m.radians(ang)
            dx, dy = _m.sin(a), -_m.cos(a)          # leaf direction (up)
            px, py = -dy, dx                        # sideways
            l = L * ln
            wdt = 3.2
            curl = 2.0 if ang <= 0 else -2.0        # tips curl a little
            out.append([(cx - px * 1.2, ty - py * 1.2),
                        (cx + dx * l * 0.45 - px * wdt, ty + dy * l * 0.45 - py * wdt),
                        (cx + dx * l + px * curl, ty + dy * l + py * curl),
                        (cx + dx * l * 0.5 + px * wdt * 0.6, ty + dy * l * 0.5 + py * wdt * 0.6),
                        (cx + px * 1.2, ty + py * 1.2)])
        return out

    def _pod_lines(self, geo):
        """Curled tip below, as a point list (stalk: unused)."""
        W, x0 = geo["W"], geo["x0"]
        cx = x0 + W / 2.0
        stalk = []
        b = geo["bot"]
        beak = [(cx, b - 1), (cx + 3, b + geo["beak"] * 0.5), (cx + 8, b + geo["beak"] - 2)]
        return stalk, beak

    def _pod_outline_color(self, fill):
        try:
            r, g, b = self._rgba(fill)[:3]
            return "#%02x%02x%02x" % (int(r * 0.72), int(g * 0.72), int(b * 0.72))
        except Exception:
            return "#a89c80"

    def _draw_pod_shape(self, c, geo, fill, tags):
        line = self._pod_outline_color(fill)
        stalk, beak = self._pod_lines(geo)
        if self._SMOOTH_TREE:
            try:
                from PIL import Image as _I, ImageDraw as _D, ImageTk as _T
                S = 4
                big = _I.new("RGBA", (geo["w"] * S, geo["h"] * S), (0, 0, 0, 0))
                d = _D.Draw(big)
                pts = self._pod_points(geo, S)
                for leaf in self._pod_sepals(geo):
                    lp = [(x * S, y * S) for x, y in leaf]
                    d.polygon(lp, fill=self._rgba("#b39a62"))
                    d.line(lp + [lp[0]], fill=self._rgba("#7d6638"), width=int(1 * S), joint="curve")
                d.polygon(pts, fill=self._rgba(fill))
                d.line(pts + [pts[0]], fill=self._rgba(line), width=int(1.5 * S), joint="curve")
                d.line([(x * S, y * S) for x, y in beak], fill=self._rgba(line),
                       width=int(2.0 * S), joint="curve")
                im = _T.PhotoImage(big.resize((geo["w"], geo["h"]), _I.LANCZOS))
                c._pod_img = im
                c.create_image(0, 0, anchor="nw", image=im, tags=tags)
                return
            except Exception:
                pass
        flat = [v for p in self._pod_points(geo) for v in p]
        c.create_polygon(flat, fill=fill, outline=line, width=1.5, tags=tags)
        for leaf in self._pod_sepals(geo):
            c.create_polygon(*[v for p in leaf for v in p], fill="#b39a62",
                             outline="#7d6638", width=1, smooth=True, tags=tags)
        c.create_line(*[v for p in beak for v in p], fill=line, width=2,
                      smooth=True, capstyle="round", tags=tags)

    @staticmethod
    def _pod_count_text(counter, unknown=0):
        parts = [f"{n} {v}" for v, n in sorted(counter.items(), key=lambda kv: (-kv[1], str(kv[0])))]
        if unknown:
            parts.append(f"{unknown} not yet known")
        return " + ".join(parts) if parts else ""

    def _show_count_tip(self, lbl):
        self._hide_count_tip()
        txt = getattr(lbl, "_count_text", "")
        if not txt:
            return
        try:
            tip = tk.Toplevel(self)
            tip.overrideredirect(True)
            try:
                tip.attributes("-topmost", True)
            except Exception:
                pass
            tk.Label(tip, text=txt, bg="#fff8e1", fg=self.FG, font=("Segoe UI", 11, "bold"),
                     bd=1, relief="solid", padx=8, pady=3).pack()
            tip.update_idletasks()
            x = lbl.winfo_rootx() + lbl.winfo_width() // 2 - tip.winfo_reqwidth() // 2
            y = lbl.winfo_rooty() + lbl.winfo_height() + 18
            try:                                 # just below the whole pod
                cv = lbl.master.master
                y = cv.winfo_rooty() + cv.winfo_height() + 4
            except Exception:
                pass
            tip.geometry(f"+{max(0, x)}+{y}")
            self._count_tip = tip
        except Exception:
            self._count_tip = None

    def _hide_count_tip(self):
        tip = getattr(self, "_count_tip", None)
        self._count_tip = None
        if tip is not None:
            try:
                tip.destroy()
            except Exception:
                pass

    def _build_pod_card(self, pods_row, pidx, sibling_pairs, mid, highlight_id,
                         is_combo, sib_trait_key, pending_redraws, maybe_reveal,
                         _norm, _lookup_trait, reduced_ratio):
        """
        Builds one rounded-corner pod card (title + one icon row per
        sibling + ratio label) — the exact same construction
        _render_siblings always did inline, factored out so it can be
        called once per NEW/changed pod while _render_siblings's fast
        reuse path (see its own comment) skips this entirely for pods
        whose sibling set hasn't actually changed. Returns a state dict
        {"ratio_lbl": ..., "siblings": [{"canvas":, "icon_img":,
        "img_id":, "canvas_w":, "canvas_h":}, ...]} that the reuse path
        uses to find and update each widget later without rebuilding it.
        _norm/_lookup_trait/reduced_ratio are passed in rather than
        looked up here since all three are nested closures defined
        inside _render_siblings itself, not accessible from a separate
        method.
        """
        try:
            mother_snap = self._get_snap(mid)
            m_traits = self._visible_traits(mother_snap) if mother_snap else {}
            pod_color_val = str(m_traits.get("pod_color", "")).lower()
        except Exception:
            pod_color_val = ""
        col_bg = self._pod_tint_from_color(pod_color_val)

        # small icons ("−"): a narrower card around the single column
        _small = bool(self._pods_icon_small and not is_combo)
        _CR = 12 if _small else 20
        _CP = 3 if _small else 6
        card_canvas = tk.Canvas(pods_row, bg=self.PANEL,
                                 highlightthickness=0, bd=0)
        card_canvas.pack(side="left", padx=3 if _small else 6, pady=6, fill="y")
        card = tk.Frame(card_canvas, bg=col_bg)
        _win = card_canvas.create_window(_CP, _CP, anchor="nw", window=card)

        pending_redraws[0] += 1
        _counted = [False]

        def _redraw_card(event=None, _cc=card_canvas, _cf=card,
                         _bg=col_bg, _p=_CP, _r=_CR, _counted=_counted):
            try:
                _cf.update_idletasks()
                iw = _cf.winfo_reqwidth()
                ih = _cf.winfo_reqheight()
                if iw < 2 or ih < 2:
                    return
                # Pea-pod outline: pointed, rounded ends above and below
                # the content, a short stalk on top, the curved tip below.
                geo = self._pod_geometry(iw, ih, _p)
                _cc.configure(width=geo["w"], height=geo["h"])
                _cc.coords(_win, geo["cx0"], geo["cy0"])
                # the pod's number in the upper tip, its ratio in the lower
                # one (the pod stays short: room for the peas only)
                _cx = geo["x0"] + geo["W"] / 2.0
                try:
                    _cc.coords(_title_win, _cx, geo["top"] + geo["T"] * 0.62)
                    _cc.coords(_ratio_win, _cx, geo["bot"] - geo["T"] * 0.55)
                    _cc.tag_raise(_title_win)
                    _cc.tag_raise(_ratio_win)
                except Exception:
                    pass
                _cc.delete("rrect")
                self._draw_pod_shape(_cc, geo, _bg, tags="rrect")
                _cc.tag_lower("rrect")
                if not _counted[0]:
                    _counted[0] = True
                    pending_redraws[0] -= 1
                    maybe_reveal()
            except Exception:
                if not _counted[0]:
                    _counted[0] = True
                    pending_redraws[0] -= 1
                    maybe_reveal()
        card.bind("<Configure>", _redraw_card)
        card_canvas.after(20, _redraw_card)

        _px = 3 if _small else 6
        _title = tk.Label(card_canvas, text=f"#{pidx if pidx is not None else '?'}",
                          bg=col_bg, fg=self.FG, bd=0, padx=0, pady=0,
                          font=("Segoe UI", 10 if _small else 12, "bold"))
        _title_win = card_canvas.create_window(0, 0, anchor="center", window=_title)

        col = tk.Frame(card, bg=col_bg)
        col.pack(padx=_px, pady=(2, 2))

        local_counter = Counter()
        siblings_state = []
        for cid, csnap in sibling_pairs:
            tval = _norm(_lookup_trait(csnap, sib_trait_key))
            local_counter[tval] += 1

            row = tk.Frame(col, bg=col_bg)
            row.pack(anchor="center" if _small else "w", pady=0 if _small else 1)

            _target_px = _tsc(32) if (self._pods_icon_small and not is_combo) else _tsc(56)
            im = self._icon_for_snap(sib_trait_key, csnap,
                                     sx=self.SCALE_SIB, sy=self.SCALE_SIB,
                                     target_px=_target_px)
            _default_sz = _target_px
            if im is not None:
                try:
                    canvas_w = im.width()
                    canvas_h = im.height()
                except Exception:
                    canvas_w = canvas_h = _default_sz
            else:
                canvas_w = canvas_h = _default_sz

            c = tk.Canvas(row, width=canvas_w, height=canvas_h, bg=col_bg, highlightthickness=0)
            c.pack()
            c._mark_host, c._mark_bg = card_canvas, col_bg   # (see _sib_mark)
            img_id = None

            if im is not None:
                img_id = c.create_image(canvas_w // 2, canvas_h // 2, image=im, tags="icon")
                self._img_refs.append(im)
            else:
                r = min(canvas_w, canvas_h) // 2 - 6
                img_id = c.create_oval(
                    canvas_w // 2 - r, canvas_h // 2 - r,
                    canvas_w // 2 + r, canvas_h // 2 + r,
                    outline="#8B4226", width=1, tags="fallback"
                )

            if isinstance(csnap, dict) and csnap.get("_unsown"):
                c.create_rectangle(1, 1, canvas_w - 2, canvas_h - 2,
                                   outline="#9a8a6e", width=1, dash=(3, 3),
                                   tags="unsown")
            if str(cid) == highlight_id and img_id is not None:
                rect_id = c.create_rectangle(
                    2, 2, canvas_w - 2, canvas_h - 2,
                    outline="#d4a017", width=3, tags="hl"
                )
                try:
                    c.tag_lower(rect_id, img_id)
                except Exception:
                    pass

            self._sib_alleles(c, csnap, sib_trait_key, canvas_w, canvas_h)
            self._sib_mark(c, csnap, canvas_w, sib_trait_key)
            siblings_state.append({
                "canvas": c, "icon_img": im, "img_id": img_id,
                "canvas_w": canvas_w, "canvas_h": canvas_h,
            })

        _unk = local_counter.pop("?", 0)
        if local_counter:
            ordered_local = sorted(local_counter.items(), key=lambda kv: (-kv[1], str(kv[0])))
            counts_local = [cnt for _name, cnt in ordered_local]
            # one kind only: how many (a ratio would just say "1")
            ratio_local = (str(counts_local[0]) if len(counts_local) == 1
                           else reduced_ratio(counts_local))
        else:
            ratio_local = "—"
        if _unk:
            ratio_local += f" +{_unk}?"
        if any(isinstance(sn, dict) and sn.get("_mystery") for _c, sn in sibling_pairs):
            ratio_local = "?"                  # a starter seed's pod: nothing known
        ratio_lbl = tk.Label(card_canvas, text=ratio_local, bg=col_bg, fg=self.FG, bd=0,
                              padx=0, pady=0,
                              font=("Segoe UI", 10 if _small else 12, "bold"), justify="center")
        _ratio_win = card_canvas.create_window(0, 0, anchor="center", window=ratio_lbl)
        # hover: the counts behind the ratio (e.g. "3 purple + 1 white")
        ratio_lbl._count_text = self._pod_count_text(local_counter, _unk)
        ratio_lbl.bind("<Enter>", lambda e, l=ratio_lbl: self._show_count_tip(l), add="+")
        ratio_lbl.bind("<Leave>", lambda e: self._hide_count_tip(), add="+")

        return {"ratio_lbl": ratio_lbl, "siblings": siblings_state,
                "card_canvas": card_canvas}

    def _render_siblings(self, pid, target_sibs=None, target_ratio=None):
        # The Pod Seeds of `pid`'s family are on screen with this trait (a
        # mission asks: "pods:<trait>", see missions._wrinkled_state)
        try:
            if pid not in (None, "") and self.winfo_viewable():
                self.app.__dict__.setdefault("_tie_views", set()).add(
                    (str(pid), "pods:" + (self.trait_mode.get() or "").lower()))
        except Exception:
            pass
        # ---- pretty ratio helpers (local, refined) ----
        def _percentages_str(vals, places=1):
            total = sum(vals)
            if total <= 0:
                return [f"0%"] * len(vals)
            scale = 10 ** places
            raw = [v * 100.0 * scale / total for v in vals]  # e.g. places=1 → tenths
            floors = [int(math.floor(x)) for x in raw]
            rem = int(round(sum(raw))) - sum(floors)
            fracs = [(i, raw[i] - floors[i]) for i in range(len(vals))]
            fracs.sort(key=lambda t: t[1], reverse=True)
            for i in range(max(0, rem)):
                floors[fracs[i % len(floors)][0]] += 1
            # format back to percentage strings
            if places == 0:
                return [f"{p}%" for p in floors]
            else:
                return [f"{p/scale:.{places}f}%" for p in floors]

        def _gcd_list(lst):
            g = 0
            for v in lst:
                g = math.gcd(g, v)
            return g or 1

        def _reduce(vals):
            if not vals:
                return vals
            positives = [v for v in vals if v > 0]
            g = _gcd_list(positives or [1])
            return [v // g for v in vals]

        def pretty_ratio(vals, decimals=2, use_decimal_comma=True):
            """
            Mendel-style display for totals:
            - If there are exactly 2 classes and both counts > 0:
                show 'x:1' where x = round(max/min, decimals)
            - Append percentages (kept from current behaviour)
            - Fall back to reduced exact ratio for 3+ classes or zeros.
            """
            # percentages (kept)
            perc = _percentages_str(vals, places=1)  # e.g., '79.8%' / '20.2%'

            # two-class Mendel rounding
            if len(vals) == 2:
                a, b = vals
                if a < b:
                    a, b = b, a
                if b > 0:
                    x = round(a / b, decimals)
                    # format with fixed decimals
                    x_str = f"{x:.{decimals}f}"
                    if use_decimal_comma:
                        x_str = x_str.replace(".", ",")
                    return f"{x_str}:1 ({' / '.join(perc)})"
                else:
                    # one class absent → keep a compact exact form
                    red = _reduce(vals)
                    return f"{':'.join(str(v) for v in red)} ({' / '.join(perc)})"

            # 3+ classes → keep the reduced exact ratio + percentages
            red = _reduce(vals)
            exact = ':'.join(str(v) for v in red) if red else '0'
            return f"{exact} ({' / '.join(perc)})"

        # ---- end pretty ratio helpers ----

        # --- helpers ---
        def reduced_ratio(counts):
            vals = [int(c) for c in counts]
            if not vals or not any(vals):
                return "0"
            g = functools.reduce(math.gcd, vals)
            g = g if g else 1
            return ":".join(str(v // g) for v in vals)

        def g(s, k):  # get attribute or dict value
            return s.get(k) if isinstance(s, dict) else getattr(s, k, None)

        # conservative nested lookup + normalization for ratio only
        def _norm(v):
            try:
                s = str(v).strip().lower()
                if s in ("violet",): return "purple"
                if s in ("wh","w"):  return "white"
                if s in ("yl","y"):  return "yellow"
                if s in ("gr","g"):  return "green"
                return s
            except Exception:
                return v

        def _lookup_trait(snap, key):
            # direct
            if isinstance(snap, dict) and key in snap and snap[key] is not None:
                return snap[key]
            # common nests
            for nest in ("traits","phenotype","phenotypes","geno","genotype","data"):
                try:
                    sub = snap.get(nest) if isinstance(snap, dict) else getattr(snap, nest, None)
                    if isinstance(sub, dict) and key in sub and sub[key] is not None:
                        return sub[key]
                except Exception:
                    pass
            # fallback to getattr
            try:
                return getattr(snap, key, None)
            except Exception:
                return None

        _lookup_trait_raw = _lookup_trait

        def _lookup_trait(snap, key):
            # undiscovered traits count as "?" (left out of the ratios)
            if self._trait_hidden(snap, key):
                return "?"
            return _lookup_trait_raw(snap, key)

        is_combo = (target_sibs is not None)

        # --- resolve persistent canvas/row/nav targets ---
        if is_combo:
            pods_canvas = self.combo_pods_canvas
            pods_row_frame = self.combo_sibs_inner
            nav_frame = self.combo_nav_frame
            _win_id = None
            # hide the whole right column while rebuilding to prevent flicker
            try:
                self._combo_right.pack_forget()
            except Exception:
                pass
            # clear content frames
            for w in pods_row_frame.winfo_children(): w.destroy()
            for w in nav_frame.winfo_children(): w.destroy()
            # Clears the stale reuse-state reference too, not just the
            # actual child widgets — without this, the nav-bar reuse
            # logic further down would find nav_frame._nav_widgets still
            # "set" and try to .configure() widgets that were just
            # destroyed above, raising a TclError.
            nav_frame._nav_widgets = None
            for w in self.combo_ratio_frame.winfo_children(): w.destroy()
        else:
            pods_canvas = self.pods_scroll_canvas
            pods_row_frame = self.pods_row
            nav_frame = self.pods_nav_frame
            _win_id = getattr(self, "_pods_win", None)
            # pods_row_frame's children are NOT destroyed here anymore —
            # moved to just before the card-building loop further down,
            # since deciding whether to destroy at all now depends on
            # page_keys (computed below), which this used to run ahead
            # of entirely.
            # nav_frame's own children are NOT unconditionally destroyed
            # here anymore — the pagination-nav section further down now
            # reuses its 3 widgets (prev/label/next) in place instead,
            # since a page flip just calls _render_siblings again, which
            # was destroying and rebuilding this same tiny, fixed-
            # structure nav bar on every single click for no real reason.

        # a "no siblings" note from an earlier plant (e.g. an F0) goes
        try:
            _old_msg = getattr(pods_row_frame, "_msg_lbl", None)
            if _old_msg is not None:
                _old_msg.destroy()
            pods_row_frame._msg_lbl = None
        except Exception:
            pass

        def _clear_pod_row():
            # every card is destroyed: forget the cached ones too, or the
            # next plant would "reuse" dead cards and show nothing
            for w in pods_row_frame.winfo_children(): w.destroy()
            pods_row_frame._pod_cards = None
            pods_row_frame._pod_sig = None
            pods_row_frame._pod_family_cache = None
            pods_row_frame._ratio_inline = None
            if not is_combo:
                try:
                    nav_frame.pack_forget()
                except Exception:
                    pass

        sel = self._get_snap(pid)
        if not sel:
            _clear_pod_row()
            pods_row_frame._msg_lbl = tk.Label(pods_row_frame, text="No archived siblings.", bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", 11))
            pods_row_frame._msg_lbl.pack(anchor="w", padx=12, pady=16)
            # Reveal canvas so the message is visible
            try:
                if not is_combo and getattr(self, "_pods_win", None):
                    self.pods_scroll_canvas.itemconfig(self._pods_win, state="normal")
            except Exception:
                pass
            return

        # which trait to render in sibling icons
        try:
            mode = (self.trait_mode.get() or 'Flowers').lower()
        except Exception:
            mode = 'flowers'
        trait_map = {
            'flowers': 'flower_color',
            'flower': 'flower_color',
            'pod color': 'pod_color', 'pod shape': 'pod_shape',
            'seed color': 'seed_color',
            'seed shape': 'seed_shape',
            'height': 'plant_height',
            'flower position': 'flower_position',
        }
        _sib_trait_key = trait_map.get(mode, 'flower_color')

        mid, fid = g(sel, "mother_id"), g(sel, "father_id")
        # »Show plant N's own pods«: the pods it bore (any pollen), not the
        # ones it grew from
        _own = (not is_combo) and getattr(self, "_pods_own", None) == str(pid)
        if not is_combo and not _own:
            self._pods_own = None
        if _own:
            mid, fid = g(sel, "id"), None
            if self._family_only():
                # (Plant Roulette: a starting plant's own pod, selfed: its
                # line tested — not the pods it bore with another's pollen)
                fid = mid

        # Build pods -> list of children snapshots (include the selected one if it matches)
        # Building `pods` means scanning EVERY plant in the archive
        # (checking each one's mother/father against mid/fid) — but a
        # page flip only changes self._pods_page, not which sibling
        # group is being shown (mid/fid stay the same), so that full
        # rescan was happening again on every single "next page" click
        # for no reason. Cached per (mid, fid) — and invalidated if the
        # archive's plant count changes (a new plant could have been
        # bred while this window's open), not just on a literal re-visit
        # of the exact same plant.
        plants = self.app.archive.get("plants", {}) if hasattr(self, 'app') and isinstance(getattr(self.app, 'archive', None), dict) else {}
        _plants_len = len(plants) if isinstance(plants, dict) else 0
        _pods_cache = getattr(self, "_pods_scan_cache", None)
        if (_pods_cache is not None and _pods_cache.get("mid") == mid
                and _pods_cache.get("fid") == fid
                and _pods_cache.get("plants_len") == _plants_len):
            pods = _pods_cache["pods"]
        else:
            pods = {}
            for cid, csnap in (plants.items() if isinstance(plants, dict) else []):
                cm, cf = g(csnap, "mother_id"), g(csnap, "father_id")
                same = ((mid is not None and fid is not None and cm == mid and cf == fid) or
                        (mid is not None and fid is None and cm == mid) or
                        (mid is None and fid is not None and cf == fid))
                if same:
                    pidx = g(csnap, "source_pod_index")
                    pods.setdefault(pidx, []).append((cid, csnap))
            self._pods_scan_cache = {"mid": mid, "fid": fid,
                                      "plants_len": _plants_len, "pods": pods}

        # Seed colour / shape: every harvested seed counts, sown or not —
        # the unsown ones are added to their pod (dashed frame).
        _seed_mode = _sib_trait_key in SEED_TRAITS
        _unsown_total = 0
        if _seed_mode:
            try:
                _planted = [sn for lst in pods.values() for _c, sn in lst]
                _extra = self._unsown_seed_snaps(mid, fid, _planted, any_donor=_own)
            except Exception:
                _extra = []
            if _extra:
                pods = {k: list(v) for k, v in pods.items()}
                _keymap = {str(k): k for k in pods}
                for sn in _extra:
                    k = _keymap.get(str(sn.get("source_pod_index")))
                    if k is None:
                        k = sn.get("source_pod_index")
                        _keymap[str(k)] = k
                    pods.setdefault(k, []).append((sn["id"], sn))
                _unsown_total = len(_extra)

        # A starter seed (no parents known, or none in the record): its pod
        # is shown with 5–6 peas, the plant itself and pod mates nobody
        # knows anything about (all »?«). Always the same for one plant.
        _no_parents = ((mid is None and fid is None)
                       or (self._get_snap(mid) is None and self._get_snap(fid) is None))
        if _no_parents and len(pods) <= 1 and all(
                str(c_) == str(pid) for lst in pods.values() for c_, _s in lst):
            import random as _rnd
            _r = _rnd.Random(f"starter-pod-{pid}")
            _n = _r.choice((5, 6))
            _mates = [(f"?{pid}.{i}", {"id": f"?{pid}.{i}", "traits": {}, "revealed_traits": {},
                                      "_mystery": True}) for i in range(_n - 1)]
            _mates.insert(_r.randrange(_n), (str(pid), sel))
            pods = {None: _mates}
            mid, fid = ("starter", str(pid)), None      # its own card cache
            self._starter_pod = True
        else:
            self._starter_pod = False

        if not is_combo:
            self._update_pods_caption(pid, sel, mid, fid, pods, _own)
        if not pods:
            _clear_pod_row()
            pods_row_frame._msg_lbl = tk.Label(
                pods_row_frame, text=(f"Plant {pid} has no harvested pods yet." if _own else
                                      "No siblings found for this plant."), bg=self.PANEL,
                fg=self.MUTED, font=("Segoe UI", 11))
            pods_row_frame._msg_lbl.pack(anchor="w", padx=12, pady=16)
            # Reveal canvas so the message is visible
            try:
                if not is_combo and getattr(self, "_pods_win", None):
                    self.pods_scroll_canvas.itemconfig(self._pods_win, state="normal")
            except Exception:
                pass
            return

        # ===== Use persistent canvas/row (set up in __init__) =====
        pods_row = pods_row_frame

        # »Its own harvest«: not pods but a seed bag, the peas in rows
        # beside it, and their ratio
        if _own:
            _clear_pod_row()
            def _val(sn):
                try:
                    if self._trait_hidden(sn, _sib_trait_key):
                        return "?"
                except Exception:
                    pass
                v = _norm(_lookup_trait(sn, _sib_trait_key))
                return v if v not in (None, "", "none", "unknown") else "?"
            self._render_own_bag(pid, pods, _sib_trait_key, pods_row_frame, _val,
                                 _norm, _lookup_trait, _unsown_total)
            try:
                self.pods_scroll_canvas.itemconfig(self._pods_win, state="normal")
            except Exception:
                pass
            self._schedule_auto_resize(200)
            return

        # --- render pods left-to-right with pagination (max 7 per page) ---
        grand_counter = Counter()
        highlight_id = None if _own else str(pid)

        PODS_PER_PAGE = 4
        def _pod_sort(x):
            try:
                return (0, -1 if x is None else int(x))
            except Exception:
                return (1, str(x))
        ordered_keys = sorted(pods.keys(), key=_pod_sort)
        total_pages = max(1, (len(ordered_keys) + PODS_PER_PAGE - 1) // PODS_PER_PAGE)
        # Clamp page
        if not hasattr(self, '_pods_page'): self._pods_page = 0
        # A newly selected plant: open the page with its own pod (it is
        # highlighted there); paging by hand afterwards stays as it is.
        _page_key = f"{pid}#own" if _own else str(pid)
        if getattr(self, "_pods_first_page", False):
            # (the window just opened: page 1, whatever plant it shows)
            self._pods_first_page = False
            self._pods_page_for = _page_key
            self._pods_page = 0
        elif str(getattr(self, "_pods_page_for", None)) != _page_key:
            self._pods_page_for = _page_key
            for _i, _k in enumerate(ordered_keys):
                if any(str(_c) == str(pid) for _c, _sn in pods[_k]):
                    self._pods_page = _i // PODS_PER_PAGE
                    break
        self._pods_page = max(0, min(self._pods_page, total_pages - 1))
        page_keys = ordered_keys[self._pods_page * PODS_PER_PAGE : (self._pods_page + 1) * PODS_PER_PAGE]

        # Grand counter still covers ALL pods for the total ratio
        for pidx_all in ordered_keys:
            for cid, csnap in pods[pidx_all]:
                grand_counter[_norm(_lookup_trait(csnap, _sib_trait_key))] += 1

        # Pagination nav bar — shown when >1 page. Reuses its 3 widgets
        # (prev/label/next) across renders instead of destroying and
        # rebuilding them — a page flip just calls _render_siblings
        # again, so without this, clicking "next" was tearing down and
        # recreating this same tiny, fixed-structure nav bar on every
        # single click for no real reason.
        if is_combo:
            nav_frame.pack_forget()
        else:
            try: nav_frame.pack_forget()
            except Exception: pass
        if total_pages > 1:
            if is_combo:
                # Re-pack to keep order: nav → sibs → ratio
                self.combo_sibs_inner.pack_forget()
                self.combo_ratio_frame.pack_forget()
                nav_frame.pack(side="top", anchor="w", padx=(0, 0), pady=(0, 4))
                self.combo_sibs_inner.pack(side="top", fill="x")
                self.combo_ratio_frame.pack(side="top", fill="x", pady=(6, 0))
            else:
                # Pods tab: the arrows on the head line, before the size button
                nav_frame.pack(side="left", padx=(0, 14), before=self._pods_size_btn)
            nav = nav_frame
            _tgt_s = target_sibs
            _tgt_r = target_ratio
            cur = self._pods_page
            def _go_page(p, _pid=pid, _ts=_tgt_s, _tr=_tgt_r):
                self._pods_page = p
                self._render_siblings(_pid, target_sibs=_ts, target_ratio=_tr)
            BTN_BG = "#e0dccf"
            _is_mac = getattr(self, "_is_mac", False)

            def _set_nav_btn_enabled(btn, enabled, is_mac_btn):
                try:
                    if is_mac_btn:
                        btn.state(["!disabled"] if enabled else ["disabled"])
                    else:
                        btn.configure(state="normal" if enabled else "disabled")
                except Exception:
                    pass

            _nav_state = getattr(nav, "_nav_widgets", None)
            if _nav_state is not None and _nav_state.get("is_mac") == _is_mac:
                # Reuse: same widget types as last time this nav bar was
                # built (mac vs. non-mac never changes mid-session, but
                # guard against it anyway) — just repoint each button's
                # command to the current cur/page closure and update
                # enabled state + the page-count label text.
                _nav_state["prev_btn"].configure(command=lambda: _go_page(cur - 1))
                _set_nav_btn_enabled(_nav_state["prev_btn"], cur > 0, _is_mac)
                _nav_state["label"].configure(text=f"{cur + 1} / {total_pages}")
                _nav_state["next_btn"].configure(command=lambda: _go_page(cur + 1))
                _set_nav_btn_enabled(_nav_state["next_btn"], cur < total_pages - 1, _is_mac)
            else:
                for w in nav.winfo_children():
                    w.destroy()
                if _is_mac:
                    _prev_btn = ttk.Button(nav, text="\u25c0", style="Nav.TButton",
                                           command=lambda: _go_page(cur - 1))
                    _prev_btn.pack(side="left", padx=(0, 6))
                    if cur <= 0:
                        try: _prev_btn.state(["disabled"])
                        except Exception: pass
                else:
                    _prev_btn = tk.Button(nav, text="\u25c0", command=lambda: _go_page(cur - 1),
                              bg=BTN_BG, fg="#3b2a1a", relief="flat", bd=0,
                              font=("Segoe UI", 11), padx=8,
                              state="normal" if cur > 0 else "disabled")
                    _prev_btn.pack(side="left", padx=(0, 6))
                _page_lbl = tk.Label(nav, text=f"{cur + 1} / {total_pages}",
                         bg=self.PANEL, fg=self.FG, font=("Segoe UI", 11))
                _page_lbl.pack(side="left")
                if _is_mac:
                    _next_btn = ttk.Button(nav, text="\u25b6", style="Nav.TButton",
                                           command=lambda: _go_page(cur + 1))
                    _next_btn.pack(side="left", padx=(6, 0))
                    if cur >= total_pages - 1:
                        try: _next_btn.state(["disabled"])
                        except Exception: pass
                else:
                    _next_btn = tk.Button(nav, text="\u25b6", command=lambda: _go_page(cur + 1),
                              bg=BTN_BG, fg="#3b2a1a", relief="flat", bd=0,
                              font=("Segoe UI", 11), padx=8,
                              state="normal" if cur < total_pages - 1 else "disabled")
                    _next_btn.pack(side="left", padx=(6, 0))
                nav._nav_widgets = {
                    "prev_btn": _prev_btn, "label": _page_lbl,
                    "next_btn": _next_btn, "is_mac": _is_mac,
                }

        # Pending-redraw tracker for the low-risk "no fixed 120ms guess"
        # fix below (see the reveal logic near the end of this function):
        # each card increments this when created, and _redraw_card (its
        # own rounded-corner background draw) decrements it exactly once,
        # on whichever fires first — its scheduled after(20) or an actual
        # <Configure> — since a genuinely-settled card only needs to
        # count once, not on every subsequent <Configure> a resize might
        # also trigger later. Reveal now happens the instant every card
        # currently on this page has actually redrawn, not after a fixed
        # wait guessed to probably be enough.
        _pending_redraws = [0]
        # No-op default — _redraw_card (below, inside the loop) always
        # calls this unconditionally regardless of is_combo, but the
        # real implementation is only defined further down, inside the
        # "not is_combo" branch of the reveal logic (the combo path
        # reveals through a separate, synchronous mechanism at the very
        # end of this function instead, not by waiting on card redraws
        # at all) — without this default, a combo-mode card's very first
        # redraw would raise NameError the moment it fires.
        _maybe_reveal = lambda: None

        # Whole-page reuse check: if the exact same pod/sibling set is
        # being shown again (only the highlight target or trait_mode
        # changed — e.g. browsing between siblings, or flipping the
        # Flowers/Pod color/etc. radio), update every card IN PLACE
        # instead of destroying and recreating up to 5 rounded-canvas
        # cards (each with its own background redraw) for a change that
        # doesn't touch which pods/siblings are shown at all. Any real
        # difference — a new page, or a genuinely different sibling
        # group — falls back to the full destroy-and-rebuild below,
        # unchanged from before, so correctness for that case doesn't
        # depend on any of this new logic.
        _page_sig = (self._pods_page,
                     tuple((pidx, tuple(cid for cid, _ in pods[pidx])) for pidx in page_keys))
        _existing_cards = getattr(pods_row_frame, "_pod_cards", None)
        _existing_sig = getattr(pods_row_frame, "_pod_sig", None)

        if _existing_cards is not None and _existing_sig == _page_sig:
            # ---- FAST PATH: same cards/siblings, refresh values only ----
            _took_fast_path = True
            for pidx in page_keys:
                self._refresh_pod_card_values(
                    _existing_cards[pidx], pods[pidx], _sib_trait_key,
                    highlight_id, is_combo, _norm, _lookup_trait, reduced_ratio)
            # Reveal is handled uniformly by the unchanged logic further
            # down in this function either way — it reveals as soon as
            # _pending_redraws reaches zero, which it already is here
            # since nothing in this path ever incremented it (no card
            # needed a background redraw), so no separate reveal call is
            # needed for this path specifically.
        else:
            # ---- FULL REBUILD: genuinely different page/sibling set ----
            _took_fast_path = False
            # Hide only now, right before the actual rebuild — moved
            # from unconditionally at the top of this function, since
            # the fast path above never needed anything hidden at all
            # (nothing gets torn down there). Guarded to non-combo, same
            # as pods_canvas/_win_id's own definition further up.
            try:
                if not is_combo and _win_id:
                    pods_canvas.itemconfig(_win_id, state="hidden")
            except Exception:
                pass

            if is_combo:
                # combo mode's own parent frame is already unconditionally
                # destroyed further up in this function (pre-existing,
                # untouched behavior) — so there is nothing left here to
                # reuse regardless; keep the original destroy-everything-
                # and-rebuild-everything approach for this path.
                for w in pods_row_frame.winfo_children():
                    w.destroy()
                _new_cards = {}
                for pidx in page_keys:
                    _new_cards[pidx] = self._build_pod_card(
                        pods_row, pidx, pods[pidx], mid, highlight_id, is_combo,
                        _sib_trait_key, _pending_redraws, _maybe_reveal,
                        _norm, _lookup_trait, reduced_ratio)
                pods_row_frame._pod_cards = _new_cards
                pods_row_frame._pod_sig = _page_sig
            else:
                # Per-pod cache spanning the WHOLE sibling family (mid,
                # fid) rather than just the currently-displayed page —
                # pods are static once archived, so navigating to a page
                # you've already visited earlier this session shouldn't
                # need rebuilding at all, only re-showing. Cards for
                # pages you're navigating AWAY from are hidden
                # (pack_forget), not destroyed, so they're still here to
                # bring back; only switching to a genuinely different
                # sibling family (mid/fid changed) actually discards them.
                _family_cache = getattr(pods_row_frame, "_pod_family_cache", None)
                if (_family_cache is None or _family_cache.get("mid") != mid
                        or _family_cache.get("fid") != fid
                        or _family_cache.get("seed_mode") != _seed_mode
                        or _family_cache.get("plants_len") != _plants_len):
                    # plants_len check: a new sibling could have been
                    # archived to this same family while this window
                    # stayed open (the main game running alongside it) —
                    # mid/fid alone wouldn't notice that, and a stale
                    # cache would then just be missing the new pod/sibling
                    # entirely. Same invalidation signal the pods-scan
                    # cache itself already uses, for the same reason.
                    if _family_cache is not None:
                        for _cs_old in _family_cache.get("cards", {}).values():
                            try:
                                _cs_old["card_canvas"].destroy()
                            except Exception:
                                pass
                    _family_cache = {"mid": mid, "fid": fid, "seed_mode": _seed_mode,
                                      "plants_len": _plants_len, "cards": {}}
                    pods_row_frame._pod_family_cache = _family_cache

                # Hide whatever was showing before (the OLD page's
                # cards) rather than destroying it — it stays alive in
                # _family_cache for potential reuse if navigated back to.
                for _cs_old in (_existing_cards or {}).values():
                    try:
                        _cs_old["card_canvas"].pack_forget()
                    except Exception:
                        pass

                _new_cards = {}
                _fam_cards = _family_cache["cards"]
                for pidx in page_keys:
                    if pidx in _fam_cards:
                        # Already built on an earlier visit to this page
                        # this session — bring it back into view (pack
                        # respects call order, so re-packing in
                        # page_keys order keeps left-to-right order
                        # correct regardless of what was shown before)
                        # and refresh its values in case trait_mode or
                        # the highlighted plant changed while it was
                        # hidden. No redraw, no _pending_redraws
                        # increment — it's already correctly sized.
                        cs = _fam_cards[pidx]
                        try:
                            cs["card_canvas"].pack(side="left", padx=3 if (self._pods_icon_small and not is_combo) else 6, pady=6, fill="y")
                        except Exception:
                            pass
                        self._refresh_pod_card_values(
                            cs, pods[pidx], _sib_trait_key, highlight_id,
                            is_combo, _norm, _lookup_trait, reduced_ratio)
                        _new_cards[pidx] = cs
                    else:
                        # Genuinely never built before — only these
                        # actually need the expensive path.
                        cs = self._build_pod_card(
                            pods_row, pidx, pods[pidx], mid, highlight_id,
                            is_combo, _sib_trait_key, _pending_redraws,
                            _maybe_reveal, _norm, _lookup_trait, reduced_ratio)
                        _fam_cards[pidx] = cs
                        _new_cards[pidx] = cs
                pods_row_frame._pod_cards = _new_cards
                pods_row_frame._pod_sig = _page_sig
            # Force layout to settle for every NEWLY built card RIGHT
            # NOW, once, rather than letting each one's own deferred
            # after(20, _redraw_card) discover its size only when it
            # happens to fire. Without this, a card whose content wasn't
            # laid out yet by the 20ms mark just silently waits for a
            # LATER <Configure> event instead of retrying — with several
            # new cards on a page, that can cascade toward the 400ms
            # safety-net reveal instead of the near-instant reveal a
            # settled layout gets on the very first attempt. Doesn't
            # touch the flicker-avoidance behavior of the redraw
            # mechanism itself (still the same deferred-first-pass
            # approach) — just ensures the numbers it reads are already
            # correct the first time it reads them. Harmless no-op for
            # reused cards too — their layout was already settled long
            # ago.
            try:
                pods_row_frame.update_idletasks()
            except Exception:
                pass


        # --- inline ratio section below pods ---
        if grand_counter:
            ordered_total = sorted(grand_counter.items(), key=lambda kv: (-kv[1], str(kv[0])))
            counts_total  = [cnt for _name, cnt in ordered_total]
            ratio_text    = f"Sibling ratio: {pretty_ratio(counts_total)}"
        else:
            ratio_text = "Sibling ratio: —"

        law_parts = []
        try:
            if isinstance(sel, dict):
                _l2r = sel.get("law2_ratio"); _l2t = sel.get("law2_trait")
                _l3r = sel.get("law3_ratio"); _l3t = sel.get("law3_traits")
            else:
                _l2r = getattr(sel,"law2_ratio",None); _l2t = getattr(sel,"law2_trait",None)
                _l3r = getattr(sel,"law3_ratio",None); _l3t = getattr(sel,"law3_traits",None)
            if _l2r: law_parts.append(f"Segregation: {_l2r}" + (f"  ({_l2t})" if _l2t else ""))
            if _l3r: law_parts.append(f"Assortment: {_l3r}"  + (f"  ({_l3t})" if _l3t else ""))
        except Exception:
            pass

        # what the family count shows (the tutorial's Cyril reads it)
        try:
            self._family_counts = (str(pid), _sib_trait_key,
                                   {k: v for k, v in grand_counter.items() if k != "?"})
        except Exception:
            pass
        _unknown_total = grand_counter.pop("?", 0)
        _notes = []
        if _unsown_total:
            _notes.append(f"incl. {_unsown_total} harvested seed{'s' if _unsown_total != 1 else ''} "
                          "not sown (dashed)")
        if is_combo:
            ordered_combo = sorted(grand_counter.items(), key=lambda kv: (-kv[1], str(kv[0])))
            self._render_ratio_box(self.combo_ratio_frame, _sib_trait_key, ordered_combo,
                                   sum(grand_counter.values()), law_parts, compact=True,
                                   title="Sibling ratio", unknown=_unknown_total, notes=_notes,
                                   plants=[sn for lst in pods.values() for _c, sn in lst])
        else:
            # Pods tab: render ratio inline in pods_row, right after the last pod card
            try:
                ordered_pods = sorted(grand_counter.items(), key=lambda kv: (-kv[1], str(kv[0])))
                # Destroy any previous ratio_inline first — this frame is
                # ALWAYS rebuilt (unlike the pod cards above, which may
                # now be reused), so without this it would silently
                # accumulate a new, duplicate ratio box appended to
                # pods_row on every single fast-path render, since that
                # path no longer wipes pods_row_frame's children first.
                _old_ratio_inline = getattr(pods_row_frame, "_ratio_inline", None)
                if _old_ratio_inline is not None:
                    try:
                        _old_ratio_inline.destroy()
                    except Exception:
                        pass
                ratio_inline = tk.Frame(pods_row, bg=self.PANEL)
                ratio_inline.pack(side="left", padx=(16, 10), pady=8, anchor="n")
                pods_row_frame._ratio_inline = ratio_inline
                if getattr(self, "_starter_pod", False):
                    tk.Label(ratio_inline, text="A starter seed:\nnothing is known\nof its pod mates.",
                             bg=self.PANEL, fg=self.MUTED, justify="left",
                             font=("Segoe UI", 11, "italic")).pack(anchor="w", padx=10, pady=(4, 8))
                else:
                    self._render_ratio_box(ratio_inline, _sib_trait_key, ordered_pods,
                                           sum(grand_counter.values()), law_parts, compact=True,
                                           unknown=_unknown_total, notes=_notes,
                                           plants=[sn for lst in pods.values() for _c, sn in lst])
                # even margins all round (the tutorial outlines this box)
                for _ch in ratio_inline.winfo_children():
                    try:
                        _ch.pack_configure(padx=10, pady=(4, 8))
                    except Exception:
                        pass
            except Exception:
                pass

        # --- auto-extend vertically to fit tallest pod ---
        try:
            pods_row.update_idletasks()
            max_h = 0
            pod_total_w = 0
            for card_canvas in pods_row.winfo_children():
                # Skip the ratio_inline frame (it's a plain Frame, not a Canvas card)
                if not isinstance(card_canvas, tk.Canvas):
                    continue
                if not card_canvas.winfo_manager():
                    continue                 # a card of another page (kept, hidden)
                h = card_canvas.winfo_reqheight()
                w = card_canvas.winfo_reqwidth()
                if h > max_h: max_h = h
                pod_total_w += w + 20
            if max_h:
                # Don't force canvas taller than needed — let scrollbar handle overflow
                try:
                    visible_h = self.pods_scroll_canvas.winfo_height()
                    pods_canvas.configure(height=max(max_h + 40, visible_h))
                except Exception:
                    pods_canvas.configure(height=max_h + 40)
            if is_combo:
                self._combo_pods_w = pod_total_w
                # Measure actual total height of combo right column content
                try:
                    pods_row.update_idletasks()
                    ratio_h = self.combo_ratio_frame.winfo_reqheight()
                    nav_h = self.combo_nav_frame.winfo_reqheight() if self.combo_nav_frame.winfo_ismapped() else 0
                    self._combo_pods_h = max_h + ratio_h + nav_h + 80
                except Exception:
                    self._combo_pods_h = max_h + 200
                # Refresh outer unified canvas scrollregion
                try:
                    self._update_combo_scrollregion()
                except Exception:
                    pass
            else:
                # pod_total_w is only the card canvases; cap to ~5 cards for sane window sizing
                self._pods_content_w = min(pod_total_w + 160, 5 * 190 + 260)  # room for the ratio box
                self._pods_content_h = max_h + 160
                # Propagate vertical scroll to all pod children
                try:
                    def _bind_vscroll(w):
                        def _vw(e):
                            try:
                                self.pods_scroll_canvas.yview_scroll(int(-1*(e.delta/120)), "units")
                            except Exception:
                                pass
                        w.bind("<MouseWheel>", _vw, add="+")
                        w.bind("<Button-4>", lambda e: self.pods_scroll_canvas.yview_scroll(-1,"units"), add="+")
                        w.bind("<Button-5>", lambda e: self.pods_scroll_canvas.yview_scroll( 1,"units"), add="+")
                        for child in w.winfo_children():
                            _bind_vscroll(child)
                    _bind_vscroll(self.pods_row)
                except Exception:
                    pass
        except Exception:
            pass
        # Reveal pods canvas once every card on this page has actually
        # finished its rounded-corner redraw (tracked via
        # _pending_redraws above), instead of a fixed 120ms guess at how
        # long that probably takes — reveals as soon as it's genuinely
        # ready, and never later than necessary either.
        #
        # Fast path (_took_fast_path) skips all of this entirely — no
        # card was rebuilt, so there's nothing to wait for and nothing
        # was ever actually hidden mid-rebuild. Before this, a "Loading…"
        # label still got created and then immediately destroyed again
        # within the same synchronous call every single time (since
        # _pending_redraws stays at 0 for a fast-path render, _maybe_reveal
        # fires straight away) — invisible to the user either way since Tk
        # never got a chance to actually paint it, but still a real,
        # pointless widget create+destroy on every trait-mode switch or
        # highlight change.
        if _took_fast_path:
            try:
                if not is_combo and getattr(self, "_pods_win", None):
                    self.pods_scroll_canvas.itemconfig(self._pods_win, state="normal")
            except Exception:
                pass
            return
        try:
            if not is_combo and getattr(self, "_pods_win", None):
                # Show a placeholder while cards finish rendering
                _loading_lbl = None
                try:
                    _loading_lbl = tk.Label(
                        self.pods_scroll_canvas,
                        text="Loading…", fg=self.MUTED, bg=self.PANEL,
                        font=("Segoe UI", 11))
                    _loading_lbl.place(relx=0.5, rely=0.5, anchor="center")
                except Exception:
                    pass

                _revealed = [False]

                def _reveal(_lbl=_loading_lbl):
                    if _revealed[0]:
                        return
                    _revealed[0] = True
                    try:
                        if _lbl:
                            _lbl.destroy()
                    except Exception:
                        pass
                    try:
                        self.pods_scroll_canvas.itemconfig(
                            self._pods_win, state="normal")
                    except Exception:
                        pass
                    self._schedule_auto_resize(200)

                def _maybe_reveal():
                    if _pending_redraws[0] <= 0:
                        _reveal()

                # Safety net only — reveals unconditionally after 400ms
                # even if the counter never reaches zero for some
                # unexpected reason (e.g. a card's <Configure> never
                # fires again after an initial "not ready yet" skip).
                # _reveal()'s own _revealed guard makes this a no-op if
                # _maybe_reveal already triggered the real reveal first.
                self.after(400, _reveal)

                # In case every card already finished before this point
                # (e.g. a page with cards that all had size ready on
                # their very first after(20) fire, which can easily
                # happen before this line even runs).
                _maybe_reveal()
                return   # skip the synchronous reveal and resize below
        except Exception:
            pass
        # Fallback (combo or no _pods_win): reveal synchronously
        try:
            if not is_combo and getattr(self, "_pods_win", None):
                self.pods_scroll_canvas.itemconfig(self._pods_win, state="normal")
        except Exception:
            pass
        # Reveal combo right column now that all widgets are in place
        try:
            if is_combo:
                self._combo_right.pack(side="left", fill="both", padx=(6, 0))
        except Exception:
            pass
        # For combo, trigger resize now (non-combo exits early via return above)
        if is_combo:
            self._schedule_auto_resize(200)

    def _greyscale_icon_from_path(self, path, sx=1, sy=1):
        """Load an icon from file path, convert to greyscale, return
        PhotoImage or None — cached by (path, sx, sy) on
        self._icon_pil_cache (same cache _icon_for_snap's _pil_load
        uses), since this is called anew for every icon in every ratio
        box on every render otherwise, repeatedly re-decoding and
        re-desaturating the same handful of files."""
        if not path or not _PIL_AVAILABLE:
            return None
        cache_key = ("grey", path, sx, sy)
        cache = getattr(self, "_icon_pil_cache", None)
        if cache is not None:
            cached = cache.get(cache_key)
            if cached is not None:
                return cached
        try:
            pil_img = Image.open(path).convert("RGBA")
            if sx != 1 or sy != 1:
                w, h = pil_img.size
                pil_img = pil_img.resize((max(1, int(w * sx)), max(1, int(h * sy))), Image.LANCZOS)
            # Desaturate: convert to L then back to RGBA to preserve alpha
            r, g, b, a = pil_img.split()
            grey_rgb = ImageOps.grayscale(pil_img.convert("RGB"))
            grey_rgba = Image.merge("RGBA", (grey_rgb, grey_rgb, grey_rgb, a))
            result = _PILImageTk.PhotoImage(grey_rgba)
        except Exception:
            result = None
        if result is not None and cache is not None:
            cache[cache_key] = result
        return result

    def _render_ratio_box(self, parent, tkey, ordered, total, law_parts, compact=False, title="Total ratio", font_scale=1.0,
                          unknown=0, notes=(), plants=None):
        """Render the full ratio box + icon/count row into `parent` frame.
        `unknown`: plants left out because the trait isn't discovered yet."""
        def _fs(base): return int(round(base * font_scale))
        ordered = [(v, c) for v, c in ordered if v not in ("?", "unknown", "none", "")]
        # Pod colour pictures in the plants' own (most common, known) pod
        # shape — like the pod cards — not a default shape
        _shape_for = {}
        if tkey == "pod_color" and plants:
            _sc = {}
            for _sn in plants:
                try:
                    _vt = self._visible_traits(_sn)
                    _c = str(_vt.get("pod_color", "")).strip().lower()
                    _s = str(_vt.get("pod_shape", "")).strip().lower()
                    if _c and _s:
                        _sc.setdefault(_c, Counter())[_s] += 1
                except Exception:
                    pass
            _shape_for = {c_: cnt.most_common(1)[0][0] for c_, cnt in _sc.items()}

        counts = [c for _, c in ordered]
        if total > 0 and counts:
            if len(counts) == 2 and counts[1] > 0:
                x = round(counts[0] / counts[1], 2)
                ratio_str = f"{x:.2f}".replace(".", ",") + ":1"
            elif len(counts) == 2:
                ratio_str = "all dominant"
            else:
                import math
                def _gcd2(a, b): return a if b == 0 else _gcd2(b, a % b)
                g2 = counts[0]
                for c in counts[1:]: g2 = _gcd2(g2, c)
                ratio_str = " : ".join(str(c // g2) for c in counts)
            pct_parts = [f"{v*100/total:.1f}%" for v in counts]
        else:
            ratio_str = "—"
            pct_parts = []

        top_pad   = (6, 2)  if compact else (16, 4)
        box_pad   = (10, 6) if compact else (30, 12)
        box_ipad  = 8       if compact else 24
        box_ipady = 6       if compact else 12
        ratio_fs  = _fs(16  if compact else 24)
        pct_fs    = _fs(9   if compact else 10)
        sep_fs    = _fs(12  if compact else 16)
        cnt_fs    = _fs(10  if compact else 12)
        ttl_fs    = _fs(9   if compact else 11)
        icon_pad  = 4       if compact else 8
        icon_sc   = 1

        # Wrap everything in a sub-frame so the group is left-aligned
        # but items inside are centred relative to each other
        grp = tk.Frame(parent, bg=self.PANEL)
        grp.pack(anchor="w", padx=(12, 0))

        tk.Label(grp, text=title,
                 bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", ttl_fs)).pack(pady=top_pad)

        box = tk.Frame(grp, bg="#fbf7ee",
                       highlightthickness=2, highlightbackground="#e0dccf")
        box.pack(pady=(0, box_pad[1]), ipadx=box_ipad, ipady=box_ipady)

        tk.Label(box, text=ratio_str,
                 bg="#fbf7ee", fg=self.FG,
                 font=("Segoe UI", ratio_fs, "bold"),
                 anchor="center").pack(pady=(2, 0))

        if pct_parts:
            tk.Label(box, text="  /  ".join(pct_parts),
                     bg="#fbf7ee", fg=self.MUTED,
                     font=("Segoe UI", pct_fs),
                     anchor="center").pack(pady=(2, 4))

        # Icon + count row — centred within the sub-frame
        if ordered and total > 0:
            icon_row = tk.Frame(grp, bg=self.PANEL)
            icon_row.pack(pady=(0, 4))
            self._img_refs = getattr(self, "_img_refs", [])
            for i, (val_name, count) in enumerate(ordered):
                if i > 0:
                    tk.Label(icon_row, text=" : ",
                             bg=self.PANEL, fg=self.FG,
                             font=("Segoe UI", sep_fs, "bold")).pack(side="left")
                cell = tk.Frame(icon_row, bg=self.PANEL)
                cell.pack(side="left", padx=icon_pad)
                if tkey == "pod_shape":
                    dummy = {"traits": {"pod_shape": val_name, "pod_color": "green"}}
                elif tkey == "pod_color" and _shape_for.get(str(val_name).lower()):
                    dummy = {"traits": {"pod_color": val_name,
                                        "pod_shape": _shape_for[str(val_name).lower()]}}
                else:
                    dummy = {"traits": {tkey: val_name}}
                try:
                    if tkey == "pod_shape":
                        s = str(val_name).lower()
                        s = "constricted" if "constrict" in s else ("inflated" if "inflate" in s else s)
                        try:
                            _p = pod_shape_icon_path(s, "green")
                        except Exception:
                            _p = ""
                        im = self._greyscale_icon_from_path(_p, sx=icon_sc, sy=icon_sc) if _p else None
                        if im is None:
                            im = self._icon_for_snap(tkey, dummy, sx=icon_sc, sy=icon_sc)
                    else:
                        im = self._icon_for_snap(tkey, dummy, sx=icon_sc, sy=icon_sc)
                except Exception:
                    im = None
                if im is not None:
                    self._img_refs.append(im)
                    c = tk.Canvas(cell, width=im.width(), height=im.height(),
                                  bg=self.PANEL, highlightthickness=0)
                    c.pack()
                    c.create_image(0, 0, anchor="nw", image=im)
                else:
                    tk.Label(cell, text=val_name,
                             bg=self.PANEL, fg=self.MUTED,
                             font=("Segoe UI", _fs(11))).pack()
                tk.Label(cell, text=str(count),
                         bg=self.PANEL, fg=self.FG,
                         font=("Segoe UI", cnt_fs, "bold")).pack(pady=(2, 0))

        if unknown:
            tk.Label(grp, text=f"{total} known of {total + unknown}",
                     bg=self.PANEL, fg=self.FG,
                     font=("Segoe UI", _fs(11), "bold")).pack(pady=(4, 0))
            tk.Label(grp, text=f"{unknown} not yet discovered",
                     bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", _fs(11))).pack()
        for nt in notes or ():
            tk.Label(grp, text=nt, bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", _fs(11)), wraplength=160,
                     justify="center").pack(pady=(2, 0))

        for lp in law_parts:
            tk.Label(grp, text=lp,
                     bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", _fs(12), "italic")).pack(pady=(4, 0))

    def _collect_segregation_contributors(self, pid, tkey):
        """Replicate the Law 2 family-signature filter for `tkey`.

        Returns (dom_pheno, rec_pheno, total_dom, total_rec, families) where
        families is a list of dicts sorted by n descending:
          { mid, fid, mid_gen, fid_gen, dom, rec, n }

        Returns (None, None, 0, 0, []) when tkey has no locus mapping or
        insufficient pedigree data is available.
        """
        from collections import defaultdict

        trait_to_locus = {
            "flower_color": "A", "pod_color": "Gp", "seed_color": "I",
            "seed_shape":   "R", "plant_height": "Le",
        }
        loc = trait_to_locus.get(tkey)
        if not loc:
            return None, None, 0, 0, []

        snap = self._get_snap(pid)
        if not snap:
            return None, None, 0, 0, []

        plants = (getattr(self.app, "archive", {}).get("plants", {})
                  if hasattr(self, "app") else {})
        # (imported plants and their offspring don't count: plant_export.py)
        try:
            import plant_export as _pe
            plants = _pe.without_imported(plants, _pe.app_imported_ids(self.app))
        except Exception:
            pass

        # ---- local helpers (mirrors module-level test_mendelian_laws) ----
        def _geno(s):
            try:
                g = s.get("genotype") or {} if isinstance(s, dict) else getattr(s, "genotype", None) or {}
                return dict(g) if isinstance(g, dict) else {}
            except Exception:
                return {}

        def _parents(s):
            if isinstance(s, dict):
                return s.get("mother_id"), s.get("father_id")
            return getattr(s, "mother_id", None), getattr(s, "father_id", None)

        def _get_s(pid_):
            if pid_ in (None, "", -1): return None
            for k in [pid_, str(pid_)]:
                if k in plants: return plants[k]
            try:
                k = int(pid_)
                if k in plants: return plants[k]
            except Exception:
                pass
            return None

        def _fam_sig(parent_s, gp_m, gp_f):
            """Canonical signature: parent heterozygous, grandparents homozygous."""
            pg = _geno(parent_s)
            p_pair = pg.get(loc)
            if not (isinstance(p_pair, (list, tuple)) and len(p_pair) >= 2): return None
            if p_pair[0] == p_pair[1]: return None          # parent must be Aa
            gm_g = _geno(gp_m); gf_g = _geno(gp_f)
            m_pair = gm_g.get(loc); f_pair = gf_g.get(loc)
            if not (isinstance(m_pair, (list, tuple)) and len(m_pair) >= 2 and
                    isinstance(f_pair, (list, tuple)) and len(f_pair) >= 2):
                return None
            if m_pair[0] != m_pair[1] or f_pair[0] != f_pair[1]: return None  # gp must be AA/aa
            def _canon(pair): return "".join(sorted([str(pair[0]), str(pair[1])]))
            return tuple(sorted([_canon(m_pair), _canon(f_pair)]))

        # ---- derive reference parent + family signature from selected plant ----
        ref_mid, _ = _parents(snap)
        parent_s = _get_s(ref_mid)
        if not parent_s: return None, None, 0, 0, []
        gp_mid, gp_fid = _parents(parent_s)
        gp_m = _get_s(gp_mid); gp_f = _get_s(gp_fid)
        if not (gp_m and gp_f): return None, None, 0, 0, []

        fam_sig = _fam_sig(parent_s, gp_m, gp_f)
        if fam_sig is None: return None, None, 0, 0, []

        parent_traits = (parent_s.get("traits", {}) if isinstance(parent_s, dict)
                         else getattr(parent_s, "traits", {}) or {})
        dom_pheno = str(parent_traits.get(tkey, "")).strip().lower()

        # ---- scan every archive plant ----
        fam_data  = defaultdict(lambda: {"dom": 0, "rec": 0})
        all_phenos = set()
        total_dom = total_rec = 0

        for csnap in plants.values():
            if isinstance(csnap, dict) and not csnap.get("alive", True):
                continue
            smid, sfid = _parents(csnap if isinstance(csnap, dict) else {})
            if smid in (None, "", -1) or sfid in (None, "", -1): continue

            pm = _get_s(smid); pf = _get_s(sfid)
            if not pm or not pf: continue

            # both parents must be heterozygous at loc
            pgm = _geno(pm); pgf = _geno(pf)
            pair_m = pgm.get(loc); pair_f = pgf.get(loc)
            if not (isinstance(pair_m, (list, tuple)) and len(pair_m) >= 2 and
                    isinstance(pair_f, (list, tuple)) and len(pair_f) >= 2): continue
            if len(set(pair_m[:2])) != 2 or len(set(pair_f[:2])) != 2: continue

            # check family signature for both parents
            gpm_mid, gpm_fid = _parents(pm); gpf_mid, gpf_fid = _parents(pf)
            gp_mm = _get_s(gpm_mid); gp_mf = _get_s(gpm_fid)
            gp_fm = _get_s(gpf_mid); gp_ff = _get_s(gpf_fid)
            sig_m = _fam_sig(pm, gp_mm, gp_mf) if (gp_mm and gp_mf) else None
            sig_f = _fam_sig(pf, gp_fm, gp_ff) if (gp_fm and gp_ff) else None
            if sig_m != fam_sig or sig_f != fam_sig: continue

            # classify phenotype (undiscovered: left out, counted apart)
            if self._trait_hidden(csnap, tkey):
                self._seg_unknown = getattr(self, "_seg_unknown", 0) + 1
                continue
            try:
                ct = (csnap.get("traits", {}) if isinstance(csnap, dict)
                      else getattr(csnap, "traits", {}) or {})
            except Exception:
                ct = {}
            ph = str(ct.get(tkey, "")).strip().lower()
            if not ph: continue
            all_phenos.add(ph)

            key = (smid, sfid)
            if ph == dom_pheno:
                fam_data[key]["dom"] += 1
                total_dom += 1
            else:
                fam_data[key]["rec"] += 1
                total_rec += 1

        rec_candidates = all_phenos - {dom_pheno}
        rec_pheno = next(iter(rec_candidates), "recessive") if rec_candidates else "recessive"

        # ---- build sorted families list ----
        families = []
        for (fm_id, ff_id), counts in fam_data.items():
            pm_s = _get_s(fm_id); pf_s = _get_s(ff_id)
            def _gen(s):
                if s is None: return "?"
                return (s.get("generation", "?") if isinstance(s, dict)
                        else getattr(s, "generation", "?"))
            families.append({
                "mid": fm_id, "fid": ff_id,
                "mid_gen": _gen(pm_s), "fid_gen": _gen(pf_s),
                "dom": counts["dom"], "rec": counts["rec"],
                "n": counts["dom"] + counts["rec"],
            })
        families.sort(key=lambda f: -f["n"])
        return dom_pheno, rec_pheno, total_dom, total_rec, families

    def _toggle_ratio_font_size(self):
        """Toggle Pooled Ratio tab between normal and enlarged font sizes."""
        self._ratio_font_large = not getattr(self, "_ratio_font_large", False)
        self._ratio_size_btn.config(
            text="－" if self._ratio_font_large else "＋")
        pid_ = (getattr(self, "_pods_pid", None) or
                getattr(self, "current_pid", None))
        if pid_:
            self._render_ratio_tab(pid_)

    def _diagram_seen(self, pid, key):
        """What the plant's own (self-pollinated) offspring showed in the
        garden: {form: n} (seed traits: its own harvested peas)."""
        out = {}
        try:
            import missions as _ms
            plants = _ms._all_plants(self.app, include_imported=True)
            if key in SEED_TRAITS:
                for r in (_ms._pod_seeds(self.app).get(str(pid)) or []):
                    d = r.get("donor")
                    if d not in (None, "") and str(d) != str(pid):
                        continue
                    v = r.get(key)
                    if v:
                        out[v] = out.get(v, 0) + 1
            else:
                for s_ in plants.values():
                    if s_.get("mom") == str(pid) and s_.get("dad") in (None, str(pid)):
                        v = _ms._known(s_, key)
                        if v:
                            v = "dwarf" if v == "short" else v
                            out[v] = out.get(v, 0) + 1
        except Exception:
            pass
        return out

    def _render_diagram_tab(self, pid):
        """The Inheritance view: how the plant got its alleles for one trait
        and what its own seeds will carry — only once the genotype was
        revealed (it shows what the game otherwise keeps hidden)."""
        frame = self.diagram_tab_frame
        for w in frame.winfo_children():
            w.destroy()
        self._style_section_btns()
        if not getattr(self.app, "_genotype_revealed", False):
            box = tk.Frame(frame, bg=self.PANEL)
            box.pack(fill="both", expand=True, padx=self.PAD, pady=30)
            tk.Label(box, text="\U0001F512  Inheritance", bg=self.PANEL, fg=self.FG,
                     font=("Segoe UI", 15, "bold")).pack(anchor="w")
            tk.Label(box, text=("A diagram of how this plant got its alleles from its parents, and "
                                "what its own seeds will carry: genotype and phenotype, as Mendel "
                                "worked them out.\n\nIt shows the plants' genotypes, so it opens "
                                "only once the genotype has been revealed (»Reveal genotype«). "
                                "After that, no mission can be completed in this garden."),
                     bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 11), wraplength=520,
                     justify="left").pack(anchor="w", pady=(6, 0))
            return
        if not pid:
            tk.Label(frame, text="Select a plant to see its inheritance.", bg=self.PANEL,
                     fg=self.MUTED, font=("Segoe UI", 11)).pack(pady=40)
            return
        try:
            import inheritance_diagram as _idg
        except Exception:
            return
        live = None
        try:
            live = next((t.plant for t in getattr(self.app, "tiles", []) or []
                         if getattr(t, "plant", None) is not None
                         and str(getattr(t.plant, "id", "")) == str(pid)), None)
        except Exception:
            live = None
        live_geno = (getattr(live, "genotype", None) or {}) if live is not None else None
        # the trait: the one chosen in »Trait shown« (as the tree, pods and ratios)
        _mk = {"seed shape": "seed_shape", "seed color": "seed_color", "flowers": "flower_color",
               "height": "plant_height", "pod shape": "pod_shape", "pod color": "pod_color",
               "flower position": "flower_position"}
        try:
            key = _mk.get((self.trait_mode.get() or "Flowers").lower(), "flower_color")
        except Exception:
            key = "flower_color"
        spec = _idg.build_spec(self._get_snap, pid, key, live_geno=live_geno,
                               seen=self._diagram_seen(pid, key))
        if spec is None:
            tk.Label(frame, text="No genotype recorded for this plant.", bg=self.PANEL,
                     fg=self.MUTED, font=("Segoe UI", 11)).pack(pady=30)
            return
        holder = tk.Frame(frame, bg=self.CARD, highlightthickness=1, highlightbackground="#d9cdb4")
        holder.pack(padx=self.PAD, pady=(8, self.PAD), anchor="nw")
        _idg.draw_tk(holder, spec, self.CARD).pack(padx=8, pady=8)

    def _render_ratio_tab(self, pid):
        """Populate the Pooled Ratio tab: the pool this plant belongs to (its
        family marked in the pool's table), and the 9 : 3 : 3 : 1 pool."""
        frame = self.ratio_tab_frame
        if not pid:
            for w in frame.winfo_children():
                w.destroy()
            frame._ratio_wrapper = None
            tk.Label(frame, text="Select a plant to see its ratio.",
                     bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 11)).pack(pady=40)
            return
        snap = self._get_snap(pid)
        if not snap:
            for w in frame.winfo_children():
                w.destroy()
            frame._ratio_wrapper = None
            tk.Label(frame, text="No data.", bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", 11)).pack(pady=40)
            return
        def g(k, d=None): return snap.get(k, d) if isinstance(snap, dict) else getattr(snap, k, d)

        from collections import Counter
        try:
            mode = (self.trait_mode.get() or "Flowers").lower()
        except Exception:
            mode = "flowers"
        trait_map = {
            "flowers": "flower_color", "pod color": "pod_color",
            "pod shape": "pod_shape",  "seed color": "seed_color",
            "seed shape": "seed_shape","height": "plant_height",
        }
        tkey = trait_map.get(mode, "flower_color")
        mid, fid = g("mother_id"), g("father_id")
        plants = self.app.archive.get("plants", {}) if hasattr(self, "app") else {}

        # ── Scrollable wrapper ────────────────────────────────────────────
        # Reused across renders for the SAME plant (only the sections
        # further down get rebuilt) — unlike the pods/tree cases, this
        # tab's actual CONTENT genuinely changes with trait_mode (which
        # families qualify, every count and ratio shown), so there's no
        # equivalent to those two "just swap the icon" fast paths here.
        # But the outer Canvas/Scrollbar/mousewheel-binding boilerplate
        # itself doesn't depend on trait_mode or which plant at all —
        # rebuilding THAT on every single switch was pure waste, so only
        # the wrapper is kept alive; the sections inside still rebuild
        # every time, same as before.
        _wrapper = getattr(frame, "_ratio_wrapper", None)
        if _wrapper is not None:
            scroll_canvas = _wrapper["scroll_canvas"]
            inner = _wrapper["inner"]
            for w in inner.winfo_children():
                w.destroy()
        else:
            for w in frame.winfo_children():
                w.destroy()
            scroll_canvas = tk.Canvas(frame, bg=self.PANEL, highlightthickness=0)
            vscroll = tk.Scrollbar(frame, orient="vertical", command=scroll_canvas.yview)
            vscroll.pack(side="right", fill="y")
            scroll_canvas.pack(side="left", fill="both", expand=True)
            scroll_canvas.configure(yscrollcommand=vscroll.set)
            inner = tk.Frame(scroll_canvas, bg=self.PANEL)
            inner_win = scroll_canvas.create_window((0, 0), window=inner, anchor="nw")
            inner.bind("<Configure>",
                       lambda e: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all")))
            scroll_canvas.bind("<Configure>",
                               lambda e: scroll_canvas.itemconfig(inner_win, width=e.width))
            def _mwheel(e):
                scroll_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
            def _mwheel_lin_up(e):
                scroll_canvas.yview_scroll(-1, "units")
            def _mwheel_lin_dn(e):
                scroll_canvas.yview_scroll(1, "units")

            def _bind_scroll(widget):
                """Recursively bind mousewheel on widget and all descendants."""
                widget.bind("<MouseWheel>", _mwheel, add="+")
                widget.bind("<Button-4>",   _mwheel_lin_up, add="+")
                widget.bind("<Button-5>",   _mwheel_lin_dn, add="+")

            for _w in (scroll_canvas, inner):
                _bind_scroll(_w)
            # Re-bind after inner content is populated
            inner.bind("<Configure>",
                       lambda e: [scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all")),
                                   _bind_all_children(inner, _bind_scroll)],
                       add="+")

            def _bind_all_children(w, fn):
                fn(w)
                for child in w.winfo_children():
                    _bind_all_children(child, fn)

            frame._ratio_wrapper = {"scroll_canvas": scroll_canvas, "inner": inner}

        _rfs = 1.4 if getattr(self, "_ratio_font_large", False) else 1.0
        def _fs(base): return int(round(base * _rfs))

        SEP_BG     = "#e0dccf"
        HDR_FONT   = ("Segoe UI", _fs(11), "bold")
        NOTE_FONT  = ("Segoe UI", _fs(11))
        GREEN_NOTE = "#4f7a2a"

        def _sep():
            tk.Frame(inner, height=1, bg=SEP_BG).pack(fill="x", padx=12, pady=8)

        # This plant's own family, then the pool it belongs to — counted by
        # the »Unlock Laws« wizard's own rules (test_mendelian_laws), so the
        # numbers here always match it: a hybrid (F1) of two proven true
        # breeders → the pooled hybrids (Law of Dominance); otherwise the
        # pooled 3 : 1 of the grandchildren (Law of Segregation). The
        # plant's family is marked in the pool's table, or — not pooled —
        # shown in one line with the reason.
        fam = self._own_family(pid, mid, fid, tkey, plants)
        pools = self._law_pools(pid)
        if mid in (None, "", -1) and fid in (None, "", -1):
            self._starter_note(inner, NOTE_FONT, HDR_FONT)
        elif self._is_f1_for(mid, fid, tkey):
            self._render_f1_pool(inner, pid, tkey, mid, fid, pools, _fs, HDR_FONT,
                                 NOTE_FONT, GREEN_NOTE, _rfs, fam=fam)
        else:
            self._render_seg_pool(inner, pid, tkey, mid, fid, pools, fam, _fs, HDR_FONT,
                                  NOTE_FONT, GREEN_NOTE, _rfs, g, plants)

        # a grandchild (F2) of a double cross: the 9 : 3 : 3 : 1 pool
        try:
            self._render_dihybrid_pool(inner, pid, tkey, pools, _fs, HDR_FONT, NOTE_FONT,
                                       GREEN_NOTE, _rfs, _sep, fam=fam)
        except Exception:
            import logging
            logging.debug("dihybrid pool", exc_info=True)

    MARK_BG = "#f3e2ad"          # this plant's family in a pool's table (gold, as its ring in the tree)

    def _family_table(self, sec2, families, dom_lbl, rec_lbl, sci_dom, sci_rec, sci_total,
                      _fs, n_fam=None, value_cols=None, totals=None, with_ratio=True):
        """The table of the families pooled (Pooled Ratio tab): one row per
        parent pair, then the totals. A row with "aside": True (its family
        showed both forms) is listed but not counted; the row with "mark":
        True is this plant's own family (gold, first, »◀ this plant«); "more":
        its plants that haven't shown the trait yet (»+n« beside N).
        value_cols: [(header, key)] (default: the two forms, "dom" / "rec");
        totals: {key: n} for them."""
        if n_fam is None:
            n_fam = sum(1 for f in families if not f.get("aside"))
        if value_cols is None:
            value_cols = [(dom_lbl, "dom"), (rec_lbl, "rec")]
            totals = {"dom": sci_dom, "rec": sci_rec}
        totals = totals or {}
        families = sorted(families, key=lambda f: (not f.get("mark"), bool(f.get("aside")),
                                                   -int(f.get("n", 0) or 0)))
        try:
            import plant_id as _pidm
            _pid_ph = _pidm.photo(sec2, 16)
        except Exception:
            _pid_ph = None
        tbl = tk.Frame(sec2, bg=self.PANEL)
        tbl.pack(fill="x")
        COLS = [("Mother", "w", 70), ("Father", "w", 70), ("Gen ♀/♂", "w", 80)]
        COLS += [(h, "e", 58 if len(value_cols) > 2 else 70) for h, _k in value_cols]
        COLS += [("N", "e", 56)]
        if with_ratio:
            COLS += [("Ratio", "e", 84)]
        COLS += [("", "w", 10)]                         # (»◀ this plant«)
        HDR_ROW_FONT = ("Segoe UI", _fs(11), "bold")
        DATA_ROW_FONT = ("Consolas", _fs(11))
        MARK_FONT = ("Consolas", _fs(11), "bold")
        TOT_ROW_FONT = ("Segoe UI", _fs(11), "bold")
        for ci, (_h, _a, minw) in enumerate(COLS):
            tbl.columnconfigure(ci, minsize=minw, weight=0)
        hdr_bg = "#e8dfc9"
        for ci, (hdr_txt, anc, _m) in enumerate(COLS):
            tk.Label(tbl, text=hdr_txt, bg=hdr_bg, fg=self.MUTED, font=HDR_ROW_FONT,
                     anchor=anc, padx=6, pady=4).grid(row=0, column=ci, sticky="ew")

        def _ratio(d, r):
            if r > 0:
                return f"{d / r:.2f}:1".replace(".", ",")
            return "all dom." if d > 0 else "—"
        for ri, fam in enumerate(families):
            mark = bool(fam.get("mark"))
            row_bg = self.MARK_BG if mark else (self.CARD if ri % 2 == 0 else "#fbf7ee")
            n_txt = str(fam.get("n", 0))
            if fam.get("more"):
                n_txt += f" +{fam['more']}"
            vals = [str(fam["mid"]), str(fam["fid"]), f"{fam['mid_gen']} / {fam['fid_gen']}"]
            vals += [str(fam.get(k, 0)) for _h, k in value_cols]
            vals += [n_txt]
            if with_ratio:
                vals += ["set aside" if fam.get("aside") else
                         _ratio(int(fam.get("dom", 0)), int(fam.get("rec", 0)))]
            vals += ["◀ this plant" if mark else ""]
            for ci, (val, (_h, anc, _m)) in enumerate(zip(vals, COLS)):
                _kw = {}
                if ci in (0, 1) and _pid_ph is not None:      # Mother, Father: plant numbers
                    _kw = {"image": _pid_ph, "compound": "left"}
                last = ci == len(COLS) - 1
                lb = tk.Label(tbl, text=val, bg=(self.PANEL if last else row_bg),
                              fg=(self.MUTED if fam.get("aside") else
                                  ("#8a6a10" if last else self.FG)),
                              font=(("Segoe UI", _fs(10), "bold") if last else
                                    (MARK_FONT if mark else DATA_ROW_FONT)),
                              anchor=anc, padx=6, pady=3, **_kw)
                lb.grid(row=ri + 1, column=ci, sticky="ew")
                if mark and fam.get("more") and val == n_txt and ci == len(value_cols) + 3:
                    try:
                        import sys as _sys
                        _tt = getattr(_sys.modules.get(type(self.app).__module__), "_attach_tooltip",
                                      None)
                        if _tt is not None:
                            _tt(lb, f"{fam['more']} plant{'s' if fam['more'] != 1 else ''} of "
                                    "this family haven't shown the trait yet")
                    except Exception:
                        pass
        last_data_row = len(families) + 1
        tk.Frame(tbl, height=1, bg="#d9cdb4").grid(row=last_data_row, column=0,
                                                    columnspan=len(COLS) - 1, sticky="ew",
                                                    pady=(2, 0))
        tot_vals = ["Total", "", f"{n_fam} fam."]
        tot_vals += [str(totals.get(k, 0)) for _h, k in value_cols]
        tot_vals += [str(sci_total)]
        if with_ratio:
            tot_vals += [_ratio(int(totals.get("dom", 0)), int(totals.get("rec", 0)))]
        for ci, (val, (_h, anc, _m)) in enumerate(zip(tot_vals, COLS)):
            tk.Label(tbl, text=val, bg="#e8dfc9", fg="#3b2a1a", font=TOT_ROW_FONT,
                     anchor=anc, padx=6, pady=5).grid(row=last_data_row + 1, column=ci,
                                                      sticky="ew")

    # ── The law pools of the Pooled Ratio tab (see _render_ratio_tab) ──────
    _POOL_FORMS = {"seed_shape": ("round", "wrinkled"), "seed_color": ("yellow", "green"),
                   "flower_color": ("purple", "white"), "plant_height": ("tall", "short"),
                   "pod_color": ("green", "yellow"), "pod_shape": ("inflated", "constricted"),
                   "flower_position": ("axial", "terminal")}

    def _law_pools(self, pid):
        """test_mendelian_laws for this plant, without crediting anything:
        its law1_pool / law3_pool / *_unproven / lucky. Kept while nothing
        in the garden changed (switching the trait doesn't recount)."""
        try:
            arch = getattr(self.app, "archive", None) or {}
            plants = arch.get("plants", {}) or {}
            sig = (str(pid), len(plants),
                   sum(len(v or ()) for v in (arch.get("pod_seeds") or {}).values()),
                   sum(len(s.get("revealed_traits") or {}) for s in plants.values()
                       if isinstance(s, dict)),
                   bool(getattr(self.app, "_genotype_revealed", False)))
            c = getattr(self, "_pools_cache", None)
            if c and c[0] == sig:
                return c[1]
            res = test_mendelian_laws(self.app, archive=arch, pid=pid, allow_credit=False,
                                      toast=False)
            res = res if isinstance(res, dict) else {}
            self._pools_cache = (sig, res)
            return res
        except Exception:
            import logging
            logging.debug("law pools", exc_info=True)
            return {}

    def _pool_form(self, snap, tkey):
        try:
            return str(self._visible_traits(snap).get(tkey, "") or "").strip().lower()
        except Exception:
            return ""

    def _is_f1_for(self, mid, fid, tkey):
        """Is the selected plant a hybrid (F1) for tkey: from a cross whose
        two parents showed contrasting forms of it?"""
        if mid in (None, "", -1) or fid in (None, "", -1) or str(mid) == str(fid):
            return False
        ms, fs = self._get_snap(mid), self._get_snap(fid)
        if not (ms and fs):
            return False
        a, b = self._pool_form(ms, tkey), self._pool_form(fs, tkey)
        return bool(a and b and a != b)

    def _pool_seed_pil(self, colour, shape, px):
        """A pea of seed colour `colour` and shape `shape` (the wrinkled
        one tinted in its colour), px wide, for the help diagrams."""
        from PIL import Image as _I
        import numpy as _np
        cpath = trait_icon_path("seed_color", colour)
        im = _I.open(cpath).convert("RGBA")
        if shape == "wrinkled":
            base = im.getpixel((im.width // 2, im.height // 2))[:3]
            w = _np.array(_I.open(trait_icon_path("seed_shape", "wrinkled")).convert("RGBA")).astype(float)
            lum = (w[..., 0] * .3 + w[..., 1] * .59 + w[..., 2] * .11) / 255.0
            for i, c in enumerate(base):
                w[..., i] = _np.clip(lum * c * 1.15, 0, 255)
            im = _I.fromarray(w.astype("uint8"))
        return im.resize((px, px), _I.LANCZOS)

    def _pool_diagram(self, parent, kind):
        """A small schematic for »Which plants count …?«: grandparents (or
        parents) that breed true, their hybrids, and the plants that count,
        boxed. Seed colour (and shape) as the example."""
        from PIL import ImageTk as _T
        PX = 28
        GREEN = "#4f7a2a"
        imgs = []

        def pea(col, shape="round"):
            try:
                ph = _T.PhotoImage(self._pool_seed_pil(col, shape, PX), master=parent)
            except Exception:
                return None
            imgs.append(ph)
            return ph
        Y, G = ("yellow", "round"), ("green", "round")
        YR, GW = ("yellow", "round"), ("green", "wrinkled")
        YW, GR = ("yellow", "wrinkled"), ("green", "round")
        if kind == "dominance":
            rows = [("Pure parents", [Y, "×", G], "each breeds true"),
                    ("Their hybrids", [Y, Y, Y, Y], "all one form: these count")]
        elif kind == "dihybrid":
            rows = [("Pure grandparents", [YR, "×", GW], "each breeds true for both traits"),
                    ("Hybrid parents", [YR, YR], "all alike, they pollinate themselves"),
                    ("Their peas", [YR, "9", YW, "3", GR, "3", GW, "1"], "about 9 : 3 : 3 : 1, these count")]
        else:
            rows = [("Pure grandparents", [Y, "×", G], "each breeds true"),
                    ("Hybrid parents", [Y, Y], "all alike, they pollinate themselves"),
                    ("Their peas", [Y, Y, Y, G], "about 3 : 1, these count")]
        box = tk.Frame(parent, bg="#fbf7ee", highlightbackground="#d9cdb4", highlightthickness=1,
                       padx=12, pady=10)
        box.pack(fill="x", pady=(0, 10))
        box._imgs = imgs
        last = len(rows) - 1
        for i, (label, items, note) in enumerate(rows):
            if i:
                tk.Label(box, text="\u2193", bg="#fbf7ee", fg=self.MUTED,
                         font=("Segoe UI", 12)).grid(row=2 * i - 1, column=1, sticky="w", padx=(10, 0))
            tk.Label(box, text=label, bg="#fbf7ee", fg=self.FG, font=("Segoe UI", 10, "bold"),
                     anchor="w", width=16).grid(row=2 * i, column=0, sticky="w")
            # the counted row in a dashed green frame (drawn on a canvas)
            holder = tk.Canvas(box, bg="#fbf7ee", highlightthickness=0, bd=0)
            holder.grid(row=2 * i, column=1, sticky="w")
            x = 6
            for it in items:
                if isinstance(it, tuple):
                    ph = pea(*it)
                    if ph is not None:
                        holder.create_image(x, 4, image=ph, anchor="nw")
                    x += PX + 4
                else:
                    holder.create_text(x + 2, 4 + PX // 2, text=it, anchor="w", fill=self.FG,
                                       font=("Segoe UI", 11, "bold"))
                    x += 12 + 7 * len(it)
            w, h = x + 2, PX + 8
            holder.configure(width=w, height=h)
            if i == last:
                holder.create_rectangle(1, 1, w - 2, h - 2, outline=GREEN, dash=(4, 3), width=2)
            tk.Label(box, text=note, bg="#fbf7ee", fg=(GREEN if i == last else self.MUTED),
                     font=("Segoe UI", 10, "italic"), anchor="w").grid(row=2 * i, column=2,
                                                                     sticky="w", padx=(10, 0))
        tk.Label(box, text=("Example: seed colour and shape" if kind == "dihybrid"
                            else "Example: seed colour"),
                 bg="#fbf7ee", fg=self.MUTED, font=("Segoe UI", 9, "italic")
                 ).grid(row=2 * last + 1, column=0, columnspan=3, sticky="e", pady=(6, 0))

    def _pool_help(self, parent, title, criteria, foot):
        win = tk.Toplevel(parent)
        win.title(title)
        win.resizable(False, False)
        win.configure(bg=self.PANEL)
        try:
            win.transient(self.root)
            win.grab_set()
        except Exception:
            pass
        pad = tk.Frame(win, bg=self.PANEL, padx=18, pady=14)
        pad.pack(fill="both", expand=True)
        tk.Label(pad, text=title, bg=self.PANEL, fg=self.FG,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 8))
        # a schematic of what is meant
        try:
            kind = ("dihybrid" if "dihybrid" in title else
                    "dominance" if "hybrids" in title else "segregation")
            self._pool_diagram(pad, kind)
        except Exception as e:
            print(f"[TIE pool diagram] {e!r}")
        for i, c in enumerate(criteria, 1):
            tk.Label(pad, text=f"{i}.  {c}", bg=self.PANEL, fg=self.MUTED,
                     font=("Segoe UI", 11), wraplength=400, justify="left").pack(anchor="w", pady=(0, 6))
        tk.Label(pad, text=foot, bg=self.PANEL, fg="#4f7a2a", font=("Segoe UI", 11),
                 wraplength=400, justify="left").pack(anchor="w", pady=(4, 0))
        tk.Button(pad, text="Close", command=win.destroy,
                  font=("Segoe UI", 11)).pack(anchor="e", pady=(10, 0))

    def _pool_head(self, sec, title, credit, NOTE_FONT, HDR_FONT, GREEN, note):
        hdr = tk.Frame(sec, bg=self.PANEL)
        hdr.pack(fill="x")
        tk.Label(hdr, text=title, bg=self.PANEL, fg=self.FG, font=HDR_FONT).pack(side="left")
        if credit:
            tk.Label(hdr, text="  \u2713 " + credit, bg=self.PANEL, fg=GREEN,
                     font=NOTE_FONT).pack(side="left", padx=(4, 0))
        tk.Label(sec, text=note, bg=self.PANEL, fg=self.MUTED, font=NOTE_FONT,
                 wraplength=460, justify="left").pack(anchor="w", pady=(2, 4))

    def _pool_n_row(self, sec, text, help_fn, NOTE_FONT):
        row = tk.Frame(sec, bg=self.PANEL)
        row.pack(anchor="w", pady=(4, 2))
        tk.Label(row, text=text, bg=self.PANEL, fg=self.MUTED, font=NOTE_FONT).pack(side="left")
        tk.Button(row, text="?", command=help_fn, font=("Segoe UI", 11, "bold"),
                  bg="#e0dccf", fg=self.MUTED, activebackground="#d0c8b7",
                  activeforeground=self.FG, relief="flat", bd=0, padx=5, pady=0,
                  cursor="hand2").pack(side="left", padx=(8, 0))

    def _pool_say(self, sec, text, NOTE_FONT, fg=None, bold=False):
        f = (NOTE_FONT[0], NOTE_FONT[1], "bold") if bold else NOTE_FONT
        tk.Label(sec, text=text, bg=self.PANEL, fg=fg or self.MUTED, font=f,
                 wraplength=460, justify="left").pack(anchor="w", pady=(2, 2))

    # ── This plant's own family (Pooled Ratio tab) ───────────────────────
    def _own_family(self, pid, mid, fid, tkey, plants):
        """The plant's family — its parents' offspring — for tkey:
        {"counts": {form: n}, "unknown": n not shown yet, "unsown": harvested
        peas never sown (seed traits), "key": (mother, father) sorted}. Also
        kept as self._family_counts (the tutorial reads it)."""
        counter = Counter()
        snaps = []
        for cid, csnap in (plants.items() if isinstance(plants, dict) else []):
            cm = (csnap.get("mother_id") if isinstance(csnap, dict)
                  else getattr(csnap, "mother_id", None))
            cf = (csnap.get("father_id") if isinstance(csnap, dict)
                  else getattr(csnap, "father_id", None))
            same = ((mid is not None and fid is not None and cm == mid and cf == fid) or
                    (mid is not None and fid is None and cm == mid) or
                    (mid is None and fid is not None and cf == fid))
            if not same or mid in (None, "", -1):
                continue
            snaps.append(csnap)
            if self._trait_hidden(csnap, tkey):
                counter["?"] += 1
                continue
            t = (csnap.get("traits", {}) if isinstance(csnap, dict)
                 else getattr(csnap, "traits", {})) or {}
            counter[str(t.get(tkey) or "unknown").lower()] += 1
        unsown = 0
        if tkey in SEED_TRAITS and mid not in (None, "", -1):
            try:
                extra = self._unsown_seed_snaps(mid, fid, snaps)
            except Exception:
                extra = []
            for sn in extra:
                counter[str(sn["traits"].get(tkey) or "unknown").lower()] += 1
            unsown = len(extra)
        unknown = counter.pop("?", 0)
        counter.pop("unknown", None)
        try:
            self._family_counts = (str(pid), tkey, dict(counter))
        except Exception:
            pass
        return {"counts": dict(counter), "unknown": unknown, "unsown": unsown,
                "key": tuple(sorted((str(mid), str(fid)))), "snaps": snaps}

    def _forms_text(self, tkey, counts):
        pr = list(self._POOL_FORMS.get(tkey) or ())
        for f_ in counts:
            if f_ not in pr:
                pr.append(f_)
        return " · ".join(f"{int(counts.get(f_, 0))} {f_}" for f_ in pr if f_)

    def _family_note(self, sec, tkey, mid, fid, fam, NOTE_FONT, reason=None):
        """This plant's family when it isn't in the pool's table: its
        numbers in one framed line, and why it isn't pooled."""
        box = tk.Frame(sec, bg=self.MARK_BG, padx=10, pady=6)
        box.pack(fill="x", pady=(4, 6))
        n = sum(fam["counts"].values())
        sexes = (f"♀ {mid} × ♂ {fid}" if str(mid) != str(fid)
                 else f"plant {mid}, self-pollinated")
        line = f"This plant's family   {sexes}   " + (self._forms_text(tkey, fam["counts"])
                                                     if n else "nothing shown yet")
        line += f"   N = {n}"
        if fam.get("unknown"):
            line += f"  (+{fam['unknown']} not shown yet)"
        tk.Label(box, text=line, bg=self.MARK_BG, fg=self.FG,
                 font=(NOTE_FONT[0], NOTE_FONT[1], "bold"), wraplength=520,
                 justify="left").pack(anchor="w")
        if fam.get("unsown"):
            tk.Label(box, text=f"incl. {fam['unsown']} harvested pea"
                               f"{'s' if fam['unsown'] != 1 else ''} not sown",
                     bg=self.MARK_BG, fg=self.MUTED, font=NOTE_FONT).pack(anchor="w")
        if reason:
            tk.Label(box, text="Not pooled: " + reason, bg=self.MARK_BG, fg=self.FG,
                     font=NOTE_FONT, wraplength=520, justify="left").pack(anchor="w", pady=(3, 0))

    def _not_pooled_reason(self, tkey, mid, fid, fam, pools):
        """Why this plant's family counts for no 3 : 1 pool, in a sentence."""
        name = TRAIT_LABELS.get(tkey, tkey).lower().replace("color", "colour")
        try:
            proof = LAW1_PROOF_MIN
        except Exception:
            proof = 15
        counts = {f_: n for f_, n in fam["counts"].items() if n}
        if not counts:
            return f"no plant of this family has shown its {name} yet."
        nt = (pools.get("law2_unproven") or {}).get(tkey) or {}
        for gp, f_, n_, mixed in nt.get("unproven", []):
            if mixed:
                return (f"its grandparent plant {gp} ({f_}) does not breed true: its own "
                        "offspring show both forms.")
            return (f"its grandparent plant {gp} ({f_}) hasn't proven yet that it breeds true "
                    f"({n_} of {proof} own offspring seen).")
        for a_, b_ in nt.get("impure", []):
            return f"the hybrids of plants {a_} × {b_} show both forms: that cross wasn't clean."
        if len(counts) == 1:
            form = next(iter(counts))
            if str(mid) == str(fid):
                return (f"plant {mid} pollinated itself and all its offspring are {form}: a "
                        "line that breeds true. It counts once crossed with a plant of the "
                        "other form.")
            return (f"both parents showed {form}, and so do all their offspring: this cross "
                    "shows neither dominance nor 3 : 1.")
        return ("its parents aren't hybrids (F1) of a clean cross of two proven true "
                "breeders, so its numbers can't count for 3 : 1.")

    def _gen_of(self, i):
        s_ = self._get_snap(i)
        if s_ is None:
            return "?"
        return (s_.get("generation", "?") if isinstance(s_, dict)
                else getattr(s_, "generation", "?"))

    def _render_f1_pool(self, inner, pid, tkey, mid, fid, pools, _fs, HDR_FONT, NOTE_FONT,
                        GREEN, rfs, fam=None):
        """The hybrids (F1) of clean crosses, pooled as the wizard pools them
        for the Law of Dominance — for this trait only: the families' table
        (this plant's family marked), the pooled count and the verdict."""
        try:
            need, proof = LAW1_MIN_F1, LAW1_PROOF_MIN
        except Exception:
            need, proof = 16, 15
        sec = tk.Frame(inner, bg=self.PANEL)
        sec.pack(fill="x", padx=12, pady=(10, 16))
        name = TRAIT_LABELS.get(tkey, tkey).lower().replace("color", "colour")
        fm = self._pool_form(self._get_snap(mid), tkey)
        ff = self._pool_form(self._get_snap(fid), tkey)
        pool = (pools.get("law1_pool") or {}).get(tkey)
        unp = (pools.get("law1_unproven") or {}).get(tkey) or []
        par = {str(mid), str(fid)}
        lucky = [(pp, f_) for pp, f_ in ((pools.get("lucky") or {}).get(tkey) or [])
                 if str(pp) in par]
        fkey = tuple(sorted(par))
        impure = [tuple(x) for x in ((pools.get("law1_impure") or {}).get(tkey) or [])]
        in_pool = bool(pool) and any(tuple(sorted((str(m_), str(f_)))) == fkey
                                     for m_, f_, _c in (pool.get("fams") or []))
        counts = in_pool and not unp and not lucky and fkey not in impure
        self._pool_head(sec, "Pooled hybrids (F1)",
                        "counts toward the Law of Dominance" if counts else "", NOTE_FONT,
                        HDR_FONT, GREEN,
                        (f"This plant is a hybrid for {name}: its parents flowered {fm} "
                         f"× {ff}." if tkey == "flower_color" else
                         f"This plant is a hybrid for {name}: its parents were {fm} × {ff}.")
                        + " The hybrids of all crosses between two proven true breeders are "
                          "pooled, family by family.")

        def _help():
            self._pool_help(sec, "Which plants count toward the pooled hybrids?", [
                "The plant's two parents show contrasting forms of this trait.",
                "Each parent proved first that it breeds true: it pollinated itself and showed "
                f"at least {proof} offspring, all like it (seed shape or colour: its own "
                "harvested peas), or it grew by selfing from a plant that did.",
                "The family's hybrids all show one form. A family showing both forms is set "
                "aside: a parent wasn't pure after all.",
            ], f"The hybrids of all such crosses count together: {need} in the same form "
               "unlock the Law of Dominance in »Unlock Laws«.")

        if pools.get("revealed"):
            self._pool_say(sec, "The genotypes were revealed in this garden: no plant counts "
                                "toward a law any more.", NOTE_FONT)
            return
        # why this plant's own cross doesn't count (if it doesn't)
        reason = None
        if unp:
            pp, f_, n_, mixed = unp[0]
            reason = (f"plant {pp} ({f_}) does not breed true: its own offspring show both forms."
                      if mixed else
                      f"plant {pp} ({f_}) hasn't proven yet that it breeds true ({n_} of "
                      f"{proof} own offspring seen).")
            if len(unp) > 1:
                pp2, f2, n2, mx2 = unp[1]
                reason += (f" Nor has plant {pp2} ({f2}) yet ({n2} of {proof})." if not mx2 else
                           f" Plant {pp2} ({f2}) doesn't breed true either.")
        elif lucky:
            who = ", ".join(f"plant {pp} ({f_})" for pp, f_ in lucky)
            reason = (f"fortune's trick: {who} passed its test of true breeding, yet carries the "
                      "other form hidden. Raise more of its hybrids and the hidden form will show.")
        elif fkey in impure:
            reason = "its hybrids show both forms: a parent wasn't pure after all."
        elif not in_pool:
            reason = "this cross isn't one of two proven true breeders."
        if fam is not None and not in_pool:
            self._family_note(sec, tkey, mid, fid, fam, NOTE_FONT, reason)
        elif reason and fam is not None:
            self._pool_say(sec, "Not pooled: " + reason, NOTE_FONT, fg=self.FG)
        if not pool:
            self._pool_n_row(sec, f"N = 0   ({need} needed)", _help, NOTE_FONT)
            return
        n, form = int(pool.get("n", 0) or 0), pool.get("form") or ""
        k = int(pool.get("families", 0) or 0)
        self._f1_family_table(sec, pool, tkey, _fs, NOTE_FONT, HDR_FONT, fam=fam,
                              in_pool=in_pool)
        self._pool_n_row(sec, f"N = {n}   ({need} needed)", _help, NOTE_FONT)
        if n > 0:
            self._render_ratio_box(sec, tkey, [(form, n)], n, [], compact=True,
                                   title="Pooled hybrids", font_scale=rfs)
        tail = f" from {k} clean cross{'es' if k != 1 else ''}" if k else ""
        if n >= need:
            self._pool_say(sec, f"✓ {n} hybrids{tail}, all {form}: enough for the Law of "
                                "Dominance.", NOTE_FONT, fg=GREEN, bold=True)
        else:
            self._pool_say(sec, f"{n} hybrids{tail}, all {form}: {need - n} more needed.",
                           NOTE_FONT, fg=self.FG)

    def _f1_family_table(self, sec, pool, tkey, _fs, NOTE_FONT, HDR_FONT, fam=None,
                         in_pool=False):
        """The crosses pooled for the Law of Dominance, one row per family:
        its hybrids in each form; this plant's family marked; a family
        showing both forms is listed but set aside."""
        rows = []
        dom = pool.get("form") or ""
        pr = self._POOL_FORMS.get(tkey) or ()
        other = next((x for x in pr if x != dom), None)
        if other is None:
            other = next((f for f in (pool.get("parents") or ()) if f and f != dom), "other")
        tot_d = tot_r = 0
        for m_, f_, cnt in pool.get("fams") or []:
            d_ = int(cnt.get(dom, 0) or 0)
            r_ = int(sum(v for kk, v in cnt.items() if kk != dom) or 0)
            aside = len([v for v in cnt.values() if v]) > 1
            mark = fam is not None and tuple(sorted((str(m_), str(f_)))) == fam["key"]
            rows.append({"mid": m_, "fid": f_, "mid_gen": self._gen_of(m_),
                         "fid_gen": self._gen_of(f_), "dom": d_, "rec": r_, "n": d_ + r_,
                         "aside": aside, "mark": mark,
                         "more": (fam.get("unknown", 0) if mark else 0)})
            if not aside:
                tot_d += d_
                tot_r += r_
        if not rows:
            return
        n_fam = sum(1 for r in rows if not r["aside"])
        tk.Label(sec, text=(f"{tot_d + tot_r} hybrids across {n_fam} parent pair"
                            f"{'s' if n_fam != 1 else ''}"
                            + ("" if in_pool or fam is None else " (other families)") + ":"),
                 bg=self.PANEL, fg=self.MUTED, font=NOTE_FONT).pack(anchor="w", pady=(4, 6))
        self._family_table(sec, rows, str(dom).title(), str(other).title(), tot_d, tot_r,
                           tot_d + tot_r, _fs, n_fam=n_fam)

    def _render_seg_pool(self, inner, pid, tkey, mid, fid, pools, fam, _fs, HDR_FONT,
                         NOTE_FONT, GREEN, rfs, g, plants):
        """The grandchildren (F2) of clean crosses, pooled as the wizard pools
        them for the Law of Segregation (3 : 1): the families' table (this
        plant's family marked), the pooled count, the ratio and the verdict.
        Not pooled: this plant's family in one line, and why."""
        try:
            need, lo, hi = LAW2_MIN_N, LAW2_DOM_FRAC_MIN, LAW2_DOM_FRAC_MAX
        except Exception:
            need, lo, hi = 65, 0.677, 0.796
        sec = tk.Frame(inner, bg=self.PANEL)
        sec.pack(fill="x", padx=12, pady=(10, 16))
        pool = (pools.get("law2_pool") or {}).get(tkey)
        fams = (pool or {}).get("fams") or {}
        in_pool = any(tuple(sorted((str(a_), str(b_)))) == fam["key"] for a_, b_ in fams)
        note = ("Grandchildren of a clean cross: their parents are hybrids (F1) of two proven "
                "true breeders. The families of the same kind of cross are pooled.")
        if tkey in SEED_TRAITS:
            note += " Seed shape and colour are counted on the hybrids' own peas, sown or not."
        self._pool_head(sec, "Pooled 3 : 1 (F2)",
                        "counts toward the Law of Segregation" if in_pool else "", NOTE_FONT,
                        HDR_FONT, GREEN, note)

        def _help():
            self._pool_help(sec, "Which plants count toward the pooled 3 : 1?", [
                "The plant's parents are hybrids (F1) for this trait: each comes from a cross of "
                "a plant of the one form with a plant of the other.",
                "Those grandparents proved first that they breed true, and their hybrids all "
                "looked alike (a clean cross).",
                "The plant shows the trait (seed shape or colour: every pea the hybrids bore "
                "by themselves counts, sown or not).",
            ], f"At least {need} grandchildren, about three in four of them in the dominant "
               "form, unlock the Law of Segregation in »Unlock Laws«.")

        if pools.get("revealed"):
            self._pool_say(sec, "The genotypes were revealed in this garden: no plant counts "
                                "toward a law any more.", NOTE_FONT)
            return
        if not in_pool:
            self._family_note(sec, tkey, mid, fid, fam, NOTE_FONT,
                              self._not_pooled_reason(tkey, mid, fid, fam, pools))
        if not pool or not fams:
            return
        dom = pool.get("dom_value") or ""
        pr = self._POOL_FORMS.get(tkey) or ()
        rec = pool.get("rec_value") or next((x for x in pr if x != dom), "recessive")
        rows, more_all = [], 0
        for (a_, b_), c_ in fams.items():
            mark = tuple(sorted((str(a_), str(b_)))) == fam["key"]
            d_, r_ = int(c_.get("dom", 0)), int(c_.get("rec", 0))
            more_all += int(c_.get("unknown", 0) or 0)
            if d_ + r_ == 0 and not mark:
                continue
            rows.append({"mid": a_, "fid": b_, "mid_gen": self._gen_of(a_),
                         "fid_gen": self._gen_of(b_), "dom": d_, "rec": r_, "n": d_ + r_,
                         "mark": mark, "more": int(c_.get("unknown", 0) or 0)})
        total, d_all, r_all = int(pool.get("total", 0)), int(pool.get("dom", 0)), int(pool.get("rec", 0))
        if rows:
            tk.Label(sec, text=(f"{total} grandchildren across {len(rows)} parent pair"
                                f"{'s' if len(rows) != 1 else ''}"
                                + ("" if in_pool else " (other families)") + ":"),
                     bg=self.PANEL, fg=self.MUTED, font=NOTE_FONT).pack(anchor="w", pady=(4, 6))
            self._family_table(sec, rows, str(dom).title(), str(rec).title(), d_all, r_all,
                               total, _fs)
        self._pool_n_row(sec, f"N = {total}" + (f" +{more_all}" if more_all else "")
                              + f"   ({need} needed)", _help, NOTE_FONT)
        if total > 0:
            ordered = [(dom, d_all)] + ([(rec, r_all)] if r_all else [])
            law_parts = []
            try:
                _l2r = g("law2_ratio"); _l2t = g("law2_trait")
                if _l2r:
                    law_parts.append(f"Segregation: {_l2r}" + (f"  ({_l2t})" if _l2t else ""))
            except Exception:
                pass
            self._render_ratio_box(sec, tkey, ordered, total, law_parts, compact=True,
                                   title="Pooled 3 : 1", font_scale=rfs,
                                   plants=list(plants.values()) if isinstance(plants, dict) else None)
            # a pooled ratio of exactly 3.00 : 1 over more than 100 plants is
            # an achievement (see GardenApp._on_pooled_ratio)
            try:
                _hook = getattr(self.app, "_on_pooled_ratio", None)
                if _hook is not None:
                    _hook(tkey, int(d_all), int(r_all))
            except Exception:
                pass
            frac = d_all / float(total)
            close = lo <= frac <= hi
            if total >= need and close:
                self._pool_say(sec, f"✓ {d_all} : {r_all}, close to 3 : 1, with enough "
                                    "plants: enough for the Law of Segregation.", NOTE_FONT,
                               fg=GREEN, bold=True)
            elif total < need:
                self._pool_say(sec, f"{total} grandchildren so far"
                                    + (", close to 3 : 1" if close else "")
                                    + f": {need - total} more needed.", NOTE_FONT, fg=self.FG)
            else:
                self._pool_say(sec, "Not close to 3 : 1 yet: more plants even it out.",
                               NOTE_FONT, fg=self.FG)

    def _starter_note(self, inner, NOTE_FONT, HDR_FONT):
        sec = tk.Frame(inner, bg=self.PANEL)
        sec.pack(fill="x", padx=12, pady=(10, 16))
        tk.Label(sec, text="A starting plant", bg=self.PANEL, fg=self.FG,
                 font=HDR_FONT).pack(anchor="w")
        tk.Label(sec, text=("Its parents aren't known, so it has no family to count. Its own "
                            "offspring show up in a pool when you select one of them."),
                 bg=self.PANEL, fg=self.MUTED, font=NOTE_FONT, wraplength=460,
                 justify="left").pack(anchor="w", pady=(2, 4))

    def _render_dihybrid_pool(self, inner, pid, tkey, pools, _fs, HDR_FONT, NOTE_FONT, GREEN,
                              rfs, _sep, fam=None):
        """The grandchildren (F2) of a double cross, pooled as the wizard
        pools them for the Law of Independent Assortment: this trait together
        with a second one (only those that qualify for this plant)."""
        lp = pools.get("law3_pool") or {}
        lu = pools.get("law3_unproven") or {}
        pairs = [k for k in set(lp) | set(lu) if tkey in k and len(k) == 2]
        if not pairs or pools.get("revealed"):
            return
        order = list(TRAIT_ORDER)
        partners = sorted({next(iter(set(k) - {tkey})) for k in pairs},
                          key=lambda t: order.index(t) if t in order else 99)
        try:
            need, chi_max = LAW3_MIN_N, LAW3_CHI2_MAX
        except Exception:
            need, chi_max = 80, 4.0
        _sep()
        sec = tk.Frame(inner, bg=self.PANEL)
        sec.pack(fill="x", padx=12, pady=(0, 16))
        lbl = lambda t: TRAIT_LABELS.get(t, t).lower().replace("color", "colour")
        self._pool_head(sec, "Pooled dihybrid ratio (F2)",
                        "counts toward the Law of Independent Assortment", NOTE_FONT, HDR_FONT,
                        GREEN, "Grandchildren of a cross of two true breeders that differed in "
                               "two traits, pooled across families of the same kind of cross. "
                               "Do the two traits combine freely, 9 : 3 : 3 : 1?")
        pick = tk.Frame(sec, bg=self.PANEL)
        pick.pack(anchor="w", pady=(2, 4))
        tk.Label(pick, text=f"{TRAIT_LABELS.get(tkey, tkey).replace('color', 'colour')} "
                            "together with:", bg=self.PANEL, fg=self.FG,
                 font=NOTE_FONT).pack(side="left")
        names = {lbl(t).capitalize(): t for t in partners}
        mem = getattr(self, "_dihyb_partner", None)
        if not isinstance(mem, dict):
            mem = self._dihyb_partner = {}
        cur = mem.get(tkey) if mem.get(tkey) in partners else partners[0]
        var = tk.StringVar(value=lbl(cur).capitalize())
        body = tk.Frame(sec, bg=self.PANEL)

        def _help():
            self._pool_help(sec, "Which plants count toward the dihybrid ratio?", [
                "The plant's parents are hybrids for both traits, from crosses of the same kind "
                "(the same two forms of each trait crossed).",
                "Their own parents (the grandparents) proved first that they breed true for "
                "both traits, and those hybrids all looked alike.",
                "The plant shows both traits (seed shape and colour together: counted on the "
                "hybrids' own peas).",
            ], f"At least {need} plants, all four combinations seen, and the numbers close "
               "enough to 9 : 3 : 3 : 1 unlock the Law of Independent Assortment in "
               "\u00bbUnlock Laws\u00ab.")

        def _fill(*_a):
            for w in body.winfo_children():
                w.destroy()
            partner = names.get(var.get(), cur)
            mem[tkey] = partner
            key = frozenset({tkey, partner})
            pool = lp.get(key)
            if pool is None:
                nt = lu.get(key) or {}
                self._pool_n_row(body, "This family doesn't count yet:", _help, NOTE_FONT)
                seen = set()
                for gp, f_, n_, mixed in nt.get("unproven", []):
                    if (gp, f_) in seen:
                        continue
                    seen.add((gp, f_))
                    try:
                        pm = LAW1_PROOF_MIN
                    except Exception:
                        pm = 15
                    self._pool_say(body, (f"\u2022 Grandparent {gp} ({f_}): its own offspring "
                                          "show both forms \u2014 it does not breed true.")
                                   if mixed else
                                   (f"\u2022 Grandparent {gp} ({f_}) hasn't proven yet that it "
                                    f"breeds true: {n_} of {pm} own offspring seen."),
                                   NOTE_FONT, fg=self.FG)
                for a_, b_ in sorted(set(nt.get("impure", []))):
                    self._pool_say(body, f"\u2022 The hybrids of plants {a_} \u00d7 {b_} show both "
                                         "forms: that family isn't clean.", NOTE_FONT, fg=self.FG)
                return
            t1, t2 = pool["traits"]
            d1, d2 = pool["dom"]
            cnt = dict(pool.get("counts") or {})
            if t1 != tkey:                      # this tab's trait first
                t1, t2, d1, d2 = t2, t1, d2, d1
                cnt = {"DD": cnt.get("DD", 0), "Dr": cnt.get("rD", 0),
                       "rD": cnt.get("Dr", 0), "rr": cnt.get("rr", 0)}

            def _other(t, d):
                pr = self._POOL_FORMS.get(t) or ()
                return next((x for x in pr if x != d), "?")
            forms = {"D": {1: d1, 2: d2}, "r": {1: _other(t1, d1), 2: _other(t2, d2)}}
            total = int(pool.get("total", 0) or 0)
            # the families pooled, this plant's marked
            pf = pool.get("fams") or {}
            if pf:
                swap = pool["traits"][0] != tkey
                cols = [(f"{forms[c_[0]][1]}\n{forms[c_[1]][2]}", c_) for c_ in ("DD", "Dr", "rD", "rr")]
                rows = []
                for (a_, b_), c0 in pf.items():
                    c2 = {k_: int(c0.get(k_, 0) or 0) for k_ in ("DD", "Dr", "rD", "rr")}
                    if swap:
                        c2["Dr"], c2["rD"] = c2["rD"], c2["Dr"]
                    mark = fam is not None and tuple(sorted((str(a_), str(b_)))) == fam["key"]
                    rows.append(dict(c2, mid=a_, fid=b_, mid_gen=self._gen_of(a_),
                                     fid_gen=self._gen_of(b_), n=sum(c2.values()), mark=mark))
                tk.Label(body, text=(f"{total} grandchildren across {len(rows)} parent pair"
                                     f"{'s' if len(rows) != 1 else ''}:"),
                         bg=self.PANEL, fg=self.MUTED, font=NOTE_FONT).pack(anchor="w", pady=(2, 6))
                self._family_table(body, rows, "", "", 0, 0, total, _fs, value_cols=cols,
                                   totals=cnt, with_ratio=False)
            self._pool_n_row(body, f"N = {total}   ({need} needed)", _help, NOTE_FONT)
            row = tk.Frame(body, bg=self.PANEL)
            row.pack(anchor="w", padx=(12, 0), pady=(6, 2))
            self._img_refs = getattr(self, "_img_refs", [])
            missing = []
            for i, code in enumerate(("DD", "Dr", "rD", "rr")):
                if i:
                    tk.Label(row, text=":", bg=self.PANEL, fg=self.FG,
                             font=("Segoe UI", _fs(12), "bold")).pack(side="left", padx=4)
                f1_, f2_ = forms[code[0]][1], forms[code[1]][2]
                cell = tk.Frame(row, bg=self.PANEL)
                cell.pack(side="left", padx=4)
                pics = tk.Frame(cell, bg=self.PANEL)
                pics.pack()
                for t, v in ((t1, f1_), (t2, f2_)):
                    dummy = {"traits": {t: v}}
                    if t == "pod_color":
                        dummy["traits"]["pod_shape"] = "inflated"
                    if t == "pod_shape":
                        dummy["traits"]["pod_color"] = "green"
                    try:
                        im = self._icon_for_snap(t, dummy, sx=1, sy=1, target_px=_fs(34))
                    except Exception:
                        im = None
                    if im is not None:
                        self._img_refs.append(im)
                        c = tk.Canvas(pics, width=im.width(), height=im.height(),
                                      bg=self.PANEL, highlightthickness=0)
                        c.pack(side="left")
                        c.create_image(0, 0, anchor="nw", image=im)
                    else:
                        tk.Label(pics, text=v, bg=self.PANEL, fg=self.MUTED,
                                 font=("Segoe UI", _fs(11))).pack(side="left")
                n_ = int(cnt.get(code, 0) or 0)
                tk.Label(cell, text=str(n_), bg=self.PANEL, fg=self.FG,
                         font=("Segoe UI", _fs(11), "bold")).pack()
                tk.Label(cell, text=f"{f1_} \u00b7 {f2_}", bg=self.PANEL, fg=self.MUTED,
                         font=("Segoe UI", _fs(11))).pack()
                if not n_:
                    missing.append(f"{f1_} \u00b7 {f2_}")
            if total:
                sc = " : ".join(f"{16.0 * int(cnt.get(c_, 0) or 0) / total:.1f}".replace(".", ",")
                                for c_ in ("DD", "Dr", "rD", "rr"))
                self._pool_say(body, f"Scaled to 16:  {sc}   (9 : 3 : 3 : 1 expected)",
                               NOTE_FONT, fg=self.FG)
            chi = pool.get("chi2")
            if not total:
                self._pool_say(body, "No grandchildren of this kind of cross show both traits "
                                     "yet.", NOTE_FONT)
            elif missing:
                self._pool_say(body, "Not yet: " + " and ".join(missing)
                               + (" hasn't" if len(missing) == 1 else " haven't")
                               + " appeared.", NOTE_FONT, fg=self.FG)
            elif chi is not None and chi <= chi_max:
                if total >= need:
                    self._pool_say(body, "\u2713 Close to 9 : 3 : 3 : 1, with enough plants: "
                                         "enough for the Law of Independent Assortment.",
                                   NOTE_FONT, fg=GREEN, bold=True)
                else:
                    self._pool_say(body, f"Close to 9 : 3 : 3 : 1 so far: {need - total} more "
                                         "needed.", NOTE_FONT, fg=self.FG)
            else:
                self._pool_say(body, "Not close to 9 : 3 : 3 : 1 yet"
                               + (f": {need - total} more needed, and more plants even it out."
                                  if total < need else ": more plants even it out."),
                               NOTE_FONT, fg=self.FG)

        if len(partners) > 1:
            om = tk.OptionMenu(pick, var, *names.keys(), command=lambda _v: _fill())
            om.configure(font=NOTE_FONT, bg="#e8dfc9", activebackground="#d0c8b7",
                         relief="flat", highlightthickness=0, bd=0)
            om.pack(side="left", padx=(6, 0))
        else:
            tk.Label(pick, text=lbl(cur), bg=self.PANEL, fg=self.FG,
                     font=(NOTE_FONT[0], NOTE_FONT[1], "bold")).pack(side="left", padx=(6, 0))
        body.pack(fill="x")
        _fill()

    def _set_title_id(self, pid, gen):
        """The title: the plant-number icon, the number and the generation."""
        try:
            import plant_id as _pid
            ph = _pid.photo(self.lbl_left_title, 16)
        except Exception:
            ph = None
        if ph is not None:
            self.lbl_left_title.config(image=ph, compound="left", text=f" {pid}   {gen}")
            self.lbl_left_title.image = ph
        else:
            self.lbl_left_title.config(text=f"Plant {pid}   {gen}")

    def _switch_tab_frame(self, tab_idx):
        """Show only the content frame for tab_idx, hide all others."""
        frames = getattr(self, "_tab_frames", [])
        for i, f in enumerate(frames):
            try:
                if i == tab_idx:
                    f.pack(fill="both", expand=True)
                else:
                    f.pack_forget()
            except Exception:
                pass

    def _tab_state(self):
        try:
            return (self._active_tab(), str(getattr(self, "current_pid", None)),
                    str(getattr(self, "preview_pid", None)))
        except Exception:
            return None

    def _on_tab_event(self):
        """The notebook's own signal: only draws if the view wasn't drawn
        for this tab and plant already (normally it was, directly)."""
        if self._tab_state() == getattr(self, "_tab_drawn", None):
            return
        self._on_tab_changed()

    def _on_tab_changed(self):
        """Re-render active tab when tab is switched.

        Tab indices (notebook only — lineage is always visible in fixed left pane):
            0 = Pod Seeds
            1 = Punnett Square
            2 = Pooled Ratio
        """
        pid = getattr(self, "current_pid", None)
        if pid is None:
            return
        try:
            tab_idx = self._active_tab()
        except Exception:
            tab_idx = 0
        self._switch_tab_frame(tab_idx)
        # Hide the shared trait toolbar on Punnett Square (it has its own title selectors)
        try:
            if tab_idx in (0, 1, 3):  # Pod Seeds has its own line, Punnett Square its title
                self._shared_toolbar.pack_forget()
            else:
                self._shared_toolbar.pack(side="top", fill="x",
                                          padx=self.PAD, pady=(6, 4),
                                          before=self._tab_content)
                # Pooled Ratio: its text-size button
                self._ratio_size_btn.pack(side="left", padx=(12, 0))
        except Exception:
            pass
        # Use preview node (clicked ancestor) as pods_pid when available,
        # but always fall back to current_pid — never leave pods_pid as None
        # so F0 or any plant without siblings stays selected.
        prev = getattr(self, "preview_pid", None)
        pods_pid = str(prev) if prev else (str(pid) if pid else None)
        self._pods_pid = pods_pid or str(pid)
        # Lineage is always visible — always redraw it
        self._draw_canvas_family(pid)
        if tab_idx == 0:    # Pod Seeds
            self._render_siblings(pods_pid)
        elif tab_idx == 1:  # Punnett Square
            self._on_cross_settings_changed(_skip_render=True)
            self._render_cross_tab(getattr(self, "_cross_pid", None) or pods_pid)
        elif tab_idx == 2:  # Pooled Ratio
            self._render_ratio_tab(pods_pid)
        elif tab_idx == 3:  # Inheritance
            self._render_diagram_tab(pods_pid)
        self._tab_drawn = self._tab_state()
        self._schedule_settle_resize()

    def _schedule_settle_resize(self, delay_ms=350):
        """One more fit of the window a moment after a tab or plant change:
        the first fit can measure the new view before it has its final size
        (seen on the Mac), and the window then stayed wrong until another
        section (Family tree, Archive) was clicked."""
        try:
            job = getattr(self, "_settle_after_id", None)
            if job is not None:
                self.after_cancel(job)
        except Exception:
            pass

        def _go():
            self._settle_after_id = None
            if getattr(self, "_resize_after_id", None) is None:   # (none still waiting)
                self._auto_resize_window()
        try:
            self._settle_after_id = self.after(delay_ms, _go)
        except Exception:
            self._settle_after_id = None

    def _update_combo_scrollregion(self):
        """Set combo main canvas scrollregion from actual inner content bbox."""
        try:
            self._combo_main_canvas.update_idletasks()
            bb = self._combo_main_canvas.bbox("all")
            if bb:
                # Ensure minimum right-panel visibility even for tiny trees
                tree_w = getattr(self, "_combo_tree_w", 0)
                min_w = max(bb[2], tree_w + 440)   # tree + right panel
                self._combo_main_canvas.configure(
                    scrollregion=(0, 0, min_w, bb[3]))
        except Exception:
            pass

    def _schedule_auto_resize(self, delay_ms):
        """Debounced scheduler for _auto_resize_window.

        Cancels any resize that's still waiting to fire and schedules a new
        one at delay_ms. Called from several render paths (lineage tree,
        Pod Seeds cards, Punnett square) that can each request a resize
        within the same selection/tab-change — coalescing them means only
        the last, most-complete measurement actually resizes the window,
        instead of each request resizing it in turn.
        """
        try:
            if self._resize_after_id is not None:
                self.after_cancel(self._resize_after_id)
        except Exception:
            pass
        try:
            self._resize_after_id = self.after(delay_ms, self._run_scheduled_auto_resize)
        except Exception:
            self._resize_after_id = None

    def _run_scheduled_auto_resize(self):
        self._resize_after_id = None
        self._auto_resize_window()

    def _auto_resize_window(self):
        """Resize window to fit active tab content. Capped at 1024px tall."""
        try:
            self.update_idletasks()
            # Was a hardcoded 230 — stale against the actual current left
            # panel width (_desired_left_panel_w(), now up to 431+ since
            # several increases this session, and itself grows further
            # once genotype reveal happens). Every plant selection runs
            # _auto_resize_window (via _draw_canvas_family's own
            # _schedule_auto_resize call below), which both (a) re-pinned
            # the left sash back to this stale 230 every single time,
            # undoing whatever the real left-panel width should be, and
            # (b) undersized total_w itself (LEFT_W + LINEAGE_W +
            # notebook_w + CHROME) by the same amount — meaning the
            # window never actually had enough room for the real left
            # panel AND the full requested lineage width at once, so
            # sashpos() would silently clamp the lineage pane narrower
            # than the tree actually needed. This was likely the direct
            # cause of "the right side doesn't get recalculated
            # correctly depending on branches" — the window itself was
            # quietly too narrow to begin with.
            st = getattr(self, "_sections", None) or dict(self._SECTIONS_DEFAULT)
            show_left = bool(st.get("plant") or st.get("archive"))
            show_tree = bool(st.get("tree"))
            LEFT_W      = self._desired_left_panel_w() if show_left else 0
            # Lineage pane width: driven by the ACTUAL tree content width
            # (measured per-selection in _draw_canvas_family — already
            # includes appropriate padding for node circles + their
            # label text), not a large fixed floor. That floor used to
            # be 760 regardless of how small the actual tree was — for
            # a narrow 1-2-column tree like an early F0-F1-F2 lineage,
            # that left a large, genuinely empty gap between the tree's
            # real rightmost node and wherever the pane border actually
            # sat, AND ate into the space available for notebook_w
            # (Pod Seeds/Punnett/Pooled Ratio) since total_w below is a
            # fixed budget — the bloated lineage pane was quietly
            # stealing room that should have gone to those tabs instead,
            # which is also why pod cards were showing cut off at the
            # right edge. Floor now just guards against a near-zero-
            # width pane for a single-node tree, not a wide tree's worth
            # of space by default.
            # Small extra margin beyond the measured content itself
            # (which already has its own internal padding baked in, but
            # that's padding around the tree's own drawn elements, not
            # breathing room between the content and the pane's actual
            # right border) — the pane was reading as uncomfortably
            # tight against the tree with none at all.
            LINEAGE_W   = (max(_tsc(340), getattr(self, "_tree_content_w", 0)) + 50) if show_tree else 0
            CHROME      = 36
            PAD         = 60
            TAB_BAR     = 36
            TOGGLES     = 34
            RATIO_H     = 36
            CHROME_V    = 80
            MAX_H       = min(1024, int(getattr(self, "_max_h_cap", 1024) or 1024))
            HEADER_H    = 0
            try:
                for _w in self.winfo_children():
                    if isinstance(_w, tk.Frame) and _w.winfo_manager() == "pack":
                        HEADER_H += _w.winfo_reqheight() + 6
            except Exception:
                HEADER_H = 110

            screen_w = self.winfo_screenwidth()
            screen_h = self.winfo_screenheight()

            try:
                tab_idx = self._active_tab()
            except Exception:
                tab_idx = 0

            if tab_idx == 1:
                # Punnett Square: size tabs_pane to cross canvas scrollregion
                CROSS_CTRL_H = 46
                pw_canvas = getattr(self, "_punnett_content_w", 0)
                ph_canvas = getattr(self, "_punnett_content_h", 0)
                # as wide as the square itself (2×2 for 3:1, 4×4 for 9:3:3:1)
                # and the Type line above it — a fixed 820 px floor left the
                # small 3:1 square in a much too wide window
                try:
                    ctrl_w = self._cross_ctrl.winfo_reqwidth() + 2 * self.PAD + 20
                except Exception:
                    ctrl_w = 480
                notebook_w = max(ctrl_w, pw_canvas + PAD + 30)
                notebook_h = max(360, ph_canvas + CROSS_CTRL_H + HEADER_H + 60)
            elif tab_idx == 0:
                # Pod Seeds: measure pods_row live after update_idletasks so
                # _redraw_card has already run and card canvases have correct sizes
                try:
                    self.pods_row.update_idletasks()
                    row_w = self.pods_row.winfo_reqwidth()
                    row_h = self.pods_row.winfo_reqheight()
                except Exception:
                    row_w = getattr(self, "_pods_content_w", 0)
                    row_h = getattr(self, "_pods_content_h", 0)
                try:
                    head_w = self._pods_head.winfo_reqwidth()
                except Exception:
                    head_w = 200
                notebook_w = max(_tsc(420), row_w + PAD, head_w + PAD)
                # exactly as tall as the pods need (their line + the cards)
                try:
                    head_h = self._pods_head.winfo_reqheight() + 8
                except Exception:
                    head_h = 34
                notebook_h = row_h + head_h + HEADER_H + 40
            elif tab_idx == 2:
                # Pooled Ratio: as wide and tall as its own content. (It used
                # to take the Pod Seeds' size and the window's last width —
                # the pod cards of every page counted, and the width only
                # ever grew: a huge window the first time it was opened.)
                rw = rh = 0
                try:
                    inner = self.ratio_tab_frame._ratio_wrapper["inner"]
                    inner.update_idletasks()
                    rw, rh = inner.winfo_reqwidth(), inner.winfo_reqheight()
                except Exception:
                    pass
                if rw:
                    notebook_w = max(_tsc(520), rw + PAD + 30)          # + its scroll bar
                    notebook_h = max(_tsc(420), rh + HEADER_H + 40)
                else:
                    pods_w = getattr(self, "_pods_content_w", 0)
                    notebook_w = max(700, pods_w + PAD)
                    notebook_h = max(600, getattr(self, "_pods_content_h", 0) + TAB_BAR
                                     + TOGGLES + RATIO_H + CHROME_V)

            elif tab_idx == 3:
                # Inheritance: as large as its diagram and the trait line
                try:
                    self.diagram_tab_frame.update_idletasks()
                    rw = self.diagram_tab_frame.winfo_reqwidth()
                    rh = self.diagram_tab_frame.winfo_reqheight()
                except Exception:
                    rw, rh = 700, 600
                notebook_w = max(_tsc(520), rw + PAD + 20)
                notebook_h = max(_tsc(420), rh + HEADER_H + 40)
            else:
                notebook_w = notebook_h = 0          # none of the three views is open
            # what the other open sections need in height
            need_h = notebook_h
            if show_tree:
                need_h = max(need_h, int(getattr(self, "_tree_content_h", 0) or 0) + HEADER_H + 60)
            # the left column: the traits (if open) and at least 5 rows of
            # the archive list (if open)
            left_h = 0
            if st.get("plant"):
                try:
                    left_h += self._traits_box.winfo_reqheight() + self.PAD
                except Exception:
                    left_h += 300
            if st.get("archive"):
                try:
                    row_h = tkfont.Font(font=self.listbox.cget("font")).metrics("linespace") + 1
                except Exception:
                    row_h = 20
                left_h += 5 * row_h + 60          # 5 plants + the frame's title and padding
            if left_h:
                need_h = max(need_h, HEADER_H + left_h + 30)
            notebook_h = need_h
            # the header rows must fit too
            try:
                head_w = max(w.winfo_reqwidth() for w in self.winfo_children()
                             if isinstance(w, tk.Frame) and w.winfo_manager() == "pack") + 2 * self.PAD
            except Exception:
                head_w = 600
            maximized = self._is_maximized()

            if maximized:
                # Don't fight the maximized state with an explicit
                # geometry() call — on most platforms that un-maximizes the
                # window, undoing the whole point of opening maximized.
                # Just work within whatever space is actually available.
                total_w = max(self.winfo_width(), 900)
                total_h = max(self.winfo_height(), 600)
            else:
                total_w = LEFT_W + LINEAGE_W + notebook_w + CHROME
                total_w = max(420, head_w, min(total_w, screen_w - 20))
                total_w = min(total_w, screen_w - 20)
                total_h = max(320, min(notebook_h, MAX_H, screen_h - 80))
                if (getattr(self, "_placed", False)
                        and time.time() < float(getattr(self, "_follow_until", 0) or 0)):
                    # following the garden's selection: keep the size,
                    # only grow (a window jumping with every click is restless)
                    try:
                        cw, ch = int(self.winfo_width()), int(self.winfo_height())
                        if cw > 1 and ch > 1:
                            total_w = min(max(total_w, cw), screen_w - 20)
                            total_h = max(total_h, ch)
                    except Exception:
                        pass

                if not getattr(self, "_placed", False):
                    # first time: where the Inspect window opens — its top
                    # left corner on the garden's first plot, below the
                    # message line (where Abbot Cyril speaks) — and only as
                    # tall as fits from there to the bottom of the screen
                    self._placed = True
                    try:
                        cur_x, cur_y = self.app._inspector_home_pos(total_w, total_h)
                        t0 = self.app.tiles[0]
                        y0 = int(t0.winfo_rooty())
                        if t0.winfo_ismapped() and y0 > 0:
                            cur_y = y0
                            total_h = max(320, min(total_h, screen_h - cur_y - 60))
                        cur_x = max(0, min(cur_x, screen_w - total_w - 4))
                    except Exception:
                        cur_x = max(0, screen_w - total_w - 12)
                        cur_y = 10
                else:
                    cur_x = self.winfo_x()
                    cur_y = self.winfo_y()
                    # the window grows to the left where the screen ends,
                    # and never further down than the screen
                    if cur_x + total_w > screen_w - 4:
                        cur_x = max(0, screen_w - total_w - 4)
                    total_h = max(320, min(total_h, screen_h - cur_y - 60))
                try:
                    same = (abs(int(self.winfo_width()) - total_w) <= 2
                            and abs(int(self.winfo_height()) - total_h) <= 2
                            and abs(int(self.winfo_x()) - cur_x) <= 2
                            and abs(int(self.winfo_y()) - cur_y) <= 2)
                except Exception:
                    same = False
                if not same:                  # (no needless re-layout of the window)
                    self.geometry(f"{total_w}x{total_h}+{cur_x}+{cur_y}")
                    self.update_idletasks()

            # Re-pin the sashes on a short deferred call rather than right
            # here. ttk.Panedwindow.sashpos() clamps its requested position
            # to the pane's OWN current size — and the window manager can
            # apply a geometry() resize asynchronously, so immediately after
            # .geometry() the Panedwindow may still only know its OLD
            # (smaller) size. That silently clamps the lineage pane's sash
            # back to the old width even though the window itself resized —
            # exactly the "works for a small tree, sticks at the old size
            # once it grows" symptom. Deferring a tick gives the window
            # manager time to actually finish applying the resize first.
            self.after(30, lambda lw=LEFT_W, lnw=LINEAGE_W: self._repin_sashes(lw, lnw))

            if tab_idx != 1:
                self._last_non_punnett_w = total_w
                self._last_non_punnett_h = total_h
            self._layout_done = True
        except Exception:
            pass

    def _set_right_split_sash(self, x):
        """right_split (lineage vs tabs) is a classic tk.PanedWindow, not
        ttk.Panedwindow -- it has no .sashpos(), only .sash_place(index, x, y)
        / .sash_coord(index). Every previous attempt to resize this specific
        pane used .sashpos(), which doesn't exist on this widget type and
        was raising AttributeError every single time, silently swallowed by
        the surrounding try/except -- this is why the lineage pane never
        actually resized despite several rounds of otherwise-correct-looking
        width calculations."""
        try:
            y = max(1, self._right_split.winfo_height() // 2)
            self._right_split.sash_place(0, int(x), y)
        except Exception as e:
            print(f"[TIE _set_right_split_sash] sash_place raised: {e!r}")

    def _get_right_split_sash(self):
        try:
            return self._right_split.sash_coord(0)[0]
        except Exception:
            return None

    def _repin_sashes(self, left_w, lineage_w, _retry=0):
        """Re-pin both paned-window sashes to the widths _auto_resize_window
        just computed. Deferred out of _auto_resize_window (see there for
        why), and retried a couple of times if the Panedwindow still hasn't
        caught up with the window's new size yet — sashpos() silently
        clamps to whatever size the pane currently reports, so a call that
        lands too early just re-clamps back to the old width."""
        try:
            outer = None
            for w in self.winfo_children():
                if isinstance(w, ttk.Panedwindow):
                    outer = w
                    break
            if (outer is not None and len(outer.panes()) > 1 and left_w):
                outer.sashpos(0, left_w)
            if not (self._pane_in(self._right_split, self._lineage_pane)
                    and self._pane_in(self._right_split, self._tabs_pane)):
                return                               # only one of them: no sash to place
            self._set_right_split_sash(lineage_w)

            actual = self._get_right_split_sash()
            if actual is None:
                actual = lineage_w
            if _TIE_DEBUG: print(f"[TIE _repin_sashes retry={_retry}] requested={lineage_w} "
                  f"actual={actual} right_split_width={self._right_split.winfo_width()} "
                  f"window={self.winfo_width()}x{self.winfo_height()}")

            # If the pane still isn't reporting a width consistent with
            # what we asked for, the window manager likely hadn't finished
            # applying the resize yet — try again shortly, a few times max.
            if _retry < 4:
                if abs(actual - lineage_w) > 4:
                    self.after(40, lambda: self._repin_sashes(left_w, lineage_w, _retry + 1))
        except Exception as e:
            print(f"[TIE _repin_sashes] EXCEPTION: {e!r}")

    def _render_pid(self, pid):
        # clear any ancestor preview when switching selection
        self.preview_pid = None
        self._saved_preview_pid = None
        self._pods_pid = None
        self._img_refs = []
        self._pods_page = 0   # reset pagination on new plant
        self._cross_pid = None    # (a »Best fit« family gives way to the new plant)
        self.current_pid = pid
        snap = self._get_snap(pid)
        if not snap:
            self._clear_render(); return
        def g(k, default=None): return snap.get(k, default) if isinstance(snap, dict) else getattr(snap, k, default)
        self._set_title_id(g('id', pid), g('generation', 'F?'))
        self._title_mark(snap)
        self.lbl_left_parents.config(text=f"Parents: ♀ {g('mother_id','?')}  |  ♂ {g('father_id','?')}")
        pass  # parents_right removed
        self._render_traits(snap)
        # Lineage is always visible — always draw it
        self._draw_canvas_family(g('id', pid))
        try:
            tab_idx = self._active_tab()
        except Exception:
            tab_idx = 0
        if tab_idx == 0:    # Pod Seeds
            self._render_siblings(g('id', pid))
        elif tab_idx == 1:  # Punnett Square
            self._render_cross_tab(g('id', pid))
        elif tab_idx == 2:  # Pooled Ratio
            self._render_ratio_tab(g('id', pid))
        elif tab_idx == 3:  # Inheritance
            self._render_diagram_tab(g('id', pid))
        self._tab_drawn = self._tab_state()
    # =========================================================================
    # Cross Diagrams tab — Punnett square renderer
    # =========================================================================

    # Trait meta: key → (dom_allele, rec_allele, dom_phenotype, rec_phenotype, display_name)
    # Allele letters match the Genotype Viewer / Garden-of-Inheritance locus names exactly.
    _CROSS_TRAIT_META = {
        "flower_color":    ("A",  "a",  "purple",   "white",       "Flower color"),
        "flower_position": ("Fa", "fa", "axial",    "terminal",    "Flower position"),
        "pod_color":       ("Gp", "gp", "green",    "yellow",      "Pod color"),
        "pod_shape":       ("P",  "p",  "inflated", "constricted", "Pod shape"),
        "seed_color":      ("I",  "i",  "yellow",   "green",       "Seed color"),
        "seed_shape":      ("R",  "r",  "round",    "wrinkled",    "Seed shape"),
        "plant_height":    ("Le", "le", "tall",     "dwarf",       "Plant height"),
    }

    # 4 phenotype-class colours (dom/dom, dom/rec, rec/dom, rec/rec)
    _PUNNETT_COLORS = ["#cfe3c0", "#c9d9ec", "#ddcde9", "#efc9c9"]
    # mono: dominant, recessive
    _PUNNETT_COLORS_MONO = ["#cfe3c0", "#efc9c9"]
    # dimmed versions when count == 0
    _PUNNETT_DIM = ["#eaf1e3", "#e6edf5", "#efe7f3", "#f6e6e6"]
    _PUNNETT_DIM_MONO = ["#eaf1e3", "#f6e6e6"]

    def _on_cross_settings_changed(self, _skip_render=False):
        pid = getattr(self, "current_pid", None)
        # Show/hide Trait 2 menu (and × label) in the title frame; size btn in cross_ctrl
        try:
            if self._cross_mode.get() == "Dihybrid":
                self._cross_x_lbl.pack(side="left")
                self._cross_t2_menu.pack(side="left")
                self._punnett_size_btn.pack(side="left", padx=(16, 0))
            else:
                self._cross_x_lbl.pack_forget()
                self._cross_t2_menu.pack_forget()
                self._punnett_size_btn.pack_forget()
                self._punnett_large = False
                self._punnett_size_btn.config(text="＋")
        except Exception:
            pass
        if _skip_render:
            return
        if pid is None:
            return
        try:
            tab_idx = self._active_tab()
        except Exception:
            tab_idx = -1
        if tab_idx == 1:
            self._render_cross_tab(self._punnett_pid())

    def _punnett_pid(self):
        """The plant the Punnett square shows: the family »Best fit« found,
        else a plant clicked in the family tree, else the selected plant."""
        return (getattr(self, "_cross_pid", None) or getattr(self, "preview_pid", None)
                or getattr(self, "current_pid", None))


    def _cross_say(self, text, level="info"):
        """A line next to »Best fit« for a few seconds (and in the game's
        message bar)."""
        try:
            n = self._cross_note
            n.configure(text=text)
            job = getattr(self, "_cross_note_job", None)
            if job is not None:
                self.after_cancel(job)
            self._cross_note_job = self.after(7000, lambda: n.configure(text=""))
        except Exception:
            pass
        try:
            self.app._toast(text, level=level)
        except Exception:
            pass

    def _cross_auto_detect(self):
        """Scan the full archive and select the trait(s) with the best fit
        to the expected Mendelian ratio, ranked purely by chi-square.

          Monohybrid → lowest χ² vs 3:1  (trait must be within the 2.1:1–3.9:1 band)
          Dihybrid   → lowest χ² vs 9:3:3:1 (all 4 classes must be present)

        Key design decisions
        --------------------
        - Families are POOLED by parent pair (all offspring of the same mother×father
          are merged), which is exactly how test_mendelian_laws detects law 3.
          This prevents per-family sample noise from hiding the best pair.
        - No hard chi-square ceiling for the scan: we rank by chi2 and pick the
          best available, so the button always shows something meaningful even when
          no family individually clears the formal detection threshold of 4.0.
        - The formal LAW2_DOM_FRAC band is still enforced for monohybrid so we
          don't accidentally show a 1:1 trait as "3:1".
        """
        app  = getattr(self, "app", None)
        mode = self._cross_mode.get()
        lbl_map = dict(zip(self._cross_trait_keys, self._cross_trait_labels))

        try:
            plants = dict((getattr(app, "archive", {}) or {}).get("plants", {}) or {})
        except Exception:
            plants = {}

        if not plants:
            try:
                self._cross_say("No plants in the archive yet.", level="info")
            except Exception:
                pass
            return

        # ── helpers ───────────────────────────────────────────────────────────

        def _tv(snap, key):
            try:
                if self._trait_hidden(snap, key):
                    return ""       # not discovered yet
                t = snap.get("traits", {}) if isinstance(snap, dict)                     else getattr(snap, "traits", {}) or {}
                return str(t.get(key, "")).strip().lower()
            except Exception:
                return ""

        def _mid(snap):
            v = snap.get("mother_id") if isinstance(snap, dict)                 else getattr(snap, "mother_id", None)
            return str(v) if v not in (None, "", -1) else ""

        def _fid(snap):
            v = snap.get("father_id") if isinstance(snap, dict)                 else getattr(snap, "father_id", None)
            return str(v) if v not in (None, "", -1) else ""

        def _sid(snap):
            v = snap.get("id") if isinstance(snap, dict) else getattr(snap, "id", None)
            return str(v) if v is not None else ""

        # Pool all snaps by parent pair (same logic as test_mendelian_laws).
        # This merges all offspring of the same cross so chi-square is stable.
        from collections import defaultdict
        family_index = defaultdict(list)
        for snap in plants.values():
            m, f = _mid(snap), _fid(snap)
            if not m:
                continue
            family_index[(m, f if f else m)].append(snap)
        # Harvested seeds not sown count too (seed shape and colour show on
        # the pea itself), as in the Punnett square and the Pod Seeds view
        for (m, f), sibs in list(family_index.items()):
            try:
                sibs.extend(self._unsown_seed_snaps(m, f, list(sibs)))
            except Exception:
                pass

        # ── full archive scan ─────────────────────────────────────────────────
        # best_law2: (chi2, N, index_pid, tk)
        # best_law3: (chi2, N, index_pid, tk1, tk2)
        # No hard chi2 ceiling — rank by best available, let the user see data.
        best_law2 = None
        best_law3 = None

        # The scan ranks by chi-square and only needs enough to tell a ratio
        # at all (the laws' own detection still asks for LAW2_MIN_N): with
        # 5-6 peas per pod a family rarely reaches 65.
        SCAN_MIN_N = 12
        SCAN_FRAC = (0.62, 0.86)                 # about 1.6:1 … 6:1 (not 1:1)
        for (m, f), sibs in family_index.items():
            _sown = [s_ for s_ in sibs if not (isinstance(s_, dict) and s_.get("_unsown"))]
            if not _sown:
                continue
            index_pid = _sid(_sown[0])

            # ── monohybrid: best 3:1 trait ────────────────────────────────────
            if len(sibs) >= SCAN_MIN_N:
                for tk in self._cross_trait_keys:
                    meta = self._CROSS_TRAIT_META.get(tk)
                    if not meta:
                        continue
                    _, _, dom_ph, rec_ph, _ = meta
                    dom = sum(1 for s in sibs if _tv(s, tk) == dom_ph)
                    rec = sum(1 for s in sibs if _tv(s, tk) == rec_ph)
                    total = dom + rec
                    if total < SCAN_MIN_N:
                        continue
                    dom_frac = dom / float(total)
                    # a band, so a 1:1 trait isn't shown as "3:1"
                    if not (SCAN_FRAC[0] <= dom_frac <= SCAN_FRAC[1]):
                        continue
                    exp_dom = 0.75 * total
                    exp_rec = 0.25 * total
                    chi2 = ((dom - exp_dom)**2 / exp_dom
                            + (rec - exp_rec)**2 / exp_rec)
                    if (best_law2 is None
                            or chi2 < best_law2[0]
                            or (chi2 == best_law2[0] and total > best_law2[1])):
                        best_law2 = (chi2, total, index_pid, tk)

            # ── dihybrid: best 9:3:3:1 pair ──────────────────────────────────
            # Minimum N is halved vs formal detection so per-family noise doesn't
            # hide pairs that are clearly present in pooled data.
            min_n3 = 16
            if len(sibs) >= min_n3:
                for i, tk1 in enumerate(self._cross_trait_keys):
                    meta1 = self._CROSS_TRAIT_META.get(tk1)
                    if not meta1:
                        continue
                    _, _, dom1, rec1, _ = meta1
                    for tk2 in self._cross_trait_keys[i + 1:]:
                        meta2 = self._CROSS_TRAIT_META.get(tk2)
                        if not meta2:
                            continue
                        _, _, dom2, rec2, _ = meta2
                        counts = {("D","D"): 0, ("D","r"): 0,
                                  ("r","D"): 0, ("r","r"): 0}
                        for s in sibs:
                            v1, v2 = _tv(s, tk1), _tv(s, tk2)
                            if not v1 or not v2:
                                continue
                            counts[("D" if v1 != rec1 else "r",
                                    "D" if v2 != rec2 else "r")] += 1
                        total = sum(counts.values())
                        if total < min_n3:
                            continue
                        # All 4 classes must be present
                        if any(v == 0 for v in counts.values()):
                            continue
                        exp_r = {("D","D"): 9, ("D","r"): 3,
                                 ("r","D"): 3, ("r","r"): 1}
                        chi2 = sum((counts[k] - exp_r[k] * total / 16.0) ** 2
                                   / (exp_r[k] * total / 16.0)
                                   for k in counts)
                        # No ceiling — just pick lowest chi2 across all pairs
                        if (best_law3 is None
                                or chi2 < best_law3[0]
                                or (chi2 == best_law3[0] and total > best_law3[1])):
                            best_law3 = (chi2, total, index_pid, tk1, tk2)

        # ── apply results ─────────────────────────────────────────────────────

        found_pid = None

        if mode == "Dihybrid":
            if best_law3:
                _, _, found_pid, tk1, tk2 = best_law3
                self._cross_t1.set(lbl_map[tk1])
                self._cross_t2.set(lbl_map[tk2])
            elif best_law2:
                _, _, found_pid, tk = best_law2
                self._cross_mode.set("Monohybrid")
                self._cross_t1.set(lbl_map[tk])
                try:
                    self._cross_say(
                        "No 9:3:3:1 data yet — switched to Monohybrid "
                        "with best 3:1 trait.", level="info")
                except Exception:
                    pass
            else:
                try:
                    self._cross_say(
                        "No fitting ratio found yet. "
                        "Grow more F2 offspring and try again.", level="info")
                except Exception:
                    pass
                return

        else:  # Monohybrid
            if best_law2:
                _, _, found_pid, tk = best_law2
                self._cross_t1.set(lbl_map[tk])
            elif best_law3:
                _, _, found_pid, tk1, tk2 = best_law3
                self._cross_mode.set("Dihybrid")
                self._cross_t1.set(lbl_map[tk1])
                self._cross_t2.set(lbl_map[tk2])
                try:
                    self._cross_say(
                        "No 3:1 data yet — switched to Dihybrid "
                        "with best 9:3:3:1 pair.", level="info")
                except Exception:
                    pass
            else:
                try:
                    self._cross_say(
                        "No fitting ratio found yet. "
                        "Grow more F2 offspring and try again.", level="info")
                except Exception:
                    pass
                return

        # ── show the winning family in the Punnett square ─────────────────────
        # Only the Punnett square switches to it: the selected plant, its
        # family tree and the rest of the window stay as they were (it used
        # to select that plant, so the family tree being studied was lost).
        if found_pid is not None:
            self._cross_pid = str(found_pid)
            try:
                _tr = self._cross_t1.get()
                if self._cross_mode.get() == "Dihybrid":
                    _tr += " × " + self._cross_t2.get()
                self._cross_say(f"Best fit: plant {found_pid} and its siblings ({_tr.lower()}). The "
                           f"family tree still shows plant {getattr(self, 'current_pid', '?')}.",
                           level="info")
            except Exception:
                pass

        self._on_cross_settings_changed(_skip_render=True)
        self._render_cross_tab(self._punnett_pid())


    def _render_cross_tab(self, pid):
        """Draw the Punnett square on self.cross_canvas for plant `pid`."""
        c = self.cross_canvas
        c.delete("all")
        self._cross_img_refs = []

        snap = self._get_snap(pid)
        if not snap:
            self._cross_msg(c, "No plant selected.")
            return

        def _g(k, d=None):
            return snap.get(k, d) if isinstance(snap, dict) else getattr(snap, k, d)

        mid, fid = _g("mother_id"), _g("father_id")

        lbl_to_key = dict(zip(self._cross_trait_labels, self._cross_trait_keys))
        tk1 = lbl_to_key.get(self._cross_t1.get(), "seed_color")
        tk2 = lbl_to_key.get(self._cross_t2.get(), "seed_shape")
        is_dihybrid = self._cross_mode.get() == "Dihybrid"

        if tk1 not in self._CROSS_TRAIT_META:
            self._cross_msg(c, f"Trait '{tk1}' not supported for cross diagrams.")
            return
        if is_dihybrid and tk1 == tk2:
            self._cross_msg(c, "Please select two different traits for the dihybrid cross.")
            return

        # Collect siblings (children sharing same two parents)
        plants = {}
        try:
            plants = self.app.archive.get("plants", {}) if hasattr(self, "app") else {}
        except Exception:
            pass

        def _tv(snap_obj, key):
            try:
                if self._trait_hidden(snap_obj, key):
                    return ""       # not discovered yet: left out
                t = snap_obj.get("traits", {}) if isinstance(snap_obj, dict) else getattr(snap_obj, "traits", {}) or {}
                v = str(t.get(key, "")).strip().lower()
                return "dwarf" if v == "short" else v
            except Exception:
                return ""

        siblings = []
        if mid not in (None, "", -1) and fid not in (None, "", -1):
            for _cid, cs in (plants.items() if isinstance(plants, dict) else []):
                cm = cs.get("mother_id") if isinstance(cs, dict) else getattr(cs, "mother_id", None)
                cf = cs.get("father_id") if isinstance(cs, dict) else getattr(cs, "father_id", None)
                if str(cm) == str(mid) and str(cf) == str(fid):
                    siblings.append(cs)
        elif mid not in (None, "", -1):
            # selfed — mother == father
            for _cid, cs in (plants.items() if isinstance(plants, dict) else []):
                cm = cs.get("mother_id") if isinstance(cs, dict) else getattr(cs, "mother_id", None)
                cf = cs.get("father_id") if isinstance(cs, dict) else getattr(cs, "father_id", None)
                if str(cm) == str(mid) and str(cf) == str(mid):
                    siblings.append(cs)

        if not siblings and mid in (None, "", -1):
            self._cross_msg(c,
                "This plant has no recorded parents.\n\n"
                "Select a plant with known parents to see the cross diagram.\n\n"
                "↺  Try another plant")
            return

        # Seed colour / shape: harvested seeds that were never sown count too
        if tk1 in SEED_TRAITS and (not is_dihybrid or tk2 in SEED_TRAITS):
            try:
                siblings = siblings + self._unsown_seed_snaps(mid, fid, siblings)
            except Exception:
                pass
        # "N known of M" — M = all siblings, N = those whose trait(s) are known
        self._cross_all_n = len(siblings)

        meta1 = self._CROSS_TRAIT_META[tk1]
        d1, r1, dom1, rec1, name1 = meta1

        if is_dihybrid:
            meta2 = self._CROSS_TRAIT_META[tk2]
            d2, r2, dom2, rec2, name2 = meta2
            self._draw_dihybrid(c, siblings, _tv,
                                tk1, d1, r1, dom1, rec1, name1,
                                tk2, d2, r2, dom2, rec2, name2)
        else:
            self._draw_monohybrid(c, siblings, _tv,
                                  tk1, d1, r1, dom1, rec1, name1)

        # Resize window to fit the newly rendered Punnett canvas
        self._schedule_auto_resize(60)

    # ── Monohybrid 2×2 ───────────────────────────────────────────────────────

    def _draw_monohybrid(self, c, siblings, _tv,
                         tk1, d1, r1, dom1, rec1, name1):
        CELL  = 110
        ML    = 90
        PAD   = 20
        FONT  = ("Segoe UI", 11, "bold")
        FONT_S= ("Segoe UI", 10)
        FONT_G= ("Segoe UI", 14, "bold")
        FG    = self.FG
        MUTED = self.MUTED

        # ── Measure title frame to compute all vertical positions ──────────────
        TITLE_TOP   = 6    # canvas y where title frame starts
        TITLE_GAP   = 10   # gap between title bottom and subtitle
        SUBTITLE_H  = 18   # approximate height of one line of FONT_S text
        SUBTITLE_GAP= 14   # gap between subtitle bottom and column-header rect top
        HEADER_H    = 38   # height of monohybrid column-header rect

        try:
            self._cross_title_frame.update_idletasks()
            title_h = max(self._cross_title_frame.winfo_reqheight(), 30)
        except Exception:
            title_h = 44

        subtitle_y = TITLE_TOP + title_h + TITLE_GAP   # anchor="n"
        MT = subtitle_y + SUBTITLE_H + SUBTITLE_GAP + HEADER_H

        gametes = [d1, r1]

        n_dom = sum(1 for s in siblings if _tv(s, tk1) != rec1 and _tv(s, tk1))
        n_rec = sum(1 for s in siblings if _tv(s, tk1) == rec1)
        total = n_dom + n_rec

        grid_cx = ML + CELL
        W = ML + 2 * CELL + PAD + 60
        H = MT + 2 * CELL + PAD + 140

        c.configure(scrollregion=(0, 0, W, H))
        self._punnett_content_w = W
        self._punnett_content_h = H

        # Embed title frame centred above the grid
        c.delete("punnett_title_win")
        try:
            c.create_window(grid_cx, TITLE_TOP, anchor="n",
                            window=self._cross_title_frame,
                            tags="punnett_title_win")
        except Exception:
            pass

        # Subtitle — positioned exactly below title, above headers
        c.create_text(grid_cx, subtitle_y,
                      text=f"Parent \u00d7 Parent  ({d1}{r1} \u00d7 {d1}{r1})",
                      fill=MUTED, font=FONT_S, anchor="n")

        # Column headers
        for ci, gam in enumerate(gametes):
            cx = ML + ci * CELL + CELL // 2
            c.create_rectangle(ML + ci * CELL, MT - 38, ML + (ci + 1) * CELL, MT,
                                fill="#fbf7ee", outline="#c8bfa8")
            c.create_text(cx, MT - 19, text=gam, fill=FG, font=FONT_G)

        # Row headers
        for ri, gam in enumerate(gametes):
            ry = MT + ri * CELL + CELL // 2
            c.create_rectangle(ML - 44, MT + ri * CELL, ML, MT + (ri + 1) * CELL,
                                fill="#fbf7ee", outline="#c8bfa8")
            c.create_text(ML - 22, ry, text=gam, fill=FG, font=FONT_G)

        # Diagonal corner header
        c.create_rectangle(ML - 44, MT - 38, ML, MT, fill="#e8dfc9", outline="#c8bfa8")
        c.create_text(ML - 22, MT - 19, text="×", fill=MUTED, font=FONT)

        # Cells
        for ri, rg in enumerate(gametes):
            for ci, cg in enumerate(gametes):
                x0 = ML + ci * CELL
                y0 = MT + ri * CELL
                x1, y1 = x0 + CELL, y0 + CELL

                geno = "".join(sorted([rg, cg], key=lambda x: (x.islower(), x.lower())))  # capital allele first
                is_dom = (d1 in [rg, cg])
                pheno = dom1 if is_dom else rec1
                cls_idx = 0 if is_dom else 1

                observed = n_dom if is_dom else n_rec
                has_data = observed > 0
                bg = self._PUNNETT_COLORS_MONO[cls_idx] if has_data else self._PUNNETT_DIM_MONO[cls_idx]

                c.create_rectangle(x0, y0, x1, y1, fill=bg, outline="#c8bfa8", width=2)

                # Trait icon — centred in cell
                try:
                    fake = {"traits": {tk1: pheno}}
                    im = self._icon_for_snap(tk1, fake, sx=1.2, sy=1.2)
                    if im:
                        c.create_image(x0 + CELL // 2, y0 + CELL // 2 - 10, image=im)
                        self._cross_img_refs.append(im)
                except Exception:
                    pass

                # Phenotype label only (genotype shown in row/col headers)
                c.create_text(x0 + CELL // 2, y1 - 14, text=pheno.capitalize(),
                               fill=FG if has_data else MUTED, font=FONT_S)

        # Count badges on phenotype classes
        for cls_idx, (pheno_label, observed) in enumerate(
                [(dom1, n_dom), (rec1, n_rec)]):
            bx = ML + 2 * CELL + 12
            by = MT + cls_idx * CELL + CELL // 2
            badge_col = self._PUNNETT_COLORS_MONO[cls_idx]
            c.create_oval(bx, by - 14, bx + 28, by + 14, fill=badge_col, outline="")
            c.create_text(bx + 14, by, text=str(observed),
                          fill=FG, font=("Segoe UI", 10, "bold"))

        # Legend / ratio summary — left-aligned and wrapped so text is never clipped
        ly = MT + 2 * CELL + 30
        ratio_str = self._cross_ratio_str([n_dom, n_rec], ["Dominant", "Recessive"])
        c.create_text(ML - 44, ly, text=ratio_str, fill=MUTED,
                      font=("Segoe UI", 11), anchor="nw",
                      width=W - (ML - 44) - 8)
        if total == 0:
            c.create_text(ML - 44, ly + 36,
                          text="No sibling data yet — showing expected structure.\n"
                               "Try another plant or grow more seeds.",
                          fill="#8B4226", font=("Segoe UI", 10), anchor="nw",
                          width=W - (ML - 44) - 8)

    # ── Dihybrid 4×4 ─────────────────────────────────────────────────────────

    def _draw_dihybrid(self, c, siblings, _tv,
                       tk1, d1, r1, dom1, rec1, name1,
                       tk2, d2, r2, dom2, rec2, name2):
        _scale  = 1.5 if getattr(self, "_punnett_large", False) else 1
        CELL  = int(95 * _scale)
        ML    = 108
        PAD   = 20
        FONT  = ("Segoe UI", 10, "bold")
        FONT_S= ("Segoe UI", 10)
        FONT_G= ("Segoe UI", 12, "bold")
        FG    = self.FG
        MUTED = self.MUTED

        # ── Measure title frame to compute all vertical positions ──────────────
        TITLE_TOP   = 6
        TITLE_GAP   = 10
        SUBTITLE_H  = 18
        SUBTITLE_GAP= 14
        HEADER_H    = 46   # height of dihybrid column-header rect

        try:
            self._cross_title_frame.update_idletasks()
            title_h = max(self._cross_title_frame.winfo_reqheight(), 30)
        except Exception:
            title_h = 44

        subtitle_y = TITLE_TOP + title_h + TITLE_GAP
        MT = subtitle_y + SUBTITLE_H + SUBTITLE_GAP + HEADER_H

        gametes = [(d1, d2), (d1, r2), (r1, d2), (r1, r2)]
        gam_labels = [f"{a}{b}" for a, b in gametes]

        counts = {(True, True): 0, (True, False): 0, (False, True): 0, (False, False): 0}
        total = 0
        for s in siblings:
            v1 = _tv(s, tk1); v2 = _tv(s, tk2)
            if v1 and v2:
                counts[(v1 != rec1, v2 != rec2)] += 1
                total += 1

        pheno_class_names = [
            f"{dom1.capitalize()} + {dom2.capitalize()}",
            f"{dom1.capitalize()} + {rec2.capitalize()}",
            f"{rec1.capitalize()} + {dom2.capitalize()}",
            f"{rec1.capitalize()} + {rec2.capitalize()}",
        ]
        pheno_class_keys = [(True,True),(True,False),(False,True),(False,False)]
        expected_ratio = [9, 3, 3, 1]

        LEGEND_X = ML + 4 * CELL + 18
        LEGEND_W = int(200 * _scale)
        W = LEGEND_X + LEGEND_W + PAD
        H = MT + 4 * CELL + PAD + 140

        c.configure(scrollregion=(0, 0, W, H))
        self._punnett_content_w = W
        self._punnett_content_h = H

        grid_cx = ML + 2 * CELL

        # Embed title frame centred above the grid
        c.delete("punnett_title_win")
        try:
            c.create_window(grid_cx, TITLE_TOP, anchor="n",
                            window=self._cross_title_frame,
                            tags="punnett_title_win")
        except Exception:
            pass

        # Subtitle — positioned exactly below title, above headers
        parent_gam_str = f"{d1}{d2} / {r1}{r2}"
        c.create_text(grid_cx, subtitle_y, anchor="n",
                      text=f"Parent \u00d7 Parent  ({parent_gam_str}  \u00d7  {parent_gam_str})",
                      fill=MUTED, font=FONT_S)

        # Column headers
        for ci, gl in enumerate(gam_labels):
            cx = ML + ci * CELL + CELL // 2
            c.create_rectangle(ML + ci * CELL, MT - 46, ML + (ci+1)*CELL, MT,
                                fill="#fbf7ee", outline="#c8bfa8")
            c.create_text(cx, MT - 23, text=gl, fill=FG, font=FONT_G)

        # Row headers
        for ri, gl in enumerate(gam_labels):
            ry = MT + ri * CELL + CELL // 2
            c.create_rectangle(ML - 52, MT + ri * CELL, ML, MT + (ri+1)*CELL,
                                fill="#fbf7ee", outline="#c8bfa8")
            c.create_text(ML - 26, ry, text=gl, fill=FG, font=FONT_G)

        # Corner
        c.create_rectangle(ML - 52, MT - 46, ML, MT, fill="#e8dfc9", outline="#c8bfa8")
        c.create_text(ML - 26, MT - 23, text="×", fill=MUTED, font=FONT)

        # Cells
        for ri, (ra1, ra2) in enumerate(gametes):
            for ci, (ca1, ca2) in enumerate(gametes):
                x0 = ML + ci * CELL
                y0 = MT + ri * CELL
                x1, y1 = x0 + CELL, y0 + CELL

                # Genotype strings per trait
                t1_alleles = sorted([ra1, ca1], key=lambda x: (x.islower(), x.lower()))
                t2_alleles = sorted([ra2, ca2], key=lambda x: (x.islower(), x.lower()))

                is_dom_t1 = d1 in [ra1, ca1]
                is_dom_t2 = d2 in [ra2, ca2]
                cls_key   = (is_dom_t1, is_dom_t2)
                cls_idx   = pheno_class_keys.index(cls_key)
                observed  = counts[cls_key]
                has_data  = observed > 0

                bg = self._PUNNETT_COLORS[cls_idx] if has_data else self._PUNNETT_DIM[cls_idx]
                c.create_rectangle(x0, y0, x1, y1, fill=bg, outline="#c8bfa8", width=1)

                mid_x = x0 + CELL // 2
                pheno1 = dom1 if is_dom_t1 else rec1
                pheno2 = dom2 if is_dom_t2 else rec2

                _fs_label = int(round(max(7, 8 * _scale)))
                _fs_n     = int(round(max(7, 7 * _scale)))

                # Icons for both traits — centred in the cell
                icon_y   = y0 + CELL // 2 - int(10 * _scale)
                icon_sx  = 0.75 * _scale
                icon_off = int(16 * _scale)
                try:
                    _ft1 = {"pod_color": "green", "flower_color": "purple"}
                    _ft1[tk1] = pheno1
                    fake1 = {"traits": _ft1}
                    im1 = self._icon_for_snap(tk1, fake1, sx=icon_sx, sy=icon_sx)
                    if im1:
                        c.create_image(mid_x - icon_off, icon_y, image=im1)
                        self._cross_img_refs.append(im1)
                except Exception:
                    pass
                try:
                    _ft2 = {"pod_color": "green", "flower_color": "purple"}
                    _ft2[tk2] = pheno2
                    fake2 = {"traits": _ft2}
                    im2 = self._icon_for_snap(tk2, fake2, sx=icon_sx, sy=icon_sx)
                    if im2:
                        c.create_image(mid_x + icon_off, icon_y, image=im2)
                        self._cross_img_refs.append(im2)
                except Exception:
                    pass

                # Phenotype labels only (genotype shown in row/col headers)
                c.create_text(mid_x, y0 + int(10 * _scale), text=pheno1.capitalize(),
                               fill=FG if has_data else MUTED,
                               font=("Segoe UI", _fs_label, "bold"), anchor="center")
                c.create_text(mid_x, y1 - int(22 * _scale), text=pheno2.capitalize(),
                               fill=FG if has_data else MUTED,
                               font=("Segoe UI", _fs_label, "bold"), anchor="center")

                # Observed count
                n_text = f"n = {observed}" if has_data else "n = 0"
                c.create_text(mid_x, y1 - int(8 * _scale), text=n_text,
                               fill=FG if has_data else "#a09a8c",
                               font=("Segoe UI", _fs_n), anchor="center")

        # ── Legend aligned beside the grid ────────────────────────────────────
        # Each of the 4 phenotype classes corresponds to a band of rows in the grid.
        # Class 0 (TT): rows 0 only → gametes (d1d2 × *) → first 1 row of grid row-headers
        # but for a dihybrid Punnett the row structure is simply 4 rows total.
        # We center each legend entry on the vertical midpoint of the row-band it belongs to:
        #   class 0 (DD): rows 0       → y_center = MT + 0.5*CELL
        #   class 1 (Dr): rows 1       → y_center = MT + 1.5*CELL
        #   class 2 (rD): rows 2       → y_center = MT + 2.5*CELL
        #   class 3 (rr): rows 3       → y_center = MT + 3.5*CELL
        # The row of the grid that produces each class depends on the row gamete, not a fixed map,
        # so we instead spread legend entries evenly across the full grid height, one per CELL.
        lx = LEGEND_X
        _sw = int(14 * _scale)   # swatch width
        _sh = int( 6 * _scale)   # swatch half-height above/below center
        _lfs_name = int(round(max(10, 10 * _scale)))
        _lfs_note = int(round(max( 9,  9 * _scale)))
        for i, (cls_key, cls_name, exp) in enumerate(
                zip(pheno_class_keys, pheno_class_names, expected_ratio)):
            observed = counts[cls_key]
            has_data = observed > 0
            col = self._PUNNETT_COLORS[i] if has_data else self._PUNNETT_DIM[i]
            ly_center = MT + i * CELL + CELL // 2
            exp_pct = int(round(exp / 16 * 100))
            # colour swatch
            c.create_rectangle(lx, ly_center - _sh - 2, lx + _sw, ly_center + _sh,
                                fill=col, outline="")
            # phenotype name
            c.create_text(lx + _sw + 6, ly_center - _sh, anchor="w", text=cls_name,
                          fill=FG if has_data else MUTED, font=("Segoe UI", _lfs_name, "bold"))
            # observed + expected on second line
            c.create_text(lx + _sw + 6, ly_center + _sh, anchor="w",
                          text=f"Observed: {observed}  (exp. ~{exp_pct}%)",
                          fill=MUTED, font=("Segoe UI", _lfs_note))

        # Ratio summary below grid — left-aligned from grid left edge, with wrap
        cy_summary = MT + 4 * CELL + 28
        GRID_W = 4 * CELL   # grid content width for text wrapping
        counts_list = [counts[k] for k in pheno_class_keys]
        ratio_str = self._cross_ratio_str(counts_list, pheno_class_names)
        c.create_text(ML - 52, cy_summary, anchor="nw",
                      text=ratio_str, fill=MUTED, font=("Segoe UI", 11),
                      width=ML + GRID_W + 52)
        if total == 0:
            c.create_text(ML - 52, cy_summary + 36, anchor="nw",
                          text="No sibling data yet — showing expected structure. "
                               "Try another plant or grow more seeds.",
                          fill="#8B4226", font=("Segoe UI", 10),
                          width=ML + GRID_W + 52)

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _cross_msg(self, c, text):
        """Show a centred message on the cross canvas."""
        try:
            c.update_idletasks()
            w = max(c.winfo_width(), 500)
            h = max(c.winfo_height(), 300)
        except Exception:
            w, h = 500, 300
        c.configure(scrollregion=(0, 0, w, h))
        # keep the trait buttons on top, so another trait can be chosen
        c.delete("punnett_title_win")
        try:
            c.create_window(w // 2, 6, anchor="n", window=self._cross_title_frame,
                            tags="punnett_title_win")
        except Exception:
            pass
        c.create_text(w // 2, h // 2, text=text, fill=self.MUTED,
                      font=("Segoe UI", 13), justify="center", anchor="center")

    def _cross_ratio_str(self, counts, labels):
        """Format observed counts as a ratio string."""
        total = sum(counts)
        m_all = int(getattr(self, "_cross_all_n", 0) or 0)
        known = (f"  —  {total} known of {m_all}" if m_all > total else "")
        if total == 0:
            return "Observed ratio: — (no data)" + known
        ratio = " : ".join(f"{c}" for c in counts)
        # the ratio on its own line, the shares of the classes below it
        pct = "  /  ".join(
            f"{labels[i]}: {counts[i]/total*100:.0f}%"
            for i in range(len(counts)) if counts[i] > 0)
        return f"Observed ratio: {ratio}   (N = {total}){known}\n{pct}"
