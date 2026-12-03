# Believing, belonging and practice in 2036: a cohort forecast for the Netherlands

A small, reproducible system that uses the EVS/WVS trend data to:

1. measure **believing**, **belonging** and **practice** by birth cohort and by survey wave;
2. forecast all three to **2036** as a **range**, not a single number;
3. **back-cast**: hide the latest wave, predict it from the earlier ones, and score the result;
4. support a one-page scenario for general readers ([`SCENARIO_2036.md`](SCENARIO_2036.md)).

![Forecast](outputs/figures/forecast_2036.png)

## Why the Netherlands and not Denmark

The file used here (`Trends_VS_1981_2022_Spss_v4_1.sav`) turns out to be the **WVS-only trend
file**: every record has `S001 = 2` (WVS). Denmark has only ever been surveyed by the EVS, so
it does not appear in this file at all. Among the European countries that do appear (Poland
excluded) with at least three waves that include all three religion items, the Netherlands
is the closest match to Denmark. It is a North-Western European, historically Protestant
(and Catholic), strongly secularising society. Its waves (2006, 2012, 2022) are also the
most recent, so 2036 is only 14 years beyond the last observation. The candidates were
Germany 1997–2018, Sweden 1996–2011, Spain 1990–2011 and Great Britain 1998–2022 (no
religion items in 1998).

**To run it for Denmark**, download the EVS trend file (ZA7503) or the joint EVS/WVS file
(ZA7505), which use the same variable names. Then supply a Danish population file
(Statistics Denmark, table FOLK1A plus the projection FRDK), and run:
`python run_all.py --sav <file> --country DNK --population data/population_DNK.csv`.
The only Netherlands-specific setting is the measurement correction in `bbp/config.py`
(`HOUSE_EFFECTS`).

## The three dimensions

| Dimension | Item | "Yes" means |
|---|---|---|
| Believing | F063 How important is God in your life (1–10) | 6–10 |
| Belonging | F025 Religious denomination | belongs to any denomination |
| Practice | F028 Attendance at religious services | at least once a month |

F063 is used for believing because "Believe in God" (F050) was not asked in the Dutch 2006
wave; F050 and "religious person" (F034) are still loaded for robustness checks.
Respondents under 18 (included in 2006) are dropped.

## How it works

```
bbp/
  config.py      indicator definitions, scenarios, knots, measurement corrections
  data.py        reads the .sav, keeps one country, codes 0/1 indicators
  population.py  population by single year of age (observed and projected)
  measures.py    observed shares by wave (age post-stratified) and by cohort
  model.py       cohort-period logistic model (numpy IRLS, no heavy dependencies)
  forecast.py    scenarios × bootstrap → range; back-cast and naive benchmarks
  stability.py   Durkheim "nothing changes" scenario, required shift, back-test
  validate.py    source re-check, leave-one-wave-out tests, calibration
  plots.py       figures
run_all.py       the whole pipeline → outputs/
validate.py      validation on past waves → outputs/validation/, see VALIDATION.md
tests/           9 tests on synthetic data (pytest)
```

**Observed figures.** The 2012 and 2022 Dutch samples are unweighted and older than the
population (median age 55). Each wave is therefore post-stratified to the actual
Dutch adult age structure (CBS, five age groups). 95% confidence intervals come from
500 bootstrap resamples within each wave.

**Model.** For each dimension, a weighted logistic regression is fitted:

`logit P(yes) = a + f(birth year) + g · (survey year − 2012)/10  [+ wave-specific measurement effect]`

* `f` is piecewise linear in birth year (knots 1945, 1965, 1985). This captures each
  generation's starting level, which is the engine of **generational replacement**.
* `g` is a shared **within-cohort trend**, i.e. how much the same people change over time.
* Age is not in the model. With cohort and period both included, age adds no new
  information (age = year − birth year). The assumption is that adults do not
  systematically become more or less religious as they age.

**From cohorts to a national figure.** The predicted share for every birth year is
weighted by the number of people of that age in the target year. For 2036 that is the
**CBS Kernprognose 2025–2070** (18.9 million inhabitants, 4.6 million aged 65+). The
population file is in `data/population_NLD.csv`, and its transcription is checked
against CBS's own 5-year totals.

**Range = scenarios × sampling error.** There are four scenarios, crossing two
assumptions:

