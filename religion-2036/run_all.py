"""Run the whole pipeline: measures -> model -> forecast -> back-cast -> Durkheim -> figures -> RESULTS.md.

Usage:
    python run_all.py --sav path/to/Trends_VS_1981_2022_Spss_v4_1.sav --country NLD \
        --population data/population_NLD.csv --benchmarks data/benchmarks_NLD.csv \
        --target 2036 --out outputs

Every table (CSV and RESULTS.md) reports n, the figure exactly as in the source
(WVS unweighted share; CBS official figure where one exists), the estimate, its SE
and its 95% confidence interval.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from bbp import config as C, data, measures, plots
from bbp import forecast as F
from bbp import stability as S
from bbp.population import Population

LAB = {i: C.INDICATORS[i]["label"] for i in C.INDICATORS}


def p1(x):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.1f}%"


def se1(x):
    return "–" if x is None or np.isnan(x) else f"{100 * x:.1f}"


def ci(lo, hi):
    return "–" if np.isnan(lo) else f"{100 * lo:.1f}–{100 * hi:.1f}%"


def md(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sav", required=True)
    ap.add_argument("--country", default="NLD")
    ap.add_argument("--population", default=None)
    ap.add_argument("--benchmarks", default=None)
    ap.add_argument("--target", type=int, default=2036)
    ap.add_argument("--boot", type=int, default=C.N_BOOT)
    ap.add_argument("--out", default="outputs")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "figures").mkdir(parents=True, exist_ok=True)

    df = data.load_country(a.sav, a.country)
    pop = Population(a.population)
    bm = pd.read_csv(a.benchmarks, comment="#") if a.benchmarks else None
    waves = sorted(df["year"].unique())
    last = waves[-1]
    print(f"{a.country}: {len(df)} adult respondents in waves {waves}")
    if len(waves) < 3:
        raise SystemExit("Need at least three waves (two to fit + one to back-cast).")

    # 1. Measures by wave and cohort
    wt = measures.by_wave(df, pop, n_boot=a.boot, benchmarks=bm)
    ct = measures.by_cohort(df)
    dm = measures.denomination_mix(df) if "denomination" in df else None
    wt.to_csv(out / "wave_estimates.csv", index=False)
    ct.to_csv(out / "cohort_estimates.csv", index=False)
    if dm is not None:
        dm.to_csv(out / "denomination_mix_latest_wave.csv", index=False)

    # 2. Model and forecast
    fit = F.fit_all(df, a.country, a.target, n_boot=a.boot)
    fc, draws = F.forecast_table(fit, pop, wt)
    fc.to_csv(out / f"forecast_{a.target}.csv", index=False)
    draws.to_csv(out / f"forecast_{a.target}_draws.csv.gz", index=False)
    coefs = F.coefficient_table(fit)
    coefs.to_csv(out / "model_coefficients.csv", index=False)
    isf = F.in_sample_fit(fit, pop, wt)
    isf.to_csv(out / "in_sample_fit.csv", index=False)
    cp = F.cohort_predictions(fit)
    cp["cohort"] = pd.cut(cp["birth_year"], C.COHORT_BINS, right=False, labels=C.COHORT_LABELS).astype(str)
    obs = ct[ct["year"] == last][["cohort", "indicator", "n", "n_yes", "source_raw", "share", "se", "ci95_lo", "ci95_hi"]]
    obs = obs.astype({"cohort": str}).rename(columns=lambda c: c if c in ("cohort", "indicator") else f"observed_{last}_{c}")
    cp = cp.merge(obs, on=["cohort", "indicator"], how="left")
    unseen = cp["birth_year"] > df.loc[df["year"] == last, "birth_year"].max()
    cp.loc[unseen, "cohort"] = "not yet surveyed"
    cp.loc[unseen, [c for c in cp.columns if c.startswith(f"observed_{last}_")]] = np.nan
    cp.to_csv(out / f"cohort_predictions_{a.target}.csv", index=False)

    # 3. Durkheim stability
    dk, dk_mix, dk_bt = S.durkheim(fit, fc, draws, wt, pop, df)
    dk.to_csv(out / "durkheim_comparison.csv", index=False)
    lw = wt[wt["year"] == last].set_index("indicator")
    dk_mix["ref_year"] = last
    for c, src in [("ref_wvs_source_raw", "source_raw"), ("ref_wvs_estimate", "estimate"), ("ref_cbs", "cbs")]:
        dk_mix[c] = dk_mix["indicator"].map(lw[src])
    dk_mix.to_csv(out / "durkheim_five_scenario_pool.csv", index=False)
    dk_bt.to_csv(out / "durkheim_backtest.csv", index=False)

    # 4. Back-cast (hide last wave)
    bc, bc_scen = F.backcast(df, pop, a.country, wt, n_boot=a.boot)
    bc.to_csv(out / "backcast.csv", index=False)
    bc_scen.to_csv(out / "backcast_by_scenario.csv", index=False)

    # 5. Sensitivity
    sens = F.sensitivity(fit, df, pop, wt, n_boot=a.boot)
    sens.to_csv(out / "sensitivity.csv", index=False)

    # 6. Figures
    plots.cohort_chart(ct, out / "figures" / "cohort_by_wave.png", a.country)
    plots.forecast_chart(wt, fc, out / "figures" / f"forecast_{a.target}.png", a.country, bm)
    plots.backcast_chart(bc, out / "figures" / "backcast.png", a.country)
    plots.durkheim_chart(dk, fc, dk_mix, out / "figures" / "durkheim_vs_forecast.png", a.country, a.target)

    # 7. RESULTS.md
    L = [f"# Results: {a.country}, forecast for {a.target}", "",
         "Conventions for every table: **n** = respondents with a valid answer; **source** = the figure "
         "exactly as in the source (WVS: unweighted share of 'yes' in the file; CBS: official statistic); "
         "CBS publishes no comparable belief-in-God series, so believing has no CBS column value; **estimate** = figure used in the analysis; **SE** in percentage points; **95% CI** from 500 "
         "bootstrap resamples (or the normal approximation where stated). Forecasts also show the 80% range "
         "used as the headline.", ""]

    L += ["## 1. Observed by wave", "",
          "Estimate = WVS post-stratified to the CBS adult age structure. 'WVS weighted' uses the file's own "
          "weight S017 (all 1 in 2012 and 2022).", ""]
    L += md(["Wave", "Dimension", "n", "n yes", "Source: WVS raw", "WVS weighted", "Estimate", "SE", "95% CI",
             "Source: CBS"],
            [[r.year, LAB[r.indicator], r.n, r.n_yes, p1(r.source_raw), p1(r.source_weighted), p1(r.estimate),
              se1(r.se), ci(r.ci95_lo, r.ci95_hi), p1(r.cbs)] for r in wt.itertuples()])

    L += [f"## 2. Forecast for {a.target}", "",
          f"n = respondents used to fit the model (all waves). Reference columns repeat the latest source figures ({last}).", ""]
    L += md(["Dimension", "Scenario", "n", "Point", "Median", "SE", "95% CI", "80% range",
             f"WVS raw {last}", f"WVS est. {last}", f"CBS {last}"],
            [[LAB[r.indicator], C.SCENARIOS[r.scenario]["label"] if r.scenario in C.SCENARIOS else "**All four pooled (headline)**",
              r.n, p1(r.point), p1(r.median), se1(r.se), ci(r.ci95_lo, r.ci95_hi), ci(r.lo80, r.hi80),
              p1(r.ref_wvs_source_raw), p1(r.ref_wvs_estimate), p1(r.ref_cbs)] for r in fc.itertuples()])

    L += [f"## 3. Durkheim stability: what if nothing changes by {a.target}?", "",
          f"Durkheim value = the {last} estimate carried forward; its SE/CI are the {last} sampling error.", ""]
    L += md(["Dimension", f"n ({last})", f"Source: WVS raw {last}", f"Source: CBS {last}", "Durkheim", "SE", "95% CI",
             "Model forecast", "SE", "95% CI", "80% range", "Gap (pts)", "Gap SE", "Inside 80% range?", "Inside 95% CI?"],
            [[LAB[r.indicator], r.n_last_wave, p1(r.source_raw_last_wave), p1(r.cbs_last_wave), p1(r.durkheim_2036),
              se1(r.durkheim_se), ci(r.durkheim_ci95_lo, r.durkheim_ci95_hi), p1(r.forecast), se1(r.forecast_se),
              ci(r.forecast_ci95_lo, r.forecast_ci95_hi), ci(r.forecast_lo80, r.forecast_hi80), f"{r.gap_pts:+.1f}",
              f"{r.gap_se:.1f}", "yes" if r.inside_forecast_80 else "no", "yes" if r.inside_forecast_95 else "no"] for r in dk.itertuples()])
    L += ["### What stability would require", "",
          "Gain = points each generation would have to add, versus its own 2022 level, to hold the national figure. "
          "Trend = within-cohort change in logit units per decade (needed vs observed 2006–2022).", ""]
    L += md(["Dimension", "n (fit)", "Gain needed (pts)", "SE", "95% CI", "Trend needed", "SE", "95% CI",
             "Trend observed", "SE", "95% CI"],
            [[LAB[r.indicator], r.n_fit, f"{r.needed_within_cohort_gain_pts:+.1f}", f"{r.needed_gain_se:.1f}",
              f"{r.needed_gain_ci95_lo:+.1f} to {r.needed_gain_ci95_hi:+.1f}",
              f"{r.needed_trend_logit_per_decade:+.2f}", f"{r.needed_trend_se:.2f}",
              f"{r.needed_trend_ci95_lo:+.2f} to {r.needed_trend_ci95_hi:+.2f}",
              f"{r.observed_trend_logit_per_decade:+.2f}", f"{r.observed_trend_se:.2f}",
              f"{r.observed_trend_ci95_lo:+.2f} to {r.observed_trend_ci95_hi:+.2f}"] for r in dk.itertuples()])
    L += ["### Five scenarios pooled (Durkheim given equal weight)", ""]
    L += md(["Dimension", "n", "Median", "SE", "95% CI", "80% range", f"WVS raw {last}", f"CBS {last}"],
            [[LAB[r.indicator], r.n, p1(r.median), se1(r.se), ci(r.ci95_lo, r.ci95_hi), ci(r.lo80, r.hi80),
              p1(wt.query("year == @last and indicator == @r.indicator").source_raw.iloc[0]),
              p1(wt.query("year == @last and indicator == @r.indicator").cbs.iloc[0])] for r in dk_mix.itertuples()])
    L += ["### Back-test of 'nothing changes'", ""]
    L += md(["Dimension", "From", "n", "Source raw", "Predicted", "SE", "95% CI", "To", "n", "Source raw",
             "Observed", "SE", "95% CI", "Error (pts)", "Error SE", "CBS from → to"],
            [[LAB[r.indicator], r.from_wave, r.n_from, p1(r.source_raw_from), p1(r.predicted), se1(r.predicted_se),
              ci(r.predicted_ci95_lo, r.predicted_ci95_hi), r.to_wave, r.n_to, p1(r.source_raw_to), p1(r.observed),
              se1(r.observed_se), ci(r.observed_ci95_lo, r.observed_ci95_hi), f"{r.error_pts:+.1f}",
              f"{r.error_se:.1f}", f"{p1(r.cbs_from)} → {p1(r.cbs_to)}"] for r in dk_bt.itertuples()])

    L += [f"## 4. Back-cast: predict {last} from {', '.join(map(str, waves[:-1]))}", ""]
    L += md(["Dimension", "n (train)", f"n ({last})", "Source: WVS raw", "Source: CBS", "Observed", "SE", "95% CI",
             "Model", "SE", "95% CI", "80% range", "Model error", "No change (SE)", "Error", "Straight line (SE)", "Error"],
            [[LAB[r.indicator], r.n_train, r.n_observed, p1(r.observed_source_raw), p1(r.observed_cbs), p1(r.observed),
              se1(r.observed_se), ci(r.observed_ci95_lo, r.observed_ci95_hi), p1(r.model), se1(r.model_se),
              ci(r.model_ci95_lo, r.model_ci95_hi), ci(r.model_lo80, r.model_hi80),
              f"{r.model_error_pts:+.1f} ± {1.96 * r.model_error_se:.1f}",
              f"{p1(r.no_change)} ({se1(r.no_change_se)})", f"{r.no_change_error_pts:+.1f} ± {1.96 * r.no_change_error_se:.1f}",
              f"{p1(r.straight_line)} ({se1(r.straight_line_se)})",
              f"{r.straight_line_error_pts:+.1f} ± {1.96 * r.straight_line_error_se:.1f}"] for r in bc.itertuples()])
    L += ["Errors are in points, ± 1.96 SE (combining forecast and observed uncertainty).", "",
          "### Back-cast by scenario", ""]
    L += md(["Dimension", "Scenario", "n (train)", "Predicted", "SE", "95% CI", "Observed", "Obs. SE", "Error (pts)", "Error SE"],
            [[LAB[r.indicator], C.SCENARIOS.get(r.scenario, {}).get("label", "All four pooled"), r.n, p1(r.median),
              se1(r.se), ci(r.ci95_lo, r.ci95_hi), p1(r.observed), se1(r.observed_se), f"{r.error_pts:+.1f}",
              f"{r.error_se:.1f}"] for r in bc_scen.itertuples()])

    L += ["## 5. Sensitivity (mean of the four scenarios)", ""]
    L += md(["Check", "Dimension", "n", "Point", "SE", "95% CI", f"WVS raw {last}", f"WVS est. {last}", f"CBS {last}"],
            [[r.check, LAB[r.indicator], r.n, p1(r.point), se1(r.se), ci(r.ci95_lo, r.ci95_hi),
              p1(r.ref_wvs_source_raw), p1(r.ref_wvs_estimate), p1(r.ref_cbs)] for r in sens.itertuples()])

    L += ["## 6. In-sample fit", ""]
    L += md(["Dimension", "Wave", "n", "Source: WVS raw", "Source: CBS", "Observed", "SE", "95% CI", "Fitted", "SE", "95% CI"],
            [[LAB[r.indicator], r.year, r.n, p1(r.source_raw), p1(r.cbs), p1(r.observed), se1(r.observed_se),
              ci(r.observed_ci95_lo, r.observed_ci95_hi), p1(r.fitted), se1(r.fitted_se),
              ci(r.fitted_ci95_lo, r.fitted_ci95_hi)] for r in isf.itertuples()])

    L += ["## 7. Model coefficients (logit scale)", "",
          "Coefficients are model quantities with no counterpart in the sources; the observed figures they reproduce are in section 6.", ""]
    L += md(["Dimension", "Term", "n", "Coefficient", "SE", "95% CI"],
            [[LAB[r.indicator], r.term, r.n, f"{r.coef:+.3f}", f"{r.se:.3f}", f"{r.ci95_lo:+.3f} to {r.ci95_hi:+.3f}"]
             for r in coefs.itertuples()])

    L += [f"## 8. Predicted {a.target} share by birth year vs the observed {last} cohort", "",
          f"Source = observed {last} share (WVS raw) for the birth decade containing that year; SE/CI for observed use the normal approximation.", ""]
    sel = cp[cp["birth_year"].isin([1935, 1945, 1955, 1965, 1975, 1985, 1995, 2002, 2010, 2017])]
    o = lambda r, c: getattr(r, f"observed_{last}_{c}")
    rows = [[LAB[r.indicator], r.birth_year, r.n_fit, p1(r.predicted), se1(r.se), ci(r.ci95_lo, r.ci95_hi), r.cohort,
             "–" if pd.isna(o(r, "n")) else int(o(r, "n")), p1(o(r, "source_raw")), se1(o(r, "se")),
             ci(o(r, "ci95_lo"), o(r, "ci95_hi"))] for r in sel.itertuples()]
    L += md(["Dimension", "Born", "n (fit)", f"Predicted {a.target}", "SE", "95% CI", "Cohort",
             f"n ({last})", f"Source: WVS raw {last}", "SE", "95% CI"], rows)

    if dm is not None:
        L += [f"## 9. Who belongs to what, {last} (share of those who belong)", "",
              "n = respondents in the cohort who belong; SE/CI by normal approximation.", ""]
        L += md(["Cohort", "Denomination", "n", "n in denomination", "Source: WVS raw", "Weighted", "SE", "95% CI"],
                [[r.cohort, r.denomination, r.n, r.n_yes, p1(r.source_raw), p1(r.estimate), se1(r.se),
                  ci(r.ci95_lo, r.ci95_hi)] for r in dm.itertuples()])

    L += ["## 10. Observed by birth cohort and wave", "", "Weighted by the file weight; SE/CI by normal approximation.", ""]
    L += md(["Wave", "Cohort", "Dimension", "n", "n yes", "Source: WVS raw", "Weighted share", "SE", "95% CI"],
            [[r.year, r.cohort, LAB[r.indicator], r.n, r.n_yes, p1(r.source_raw), p1(r.share), se1(r.se),
              ci(r.ci95_lo, r.ci95_hi)] for r in ct.sort_values(["indicator", "year"]).itertuples()])

    (out / "RESULTS.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:60]))


if __name__ == "__main__":
    main()
