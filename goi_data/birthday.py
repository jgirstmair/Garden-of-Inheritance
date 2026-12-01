"""
A little secret of the garden: Gregor Mendel's birthday, 20 July (he was
born on 20 July 1822 in Heinzendorf; he himself always gave the 22nd).

On that day, in a garden of one's own (not the tutorial, not a mission),
the first plant looked at in the Inspect window that has a ripe pod
crossed by hand gets a small paper party hat on that pod. Harvest it, and
Mendel wears the hat himself for the rest of the day, and a secret
achievement is earned.

Everything here is quiet: no message announces the hat, it is simply there
for the one who looks.
"""
import datetime as dt
import logging

try:
    from PIL import Image, ImageDraw, ImageTk
except Exception:          # (the game itself needs PIL anyway)
    Image = ImageDraw = ImageTk = None

BIRTHDAY = (7, 20)
ACH_KEY = "mendel_birthday"
ACH_TITLE = "Happy Birthday, Gregor"
ACH_DESC = ("Found the pod with the party hat on Mendel's birthday, 20 July, "
            "and harvested it.")

# the paper hat: muted brick red with cream stripes, a golden pompom
_RED = (176, 64, 52, 255)
_RED_DARK = (128, 44, 36, 255)
_CREAM = (240, 226, 188, 255)
_GOLD = (232, 182, 72, 255)
_INK = (59, 42, 26, 255)

# Where the hat sits on Mendel in each of his portraits (they share one
# pose per mood across the seasons): centre x of the hat's brim, y of the
# brim (a little into the hair), tilt in degrees (+ leans right). Pictures
# not listed here (e.g. the short planting ones) simply show no hat.
_PORTRAIT_HAT = {
    "looking":     (72, 47, -14),
    "noting":      (72, 49, -12),
    "thinking":    (70, 47, -14),
    "thinking2":   (84, 52, 14),
    "eyes-closed": (72, 47, -14),
    "smiling":     (71, 47, -14),
    "watering":    (90, 57, 18),
}
_PORTRAIT_SIZE = (158, 265)        # the portraits' own size (the table is in it)


def _date(app):
    try:
        g = app.garden
        return (int(g.year), int(g.month), int(g.day_of_month))
    except Exception:
        return None


def eligible(app):
    """A garden of one's own: not the tutorial, not a mission, not behind
    the start-up screen."""
    if getattr(app, "_tutorial_active", False) or getattr(app, "_startup_hold", False):
        return False
    try:
        import missions as _ms
        if _ms.active_mission(app):
            return False
    except Exception:
        pass
    return True


def is_birthday(app):
    d = _date(app)
    return bool(d) and (d[1], d[2]) == BIRTHDAY and eligible(app)


# ---------------------------------------------------------------- the pod
def birthday_pod(app, fls, ripe_crossed):
    """The flower index (of `fls`) whose pod wears the hat, or None.
    `ripe_crossed`: indices of this plant's ripe, hand-crossed pods still
    on it. One pod per birthday: the first one seen."""
    if not is_birthday(app):
        return None
    year = _date(app)[0]
    for k, f in enumerate(fls):
        if isinstance(f, dict) and f.get("bday") == year and not f.get("harvested"):
            return k
    if getattr(app, "_bday_pod_year", None) == year or not ripe_crossed:
        return None             # this year's hat is elsewhere (or was found)
    k = sorted(ripe_crossed)[0]
    try:
        fls[k]["bday"] = year
    except Exception:
        return None
    app._bday_pod_year = year
    return k


def on_pod_harvested(app, plant, flower):
    """Called for every pod harvested: the hat's pod brings the surprise."""
    try:
        d = _date(app)
        if not d or not isinstance(flower, dict) or flower.get("bday") != d[0]:
            return
        if (d[1], d[2]) != BIRTHDAY:
            return
        flower["bday"] = None           # (found: it doesn't come back)
        app._bday_pod_year = d[0]
        app._bday_hat_day = d
        try:
            mp = getattr(app, "_mendel_portrait", None)
            if mp is not None:
                mp.refresh()
        except Exception:
            pass
        new = False
        try:
            new = app._award_achievement(ACH_KEY)
        except Exception:
            pass
        text = ("A pod in a party hat! Today is the twentieth of July: Brother Gregor "
                f"was born on this day in 1822, in Heinzendorf. Happy birthday, Gregor. "
                "(He himself always said it was the twenty-second, but the parish "
                "book says the twentieth.)")
        try:
            if new:
                app.root.after(400, lambda: app._show_cyril_congrats(ACH_TITLE, text))
            else:
                app._toast("A pod in a party hat. Happy birthday, Gregor!", level="info")
        except Exception:
            pass
    except Exception:
        logging.debug("birthday pod", exc_info=True)


