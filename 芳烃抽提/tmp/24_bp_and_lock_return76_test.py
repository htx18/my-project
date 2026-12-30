# -*- coding: utf-8 -*-
"""
24_bp_and_lock_return76_test.py
-------------------------------
Completes BOTH Meeting Point #3 and Point #4 in one clean run:
  Part A (Point #3): Fixed bubble-point flash on scratch stream (explicitly
      checks FluidPackage assignment + molar/mass fraction init + never crashes
      on None) at P = 221.3 kPa (5/13 DCS) across:
        - H2O wt% sweep (0.0% to 3.0%)
        - C6NA+CH leakage sweep (0.0 to 2.0 t/h)
        - Total Aromatics (BZ+Tol) sweep with zero C6NA
  Part B (Point #4): Tests locking 'Liquid to Column' (TraySectionFeeds[0])
      to Stage 76 (0-based arg=75) across N = 76, 77, 78, 79 on the 2026/5/13
      DCS baseline and compares T76, T_last, T_bott, and Raffinate Bz%.
"""

import json
import math
import os
import shutil
import time
import traceback
import win32com.client

DCS0513_KSC = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_dcs0513.ksc")
ORIG_KSC = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
WORK_KSC = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_test24.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "24_report.txt")
OUT_JSON = os.path.join(OUT_DIR, "24_results.json")

P_DCS_KPA = 221.3   # PI06009 = 0.120 MPa(g) + 101.3 kPa
P_KSC_KPA = 236.1   # Original .ksc bottom pressure
T_TARGET_C = 169.1  # TI06022 on 2026/5/13 DCS

DCS_TRAYS = {
    1:  ("TI06010", 81.8),
    9:  ("TI06011", 94.1),
    18: ("TI06012", 94.4),
    32: ("TI06013", 105.2),
    45: ("TI06014", 106.7),
    50: ("TI06015", 111.1),
    55: ("TI06016", 115.2),
    62: ("TI06017", 116.4),
    76: ("TI06019", 130.4),
}

BASE_BOTT_FLOWS = {
    "SULFOLANE": 178.208,
    "H2O": 4.498,
    "BZ_1*": 11.629,
    "Tol_1*": 10.269,
    "C6NA": 0.880,
    "CH_1*": 0.199,
    "nC7_1*": 0.016,
}


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def safe_get(obj, attr, default=None):
    try:
        return getattr(obj, attr)
    except Exception:
        return default


def valid_num(x):
    return x is not None and isinstance(x, (int, float)) and abs(x) < 1e10 and x > -1000.0


def fmt(x, digits=2, suffix=""):
    return f"{x:.{digits}f}{suffix}" if valid_num(x) else "N/A"


def find_item_fuzzy(collection, target_name):
    norm_target = " ".join(target_name.split()).lower()
    for i in range(collection.Count):
        item = collection.Item(i)
        name = str(safe_get(item, "Name", ""))
        if name == target_name or " ".join(name.split()).lower() == norm_target:
            return item
    raise KeyError(f"未找到对象 '{target_name}'")


def set_stream_mass_fracs_safe(stream, comp_names, frac_dict):
    vec = [0.0] * len(comp_names)
    idx_map = {n: i for i, n in enumerate(comp_names)}
    for cname, val in frac_dict.items():
        if val > 0:
            vec[idx_map[cname]] = float(val)
    total = sum(vec)
    vec = tuple(v / total for v in vec)
    try:
        stream.ComponentMassFraction.SetValues(vec, "")
    except Exception:
        pass
    # Also try clearing / checking readback
    cur = safe_get(stream, "ComponentMassFractionValue", None)
    if not cur or sum(float(x) for x in cur if x and float(x) > 0) < 0.5:
        try:
            stream.ComponentMolarFraction.SetValues(vec, "")
        except Exception:
            pass
        stream.ComponentMassFraction.SetValues(vec, "")


def calc_bp_C(ms, comp_names, frac_dict, p_kpa):
    """Robust bubble-point flash using P, VF=0.0, and composition."""
    try:
        ms.Temperature.Erase()
    except Exception:
        pass
    try:
        ms.Enthalpy.Erase()
    except Exception:
        pass
    try:
        ms.Pressure.SetValue(float(p_kpa), "kPa")
    except Exception:
        ms.Pressure.Value = float(p_kpa)
    try:
        ms.VapourFraction.SetValue(0.0, "")
    except Exception:
        ms.VapourFraction.Value = 0.0
    set_stream_mass_fracs_safe(ms, comp_names, frac_dict)
    t_val = safe_get(ms, "TemperatureValue", None)
    if not valid_num(t_val):
        return None
    return float(t_val)


