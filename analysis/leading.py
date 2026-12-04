"""Leading-indicator test: do counties whose risk factors are high relative to their current disease
rate see that disease RISE more over the following years?

Run: python3 leading.py   (paths are relative to this file; reuses forecast.load_panel)

Design
- Outcome: county change in disease prevalence (pp). Windows: 2019->2023 (main), 2019->2021 (train),
  2021->2023 (out-of-time test).
- Predictors at the window START only: own disease level, identifier levels, and the "risk gap"
  (= residual of predicted-from-identifiers minus actual start level; positive = disease LOWER than
  its risk profile predicts). Identifier year = latest available <= start; if none, the earliest in
  [start, 2021]. Only SLEEP is affected (years 2018/2020/2022): 2018 for a 2019 start (no look-ahead;
  using 2020 instead changes CV R^2 by <=0.05), 2020 for 2021, 2022 for the 2023 projection.
  BPHIGH/HIGHCHOL exist in 2019/2021/2023, so they are on time.
- Baselines: zero change; national mean change; RTM (change ~ start level).
- Models: RTM + identifiers; RTM + risk gap (gap regression is refit on training rows only).
- Evaluation: GroupKFold by state (10 folds) on 2019->2023; out-of-time fit 2019->21 -> predict 2021->23.
- Sensitivity: within-state (state fixed effects) = outcome and predictors demeaned by state, so
  state-level CDC method shifts cannot drive the result.
"""
import os
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold

from forecast import load_panel

HERE = os.path.dirname(os.path.abspath(__file__))
DIS = ["DIABETES", "COPD", "CHD", "STROKE", "CANCER"]
IDS = ["CSMOKING", "OBESITY", "LPA", "BINGE", "ACCESS2", "BPHIGH", "HIGHCHOL", "SLEEP"]
MODELS = ["zero", "natmean", "rtm", "rtm+id", "rtm+gap"]


def id_year(avail, start):
    le = [y for y in avail if y <= start]
    if le:
        return max(le)
    later = [y for y in avail if start < y <= 2021]
    return min(later)


def features(panel, start):
    """county x identifier frame at (or nearest allowed to) the start year."""
    cols, used = {}, {}
    for m in IDS:
        p = panel.loc[m]
        avail = sorted(p.columns[p.notna().any()])
        y = id_year(avail, start)
        cols[m], used[m] = p[y], y
    return pd.DataFrame(cols), used


def window(panel, dis, s, e, X):
    p = panel.loc[dis]
    df = X.copy()
    df["start"] = p[s]
    df["dy"] = p[e] - p[s]
    df = df.dropna()
    df["state"] = df.index.str[:2]
    return df


def demean_state(df, cols):
    out = df.copy()
    out[cols] = df[cols] - df.groupby("state")[cols].transform("mean")
    return out


def fit_predict(model, tr, te, nat_change=None):
    """Return predictions for te. Gap regression fitted on tr only."""
    if model == "zero":
        return np.zeros(len(te))
    if model == "natmean":
        return np.full(len(te), tr["dy"].mean() if nat_change is None else nat_change)
    if model == "rtm":
        cols = ["start"]
        Xtr, Xte = tr[cols].to_numpy(), te[cols].to_numpy()
    elif model == "rtm+id":
        cols = ["start"] + IDS
        Xtr, Xte = tr[cols].to_numpy(), te[cols].to_numpy()
    elif model == "rtm+gap":
        g = LinearRegression().fit(tr[IDS], tr["start"])
        gtr = g.predict(tr[IDS]) - tr["start"].to_numpy()   # + = disease lower than risk predicts
        gte = g.predict(te[IDS]) - te["start"].to_numpy()
        Xtr = np.c_[tr["start"].to_numpy(), gtr]
        Xte = np.c_[te["start"].to_numpy(), gte]
    lr = LinearRegression().fit(Xtr, tr["dy"].to_numpy())
    return lr.predict(Xte)


