"""Write the grid price of every hour from CFE's tariff for large connections.

    python grid_price.py    only this step (run.py does it too)

The whole park is treated as one high-voltage connection, so the tariff is DIST (Bajio
region, 2026, without VAT). Each price is the average of the 12 monthly prices in
data_tables/tariff_dist_bajio_2026.csv. The script writes:
  data_tables/grid_price.csv          MXN per kWh: one price for night, one for day and
                                      one for the evening peak
  data_tables/evening_peak_hours.csv  the evening peak hours and their month, used for
                                      the monthly power charge in additional_math.yaml
Prices: the monthly tariffs in the Diario Oficial, for example January 2026:
sidof.segob.gob.mx/notas/docFuente/5779203. An energy price is the sum of transmission
(0.1801), CENACE (0.0076), supplier (0.0069) and generation.
Hours: sidof.segob.gob.mx/notas/docFuente/5783862, table 6
"""
import csv
from datetime import date, datetime, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data_tables"
SPRING = date(2019, 2, 1)  # first day of each season in 2019
SUMMER = date(2019, 4, 7)
AUTUMN = date(2019, 8, 1)
WINTER = date(2019, 10, 27)
HOLIDAYS = {(1, 1), (2, 4), (3, 18), (5, 1), (9, 16), (11, 18), (12, 25)}  # 2019


def period(t):
    """Say if an hour is night, day or evening peak. Sundays have mostly night prices."""
    d, h = t.date(), t.hour
    winter = d < SPRING or d >= WINTER
    summer = SUMMER <= d < AUTUMN
    if t.weekday() == 6 or (t.month, t.day) in HOLIDAYS:  # Sundays and holidays
        if winter:
            return "night" if h < 18 else "day"
        if summer:
            return "night" if h < 19 else "day"
        return "day" if 19 <= h < 23 else "night"
    if summer and h == 0:
        return "day"
    if t.weekday() == 5:  # Saturdays
        if h < (8 if winter else 7):
            return "night"
        return "evening_peak" if winter and 19 <= h < 21 else "day"
    if h < 6:
        return "night"
    start = 18 if winter else 20 if summer else 19
    return "evening_peak" if start <= h < 22 else "day"


def average_prices():
    """Return the yearly average of each column of the tariff."""
    with open(DATA / "tariff_dist_bajio_2026.csv") as f:
        rows = list(csv.DictReader(f))
    return {k: sum(float(r[k]) for r in rows) / len(rows) for k in rows[0] if k != "month"}


def write(name, header, rows):
    with open(DATA / name, "w", newline="") as f:
        csv.writer(f).writerows([header, *rows])


def make():
    """Write both files."""
    price = average_prices()
    hours = [datetime(2019, 1, 1) + timedelta(hours=h) for h in range(8760)]
    write("grid_price.csv", ["timesteps", "monetary"],
          [[t, round(price[period(t)], 2)] for t in hours])
    write("evening_peak_hours.csv", ["timesteps", "month", "evening_peak"],
          [[t, t.month, 1] for t in hours if period(t) == "evening_peak"])
    print("Grid price in MXN per kWh:", ", ".join(
        f"{price[k]:.2f} {word}" for k, word in
        {"night": "at night", "day": "by day", "evening_peak": "in the evening peak"}.items()))


if __name__ == "__main__":
    make()
