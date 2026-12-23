# -*- coding: utf-8 -*-
"""
15_synthetic_bip_inversion.py
Closed-Loop Synthetic Ground-Truth BIP Calibration Verification (Petro-SIM 7.6 COM API).
Implements Prof. Song's verification strategy:
  1. Generate noise-free synthetic observations (9-tray T profile + Raffinate Bz) using
     known hidden true BIPs (base * [1.15, 0.85, 0.85, 1.15]) across TWO distinct
     operating conditions (Case A: RR=0.31/BU=0.30; Case B: RR=0.50/BU=0.35).
  2. Reset BIPs to original defaults and run 45-trial closed-loop inversion minimizing
     ONLY multi-condition 9-tray temperature RMSE_T (18 temperature points total).
  3. Compare inverted BIPs against hidden true BIPs to validate the calibration pipeline
     and quantify parameter identifiability / compensation effects.
Outputs:
  - 15_synthetic_inversion_report.txt
  - 15_synthetic_inversion_trials.csv
"""

import os
import csv
import time
import math
import random
import traceback
import win32com.client

KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "15_synthetic_inversion_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "15_synthetic_inversion_trials.csv")

OBS_TRAYS = [1, 9, 18, 32, 45, 50, 55, 62, 76]

FIXED_SOLV_TPH = 193.34
FIXED_FEED_TPH = 65.9891
FIXED_BOTT_TPH = 213.3891

# Two distinct operating conditions to suppress parameter compensation
CASES = [
    {"name": "CaseA", "rr": 0.31, "bu": 0.30},
    {"name": "CaseB", "rr": 0.50, "bu": 0.35},
]