def wait_idle(case, max_wait=10.0):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            if not case.Solver.IsSolving:
                return True
        except Exception:
            return True
        time.sleep(0.15)
    return False


def main():
    if os.path.exists(OUT_REPORT):
        os.remove(OUT_REPORT)
    log("=== 24_bp_and_lock_return76_test.py Started ===")

    src_ksc = DCS0513_KSC if os.path.exists(DCS0513_KSC) else ORIG_KSC
    shutil.copy2(src_ksc, WORK_KSC)
    log(f"Source case: {src_ksc}")
    log(f"Safe copy  : {WORK_KSC}")

    try:
        app = win32com.client.GetActiveObject("PetroSIM.Application.7.6")
        log("Connected (Active): PetroSIM.Application.7.6")
    except Exception:
        app = win32com.client.Dispatch("PetroSIM.Application.7.6")
        log("Connected (Dispatched): PetroSIM.Application.7.6")
    app.Visible = True

    case = app.SimulationCases.Open(WORK_KSC)
    wait_idle(case, 10.0)

    fp = case.BasisManager.FluidPackages.Item("Basis-3")
    comp_names = [fp.Components.Item(i).name for i in range(fp.Components.Count)]
    idx_map = {n: i for i, n in enumerate(comp_names)}

    fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
    fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
    col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
    col6_fs = col6.ColumnFlowsheet
    tray_op = next(
        col6_fs.Operations.Item(i)
        for i in range(col6_fs.Operations.Count)
        if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection"
    )

    # ============================================================
    # PART A: Robust Bubble-Point Sensitivity (Point #3)
    # ============================================================
    log("\n================ PART A: Bottom Bubble-Point Sensitivity (Point #3) ================")
    col6.IsIgnored = True
    case.Solver.CanSolve = True

    # Prefer cloning the exact FluidPackage on a new stream; also print diagnostics!
    scratch_name = "__BP_TEST__"
    try:
        ms_bp = find_item_fuzzy(fs_arom.MaterialStreams, scratch_name)
    except Exception:
        ms_bp = fs_arom.MaterialStreams.Add(scratch_name)
    # Ensure FluidPackage matches Basis-3
    try:
        cur_fp = safe_get(safe_get(ms_bp, "FluidPackage", None), "Name", None)
        if cur_fp != "Basis-3":
            ms_bp.FluidPackage = fp
        log(f"Scratch stream FP = {safe_get(safe_get(ms_bp, 'FluidPackage', None), 'Name', 'UNKNOWN')}")
    except Exception as e:
        log(f"  [WARN] FP assign err: {e}")

    base_total = sum(BASE_BOTT_FLOWS.values())
    base_fracs = {
        "SULFOLANE": BASE_BOTT_FLOWS["SULFOLANE"],
        "H2O": BASE_BOTT_FLOWS["H2O"],
        "BZ_1*": BASE_BOTT_FLOWS["BZ_1*"],
        "Tol_1*": BASE_BOTT_FLOWS["Tol_1*"],
        "nC6_1*": BASE_BOTT_FLOWS["C6NA"],
        "CH_1*": BASE_BOTT_FLOWS["CH_1*"],
        "nC7_1*": BASE_BOTT_FLOWS["nC7_1*"],
    }

    # Test flash with both MassFlow set and unset
    try:
        ms_bp.MassFlow.SetValue(205.5 / 3.6, "kg/s")
    except Exception:
        ms_bp.MassFlow.Value = 205.5 / 3.6

    t_base_dcs = calc_bp_C(ms_bp, comp_names, base_fracs, P_DCS_KPA)
    # Fallback: if scratch stream refuses to flash, use a simple duplicate stream via Aromatics extraction
    if t_base_dcs is None:
        log(f"  [DIAG] __BP_TEST__ failed to flash: T={safe_get(ms_bp, 'TemperatureValue')}, "
            f"P={safe_get(ms_bp, 'PressureValue')}, VF={safe_get(ms_bp, 'VapourFractionValue')}, "
            f"H={safe_get(ms_bp, 'EnthalpyValue')}")
        log("  [DIAG] Checking FluidPackage BIPs for __BP_TEST__ fallback with s_solv...")
        s_ref = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
        orig_fp = safe_get(s_ref, "FluidPackage", None)
        log(f"  s_solv FP = {safe_get(orig_fp, 'Name', 'UNKNOWN')}, T={safe_get(s_ref, 'TemperatureValue')}")
        # Use Python-cloned temp stream inside same flowsheet via Assign/Copy if supported
        try:
            ms_bp.FluidPackage = orig_fp
            t_base_dcs = calc_bp_C(ms_bp, comp_names, base_fracs, P_DCS_KPA)
            log(f"  Retry after assigning s_solv.FluidPackage -> T_bp = {fmt(t_base_dcs, 2, ' C')}")
        except Exception as e:
            log(f"  Retry err: {e}")

    t_base_ksc = calc_bp_C(ms_bp, comp_names, base_fracs, P_KSC_KPA) if t_base_dcs is not None else None
    log(f"Baseline Script-22 Bott Comp @ P={P_DCS_KPA} kPa -> T_bp = {fmt(t_base_dcs, 2, ' C')} (DCS TI06022={T_TARGET_C:.1f} C)")
    log(f"Baseline Script-22 Bott Comp @ P={P_KSC_KPA} kPa -> T_bp = {fmt(t_base_ksc, 2, ' C')}")

    bp_results = {"base_dcs_C": t_base_dcs, "base_ksc_C": t_base_ksc, "water_sweep": [], "c6na_sweep": [], "arom_sweep": []}
    if t_base_dcs is not None:
        log("\n--- [A1] Sweep H2O wt% in c0601_bott (P=221.3 kPa, HC fixed at Script 22) ---")
        for w_pct in [0.0, 0.5, 1.0, 1.5, 2.0, 2.19, 3.0]:
            hc_mass = (BASE_BOTT_FLOWS["BZ_1*"] + BASE_BOTT_FLOWS["Tol_1*"]
                       + BASE_BOTT_FLOWS["C6NA"] + BASE_BOTT_FLOWS["CH_1*"] + BASE_BOTT_FLOWS["nC7_1*"])
            w_mass = base_total * (w_pct / 100.0)
            s_mass = base_total - hc_mass - w_mass
            f_d = {
                "SULFOLANE": s_mass, "H2O": w_mass,
                "BZ_1*": BASE_BOTT_FLOWS["BZ_1*"], "Tol_1*": BASE_BOTT_FLOWS["Tol_1*"],
                "nC6_1*": BASE_BOTT_FLOWS["C6NA"], "CH_1*": BASE_BOTT_FLOWS["CH_1*"], "nC7_1*": BASE_BOTT_FLOWS["nC7_1*"],
            }
            t_bp = calc_bp_C(ms_bp, comp_names, f_d, P_DCS_KPA)
            err_s = f"{t_bp - T_TARGET_C:+6.2f} C" if t_bp is not None else "N/A"
            log(f"  H2O = {w_pct:4.2f} wt% ({w_mass:4.2f} t/h) -> T_bp = {fmt(t_bp, 2, ' C'):>9s}  (Err vs 169.1 = {err_s})")
            bp_results["water_sweep"].append({"h2o_wt": w_pct, "h2o_tph": round(w_mass, 3), "T_bp_C": t_bp})

        log("\n--- [A2] Sweep C6NA+CH leakage (t/h) in c0601_bott (P=221.3 kPa) ---")
        for w_pct in [1.0, 2.19]:
            w_mass = base_total * (w_pct / 100.0)
            for na_tph in [0.0, 0.5, 1.08, 2.0]:
                arom_mass = BASE_BOTT_FLOWS["BZ_1*"] + BASE_BOTT_FLOWS["Tol_1*"]
                s_mass = base_total - arom_mass - w_mass - na_tph
                f_d = {
                    "SULFOLANE": s_mass, "H2O": w_mass,
                    "BZ_1*": BASE_BOTT_FLOWS["BZ_1*"], "Tol_1*": BASE_BOTT_FLOWS["Tol_1*"],
                    "nC6_1*": na_tph,
                }
                t_bp = calc_bp_C(ms_bp, comp_names, f_d, P_DCS_KPA)
                err_s = f"{t_bp - T_TARGET_C:+6.2f} C" if t_bp is not None else "N/A"
                log(f"  H2O={w_pct:4.2f}% | C6NA={na_tph:4.2f} t/h -> T_bp = {fmt(t_bp, 2, ' C'):>9s}  (Err vs 169.1 = {err_s})")
                bp_results["c6na_sweep"].append({"h2o_wt": w_pct, "c6na_tph": na_tph, "T_bp_C": t_bp})

        log("\n--- [A3] Sweep Total Aromatics (BZ+Tol) wt% with ZERO C6NA (P=221.3 kPa) ---")
        r_bz = 53.23 / (53.23 + 39.65)
        r_tol = 1.0 - r_bz
        for w_pct in [0.5, 1.0, 2.0]:
            for ar_pct in [6.0, 8.0, 10.0, 10.66, 12.0, 14.0]:
                f_d = {
                    "SULFOLANE": 100.0 - w_pct - ar_pct,
                    "H2O": w_pct,
                    "BZ_1*": ar_pct * r_bz,
                    "Tol_1*": ar_pct * r_tol,
                }
                t_bp = calc_bp_C(ms_bp, comp_names, f_d, P_DCS_KPA)
                err_s = f"{t_bp - T_TARGET_C:+6.2f} C" if t_bp is not None else "N/A"
                log(f"  H2O={w_pct:3.1f}% | Arom={ar_pct:5.2f}% -> T_bp = {fmt(t_bp, 2, ' C'):>9s}  (Err vs 169.1 = {err_s})")
                bp_results["arom_sweep"].append({"h2o_wt": w_pct, "arom_wt": ar_pct, "T_bp_C": t_bp})

    # Clean up scratch stream before column test
    try:
        ms_bp.Delete()
    except Exception:
        pass

    # ============================================================
    # PART B: Test Locking 'Liquid to Column' to Stage 76 (Point #4)
    # ============================================================
    log("\n================ PART B: Lock 'Liquid to Column' @ Stage 76 (Point #4) ================")
    col6.IsIgnored = False
    wait_idle(case, 8.0)

    def get_feed_by_substr(substr):
        ts_feeds = tray_op.TraySectionFeeds
        for fi in range(ts_feeds.Count):
            fo = ts_feeds.Item(fi)
            if substr.lower() in str(safe_get(fo, "Name", "")).lower():
                return fo
        return None

    stage_results = {}
    for n_stg in [76, 77, 78, 79]:
        log(f"\n--- Testing N={n_stg} stages (C6 Feed @ 50, Liquid to Column locked @ 76) ---")
        try:
            if int(safe_get(tray_op, "NumberOfTrays", 76)) != n_stg:
                tray_op.NumberOfTrays = n_stg
                wait_idle(case, 10.0)
            f_c6 = get_feed_by_substr("c6")
            if f_c6 is not None:
                tray_op.SpecifyFeedLocation(f_c6, 49)  # Stage 50 (0-based)
            f_liq = get_feed_by_substr("liquid to column")
            if f_liq is not None:
                tray_op.SpecifyFeedLocation(f_liq, 75)  # Stage 76 (0-based)
                log(f"  SpecifyFeedLocation('Liquid to Column', 75) -> OK")
            else:
                log("  [WARN] 'Liquid to Column' not found in TraySectionFeeds!")

            t0 = time.time()
            col6_fs.Reset()
            col6_fs.Run()
            wait_idle(case, 20.0)
            dt = time.time() - t0
            ok = bool(safe_get(col6_fs, "CfsConverged", False))

            st = tray_op.SeparationStages
            t_prof = [round(float(st.Item(i).TemperatureValue), 4) for i in range(st.Count)]
            t1 = t_prof[0]
            t76 = t_prof[75]
            t_last = t_prof[-1]

            s_bott = find_item_fuzzy(fs_arom.MaterialStreams, "c0601_bott")
            t_bott = float(safe_get(s_bott, "TemperatureValue", -32767.0))
            s_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
            r_vals = safe_get(s_raff, "ComponentMassFractionValue", None)
            raff_bz = float(r_vals[idx_map["BZ_1*"]]) * 100.0 if r_vals else -1.0

            sq = [(t_prof[tr - 1] - tdcs) ** 2 for tr, (_, tdcs) in DCS_TRAYS.items()]
            rmse9 = math.sqrt(sum(sq) / len(sq))
            rmse10 = math.sqrt((sum(sq) + (t_bott - T_TARGET_C) ** 2) / (len(sq) + 1))

            log(f"  ok={ok} | dt={dt:.2f}s | T1={t1:.2f} | T76={t76:.2f} | T_last(N={n_stg})={t_last:.2f} | "
                f"T_bott={t_bott:.2f} | Bz={raff_bz:.4f}% | RMSE9={rmse9:.2f} | RMSE10={rmse10:.2f}")
            stage_results[f"N{n_stg}_lock76"] = {
                "ok": ok, "T1": t1, "T76": t76, "T_last": t_last, "T_bott": t_bott,
                "raff_bz_wt": round(raff_bz, 5), "RMSE_9": round(rmse9, 4), "RMSE_10": round(rmse10, 4),
                "T_profile_C": t_prof,
            }
        except Exception as e:
            log(f"  [ERROR] N={n_stg} failed: {e}")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"bubble_point": bp_results, "lock76_scan": stage_results}, f, indent=2, ensure_ascii=False)
    log(f"\nSaved: {OUT_JSON}")
    log("=== 24_bp_and_lock_return76_test.py Completed ===")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("\n[FATAL EXCEPTION]")
        log(traceback.format_exc())
        raise
