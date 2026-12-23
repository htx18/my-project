# -*- coding: utf-8 -*-
"""
19_data_recon_and_bip_calib.py
Fast Data Reconciliation (meter error factors +/-5%) + BIP Calibration on N=77, Feed@50:
  - Uses proven optimal topology from Script 18: N=77 stages (76 real + 1 virtual bottom) + C6 Feed @ 50.
  - Jointly calibrates (36 fast trials, ~2-3 min total):
      * f_solv in [0.95, 1.05] (lean solvent FIC06004 = 193.34 t/h systematic error factor)
      * f_bott in [0.95, 1.05] (bottom draw  FIC06015 = 213.39 t/h systematic error factor)
      * 4 core BIPs (A_sb, A_bs, A_sh, A_hs), with A_bs floored at 0.82x (~251) to avoid
        the A_bs < 245 divergence cliff discovered in Script 18.
  - Objective: RMSE_all10 across 9 real trays (T76 vs 131.24 C) + c0601_bott (vs 174.66 C).
  - Exports full 77-stage T/P profile, compositions, and duties to 19_best_profile.json for plotting.
"""

import os
import csv
import json
import time
import math
import random
import traceback
import win32com.client

KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_n77_reconciled.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "19_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "19_trials.csv")
OUT_BEST_JSON = os.path.join(OUT_DIR, "19_best_profile.json")

TARGET_STAGES = 77
C6_FEED_STAGE = 50
N_TRIALS = 36

DCS_TRAYS = {
    1:  84.59,
    9:  96.76,
    18: 94.98,
    32: 100.66,
    45: 105.65,
    50: 105.65,
    55: 113.06,
    62: 116.26,
    76: 131.24,   # TI06019
}
DCS_BOTT_T = 174.66  # TI06022

BASE_SOLV_TPH = 193.34     # FIC06004
BASE_FEED_TPH = 65.9891    # FIC06007
BASE_BOTT_TPH = 213.3891   # FIC06015
FIXED_RR = 0.31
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


def wait_idle(case, max_wait=10.0):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            if not case.Solver.IsSolving:
                return True
        except Exception:
            return True
        time.sleep(0.15)
    try:
        case.Solver.CanSolve = False
    except Exception:
        pass
    return False


def valid_temp(val):
    return isinstance(val, (int, float)) and 10.0 < float(val) < 290.0


def warm_start(case, col6_fs, s_solv, sp_rr, sp_bt, sp_bu, tray_op, solv_tph=BASE_SOLV_TPH, bott_tph=BASE_BOTT_TPH):
    case.Solver.CanSolve = False
    s_solv.MassFlow.Value = solv_tph / 3.6
    sp_rr.Goal.Value = FIXED_RR
    sp_bu.Goal.Value = FIXED_BU
    case.Solver.CanSolve = True
    ok = False
    for bt in [198.0, 206.0, bott_tph]:
        sp_bt.Goal.Value = bt / 3.6
        wait_idle(case, 8.0)
        try:
            col6_fs.Run()
        except Exception:
            pass
        wait_idle(case, 10.0)
        t_vals = [float(t) for t in tray_op.TemperatureValue]
        ok = len(t_vals) >= 76 and all(valid_temp(t) for t in t_vals)
    return ok


def capture_snapshot(tray_op, fs_arom, col6_fs, comp_names, tag):
    snap = {"tag": tag}
    try:
        snap["T_profile_C"] = [round(float(t), 4) for t in tray_op.TemperatureValue]
    except Exception:
        snap["T_profile_C"] = []
    try:
        pv = safe_get(tray_op, "PressureValue", None)
        snap["P_profile_kPa"] = [round(float(p), 4) for p in pv] if pv is not None else []
    except Exception:
        snap["P_profile_kPa"] = []
    snap["streams"] = {}
    for sname in ["c0601_bott", "Raffinate oil"]:
        try:
            st = find_item_fuzzy(fs_arom.MaterialStreams, sname)
            mfs = st.ComponentMassFractionValue
            comp_nz = {comp_names[j]: round(float(mfs[j]), 6) for j in range(len(comp_names)) if mfs and float(mfs[j]) > 1e-6}
            snap["streams"][sname] = {
                "T_C": round(float(st.TemperatureValue), 4),
                "P_kPa": round(float(st.PressureValue), 4),
                "MassFlow_tph": round(float(st.MassFlowValue) * 3.6, 4),
                "mass_fracs_nz": comp_nz,
            }
        except Exception:
            pass
    snap["energy_MW"] = {}
    try:
        for ei in range(col6_fs.EnergyStreams.Count):
            es = col6_fs.EnergyStreams.Item(ei)
            hv = safe_get(es, "HeatFlowValue", None)
            if isinstance(hv, (int, float)):
                snap["energy_MW"][str(safe_get(es, "Name", ""))] = round(float(hv) / 1000.0, 4)
    except Exception:
        pass
    return snap


