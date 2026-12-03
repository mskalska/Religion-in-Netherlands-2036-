"""Validation of the method on past waves.

Three checks:

1. source_check      every source number (n, n_yes) recomputed straight from the .sav
                     with independent code, plus an independent re-implementation of the
                     age post-stratification; the population file is checked against
                     CBS's published 5-year totals.
2. leave_one_wave_out  each wave is hidden in turn and predicted from the others
                     (forward = forecasting the newest wave, backward = the oldest,
                     interpolation = a middle wave). Scored nationally and per birth
                     cohort, against two naive benchmarks.
3. the same leave-one-wave-out run on other European countries in the file, to see
                     whether the method's intervals are honest in general.

Every result row carries n, the source figure, estimate, SE and 95% CI.
"""
import numpy as np
import pandas as pd
import pyreadstat

from . import config as C, measures
from .forecast import house, summarise
from .model import CohortPeriodModel


# ---------------------------------------------------------------- 1. source check
CBS_BANDS = {  # CBS StatLine 7461BEV / 86245NED: population by 5-year age band (lower bound)
    2006: {20: 964744, 25: 991875, 30: 1124946, 35: 1308275, 40: 1314697, 45: 1218156, 50: 1119525,
           55: 1147612, 60: 838295, 65: 695946, 70: 579264, 75: 468233, 80: 336415, 85: 171369, 90: 64398},
    2012: {20: 1049537, 25: 1011311, 30: 1009259, 35: 1071786, 40: 1288553, 45: 1297305, 50: 1216443,
           55: 1104542, 60: 1070490, 65: 874056, 70: 649753, 75: 506544, 80: 368582, 85: 215887, 90: 82293},
    2022: {20: 1132885, 25: 1134506, 30: 1148479, 35: 1071971, 40: 1044047, 45: 1088454, 50: 1283070,
           55: 1265493, 60: 1158497, 65: 1017316, 70: 941425, 75: 713605, 80: 457540, 85: 262018, 90: 106740},
    2036: {20: 1096761, 25: 1199765, 30: 1293870, 35: 1292470, 40: 1254128, 45: 1194884, 50: 1091715,
           55: 1038764, 60: 1090165, 65: 1183545, 70: 1103344, 75: 919739, 80: 699103, 85: 494147, 90: 175929},
}


def source_check(sav_path, iso3, wave_table, df, pop):
    """Recompute n, n_yes and the post-stratified share with code independent of the pipeline."""
    raw, _ = pyreadstat.read_sav(sav_path, usecols=["COUNTRY_ALPHA", "S020", "X002", "X003", "S017",
                                                     "F063", "F025", "F028"])
    raw = raw[raw["COUNTRY_ALPHA"] == iso3]
    age = raw["X003"].where(raw["X003"] > 0, raw["S020"] - raw["X002"])
    raw = raw[(age >= C.MIN_AGE) & ((raw["X002"] > 1850) | (raw["X003"] > 0))]
    rules = {"believe": ("F063", lambda x: x >= 1, lambda x: x >= 6),
             "belong": ("F025", lambda x: x >= 0, lambda x: x >= 1),
             "practice": ("F028", lambda x: x >= 1, lambda x: x <= 3)}
    rows = []
    for r in wave_table.itertuples():
        var, valid, yes = rules[r.indicator]
        sub = raw[raw["S020"] == r.year]
        x = sub[var]
        n, n_yes = int(valid(x).sum()), int((valid(x) & yes(x)).sum())
        # independent post-stratification: explicit loop over age groups
        d = df[(df["year"] == r.year) & df[r.indicator].notna()]
        p_age = pop.by_age(r.year, df)
        num = den = 0.0
        for lo, hi in zip(C.AGE_GROUPS[:-1], C.AGE_GROUPS[1:]):
            g = d[(d["age"] >= lo) & (d["age"] < hi)]
            P = float(p_age[(p_age.index >= lo) & (p_age.index < hi)].sum())
            if len(g) and P > 0:
                num += P * float((g[r.indicator] * g["weight"]).sum() / g["weight"].sum())
                den += P
        ps = num / den if den else np.nan
        rows.append(dict(year=r.year, indicator=r.indicator, var=var,
                         n_pipeline=r.n, n_recomputed=n, n_yes_pipeline=r.n_yes, n_yes_recomputed=n_yes,
                         source_raw_pipeline=r.source_raw, source_raw_recomputed=n_yes / n if n else np.nan,
                         estimate_pipeline=r.estimate, estimate_recomputed=ps,
                         se=r.se, ci95_lo=r.ci95_lo, ci95_hi=r.ci95_hi,
                         match=bool(n == r.n and n_yes == r.n_yes and
                                    (np.isnan(ps) or abs(ps - r.estimate) < 1e-9))))
    return pd.DataFrame(rows)


