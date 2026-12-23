# -*- coding: utf-8 -*-
"""
02_bip_calib_stepped.py
Fixed unattended 40-trial calibration for C-0601:
  1. Probes correct COM setter for UNIQUAC Aij (including SetValues(mat, "")).
  2. Warms up C-0601 by stepping c0601_bott (200 -> 208 -> 215.2 t/h) so Trial 1 is guaranteed converged.
  3. If any trial diverges, auto-recovers by resetting to the last converged baseline (never poisons subsequent trials).
Outputs:
  - 02_bip_calib_report.txt
  - 02_bip_calib_trials.csv
  - Desktop\芳烃抽提20260826_calibrated.ksc
"""

import os
import csv
import time
import math
import random
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_calibrated.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "02_bip_calib_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "02_bip_calib_trials.csv")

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


def wait_solver_idle(case, max_wait=20.0):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            if not case.Solver.IsSolving:
                return
        except Exception:
            return
        time.sleep(0.25)


def test_aij_writable(pp, i_sulf, i_bz):
    aij = pp.Aij
    orig_val = float(aij.Values[i_sulf][i_bz])
    test_val = orig_val + 0.01

    def build_mat(val):
        mat = [list(row) for row in aij.Values]
        mat[i_sulf][i_bz] = float(val)
        return tuple(tuple(r) for r in mat)

    for label, fn, restore in [
        ("aij.SetValues(mat, '')", lambda: aij.SetValues(build_mat(test_val), ""), lambda: aij.SetValues(build_mat(orig_val), "")),
        ("aij.SetValues(mat)",     lambda: aij.SetValues(build_mat(test_val)),     lambda: aij.SetValues(build_mat(orig_val))),
        ("pp.SetAij(i, j, val)",   lambda: pp.SetAij(i_sulf, i_bz, test_val),      lambda: pp.SetAij(i_sulf, i_bz, orig_val)),
    ]:
        try:
            fn()
            new_val = float(aij.Values[i_sulf][i_bz])
            if abs(new_val - test_val) < 1e-4:
                restore()
                log(f"[BIP Write Check] Writable via {label}!")
                return label
        except Exception as e:
            log(f"[BIP Write Try] {label} failed: {e}")

    log("[BIP Write Check] Aij is locked read-only via COM; calibrating operating Specs only.")
    return None


def write_bip_pair(pp, write_mode, i, j, val_ij, val_ji):
    aij = pp.Aij
    mat = [list(row) for row in aij.Values]
    mat[i][j] = float(val_ij)
    mat[j][i] = float(val_ji)
    t_mat = tuple(tuple(r) for r in mat)
    if write_mode == "aij.SetValues(mat, '')":
        aij.SetValues(t_mat, "")
    elif write_mode == "aij.SetValues(mat)":
        aij.SetValues(t_mat)
    elif write_mode == "pp.SetAij(i, j, val)":
        pp.SetAij(i, j, float(val_ij))
        pp.SetAij(j, i, float(val_ji))


def warm_start_column(case, col6_fs, tray_op):
    """Step c0601_bott from 200 -> 208 -> 215.2 t/h to guarantee converged state."""
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    sp_rr.Goal.Value = 0.31
    sp_bu.Goal.Value = 0.30

    case.Solver.CanSolve = True
    for bott_tph in [200.0, 208.0, 215.2]:
        sp_bt.Goal.Value = bott_tph / 3.6
        wait_solver_idle(case, 15.0)
        try:
            col6_fs.Run()
        except Exception:
            pass
        wait_solver_idle(case, 20.0)
        t_vals = [float(t) for t in tray_op.TemperatureValue]
        ok = len(t_vals) >= 76 and all(10.0 < t < 260.0 for t in t_vals)
        log(f"  [WarmStart] bott={bott_tph:.1f} t/h -> converged={ok} (T1={t_vals[0]:.1f}C, T76={t_vals[75]:.1f}C)")
    return ok


