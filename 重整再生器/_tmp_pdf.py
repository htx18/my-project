import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SRC = r"D:\EdgeDownload\归档202512\models.chem.packed_bed_reactor.zh_CN (1).pdf"
OUT = "_packed_bed_doc.txt"

try:
    import pypdf
    print("pypdf", pypdf.__version__)
except Exception as e:
    print("ERR", repr(e))
    sys.exit(1)

r = pypdf.PdfReader(SRC)
print("pages:", len(r.pages))
chunks = []
for i, pg in enumerate(r.pages, 1):
    t = pg.extract_text() or ""
    chunks.append(f"===== Page {i} =====\n{t}")
full = "\n\n".join(chunks)
open(OUT, "w", encoding="utf-8").write(full)
print("chars:", len(full))
