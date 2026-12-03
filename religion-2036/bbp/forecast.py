"""Scenario forecasts with bootstrap uncertainty, the back-cast self-test, and sensitivity checks.

Every bootstrap refit is kept, so any quantity derived from the model (scenario
forecasts, coefficients, fitted values, cohort predictions, sensitivity checks)
gets a standard error (SD of the bootstrap draws) and a 95% percentile interval.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import config as C
from .measures import stratified_resample, poststratified_share
from .model import CohortPeriodModel


def house(iso3, ind):
    return C.HOUSE_EFFECTS.get(iso3, {}).get(ind, [])


def summarise(point, draws, prefix=""):
    """point estimate + SE + 95% CI (+ 80% range) from bootstrap draws."""
    v = np.asarray(draws, float)
    v = v[np.isfinite(v)]
    lo80, hi80 = C.INTERVAL
    return {f"{prefix}point": point, f"{prefix}median": np.median(v), f"{prefix}se": np.std(v, ddof=1),
            f"{prefix}ci95_lo": np.percentile(v, 2.5), f"{prefix}ci95_hi": np.percentile(v, 97.5),
            f"{prefix}lo80": np.percentile(v, lo80), f"{prefix}hi80": np.percentile(v, hi80)}


@dataclass
class Fit:
    target: int
    iso3: str
    data: pd.DataFrame
    models: dict
    boot_models: dict = field(default_factory=dict)

    def n(self, ind):
        return int(self.data[ind].notna().sum())

    def waves(self, ind):
        return sorted(self.data.loc[self.data[ind].notna(), "year"].unique())

    def stat(self, ind, fn):
        """Apply fn(model) to the point model and to every bootstrap model."""
        return fn(self.models[ind]), [fn(m) for m in self.boot_models[ind]]


def fit_all(df, iso3, target, fit_waves=None, n_boot=C.N_BOOT, seed=C.SEED, house_effects=True):
    rng = np.random.default_rng(seed)
    d = df if fit_waves is None else df[df["year"].isin(fit_waves)]
    hw = (lambda i: house(iso3, i)) if house_effects else (lambda i: [])
    f = Fit(target, iso3, d, {i: CohortPeriodModel().fit(d, i, hw(i)) for i in C.INDICATORS},
            {i: [] for i in C.INDICATORS})
    for _ in range(n_boot):
        bs = stratified_resample(d, rng)
        for i in C.INDICATORS:
            f.boot_models[i].append(CohortPeriodModel().fit(bs, i, hw(i)))
    return f


def scenario_value(m, popcoh, target, s):
    v = C.SCENARIOS[s]
    return m.national(popcoh, target, period=v["period"], cohort=v["cohort"])


def forecast_table(fit: Fit, pop, wave_table):
    """One row per indicator x scenario (+ pooled), with n, SE, CIs and the latest source figures."""
    popcoh = pop.by_cohort(fit.target, fit.data)
    rows, draws = [], []
    for ind in C.INDICATORS:
        pts, all_draws = {}, []
        for s in C.SCENARIOS:
            p, b = fit.stat(ind, lambda m: scenario_value(m, popcoh, fit.target, s))
            pts[s] = p
            all_draws.append(b)
            draws += [dict(indicator=ind, scenario=s, draw=k, value=x) for k, x in enumerate(b)]
            rows.append(dict(indicator=ind, scenario=s, **summarise(p, b)))
        rows.append(dict(indicator=ind, scenario="ALL (pooled)",
                         **summarise(np.mean(list(pts.values())), np.concatenate(all_draws))))
    out = pd.DataFrame(rows)
    out.insert(0, "target_year", fit.target)
    out["n"] = out["indicator"].map({i: fit.n(i) for i in C.INDICATORS})
    out["fit_waves"] = out["indicator"].map({i: ",".join(map(str, fit.waves(i))) for i in C.INDICATORS})
    # the latest figures from the sources, for reference
    last = wave_table[wave_table["year"] == wave_table["year"].max()].set_index("indicator")
    out["ref_year"] = int(wave_table["year"].max())
    for c, src in [("ref_wvs_source_raw", "source_raw"), ("ref_wvs_estimate", "estimate"), ("ref_cbs", "cbs")]:
        out[c] = out["indicator"].map(last[src])
    return out, pd.DataFrame(draws)


def coefficient_table(fit: Fit):
    rows = []
    for ind in C.INDICATORS:
        p, b = fit.stat(ind, lambda m: m.coefficients())
        B = pd.DataFrame(b)
        for term in p.index:
            v = B[term].values
            rows.append(dict(indicator=ind, term=term, n=fit.n(ind), coef=p[term], se=np.std(v, ddof=1),
                             ci95_lo=np.percentile(v, 2.5), ci95_hi=np.percentile(v, 97.5)))
    return pd.DataFrame(rows)


def in_sample_fit(fit: Fit, pop, wave_table):
    """Model-implied share in each observed wave (house effects included) vs the observed figures."""
    rows = []
    wt = wave_table.set_index(["year", "indicator"])
    for ind in C.INDICATORS:
        for y in fit.waves(ind):
            pc = pop.by_cohort(y, fit.data)
            p, b = fit.stat(ind, lambda m: m.national(pc, y, period="continue", cohort="extrapolate", house=y))
            o = wt.loc[(y, ind)]
            s = summarise(p, b, "fitted_")
            rows.append(dict(indicator=ind, year=y, n=int(o["n"]), n_yes=int(o["n_yes"]), source_raw=o["source_raw"],
                             observed=o["estimate"], observed_se=o["se"], observed_ci95_lo=o["ci95_lo"],
                             observed_ci95_hi=o["ci95_hi"], cbs=o["cbs"], fitted=s["fitted_point"],
                             fitted_se=s["fitted_se"], fitted_ci95_lo=s["fitted_ci95_lo"],
                             fitted_ci95_hi=s["fitted_ci95_hi"]))
    return pd.DataFrame(rows)


def cohort_predictions(fit: Fit, cohorts=None):
    """Predicted share by birth year in the target year (mean of the four scenarios)."""
    t = fit.target
    if cohorts is None:
        cohorts = np.arange(1925, t - C.MIN_AGE + 1)
    by = cohorts + 0.5

    def f(m):
        return np.mean([m.predict(by, t, period=v["period"], cohort=v["cohort"]) for v in C.SCENARIOS.values()], 0)

    rows = []
    for ind in C.INDICATORS:
        p, b = fit.stat(ind, f)
        B = np.vstack(b)
        for j, c in enumerate(cohorts):
            rows.append(dict(indicator=ind, birth_year=int(c), target_year=t, n_fit=fit.n(ind),
                             predicted=p[j], se=B[:, j].std(ddof=1),
                             ci95_lo=np.percentile(B[:, j], 2.5), ci95_hi=np.percentile(B[:, j], 97.5)))
    return pd.DataFrame(rows)


def backcast(df, pop, iso3, wave_table, n_boot=C.N_BOOT, seed=C.SEED):
    """Hide the latest wave, forecast it from the earlier waves, compare with what was observed.

    Benchmarks from the same earlier waves: 'no change' (last observed value) and
    'straight line' (trend through the two most recent earlier waves). Their SEs
    follow from the SEs of the waves they are built from.
    """
    waves = sorted(df["year"].unique())
    hidden, train = waves[-1], waves[:-1]
    fit = fit_all(df, iso3, hidden, fit_waves=train, n_boot=n_boot, seed=seed)
    fc, draws = forecast_table(fit, pop, wave_table)
    wt = wave_table.set_index(["year", "indicator"])
    rows = []
    for ind in C.INDICATORS:
        o, a = wt.loc[(hidden, ind)], wt.loc[(train[-1], ind)]
        b2 = wt.loc[(train[-2], ind)]
        k = (hidden - train[-1]) / (train[-1] - train[-2])
        line = a["estimate"] + (a["estimate"] - b2["estimate"]) * k
        line_se = np.sqrt(((1 + k) * a["se"]) ** 2 + (k * b2["se"]) ** 2)
        p = fc[(fc["indicator"] == ind) & (fc["scenario"] == "ALL (pooled)")].iloc[0]
        err = lambda val, se: (100 * (val - o["estimate"]), 100 * np.sqrt(se ** 2 + o["se"] ** 2))
        me, mse = err(p["median"], p["se"])
        ne, nse = err(a["estimate"], a["se"])
        le, lse = err(line, line_se)
        rows.append(dict(
            indicator=ind, hidden_wave=hidden, trained_on=",".join(map(str, train)), n_train=fit.n(ind),
            n_observed=int(o["n"]), observed_source_raw=o["source_raw"], observed=o["estimate"], observed_se=o["se"],
            observed_ci95_lo=o["ci95_lo"], observed_ci95_hi=o["ci95_hi"], observed_cbs=o["cbs"],
            model=p["median"], model_se=p["se"], model_ci95_lo=p["ci95_lo"], model_ci95_hi=p["ci95_hi"],
            model_lo80=p["lo80"], model_hi80=p["hi80"],
            model_error_pts=me, model_error_se=mse,
            inside_80=bool(p["lo80"] <= o["estimate"] <= p["hi80"]),
            inside_95=bool(p["ci95_lo"] <= o["estimate"] <= p["ci95_hi"]),
            no_change=a["estimate"], no_change_se=a["se"], no_change_error_pts=ne, no_change_error_se=nse,
            straight_line=line, straight_line_se=line_se, straight_line_error_pts=le, straight_line_error_se=lse,
            period_term_used=fit.models[ind].use_period))
    bc = pd.DataFrame(rows)
    fc["observed"] = fc["indicator"].map(bc.set_index("indicator")["observed"])
    fc["observed_se"] = fc["indicator"].map(bc.set_index("indicator")["observed_se"])
    fc["error_pts"] = 100 * (fc["median"] - fc["observed"])
    fc["error_se"] = 100 * np.sqrt(fc["se"] ** 2 + fc["observed_se"] ** 2)
    return bc, fc


def sensitivity(fit: Fit, df, pop, wave_table, n_boot=C.N_BOOT, seed=C.SEED):
    """Headline vs (a) today's age structure, (b) no wave-specific measurement correction."""
    t = fit.target
    last = int(wave_table["year"].max())
    rows = []

    def pooled(f, ind, pc):
        p, b = f.stat(ind, lambda m: np.mean([scenario_value(m, pc, t, s) for s in C.SCENARIOS]))
        return summarise(p, b)

    pc_t = pop.by_cohort(t, df)
    pc_now = pop.by_cohort(last, df).assign(birth_year=lambda x: x["birth_year"] + (t - last))
    for ind in C.INDICATORS:
        rows.append(dict(check="headline (projected age structure)", indicator=ind, n=fit.n(ind),
                         **pooled(fit, ind, pc_t)))
        rows.append(dict(check=f"age structure held at {last}", indicator=ind, n=fit.n(ind),
                         **pooled(fit, ind, pc_now)))
    if C.HOUSE_EFFECTS.get(fit.iso3):
        nf = fit_all(df, fit.iso3, t, n_boot=n_boot, seed=seed, house_effects=False)
        for ind in C.HOUSE_EFFECTS[fit.iso3]:
            rows.append(dict(check="no measurement correction", indicator=ind, n=nf.n(ind),
                             **pooled(nf, ind, pc_t)))
    out = pd.DataFrame(rows)
    out["ref_year"] = last
    w = wave_table[wave_table["year"] == last].set_index("indicator")
    out["ref_wvs_source_raw"] = out["indicator"].map(w["source_raw"])
    out["ref_wvs_estimate"] = out["indicator"].map(w["estimate"])
    out["ref_cbs"] = out["indicator"].map(w["cbs"])
    return out
