# -*- coding: utf-8 -*-
"""
05_test_bip_write.py
Minimal 5-second test to see why StartBasisChange + AijValue hung (without printing 100x100 CanModify).
"""

import os
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "05_test_bip_write_report.txt")


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 05_test_bip_write.py Started ===\n")

    try:
        app = win32com.client.Dispatch("PetroSIM.Application.7.6")
        case = None
        for i in range(app.SimulationCases.Count):
            d = app.SimulationCases.Item(i)
            if os.path.basename(str(getattr(d, "FullName", ""))) == os.path.basename(KSC_IN):
                case = d
                break
        if case is None:
            case = app.SimulationCases.Open(KSC_IN)

        bm = case.BasisManager
        fp = bm.FluidPackages.Item("Basis-3")
        pp = fp.PropertyPackage
        comp_names = [str(fp.Components.Item(j).Name) for j in range(fp.Components.Count)]
        i_s = comp_names.index("SULFOLANE")
        i_b = comp_names.index("BZ_1*")

        orig = float(pp.Aij.Values[i_s][i_b])
        log(f"Step 1: orig Aij[SULFOLANE, BZ_1*] = {orig}")

        log("Step 2: Calling bm.StartBasisChange()...")
        bm.StartBasisChange()
        log(f"Step 3: IsChangingBasis = {bm.IsChangingBasis}, CanModify[s,b] = {pp.Aij.CanModify[i_s][i_b]}")

        mat = [list(r) for r in pp.Aij.Values]
        mat[i_s][i_b] = orig + 0.05
        t_mat = tuple(tuple(r) for r in mat)

        log("Step 4: Testing pp.Aij.SetValues(t_mat, '')...")
        try:
            pp.Aij.SetValues(t_mat, "")
            log(f"Step 4 OK: readback = {pp.Aij.Values[i_s][i_b]}")
        except Exception as e:
            log(f"Step 4 failed: {e}")

        # Restore
        mat[i_s][i_b] = orig
        try:
            pp.Aij.SetValues(tuple(tuple(r) for r in mat), "")
        except Exception:
            pass

        log("Step 5: Calling bm.EndBasisChange()...")
        bm.EndBasisChange()
        log("Step 6: Done! IsChangingBasis = " + str(bm.IsChangingBasis))

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
