# -*- coding: utf-8 -*-
"""
23_bubble_point_and_return76_probe.py
-------------------------------------
Covers Meeting Points #3 and #4 cleanly in one fast run:
  Part A (Point #3): Independent bubble-point inversion/sensitivity on a
      scratch unattached stream using Basis-3 at P = 221.3 kPa (5/13 DCS)
      to see EXACTLY how H2O, C6NA/CH leakage, and BZ+Tol mass fractions
      control c0601_bott bubble-point temperature vs TI06022 = 169.1 C.
  Part B (Point #4): Read-only COM probe of Main TS / Reboiler (bpreboiler)
      internal feeds & return streams (Boilup / Liquid to Column / To Reboiler)
      to verify how to lock the reboiler return to stage 76 instead of the
      last virtual stage.
"""

import json
import os
import shutil
import time
import traceback
import win32com.client

# ------------------ Paths ------------------
DCS0513_KSC = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_dcs0513.ksc")
ORIG_KSC = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
WORK_KSC = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_probe23.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "23_report.txt")
OUT_JSON = os.path.join(OUT_DIR, "23_bp_results.json")

P_DCS_KPA = 221.3   # PI06009 = 0.120 MPa(g) + 101.3 kPa
P_KSC_KPA = 236.1   # Original .ksc bottom pressure
T_TARGET_C = 169.1  # TI06022 on 2026/5/13 DCS