def population_check(pop):
    rows = []
    for y, bands in CBS_BANDS.items():
        if y not in pop.years():
            continue
        t = pop.table[y]
        for lo, cbs in bands.items():
            mine = int(t.loc[lo:lo + 4].sum())
            rows.append(dict(year=y, ages=f"{lo}-{lo + 4}", cbs_published=cbs, file_sum=mine,
                             difference=mine - cbs, match=abs(mine - cbs) <= (3 if y == 2036 else 0)))
    return pd.DataFrame(rows)


# ---------------------------------------------------------- 2./3. leave-one-wave-out
def _naive(wt_ind, train, h):
    """No change (nearest training wave) and straight line through the two nearest training waves."""
    tr = sorted(train, key=lambda w: (abs(w - h), w))
    a = wt_ind.loc[tr[0]]
    y1, y2 = sorted(tr[:2])
    b1, b2 = wt_ind.loc[y1], wt_ind.loc[y2]
    t = (h - y1) / (y2 - y1)
    line = b1["estimate"] + (b2["estimate"] - b1["estimate"]) * t
    line_se = np.sqrt(((1 - t) * b1["se"]) ** 2 + (t * b2["se"]) ** 2)
    return (a["estimate"], a["se"], int(tr[0])), (line, line_se, f"{y1}+{y2}")


def leave_one_wave_out(df, pop, iso3, wave_table, n_boot=200, seed=C.SEED):
    rng = np.random.default_rng(seed)
    nat, coh = [], []
    for ind in C.INDICATORS:
        W = [int(w) for w in wave_table.loc[(wave_table["indicator"] == ind) & (wave_table["n"] > 0), "year"]]
        if len(W) < 3:
            continue
        wt_ind = wave_table[wave_table["indicator"] == ind].set_index("year")
        for h in W:
            train = [w for w in W if w != h]
            position = "forward" if h == max(W) else "backward" if h == min(W) else "interpolation"
            d = df[df["year"].isin(train) & df[ind].notna()]
            hw = [w for w in house(iso3, ind) if w in train]
            models = [CohortPeriodModel().fit(d, ind, hw)]
            for _ in range(n_boot):
                models.append(CohortPeriodModel().fit(measures.stratified_resample(d, rng), ind, hw))
            popcoh = pop.by_cohort(h, df)
            target = df[(df["year"] == h) & df[ind].notna()]
            tcoh = pd.cut(target["birth_year"], C.COHORT_BINS, right=False, labels=C.COHORT_LABELS)

            def preds(m):
                nat_ = np.mean([m.national(popcoh, h, period=v["period"], cohort=v["cohort"])
                                for v in C.SCENARIOS.values()])
                p = np.mean([m.predict(target["birth_year"].values, h, period=v["period"], cohort=v["cohort"])
                             for v in C.SCENARIOS.values()], 0)
                by_c = pd.Series(p * target["weight"].values).groupby(tcoh.values, observed=True).sum() / \
                    pd.Series(target["weight"].values).groupby(tcoh.values, observed=True).sum()
                return nat_, by_c

            P = [preds(m) for m in models]
            s = summarise(P[0][0], [x[0] for x in P[1:]])
            o = wt_ind.loc[h]
            (nc, nc_se, nc_w), (ln, ln_se, ln_w) = _naive(wt_ind, train, h)
            err_se = np.sqrt(s["se"] ** 2 + o["se"] ** 2)
            nat.append(dict(
                country=iso3, indicator=ind, hidden_wave=h, position=position, trained_on=",".join(map(str, train)),
                n_train=len(d), n_hidden=int(o["n"]), n_yes_hidden=int(o["n_yes"]), source_raw=o["source_raw"],
                cbs=o.get("cbs", np.nan), observed=o["estimate"], observed_se=o["se"],
                observed_ci95_lo=o["ci95_lo"], observed_ci95_hi=o["ci95_hi"],
                predicted=s["median"], predicted_se=s["se"], predicted_ci95_lo=s["ci95_lo"],
                predicted_ci95_hi=s["ci95_hi"], predicted_lo80=s["lo80"], predicted_hi80=s["hi80"],
                error_pts=100 * (s["median"] - o["estimate"]), error_se=100 * err_se,
                z=(s["median"] - o["estimate"]) / err_se,
                inside_80=bool(s["lo80"] <= o["estimate"] <= s["hi80"]),
                inside_95=bool(s["ci95_lo"] <= o["estimate"] <= s["ci95_hi"]),
                no_change=nc, no_change_se=nc_se, no_change_from=nc_w,
                no_change_error_pts=100 * (nc - o["estimate"]),
                no_change_error_se=100 * np.sqrt(nc_se ** 2 + o["se"] ** 2),
                straight_line=ln, straight_line_se=ln_se, straight_line_from=ln_w,
                straight_line_error_pts=100 * (ln - o["estimate"]),
                straight_line_error_se=100 * np.sqrt(ln_se ** 2 + o["se"] ** 2),
                period_term_used=models[0].use_period))
            # cohort level
            B = pd.concat([x[1] for x in P[1:]], axis=1)
            for c in P[0][1].index:
                g = target[tcoh.values == c]
                cnt = measures.counts(g[ind], g["weight"])
                if cnt["n"] < 30:
                    continue
                b = B.loc[c].values
                pse = np.std(b, ddof=1)
                ese = np.sqrt(pse ** 2 + cnt["se"] ** 2)
                coh.append(dict(
                    country=iso3, indicator=ind, hidden_wave=h, position=position, cohort=c,
                    n=cnt["n"], n_yes=cnt["n_yes"], source_raw=cnt["source_raw"], observed=cnt["estimate"],
                    observed_se=cnt["se"], observed_ci95_lo=cnt["ci95_lo"], observed_ci95_hi=cnt["ci95_hi"],
                    predicted=P[0][1][c], predicted_se=pse, predicted_ci95_lo=np.percentile(b, 2.5),
                    predicted_ci95_hi=np.percentile(b, 97.5),
                    error_pts=100 * (P[0][1][c] - cnt["estimate"]), error_se=100 * ese,
                    z=(P[0][1][c] - cnt["estimate"]) / ese))
    return pd.DataFrame(nat), pd.DataFrame(coh)


