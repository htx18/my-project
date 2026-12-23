# -*- coding: utf-8 -*-
"""
extract_hysys_and_aspen_bip.py
1. Export Aspen Plus V11.0 .inp & .rep (with PROP-DATA UNIQ-1) after Run2().
2. Also query Aspen HYSYS V11.0 UNIQUAC Aij matrix directly (same unit convention as Petro-SIM!).
"""

import os
import sys
import win32com.client

sys.stdout.reconfigure(encoding="utf-8")
OUT_DIR = r"D:\资料-重整\学习资料\芳烃抽提\tmp"

def export_hysys_uniquac():
    print("=== [1] Querying Aspen HYSYS V11.0 UNIQUAC Aij ===", flush=True)
    app = win32com.client.Dispatch("HYSYS.Application")
    app.Visible = False
    case = app.SimulationCases.Add()
    try:
        bm = case.BasisManager
        fp = bm.FluidPackages.Add()
        fp.PropertyPackageName = "UNIQUAC"
        cl = bm.ComponentLists.Add()
        fp.ComponentList = cl
        target_comps = [
            "Sulfolane", "Benzene", "n-Hexane", "2-Mpentane",
            "3-Mpentane", "Mcyclopentan", "Cyclohexane", "H2O"
        ]
        added = []
        for c in target_comps:
            try:
                cl.Components.Add(c)
                added.append(c)
            except Exception as e:
                print(f"  Skip {c}: {e}", flush=True)
        print(f"Added {len(added)} components: {added}", flush=True)

        pp = fp.PropertyPackage
        names = [str(fp.Components.Item(i).Name) for i in range(fp.Components.Count)]
        aij = pp.AijValue
        bij = None
        try:
            bij = pp.BijValue
        except Exception:
            pass

        lines = ["=== Aspen HYSYS V11.0 UNIQUAC Binary Interaction Parameters (Aij, cal/gmol) ==="]
        lines.append(f"Components: {names}\n")
        header = f"{'Comp i':<16s} {'Comp j':<16s} {'Aij':>12s} {'Aji':>12s} {'Bij':>12s} {'Bji':>12s}"
        lines.append(header)
        lines.append("-" * len(header))
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                if "sulfolane" in names[i].lower() or "sulfolane" in names[j].lower() or (names[i] == "Benzene" and names[j] == "n-Hexane"):
                    v_ij = float(aij[i][j])
                    v_ji = float(aij[j][i])
                    b_ij = float(bij[i][j]) if bij is not None else 0.0
                    b_ji = float(bij[j][i]) if bij is not None else 0.0
                    lines.append(f"{names[i]:<16s} {names[j]:<16s} {v_ij:12.4f} {v_ji:12.4f} {b_ij:12.4f} {b_ji:12.4f}")

        out_p = os.path.join(OUT_DIR, "hysys_uniquac_bip_export.txt")
        with open(out_p, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print("\n".join(lines), flush=True)
    finally:
        try:
            case.Close()
        except Exception:
            pass
        try:
            app.Quit()
        except Exception:
            pass


if __name__ == "__main__":
    export_hysys_uniquac()
