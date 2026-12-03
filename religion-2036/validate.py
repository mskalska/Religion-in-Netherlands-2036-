"""Validate the method on past waves. Writes outputs/validation/*.csv, a figure and
outputs/validation/VALIDATION_TABLES.md (all tables). The narrative is in VALIDATION.md.

Usage:
    python validate.py --sav path/to/Trends_VS_1981_2022_Spss_v4_1.sav --country NLD \
        --population data/population_NLD.csv --benchmarks data/benchmarks_NLD.csv
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from bbp import config as C, data, measures
from bbp import validate as V
from bbp.population import Population

# European countries in the WVS trend file (Poland excluded, as in the brief).
EUROPE = ["ARM", "BLR", "CHE", "CYP", "CZE", "DEU", "ESP", "FIN", "GBR", "GEO", "HUN", "MDA",
          "ROU", "RUS", "SRB", "SVK", "SVN", "SWE", "TUR", "UKR"]
LAB = {i: C.INDICATORS[i]["label"] for i in C.INDICATORS}
WEST = ["NLD", "DEU", "CHE", "SWE", "ESP", "GBR"]  # Western/Northern Europe subset for a sensitivity check
POS_COLORS = {"forward": "#257de0", "backward": "#f47230", "interpolation": "#00b894"}


def p1(x):
    return "–" if pd.isna(x) else f"{100 * x:.1f}%"


def ci(lo, hi):
    return "–" if pd.isna(lo) else f"{100 * lo:.1f}–{100 * hi:.1f}%"


def md(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def national_rows(t):
    return [[r.country, LAB[r.indicator], r.hidden_wave, r.position, r.trained_on, r.n_train, r.n_hidden,
             p1(r.source_raw), p1(r.cbs), p1(r.observed), f"{100 * r.observed_se:.1f}",
             ci(r.observed_ci95_lo, r.observed_ci95_hi), p1(r.predicted), f"{100 * r.predicted_se:.1f}",
             ci(r.predicted_ci95_lo, r.predicted_ci95_hi), ci(r.predicted_lo80, r.predicted_hi80),
             f"{r.error_pts:+.1f} ± {1.96 * r.error_se:.1f}", f"{r.no_change_error_pts:+.1f} ± {1.96 * r.no_change_error_se:.1f}",
             f"{r.straight_line_error_pts:+.1f} ± {1.96 * r.straight_line_error_se:.1f}",
             "yes" if r.inside_80 else "no", "yes" if r.inside_95 else "no"] for r in t.itertuples()]


NAT_HEADER = ["Country", "Dimension", "Hidden wave", "Type", "Fitted on", "n (fit)", "n (hidden)", "Source: WVS raw",
              "Source: CBS", "Observed", "SE", "95% CI", "Predicted", "SE", "95% CI", "80% range",
              "Model error (pts ± 1.96 SE)", "No-change error", "Straight-line error", "In 80%?", "In 95%?"]


def summary_rows(s):
    return [[r.group, r.n_tests, r.n_respondents_hidden,
             f"{r.mae_model:.1f} ({r.mae_model_se:.1f}; {r.mae_model_ci95_lo:.1f}–{r.mae_model_ci95_hi:.1f})",
             f"{r.mae_no_change:.1f} ({r.mae_no_change_se:.1f}; {r.mae_no_change_ci95_lo:.1f}–{r.mae_no_change_ci95_hi:.1f})",
             f"{r.mae_straight_line:.1f} ({r.mae_straight_line_se:.1f}; {r.mae_straight_line_ci95_lo:.1f}–{r.mae_straight_line_ci95_hi:.1f})",
             f"{r.bias_model:+.1f} ({r.bias_model_se:.1f}; {r.bias_ci95_lo:+.1f} to {r.bias_ci95_hi:+.1f})",
             f"{100 * r.share_inside_80:.0f}% ({100 * r.share_inside_80_se:.0f}; {100 * r.share_inside_80_ci95_lo:.0f}–{100 * r.share_inside_80_ci95_hi:.0f}%)",
             f"{100 * r.share_inside_95:.0f}% ({100 * r.share_inside_95_se:.0f}; {100 * r.share_inside_95_ci95_lo:.0f}–{100 * r.share_inside_95_ci95_hi:.0f}%)",
             f"{100 * r['share_abs_z_le_1.96']:.0f}%",
             f"{100 * r.model_beats_no_change:.0f}%", f"{100 * r.model_beats_straight_line:.0f}%"]
            for _, r in s.iterrows()]


SUM_HEADER = ["Group", "Tests", "n (hidden respondents)", "MAE model, pts (SE; 95% CI)", "MAE no change",
              "MAE straight line", "Bias model, pts (SE; 95% CI)", "Inside 80% range (SE; 95% CI)",
              "Inside 95% CI (SE; 95% CI)", "|z| ≤ 1.96 (incl. observed error)", "Model beats no change",
              "Model beats straight line"]


def figure(nat_all, path):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
    ax = axes[0]
    for pos, col in POS_COLORS.items():
        g = nat_all[nat_all["position"] == pos]
        ax.errorbar(g["observed"], g["predicted"], yerr=1.96 * g["predicted_se"], fmt="o", color=col, ms=5,
                    elinewidth=0.6, alpha=0.75, mec="white", mew=0.8, label=f"{pos} (n={len(g)})")
    nl = nat_all[nat_all["country"] == "NLD"]
    ax.plot(nl["observed"], nl["predicted"], "o", mfc="none", mec="#191919", ms=11, mew=1.6, label="Netherlands")
    ax.plot([0, 1], [0, 1], color="#666666", lw=1, ls="--")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    for a in (ax.xaxis, ax.yaxis):
        a.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("Observed in hidden wave"); ax.set_ylabel("Predicted from the other waves (±95% CI)")
    ax.set_title("Each dot = one hidden wave × dimension × country", loc="left", fontsize=10)
    ax.grid(color="#e6e6e6"); ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax = axes[1]
    methods = [("Cohort model", "error_pts", "#257de0"), ("No change", "no_change_error_pts", "#666666"),
               ("Straight line", "straight_line_error_pts", "#999999")]
    positions = list(POS_COLORS)
    for j, (name, col, c) in enumerate(methods):
        for i, pos in enumerate(positions):
            v = nat_all.loc[nat_all["position"] == pos, col].abs()
            rng = np.random.default_rng(100 * i + j)
            b = [rng.choice(v.values, len(v)).mean() for _ in range(1000)]
            x = i + (j - 1) * 0.22
            ax.errorbar(x, v.mean(), yerr=[[v.mean() - np.percentile(b, 2.5)], [np.percentile(b, 97.5) - v.mean()]],
                        fmt="o", color=c, ms=8, capsize=3, label=name if i == 0 else None, mec="white", mew=1.2)
            ax.annotate(f"{v.mean():.1f}", (x, v.mean()), xytext=(6, 0), textcoords="offset points",
                        fontsize=7.5, color="#666666", va="center")
    ax.set_xticks(range(len(positions)), [f"{p}\n({(nat_all['position'] == p).sum()} tests)" for p in positions])
    ax.set_ylabel("Mean absolute error, percentage points (95% CI)")
    ax.set_title("Accuracy by type of test, all countries", loc="left", fontsize=10)
    ax.grid(axis="y", color="#e6e6e6"); ax.legend(frameon=False, fontsize=8)
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sav", required=True)
    ap.add_argument("--country", default="NLD")
    ap.add_argument("--population", default=None)
    ap.add_argument("--benchmarks", default=None)
    ap.add_argument("--boot", type=int, default=C.N_BOOT)
    ap.add_argument("--boot-other", type=int, default=200)
    ap.add_argument("--forecast", default="outputs/forecast_2036.csv")
    ap.add_argument("--out", default="outputs/validation")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    raw = data.read_raw(a.sav)

    # main country
    df = data.harmonise(raw, a.country)
    pop = Population(a.population)
    bm = pd.read_csv(a.benchmarks, comment="#") if a.benchmarks else None
    wt = measures.by_wave(df, pop, n_boot=a.boot, benchmarks=bm)
    src = V.source_check(a.sav, a.country, wt, df, pop)
    popc = V.population_check(pop) if pop.table is not None else pd.DataFrame()
    nat, coh = V.leave_one_wave_out(df, pop, a.country, wt, n_boot=a.boot)
    src.to_csv(out / "source_check.csv", index=False)
    V.missing_bounds(a.sav, a.country, wt).to_csv(out / "missing_answer_bounds.csv", index=False)
    popc.to_csv(out / "population_check.csv", index=False)

    # other European countries (survey's own age distribution; no measurement corrections)
    nats, cohs = [nat], [coh]
    for iso in EUROPE:
        d = data.harmonise(raw, iso)
        p = Population(None)
        w = measures.by_wave(d, p, n_boot=a.boot_other)
        n_, c_ = V.leave_one_wave_out(d, p, iso, w, n_boot=a.boot_other)
        print(iso, len(n_), "tests")
        nats.append(n_); cohs.append(c_)
    nat_all = pd.concat(nats, ignore_index=True)
    coh_all = pd.concat(cohs, ignore_index=True)
    nat_all.to_csv(out / "leave_one_wave_out_national.csv", index=False)
    coh_all.to_csv(out / "leave_one_wave_out_cohort.csv", index=False)

    s_main = V.summarise_tests(nat, None)
    s_pos = V.summarise_tests(nat_all, "position")
    s_all = V.summarise_tests(nat_all, None)
    s_ind = V.summarise_tests(nat_all, "indicator")
    s_cty = V.summarise_tests(nat_all, "country")
    others = nat_all[nat_all["country"] != a.country]
    s_oth = V.summarise_tests(others, None)
    s_oth_pos = V.summarise_tests(others, "position")
    summ = pd.concat([s_main.assign(scope=a.country), s_oth.assign(scope="other countries"),
                      s_oth_pos.assign(scope="other countries"), s_pos.assign(scope="all"),
                      s_all.assign(scope="all"), s_ind.assign(scope="all, by dimension"),
                      s_cty.assign(scope="by country")], ignore_index=True)
    summ.to_csv(out / "summary.csv", index=False)
    figure(nat_all, out / "validation.png")

    # cohort-level summary
    def coh_summary(c):
        return dict(cells=len(c), respondents=int(c["n"].sum()), mae=c["error_pts"].abs().mean(),
                    bias=c["error_pts"].mean(), share_abs_z_le_1_96=(c["z"].abs() <= 1.96).mean())
    cs = pd.DataFrame([dict(scope=a.country, **coh_summary(coh)),
                       dict(scope="other countries", **coh_summary(coh_all[coh_all["country"] != a.country]))])
    cs.to_csv(out / "cohort_summary.csv", index=False)

    # calibration of the forecast ranges
    nat_all = V.add_horizon(nat_all)
    nat_all.to_csv(out / "leave_one_wave_out_national.csv", index=False)
    q, cal, _ = V.calibration(nat_all)
    west = nat_all[nat_all["country"].isin(WEST)]
    q_w = {lv: float(np.quantile(V.add_horizon(west[west["position"] == "forward"])["error_logit_per_sqrt_year"], lv))
           for lv in (0.8, 0.95)}
    cal["q_west_logit_per_sqrt_year"] = cal["nominal"].map(q_w)
    cal["n_tests_west"] = int((west["position"] == "forward").sum())
    cal.to_csv(out / "calibration.csv", index=False)
    fc = pd.read_csv(a.forecast)
    pooled = fc[fc["scenario"] == "ALL (pooled)"]
    horizon = int(pooled["target_year"].iloc[0]) - int(wt["year"].max())
    cf = []
    for r in pooled.itertuples():
        c80, c95 = V.calibrated_interval(r.median, horizon, q[0.8]), V.calibrated_interval(r.median, horizon, q[0.95])
        w80, w95 = V.calibrated_interval(r.median, horizon, q_w[0.8]), V.calibrated_interval(r.median, horizon, q_w[0.95])
        last = wt[(wt["year"] == wt["year"].max()) & (wt["indicator"] == r.indicator)].iloc[0]
        cf.append(dict(indicator=r.indicator, target_year=r.target_year, horizon_years=horizon, n=r.n,
                       median=r.median, model_se=r.se, model_lo80=r.lo80, model_hi80=r.hi80,
                       model_ci95_lo=r.ci95_lo, model_ci95_hi=r.ci95_hi,
                       calibrated_lo80=c80[0], calibrated_hi80=c80[1], calibrated_lo95=c95[0], calibrated_hi95=c95[1],
                       calibrated_se_approx=(c95[1] - c95[0]) / 3.92,
                       west_lo80=w80[0], west_hi80=w80[1], west_lo95=w95[0], west_hi95=w95[1],
                       ref_year=int(last["year"]), ref_n=int(last["n"]), ref_wvs_source_raw=last["source_raw"],
                       ref_wvs_estimate=last["estimate"], ref_wvs_se=last["se"], ref_cbs=last["cbs"],
                       durkheim_inside_calibrated_80=bool(c80[0] <= last["estimate"] <= c80[1])))
    cf = pd.DataFrame(cf)
    cf.to_csv(out / f"calibrated_forecast_{int(pooled['target_year'].iloc[0])}.csv", index=False)

    L = ["# Validation tables", "",
         "Generated by `validate.py`. Narrative and conclusions: [`VALIDATION.md`](../../VALIDATION.md).", "",
         "## 1. Source numbers recomputed independently", ""]
    L += md(["Wave", "Dimension", "Item", "n pipeline", "n recomputed", "n yes pipeline", "n yes recomputed",
             "Source raw (recomputed)", "Estimate pipeline", "Estimate recomputed", "SE", "95% CI", "Match"],
            [[r.year, LAB[r.indicator], r.var, r.n_pipeline, r.n_recomputed, r.n_yes_pipeline, r.n_yes_recomputed,
              p1(r.source_raw_recomputed), f"{100 * r.estimate_pipeline:.4f}%", f"{100 * r.estimate_recomputed:.4f}%",
              f"{100 * r.se:.1f}", ci(r.ci95_lo, r.ci95_hi), "yes" if r.match else "**NO**"] for r in src.itertuples()])
    if len(popc):
        L += ["## 2. Population file vs CBS published 5-year totals", "",
              f"{int(popc['match'].sum())} of {len(popc)} bands match (projection figures within ±3 because CBS rounds each age).", ""]
        L += md(["Year", "Ages", "CBS published", "Sum in file", "Difference", "Match"],
                [[r.year, r.ages, f"{r.cbs_published:,}", f"{r.file_sum:,}", r.difference, "yes" if r.match else "**NO**"]
                 for r in popc.itertuples()])
    L += [f"## 3. {a.country}: every wave hidden in turn", ""]
    L += md(NAT_HEADER, national_rows(nat))
    L += [f"## 4. {a.country}: hidden wave by birth cohort (cells with n ≥ 30)", ""]
    L += md(["Dimension", "Hidden wave", "Type", "Cohort", "n", "n yes", "Source: WVS raw", "Observed", "SE", "95% CI",
             "Predicted", "SE", "95% CI", "Error (pts ± 1.96 SE)", "z"],
            [[LAB[r.indicator], r.hidden_wave, r.position, r.cohort, r.n, r.n_yes, p1(r.source_raw), p1(r.observed),
              f"{100 * r.observed_se:.1f}", ci(r.observed_ci95_lo, r.observed_ci95_hi), p1(r.predicted),
              f"{100 * r.predicted_se:.1f}", ci(r.predicted_ci95_lo, r.predicted_ci95_hi),
              f"{r.error_pts:+.1f} ± {1.96 * r.error_se:.1f}", f"{r.z:+.2f}"] for r in coh.itertuples()])
    L += ["## 5. Summary of all tests", "", "MAE = mean absolute error in percentage points. Brackets: (SE; 95% CI), "
          "bootstrapped over tests.", ""]
    L += md(["Scope"] + SUM_HEADER, [[sc] + row for sc, row in zip(summ["scope"], summary_rows(summ))])
    L += ["## 6. Cohort-level summary", ""]
    L += md(["Scope", "Cohort cells", "Respondents", "MAE (pts)", "Bias (pts)", "|z| ≤ 1.96"],
            [[r.scope, r.cells, f"{r.respondents:,}", f"{r.mae:.1f}", f"{r.bias:+.1f}", f"{100 * r.share_abs_z_le_1_96:.0f}%"]
             for r in cs.itertuples()])
    L += ["## 7. Calibrating the forecast ranges", "",
          "Scale = |logit(predicted) − logit(observed)| / √(years ahead), from all forward tests. Coverage is "
          "checked by leaving out one country at a time.", ""]
    L += md(["Nominal", "Forward tests", "Countries", "Scale (all)", "Scale (Western, n tests)",
             "Coverage without calibration", "Cross-validated coverage", "SE", "95% CI"],
            [[f"{r.nominal:.0%}", r.n_tests, r.n_countries, f"{r.q_logit_per_sqrt_year:.3f}",
              f"{r.q_west_logit_per_sqrt_year:.3f} ({r.n_tests_west})", f"{100 * r.uncalibrated_coverage:.0f}%",
              f"{100 * r.cv_coverage:.0f}%", f"{100 * r.cv_coverage_se:.0f}",
              f"{100 * r.cv_coverage_ci95_lo:.0f}–{100 * r.cv_coverage_ci95_hi:.0f}%"] for r in cal.itertuples()])
    L += [f"## 8. {a.country} forecast for {int(cf['target_year'].iloc[0])} with calibrated ranges "
          f"({horizon} years ahead)", ""]
    L += md(["Dimension", "n", f"Source {int(cf['ref_year'].iloc[0])}: WVS raw / CBS", f"Estimate {int(cf['ref_year'].iloc[0])} (SE)",
             "Forecast", "Model SE", "Model 80%", "Model 95%", "Calibrated 80%", "Calibrated 95%",
             "Calibrated SE (approx.)", "Western-only 80%", "Western-only 95%", "Durkheim inside calibrated 80%?"],
            [[LAB[r.indicator], r.n, f"{p1(r.ref_wvs_source_raw)} / {p1(r.ref_cbs)}",
              f"{p1(r.ref_wvs_estimate)} ({100 * r.ref_wvs_se:.1f})", p1(r.median), f"{100 * r.model_se:.1f}",
              ci(r.model_lo80, r.model_hi80), ci(r.model_ci95_lo, r.model_ci95_hi),
              ci(r.calibrated_lo80, r.calibrated_hi80), ci(r.calibrated_lo95, r.calibrated_hi95),
              f"{100 * r.calibrated_se_approx:.1f}", ci(r.west_lo80, r.west_hi80), ci(r.west_lo95, r.west_hi95),
              "yes" if r.durkheim_inside_calibrated_80 else "no"] for r in cf.itertuples()])
    L += ["## 9. All other countries: every test", ""]
    L += md(NAT_HEADER, national_rows(others))
    (out / "VALIDATION_TABLES.md").write_text("\n".join(L) + "\n")
    print(summ[["scope", "group", "n_tests", "mae_model", "mae_no_change", "mae_straight_line", "bias_model",
                "share_inside_80", "share_inside_95", "share_abs_z_le_1.96", "model_beats_no_change",
                "model_beats_straight_line"]].round(3).to_string())
    print(cs.round(3).to_string())
    print(cal.round(3).to_string())
    print(cf.round(3).T.to_string())
    print(src[["year", "indicator", "match"]].to_string())


if __name__ == "__main__":
    main()
