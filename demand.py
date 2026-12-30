"""Make the park's electricity demand for every hour of the year.

    python demand.py        only this step (run.py does it too)

RAMP adds up the companies minute by minute, with some random variation. Saturdays,
Sundays and public holidays are then lowered. The power of each company is worked out last, so that its yearly
electricity matches the census. If you change the working hours, the power follows.
The result is data_tables/demand.csv, in kW.
"""
import contextlib
import io
import random
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from ramp import UseCase, User

from grid_price import HOLIDAYS

FILE = Path(__file__).parent / "data_tables" / "demand.csv"
HOURS = pd.date_range("2019-01-01", periods=8760, freq="h")

# --- Companies -------------------------------------------------------------------------
# Number: counted in Mexico's business register (INEGI, DENUE, November 2026), without shops,
# restaurants, services and staffing agencies.
# inegi.org.mx/contenidos/masiva/denue/denue_22_csv.zip
SMALL = 132   # up to 50 people
MEDIUM = 39   # 51 to 250 people
LARGE = 21    # more than 250 people

# Electricity per company in MWh per year: what companies of each size spend on electricity (INEGI,
# Economic Census 2024) at 2.7 MXN/kWh, our own estimate between the DIST and GDMTH prices.
# inegi.org.mx/contenidos/programas/ce/2024/datosabiertos/conjunto_de_datos_ce_qro_2024_csv.zip
SMALL_MWH = 70
MEDIUM_MWH = 1360
LARGE_MWH = 8700

# --- Working hours ---------------------------------------------------------------------
# Some companies run 24 hours a day, the others only in the daytime. Share that runs 24 hours:
# the share of factory workers in Querétaro who rotate shifts, by company size (INEGI, labour
# survey ENOE, first quarters of 2025 and 2026: medium 30%, large 50%, small 2%, so no small
# ones here). inegi.org.mx/programas/enoe/15ymas
# Assumptions of our own:
#  - a share of workers equals the same share of companies (some may run only two shifts)
#  - 24-hour companies use the same power all day and all night
#  - daytime companies: the hours and time windows below. RAMP adds random time, so in practice
#    small companies run about 10 hours and medium and large ones about 13.
MEDIUM_24H = round(MEDIUM * 0.30)  # 12
LARGE_24H = round(LARGE * 0.504)   # 11

# --- Weekends --------------------------------------------------------------------------
# Hours that factory workers in Querétaro work, as a share of a weekday. Each company size counts
# by its electricity. Own calculation from the same labour survey.
WORKED_SATURDAY = 0.40
WORKED_SUNDAY = 0.04

# Electricity that companies still use when closed (lights, cooling), as a share of a weekday.
# German standard profile for businesses open on weekdays (VDEW, G1). No figure found for Mexico.
CLOSED_SATURDAY = 0.20
CLOSED_SUNDAY = 0.16

# Share of a workday's demand, rounded to 10% because the sources are not more exact than that
SATURDAY = round(CLOSED_SATURDAY + (1 - CLOSED_SATURDAY) * WORKED_SATURDAY, 1)  # 0.5
SUNDAY = round(CLOSED_SUNDAY + (1 - CLOSED_SUNDAY) * WORKED_SUNDAY, 1)          # 0.2


def companies(name, number, hours=None, opens=0, closes=24, window_change=0.15):
    """A group of equal companies of 1 kW each. Without hours, they run 24 hours a day."""
    group = User(user_name=name, num_users=number)
    group.add_appliance(
        name=name,
        number=1,
        power=1000,  # W
        num_windows=1,
        window_1=[opens * 60, closes * 60],  # minutes of the day
        func_time=(hours or 24) * 60,  # minutes per day
        func_cycle=60,  # once on, it stays on for at least an hour
        time_fraction_random_variability=0.15 if hours else 0,
        random_var_w=window_change if hours else 0,
        fixed="no",
        flat="yes",
    )
    return group


def share_of_workday(hour):
    """Public holidays count as Sundays, as in the grid tariff. The dates are in grid_price.py."""
    if hour.weekday() == 6 or (hour.month, hour.day) in HOLIDAYS:  # 0 is Monday, 6 is Sunday
        return SUNDAY
    return SATURDAY if hour.weekday() == 5 else 1


def companies_running(groups):
    """How many companies run in each hour of the year, on average, with quieter weekends and holidays."""
    park = UseCase(users=groups, date_start="2019-01-01")
    with warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):  # hide RAMP's messages
        warnings.simplefilter("ignore")
        park.initialize(num_days=365)
        minutes = np.asarray(park.generate_daily_load_profiles()).ravel()  # W, every minute
    running = minutes.reshape(-1, 60).mean(axis=1) / 1000  # average of each hour
    return running * [share_of_workday(hour) for hour in HOURS]


def make():
    """Write demand.csv."""
    # The same random numbers every time, so running this again gives the same demand
    random.seed(1)
    np.random.seed(1)
    sizes = [
        ("Small", SMALL, SMALL_MWH, [
            companies("Small", SMALL, hours=9, opens=8, closes=18, window_change=0.10)]),
        ("Medium", MEDIUM, MEDIUM_MWH, [
            companies("Medium, daytime", MEDIUM - MEDIUM_24H, hours=10, opens=7, closes=20),
            companies("Medium, 24 hours", MEDIUM_24H)]),
        ("Large", LARGE, LARGE_MWH, [
            companies("Large, daytime", LARGE - LARGE_24H, hours=10, opens=7, closes=20),
            companies("Large, 24 hours", LARGE_24H)]),
    ]
    demand = np.zeros(len(HOURS))
    for name, number, mwh, groups in sizes:
        running = companies_running(groups)
        kw = number * mwh * 1000 / running.sum()  # power of one company
        demand += running * kw
        print(f"{name} companies: {kw:,.0f} kW each")

    lines = ["techs,demand_electricity", "nodes,industrial_park"]  # the layout the model needs
    lines += [f"{hour},{kw:.2f}" for hour, kw in zip(HOURS, demand)]
    FILE.write_text("\n".join(lines) + "\n")
    print(f"Demand: {demand.sum() / 1e6:.0f} GWh per year, at most {demand.max() / 1000:.0f} MW")


if __name__ == "__main__":
    make()
