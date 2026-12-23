# -*- coding: utf-8 -*-
"""
16_c0601_probe_and_79stage_test.py
Safe, comprehensive structural test for C-0601 (Petro-SIM 7.6 COM API):
  1. Probes exact COM properties/methods of:
       - tray_op.SeparationStages (per-stage Murphree efficiency)
       - tray_op.TraySectionFeeds / FeedStages (feed stage read/write)
       - tray_op.NumberOfTrays (76 -> 79 virtual bottom stages)
  2. Saves a separate copy (Desktop\芳烃抽提20260826_79stg_test.ksc) — NEVER overwrites original.
  3. Compares:
       - Baseline: 76 stages, C6 feed at current stage
       - Virtual bottom stages: 79 stages (+3 virtual stages below Tray 76), comparing
         T76 vs DCS TI06019 (131.24 C) AND bottom outlet c0601_bott vs TI06022 (174.66 C).
       - Optional: C6 feed stage trial-and-error (45 vs 50 vs 55) if COM permits.
       - Optional: Uniform tray efficiency sensitivity (1.0 vs 0.8 vs 0.6) keeping
         top/bottom/feed/return stages at 1.0.
Outputs:
  - 16_probe_79stage_report.txt
  - Desktop\芳烃抽提20260826_79stg_test.ksc
"""

import os
import json
import time
import math
import traceback
import win32com.client

KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_79 = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_79stg_test.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "16_probe_79stage_report.txt")
OUT_JSON = os.path.join(OUT_DIR, "16_full_profiles.json")

DCS_TRAYS = {
    1:  ("TI06010", 84.59),
    9:  ("TI06011", 96.76),
    18: ("TI06012", 94.98),
    32: ("TI06013", 100.66),
    45: ("TI06014", 105.65),
    50: ("TI06015", 105.65),
    55: ("TI06016", 113.06),
    62: ("TI06017", 116.26),
    76: ("TI06019", 131.24),
}
DCS_BOTT_T = 174.66  # TI06022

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


def wait_idle(case, max_wait=12.0):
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


def solve_with_nudge(case, col6_fs, sp_rr):
    t0 = time.time()
    sp_rr.Goal.Value = FIXED_RR + 0.005
    case.Solver.CanSolve = True
    try:
        col6_fs.Run()
    except Exception as e:
        log(f"  [WARN] Run1 err: {e}")
    if not wait_idle(case, 10.0):
        return False, time.time() - t0
    sp_rr.Goal.Value = FIXED_RR
    try:
        col6_fs.Run()
    except Exception as e:
        log(f"  [WARN] Run2 err: {e}")
    ok = wait_idle(case, 12.0)
    return ok, time.time() - t0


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


def dump_typeinfo_keywords(obj, label, keywords):
    log(f"  [TypeInfo] {label}:")
    try:
        ti = obj._oleobj_.GetTypeInfo()
        ta = ti.GetTypeAttr()
        seen = []
        for fi in range(ta[6]):
            fd = ti.GetFuncDesc(fi)
            fname = ti.GetNames(fd[0])[0]
            if fname not in seen and any(k in fname.lower() for k in keywords):
                seen.append(fname)
        log("    " + (", ".join(seen[:40]) if seen else "(none matched)"))
    except Exception as e:
        log(f"    err: {e}")


