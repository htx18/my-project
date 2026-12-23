# -*- coding: utf-8 -*-
"""
09_safe_bip_calib.py
Hardened 40-trial UNIQUAC BIP + Operating Spec calibration for C-0601:
  1. Logs candidate parameters BEFORE solving (easy to spot problematic points).
  2. Caps column MaximumIterations = 50 & aborts solver if > 10s so bad points never hang.
  3. Uses safe physical BIP bounds (+/-20% global, +/-8% local) + auto-recovery.
Outputs:
  - 09_safe_bip_calib_report.txt
  - 09_safe_bip_calib_trials.csv
  - Desktop\芳烃抽提20260826_bip_calibrated.ksc
"""

import os
import csv
import time
import math
import random
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_bip_calibrated.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "09_safe_bip_calib_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "09_safe_bip_calib_trials.csv")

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


def wait_solver_idle_with_abort(case, max_wait=10.0):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            if not case.Solver.IsSolving:
                return True
        except Exception:
            return True
        time.sleep(0.2)
    # Timed out -> force stop solver
    try:
        case.Solver.CanSolve = False
    except Exception:
        pass
    return False


def warm_start_column(case, col6_fs, tray_op):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    sp_rr.Goal.Value = 0.423
    sp_bu.Goal.Value = 0.26
    case.Solver.CanSolve = True

    ok = False
    for bott_tph in [200.0, 208.0, 218.5]:
        sp_bt.Goal.Value = bott_tph / 3.6
        wait_solver_idle_with_abort(case, 10.0)
        try:
            col6_fs.Run()
        except Exception:
            pass
        wait_solver_idle_with_abort(case, 12.0)
        t_vals = [float(t) for t in tray_op.TemperatureValue]
        ok = len(t_vals) >= 76 and all(10.0 < t < 260.0 for t in t_vals)
        log(f"  [WarmStart] bott={bott_tph:.1f} t/h -> converged={ok} (T1={t_vals[0]:.1f}C, T76={t_vals[75]:.1f}C)")
    return ok


