# -*- coding: utf-8 -*-
"""
25_n77_dcs0513_water_boilup_scan.py
-----------------------------------
Locks in N = 77 stages (76 real + 1 virtual bottom equilibrium stage),
C6 Feed @ Stage 50, full 2026/5/13 DCS boundary conditions (incl. Benzene,
Toluene, C7NA, C5), and runs a clean 5 x 3 grid scan over the two physical
levers identified by our bubble-point inversion:
  - Lean solvent water wt%: [0.5, 1.0, 1.5, 2.0, 3.25] %
  - Reboiler boilup ratio : [0.30, 0.45, 0.60]

Reports full temperature errors (RMSE_9, RMSE_10, T1, T76, T_bott),
Raffinate Benzene wt%, bottom C6NA+CH leakage (t/h), and bottom H2O (t/h).
"""

import csv
import json
import math
import os
import shutil
import time
import traceback
import win32com.client

KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_n77_dcs0513.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "25_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "25_grid.csv")
OUT_JSON = os.path.join(OUT_DIR, "25_best_profile.json")

TARGET_STAGES = 77
C6_FEED_STAGE = 50

# 2026/5/13 DCS Boundary Conditions
FEED_T_C = 98.0
FEED_P_KPA = 300.0
FEED_FLOW_TPH = 56.7

SOLV_T_C = 94.7
SOLV_P_KPA = 900.0
SOLV_FLOW_TPH = 184.2

BOTT_DRAW_TPH = 205.5
REFLUX_RATIO = 9.61 / 36.00  # 0.2669

DCS_FEED_WT = {
    "C5": 0.006523,
    "C6NA": 0.376272,
    "C7NA": 0.229951 + 0.001022,
    "BZ": 0.205116,
    "TOL": 0.181120,
}

C6NA_SPLIT = {
    "2MP_1*": 0.585 * 0.31697,
    "nC6_1*": 0.585 * 0.31389,
    "3MP_1*": 0.585 * 0.24005,
    "22DMB_1*": 0.585 * 0.06460,
    "23DMB_1*": 0.585 * 0.06450,
    "MCP_1*": 0.085 * 0.92620,
    "CH_1*": 0.085 * 0.07380,
}
_s = sum(C6NA_SPLIT.values())
C6NA_SPLIT = {k: v / _s for k, v in C6NA_SPLIT.items()}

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
DCS_TBOTT_C = 169.1