| | New cohorts continue the recent cohort slope | New cohorts resemble today's youngest |
|---|---|---|
| Within-cohort decline **stops** at 2022 levels (replacement only) | `replacement_extrapolate` | `replacement_plateau` |
| Within-cohort decline **continues** at the 2006–2022 pace | `trend_extrapolate` | `trend_plateau` |

Each scenario is evaluated on 500 bootstrap refits. The headline figure is the median of
all 2,000 draws pooled, and the headline range is their 10th–90th percentile (80%).

## Data quality: a measurement problem in 2012

Compared with CBS official statistics, the WVS belonging question in **2012** is clearly
off. It gives 34% (post-stratified), against 52% in CBS for the same year. For 2006 the
two sources are within about 1 point (57% vs 58%), and for 2022 the WVS is about 8 points
lower (35% vs 43%). The cohort chart shows the same thing: in 2012 every cohort sits
below both its 2006 and its 2022 level, which real change cannot do. Monthly attendance
in the same wave matches CBS (15% vs 17%), so the problem is specific to the belonging
question. The model therefore gives *belonging-2012* its own intercept. That wave still
informs the cohort pattern but not the trend. The headline barely depends on this
(mean of the four scenarios: 25.2%, SE 1.7, with the correction; 25.4%, SE 1.8, without;
see `outputs/sensitivity.csv`).

![Cohorts](outputs/figures/cohort_by_wave.png)

## Results (adults 18+, WVS measurement)

Every table below reports **n** (respondents with a valid answer), the figure **straight
from the source** (WVS: unweighted share in the file; CBS: official statistic), the
**estimate** used in the analysis, its **SE** (percentage points) and its **95% CI**
(500 bootstrap resamples). Complete tables, including all scenarios, cohorts,
coefficients and denominations: [`outputs/RESULTS.md`](outputs/RESULTS.md).

**Observed** (estimate = WVS post-stratified to the CBS age structure):

| Dimension | Wave | n | Source: WVS raw | Source: CBS | Estimate | SE | 95% CI |
|---|---|---|---|---|---|---|---|
| Believing | 2006 | 972 | 43.9% | – | 42.5% | 1.8 | 39.1–46.3% |
| Believing | 2012 | 1,809 | 39.5% | – | 37.5% | 1.1 | 35.4–39.8% |
| Believing | 2022 | 1,937 | 29.4% | – | 28.3% | 1.1 | 26.3–30.6% |
| Belonging | 2006 | 887 | 57.3% | 58.0% | 56.5% | 1.8 | 53.1–59.9% |
| Belonging | 2012 | 1,891 | 36.1% | 52.0% | 33.8%* | 1.1 | 31.6–36.1% |
| Belonging | 2022 | 1,932 | 37.6% | 43.0% | 35.5% | 1.2 | 33.3–37.8% |
| Practice | 2006 | 942 | 20.2% | – | 19.7% | 1.4 | 16.9–22.4% |
| Practice | 2012 | 1,855 | 16.9% | 17.0% | 15.4% | 0.9 | 13.8–17.1% |
| Practice | 2022 | 1,940 | 12.4% | 12.0% | 12.2% | 0.8 | 10.8–13.7% |

\*measurement artefact, see above. CBS publishes no comparable belief-in-God series.

**Forecast for 2036** (all four scenarios pooled; n = respondents the model is fitted on):

| Dimension | n | Median | SE | 95% CI | 80% range (headline) | Source 2022: WVS raw | Source 2022: CBS |
|---|---|---|---|---|---|---|---|
| Believing | 4,718 | **21.6%** | 3.3 | 15.5–26.8% | **16.9–25.5%** | 29.4% | – |
| Belonging | 4,710 | **25.8%** | 5.1 | 17.1–32.9% | **18.7–31.4%** | 37.6% | 43.0% |
| Practice | 4,737 | **9.2%** | 1.7 | 6.0–12.3% | **6.8–11.2%** | 12.4% | 12.0% |

The two replacement-only scenarios form the upper end of each range (believing 24%,
belonging 30%, practice 10%). The two scenarios where within-cohort decline continues
form the lower end (19%, 21%, 8%); each scenario's n, SE and CI are in RESULTS.md,
section 2. Whether new cohorts follow the recent slope or level
off changes the result by less than a point. People born after 2003 (the youngest
cohort observed) will be about one in five adults in 2036. Most of them, however, were
born close to that cohort, so the two assumptions barely differ for them. Population
ageing adds less than one point to each figure (`outputs/sensitivity.csv`, with SE and
CI).

