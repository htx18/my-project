# -*- coding: utf-8 -*-
"""
verify_c0601_com_loop.py
Clean Python COM Automation verification on the converged C-0601 case (芳烃抽提20260826.ksc).
Uses the verified 1-9-11 Spec set (Reflux Ratio, c0601_bott Draw Rate, Reboiler Boilup Ratio)
without toggling IsIgnored, updates feeds to full 8-component C6 PONA + Sulfolane/H2O,
reads back 76-tray temperature profile vs MODEL_filled.xlsx, and verifies UNIQUAC Aij read/write.
"""

import os
import time
import traceback
import win32com.client


KSC_PATH = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "c0601_com_loop_report.txt")

EXCEL_TRAY_T_C = {9: 96.76, 18: 94.98, 32: 100.66, 45: 105.65, 50: 105.65, 55: 113.06, 62: 116.26}


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def safe_get(obj, attr, default=None):
    try:
        return getattr(obj, attr)
    except Exception:
        return default


def safe_val(prop, default=None):
    try:
        return prop.Value
    except Exception:
        try:
            return prop.GetValue()
        except Exception:
            return default


def find_item_fuzzy(collection, target_name):
    norm_target = " ".join(target_name.split()).lower()
    for i in range(collection.Count):
        item = collection.Item(i)
        name = str(safe_get(item, "Name", ""))
        if name == target_name or " ".join(name.split()).lower() == norm_target:
            return item
    raise KeyError(f"未找到对象 '{target_name}'")


def set_stream_mass_fracs(stream, comp_names, frac_dict):
    vec = [0.0] * len(comp_names)
    name_to_idx = {n: i for i, n in enumerate(comp_names)}
    for cname, val in frac_dict.items():
        vec[name_to_idx[cname]] = float(val)
    total = sum(vec)
    vec = tuple(v / total for v in vec)
    try:
        cur_mol = stream.ComponentMolarFractionValue
        if not cur_mol or sum(float(x) for x in cur_mol if x and float(x) > 0) < 0.5:
            stream.ComponentMolarFraction.SetValues(vec, "")
    except Exception:
        pass
    stream.ComponentMassFraction.SetValues(vec, "")