WATER_LIST = [0.03253, 0.020, 0.015, 0.010, 0.005]
BOILUP_LIST = [0.30, 0.45, 0.60]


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
    idx_map = {n: i for i, n in enumerate(comp_names)}
    for cname, val in frac_dict.items():
        if val > 0:
            vec[idx_map[cname]] = float(val)
    total = sum(vec)
    vec = tuple(v / total for v in vec)
    try:
        cur_mol = stream.ComponentMolarFractionValue
        if not cur_mol or sum(float(x) for x in cur_mol if x and float(x) > 0) < 0.5:
            stream.ComponentMolarFraction.SetValues(vec, "")
    except Exception:
        pass
    stream.ComponentMassFraction.SetValues(vec, "")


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
    log("=== 25_n77_dcs0513_water_boilup_scan.py Started ===")
    shutil.copy2(KSC_IN, KSC_OUT)

    try:
        app = win32com.client.GetActiveObject("PetroSIM.Application.7.6")
        log("Connected (Active): PetroSIM.Application.7.6")
    except Exception:
        app = win32com.client.Dispatch("PetroSIM.Application.7.6")
        log("Connected (Dispatched): PetroSIM.Application.7.6")
    app.Visible = True

    case = app.SimulationCases.Open(KSC_OUT)
    wait_idle(case, 10.0)

    fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
    fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
    col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
    col6_fs = col6.ColumnFlowsheet
    tray_op = next(
        col6_fs.Operations.Item(i)
        for i in range(col6_fs.Operations.Count)
        if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection"
    )
    try:
        dup = find_item_fuzzy(fs_arom.Operations, "C-0601-1")
        dup.IsIgnored = True
    except Exception:
        pass

    # Fill missing SULFOLANE <-> Tol_1* BIP safely (CanSolve=False, NO StartBasisChange)
    fp = case.BasisManager.FluidPackages.Item("Basis-3")
    pp = fp.PropertyPackage
    comp_names = [fp.Components.Item(i).name for i in range(fp.Components.Count)]
    idx_map = {n: i for i, n in enumerate(comp_names)}

    case.Solver.CanSolve = False
    aij_vars = pp.Aij.Variables
    i_s, i_b, i_t = idx_map["SULFOLANE"], idx_map["BZ_1*"], idx_map["Tol_1*"]
    vt_ij = float(win32com.client.Dispatch(aij_vars[i_s][i_t]).Value)
    vt_ji = float(win32com.client.Dispatch(aij_vars[i_t][i_s]).Value)
    if not valid_num(vt_ij) or not valid_num(vt_ji):
        vb_ij = float(win32com.client.Dispatch(aij_vars[i_s][i_b]).Value)
        vb_ji = float(win32com.client.Dispatch(aij_vars[i_b][i_s]).Value)
        win32com.client.Dispatch(aij_vars[i_s][i_t]).Value = vb_ij
        win32com.client.Dispatch(aij_vars[i_t][i_s]).Value = vb_ji
        log(f"[BIP FILL] SULFOLANE<->Tol_1* initialized to BZ analog ({vb_ij:.2f}, {vb_ji:.2f})")

    case.Solver.CanSolve = True
    wait_idle(case, 10.0)

    # Set N=77 stages & C6 Feed @ 50 (Active mode required!)
    if int(safe_get(tray_op, "NumberOfTrays", 76)) != TARGET_STAGES:
        tray_op.NumberOfTrays = TARGET_STAGES
        wait_idle(case, 10.0)
    for fi in range(tray_op.TraySectionFeeds.Count):
        fo = tray_op.TraySectionFeeds.Item(fi)
        if "c6" in str(safe_get(fo, "Name", "")).lower():
            tray_op.SpecifyFeedLocation(fo, C6_FEED_STAGE - 1)
            break
    log(f"Topology ready: N={safe_get(tray_op, 'NumberOfTrays')} stages, C6 Feed @ {C6_FEED_STAGE}")

    # Set fixed feed stream
    feed_dict = {
        "nC5_1*": DCS_FEED_WT["C5"],
        "nC7_1*": DCS_FEED_WT["C7NA"],
        "BZ_1*": DCS_FEED_WT["BZ"],
        "Tol_1*": DCS_FEED_WT["TOL"],
    }
    for k, frac in C6NA_SPLIT.items():
        feed_dict[k] = DCS_FEED_WT["C6NA"] * frac

    s_feed = find_item_fuzzy(fs_arom.MaterialStreams, "C6 fraction TO  C0601 FEED")
    s_feed.Temperature.Value = FEED_T_C
    s_feed.Pressure.Value = FEED_P_KPA
    s_feed.MassFlow.Value = FEED_FLOW_TPH / 3.6
    set_stream_mass_fracs(s_feed, comp_names, feed_dict)

    s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
    s_solv.Temperature.Value = SOLV_T_C
    s_solv.Pressure.Value = SOLV_P_KPA
    s_solv.MassFlow.Value = SOLV_FLOW_TPH / 3.6
    set_stream_mass_fracs(s_solv, comp_names, {"SULFOLANE": 1.0 - WATER_LIST[0], "H2O": WATER_LIST[0]})

    for iter_attr in ["MaximumIterations", "MaxIterations"]:
        try:
            setattr(col6_fs, iter_attr, 45)
            break
        except Exception:
            pass

    specs = col6_fs.Specifications
    for i in range(specs.Count):
        specs.Item(i).IsActive = False
    sp_rr = find_item_fuzzy(specs, "Reflux Ratio")
    sp_bt = find_item_fuzzy(specs, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(specs, "Reboiler Boilup Ratio")
    sp_rr.IsActive = True
    sp_bt.IsActive = True
    sp_bu.IsActive = True
    sp_rr.GoalValue = REFLUX_RATIO
    sp_bu.GoalValue = BOILUP_LIST[0]

    # Warm-start to 205.5 t/h
    log("\n--- Stepped Warm-Start (N=77, H2O=3.25%, BU=0.30) ---")
    for b_tph in [190.0, 198.0, BOTT_DRAW_TPH]:
        sp_bt.GoalValue = b_tph / 3.6
        col6_fs.Reset()
        col6_fs.Run()
        wait_idle(case, 15.0)
        st = tray_op.SeparationStages
        log(f"  bott={b_tph:6.2f} | ok={bool(safe_get(col6_fs, 'CfsConverged', False))} | "
            f"T76={float(st.Item(75).TemperatureValue):.2f} | T77={float(st.Item(76).TemperatureValue):.2f}")

    # 5 x 3 Grid Scan
    log("\n================ 5 x 3 Grid Scan: H2O wt% vs Boilup Ratio ================")
    log(f"{'H2O%':>5s} | {'BU':>4s} | {'ok':>5s} | {'T1':>6s} | {'T76':>6s} | {'Tbott':>6s} | {'Bz%':>7s} | {'NA_bot':>6s} | {'H2O_b':>5s} | {'RMSE9':>5s} | {'RMSE10':>6s}")

    c6na_names = list(C6NA_SPLIT.keys())
    rows = []
    best_rmse10 = float("inf")
    best_payload = None

    for w_frac in WATER_LIST:
        set_stream_mass_fracs(s_solv, comp_names, {"SULFOLANE": 1.0 - w_frac, "H2O": w_frac})
        for bu in BOILUP_LIST:
            sp_bu.GoalValue = bu
            sp_bt.GoalValue = BOTT_DRAW_TPH / 3.6
            t0 = time.time()
            col6_fs.Reset()
            col6_fs.Run()
            wait_idle(case, 20.0)
            dt = time.time() - t0
            ok = bool(safe_get(col6_fs, "CfsConverged", False))

            st = tray_op.SeparationStages
            t_prof = [round(float(st.Item(i).TemperatureValue), 4) for i in range(st.Count)]
            p_prof = [round(float(st.Item(i).PressureValue), 4) for i in range(st.Count)]
            t1 = t_prof[0]
            t76 = t_prof[75]

            s_bott = find_item_fuzzy(fs_arom.MaterialStreams, "c0601_bott")
            t_bott = float(safe_get(s_bott, "TemperatureValue", -32767.0))
            b_flow_tph = float(safe_get(s_bott, "MassFlowValue", 0.0)) * 3.6
            b_vals = safe_get(s_bott, "ComponentMassFractionValue", None)

            na_bot_tph = -1.0
            h2o_bot_tph = -1.0
            h2o_bot_wt = -1.0
            if b_vals and b_flow_tph > 0:
                na_bot_tph = b_flow_tph * sum(float(b_vals[idx_map[k]]) for k in c6na_names)
                h2o_bot_wt = float(b_vals[idx_map["H2O"]]) * 100.0
                h2o_bot_tph = b_flow_tph * float(b_vals[idx_map["H2O"]])

            s_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
            r_vals = safe_get(s_raff, "ComponentMassFractionValue", None)
            raff_bz = float(r_vals[idx_map["BZ_1*"]]) * 100.0 if r_vals else -1.0

            if ok and valid_num(t_bott) and all(valid_num(t_prof[tr - 1]) for tr in DCS_TRAYS):
                sq = [(t_prof[tr - 1] - tdcs) ** 2 for tr, (_, tdcs) in DCS_TRAYS.items()]
                rmse9 = math.sqrt(sum(sq) / len(sq))
                rmse10 = math.sqrt((sum(sq) + (t_bott - DCS_TBOTT_C) ** 2) / (len(sq) + 1))
            else:
                rmse9, rmse10 = 999.0, 999.0

            log(f"{w_frac*100:5.2f} | {bu:4.2f} | {str(ok):>5s} | {t1:6.2f} | {t76:6.2f} | {t_bott:6.2f} | "
                f"{raff_bz:7.4f} | {na_bot_tph:6.3f} | {h2o_bot_tph:5.2f} | {rmse9:5.2f} | {rmse10:6.2f}")

            row = {
                "h2o_solv_wt": round(w_frac * 100, 3),
                "boilup": bu,
                "converged": ok,
                "elapsed_s": round(dt, 2),
                "T1": round(t1, 3),
                "T76": round(t76, 3),
                "T_bott": round(t_bott, 3),
                "raff_bz_wt": round(raff_bz, 5),
                "na_bot_tph": round(na_bot_tph, 4),
                "h2o_bot_tph": round(h2o_bot_tph, 4),
                "h2o_bot_wt": round(h2o_bot_wt, 4),
                "RMSE_9": round(rmse9, 4),
                "RMSE_10": round(rmse10, 4),
            }
            rows.append(row)

            if ok and rmse10 < best_rmse10:
                best_rmse10 = rmse10
                best_payload = {
                    "tag": f"Best N=77 DCS0513 (H2O={w_frac*100:.2f}%, BU={bu:.2f})",
                    "params": row,
                    "T_profile_C": t_prof,
                    "P_profile_kPa": p_prof,
                }

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    if best_payload is not None:
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(best_payload, f, indent=2, ensure_ascii=False)
        log(f"\nBest Case: {best_payload['tag']} | RMSE10={best_rmse10:.2f} C | "
            f"T76={best_payload['params']['T76']:.2f} C | Tbott={best_payload['params']['T_bott']:.2f} C | "
            f"Bz={best_payload['params']['raff_bz_wt']:.4f}% | NA_bot={best_payload['params']['na_bot_tph']:.3f} t/h")
    else:
        log("\n[WARN] No converged case found!")

    case.SaveAs(KSC_OUT)
    log(f"Saved: {OUT_CSV}, {OUT_JSON}, {KSC_OUT}")
    log("=== 25_n77_dcs0513_water_boilup_scan.py Completed ===")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("\n[FATAL EXCEPTION]")
        log(traceback.format_exc())
        raise
