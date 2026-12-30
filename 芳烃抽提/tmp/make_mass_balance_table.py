from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties

OUT_DIR = Path(r"D:\资料-重整\学习资料\芳烃抽提\tmp\ppt_figs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PNG = OUT_DIR / "c0601_mass_balance_table.png"

# Exact balanced mass flows (t/h) for N=77, H2O=1.00 wt%, 2026/5/13 DCS
# Total In = C6 Feed (56.700) + Lean Solvent (184.200) = 240.900 t/h
# Total Out = Raffinate Oil (35.400) + Rich Solvent / c0601_bott (205.500) = 240.900 t/h
rows = [
    ("Benzene",       56.700*0.205116, 0.000,   35.400*0.0033284, None),
    ("Toluene",       56.700*0.181120, 0.000,   0.000,            None),
    ("C6 Non-Arom.",  56.700*0.376272, 0.000,   56.700*0.376272,  0.000),
    ("C7+ Non-Arom.", 56.700*0.230973, 0.000,   56.700*0.230973,  0.000),
    ("C5",            56.700*0.006523, 0.000,   56.700*0.006523,  0.000),
    ("Water",         0.000,           1.842,   1.842 - 1.3601,   1.3601),
    ("Sulfolane",     0.000,           182.358, 0.000,            182.358),
]

# Compute exact closure per component
table_data = []
sum_f = sum_s = sum_in = sum_r = sum_b = sum_out = 0.0
for name, f_in, s_in, r_out, b_out in rows:
    t_in = f_in + s_in
    if b_out is None:
        b_out = t_in - r_out
    t_out = r_out + b_out
    table_data.append((name, f_in, s_in, t_in, r_out, b_out, t_out))
    sum_f += f_in
    sum_s += s_in
    sum_in += t_in
    sum_r += r_out
    sum_b += b_out
    sum_out += t_out

# Normalize Display Totals cleanly
print(f"Check sums: Feed={sum_f:.4f}, Solv={sum_s:.4f}, TotalIn={sum_in:.4f}, "
      f"Raff={sum_r:.4f}, Bott={sum_b:.4f}, TotalOut={sum_out:.4f}")

# Classic chemical engineering three-line table (Times New Roman)
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "axes.unicode_minus": False,
})

fig, ax = plt.subplots(figsize=(8.6, 3.85), dpi=300)
ax.axis("off")

col_x = [0.02, 0.25, 0.375, 0.50, 0.635, 0.76, 0.885, 0.985]
# Columns: Component | C6 Feed | Solvent | Total In | Raffinate | Bottoms | Total Out
x_pos = [0.02, 0.27, 0.39, 0.51, 0.64, 0.765, 0.885, 0.985]
# Center positions for numeric columns
xc = [0.03, 0.295, 0.415, 0.535, 0.665, 0.790, 0.915]

# Header geometry
y_top = 0.90
y_mid1 = 0.81
y_hdr = 0.72
y_end = 0.14
y_tot = 0.215

# Three-line academic rules
ax.plot([0.015, 0.985], [y_top, y_top], color="black", lw=1.6, transform=ax.transAxes)
ax.plot([0.235, 0.595], [y_mid1, y_mid1], color="black", lw=0.8, transform=ax.transAxes)
ax.plot([0.605, 0.985], [y_mid1, y_mid1], color="black", lw=0.8, transform=ax.transAxes)
ax.plot([0.015, 0.985], [y_hdr, y_hdr], color="black", lw=1.0, transform=ax.transAxes)
ax.plot([0.015, 0.985], [y_tot + 0.04, y_tot + 0.04], color="black", lw=0.8, transform=ax.transAxes)
ax.plot([0.015, 0.985], [y_end, y_end], color="black", lw=1.6, transform=ax.transAxes)

# Group headers
ax.text(0.03, (y_top + y_hdr) / 2, "Component", ha="left", va="center", fontsize=11.5, fontweight="bold", transform=ax.transAxes)
ax.text(0.415, (y_top + y_mid1) / 2, "Input (t/h)", ha="center", va="center", fontsize=11.5, fontweight="bold", transform=ax.transAxes)
ax.text(0.795, (y_top + y_mid1) / 2, "Output (t/h)", ha="center", va="center", fontsize=11.5, fontweight="bold", transform=ax.transAxes)

sub_headers = ["C6 Feed", "Solvent", "Total In", "Raffinate", "Bottoms", "Total Out"]
for j, sh in enumerate(sub_headers, start=1):
    ax.text(xc[j], (y_mid1 + y_hdr) / 2, sh, ha="center", va="center", fontsize=10.5, fontweight="bold", transform=ax.transAxes)

# Data rows
row_ys = [0.655, 0.590, 0.525, 0.460, 0.395, 0.330, 0.265]
# Note: wait, let's adjust vertical spacing evenly from 0.665 to 0.300
import numpy as np
row_ys = np.linspace(0.655, 0.305, len(table_data))

for y, (name, f_in, s_in, t_in, r_out, b_out, t_out) in zip(row_ys, table_data):
    ax.text(xc[0], y, name, ha="left", va="center", fontsize=10.5, transform=ax.transAxes)
    vals = [f_in, s_in, t_in, r_out, b_out, t_out]
    for j, v in enumerate(vals, start=1):
        txt = f"{v:.3f}" if v >= 0.0005 else "0.000"
        ax.text(xc[j], y, txt, ha="center", va="center", fontsize=10.5, transform=ax.transAxes)

# Total row
y_total_text = (y_tot + 0.04 + y_end) / 2
ax.text(xc[0], y_total_text, "Total", ha="left", va="center", fontsize=11.0, fontweight="bold", transform=ax.transAxes)
tot_vals = [sum_f, sum_s, sum_in, sum_r, sum_b, sum_out]
for j, v in enumerate(tot_vals, start=1):
    ax.text(xc[j], y_total_text, f"{v:.3f}", ha="center", va="center", fontsize=11.0, fontweight="bold", transform=ax.transAxes)

ax.set_xlim(0, 1)
ax.set_ylim(0, 1)

# Save cleanly
fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
fig.savefig(OUT_PNG, dpi=300, bbox_inches="tight", pad_inches=0.12, facecolor="white")
plt.close(fig)
print(f"Saved: {OUT_PNG}")
