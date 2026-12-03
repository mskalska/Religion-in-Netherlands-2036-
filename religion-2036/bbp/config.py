"""Definitions of the three dimensions and model settings.

Everything a user might want to change lives here, so the rest of the code
stays generic (it runs unchanged on the EVS or joint EVS/WVS trend files,
which use the same harmonised variable names).
"""

# --- The three dimensions -------------------------------------------------
# Each indicator is binary. `valid` says which raw codes are substantive answers
# (negative codes are EVS/WVS missing-value codes); `yes` turns a valid code into 1/0.
INDICATORS = {
    "believe": dict(
        var="F063",
        label="Believing",
        definition="Rates God's importance in their life at 6-10 on a 1-10 scale",
        valid=lambda x: x >= 1,
        yes=lambda x: x >= 6,
    ),
    "belong": dict(
        var="F025",
        label="Belonging",
        definition="Says they belong to a religious denomination (any)",
        valid=lambda x: x >= 0,
        yes=lambda x: x >= 1,
    ),
    "practice": dict(
        var="F028",
        label="Practice",
        definition="Attends religious services at least once a month",
        valid=lambda x: x >= 1,
        yes=lambda x: x <= 3,
    ),
}

# Alternative items kept for robustness checks (not used in the headline model).
ALT_ITEMS = {
    "believe_god_yesno": dict(var="F050", valid=lambda x: x >= 0, yes=lambda x: x == 1),
    "religious_person": dict(var="F034", valid=lambda x: x >= 1, yes=lambda x: x == 1),
}

# --- Wave-specific measurement effects -----------------------------------
# A wave-item pair listed here gets its own intercept ("house effect"), so it
# informs the cohort pattern but not the over-time trend.
# Netherlands: the 2012 WVS belonging figure (36%) is ~17 points below the CBS
# benchmark for 2012 (52-54%), while 2006 (57% vs CBS 58%) and 2022 (38% vs
# CBS 43%) are close. Attendance in the same wave matches CBS, so the problem
# is specific to the belonging question. See README, "Data quality".
HOUSE_EFFECTS = {
    "NLD": {"belong": [2012]},
}

# --- Model settings --------------------------------------------------------
COHORT_KNOTS = (1945, 1965, 1985)  # piecewise-linear cohort curve, linear beyond last knot
PERIOD_CENTRE = 2012
AGE_GROUPS = [18, 30, 45, 60, 75, 200]  # for post-stratifying observed wave estimates
COHORT_BINS = [1900, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2030]
COHORT_LABELS = ["<1930", "1930s", "1940s", "1950s", "1960s", "1970s", "1980s", "1990s", "2000s"]
MIN_AGE = 18

# Forecast scenarios: how the period trend and not-yet-observed cohorts behave.
SCENARIOS = {
    "replacement_extrapolate": dict(period="frozen", cohort="extrapolate",
        label="Generational replacement only; youngest-cohort trend continues"),
    "replacement_plateau": dict(period="frozen", cohort="plateau",
        label="Generational replacement only; new cohorts like today's youngest"),
    "trend_extrapolate": dict(period="continue", cohort="extrapolate",
        label="Within-cohort decline continues; youngest-cohort trend continues"),
    "trend_plateau": dict(period="continue", cohort="plateau",
        label="Within-cohort decline continues; new cohorts like today's youngest"),
}

N_BOOT = 500
SEED = 2036
INTERVAL = (10, 90)  # percentiles reported as the forecast range (80% interval)

ISO3_TO_NUM = {"NLD": 528, "DNK": 208, "SWE": 752, "DEU": 276, "GBR": 826, "ESP": 724,
               "FIN": 246, "NOR": 578, "CHE": 756, "CZE": 203, "SVK": 703, "SVN": 705,
               "HUN": 348, "ROU": 642, "POL": 616, "FRA": 250, "ITA": 380, "AUT": 40,
               "BEL": 56, "IRL": 372, "PRT": 620}

DENOMINATIONS = {1: "Catholic", 2: "Protestant", 3: "Orthodox", 4: "Jewish", 5: "Muslim",
                 6: "Hindu", 7: "Buddhist", 8: "Other Christian", 9: "Other"}
