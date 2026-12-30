"""Make charts.html, a page with the main results as charts and tables.

    python charts.py       makes the page again from results/latest, without solving the model

run.py makes it too, at the end of every run.
"""
from pathlib import Path

import calliope
import pandas as pd
import plotly.graph_objects as go

LATEST = Path(__file__).parent / "results" / "latest"
WEEK = ("2019-06-03", "2019-06-09")  # the week in the last chart, Monday to Sunday

BLUE, ORANGE, GREEN, GREY, DARK = "#257de0", "#f47230", "#00b894", "#b8b8b8", "#191919"
TABLE_ROWS = {  # row of table.csv: name on the page, decimals
    "demand_GWh": ("Demand (GWh per year)", 0),
    "grid_GWh": ("From the grid (GWh per year)", 0),
    "roof_solar_GWh": ("From roof solar (GWh per year)", 0),
    "land_solar_GWh": ("From land solar (GWh per year)", 0),
    "unmet_GWh": ("Unmet demand (GWh per year)", 0),
    "solar_share_%": ("Covered by solar (%)", 0),
    "roof_solar_MW": ("Roof solar (MW)", 0),
    "land_solar_MW": ("Land solar (MW)", 0),
    "land_km2": ("Land for solar (km²)", 1),
    "battery_MW": ("Battery power (MW)", 0),
    "battery_MWh": ("Battery storage (MWh)", 0),
    "investment_M_MXN": ("Investment (million MXN)", 0),
    "money_M_MXN_per_year": ("Cost (million MXN per year)", 0),
    "running_M_MXN_per_year": ("Of which not investment (million MXN per year)", 0),
    "cost_MXN_per_kWh_used": ("Cost per kWh used (MXN)", 2),
    "cost_MXN_per_kWh_produced": ("Cost per kWh produced, Calliope (MXN)", 2),
    "co2_tonnes_per_year": ("CO₂ (tonnes per year)", 0),
    "payback_years": ("Payback (years, without interest)", 1),
}
INPUT_COLUMNS = {  # name in the model: name on the page
    "cost_flow_cap": "Price (MXN per kW)",
    "cost_storage_cap": "Price (MXN per kWh of storage)",
    "cost_om_annual": "Upkeep (MXN per kW per year)",
    "cost_om_annual_investment_fraction": "Upkeep (share of the investment)",
    "cost_land_rent": "Rent (MXN per m² per year)",
    "area_use_per_flow_cap": "Space (m² per kW)",
    "area_use_max": "Most space available (m²)",
    "lifetime": "Lifetime (years)",
}


def style(fig, height, x=None, y=None):
    fig.update_layout(
        height=height, margin=dict(l=10, r=30, t=10, b=10),
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family="system-ui, sans-serif", size=14, color=DARK),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal"),
        bargap=0.55, hoverlabel=dict(bgcolor="white"),
    )
    fig.update_xaxes(title=x, gridcolor="#e8e8e8", zeroline=False, automargin=True)
    fig.update_yaxes(title=y, gridcolor="#e8e8e8", zeroline=False, automargin=True)
    return fig


def sources_chart(table, names):
    """Where the electricity comes from, in GWh per year."""
    solar = {n: table.loc["roof_solar_GWh", n] for n in names}
    land = {n: table.loc["land_solar_GWh", n] for n in names}
    grid = {n: table.loc["grid_GWh", n] for n in names}
    unmet = {n: table.loc["unmet_GWh", n] for n in names}
    fig = go.Figure()
    for label, colour, values in [("Grid", BLUE, grid), ("Roof solar", ORANGE, solar),
                                  ("Land solar", GREEN, land), ("Unmet demand", GREY, unmet)]:
        v = [float(values[n]) for n in names]
        fig.add_bar(
            y=names, x=v, name=label, orientation="h",
            marker=dict(color=colour, line=dict(color="white", width=2)),
            text=[f"{a:.0f}" if a > 15 else "" for a in v], textposition="inside",
            insidetextanchor="middle", textangle=0, textfont=dict(color=DARK),
            hovertemplate=f"{label}: %{{x:.0f}} GWh<extra>%{{y}}</extra>")
    fig.update_layout(barmode="stack")
    fig = style(fig, 330, x="GWh per year")
    return fig.update_yaxes(autorange="reversed", showgrid=False)


