# Validation: does the method work on past waves?

This file checks the forecasting system against data we already have. It covers the
arithmetic (are the source numbers read correctly?), the Netherlands (can each past wave
be predicted from the others?) and 18 other European countries (are the method's
uncertainty ranges honest?).

Reproduce with:

```bash
python run_all.py  --sav <file> --country NLD --population data/population_NLD.csv --benchmarks data/benchmarks_NLD.csv
python validate.py --sav <file> --country NLD --population data/population_NLD.csv --benchmarks data/benchmarks_NLD.csv
```

`validate.py` takes about five minutes. Every table, including the 180 tests from other
countries and the 1,256 birth-cohort cells, is in
[`outputs/validation/VALIDATION_TABLES.md`](outputs/validation/VALIDATION_TABLES.md), with
CSVs alongside. All tables report **n**, the figure **straight from the source** (WVS
unweighted share; CBS official statistic), the estimate, its **SE** (percentage points)
and its **95% CI**.

![Validation](outputs/validation/validation.png)

## Summary

| Check | Result |
|---|---|
| Source numbers recomputed with independent code | **9 of 9 match exactly** (n, n yes, post-stratified share to 10⁻⁹) |
| Population file vs CBS published totals | **60 of 60 five-year bands match** |
| Point accuracy, Netherlands (9 tests) | Mean absolute error 5.8 pts (95% CI 1.7–10.2). No change: 8.7. Straight line: 9.8. The model beat "no change" in 8 of 9 tests. |
| Point accuracy, all 19 countries with tests (189 tests) | Model 6.9 pts (6.0–7.9). No change: 7.0 (6.1–7.8). Straight line: 8.6 (7.4–9.8). |
| **Uncertainty ranges as produced by the model** | **Too narrow.** The "80% range" held the true value in 19% of tests (13–24%); the "95% CI" in 28% (22–34%). |
| Ranges after empirical calibration | Cross-validated coverage 79% (68–90%) for 80%, and 94% (88–100%) for 95%. |

**The verdict is mixed.** The calculations are correct, and the point forecasts are
reasonable. For the Netherlands they beat the simple benchmarks. Across Europe they are
about as good as assuming no change, and better than a straight line. But the model's
own uncertainty ranges understate the real uncertainty by a wide margin. The calibrated
ranges below should be used instead.

## 1. The arithmetic

`source_check` re-reads the .sav file with separate code and recounts every n and every
"yes" for each wave and dimension. It also redoes the age post-stratification with an
explicit loop instead of the pipeline's grouped calculation.

| Wave | Dimension | n (pipeline = recomputed) | n yes | Source: WVS raw | Estimate (both methods) | SE | 95% CI | Match |
|---|---|---|---|---|---|---|---|---|
| 2006 | Believing | 972 | 427 | 43.9% | 42.5% | 1.8 | 39.1–46.3% | yes |
| 2006 | Belonging | 887 | 508 | 57.3% | 56.5% | 1.8 | 53.1–59.9% | yes |
| 2006 | Practice | 942 | 190 | 20.2% | 19.7% | 1.4 | 16.9–22.4% | yes |
| 2012 | Believing | 1,809 | 715 | 39.5% | 37.5% | 1.1 | 35.4–39.8% | yes |
| 2012 | Belonging | 1,891 | 682 | 36.1% | 33.8% | 1.1 | 31.6–36.1% | yes |
| 2012 | Practice | 1,855 | 313 | 16.9% | 15.4% | 0.9 | 13.8–17.1% | yes |
| 2022 | Believing | 1,937 | 569 | 29.4% | 28.3% | 1.1 | 26.3–30.6% | yes |
| 2022 | Belonging | 1,932 | 727 | 37.6% | 35.5% | 1.2 | 33.3–37.8% | yes |
| 2022 | Practice | 1,940 | 240 | 12.4% | 12.2% | 0.8 | 10.8–13.7% | yes |

The population file matches CBS's published 5-year totals in all 60 bands. The 2036
projection figures agree within ±3 people, because CBS rounds each single age.

## 2. The Netherlands: every wave hidden in turn

Each wave is removed and predicted from the other two. When the newest wave is hidden,
the test is **forward**, which is the case that matters for 2036. Hiding the oldest wave
is **backward**, and hiding the middle one is **interpolation**.

