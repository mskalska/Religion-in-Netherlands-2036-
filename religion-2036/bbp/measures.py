"""Observed believing / belonging / practice by wave and by birth cohort.

Every table reports, for each estimate:
  n            respondents with a valid answer
  n_yes        of whom answered 'yes'
  source_raw   n_yes / n, the figure exactly as it is in the survey file (unweighted)
  estimate     the figure used in the analysis (weighted / post-stratified where stated)
  se           standard error of `estimate`
  ci95_lo/hi   95% confidence interval
"""
import numpy as np
import pandas as pd

from . import config as C


def stratified_resample(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Bootstrap sample: respondents resampled with replacement within each wave."""
    idx = [rng.choice(g.index.values, size=len(g), replace=True) for _, g in df.groupby("year")]
    return df.loc[np.concatenate(idx)]


def poststratified_share(sub: pd.DataFrame, indicator: str, pop_by_age: pd.Series) -> float:
    """Weighted share answering 'yes', re-weighted to the population's age-group mix."""
    s = sub[sub[indicator].notna()]
    if s.empty:
        return np.nan
    grp = pd.cut(s["age"], C.AGE_GROUPS, right=False)
    w = s["weight"]
    rate = (s[indicator] * w).groupby(grp, observed=True).sum() / w.groupby(grp, observed=True).sum()
    pop_grp = pop_by_age.groupby(pd.cut(pop_by_age.index, C.AGE_GROUPS, right=False), observed=True).sum()
    pop_grp = pop_grp.reindex(rate.index).dropna()
    return float((rate.loc[pop_grp.index] * pop_grp).sum() / pop_grp.sum())


def counts(s: pd.Series, w: pd.Series | None = None) -> dict:
    """n, n_yes, unweighted source share; weighted share with design-effect-adjusted SE and CI."""
    v = s.notna()
    x = s[v].values
    n = int(v.sum())
    if n == 0:
        return dict(n=0, n_yes=0, source_raw=np.nan, estimate=np.nan, se=np.nan, ci95_lo=np.nan, ci95_hi=np.nan)
    ww = np.ones(n) if w is None else w[v].values
    p = float(np.average(x, weights=ww))
    n_eff = ww.sum() ** 2 / (ww ** 2).sum()
    se = float(np.sqrt(p * (1 - p) / n_eff))
    return dict(n=n, n_yes=int(x.sum()), source_raw=float(x.mean()), estimate=p, se=se,
                ci95_lo=max(0.0, p - 1.96 * se), ci95_hi=min(1.0, p + 1.96 * se))


def by_wave(df, pop, n_boot=C.N_BOOT, seed=C.SEED, benchmarks=None) -> pd.DataFrame:
    """National estimate per wave and indicator.

    source_raw       unweighted share in the file
    source_weighted  share using the file's own weight (S017)
    estimate         post-stratified to the population's age structure (used in the analysis)
    se, ci95         from bootstrap resamples within the wave
    cbs              official CBS figure for that year, where one exists
    """
    rng = np.random.default_rng(seed)
    waves = sorted(df["year"].unique())
    rows = []
    for y in waves:
        sub = df[df["year"] == y]
        p = pop.by_age(y, df)
        for ind in C.INDICATORS:
            c = counts(sub[ind], sub["weight"])
            rows.append(dict(year=y, indicator=ind, n=c["n"], n_yes=c["n_yes"], source_raw=c["source_raw"],
                             source_weighted=c["estimate"],
                             estimate=poststratified_share(sub, ind, p) if c["n"] else np.nan))
    out = pd.DataFrame(rows)
    boots = {(r.year, r.indicator): [] for r in out.itertuples()}
    for _ in range(n_boot):
        b = stratified_resample(df, rng)
        for y in waves:
            p = pop.by_age(y, df)
            sub = b[b["year"] == y]
            for ind in C.INDICATORS:
                boots[(y, ind)].append(poststratified_share(sub, ind, p))
    b = [np.array(boots[(r.year, r.indicator)], float) for r in out.itertuples()]
    out["se"] = [np.nanstd(v, ddof=1) if np.isfinite(v).any() else np.nan for v in b]
    out["ci95_lo"] = [np.nanpercentile(v, 2.5) if np.isfinite(v).any() else np.nan for v in b]
    out["ci95_hi"] = [np.nanpercentile(v, 97.5) if np.isfinite(v).any() else np.nan for v in b]
    out["cbs"] = np.nan
    if benchmarks is not None:
        bm = benchmarks.set_index(["year", "indicator"])["value"]
        out["cbs"] = [bm.get((r.year, r.indicator), np.nan) for r in out.itertuples()]
    return out


def by_cohort(df) -> pd.DataFrame:
    """Share by birth-cohort decade and wave (file weights), with n, SE and 95% CI."""
    d = df.copy()
    d["cohort"] = pd.cut(d["birth_year"], C.COHORT_BINS, right=False, labels=C.COHORT_LABELS)
    rows = []
    for (y, coh), g in d.groupby(["year", "cohort"], observed=True):
        for ind in C.INDICATORS:
            c = counts(g[ind], g["weight"])
            if c["n"]:
                rows.append(dict(year=y, cohort=coh, indicator=ind, **c))
    out = pd.DataFrame(rows)
    return out.rename(columns={"estimate": "share"})


def denomination_mix(df, year=None, splits=(1900, 1960, 1980, 2030)) -> pd.DataFrame:
    """Among those who belong: denomination shares by broad birth cohort, long format with n, SE, CI."""
    year = year or df["year"].max()
    d = df[(df["year"] == year) & (df["belong"] == 1) & df["denomination"].notna()].copy()
    labels = [f"born {a}-{b - 1}" if b < 2030 else f"born {a}+" for a, b in zip(splits[:-1], splits[1:])]
    labels[0] = f"born before {splits[1]}"
    d["cohort"] = pd.cut(d["birth_year"], list(splits), right=False, labels=labels)
    rows = []
    for coh, g in d.groupby("cohort", observed=True):
        for den in sorted(d["denomination"].unique()):
            c = counts((g["denomination"] == den).astype(float), g["weight"])
            rows.append(dict(year=year, cohort=coh, denomination=den, **c))
    return pd.DataFrame(rows)
