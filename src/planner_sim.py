"""Phase 4, step 5c: what would planner overrides need to get right to pay? A simulation.

Everything here is simulated, and every simulated column starts with `sim_`. The data holds no real planner
adjustments, and this module invents no planner skill. It answers a different question: how often must an
override move the forecast the right way before it improves accuracy?

How. On the Phase 3 backtest the outcome of every forecast is known. An override is a fixed size change to a
forecast (10%, 20% or 30% up or down). If every override moved toward what sold the error would be one number,
and if every override moved away it would be another. A planner who is right a share p of the time sits on the
straight line between the two, so the expected error at any hit rate follows exactly and needs no random draws.
The hit rate where the line crosses today's error is the break even.

Second, a rule is set beside the planner. A promoted week is forecast low even with the plan (Phase 4, step 4),
so a multiplier is learned for each kind of promoted week on the first four forecast dates and tested on the
last four. The multiplier uses only what is known at each forecast date.

    python -m src.planner_sim

Writes plain CSV files to `outputs/planner/`.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src import config, metrics
from src import forecast_value as fv
from src import promo_uplift as pu
from src.backtest_analysis import Results
from src.forecast_data import load_panel

OUT = config.OUTPUTS / "planner"
MODEL = "lgbm_promotion"
SIZES = (0.10, 0.20, 0.30)
HIT_RATES = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
POPULATIONS = ["Weeks 1 and 2, heavy promoted", "Weeks 1 and 2, light promoted", "Weeks 1 and 2, promoted",
               "Weeks 3 to 12, promoted", "Weeks 1 and 2, normal"]
TRAIN_ORIGINS = 4                   # the rule is learned on the first four forecast dates and tested on the last four
DAILY_WINDOW = 26                   # a shelf is a daily seller at a date from the 26 weeks before it


def override_errors(actual: np.ndarray, forecast: np.ndarray, weight: np.ndarray, mask: np.ndarray, size: float) -> dict[str, float]:
    """WAPE with no override, with every override moving toward what sold, and with every override moving away."""
    a, f, w = actual[mask], forecast[mask], weight[mask]
    toward = np.where(a >= f, 1.0, -1.0)
    denom = float(np.sum(w * a))
    err = lambda x: float(np.sum(w * np.abs(x - a)) / denom)
    return {"none": err(f), "right": err(f * (1 + size * toward)), "wrong": err(f * (1 - size * toward))}


def expected_error(errors: dict[str, float], hit_rate: float) -> float:
    """A planner who moves the right way a share `hit_rate` of the time sits on the line between the two extremes."""
    return hit_rate * errors["right"] + (1 - hit_rate) * errors["wrong"]


def break_even_hit_rate(errors: dict[str, float]) -> float:
    """The hit rate where overrides leave accuracy unchanged. Above 1 means overrides cannot pay at this size."""
    spread = errors["wrong"] - errors["right"]
    return float("nan") if spread <= 0 else (errors["wrong"] - errors["none"]) / spread


def sweep(actual, forecast, weight, masks: dict[str, np.ndarray], scored: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Accuracy change by population, override size and hit rate, and the break even for each."""
    total = float(np.sum(weight[scored] * actual[scored]))
    long_rows, even_rows = [], []
    for name, mask in masks.items():
        m = mask & scored
        if not m.any():
            continue
        share = 100 * float(np.sum(weight[m] * actual[m])) / total
        for size in SIZES:
            e = override_errors(actual, forecast, weight, m, size)
            even_rows.append({"population": name, "sim_override_size_pct": 100 * size, "share_of_units_pct": share,
                              "wape_now_pct": 100 * e["none"], "sim_break_even_hit_rate_pct": 100 * break_even_hit_rate(e),
                              "sim_ceiling_points": 100 * (e["none"] - e["right"])})
            for p in HIT_RATES:
                gain = 100 * (e["none"] - expected_error(e, p))
                long_rows.append({"population": name, "sim_override_size_pct": 100 * size, "sim_hit_rate_pct": 100 * p,
                                  "sim_accuracy_change_points": gain, "sim_contribution_all_weeks_points": gain * share / 100})
    return pd.DataFrame(long_rows), pd.DataFrame(even_rows)


def rule_factors(actual: np.ndarray, forecast: np.ndarray, weight: np.ndarray, group: np.ndarray, train: np.ndarray) -> pd.Series:
    """For each group, what sold divided by what was forecast, on the training cells."""
    out = {}
    for g in pd.unique(group[train]):
        m = train & (group == g)
        den = float(np.sum(weight[m] * forecast[m]))
        out[g] = float(np.sum(weight[m] * actual[m]) / den) if den > 0 else 1.0
    return pd.Series(out)


def apply_rule(forecast: np.ndarray, group: np.ndarray, factors: pd.Series) -> np.ndarray:
    """Multiply each forecast by its group's factor. Groups with no factor are left alone."""
    mult = pd.Series(group.ravel()).map(factors).fillna(1.0).to_numpy().reshape(group.shape)
    return forecast * mult


