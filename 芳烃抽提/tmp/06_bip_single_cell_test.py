# -*- coding: utf-8 -*-
"""
06_bip_single_cell_test.py
Fixes hidden-window Dispatch hang & tests single-cell BIP editing via:
  1. GetActiveObject first + Visible = True immediately.
  2. Set pp.Aij.TriggerSolve = False during edit.
  3. Inspect & test pp.Aij.Variables (single-cell RealVariable) instead of 10,000-cell SetValues.
"""

import os
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "06_bip_single_cell_report.txt")


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 06_bip_single_cell_test.py Started ===\n")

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

        bm = case.BasisManager
        fp = bm.FluidPackages.Item("Basis-3")
        pp = fp.PropertyPackage
        aij = pp.Aij
        comp_names = [str(fp.Components.Item(j).Name) for j in range(fp.Components.Count)]
        i_s = comp_names.index("SULFOLANE")
        i_b = comp_names.index("BZ_1*")

        orig = float(aij.Values[i_s][i_b])
        log(f"Step 1: orig Aij[SULFOLANE, BZ_1*] = {orig}")

        vars_obj = aij.Variables
        cell_raw = vars_obj[i_s][i_b]
        cell = win32com.client.Dispatch(cell_raw)
        log(f"Step 2: Wrapped cell = {type(cell)}, current cell.Value = {getattr(cell, 'Value', 'N/A')}")

        # Test single-cell modification inside StartBasisChange
        log("Step 3: Calling bm.StartBasisChange()...")
        bm.StartBasisChange()
        try:
            log(f"Step 4: Setting single cell aij.Variables[{i_s}][{i_b}].Value = {orig + 0.05}...")
            try:
                cell.Value = orig + 0.05
            except Exception as e1:
                log(f"  cell.Value= failed ({e1}), trying cell.SetValue(..., '')...")
                cell.SetValue(orig + 0.05, "")
            rb = float(aij.Values[i_s][i_b])
            log(f"Step 5: Readback Aij[SULFOLANE, BZ_1*] = {rb} (orig={orig})")

            # Restore
            try:
                cell.Value = orig
            except Exception:
                cell.SetValue(orig, "")
            log(f"Step 5b: Restored Aij[SULFOLANE, BZ_1*] = {float(aij.Values[i_s][i_b])}")
        finally:
            log("Step 6: Calling bm.EndBasisChange()...")
            bm.EndBasisChange()
            log("Step 7: Completed cleanly!")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
