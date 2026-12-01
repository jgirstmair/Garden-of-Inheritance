"""
Meteorological Observatory - temperature readings at Mendel's three times.

Mendel read the thermometer at 6:00, 14:00 and 22:00. The player can do the
same in the garden ("Your readings"), log real temperatures of today
("Today, outside"), and compare everything on one plot with:

  * Mendel's averages 1848-1878 (the "Mittel" rows of Liznar's tables V-VII,
    J. Liznar 1886, "Ueber das Klima von Bruenn", Verh. naturf. Ver. Bruenn 24: 3-70),
  * one of Mendel's years as he measured it (1848-1883),
  * Brno 2025 (data/brno_2025_06_14_22.csv).

The window follows the plant windows' look (parchment, flat tabs with the
one in front dark red). The plot is built once and only redrawn when a
switch changes; matplotlib is loaded the first time the plot is shown.
"""

import csv
import datetime as dt
import json
import logging
import os
import platform
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, StringVar

_IS_MAC = (platform.system() == "Darwin")

# --- look (as the plant windows: plant_window.py / the Genotype viewer) -----
BG = "#f5f0e6"            # window
CARD = "#fbf7ee"          # cards and the plot's surface
CARD_EDGE = "#ddd4bf"
INK = "#3b2a1a"
MUTED = "#7a6a55"
CHIP = "#e8dfc9"          # a switch that is off
CHIP_ON = "#8B4226"       # a switch that is on (as the tab in front)
GREEN = "#7A9A3C"         # the main action when it can be done
GREY_BTN = "#e0dccf"
FONT = "Segoe UI"

# the three times of day: one colour each, everywhere (validated: CVD-safe,
# >= 3:1 on the card surface)
TIME_COLORS = {6: "#2f6db5", 14: "#c4562a", 22: "#6a4c9c"}
HOUR_NAMES = {6: "Morning", 14: "Afternoon", 22: "Evening"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Mendel's averages ("Mittel", Liznar tables V-VII, 1848-1878): used if the
# climate file can't be read
_MITTEL = {
    1: {6: -3.9, 14: -0.5, 22: -2.8}, 2: {6: -2.5, 14: 2.5, 22: -0.9},
    3: {6: 0.2, 14: 7.1, 22: 2.3}, 4: {6: 5.0, 14: 14.1, 22: 7.7},
    5: {6: 9.9, 14: 19.1, 22: 12.2}, 6: {6: 14.4, 14: 23.5, 22: 16.2},
    7: {6: 15.3, 14: 25.1, 22: 17.7}, 8: {6: 14.9, 14: 24.0, 22: 17.3},
    9: {6: 10.6, 14: 20.2, 22: 13.2}, 10: {6: 6.8, 14: 14.5, 22: 8.8},
    11: {6: 1.7, 14: 5.4, 22: 2.7}, 12: {6: -2.4, 14: 0.5, 22: -1.9},
}
AVG_LABEL = "Mendel's averages 1848–1878"

# (kept for older code that imports them)
FONT_TITLE, FONT_HEADING, FONT_BODY, FONT_SMALL, FONT_TEMP_DISPLAY = 14, 12, 11, 10, 20
MATPLOTLIB_AVAILABLE = None      # known once the plot is first shown


def _doy_x(date_obj):
    """A date as a position on the plot: 1.0 = 1 January ... 13.0 = end of
    December (each month one unit wide)."""
    y, m = date_obj.year, date_obj.month
    nxt = dt.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    dim = (nxt - dt.date(y, m, 1)).days
    return m + (date_obj.day - 0.5) / dim


def _periodic_curve(values, n=480):
    """A smooth closed curve through 12 monthly values placed at mid-month,
    wrapping December into January: xs, ys (x from 1.0 = 1 January to
    13.0 = 31 December). Monotone between two months (Fritsch-Carlson): it
    passes through every value and never goes beyond its two neighbours, so
    the smoothing adds no highs or lows that are not in the numbers."""
    v = [float(x) for x in values]
    N = len(v)
    d = [v[(i + 1) % N] - v[i] for i in range(N)]          # slope to the next month
    m = []
    for i in range(N):
        a, b = d[i - 1], d[i]                              # in and out of month i
        m.append(0.0 if a * b <= 0 else (a + b) / 2.0)
    for i in range(N):                                     # keep each piece monotone
        if d[i] == 0:                                      # flat: flat at both ends
            m[i] = m[(i + 1) % N] = 0.0
            continue
        al, be = m[i] / d[i], m[(i + 1) % N] / d[i]
        t = al * al + be * be
        if t > 9.0:
            k = 3.0 / t ** 0.5
            m[i] = k * al * d[i]
            m[(i + 1) % N] = k * be * d[i]
    xs, ys = [], []
    steps = max(4, n // N)
    for i in range(-1, N):                                 # (-1: December before 1 January)
        p0, p1 = v[i % N], v[(i + 1) % N]
        m0, m1 = m[i % N], m[(i + 1) % N]
        for k in range(steps):
            t = k / float(steps)
            h00 = 2 * t ** 3 - 3 * t * t + 1
            h10 = t ** 3 - 2 * t * t + t
            h01 = -2 * t ** 3 + 3 * t * t
            h11 = t ** 3 - t * t
            x = i + 1.5 + t
            if 1.0 <= x <= 13.0:
                xs.append(x)
                ys.append(h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1)
    # the very end (31 December)
    if xs and xs[-1] >= 13.0:
        return xs, ys
    t = 0.5
    p0, p1, m0, m1 = v[N - 1], v[0], m[N - 1], m[0]
    xs.append(13.0)
    ys.append((2 * t ** 3 - 3 * t * t + 1) * p0 + (t ** 3 - 2 * t * t + t) * m0
              + (-2 * t ** 3 + 3 * t * t) * p1 + (t ** 3 - t * t) * m1)
    return xs, ys


def _flat_button(parent, text, command, bg=GREY_BTN, fg=INK, bold=False, size=11, padx=12, pady=5,
                 image=None):
    """A flat button that keeps its colours on every system (a Label: the
    Mac ignores a Button's colours). image: a small picture left of the text."""
    b = tk.Label(parent, text=text, bg=bg, fg=fg, cursor="hand2", padx=padx, pady=pady,
                 font=(FONT, size, "bold" if bold else "normal"))
    if image is not None:
        b.configure(image=image, compound="left")
        b.image = image
    b._bg = bg
    b._enabled = True

    def _click(_e=None):
        if getattr(b, "_enabled", True):
            command()
    b.bind("<Button-1>", _click)
    b.bind("<Enter>", lambda e: b._enabled and b.configure(bg=_shade(b._bg)))
    b.bind("<Leave>", lambda e: b.configure(bg=b._bg))
    return b


def _set_button(b, bg=None, fg=None, enabled=None, text=None):
    if bg is not None:
        b._bg = bg
        b.configure(bg=bg)
    if fg is not None:
        b.configure(fg=fg)
    if enabled is not None:
        b._enabled = bool(enabled)
        b.configure(cursor="hand2" if enabled else "arrow")
    if text is not None:
        b.configure(text=text)


_icon_cache = {}


def _icon(name):
    """A small picture from the game's icons folder (None if missing)."""
    if name in _icon_cache:
        return _icon_cache[name]
    img = None
    try:
        from PIL import Image, ImageTk
        try:
            from icon_loader import ICONS_DIR
        except Exception:
            ICONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
        pth = os.path.join(ICONS_DIR, name)
        if os.path.isfile(pth):
            img = ImageTk.PhotoImage(Image.open(pth).convert("RGBA"))
    except Exception:
        img = None
    _icon_cache[name] = img
    return img


def _shade(hex_color, f=0.92):
    try:
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))
    except Exception:
        return hex_color


