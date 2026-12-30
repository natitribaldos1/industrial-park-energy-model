"""Make the tables and charts of the results.

    python charts.py       makes them again from results/latest, without solving the model

It writes charts.html, a page with all results, and the files for the project's web page:
table.md, cost_per_kwh.svg and working_day.svg. run.py makes them too, at the end of every run.
"""
from pathlib import Path

import calliope
import pandas as pd
import plotly.graph_objects as go

from grid_price import HOLIDAYS

LATEST = Path(__file__).parent / "results" / "latest"
PAGE_FILES = ("table.md", "cost_per_kwh.svg", "working_day.svg")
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
    fig = style(fig, 390, x="GWh per year")
    return fig.update_yaxes(autorange="reversed", showgrid=False)


def cost_chart(table, names):
    """What each scenario costs per year."""
    v = [float(table.loc["money_M_MXN_per_year", n]) for n in names]
    fig = go.Figure(go.Bar(
        y=names, x=v, orientation="h", marker_color=BLUE, text=[f"{a:,.0f}" for a in v],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{x:,.0f} million MXN per year<extra>%{y}</extra>"))
    fig = style(fig, 350, x="Million MXN per year")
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


def short_table(table, names):
    """The numbered scenarios as a small Markdown table, with the best one in bold."""
    best = cheapest(table, names)
    lines = ["| Scenario | Meets all demand? | MXN per kWh | Tonnes of CO₂ | Payback |",
             "| --- | --- | --- | --- | --- |"]
    for n in names:
        s = table[n].drop("status").astype(float)
        meets = "Yes" if meets_all(s) else f"No, only {share_met(s):.0f}%"
        if s["land_km2"] > 0:
            meets += f", with {s['land_km2']:.1f} km² of extra land"
        years = s["payback_years"]
        payback = "–" if pd.isna(years) else f"{years:.{0 if years >= 10 else 1}f} years"
        cells = [n, meets, f"{s['cost_MXN_per_kWh_used']:.2f}",
                 f"{round(s['co2_tonnes_per_year'], -3):,.0f}", payback]
        lines.append("| " + " | ".join(f"**{c}**" if n == best else c for c in cells) + " |")
    return "\n".join(lines) + "\n"


def share_met(s):
    return 100 * (1 - float(s["unmet_GWh"]) / float(s["demand_GWh"]))


def meets_all(s):
    return float(s["unmet_GWh"]) < 0.001


def cheapest(table, names):
    """The scenario with the lowest cost, of those that meet all the demand."""
    return min((n for n in names if meets_all(table[n])),
               key=lambda n: float(table.loc["cost_MXN_per_kWh_used", n]))


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width * 1.2:.0f}" height="{height * 1.2:.0f}" font-size="15" '
            f'font-family="system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif">'
            f'{body}</svg>\n')


def cost_figure(table, names):
    """One bar per scenario: MXN per kWh used. Striped if it doesn't meet all the demand."""
    best = cheapest(table, names)
    costs = {n: float(table.loc["cost_MXN_per_kWh_used", n]) for n in names}
    body = ('<defs><pattern id="stripes" width="7" height="7" patternUnits="userSpaceOnUse" '
            'patternTransform="rotate(45)"><rect width="7" height="7" fill="#e4e4e4"/>'
            '<rect width="3" height="7" fill="#b4b4b4"/></pattern></defs>')
    for i, (n, cost) in enumerate(costs.items()):
        y, width = i * 58, 360 * cost / max(costs.values())
        weight = ' font-weight="700"' if n == best else ""
        note, colour = "", "#6e660a" if n == best else "#b4b4b4"
        if not meets_all(table[n]):
            colour = "url(#stripes)"
            note = f'<tspan fill="#555">, only {share_met(table[n]):.0f}% of the demand</tspan>'
        body += (f'<text x="0" y="{y + 15}"{weight}>{n}{note}</text>'
                 f'<rect x="0" y="{y + 23}" width="{width:.1f}" height="22" fill="{colour}"/>'
                 f'<text x="{width + 8:.1f}" y="{y + 39}"{weight}>{cost:.2f}</text>')
    return svg(420, 58 * len(names) - 6, body)


