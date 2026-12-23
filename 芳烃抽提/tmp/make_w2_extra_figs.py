# -*- coding: utf-8 -*-
"""
make_w2_extra_figs.py
Generate 2 additional clean 4:3 PPT figures from 14_c0601_structure_check & 15_synthetic_bip_inversion:
  1. w2_tray_error_after_fix.png    (Per-tray temperature residual Sim - DCS after fixing T76 -> 131.24C)
  2. w2_synthetic_bz_prediction.png (Unobserved Raffinate Benzene prediction in Case A & Case B)
"""

import os
import numpy as np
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

OUT_DIR = r"D:\资料-重整\学习资料\芳烃抽提\tmp\ppt_figs"
os.makedirs(OUT_DIR, exist_ok=True)

C_BLUE = "#2471A3"
C_RED  = "#C0392B"
C_GRAY = "#95A5A6"
C_BLK  = "#1F1F1F"


def make_tray_error_fig():
    trays = ["1", "9", "18", "32", "45", "50", "55", "62", "76"]
    errs  = [0.89, 0.11, 4.10, 1.01, -13.50, 11.14, 6.34, 4.76, 14.08]
    colors = [C_RED if abs(e) > 10.0 else C_BLUE for e in errs]

    x = np.arange(len(trays))
    fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
    ax.bar(x, errs, width=0.58, color=colors, alpha=0.88)
    ax.axhline(0.0, color=C_BLK, lw=1.0)

    ax.set_xticks(x)
    ax.set_xticklabels(trays)
    ax.set_xlabel("理论塔板序号")
    ax.set_ylabel("温度偏差 Sim - DCS (°C)")
    ax.set_ylim(-17, 17)
    ax.grid(False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    out = os.path.join(OUT_DIR, "w2_tray_error_after_fix.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)
    print("Saved:", out)


def make_bz_prediction_fig():
    cases = ["工况 A", "工况 B"]
    bz_init = [0.2375, 0.7283]
    bz_inv  = [0.1335, 0.4420]
    bz_true = [0.1350, 0.4510]

    x = np.arange(len(cases))
    w = 0.22
    fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
    ax.bar(x - w, bz_init, w, color=C_GRAY, alpha=0.85, label="初始预测")
    ax.bar(x,     bz_inv,  w, color=C_BLUE, alpha=0.90, label="反推预测")
    ax.bar(x + w, bz_true, w, color=C_RED,  alpha=0.88, label="隐藏真值")

    ax.set_xticks(x)
    ax.set_xticklabels(cases, fontsize=12.5)
    ax.set_ylabel("抽余油含苯量 (wt%)")
    ax.set_ylim(0, 0.88)
    ax.grid(False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", frameon=False)

    out = os.path.join(OUT_DIR, "w2_synthetic_bz_prediction.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    make_tray_error_fig()
    make_bz_prediction_fig()
