"""Why error is measured with WAPE and not MAPE, and what the forecast accuracy is.

Runs on the saved backtest from Phase 3, so every number is the same one the champion was
chosen on.

    python -m src.metric_check

Writes plain CSV files to `outputs/profile/`:
    metric_comparison.csv    each method scored both ways
    metric_by_kind.csv       zero weeks, and the model against the benchmark, by kind of demand
    metric_lean_test.csv     what each measure says when a forecast is cut or raised
    forecast_accuracy.csv    accuracy (100% minus error) by level and by weeks ahead
    method_scoreboard.csv    all 18 methods: error, accuracy and lean, for one store and for one item across the account
    slow_methods_slice.csv   ARIMA and Holt Winters, which were only run on a small slice
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src import config, metrics
from src.backtest_analysis import Results

OUT = config.OUTPUTS / "profile"
METHODS = ["naive", "ma13", "ma13_calendar", "croston", "tsb", "ets", "theta", "lgbm_promotion"]
MODEL, BENCHMARK = "lgbm_promotion", "ma13_calendar"
KINDS = ["steady", "variable", "occasional", "lumpy"]

# Every method in the backtest, in plain words. The group is how a planner would sort them.
METHOD_INFO = {
    "naive": ("Simple rule", "Repeat last week", "The next 12 weeks look like the last week"),
    "ma4": ("Simple rule", "4 week average", "The average of the last 4 weeks"),
    "ma13": ("Simple rule", "13 week average", "The average of the last 13 weeks"),
    "seasonal_naive": ("Simple rule", "Same week last year", "Each week looks like the same week a year ago"),
    "seasonal_aligned": ("Simple rule", "Same week last year, matched to the pay cycle", "Picks the week last year that lines up with paydays"),
    "ma13_calendar": ("Simple rule", "13 week average with calendar adjustment", "The 13 week average, with paydays and holidays taken out and put back"),
    "ses": ("Statistical", "Simple exponential smoothing", "A weighted average that favours recent weeks"),
    "ets": ("Statistical", "Exponential smoothing with trend (ETS)", "A weighted average that also follows a trend"),
    "theta": ("Statistical", "Theta", "A long term line plus a short term wiggle"),
    "croston": ("Statistical", "Croston", "For slow sellers: how often it sells and how much"),
    "sba": ("Statistical", "Croston with a bias fix (SBA)", "Croston, corrected for its habit of running high"),
    "tsb": ("Statistical", "TSB", "A slow seller method that lets the chance of a sale fade"),
    "adida": ("Statistical", "ADIDA", "Adds weeks together, forecasts, then spreads the result back"),
    "imapa": ("Statistical", "IMAPA", "ADIDA at several week lengths, averaged"),
    "lgbm_history": ("Machine learning", "Machine learning, history only", "One model learned from all shelves, using sales history and shelf details"),
    "lgbm_calendar": ("Machine learning", "Machine learning, with calendar", "The same, plus paydays, holidays and Christmas"),
    "lgbm_promotion": ("Machine learning", "Machine learning, with promotion plan", "The same, plus the promotion plan. The champion"),
    "xgb_promotion": ("Machine learning", "Machine learning, second tool (XGBoost)", "Same inputs, a different library, as a cross check"),
}
ALL_METHODS = list(METHOD_INFO)
SLOW_NOTES = {"arima": ("Statistical, slow", "ARIMA", "A statistical model of how weeks relate to earlier weeks"),
              "holt_winters": ("Statistical, slow", "Seasonal Holt Winters", "Exponential smoothing with a yearly season")}


def method_table(res: Results) -> pd.DataFrame:
    """Every method scored with WAPE and with MAPE on the same weeks."""
    m = res.mask_for(METHODS)
    a, w = res.actual[m], res.weight[m]
    rows = []
    for name in METHODS:
        f = res.forecasts[name][m]
        rows.append({"method": name, "wape": metrics.wape(a, f, w), "bias": metrics.bias(a, f, w), "mape": metrics.mape(a, f, w)})
    t = pd.DataFrame(rows)
    t["rank_by_wape"] = t.wape.rank().astype(int)
    t["rank_by_mape"] = t.mape.rank().astype(int)
    return t.sort_values("wape").reset_index(drop=True)


def kind_table(res: Results) -> pd.DataFrame:
    """Zero weeks by kind of demand, and what each measure says about the model against the benchmark."""
    m = res.mask_for([MODEL, BENCHMARK])
    rows = []
    for kind in KINDS:
        sel = m & (res.pattern == kind)
        a, w = res.actual[sel], res.weight[sel]
        row = {"kind": kind, "scored_weeks": int(sel.sum()), "share_of_weeks_with_zero_sales": float((a == 0).mean())}
        for name, label in ((MODEL, "model"), (BENCHMARK, "benchmark")):
            f = res.forecasts[name][sel]
            row[f"{label}_wape"] = metrics.wape(a, f, w)
            row[f"{label}_mape"] = metrics.mape(a, f, w)
            row[f"{label}_bias"] = metrics.bias(a, f, w)
        rows.append(row)
    return pd.DataFrame(rows)


def lean_test(res: Results, factors=(0.8, 0.9, 1.0, 1.1, 1.2)) -> pd.DataFrame:
    """Scale the model's forecast and see which measure rewards a low lean."""
    m = res.mask_for([MODEL])
    a, w = res.actual[m], res.weight[m]
    f = res.forecasts[MODEL][m]
    return pd.DataFrame([{"forecast_scaled_by": k, "wape": metrics.wape(a, f * k, w), "bias": metrics.bias(a, f * k, w),
                          "mape": metrics.mape(a, f * k, w)} for k in factors])