| Dimension | Hidden | Type | n fit / hidden | Source: WVS raw / CBS | Observed (SE; 95% CI) | Predicted (SE; 95% CI) | Model error | No change | Straight line |
|---|---|---|---|---|---|---|---|---|---|
| Believing | 2006 | backward | 3,746 / 972 | 43.9% / – | 42.5% (1.8; 39.1–46.3) | 42.1% (1.7; 38.7–45.5) | −0.4 ± 4.8 | −5.0 ± 4.1 | +0.5 ± 5.1 |
| Believing | 2012 | interpolation | 2,909 / 1,809 | 39.5% / – | 37.5% (1.1; 35.4–39.8) | 37.4% (1.1; 35.2–39.5) | −0.1 ± 3.2 | +5.0 ± 4.1 | −0.3 ± 3.2 |
| Believing | 2022 | **forward** | 2,781 / 1,937 | 29.4% / – | 28.3% (1.1; 26.3–30.6) | 32.7% (2.9; 27.7–38.4) | +4.4 ± 6.0 | +9.2 ± 3.0 | +0.8 ± 8.5 |
| Belonging | 2006 | backward | 3,823 / 887 | 57.3% / 58.0% | 56.5% (1.8; 53.1–59.9) | 43.3% (1.2; 41.2–45.8) | −13.2 ± 4.3 | −22.8 ± 4.2 | −23.8 ± 5.2 |
| Belonging | 2012 | interpolation | 2,819 / 1,891 | 36.1% / 52.0% | 33.8% (1.1; 31.6–36.1) | 49.1% (1.3; 46.6–51.6) | +15.4 ± 3.4 | +22.8 ± 4.2 | +14.9 ± 3.2 |
| Belonging | 2022 | **forward** | 2,778 / 1,932 | 37.6% / 43.0% | 35.5% (1.2; 33.3–37.8) | 50.5% (2.7; 45.4–55.9) | +15.0 ± 5.8 | −1.7 ± 3.2 | −39.7 ± 8.6 |
| Practice | 2006 | backward | 3,795 / 942 | 20.2% / – | 19.7% (1.4; 16.9–22.4) | 17.7% (1.3; 15.3–20.2) | −2.0 ± 3.7 | −4.3 ± 3.3 | −2.4 ± 4.1 |
| Practice | 2012 | interpolation | 2,882 / 1,855 | 16.9% / 17.0% | 15.4% (0.9; 13.8–17.1) | 16.9% (0.9; 15.2–18.7) | +1.5 ± 2.5 | +4.3 ± 3.3 | +1.5 ± 2.5 |
| Practice | 2022 | **forward** | 2,797 / 1,940 | 12.4% / 12.0% | 12.2% (0.8; 10.8–13.7) | 11.9% (1.5; 9.6–15.4) | −0.3 ± 3.4 | +3.2 ± 2.3 | −4.0 ± 6.8 |

Errors are in percentage points, ± 1.96 SE, combining forecast and observed uncertainty.

* **Believing and practice work.** All six predictions are within 4.4 points, and five
  of six are within 2 points. The model beats "no change" in all six.
* **Belonging fails, but the fault is in the 2012 survey wave, not the method.** When
  2012 is hidden, the model predicts 49.1%, far from the WVS figure (33.8%) but close to
  the official CBS figure (52.0%). The model was nearer to reality than the survey. The
  other two belonging tests fail because the faulty 2012 wave is the only partner left
  for estimating a trend, so the model can only show generational replacement.
* **At birth-cohort level**, the 68 Dutch cohort-by-wave cells (14,130 respondents) have
  a mean absolute error of 6.9 points and a bias of +2.1. Of these cells, 68% fall within
  1.96 combined SE. See tables, section 4.

## 3. Eighteen more countries: is the method honest in general?

The same procedure was run on every European country in the file with at least three
usable waves (20 countries, 18 of which yield tests) for a dimension (Poland excluded, as in the brief). These countries use the
survey's own age distribution rather than official population data, and have no
measurement corrections. Finland's 1981 wave and Hungary's 1982 wave record no age, which
leaves those two countries with only two usable waves, so they produce no tests.

| Test type | Tests | n (hidden) | MAE model, pts (SE; 95% CI) | MAE no change | MAE straight line | Bias model | Inside "80%" range | Inside "95%" CI |
|---|---|---|---|---|---|---|---|---|
| **Forward** | 52 | 70,173 | 8.1 (1.2; 6.0–10.5) | 6.2 (0.7; 4.9–7.6) | 12.1 (1.7; 8.9–15.4) | +3.3 (1.6; +0.1 to +6.2) | 23% (6; 12–35%) | 35% (7; 22–48%) |
| Backward | 52 | 69,287 | 9.0 (0.9; 7.3–10.8) | 8.6 (0.9; 6.8–10.4) | 11.0 (1.1; 8.7–13.2) | +5.2 (1.3; +2.6 to +7.6) | 13% (5; 4–23%) | 25% (6; 13–37%) |
| Interpolation | 85 | 127,165 | 4.9 (0.5; 4.0–5.8) | 6.4 (0.6; 5.2–7.7) | 5.0 (0.5; 4.1–6.0) | −2.2 (0.7; −3.5 to −0.9) | 19% (4; 11–27%) | 26% (5; 17–35%) |
| All | 189 | 266,625 | 6.9 (0.5; 6.0–7.9) | 7.0 (0.4; 6.1–7.8) | 8.6 (0.6; 7.4–9.8) | +1.3 (0.7; −0.1 to +2.7) | 19% (3; 13–24%) | 28% (3; 22–34%) |

