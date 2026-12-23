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

DCS_TRAYS = np.array([1, 9, 18, 32, 45, 50, 55, 62, 76])
DCS_TEMPS = np.array([84.59, 96.76, 94.98, 100.66, 105.65, 105.65, 113.06, 116.26, 131.24])


def update_bottom_76_to_79():
    with open(BASE_DIR / "18_stage_scan.json", "r", encoding="utf-8") as f:
        scan = json.load(f)

    styles = [
        ("N76", "76 板", "#c0392b", "--", "o", 4.5),
        ("N77", "77 板", "#2e8b57", "-", "s", 4.2),
        ("N78", "78 板", "#d9822b", "-.", "D", 3.8),
        ("N79", "79 板", "#1f6aa5", "-", "^", 4.5),
    ]

    fig, ax = plt.subplots()
    ax.axvline(76, color="#bbbbbb", ls="--", lw=1.1, zorder=1)

    for key, label, color, ls, marker, ms in styles:
        t = np.array(scan[key]["T_profile_C"], dtype=float)
        stages = np.arange(1, len(t) + 1)
        mask = stages >= 58
        ax.plot(
            stages[mask], t[mask],
            color=color, ls=ls, lw=1.8, marker=marker, markersize=ms,
            label=label, zorder=3
        )

    mask_dcs = DCS_TRAYS >= 58
    ax.scatter(
        DCS_TRAYS[mask_dcs], DCS_TEMPS[mask_dcs],
        color="#111111", marker="*", s=110, zorder=6, label="DCS 实测"
    )

    ax.set_xlabel("理论塔板序号")
    ax.set_ylabel("温度 (°C)")
    ax.set_xlim(57.5, 79.8)
    ax.set_ylim(114.5, 150.0)
    ax.set_xticks([60, 65, 70, 76, 77, 78, 79])
    ax.set_xticklabels(["60", "65", "70", "76", "", "", "79"])
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    out = OUT_DIR / "w3_bottom_76_vs_79.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")


def update_feed_stage_comparison():
    with open(BASE_DIR / "16_full_profiles1.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    # Identify exact keys in 16_full_profiles1.json
    keys = list(data.keys())
    print("Keys in 16_full_profiles1.json:", keys)

    # Map to 45, 50, 55 on 79 stages
    t45 = np.array(data["n79_feed45"]["T_profile_C"], dtype=float) if "n79_feed45" in data else np.array(data[keys[1]]["T_profile_C"], dtype=float)
    t50 = np.array(data["n79_feed50"]["T_profile_C"], dtype=float) if "n79_feed50" in data else np.array(data[keys[2]]["T_profile_C"], dtype=float)
    t55 = np.array(data["n79_feed55"]["T_profile_C"], dtype=float) if "n79_feed55" in data else np.array(data[keys[3]]["T_profile_C"], dtype=float)

    stages = np.arange(1, len(t50) + 1)
    mask = (stages >= 30) & (stages <= 65)

    fig, ax = plt.subplots()
    ax.plot(stages[mask], t45[mask], color="#7f8c8d", ls="--", lw=1.9, label=r"45 板进料 ($\mathrm{RMSE}_9=5.67\,^\circ\mathrm{C}$)")
    ax.plot(stages[mask], t50[mask], color="#1f6aa5", ls="-", lw=2.2, label=r"50 板进料 ($\mathrm{RMSE}_9=3.88\,^\circ\mathrm{C}$)")
    ax.plot(stages[mask], t55[mask], color="#c0392b", ls=":", lw=2.2, label=r"55 板进料 ($\mathrm{RMSE}_9=4.64\,^\circ\mathrm{C}$)")

    mask_dcs = (DCS_TRAYS >= 30) & (DCS_TRAYS <= 65)
    ax.scatter(
        DCS_TRAYS[mask_dcs], DCS_TEMPS[mask_dcs],
        color="#111111", s=58, zorder=6, label="DCS 实测"
    )

    # Highlight the 3 feed-zone measured stages with light vertical error connectors / callouts
    # Stage 45: 45-feed misses by -7.5 °C
    ax.annotate(
        "-7.5 °C", xy=(45, 98.14), xytext=(39.2, 95.3),
        fontsize=9.5, color="#5f6a6a", ha="center",
        arrowprops=dict(arrowstyle="-", color="#95a5a6", lw=0.9)
    )
    # Stage 50: 45-feed misses by +10.0 °C
    ax.annotate(
        "+10.0 °C", xy=(50, 115.69), xytext=(53.0, 122.0),
        fontsize=9.5, color="#5f6a6a", ha="center",
        arrowprops=dict(arrowstyle="-", color="#95a5a6", lw=0.9)
    )
    # Stage 55: 55-feed misses by -9.8 °C
    ax.annotate(
        "-9.8 °C", xy=(55, 103.22), xytext=(60.2, 100.3),
        fontsize=9.5, color="#c0392b", ha="center",
        arrowprops=dict(arrowstyle="-", color="#c0392b", lw=0.9)
    )

    ax.set_xlabel("理论塔板序号")
    ax.set_ylabel("温度 (°C)")
    ax.set_xlim(30, 65)
    ax.set_ylim(90, 127)
    ax.set_xticks([30, 35, 40, 45, 50, 55, 60, 65])
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    out = OUT_DIR / "w3_feed_stage_comparison.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")


if __name__ == "__main__":
    update_bottom_76_to_79()
    update_feed_stage_comparison()
