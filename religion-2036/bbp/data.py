"""Load the EVS/WVS trend file and harmonise one country's records."""
import numpy as np
import pandas as pd
import pyreadstat

from . import config as C

BASE_COLS = ["S001", "S003", "COUNTRY_ALPHA", "S020", "S017", "X002", "X003"]


def load_country(sav_path: str, iso3: str) -> pd.DataFrame:
    """Return one row per adult respondent with 0/1 indicators.

    Columns: year, birth_year, age, weight, study, and one column per indicator
    (NaN where the item was not asked or not answered).
    """
    return harmonise(read_raw(sav_path), iso3, sav_path)


def read_raw(sav_path: str) -> pd.DataFrame:
    """Read only the columns the pipeline needs (all countries)."""
    _, meta = pyreadstat.read_sav(sav_path, metadataonly=True)
    available = set(meta.column_names)
    item_vars = {d["var"] for d in C.INDICATORS.values()} | {d["var"] for d in C.ALT_ITEMS.values()}
    cols = [c for c in BASE_COLS + sorted(item_vars) if c in available]
    raw, _ = pyreadstat.read_sav(sav_path, usecols=cols)
    return raw


def harmonise(raw: pd.DataFrame, iso3: str, sav_path: str = "") -> pd.DataFrame:
    """One country's adult respondents with 0/1 indicators (see load_country)."""
    if "COUNTRY_ALPHA" in raw:
        raw = raw[raw["COUNTRY_ALPHA"].astype(str).str.strip() == iso3]
    else:
        raw = raw[raw["S003"] == C.ISO3_TO_NUM[iso3]]
    if raw.empty:
        raise ValueError(f"No respondents for {iso3} in {sav_path}. "
                         "Note: the WVS-only trend file has no EVS-only countries such as Denmark.")

    out = pd.DataFrame(index=raw.index)
    out["year"] = raw["S020"].astype(int)
    by = raw["X002"].where(raw["X002"] > 1850)
    age = raw["X003"].where(raw["X003"] > 0)
    out["birth_year"] = by.fillna(out["year"] - age)
    out["age"] = age.fillna(out["year"] - by)
    w = raw["S017"] if "S017" in raw else pd.Series(1.0, index=raw.index)
    out["weight"] = w.where(w > 0, 1.0).fillna(1.0)
    out["study"] = raw["S001"].map({1: "EVS", 2: "WVS"}) if "S001" in raw else "?"

    for name, d in {**C.INDICATORS, **C.ALT_ITEMS}.items():
        if d["var"] not in raw:
            out[name] = np.nan
            continue
        x = raw[d["var"]]
        out[name] = np.where(d["valid"](x), d["yes"](x).astype(float), np.nan)

    # Denomination (major groups) for those who belong, for descriptive tables.
    if "F025" in raw:
        out["denomination"] = raw["F025"].map(C.DENOMINATIONS)
    out = out[(out["age"] >= C.MIN_AGE) & out["birth_year"].notna()].copy()
    # Weights normalised to mean 1 within each wave.
    out["weight"] = out["weight"] / out.groupby("year")["weight"].transform("mean")
    return out.reset_index(drop=True)


def waves_with(df: pd.DataFrame, indicator: str, min_share: float = 0.5) -> list:
    """Waves in which the item was actually asked (at least `min_share` valid)."""
    share = df[indicator].notna().groupby(df["year"]).mean()
    return sorted(share[share >= min_share].index.tolist())
