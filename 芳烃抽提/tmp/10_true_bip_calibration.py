# -*- coding: utf-8 -*-
"""
10_true_bip_calibration.py
True Thermodynamic BIP Calibration for C-0601 (Petro-SIM 7.6 COM API).
Key differences from optimization:
  1. Operating Specs are FIXED to DCS/model values (NOT tuned as decision variables):
       - Reflux Ratio = 0.31 (fixed)
       - c0601_bott Draw Rate = 213.39 t/h (FIC06015 from MODEL_filled.xlsx, fixed)
       - Reboiler Boilup Ratio = 0.30 (from original .ksc, fixed)
  2. ONLY intrinsic UNIQUAC BIPs are calibrated (6 parameters across 3 dominant pairs):
       - SULFOLANE <-> BZ_1*  (A_sb, A_bs)
       - SULFOLANE <-> nC6_1* (A_sh, A_hs)
       - SULFOLANE <-> 2MP_1* (A_s2m, A_2ms)
  3. Objective function is PURELY RMSE_T (degC) against the 9 measured DCS tray temperatures
     in MODEL_filled.xlsx. ZERO design-spec penalty (Raffinate Bz is logged only).
Outputs:
  - 10_true_bip_calib_report.txt
  - 10_true_bip_calib_trials.csv
  - Desktop\芳烃抽提20260826_true_bip_calibrated.ksc
"""

import os
import csv
import time
import math
import random
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_true_bip_calibrated.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "10_true_bip_calib_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "10_true_bip_calib_trials.csv")

# 7月22日日均值 DCS 实测塔板温度 (MODEL_filled.xlsx)
TARGET_TRAY_T_C = {
    1:  84.59,
    9:  96.76,
    18: 94.98,
    32: 100.66,
    45: 105.65,
    50: 105.65,
    55: 113.06,
    62: 116.26,
    76: 174.66,
}

FIXED_RR = 0.31
FIXED_BOTT_TPH = 213.3891   # FIC06015 from MODEL_filled.xlsx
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


def wait_solver_idle_with_abort(case, max_wait=10.0):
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


def warm_start_column(case, col6_fs, tray_op):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    sp_rr.Goal.Value = FIXED_RR
    sp_bu.Goal.Value = FIXED_BU
    case.Solver.CanSolve = True

    ok = False
    for bott_tph in [200.0, 208.0, FIXED_BOTT_TPH]:
        sp_bt.Goal.Value = bott_tph / 3.6
        wait_solver_idle_with_abort(case, 10.0)
        try:
            col6_fs.Run()
        except Exception:
            pass
        wait_solver_idle_with_abort(case, 12.0)
        t_vals = [float(t) for t in tray_op.TemperatureValue]
        ok = len(t_vals) >= 76 and all(10.0 < t < 260.0 for t in t_vals)
        log(f"  [WarmStart] bott={bott_tph:.2f} t/h -> converged={ok} (T1={t_vals[0]:.1f}C, T76={t_vals[75]:.1f}C)")
    return ok


