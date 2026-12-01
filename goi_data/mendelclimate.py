"""
Mendel Climate Module

The garden's weather, made from Gregor Mendel's own observations in Brünn
(1848-1883), as J. Liznar tabulated them in "Ueber das Klima von Brünn"
(Verhandlungen des naturforschenden Vereines in Brünn, Bd. XXIV, 1885).

Two modes (F10 in the game switches them):

  "historical"  Mendel's records: every year 1848-1883 is played as it was
                measured - each month's mean temperature at 6:00, 14:00 and
                22:00 of THAT year, its rain amount and days with rain, snow,
                thunderstorms and hail, its cloudiness, and that year's last
                spring and first autumn frost. Other years: his averages.

  "stochastic"  Random weather: each month of the game takes a randomly chosen
                real year's month (one of Mendel's), so cold Januaries, wet
                Junes and dry Augusts come along as they did in his time,
                but in a new order for every garden (play_seed).

Mendel published monthly values and counts, not single days. Within a month
the days are spread deterministically (the same garden always gets the same
days): temperatures wander around the month's values in warm and cold spells
that average out to exactly the recorded month; precipitation falls on the
recorded number of days, in showers of a few hours (longer and gentler in
winter, short thunderstorms on summer afternoons), the month's millimetres
shared among them.

Files (in climate/):
  mendel_monthly_6_14_22.csv     averages ("Mittel") at 6, 14, 22 h
  mendel_monthly_cloudiness.csv  ... rain, snow_days, thunder_days, hail_days
  mendel_yearly_*.csv            the same per year and month (Liznar's tables)
  mendel_frost_window.csv        last spring / first autumn frost per year
  mendel_5day_means_actual.csv   5-day means (kept for reference)
"""

import csv
import datetime as dt
import math
import random
import zlib

CLIMATE_MODE = "stochastic"

_SPRING_AVG = 122          # last spring frost, day of the year (2 May)
_AUTUMN_AVG = 286          # first autumn frost (13 October)


def _f(x, default=None):
    try:
        return float(str(x).replace(",", "."))
    except Exception:
        return default


def _read(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def _seed(*parts):
    """A seed that stays the same from one run of the game to the next
    (Python's own hash() of a string changes every run)."""
    return zlib.crc32(repr(parts).encode("utf-8"))


def _days_in_month(y, m):
    nxt = dt.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - dt.date(y, m, 1)).days


