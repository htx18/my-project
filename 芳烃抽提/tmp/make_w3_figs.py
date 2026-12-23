# -*- coding: utf-8 -*-
"""
make_w3_figs.py
Clean 4:3 publication-style figures from 16_full_profiles1.json (no titles, no gridlines, large fonts):
  1. w3_feed_stage_comparison.png  (Continuous 79-stage T profile: Feed 45 vs 50 vs 55 vs DCS)
  2. w3_bottom_76_vs_79.png        (Zoomed bottom stages 58..79: 76-stage vs 79-stage vs DCS TI06019)
"""

import os
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Arial", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.linewidth"] = 1.2
plt.rcParams["xtick.direction"] = "in"
plt.rcParams["ytick.direction"] = "in"
plt.rcParams["xtick.major.size"] = 5
plt.rcParams["ytick.major.size"] = 5
plt.rcParams["xtick.labelsize"] = 12
plt.rcParams["ytick.labelsize"] = 12
plt.rcParams["axes.labelsize"] = 13.5
plt.rcParams["legend.fontsize"] = 11

TMP_DIR = r"D:\资料-重整\学习资料\芳烃抽提\tmp"
OUT_DIR = os.path.join(TMP_DIR, "ppt_figs")
os.makedirs(OUT_DIR, exist_ok=True)

with open(os.path.join(TMP_DIR, "16_full_profiles1.json"), "r", encoding="utf-8") as f:
    data = json.load(f)

DCS_TRAYS = [1, 9, 18, 32, 45, 50, 55, 62, 76]
DCS_TEMPS = [84.59, 96.76, 94.98, 100.66, 105.65, 105.65, 113.06, 116.26, 131.24]

C_BLK  = "#1F1F1F"
C_BLUE = "#2471A3"
C_RED  = "#C0392B"
C_GRAY = "#7F8C8D"


def clean_ax(ax):
    ax.grid(False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def make_feed_stage_fig():
    t45 = data["test_79"]["T_profile_C"]
    t50 = data["feed_50"]["T_profile_C"]
    t55 = data["feed_55"]["T_profile_C"]
    s79 = list(range(1, 80))

    fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
    ax.plot(s79, t45, "--", color=C_GRAY, lw=1.8, label="45 板进料")
    ax.plot(s79, t50, "-",  color=C_BLUE, lw=2.3, label="50 板进料")
    ax.plot(s79, t55, ":",  color=C_RED,  lw=1.9, label="55 板进料")
    ax.scatter(DCS_TRAYS, DCS_TEMPS, c=C_BLK, s=46, zorder=6, label="DCS 实测")

    ax.set_xlabel("理论塔板序号")
    ax.set_ylabel("温度 (°C)")
    ax.set_xlim(0, 81)
    ax.set_ylim(80, 152)
    clean_ax(ax)
    ax.legend(loc="upper left", frameon=False)

    out = os.path.join(OUT_DIR, "w3_feed_stage_comparison.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)
    print("Saved:", out)


def make_bottom_zoom_fig():
    t76 = data["baseline_76"]["T_profile_C"]
    t79 = data["feed_50"]["T_profile_C"]

    fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
    ax.plot(list(range(58, 77)), t76[57:], "o--", color=C_RED,  lw=2.0, ms=4.5, label="76 板")
    ax.plot(list(range(58, 80)), t79[57:], "^-",  color=C_BLUE, lw=2.2, ms=4.8, label="79 板 (50板进料)")
    ax.scatter([62, 76], [116.26, 131.24], c=C_BLK, s=80, marker="*", zorder=6, label="DCS 实测")

    ax.axvline(76, color="#BDC3C7", linestyle="--", lw=1.1, zorder=0)
    ax.set_xlabel("理论塔板序号")
    ax.set_ylabel("温度 (°C)")
    ax.set_xlim(57.5, 80.0)
    ax.set_ylim(114, 150)
    ax.set_xticks([60, 65, 70, 76, 79])
    clean_ax(ax)
    ax.legend(loc="upper left", frameon=False)

    out = os.path.join(OUT_DIR, "w3_bottom_76_vs_79.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    make_feed_stage_fig()
    make_bottom_zoom_fig()
