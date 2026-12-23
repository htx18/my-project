# -*- coding: utf-8 -*-
"""
extract_aspen_uniquac.py
Headlessly extract UNIQUAC binary interaction parameters (UNIQ-1) from local Aspen Plus V11.0
for Sulfolane + Benzene / n-Hexane / 2MP / 3MP / MCP / Cyclohexane / Water.
"""

import os
import sys
import time
import win32com.client

sys.stdout.reconfigure(encoding="utf-8")

OUT_DIR = r"D:\资料-重整\学习资料\芳烃抽提\tmp"
INP_PATH = os.path.join(OUT_DIR, "aspen_uniquac_probe.inp")
OUT_TXT = os.path.join(OUT_DIR, "aspen_uniquac_bip_export.txt")

INP_CONTENT = """
TITLE 'UNIQUAC BIP Export'

IN-UNITS MET PRESSURE=bar TEMPERATURE=C

DATABANKS 'APV110 PURE37' / 'APV110 AQUEOUS' / 'APV110 SOLIDS' / &
        'APV110 INORGANIC' / 'APESV110 AP-EOS' / 'NISTV110 NIST-TRC' / &
        NOASPENPCD

PROP-SOURCES 'APV110 PURE37' / 'APV110 AQUEOUS' / 'APV110 SOLIDS' / &
        'APV110 INORGANIC' / 'APESV110 AP-EOS' / 'NISTV110 NIST-TRC'

COMPONENTS
    SULF C4H8O2S /
    BZ C6H6 /
    NC6 C6H14-1 /
    MP2 C6H14-2 /
    MP3 C6H14-3 /
    MCP C6H12-1 /
    CH C6H12-2 /
    H2O H2O

FLOWSHEET
    BLOCK B1 IN=S1 OUT=V1 L1

PROPERTIES UNIQUAC

STREAM S1
    SUBSTREAM MIXED TEMP=100 PRES=2
    MASS-FLOW SULF 100 / BZ 30 / NC6 30 / MP2 20 / MP3 10 / MCP 5 / CH 5 / H2O 3

BLOCK B1 FLASH2
    PARAM TEMP=100 PRES=2
"""


def dump_tree(aspen, out_lines):
    base_path = r"\Data\Properties\Parameters\Binary Interaction\UNIQ-1\Input"
    node = aspen.Tree.FindNode(base_path)
    if node is None:
        out_lines.append("UNIQ-1 Input node not found!")
        return

    def get_elems(n):
        try:
            return [n.Elements.Item(i) for i in range(n.Elements.Count)]
        except Exception:
            return []

    # Check under VAL3 ("bij") -> "UNIQ" -> pair nodes
    t_unit = None
    try:
        t_unit = node.Elements("TUNITLABEL").Elements("UNIQ").Value
    except Exception:
        pass
    out_lines.append(f"Temperature Unit (TUNITLABEL): {t_unit}")

    val3_uniq = node.Elements("VAL3").Elements("UNIQ")
    pair_nodes = get_elems(val3_uniq)
    out_lines.append(f"Total component pairs in UNIQ-1 (VAL3\\UNIQ): {len(pair_nodes)}\n")

    if not pair_nodes:
        # Try running Engine.Run2() to force databank retrieval
        return False

    cols = [
        ("aij", "VAL1"), ("aji", "VAL2"),
        ("bij", "VAL3"), ("bji", "VAL4"),
        ("cij", "VAL5"), ("cji", "VAL6"),
        ("Tlow", "VAL9"), ("Thigh", "VAL10"),
        ("Source", "BDBANK"),
    ]
    header = "Pair".ljust(18) + "".join(c[0].rjust(11) for c in cols[:-1]) + "  Source"
    out_lines.append(header)
    out_lines.append("-" * (len(header) + 14))

    for pn in pair_nodes:
        pname = pn.Name
        # Also check if pn itself has sub-elements (e.g. CompI -> CompJ)
        sub_p = get_elems(pn)
        if sub_p:
            for sp in sub_p:
                pair_str = f"{pname}-{sp.Name}"
                vals = []
                for lbl, key in cols:
                    try:
                        v = node.Elements(key).Elements("UNIQ").Elements(pname).Elements(sp.Name).Value
                    except Exception:
                        v = None
                    if lbl == "Source":
                        vals.append(f"  {v}")
                    elif isinstance(v, (int, float)):
                        vals.append(f"{float(v):11.4f}")
                    else:
                        vals.append(f"{'':>11s}")
                out_lines.append(pair_str.ljust(18) + "".join(vals))
        else:
            vals = []
            for lbl, key in cols:
                try:
                    v = node.Elements(key).Elements("UNIQ").Elements(pname).Value
                except Exception:
                    v = None
                if lbl == "Source":
                    vals.append(f"  {v}")
                elif isinstance(v, (int, float)):
                    vals.append(f"{float(v):11.4f}")
                else:
                    vals.append(f"{'':>11s}")
            out_lines.append(pname.ljust(18) + "".join(vals))
    return True


def main():
    with open(INP_PATH, "w", encoding="ascii") as f:
        f.write(INP_CONTENT.strip() + "\n")

    print("Launching Aspen Plus V11.0 (Apwn.Document.37.0)...", flush=True)
    aspen = win32com.client.Dispatch("Apwn.Document.37.0")
    try:
        aspen.InitFromFile2(INP_PATH)
        aspen.SuppressDialogs = 1
        aspen.Visible = False
        print("Loaded .inp successfully. Reading UNIQ-1 table...", flush=True)

        lines = ["=== Aspen Plus V11.0 UNIQUAC (UNIQ-1) Binary Interaction Parameters ==="]
        ok = dump_tree(aspen, lines)
        if not ok:
            print("Running Engine.Run2() to retrieve databank parameters...", flush=True)
            try:
                aspen.Engine.Run2()
            except Exception as e:
                lines.append(f"Run2 note: {e}")
            lines.append("\n--- After Run2 ---")
            dump_tree(aspen, lines)

        # Also check if there is a separate LLE databank or temperature unit
        report = "\n".join(lines)
        with open(OUT_TXT, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        print(report, flush=True)
    finally:
        try:
            aspen.Close()
        except Exception:
            pass
        print("Aspen Plus closed cleanly.", flush=True)


if __name__ == "__main__":
    main()