# ------------------------------------------------------------- Mendel's hat
def hat_on(app):
    """Mendel wears the hat: on the birthday whose pod was harvested."""
    d = _date(app)
    return bool(d) and getattr(app, "_bday_hat_day", None) == d and eligible(app)


def _hat(base_w, height, tilt):
    """A small paper party hat (RGBA), pixel-sharp like the game's art,
    tilted by `tilt` degrees. Returns (image, brim centre x, brim y)."""
    W, H = base_w + 6, height + 6
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = (W / 2.0, 3)
    left, right = (3, H - 3), (W - 3, H - 3)
    # cone with stripes: fill red, then cream bands, cut to the cone
    cone = Image.new("L", (W, H), 0)
    ImageDraw.Draw(cone).polygon([top, left, right], fill=255)
    body = Image.new("RGBA", (W, H), _RED)
    bd = ImageDraw.Draw(body)
    step = max(4, height // 4)
    for y0 in range(-W, H + W, step * 2):
        bd.polygon([(0, y0), (W, y0 - W * 0.45), (W, y0 - W * 0.45 + step * 0.9),
                    (0, y0 + step * 0.9)], fill=_CREAM)
    im.paste(body, (0, 0), cone)
    # a darker brim and the outline
    d.line([left, right], fill=_RED_DARK, width=2)
    d.polygon([top, left, right], outline=_INK)
    # the pompom
    r = max(2, base_w // 7)
    d.ellipse([top[0] - r, top[1] - r, top[0] + r, top[1] + r], fill=_GOLD, outline=_INK)
    # tilt about the brim's centre
    out = im.rotate(-tilt, resample=Image.NEAREST, expand=True)
    # where the brim centre went
    import math
    cx, cy = W / 2.0, H - 3
    a = math.radians(tilt)
    ox, oy = W / 2.0, H / 2.0
    dx, dy = cx - ox, cy - oy
    rx = dx * math.cos(a) - dy * math.sin(a)
    ry = dx * math.sin(a) + dy * math.cos(a)
    return out, out.width / 2.0 + rx, out.height / 2.0 + ry


_portrait_cache = {}


def portrait_with_hat(pil, mood):
    """`pil` (a portrait of Mendel in `mood`) with the hat on his head; the
    picture unchanged if the mood has no hat place."""
    spot = _PORTRAIT_HAT.get(str(mood))
    if spot is None or Image is None:
        return pil
    try:
        img = pil.convert("RGBA")
        sx = img.width / float(_PORTRAIT_SIZE[0])
        sy = img.height / float(_PORTRAIT_SIZE[1])
        cx, by, tilt = spot
        key = (round(sx, 3), round(sy, 3), str(mood))
        hat = _portrait_cache.get(key)
        if hat is None:
            hat = _hat(int(round(22 * sx)), int(round(28 * sy)), tilt)
            _portrait_cache[key] = hat
        h_im, hx, hy = hat
        img.alpha_composite(h_im, (int(round(cx * sx - hx)), int(round(by * sy - hy))))
        return img
    except Exception:
        logging.debug("birthday portrait", exc_info=True)
        return pil


_pod_cache = {}


def pod_photo(icon_path, master=None):
    """The pod icon with a little hat sitting on the pod (PhotoImage)."""
    key = str(icon_path)
    hit = _pod_cache.get(key)
    if hit is not None:
        return hit
    try:
        img = Image.open(icon_path).convert("RGBA")
        bbox = img.split()[3].getbbox() or (0, 0, img.width, img.height)
        s = img.width / 64.0
        h_im, hx, hy = _hat(int(round(14 * s)), int(round(17 * s)), 16)
        # on the pod's back, a little right of its middle
        x = bbox[0] + (bbox[2] - bbox[0]) * 0.62
        y = bbox[1] + 3 * s
        img.alpha_composite(h_im, (max(0, int(round(x - hx))), max(0, int(round(y - hy)))))
        ph = ImageTk.PhotoImage(img, master=master)
        _pod_cache[key] = ph
        return ph
    except Exception:
        logging.debug("birthday pod picture", exc_info=True)
        return None
