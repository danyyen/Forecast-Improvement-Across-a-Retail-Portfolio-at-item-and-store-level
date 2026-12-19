"""Phase 5, step 1: how much safety stock, and what does each service level cost?

Safety stock is the buffer held on top of the forecast so that demand during a replenishment window is covered most
of the time. The window is the lead time plus the review period. A forecast error in one week tends to repeat in
the next, so errors are not added up week by week. They are measured directly on the sum over the window, on the
Phase 3 backtest of every item: 8 past forecast dates, 12 weeks ahead, stores added up to item level.

For an item with window forecast F, the ratio of what sold to F is looked up in the backtest, for items of the same
variability (X steady, Y variable, Z lumpy), the same window length, and whether a promotion was known in the first
two weeks. The safety stock is the service quantile of that ratio, less one, times F. That picks up the lean (a
forecast that sits low needs more buffer) and the promotion effect found in Phase 4.

Service is judged out of sample by leaving one forecast date out at a time. Each of the 8 dates is scored with a rule
learned on the other 7, so no date is marked by a rule that has seen it, and the volatile run up to Christmas is
tested like any other.

    python -m src.safety_stock

Writes plain CSV files to `outputs/inventory/`.
"""
from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from src import backtest as bt_mod
from src import config
from src import inventory_inputs as ii
from src.forecast_data import load_panel, origin_index

OUT = ii.OUT
WINDOWS = tuple(range(2, 8))        # window lengths calibrated: lead times of 1 to 4 weeks, a week of review, and up to 2 weeks of delay
SERVICE_GRID = (0.85, 0.90, 0.92, 0.95, 0.97, 0.98, 0.99, 0.995)
XYZ = ("X", "Y", "Z")


@dataclass
class Backtest:
    """The item level backtest with what is needed to calibrate safety stock."""
    ids: np.ndarray
    actual: np.ndarray              # items by origins by weeks
    forecast: np.ndarray
    origin_idx: np.ndarray
    valid: np.ndarray               # items by origins, true where the item was forecast at that date
    xyz: np.ndarray
    abc: np.ndarray
    window: np.ndarray              # each item's replenishment window in weeks
    promoted: np.ndarray            # items by origins, a promotion was known in the first two weeks
    share: np.ndarray               # items by weeks, share of an item's stores promoted


def load_backtest(panel, segments: pd.DataFrame) -> Backtest:
    f = np.load(config.PROCESSED / "backtest" / "full_item_level.npz", allow_pickle=True)
    ids, actual, forecast = f["item_ids"], f["actual"], f["forecast"]
    origin_idx = np.array([origin_index(panel, o) for o in bt_mod.ORIGINS])
    seg = segments.reset_index(drop=True)
    meta = ii.item_table(seg[["item_nbr", "family", "abc", "treatment", "perishable"]], seg).set_index("item_nbr").reindex(ids)
    meta["sim_lead_time_weeks"] = meta.sim_lead_time_weeks.fillna(2).astype(int)
    codes = pd.Index(ids).get_indexer(panel.series.item_nbr)
    share = ii.item_promo_share(codes, len(ids), panel.promo_days)
    return Backtest(ids=ids, actual=actual, forecast=forecast, origin_idx=origin_idx, valid=forecast.sum(axis=2) > 0,
                    xyz=meta.xyz.fillna("Z").to_numpy(), abc=meta.abc.fillna("C").to_numpy(),
                    window=(meta.sim_lead_time_weeks + ii.REVIEW_WEEKS).to_numpy(),
                    promoted=ii.promoted_known(share, origin_idx), share=share)


def window_totals(bt: Backtest, windows=WINDOWS) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    """What sold and what was forecast over the first W weeks, for every item and date, for each window length W."""
    return {W: (bt.actual[:, :, :W].sum(axis=2), bt.forecast[:, :, :W].sum(axis=2)) for W in windows}


def own_window(bt: Backtest, totals: dict) -> tuple[np.ndarray, np.ndarray]:
    """What sold and what was forecast over each item's own replenishment window, items by origins."""
    A = np.zeros(bt.valid.shape)
    F = np.zeros(bt.valid.shape)
    for W in np.unique(bt.window):
        rows = bt.window == W
        A[rows], F[rows] = totals[int(W)][0][rows], totals[int(W)][1][rows]
    return A, F


