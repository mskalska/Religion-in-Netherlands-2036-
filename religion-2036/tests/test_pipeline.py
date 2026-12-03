"""Tests on synthetic data: does each piece do what it claims?"""
import numpy as np
import pandas as pd
import pyreadstat
import pytest

from bbp import config as C, data, measures
from bbp.model import CohortPeriodModel
from bbp.population import Population


def synthetic(n=6000, seed=1, period=-0.3, house=None):
    rng = np.random.default_rng(seed)
    year = rng.choice([2006, 2012, 2022], n)
    age = rng.integers(18, 90, n)
    by = year - age
    eta = 0.2 - 0.4 * (by - 1965) / 10 + period * (year - 2012) / 10
    if house:
        eta = eta + house * (year == 2012)
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(float)
    return pd.DataFrame(dict(year=year, age=age, birth_year=by + 0.5, weight=1.0,
                             believe=y, belong=y, practice=y))


def test_model_recovers_cohort_and_period_effects():
    m = CohortPeriodModel(knots=()).fit(synthetic(), "believe")
    coef = m.coefficients()
    assert coef["cohort_slope_per_decade"] == pytest.approx(-0.4, abs=0.07)
    assert coef["period_trend_per_decade"] == pytest.approx(-0.3, abs=0.1)


def test_house_effect_is_absorbed_and_not_mistaken_for_trend():
    df = synthetic(house=-1.0, period=0.0)
    m = CohortPeriodModel(knots=()).fit(df, "belong", house_waves=[2012])
    assert m.coefficients()["house_effect_2012"] == pytest.approx(-1.0, abs=0.15)
    assert m.coefficients()["period_trend_per_decade"] == pytest.approx(0.0, abs=0.12)


def test_period_dropped_when_only_one_clean_wave():
    df = synthetic()
    df = df[df.year.isin([2006, 2012])]
    m = CohortPeriodModel().fit(df, "belong", house_waves=[2012])
    assert not m.use_period
    # frozen and continuing scenarios must then coincide
    by = np.array([1950.5, 2010.5])
    assert np.allclose(m.predict(by, 2036, period="frozen"), m.predict(by, 2036, period="continue"))


def test_plateau_clamps_unseen_cohorts():
    m = CohortPeriodModel().fit(synthetic(), "believe")
    young = m.predict(np.array([m.max_cohort, m.max_cohort + 10]), 2036, cohort="plateau")
    assert young[0] == pytest.approx(young[1])


def test_poststratification_reweights_age_groups():
    # sample: 90% aged 70 (all yes), 10% aged 20 (all no); population split 50/50 -> 50%
    df = pd.DataFrame(dict(age=[70] * 90 + [20] * 10, believe=[1.0] * 90 + [0.0] * 10, weight=1.0))
    pop = pd.Series(0.0, index=range(18, 100))
    pop.loc[18:29] = 1 / 12
    pop.loc[60:74] = 1 / 15
    assert measures.poststratified_share(df, "believe", pop) == pytest.approx(0.5)


def test_loader_codes_indicators_and_missing_values(tmp_path):
    raw = pd.DataFrame(dict(
        S001=[2.0] * 5, S003=[528.0] * 5, COUNTRY_ALPHA=["NLD"] * 5, S020=[2022.0] * 5,
        S017=[1.0] * 5, X002=[1950.0, 1960, 1970, 1980, 2010], X003=[72.0, 62, 52, 42, 12],
        F063=[10.0, 5, 6, -1, 10], F025=[0.0, 1, 5, -2, 1], F028=[1.0, 3, 4, 8, 1],
        F050=[1.0, 0, -1, 1, 1], F034=[1.0, 2, 3, 1, 1]))
    path = tmp_path / "mini.sav"
    pyreadstat.write_sav(raw, str(path))
    df = data.load_country(str(path), "NLD")
    assert len(df) == 4  # the 12-year-old is dropped
    assert df["believe"].tolist()[:3] == [1.0, 0.0, 1.0] and np.isnan(df["believe"].iloc[3])
    assert df["belong"].tolist()[:3] == [0.0, 1.0, 1.0] and np.isnan(df["belong"].iloc[3])
    assert df["practice"].tolist() == [1.0, 1.0, 0.0, 0.0]


def test_population_file_loads():
    p = Population("data/population_NLD.csv")
    assert set([2006, 2012, 2022, 2036]) <= set(p.years())
    assert p.by_age(2036).sum() == pytest.approx(15570951, rel=0.01)  # CBS 2036 total 18,878,095 minus ages 0-17


def test_durkheim_required_shift_hits_goal():
    from bbp.stability import required_shift, _national_with_shift
    m = CohortPeriodModel().fit(synthetic(), "believe")
    popcoh = pd.DataFrame(dict(birth_year=np.arange(1940, 2018) + 0.5, pop=1.0))
    base = _national_with_shift(m, popcoh, 2036, 0.0)
    goal = base + 0.05
    d = required_shift(m, popcoh, 2036, goal)
    assert d > 0
    assert _national_with_shift(m, popcoh, 2036, d) == pytest.approx(goal, abs=1e-6)


def test_calibration_interval_bounded_and_wider_with_horizon():
    from bbp.validate import calibrated_interval
    lo5, hi5 = calibrated_interval(0.2, 5, 0.3)
    lo14, hi14 = calibrated_interval(0.2, 14, 0.3)
    assert 0 < lo14 < lo5 < 0.2 < hi5 < hi14 < 1
