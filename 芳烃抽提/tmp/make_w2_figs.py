# -*- coding: utf-8 -*-
import os, csv, numpy as np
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
labels = [r"$A_{\mathrm{sb}}$", r"$A_{\mathrm{bs}}$", r"$A_{\mathrm{sh}}$", r"$A_{\mathrm{hs}}$"]
init_v = [30.302, 305.846, 373.366, 562.470]
true_v = [34.847, 259.969, 317.361, 646.840]
inv_v  = [34.692, 256.449, 411.709, 520.408]
r_init = [i / t for i, t in zip(init_v, true_v)]
r_inv  = [v / t for v, t in zip(inv_v, true_v)]

x = np.arange(4)
w = 0.28
fig, ax = plt.subplots(figsize=(6.0, 4.5), dpi=300)
ax.bar(x - w / 2, r_init, w, color="#95A5A6", alpha=0.85, label="初始值")
ax.bar(x + w / 2, r_inv,  w, color="#2471A3", alpha=0.90, label="反推值")
ax.axhline(1.0, color="#C0392B", linestyle="--", lw=1.4, label="隐藏真值")
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=13)
ax.set_ylabel("参数值 / 隐藏真值")
ax.set_ylim(0, 1.55)
ax.grid(False)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.legend(loc="upper left", frameon=False)
fig.savefig(os.path.join(OUT_DIR, "w2_synthetic_bip_recovery.png"), bbox_inches="tight", facecolor="white", pad_inches=0.08)
plt.close(fig)
print("OK")
