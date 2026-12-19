"""Phase 4, step 2: how much extra demand does a promotion create?

A promoted week is light (1 to 3 days on promotion) or heavy (4 to 7 days). The baseline
for a shelf is its own normal level, and the uplift is how far promoted weeks sit above it.

Two methods, side by side.

* A shelf level regression. Sales in each week, on a log scale, are explained by the shelf's own
  level, by what every shelf did in that week (paydays, Christmas, a store wide push), and by
  whether the week was promoted. The promotion effects are what is left. Two more terms catch
  the week before a heavy promotion starts and the week after one ends, so a dip around the
  promotion is not mistaken for normal demand.
* A before and after check. Each heavy promotion is compared with the average of the 4 most
  recent normal weeks before it. It is simple enough to audit one promotion at a time.

Shelves are banded by how often they sell on 6 or 7 days of the week, because the lift on a
shelf that sells a few days a week also reflects whether it was stocked. The headline is read on
daily sellers, and the slower bands are reported beside it.

    python -m src.promo_uplift

Writes plain CSV files to `outputs/promo/`.
"""
from __future__ import annotations

import re
import time

import duckdb
import numpy as np
import pandas as pd

from src import config
from src import forecast_data as fd

OUT = config.OUTPUTS / "promo"
HEAVY_MIN_DAYS = 4                  # 4 to 7 promoted days in the week is a heavy promotion
MIN_USABLE_WEEKS = 80               # a shelf needs most of the clean window
MIN_NORMAL_WEEKS = 20               # and enough normal weeks to know its own level
MIN_MEAN_UNITS = 3.0                # on a log scale a shelf selling 1 or 2 a week is mostly noise
BASELINE_WEEKS, LOOKBACK_WEEKS = 4, 8
COLUMNS = ["light", "heavy", "pre", "post"]
ITERATIONS = 60

# How often a shelf sells matters. A shelf that sells on 6 or 7 days of the week shows demand
# directly. A shelf that sells on a few days is also moved by whether it is stocked and displayed,
# so its promotion lift includes availability. Shelves are banded by the share of their weeks
# with sales on 6 or 7 days.
DAILY_DAYS = 6
BAND_EDGES = (0.30, 0.60, 0.85)
BANDS = ["Few days (under 30% of weeks)", "Some days (30 to 60%)", "Most days (60 to 85%)", "Daily sellers (85% or more)"]
CLEAN_BAND = BANDS[-1]
MIN_GROUP_WEEKS = 1000              # promoted weeks of each kind a group needs before it is reported