def accuracy_table(res: Results) -> pd.DataFrame:
    """Accuracy, 100% minus WAPE, for one item in one store and for one item across the account."""
    models = [MODEL, BENCHMARK]
    m = res.mask_for(models)
    res.item_level(models)
    rows = []

    def add(level: str, weeks_ahead, a, fm, fb, w):
        rows.append({"level": level, "weeks_ahead": weeks_ahead,
                     "accuracy_model": metrics.accuracy(metrics.wape(a, fm, w)),
                     "accuracy_benchmark": metrics.accuracy(metrics.wape(a, fb, w))})

    sel = m
    add("One item in one store", "all 12", res.actual[sel], res.forecasts[MODEL][sel], res.forecasts[BENCHMARK][sel], res.weight[sel])
    for h in (1, 4, 8, 12):
        s = m & (res.horizon == h)
        add("One item in one store", str(h), res.actual[s], res.forecasts[MODEL][s], res.forecasts[BENCHMARK][s], res.weight[s])
    for kind in KINDS:
        s = m & (res.pattern == kind)
        add(f"One item in one store, {kind}", "all 12", res.actual[s], res.forecasts[MODEL][s], res.forecasts[BENCHMARK][s], res.weight[s])
    A, Fm, Fb, W = res.item_actual, res.item_forecast[MODEL], res.item_forecast[BENCHMARK], res.item_weight
    pos = A > 0
    add("One item across the account", "all 12", A[pos], Fm[pos], Fb[pos], W[pos])
    for h in (1, 4, 8, 12):
        s = pos[:, :, h - 1]
        add("One item across the account", str(h), A[:, :, h - 1][s], Fm[:, :, h - 1][s], Fb[:, :, h - 1][s], W[:, :, h - 1][s])
    return pd.DataFrame(rows)


def scoreboard(res: Results) -> pd.DataFrame:
    """Every method on the same 2.3 million scored weeks: error, accuracy and lean at both levels."""
    m = res.mask_for(ALL_METHODS)
    a, w = res.actual[m], res.weight[m]
    item = res.item_level(ALL_METHODS).set_index("method")
    rows = []
    for key in ALL_METHODS:
        f = res.forecasts[key][m]
        group, name, what = METHOD_INFO[key]
        store_wape = metrics.wape(a, f, w)
        rows.append({"method": key, "group": group, "name": name, "what_it_does": what,
                     "store_wape": store_wape, "store_accuracy": metrics.accuracy(store_wape),
                     "store_bias": metrics.bias(a, f, w),
                     "item_wape": item.loc[key, "wape"], "item_accuracy": metrics.accuracy(item.loc[key, "wape"]),
                     "item_bias": item.loc[key, "bias"], "scored_weeks": int(m.sum())})
    return pd.DataFrame(rows).sort_values("store_wape").reset_index(drop=True)


def slow_slice(res: Results) -> pd.DataFrame:
    """ARIMA and Holt Winters, scored on the 300 shelf slice they were run on, next to the main methods."""
    with np.load(config.PROCESSED / "backtest" / "heavy.npz", allow_pickle=True) as f:
        pick, ks = f["pick"], f["ks"]
        names = [str(n) for n in f["names"]]
        seconds = dict(zip(names, f["seconds_per_1000_series"]))
        slice_fc = {n: f[n] for n in names}
    a = res.actual[pick][:, ks, :]
    w = res.weight[pick][:, ks, :]
    scored = res.scored[pick][:, ks, :]
    own = {k: res.forecasts[k][pick][:, ks, :] for k in ("ma13_calendar", "lgbm_promotion")}
    forecasts = {**own, **slice_fc}
    rows = []

    def add(label: str, keys: list[str], mask: np.ndarray):
        for key in keys:
            info = METHOD_INFO.get(key) or SLOW_NOTES.get(key)
            wape = metrics.wape(a[mask], forecasts[key][mask], w[mask])
            rows.append({"slice": label, "method": key, "group": info[0], "name": info[1], "scored_weeks": int(mask.sum()),
                         "wape": wape, "accuracy": metrics.accuracy(wape), "bias": metrics.bias(a[mask], forecasts[key][mask], w[mask]),
                         "seconds_per_1000_series": float(seconds[key]) if key in seconds else np.nan})

    common = ["ma13_calendar", "lgbm_promotion", "ses", "croston", "tsb", "theta", "ets", "arima"]
    mask = scored.copy()
    for key in common:
        mask &= np.isfinite(forecasts[key])
    add("300 shelves, last two test dates", common, mask)
    hw_mask = scored & np.isfinite(forecasts["holt_winters"])
    add("Weeks where Holt Winters could run", ["holt_winters", "ma13_calendar", "lgbm_promotion"], hw_mask)
    out = pd.DataFrame(rows)
    out["share_of_slice_weeks_with_a_forecast"] = np.where(
        out.method == "holt_winters", float(np.isfinite(forecasts["holt_winters"])[scored].mean()), 1.0)
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    res = Results(("simple", "stats", "ml"))
    tables = {"metric_comparison": method_table(res), "metric_by_kind": kind_table(res),
              "metric_lean_test": lean_test(res), "forecast_accuracy": accuracy_table(res),
              "method_scoreboard": scoreboard(res), "slow_methods_slice": slow_slice(res)}
    for name, df in tables.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"\n{name}")
        print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
