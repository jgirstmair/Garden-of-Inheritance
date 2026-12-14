"""
The plant-number icon: a little pixel-art plant (a crown flower on a stem,
two leaves) shown in place of "#" before a plant's number wherever the
number stands alone — the family tree, tables, a plot's label, window
titles. In sentences the game says "plant 761" instead.

icons/plant_id.png (16 px), plant_id_32.png, plant_id_48.png: pixel art,
so only whole multiples of 16 px are offered (anything else would blur).
"""
import os
import tkinter as tk

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
_FILES = {16: "plant_id.png", 32: "plant_id_32.png", 48: "plant_id_48.png"}
_CACHE = {}


def size_for(px):
    """The icon size that fits a line of about `px` pixels."""
    px = int(px or 16)
    return 48 if px >= 44 else (32 if px >= 26 else 16)


def photo(master=None, px=16):
    """The icon as a PhotoImage (kept, one per size), or None."""
    s = size_for(px)
    try:
        interp = (master or tk._default_root).tk
    except Exception:
        interp = None
    key = (id(interp), s)
    ph = _CACHE.get(key)
    if ph is not None:
        return ph
    try:
        ph = tk.PhotoImage(file=os.path.join(_DIR, _FILES[s]), master=master)
    except Exception:
        return None
    _CACHE[key] = ph
    return ph


def pil(px=16):
    """The icon as a PIL image (RGBA), or None."""
    try:
        from PIL import Image
        return Image.open(os.path.join(_DIR, _FILES[size_for(px)])).convert("RGBA")
    except Exception:
        return None
