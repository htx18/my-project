from pathlib import Path
from pypdf import PdfReader

pdf_path = Path(r"D:\资料-重整\学习资料\芳烃抽提\11.苯抽提和芳烃分离操作规程(2025年修订版）.pdf")
out_txt = Path(r"D:\资料-重整\学习资料\芳烃抽提\tmp\pdf_lims_hits.txt")

reader = PdfReader(str(pdf_path))
print(f"Total PDF pages: {len(reader.pages)}")

keywords = [
    "LIMS", "化验", "分析项目", "质量指标", "设计值", "物料平衡",
    "苯含量", "含苯", "环己烷", "环丁砜", "含水", "水分", "抽余油",
    "富溶剂", "贫溶剂", "组成", "组分", "C-0601", "甲苯含量", "非芳烃"
]

hits = []
for i, page in enumerate(reader.pages, start=1):
    try:
        txt = page.extract_text() or ""
    except Exception:
        continue
    matched = [k for k in keywords if k in txt]
    if matched and any(k in txt for k in ["LIMS", "质量指标", "物料平衡", "苯含量", "环己烷", "含水", "分析项目", "组成", "组分", "设计值"]):
        # keep concise matching lines
        rel_lines = []
        for ln in txt.splitlines():
            ln_s = ln.strip()
            if ln_s and any(k in ln_s for k in keywords):
                rel_lines.append(ln_s)
        if rel_lines:
            hits.append(f"\n=== Page {i} | Matched: {matched} ===")
            hits.extend(rel_lines[:20])

out_txt.write_text("\n".join(hits), encoding="utf-8")
print(f"Wrote {len(hits)} lines to {out_txt}")
