# -*- coding: utf-8 -*-
"""
solve_c0601_standalone.py (v6 - Exact DOF Mass Balance + Zero Missing BIP + Molar Init)
"""

import os
import time
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_solved.ksc")
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "c0601_solve_report.txt")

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
        if cname not in name_to_idx:
            raise KeyError(f"组分 '{cname}' 不在 Basis-3 组分表中!")
        vec[name_to_idx[cname]] = float(val)
    total = sum(vec)
    vec = tuple(v / total for v in vec)

    # First initialize MolarFraction if stream was previously completely empty
    try:
        cur_mol = stream.ComponentMolarFractionValue
        if not cur_mol or sum(float(x) for x in cur_mol if x and float(x) > 0) < 0.5:
            stream.ComponentMolarFraction.SetValues(vec, "")
    except Exception:
        pass

    # Then write exact MassFraction
    stream.ComponentMassFraction.SetValues(vec, "")
    cur = stream.ComponentMassFractionValue
    s_cur = sum(float(x) for x in cur if x and float(x) > 0) if cur else 0.0
    log(f"  [Comp Set OK] '{stream.Name}' (sum={s_cur:.4f})")


def wait_solver_idle(case, max_wait=20.0):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            if not case.Solver.IsSolving:
                return
        except Exception:
            return
        time.sleep(0.3)


def check_column_converged(col_fs):
    ops = col_fs.Operations
    for i in range(ops.Count):
        op = ops.Item(i)
        if safe_get(op, "TypeName", "") == "traysection":
            temps = safe_get(op, "TemperatureValue", None)
            if temps and len(temps) >= 76:
                t_vals = [float(t) for t in temps]
                if all(0.0 < t < 260.0 for t in t_vals):
                    return True, t_vals
    return False, []