def inspect_tray_structure(tray_op, tag):
    log(f"\n--- Tray Structure [{tag}] ---")
    n_trays = safe_get(tray_op, "NumberOfTrays", None)
    n_stages = safe_get(tray_op, "NumberOfStages", None)
    p_top = safe_get(tray_op, "TopStagePressureValue", None)
    p_bot = safe_get(tray_op, "BottomStagePressureValue", None)
    eff_ov = safe_get(tray_op, "OverallEfficiencyValue", None)
    log(f"  NumberOfTrays={n_trays}, NumberOfStages={n_stages}, P_top={p_top}, P_bot={p_bot}, OverallEff={eff_ov}")

    try:
        fs_arr = tray_op.FeedStages
        log(f"  FeedStages raw={fs_arr} (type={type(fs_arr)})")
    except Exception as e:
        log(f"  FeedStages err: {e}")

    try:
        ts_feeds = tray_op.TraySectionFeeds
        cnt = safe_get(ts_feeds, "Count", None)
        if cnt is not None:
            log(f"  TraySectionFeeds Count={cnt}")
            for i in range(cnt):
                f_obj = ts_feeds.Item(i)
                log(f"    TraySectionFeeds[{i}]: Name={safe_get(f_obj, 'Name')} | type={type(f_obj)}")
        else:
            log(f"  TraySectionFeeds raw={ts_feeds} (type={type(ts_feeds)})")
    except Exception as e:
        log(f"  TraySectionFeeds err: {e}")

    try:
        sep_stgs = tray_op.SeparationStages
        cnt = safe_get(sep_stgs, "Count", None)
        if cnt is not None:
            log(f"  SeparationStages Count={cnt}")
            if cnt > 0:
                s0 = sep_stgs.Item(0)
                dump_typeinfo_keywords(s0, "SeparationStages[0]", ["eff", "murph", "name", "num", "stage", "temp", "pres"])
                for attr in ["Efficiency", "EfficiencyValue", "MurphreeEfficiencyValue", "TrayEfficiencyValue", "StageEfficiencyValue"]:
                    v = safe_get(s0, attr, None)
                    if v is not None:
                        log(f"    s0.{attr} = {v} (type={type(v)})")
        else:
            log(f"  SeparationStages raw={type(sep_stgs)} val={str(sep_stgs)[:120]}")
    except Exception as e:
        log(f"  SeparationStages err: {e}")


def print_profile(label, tray_op, fs_arom):
    t_vals = [float(t) for t in tray_op.TemperatureValue]
    st_bott = find_item_fuzzy(fs_arom.MaterialStreams, "c0601_bott")
    t_bott = float(st_bott.TemperatureValue)
    n_t = len(t_vals)

    log(f"\n================ {label} (N={n_t}) ================")
    log(f"c0601_bott (Outlet) Temp = {t_bott:.2f} C  (DCS TI06022={DCS_BOTT_T:.2f} C, Err={t_bott - DCS_BOTT_T:+.2f} C)")
    if n_t > 76:
        extra = ", ".join(f"T{k+1}={t_vals[k]:.2f}C" for k in range(76, n_t))
        log(f"Virtual Stages Below 76: {extra}")

    sq_9 = []
    log("Tray | DCS Tag | DCS (C) | Sim (C) | Err (C)")
    for stg, (tag, ref_t) in DCS_TRAYS.items():
        sim_t = t_vals[stg - 1]
        err = sim_t - ref_t
        sq_9.append(err ** 2)
        log(f" {stg:3d} | {tag:<7s} | {ref_t:7.2f} | {sim_t:7.2f} | {err:+7.2f}")

    rmse_9 = math.sqrt(sum(sq_9) / len(sq_9))
    rmse_10 = math.sqrt((sum(sq_9) + (t_bott - DCS_BOTT_T) ** 2) / 10.0)
    log(f"--> RMSE_9trays (T76 vs 131.24 C)           = {rmse_9:.2f} C")
    log(f"--> RMSE_all10  (9trays + c0601_bott 174.7) = {rmse_10:.2f} C")
    return rmse_9, rmse_10


