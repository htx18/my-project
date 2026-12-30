import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = Path(r"D:\资料-重整\学习资料\芳烃抽提\tmp")
OUT_DIR = BASE_DIR / "ppt_figs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "figure.figsize": (6.0, 4.5),
    "figure.dpi": 300,
    "axes.labelsize": 13.0,
    "xtick.labelsize": 11.5,
    "ytick.labelsize": 11.5,
    "legend.fontsize": 10.0,
    "axes.spines.top": False,
    "axes.linewidth": 1.1,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.major.size": 5,
    "ytick.major.size": 5,
    "xtick.major.width": 1.0,
    "ytick.major.width": 1.0,
    "axes.grid": False,
})

DCS_TRAYS = np.array([1, 9, 18, 32, 45, 50, 55, 62, 76])
DCS_TEMPS = np.array([81.8, 94.1, 94.4, 105.2, 106.7, 111.1, 115.2, 116.4, 130.4])
DCS_TBOTT = 169.1
DCS_BZ = 0.4785


def fig1_h2o_sweep():
    h2o, t76, tbott, bz = [], [], [], []
    with open(BASE_DIR / "25_grid.csv", "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if abs(float(row["boilup"]) - 0.45) < 1e-6:
                h2o.append(float(row["h2o_solv_wt"]))
                t76.append(float(row["T76"]))
                tbott.append(float(row["T_bott"]))
                bz.append(float(row["raff_bz_wt"]))

    order = np.argsort(h2o)
    h2o = np.array(h2o)[order]
    t76 = np.array(t76)[order]
    tbott = np.array(tbott)[order]
    bz = np.array(bz)[order]

    fig, ax1 = plt.subplots()
    l1, = ax1.plot(h2o, tbott, color="#c0392b", lw=2.0, marker="o", ms=6, label=r"$T_{\mathrm{bott}}$")
    l2, = ax1.plot(h2o, t76, color="#1f6aa5", lw=2.0, marker="s", ms=5.5, label=r"$T_{76}$")

    ax1.axhline(DCS_TBOTT, color="#c0392b", ls="--", lw=1.0, alpha=0.55)
    ax1.text(3.33, DCS_TBOTT - 1.5, "169.1 °C", ha="right", va="top", fontsize=9.5, color="#c0392b")
    ax1.axhline(130.4, color="#1f6aa5", ls="--", lw=1.0, alpha=0.55)
    ax1.text(2.40, 128.6, "130.4 °C", ha="center", va="top", fontsize=9.5, color="#1f6aa5")

    ax1.set_xlabel("贫溶剂含水量 (wt%)")
    ax1.set_ylabel("温度 (°C)")
    ax1.set_xlim(0.3, 3.45)
    ax1.set_ylim(120, 185)
    ax1.spines["right"].set_visible(False)

    ax2 = ax1.twinx()
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(True)
    ax2.spines["right"].set_linewidth(1.1)
    ax2.tick_params(direction="in", labelsize=11.5, length=5, width=1.0)
    l3, = ax2.plot(h2o, bz, color="#2e8b57", lw=1.9, ls="--", marker="^", ms=6, label="抽余油含苯")
    ax2.axhline(DCS_BZ, color="#2e8b57", ls=":", lw=1.0, alpha=0.6)
    ax2.set_ylabel("抽余油含苯量 (wt%)", color="#2e8b57")
    ax2.tick_params(axis="y", colors="#2e8b57")
    ax2.set_ylim(-0.08, 1.35)

    lines = [l1, l2, l3]
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, frameon=False, loc="upper right", bbox_to_anchor=(0.98, 0.99))

    fig.tight_layout()
    out = OUT_DIR / "w4_h2o_sweep_tradeoff.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")


def fig2_profile_compare():
    with open(BASE_DIR / "22_profile.json", "r", encoding="utf-8") as f:
        p22 = json.load(f)
    with open(BASE_DIR / "25_best_profile.json", "r", encoding="utf-8") as f:
        p25 = json.load(f)

    t22 = np.array(p22["T_profile_C"], dtype=float)
    s22 = np.arange(1, len(t22) + 1)

    t25 = np.array(p25["T_profile_C"], dtype=float)
    s25 = np.arange(1, len(t25) + 1)

    fig, ax = plt.subplots()
    ax.spines["right"].set_visible(False)

    ax.plot(s22, t22, color="#7f8c8d", ls="--", lw=1.9, label="N=76, 含水 3.25%")
    ax.plot(s25, t25, color="#c0392b", ls="-", lw=2.1, label="N=77, 含水 1.00%")
    ax.scatter(DCS_TRAYS, DCS_TEMPS, color="#1a1a1a", s=40, zorder=5, label="DCS 塔板")
    ax.scatter([77], [DCS_TBOTT], facecolor="white", edgecolor="#1a1a1a", lw=1.6, marker="D", s=50, zorder=6, label="DCS 塔底出料")

    # Honest callout for Stage 5 numerical dip (42.0 C) clipped below ylim
    ax.annotate(
        "第5板: 42.0 °C", xy=(5, 73.0), xytext=(11.5, 76.5),
        fontsize=9.2, color="#c0392b", va="center",
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.0)
    )

    ax.set_xlabel("塔板序号")
    ax.set_ylabel("温度 (°C)")
    ax.set_xlim(0, 80)
    ax.set_ylim(72, 180)
    ax.legend(frameon=False, loc="upper left")

    fig.tight_layout()
    out = OUT_DIR / "w4_dcs0513_profile_compare.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")


if __name__ == "__main__":
    fig1_h2o_sweep()
    fig2_profile_compare()
