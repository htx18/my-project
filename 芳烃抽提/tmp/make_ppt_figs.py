# -*- coding: utf-8 -*-
"""
make_ppt_figs.py
Clean, standalone 4:3 academic figures for PPT slides (NO titles, NO gridlines,
NO marketing words, NO cluttered scatter noise, large readable fonts).
Outputs in D:\资料-重整\学习资料\芳烃抽提\tmp\ppt_figs\:
  - p3_rmse_convergence.png   (Slide 3: Calibration convergence)
  - p4_tray_temperature.png   (Slide 4: 9-tray temperature profile)
  - p4_bip_comparison.png     (Slide 4: 6-dim BIP relative change)
"""

import os
import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Clean serif/sans pairing: Times New Roman / Arial for numbers & English, SimSun / YaHei for Chinese
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Arial", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.linewidth"] = 1.2
plt.rcParams["xtick.direction"] = "in"
plt.rcParams["ytick.direction"] = "in"
plt.rcParams["xtick.major.size"] = 5.0
plt.rcParams["ytick.major.size"] = 5.0
plt.rcParams["xtick.major.width"] = 1.1
plt.rcParams["ytick.major.width"] = 1.1
plt.rcParams["xtick.labelsize"] = 12
plt.rcParams["ytick.labelsize"] = 12
plt.rcParams["axes.labelsize"] = 13.5
plt.rcParams["legend.fontsize"] = 11

TMP_DIR = r"D:\资料-重整\学习资料\芳烃抽提\tmp"
OUT_DIR = os.path.join(TMP_DIR, "ppt_figs")
os.makedirs(OUT_DIR, exist_ok=True)

C_BLK  = "#1F1F1F"
C_RED  = "#C0392B"
C_BLUE = "#2471A3"
C_GRAY = "#95A5A6"

DCS_TRAYS = [1, 9, 18, 32, 45, 50, 55, 62, 76]
DCS_TEMPS = [84.59, 96.76, 94.98, 100.66, 105.65, 105.65, 113.06, 116.26, 174.66]

R1_TRAYS = [1, 9, 32, 50, 76]
R1_BEST  = [89.02, 104.30, 110.20, 119.21, 161.80]
R2_BASE  = [85.52, 96.95, 99.21, 101.48, 92.04, 116.73, 119.38, 121.01, 145.35]

BIP_LABELS = [r"$A_{\mathrm{sb}}$", r"$A_{\mathrm{bs}}$", r"$A_{\mathrm{sh}}$",
              r"$A_{\mathrm{hs}}$", r"$A_{\mathrm{s2m}}$", r"$A_{\mathrm{2ms}}$"]
BIP_INIT = [30.3021, 305.8456, 373.3656, 562.4696, 409.6644, 617.8942]
BIP_R1   = [35.2031, 267.9980, 317.1308, 1054.7560, 502.9188, 904.0007]
BIP_R2   = [34.0965, 189.4183, 206.3730, 912.0023, 244.2821, 588.5944]


def load_csv(path):
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def clean_ax(ax):
    ax.grid(False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def make_p3_convergence():
    r1_rows = load_csv(os.path.join(TMP_DIR, "10_true_bip_calib_trials.csv"))
    r2_rows = load_csv(os.path.join(TMP_DIR, "13_true_bip_calib_v2_trials.csv"))

    t1 = [int(r["trial"]) for r in r1_rows]
    rmse1 = [float(r["rmse_T_C"]) for r in r1_rows]
    t2 = [int(r["trial"]) for r in r2_rows]
    rmse2 = [float(r["rmse_T_C"]) for r in r2_rows]

    best1, cur = [], 999.0
    for v in rmse1:
        cur = min(cur, v)
        best1.append(cur)
    best2, cur = [], 999.0
    for v in rmse2:
        cur = min(cur, v)
        best2.append(cur)

    fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
    ax.plot(t1, best1, "-", color=C_RED, lw=2.4, label="第一轮 (199.8 t/h)")
    ax.plot(t2, best2, "-", color=C_BLUE, lw=2.4, label="第二轮 (193.3 t/h)")

    ax.set_xlabel("迭代次数")
    ax.set_ylabel("塔板温度 RMSE (°C)")
    ax.set_xlim(0, 52)
    ax.set_ylim(8.8, 12.6)
    clean_ax(ax)
    ax.legend(loc="upper right", frameon=False)

    out = os.path.join(OUT_DIR, "p3_rmse_convergence.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)
    print("Saved:", out)


def make_p4_profile():
    fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
    ax.plot(DCS_TRAYS, DCS_TEMPS, "o-", color=C_BLK, lw=2.2, ms=6.5, label="DCS 实测")
    ax.plot(R1_TRAYS, R1_BEST, "s--", color=C_RED, lw=2.0, ms=6.0, label="第一轮 (199.8 t/h)")
    ax.plot(DCS_TRAYS, R2_BASE, "^-", color=C_BLUE, lw=2.0, ms=6.5, label="第二轮 (193.3 t/h)")

    ax.set_xlabel("理论塔板数")
    ax.set_ylabel("温度 (°C)")
    ax.set_xlim(-2, 79)
    ax.set_ylim(78, 184)
    ax.set_xticks([1, 18, 32, 45, 62, 76])
    clean_ax(ax)
    ax.legend(loc="upper left", frameon=False)

    out = os.path.join(OUT_DIR, "p4_tray_temperature.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)
    print("Saved:", out)


def make_p4_bip():
    x = np.arange(len(BIP_LABELS))
    w = 0.28
    r1 = [b / a for a, b in zip(BIP_INIT, BIP_R1)]
    r2 = [b / a for a, b in zip(BIP_INIT, BIP_R2)]

    fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
    ax.bar(x - w / 2, r1, w, color=C_RED, alpha=0.88, label="第一轮 (199.8 t/h)")
    ax.bar(x + w / 2, r2, w, color=C_BLUE, alpha=0.88, label="第二轮 (193.3 t/h)")
    ax.axhline(1.0, color=C_GRAY, linestyle="--", lw=1.2)

    ax.set_xticks(x)
    ax.set_xticklabels(BIP_LABELS, fontsize=12.5)
    ax.set_ylabel("标定值 / 初始值")
    ax.set_ylim(0, 2.2)
    clean_ax(ax)
    ax.legend(loc="upper left", frameon=False)

    out = os.path.join(OUT_DIR, "p4_bip_comparison.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    make_p3_convergence()
    make_p4_profile()
    make_p4_bip()
