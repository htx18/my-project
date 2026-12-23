# -*- coding: utf-8 -*-
"""
13_true_bip_calib_v2.py
Upgraded True Thermodynamic BIP Calibration for C-0601 (Petro-SIM 7.6 COM API).
Key fixes vs v1 (10_true_bip_calibration.py):
  1. FIXED MASS BALANCE BUG: Lean solvent mass flow set to 193.34 t/h (FIC06004 from
     MODEL_filled.xlsx, closing the 259.33 in vs 257.49 out mass balance within 0.7%)
     instead of 199.84 t/h (+6.50 t/h excess water from old .ksc).
  2. Strict Calibration: Operating Specs remain FIXED (RR=0.31, Bott=213.3891 t/h,
     Boilup=0.30). Pure RMSE_T (degC) across 9 DCS trays. Raffinate Bz & Reboiler Duty
     are logged/monitored only (ZERO penalty).
  3. Proven BIP re-solve mechanism: CanSolve=False -> cell.Value -> sp_rr two-step nudge
     (FIXED_RR + 0.005 -> Run -> FIXED_RR -> Run), NO StartBasisChange().
  4. Expanded BIP search domain [0.50x, 2.00x] (since v1 showed A_hs & A_2ms still
     improving near upper bound) + 3-stage adaptive shrinking refinement (50 trials total).
  5. Logs full 9-tray temperature profile comparison (Baseline vs Best vs DCS).
Outputs:
  - 13_true_bip_calib_v2_report.txt
  - 13_true_bip_calib_v2_trials.csv
  - Desktop\芳烃抽提20260826_true_bip_v2.ksc
"""

import os
import csv
import time
import math
import random
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_true_bip_v2.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "13_true_bip_calib_v2_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "13_true_bip_calib_v2_trials.csv")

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

FIXED_SOLV_TPH = 193.34     # FIC06004 from MODEL_filled.xlsx (closes mass balance!)
FIXED_FEED_TPH = 65.9891    # FIC06007 from MODEL_filled.xlsx
FIXED_RR = 0.31             # FIC06009 / FIQ06050
FIXED_BOTT_TPH = 213.3891   # FIC06015 from MODEL_filled.xlsx
FIXED_BU = 0.30             # From original .ksc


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
    for bott_tph in [198.0, 206.0, FIXED_BOTT_TPH]:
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


def get_reboiler_duty_mw(col6_fs):
    try:
        for i in range(col6_fs.EnergyStreams.Count):
            es = col6_fs.EnergyStreams.Item(i)
            name = str(safe_get(es, "Name", "")).lower()
            if "reb" in name or "q-" in name or "duty" in name or "boil" in name:
                val = float(es.HeatFlowValue)  # kJ/s = kW
                if val > 100.0:
                    return val / 1000.0  # MW
    except Exception:
        pass
    return None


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
        return 999.0, None, None, {"elapsed": time.time() - t0, "converged": False, "timeout": True}

    sp_rr.Goal.Value = FIXED_RR
    try:
        col6_fs.Run()
    except Exception as e:
        log(f"  [WARN] Run2 err: {e}")
    finished = wait_solver_idle_with_abort(case, 10.0)
    elapsed = time.time() - t0

    if not finished:
        return 999.0, None, None, {"elapsed": elapsed, "converged": False, "timeout": True}

    t_vals = [float(t) for t in tray_op.TemperatureValue]
    if len(t_vals) < 76 or not all(10.0 < t < 260.0 for t in t_vals):
        return 999.0, None, None, {"elapsed": elapsed, "converged": False, "timeout": False}

    # Pure physical calibration objective: RMSE across the 9 DCS tray temperatures
    sq_errs = [(t_vals[stg - 1] - ref_t) ** 2 for stg, ref_t in TARGET_TRAY_T_C.items()]
    rmse_t = math.sqrt(sum(sq_errs) / len(sq_errs))

    # Monitored quantities (logged only, ZERO penalty)
    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    mfs = st_raff.ComponentMassFractionValue
    raff_bz_wt = float(mfs[idx_bz]) * 100.0 if mfs and float(mfs[idx_bz]) >= 0 else None
    q_reb_mw = get_reboiler_duty_mw(col6_fs)

    meta = {
        "elapsed": elapsed,
        "converged": True,
        "timeout": False,
        "Q_reb_MW": q_reb_mw,
    }
    for stg in TARGET_TRAY_T_C:
        meta[f"T{stg}"] = t_vals[stg - 1]

    return rmse_t, raff_bz_wt, q_reb_mw, meta