def evaluate_trial(case, col6_fs, fs_arom, tray_op, bip_cells, idx_bz, params):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    case.Solver.CanSolve = False
    bip_cells["A_sb"].Value = float(params["A_sb"])
    bip_cells["A_bs"].Value = float(params["A_bs"])
    bip_cells["A_sh"].Value = float(params["A_sh"])
    bip_cells["A_hs"].Value = float(params["A_hs"])

    sp_rr.Goal.Value = float(params["rr"])
    sp_bt.Goal.Value = float(params["bott_tph"]) / 3.6
    sp_bu.Goal.Value = float(params["bu"])

    t0 = time.time()
    case.Solver.CanSolve = True
    wait_solver_idle_with_abort(case, 8.0)
    try:
        col6_fs.Run()
    except Exception:
        pass
    finished = wait_solver_idle_with_abort(case, 10.0)
    elapsed = time.time() - t0

    if not finished:
        return 1e4, 999.0, 999.0, {"elapsed": elapsed, "converged": False, "timeout": True}

    t_vals = [float(t) for t in tray_op.TemperatureValue]
    if len(t_vals) < 76 or not all(10.0 < t < 260.0 for t in t_vals):
        return 1e4, 999.0, 999.0, {"elapsed": elapsed, "converged": False, "timeout": False}

    sq_errs = [(t_vals[stg - 1] - ref_t) ** 2 for stg, ref_t in TARGET_TRAY_T_C.items()]
    rmse_t = math.sqrt(sum(sq_errs) / len(sq_errs))

    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    mfs = st_raff.ComponentMassFractionValue
    raff_bz_wt = float(mfs[idx_bz]) * 100.0 if mfs else 999.0

    bz_pen = max(0.0, raff_bz_wt - 1.80) * 5.0
    loss = rmse_t + bz_pen

    return loss, rmse_t, raff_bz_wt, {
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
        f.write("=== 09_safe_bip_calib.py Started ===\n")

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

        fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
        fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
        col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
        col6_fs = col6.ColumnFlowsheet

        # Cap column solver iterations so bad guesses abort quickly instead of hanging
        for iter_attr in ["MaximumIterations", "MaxIterations"]:
            try:
                setattr(col6_fs, iter_attr, 50)
                log(f"Set col6_fs.{iter_attr} = 50")
                break
            except Exception:
                pass

        tray_op = None
        for i in range(col6_fs.Operations.Count):
            cop = col6_fs.Operations.Item(i)
            if safe_get(cop, "TypeName", "") == "traysection":
                tray_op = cop
                break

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

        specs = col6_fs.Specifications
        for i in range(specs.Count):
            specs.Item(i).IsActive = False
        find_item_fuzzy(specs, "Reflux Ratio").IsActive = True
        find_item_fuzzy(specs, "c0601_bott Draw Rate").IsActive = True
        find_item_fuzzy(specs, "Reboiler Boilup Ratio").IsActive = True

        log("Running stepped warm-start...")
        warm_start_column(case, col6_fs, tray_op)

        base_params = {
            "A_sb": float(bip_cells["A_sb"].Value),
            "A_bs": float(bip_cells["A_bs"].Value),
            "A_sh": float(bip_cells["A_sh"].Value),
            "A_hs": float(bip_cells["A_hs"].Value),
            "rr":   0.423,
            "bott_tph": 218.5,
            "bu":   0.26,
        }
        log(f"Initial BIPs & Specs: {base_params}")

        rng = random.Random(2026)
        rows = []
        best_loss = float("inf")
        best_params = dict(base_params)

        n_total = 40
        for t_idx in range(n_total):
            if t_idx == 0:
                cand = dict(base_params)
            elif t_idx < 20:
                cand = {
                    "A_sb": base_params["A_sb"] * rng.uniform(0.80, 1.20),
                    "A_bs": base_params["A_bs"] * rng.uniform(0.80, 1.20),
                    "A_sh": base_params["A_sh"] * rng.uniform(0.80, 1.20),
                    "A_hs": base_params["A_hs"] * rng.uniform(0.80, 1.20),
                    "rr":   rng.uniform(0.35, 0.52),
                    "bott_tph": rng.uniform(216.0, 221.0),
                    "bu":   rng.uniform(0.22, 0.36),
                }
            else:
                cand = {
                    "A_sb": best_params["A_sb"] * rng.uniform(0.92, 1.08),
                    "A_bs": best_params["A_bs"] * rng.uniform(0.92, 1.08),
                    "A_sh": best_params["A_sh"] * rng.uniform(0.92, 1.08),
                    "A_hs": best_params["A_hs"] * rng.uniform(0.92, 1.08),
                    "rr":   max(0.25, min(0.70, best_params["rr"] + rng.uniform(-0.03, 0.03))),
                    "bott_tph": max(212.0, min(223.0, best_params["bott_tph"] + rng.uniform(-0.8, 0.8))),
                    "bu":   max(0.18, min(0.50, best_params["bu"] + rng.uniform(-0.03, 0.03))),
                }

            # Print candidate BEFORE running solver
            log(
                f"[{t_idx+1:02d}/{n_total}] TRYING: A_sb={cand['A_sb']:.2f} A_bs={cand['A_bs']:.2f} "
                f"A_sh={cand['A_sh']:.2f} A_hs={cand['A_hs']:.2f} | bott={cand['bott_tph']:.2f} rr={cand['rr']:.3f} bu={cand['bu']:.3f}"
            )

            loss, rmse_t, raff_bz, meta = evaluate_trial(
                case, col6_fs, fs_arom, tray_op, bip_cells, i_b, cand
            )
            if not meta.get("converged", False):
                log(f"  -> [ABORT/DIVERGED] meta={meta}; restoring best/baseline...")
                case.Solver.CanSolve = False
                for k in ["A_sb", "A_bs", "A_sh", "A_hs"]:
                    bip_cells[k].Value = best_params[k]
                warm_start_column(case, col6_fs, tray_op)
            elif loss < best_loss:
                best_loss = loss
                best_params = dict(cand)

            rec = {"trial": t_idx + 1, "loss": round(loss, 4), "rmse_T_C": round(rmse_t, 3), "raff_bz_wt": round(raff_bz, 4)}
            rec.update({k: round(v, 4) for k, v in cand.items()})
            rec.update({k: (round(v, 3) if isinstance(v, float) else v) for k, v in meta.items()})
            rows.append(rec)

            with open(OUT_CSV, "w", newline="", encoding="utf-8") as cf:
                writer = csv.DictWriter(cf, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

            log(
                f"  -> RESULT: loss={loss:.3f} (RMSE_T={rmse_t:.2f}C, Bz={raff_bz:.2f}%, T76={meta.get('T76', -1):.1f}C, t={meta.get('elapsed', 0):.2f}s) | best={best_loss:.3f}"
            )

        log("\n=== Applying Best Calibrated BIPs & Saving ===")
        loss, rmse_t, raff_bz, meta = evaluate_trial(
            case, col6_fs, fs_arom, tray_op, bip_cells, i_b, best_params
        )
        log(f"Best Params: {best_params}")
        log(f"Best Result: loss={loss:.4f} | RMSE_T={rmse_t:.2f} C | Raffinate Bz={raff_bz:.4f} wt% | Meta={meta}")
        case.SaveAs(KSC_OUT)
        log(f"Saved calibrated model to: {KSC_OUT}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