# ------------------------------------------------------------------- summaries
def _boot_mean_ci(x, rng, n=2000):
    x = np.asarray(x, float)
    if len(x) < 2:
        return np.nan, np.nan, np.nan
    b = [rng.choice(x, len(x)).mean() for _ in range(n)]
    return np.std(b, ddof=1), np.percentile(b, 2.5), np.percentile(b, 97.5)


def summarise_tests(nat: pd.DataFrame, by, seed=C.SEED):
    """Accuracy and calibration per group. Means over tests get a bootstrap SE and 95% CI."""
    rng = np.random.default_rng(seed)
    rows = []
    for key, g in nat.groupby(by) if by else [("all", nat)]:
        r = dict(group=key if not isinstance(key, tuple) else " / ".join(map(str, key)), n_tests=len(g),
                 n_respondents_hidden=int(g["n_hidden"].sum()))
        for name, col in [("model", "error_pts"), ("no_change", "no_change_error_pts"),
                          ("straight_line", "straight_line_error_pts")]:
            ae = g[col].abs()
            se, lo, hi = _boot_mean_ci(ae, rng)
            r.update({f"mae_{name}": ae.mean(), f"mae_{name}_se": se, f"mae_{name}_ci95_lo": lo,
                      f"mae_{name}_ci95_hi": hi})
        se, lo, hi = _boot_mean_ci(g["error_pts"], rng)
        r.update(bias_model=g["error_pts"].mean(), bias_model_se=se, bias_ci95_lo=lo, bias_ci95_hi=hi)
        for k in ["inside_80", "inside_95"]:
            p = g[k].mean()
            se = np.sqrt(p * (1 - p) / len(g))
            r.update({f"share_{k}": p, f"share_{k}_se": se,
                      f"share_{k}_ci95_lo": max(0, p - 1.96 * se), f"share_{k}_ci95_hi": min(1, p + 1.96 * se)})
        p = (g["z"].abs() <= 1.96).mean()
        r["share_abs_z_le_1.96"] = p
        r["model_beats_no_change"] = (g["error_pts"].abs() < g["no_change_error_pts"].abs()).mean()
        r["model_beats_straight_line"] = (g["error_pts"].abs() < g["straight_line_error_pts"].abs()).mean()
        rows.append(r)
    return pd.DataFrame(rows)


