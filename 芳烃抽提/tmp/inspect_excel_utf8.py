import openpyxl
from pathlib import Path
from PIL import Image

base = Path(r"D:\资料-重整\学习资料\芳烃抽提")
out_png = base / "tmp" / "dcs_png"
out_png.mkdir(parents=True, exist_ok=True)
out_txt = base / "tmp" / "excel_summary_utf8.txt"

wb = openpyxl.load_workbook(base / "MODEL_filled.xlsx", data_only=True)
lines = []
lines.append(f"SHEETS: {wb.sheetnames}")

for name in wb.sheetnames:
    ws = wb[name]
    lines.append(f"\n=== Sheet: {name} (rows={ws.max_row}, cols={ws.max_column}) ===")
    # Print header + any rows mentioning composition/LIMS/苯/环己烷/溶剂/水/分析/化验/wt/mol/%
    keywords = ["AI", "LIMS", "组成", "组分", "含苯", "苯含量", "环己烷", "环丁砜", "水分", "含水", "分析", "化验", "wt", "mol", "设计", "进料", "抽余", "富溶剂", "贫溶剂"]
    for r in range(1, ws.max_row + 1):
        row_vals = [ws.cell(r, c).value for c in range(1, min(ws.max_column + 1, 15))]
        if any(v is not None for v in row_vals):
            while row_vals and row_vals[-1] is None:
                row_vals.pop()
            text = " ".join(str(x) for x in row_vals if x is not None)
            if r <= 5 or any(kw in text for kw in keywords):
                lines.append(f"R{r:03d}: {row_vals[:10]}")

out_txt.write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote {len(lines)} lines to {out_txt}")

# Ensure all DCS BMPs are converted to PNG
for bmp_name in ["抽提蒸馏塔.bmp", "物料平衡.bmp", "苯抽提总貌.bmp", "溶剂回收塔.bmp", "苯塔.bmp", "C6加氢.bmp", "溶剂再生.bmp"]:
    p = base / bmp_name
    dst = out_png / (p.stem + ".png")
    if p.exists() and not dst.exists():
        img = Image.open(p)
        img.save(dst, format="PNG")
        print(f"Converted: {dst} ({img.size})")
