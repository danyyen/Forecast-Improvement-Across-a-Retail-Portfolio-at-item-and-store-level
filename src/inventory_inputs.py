"""Phase 5: the settings and the simulated inputs for inventory planning.

The data holds no stock levels, lead times or supplier delivery records. Everything of that kind is simulated here,
in one place, and every simulated column starts with `sim_` so it can never be taken for real data. The settings are
the choices a planning team would make. They are written to `outputs/inventory/sim_assumptions.csv` and are meant to
be changed.

The view is a CPG manufacturer's. The chain is a key account and its sales are customer sell out (decision D11).
Inventory is the account's stock of an item, in units, and an order is a shipment from the manufacturer to the
account. Cost is out of scope because the data holds no prices, so stock is measured in units and weeks of cover.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config
from src import promo_uplift as pu

OUT = config.OUTPUTS / "inventory"

# ---- the policy ------------------------------------------------------------------------------------------------
REVIEW_WEEKS = 1                    # orders are reviewed every week, the grain of the forecast
# Chance of no stockout in a replenishment window. One target for every item, because without prices a unit of stock is
# worth the same everywhere, and equal service then gives the most units covered for a given stock (decision D41).
SERVICE_TARGETS = {"A": 0.95, "B": 0.95, "C": 0.95}
DIFFERENTIATED_TARGETS = {"A": 0.98, "B": 0.95, "C": 0.90}     # the usual class targets, kept for comparison
PROMO_SHARE_THRESHOLD = 0.20        # a window is promoted when 20% of an item's stores run a promotion in weeks 1 and 2
PLAN_WEEKS = 2                      # promotions are known two weeks ahead
MIN_CALIBRATION_WINDOWS = 100       # fewer windows than this in a group and the calibration falls back to a wider group

# ---- simulated lead times (sim_) -------------------------------------------------------------------------------
LEAD_GROUPS = {
    "fresh": {"sim_lead_time_weeks": 1, "sim_delay_probabilities": (0.90, 0.08, 0.02)},
    "ambient": {"sim_lead_time_weeks": 2, "sim_delay_probabilities": (0.80, 0.15, 0.05)},
    "hardlines": {"sim_lead_time_weeks": 4, "sim_delay_probabilities": (0.70, 0.20, 0.10)},
}
HARDLINE_FAMILIES = {"HOME AND KITCHEN I", "HOME AND KITCHEN II", "CELEBRATION", "LAWN AND GARDEN", "LADIESWEAR", "AUTOMOTIVE",
                     "LINGERIE", "PLAYERS AND ELECTRONICS", "SCHOOL AND OFFICE SUPPLIES", "PET SUPPLIES", "BEAUTY", "MAGAZINES",
                     "HARDWARE", "BOOKS", "HOME APPLIANCES", "BABY CARE"}

# ---- simulated starting stock (sim_) ---------------------------------------------------------------------------
START_COVER_WEEKS = (0.5, 2.0)      # stock on hand at the forecast date, in weeks of the first week's forecast
PIPELINE_FACTOR = (0.9, 1.1)        # each order already on the way is about one week of forecast, give or take 10%

# ---- the simulation --------------------------------------------------------------------------------------------
N_RUNS = 500
SEED = 2017
HORIZON = 12


def lead_group(family: str, perishable: bool) -> str:
    """Fresh for perishable items, hardlines for non food ranges, ambient for everything else."""
    if bool(perishable):
        return "fresh"
    return "hardlines" if str(family).upper() in HARDLINE_FAMILIES else "ambient"


def item_table(forecast_item: pd.DataFrame, segments: pd.DataFrame) -> pd.DataFrame:
    """One row per forecast item with its class, simulated lead time and service target."""
    items = forecast_item.drop_duplicates("item_nbr")[["item_nbr", "family", "abc", "treatment", "perishable"]]
    seg = segments.reset_index() if "item_nbr" not in segments.columns else segments
    out = items.merge(seg[["item_nbr", "xyz", "active_stores"]], on="item_nbr", how="left")
    out["xyz"] = out.xyz.fillna("Z")                                  # an item with no class is treated as the most uncertain
    out["lead_group"] = [lead_group(f, p) for f, p in zip(out.family, out.perishable)]
    out["sim_lead_time_weeks"] = out.lead_group.map({g: v["sim_lead_time_weeks"] for g, v in LEAD_GROUPS.items()}).astype(int)
    out["service_target"] = out.abc.map(SERVICE_TARGETS).fillna(SERVICE_TARGETS["C"])
    out["family"] = out.family.map(pu.tidy_category)
    return out.sort_values("item_nbr").reset_index(drop=True)


def item_promo_share(item_codes: np.ndarray, n_items: int, promo_days: np.ndarray) -> np.ndarray:
    """Items by weeks: the share of an item's stores with a promoted day that week.

    `item_codes` gives each shelf's item as a row number, or -1 for a shelf to skip. A shelf with no promotion
    record for a week is left out of that week's share.
    """
    keep = item_codes >= 0
    share = np.full((n_items, promo_days.shape[1]), np.nan)
    for w in range(promo_days.shape[1]):
        col = promo_days[keep, w]
        known = np.isfinite(col)
        num = np.bincount(item_codes[keep][known], weights=(col[known] >= 1).astype(float), minlength=n_items)
        den = np.bincount(item_codes[keep][known], minlength=n_items)
        with np.errstate(invalid="ignore", divide="ignore"):
            share[:, w] = num / den
    return share


def promoted_known(share: np.ndarray, origin_idx: np.ndarray | int, threshold: float = PROMO_SHARE_THRESHOLD) -> np.ndarray:
    """Whether promotions are known at the order date: the average share over the next two weeks is at least the threshold.

    With an array of origins the result is items by origins. With one origin it is a flag per item.
    """
    origins = np.atleast_1d(origin_idx)
    cols = np.stack([np.nanmean(share[:, o + 1: o + 1 + PLAN_WEEKS], axis=1) for o in origins], axis=1)
    flag = np.nan_to_num(cols, nan=0.0) >= threshold
    return flag[:, 0] if np.isscalar(origin_idx) or np.ndim(origin_idx) == 0 else flag


def start_stock(forecast: np.ndarray, lead_time: np.ndarray, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """Simulated stock on hand and orders already on the way at the forecast date.

    `forecast` is items by weeks. On hand is between half a week and two weeks of the first week's forecast.
    The pipeline holds one arrival for each week of lead time, each about that week's forecast. Returns
    `sim_on_hand` (items) and `sim_pipeline` (items by weeks, arrivals in weeks 1 and onward).
    """
    rng = np.random.default_rng(seed)
    n, weeks = forecast.shape
    on_hand = forecast[:, 0] * rng.uniform(*START_COVER_WEEKS, size=n)
    pipeline = np.zeros((n, weeks))
    arrivals = rng.uniform(*PIPELINE_FACTOR, size=(n, weeks)) * forecast
    for w in range(weeks):
        pipeline[:, w] = np.where(w < lead_time, arrivals[:, w], 0.0)
    return on_hand, pipeline


def assumptions_table() -> pd.DataFrame:
    """Every simulated assumption in one table, for the report and for anyone who wants to challenge it."""
    rows = []
    for g, v in LEAD_GROUPS.items():
        p = v["sim_delay_probabilities"]
        rows.append({"assumption": f"sim_lead_time_weeks, {g}", "value": str(v["sim_lead_time_weeks"]),
                     "meaning": {"fresh": "Perishable items, delivered the following week",
                                 "ambient": "Shelf stable food and household items",
                                 "hardlines": "Non food ranges such as home, garden and clothing"}[g]})
        rows.append({"assumption": f"sim_delay_probabilities, {g}", "value": f"on time {p[0]:.0%}, 1 week late {p[1]:.0%}, 2 weeks late {p[2]:.0%}",
                     "meaning": "How often a delivery is late, which is supplier reliability"})
    rows += [
        {"assumption": "sim_start_cover_weeks", "value": f"{START_COVER_WEEKS[0]} to {START_COVER_WEEKS[1]}",
         "meaning": "Stock on hand at the forecast date, in weeks of the first week's forecast, drawn evenly"},
        {"assumption": "sim_pipeline_factor", "value": f"{PIPELINE_FACTOR[0]} to {PIPELINE_FACTOR[1]}",
         "meaning": "Each order already on the way is about a week of forecast, give or take 10%"},
        {"assumption": "review_weeks", "value": str(REVIEW_WEEKS), "meaning": "Orders are reviewed every week"},
        {"assumption": "service_targets", "value": ", ".join(f"{k} {v:.0%}" for k, v in SERVICE_TARGETS.items()),
         "meaning": "Chance of no stockout in a replenishment window. One target for every class"},
        {"assumption": "promoted window", "value": f"{PROMO_SHARE_THRESHOLD:.0%} of stores in weeks 1 and 2",
         "meaning": "An item counts as promoted when at least this share of its stores run a promotion in the two known weeks"},
        {"assumption": "simulation runs", "value": str(N_RUNS), "meaning": "Futures drawn for each item and scenario"},
    ]
    return pd.DataFrame(rows)


def write_assumptions() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    assumptions_table().to_csv(OUT / "sim_assumptions.csv", index=False)