## What if Durkheim is right and nothing changes?

Durkheim held that religion is a permanent feature of social life: it changes form,
but every society keeps something sacred. Read as a forecast, the strongest version is
**stability**: the 2022 shares simply carry over to 2036. `bbp/stability.py` adds this
as a separate scenario. Its range is the sampling uncertainty of the 2022 survey. It is
compared with the model, but kept out of the headline range.

![Durkheim](outputs/figures/durkheim_vs_forecast.png)

Each cell shows estimate (SE; 95% CI). n is the number of respondents: the 2022 wave
for the Durkheim value, all waves for the model scenarios.

| 2036 | n (2022 / fit) | Source 2022: WVS raw / CBS | Durkheim: no change | Replacement only | Decline continues | Forecast, 4 scenarios | All 5 pooled |
|---|---|---|---|---|---|---|---|
| Believing | 1,937 / 4,718 | 29.4% / – | **28.3%** (1.1; 26.3–30.6) | 24.4% (1.5; 21.7–27.4) | 18.8% (1.8; 15.4–22.6) | 21.6% (3.3; 15.5–26.8) | 23.1% (4.1; 15.6–29.6) |
| Belonging | 1,932 / 4,710 | 37.6% / 43.0% | **35.5%** (1.2; 33.3–37.8) | 30.3% (1.6; 27.5–33.6) | 20.7% (2.0; 16.9–24.9) | 25.8% (5.1; 17.1–32.9) | 28.8% (6.2; 17.3–36.8) |
| Practice | 1,940 / 4,737 | 12.4% / 12.0% | **12.2%** (0.8; 10.8–13.7) | 10.3% (1.0; 8.5–12.6) | 8.0% (1.3; 5.9–10.7) | 9.2% (1.7; 6.0–12.3) | 9.7% (2.0; 6.1–13.2) |

(The replacement-only and decline-continues columns show the "new cohorts resemble
today's youngest" variants.)

> **Validation update:** the model's own ranges turned out to be far too narrow (see
> [`VALIDATION.md`](VALIDATION.md)). Against the **calibrated** 80% ranges (believing
> 8.5–45.2%, belonging 10.4–50.9%, practice 3.3–23.3%), all three 2022 levels lie
> inside. So "nothing changes" is unlikely under the model, but it cannot be ruled out
> once realistic survey-to-survey error is allowed for. The statements below refer to
> the model's own ranges.

**Stability lies above the model's 80% forecast range for all three dimensions**, by 6.7
(SE 3.5), 9.7 (SE 5.3) and 3.0 (SE 1.8) points. It is also outside the 95% CI for
believing and belonging. For practice it sits just inside (12.2% vs an upper bound of
12.3%), so for attendance, stability cannot be ruled out statistically. It is not a
neutral middle option. The model shows why: if every person in 2036 held exactly the
views of their own generation in 2022, the older and more religious generations
would still die off. That alone pulls believing down to 24%, belonging to 30% and
practice to 10%.

**For nothing to change, each generation would have to become more religious:**

| Dimension | n (fit) | Gain needed per cohort (pts) | SE | 95% CI | Trend needed (logit/decade) | 95% CI | Trend observed 2006–22 | 95% CI |
|---|---|---|---|---|---|---|---|---|
| Believing | 4,718 | +3.8 | 1.5 | +0.9 to +6.6 | +0.14 | +0.03 to +0.26 | −0.25 | −0.36 to −0.15 |
| Belonging | 4,710 | +5.1 | 1.6 | +1.8 to +8.0 | +0.17 | +0.06 to +0.28 | −0.38 | −0.50 to −0.27 |
| Practice | 4,737 | +1.8 | 1.0 | −0.4 to +3.7 | +0.13 | −0.03 to +0.29 | −0.21 | −0.36 to −0.06 |

For believing and belonging, the needed gain is clearly above zero, while the observed
trend is clearly below it: stability would need a reversal, not a pause. For practice,
the needed gain is small and its CI includes zero.

**Back-test of "nothing changes"** (`outputs/durkheim_backtest.csv`):

