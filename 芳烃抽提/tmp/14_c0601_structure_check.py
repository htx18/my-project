# -*- coding: utf-8 -*-
"""
14_c0601_structure_check.py
Fast structure & baseline diagnostic for C-0601 (Petro-SIM 7.6 COM API):
  1. Inspects stage efficiencies (segmented) and current feed stage locations.
  2. Compares Tray 76 temperature vs Reboiler outlet (c0601_bott) temperature
     against DCS TI06018 (127.09C), TI06019 (131.24C), TI06022 (174.66C).
  3. Tests switching C6 feed stage from current (45) to 50 if exposed via COM,
     and prints full 9-tray + reboiler outlet comparison.
Outputs:
  - 14_structure_check_report.txt
"""

import os
import time
import math
import traceback
import win32com.client

KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "14_structure_check_report.txt")

DCS_TRAYS = {
    1:  ("TI06010 塔顶", 84.59),
    9:  ("TI06011 第9板", 96.76),
    18: ("TI06012 第18板", 94.98),
    32: ("TI06013 第32板", 100.66),
    45: ("TI06014 第45板", 105.65),
    50: ("TI06015 第50板", 105.65),
    55: ("TI06016 第55板", 113.06),
    62: ("TI06017 第62板", 116.26),
    76: ("TI06018/19 塔底集液/气相", 131.24),
}
DCS_REBOILER_T = 174.66  # TI06022

FIXED_SOLV_TPH = 193.34
FIXED_FEED_TPH = 65.9891
FIXED_RR = 0.31
FIXED_BOTT_TPH = 213.3891
FIXED_BU = 0.30


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def safe_get(obj, attr, default=None):
    try:
        return getattr(obj, attr)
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


def wait_idle(case, max_wait=12.0):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            if not case.Solver.IsSolving:
                return True
        except Exception:
            return True
        time.sleep(0.2)
    try:
        case.Solver.CanSolve = False
    except Exception:
        pass
    return False


def get_reboiler_duty_mw(col6_fs):
    try:
        for i in range(col6_fs.EnergyStreams.Count):
            es = col6_fs.EnergyStreams.Item(i)
            val = float(es.HeatFlowValue)
            if val > 100.0:
                return str(safe_get(es, "Name", "")), val / 1000.0
    except Exception:
        pass
    return "N/A", None


