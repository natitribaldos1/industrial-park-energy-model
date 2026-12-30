"""Run the whole model: demand, grid prices, all scenarios, table and charts.

    python run.py                        everything, about 2 minutes
    python run.py --save new_battery     also keep the tables and figures, as results/new_battery...
    python run.py --solver gurobi        use Gurobi, which needs a licence

Everything goes to results/latest/, and each run replaces the one before:
    table.csv           the main results of every scenario
    table.md            a short table of the numbered scenarios, ready for a web page
    cost_per_kwh.svg    figure: the cost of the electricity in each scenario
    working_day.svg     figure: where the electricity comes from on an average working day
    charts.html         more charts and all results, opens in any browser
    *.nc                the results of every hour, one file per scenario

Without --solver it uses the one in model.yaml: HiGHS, which is free and comes with
Calliope. Both solvers solve the same equations.
"""
import argparse
import shutil
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import calliope
import pandas as pd

import charts
import demand
import grid_price

# Hide messages about future versions of pandas, which are for the makers of Calliope
warnings.filterwarnings("ignore", module="calliope|pandas")

HERE = Path(__file__).parent
RESULTS = HERE / "results"
SCENARIOS = {
    "1. Grid only": "grid_only_scenario",
    "2. Rooftop solar and grid": "PVroof_grid_scenario",
    "3. Rooftop solar, batteries and grid": "PVroof_battery_grid_scenario",
    "4. Rooftop solar and batteries": "PVroof_plus_battery_scenario",
    "5. Rooftop and land solar, batteries": "PVroof_PVland_battery_scenario",
    # Without a number, so not in table.md and the figures
    "Rooftop and land solar, batteries and grid": "PVroof_PVland_battery_grid_scenario",
}
# Stop once within 0.2% of the best possible cost
GAP = {"highs": {"mip_rel_gap": 0.002}, "gurobi": {"MIPGap": 0.002}}


def check_inputs():
    """Stop if a file doesn't have exactly one good number for each hour of 2019."""
    hours = pd.date_range("2019-01-01", periods=8760, freq="h")
    for name, header_rows in {"demand": 2, "pv_resource": 1, "grid_price": 1}.items():
        file = HERE / "data_tables" / f"{name}.csv"
        table = pd.read_csv(file, skiprows=header_rows, header=None)
        times = pd.to_datetime(table[0], format="ISO8601")
        if len(table) != 8760 or (times.values != hours.values).any():
            wrong = times[~times.isin(hours) | times.duplicated()].astype(str).tolist()
            missing = hours[~hours.isin(times)].astype(str).tolist()
            raise SystemExit(f"{file.name} needs each hour of 2019 once, in order. "
                             f"Wrong: {wrong[:3]}. Missing: {missing[:3]}.")
        values = pd.to_numeric(table[1], errors="coerce")
        if values.isna().any() or (values < 0).any():
            raise SystemExit(f"{file.name} has an empty or negative number.")
        if name == "pv_resource" and values.max() > 1:
            raise SystemExit(f"{file.name} must be between 0 and 1 for each kW of panels.")
    print("Input files: every hour is there once")


def total(data, name, **pick):
    """Add up one result, for example flow_cap for one technology.

    Gives 0 if the scenario doesn't have it, such as storage_cap without a battery.
    """
    if name not in data:
        return 0.0
    da = data[name]
    for dim, value in pick.items():
        da = da.where(da[dim] == value)
    return float(da.sum())


