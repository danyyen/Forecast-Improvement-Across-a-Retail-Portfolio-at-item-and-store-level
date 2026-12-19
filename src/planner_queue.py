"""Phase 4, step 5a: which items need a planner this week?

A planner has fixed hours, so the list has to be short and ordered by what is at stake. Every item gets
five measures of exposure for the next two weeks, each in units because the data holds no prices:

    promotion      units that depend on the promotions agreed with the account
    lift check     units by which the model's promotion lift is outside the range of the regression (Phase 4, step 3)
    lean           the item's forecast times how far it has leaned on past dates, when it leans the same way each time (Phase 3)
    new item       half the planning range of an item with under 26 weeks of history (Phase 2, new item watch)
    retire review  the forecast of an item flagged for retirement review (Phase 2)

A planner looks at an item once, so its units at stake are its largest exposure and not a sum. Items are
ranked by that number and the top 100 go on the list, each with the reasons it tripped and its Phase 2
treatment. The length of 100 is a setting chosen for this project, not a measured planner capacity.

    python -m src.planner_queue

Writes plain CSV files to `outputs/planner/`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config
from src import promo_uplift as pu

OUT = config.OUTPUTS / "planner"
PROMO = config.OUTPUTS / "promo"
QUEUE_LENGTH = 100
WEEKS = 2
MEASURES = {"promotion_units": "Big promotion", "check_gap_units": "Lift looks off", "lean_units": "Forecast leans",
            "new_item_units": "New item", "retire_units": "Retire review"}


def item_exposure(split_item: pd.DataFrame, check_list: pd.DataFrame, accuracy: pd.DataFrame,
                  forecast_item: pd.DataFrame) -> pd.DataFrame:
    """One row per item with its five exposures, its largest one and the reasons that tripped."""
    fc = forecast_item[forecast_item.horizon <= WEEKS].groupby("item_nbr").agg(
        forecast_2wk=("forecast", "sum"), low_2wk=("low", "sum"), high_2wk=("high", "sum"),
        family=("family", "first"), abc=("abc", "first"), treatment=("treatment", "first")).reset_index()
    promo = split_item.groupby("item_nbr").agg(
        promotion_units=("promotion_effect", "sum"), light_store_weeks=("stores_light", "sum"),
        heavy_store_weeks=("stores_heavy", "sum")).reset_index()
    check = check_list.assign(gap=check_list.gap_units.abs()).groupby("item_nbr").agg(
        check_gap_units=("gap", "sum"), check_series_weeks=("gap", "size")).reset_index()
    lean = accuracy[["item_nbr", "lean", "bias"]]
    out = fc.merge(promo, on="item_nbr", how="left").merge(check, on="item_nbr", how="left").merge(lean, on="item_nbr", how="left")
    for c in ["promotion_units", "light_store_weeks", "heavy_store_weeks", "check_gap_units", "check_series_weeks"]:
        out[c] = out[c].fillna(0.0)
    out["lean"] = out.lean.fillna("balanced")
    out["promotion_units"] = out.promotion_units.clip(lower=0.0)
    leaning = out.lean != "balanced"
    out["lean_units"] = np.where(leaning, out.forecast_2wk * out.bias.abs().fillna(0.0), 0.0)
    out["new_item_units"] = np.where(out.treatment == "New item watch", (out.high_2wk - out.low_2wk) / 2, 0.0)
    out["retire_units"] = np.where(out.treatment == "Retire review", out.forecast_2wk, 0.0)
    m = out[list(MEASURES)]
    out["units_at_stake"] = m.max(axis=1)
    out["main_reason"] = np.where(out.units_at_stake > 0, m.idxmax(axis=1).map(MEASURES), "")
    out["reasons"] = [_reasons(row, lean_label) for row, lean_label in zip(m.to_numpy(), out.lean)]
    return out


def _reasons(values: np.ndarray, lean_label: str) -> str:
    names = list(MEASURES.values())
    order = np.argsort(-values)
    parts = []
    for i in order:
        if values[i] <= 0:
            continue
        label = names[i]
        if label == "Forecast leans":
            label = "Forecast leans " + ("low" if lean_label == "consistently low" else "high") + " on past dates"
        parts.append(label)
    return "; ".join(parts)


def categories_without_a_clean_read(coverage: pd.DataFrame) -> set[str]:
    """Categories too thin in daily sellers for the uplift to be read (Phase 4, step 2)."""
    return set(coverage[coverage.heavy_weeks_on_daily_sellers < pu.MIN_GROUP_WEEKS].category)


def build_queue(exposure: pd.DataFrame, length: int = QUEUE_LENGTH, no_clean_read: set[str] | None = None) -> pd.DataFrame:
    """The items a planner should look at first, largest units at stake first.

    `lift_note` warns on items whose category has no clean read of promotion lift, so the promotion
    number on that line comes from the model alone.
    """
    q = exposure[exposure.units_at_stake > 0].sort_values(["units_at_stake", "item_nbr"], ascending=[False, True]).head(length).copy()
    q.insert(0, "rank", np.arange(1, len(q) + 1))
    q["family"] = q.family.map(pu.tidy_category)
    q["lift_note"] = np.where(q.family.isin(no_clean_read or set()) & (q.promotion_units > 0),
                              "No clean read of promotion lift for this category", "")
    cols = ["rank", "item_nbr", "family", "abc", "treatment", "units_at_stake", "main_reason", "reasons", "forecast_2wk",
            "promotion_units", "heavy_store_weeks", "light_store_weeks", "check_gap_units", "lean", "lean_units",
            "low_2wk", "high_2wk", "lift_note"]
    return q[cols].round(1).reset_index(drop=True)


def coverage_curve(exposure: pd.DataFrame, top: int = 500) -> pd.DataFrame:
    """Share of all units at stake, and of all forecast units, held by the top N items."""
    e = exposure[exposure.units_at_stake > 0].sort_values("units_at_stake", ascending=False).head(top)
    total_stake = exposure.units_at_stake.sum()
    total_forecast = exposure.forecast_2wk.sum()
    return pd.DataFrame({"items": np.arange(1, len(e) + 1),
                         "share_of_units_at_stake_pct": 100 * e.units_at_stake.cumsum().to_numpy() / total_stake,
                         "share_of_forecast_units_pct": 100 * e.forecast_2wk.cumsum().to_numpy() / total_forecast})


def by_reason(exposure: pd.DataFrame, queue: pd.DataFrame) -> pd.DataFrame:
    """For each reason, how many items trip it, how many of those are on the list, and the units they hold."""
    rows = []
    for col, name in MEASURES.items():
        tripped = exposure[exposure[col] > 0]
        in_queue = queue.item_nbr.isin(tripped.item_nbr)
        rows.append({"reason": name, "items_tripping": len(tripped), "on_list": int(in_queue.sum()),
                     "on_list_as_main_reason": int((queue.main_reason == name).sum()),
                     "units_at_stake_all_items": float(tripped[col].sum())})
    return pd.DataFrame(rows)


def by_treatment(exposure: pd.DataFrame, queue: pd.DataFrame) -> pd.DataFrame:
    g = exposure.groupby("treatment").agg(items=("item_nbr", "size"), forecast_units=("forecast_2wk", "sum")).reset_index()
    on = queue.groupby("treatment").size().rename("on_list").reset_index()
    out = g.merge(on, on="treatment", how="left").fillna({"on_list": 0})
    out["on_list"] = out.on_list.astype(int)
    out["share_of_forecast_units_pct"] = 100 * out.forecast_units / out.forecast_units.sum()
    return out.sort_values("forecast_units", ascending=False).reset_index(drop=True)


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    split_item = pd.read_csv(PROMO / "forecast_promotion_split_item.csv")
    check_list = pd.read_csv(PROMO / "forecast_promotion_check_list.csv")
    accuracy = pd.read_csv(config.OUTPUTS / "item_forecast_accuracy.csv")
    forecast_item = pd.read_csv(config.OUTPUTS / "forecast_item_next12.csv")
    coverage_table = pd.read_csv(PROMO / "uplift_category_coverage.csv")
    exposure = item_exposure(split_item, check_list, accuracy, forecast_item)
    queue = build_queue(exposure, no_clean_read=categories_without_a_clean_read(coverage_table))
    coverage = coverage_curve(exposure)
    reasons = by_reason(exposure, queue)
    treatments = by_treatment(exposure, queue)
    queue.to_csv(OUT / "planner_queue_next2weeks.csv", index=False)
    coverage.to_csv(OUT / "planner_queue_coverage.csv", index=False)
    reasons.to_csv(OUT / "planner_queue_by_reason.csv", index=False)
    treatments.to_csv(OUT / "planner_queue_by_treatment.csv", index=False)
    return {"exposure": exposure, "queue": queue, "coverage": coverage, "reasons": reasons, "treatments": treatments}


def main() -> None:
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    out = run()
    q, cov = out["queue"], out["coverage"]
    print(q.head(15).to_string(index=False))
    print(out["reasons"].round(0).to_string(index=False))
    print(out["treatments"].round(1).to_string(index=False))
    n = len(q)
    print(f"top {n} items hold {cov.share_of_units_at_stake_pct.iloc[n - 1]:.1f}% of the units at stake and "
          f"{cov.share_of_forecast_units_pct.iloc[n - 1]:.1f}% of the forecast units")


if __name__ == "__main__":
    main()