def wait_solver_idle(case, max_wait=20.0):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            if not case.Solver.IsSolving:
                return
        except Exception:
            return
        time.sleep(0.3)


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== C-0601 Python COM Closed-Loop Verification ===\n")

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
            for pid in ["PetroSIM.Application.7.6", "PetroSIM.Application.7", "PetroSIM.Application"]:
                try:
                    app = win32com.client.Dispatch(pid)
                    log(f"Connected (Dispatched): {pid}")
                    break
                except Exception:
                    pass
        if app is None:
            raise RuntimeError("无法连接 Petro-SIM COM 接口，请确认 PowerShell 与 Petro-SIM 同为管理员权限。")
        app.Visible = True

        case = None
        for i in range(app.SimulationCases.Count):
            d = app.SimulationCases.Item(i)
            if os.path.basename(str(safe_get(d, "FullName", ""))) == os.path.basename(KSC_PATH):
                case = d
                break
        if case is None:
            case = app.SimulationCases.Open(KSC_PATH)

        fp_basis3 = case.BasisManager.FluidPackages.Item("Basis-3")
        comp_names = [str(fp_basis3.Components.Item(j).Name) for j in range(fp_basis3.Components.Count)]

        fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
        fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
        col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
        col6_fs = col6.ColumnFlowsheet

        # 1. Update feeds without toggling IsIgnored
        case.Solver.CanSolve = False
        s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
        s_solv.Temperature.Value = 93.4039
        s_solv.Pressure.Value = 900.0
        s_solv.MassFlow.Value = 199840.0 / 3600.0
        set_stream_mass_fracs(s_solv, comp_names, {"SULFOLANE": 0.96747, "H2O": 0.03253})

        c6_fracs = {
            "2MP_1*":   0.585 * 0.31697,
            "nC6_1*":   0.585 * 0.31389,
            "3MP_1*":   0.585 * 0.24005,
            "22DMB_1*": 0.585 * 0.06460,
            "23DMB_1*": 0.585 * 0.06450,
            "MCP_1*":   0.085 * 0.92620,
            "CH_1*":    0.085 * 0.07380,
            "BZ_1*":    0.330,
        }
        s_feed = find_item_fuzzy(fs_arom.MaterialStreams, "C6 fraction TO  C0601 FEED")
        s_feed.Temperature.Value = 104.01
        s_feed.Pressure.Value = 300.0
        s_feed.MassFlow.Value = 65989.1 / 3600.0
        set_stream_mass_fracs(s_feed, comp_names, c6_fracs)

        # 2. Apply verified 1-9-11 Spec set (stepping c0601_bott smoothly: 200 -> 208 -> 215.2 t/h)
        specs = col6_fs.Specifications
        sp_rr = find_item_fuzzy(specs, "Reflux Ratio")
        sp_bt = find_item_fuzzy(specs, "c0601_bott Draw Rate")
        sp_bu = find_item_fuzzy(specs, "Reboiler Boilup Ratio")

        for i in range(specs.Count):
            specs.Item(i).IsActive = False
        sp_rr.IsActive = True; sp_rr.Goal.Value = 0.31
        sp_bu.IsActive = True; sp_bu.Goal.Value = 0.30
        sp_bt.IsActive = True

        # 3. Solve smoothly in steps so UNIQUAC stays inside convergence basin
        case.Solver.CanSolve = True
        for bott_kgh in [200000.0, 208000.0, 215200.0]:
            sp_bt.Goal.Value = bott_kgh / 3600.0
            wait_solver_idle(case, 15.0)
            try:
                col6_fs.Run()
            except Exception as e:
                log(f"[Warn] col6_fs.Run() at {bott_kgh/1000:.1f} t/h: {e}")
            wait_solver_idle(case, 20.0)
            log(f"Stepped c0601_bott Draw Rate -> {bott_kgh/1000:.1f} t/h")

        # 4. Read outputs & compare with MODEL_filled.xlsx
        for out_name in ["Raffinate oil", "wate to c0604", "c0601_bott"]:
            st = find_item_fuzzy(fs_arom.MaterialStreams, out_name)
            mf = safe_val(st.MassFlow)
            mf_kgh = mf * 3600.0 if isinstance(mf, (int, float)) and mf > -30000 else None
            log(f"Outlet '{out_name:<15}': T={safe_val(st.Temperature)} C | MassFlow={mf_kgh} kg/h")
            if out_name == "Raffinate oil":
                mfs = st.ComponentMassFractionValue
                bz_wt = float(mfs[comp_names.index("BZ_1*")]) * 100.0
                log(f"  [KPI] Raffinate Benzene = {bz_wt:.4f} wt% (Spec <= 1.80 wt%)")

        for i in range(col6_fs.Operations.Count):
            cop = col6_fs.Operations.Item(i)
            if safe_get(cop, "TypeName", "") == "traysection":
                t_vals = [float(t) for t in cop.TemperatureValue]
                log("\n=== C-0601 Tray Profile vs MODEL_filled.xlsx ===")
                for stg, ref_t in EXCEL_TRAY_T_C.items():
                    mt = t_vals[stg - 1]
                    log(f"  Tray {stg:2d}: Model = {mt:6.2f} C | Excel DCS = {ref_t:6.2f} C | Diff = {mt - ref_t:+6.2f} C")

        # 5. Verify reading UNIQUAC Aij for SULFOLANE <-> BZ_1*
        aij = fp_basis3.PropertyPackage.Aij
        i_sulf = comp_names.index("SULFOLANE")
        i_bz = comp_names.index("BZ_1*")
        log(f"\n[BIP Readback] UNIQUAC A(SULFOLANE, BZ_1*) = {aij.Values[i_sulf][i_bz]}, A(BZ_1*, SULFOLANE) = {aij.Values[i_bz][i_sulf]}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