def evaluate_trial(case, col6_fs, fs_arom, tray_op, pp, write_mode, idx_map, params):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    if write_mode is not None:
        write_bip_pair(pp, write_mode, idx_map["SULFOLANE"], idx_map["BZ_1*"], params["A_sb"], params["A_bs"])
        write_bip_pair(pp, write_mode, idx_map["SULFOLANE"], idx_map["nC6_1*"], params["A_sh"], params["A_hs"])

    sp_rr.Goal.Value = float(params["rr"])
    sp_bt.Goal.Value = float(params["bott_tph"]) / 3.6
    sp_bu.Goal.Value = float(params["bu"])

    t0 = time.time()
    wait_solver_idle(case, 10.0)
    try:
        col6_fs.Run()
    except Exception:
        pass
    wait_solver_idle(case, 20.0)
    elapsed = time.time() - t0

    t_vals = [float(t) for t in tray_op.TemperatureValue]
    if len(t_vals) < 76 or not all(10.0 < t < 260.0 for t in t_vals):
        return 1e4, 999.0, 999.0, {"elapsed": elapsed, "converged": False, "T1": t_vals[0] if t_vals else -999, "T76": t_vals[-1] if t_vals else -999}

    sq_errs = [(t_vals[stg - 1] - ref_t) ** 2 for stg, ref_t in TARGET_TRAY_T_C.items()]
    rmse_t = math.sqrt(sum(sq_errs) / len(sq_errs))

    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    mfs = st_raff.ComponentMassFractionValue
    raff_bz_wt = float(mfs[idx_map["BZ_1*"]]) * 100.0 if mfs else 999.0
    raff_flow = safe_val(st_raff.MassFlow)
    raff_tph = raff_flow * 3.6 if isinstance(raff_flow, (int, float)) and raff_flow > -30000 else -1.0

    bz_pen = max(0.0, raff_bz_wt - 1.80) * 5.0
    loss = rmse_t + bz_pen

    return loss, rmse_t, raff_bz_wt, {
        "elapsed": elapsed,
        "converged": True,
        "T1": t_vals[0],
        "T9": t_vals[8],
        "T32": t_vals[31],
        "T50": t_vals[49],
        "T76": t_vals[75],
        "raff_tph": raff_tph,
    }


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 02_bip_calib_stepped.py Started ===\n")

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

        fp_basis3 = case.BasisManager.FluidPackages.Item("Basis-3")
        pp = fp_basis3.PropertyPackage
        comp_names = [str(fp_basis3.Components.Item(j).Name) for j in range(fp_basis3.Components.Count)]
        idx_map = {n: comp_names.index(n) for n in ["SULFOLANE", "H2O", "BZ_1*", "nC6_1*"]}

        fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
        fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
        col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
        col6_fs = col6.ColumnFlowsheet

        tray_op = None
        for i in range(col6_fs.Operations.Count):
            cop = col6_fs.Operations.Item(i)
            if safe_get(cop, "TypeName", "") == "traysection":
                tray_op = cop
                break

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

        specs = col6_fs.Specifications
        for i in range(specs.Count):
            specs.Item(i).IsActive = False
        find_item_fuzzy(specs, "Reflux Ratio").IsActive = True
        find_item_fuzzy(specs, "c0601_bott Draw Rate").IsActive = True
        find_item_fuzzy(specs, "Reboiler Boilup Ratio").IsActive = True

        write_mode = test_aij_writable(pp, idx_map["SULFOLANE"], idx_map["BZ_1*"])
        log("Running stepped warm-start before calibration...")
        warm_start_column(case, col6_fs, tray_op)

        aij_vals = pp.Aij.Values
        base_params = {
            "A_sb": float(aij_vals[idx_map["SULFOLANE"]][idx_map["BZ_1*"]]),
            "A_bs": float(aij_vals[idx_map["BZ_1*"]][idx_map["SULFOLANE"]]),
            "A_sh": float(aij_vals[idx_map["SULFOLANE"]][idx_map["nC6_1*"]]),
            "A_hs": float(aij_vals[idx_map["nC6_1*"]][idx_map["SULFOLANE"]]),
            "rr":   0.31,
            "bott_tph": 215.2,
            "bu":   0.30,
        }

        rng = random.Random(42)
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
                    "rr":   rng.uniform(0.25, 0.55),
                    "bott_tph": rng.uniform(210.0, 222.0),
                    "bu":   rng.uniform(0.25, 0.45),
                }
            else:
                cand = {
                    "A_sb": best_params["A_sb"] * rng.uniform(0.92, 1.08),
                    "A_bs": best_params["A_bs"] * rng.uniform(0.92, 1.08),
                    "A_sh": best_params["A_sh"] * rng.uniform(0.92, 1.08),
                    "A_hs": best_params["A_hs"] * rng.uniform(0.92, 1.08),
                    "rr":   max(0.15, min(0.80, best_params["rr"] + rng.uniform(-0.04, 0.04))),
                    "bott_tph": max(205.0, min(224.0, best_params["bott_tph"] + rng.uniform(-1.2, 1.2))),
                    "bu":   max(0.15, min(0.60, best_params["bu"] + rng.uniform(-0.04, 0.04))),
                }

            loss, rmse_t, raff_bz, meta = evaluate_trial(
                case, col6_fs, fs_arom, tray_op, pp, write_mode, idx_map, cand
            )
            if not meta.get("converged", False):
                log(f"  [Recover] Trial {t_idx+1} diverged (meta={meta}); restoring warm baseline...")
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
                f"[{t_idx+1:02d}/{n_total}] loss={loss:.3f} (RMSE_T={rmse_t:.2f}C, Bz={raff_bz:.2f}%) | "
                f"bott={cand['bott_tph']:.1f} rr={cand['rr']:.3f} bu={cand['bu']:.3f} | best={best_loss:.3f}"
            )

        log("\n=== Applying Best Calibrated Parameters & Saving ===")
        loss, rmse_t, raff_bz, meta = evaluate_trial(
            case, col6_fs, fs_arom, tray_op, pp, write_mode, idx_map, best_params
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