| Dimension | From | n | Source raw | Predicted (SE) | Observed 2022 (SE), n=1,937–1,940 | Error, pts (SE) | CBS from → 2022 |
|---|---|---|---|---|---|---|---|
| Believing | 2006 | 972 | 43.9% | 42.5% (1.8) | 28.3% (1.1) | +14.2 (2.1) | – |
| Believing | 2012 | 1,809 | 39.5% | 37.5% (1.1) | 28.3% (1.1) | +9.2 (1.6) | – |
| Belonging | 2006 | 887 | 57.3% | 56.5% (1.8) | 35.5% (1.2) | +21.0 (2.2) | 58.0% → 43.0% |
| Belonging | 2012 | 1,891 | 36.1% | 33.8% (1.1) | 35.5% (1.2) | −1.7 (1.6)* | 52.0% → 43.0% |
| Practice | 2006 | 942 | 20.2% | 19.7% (1.4) | 12.2% (0.8) | +7.4 (1.6) | – → 12.0% |
| Practice | 2012 | 1,855 | 16.9% | 15.4% (0.9) | 12.2% (0.8) | +3.2 (1.2) | 17.0% → 12.0% |

\*This apparent hit comes from the faulty 2012 belonging figure; CBS shows a 9-point fall
over the same years. 95% CIs for every cell: `outputs/durkheim_backtest.csv`.

Over every horizon with clean data, "nothing changes" was the worst method tested. The
one fact in its favour is the CBS series: belonging has held at 42–44% since 2021. That
fits a softer, Durkheimian reading, in which the decline slows towards a stable
religious minority rather than stopping outright. The "new cohorts resemble today's
youngest" scenarios already contain part of that idea.

## Validation on past waves

[`VALIDATION.md`](VALIDATION.md), produced by `validate.py`, tests the method much more
thoroughly than the single back-cast below:

* **Arithmetic:** all source numbers were recomputed with independent code (9/9 match),
  and the population file matches CBS (60/60 bands).
* **Netherlands:** every wave was hidden in turn (9 tests). The model's mean error is
  5.8 pts (95% CI 1.7–10.2), against 8.7 for "no change" and 9.8 for a straight line.
  Believing and practice are always within 4.4 pts.
* **18 other European countries** (180 tests): the model is about as accurate as "no
  change" (6.9 vs 7.0 pts) and better than a straight line (8.6). When forecasting
  forward, "no change" did somewhat better (6.2 vs 8.1).
* **The model's ranges are too narrow.** Its "80%" range contained the outcome in only
  19% of tests. Calibrated ranges, which reach 79% cross-validated coverage, are much
  wider. For 2036 they are believing **8.5–45.2%**, belonging **10.4–50.9%** and
  practice **3.3–23.3%**, around the same central forecasts (21.6%, 25.8%, 9.2%).

Use the calibrated ranges when communicating uncertainty. The model ranges show only
sampling error and scenario spread.

## Self-test: back-casting 2022

The model is fitted on 2006 + 2012 only, then used to predict 2022 with the actual 2022
age structure. Two naive methods, computed from the same two waves, serve as benchmarks.

![Backcast](outputs/figures/backcast.png)

n (train) = respondents in 2006 + 2012. Errors are in points, ± 1.96 SE, combining
forecast and observed uncertainty.

| Dimension | n train / 2022 | Source 2022: WVS raw / CBS | Observed (SE; 95% CI) | Model (SE; 95% CI) | Model error | No change (SE) → error | Straight line (SE) → error |
|---|---|---|---|---|---|---|---|
| Believing | 2,781 / 1,937 | 29.4% / – | 28.3% (1.1; 26.3–30.6) | 33.2% (3.8; 24.7–38.8) | +4.8 ± 7.7 | 37.5% (1.1) → +9.2 ± 3.0 | 29.2% (4.2) → +0.8 ± 8.5 |
| Belonging | 2,778 / 1,932 | 37.6% / 43.0% | 35.5% (1.2; 33.3–37.8) | 50.1% (3.0; 44.3–56.2) | +14.6 ± 6.4 | 33.8% (1.1) → −1.7 ± 3.2 | −4.2% (4.2) → −39.7 ± 8.6 |
| Practice | 2,797 / 1,940 | 12.4% / 12.0% | 12.2% (0.8; 10.8–13.7) | 12.5% (2.3; 7.4–16.1) | +0.3 ± 4.8 | 15.4% (0.9) → +3.2 ± 2.3 | 8.2% (3.4) → −4.0 ± 6.8 |

