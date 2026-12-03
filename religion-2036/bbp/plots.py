"""Static figures (matplotlib) for the README and the scenario page."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd

from . import config as C

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
WAVE_COLORS = ["#257de0", "#f47230", "#00b894"]  # categorical slots 1-3 (validated all-pairs)
FORECAST = "#257de0"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
                     "axes.spines.right": False, "font.family": "DejaVu Sans"})


def _pct(ax, top):
    ax.set_ylim(0, top)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def cohort_chart(cohorts: pd.DataFrame, path, country, min_n=40):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    waves = sorted(cohorts["year"].unique())
    for ax, ind in zip(axes, C.INDICATORS):
        for color, y in zip(WAVE_COLORS, waves):
            d = cohorts[(cohorts["indicator"] == ind) & (cohorts["year"] == y) & (cohorts["n"] >= min_n)]
            x = [C.COHORT_LABELS.index(c) for c in d["cohort"]]
            ax.plot(x, d["share"], color=color, lw=2, marker="o", ms=6, label=str(y),
                    mec="white", mew=1.5)
        ax.set_xticks(range(len(C.COHORT_LABELS)), C.COHORT_LABELS, rotation=45)
        ax.set_title(C.INDICATORS[ind]["label"], loc="left", color=INK, fontweight="bold", pad=16)
        ax.text(0, 1.01, C.INDICATORS[ind]["definition"], transform=ax.transAxes, fontsize=7.5,
                color=INK2, va="bottom")
        ax.set_xlabel("Birth cohort")
        _pct(ax, 0.8)
    axes[0].legend(title="Survey wave", frameon=False, loc="upper right")
    fig.suptitle(f"{country}: religiosity by birth cohort in each survey wave (cells with n≥{min_n})",
                 x=0.01, ha="left", color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def forecast_chart(waves: pd.DataFrame, fc: pd.DataFrame, path, country, benchmarks=None):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), sharey=True)
    target = int(fc["target_year"].iloc[0])
    for ax, ind in zip(axes, C.INDICATORS):
        w = waves[waves["indicator"] == ind].dropna(subset=["estimate"])
        ax.errorbar(w["year"], w["estimate"], yerr=[w["estimate"] - w["ci95_lo"], w["ci95_hi"] - w["estimate"]],
                    fmt="o", color=INK, ms=7, capsize=3, lw=1.2, label="WVS (95% CI)", zorder=3)
        if benchmarks is not None:
            b = benchmarks[benchmarks["indicator"] == ind]
            if len(b):
                ax.plot(b["year"], b["value"], "D", mfc="white", mec=INK2, ms=6, mew=1.3,
                        label="CBS official statistic", zorder=2)
        pooled = fc[(fc["indicator"] == ind) & (fc["scenario"] == "ALL (pooled)")].iloc[0]
        last = w.iloc[-1]
        ax.fill([last["year"], target, target], [last["estimate"], pooled["lo80"], pooled["hi80"]],
                color=FORECAST, alpha=0.15, lw=0, label="80% forecast range")
        ax.plot([last["year"], target], [last["estimate"], pooled["median"]], color=FORECAST, lw=2, ls="--")
        ax.plot([target], [pooled["median"]], "o", color=FORECAST, ms=8, mec="white", mew=1.5, zorder=4)
        ax.annotate(f"{pooled['median']:.0%}\n({pooled['lo80']:.0%}–{pooled['hi80']:.0%})",
                    (target, pooled["median"]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9, color=INK)
        ax.set_xlim(2003, target + 7)
        ax.set_xticks([2006, 2012, 2022, target])
        ax.set_title(C.INDICATORS[ind]["label"], loc="left", color=INK, fontweight="bold")
        _pct(ax, 0.7)
    handles, labels = {}, {}
    for ax in axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            handles.setdefault(l, h)
    fig.legend(handles.values(), handles.keys(), frameon=False, loc="lower center", ncol=4, fontsize=9)
    fig.subplots_adjust(bottom=0.2)
    fig.suptitle(f"{country}: observed shares and forecast for {target} (adults 18+)",
                 x=0.01, ha="left", color=INK, fontsize=12)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def backcast_chart(bc: pd.DataFrame, path, country):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6), sharex=False)
    rows = ["Cohort model (80% range)", "No change", "Straight line"]
    for ax, (_, r) in zip(axes, bc.iterrows()):
        ax.axvspan(r["observed_ci95_lo"], r["observed_ci95_hi"], color=INK, alpha=0.08, lw=0)
        ax.axvline(r["observed"], color=INK, lw=1.5)
        ax.text(r["observed"], 2.55, f"observed {r['observed']:.0%}", ha="center", fontsize=8, color=INK)
        ax.plot([r["model_lo80"], r["model_hi80"]], [2, 2], color=FORECAST, lw=6, alpha=0.35, solid_capstyle="round")
        ax.plot(r["model"], 2, "o", color=FORECAST, ms=9, mec="white", mew=1.5)
        ax.plot(r["no_change"], 1, "o", color=INK2, ms=8, mec="white", mew=1.5)
        ax.plot(r["straight_line"], 0, "o", color=INK2, ms=8, mec="white", mew=1.5)
        for yy, val in [(2, r["model"]), (1, r["no_change"]), (0, r["straight_line"])]:
            ax.annotate(f"{val:.0%}", (val, yy), xytext=(0, -14), textcoords="offset points",
                        ha="center", fontsize=8, color=INK2)
        ax.set_yticks([2, 1, 0], rows if ax is axes[0] else [""] * 3)
        ax.set_ylim(-0.6, 2.8)
        lo = min(r["model_lo80"], r["no_change"], r["straight_line"], r["observed_ci95_lo"]) - 0.05
        hi = max(r["model_hi80"], r["no_change"], r["straight_line"], r["observed_ci95_hi"]) + 0.05
        ax.set_xlim(max(-0.05, lo), hi)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=6, steps=[1, 2, 5, 10]))
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_title(C.INDICATORS[r["indicator"]]["label"], loc="left", color=INK, fontweight="bold")
    fig.suptitle(f"{country} back-cast: {int(bc['hidden_wave'].iloc[0])} predicted using only "
                 f"{bc['trained_on'].iloc[0].replace(',', ' + ')} (grey band = observed 95% CI)",
                 x=0.01, ha="left", color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def durkheim_chart(comp: pd.DataFrame, fc: pd.DataFrame, mix: pd.DataFrame, path, country, target):
    """Durkheim 'nothing changes' vs the model scenarios, one panel per dimension."""
    DURK = "#f47230"
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.0))
    rows = [("Observed 2022", None), ("Durkheim: nothing changes", "durk"),
            ("Replacement only", "replacement_plateau"), ("Within-cohort decline continues", "trend_plateau"),
            ("Forecast: 4 model scenarios", "ALL (pooled)"), ("All 5 scenarios pooled", "mix")]
    ys = list(range(len(rows)))[::-1]
    for ax, (_, r) in zip(axes, comp.iterrows()):
        ind = r["indicator"]
        d_lo = r["durkheim_2036"] - 1.2816 * r["durkheim_se"]
        d_hi = r["durkheim_2036"] + 1.2816 * r["durkheim_se"]
        for (label, key), y in zip(rows, ys):
            if key is None:
                med, lo, hi, col = r["durkheim_2036"], d_lo, d_hi, INK
            elif key == "durk":
                med, lo, hi, col = r["durkheim_2036"], d_lo, d_hi, DURK
            elif key == "mix":
                m = mix[mix["indicator"] == ind].iloc[0]
                med, lo, hi, col = m["median"], m["lo80"], m["hi80"], INK2
            else:
                f = fc[(fc["indicator"] == ind) & (fc["scenario"] == key)].iloc[0]
                med, lo, hi, col = f["median"], f["lo80"], f["hi80"], FORECAST
            ax.plot([lo, hi], [y, y], color=col, lw=6, alpha=0.3, solid_capstyle="round")
            ax.plot(med, y, "o", color=col, ms=8, mec="white", mew=1.5)
            ax.annotate(f"{med:.0%}", (hi, y), xytext=(6, 0), textcoords="offset points",
                        va="center", fontsize=8, color=INK2)
        ax.axvline(r["durkheim_2036"], color=DURK, lw=1, ls=":")
        ax.set_yticks(ys, [l for l, _ in rows] if ax is axes[0] else [""] * len(rows))
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.05 if d_hi > 0.2 else 0.02))
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_xlim(min(comp_lo(fc, ind), d_lo) - 0.03, d_hi + 0.06)
        ax.set_title(C.INDICATORS[ind]["label"], loc="left", color=INK, fontweight="bold")
    fig.suptitle(f"{country} {target}: Durkheim stability vs the cohort forecast (dot = median, bar = 80% range)",
                 x=0.01, ha="left", color=INK, fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def comp_lo(fc, ind):
    return fc.loc[fc["indicator"] == ind, "lo80"].min()