def try_set_feed_stage(case, col6_fs, tray_op, sp_rr, target_stage_1based, feed_stream_name="C6 fraction TO  C0601 FEED"):
    """Try SpecifyFeedLocation using internal TraySectionFeeds item, then external stream."""
    candidates = []
    try:
        ts_feeds = tray_op.TraySectionFeeds
        for i in range(ts_feeds.Count):
            item = ts_feeds.Item(i)
            nm = str(safe_get(item, "Name", ""))
            if "c6" in nm.lower() or "feed" in nm.lower():
                candidates.append(("TraySectionFeedObj", item))
                candidates.append(("TraySectionFeedName", nm))
    except Exception:
        pass
    candidates.append(("FeedNameStr", feed_stream_name))

    # Try 1-based stage index first, then 0-based (Petro-SIM docs usually 0-based or 1-based depending on API)
    for label, arg_stream in candidates:
        try:
            case.Solver.CanSolve = False
            tray_op.SpecifyFeedLocation(arg_stream, target_stage_1based - 1)
            ok, dt = solve_with_nudge(case, col6_fs, sp_rr)
            log(f"  [FeedMove OK] {label}, stage_arg={target_stage_1based-1} -> ok={ok}, dt={dt:.2f}s")
            return True, label, target_stage_1based - 1
        except Exception as e:
            log(f"  [FeedMove try failed] {label} arg={target_stage_1based-1}: {e}")
    return False, None, None


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 16_c0601_probe_and_79stage_test.py Started ===\n")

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

        # Save working copy immediately so original .ksc is untouched
        case.SaveAs(KSC_79)
        log(f"Working on safe copy: {KSC_79}")

        case.Solver.CanSolve = False
        bm = case.BasisManager
        fp_basis3 = bm.FluidPackages.Item("Basis-3")
        comp_names = [str(fp_basis3.Components.Item(j).Name) for j in range(fp_basis3.Components.Count)]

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

        def capture_snapshot(tag):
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

        snapshots = {}

        # 1. Inspect original 76-stage structure & solve baseline
        inspect_tray_structure(tray_op, "Original 76 Stages")
        warm_start(case, col6_fs, sp_rr, sp_bt, sp_bu, tray_op)
        print_profile("Baseline: 76 Stages", tray_op, fs_arom)
        snapshots["baseline_76"] = capture_snapshot("Baseline: 76 Stages")

        # 2. Switch to 79 stages (+3 virtual stages below Tray 76) — MUST be outside Hold mode!
        log("\n>>> Attempting NumberOfTrays = 79 (+3 virtual bottom stages)...")
        try:
            case.Solver.CanSolve = True
            wait_idle(case, 8.0)
            tray_op.NumberOfTrays = 79
            wait_idle(case, 10.0)
            inspect_tray_structure(tray_op, "After NumberOfTrays = 79")
            ok_ws = warm_start(case, col6_fs, sp_rr, sp_bt, sp_bu, tray_op)
            if ok_ws:
                print_profile("Test A: 79 Stages (+3 virtual bottom)", tray_op, fs_arom)
                snapshots["test_79"] = capture_snapshot("Test A: 79 Stages")
                case.SaveAs(KSC_79)
                log(f"Saved 79-stage test model to: {KSC_79}")
            else:
                log("  [WARN] 79-stage warm-start did not fully converge.")
        except Exception as e:
            log(f"  [ERROR] Setting NumberOfTrays=79 failed: {e}")

        # 3. Feed stage trial-and-error (45 vs 50 vs 55) on current column
        log("\n>>> Testing C6 Feed Stage (50, 55)...")
        for stg in [50, 55]:
            ok_mv, _, _ = try_set_feed_stage(case, col6_fs, tray_op, sp_rr, stg)
            if ok_mv:
                print_profile(f"Test B: C6 Feed @ Stage {stg}", tray_op, fs_arom)
                snapshots[f"feed_{stg}"] = capture_snapshot(f"C6 Feed @ Stage {stg}")
            else:
                log(f"  Stopping feed-stage sweep at {stg} (COM method rejected).")
                break

        with open(OUT_JSON, "w", encoding="utf-8") as jf:
            json.dump(snapshots, jf, ensure_ascii=False, indent=2)
        log(f"Saved full profiles JSON for plotting: {OUT_JSON}")
        log("\n=== 16_c0601_probe_and_79stage_test.py Completed ===")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