class MendelClimate:
    """Weather from Mendel's observations (see the module text)."""

    DAILY_SD = 2.0          # day-to-day temperature spread around the month (°C)
    SPELL_PHI = 0.7         # how long warm and cold spells last (0..1)
    # Daily swing on wet (grey) days vs dry days: Liznar found it on overcast
    # days to be about half of that on clear days (ratio 0.53, from 1856-65)
    AMP_WET = 0.65
    AMP_DRY = 1.2

    def __init__(
        self,
        monthly_csv="climate/mendel_monthly_6_14_22.csv",
        five_day_csv="climate/mendel_5day_means_actual.csv",
        cloud_csv="climate/mendel_monthly_cloudiness.csv",
        rain_csv="climate/mendel_monthly_rain.csv",
        snow_csv="climate/mendel_monthly_snow_days.csv",
        thunder_csv="climate/mendel_monthly_thunder_days.csv",
        hail_csv="climate/mendel_monthly_hail_days.csv",
        frost_csv="climate/mendel_frost_window.csv",
        seed=None,
        mode=None,
        yearly_dir="climate",
    ):
        self.mode = str(mode or CLIMATE_MODE).lower().strip()
        self.play_seed = int(seed) if seed is not None else random.randrange(1, 10 ** 9)
        # --- the averages
        self.monthly = {}
        for r in _read(monthly_csv):
            self.monthly[int(r["month"])] = (_f(r["T06_C"]), _f(r["T14_C"]), _f(r["T22_C"]))
        self.cloud = {int(r["month"]): _f(r["cloud_mean_0_10"], 5.0) for r in _read(cloud_csv)}
        self.rain = {int(r["month"]): (_f(r["rain_mm_total"], 0.0), _f(r["rain_days"], 0.0))
                     for r in _read(rain_csv)}
        self.snow = {int(r["month"]): _f(r["snow_days"], 0.0) for r in _read(snow_csv)}
        self.thunder = {int(r["month"]): _f(r["thunder_days"], 0.0) for r in _read(thunder_csv)}
        self.hail = {int(r["month"]): _f(r["hail_days"], 0.0) for r in _read(hail_csv)}
        self.five = [(int(r["start_day_of_year"]), int(r["end_day_of_year"]), _f(r["mean_temp_C"]))
                     for r in _read(five_day_csv)]
        # --- the years
        d = yearly_dir.rstrip("/")
        self.yearly_monthly = {}
        for r in _read(f"{d}/mendel_yearly_monthly_6_14_22.csv"):
            v = (_f(r["T06_C"]), _f(r["T14_C"]), _f(r["T22_C"]))
            if None not in v:
                self.yearly_monthly[(int(r["year"]), int(r["month"]))] = v
        self.y_cloud = {(int(r["year"]), int(r["month"])): _f(r["cloud_mean_0_10"], 5.0)
                        for r in _read(f"{d}/mendel_yearly_cloudiness.csv")}
        self.y_rain = {(int(r["year"]), int(r["month"])): (_f(r["rain_mm_total"], 0.0),
                                                            _f(r["rain_days"], 0.0))
                       for r in _read(f"{d}/mendel_yearly_rain.csv")}
        self.y_snow = {(int(r["year"]), int(r["month"])): _f(r["snow_days"], 0.0)
                       for r in _read(f"{d}/mendel_yearly_snow.csv")}
        self.y_thunder = {(int(r["year"]), int(r["month"])): _f(r["thunder_days"], 0.0)
                          for r in _read(f"{d}/mendel_yearly_thunder.csv")}
        self.y_hail = {(int(r["year"]), int(r["month"])): _f(r["hail_days"], 0.0)
                       for r in _read(f"{d}/mendel_yearly_hail.csv")}
        self.frost = {}
        for r in _read(frost_csv):
            a, b = _f(r.get("last_spring_frost_day")), _f(r.get("first_autumn_frost_day"))
            if a and b:
                self.frost[int(r["year"])] = (int(a), int(b))
        # a year counts as recorded when its temperatures are
        self.yearly_years = sorted({y for (y, _m) in self.yearly_monthly})
        self._month_cache = {}
        self._day_cache = {}
        # (kept for older callers)
        self.rng = random.Random(self.play_seed)

    # ------------------------------------------------------------------
    @staticmethod
    def _lerp(a, b, t):
        return a + (b - a) * t

    @staticmethod
    def _clamp(x, a, b):
        return a if x < a else b if x > b else x

    def _key(self):
        return (self.mode, self.play_seed if self.mode != "historical" else 0)

    # ---------------------------------------------- which record a month uses
    def _source_year(self, year, month):
        """The recorded year whose `month` the game's (year, month) plays:
        that very year (Mendel's records) or a random one of his (random
        weather); None = his averages."""
        if self.mode == "historical":
            return year if (year, month) in self.yearly_monthly else None
        cands = [y for y in self.yearly_years if (y, month) in self.yearly_monthly]
        if not cands:
            return None
        r = random.Random(_seed(self.play_seed, year, month, "src"))
        return r.choice(cands)

    def month_record(self, year, month):
        """Everything the game uses of one month (cached)."""
        k = (self._key(), year, month)
        rec = self._month_cache.get(k)
        if rec is not None:
            return rec
        sy = self._source_year(year, month)
        avg_t = self.monthly.get(month, (6.0, 18.0, 12.0))
        if sy is not None:
            yk = (sy, month)
            rec = {
                "src": sy,
                "T": self.yearly_monthly.get(yk, avg_t),
                "cloud": self.y_cloud.get(yk, self.cloud.get(month, 5.0)),
                "rain": self.y_rain.get(yk, self.rain.get(month, (0.0, 0.0))),
                "snow": self.y_snow.get(yk, self.snow.get(month, 0.0)),
                "thunder": self.y_thunder.get(yk, self.thunder.get(month, 0.0)),
                "hail": self.y_hail.get(yk, self.hail.get(month, 0.0)),
            }
        else:
            rec = {"src": None, "T": avg_t, "cloud": self.cloud.get(month, 5.0),
                   "rain": self.rain.get(month, (0.0, 0.0)), "snow": self.snow.get(month, 0.0),
                   "thunder": self.thunder.get(month, 0.0), "hail": self.hail.get(month, 0.0)}
        if len(self._month_cache) > 600:
            self._month_cache.clear()
        self._month_cache[k] = rec
        return rec

    # -------------------------------------------------------- temperatures
    def _anchors_for_date(self, date, year_like=None):
        """(T06, T14, T22) for the date: each month's value holds at its
        middle, in between it changes smoothly (so a month's mean stays its
        recorded one)."""
        y = year_like if year_like is not None else date.year
        m = date.month
        dim = _days_in_month(date.year, m)
        mid = (dim + 1) / 2.0
        cur = self.month_record(y, m)["T"]
        if date.day >= mid:
            ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
            other = self.month_record(ny, nm)["T"]
            span = mid + (_days_in_month(date.year + (m == 12), nm) + 1) / 2.0 - 1
            t = (date.day - mid) / span
        else:
            py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
            other = self.month_record(py, pm)["T"]
            pdim = _days_in_month(date.year - (m == 1), pm)
            span = mid + (pdim + 1) / 2.0 - 1
            t = (mid - date.day) / span
        t = self._clamp(t, 0.0, 1.0)                # (halfway at the month's edge)
        return tuple(self._lerp(cur[i], other[i], t) for i in range(3))

    def _year_series(self, year):
        """Day-to-day temperature departures for a whole year: warm and cold
        spells (AR(1)) that run on from the previous year without a break."""
        cache = self.__dict__.setdefault("_series", {})
        key = (self._key(), year)
        if key in cache:
            return cache[key]
        base = min(self.yearly_years or [year]) - 1
        if year <= base:
            prev_last = 0.0
        else:
            prev = self._year_series(year - 1) if year - 1 >= base else [0.0]
            prev_last = prev[-1]
        n = 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365
        r = random.Random(_seed(self._key(), year, "anom"))
        s = self.DAILY_SD * math.sqrt(1 - self.SPELL_PHI ** 2)
        a, out = prev_last, []
        for _ in range(n):
            a = self.SPELL_PHI * a + r.gauss(0.0, s)
            out.append(a)
        if len(cache) > 120:
            cache.clear()
        cache[key] = out
        return out

    def _month_anomalies(self, year, month, dim):
        """The month's part of the year's spells, shifted so that they
        average out to zero over the month (the record stays exact)."""
        series = self._year_series(year)
        start = dt.date(year, month, 1).timetuple().tm_yday - 1
        part = series[start:start + dim]
        if len(part) < dim:
            part = part + [part[-1] if part else 0.0] * (dim - len(part))
        mean = sum(part) / dim
        return [x - mean for x in part]

    def _piecewise_cosine(self, t0, T0, t1, T1, hours):
        span = t1 - t0
        for k, h in enumerate(range(t0, t1)):
            x = k / max(1, span - 1)
            hours[h % 24] = T0 + (T1 - T0) * (1 - math.cos(math.pi * x)) / 2.0

    def _hourly_from_three_anchors(self, T06, T14, T22, next_T06, amp_scale=1.0):
        hours = [0.0] * 24
        self._piecewise_cosine(6, T06, 14, T14, hours)
        self._piecewise_cosine(14, T14, 22, T22, hours)
        for k in range(8):
            x = k / 7.0
            v = T22 + (next_T06 - T22) * (1 - math.cos(math.pi * x)) / 2.0
            hours[(22 + k) % 24] = v
        mean0 = sum(hours) / 24.0
        return [mean0 + (h - mean0) * amp_scale for h in hours]

    # -------------------------------------------------------------- events
    def _month_events(self, year, month):
        """Which days of the month have precipitation, snow, thunder, hail,
        and how many mm each precipitation day brings (cached)."""
        k = (self._key(), year, month, "ev")
        ev = self._month_cache.get(k)
        if ev is not None:
            return ev
        rec = self.month_record(year, month)
        dim = _days_in_month(year, month)
        r = random.Random(_seed(self._key(), year, month, "events"))
        mm_total, n_wet = rec["rain"]
        n_wet = int(round(min(dim, max(0.0, n_wet))))
        # wet days come in runs more often than not (a front stays a while)
        days, wet = list(range(1, dim + 1)), set()
        while len(wet) < n_wet:
            d = r.choice(days)
            run = 1 + int(r.random() < 0.55) + int(r.random() < 0.25)
            for x in range(d, min(dim, d + run - 1) + 1):
                if len(wet) < n_wet:
                    wet.add(x)
        wet = sorted(wet)
        n_snow = int(round(min(rec["snow"], len(wet))))
        snow = set(r.sample(wet, n_snow)) if n_snow else set()
        n_th = int(round(rec["thunder"]))
        th_pool = [d for d in wet if d not in snow] or wet
        th = set(r.sample(th_pool, min(n_th, len(th_pool)))) if n_th and th_pool else set()
        n_hail = int(round(rec["hail"]))
        hail_pool = sorted(th) or wet
        hail = set(r.sample(hail_pool, min(n_hail, len(hail_pool)))) if n_hail and hail_pool else set()
        weights = {d: r.expovariate(1.0) for d in wet}
        tot = sum(weights.values()) or 1.0
        mm = {d: mm_total * w / tot for d, w in weights.items()}
        ev = {"wet": set(wet), "snow": snow, "thunder": th, "hail": hail, "mm": mm}
        self._month_cache[k] = ev
        return ev

    def _spells(self, date, mm, thunder, month, r):
        """Hours of precipitation on a wet day: one or two showers whose
        length follows the day's millimetres (longer, gentler in the cold
        months), a short storm on summer afternoons when it thunders."""
        hours, storm = set(), set()
        cold = month in (11, 12, 1, 2, 3)
        n_h = int(round(self._clamp(1.5 + 0.45 * mm + r.uniform(-1, 1.5) + (2 if cold else 0), 1, 14)))
        if thunder:
            start = r.randint(13, 18)
            length = r.randint(1, 3)
            for h in range(start, min(24, start + length)):
                storm.add(h)
            n_h = max(0, n_h - length)
        parts = [n_h] if n_h < 5 or r.random() < 0.5 else [n_h // 2, n_h - n_h // 2]
        for p in parts:
            if p <= 0:
                continue
            if cold:
                start = r.randint(0, 23)
            else:                         # showers: more often in the afternoon
                start = int(self._clamp(r.gauss(14, 4.5), 0, 23))
            for h in range(start, start + p):
                hours.add(h % 24)
        return sorted(hours | storm), sorted(storm)

    # ----------------------------------------------------------- public API
    def daily_state(self, date, year_like=None):
        """The day: 24 hourly temperatures and its weather.

        Returns a dict with: hours (24 temperatures), rain_hours (hours with
        precipitation), storm_hours (thunderstorm), snow_hours (falling as
        snow), rain_mm, rain_today, snow_today, thunder_today, hail_today,
        in_frost_season, amp_scale, cloud_0_10, record_year (the year of
        Mendel's that this month plays, None = his averages)."""
        y = year_like if year_like is not None else date.year
        days = self._build_year(y)
        doy = dt.date(y, date.month, min(date.day, _days_in_month(y, date.month))).timetuple().tm_yday
        return days[doy - 1]

    def _build_year(self, y):
        """All days of a year at once (cached). Their temperatures land
        exactly on each month's recorded 6, 14 and 22 o'clock means; the small
        correction that takes is spread smoothly over the year, so no month
        begins with a jump."""
        ck = (self._key(), y)
        hit = self._day_cache.get(ck)
        if hit is not None:
            return hit
        n = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
        series = self._year_series(y)
        months = []                  # (month, first index, dim, record, events, norm)
        raw = []
        i0 = 0
        for m in range(1, 13):
            dim = _days_in_month(y, m)
            rec = self.month_record(y, m)
            ev = self._month_events(y, m)
            n_wet = len(ev["wet"])
            norm = (n_wet * self.AMP_WET + (dim - n_wet) * self.AMP_DRY) / float(dim)
            part = series[i0:i0 + dim]
            pm = sum(part) / dim
            for day in range(1, dim + 1):
                date = dt.date(y, m, day)
                amp = (self.AMP_WET if day in ev["wet"] else self.AMP_DRY) / norm
                T06, T14, T22 = self._anchors_for_date(date, year_like=y)
                nxt = date + dt.timedelta(days=1)
                nT06 = self._anchors_for_date(nxt, year_like=y + (nxt.year - y))[0]
                hours = self._hourly_from_three_anchors(T06, T14, T22, nT06, amp_scale=amp)
                a = series[i0 + day - 1] - pm * 0.5      # (half the month's lean taken out)
                raw.append([h + a for h in hours])
            months.append((m, i0, dim, rec, ev, norm))
            i0 += dim
        # per reading hour: what each month still lacks, as a smooth curve
        # whose monthly means are exactly that (mean-preserving smoothing)
        offs = {}
        for hh, idx in ((6, 0), (14, 1), (22, 2)):
            need = []
            for (m, a0, dim, rec, ev, norm) in months:
                got = sum(raw[a0 + k][hh] for k in range(dim)) / dim
                need.append(rec["T"][idx] - got)
            curve = []
            for (m, a0, dim, *_), c in zip(months, need):
                curve += [c] * dim
            for _ in range(14):
                sm = []
                for k in range(n):
                    lo, hi = max(0, k - 5), min(n, k + 6)
                    sm.append(sum(curve[lo:hi]) / (hi - lo))
                for (m, a0, dim, *_), c in zip(months, need):
                    d = c - sum(sm[a0:a0 + dim]) / dim
                    for k in range(a0, a0 + dim):
                        sm[k] += d
                curve = sm
            offs[hh] = curve
        out = []
        for (m, a0, dim, rec, ev, norm) in months:
            last_spring, first_autumn = self._frost_window(y)
            for day in range(1, dim + 1):
                k = a0 + day - 1
                o6, o14, o22 = offs[6][k], offs[14][k], offs[22][k]
                o6n = offs[6][min(n - 1, k + 1)]
                corr = [0.0] * 24
                self._piecewise_cosine(6, o6, 14, o14, corr)
                self._piecewise_cosine(14, o14, 22, o22, corr)
                for j in range(8):
                    x = j / 7.0
                    corr[(22 + j) % 24] = o22 + (o6n - o22) * (1 - math.cos(math.pi * x)) / 2.0
                hours = [v + c for v, c in zip(raw[k], corr)]
                date = dt.date(y, m, day)
                wet = day in ev["wet"]
                r = random.Random(_seed(self._key(), y, m, day, "spells"))
                rain_hours, storm_hours, snow_hours, mm = [], [], [], 0.0
                if wet:
                    mm = float(ev["mm"].get(day, 0.0))
                    rain_hours, storm_hours = self._spells(date, mm, day in ev["thunder"], m, r)
                    snow_day = day in ev["snow"]
                    snow_hours = [h for h in rain_hours
                                  if hours[h] <= 1.0 or (snow_day and hours[h] <= 3.0)]
                    storm_hours = [h for h in storm_hours if h not in snow_hours]
                doy = k + 1
                out.append({
                    "hours": hours,
                    "rain_hours": rain_hours,
                    "storm_hours": storm_hours,
                    "snow_hours": snow_hours,
                    "rain_mm": mm,
                    "rain_today": bool(rain_hours) and len(snow_hours) < len(rain_hours),
                    "snow_today": bool(snow_hours),
                    "thunder_today": bool(storm_hours),
                    "hail_today": day in ev["hail"],
                    "in_frost_season": not (last_spring < doy < first_autumn),
                    "amp_scale": (self.AMP_WET if wet else self.AMP_DRY) / norm,
                    "cloud_0_10": rec["cloud"],
                    "record_year": rec["src"],
                })
        if len(self._day_cache) > 6:
            self._day_cache.clear()
        self._day_cache[ck] = out
        return out

    def hourly_targets(self, date):
        return self.daily_state(date)["hours"]

    def _daily_mean_from_5day(self, date):
        doy = date.timetuple().tm_yday
        for s, e, t in self.five:
            if s <= doy <= e and t is not None:
                return t
        return 10.0

    def _frost_window(self, year):
        """(last spring frost, first autumn frost) as days of the year: the
        recorded year's (Mendel's records), the frost of the random record
        playing May / October (random weather), else his averages."""
        if self.mode == "historical":
            rec = self.frost.get(year)
            return rec if rec else (_SPRING_AVG, _AUTUMN_AVG)
        sp = self.frost.get(self._source_year(year, 5) or -1)
        au = self.frost.get(self._source_year(year, 10) or -1)
        return (sp[0] if sp else _SPRING_AVG, au[1] if au else _AUTUMN_AVG)