class SafetyTable:
    """Ratios of what sold to what was forecast over a window, kept by group so any service level can be read off."""

    def __init__(self, bt: Backtest, totals: dict, origin_mask: np.ndarray):
        self.ratios: dict[tuple, np.ndarray] = {}
        for W, (A, F) in totals.items():
            usable = bt.valid & (F > 0) & origin_mask[None, :]
            r = np.where(usable, A / np.where(F > 0, F, 1.0), np.nan)
            for x in XYZ:
                in_x = (bt.xyz == x)[:, None]
                for flag in (False, True):
                    self.ratios[(x, W, flag)] = np.sort(r[usable & in_x & (bt.promoted == flag)])
                self.ratios[(x, W, None)] = np.sort(r[usable & in_x])
            self.ratios[(None, W, None)] = np.sort(r[usable])

    def factor(self, xyz: str, window: int, promoted: bool | None, p: float) -> tuple[float, int, bool]:
        """Extra stock as a share of the window forecast, the number of windows behind it, and whether a wider group was used."""
        for i, key in enumerate([(xyz, window, promoted), (xyz, window, None), (None, window, None)]):
            arr = self.ratios.get(key)
            if arr is not None and len(arr) >= ii.MIN_CALIBRATION_WINDOWS:
                return max(float(np.quantile(arr, p)) - 1.0, 0.0), len(arr), i > 0 and promoted is not None
        return 0.0, 0, True

    def factor_matrix(self, xyz: np.ndarray, window: np.ndarray, p_item: np.ndarray, promoted: np.ndarray,
                      adjust_for_promotion: bool = True) -> np.ndarray:
        """The factor for every item and date. `promoted` is items by dates and the others are per item."""
        out = np.zeros(promoted.shape)
        for x in XYZ:
            for W in np.unique(window):
                for p in np.unique(p_item):
                    rows = (xyz == x) & (window == W) & (p_item == p)
                    if not rows.any():
                        continue
                    for flag in (False, True):
                        f, _, _ = self.factor(x, int(W), flag if adjust_for_promotion else None, float(p))
                        out[rows[:, None] & (promoted == flag)] = f
        return out


def leave_one_date_out(bt: Backtest, totals: dict, A: np.ndarray, F: np.ndarray, p_item: np.ndarray,
                       adjust_for_promotion: bool = True) -> np.ndarray:
    """Safety stock for every item and date, from a rule learned on the other dates only."""
    n = len(bt.origin_idx)
    ss = np.zeros(A.shape)
    for k in range(n):
        table = SafetyTable(bt, totals, np.arange(n) != k)
        ss[:, k] = (table.factor_matrix(bt.xyz, bt.window, p_item, bt.promoted, adjust_for_promotion) * F)[:, k]
    return ss


def service_from(bt: Backtest, A: np.ndarray, F: np.ndarray, ss: np.ndarray, use: np.ndarray | None = None) -> dict:
    """What a given safety stock would have delivered.

    cycle service  the share of windows where demand stayed inside forecast plus safety stock
    fill rate      units demanded that were covered, as a share of units demanded
    cover          safety stock in weeks of average demand
    """
    use = (bt.valid & (F > 0)) if use is None else (use & bt.valid & (F > 0))
    short = np.maximum(A - F - ss, 0.0)
    avg_week = F / bt.window[:, None]
    return {"windows": int(use.sum()), "cycle_service": float(np.mean((A <= F + ss)[use])),
            "fill_rate": float(1 - short[use].sum() / A[use].sum()), "cover_weeks": float(ss[use].sum() / avg_week[use].sum()),
            "safety_units": float(ss[use].sum()), "demand_units": float(A[use].sum())}


def service_curve(bt: Backtest, totals: dict, A: np.ndarray, F: np.ndarray, grid=SERVICE_GRID) -> pd.DataFrame:
    """Out of sample service against the stock needed, for one target applied to every item and for the class targets."""
    rows = []
    for p in grid:
        ss = leave_one_date_out(bt, totals, A, F, np.full(len(bt.ids), p))
        rows.append({"policy": f"{p:.1%} for every item", "target": p, **service_from(bt, A, F, ss)})
    mix = np.array([ii.DIFFERENTIATED_TARGETS.get(a, ii.DIFFERENTIATED_TARGETS["C"]) for a in bt.abc])
    rows.append({"policy": "A 98%, B 95%, C 90%", "target": np.nan, **service_from(bt, A, F, leave_one_date_out(bt, totals, A, F, mix))})
    return pd.DataFrame(rows)