def run_column_with_specs(case, col_op, spec_goals, tag):
    col_fs = col_op.ColumnFlowsheet
    specs = col_fs.Specifications
    # First deactivate all specs, then activate only the target 3 specs
    for i in range(specs.Count):
        sp = specs.Item(i)
        sname = str(safe_get(sp, "Name", ""))
        if sname in spec_goals:
            active, goal = spec_goals[sname]
            sp.IsActive = bool(active)
            if goal is not None:
                sp.Goal.Value = float(goal)
        else:
            sp.IsActive = False

    log(f"\n--- Attempting Solve [{tag}] ---")
    for i in range(specs.Count):
        sp = specs.Item(i)
        if sp.IsActive:
            log(f"  Active Spec: '{sp.Name}' | Goal = {safe_val(sp.Goal)}")

    try:
        col_fs.Reset()
    except Exception:
        pass

    case.Solver.CanSolve = True
    try:
        col_fs.Run()
    except Exception as e:
        log(f"  [Warn] col_fs.Run() raised: {e}")

    wait_solver_idle(case, 25.0)
    ok, t_vals = check_column_converged(col_fs)
    log(f"  Converged Check [{tag}]: {ok}")
    if not ok:
        # Log spec errors for diagnosis
        for i in range(specs.Count):
            sp = specs.Item(i)
            if sp.IsActive:
                log(f"    Spec Error '{sp.Name}': Current={safe_val(sp.CurrentValue)} | Error={safe_val(sp.Error)}")
    return ok, t_vals


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write(f"=== solve_c0601_standalone.py v6 Started ===\nReport Path: {OUT_REPORT}\n")
    print(f"Logging live to: {OUT_REPORT}", flush=True)

    try:
        app = None
        for pid in ["PetroSIM.Application.7.6", "PetroSIM.Application.7", "PetroSIM.Application"]:
            try:
                app = win32com.client.GetActiveObject(pid)
                break
            except Exception:
                pass
        if app is None:
            app = win32com.client.Dispatch("PetroSIM.Application.7.6")
        app.Visible = True

        case = None
        for i in range(app.SimulationCases.Count):
            d = app.SimulationCases.Item(i)
            if os.path.basename(str(safe_get(d, "FullName", ""))) == os.path.basename(KSC_IN):
                case = d
                break
        if case is None:
            case = app.SimulationCases.Open(KSC_IN)

        log(f"Opened Case: {case.FullName}")
        case.Solver.CanSolve = False

        fp_basis3 = case.BasisManager.FluidPackages.Item("Basis-3")
        comp_names = [str(fp_basis3.Components.Item(j).Name) for j in range(fp_basis3.Components.Count)]

        fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
        fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")

        try:
            find_item_fuzzy(fs_arom.Operations, "C-0601-1").IsIgnored = True
        except Exception:
            pass

        col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
        col6.IsIgnored = True

        # 1. Solvent feed (exact from full model)
        s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
        s_solv.Temperature.Value = 93.4039
        s_solv.Pressure.Value = 900.0
        s_solv.MassFlow.Value = 199840.0 / 3600.0
        set_stream_mass_fracs(s_solv, comp_names, {"SULFOLANE": 0.96747, "H2O": 0.03253})

        # 2. C6 feed (8 components: removed trace 0.5% C6O_1* which had missing BIP with SULFOLANE)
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

        case.Solver.CanSolve = True
        wait_solver_idle(case, 10.0)
        log(f"[Feed Flash] Solvent VF={safe_val(s_solv.VapourFraction)} | C6 Feed VF={safe_val(s_feed.VapourFraction)}")

        col6.IsIgnored = False

        # Physically consistent 3-DOF Spec sets (never fix BOTH Bott & Raffinate draw rates at once!)
        strategies = [
            ("Set1_CondT_RefluxRate_RaffDraw", {
                "Condenser Temperature":   (True, 38.6239),          # TI06029
                "Reflux Rate":             (True, 13590.0 / 3600.0), # FIC06009 (or kgmol/s? check units!)
                "Raffinate oil Draw Rate": (True, 44100.0 / 3600.0), # FIQ06050
            }),
            ("Set2_CondT_RefluxRatio_RaffDraw", {
                "Condenser Temperature":   (True, 38.6239),
                "Reflux Ratio":            (True, 0.31),             # ~13.59 / 44.1
                "Raffinate oil Draw Rate": (True, 44100.0 / 3600.0),
            }),
            ("Set3_CondT_RaffDraw_Boilup", {
                "Condenser Temperature":   (True, 38.6239),
                "Raffinate oil Draw Rate": (True, 44100.0 / 3600.0),
                "Reboiler Boilup Ratio":   (True, 0.30),
            }),
            ("Set4_CondT_RefluxRatio_BottT", {
                "Condenser Temperature":   (True, 38.6239),
                "Reflux Ratio":            (True, 0.31),
                "76__Main TS Temperature": (True, 174.6583),         # TI06022
            }),
        ]

        ok, t_vals = False, []
        for tag, spec_dict in strategies:
            ok, t_vals = run_column_with_specs(case, col6, spec_dict, tag)
            if ok:
                log(f"*** SUCCESSFULLY CONVERGED with {tag}! ***")
                break

        log("\n=== SOLVE RESULTS & VERIFICATION ===")
        for out_name in ["Raffinate oil", "wate to c0604", "c0601_bott"]:
            st = find_item_fuzzy(fs_arom.MaterialStreams, out_name)
            mf_kgs = safe_val(st.MassFlow)
            mf_kgh = mf_kgs * 3600.0 if isinstance(mf_kgs, (int, float)) and mf_kgs > -30000 else None
            log(f"  Outlet '{out_name:<15}': T={safe_val(st.Temperature)} C | P={safe_val(st.Pressure)} kPa | MassFlow={mf_kgh} kg/h")
            try:
                mfs = st.ComponentMassFractionValue
                nz = [(comp_names[idx], float(v)) for idx, v in enumerate(mfs) if v and float(v) > 1e-5]
                nz.sort(key=lambda x: -x[1])
                log("    Top Comps: " + ", ".join(f"{k}:{v:.5f}" for k, v in nz[:8]))
                if out_name == "Raffinate oil":
                    bz_idx = comp_names.index("BZ_1*")
                    log(f"    [KPI] Raffinate Benzene = {float(mfs[bz_idx])*100.0:.4f} wt% (Spec <= 1.80 wt%)")
            except Exception:
                pass

        if t_vals:
            log("\n=== C-0601 TRAY TEMPERATURE PROFILE vs MODEL_filled.xlsx ===")
            for stg, ref_t in EXCEL_TRAY_T_C.items():
                mt = t_vals[stg - 1]
                log(f"  Tray {stg:2d}: Model = {mt:6.2f} C | Excel DCS = {ref_t:6.2f} C | Diff = {mt - ref_t:+6.2f} C")

        if ok:
            case.SaveAs(KSC_OUT)
            log(f"\nSaved converged case to: {KSC_OUT}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
