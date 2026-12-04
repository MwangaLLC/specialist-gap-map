"""1-year-ahead county forecasts of CDC PLACES disease prevalence, with honest backtest vs naive.

Run: python3 forecast.py   (from any directory; paths are relative to this file)
"""
import os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# release order = chronological (2019..2023 data releases); later release wins on duplicates
RELEASES = ["rel_pqpp-u99h.csv", "rel_duw2-7jbt.csv", "rel_h3ej-a9ec.csv",
            "rel_fu4u-a9bh.csv", "rel_swc5-untb.csv"]
DISEASES = ["COPD", "CASTHMA", "CHD", "STROKE", "DIABETES", "CANCER", "DEPRESSION"]
IDENT = ["CSMOKING", "OBESITY", "LPA", "BINGE", "SLEEP", "ACCESS2", "BPHIGH", "HIGHCHOL"]
MEASURES = DISEASES + IDENT
METHODS = ["naive", "trend", "damped", "pooled", "shrunk"]
JUMP_PP = 1.0
MIN_GAIN = 0.02  # must beat naive by >=2% avg MAE


# ---------------------------------------------------------------- 1. panel
def load_panel():
    frames = []
    for rank, f in enumerate(RELEASES):
        d = pd.read_csv(os.path.join(HERE, f), dtype={"locationid": str})
        d = d[["year", "locationid", "measureid", "data_value", "totalpopulation"]].copy()
        raw = d["locationid"].str.strip()
        # county FIPS are 4-5 digits (4 if leading zero was lost); national '59' / 2-digit states are not
        d = d[raw.str.fullmatch(r"\d{4,5}")].copy()
        d["fips"] = d["locationid"].str.strip().str.zfill(5)
        d["rank"] = rank
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d = d[d["measureid"].isin(MEASURES)].dropna(subset=["data_value"])
    d["year"] = d["year"].astype(int)
    pop = d.groupby("fips")["totalpopulation"].max().rename("pop")
    d = (d.sort_values("rank")
           .drop_duplicates(["fips", "measureid", "year"], keep="last"))
    panel = d.pivot_table(index=["measureid", "fips"], columns="year",
                          values="data_value", aggfunc="first")
    return panel, pop, d


def national_means(panel, pop):
    out = {}
    for m in MEASURES:
        p = panel.loc[m]
        w = pop.reindex(p.index)
        row = {}
        for y in p.columns:
            v = p[y].dropna()
            if len(v):
                row[y] = np.average(v, weights=w.loc[v.index])
        out[m] = row
    return pd.DataFrame(out).T.sort_index(axis=1)


# ---------------------------------------------------------------- 2. methods
def ols_slope(years, vals):
    """Row-wise OLS slope with NaNs allowed. years: 1d array, vals: 2d (n, k)."""
    mask = ~np.isnan(vals)
    n = mask.sum(1)
    x = np.where(mask, years[None, :], np.nan)
    xm = np.nanmean(x, 1, keepdims=True)
    ym = np.nanmean(vals, 1, keepdims=True)
    sxx = np.nansum((x - xm) ** 2, 1)
    sxy = np.nansum((x - xm) * (vals - ym), 1)
    slope = np.where((n >= 2) & (sxx > 0), sxy / np.where(sxx > 0, sxx, 1), 0.0)
    return slope, xm[:, 0], ym[:, 0], n


def forecast(p, nat_row, origin, target, pop):
    """p: county x year frame for one measure. Uses only years <= origin."""
    hist = p.loc[:, [c for c in p.columns if c <= origin]]
    hist = hist.dropna(how="all")
    yrs = np.array(hist.columns, dtype=float)
    vals = hist.to_numpy(dtype=float)
    # last observed value/year per county
    idx_last = np.where(~np.isnan(vals), np.arange(vals.shape[1])[None, :], -1).max(1)
    last_val = vals[np.arange(len(vals)), idx_last]
    last_year = yrs[idx_last]
    h = target - last_year
    slope, xm, ym, n = ols_slope(yrs, vals)
    # national series restricted to <= origin
    nat = nat_row[[y for y in nat_row.index if y <= origin]].dropna()
    ny = np.array(nat.index, dtype=float)
    nat_last_change = (nat.iloc[-1] - nat.iloc[-2]) if len(nat) >= 2 else 0.0
    nat_slope = np.polyfit(ny, nat.to_numpy(), 1)[0] if len(nat) >= 2 else 0.0
    trend = np.where(n >= 2, ym + slope * (target - xm), last_val)
    f = pd.DataFrame({
        "last_year": last_year.astype(int), "last_value": last_val,
        "naive": last_val,
        "trend": trend,
        "damped": last_val + 0.5 * slope * h,
        "pooled": last_val + nat_last_change * h,
        "shrunk": last_val + (0.5 * slope + 0.5 * nat_slope) * h,
        "n_hist": n,
    }, index=hist.index)
    return f