def run(scenario, folder, solver=None):
    """Solve one scenario, save every hour and return its column of the table."""
    override = None
    if solver:
        override = {
            "config.build.backend": solver,
            "config.solve": {"solver": solver, "solver_options": {"_REPLACE_": GAP[solver]}},
        }
    m = calliope.read_yaml(HERE / "model.yaml", scenario=scenario, override_dict=override)
    m.build()
    m.solve()
    m.to_netcdf(folder / f"{scenario.removesuffix('_scenario')}.nc")
    r = m.results
    needed = total(m.inputs, "sink_use_equals")
    grid = total(r, "flow_out", techs="supply_grid_power")
    unmet = total(r, "unmet_demand")
    money = total(r, "cost", costs="monetary")
    return {
        "status": m.runtime.termination_condition,
        "demand_GWh": needed / 1e6,
        "grid_GWh": grid / 1e6,
        "roof_solar_GWh": total(r, "flow_out", techs="pv_rooftop") / 1e6,
        "land_solar_GWh": total(r, "flow_out", techs="pv_land") / 1e6,
        "unmet_GWh": unmet / 1e6,
        "solar_share_%": 100 * (1 - (grid + unmet) / needed),
        "roof_solar_MW": total(r, "flow_cap", techs="pv_rooftop") / 1e3,
        "land_solar_MW": total(r, "flow_cap", techs="pv_land") / 1e3,
        "land_km2": total(r, "area_use", techs="pv_land") / 1e6,
        "battery_MW": total(r, "flow_cap", techs="battery") / 1e3,
        "battery_MWh": total(r, "storage_cap", techs="battery") / 1e3,
        "investment_M_MXN": total(r, "cost_investment", costs="monetary") / 1e6,
        "money_M_MXN_per_year": money / 1e6,
        # The part of the yearly money that isn't the investment: electricity, upkeep and rent
        "running_M_MXN_per_year":
            (money - total(r, "cost_investment_annualised", costs="monetary")) / 1e6,
        # Two ways to share the yearly cost: over the electricity the park uses, or Calliope's
        # own figure, over all electricity produced, including what comes out of the battery
        "cost_MXN_per_kWh_used": money / (needed - unmet),
        "cost_MXN_per_kWh_produced": total(r, "total_levelised_cost", costs="monetary"),
        "co2_tonnes_per_year": total(r, "cost", costs="co2") / 1e3,
    }


def add_payback(table):
    """Payback: the investment divided by what it saves each year compared with only the grid.

    Without interest. It stays empty if there is no investment or some demand is unmet.
    """
    grid_only = table.loc["running_M_MXN_per_year", "1. Grid only"]
    for name, column in table.items():
        saving = grid_only - column["running_M_MXN_per_year"]
        if column["investment_M_MXN"] > 0 and column["unmet_GWh"] < 0.001 and saving > 0:
            table.loc["payback_years", name] = column["investment_M_MXN"] / saving


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", metavar="NAME", help="also keep the tables and figures as results/NAME...")
    p.add_argument("--solver", choices=GAP, help="default is the one in model.yaml")
    args = p.parse_args()

    demand.make()
    grid_price.make()
    check_inputs()

    # Finish everything in a new folder first, so a run that stops halfway doesn't
    # leave a mix of old and new results
    new, latest = RESULTS / "unfinished", RESULTS / "latest"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    print("Solving the scenarios, about 2 minutes...")
    with ProcessPoolExecutor(max_workers=4) as pool:  # one scenario per process
        jobs = {name: pool.submit(run, s, new, args.solver) for name, s in SCENARIOS.items()}
        table = pd.DataFrame({name: job.result() for name, job in jobs.items()})
    failed = [name for name, status in table.loc["status"].items() if status != "optimal"]
    if failed:
        raise SystemExit(f"No solution found for: {', '.join(failed)}. Is the highest demand above "
                         "the grid limit, flow_cap_max in model_config/techs.yaml?")
    add_payback(table)
    table.to_csv(new / "table.csv")
    charts.make(new, table, SCENARIOS)
    shutil.rmtree(latest, ignore_errors=True)
    new.rename(latest)
    if args.save:
        table.to_csv(RESULTS / f"{args.save}.csv")
        for file in charts.PAGE_FILES:
            shutil.copy(latest / file, RESULTS / f"{args.save}_{file}")
    print(table.iloc[1:].astype(float).round(2).to_string(na_rep="-"))
    print("Tables and charts:", latest)