# ---------------------------------------------------------------------------
# Building blocks, each small enough to test on its own
# ---------------------------------------------------------------------------
def neighbour_flags(heavy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The week before a heavy promotion starts, and the week after one ends.

    `heavy` is shelves by weeks. Both flags are false in a week that is itself heavy.
    """
    prev_heavy = np.zeros_like(heavy)
    next_heavy = np.zeros_like(heavy)
    prev_heavy[:, 1:] = heavy[:, :-1]
    next_heavy[:, :-1] = heavy[:, 1:]
    return ~heavy & next_heavy, ~heavy & prev_heavy


def _demean(a: np.ndarray, ids: np.ndarray, n: int) -> np.ndarray:
    count = np.bincount(ids, minlength=n)
    return a - (np.bincount(ids, weights=a, minlength=n) / np.maximum(count, 1))[ids]


def _within(values: np.ndarray, shelf: np.ndarray, week: np.ndarray, iterations: int = ITERATIONS, tol: float = 1e-7) -> np.ndarray:
    """Remove each shelf's own level and each week's common level by alternating averages."""
    n_shelf, n_week = shelf.max() + 1, week.max() + 1
    a = values.astype(float).copy()
    for _ in range(iterations):
        before = a.copy()
        a = _demean(_demean(a, shelf, n_shelf), week, n_week)
        if np.max(np.abs(a - before)) < tol:
            break
    return a


def fit_uplift(df: pd.DataFrame, columns: list[str] = COLUMNS, week_effects: bool = True) -> pd.DataFrame:
    """Promotion effects from the shelf level regression, with errors clustered by shelf.

    `df` has one row per shelf and week: `shelf`, `week`, `units` and 0 or 1 flags in `columns`.
    Returns one row per effect: the log effect, its error, and the uplift in percent with a 95% range.
    """
    shelf = pd.factorize(df["shelf"])[0]
    week = pd.factorize(df["week"])[0]
    use = [c for c in columns if df[c].to_numpy().std() > 0]
    y = np.log1p(df["units"].to_numpy(dtype=float))
    if week_effects:
        z = {c: _within(df[c].to_numpy(dtype=float), shelf, week) for c in use}
        yz = _within(y, shelf, week)
    else:
        z = {c: _demean(df[c].to_numpy(dtype=float), shelf, shelf.max() + 1) for c in use}
        yz = _demean(y, shelf, shelf.max() + 1)
    X = np.column_stack([z[c] for c in use])
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ (X.T @ yz)
    resid = yz - X @ beta
    n_shelf = shelf.max() + 1
    scores = np.column_stack([np.bincount(shelf, weights=X[:, j] * resid, minlength=n_shelf) for j in range(len(use))])
    meat = scores.T @ scores * n_shelf / max(n_shelf - 1, 1)
    se = np.sqrt(np.diag(xtx_inv @ meat @ xtx_inv))
    out = pd.DataFrame({"effect": use, "log_effect": beta, "std_error": se})
    out["uplift_pct"] = 100 * (np.exp(out.log_effect) - 1)
    out["low_pct"] = 100 * (np.exp(out.log_effect - 1.96 * out.std_error) - 1)
    out["high_pct"] = 100 * (np.exp(out.log_effect + 1.96 * out.std_error) - 1)
    out["shelf_weeks"] = len(df)
    out["shelves"] = int(n_shelf)
    out["weeks_with_effect"] = [int(df[c].sum()) for c in use]
    return out


def before_after(y: np.ndarray, promo: np.ndarray, excluded_weeks: list[int]) -> pd.DataFrame:
    """Each heavy promotion against the average of the 4 most recent normal weeks before it.

    A normal week has an observed sale count and no promoted day. The baseline looks back at
    most 8 weeks and needs 4 normal weeks. Returns one row per promotion start.
    """
    n_shelf, n_week = y.shape
    promo0 = np.nan_to_num(promo, nan=-1.0)
    heavy = promo0 >= HEAVY_MIN_DAYS
    normal = np.isfinite(y) & (promo0 == 0)
    skip = np.zeros(n_week, dtype=bool)
    skip[excluded_weeks] = True
    normal[:, skip] = False
    rows = []
    for t in range(1, n_week):
        if skip[t]:
            continue
        starts = np.flatnonzero(heavy[:, t] & ~heavy[:, t - 1] & np.isfinite(y[:, t]))
        if not len(starts):
            continue
        total = np.zeros(len(starts))
        count = np.zeros(len(starts), dtype=int)
        for j in range(1, LOOKBACK_WEEKS + 1):
            if t - j < 0:
                break
            ok = normal[starts, t - j] & (count < BASELINE_WEEKS)
            total[ok] += y[starts[ok], t - j]
            count[ok] += 1
        good = count >= BASELINE_WEEKS
        base = total[good] / BASELINE_WEEKS
        rows.append(pd.DataFrame({"shelf": starts[good], "week": t, "units": y[starts[good], t], "baseline": base,
                                  "ratio": y[starts[good], t] / np.maximum(base, 0.5)}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["shelf", "week", "units", "baseline", "ratio"])


def extra_units(df: pd.DataFrame, effects: pd.DataFrame) -> dict:
    """Units added by promotions, and units lost in the weeks around them, from the fitted effects.

    The baseline of a promoted week is its units divided by the fitted effect, on the same
    log scale the effects were fitted on.
    """
    beta = effects.set_index("effect").log_effect
    out = {}
    for c in beta.index:
        flagged = df[df[c] == 1]
        base = np.maximum((1 + flagged.units.to_numpy()) / np.exp(beta[c]) - 1, 0)
        out[c] = float(flagged.units.sum() - base.sum())
    out["net"] = sum(out.values())
    out["total_units"] = float(df.units.sum())
    return out


# ---------------------------------------------------------------------------
# From the weekly history to the groups reported
# ---------------------------------------------------------------------------
def eligibility(panel: fd.Panel) -> tuple[np.ndarray, np.ndarray]:
    """Which shelves the uplift is measured on, and which of their weeks are usable.

    Returns a flag per shelf and a shelves by weeks matrix. Earthquake weeks are never usable.
    """
    y, promo = panel.y, panel.promo_days
    quake = [int(panel.weeks.get_loc(d)) for d in pd.date_range(fd.QUAKE[0], fd.QUAKE[1], freq="7D")]
    finite = np.isfinite(y) & np.isfinite(promo)
    finite[:, quake] = False
    usable = finite.sum(axis=1)
    normal = (finite & (np.nan_to_num(promo, nan=-1) == 0)).sum(axis=1)
    with np.errstate(invalid="ignore"):
        mean_units = np.nanmean(np.where(finite, y, np.nan), axis=1)
    keep = ((panel.series.lifecycle == "established").to_numpy() & (usable >= MIN_USABLE_WEEKS)
            & (normal >= MIN_NORMAL_WEEKS) & (mean_units >= MIN_MEAN_UNITS))
    return keep, finite


def shelf_weeks(panel: fd.Panel) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray, np.ndarray]:
    """The shelves and weeks used for the regression, plus the matrices the before and after check reads."""
    y, promo = panel.y, panel.promo_days
    keep, finite = eligibility(panel)
    promo0 = np.nan_to_num(promo, nan=0.0)
    heavy = promo0 >= HEAVY_MIN_DAYS
    light = (promo0 >= 1) & (promo0 < HEAVY_MIN_DAYS)
    pre, post = neighbour_flags(heavy)
    sid, wid = np.nonzero(finite & keep[:, None])
    df = pd.DataFrame({"shelf": sid, "week": wid, "units": y[sid, wid].astype(float),
                       "light": light[sid, wid].astype(int), "heavy": heavy[sid, wid].astype(int),
                       "pre": pre[sid, wid].astype(int), "post": post[sid, wid].astype(int)})
    shelves = panel.series.reset_index(drop=True).copy()
    shelves["selected"] = keep
    return df, shelves, y, promo


def daily_matrix(panel: fd.Panel, con: duckdb.DuckDBPyConnection) -> np.ndarray:
    """Shelves by weeks, true where the shelf sold on 6 or 7 days. A week with no row had no sales, so it is false."""
    path = (config.PROCESSED / "weekly_demand.parquet").as_posix()
    arr = con.execute(f"SELECT store_nbr, item_nbr, week_start, sale_days FROM read_parquet('{path}') "
                      f"WHERE week_start >= DATE '{fd.CLEAN_FROM.date()}'").fetchnumpy()
    key = pd.MultiIndex.from_frame(panel.series[["store_nbr", "item_nbr"]])
    row = key.get_indexer(pd.MultiIndex.from_arrays([arr["store_nbr"], arr["item_nbr"]]))
    col = ((pd.to_datetime(arr["week_start"]) - panel.weeks[0]).days // 7).to_numpy()
    ok = (row >= 0) & (col >= 0) & (col < len(panel.weeks))
    daily = np.zeros(panel.y.shape, dtype=bool)
    daily[row[ok], col[ok]] = np.asarray(arr["sale_days"], dtype=float)[ok] >= DAILY_DAYS
    return daily


def selling_share(panel: fd.Panel, con: duckdb.DuckDBPyConnection, used: np.ndarray) -> np.ndarray:
    """Share of each shelf's usable weeks in which it sold on 6 or 7 days.

    `used` is shelves by weeks, true for the weeks the regression uses. A usable week with no row
    in the weekly table had no sales, so it counts as a week without a daily seller.
    """
    with np.errstate(invalid="ignore"):
        return (daily_matrix(panel, con) & used).sum(axis=1) / used.sum(axis=1)


def selling_band(share: np.ndarray) -> np.ndarray:
    """The band label for each shelf, from the share of weeks with daily sales."""
    return np.array(BANDS, dtype=object)[np.digitize(np.nan_to_num(share, nan=0.0), BAND_EDGES)]


def run_position(df: pd.DataFrame, heavy: np.ndarray) -> pd.DataFrame:
    """Split heavy weeks into the first week of a run and the weeks that follow it."""
    prev = np.zeros_like(heavy)
    prev[:, 1:] = heavy[:, :-1]
    s, w = df.shelf.to_numpy(), df.week.to_numpy()
    out = df.copy()
    out["heavy_start"] = (heavy[s, w] & ~prev[s, w]).astype(int)
    out["heavy_later"] = (heavy[s, w] & prev[s, w]).astype(int)
    return out


def tidy_category(name: str) -> str:
    """'HOME AND KITCHEN II' and 'LIQUOR,WINE,BEER' as a reader would write them."""
    name = str(name).capitalize().replace(",", ", ")
    return re.sub(r" (i|ii)$", lambda m: " " + m.group(1).upper(), name)


def _load_style(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    path = (config.PROCESSED / "segments_series.parquet").as_posix()
    return con.execute(f"SELECT store_nbr, item_nbr, promo_style FROM read_parquet('{path}')").df()


def group_labels(shelves: pd.DataFrame, con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    shelves = shelves.merge(_load_style(con), on=["store_nbr", "item_nbr"], how="left")
    shelves["category"] = shelves.family.map(tidy_category)
    return shelves


def _fit_group(df: pd.DataFrame, name: str, kind: str, min_weeks: int = MIN_GROUP_WEEKS) -> pd.DataFrame | None:
    if df.heavy.sum() < min_weeks or df.light.sum() < min_weeks:
        return None
    fit = fit_uplift(df)
    extra = extra_units(df, fit)
    fit.insert(0, "group", name)
    fit.insert(0, "kind_of_group", kind)
    fit["net_extra_units_share_of_group_units_pct"] = 100 * extra["net"] / extra["total_units"]
    fit["extra_units_in_effect_weeks"] = fit.effect.map({c: extra[c] for c in COLUMNS})
    return fit


def _check_row(kind: str, name: str, c: pd.DataFrame) -> dict:
    """One line of the before and after summary. The average is taken on the log scale of the regression."""
    average = np.exp(np.log((1 + c.units) / (1 + c.baseline)).mean()) - 1 if len(c) else np.nan
    return {"kind_of_group": kind, "group": name, "promotion_starts": len(c),
            "median_ratio": c.ratio.median() if len(c) else np.nan,
            "median_uplift_pct": 100 * (c.ratio.median() - 1) if len(c) else np.nan,
            "average_uplift_pct": 100 * average,
            "share_with_no_lift_pct": 100 * (c.ratio <= 1).mean() if len(c) else np.nan}


def run() -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit = '22GB'")
    panel = fd.load_panel(con)
    df, shelves, y, promo = shelf_weeks(panel)
    shelves = group_labels(shelves, con)
    used = np.zeros(y.shape, dtype=bool)
    used[df.shelf.to_numpy(), df.week.to_numpy()] = True
    shelves["daily_share"] = selling_share(panel, con, used)
    shelves["band"] = np.where(shelves.selected, selling_band(shelves.daily_share.to_numpy()), "")
    print(f"{len(df):,} shelf weeks on {df.shelf.nunique():,} shelves, {time.time() - t0:.0f}s", flush=True)

    label = shelves.loc[df.shelf.to_numpy()].reset_index(drop=True)
    in_band = {b: (label.band == b).to_numpy() for b in BANDS}
    clean = in_band[CLEAN_BAND]
    fits = [_fit_group(df, "All shelves", "all")]
    fits += [_fit_group(df[in_band[b]], b, "selling frequency") for b in BANDS]
    print(f"all shelves and bands done, {time.time() - t0:.0f}s", flush=True)

    # Groups below are read on daily sellers, where the lift is demand and not availability.
    top = label[clean].category.value_counts().index[:14]
    for cat in top:
        fits.append(_fit_group(df[clean & (label.category == cat).to_numpy()], cat, "category"))
    for kind in ["steady", "variable"]:
        fits.append(_fit_group(df[clean & (label.pattern == kind).to_numpy()], kind.capitalize(), "kind of demand"))
    for style in ["sustained", "short deals"]:
        fits.append(_fit_group(df[clean & (label.promo_style == style).to_numpy()], style.capitalize(), "promotion style"))
    effects = pd.concat([f for f in fits if f is not None], ignore_index=True)
    print(f"groups done, {time.time() - t0:.0f}s", flush=True)

    # The first week of a heavy run against the weeks that follow it, on daily sellers.
    heavy = np.nan_to_num(promo, nan=0.0) >= HEAVY_MIN_DAYS
    position = fit_uplift(run_position(df[clean], heavy), ["light", "heavy_start", "heavy_later", "pre", "post"])
    position.insert(0, "group", CLEAN_BAND)
    position.insert(0, "kind_of_group", "position in a promotion run")

    quake = [int(panel.weeks.get_loc(d)) for d in pd.date_range(fd.QUAKE[0], fd.QUAKE[1], freq="7D")]
    check = before_after(np.where(shelves.selected.to_numpy()[:, None], y, np.nan), promo, quake)
    check = check.join(shelves[["category", "pattern", "promo_style", "band"]], on="shelf")
    daily = check[check.band == CLEAN_BAND]
    rows = [_check_row("all", "All shelves", check)]
    rows += [_check_row("selling frequency", b, check[check.band == b]) for b in BANDS]
    reported = set(effects[effects.kind_of_group == "category"].group)
    rows += [_check_row("category", c, daily[daily.category == c]) for c in top if c in reported]
    rows += [_check_row("kind of demand", k.capitalize(), daily[daily.pattern == k]) for k in ["steady", "variable"]]
    rows += [_check_row("promotion style", s.capitalize(), daily[daily.promo_style == s]) for s in ["sustained", "short deals"]]
    summary = pd.DataFrame(rows)

    # Which categories have a clean read at all.
    sel = shelves[shelves.selected]
    heavy_by_shelf = df.groupby("shelf").heavy.sum()
    coverage = (sel.assign(daily=sel.band == CLEAN_BAND, heavy_weeks=heavy_by_shelf.reindex(sel.index).fillna(0))
                .groupby("category").agg(selected_shelves=("daily", "size"), daily_sellers=("daily", "sum"),
                                         heavy_weeks=("heavy_weeks", "sum")))
    coverage["heavy_weeks_on_daily_sellers"] = (sel.assign(h=heavy_by_shelf.reindex(sel.index).fillna(0))[sel.band == CLEAN_BAND]
                                                .groupby("category").h.sum().reindex(coverage.index).fillna(0))
    coverage = coverage.sort_values("selected_shelves", ascending=False).reset_index()

    band_units = pd.Series(np.nansum(np.where(np.isfinite(y), y, 0.0), axis=1), index=shelves.index)[shelves.selected]
    bands = (pd.DataFrame({"band": sel.band, "units": band_units})
             .groupby("band").agg(shelves=("units", "size"), units=("units", "sum")).reindex(BANDS).reset_index())
    bands["share_of_units_pct"] = 100 * bands.units / bands.units.sum()
    bands["share_of_shelves_pct"] = 100 * bands.shelves / bands.shelves.sum()

    effects.to_csv(OUT / "uplift_by_group.csv", index=False)
    position.to_csv(OUT / "uplift_by_run_position.csv", index=False)
    summary.to_csv(OUT / "uplift_before_after_check.csv", index=False)
    coverage.to_csv(OUT / "uplift_category_coverage.csv", index=False)
    bands.drop(columns="units").to_csv(OUT / "uplift_selling_bands.csv", index=False)
    print(f"written, {time.time() - t0:.0f}s", flush=True)
    return {"effects": effects, "check": summary, "position": position, "coverage": coverage, "bands": bands}


def main() -> None:
    out = run()
    pd.set_option("display.width", 220)
    show = out["effects"][out["effects"].kind_of_group.isin(["all", "selling frequency"])]
    print(show[["group", "effect", "uplift_pct", "low_pct", "high_pct", "weeks_with_effect"]].round(1).to_string(index=False))
    print(out["position"][["effect", "uplift_pct", "low_pct", "high_pct", "weeks_with_effect"]].round(1).to_string(index=False))
    print(out["check"].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