# Script 22 c0601_bott mass flows (t/h), total = 205.50 t/h
BASE_BOTT_FLOWS = {
    "SULFOLANE": 178.208,
    "H2O": 4.498,
    "BZ_1*": 11.629,
    "Tol_1*": 10.269,
    "C6NA": 0.880,   # lumped C6NA -> nC6_1* for quick sensitivity
    "CH_1*": 0.199,
    "nC7_1*": 0.016,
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


def list_com_members(obj, keywords=None):
    names = []
    try:
        ti = obj._oleobj_.GetTypeInfo()
        attr = ti.GetTypeAttr()
        for i in range(attr[6]):  # cFuncs
            fd = ti.GetFuncDesc(i)
            nm = ti.GetNames(fd[0])[0]
            if nm not in names:
                names.append(nm)
    except Exception as e:
        return [f"<TypeInfo err: {e}>"]
    if keywords:
        names = [n for n in names if any(k.lower() in n.lower() for k in keywords)]
    return names


def set_stream_mass_fracs(stream, comp_names, frac_dict):
    vec = [0.0] * len(comp_names)
    idx_map = {n: i for i, n in enumerate(comp_names)}
    for cname, val in frac_dict.items():
        if val > 0:
            vec[idx_map[cname]] = float(val)
    total = sum(vec)
    vec = tuple(v / total for v in vec)
    stream.ComponentMassFraction.SetValues(vec, "")


def calc_bubble_point_C(ms, comp_names, frac_dict, p_kpa):
    """Set VF=0.0, P=p_kpa, composition=frac_dict and read bubble-point T (C)."""
    try:
        ms.Temperature.Erase()
    except Exception:
        pass
    ms.Pressure.Value = float(p_kpa)
    ms.VapourFraction.Value = 0.0
    set_stream_mass_fracs(ms, comp_names, frac_dict)
    t_val = safe_get(ms, "TemperatureValue", None)
    if t_val is None or float(t_val) < -1000:
        return None
    return float(t_val)


def wait_idle(case, max_wait=8.0):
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
    log("=== 23_bubble_point_and_return76_probe.py Started ===")

    src_ksc = DCS0513_KSC if os.path.exists(DCS0513_KSC) else ORIG_KSC
    shutil.copy2(src_ksc, WORK_KSC)
    log(f"Source case: {src_ksc}")
    log(f"Safe copy  : {WORK_KSC}")

    try:
        app = win32com.client.GetActiveObject("PetroSIM.Application.7.6")
        log("Connected (Active): PetroSIM.Application.7.6")
    except Exception:
        app = win32com.client.Dispatch("PetroSIM.Application.7.6")
        log("Connected (Dispatched): PetroSIM.Application.7.6")
    app.Visible = True

    case = app.SimulationCases.Open(WORK_KSC)
    wait_idle(case, 10.0)

    fp = case.BasisManager.FluidPackages.Item("Basis-3")
    comp_names = [fp.Components.Item(i).name for i in range(fp.Components.Count)]

    fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
    fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
    col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
    col6_fs = col6.ColumnFlowsheet

    # ============================================================
    # PART B FIRST (pure read-only probe, before ignoring C-0601)
    # ============================================================
    log("\n================ PART B: C-0601 Reboiler / Return-to-76 Probe ================")
    log("--- [B1] Operations inside C-0601 ColumnFlowsheet ---")
    tray_op = None
    reb_op = None
    for i in range(col6_fs.Operations.Count):
        op = col6_fs.Operations.Item(i)
        nm = str(safe_get(op, "Name", ""))
        tn = str(safe_get(op, "TypeName", ""))
        log(f"  Op[{i}]: Name={nm} | TypeName={tn}")
        if tn == "traysection":
            tray_op = op
        if "reboil" in tn.lower() or "reboil" in nm.lower():
            reb_op = op

    log(f"\n--- [B2] TraySection '{safe_get(tray_op, 'Name')}' Feeds & Current Stages ---")
    log(f"  NumberOfTrays={safe_get(tray_op, 'NumberOfTrays')} | NumberOfStages={safe_get(tray_op, 'NumberOfStages')}")
    try:
        fs_raw = tray_op.FeedStages
        log(f"  FeedStages raw={fs_raw} | Value={safe_get(fs_raw, 'Value')}")
    except Exception as e:
        log(f"  FeedStages read err: {e}")

    ts_feeds = safe_get(tray_op, "TraySectionFeeds")
    if ts_feeds is not None:
        for i in range(ts_feeds.Count):
            fo = ts_feeds.Item(i)
            fnm = str(safe_get(fo, "Name", ""))
            # try reading stage number properties
            f_members = list_com_members(fo, ["stage", "tray", "loc", "feed", "name"])
            stg_guess = safe_get(fo, "Stage", safe_get(fo, "StageNumber", safe_get(fo, "FeedStage", None)))
            log(f"  TraySectionFeeds[{i}]: Name='{fnm}' | stage={stg_guess} | members={f_members[:12]}")

    log("\n--- [B3] TraySection COM methods related to Feed / Draw / Return / Stage ---")
    t_members = list_com_members(tray_op, ["feed", "draw", "return", "boil", "liquid", "vapour", "vapor", "stage", "tray", "connect", "attach"])
    for m in t_members:
        log(f"  MainTS.{m}")

    if reb_op is not None:
        log(f"\n--- [B4] Reboiler '{safe_get(reb_op, 'Name')}' ({safe_get(reb_op, 'TypeName')}) COM members ---")
        r_members = list_com_members(reb_op, ["feed", "prod", "vap", "liq", "boil", "ret", "stage", "tray", "stream", "duty", "temp", "press"])
        for m in r_members:
            log(f"  Reboiler.{m}")

    log("\n--- [B5] Internal Streams in C-0601 (Boilup / Liquid to Column / To Reboiler) ---")
    try:
        for i in range(col6_fs.MaterialStreams.Count):
            ms = col6_fs.MaterialStreams.Item(i)
            nm = str(safe_get(ms, "Name", ""))
            t_c = safe_get(ms, "TemperatureValue", None)
            mf = safe_get(ms, "MassFlowValue", None)
            mf_tph = float(mf) * 3.6 if (mf is not None and float(mf) > -1000) else None
            log(f"  IntStream: {nm:28s} | T={t_c} C | MassFlow={mf_tph} t/h")
    except Exception as e:
        log(f"  IntStream err: {e}")

    # ============================================================
    # PART A: Independent Bottom Bubble-Point Sensitivity
    # ============================================================
    log("\n================ PART A: Bottom Bubble-Point Sensitivity (Point #3) ================")
    col6.IsIgnored = True
    case.Solver.CanSolve = True

    # Create a scratch unattached stream in fs_arom
    scratch_name = "__BP_TEST__"
    try:
        ms_bp = find_item_fuzzy(fs_arom.MaterialStreams, scratch_name)
    except Exception:
        ms_bp = fs_arom.MaterialStreams.Add(scratch_name)
    try:
        ms_bp.FluidPackage = fp
    except Exception:
        pass
    ms_bp.MassFlow.Value = 205.5 / 3.6

    # Check actual Script 22 composition bubble point at both P_DCS and P_KSC
    base_total = sum(BASE_BOTT_FLOWS.values())
    base_fracs = {
        "SULFOLANE": BASE_BOTT_FLOWS["SULFOLANE"] / base_total,
        "H2O": BASE_BOTT_FLOWS["H2O"] / base_total,
        "BZ_1*": BASE_BOTT_FLOWS["BZ_1*"] / base_total,
        "Tol_1*": BASE_BOTT_FLOWS["Tol_1*"] / base_total,
        "nC6_1*": BASE_BOTT_FLOWS["C6NA"] / base_total,
        "CH_1*": BASE_BOTT_FLOWS["CH_1*"] / base_total,
        "nC7_1*": BASE_BOTT_FLOWS["nC7_1*"] / base_total,
    }
    t_base_dcs = calc_bubble_point_C(ms_bp, comp_names, base_fracs, P_DCS_KPA)
    t_base_ksc = calc_bubble_point_C(ms_bp, comp_names, base_fracs, P_KSC_KPA)
    log(f"Baseline Script-22 Bott Comp @ P={P_DCS_KPA} kPa -> T_bp = {t_base_dcs:.2f} C (DCS TI06022={T_TARGET_C:.1f} C)")
    log(f"Baseline Script-22 Bott Comp @ P={P_KSC_KPA} kPa -> T_bp = {t_base_ksc:.2f} C")

    results = {"base_dcs_C": t_base_dcs, "base_ksc_C": t_base_ksc, "water_sweep": [], "c6na_sweep": [], "arom_sweep": []}

    # 1. Water mass fraction sweep (keeping BZ, Tol, C6NA, CH, nC7 fixed at Script 22 masses)
    log("\n--- [A1] Sweep H2O wt% in c0601_bott (P=221.3 kPa, HC fixed at Script 22) ---")
    for w_pct in [0.0, 0.5, 1.0, 1.5, 2.0, 2.19, 3.0]:
        hc_mass = BASE_BOTT_FLOWS["BZ_1*"] + BASE_BOTT_FLOWS["Tol_1*"] + BASE_BOTT_FLOWS["C6NA"] + BASE_BOTT_FLOWS["CH_1*"] + BASE_BOTT_FLOWS["nC7_1*"]
        w_mass = base_total * (w_pct / 100.0)
        s_mass = base_total - hc_mass - w_mass
        f_d = {
            "SULFOLANE": s_mass, "H2O": w_mass,
            "BZ_1*": BASE_BOTT_FLOWS["BZ_1*"], "Tol_1*": BASE_BOTT_FLOWS["Tol_1*"],
            "nC6_1*": BASE_BOTT_FLOWS["C6NA"], "CH_1*": BASE_BOTT_FLOWS["CH_1*"], "nC7_1*": BASE_BOTT_FLOWS["nC7_1*"],
        }
        t_bp = calc_bubble_point_C(ms_bp, comp_names, f_d, P_DCS_KPA)
        log(f"  H2O = {w_pct:4.2f} wt% ({w_mass:4.2f} t/h) -> T_bp = {t_bp:6.2f} C  (Err vs 169.1 = {t_bp - T_TARGET_C:+6.2f} C)")
        results["water_sweep"].append({"h2o_wt": w_pct, "h2o_tph": round(w_mass, 3), "T_bp_C": round(t_bp, 3)})

    # 2. C6NA+CH leakage sweep at H2O = 1.0 wt% and 2.19 wt%
    log("\n--- [A2] Sweep C6NA+CH leakage (t/h) in c0601_bott (P=221.3 kPa) ---")
    for w_pct in [1.0, 2.19]:
        w_mass = base_total * (w_pct / 100.0)
        for na_tph in [0.0, 0.5, 1.08, 2.0]:
            arom_mass = BASE_BOTT_FLOWS["BZ_1*"] + BASE_BOTT_FLOWS["Tol_1*"]
            s_mass = base_total - arom_mass - w_mass - na_tph
            f_d = {
                "SULFOLANE": s_mass, "H2O": w_mass,
                "BZ_1*": BASE_BOTT_FLOWS["BZ_1*"], "Tol_1*": BASE_BOTT_FLOWS["Tol_1*"],
                "nC6_1*": na_tph,
            }
            t_bp = calc_bubble_point_C(ms_bp, comp_names, f_d, P_DCS_KPA)
            log(f"  H2O={w_pct:4.2f}% | C6NA={na_tph:4.2f} t/h -> T_bp = {t_bp:6.2f} C  (Err vs 169.1 = {t_bp - T_TARGET_C:+6.2f} C)")
            results["c6na_sweep"].append({"h2o_wt": w_pct, "c6na_tph": na_tph, "T_bp_C": round(t_bp, 3)})

    # 3. Clean aromatic wt% sweep (BZ:Tol = 53.23:39.65 from DCS C-0602顶, ZERO C6NA)
    log("\n--- [A3] Sweep Total Aromatics (BZ+Tol) wt% with ZERO C6NA (P=221.3 kPa) ---")
    r_bz = 53.23 / (53.23 + 39.65)
    r_tol = 1.0 - r_bz
    for w_pct in [0.5, 1.0, 2.0]:
        for ar_pct in [6.0, 8.0, 10.0, 10.66, 12.0, 14.0]:
            f_d = {
                "SULFOLANE": 100.0 - w_pct - ar_pct,
                "H2O": w_pct,
                "BZ_1*": ar_pct * r_bz,
                "Tol_1*": ar_pct * r_tol,
            }
            t_bp = calc_bubble_point_C(ms_bp, comp_names, f_d, P_DCS_KPA)
            log(f"  H2O={w_pct:3.1f}% | Arom={ar_pct:5.2f}% -> T_bp = {t_bp:6.2f} C  (Err vs 169.1 = {t_bp - T_TARGET_C:+6.2f} C)")
            results["arom_sweep"].append({"h2o_wt": w_pct, "arom_wt": ar_pct, "T_bp_C": round(t_bp, 3)})

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    log(f"\nSaved: {OUT_JSON}")
    log("=== 23_bubble_point_and_return76_probe.py Completed ===")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("\n[FATAL EXCEPTION]")
        log(traceback.format_exc())
        raise