def validation(bt: Backtest, totals: dict, A: np.ndarray, F: np.ndarray) -> pd.DataFrame:
    """Service by importance class and by promoted or normal window, with and without the allowance for known promotions."""
    p_item = np.array([ii.SERVICE_TARGETS.get(a, ii.SERVICE_TARGETS["C"]) for a in bt.abc])
    rows = []
    for adjust in (True, False):
        ss = leave_one_date_out(bt, totals, A, F, p_item, adjust)
        for flag_name, flag in (("promoted window", True), ("normal window", False)):
            for abc in ("A", "B", "C"):
                use = (bt.abc == abc)[:, None] & (bt.promoted == flag)
                res = service_from(bt, A, F, ss, use)
                if res["windows"] == 0:
                    continue
                rows.append({"allowance_for_promotion": "with" if adjust else "without", "window": flag_name, "abc": abc,
                             "target": ii.SERVICE_TARGETS[abc], **res})
    return pd.DataFrame(rows)


def factor_table(bt: Backtest, totals: dict, p: float = 0.95) -> pd.DataFrame:
    """Extra stock as a share of the window forecast, at one service level, by variability and promotion, for each window length."""
    table = SafetyTable(bt, totals, np.ones(len(bt.origin_idx), dtype=bool))
    rows = []
    for W in WINDOWS:
        for x in XYZ:
            for flag in (False, True):
                f, n, fallback = table.factor(x, W, flag, p)
                rows.append({"window_weeks": W, "xyz": x, "promotion_known": flag, "service_level": p, "extra_stock_pct": 100 * f,
                             "cover_weeks": f * W, "windows": n, "wider_group_used": fallback})
    return pd.DataFrame(rows)


def range_coverage(bt: Backtest, table: pd.DataFrame) -> pd.DataFrame:
    """How often the Phase 3 item level planning range held, by promotion and by whether the plan is known.

    `table` is `item_range_table.csv`, the low and high of the range as a share of the forecast for weeks 1 to 4, 5 to 8
    and 9 to 12. A week is promoted when at least 20% of the item's stores promote it.
    """
    low, high = table.set_index("band").low, table.set_index("band").high
    rows = []
    for h in range(bt.actual.shape[2]):
        band = int(np.digitize(h + 1, [5, 9]))
        week = np.minimum(bt.origin_idx + h + 1, bt.share.shape[1] - 1)
        promo_week = np.nan_to_num(bt.share[:, week], nan=0.0) >= ii.PROMO_SHARE_THRESHOLD
        use = bt.valid & (bt.forecast[:, :, h] > 0)
        f, a = bt.forecast[:, :, h], bt.actual[:, :, h]
        upper, lower = f * (1 + high[band]), f * (1 + low[band])
        for flag in (False, True):
            sel = use & (promo_week == flag)
            rows.append({"week_ahead": h + 1, "promoted": flag, "item_weeks": int(sel.sum()),
                         "inside": int(((a >= lower) & (a <= upper))[sel].sum()), "above_range": int((a > upper)[sel].sum()),
                         "below_range": int((a < lower)[sel].sum())})
    t = pd.DataFrame(rows)
    out = []
    for name, weeks in (("Weeks 1 and 2", (1, 2)), ("Weeks 3 to 12", tuple(range(3, 13)))):
        for flag in (False, True):
            g = t[t.week_ahead.isin(weeks) & (t.promoted == flag)]
            n = g.item_weeks.sum()
            out.append({"weeks": name, "promoted": flag, "item_weeks": int(n), "inside_pct": 100 * g.inside.sum() / n,
                        "above_range_pct": 100 * g.above_range.sum() / n, "below_range_pct": 100 * g.below_range.sum() / n})
    return pd.DataFrame(out)


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    ii.write_assumptions()
    con = duckdb.connect()
    panel = load_panel(con)
    segments = pd.read_parquet(config.PROCESSED / "segments_item.parquet").reset_index()
    bt = load_backtest(panel, segments)
    totals = window_totals(bt)
    A, F = own_window(bt, totals)
    curve = service_curve(bt, totals, A, F)
    valid = validation(bt, totals, A, F)
    factors = factor_table(bt, totals)
    coverage = range_coverage(bt, pd.read_csv(config.PROCESSED / "backtest" / "item_range_table.csv"))
    curve.to_csv(OUT / "service_curve.csv", index=False)
    valid.to_csv(OUT / "service_validation.csv", index=False)
    factors.to_csv(OUT / "safety_factors.csv", index=False)
    coverage.to_csv(OUT / "range_coverage_by_promotion.csv", index=False)
    return {"curve": curve, "validation": valid, "factors": factors, "coverage": coverage, "backtest": bt, "totals": totals, "A": A, "F": F}


def main() -> None:
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    out = run()
    print(out["curve"].round(3).to_string(index=False))
    print(out["validation"].round(3).to_string(index=False))
    print(out["factors"][out["factors"].window_weeks == 3].round(2).to_string(index=False))
    print(out["coverage"].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