def daily_at_origin(daily: np.ndarray, rows: np.ndarray, origin_idx: np.ndarray, threshold: float = 0.85) -> np.ndarray:
    """Series by origin, true when the shelf sold on 6 or 7 days in at least 85% of the 26 weeks up to that origin."""
    out = np.zeros((len(rows), len(origin_idx)), dtype=bool)
    for k, o in enumerate(origin_idx):
        window = daily[rows][:, max(0, o - DAILY_WINDOW + 1): o + 1]
        out[:, k] = window.mean(axis=1) >= threshold
    return out


def group_labels(promo: np.ndarray, is_daily: np.ndarray) -> np.ndarray:
    """Heavy or light promoted week, and daily seller or slower shelf. Cells with no promoted day get an empty label."""
    heavy = np.isfinite(promo) & (promo >= pu.HEAVY_MIN_DAYS)
    light = np.isfinite(promo) & (promo >= 1) & ~heavy
    kind = np.where(heavy, "heavy", np.where(light, "light", ""))
    speed = np.where(is_daily[:, :, None], "daily seller", "slower shelf")
    return np.where(kind == "", "", np.char.add(np.char.add(kind.astype(str), ", "), speed.astype(str)))


def rule_table(actual, forecast, weight, group, test: np.ndarray, factors: pd.Series, test_factors: pd.Series) -> pd.DataFrame:
    """The rule against the plain forecast on the test cells, overall and by group."""
    corrected = apply_rule(forecast, group, factors)
    total = float(np.sum(weight[test] * actual[test]))
    rows = []
    for name, m in [("All promoted weeks 1 and 2", test & (group != ""))] + [(g, test & (group == g)) for g in sorted(factors.index)]:
        if not m.any():
            continue
        a, w = actual[m], weight[m]
        before, after = metrics.wape(a, forecast[m], w), metrics.wape(a, corrected[m], w)
        rows.append({"group": name, "test_series_weeks": int(m.sum()), "share_of_units_pct": 100 * float(np.sum(w * a)) / total,
                     "factor_learned_early": factors.get(name, np.nan), "factor_on_test_dates": test_factors.get(name, np.nan),
                     "wape_before_pct": 100 * before, "wape_after_pct": 100 * after, "gain_points": 100 * (before - after),
                     "bias_before_pct": 100 * metrics.bias(a, forecast[m], w), "bias_after_pct": 100 * metrics.bias(a, corrected[m], w)})
    return pd.DataFrame(rows)


def rule_versus_planner(actual, forecast, weight, group, test: np.ndarray, factors: pd.Series) -> pd.DataFrame:
    """Accuracy gained on the test cells by the rule, and by simulated planners at three hit rates."""
    m = test & (group != "")
    corrected = apply_rule(forecast, group, factors)
    a, w = actual[m], weight[m]
    base = metrics.wape(a, forecast[m], w)
    rows = [{"approach": "Rule learned on the early dates", "gain_points": 100 * (base - metrics.wape(a, corrected[m], w))}]
    e = override_errors(actual, forecast, weight, m, 0.20)
    for p in (0.6, 0.7, 0.8):
        rows.append({"approach": f"sim_ planner, 20% override, right {int(p * 100)}% of the time",
                     "gain_points": 100 * (e["none"] - expected_error(e, p))})
    return pd.DataFrame(rows)


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    panel = load_panel(con)
    res = Results(parts=("simple", "ml"))
    s = res.sample
    promo = fv.promo_days_for_cells(panel.promo_days, s["rows"], s["origin_idx"], res.actual.shape[2])
    forecast = res.forecasts[MODEL]
    scored = res.mask_for([MODEL])
    masks_all = fv.slice_masks(res.horizon, promo, np.array([""] * len(s["rows"]), dtype=object))
    masks = {name: masks_all[name] for name in POPULATIONS}
    long, even = sweep(res.actual, forecast, res.weight, masks, scored)

    is_daily = daily_at_origin(pu.daily_matrix(panel, con), s["rows"], s["origin_idx"])
    group = group_labels(promo, is_daily)
    early = res.horizon <= fv.PLAN_WEEKS
    k_index = np.broadcast_to(np.arange(res.actual.shape[1])[None, :, None], res.actual.shape)
    cells = scored & early & (group != "")
    train, test = cells & (k_index < TRAIN_ORIGINS), cells & (k_index >= TRAIN_ORIGINS)
    factors = rule_factors(res.actual, forecast, res.weight, group, train)
    test_factors = rule_factors(res.actual, forecast, res.weight, group, test)
    rule = rule_table(res.actual, forecast, res.weight, group, test, factors, test_factors)
    versus = rule_versus_planner(res.actual, forecast, res.weight, group, test, factors)

    long.to_csv(OUT / "sim_override_sweep.csv", index=False)
    even.to_csv(OUT / "sim_break_even.csv", index=False)
    rule.to_csv(OUT / "sim_rule_correction.csv", index=False)
    versus.to_csv(OUT / "sim_rule_vs_planner.csv", index=False)
    return {"sweep": long, "break_even": even, "rule": rule, "versus": versus}


def main() -> None:
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    out = run()
    print(out["break_even"].round(1).to_string(index=False))
    print(out["rule"].round(2).to_string(index=False))
    print(out["versus"].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