def cost_chart(table, names):
    """What each scenario costs per year."""
    v = [float(table.loc["money_M_MXN_per_year", n]) for n in names]
    fig = go.Figure(go.Bar(
        y=names, x=v, orientation="h", marker_color=BLUE, text=[f"{a:,.0f}" for a in v],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{x:,.0f} million MXN per year<extra>%{y}</extra>"))
    fig = style(fig, 290, x="Million MXN per year")
    fig.update_xaxes(range=[0, max(v) * 1.12])
    return fig.update_yaxes(autorange="reversed", showgrid=False)


def week_chart(m):
    """Every hour of one week in MW: demand, roof solar and grid."""
    flows = m.results.flow_out.sum("carriers", min_count=1).sum("nodes")
    lines = {
        "Demand": (m.inputs.sink_use_equals.sum(["nodes", "techs"]), DARK),
        "Grid": (flows.sel(techs="supply_grid_power"), BLUE),
        "Roof solar": (flows.sel(techs="pv_rooftop"), ORANGE),
    }
    fig = go.Figure()
    for label, (data, colour) in lines.items():
        s = data.to_series().loc[slice(*WEEK)] / 1000
        fig.add_scatter(x=s.index, y=s.values, name=label, line=dict(color=colour, width=2),
                        hovertemplate="%{y:.0f} MW")
    fig = style(fig, 380, y="MW")
    fig.update_xaxes(tickformat="%a", dtick=86400000, showgrid=True)
    return fig.update_layout(hovermode="x unified")


def results_table(table):
    page = pd.DataFrame(index=[name for name, _ in TABLE_ROWS.values()], columns=table.columns)
    for row, (name, decimals) in TABLE_ROWS.items():
        for scenario in table.columns:
            value = table.loc[row, scenario]
            page.loc[name, scenario] = "–" if pd.isna(value) else f"{float(value):,.{decimals}f}"
    return page.to_html(border=0)


def inputs_table(m):
    """The main inputs, read from the solved model, so they are the numbers it really used."""
    page = pd.DataFrame(index=["Roof solar", "Land solar", "Battery"], columns=INPUT_COLUMNS.values())
    techs = {"Roof solar": "pv_rooftop", "Land solar": "pv_land", "Battery": "battery"}
    for key, column in INPUT_COLUMNS.items():
        data = m.inputs[key]
        if "costs" in data.dims:
            data = data.sel(costs="monetary")
        for name, tech in techs.items():
            value = float(data.sel(techs=tech).max()) if tech in data.techs else float("nan")
            page.loc[name, column] = (
                "–" if pd.isna(value) else "no limit" if value == float("inf") else f"{value:,g}")
    return page.T.to_html(border=0)


def make(folder, table, scenarios):
    """Write charts.html in the folder, from the table and the hourly results there."""
    def load(name):
        return calliope.read_netcdf(folder / f"{scenarios[name].removesuffix('_scenario')}.nc")

    names = [n for n in table.columns if n[0].isdigit()]  # the four numbered scenarios
    everything = load("Roof and land solar + battery + grid")
    scenario_3 = "3 Roof solar + battery + grid"
    parts = [
        ("Cost per year", "Investment spread over the lifetime, electricity, upkeep and rent. "
         "Scenario 2 looks cheap because it leaves part of the demand unmet.",
         cost_chart(table, names)),
        ("Where the electricity comes from", "The total can be higher than the demand, because "
         "batteries lose some electricity.", sources_chart(table, names)),
        ("One week in scenario 3", f"{pd.Timestamp(WEEK[0]).day} to {pd.Timestamp(WEEK[1]).day} "
         f"{pd.Timestamp(WEEK[1]):%B %Y}. When the grid is above the demand, it is charging the battery.",
         week_chart(load(scenario_3))),
    ]
    body = ""
    for i, (title, note, fig) in enumerate(parts):
        # The first chart brings the chart code with it, so the page works without internet
        chart = fig.to_html(full_html=False, include_plotlyjs=i == 0,
                            config={"displayModeBar": False, "responsive": True})
        body += f"<h2>{title}</h2><p>{note}</p>{chart}"
    (folder / "charts.html").write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Industrial park solar model: results</title>
<style>
body {{ font: 16px/1.5 system-ui, sans-serif; color: {DARK}; background: white;
        max-width: 960px; margin: 0 auto; padding: 24px 16px; }}
h2 {{ margin: 40px 0 0; font-size: 20px; }} p {{ margin: 4px 0 12px; color: #666; }}
.scroll {{ overflow-x: auto; }} table {{ border-collapse: collapse; font-size: 14px; }}
th, td {{ padding: 6px 10px; border-bottom: 1px solid #e8e8e8; text-align: right;
          font-variant-numeric: tabular-nums; }}
th {{ font-weight: 600; }} tbody th {{ text-align: left; font-weight: 400; min-width: 190px; }}
</style></head><body>
<h1>Industrial park solar model</h1>
{body}
<h2>All results</h2><div class="scroll">{results_table(table)}</div>
<h2>Main inputs</h2><p>The sources are in model_config/techs.yaml.</p>
<div class="scroll">{inputs_table(everything)}</div>
</body></html>""", encoding="utf-8")


if __name__ == "__main__":
    from run import SCENARIOS
    make(LATEST, pd.read_csv(LATEST / "table.csv", index_col=0), SCENARIOS)
    print("Charts:", LATEST / "charts.html")
