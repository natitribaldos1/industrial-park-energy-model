# Industrial park energy model

An energy model of an industrial park in Querétaro, Mexico, made with
[Calliope](https://www.callio.pe/) for a master's course. It asks: what is the
cheapest mix of solar panels, batteries and grid electricity that covers the
park's demand in every hour of a year?

## The files

| File | What it holds |
| --- | --- |
| `run.py` | Runs everything, in this order: demand, grid prices, a check of the input files, all six scenarios, the table and the charts |
| `demand.py` | Makes the electricity demand of every hour from the number, size and working hours of the companies |
| `grid_price.py` | Makes the grid price of every hour and the evening peak hours from the tariff for large connections |
| `charts.py` | Makes the tables, the figures and a page with more charts |
| `model.yaml` | Connects everything and defines the scenarios |
| `model_config/techs.yaml` | The technologies: costs, efficiency, lifetime and limits such as roof area |
| `model_config/locations.yaml` | Which technologies the park can use |
| `additional_math.yaml` | Adds the tariff's monthly power charge, the land rent and the ageing of the solar panels to Calliope's equations |
| `data_tables/pv_resource.csv` | Input: what 1 kW of panels produces each hour (Renewables.ninja) |
| `data_tables/tariff_dist_bajio_2026.csv` | Input: the monthly prices of the tariff |
| `results/` | The results: the full table (`results.csv`), a short table and two figures |
| Other files in `data_tables/` | Made by `demand.py` and `grid_price.py`. Don't edit them, the next run replaces them |

## Run it

Needs Python 3.12. The first time:

    pip install -r requirements.txt

After every change, one command does everything in about 2 minutes:

    python run.py

It puts the tables (`table.csv` and `table.md`), the figures (`cost_per_kwh.svg` and
`working_day.svg`), a page with more charts (`charts.html`, opens in any browser) and the results
of every hour in `results/latest/`. Each run replaces the one before. To also keep the tables and
figures, give them a name:

    python run.py --save new_battery_price

The files in `results/` come from `python run.py --save results`.

The solver, HiGHS, is free and comes with Calliope. With a Gurobi licence, add
`--solver gurobi`.

## Results

The scenarios side by side are in [results_table.md](results/results_table.md), and the full
results in [results.csv](results/results.csv). The code makes these files and both figures.

**What the electricity costs in each scenario, in MXN per kWh**

![Bar chart of the cost per kWh in each scenario](results/results_cost_per_kwh.svg)

**Where the electricity comes from on an average working day in scenario 3**

![Column chart of solar, battery and grid electricity in each hour of the day](results/results_working_day.svg)

The model has one more scenario, with everything: roof solar, land solar, batteries and the grid. It
builds no land solar, so its result is the same as scenario 3.

Solar meets about 43% of the demand in scenario 2 and 46% in scenario 3. The CO₂ covers electricity use only, not
making the panels and batteries. The model treats the whole park as one grid connection,
which is probably not how the park works today.

## Credits

This started as a group project of four people for a master's course.

The solar data comes from [Renewables.ninja](https://www.renewables.ninja/) and is licensed as
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), so it can't be used commercially.
The method is described in S. Pfenninger and I. Staffell (2016), *Energy* 114, pp. 1251–1265,
[doi.org/10.1016/j.energy.2016.08.060](https://doi.org/10.1016/j.energy.2016.08.060).

The sources of the other inputs are in the comments next to each value.
