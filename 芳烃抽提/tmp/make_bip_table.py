from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

OUT_DIR = Path(r"D:\资料-重整\学习资料\芳烃抽提\tmp\ppt_figs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PNG = OUT_DIR / "c0601_bip_table.png"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "axes.unicode_minus": False,
})

# Exact UNIQUAC Aij / Aji with SULFOLANE from Basis-3 (verified in full_model_c0601_report.txt & script 20)
rows = [
    ("Benzene (BZ_1*)",         "30.30",    "305.85",   "Basis-3 (.ksc)"),
    ("Toluene (Tol_1*)",        "30.30*",   "305.85*",  "BZ analog (was missing)"),
    ("Water (H2O)",             "−433.73",  "1117.13",  "Basis-3 (.ksc)"),
    ("n-Hexane (nC6_1*)",       "373.37",   "562.47",   "Basis-3 (.ksc)"),
    ("2-Methylpentane (2MP)",   "409.66",   "617.89",   "Basis-3 (.ksc)"),
    ("3-Methylpentane (3MP)",   "388.30",   "568.70",   "Basis-3 (.ksc)"),
    ("Methylcyclopentane",      "233.11",   "443.10",   "Basis-3 (.ksc)"),
    ("Cyclohexane (CH_1*)",     "198.84",   "350.23",   "Basis-3 (.ksc)"),
    ("n-Heptane (nC7_1*)",      "383.20",   "545.98",   "Basis-3 (.ksc)"),
    ("n-Pentane (nC5_1*)",      "380.86",   "609.39",   "Basis-3 (.ksc)"),
]

fig, ax = plt.subplots(figsize=(8.2, 4.4), dpi=300)
ax.axis("off")

x_comp = 0.025
x_aij = 0.435
x_aji = 0.595
x_src = 0.715

y_top = 0.93
y_hdr = 0.825
y_end = 0.095

ax.plot([0.015, 0.985], [y_top, y_top], color="black", lw=1.6, transform=ax.transAxes)
ax.plot([0.015, 0.985], [y_hdr, y_hdr], color="black", lw=1.0, transform=ax.transAxes)
ax.plot([0.015, 0.985], [y_end, y_end], color="black", lw=1.6, transform=ax.transAxes)

y_ht = (y_top + y_hdr) / 2
ax.text(x_comp, y_ht, "Component (j) with Sulfolane (i)", ha="left",   va="center", fontsize=11.0, fontweight="bold", transform=ax.transAxes)
ax.text(x_aij,  y_ht, r"$A_{ij}$ (cal/mol)",                ha="center", va="center", fontsize=11.0, fontweight="bold", transform=ax.transAxes)
ax.text(x_aji,  y_ht, r"$A_{ji}$ (cal/mol)",                ha="center", va="center", fontsize=11.0, fontweight="bold", transform=ax.transAxes)
ax.text(x_src,  y_ht, "Source",                             ha="left",   va="center", fontsize=11.0, fontweight="bold", transform=ax.transAxes)

row_ys = np.linspace(0.768, 0.145, len(rows))
dy = row_ys[0] - row_ys[1]

for idx, (y, (comp, aij, aji, src)) in enumerate(zip(row_ys, rows)):
    if idx == 3:
        ax.plot([0.015, 0.985], [y + dy / 2, y + dy / 2], color="#cccccc", lw=0.65, transform=ax.transAxes)
    ax.text(x_comp, y, comp, ha="left",   va="center", fontsize=10.3, transform=ax.transAxes)
    ax.text(x_aij,  y, aij,  ha="center", va="center", fontsize=10.3, transform=ax.transAxes)
    ax.text(x_aji,  y, aji,  ha="center", va="center", fontsize=10.3, transform=ax.transAxes)
    ax.text(x_src,  y, src,  ha="left",   va="center", fontsize=9.8, color="#333333", transform=ax.transAxes)

ax.text(0.02, 0.038,
        "*Original value was missing (−32767.0) in Basis-3 and initialized with the Sulfolane–Benzene pair.  "
        "All Bij = Bji ≈ 0 (10⁻²⁹).",
        ha="left", va="center", fontsize=8.8, style="italic", color="#444444", transform=ax.transAxes)

ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
fig.savefig(OUT_PNG, dpi=300, bbox_inches="tight", pad_inches=0.12, facecolor="white")
plt.close(fig)
print(f"Saved: {OUT_PNG}")
