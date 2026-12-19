"""Phase 5, step 3: what is a longer promotion calendar worth in safety stock?

Phase 4 retrained the champion on the backtest with the promotion plan known 2, 4, 8 and 12 weeks ahead
(`src/plan_visibility.py`). Here each of those forecasts is turned into the safety stock needed for the same 95%
chance of no stockout over a replenishment window, using what really sold. It is a replay on the 650 item sample,
with real demand and real forecast errors, so the only simulated thing about it is the calendar length.

The result is an upper bound, because the backtest plan is the promotions that really ran, exactly as agreed.

    python -m src.calendar_value

Writes `outputs/inventory/calendar_value.csv`.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import inventory_inputs as ii
from src.forecast_data import load_panel

OUT = ii.OUT
SERVICE = 0.95
WINDOWS = (2, 3, 5)                 # fresh, ambient and hardlines lead times plus the review week


def item_arrays(sample: dict, actual: np.ndarray, forecasts: dict[int, np.ndarray]):
    """Add the stores up to item level, on cells that were scored for every calendar length."""
    ok = np.broadcast_to(sample["eligible"][:, :, None], actual.shape) & np.isfinite(actual)
    for f in forecasts.values():
        ok &= np.isfinite(f)
    codes, ids = pd.factorize(sample["item_nbr"])
    shape = (len(ids),) + actual.shape[1:]
    item_actual = np.zeros(shape)
    np.add.at(item_actual, codes, np.where(ok, actual, 0.0))
    item_forecast = {}
    for k, f in forecasts.items():
        arr = np.zeros(shape)
        np.add.at(arr, codes, np.where(ok, f, 0.0))
        item_forecast[k] = arr
    return ids, item_actual, item_forecast


def window_ratios(item_actual: np.ndarray, item_forecast: np.ndarray, promoted: np.ndarray, W: int):
    """Over the first W weeks: what sold, what was forecast, and whether any promotion ran, for each item and date."""
    A = item_actual[:, :, :W].sum(axis=2)
    F = item_forecast[:, :, :W].sum(axis=2)
    return A, F


def safety_for(A: np.ndarray, F: np.ndarray, mask: np.ndarray, p: float = SERVICE) -> dict:
    """Extra stock for a service level, as a share of the window forecast and of demand, and the service it gives."""
    use = mask & (F > 0)
    if not use.any():
        return {"windows": 0, "extra_stock_pct_of_forecast": np.nan, "safety_stock_pct_of_demand": np.nan, "cycle_service": np.nan,
                "demand_units": 0.0, "safety_units": 0.0}
    r = A[use] / F[use]
    factor = max(float(np.quantile(r, p)) - 1.0, 0.0)
    ss = factor * F[use]
    return {"windows": int(use.sum()), "extra_stock_pct_of_forecast": 100 * factor, "safety_stock_pct_of_demand": 100 * float(ss.sum() / A[use].sum()),
            "cycle_service": float(np.mean((A[use] <= F[use] + ss))), "demand_units": float(A[use].sum()), "safety_units": float(ss.sum())}


def calendar_value(sample: dict, actual: np.ndarray, forecasts: dict[int, np.ndarray], share: np.ndarray, origin_idx: np.ndarray,
                   p: float = SERVICE, windows=WINDOWS) -> pd.DataFrame:
    """Safety stock needed for the same service, by how many weeks ahead the promotion plan is known."""
    ids, item_actual, item_forecast = item_arrays(sample, actual, forecasts)
    rows = []
    for W in windows:
        # a window is promoted when the actual promotion share over its weeks reaches the threshold
        promo = np.stack([np.nan_to_num(np.nanmean(share[:, o + 1: o + 1 + W], axis=1), nan=0.0) for o in origin_idx], axis=1) >= ii.PROMO_SHARE_THRESHOLD
        for k in sorted(forecasts):
            A, F = window_ratios(item_actual, item_forecast[k], promo, W)
            for name, mask in (("promoted windows", promo), ("normal windows", ~promo)):
                rows.append({"window_weeks": W, "plan_known_weeks": k, "reading": name, **safety_for(A, F, mask, p)})
    out = pd.DataFrame(rows)
    base = out[out.plan_known_weeks == min(forecasts)].set_index(["window_weeks", "reading"]).safety_stock_pct_of_demand
    out["saving_vs_two_weeks_pct"] = [100 * (1 - v / base[(w, r)]) for w, r, v in zip(out.window_weeks, out.reading, out.safety_stock_pct_of_demand)]
    return out


def net_saving(table: pd.DataFrame) -> pd.DataFrame:
    """Promoted and normal windows together: total safety stock for the same service, and the saving against a two week calendar."""
    g = table.groupby(["window_weeks", "plan_known_weeks"])[["demand_units", "safety_units"]].sum().reset_index()
    g["safety_stock_pct_of_demand"] = 100 * g.safety_units / g.demand_units
    base = g[g.plan_known_weeks == g.plan_known_weeks.min()].set_index("window_weeks").safety_units
    g["net_saving_vs_two_weeks_pct"] = [100 * (1 - u / base[w]) for w, u in zip(g.window_weeks, g.safety_units)]
    return g


def run() -> pd.DataFrame:
    OUT.mkdir(parents=True, exist_ok=True)
    panel = load_panel(duckdb.connect())
    with np.load(config.PROCESSED / "backtest" / "sample.npz", allow_pickle=True) as f:
        sample = {k: f[k] for k in f.files}
    with np.load(config.PROCESSED / "backtest" / "plan_visibility.npz") as f:
        forecasts = {int(k.split("_")[1]): f[k] for k in f.files}
    ids = pd.unique(sample["item_nbr"])
    codes = pd.Index(ids).get_indexer(panel.series.item_nbr)
    share = ii.item_promo_share(codes, len(ids), panel.promo_days)
    # item_arrays factorizes in order of first appearance, which is the order of pd.unique
    out = calendar_value(sample, sample["actual"], forecasts, share, sample["origin_idx"])
    out.to_csv(OUT / "calendar_value.csv", index=False)
    net_saving(out).to_csv(OUT / "calendar_value_net.csv", index=False)
    return out


def main() -> None:
    pd.set_option("display.width", 220)
    out = run()
    print(out[out.window_weeks == 3].round(1).to_string(index=False))
    print(out.pivot_table(index=["window_weeks", "reading"], columns="plan_known_weeks", values="saving_vs_two_weeks_pct").round(1))
    print(net_saving(out).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