def evaluate_bip_trial(case, col6_fs, fs_arom, tray_op, bip_cells, idx_bz, bips):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")

    case.Solver.CanSolve = False
    for k, cell in bip_cells.items():
        cell.Value = float(bips[k])

    t0 = time.time()
    sp_rr.Goal.Value = FIXED_RR + 0.005
    case.Solver.CanSolve = True
    try:
        col6_fs.Run()
    except Exception as e:
        log(f"  [WARN] Run1 err: {e}")
    if not wait_solver_idle_with_abort(case, 8.0):
        return 999.0, 999.0, None, {"elapsed": time.time() - t0, "converged": False, "timeout": True}

    sp_rr.Goal.Value = FIXED_RR
    try:
        col6_fs.Run()
    except Exception as e:
        log(f"  [WARN] Run2 err: {e}")
    finished = wait_solver_idle_with_abort(case, 10.0)
    elapsed = time.time() - t0

    if not finished:
        return 999.0, 999.0, None, {"elapsed": elapsed, "converged": False, "timeout": True}

    t_vals = [float(t) for t in tray_op.TemperatureValue]
    if len(t_vals) < 76 or not all(10.0 < t < 260.0 for t in t_vals):
        return 999.0, 999.0, None, {"elapsed": elapsed, "converged": False, "timeout": False}

    # Pure physical calibration objective: RMSE across the 9 DCS tray temperatures
    sq_errs = [(t_vals[stg - 1] - ref_t) ** 2 for stg, ref_t in TARGET_TRAY_T_C.items()]
    rmse_t = math.sqrt(sum(sq_errs) / len(sq_errs))

    # Monitor Raffinate Benzene (logged only, NOT in loss)
    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    mfs = st_raff.ComponentMassFractionValue
    raff_bz_wt = float(mfs[idx_bz]) * 100.0 if mfs and float(mfs[idx_bz]) >= 0 else None

    return rmse_t, rmse_t, raff_bz_wt, {
        "elapsed": elapsed,
        "converged": True,
        "timeout": False,
        "T1": t_vals[0],
        "T9": t_vals[8],
        "T32": t_vals[31],
        "T50": t_vals[49],
        "T76": t_vals[75],
    }


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 10_true_bip_calibration.py Started ===\n")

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
        pp = fp_basis3.PropertyPackage
        aij = pp.Aij
        comp_names = [str(fp_basis3.Components.Item(j).Name) for j in range(fp_basis3.Components.Count)]
        i_s = comp_names.index("SULFOLANE")
        i_b = comp_names.index("BZ_1*")
        i_h = comp_names.index("nC6_1*")
        i_2m = comp_names.index("2MP_1*")

        bip_cells = {
            "A_sb":  win32com.client.Dispatch(aij.Variables[i_s][i_b]),
            "A_bs":  win32com.client.Dispatch(aij.Variables[i_b][i_s]),
            "A_sh":  win32com.client.Dispatch(aij.Variables[i_s][i_h]),
            "A_hs":  win32com.client.Dispatch(aij.Variables[i_h][i_s]),
            "A_s2m": win32com.client.Dispatch(aij.Variables[i_s][i_2m]),
            "A_2ms": win32com.client.Dispatch(aij.Variables[i_2m][i_s]),
        }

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

        tray_op = None
        for i in range(col6_fs.Operations.Count):
            cop = col6_fs.Operations.Item(i)
            if safe_get(cop, "TypeName", "") == "traysection":
                tray_op = cop
                break

        # Fixed feeds (from full model + MODEL_filled.xlsx; C6 PONA cut is synthetic estimate)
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

        # Lock the 3 operating specs strictly
        specs = col6_fs.Specifications
        for i in range(specs.Count):
            specs.Item(i).IsActive = False
        find_item_fuzzy(specs, "Reflux Ratio").IsActive = True
        find_item_fuzzy(specs, "c0601_bott Draw Rate").IsActive = True
        find_item_fuzzy(specs, "Reboiler Boilup Ratio").IsActive = True

        log(f"Fixed Operating Specs: RR={FIXED_RR}, Bott={FIXED_BOTT_TPH} t/h, Boilup={FIXED_BU}")
        warm_start_column(case, col6_fs, tray_op)

        base_bips = {k: float(cell.Value) for k, cell in bip_cells.items()}
        log(f"Initial UNIQUAC BIPs: {base_bips}")

        rng = random.Random(2026)
        rows = []
        best_rmse = float("inf")
        best_bips = dict(base_bips)

        n_total = 40
        for t_idx in range(n_total):
            if t_idx == 0:
                cand = dict(base_bips)
            elif t_idx < 25:
                cand = {k: base_bips[k] * rng.uniform(0.60, 1.40) for k in base_bips}
            else:
                cand = {k: best_bips[k] * rng.uniform(0.88, 1.12) for k in best_bips}

            log(
                f"[{t_idx+1:02d}/{n_total}] TRYING BIPs: A_sb={cand['A_sb']:.2f} A_bs={cand['A_bs']:.2f} "
                f"A_sh={cand['A_sh']:.2f} A_hs={cand['A_hs']:.2f} A_s2m={cand['A_s2m']:.2f} A_2ms={cand['A_2ms']:.2f}"
            )

            loss, rmse_t, raff_bz, meta = evaluate_bip_trial(
                case, col6_fs, fs_arom, tray_op, bip_cells, i_b, cand
            )
            if not meta.get("converged", False):
                log(f"  -> [ABORT/DIVERGED] meta={meta}; restoring best BIPs...")
                case.Solver.CanSolve = False
                for k, cell in bip_cells.items():
                    cell.Value = best_bips[k]
                warm_start_column(case, col6_fs, tray_op)
            elif rmse_t < best_rmse:
                best_rmse = rmse_t
                best_bips = dict(cand)

            rec = {
                "trial": t_idx + 1,
                "rmse_T_C": round(rmse_t, 4),
                "raff_bz_wt_monitored": round(raff_bz, 4) if raff_bz is not None else None,
            }
            rec.update({k: round(v, 4) for k, v in cand.items()})
            rec.update({k: (round(v, 3) if isinstance(v, float) else v) for k, v in meta.items()})
            rows.append(rec)

            with open(OUT_CSV, "w", newline="", encoding="utf-8") as cf:
                writer = csv.DictWriter(cf, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

            bz_str = f"{raff_bz:.2f}%" if raff_bz is not None else "N/A"
            log(
                f"  -> RESULT: RMSE_T={rmse_t:.2f} C (Monitored Bz={bz_str}, T1={meta.get('T1', -1):.1f}C, "
                f"T76={meta.get('T76', -1):.1f}C, t={meta.get('elapsed', 0):.2f}s) | best_RMSE={best_rmse:.2f} C"
            )

        log("\n=== Applying Best Calibrated BIPs & Saving ===")
        _, rmse_t, raff_bz, meta = evaluate_bip_trial(
            case, col6_fs, fs_arom, tray_op, bip_cells, i_b, best_bips
        )
        log(f"Best BIPs: {best_bips}")
        log(f"Best Result: RMSE_T={rmse_t:.2f} C | Monitored Raffinate Bz={raff_bz} wt% | Meta={meta}")
        case.SaveAs(KSC_OUT)
        log(f"Saved calibrated model to: {KSC_OUT}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