Note: n (hidden) is the number of respondents in the hidden waves.

What this shows:

* **Interpolation is good**, with an average miss of about 5 points. The model describes
  waves inside the observed period well.
* **Forecasting forward is harder.** The model misses by 8 points on average and is
  beaten by "no change" (6 points), though the confidence intervals overlap. It also
  leans high (+3.3 points). The same holds for the six Western European countries
  (16 forward tests): model 7.4 (4.4–11.1), no change 6.0 (3.5–9.0). The straight line
  is clearly the worst method (12.1).
* For the earlier Durkheim question this matters: **over horizons of 4–24 years,
  "nothing changes" has been a competitive short-run forecast across Europe**. In the
  Netherlands, though, it lost to the model for believing and practice.
* **The ranges are far too narrow.** They include sampling error and the four scenarios,
  but not the large wave-to-wave jumps that come from changes in questionnaires,
  fieldwork and sampling. The Dutch 2012 belonging problem is one example; others
  include Cyprus belonging in 2019 (−51 points) and Swiss belonging in 2007 (+19).

## 4. Calibrated ranges for 2036

To make the ranges honest, they are widened by how wrong real forecasts have been. The
scale is the size of the forecast error on the logit scale per √year of horizon,
measured on all 52 forward tests. Working on the logit scale keeps the ranges between
0% and 100%. The method was checked by leaving out one country at a time: its 80%
ranges then contained 79% of outcomes (SE 5.7; 68–90%), and its 95% ranges 94% (SE 3.2;
88–100%). Before calibration the figures were 23% and 35%.

| 2036 (14 years ahead) | n | Source 2022: WVS raw / CBS | Estimate 2022 (SE) | Forecast | Model 80% range | **Calibrated 80% range** | Calibrated 95% range | Calibrated SE (approx.) | Western Europe only, 80% |
|---|---|---|---|---|---|---|---|---|---|
| Believing | 4,718 | 29.4% / – | 28.3% (1.1) | 21.6% | 16.9–25.5% | **8.5–45.2%** | 2.2–77.1% | 19.1 | 11.7–36.5% |
| Belonging | 4,710 | 37.6% / 43.0% | 35.5% (1.2) | 25.8% | 18.7–31.4% | **10.4–50.9%** | 2.8–80.9% | 19.9 | 14.3–41.9% |
| Practice | 4,737 | 12.4% / 12.0% | 12.2% (0.8) | 9.2% | 6.8–11.2% | **3.3–23.3%** | 0.8–55.4% | 13.9 | 4.7–17.5% |

The Western-only column is calibrated on Western European forward tests only
(NLD, DEU, CHE, SWE, ESP, GBR; 16 tests). Those countries had steadier surveys, which
gives narrower ranges. Because it rests on only 16 tests, the all-country calibration
remains the main one.

How to read this:

* **The direction stands, but the size of the change is uncertain.** All calibrated
  ranges still sit mostly below today's levels.
* **A Durkheim-style "nothing changes" outcome cannot be ruled out.** The 2022 levels
  (28.3%, 35.5% and 12.2%) all fall inside the calibrated 80% ranges. Earlier, the README
  said "nothing changes" lay outside the forecast range. That is true only for the
  model's own, too-narrow ranges.
* **The 95% calibrated ranges are so wide that they carry little information.** Their
  width is driven by a few measurement breaks. The honest statement is that a 14-year
  forecast from three survey waves cannot be precise.

## 5. Who was actually asked? Data quality of the three Dutch waves

All three waves cover every one of the 12 provinces in roughly population proportions,
so there is no regional gap. The differences lie in **how** people were reached and
**who** could take part.

| | 2006 | 2012 | 2022 |
|---|---|---|---|
| Sample | Face-to-face; includes 15–17-year-olds (dropped here) | **LISS panel**: a standing online panel recruited from Statistics Netherlands' address register; one adult per household, plus an extra sample of immigrants | Two samples, one of them **555 re-interviewed 2012 panel members** |
| Mode | Face-to-face | Online (the trend file codes it as "face-to-face") | Mainly web: 83% web, 17% CAPI |
| Language | Dutch only | Dutch only; LISS targets the Dutch-speaking population | Dutch only |
| Fieldwork | Jan–Mar 2006 | 1–31 Dec 2012 | 25 Jan – 1 Mar 2022 |
| Weights in file | Yes | None (all 1), so the immigrant boost is not corrected | None (all 1) |
| Adults (n) | 1,002 | 1,902 | 2,145 (youngest respondent is 19) |
| Aged 80+ in sample vs population | 1.8% vs 4.6% | 4.1% vs 5.2% | 3.9% vs 6.0% |