def print_profile(label, tray_op, fs_arom, col6_fs, idx_bz):
    t_vals = [float(t) for t in tray_op.TemperatureValue]
    st_bott = find_item_fuzzy(fs_arom.MaterialStreams, "c0601_bott")
    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    t_bott = float(st_bott.TemperatureValue)
    mfs = st_raff.ComponentMassFractionValue
    bz = float(mfs[idx_bz]) * 100.0 if mfs else -1.0
    es_name, q_mw = get_reboiler_duty_mw(col6_fs)

    log(f"\n================ {label} ================")
    log(f"Reboiler Outlet (c0601_bott) Temp = {t_bott:.2f} C  (DCS TI06022 = {DCS_REBOILER_T:.2f} C, Err = {t_bott - DCS_REBOILER_T:+.2f} C)")
    log(f"Tray 76 (Bottom Stage)       Temp = {t_vals[75]:.2f} C  (DCS TI06018=127.09C, TI06019=131.24C)")
    log(f"Raffinate Benzene = {bz:.3f} wt% | Reboiler Duty ({es_name}) = {q_mw} MW")
    log("Tray | DCS Tag                  | DCS (C) | Sim (C) | Err (Sim-DCS)")
    sq_errs_corr = []
    for stg, (tag, ref_t) in DCS_TRAYS.items():
        sim_t = t_vals[stg - 1]
        err = sim_t - ref_t
        sq_errs_corr.append(err ** 2)
        log(f" {stg:3d} | {tag:<24s} | {ref_t:7.2f} | {sim_t:7.2f} | {err:+8.2f} C")
    rmse_trays = math.sqrt(sum(sq_errs_corr) / len(sq_errs_corr))
    rmse_all = math.sqrt((sum(sq_errs_corr) + (t_bott - DCS_REBOILER_T) ** 2) / (len(sq_errs_corr) + 1))
    log(f"--> RMSE (9 Trays with T76 vs 131.24C)       = {rmse_trays:.2f} C")
    log(f"--> RMSE (9 Trays + Reboiler Outlet 174.66C) = {rmse_all:.2f} C")


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 14_c0601_structure_check.py Started ===\n")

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

        case.Solver.CanSolve = False
        bm = case.BasisManager
        fp_basis3 = bm.FluidPackages.Item("Basis-3")
        comp_names = [str(fp_basis3.Components.Item(j).Name) for j in range(fp_basis3.Components.Count)]
        i_b = comp_names.index("BZ_1*")

        fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
        fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
        col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
        col6_fs = col6.ColumnFlowsheet

        for iter_attr in ["MaximumIterations", "MaxIterations"]:
            try:
                setattr(col6_fs, iter_attr, 50)
                break
            except Exception:
                pass

        tray_op = next(
            col6_fs.Operations.Item(i)
            for i in range(col6_fs.Operations.Count)
            if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection"
        )

        # 1. Inspect sub-operations in C-0601
        log("\n--- [1] C-0601 Internal Operations ---")
        for i in range(col6_fs.Operations.Count):
            op = col6_fs.Operations.Item(i)
            log(f"  Op[{i}]: Name={safe_get(op, 'Name')} | Type={safe_get(op, 'TypeName')}")

        # 2. Inspect Stage Efficiencies
        log("\n--- [2] Stage Efficiencies ---")
        eff_vec_found = False
        for attr in ["StageEfficiencyValue", "OverallEfficiencyValue", "StageEfficienciesValue", "EfficiencyValue"]:
            vals = safe_get(tray_op, attr, None)
            if vals is None:
                continue
            if isinstance(vals, (int, float)):
                log(f"  {attr} (scalar) = {float(vals):.4f}")
            else:
                try:
                    eff_list = [round(float(v), 4) for v in vals]
                    log(f"  {attr} (len={len(eff_list)}):")
                    start = 0
                    for idx in range(1, len(eff_list) + 1):
                        if idx == len(eff_list) or eff_list[idx] != eff_list[start]:
                            log(f"    Stages {start+1:2d}..{idx:2d}: eff = {eff_list[start]}")
                            start = idx
                    eff_vec_found = True
                except Exception as e:
                    log(f"  {attr} parse err: {e} (type={type(vals)})")
        if not eff_vec_found:
            log("  Probing tray_op TypeInfo for 'eff/feed/stage/tray/loc'...")
            try:
                ti = tray_op._oleobj_.GetTypeInfo()
                ta = ti.GetTypeAttr()
                for fi in range(ta[6]):
                    fd = ti.GetFuncDesc(fi)
                    fname = ti.GetNames(fd[0])[0]
                    if any(k in fname.lower() for k in ["eff", "feed", "stage", "tray", "loc"]):
                        log(f"    COM member: {fname}")
            except Exception as e:
                log(f"    TypeInfo probe err: {e}")

        # 3. Inspect Feed Locations
        log("\n--- [3] Attached Feeds & Stage Locations ---")
        try:
            feeds = col6.AttachedFeeds
            for i in range(feeds.Count):
                fs_item = feeds.Item(i)
                fname = str(safe_get(fs_item, "Name", ""))
                stg_loc = None
                for mname in ["FeedLocation", "GetFeedLocation", "FeedStage"]:
                    fn = safe_get(tray_op, mname, None)
                    if callable(fn):
                        try:
                            stg_loc = fn(fs_item)
                            break
                        except Exception:
                            pass
                log(f"  Feed[{i}]: {fname} | stage={stg_loc}")
        except Exception as e:
            log(f"  Feed inspect err: {e}")

        # 4. Set corrected 7/22 feeds (no olefin) and solve Baseline
        s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
        s_solv.Temperature.Value = 93.4033
        s_solv.Pressure.Value = 900.0
        s_solv.MassFlow.Value = FIXED_SOLV_TPH / 3.6
        set_stream_mass_fracs(s_solv, comp_names, {"SULFOLANE": 0.96747, "H2O": 0.03253})

        s_feed = find_item_fuzzy(fs_arom.MaterialStreams, "C6 fraction TO  C0601 FEED")
        s_feed.Temperature.Value = 104.0079
        s_feed.Pressure.Value = 300.0
        s_feed.MassFlow.Value = FIXED_FEED_TPH / 3.6
        set_stream_mass_fracs(s_feed, comp_names, {
            "2MP_1*": 0.585 * 0.31697, "nC6_1*": 0.585 * 0.31389, "3MP_1*": 0.585 * 0.24005,
            "22DMB_1*": 0.585 * 0.06460, "23DMB_1*": 0.585 * 0.06450,
            "MCP_1*": 0.085 * 0.92620, "CH_1*": 0.085 * 0.07380, "BZ_1*": 0.330,
        })

        specs = col6_fs.Specifications
        for i in range(specs.Count):
            specs.Item(i).IsActive = False
        sp_rr = find_item_fuzzy(specs, "Reflux Ratio")
        sp_bt = find_item_fuzzy(specs, "c0601_bott Draw Rate")
        sp_bu = find_item_fuzzy(specs, "Reboiler Boilup Ratio")
        sp_rr.IsActive = True
        sp_bt.IsActive = True
        sp_bu.IsActive = True
        sp_rr.Goal.Value = FIXED_RR
        sp_bu.Goal.Value = FIXED_BU

        case.Solver.CanSolve = True
        for bt in [198.0, 206.0, FIXED_BOTT_TPH]:
            sp_bt.Goal.Value = bt / 3.6
            wait_idle(case, 10.0)
            try:
                col6_fs.Run()
            except Exception:
                pass
            wait_idle(case, 12.0)

        print_profile("Current Feed Stage (Default, Stage 45)", tray_op, fs_arom, col6_fs, i_b)

        # 5. Also print reboiler internal streams & temperatures
        log("\n--- [4] C-0601 Internal Streams Near Bottom/Reboiler ---")
        for i in range(col6_fs.MaterialStreams.Count):
            ms = col6_fs.MaterialStreams.Item(i)
            mname = str(safe_get(ms, "Name", ""))
            mt = safe_get(ms, "TemperatureValue", None)
            mf = safe_get(ms, "MassFlowValue", None)
            if isinstance(mt, (int, float)):
                mf_str = f"{float(mf)*3.6:7.2f}" if isinstance(mf, (int, float)) else "    N/A"
                log(f"  InternalStream: {mname:<28s} | T={float(mt):7.2f} C | MassFlow={mf_str} t/h")

        # 6. Try moving C6 feed to Stage 50 (non-destructive; will restore to 45 after)
        log("\n--- [5] Testing C6 Feed at Stage 50 ---")
        moved = False
        try:
            # Find internal feed stream name inside col6_fs if needed
            for mname in ["SpecifyFeedLocation", "SetFeedLocation"]:
                fn = safe_get(tray_op, mname, None)
                if callable(fn):
                    try:
                        # Petro-SIM tray_op.SpecifyFeedLocation(feedStream, stageIndex)
                        case.Solver.CanSolve = False
                        fn(s_feed, 49)  # 0-based or 1-based; check stage 50
                        sp_rr.Goal.Value = FIXED_RR + 0.005
                        case.Solver.CanSolve = True
                        col6_fs.Run()
                        wait_idle(case, 10.0)
                        sp_rr.Goal.Value = FIXED_RR
                        col6_fs.Run()
                        wait_idle(case, 12.0)
                        moved = True
                        print_profile("After Moving C6 Feed (arg=49)", tray_op, fs_arom, col6_fs, i_b)
                        # Restore
                        case.Solver.CanSolve = False
                        fn(s_feed, 44)
                        case.Solver.CanSolve = True
                        break
                    except Exception as e:
                        log(f"  {mname} attempt err: {e}")
        except Exception as e:
            log(f"  Move feed err: {e}")
        if not moved:
            log("  (Feed stage move via COM not directly triggered; check COM member names printed in Section [2] above.)")

        log("\n=== 14_c0601_structure_check.py Completed ===")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
