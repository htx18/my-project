import openpyxl
from pathlib import Path
from PIL import Image

base = Path(r"D:\资料-重整\学习资料\芳烃抽提")
out_png = base / "tmp" / "dcs_png"
out_png.mkdir(parents=True, exist_ok=True)

# 1. Inspect MODEL_filled.xlsx
xlsx_path = base / "MODEL_filled.xlsx"
wb = openpyxl.load_workbook(xlsx_path, data_only=True)
print("=== EXCEL SHEETS ===")
print(wb.sheetnames)

for name in wb.sheetnames:
    ws = wb[name]
    print(f"\n--- Sheet: {name} (rows={ws.max_row}, cols={ws.max_column}) ---")
    for r in range(1, min(ws.max_row + 1, 120)):
        row_vals = [ws.cell(r, c).value for c in range(1, min(ws.max_column + 1, 20))]
        if any(v is not None for v in row_vals):
            # trim trailing Nones
            while row_vals and row_vals[-1] is None:
                row_vals.pop()
            print(f"R{r:03d}: {row_vals}")

# 2. Convert key BMPs to PNG for viewing
for bmp_name in ["抽提蒸馏塔.bmp", "物料平衡.bmp", "苯抽提总貌.bmp", "溶剂回收塔.bmp"]:
    p = base / bmp_name
    if p.exists():
        img = Image.open(p)
        dst = out_png / (p.stem + ".png")
        img.save(dst, format="PNG")
        print(f"Converted: {dst} ({img.size})")