def evaluate_trial(case, col6_fs, fs_arom, tray_op, bip_cells, s_solv, sp_rr, sp_bt, idx_bz,
                   bips, f_solv, f_bott):
    solv_tph = BASE_SOLV_TPH * f_solv
    bott_tph = BASE_BOTT_TPH * f_bott

    case.Solver.CanSolve = False
    for k, cell in bip_cells.items():
        cell.Value = float(bips[k])
    s_solv.MassFlow.Value = solv_tph / 3.6
    sp_bt.Goal.Value = bott_tph / 3.6

    t0 = time.time()
    # Gentle nudge if first trial has identical spec
    sp_rr.Goal.Value = FIXED_RR + 0.003
    case.Solver.CanSolve = True
    try:
        col6_fs.Run()
    except Exception:
        pass
    if not wait_idle(case, 8.0):
        return 999.0, 999.0, None, {"elapsed": time.time() - t0, "converged": False, "timeout": True}

    sp_rr.Goal.Value = FIXED_RR
    try:
        col6_fs.Run()
    except Exception:
        pass
    finished = wait_idle(case, 10.0)
    elapsed = time.time() - t0
    if not finished:
        return 999.0, 999.0, None, {"elapsed": elapsed, "converged": False, "timeout": True}

    t_vals = [float(t) for t in tray_op.TemperatureValue]
    st_bott = find_item_fuzzy(fs_arom.MaterialStreams, "c0601_bott")
    t_bott = float(st_bott.TemperatureValue)
    if len(t_vals) < 76 or not all(valid_temp(t) for t in t_vals) or not valid_temp(t_bott):
        return 999.0, 999.0, None, {"elapsed": elapsed, "converged": False, "timeout": False, "T_bott": t_bott}

    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    mfs = st_raff.ComponentMassFractionValue
    bz_wt = float(mfs[idx_bz]) * 100.0 if mfs and float(mfs[idx_bz]) >= 0 else None

    sq_9 = [(t_vals[stg - 1] - ref_t) ** 2 for stg, ref_t in DCS_TRAYS.items()]
    rmse_9 = math.sqrt(sum(sq_9) / len(sq_9))
    rmse_10 = math.sqrt((sum(sq_9) + (t_bott - DCS_BOTT_T) ** 2) / 10.0)

    meta = {"elapsed": elapsed, "converged": True, "timeout": False, "T_bott": t_bott, "RMSE_9": rmse_9}
    for stg in DCS_TRAYS:
        meta[f"T{stg}"] = t_vals[stg - 1]
    return rmse_10, rmse_9, bz_wt, meta


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 19_data_recon_and_bip_calib.py Started ===\n")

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

        case.SaveAs(KSC_OUT)
        case.Solver.CanSolve = False

        bm = case.BasisManager
        fp_basis3 = bm.FluidPackages.Item("Basis-3")
        pp = fp_basis3.PropertyPackage
        aij = pp.Aij
        comp_names = [str(fp_basis3.Components.Item(j).Name) for j in range(fp_basis3.Components.Count)]
        i_s = comp_names.index("SULFOLANE")
        i_b = comp_names.index("BZ_1*")
        i_h = comp_names.index("nC6_1*")

        bip_cells = {
            "A_sb": win32com.client.Dispatch(aij.Variables[i_s][i_b]),
            "A_bs": win32com.client.Dispatch(aij.Variables[i_b][i_s]),
            "A_sh": win32com.client.Dispatch(aij.Variables[i_s][i_h]),
            "A_hs": win32com.client.Dispatch(aij.Variables[i_h][i_s]),
        }
        base_bips = {k: float(cell.Value) for k, cell in bip_cells.items()}

        fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
        fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
        col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
        col6_fs = col6.ColumnFlowsheet

        for iter_attr in ["MaximumIterations", "MaxIterations"]:
            try:
                setattr(col6_fs, iter_attr, 35)
                break
            except Exception:
                pass

        tray_op = next(
            col6_fs.Operations.Item(i)
            for i in range(col6_fs.Operations.Count)
            if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection"
        )

        # Configure N=77 stages & C6 Feed @ 50 (Active mode required)
        case.Solver.CanSolve = True
        wait_idle(case, 8.0)
        if int(safe_get(tray_op, "NumberOfTrays", 76)) != TARGET_STAGES:
            tray_op.NumberOfTrays = TARGET_STAGES
            wait_idle(case, 10.0)
        try:
            ts_feeds = tray_op.TraySectionFeeds
            for fi in range(ts_feeds.Count):
                f_obj = ts_feeds.Item(fi)
                if "c6" in str(safe_get(f_obj, "Name", "")).lower():
                    tray_op.SpecifyFeedLocation(f_obj, C6_FEED_STAGE - 1)
                    break
        except Exception as e:
            log(f"  [WARN] SpecifyFeedLocation err: {e}")
        log(f"Configured N={safe_get(tray_op, 'NumberOfTrays')}, Feed={C6_FEED_STAGE}")

        s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
        s_solv.Temperature.Value = 93.4033
        s_solv.Pressure.Value = 900.0
        s_solv.MassFlow.Value = BASE_SOLV_TPH / 3.6
        set_stream_mass_fracs(s_solv, comp_names, {"SULFOLANE": 0.96747, "H2O": 0.03253})

        s_feed = find_item_fuzzy(fs_arom.MaterialStreams, "C6 fraction TO  C0601 FEED")
        s_feed.Temperature.Value = 104.0079
        s_feed.Pressure.Value = 300.0
        s_feed.MassFlow.Value = BASE_FEED_TPH / 3.6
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

        warm_start(case, col6_fs, s_solv, sp_rr, sp_bt, sp_bu, tray_op)

        # Safe BIP bounds (A_bs floored at 0.82x ~= 251 to stay clear of divergence cliff)
        bip_bounds = {
            "A_sb": (base_bips["A_sb"] * 0.80, base_bips["A_sb"] * 1.25),
            "A_bs": (base_bips["A_bs"] * 0.82, base_bips["A_bs"] * 1.20),
            "A_sh": (base_bips["A_sh"] * 0.80, base_bips["A_sh"] * 1.20),
            "A_hs": (base_bips["A_hs"] * 0.80, base_bips["A_hs"] * 1.20),
        }

        rng = random.Random(20261224)
        keys = list(base_bips.keys())
        best_rmse10 = float("inf")
        best_bips = dict(base_bips)
        best_fs, best_fb = 1.0, 1.0
        rows = []

        for t_idx in range(N_TRIALS):
            if t_idx == 0:
                cand = dict(base_bips)
                f_s, f_b = 1.0, 1.0
            elif t_idx < 18:
                cand = {k: rng.uniform(*bip_bounds[k]) for k in keys}
                f_s = rng.uniform(0.95, 1.05)
                f_b = rng.uniform(0.95, 1.05)
            elif t_idx < 28:
                cand = {k: max(bip_bounds[k][0], min(bip_bounds[k][1], best_bips[k] * rng.uniform(0.92, 1.08))) for k in keys}
                f_s = max(0.95, min(1.05, best_fs + rng.uniform(-0.02, 0.02)))
                f_b = max(0.95, min(1.05, best_fb + rng.uniform(-0.02, 0.02)))
            else:
                cand = {k: max(bip_bounds[k][0], min(bip_bounds[k][1], best_bips[k] * rng.uniform(0.96, 1.04))) for k in keys}
                f_s = max(0.95, min(1.05, best_fs + rng.uniform(-0.008, 0.008)))
                f_b = max(0.95, min(1.05, best_fb + rng.uniform(-0.008, 0.008)))

            log(
                f"[{t_idx+1:02d}/{N_TRIALS}] TRY: f_solv={f_s:.4f} ({BASE_SOLV_TPH*f_s:.2f}t/h) "
                f"f_bott={f_b:.4f} ({BASE_BOTT_TPH*f_b:.2f}t/h) | A_sb={cand['A_sb']:.1f} A_bs={cand['A_bs']:.1f} A_sh={cand['A_sh']:.1f} A_hs={cand['A_hs']:.1f}"
            )
            rmse_10, rmse_9, bz_wt, meta = evaluate_trial(
                case, col6_fs, fs_arom, tray_op, bip_cells, s_solv, sp_rr, sp_bt, i_b, cand, f_s, f_b
            )
            if not meta.get("converged", False):
                log(f"  -> [ABORT/DIVERGED] meta={meta}; restoring best state...")
                case.Solver.CanSolve = False
                for k, cell in bip_cells.items():
                    cell.Value = best_bips[k]
                warm_start(case, col6_fs, s_solv, sp_rr, sp_bt, sp_bu, tray_op,
                           BASE_SOLV_TPH * best_fs, BASE_BOTT_TPH * best_fb)
            elif rmse_10 < best_rmse10:
                best_rmse10 = rmse_10
                best_bips = dict(cand)
                best_fs, best_fb = f_s, f_b

            rec = {
                "trial": t_idx + 1,
                "rmse_all10_C": round(rmse_10, 4),
                "rmse_9trays_C": round(rmse_9, 4),
                "f_solv": round(f_s, 5),
                "f_bott": round(f_b, 5),
                "solv_tph": round(BASE_SOLV_TPH * f_s, 3),
                "bott_tph": round(BASE_BOTT_TPH * f_b, 3),
                "raff_bz_wt": round(bz_wt, 4) if bz_wt is not None else None,
            }
            rec.update({k: round(v, 4) for k, v in cand.items()})
            rec.update({k: (round(v, 3) if isinstance(v, float) else v) for k, v in meta.items() if k != "RMSE_9"})
            rows.append(rec)

            with open(OUT_CSV, "w", newline="", encoding="utf-8") as cf:
                w = csv.DictWriter(cf, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)

            bz_str = f"{bz_wt:.2f}%" if bz_wt is not None else "N/A"
            log(f"  -> RMSE10={rmse_10:.2f}C (RMSE9={rmse_9:.2f}C, T76={meta.get('T76', -1):.1f}C, Tbott={meta.get('T_bott', -1):.1f}C, Bz={bz_str}, t={meta.get('elapsed', 0):.2f}s) | best10={best_rmse10:.2f}C")

        log("\n=== Saving Best Reconciled Profile & Model ===")
        rmse_10, rmse_9, bz_wt, meta = evaluate_trial(
            case, col6_fs, fs_arom, tray_op, bip_cells, s_solv, sp_rr, sp_bt, i_b, best_bips, best_fs, best_fb
        )
        best_snap = capture_snapshot(tray_op, fs_arom, col6_fs, comp_names, "Best N=77 DataRecon + BIP")
        best_snap["best_bips"] = best_bips
        best_snap["f_solv"] = round(best_fs, 5)
        best_snap["f_bott"] = round(best_fb, 5)
        best_snap["RMSE_9"] = round(rmse_9, 4)
        best_snap["RMSE_10"] = round(rmse_10, 4)
        with open(OUT_BEST_JSON, "w", encoding="utf-8") as jf:
            json.dump(best_snap, jf, ensure_ascii=False, indent=2)
        case.SaveAs(KSC_OUT)
        log(f"Best Factors: f_solv={best_fs:.4f} ({BASE_SOLV_TPH*best_fs:.2f}t/h), f_bott={best_fb:.4f} ({BASE_BOTT_TPH*best_fb:.2f}t/h)")
        log(f"Best BIPs: {best_bips}")
        log(f"Best Result: RMSE10={rmse_10:.2f}C | RMSE9={rmse_9:.2f}C | T76={meta.get('T76', -1):.2f}C | Tbott={meta.get('T_bott', -1):.2f}C | Bz={bz_wt}")
        log(f"Saved: {OUT_BEST_JSON} & {KSC_OUT}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
