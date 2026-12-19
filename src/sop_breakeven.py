"""Phase 6, step 3: what would the options have to be worth in money to pay, without assuming a price?

    python -m src.sop_breakeven

The data holds no prices, margins or holding costs, and the project assumes none. A trade off can still be stated as a
ratio that needs no price. Call m the value of one unit of sales that would otherwise be lost, and h the cost of holding
one unit of stock for the period. An option that holds S extra units of stock to win back W units of sales pays when
m x W is more than h x S, which is when m / h is more than S / W. So S / W is the break even ratio. A finance reader can
set it against their own ratio of margin to holding cost and does not need this project to supply either number.

The period is the 12 weeks simulated. Stock is charged on the average stock actually held over those weeks, which the
simulation records, and not on the change in the safety stock target: the target is a level to order up to, and stock is
drawn down and sold, so the average held is lower (for a 99% target, 5.2 million units of extra average stock against a
7.0 million unit rise in the target). When the runs carry the average, the ratio uses it. The ratio against the target is
kept in the text for comparison. Stock keeps protecting after week 12, so over a longer view the true figure is lower still.

Reads the option runs already in `outputs/sop/` and writes `outputs/sop/break_even_ratios.csv`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config

OUT = config.OUTPUTS / "sop"


def _m(x: float) -> str:
    return f"{abs(x) / 1e6:.1f} million"


def service_rows(runs: pd.DataFrame, weekly_forecast: float | None = None) -> list[dict]:
    sweep = runs[runs.ask == "Service target"].copy()
    sweep["target"] = sweep.option.str.extract(r"([\d.]+)%").astype(float)[0]
    sweep = sweep.sort_values("target").reset_index(drop=True)
    base = sweep[sweep.target == 95].iloc[0]
    rows = []
    for _, r in sweep.iterrows():
        if r.target == 95:
            continue
        rows.append(_stock_row("Service target", f"{r.target:g}% for every item", "against 95%", base, r, weekly_forecast))
    for (_, a), (_, b) in zip(sweep.iloc[:-1].iterrows(), sweep.iloc[1:].iterrows()):
        if a.target >= 95:
            rows.append(_stock_row("Service target", f"{b.target:g}% for every item", f"step up from {a.target:g}%", a, b, weekly_forecast))
    return rows


def _stock_row(ask: str, option: str, comparison: str, a: pd.Series, b: pd.Series, weekly_forecast: float | None = None) -> dict:
    extra = b.safety_stock_units - a.safety_stock_units
    won = a.lost_units - b.lost_units
    target_ratio = extra / won if won else float("nan")
    have_avg = weekly_forecast is not None and "average_stock_weeks_of_cover" in a.index and pd.notna(a.average_stock_weeks_of_cover)
    if have_avg:
        extra_avg = (b.average_stock_weeks_of_cover - a.average_stock_weeks_of_cover) * weekly_forecast
        ratio = extra_avg / won if won else float("nan")
        held = (f"{_m(extra)} {'more' if extra >= 0 else 'fewer'} units of safety stock target, which is {_m(extra_avg)} "
                f"{'more' if extra_avg >= 0 else 'fewer'} units of stock held on average over the 12 weeks")
        tail = f" Against the safety stock target instead of the average stock held, the ratio is {target_ratio:.1f}."
    else:
        ratio = target_ratio
        held = f"{_m(extra)} {'more' if extra >= 0 else 'fewer'} units of safety stock"
        tail = ""
    if extra >= 0:
        text = (f"Holds {held}, to win back {_m(won)} units of sales. "
                f"It pays only when a lost unit is worth more than {ratio:.1f} times the cost of holding one unit of stock for the 12 weeks.{tail}")
    else:
        text = (f"Holds {held} and loses {_m(won)} more units of sales. "
                f"The saving is worth the loss only when a lost unit is worth less than {ratio:.1f} times the cost of holding one unit of stock for the 12 weeks.{tail}")
    return {"ask": ask, "option": option, "comparison": comparison, "extra_safety_stock_units": extra, "extra_orders_12_weeks": float("nan"),
            "sales_won_back_units": won, "units_per_unit_won_back": ratio, "reads_as": text}


def average_stock_to_match(runs: pd.DataFrame, target_lost_pct: float, weekly_forecast: float) -> float:
    """Average stock held on the service sweep when it loses `target_lost_pct`, read off by straight lines, in units."""
    sweep = runs[runs.ask == "Service target"].sort_values("lost_units_pct_of_demand", ascending=False)
    weeks = float(np.interp(target_lost_pct, sweep.lost_units_pct_of_demand.iloc[::-1], sweep.average_stock_weeks_of_cover.iloc[::-1]))
    return weeks * weekly_forecast


def delivery_row(runs: pd.DataFrame, equiv: pd.Series, weekly_forecast: float | None = None) -> dict:
    d = runs[runs.ask == "Supplier delivery"].set_index("option")
    won = d.loc["Late deliveries as simulated", "lost_units"] - d.loc["Late deliveries halved", "lost_units"]
    stock = float(equiv.extra_safety_stock_units)
    target_ratio = stock / won
    if weekly_forecast is not None and "average_stock_weeks_of_cover" in runs.columns:
        base_avg = float(d.loc["Late deliveries as simulated", "average_stock_weeks_of_cover"]) * weekly_forecast
        extra_avg = average_stock_to_match(runs, float(d.loc["Late deliveries halved", "lost_units_pct_of_demand"]), weekly_forecast) - base_avg
        ratio = extra_avg / won
        text = (f"Halving late deliveries wins back {_m(won)} units of sales with no extra stock. Holding stock for the same result takes "
                f"{_m(stock)} more units of safety stock target, which is {_m(extra_avg)} more units held on average over the 12 weeks, "
                f"{ratio:.1f} units of stock for each unit won back. A delivery programme pays when it costs less than holding that stock "
                f"for the period, and its break even is the same ratio. Against the safety stock target the ratio is {target_ratio:.1f}.")
    else:
        ratio = target_ratio
        text = (f"Halving late deliveries wins back {_m(won)} units of sales with no extra stock. Holding stock for the same result takes "
                f"{_m(stock)} more units, {ratio:.1f} units of stock for each unit won back. A delivery programme pays when it costs less than "
                f"holding that stock, and its break even is the same ratio. The stock is a safety stock target, so the average stock held is lower.")
    return {"ask": "Supplier delivery", "option": "Halve late deliveries", "comparison": "against stock for the same result",
            "extra_safety_stock_units": stock, "extra_orders_12_weeks": float("nan"), "sales_won_back_units": won,
            "units_per_unit_won_back": ratio, "reads_as": text}


def calendar_row(calendar: pd.DataFrame, weeks: int = 8) -> dict:
    r = calendar[calendar.calendar_locked_weeks_ahead == weeks].iloc[0]
    text = (f"Locking the calendar {weeks} weeks ahead frees {_m(r.saved_units)} units of safety stock ({r.saved_pct_of_safety_stock:.1f}% of the total). "
            f"It pays when the commercial cost of locking is below the cost of holding that stock, which is a target, so the average stock saved is lower. The forecast lean on promoted weeks also falls, which no stock figure captures.")
    return {"ask": "Promotion calendar", "option": f"Lock {weeks} weeks ahead", "comparison": "against a 2 week calendar",
            "extra_safety_stock_units": -float(r.saved_units), "extra_orders_12_weeks": float("nan"), "sales_won_back_units": float("nan"),
            "units_per_unit_won_back": float("nan"), "reads_as": text}


def reaction_rows(runs: pd.DataFrame, asks: pd.DataFrame) -> list[dict]:
    r = runs[runs.ask == "Reaction speed"].set_index("option")
    a = asks[asks.ask == "Reaction speed"].set_index("option")
    never = r.loc["Demand 20% higher, not noticed", "lost_units"]
    rows = []
    for opt in r.index:
        if opt.endswith("not noticed"):
            continue
        won = never - r.loc[opt, "lost_units"]
        orders = float(a.loc[opt, "extra_orders_12_weeks"])
        text = (f"Acting on the rise this early wins back {_m(won)} units of sales and ships {_m(orders)} more units over 12 weeks, "
                f"{orders / won:.1f} units shipped for each unit won back. The ratio shows how much extra supply each unit of protected sales needs.")
        rows.append({"ask": "Reaction speed", "option": opt.replace("Demand 20% higher, noticed after ", "Forecast raised after "), "comparison": "against not noticing",
                     "extra_safety_stock_units": float("nan"), "extra_orders_12_weeks": orders, "sales_won_back_units": won,
                     "units_per_unit_won_back": orders / won, "reads_as": text})
    return rows


def planner_row(coverage: pd.DataFrame, total_expected_lost: float) -> dict:
    c = coverage.set_index("list")
    queue, both = c.loc["Planner queue (top 100)"], c.loc["Queue plus stockout list (top 50)"]
    added_items = int(both["items"] - queue["items"])
    added_units = (both.share_of_expected_lost_units_pct - queue.share_of_expected_lost_units_pct) / 100 * total_expected_lost
    text = (f"Adding {added_items} stockout items to the 100 item queue brings {_m(added_units)} units of expected lost sales onto the weekly list, "
            f"about {added_units / added_items:,.0f} units for each item added. These are units at risk and not units recovered, so the value of a review "
            f"is a share of them that depends on how often a planner's action works.")
    return {"ask": "Planner time", "option": "Queue plus top 50 stockout items", "comparison": "against the queue alone",
            "extra_safety_stock_units": float("nan"), "extra_orders_12_weeks": float("nan"), "sales_won_back_units": float("nan"),
            "units_per_unit_won_back": added_units / added_items, "reads_as": text}


def break_even_table(runs: pd.DataFrame, asks: pd.DataFrame, equiv: pd.Series, calendar: pd.DataFrame,
                     coverage: pd.DataFrame, total_expected_lost: float, weekly_forecast: float | None = None) -> pd.DataFrame:
    rows = service_rows(runs, weekly_forecast) + [delivery_row(runs, equiv, weekly_forecast), calendar_row(calendar)] + reaction_rows(runs, asks) + [planner_row(coverage, total_expected_lost)]
    return pd.DataFrame(rows)


def main() -> None:
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 90)
    runs = pd.read_csv(OUT / "option_runs.csv")
    asks = pd.read_csv(OUT / "ask_summary.csv")
    equiv = pd.read_csv(OUT / "supplier_delivery_stock_equivalent.csv").iloc[0]
    calendar = pd.read_csv(OUT / "calendar_lock_saving.csv")
    coverage = pd.read_csv(OUT / "planner_and_stockout_coverage.csv")
    risk = pd.read_csv(config.OUTPUTS / "inventory" / "stockout_risk_by_item.csv")
    table = break_even_table(runs, asks, equiv, calendar, coverage, float(risk.expected_lost_units.sum()),
                             float(risk.forecast_12_weeks.sum()) / 12)
    table.round(3).to_csv(OUT / "break_even_ratios.csv", index=False)
    print(table.drop(columns="reads_as").round(2).to_string(index=False))


if __name__ == "__main__":
    main()