def log_profile_comparison(title, meta):
    log(f"\n--- {title} ---")
    log("Tray | DCS_Meas (C) | Sim_Temp (C) | Err (Sim - DCS)")
    for stg, ref_t in TARGET_TRAY_T_C.items():
        sim_t = meta.get(f"T{stg}", float("nan"))
        log(f" {stg:3d} | {ref_t:12.2f} | {sim_t:12.2f} | {sim_t - ref_t:+10.2f} C")


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 13_true_bip_calib_v2.py Started ===\n")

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

        tray_op = next(
            col6_fs.Operations.Item(i)
            for i in range(col6_fs.Operations.Count)
            if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection"
        )

        # Fixed feeds with corrected Solvent mass balance (193.34 t/h from FIC06004)
        s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
        s_solv.Temperature.Value = 93.4033
        s_solv.Pressure.Value = 900.0
        s_solv.MassFlow.Value = FIXED_SOLV_TPH / 3.6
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
        s_feed.Temperature.Value = 104.0079
        s_feed.Pressure.Value = 300.0
        s_feed.MassFlow.Value = FIXED_FEED_TPH / 3.6
        set_stream_mass_fracs(s_feed, comp_names, c6_fracs)

        # Lock the 3 operating specs strictly
        specs = col6_fs.Specifications
        for i in range(specs.Count):
            specs.Item(i).IsActive = False
        find_item_fuzzy(specs, "Reflux Ratio").IsActive = True
        find_item_fuzzy(specs, "c0601_bott Draw Rate").IsActive = True
        find_item_fuzzy(specs, "Reboiler Boilup Ratio").IsActive = True

        log(f"Fixed Feeds: Solvent={FIXED_SOLV_TPH} t/h (FIC06004), C6={FIXED_FEED_TPH} t/h (FIC06007)")
        log(f"Fixed Specs: RR={FIXED_RR}, Bott={FIXED_BOTT_TPH} t/h (FIC06015), Boilup={FIXED_BU}")
        warm_start_column(case, col6_fs, tray_op)

        base_bips = {k: float(cell.Value) for k, cell in bip_cells.items()}
        log(f"Initial UNIQUAC BIPs: {base_bips}")

        rng = random.Random(202612)
        rows = []
        best_rmse = float("inf")
        best_bips = dict(base_bips)
        baseline_meta = None

        n_total = 50
        for t_idx in range(n_total):
            if t_idx == 0:
                cand = dict(base_bips)
            elif t_idx < 20:
                # Stage 1: broad exploration [0.50x, 2.00x]
                cand = {k: base_bips[k] * rng.uniform(0.50, 2.00) for k in base_bips}
            elif t_idx < 35:
                # Stage 2: medium refinement around best [0.80x, 1.25x]
                cand = {k: best_bips[k] * rng.uniform(0.80, 1.25) for k in best_bips}
            else:
                # Stage 3: fine local polish around best [0.92x, 1.08x]
                cand = {k: best_bips[k] * rng.uniform(0.92, 1.08) for k in best_bips}

            log(
                f"[{t_idx+1:02d}/{n_total}] TRYING BIPs: A_sb={cand['A_sb']:.2f} A_bs={cand['A_bs']:.2f} "
                f"A_sh={cand['A_sh']:.2f} A_hs={cand['A_hs']:.2f} A_s2m={cand['A_s2m']:.2f} A_2ms={cand['A_2ms']:.2f}"
            )

            rmse_t, raff_bz, q_reb_mw, meta = evaluate_bip_trial(
                case, col6_fs, fs_arom, tray_op, bip_cells, i_b, cand
            )
            if t_idx == 0 and meta.get("converged"):
                baseline_meta = dict(meta)
                log_profile_comparison("Baseline (Original BIPs, Solvent=193.34 t/h)", baseline_meta)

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
                "Q_reb_MW": round(q_reb_mw, 3) if q_reb_mw is not None else None,
            }
            rec.update({k: round(v, 4) for k, v in cand.items()})
            rec.update({k: (round(v, 3) if isinstance(v, float) else v) for k, v in meta.items() if k != "Q_reb_MW"})
            rows.append(rec)

            with open(OUT_CSV, "w", newline="", encoding="utf-8") as cf:
                writer = csv.DictWriter(cf, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

            bz_str = f"{raff_bz:.2f}%" if raff_bz is not None else "N/A"
            q_str = f"{q_reb_mw:.2f}MW" if q_reb_mw is not None else "N/A"
            log(
                f"  -> RESULT: RMSE_T={rmse_t:.2f} C (Bz={bz_str}, Qreb={q_str}, "
                f"T1={meta.get('T1', -1):.1f}C, T50={meta.get('T50', -1):.1f}C, T76={meta.get('T76', -1):.1f}C, "
                f"t={meta.get('elapsed', 0):.2f}s) | best_RMSE={best_rmse:.2f} C"
            )

        log("\n=== Applying Best Calibrated BIPs & Saving ===")
        rmse_t, raff_bz, q_reb_mw, meta = evaluate_bip_trial(
            case, col6_fs, fs_arom, tray_op, bip_cells, i_b, best_bips
        )
        log(f"Best BIPs: {best_bips}")
        log(f"Best Result: RMSE_T={rmse_t:.2f} C | Monitored Bz={raff_bz} wt% | Q_reb={q_reb_mw} MW")
        if meta.get("converged"):
            log_profile_comparison("Best Calibrated BIPs", meta)
        case.SaveAs(KSC_OUT)
        log(f"Saved calibrated model to: {KSC_OUT}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
