# -*- coding: utf-8 -*-
"""
04_bip_calib_real.py
Real UNIQUAC BIP + Operating Spec calibration for C-0601 using the exact COM APIs
discovered via TypeInfo introspection:
  - BasisManager.StartBasisChange() / EndBasisChange()
  - PropertyPackage.AijValue / Aij.SetValues(mat, "")
Outputs:
  - 04_bip_calib_report.txt
  - 04_bip_calib_trials.csv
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
OUT_REPORT = os.path.join(OUT_DIR, "04_bip_calib_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "04_bip_calib_trials.csv")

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


def test_basis_change_bip_write(bm, pp, i_sulf, i_bz):
    """Test StartBasisChange -> Aij write -> EndBasisChange."""
    orig = float(pp.Aij.Values[i_sulf][i_bz])
    test_v = orig + 0.05

    def make_mat(v):
        mat = [list(r) for r in pp.Aij.Values]
        mat[i_sulf][i_bz] = float(v)
        return tuple(tuple(r) for r in mat)

    bm.StartBasisChange()
    log(f"[BasisChange] IsChangingBasis={bm.IsChangingBasis}, Aij.CanModify={pp.Aij.CanModify}")
    mode = None
    for label, fn in [
        ("pp.AijValue = mat",           lambda v: setattr(pp, "AijValue", make_mat(v))),
        ("pp.Aij.SetValues(mat, '')",   lambda v: pp.Aij.SetValues(make_mat(v), "")),
        ("pp.Aij.Values = mat",         lambda v: setattr(pp.Aij, "Values", make_mat(v))),
    ]:
        try:
            fn(test_v)
            rb = float(pp.Aij.Values[i_sulf][i_bz])
            if abs(rb - test_v) < 1e-4:
                fn(orig)
                mode = label
                log(f"[BIP Write OK] {label} succeeded! (readback={rb:.4f})")
                break
        except Exception as e:
            log(f"[BIP Write Try] {label} failed: {e}")
    bm.EndBasisChange()
    return mode


def write_bips(bm, pp, mode, updates):
    """updates: list of (i, j, val_ij, val_ji)"""
    if mode is None:
        return
    bm.StartBasisChange()
    try:
        mat = [list(r) for r in pp.Aij.Values]
        for i, j, vij, vji in updates:
            mat[i][j] = float(vij)
            mat[j][i] = float(vji)
        t_mat = tuple(tuple(r) for r in mat)
        if mode == "pp.AijValue = mat":
            pp.AijValue = t_mat
        elif mode == "pp.Aij.SetValues(mat, '')":
            pp.Aij.SetValues(t_mat, "")
        elif mode == "pp.Aij.Values = mat":
            pp.Aij.Values = t_mat
    finally:
        bm.EndBasisChange()


def warm_start_column(case, col6_fs, tray_op):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    sp_rr.Goal.Value = 0.31
    sp_bu.Goal.Value = 0.30
    case.Solver.CanSolve = True

    ok = False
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


def evaluate_trial(case, bm, col6_fs, fs_arom, tray_op, pp, write_mode, idx_map, params):
    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")

    case.Solver.CanSolve = False
    if write_mode is not None:
        write_bips(bm, pp, write_mode, [
            (idx_map["SULFOLANE"], idx_map["BZ_1*"],  params["A_sb"], params["A_bs"]),
            (idx_map["SULFOLANE"], idx_map["nC6_1*"], params["A_sh"], params["A_hs"]),
        ])

    sp_rr.Goal.Value = float(params["rr"])
    sp_bt.Goal.Value = float(params["bott_tph"]) / 3.6
    sp_bu.Goal.Value = float(params["bu"])

    t0 = time.time()
    case.Solver.CanSolve = True
    wait_solver_idle(case, 10.0)
    try:
        col6_fs.Run()
    except Exception:
        pass
    wait_solver_idle(case, 20.0)
    elapsed = time.time() - t0

    t_vals = [float(t) for t in tray_op.TemperatureValue]
    if len(t_vals) < 76 or not all(10.0 < t < 260.0 for t in t_vals):
        return 1e4, 999.0, 999.0, {"elapsed": elapsed, "converged": False}

    sq_errs = [(t_vals[stg - 1] - ref_t) ** 2 for stg, ref_t in TARGET_TRAY_T_C.items()]
    rmse_t = math.sqrt(sum(sq_errs) / len(sq_errs))

    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    mfs = st_raff.ComponentMassFractionValue
    raff_bz_wt = float(mfs[idx_map["BZ_1*"]]) * 100.0 if mfs else 999.0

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
    }


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 04_bip_calib_real.py Started ===\n")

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

        bm = case.BasisManager
        fp_basis3 = bm.FluidPackages.Item("Basis-3")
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

        # 1. Test real StartBasisChange BIP write
        write_mode = test_basis_change_bip_write(bm, pp, idx_map["SULFOLANE"], idx_map["BZ_1*"])

        # 2. Populate feeds & specs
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

        log("Running stepped warm-start...")
        warm_start_column(case, col6_fs, tray_op)

        aij_vals = pp.Aij.Values
        base_params = {
            "A_sb": float(aij_vals[idx_map["SULFOLANE"]][idx_map["BZ_1*"]]),
            "A_bs": float(aij_vals[idx_map["BZ_1*"]][idx_map["SULFOLANE"]]),
            "A_sh": float(aij_vals[idx_map["SULFOLANE"]][idx_map["nC6_1*"]]),
            "A_hs": float(aij_vals[idx_map["nC6_1*"]][idx_map["SULFOLANE"]]),
            "rr":   0.423,
            "bott_tph": 218.5,
            "bu":   0.26,
        }

        rng = random.Random(101)
        rows = []
        best_loss = float("inf")
        best_params = dict(base_params)

        n_total = 40
        for t_idx in range(n_total):
            if t_idx == 0:
                cand = dict(base_params)
            elif t_idx < 20:
                cand = {
                    "A_sb": base_params["A_sb"] * rng.uniform(0.60, 1.40),
                    "A_bs": base_params["A_bs"] * rng.uniform(0.60, 1.40),
                    "A_sh": base_params["A_sh"] * rng.uniform(0.60, 1.40),
                    "A_hs": base_params["A_hs"] * rng.uniform(0.60, 1.40),
                    "rr":   rng.uniform(0.30, 0.55),
                    "bott_tph": rng.uniform(215.0, 222.0),
                    "bu":   rng.uniform(0.22, 0.40),
                }
            else:
                cand = {
                    "A_sb": best_params["A_sb"] * rng.uniform(0.90, 1.10),
                    "A_bs": best_params["A_bs"] * rng.uniform(0.90, 1.10),
                    "A_sh": best_params["A_sh"] * rng.uniform(0.90, 1.10),
                    "A_hs": best_params["A_hs"] * rng.uniform(0.90, 1.10),
                    "rr":   max(0.20, min(0.80, best_params["rr"] + rng.uniform(-0.04, 0.04))),
                    "bott_tph": max(210.0, min(224.0, best_params["bott_tph"] + rng.uniform(-1.0, 1.0))),
                    "bu":   max(0.18, min(0.55, best_params["bu"] + rng.uniform(-0.04, 0.04))),
                }

            loss, rmse_t, raff_bz, meta = evaluate_trial(
                case, bm, col6_fs, fs_arom, tray_op, pp, write_mode, idx_map, cand
            )
            if not meta.get("converged", False):
                log(f"  [Recover] Trial {t_idx+1} diverged; restoring warm baseline...")
                if write_mode is not None:
                    write_bips(bm, pp, write_mode, [
                        (idx_map["SULFOLANE"], idx_map["BZ_1*"],  base_params["A_sb"], base_params["A_bs"]),
                        (idx_map["SULFOLANE"], idx_map["nC6_1*"], base_params["A_sh"], base_params["A_hs"]),
                    ])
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
                f"A_sb={cand['A_sb']:.1f} A_bs={cand['A_bs']:.1f} | best={best_loss:.3f}"
            )

        log("\n=== Applying Best Calibrated BIPs & Saving ===")
        loss, rmse_t, raff_bz, meta = evaluate_trial(
            case, bm, col6_fs, fs_arom, tray_op, pp, write_mode, idx_map, best_params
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