def metrics(y, yhat):
    y, yhat = np.asarray(y), np.asarray(yhat)
    r2 = 1 - ((y - yhat) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    mae = np.abs(y - yhat).mean()
    if np.ptp(yhat) < 1e-12:
        rho, prec = np.nan, np.nan
    else:
        rho = spearmanr(yhat, y).correlation
        k = int(round(0.2 * len(y)))
        top_p = set(np.argsort(-yhat)[:k])
        top_a = set(np.argsort(-y)[:k])
        prec = len(top_p & top_a) / k
    return dict(r2=r2, mae=mae, rho=rho, p20=prec)


def cv_eval(df, within=False):
    d = demean_state(df, ["dy", "start"] + IDS) if within else df
    preds = {m: np.zeros(len(d)) for m in MODELS}
    for tr_i, te_i in GroupKFold(n_splits=10).split(d, groups=d["state"]):
        tr, te = d.iloc[tr_i], d.iloc[te_i]
        for m in MODELS:
            preds[m][te_i] = fit_predict(m, tr, te)
    return {m: metrics(d["dy"], preds[m]) for m in MODELS}


def oot_eval(tr, te, within=False):
    if within:
        tr = demean_state(tr, ["dy", "start"] + IDS)
        te = demean_state(te, ["dy", "start"] + IDS)
    # natmean = mean change in the TRAIN window (what you would actually have known)
    return {m: metrics(te["dy"], fit_predict(m, tr, te)) for m in MODELS}


def main():
    panel, pop, _ = load_panel()
    X19, u19 = features(panel, 2019)
    X21, u21 = features(panel, 2021)
    X23, u23 = features(panel, 2023)
    print("identifier years used: start2019", u19, "\n start2021", u21, "\n start2023", u23)

    rows, coefs, out = [], [], []
    for dis in DIS:
        p = panel.loc[dis]
        s = 2019 if p[2019].notna().any() else 2020
        main_w = window(panel, dis, s, 2023, X19)
        tr_w = window(panel, dis, 2019, 2021, X19)
        te_w = window(panel, dis, 2021, 2023, X21)
        for tag, res in [("cv", cv_eval(main_w)), ("oot", oot_eval(tr_w, te_w)),
                         ("cv_state", cv_eval(main_w, within=True)),
                         ("oot_state", oot_eval(tr_w, te_w, within=True))]:
            for m, r in res.items():
                rows.append(dict(disease=dis, eval=tag, model=m, n=len(main_w if "cv" in tag else te_w), **r))

        # full-data fits on 2019->2023 for interpretation + projection
        for m in ["rtm", "rtm+id"]:
            cols = ["start"] + (IDS if m == "rtm+id" else [])
            Z = main_w[cols]
            Zs = (Z - Z.mean()) / Z.std()
            lr = LinearRegression().fit(Zs, main_w["dy"])
            coefs.append(dict(disease=dis, model=m, **{c: b for c, b in zip(cols, lr.coef_)}))
        print(f"{dis}: start={s}, n main={len(main_w)}, mean change 19->23={main_w.dy.mean():+.2f}, "
              f"19->21={tr_w.dy.mean():+.2f}, 21->23={te_w.dy.mean():+.2f}")

    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(HERE, "leading_results.csv"), index=False)
    pd.set_option("display.width", 220)
    for tag in ["cv", "oot", "cv_state", "oot_state"]:
        print(f"\n=== {tag} ===")
        t = res[res["eval"] == tag].pivot(index="disease", columns="model", values=["r2", "rho", "p20"])
        print(t.round(3).to_string())
        print(res[res["eval"] == tag].pivot(index="disease", columns="model", values="mae").round(3).to_string())
    print("\n=== standardized coefs, full 2019->2023 fit (pp change per 1 SD) ===")
    print(pd.DataFrame(coefs).round(3).to_string(index=False))

    # pick the better of rtm+id / rtm+gap per disease by mean of CV and OOT R^2 (no state effects)
    picks = {}
    for dis in DIS:
        r = res[(res.disease == dis) & res["eval"].isin(["cv", "oot"])]
        sc = r.groupby("model")["r2"].mean()
        picks[dis] = "rtm+id" if sc["rtm+id"] >= sc["rtm+gap"] else "rtm+gap"
    print("\npicks:", picks)

    # projection: fit chosen model on full 2019->2023, apply to 2023 levels
    for dis in DIS:
        tr = window(panel, dis, 2019, 2023, X19)
        te = X23.copy()
        te["start"] = panel.loc[dis][2023]
        te = te.dropna()
        pred = fit_predict(picks[dis], tr, te)
        out.append(pd.DataFrame({"fips": te.index, "disease": dis, "predicted_change_next": np.round(pred, 3)}))
    out = pd.concat(out, ignore_index=True)
    out.to_csv(os.path.join(HERE, "risk_gap_2023.csv"), index=False)
    print("wrote risk_gap_2023.csv rows", len(out))
    print(out.groupby("disease").predicted_change_next.describe().round(3))
    return res, picks


if __name__ == "__main__":
    main()
