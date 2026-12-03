"""Cohort-period logistic model and scenario forecasts.

logit P(yes) = a + f(birth year) + g * (survey year - 2012)/10 + house effects

* f is piecewise linear with knots at C.COHORT_KNOTS (linear beyond the last knot),
  so each generation can differ, and extrapolation to unborn-in-sample cohorts is a
  straight line rather than a wild polynomial.
* g is a linear within-cohort ("period") trend, shared by all cohorts.
* Age is left out: with cohort and period in the model, a separate life-cycle effect
  is not identified (age = year - birth year). The assumption is that adult
  religiosity does not systematically rise or fall with age. See README.
* A wave listed in C.HOUSE_EFFECTS gets its own intercept and does not inform g.
"""
import numpy as np
import pandas as pd

from . import config as C


def _irls_logit(X, y, w, n_iter=50, ridge=1e-6):
    """Weighted logistic regression by iteratively reweighted least squares."""
    beta = np.zeros(X.shape[1])
    for _ in range(n_iter):
        eta = X @ beta
        p = 1 / (1 + np.exp(-eta))
        W = w * p * (1 - p)
        z = eta + (y - p) / np.clip(p * (1 - p), 1e-9, None)
        XtW = X.T * W
        new = np.linalg.solve(XtW @ X + ridge * np.eye(X.shape[1]), XtW @ z)
        if np.max(np.abs(new - beta)) < 1e-8:
            beta = new
            break
        beta = new
    return beta


class CohortPeriodModel:
    def __init__(self, knots=C.COHORT_KNOTS):
        self.knots = knots

    def _cohort_cols(self, by):
        by = np.asarray(by, float)
        cols = [(by - 1965) / 10] + [np.maximum(0, by - k) / 10 for k in self.knots]
        return np.column_stack(cols)

    def _design(self, by, year, house):
        parts = [np.ones((len(by), 1)), self._cohort_cols(by)]
        if self.use_period:
            parts.append(((np.asarray(year, float) - C.PERIOD_CENTRE) / 10)[:, None])
        for hw in self.house_waves:
            parts.append((np.asarray(house) == hw).astype(float)[:, None])
        return np.hstack(parts)

    def fit(self, df, indicator, house_waves=()):
        d = df[df[indicator].notna()]
        waves = sorted(d["year"].unique())
        self.house_waves = [w for w in house_waves if w in waves]
        clean_waves = [w for w in waves if w not in self.house_waves]
        self.use_period = len(clean_waves) >= 2
        self.fit_waves = waves
        self.last_wave = max(waves)
        self.first_wave = min(waves)
        self.max_cohort = float(d.loc[d["year"] == self.last_wave, "birth_year"].max())
        X = self._design(d["birth_year"].values, d["year"].values, d["year"].values)
        self.beta = _irls_logit(X, d[indicator].values, d["weight"].values)
        return self

    def coefficients(self):
        names = ["intercept", "cohort_slope_per_decade"] + \
                [f"slope_change_after_{k}" for k in self.knots]
        if self.use_period:
            names.append("period_trend_per_decade")
        names += [f"house_effect_{w}" for w in self.house_waves]
        return pd.Series(self.beta, index=names)

    def predict(self, birth_year, year, period="continue", cohort="extrapolate", house=None):
        by = np.asarray(birth_year, float)
        if cohort == "plateau":
            by = np.minimum(by, self.max_cohort)
        # 'frozen' holds the period effect at the nearest fitted wave (forward or backward)
        yr = np.full(len(by), year if period == "continue" else
                     float(np.clip(year, self.first_wave, self.last_wave)), float)
        h = np.full(len(by), -1) if house is None else np.full(len(by), house)
        X = self._design(by, yr, h)
        return 1 / (1 + np.exp(-(X @ self.beta)))

    def national(self, popcoh: pd.DataFrame, year, **kw) -> float:
        p = self.predict(popcoh["birth_year"].values, year, **kw)
        return float(np.average(p, weights=popcoh["pop"].values))