# ---------------------------------------------------------------- 3. backtest
def backtest(panel, pop, nat):
    rows = []
    for m in DISEASES:
        p = panel.loc[m]
        years = sorted(p.columns[p.notna().any()])
        for target in years:
            origin = target - 1
            prior = [y for y in years if y <= origin]
            if len(prior) < 2:
                continue
            # national mean for the origin computed from <= origin data only (nat rows are per-year, no leakage)
            f = forecast(p, nat.loc[m], origin, target, pop)
            actual = p[target].reindex(f.index)
            ok = actual.notna()
            f, actual = f[ok], actual[ok]
            w = pop.reindex(f.index).to_numpy()
            for meth in METHODS:
                err = (f[meth] - actual).abs().to_numpy()
                rows.append(dict(measure=m, origin=origin, target=target, method=meth,
                                 n=len(err), mae=err.mean(), wmae=np.average(err, weights=w)))
    bt = pd.DataFrame(rows)
    base = bt[bt.method == "naive"].set_index(["measure", "target"])[["mae", "wmae"]]
    bt = bt.join(base, on=["measure", "target"], rsuffix="_naive")
    bt["impr_pct"] = 100 * (1 - bt.mae / bt.mae_naive)
    bt["wimpr_pct"] = 100 * (1 - bt.wmae / bt.wmae_naive)
    return bt


def choose(bt):
    avg = bt.groupby(["measure", "method"])[["mae", "wmae"]].mean().reset_index()
    picks = {}
    for m, g in avg.groupby("measure"):
        naive = g.loc[g.method == "naive", "mae"].iloc[0]
        best = g.sort_values("mae").iloc[0]
        gain = 1 - best.mae / naive
        picks[m] = (best.method if gain >= MIN_GAIN else "naive", best.method, gain)
    return avg, picks


# ---------------------------------------------------------------- main
def main():
    panel, pop, raw = load_panel()
    nat = national_means(panel, pop)

    print("=== Years present & national pop-weighted mean (%) ===")
    flags = []
    for m in MEASURES:
        r = nat.loc[m].dropna()
        cnt = panel.loc[m].notna().sum()
        print(f"{m:10s} " + "  ".join(f"{y}:{v:5.2f}(n={cnt[y]})" for y, v in r.items()))
        ys = list(r.index)
        p = panel.loc[m]
        for a, b in zip(ys[:-1], ys[1:]):
            d = r[b] - r[a]
            # same change on counties present in both years (guards against coverage changes, e.g. KY/PA absent in 2023)
            both = p[[a, b]].dropna()
            wb = pop.reindex(both.index)
            d_bal = np.average(both[b], weights=wb) - np.average(both[a], weights=wb)
            if abs(d) > JUMP_PP or abs(d_bal) > JUMP_PP:
                flags.append((m, a, b, d, d_bal))
    print("\n=== METHOD-CHANGE flags (|national change| > 1.0 pp) ===")
    for m, a, b, d, db in flags:
        print(f"{m}: {a}->{b} {d:+.2f} pp (balanced counties {db:+.2f})")

    bt = backtest(panel, pop, nat)
    pd.set_option("display.width", 200)
    print("\n=== Backtest (MAE pp, unweighted / pop-weighted; % improvement vs naive) ===")
    print(bt.round(3).to_string(index=False))
    avg, picks = choose(bt)
    print("\n=== Average over origins ===")
    avg = avg.join(avg[avg.method == "naive"].set_index("measure")[["mae", "wmae"]],
                   on="measure", rsuffix="_naive")
    avg["impr_pct"] = 100 * (1 - avg.mae / avg.mae_naive)
    avg["wimpr_pct"] = 100 * (1 - avg.wmae / avg.wmae_naive)
    print(avg.round(3).to_string(index=False))
    print("\n=== Picks ===")
    for m, (pick, best, gain) in picks.items():
        print(f"{m}: chosen={pick} (best={best}, gain vs naive={100*gain:.1f}%)")

    # 2024 forecasts
    out = []
    for m in DISEASES:
        p = panel.loc[m]
        origin = max(p.columns[p.notna().any()])
        f = forecast(p, nat.loc[m], origin, 2024, pop)
        meth = picks[m][0]
        out.append(pd.DataFrame({"fips": f.index, "measure": m, "last_year": f.last_year,
                                 "last_value": f.last_value, "forecast_2024": f[meth].round(2),
                                 "method": meth}))
    fc = pd.concat(out, ignore_index=True)
    # drop defunct FIPS (no data since before 2022: old CT counties replaced by planning regions, AK 02261)
    stale = fc.last_year < 2022
    print("dropping defunct FIPS:", sorted(fc.loc[stale, "fips"].unique()))
    fc = fc[~stale]
    fc.to_csv(os.path.join(HERE, "forecast_2024.csv"), index=False)
    print(f"\nwrote forecast_2024.csv rows={len(fc)}; last_year counts:",
          fc.groupby("last_year").size().to_dict())

    # save artifacts for report
    bt.to_csv(os.path.join(HERE, "backtest_detail.csv"), index=False)
    return nat, flags, bt, avg, picks, fc, panel


if __name__ == "__main__":
    main()