Sources: IHSN catalogue entries for WVS Netherlands 2012 (NLD_2012_WVS-W6) and 2022
(NLD_2022_WVS-W7), the WVS7 methodology report for the Netherlands, the World Database of
Happiness study entries, CentERdata/LISS documentation, and the `MODE`, `S016`,
`X048WVS`, `S022`/`S023` and `X003` variables in the file.

**What this means for the results:**

* **Not the whole nation.** In every wave the questionnaire was offered only in Dutch.
  Recent migrants who do not speak Dutch, many of them Muslim or members of migrant
  churches (and therefore more religious than average), could not take part. People in
  care homes are not part of a household sample, and the oldest old are under-covered:
  only 4–6% of the population is aged 80+, but they are the most religious group.
  **Both gaps push the measured figures down**, so all three dimensions are probably
  slightly underestimated.
* **2012 is the odd wave out.** It is an online panel, its immigrant boost is unweighted
  and its belonging figure is 17 points below CBS. That supports the correction already
  applied to 2012 belonging in the model.
* **2022 is not fully independent of 2012.** A quarter of its respondents (555 of 2,145)
  were 2012 panel members, which can understate real change between the two waves.
  2022 is also mainly a web survey, a different mode from 2006.
* **Missing answers matter in 2006 and 2022.** The table below shows the worst-case
  range for each figure if every missing answer were "no" (lower bound) or "yes"
  (upper bound).

| Wave | Dimension | Adults | n valid | Missing (share) | Source: WVS raw | Estimate (SE; 95% CI) | Worst-case bounds | Source: CBS |
|---|---|---|---|---|---|---|---|---|
| 2006 | Believing | 1,002 | 972 | 30 (3.0%) | 43.9% | 42.5% (1.8; 39.1–46.3) | 42.6–45.6% | – |
| 2006 | Belonging | 1,002 | 887 | **115 (11.5%)** | 57.3% | 56.5% (1.8; 53.1–59.9) | 50.7–62.2% | 58.0% |
| 2006 | Practice | 1,002 | 942 | 60 (6.0%) | 20.2% | 19.7% (1.4; 16.9–22.4) | 19.0–25.0% | – |
| 2012 | Believing | 1,902 | 1,809 | 93 (4.9%) | 39.5% | 37.5% (1.1; 35.4–39.8) | 37.6–42.5% | – |
| 2012 | Belonging | 1,902 | 1,891 | 11 (0.6%) | 36.1% | 33.8% (1.1; 31.6–36.1) | **35.9–36.4%** | **52.0%** |
| 2012 | Practice | 1,902 | 1,855 | 47 (2.5%) | 16.9% | 15.4% (0.9; 13.8–17.1) | 16.5–18.9% | 17.0% |
| 2022 | Believing | 2,145 | 1,937 | **208 (9.7%)** | 29.4% | 28.3% (1.1; 26.3–30.6) | 26.5–36.2% | – |
| 2022 | Belonging | 2,145 | 1,932 | **213 (9.9%)** | 37.6% | 35.5% (1.2; 33.3–37.8) | **33.9–43.8%** | 43.0% |
| 2022 | Practice | 2,145 | 1,940 | **205 (9.6%)** | 12.4% | 12.2% (0.8; 10.8–13.7) | 11.2–20.7% | 12.0% |

* The 2012 belonging gap to CBS **cannot** come from missing answers: even if all 11
  missing respondents belonged, the figure would only reach 36.4%. The cause must lie in
  the panel sample or the question.
* The 2022 belonging gap **can** be partly explained by missing answers. The upper bound
  (43.8%) reaches the CBS figure (43.0%).
* For practice, the WVS matches CBS in both 2012 and 2022, even though about 10% of 2022
  answers are missing. Attendance is the most robust of the three measures.

Bounds file: `outputs/validation/missing_answer_bounds.csv`.

## 6. Limits of this validation

* With only three Dutch waves, there are just three forward-style tests, one per
  dimension. Most of the evidence on calibration therefore comes from other countries,
  many with different religious histories (post-communist revival, Turkey).
* The validation scores the model against the **WVS**, which itself contains
  measurement breaks. Where an official series exists (Dutch belonging), the model
  sometimes matches reality better than the survey does.
* The calibration assumes future errors look like past ones, and it widens ranges
  evenly in both directions on the logit scale.