def average_working_day(m):
    """MW in each hour of the average working day, by where the park's electricity comes from.

    What charges the battery isn't counted here: it shows up later, when the battery supplies
    the park. The grid charges the battery first, solar only what is left.
    """
    def mw(data):
        return data.sum([d for d in data.dims if d != "timesteps"]).to_series() / 1000

    out, into = m.results.flow_out, m.results.flow_in
    hours = pd.DataFrame({"Battery": mw(out.sel(techs="battery"))})
    hours["Grid"] = (mw(out.sel(techs="supply_grid_power")) - mw(into.sel(techs="battery"))).clip(lower=0)
    demand = mw(m.inputs.sink_use_equals)
    hours["Solar"] = demand - hours["Battery"] - hours["Grid"]
    working = [t.dayofweek < 5 and (t.month, t.day) not in HOLIDAYS for t in hours.index]
    hours = hours[working]
    return hours.groupby(hours.index.hour).mean()[["Solar", "Battery", "Grid"]].clip(lower=0)


def day_figure(day):
    """One column per hour. Its height is what the park uses, its colours are the sources."""
    colours = {"Solar": "#b88900", "Battery": "#2456d6", "Grid": "#b4b4b4"}
    left, bottom, column = 28, 274, 16
    top = day.sum(axis=1).max()
    scale = 215 / top
    body, x = "", 0
    for name, colour in colours.items():
        body += (f'<rect x="{x}" y="1" width="14" height="14" fill="{colour}"/>'
                 f'<text x="{x + 20}" y="14">{name}</text>')
        x += 90
    body += '<text x="0" y="46" fill="#555">MW</text>'
    for mw in range(0, int(top) + 1, 20):
        y = bottom - mw * scale
        body += (f'<path d="M{left} {y:.1f}H{left + 24 * column}" stroke="#d9d9d9"/>'
                 f'<text x="{left - 6}" y="{y + 5:.1f}" text-anchor="end" fill="#555">{mw}</text>')
    for hour, sources in day.iterrows():
        y = bottom
        for name, colour in colours.items():
            height = sources[name] * scale
            y -= height
            if height > 0.2:
                body += (f'<rect x="{left + hour * column + 1}" y="{y:.1f}" width="{column - 2}" '
                         f'height="{height:.1f}" fill="{colour}"/>')
    for hour in range(0, 25, 6):
        side = {0: "start", 24: "end"}.get(hour, "middle")
        body += (f'<text x="{left + hour * column}" y="{bottom + 20}" text-anchor="{side}" '
                 f'fill="#555">{hour}:00</text>')
    return svg(420, 300, body)


def make(folder, table, scenarios):
    """Write charts.html, table.md and the two figures in the folder, from the results there."""
    def load(name):
        return calliope.read_netcdf(folder / f"{scenarios[name].removesuffix('_scenario')}.nc")

    names = [n for n in table.columns if n[0].isdigit()]  # the numbered scenarios
    everything = load("Rooftop and land solar, batteries and grid")
    scenario_3 = load("3. Rooftop solar, batteries and grid")
    figures = [short_table(table, names), cost_figure(table, names), day_figure(average_working_day(scenario_3))]
    for file, content in zip(PAGE_FILES, figures):
        (folder / file).write_text(content, encoding="utf-8")
    parts = [
        ("Cost per year", "Investment spread over the lifetime, electricity, upkeep and rent. "
         "Scenario 4 looks cheap because it leaves part of the demand unmet.",
         cost_chart(table, names)),
        ("Where the electricity comes from", "The total can be higher than the demand, because "
         "batteries lose some electricity.", sources_chart(table, names)),
        ("One week in scenario 3", f"{pd.Timestamp(WEEK[0]).day} to {pd.Timestamp(WEEK[1]).day} "
         f"{pd.Timestamp(WEEK[1]):%B %Y}. When the grid is above the demand, it is charging the battery.",
         week_chart(scenario_3)),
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
    print("Tables and charts:", LATEST)