What this shows:

* **Practice** is predicted almost exactly. **Believing** lands inside the range, but at
  the high end. By scenario, the "within-cohort decline continues" scenarios missed
  believing by only about 2 points, while the replacement-only ones missed by about 6
  (`outputs/backcast_by_scenario.csv`). **Generational replacement alone understates
  secularisation.** Part of the decline happens within each generation.
* **Belonging fails** (+15 points), and the reason is instructive. With 2012 flagged as
  unreliable, only 2006 is left to estimate a trend from, so the back-cast can only show
  replacement. Replacement alone again proves too slow. The naive straight line is far
  worse, though: carried through the faulty 2012 figure, it predicts an impossible −4%.
* With only three waves, a straight line happened to beat the model on believing. Its
  failure on belonging is the reason not to rely on one. The model's added value is the
  range and the explanation of *who* drives the change.
* **Lesson for 2036:** the back-cast favours the lower half of the 2036 ranges, where
  within-cohort decline continues. One fact pulls the other way: CBS belonging has
  been flat at 42–44% from 2021 to 2025 (see `data/benchmarks_NLD.csv`). Equal weights
  are kept, rather than tuning them to the single test.

## Caveats

* The forecast ranges in the results tables cover sampling error and scenario
  uncertainty only. Validation shows that real forecast errors are several times larger;
  see the calibrated ranges in `VALIDATION.md`.

* Three waves are the minimum for this exercise. Each period estimate rests on one
  difference between waves.
* Migration enters only through the age structure. New migrants are assumed to resemble
  Dutch-born people of the same birth year. In reality many are more religious; among
  people who belong and were born 1980 or later, 18% are Muslim, against 2% among those
  born before 1960. This assumption probably biases the forecast **downwards** slightly.
* The model's cohort curve may be too steep at the young end. For people born around
  2002, it predicts 16.5% belonging (SE 3.4; 95% CI 10.7–23.7%). The 2022 survey
  observed 35.3% among those born in the 2000s (n = 51; SE 6.7; 95% CI 22.2–48.4%), and
  believing shows the same pattern (15.2% vs 24.5%, n = 49). The group is small and the
  intervals almost touch, but if the youngest adults really are as religious as the raw
  figure suggests, the 2036 forecasts are a few points too low. See RESULTS.md,
  section 8.
* The 2036 figures are in WVS terms. CBS's own question records more belonging (43% vs
  35% in 2022). If that gap stays the same in relative terms, the 2036 belonging forecast
  corresponds to roughly 31% (23–38%) on the CBS yardstick.
* Fieldwork methods differ between waves. 2006 was face-to-face; 2012 came from the LISS
  online panel (with an unweighted immigrant boost sample); 2022 was mainly a web survey,
  and a quarter of its respondents were re-interviewed 2012 panel members. Every wave was
  in Dutch only, and people aged 80+ are under-covered, so the most religious groups are
  probably under-represented. About 10% of 2022 answers are missing. See
  `VALIDATION.md`, section 5.

## Reproduce

```bash
pip install -r requirements.txt
# put the GESIS/WVSA file somewhere outside the repo (it is not redistributable)
python run_all.py --sav /path/to/Trends_VS_1981_2022_Spss_v4_1.sav --country NLD \
    --population data/population_NLD.csv --benchmarks data/benchmarks_NLD.csv --target 2036
python validate.py --sav /path/to/Trends_VS_1981_2022_Spss_v4_1.sav --country NLD \
    --population data/population_NLD.csv --benchmarks data/benchmarks_NLD.csv
pytest -q
```
`run_all.py` takes about 35 seconds and `validate.py` about five minutes. All random draws are seeded (`SEED = 2036`).

## Sources

* EVS/WVS (2022), *Trends* file 1981–2022, v4.1 (WVS component), GESIS/WVSA.
* CBS StatLine 7461BEV (population by age, 2006/2012/2022) and 86245NED (Kernprognose 2025–2070, 2036).
* CBS StatLine 37944 and 82904NED; CBS *Religieuze betrokkenheid in Nederland* (2023): benchmarks for belonging and attendance.