# ------------------------------------------------------------- calibration
def _logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1 - p))


def _inv(x):
    return 1 / (1 + np.exp(-x))


def add_horizon(nat):
    nat = nat.copy()
    nat["horizon_years"] = [min(abs(r.hidden_wave - int(t)) for t in str(r.trained_on).split(","))
                            for r in nat.itertuples()]
    nat["error_logit"] = _logit(nat["predicted"]) - _logit(nat["observed"])
    nat["error_logit_per_sqrt_year"] = nat["error_logit"].abs() / np.sqrt(nat["horizon_years"])
    return nat


def calibration(nat, levels=(0.8, 0.95)):
    """Empirical forecast-error scale from forward tests: |logit error| / sqrt(horizon).

    Returns the quantiles that turn a point forecast into an interval with the stated
    coverage, and checks them by leave-one-country-out cross-validation.
    """
    f = add_horizon(nat[nat["position"] == "forward"])
    r = f["error_logit_per_sqrt_year"]
    q = {lv: float(np.quantile(r, lv)) for lv in levels}
    rows = []
    for lv in levels:
        hits = []
        for c in f["country"].unique():
            qc = np.quantile(f.loc[f["country"] != c, "error_logit_per_sqrt_year"], lv)
            g = f[f["country"] == c]
            hits += list(g["error_logit"].abs() <= qc * np.sqrt(g["horizon_years"]))
        p = float(np.mean(hits))
        se = np.sqrt(p * (1 - p) / len(hits))
        rows.append(dict(nominal=lv, q_logit_per_sqrt_year=q[lv], n_tests=len(f), n_countries=f["country"].nunique(),
                         cv_coverage=p, cv_coverage_se=se, cv_coverage_ci95_lo=max(0, p - 1.96 * se),
                         cv_coverage_ci95_hi=min(1, p + 1.96 * se),
                         uncalibrated_coverage=float(f["inside_80" if lv == 0.8 else "inside_95"].mean())))
    return q, pd.DataFrame(rows), f


def calibrated_interval(median, horizon, q):
    w = q * np.sqrt(horizon)
    return _inv(_logit(median) - w), _inv(_logit(median) + w)


# ------------------------------------------------------------- data quality
def missing_bounds(sav_path, iso3, wave_table):
    """How much could missing answers move each figure? Unweighted worst-case bounds:
    all missing = 'no' (lower) vs all missing = 'yes' (upper), next to the observed figures."""
    raw, meta = pyreadstat.read_sav(sav_path, usecols=["COUNTRY_ALPHA", "S020", "X002", "X003",
                                                       "F063", "F025", "F028"], user_missing=True)
    raw = raw[raw["COUNTRY_ALPHA"] == iso3]
    age = raw["X003"].where(raw["X003"] > 0, raw["S020"] - raw["X002"])
    raw = raw[age >= C.MIN_AGE]
    yes = {"believe": ("F063", lambda x: x >= 6), "belong": ("F025", lambda x: x >= 1),
           "practice": ("F028", lambda x: (x >= 1) & (x <= 3))}
    rows = []
    for (y, ind), r in wave_table.set_index(["year", "indicator"]).iterrows():
        var, f = yes[ind]
        x = raw.loc[raw["S020"] == y, var]
        N = len(x)
        miss = int((x < 0).sum())
        dk = int(x.isin([-1]).sum())
        ny = int(f(x).sum())
        rows.append(dict(year=y, indicator=ind, n_adults=N, n_valid=int(r["n"]), n_missing=miss,
                         share_missing=miss / N, of_which_dont_know=dk, source_raw=r["source_raw"],
                         estimate=r["estimate"], se=r["se"], ci95_lo=r["ci95_lo"], ci95_hi=r["ci95_hi"],
                         cbs=r["cbs"], bound_lo=ny / N, bound_hi=(ny + miss) / N))
    return pd.DataFrame(rows)
