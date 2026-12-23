# -*- coding: utf-8 -*-
"""
17_c0601_joint_calib_79stg.py
Fault-tolerant Joint BIP + Tray Efficiency Calibration for C-0601 (Petro-SIM 7.6 COM API):
  - Configurable NUM_VIRTUAL_STAGES (default 3 => 76 real + 3 virtual = 79 stages).
    De-conflicts bottom target:
      * Tray 76           -> DCS TI06019 (131.24 C)
      * c0601_bott outlet -> DCS TI06022 (174.66 C)
  - Jointly calibrates:
      * 4 core UNIQUAC BIPs: A_sb, A_bs, A_sh, A_hs (safe bounds [0.70x, 1.30x])
      * 1 uniform tray efficiency eff_all in [0.55, 1.00] applied ONLY to intermediate
        trays — strictly LOCKS {1, 9, C6_FEED_STAGE, TOTAL_STAGES} at 1.0 per Petro-SIM rule.
        (If per-stage efficiency COM setter is unavailable, logs warning and calibrates BIPs.)
  - Proven anti-deadlock rules: NO StartBasisChange(), CanSolve=False when writing BIPs,
    two-step sp_rr nudge to force re-solve, 50-iter cap, 10s timeout abort, auto warm-start recovery.
Outputs:
  - 17_joint_calib_79stg_report.txt
  - 17_joint_calib_79stg_trials.csv
  - Desktop\芳烃抽提20260826_79stg_calibrated.ksc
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
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_79stg_calibrated.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "17_joint_calib_79stg_report.txt")
OUT_CSV = os.path.join(OUT_DIR, "17_joint_calib_79stg_trials.csv")
OUT_JSON = os.path.join(OUT_DIR, "17_best_profile.json")

# --- Easy configuration knobs ---
NUM_VIRTUAL_STAGES = 3       # 3 => 76 real + 3 virtual = 79 stages; set 0 for 76 stages
C6_FEED_STAGE = 50           # Proven best in Script 16 (5.78C vs 8.07C@45 vs 8.77C@55)
N_TRIALS = 45

# DCS 7/22 daily average targets (MODEL_filled.xlsx)
DCS_TRAYS = {
    1:  84.59,
    9:  96.76,
    18: 94.98,
    32: 100.66,
    45: 105.65,
    50: 105.65,
    55: 113.06,
    62: 116.26,
    76: 131.24,   # TI06019 (actual bottom vapor/liquid above heaters)
}
DCS_BOTT_T = 174.66  # TI06022 (bottom outlet after heaters)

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


def detect_stage_eff_setter(tray_op):
    """Detect writable per-stage efficiency property on tray_op.SeparationStages[k]."""
    try:
        sep_stgs = tray_op.SeparationStages
        cnt = safe_get(sep_stgs, "Count", 0)
        if not cnt or cnt <= 0:
            return None
        s0 = sep_stgs.Item(0)
        for attr in ["OverallEfficiencyValue", "EfficiencyValue", "MurphreeEfficiencyValue", "TrayEfficiencyValue", "StageEfficiencyValue"]:
            val = safe_get(s0, attr, None)
            if isinstance(val, (int, float)):
                # Test read-only safety with no-op write if already valid
                try:
                    setattr(s0, attr, float(val))
                    return attr
                except Exception:
                    pass
    except Exception:
        pass
    return None


def apply_uniform_efficiency(tray_op, eff_attr, eff_val, total_stages, locked_stages):
    """Set uniform efficiency on all non-locked stages; strictly keep locked_stages at 1.0."""
    if not eff_attr:
        return
    sep_stgs = tray_op.SeparationStages
    for idx in range(min(total_stages, sep_stgs.Count)):
        stg_1based = idx + 1
        target_v = 1.0 if stg_1based in locked_stages else float(eff_val)
        try:
            setattr(sep_stgs.Item(idx), eff_attr, target_v)
        except Exception:
            pass


def warm_start(case, col6_fs, sp_rr, sp_bt, sp_bu, tray_op):
    sp_rr.Goal.Value = FIXED_RR
    sp_bu.Goal.Value = FIXED_BU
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
        ok = len(t_vals) >= 76 and all(10.0 < t < 290.0 for t in t_vals)
        log(f"  [WarmStart] bott={bt:.2f} t/h | N={len(t_vals)} | ok={ok} | T1={t_vals[0]:.1f} T76={t_vals[75]:.1f} Tbot={t_vals[-1]:.1f}")
    return ok


def evaluate_trial(case, col6_fs, fs_arom, tray_op, bip_cells, sp_rr, idx_bz,
                   bips, eff_attr, eff_val, total_stages, locked_stages):
    case.Solver.CanSolve = False
    for k, cell in bip_cells.items():
        cell.Value = float(bips[k])
    if eff_attr is not None:
        apply_uniform_efficiency(tray_op, eff_attr, eff_val, total_stages, locked_stages)

    t0 = time.time()
    sp_rr.Goal.Value = FIXED_RR + 0.005
    case.Solver.CanSolve = True
    try:
        col6_fs.Run()
    except Exception as e:
        log(f"  [WARN] Run1 err: {e}")
    if not wait_idle(case, 8.0):
        return 999.0, 999.0, None, {"elapsed": time.time() - t0, "converged": False, "timeout": True}

    sp_rr.Goal.Value = FIXED_RR
    try:
        col6_fs.Run()
    except Exception as e:
        log(f"  [WARN] Run2 err: {e}")
    finished = wait_idle(case, 10.0)
    elapsed = time.time() - t0

    if not finished:
        return 999.0, 999.0, None, {"elapsed": elapsed, "converged": False, "timeout": True}

    t_vals = [float(t) for t in tray_op.TemperatureValue]
    if len(t_vals) < 76 or not all(10.0 < t < 290.0 for t in t_vals):
        return 999.0, 999.0, None, {"elapsed": elapsed, "converged": False, "timeout": False}

    st_bott = find_item_fuzzy(fs_arom.MaterialStreams, "c0601_bott")
    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    t_bott = float(st_bott.TemperatureValue)
    mfs = st_raff.ComponentMassFractionValue
    bz_wt = float(mfs[idx_bz]) * 100.0 if mfs and float(mfs[idx_bz]) >= 0 else None

    sq_9 = [(t_vals[stg - 1] - ref_t) ** 2 for stg, ref_t in DCS_TRAYS.items()]
    rmse_9 = math.sqrt(sum(sq_9) / len(sq_9))
    rmse_10 = math.sqrt((sum(sq_9) + (t_bott - DCS_BOTT_T) ** 2) / 10.0)

    meta = {
        "elapsed": elapsed,
        "converged": True,
        "timeout": False,
        "T_bott": t_bott,
        "RMSE_9": rmse_9,
    }
    for stg in DCS_TRAYS:
        meta[f"T{stg}"] = t_vals[stg - 1]
    return rmse_10, rmse_9, bz_wt, meta


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 17_c0601_joint_calib_79stg.py Started ===\n")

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
                setattr(col6_fs, iter_attr, 50)
                break
            except Exception:
                pass

        tray_op = next(
            col6_fs.Operations.Item(i)
            for i in range(col6_fs.Operations.Count)
            if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection"
        )

        # Configure total stages (76 + NUM_VIRTUAL_STAGES) — MUST be outside Hold mode!
        total_stages = 76 + NUM_VIRTUAL_STAGES
        cur_n = int(safe_get(tray_op, "NumberOfTrays", 76))
        if cur_n != total_stages:
            log(f"Setting NumberOfTrays: {cur_n} -> {total_stages} (CanSolve=True)")
            case.Solver.CanSolve = True
            wait_idle(case, 8.0)
            tray_op.NumberOfTrays = total_stages
            wait_idle(case, 10.0)
            new_n = int(safe_get(tray_op, "NumberOfTrays", 76))
            log(f"  Verified NumberOfTrays = {new_n}")
            total_stages = new_n

        # Move C6 feed to C6_FEED_STAGE using proven TraySectionFeeds object
        try:
            ts_feeds = tray_op.TraySectionFeeds
            for fi in range(ts_feeds.Count):
                f_obj = ts_feeds.Item(fi)
                if "c6" in str(safe_get(f_obj, "Name", "")).lower():
                    case.Solver.CanSolve = True
                    tray_op.SpecifyFeedLocation(f_obj, C6_FEED_STAGE - 1)
                    log(f"  Moved C6 feed to stage {C6_FEED_STAGE} (arg={C6_FEED_STAGE - 1})")
                    break
        except Exception as e:
            log(f"  [WARN] SpecifyFeedLocation skipped: {e}")

        # Strictly lock top, solvent feed, C6 feed, and bottommost/return stages at eff=1.0
        locked_stages = {1, 9, C6_FEED_STAGE, total_stages}
        eff_attr = detect_stage_eff_setter(tray_op)
        log(f"TotalStages={total_stages}, LockedEffStages={sorted(locked_stages)}, PerStageEffAttr={eff_attr}")
        if eff_attr is None:
            log("  [NOTE] Per-stage efficiency COM setter not exposed; calibrating 4 BIPs only.")

        # Set 7/22 feeds (no olefin, 193.34 t/h solvent with 3.25% H2O)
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

        warm_start(case, col6_fs, sp_rr, sp_bt, sp_bu, tray_op)
        log(f"Initial BIPs: {base_bips}")

        rng = random.Random(20261223)
        keys = list(base_bips.keys())
        best_rmse10 = float("inf")
        best_bips = dict(base_bips)
        best_eff = 1.0
        rows = []

        for t_idx in range(N_TRIALS):
            if t_idx == 0:
                cand = dict(base_bips)
                eff_c = 1.0
            elif t_idx < 20:
                cand = {k: base_bips[k] * rng.uniform(0.75, 1.25) for k in keys}
                eff_c = rng.uniform(0.55, 1.00) if eff_attr else 1.0
            elif t_idx < 35:
                cand = {k: best_bips[k] * rng.uniform(0.88, 1.12) for k in keys}
                eff_c = max(0.50, min(1.00, best_eff + rng.uniform(-0.08, 0.08))) if eff_attr else 1.0
            else:
                cand = {k: best_bips[k] * rng.uniform(0.95, 1.05) for k in keys}
                eff_c = max(0.50, min(1.00, best_eff + rng.uniform(-0.03, 0.03))) if eff_attr else 1.0

            for k in keys:
                cand[k] = max(base_bips[k] * 0.70, min(base_bips[k] * 1.30, cand[k]))

            log(
                f"[{t_idx+1:02d}/{N_TRIALS}] TRY: A_sb={cand['A_sb']:.2f} A_bs={cand['A_bs']:.2f} "
                f"A_sh={cand['A_sh']:.2f} A_hs={cand['A_hs']:.2f} eff={eff_c:.3f}"
            )

            rmse_10, rmse_9, bz_wt, meta = evaluate_trial(
                case, col6_fs, fs_arom, tray_op, bip_cells, sp_rr, i_b,
                cand, eff_attr, eff_c, total_stages, locked_stages
            )

            if not meta.get("converged", False):
                log(f"  -> [ABORT/DIVERGED] meta={meta}; restoring best state...")
                case.Solver.CanSolve = False
                for k, cell in bip_cells.items():
                    cell.Value = best_bips[k]
                if eff_attr:
                    apply_uniform_efficiency(tray_op, eff_attr, best_eff, total_stages, locked_stages)
                warm_start(case, col6_fs, sp_rr, sp_bt, sp_bu, tray_op)
            elif rmse_10 < best_rmse10:
                best_rmse10 = rmse_10
                best_bips = dict(cand)
                best_eff = eff_c

            rec = {
                "trial": t_idx + 1,
                "rmse_all10_C": round(rmse_10, 4),
                "rmse_9trays_C": round(rmse_9, 4),
                "eff_all": round(eff_c, 4),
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
            log(
                f"  -> RMSE10={rmse_10:.2f}C (RMSE9={rmse_9:.2f}C, T76={meta.get('T76', -1):.1f}C, "
                f"Tbott={meta.get('T_bott', -1):.1f}C, Bz={bz_str}, t={meta.get('elapsed', 0):.2f}s) | best10={best_rmse10:.2f}C"
            )

        log("\n=== Applying Best Joint Parameters & Saving ===")
        rmse_10, rmse_9, bz_wt, meta = evaluate_trial(
            case, col6_fs, fs_arom, tray_op, bip_cells, sp_rr, i_b,
            best_bips, eff_attr, best_eff, total_stages, locked_stages
        )
        log(f"Best BIPs: {best_bips} | Best eff_all={best_eff:.4f}")
        log(f"Best Result: RMSE10={rmse_10:.2f}C | RMSE9={rmse_9:.2f}C | T76={meta.get('T76', -1):.2f}C | Tbott={meta.get('T_bott', -1):.2f}C | Bz={bz_wt}")

        best_snap = {
            "total_stages": total_stages,
            "c6_feed_stage": C6_FEED_STAGE,
            "best_bips": best_bips,
            "best_eff_all": round(best_eff, 6),
            "eff_attr": eff_attr,
            "locked_stages": sorted(locked_stages),
            "rmse_all10_C": round(rmse_10, 4),
            "rmse_9trays_C": round(rmse_9, 4),
        }
        try:
            best_snap["T_profile_C"] = [round(float(t), 4) for t in tray_op.TemperatureValue]
        except Exception:
            best_snap["T_profile_C"] = []
        try:
            pv = safe_get(tray_op, "PressureValue", None)
            best_snap["P_profile_kPa"] = [round(float(p), 4) for p in pv] if pv is not None else []
        except Exception:
            best_snap["P_profile_kPa"] = []
        best_snap["streams"] = {}
        for sname in ["c0601_bott", "Raffinate oil"]:
            try:
                st = find_item_fuzzy(fs_arom.MaterialStreams, sname)
                mfs = st.ComponentMassFractionValue
                comp_nz = {comp_names[j]: round(float(mfs[j]), 6) for j in range(len(comp_names)) if mfs and float(mfs[j]) > 1e-6}
                best_snap["streams"][sname] = {
                    "T_C": round(float(st.TemperatureValue), 4),
                    "P_kPa": round(float(st.PressureValue), 4),
                    "MassFlow_tph": round(float(st.MassFlowValue) * 3.6, 4),
                    "mass_fracs_nz": comp_nz,
                }
            except Exception:
                pass
        best_snap["energy_MW"] = {}
        try:
            for ei in range(col6_fs.EnergyStreams.Count):
                es = col6_fs.EnergyStreams.Item(ei)
                hv = safe_get(es, "HeatFlowValue", None)
                if isinstance(hv, (int, float)):
                    best_snap["energy_MW"][str(safe_get(es, "Name", ""))] = round(float(hv) / 1000.0, 4)
        except Exception:
            pass
        with open(OUT_JSON, "w", encoding="utf-8") as jf:
            json.dump(best_snap, jf, ensure_ascii=False, indent=2)
        log(f"Saved full best profile JSON for plotting: {OUT_JSON}")

        case.SaveAs(KSC_OUT)
        log(f"Saved calibrated model to: {KSC_OUT}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
