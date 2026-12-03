"""The 'Durkheim stability' scenario: religion in society stays where it is.

Durkheim argued that religion is a permanent feature of social life ("there is something
eternal in religion"). Read as a forecast, the strongest version says the national
shares of the last wave simply carry over to the target year. This module:

1. turns that into numbers with n, SE and 95% CI (sampling error of the last wave);
2. asks what it would take: the within-cohort shift needed for the national figure to
   stand still while older, more religious generations die (with bootstrap SE);
3. scores 'nothing changes' as a forecast on the past (back-test);
4. pools it with the four model scenarios as a fifth, equally weighted, scenario.
"""
import numpy as np
import pandas as pd

from . import config as C
from .forecast import summarise


def _national_with_shift(model, popcoh, target, delta):
    p = model.predict(popcoh["birth_year"].values, target, period="frozen", cohort="plateau")
    eta = np.log(p / (1 - p)) + delta
    return float(np.average(1 / (1 + np.exp(-eta)), weights=popcoh["pop"].values))


def required_shift(model, popcoh, target, goal, lo=-5.0, hi=5.0):
    """Logit shift added to every cohort in `target` needed to hit `goal` (bisection)."""
    for _ in range(60):
        mid = (lo + hi) / 2
        if _national_with_shift(model, popcoh, target, mid) < goal:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def durkheim(fit, fc, draws, wave_table, pop, df, seed=C.SEED):
    rng = np.random.default_rng(seed)
    t = fit.target
    last = int(wave_table["year"].max())
    decades = (t - last) / 10
    popcoh = pop.by_cohort(t, df)
    wt = wave_table[wave_table["year"] == last].set_index("indicator")
    rows, mixed = [], []
    for ind in C.INDICATORS:
        w = wt.loc[ind]
        level, se = w["estimate"], w["se"]
        pooled = fc[(fc["indicator"] == ind) & (fc["scenario"] == "ALL (pooled)")].iloc[0]
        repl = fc[(fc["indicator"] == ind) & (fc["scenario"] == "replacement_plateau")].iloc[0]
        # shift needed to hold the observed level, recomputed in every bootstrap model
        p_shift, b_shift = fit.stat(ind, lambda m: required_shift(m, popcoh, t, level))
        sh = summarise(p_shift / decades, np.array(b_shift) / decades)
        p_gap, b_gap = fit.stat(ind, lambda m: level - _national_with_shift(m, popcoh, t, 0.0))
        gp = summarise(p_gap, b_gap)
        tr_p, tr_b = fit.stat(ind, lambda m: m.coefficients().get("period_trend_per_decade", np.nan))
        tr = summarise(tr_p, tr_b)
        gap_se = np.sqrt(se ** 2 + pooled["se"] ** 2)
        rows.append(dict(
            indicator=ind, n_last_wave=int(w["n"]), n_yes_last_wave=int(w["n_yes"]), n_fit=fit.n(ind),
            source_raw_last_wave=w["source_raw"], cbs_last_wave=w["cbs"],
            durkheim_2036=level, durkheim_se=se, durkheim_ci95_lo=w["ci95_lo"], durkheim_ci95_hi=w["ci95_hi"],
            forecast=pooled["median"], forecast_se=pooled["se"], forecast_ci95_lo=pooled["ci95_lo"],
            forecast_ci95_hi=pooled["ci95_hi"], forecast_lo80=pooled["lo80"], forecast_hi80=pooled["hi80"],
            gap_pts=100 * (level - pooled["median"]), gap_se=100 * gap_se,
            inside_forecast_80=bool(pooled["lo80"] <= level <= pooled["hi80"]),
            inside_forecast_95=bool(pooled["ci95_lo"] <= level <= pooled["ci95_hi"]),
            replacement_only=repl["median"], replacement_only_se=repl["se"],
            needed_within_cohort_gain_pts=100 * gp["point"], needed_gain_se=100 * gp["se"],
            needed_gain_ci95_lo=100 * gp["ci95_lo"], needed_gain_ci95_hi=100 * gp["ci95_hi"],
            needed_trend_logit_per_decade=sh["point"], needed_trend_se=sh["se"],
            needed_trend_ci95_lo=sh["ci95_lo"], needed_trend_ci95_hi=sh["ci95_hi"],
            observed_trend_logit_per_decade=tr["point"], observed_trend_se=tr["se"],
            observed_trend_ci95_lo=tr["ci95_lo"], observed_trend_ci95_hi=tr["ci95_hi"]))
        model_draws = draws.loc[draws["indicator"] == ind, "value"].values
        stab = rng.normal(level, se, size=len(model_draws) // len(C.SCENARIOS))
        mix = np.concatenate([model_draws, stab])
        mixed.append(dict(indicator=ind, n=fit.n(ind),
                          **summarise(np.mean([pooled["point"]] * 4 + [level]), mix)))
    # back-test 'nothing changes' over every available horizon
    bt = []
    W = wave_table.set_index(["year", "indicator"])
    for ind in C.INDICATORS:
        for y0 in sorted(wave_table["year"].unique()):
            if y0 >= last:
                continue
            a, o = W.loc[(y0, ind)], W.loc[(last, ind)]
            bt.append(dict(indicator=ind, from_wave=y0, to_wave=last, years=last - y0,
                           n_from=int(a["n"]), source_raw_from=a["source_raw"], predicted=a["estimate"],
                           predicted_se=a["se"], predicted_ci95_lo=a["ci95_lo"], predicted_ci95_hi=a["ci95_hi"],
                           n_to=int(o["n"]), source_raw_to=o["source_raw"], observed=o["estimate"], observed_se=o["se"],
                           observed_ci95_lo=o["ci95_lo"], observed_ci95_hi=o["ci95_hi"],
                           error_pts=100 * (a["estimate"] - o["estimate"]),
                           error_se=100 * np.sqrt(a["se"] ** 2 + o["se"] ** 2),
                           cbs_from=a["cbs"], cbs_to=o["cbs"]))
    return pd.DataFrame(rows), pd.DataFrame(mixed), pd.DataFrame(bt)
