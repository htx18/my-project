import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = Path(r"D:\资料-重整\学习资料\芳烃抽提\tmp")
OUT_DIR = BASE_DIR / "ppt_figs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Clean academic/PPT style: 4:3, no titles, no gridlines, no top/right spines, inward ticks
plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "figure.figsize": (6.0, 4.5),
    "figure.dpi": 300,
    "axes.labelsize": 13.5,
    "xtick.labelsize": 12,
    "ytick.labelsize": 12,
    "legend.fontsize": 10.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 1.1,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.major.size": 5,
    "ytick.major.size": 5,
    "xtick.major.width": 1.0,
    "ytick.major.width": 1.0,
    "axes.grid": False,
})

DCS_TRAYS = [1, 9, 18, 32, 45, 50, 55, 62, 76]
DCS_TEMPS = [84.59, 96.76, 94.98, 100.66, 105.65, 105.65, 113.06, 116.26, 131.24]
DCS_BOTT_STAGE = 77
DCS_BOTT_TEMP = 174.66


def fig1_n77_profile_compare():
    with open(BASE_DIR / "18_stage_scan.json", "r", encoding="utf-8") as f:
        scan = json.load(f)
    with open(BASE_DIR / "19_best_profile.json", "r", encoding="utf-8") as f:
        best = json.load(f)

    t_base = np.array(scan["N77"]["T_profile_C"], dtype=float)
    t_best = np.array(best["T_profile_C"], dtype=float)
    stages = np.arange(1, len(t_best) + 1)

    fig, ax = plt.subplots()
    ax.plot(stages, t_base, color="#1f6aa5", lw=2.0, label="基准 (f=1.0, 苯=0.14%)")
    ax.plot(stages, t_best, color="#c0392b", lw=2.0, ls="-", label="校正 (f=0.95, 苯=18.4%)")
    ax.scatter(DCS_TRAYS, DCS_TEMPS, color="#222222", s=38, zorder=5, label="DCS 塔板")
    ax.scatter(
        [DCS_BOTT_STAGE], [DCS_BOTT_TEMP],
        facecolor="white", edgecolor="#222222", linewidth=1.6,
        marker="D", s=48, zorder=6, label="DCS 塔底出料"
    )

    ax.set_xlabel("塔板序号")
    ax.set_ylabel("温度 (°C)")
    ax.set_xlim(0, 80)
    ax.set_ylim(75, 185)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    out = OUT_DIR / "w3_n77_profile_compare.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")


def fig2_tbott_vs_bz_tradeoff():
    tbott, bz, rmse9, trial = [], [], [], []
    with open(BASE_DIR / "19_trials.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            trial.append(int(row["trial"]))
            tbott.append(float(row["T_bott"]))
            bz.append(float(row["raff_bz_wt"]))
            rmse9.append(float(row["rmse_9trays_C"]))

    tbott = np.array(tbott)
    bz = np.array(bz)
    trial = np.array(trial)

    fig, ax = plt.subplots()
    mask_other = (trial != 1) & (trial != 36)
    ax.scatter(
        tbott[mask_other], bz[mask_other],
        color="#4a7c9b", alpha=0.82, s=46, edgecolors="white", linewidth=0.5,
        label="其余采样点 (n=34)", zorder=3
    )

    # Highlight Trial 1 (baseline) and Trial 36 (best RMSE10)
    i1 = np.where(trial == 1)[0][0]
    i36 = np.where(trial == 36)[0][0]
    ax.scatter([tbott[i1]], [bz[i1]], color="#2e8b57", s=85, marker="s", zorder=5, label="基准点 (#1)")
    ax.scatter([tbott[i36]], [bz[i36]], color="#c0392b", s=95, marker="^", zorder=5, label=r"最低 $\mathrm{RMSE}_{10}$ (#36)")

    # Reference line: DCS TI06022
    ax.axvline(DCS_BOTT_TEMP, color="#555555", ls="--", lw=1.2, zorder=1)
    ax.text(DCS_BOTT_TEMP - 1.2, 20.6, "TI06022", ha="right", va="top", fontsize=10.5, color="#444444")

    # Reference line: Raffinate benzene DCS online value (0.48 wt%)
    ax.axhline(1.8, color="#888888", ls=":", lw=1.1, zorder=1)
    ax.text(112.5, 2.3, "1.8 wt%", ha="left", va="bottom", fontsize=10.0, color="#666666")

    ax.set_xlabel("塔底出料温度 (°C)")
    ax.set_ylabel("抽余油含苯量 (wt%)")
    ax.set_xlim(108, 196)
    ax.set_ylim(-1.0, 22.5)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    out = OUT_DIR / "w3_tbott_vs_bz_tradeoff.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")


def fig3_stage_scan_rmse():
    with open(BASE_DIR / "18_stage_scan.json", "r", encoding="utf-8") as f:
        scan = json.load(f)

    keys = ["N76", "N77", "N78", "N79"]
    labels = ["76", "77", "78", "79"]
    rmse9 = [scan[k]["RMSE_9"] for k in keys]
    rmse10 = [scan[k]["RMSE_10"] for k in keys]

    x = np.arange(len(keys))
    w = 0.34

    fig, ax = plt.subplots()
    b1 = ax.bar(x - w / 2, rmse9, width=w, color="#1f6aa5", label=r"$\mathrm{RMSE}_9$ (不含塔底出料)")
    b2 = ax.bar(x + w / 2, rmse10, width=w, color="#d9822b", label=r"$\mathrm{RMSE}_{10}$ (含塔底出料)")

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2, h + 0.22,
                f"{h:.2f}", ha="center", va="bottom", fontsize=10.5, color="#222222"
            )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlabel("理论板数 N")
    ax.set_ylabel("温度均方根误差 (°C)")
    ax.set_ylim(0, 13.0)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    out = OUT_DIR / "w3_stage_scan_rmse.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")


if __name__ == "__main__":
    fig1_n77_profile_compare()
    fig2_tbott_vs_bz_tradeoff()
    fig3_stage_scan_rmse()