class TemperatureTracker:
    """Temperature readings following Mendel's schedule."""

    VALID_HOURS = [6, 14, 22]
    HOUR_NAMES = HOUR_NAMES

    def __init__(self, garden_env, data_dir="data",
                 climate_csv="climate/mendel_monthly_6_14_22.csv"):
        self.garden_env = garden_env
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.measurements = []
        self.measurements_file = self.data_dir / "temperature_measurements.json"
        self.modern_measurements = []
        self.modern_measurements_file = self.data_dir / "modern_temperature_measurements.json"
        self.mendel_averages = self._load_averages(climate_csv)
        self._load_measurements()
        self._load_modern_measurements()
        self.window = None
        self._brno_cache = None
        self._plot = None

    # ------------------------------------------------------------------ data
    def _load_averages(self, path):
        """Mendel's averages at 6, 14 and 22 h per month (the averages file;
        a year-by-year file is averaged over its years)."""
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            acc = {}
            for r in rows:
                m = int(r["month"])
                d = acc.setdefault(m, {6: [], 14: [], 22: []})
                d[6].append(float(r["T06_C"]))
                d[14].append(float(r["T14_C"]))
                d[22].append(float(r["T22_C"]))
            out = {m: {h: sum(v[h]) / len(v[h]) for h in (6, 14, 22)} for m, v in acc.items()}
            if len(out) == 12:
                return out
        except Exception:
            pass
        return {m: dict(v) for m, v in _MITTEL.items()}

    def _load_list(self, path):
        out = []
        if not path.exists():
            return out
        try:
            with open(path, "r") as f:
                loaded = json.load(f)
        except Exception:
            logging.warning("Observatory: could not read %s", path, exc_info=True)
            return out
        fixed = 0
        for m in loaded:
            if not isinstance(m, dict) or "temperature" not in m or "hour" not in m:
                continue
            if "month" not in m or "year" not in m:
                try:
                    d = dt.datetime.strptime(m["date"], "%Y-%m-%d")
                    m["month"], m["year"] = d.month, d.year
                    fixed += 1
                except Exception:
                    continue
            out.append(m)
        return out

    def _load_measurements(self):
        self.measurements = self._load_list(self.measurements_file)

    def _load_modern_measurements(self):
        self.modern_measurements = self._load_list(self.modern_measurements_file)

    def _save_list(self, path, data):
        try:
            tmp = path.with_suffix(".tmp")
            with open(tmp, "w") as f:
                json.dump(data, f, separators=(",", ":"))
            os.replace(tmp, path)
        except Exception:
            logging.warning("Observatory: could not save %s", path, exc_info=True)

    def _save_measurements(self):
        self._save_list(self.measurements_file, self.measurements)

    def _save_modern_measurements(self):
        self._save_list(self.modern_measurements_file, self.modern_measurements)

    def _climate(self):
        try:
            import garden as _gm
            c = getattr(_gm, "_CLIMATE_V2_SINGLETON", None)
            if c is not None:
                return c
        except Exception:
            pass
        return getattr(self.garden_env, "climate", None)

    def _year_record(self, year):
        """Mendel's own readings of `year`: {month: {6:, 14:, 22:}} or None."""
        c = self._climate()
        ym = getattr(c, "yearly_monthly", None) or {}
        rec = {m: ym.get((int(year), m)) for m in range(1, 13)}
        if not any(rec.values()):
            return None
        return {m: ({6: v[0], 14: v[1], 22: v[2]} if v else None) for m, v in rec.items()}

    def _records_mode(self):
        return str(getattr(self._climate(), "mode", "") or "").lower() == "historical"

    def _expected(self, year, month, hour):
        """What Mendel's numbers say for this reading: (value, what it is)."""
        if self._records_mode():
            rec = self._year_record(year)
            if rec and rec.get(month):
                return rec[month][hour], f"Mendel {year}"
        v = self.mendel_averages.get(month, {}).get(hour)
        return v, "Mendel's average"

    def _brno(self):
        """Brno 2025 readings at 6, 14, 22 h (cached): list of (x, hour, temp)."""
        if self._brno_cache is not None:
            return self._brno_cache
        pts = []
        p = self.data_dir / "brno_2025_06_14_22.csv"
        try:
            with open(p, "r", encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    try:
                        h = int(r["time_local"].split(":")[0])
                        if h in (6, 14, 22):
                            d = dt.datetime.strptime(r["date"], "%Y-%m-%d").date()
                            pts.append((_doy_x(d), h, float(r["temperature_2m_C"]), d.month))
                    except Exception:
                        continue
        except Exception:
            pass
        self._brno_cache = pts
        return pts

    # ------------------------------------------------------------- reading
    def _get_datetime(self):
        try:
            if hasattr(self.garden_env, "_get_datetime"):
                return self.garden_env._get_datetime()
            return dt.datetime(
                int(getattr(self.garden_env, "year", 1856)),
                int(getattr(self.garden_env, "month", 4)),
                int(getattr(self.garden_env, "day_of_month", 1)),
                int(getattr(self.garden_env, "clock_hour", 6)) % 24, 0)
        except Exception:
            return dt.datetime(1856, 4, 1, 6, 0)

    def can_measure_now(self):
        if not self.garden_env:
            return False, None, "No environment"
        now = self._get_datetime()
        hour = now.hour
        if hour not in self.VALID_HOURS:
            nxt = min([h for h in self.VALID_HOURS if h > hour] + [self.VALID_HOURS[0] + 24]) % 24
            return False, None, f"Next reading at {nxt:02d}:00"
        date_str = now.strftime("%Y-%m-%d")
        for m in self.measurements:
            if m.get("date") == date_str and m.get("hour") == hour:
                return False, hour, "Already read at this hour"
        return True, hour, "Ready"

    def get_current_temperature(self):
        if not self.garden_env:
            return None
        try:
            t = getattr(self.garden_env, "temp", None)
            if t is not None:                    # (0.0 °C is a reading too)
                return round(float(t), 1)
        except Exception:
            pass
        return None

    def take_measurement(self, manual=False):
        """Take a reading now: (success, message). manual=True: by the player
        (not auto-record) - counts for the observer achievements."""
        can, hour, reason = self.can_measure_now()
        if not can:
            return False, reason
        temp = self.get_current_temperature()
        if temp is None:
            return False, "No temperature"
        now = self._get_datetime()
        self.measurements.append({
            "date": now.strftime("%Y-%m-%d"),
            "datetime": now.strftime("%Y-%m-%d %H:%M"),
            "hour": hour,
            "temperature": temp,
            "month": now.month,
            "year": now.year,
            "is_simulation": True,
            "manual": bool(manual),
            "auto": not bool(manual),
        })
        self._save_measurements()
        msg = f"Recorded: {temp:.1f} °C"
        exp, what = self._expected(now.year, now.month, hour)
        if exp is not None:
            msg += f"  ({what}: {exp:.1f} °C, {temp - exp:+.1f})"
        self._refresh_open_views()
        return True, msg

    def _refresh_open_views(self):
        """After a reading (also auto-record): the open window follows."""
        try:
            if self.window is not None and self.window.winfo_exists():
                self._update_record_card()
                self._fill_readings()
                if self._plot is not None:
                    self._plot["dirty"] = True
                    if self._current_tab() == "plot":
                        self._redraw_plot()
        except Exception:
            pass

    # --------------------------------------------------------------- window
    def open_observatory(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            self._update_record_card()
            return
        root = tk._get_default_root()
        win = tk.Toplevel(root)
        self.window = win
        win.title("Meteorological Observatory")
        win.configure(bg=BG)
        try:
            win.attributes("-alpha", 0.0)          # (shown once in place)
        except Exception:
            pass
        self._plot = None
        self._warming_told = False
        self._style()

        head = tk.Frame(win, bg=BG)
        head.pack(fill="x", padx=16, pady=(12, 0))
        tk.Label(head, text="Meteorological Observatory", font=(FONT, 16, "bold"),
                 bg=BG, fg=INK).pack(side="left")
        tk.Label(head, text="Temperature at Mendel's hours: 6:00 · 14:00 · 22:00",
                 font=(FONT, 11), bg=BG, fg=MUTED).pack(side="left", padx=(12, 0), pady=(4, 0))

        nb = ttk.Notebook(win, style="Obs.TNotebook")
        nb.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        self._nb = nb
        self._tabs = {}
        for key, label in (("record", "Record"), ("readings", "Readings"),
                           ("plot", "Plot"), ("about", "About")):
            f = tk.Frame(nb, bg=BG)
            nb.add(f, text=label)
            self._tabs[key] = f
        self._build_record(self._tabs["record"])
        self._build_readings(self._tabs["readings"])
        self._build_about(self._tabs["about"])
        nb.bind("<<NotebookTabChanged>>", lambda e: self._on_tab())

        # size and place, then show
        try:
            win.update_idletasks()
            sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
            w, h = min(1040, sw - 80), min(760, sh - 120)
            win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
            win.minsize(820, 600)
            win.update_idletasks()
        except Exception:
            pass
        try:
            win.after(30, lambda: win.winfo_exists() and win.attributes("-alpha", 1.0))
        except Exception:
            pass
        win.protocol("WM_DELETE_WINDOW", self._close)
        self._tick()

    def _close(self):
        try:
            self.window.destroy()
        except Exception:
            pass
        self.window = None
        self._plot = None

    def _style(self):
        st = ttk.Style()
        try:
            if st.theme_use() != "clam":
                st.theme_use("clam")
        except Exception:
            pass
        st.configure("Obs.TNotebook", background=BG, borderwidth=0, tabmargins=[0, 0, 0, 0])
        st.configure("Obs.TNotebook.Tab", background=CHIP, foreground="#6b5a44",
                     padding=[12, 4], font=(FONT, 12, "bold"), borderwidth=0,
                     focuscolor=CHIP_ON, focusthickness=0, relief="flat")
        st.map("Obs.TNotebook.Tab",
               background=[("selected", CHIP_ON), ("active", "#d9cdb4")],
               foreground=[("selected", "#ffffff"), ("active", INK)],
               expand=[("selected", [0, 0, 0, 2])],
               focuscolor=[("selected", CHIP_ON), ("active", "#d9cdb4")])
        st.configure("Obs.Treeview", background=CARD, fieldbackground=CARD, foreground=INK,
                     rowheight=24, font=(FONT, 11), borderwidth=0)
        st.configure("Obs.Treeview.Heading", background=CHIP, foreground=INK,
                     font=(FONT, 11, "bold"), relief="flat", borderwidth=0)
        st.map("Obs.Treeview", background=[("selected", "#d9cdb4")],
               foreground=[("selected", INK)])

    def _current_tab(self):
        try:
            idx = self._nb.index(self._nb.select())
            return ("record", "readings", "plot", "about")[idx]
        except Exception:
            return None

    def _on_tab(self):
        t = self._current_tab()
        if t == "plot":
            if self._plot is None:
                self._build_plot(self._tabs["plot"])
            elif self._plot.get("dirty"):
                self._redraw_plot()
        elif t == "record":
            self._update_record_card()

    def _tick(self):
        """Keeps the Record card current while the window is open (cheap)."""
        if self.window is None or not self.window.winfo_exists():
            return
        try:
            if self._current_tab() == "record":
                self._update_record_card()
        except Exception:
            pass
        self.window.after(1000, self._tick)

    # ---------------------------------------------------------- Record tab
    def _card(self, parent, title, sub=None):
        c = tk.Frame(parent, bg=CARD, highlightbackground=CARD_EDGE, highlightthickness=1)
        tk.Label(c, text=title, font=(FONT, 14, "bold"), bg=CARD, fg=INK).pack(
            anchor="w", padx=16, pady=(14, 0))
        if sub:
            tk.Label(c, text=sub, font=(FONT, 11), bg=CARD, fg=MUTED, justify="left",
                     wraplength=380).pack(anchor="w", padx=16, pady=(2, 8))
        return c

    def _build_record(self, parent):
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="both", expand=True, padx=4, pady=8)
        row.grid_columnconfigure(0, weight=1, uniform="c")
        row.grid_columnconfigure(1, weight=1, uniform="c")

        # --- in the garden
        left = self._card(row, "In the garden",
                          "Read the thermometer as Mendel did, at 6:00, 14:00 and 22:00.")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self._rec_temp = tk.Label(left, text="—", font=(FONT, 30, "bold"), bg=CARD, fg=INK)
        self._rec_temp.pack(anchor="w", padx=16, pady=(6, 0))
        self._rec_when = tk.Label(left, text="", font=(FONT, 11), bg=CARD, fg=MUTED)
        self._rec_when.pack(anchor="w", padx=16)
        self._rec_expect = tk.Label(left, text="", font=(FONT, 11), bg=CARD, fg=MUTED)
        self._rec_expect.pack(anchor="w", padx=16, pady=(2, 10))
        sched = tk.Frame(left, bg=CARD)
        sched.pack(fill="x", padx=16, pady=(0, 12))
        self._rec_slots = {}
        for h in self.VALID_HOURS:
            f = tk.Frame(sched, bg=BG, highlightbackground=CARD_EDGE, highlightthickness=1)
            f.pack(side="left", expand=True, fill="x", padx=(0, 6))
            bar = tk.Frame(f, bg=TIME_COLORS[h], height=4)
            bar.pack(fill="x")
            t = tk.Label(f, text=f"{h:02d}:00", font=(FONT, 12, "bold"), bg=BG, fg=INK)
            t.pack(pady=(6, 0))
            s = tk.Label(f, text=HOUR_NAMES[h], font=(FONT, 10), bg=BG, fg=MUTED)
            s.pack(pady=(0, 6))
            self._rec_slots[h] = (f, t, s)
        # Mendel's kind of thermometer (icons/thermometer.png): a scale on a
        # walnut board, as it hung at the abbey
        _th = _icon("thermometer.png")
        self._rec_btn = _flat_button(left, (" Take reading" if _th else "Take reading"),
                                     self._do_reading, bg=GREEN, fg="white", bold=True, size=12,
                                     padx=16, pady=6, image=_th)
        self._rec_btn.pack(anchor="w", padx=16, pady=(2, 6))
        self._rec_status = tk.Label(left, text="", font=(FONT, 11), bg=CARD, fg=MUTED,
                                    wraplength=400, justify="left")
        self._rec_status.pack(anchor="w", padx=16, pady=(0, 14))

        # --- today, outside
        right = self._card(row, "Today, outside",
                           "Log a real temperature to compare today's weather with Mendel's.")
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        form = tk.Frame(right, bg=CARD)
        form.pack(fill="x", padx=16, pady=(4, 0))

        def lab(t):
            tk.Label(form, text=t, font=(FONT, 11, "bold"), bg=CARD, fg=INK).pack(anchor="w", pady=(8, 2))
        lab("Date")
        self._m_date = StringVar(value=dt.date.today().strftime("%Y-%m-%d"))
        tk.Entry(form, textvariable=self._m_date, font=(FONT, 11), width=16, relief="flat", bd=0, bg="white",
                 highlightthickness=1, highlightbackground=CARD_EDGE, highlightcolor=CHIP_ON).pack(anchor="w")
        lab("Hour")
        self._m_hour = StringVar(value="14")
        hrow = tk.Frame(form, bg=CARD)
        hrow.pack(anchor="w")
        self._m_hour_btns = {}
        for h in self.VALID_HOURS:
            b = _flat_button(hrow, f"{h:02d}:00", lambda h=h: self._pick_hour(h), bg=CHIP, size=11,
                             padx=10, pady=3)
            b.pack(side="left", padx=(0, 6))
            self._m_hour_btns[h] = b
        self._pick_hour(14)
        lab("Temperature (°C)")
        self._m_temp = StringVar()
        ent = tk.Entry(form, textvariable=self._m_temp, font=(FONT, 11), width=10, relief="flat",
                       bd=0, bg="white", highlightthickness=1, highlightbackground=CARD_EDGE,
                       highlightcolor=CHIP_ON)
        ent.pack(anchor="w")
        ent.bind("<Return>", lambda e: self._do_modern())
        _flat_button(right, "Save reading", self._do_modern, bg=CHIP_ON, fg="white", bold=True,
                     size=12, padx=18, pady=7).pack(anchor="w", padx=16, pady=(14, 6))
        self._m_status = tk.Label(right, text="", font=(FONT, 11), bg=CARD, fg=MUTED,
                                  wraplength=400, justify="left")
        self._m_status.pack(anchor="w", padx=16, pady=(0, 14))

        # --- your record so far (per hour: how many, how far from Mendel)
        sumc = tk.Frame(row, bg=CARD, highlightbackground=CARD_EDGE, highlightthickness=1)
        sumc.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        row.grid_rowconfigure(1, weight=1)
        tk.Label(sumc, text="Your record so far", font=(FONT, 14, "bold"), bg=CARD, fg=INK).pack(
            anchor="w", padx=16, pady=(14, 8))
        tiles = tk.Frame(sumc, bg=CARD)
        tiles.pack(fill="x", padx=16, pady=(0, 6))
        self._sum_tiles = {}
        for key, title in (("n", "Readings"), (6, "06:00 vs Mendel"), (14, "14:00 vs Mendel"),
                           (22, "22:00 vs Mendel")):
            f = tk.Frame(tiles, bg=BG, highlightbackground=CARD_EDGE, highlightthickness=1)
            f.pack(side="left", expand=True, fill="x", padx=(0, 8))
            if key != "n":
                tk.Frame(f, bg=TIME_COLORS[key], height=4).pack(fill="x")
            tk.Label(f, text=title, font=(FONT, 10), bg=BG, fg=MUTED).pack(anchor="w", padx=10, pady=(6, 0))
            v = tk.Label(f, text="\u2014", font=(FONT, 18, "bold"), bg=BG, fg=INK)
            v.pack(anchor="w", padx=10)
            sub = tk.Label(f, text="", font=(FONT, 10), bg=BG, fg=MUTED)
            sub.pack(anchor="w", padx=10, pady=(0, 8))
            self._sum_tiles[key] = (v, sub)
        self._sum_note = tk.Label(sumc, text="", font=(FONT, 11), bg=CARD, fg=MUTED, justify="left",
                                  wraplength=860)
        self._sum_note.pack(anchor="w", padx=16, pady=(4, 14))
        self._update_record_card()

    def _pick_hour(self, h):
        self._m_hour.set(str(h))
        for hh, b in self._m_hour_btns.items():
            _set_button(b, bg=TIME_COLORS[hh] if hh == h else CHIP,
                        fg="white" if hh == h else INK)

    def _update_record_card(self):
        try:
            if not self._rec_temp.winfo_exists():
                return
        except Exception:
            return
        temp = self.get_current_temperature()
        now = self._get_datetime()
        can, hour, reason = self.can_measure_now()
        self._rec_temp.configure(text=f"{temp:.1f} °C" if temp is not None else "—")
        self._rec_when.configure(text=now.strftime("%d %B %Y, %H:%M"))
        h_cmp = hour if hour in self.VALID_HOURS else min(
            self.VALID_HOURS, key=lambda x: (x - now.hour) % 24)
        exp, what = self._expected(now.year, now.month, h_cmp)
        self._rec_expect.configure(
            text=(f"{what} at {h_cmp:02d}:00 in {now.strftime('%B')}: {exp:.1f} °C"
                  if exp is not None else ""))
        date_str = now.strftime("%Y-%m-%d")
        done = {m.get("hour") for m in self.measurements if m.get("date") == date_str}
        for h, (f, t, s) in self._rec_slots.items():
            now_slot = (h == now.hour)
            bg = "#efe5cd" if now_slot else BG
            for w in (f, t, s):
                w.configure(bg=bg)
            s.configure(text="✓ read" if h in done else HOUR_NAMES[h],
                        fg="#4f7a2a" if h in done else MUTED)
        self._update_summary()
        _set_button(self._rec_btn, bg=GREEN if can else GREY_BTN,
                    fg="white" if can else MUTED, enabled=can)
        if not can and not self._rec_status.cget("text").startswith("Recorded"):
            self._rec_status.configure(text=reason, fg=MUTED)

    def _update_summary(self):
        tiles = getattr(self, "_sum_tiles", None)
        if not tiles:
            return
        key = (len(self.measurements), self._records_mode())
        if getattr(self, "_sum_key", None) == key:
            return
        self._sum_key = key
        days = {m.get("date") for m in self.measurements}
        v, sub = tiles["n"]
        v.configure(text=str(len(self.measurements)))
        sub.configure(text=f"on {len(days)} day{'s' if len(days) != 1 else ''}" if days else "none yet")
        for h in (6, 14, 22):
            diffs = []
            for m in self.measurements:
                if m.get("hour") == h and isinstance(m.get("temperature"), (int, float)):
                    exp, _w = self._expected(m.get("year", 1856), m.get("month", 1), h)
                    if exp is not None:
                        diffs.append(m["temperature"] - exp)
            v, sub = tiles[h]
            if diffs:
                d = sum(diffs) / len(diffs)
                v.configure(text=f"{d:+.1f} \u00b0C")
                sub.configure(text=f"warmer on average, {len(diffs)} readings" if d > 0.05 else
                              f"colder on average, {len(diffs)} readings" if d < -0.05 else
                              f"just as Mendel, {len(diffs)} readings")
            else:
                v.configure(text="\u2014")
                sub.configure(text="no readings yet")
        self._sum_note.configure(text=(
            "Compared with the same month in Mendel's records of that year (Mendel's records are on)."
            if self._records_mode() else
            "Compared with Mendel's averages 1848\u20131878 for the same month and hour."))

    def _do_reading(self):
        ok, msg = self.take_measurement(manual=True)
        if ok and callable(getattr(self, "on_manual_measurement", None)):
            try:
                self.on_manual_measurement()
            except Exception:
                pass
        self._rec_status.configure(text=msg, fg="#4f7a2a" if ok else "#b03a2e")
        self._update_record_card()

    def _do_modern(self):
        try:
            d = dt.datetime.strptime(self._m_date.get().strip(), "%Y-%m-%d").date()
            h = int(self._m_hour.get())
            t = float(self._m_temp.get().strip().replace(",", "."))
        except Exception:
            self._m_status.configure(text="Please give a date (YYYY-MM-DD) and a temperature.",
                                     fg="#b03a2e")
            return
        ds = d.strftime("%Y-%m-%d")
        if any(m.get("date") == ds and m.get("hour") == h for m in self.modern_measurements):
            self._m_status.configure(text=f"There is already a reading for {ds}, {h:02d}:00.",
                                     fg="#b07a1e")
            return
        self.modern_measurements.append({
            "date": ds, "datetime": f"{ds} {h:02d}:00", "hour": h, "temperature": t,
            "month": d.month, "year": d.year, "is_modern": True})
        self._save_modern_measurements()
        avg = self.mendel_averages.get(d.month, {}).get(h)
        msg = f"Saved: {t:.1f} °C"
        if avg is not None:
            msg += f"  (Mendel's average: {avg:.1f} °C, {t - avg:+.1f})"
        self._m_status.configure(text=msg, fg="#4f7a2a")
        self._m_temp.set("")
        self._fill_readings()
        if self._plot is not None:
            self._plot["dirty"] = True

    # -------------------------------------------------------- Readings tab
    def _build_readings(self, parent):
        cols = tk.Frame(parent, bg=BG)
        cols.pack(fill="both", expand=True, padx=4, pady=8)
        cols.grid_columnconfigure(0, weight=1, uniform="c")
        cols.grid_columnconfigure(1, weight=1, uniform="c")
        cols.grid_rowconfigure(0, weight=1)
        self._trees = {}
        for i, (key, title) in enumerate((("sim", "Your readings in the garden"),
                                          ("mod", "Today, outside"))):
            card = tk.Frame(cols, bg=CARD, highlightbackground=CARD_EDGE, highlightthickness=1)
            card.grid(row=0, column=i, sticky="nsew", padx=(0, 6) if i == 0 else (6, 0))
            top = tk.Frame(card, bg=CARD)
            top.pack(fill="x", padx=12, pady=(10, 6))
            tk.Label(top, text=title, font=(FONT, 13, "bold"), bg=CARD, fg=INK).pack(side="left")
            cnt = tk.Label(top, text="", font=(FONT, 11), bg=CARD, fg=MUTED)
            cnt.pack(side="left", padx=(8, 0))
            _flat_button(top, "Delete all", lambda k=key: self._delete_all(k), bg=GREY_BTN,
                         fg="#8a2f24", size=10, padx=8, pady=2).pack(side="right")
            fr = tk.Frame(card, bg=CARD)
            fr.pack(fill="both", expand=True, padx=12, pady=(0, 12))
            tv = ttk.Treeview(fr, style="Obs.Treeview", show="headings",
                              columns=("when", "temp", "cmp", "diff", "how"))
            for c, t, w, a in (("when", "Date and hour", 150, "w"), ("temp", "°C", 60, "e"),
                               ("cmp", "Mendel", 70, "e"), ("diff", "±", 60, "e"),
                               ("how", "", 70, "w")):
                tv.heading(c, text=t, anchor=a)
                tv.column(c, width=w, anchor=a, stretch=(c == "when"))
            sb = ttk.Scrollbar(fr, orient="vertical", command=tv.yview)
            tv.configure(yscrollcommand=sb.set)
            tv.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            for h, col in TIME_COLORS.items():
                tv.tag_configure(f"h{h}", foreground=INK)
            tv.tag_configure("auto", foreground=MUTED)
            empty = tk.Label(fr, text="", font=(FONT, 11), bg=CARD, fg=MUTED)
            self._trees[key] = (tv, cnt, empty)
        self._fill_readings()

    def _fill_readings(self):
        if not getattr(self, "_trees", None):
            return
        for key, data in (("sim", self.measurements), ("mod", self.modern_measurements)):
            tv, cnt, empty = self._trees[key]
            try:
                if not tv.winfo_exists():
                    continue
            except Exception:
                continue
            tv.delete(*tv.get_children())
            rows = sorted(data, key=lambda m: (m.get("date", ""), m.get("hour", 0)), reverse=True)
            for m in rows[:3000]:
                h, t = m.get("hour"), m.get("temperature")
                if key == "sim":
                    exp, _w = self._expected(m.get("year", 1856), m.get("month", 1), h)
                else:
                    exp = self.mendel_averages.get(m.get("month"), {}).get(h)
                how = ("auto" if m.get("auto") else "by hand") if key == "sim" else ""
                tv.insert("", "end", values=(
                    f"{m.get('date', '')}  {int(h):02d}:00" if h is not None else m.get("date", ""),
                    f"{t:.1f}" if isinstance(t, (int, float)) else t,
                    f"{exp:.1f}" if exp is not None else "",
                    f"{t - exp:+.1f}" if exp is not None and isinstance(t, (int, float)) else "",
                    how), tags=("auto",) if m.get("auto") else ())
            cnt.configure(text=f"{len(data)}")
            if not data:
                empty.configure(text=("None yet: take one in the Record tab at 6:00, 14:00 or 22:00."
                                      if key == "sim" else "None yet: log one in the Record tab."))
                empty.place(relx=0.5, rely=0.4, anchor="center")
            else:
                empty.place_forget()

    def _delete_all(self, key):
        data = self.measurements if key == "sim" else self.modern_measurements
        if not data:
            return
        what = "your garden readings" if key == "sim" else "the readings from outside"
        if not messagebox.askyesno("Delete all", f"Delete all {len(data)} of {what}?",
                                   parent=self.window):
            return
        if key == "sim":
            self.measurements = []
            self._save_measurements()
        else:
            self.modern_measurements = []
            self._save_modern_measurements()
        self._fill_readings()
        if self._plot is not None:
            self._plot["dirty"] = True

    # ------------------------------------------------------------ Plot tab
    def _build_plot(self, parent):
        global MATPLOTLIB_AVAILABLE
        wait = tk.Label(parent, text="Drawing the plot…", font=(FONT, 12), bg=BG, fg=MUTED)
        wait.pack(expand=True)
        parent.update_idletasks()
        try:
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            MATPLOTLIB_AVAILABLE = True
        except Exception:
            MATPLOTLIB_AVAILABLE = False
            wait.configure(text="The plot needs matplotlib:\n\npython3 -m pip install matplotlib")
            return
        wait.destroy()

        now = self._get_datetime()
        yr = now.year if self._year_record(now.year) else None
        P = self._plot = {
            "dirty": False,
            "avg": True, "year": bool(yr) and self._records_mode(), "year_value": yr,
            "mine": True, "brno": False,
            "hours": {6: True, 14: True, 22: True},
            "view": "points",            # points / means  (your readings, Brno 2025)
        }
        # --- switches
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x", padx=6, pady=(10, 2))
        P["chips"] = {}

        def chip(frame, key, text, mark):
            b = _flat_button(frame, f"{mark}  {text}", lambda k=key: self._toggle(k), bg=CHIP,
                             size=11, padx=10, pady=4)
            b.pack(side="left", padx=(0, 6))
            P["chips"][key] = b
            return b
        tk.Label(bar, text="Show", font=(FONT, 11, "bold"), bg=BG, fg=MUTED).pack(side="left", padx=(0, 8))
        chip(bar, "avg", AVG_LABEL, "━")
        if yr:
            chip(bar, "year", f"Mendel {yr}", "◆")
        chip(bar, "mine", "Your readings", "●")
        chip(bar, "brno", "Brno 2025", "┄")

        bar2 = tk.Frame(parent, bg=BG)
        bar2.pack(fill="x", padx=6, pady=(4, 4))
        tk.Label(bar2, text="Hours", font=(FONT, 11, "bold"), bg=BG, fg=MUTED).pack(side="left", padx=(0, 8))
        for h in (6, 14, 22):
            chip(bar2, f"h{h}", f"{h:02d}:00", "")
        tk.Frame(bar2, bg=BG, width=18).pack(side="left")
        tk.Label(bar2, text="Readings as", font=(FONT, 11, "bold"), bg=BG, fg=MUTED).pack(side="left", padx=(0, 8))
        chip(bar2, "v_points", "single days", "")
        chip(bar2, "v_means", "monthly means", "")
        tk.Label(bar2, text="Point at a month to see its numbers.", font=(FONT, 10, "italic"),
                 bg=BG, fg=MUTED).pack(side="right", padx=(0, 4))

        # --- the plot
        holder = tk.Frame(parent, bg=CARD, highlightbackground=CARD_EDGE, highlightcolor=CARD_EDGE,
                          highlightthickness=1)
        holder.pack(fill="both", expand=True, padx=6, pady=(4, 8))
        fig = Figure(figsize=(9, 5), dpi=100, facecolor=CARD)
        ax = fig.add_axes([0.065, 0.09, 0.85, 0.78])
        canvas = FigureCanvasTkAgg(fig, master=holder)
        canvas.get_tk_widget().configure(bg=CARD, highlightthickness=0)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=4)
        P.update(fig=fig, ax=ax, canvas=canvas)
        canvas.mpl_connect("motion_notify_event", self._on_hover)
        canvas.mpl_connect("figure_leave_event", lambda e: self._hover_off())
        self._paint_chips()
        self._redraw_plot()

    def _toggle(self, key):
        P = self._plot
        if P is None:
            return
        if key.startswith("h") and key[1:].isdigit():
            h = int(key[1:])
            P["hours"][h] = not P["hours"][h]
            if not any(P["hours"].values()):
                P["hours"][h] = True
        elif key == "v_points":
            P["view"] = "points"
        elif key == "v_means":
            P["view"] = "means"
        else:
            P[key] = not P[key]
        self._paint_chips()
        self._redraw_plot()

    def _paint_chips(self):
        P = self._plot
        for key, b in P["chips"].items():
            if key.startswith("h") and key[1:].isdigit():
                on = P["hours"][int(key[1:])]
                _set_button(b, bg=TIME_COLORS[int(key[1:])] if on else CHIP,
                            fg="white" if on else MUTED)
                continue
            if key in ("v_points", "v_means"):
                on = P["view"] == key[2:]
            else:
                on = bool(P.get(key))
            _set_button(b, bg=CHIP_ON if on else CHIP, fg="white" if on else MUTED)

    def _series(self):
        """What is on the plot now, per source and hour - also for the hover."""
        P = self._plot
        hours = [h for h in (6, 14, 22) if P["hours"][h]]
        out = {"avg": {}, "year": {}, "mine_pts": {}, "mine_means": {}, "brno_pts": {}, "brno_means": {}}
        for h in hours:
            out["avg"][h] = [self.mendel_averages[m][h] for m in range(1, 13)]
        rec = self._year_record(P["year_value"]) if P.get("year_value") else None
        if rec:
            for h in hours:
                out["year"][h] = [(m + 0.5, rec[m][h]) for m in range(1, 13) if rec.get(m)]
        for src, data in (("mine", [(m.get("date"), m.get("hour"), m.get("temperature"))
                                    for m in self.measurements]),):
            pts = {h: [] for h in hours}
            for d, h, t in data:
                if h in pts and isinstance(t, (int, float)) and d:
                    try:
                        dd = dt.datetime.strptime(d, "%Y-%m-%d").date()
                    except Exception:
                        continue
                    pts[h].append((_doy_x(dd), t, dd.month))
            out["mine_pts"] = pts
            out["mine_means"] = self._means(pts)
        op = {h: [] for h in hours}
        for m in self.modern_measurements:
            h, t, d = m.get("hour"), m.get("temperature"), m.get("date")
            if h in op and isinstance(t, (int, float)) and d:
                try:
                    dd = dt.datetime.strptime(d, "%Y-%m-%d").date()
                except Exception:
                    continue
                op[h].append((_doy_x(dd), t, dd.month))
        out["out_pts"] = op
        out["out_means"] = self._means(op)
        bp = {h: [] for h in hours}
        for x, h, t, m in self._brno():
            if h in bp:
                bp[h].append((x, t, m))
        out["brno_pts"] = bp
        out["brno_means"] = self._means(bp)
        return out

    @staticmethod
    def _means(pts):
        res = {}
        for h, lst in pts.items():
            acc = {}
            for x, t, m in lst:
                acc.setdefault(m, []).append(t)
            res[h] = [(m + 0.5, sum(v) / len(v), len(v)) for m, v in sorted(acc.items())]
        return res

    def _redraw_plot(self):
        P = self._plot
        if P is None:
            return
        P["dirty"] = False
        ax = P["ax"]
        ax.clear()
        S = self._series()
        P["S"] = S
        ys = []
        # month bands and grid (recessive)
        for m in range(1, 14):
            ax.axvline(m, color="#e6dcc6", linewidth=0.8, zorder=0)
        ax.axhline(0, color="#cbbf9f", linewidth=1.0, zorder=0)
        ax.grid(axis="y", color="#ebe3cf", linewidth=0.8, zorder=0)
        # Mendel's averages: the backbone, solid 2px lines, labelled at the end
        ends = []
        if P["avg"]:
            for h, vals in S["avg"].items():
                xs, yv = _periodic_curve(vals)
                ax.plot(xs, yv, color=TIME_COLORS[h], linewidth=2.2, solid_capstyle="round", zorder=3)
                ys += vals
                ends.append([yv[-1], h])
        # one of Mendel's years: diamonds at mid-month, thin line between
        if P.get("year") and S["year"]:
            yr_ = P["year_value"]
            prev_, next_ = self._year_record(yr_ - 1), self._year_record(yr_ + 1)
            for h, pts in S["year"].items():
                xs = [p[0] for p in pts]
                yv = [p[1] for p in pts]
                # the thin line runs on to 1 January and 31 December: halfway
                # to the December before and the January after
                lx, ly = list(xs), list(yv)
                if len(pts) == 12:
                    dec0 = (prev_ or {}).get(12)
                    jan1 = (next_ or {}).get(1)
                    a = dec0[h] if dec0 else yv[-1]
                    b = jan1[h] if jan1 else yv[0]
                    lx = [1.0] + lx + [13.0]
                    ly = [(a + yv[0]) / 2.0] + ly + [(yv[-1] + b) / 2.0]
                ax.plot(lx, ly, color=TIME_COLORS[h], linewidth=1.0, alpha=0.6, zorder=4)
                ax.plot(xs, yv, linestyle="none", marker="D", markersize=6,
                        markerfacecolor=TIME_COLORS[h], markeredgecolor=CARD, markeredgewidth=1.5,
                        zorder=5)
                ys += yv
        # Brno 2025
        if P["brno"]:
            if P["view"] == "points":
                for h, pts in S["brno_pts"].items():
                    if pts:
                        ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=7,
                                   color=TIME_COLORS[h], alpha=0.25, linewidths=0, zorder=2)
                        ys += [p[1] for p in pts]
            for h, means in S["brno_means"].items():
                if len(means) == 12:
                    # a smooth year round, 1 January to 31 December, like the
                    # averages (the monthly means sit at mid-month)
                    xs, yv = _periodic_curve([p[1] for p in means])
                    ax.plot(xs, yv, color=TIME_COLORS[h], linewidth=2.0,
                            linestyle=(0, (5, 3)), zorder=3)
                    ys += [p[1] for p in means]
                elif len(means) >= 2:
                    ax.plot([p[0] for p in means], [p[1] for p in means], color=TIME_COLORS[h],
                            linewidth=2.0, linestyle=(0, (5, 3)), zorder=3)
                    ys += [p[1] for p in means]
        # your readings
        n_mine = sum(len(v) for v in S["mine_pts"].values())
        if P["mine"]:
            if P["view"] == "points":
                for h, pts in S["mine_pts"].items():
                    if pts:
                        ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=26,
                                   color=TIME_COLORS[h], edgecolors=CARD, linewidths=1.0, zorder=6)
                        ys += [p[1] for p in pts]
            else:
                for h, means in S["mine_means"].items():
                    if means:
                        ax.plot([p[0] for p in means], [p[1] for p in means], linestyle="none",
                                marker="o", markersize=8, markerfacecolor=TIME_COLORS[h],
                                markeredgecolor=CARD, markeredgewidth=1.5, zorder=6)
                        ys += [p[1] for p in means]
        n_out = sum(len(v) for v in S["out_pts"].values())
        if P["mine"] and n_out:
            src = S["out_pts"] if P["view"] == "points" else {
                h: [(x, t, n) for x, t, n in v] for h, v in S["out_means"].items()}
            for h, pts in src.items():
                if pts:
                    ax.plot([p[0] for p in pts], [p[1] for p in pts], linestyle="none", marker="s",
                            markersize=6 if P["view"] == "points" else 8,
                            markerfacecolor=TIME_COLORS[h], markeredgecolor=CARD,
                            markeredgewidth=1.2, zorder=6)
                    ys += [p[1] for p in pts]
        # axes
        lo = min(ys) if ys else -5
        hi = max(ys) if ys else 25
        span = max(hi - lo, 10)
        ax.set_ylim(lo - 0.08 * span, hi + 0.06 * span)
        ax.set_xlim(1, 13)
        ax.set_xticks([m + 0.5 for m in range(1, 13)])
        ax.set_xticklabels(MONTHS, fontsize=10, color=MUTED)
        ax.tick_params(axis="x", length=0, pad=6)
        ax.tick_params(axis="y", labelsize=10, colors=MUTED, length=0)
        ax.set_ylabel("°C", color=MUTED, fontsize=10, rotation=0, labelpad=12)
        for side, sp in ax.spines.items():
            sp.set_visible(side == "bottom")
            sp.set_color("#cbbf9f")
        ax.set_facecolor(CARD)
        # legend: the sources (marks in ink; the colours are the hours)
        from matplotlib.lines import Line2D
        handles = []
        if P["avg"]:
            handles.append(Line2D([0], [0], color=INK, linewidth=2.2, label=AVG_LABEL))
        if P.get("year") and S["year"]:
            handles.append(Line2D([0], [0], color=INK, linewidth=1, marker="D", markersize=6,
                                  markeredgecolor=CARD, label=f"Mendel {P['year_value']}"))
        if P["mine"] and n_mine:
            handles.append(Line2D([0], [0], color=INK, linestyle="none", marker="o", markersize=6,
                                  markeredgecolor=CARD,
                                  label="Your readings" + (" (monthly means)" if P["view"] == "means" else "")))
        if P["mine"] and n_out:
            handles.append(Line2D([0], [0], color=INK, linestyle="none", marker="s", markersize=6,
                                  markeredgecolor=CARD, label="Your outside readings"))
        if P["brno"] and self._brno():
            handles.append(Line2D([0], [0], color=INK, linewidth=2, linestyle=(0, (5, 3)),
                                  label="Brno 2025 (monthly means)"))
        if handles:
            leg = ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 1.02),
                            borderaxespad=0.0, fontsize=9, frameon=False,
                            ncol=len(handles) if len(handles) <= 3 else 3,
                            handlelength=2.4, columnspacing=1.8)
            for t in leg.get_texts():
                t.set_color(INK)
        # how much warmer Brno was in 2025 than in Mendel's time (both shown)
        self._warming_box(ax, S)
        # empty states, said in words on the plot
        note = None
        if P["mine"] and not n_mine and not n_out:
            note = "No readings of yours yet: take one in the Record tab at 6:00, 14:00 or 22:00."
        if P["brno"] and not self._brno():
            note = "Brno 2025: data/brno_2025_06_14_22.csv not found."
        if note:
            ax.text(7, ax.get_ylim()[0] + 0.04 * span, note, ha="center", va="bottom",
                    fontsize=9, color=MUTED, style="italic")
        # the hours named at the right end of the averages, never on top of each other
        if ends:
            lo_, hi_ = ax.get_ylim()
            gap = 0.055 * (hi_ - lo_)
            ends.sort()
            for i in range(1, len(ends)):
                ends[i][0] = max(ends[i][0], ends[i - 1][0] + gap)
            for y, h in ends:
                ax.text(13.1, y, "\u25CF", color=TIME_COLORS[h], fontsize=9, va="center",
                        ha="left", clip_on=False)
                ax.text(13.38, y, f"{h:02d}:00", color=INK, fontsize=9, va="center",
                        ha="left", clip_on=False)
        P["vline"] = ax.axvline(1, color="#9c8f72", linewidth=1, alpha=0.0, zorder=7)
        P["tip"] = ax.annotate("", xy=(1, 0), xycoords="data", xytext=(10, -6),
                               textcoords="offset points", fontsize=9, color=INK, va="top",
                               ha="left", linespacing=1.5, zorder=10, visible=False,
                               bbox=dict(boxstyle="round,pad=0.6", fc="#fffdf7", ec=CARD_EDGE, lw=1))
        P["tip_month"] = None
        P["canvas"].draw_idle()

    def _warming(self, S):
        """Brno 2025 against Mendel's averages, per shown hour: the mean
        difference over the year ({hour: °C}), or {} if not both are shown."""
        P = self._plot
        if not (P["avg"] and P["brno"]):
            return {}
        out = {}
        for h, means in S.get("brno_means", {}).items():
            if len(means) == 12 and h in S.get("avg", {}):
                diffs = [mv - S["avg"][h][int(x) - 1] for x, mv, _n in means]
                out[h] = sum(diffs) / 12.0
        return out

    def _warming_box(self, ax, S):
        w = self._warming(S)
        if not w:
            return
        try:
            from matplotlib.offsetbox import AnchoredOffsetbox, HPacker, TextArea, VPacker
        except Exception:
            return
        allm = sum(w.values()) / len(w)
        word = "warmer" if allm >= 0 else "colder"
        # the game's achievement (»Global Warming«), once per window
        cb = getattr(self, "on_warming_seen", None)
        if callable(cb) and not getattr(self, "_warming_told", False):
            self._warming_told = True
            try:
                self.window.after(400, lambda v=allm: cb(v))
            except Exception:
                pass
        rows = [TextArea("Brno 2025 against 1848\u20131878",
                         textprops=dict(color=MUTED, fontsize=8.5)),
                TextArea(f"{allm:+.1f} \u00b0C {word}",
                         textprops=dict(color=INK, fontsize=13, fontweight="bold"))]
        for h in (6, 14, 22):
            if h in w:
                rows.append(HPacker(children=[
                    TextArea("\u25CF", textprops=dict(color=TIME_COLORS[h], fontsize=9)),
                    TextArea(f"{h:02d}:00   {w[h]:+.1f} \u00b0C",
                             textprops=dict(color=INK, fontsize=9))], align="center", pad=0, sep=4))
        rows.append(TextArea("on average over the year", textprops=dict(color=MUTED, fontsize=8.5)))
        box = AnchoredOffsetbox(loc="upper left", child=VPacker(children=rows, align="left",
                                                                  pad=0, sep=3),
                                pad=0.6, borderpad=0.6, frameon=True)
        box.patch.set_boxstyle("round,pad=0.25,rounding_size=0.6")
        box.patch.set_facecolor("#fffdf7")
        box.patch.set_edgecolor(CARD_EDGE)
        box.set_zorder(9)
        ax.add_artist(box)

    def _on_hover(self, e):
        P = self._plot
        if P is None or e.inaxes is not P["ax"] or e.xdata is None:
            self._hover_off()
            return
        m = int(min(12, max(1, int(e.xdata))))
        if P.get("tip_month") == m:
            return
        P["tip_month"] = m
        S = P.get("S") or {}
        lines = [MONTHS[m - 1]]
        for h in (6, 14, 22):
            if not P["hours"].get(h):
                continue
            bits = []
            if P["avg"] and h in S.get("avg", {}):
                bits.append(f"average {S['avg'][h][m - 1]:.1f}")
            if P.get("year") and S.get("year", {}).get(h):
                v = [p[1] for p in S["year"][h] if int(p[0]) == m]
                if v:
                    bits.append(f"{P['year_value']} {v[0]:.1f}")
            if P["mine"]:
                v = [p for p in S.get("mine_means", {}).get(h, []) if int(p[0]) == m]
                if v:
                    bits.append(f"yours {v[0][1]:.1f} ({v[0][2]}\u00d7)")
                v = [p for p in S.get("out_means", {}).get(h, []) if int(p[0]) == m]
                if v:
                    bits.append(f"outside {v[0][1]:.1f}")
            if P["brno"]:
                v = [p for p in S.get("brno_means", {}).get(h, []) if int(p[0]) == m]
                if v:
                    if P["avg"] and h in S.get("avg", {}):
                        bits.append(f"Brno 2025 {v[0][1]:.1f} ({v[0][1] - S['avg'][h][m - 1]:+.1f})")
                    else:
                        bits.append(f"Brno 2025 {v[0][1]:.1f}")
            if bits:
                lines.append(f"{h:02d}:00   " + "  \u00b7  ".join(bits))
        ax = P["ax"]
        tip, vl = P["tip"], P["vline"]
        try:
            vl.set_xdata([m + 0.5, m + 0.5])
            vl.set_alpha(0.7)
            top = ax.get_ylim()[1]
            tip.set_text("\n".join(lines) + "   \u00b0C" if len(lines) > 1 else "")
            tip.xy = (m + 0.5, top - 0.12 * (top - ax.get_ylim()[0]))
            right = m >= 7
            tip.set_ha("right" if right else "left")
            tip.set_position((-10 if right else 10, -6))
            tip.set_visible(len(lines) > 1)
            P["canvas"].draw_idle()
        except Exception:
            pass

    def _hover_off(self):
        P = self._plot
        if not P or P.get("tip_month") is None:
            return
        P["tip_month"] = None
        try:
            P["tip"].set_visible(False)
            P["vline"].set_alpha(0.0)
            P["canvas"].draw_idle()
        except Exception:
            pass

    # ----------------------------------------------------------- About tab
    def _build_about(self, parent):
        card = tk.Frame(parent, bg=CARD, highlightbackground=CARD_EDGE, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=4, pady=8)
        txt = tk.Text(card, wrap="word", bg=CARD, fg=INK, relief="flat", bd=0,
                      font=(FONT, 12), padx=22, pady=18, cursor="arrow", highlightthickness=0)
        sb = ttk.Scrollbar(card, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.tag_configure("h", font=(FONT, 15, "bold"), spacing1=6, spacing3=6)
        txt.tag_configure("s", font=(FONT, 12, "bold"), spacing1=12, spacing3=4)
        txt.tag_configure("m", foreground=MUTED, font=(FONT, 11))
        parts = [
            ("Mendel the meteorologist\n", "h"),
            ("From 1848 on, the weather in Br\u00fcnn was read three times a day: at 6 in "
             "the morning, 2 in the afternoon and 10 in the evening \u2013 temperature, air "
             "pressure, clouds, rain and snow, wind, thunderstorms and hail. For thirty years "
             "the observer was the physician Dr. Olexik. Mendel took the readings for him "
             "whenever he was away, and drew the monthly graphs of air pressure, temperature "
             "and cloudiness that were published with Olexik's tables. In July 1878, when "
             "Olexik's health failed, Mendel \u2013 abbot by then \u2013 took over and read the "
             "instruments at the abbey himself until shortly before his death.\n", None),
            ("The weather in the garden is real\n", "s"),
            ("The game's weather is simulated from these measurements, 1848\u20131883: the "
             "temperatures at 6, 14 and 22 h, cloudiness, rain amounts and rainy days, snow, "
             "thunderstorms, hail, and the dates of the last and first frost. They survive as "
             "monthly figures, not as each single reading, so every month in the garden "
             "matches the month as it was measured, and the days within it are filled in by "
             "the game.\n", None),
            ("\u2022 Random weather (the default): each month plays one of the real years, "
             "picked at random.\n\u2022 Mendel's records (F10 in the garden): the garden "
             "plays the very year you are in, as it was measured (1848\u20131883).\n", None),
            ("Where the numbers come from\n", "s"),
            ("After Mendel's death, the meteorologist Josef Liznar worked through the "
             "observations of almost 36 years and published them, month by month and year "
             "by year. He describes how the readings were taken, by Olexik and by Mendel, "
             "and treats them as one series. The plot's averages are his monthly means for 1848\u20131878 at the "
             "three hours; with Mendel's records on, the plot can also show the current "
             "year.\n", None),
            ("What you can do here\n", "s"),
            ("• Record: read the thermometer in the garden at Mendel's hours, or log a "
             "real temperature of today.\n• Readings: everything you recorded, compared "
             "with Mendel.\n• Plot: your readings against Mendel's averages, one of his "
             "years, and Brno in 2025. Point at a month to see its numbers.\n", None),
            ("Brno 2025\n", "s"),
            ("The temperatures of Brno in 2025 at the same three hours: how does today's "
             "climate compare with Mendel's time, 170 years ago?\n", None),
            ("\nSource\n", "s"),
            ("Liznar, J. (1886). Ueber das Klima von Br\u00fcnn. Verhandlungen des "
             "naturforschenden Vereines in Br\u00fcnn, 24 (1885), 3\u201370.\n", "m"),
            ("Scan: Biodiversity Heritage Library / ZOBODAT (biologiezentrum.at).", "m"),
        ]
        for t, tag in parts:
            txt.insert("end", t, tag) if tag else txt.insert("end", t)
        txt.configure(state="disabled")
