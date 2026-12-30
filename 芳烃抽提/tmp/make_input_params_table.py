from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

OUT_DIR = Path(r"D:\资料-重整\学习资料\芳烃抽提\tmp\ppt_figs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PNG = OUT_DIR / "c0601_input_params_table.png"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "axes.unicode_minus": False,
})

# Concise, high-signal input parameters for the verified 2026/5/13 N=77 baseline
# Columns: Category | Parameter | Value | Source
rows = [
    ("Structure", "Theoretical stages (N)",       "77 (76 + 1 virtual)",      "Manual p. 17; stage scan"),
    ("",          "Solvent / C6 feed stage",      "9 / 50",                   "DCS UOV003; feed scan"),
    ("",          "Top / bottom pressure",        "151.3 / 221.3 kPa*",       "DCS PIC06003 / PI06009"),
    ("Streams",   "C6 feed flow, temperature",    "56.70 t/h, 98.0 °C",       "DCS FIC06007, TIC06004"),
    ("",          "Lean solvent flow, temp.",     "184.20 t/h, 94.7 °C",      "DCS FIC06004, TIC06009"),
    ("",          "Bottoms draw rate",            "205.50 t/h",               "DCS FIC06015"),
    ("",          "Reflux ratio / boilup ratio",  "0.267 / 0.30",             "DCS ratio / default (.ksc)"),
    ("Feed",      "Benzene / Toluene",            "20.51 / 18.11 wt%",        "DCS online analyzer"),
    ("",          "C6 non-aromatics",             "37.63 wt%",                "DCS online analyzer"),
    ("",          "C7+ non-aromatics / C5",       "23.10 / 0.65 wt%",         "DCS online analyzer"),
    ("Solvent",   "Sulfolane / Water",            "99.00 / 1.00 wt%",         "Water sweep (spec ≤ 2.0%)"),
    ("Thermo.",   "Property package",             "UNIQUAC–PR (Basis-3)",     "Original .ksc"),
    ("",          "Sulfolane–Toluene BIP",        "30.30 / 305.85 (analog)",  "Filled from Benzene pair"),
]

# Group separator indices (draw subtle hairline BEFORE these row indices)
group_breaks = {3, 7, 10, 11}

fig, ax = plt.subplots(figsize=(8.8, 5.1), dpi=300)
ax.axis("off")

# Column anchor x positions
x_cat = 0.02
x_par = 0.165
x_val = 0.465
x_src = 0.720

y_top = 0.94
y_hdr = 0.855
y_end = 0.075

# Three-line academic rules
ax.plot([0.015, 0.985], [y_top, y_top], color="black", lw=1.6, transform=ax.transAxes)
ax.plot([0.015, 0.985], [y_hdr, y_hdr], color="black", lw=1.0, transform=ax.transAxes)
ax.plot([0.015, 0.985], [y_end, y_end], color="black", lw=1.6, transform=ax.transAxes)

# Headers
y_ht = (y_top + y_hdr) / 2
ax.text(x_cat, y_ht, "Category",  ha="left", va="center", fontsize=11.5, fontweight="bold", transform=ax.transAxes)
ax.text(x_par, y_ht, "Parameter", ha="left", va="center", fontsize=11.5, fontweight="bold", transform=ax.transAxes)
ax.text(x_val, y_ht, "Value",     ha="left", va="center", fontsize=11.5, fontweight="bold", transform=ax.transAxes)
ax.text(x_src, y_ht, "Source",    ha="left", va="center", fontsize=11.5, fontweight="bold", transform=ax.transAxes)

row_ys = np.linspace(0.805, 0.120, len(rows))
dy = (row_ys[0] - row_ys[1]) if len(row_ys) > 1 else 0.05

for idx, (y, (cat, par, val, src)) in enumerate(zip(row_ys, rows)):
    if idx in group_breaks:
        y_line = y + dy / 2
        ax.plot([0.015, 0.985], [y_line, y_line], color="#cccccc", lw=0.65, transform=ax.transAxes)
    if cat:
        ax.text(x_cat, y, cat, ha="left", va="center", fontsize=10.5, fontweight="bold", transform=ax.transAxes)
    ax.text(x_par, y, par, ha="left", va="center", fontsize=10.5, transform=ax.transAxes)
    ax.text(x_val, y, val, ha="left", va="center", fontsize=10.5, transform=ax.transAxes)
    ax.text(x_src, y, src, ha="left", va="center", fontsize=10.0, color="#333333", transform=ax.transAxes)

# Footnote for pressure note
ax.text(0.02, 0.028,
        "*Absolute pressure (gauge + 101.3 kPa). Default .ksc column profile (149.9 / 236.1 kPa) was retained during solve.",
        ha="left", va="center", fontsize=8.8, style="italic", color="#444444", transform=ax.transAxes)

ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
fig.savefig(OUT_PNG, dpi=300, bbox_inches="tight", pad_inches=0.12, facecolor="white")
plt.close(fig)
print(f"Saved: {OUT_PNG}")
