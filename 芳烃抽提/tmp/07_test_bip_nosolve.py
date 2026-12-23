# -*- coding: utf-8 -*-
"""
07_test_bip_nosolve.py
Tests setting single-cell Aij.Variables[s][b] with case.Solver.CanSolve = False
(both before and inside StartBasisChange) to avoid synchronous recalculation freeze.
"""

import os
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "07_test_bip_nosolve_report.txt")


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 07_test_bip_nosolve.py Started ===\n")

    try:
        app = None
        for pid in ["PetroSIM.Application.7.6", "PetroSIM.Application.7", "PetroSIM.Application"]:
            try:
                app = win32com.client.GetActiveObject(pid)
                log(f"Connected (Active): {pid}")
                break
            except Exception:
                pass
        if app is None:
            app = win32com.client.Dispatch("PetroSIM.Application.7.6")
            log("Connected (Dispatched): PetroSIM.Application.7.6")
        app.Visible = True

        case = None
        for i in range(app.SimulationCases.Count):
            d = app.SimulationCases.Item(i)
            if os.path.basename(str(getattr(d, "FullName", ""))) == os.path.basename(KSC_IN):
                case = d
                break
        if case is None:
            case = app.SimulationCases.Open(KSC_IN)
        log(f"Case ready: {case.FullName}")

        # Freeze solver FIRST!
        case.Solver.CanSolve = False
        log("Step 1: Solver.CanSolve set to False")

        bm = case.BasisManager
        fp = bm.FluidPackages.Item("Basis-3")
        pp = fp.PropertyPackage
        aij = pp.Aij
        comp_names = [str(fp.Components.Item(j).Name) for j in range(fp.Components.Count)]
        i_s = comp_names.index("SULFOLANE")
        i_b = comp_names.index("BZ_1*")

        orig = float(aij.Values[i_s][i_b])
        can_mod_before = bool(aij.CanModify[i_s][i_b])
        log(f"Step 2: orig={orig}, CanModify[s,b] BEFORE StartBasisChange = {can_mod_before}")

        cell = win32com.client.Dispatch(aij.Variables[i_s][i_b])

        if can_mod_before:
            log("Step 3A: Attempting cell.Value = orig + 0.05 WITHOUT StartBasisChange...")
            try:
                cell.Value = orig + 0.05
                rb = float(aij.Values[i_s][i_b])
                log(f"Step 3A OK! Readback={rb}")
                cell.Value = orig
                log(f"Restored={float(aij.Values[i_s][i_b])}")
                return
            except Exception as e:
                log(f"Step 3A failed: {e}")

        log("Step 3B: Calling bm.StartBasisChange() with CanSolve=False...")
        bm.StartBasisChange()
        try:
            log(f"Step 4: IsChangingBasis={bm.IsChangingBasis}, CanModify={aij.CanModify[i_s][i_b]}")
            log("Step 5: Setting cell.Value = orig + 0.05...")
            cell.Value = orig + 0.05
            rb = float(aij.Values[i_s][i_b])
            log(f"Step 6: Readback={rb} (orig={orig})")
            cell.Value = orig
        finally:
            log("Step 7: Calling bm.EndBasisChange()...")
            bm.EndBasisChange()
            log("Step 8: Completed!")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