# Known hidden true BIP multipliers (within +/-15% physical bounds)
TRUE_MULT = {
    "A_sb": 1.15,
    "A_bs": 0.85,
    "A_sh": 0.85,
    "A_hs": 1.15,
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


def warm_start_column(case, col6_fs, tray_op, rr=0.31, bu=0.30):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")
    sp_rr.Goal.Value = rr
    sp_bu.Goal.Value = bu
    case.Solver.CanSolve = True
    ok = False
    for bt in [198.0, 206.0, FIXED_BOTT_TPH]:
        sp_bt.Goal.Value = bt / 3.6
        wait_idle(case, 10.0)
        try:
            col6_fs.Run()
        except Exception:
            pass
        wait_idle(case, 12.0)
        t_vals = [float(t) for t in tray_op.TemperatureValue]
        ok = len(t_vals) >= 76 and all(10.0 < t < 260.0 for t in t_vals)
    return ok


def simulate_two_cases(case, col6_fs, fs_arom, tray_op, bip_cells, idx_bz, bips):
    """Apply BIPs (CanSolve=False, no StartBasisChange) and solve Case A then Case B."""
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    case.Solver.CanSolve = False
    for k, cell in bip_cells.items():
        cell.Value = float(bips[k])

    t0 = time.time()
    results = {}
    for c_idx, cfg in enumerate(CASES):
        # Note: Case A differs from previous Case B (and vice versa), forcing genuine re-solve.
        # On Case A we also apply a tiny nudge if current spec happens to equal cfg["rr"].
        cur_rr = float(safe_get(sp_rr.Goal, "Value", -1.0))
        if abs(cur_rr - cfg["rr"]) < 1e-4:
            sp_rr.Goal.Value = cfg["rr"] + 0.005
            sp_bu.Goal.Value = cfg["bu"]
            case.Solver.CanSolve = True
            try:
                col6_fs.Run()
            except Exception:
                pass
            if not wait_idle(case, 8.0):
                return None, time.time() - t0

        sp_rr.Goal.Value = cfg["rr"]
        sp_bu.Goal.Value = cfg["bu"]
        case.Solver.CanSolve = True
        try:
            col6_fs.Run()
        except Exception:
            pass
        if not wait_idle(case, 10.0):
            return None, time.time() - t0

        t_vals = [float(t) for t in tray_op.TemperatureValue]
        if len(t_vals) < 76 or not all(10.0 < t < 260.0 for t in t_vals):
            return None, time.time() - t0

        st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
        mfs = st_raff.ComponentMassFractionValue
        bz_wt = float(mfs[idx_bz]) * 100.0 if mfs and float(mfs[idx_bz]) >= 0 else None
        results[cfg["name"]] = {
            "temps": {stg: t_vals[stg - 1] for stg in OBS_TRAYS},
            "bz": bz_wt,
        }

    return results, time.time() - t0


def calc_multi_rmse(sim_res, true_res):
    sq_errs = []
    for cfg in CASES:
        cname = cfg["name"]
        for stg in OBS_TRAYS:
            err = sim_res[cname]["temps"][stg] - true_res[cname]["temps"][stg]
            sq_errs.append(err ** 2)
    return math.sqrt(sum(sq_errs) / len(sq_errs))


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 15_synthetic_bip_inversion.py Started ===\n")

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

        bip_cells = {
            "A_sb": win32com.client.Dispatch(aij.Variables[i_s][i_b]),
            "A_bs": win32com.client.Dispatch(aij.Variables[i_b][i_s]),
            "A_sh": win32com.client.Dispatch(aij.Variables[i_s][i_h]),
            "A_hs": win32com.client.Dispatch(aij.Variables[i_h][i_s]),
        }
        base_bips = {k: float(cell.Value) for k, cell in bip_cells.items()}
        true_bips = {k: base_bips[k] * TRUE_MULT[k] for k in base_bips}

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

        # Fixed feeds (7/22 basis, no olefin)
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
        find_item_fuzzy(specs, "Reflux Ratio").IsActive = True
        find_item_fuzzy(specs, "c0601_bott Draw Rate").IsActive = True
        find_item_fuzzy(specs, "Reboiler Boilup Ratio").IsActive = True

        warm_start_column(case, col6_fs, tray_op)

        log(f"Base (Initial) BIPs: {base_bips}")
        log(f"Hidden True    BIPs: {true_bips}")

        # Step 1: Generate Synthetic Ground Truth
        log("\n--- Step 1: Generating Synthetic Ground Truth (CaseA + CaseB) ---")
        true_res, dt_true = simulate_two_cases(case, col6_fs, fs_arom, tray_op, bip_cells, i_b, true_bips)
        if true_res is None:
            raise RuntimeError("Failed to generate synthetic ground truth!")
        for cfg in CASES:
            cn = cfg["name"]
            t_dict = true_res[cn]["temps"]
            log(f"  {cn} (RR={cfg['rr']}, BU={cfg['bu']}): T1={t_dict[1]:.2f}C, T50={t_dict[50]:.2f}C, T76={t_dict[76]:.2f}C, Bz={true_res[cn]['bz']:.3f}%")

        # Step 2: Closed-loop inversion starting from base_bips
        log("\n--- Step 2: Closed-Loop Inversion (45 Trials, Pure Multi-Case RMSE_T) ---")
        rng = random.Random(20261216)
        keys = list(base_bips.keys())
        best_rmse = float("inf")
        best_bips = dict(base_bips)
        rows = []

        n_total = 45
        for t_idx in range(n_total):
            if t_idx == 0:
                cand = dict(base_bips)
            elif t_idx < 20:
                # Broad exploration [0.75x, 1.25x] around base_bips
                cand = {k: base_bips[k] * rng.uniform(0.75, 1.25) for k in keys}
            elif t_idx < 35:
                # Medium local search (alternating single-coord & joint) around best_bips
                cand = dict(best_bips)
                if t_idx % 2 == 0:
                    k_pick = keys[(t_idx // 2) % len(keys)]
                    cand[k_pick] = best_bips[k_pick] * rng.uniform(0.92, 1.08)
                else:
                    cand = {k: best_bips[k] * rng.uniform(0.94, 1.06) for k in keys}
            else:
                # Fine local polish (+/-2.5%) around best_bips
                cand = {k: best_bips[k] * rng.uniform(0.975, 1.025) for k in keys}

            # Clamp to physical safe bounds [0.70x, 1.30x] of base
            for k in keys:
                lo, hi = base_bips[k] * 0.70, base_bips[k] * 1.30
                cand[k] = max(lo, min(hi, cand[k]))

            log(f"[{t_idx+1:02d}/{n_total}] TRY: A_sb={cand['A_sb']:.2f} A_bs={cand['A_bs']:.2f} A_sh={cand['A_sh']:.2f} A_hs={cand['A_hs']:.2f}")
            sim_res, dt = simulate_two_cases(case, col6_fs, fs_arom, tray_op, bip_cells, i_b, cand)

            if sim_res is None:
                log(f"  -> [ABORT/DIVERGED] dt={dt:.2f}s; restoring best BIPs...")
                case.Solver.CanSolve = False
                for k, cell in bip_cells.items():
                    cell.Value = best_bips[k]
                warm_start_column(case, col6_fs, tray_op)
                rmse_t = 999.0
                bz_a, bz_b = None, None
                conv = False
            else:
                rmse_t = calc_multi_rmse(sim_res, true_res)
                bz_a = sim_res["CaseA"]["bz"]
                bz_b = sim_res["CaseB"]["bz"]
                conv = True
                if rmse_t < best_rmse:
                    best_rmse = rmse_t
                    best_bips = dict(cand)

            rec = {
                "trial": t_idx + 1,
                "rmse_T_C": round(rmse_t, 5),
                "converged": conv,
                "elapsed_s": round(dt, 2),
                "bz_A": round(bz_a, 4) if bz_a is not None else None,
                "bz_B": round(bz_b, 4) if bz_b is not None else None,
            }
            for k in keys:
                rec[k] = round(cand[k], 4)
            rows.append(rec)

            with open(OUT_CSV, "w", newline="", encoding="utf-8") as cf:
                w = csv.DictWriter(cf, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)

            log(f"  -> RMSE_T={rmse_t:.4f} C (dt={dt:.2f}s, BzA={bz_a}, BzB={bz_b}) | best={best_rmse:.4f} C")

        # Step 3: Final Comparison Table & Restore Original BIPs
        log("\n================ FINAL SYNTHETIC INVERSION SUMMARY ================")
        log(f"Best Multi-Case Temperature RMSE_T = {best_rmse:.4f} C (Initial = {rows[0]['rmse_T_C']:.4f} C)")
        log("Param |  Initial  |  HiddenTrue |  Inverted  | RelErr vs True")
        for k in keys:
            rel_err = (best_bips[k] - true_bips[k]) / true_bips[k] * 100.0
            log(f" {k:<5s} | {base_bips[k]:9.3f} | {true_bips[k]:11.3f} | {best_bips[k]:10.3f} | {rel_err:+7.2f}%")

        # Restore original BIPs cleanly (do not overwrite .ksc)
        case.Solver.CanSolve = False
        for k, cell in bip_cells.items():
            cell.Value = base_bips[k]
        case.Solver.CanSolve = True
        log("\nRestored original BIPs cleanly. Done.")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
