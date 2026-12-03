"""Population age structures used to turn cohort-level rates into national figures."""
import pandas as pd


class Population:
    """Adult population counts by single year of age for selected years.

    CSV format: a column `age` plus one column per year (comment lines start with #).
    If no file is given, the survey's own (weighted) age distribution is used for
    observed years; forecasts then require a file.
    """

    def __init__(self, path: str | None = None):
        self.table = None
        if path:
            t = pd.read_csv(path, comment="#").set_index("age")
            t.columns = [int(c) for c in t.columns]
            self.table = t

    def years(self):
        return [] if self.table is None else list(self.table.columns)

    def by_age(self, year: int, sample: pd.DataFrame | None = None) -> pd.Series:
        """Counts indexed by age for `year` (nearest available year if exact one missing)."""
        if self.table is not None:
            nearest = min(self.table.columns, key=lambda y: abs(y - year))
            if abs(nearest - year) <= 1:
                return self.table[nearest].astype(float)
        if sample is None:
            raise KeyError(f"No population data for {year}")
        s = sample[sample["year"] == year]
        return s.groupby(s["age"].round().astype(int))["weight"].sum()

    def by_cohort(self, year: int, sample=None) -> pd.DataFrame:
        """Population for `year` mapped to birth year (mid-year convention: year - age - 0.5)."""
        p = self.by_age(year, sample)
        return pd.DataFrame({"age": p.index.values, "birth_year": year - p.index.values - 0.5,
                             "pop": p.values})
