# -*- coding: utf-8 -*-
"""
22_c0601_dcs0513_full_baseline_v3.py
------------------------------------
Uses the EXACT proven flowsheet/stream/solver pattern from Script 19:
  - Nested flowsheet lookup: Seperation -> Aromatics extraction -> C-0601
  - Full traceback ALWAYS written to 22_report.txt on any error
  - Full 2026/5/13 17:29 DCS boundary conditions (w/ Toluene, C7NA, C5)
  - Automatic pairwise BIP check & safe analog fill (CanSolve=False, NO StartBasisChange)
  - Stepped warm-start solve on 76 stages (Feed @ 50)
  - Full tray temp audit, key-component mass balance, and outlet composition comparison
"""

import json
import math
import os
import shutil
import time
import traceback
import win32com.client

# ------------------ Paths ------------------
KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
KSC_OUT = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826_dcs0513.ksc")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "22_report.txt")
OUT_JSON = os.path.join(OUT_DIR, "22_profile.json")

# ------------------ 2026/5/13 DCS Boundary Conditions ------------------
FEED_T_C = 98.0              # TIC06004
FEED_P_KPA = 300.0           # Keep liquid before column valve
FEED_FLOW_TPH = 56.7         # FIC06007

SOLV_T_C = 94.7              # TIC06009
SOLV_P_KPA = 900.0           # Keep liquid before column valve
SOLV_FLOW_TPH = 184.2        # FIC06004

COL_P_TOP_KPA = 151.3        # PIC06003 = 0.050 MPa(g) + 101.3 kPa
COL_P_BOT_KPA = 221.3        # PI06009  = 0.120 MPa(g) + 101.3 kPa

C6_FEED_STAGE = 50
BOTT_DRAW_TPH = 205.5        # FIC06015 (c0601_bott)
REFLUX_RATIO = 9.61 / 36.00  # FIC06009 / FIQ06050 = 0.2669
BOILUP_RATIO = 0.30          # Default .ksc value (no direct DCS meter)

SOLV_WATER_FRAC = 0.03253    # Original .ksc lean solvent water (spec <= 0.02)

# 2026/5/13 DCS Feed online analyzer (mass fraction)
DCS_FEED_WT = {
    "C5": 0.006523,
    "C6NA": 0.376272,
    "C7NA": 0.229951 + 0.001022,  # lump trace C8NA (0.1022%) into C7NA
    "BZ": 0.205116,
    "TOL": 0.181120,
}

# Preserve relative C6 non-aromatic isomer split from our earlier C6 basis
C6NA_SPLIT = {
    "2MP_1*": 0.585 * 0.31697,
    "nC6_1*": 0.585 * 0.31389,
    "3MP_1*": 0.585 * 0.24005,
    "22DMB_1*": 0.585 * 0.06460,
    "23DMB_1*": 0.585 * 0.06450,
    "MCP_1*": 0.085 * 0.92620,
    "CH_1*": 0.085 * 0.07380,
}
_s = sum(C6NA_SPLIT.values())
C6NA_SPLIT = {k: v / _s for k, v in C6NA_SPLIT.items()}

# 2026/5/13 DCS Observation Targets
DCS_TRAYS = {
    1:  ("TI06010", 81.8),
    9:  ("TI06011", 94.1),
    18: ("TI06012", 94.4),
    32: ("TI06013", 105.2),
    45: ("TI06014", 106.7),
    50: ("TI06015", 111.1),
    55: ("TI06016", 115.2),
    62: ("TI06017", 116.4),
    76: ("TI06019", 130.4),
}
DCS_TBOTT_C = 169.1          # TI06022
DCS_RAFF_BZ_WT = 0.4785      # %
DCS_BOTT_HC_BZ_WT = 53.230   # %
DCS_BOTT_HC_TOL_WT = 39.650  # %


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def safe_get(obj, attr, default=None):
    try:
        return getattr(obj, attr)
    except Exception:
        return default


def valid_num(x):
    return x is not None and isinstance(x, (int, float)) and abs(x) < 1e10 and x > -30000.0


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
        time.sleep(0.2)
    return False


def main():
    if os.path.exists(OUT_REPORT):
        os.remove(OUT_REPORT)
    log("=== 22_c0601_dcs0513_full_baseline_v3.py Started ===")

    if not os.path.exists(KSC_IN):
        raise FileNotFoundError(f"Missing source case: {KSC_IN}")
    shutil.copy2(KSC_IN, KSC_OUT)
    log(f"[STEP 1] Safe working copy: {KSC_OUT}")

    log("[STEP 2] Connecting to Petro-SIM...")
    try:
        app = win32com.client.GetActiveObject("PetroSIM.Application.7.6")
        log("  Connected (Active): PetroSIM.Application.7.6")
    except Exception:
        app = win32com.client.Dispatch("PetroSIM.Application.7.6")
        log("  Connected (Dispatched): PetroSIM.Application.7.6")
    app.Visible = True

    log(f"[STEP 3] Opening case: {KSC_OUT}")
    case = app.SimulationCases.Open(KSC_OUT)
    wait_idle(case, 10.0)

    log("[STEP 4] Locating nested Flowsheet (Seperation -> Aromatics extraction -> C-0601)...")
    fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
    fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
    col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
    col6_fs = col6.ColumnFlowsheet
    tray_op = next(
        col6_fs.Operations.Item(i)
        for i in range(col6_fs.Operations.Count)
        if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection"
    )
    log(f"  Found C-0601 | NumberOfTrays={safe_get(tray_op, 'NumberOfTrays')}")

    # Disable redundant C-0601-1 if present
    try:
        dup = find_item_fuzzy(fs_arom.Operations, "C-0601-1")
        dup.IsIgnored = True
        log("  Set redundant 'C-0601-1' IsIgnored = True")
    except Exception:
        pass

    log("[STEP 5] Inspecting Basis-3 components & filling missing pairwise BIPs...")
    fp = case.BasisManager.FluidPackages.Item("Basis-3")
    pp = fp.PropertyPackage
    comp_names = [fp.Components.Item(i).name for i in range(fp.Components.Count)]
    idx_map = {n: i for i, n in enumerate(comp_names)}

    nm_solv = "SULFOLANE"
    nm_h2o = "H2O"
    nm_bz = "BZ_1*"
    nm_tol = "Tol_1*"
    nm_c7 = "nC7_1*"
    nm_c5 = "nC5_1*"
    nm_nc6 = "nC6_1*"
    nm_ch = "CH_1*"

    active_names = [nm_solv, nm_h2o, nm_bz, nm_tol, nm_c7, nm_c5, nm_ch] + list(C6NA_SPLIT.keys())
    active_names = list(dict.fromkeys(active_names))

    case.Solver.CanSolve = False
    aij_vars = pp.Aij.Variables

    def read_aij(n1, n2):
        return float(win32com.client.Dispatch(aij_vars[idx_map[n1]][idx_map[n2]]).Value)

    def write_aij(n1, n2, val):
        cell = win32com.client.Dispatch(aij_vars[idx_map[n1]][idx_map[n2]])
        cell.Value = float(val)
        return float(cell.Value)

    bz_s_ij, bz_s_ji = read_aij(nm_solv, nm_bz), read_aij(nm_bz, nm_solv)
    nc6_s_ij, nc6_s_ji = read_aij(nm_solv, nm_nc6), read_aij(nm_nc6, nm_solv)
    bz_w_ij, bz_w_ji = read_aij(nm_bz, nm_h2o), read_aij(nm_h2o, nm_bz)

    filled = []
    for a_i, n1 in enumerate(active_names):
        for n2 in active_names[a_i + 1:]:
            vij, vji = read_aij(n1, n2), read_aij(n2, n1)
            if not valid_num(vij) or not valid_num(vji):
                if {n1, n2} == {nm_solv, nm_tol}:
                    r1 = write_aij(nm_solv, nm_tol, bz_s_ij)
                    r2 = write_aij(nm_tol, nm_solv, bz_s_ji)
                    msg = f"{nm_solv}<->{nm_tol}: filled with BZ analog ({r1:.2f}, {r2:.2f})"
                elif {n1, n2} == {nm_tol, nm_h2o} and valid_num(bz_w_ij) and valid_num(bz_w_ji):
                    r1 = write_aij(nm_tol, nm_h2o, bz_w_ij)
                    r2 = write_aij(nm_h2o, nm_tol, bz_w_ji)
                    msg = f"{nm_tol}<->{nm_h2o}: filled with BZ<->H2O analog ({r1:.2f}, {r2:.2f})"
                elif nm_solv in (n1, n2):
                    other = n2 if n1 == nm_solv else n1
                    r1 = write_aij(nm_solv, other, nc6_s_ij)
                    r2 = write_aij(other, nm_solv, nc6_s_ji)
                    msg = f"{nm_solv}<->{other}: filled with nC6 analog ({r1:.2f}, {r2:.2f})"
                else:
                    r1 = write_aij(n1, n2, 0.0)
                    r2 = write_aij(n2, n1, 0.0)
                    msg = f"{n1}<->{n2}: filled with 0.0"
                filled.append(msg)
                log("  [AUTO-FILL] " + msg)
    log(f"  Total auto-filled BIP pairs: {len(filled)}")

    log("[STEP 6] Writing 2026/5/13 DCS feeds & compositions...")
    s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
    s_solv.Temperature.Value = SOLV_T_C
    s_solv.Pressure.Value = SOLV_P_KPA
    s_solv.MassFlow.Value = SOLV_FLOW_TPH / 3.6
    set_stream_mass_fracs(s_solv, comp_names, {
        nm_solv: 1.0 - SOLV_WATER_FRAC,
        nm_h2o: SOLV_WATER_FRAC,
    })

    feed_dict = {
        nm_c5: DCS_FEED_WT["C5"],
        nm_c7: DCS_FEED_WT["C7NA"],
        nm_bz: DCS_FEED_WT["BZ"],
        nm_tol: DCS_FEED_WT["TOL"],
    }
    for k, frac in C6NA_SPLIT.items():
        feed_dict[k] = DCS_FEED_WT["C6NA"] * frac

    s_feed = find_item_fuzzy(fs_arom.MaterialStreams, "C6 fraction TO  C0601 FEED")
    s_feed.Temperature.Value = FEED_T_C
    s_feed.Pressure.Value = FEED_P_KPA
    s_feed.MassFlow.Value = FEED_FLOW_TPH / 3.6
    set_stream_mass_fracs(s_feed, comp_names, feed_dict)

    log("[STEP 7] Re-enabling solver & verifying feed flash...")
    case.Solver.CanSolve = True
    wait_idle(case, 10.0)
    log(f"  Solvent VF={safe_get(s_solv, 'VapourFractionValue')} | C6Feed VF={safe_get(s_feed, 'VapourFractionValue')}")

    log("[STEP 8] Setting C6 feed @ Stage 50, column pressures, and specs...")
    try:
        ts_feeds = tray_op.TraySectionFeeds
        for fi in range(ts_feeds.Count):
            f_obj = ts_feeds.Item(fi)
            if "c6" in str(safe_get(f_obj, "Name", "")).lower():
                tray_op.SpecifyFeedLocation(f_obj, C6_FEED_STAGE - 1)
                log(f"  Moved '{safe_get(f_obj, 'Name')}' to stage {C6_FEED_STAGE}")
                break
    except Exception as e:
        log(f"  [WARN] SpecifyFeedLocation err: {e}")

    try:
        tray_op.TopStagePressure.SetValue(COL_P_TOP_KPA, "kPa")
        tray_op.BottomStagePressure.SetValue(COL_P_BOT_KPA, "kPa")
        log(f"  Set column pressure: Top={COL_P_TOP_KPA} kPa, Bot={COL_P_BOT_KPA} kPa")
    except Exception as e:
        log(f"  [WARN] Column pressure set err: {e}")

    for iter_attr in ["MaximumIterations", "MaxIterations"]:
        try:
            setattr(col6_fs, iter_attr, 40)
            break
        except Exception:
            pass

    specs = col6_fs.Specifications
    for i in range(specs.Count):
        specs.Item(i).IsActive = False
    sp_rr = find_item_fuzzy(specs, "Reflux Ratio")
    sp_bt = find_item_fuzzy(specs, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(specs, "Reboiler Boilup Ratio")
    sp_rr.IsActive = True
    sp_bt.IsActive = True
    sp_bu.IsActive = True
    sp_rr.GoalValue = REFLUX_RATIO
    sp_bu.GoalValue = BOILUP_RATIO

    log("[STEP 9] Running stepped warm-start to 2026/5/13 DCS bott draw...")
    for b_tph in [190.0, 198.0, BOTT_DRAW_TPH]:
        t0 = time.time()
        sp_bt.GoalValue = b_tph / 3.6
        col6_fs.Reset()
        col6_fs.Run()
        wait_idle(case, 20.0)
        dt = time.time() - t0
        ok = bool(safe_get(col6_fs, "CfsConverged", False))
        st = tray_op.SeparationStages
        t1 = float(st.Item(0).TemperatureValue)
        t76 = float(st.Item(st.Count - 1).TemperatureValue)
        log(f"  bott={b_tph:6.2f} t/h | converged={ok} | T1={t1:.2f}C | T76={t76:.2f}C | dt={dt:.2f}s")

    # Read full profile & streams
    st = tray_op.SeparationStages
    t_prof = [round(float(st.Item(i).TemperatureValue), 4) for i in range(st.Count)]
    p_prof = [round(float(st.Item(i).PressureValue), 4) for i in range(st.Count)]

    def stream_info(sname):
        try:
            ms = find_item_fuzzy(fs_arom.MaterialStreams, sname)
        except Exception:
            return None
        mf_kgs = safe_get(ms, "MassFlowValue", None)
        mf_tph = float(mf_kgs) * 3.6 if valid_num(mf_kgs) else None
        vals = safe_get(ms, "ComponentMassFractionValue", None)
        comp_dict = {}
        if vals is not None:
            for i, v in enumerate(vals):
                if v is not None and float(v) > 1e-6:
                    comp_dict[comp_names[i]] = float(v)
        tv = safe_get(ms, "TemperatureValue", None)
        pv = safe_get(ms, "PressureValue", None)
        return {
            "name": str(safe_get(ms, "Name", sname)).strip(),
            "T_C": float(tv) if valid_num(tv) else None,
            "P_kPa": float(pv) if valid_num(pv) else None,
            "MassFlow_tph": mf_tph,
            "mass_fracs": comp_dict,
        }

    info_feed = stream_info("C6 fraction TO  C0601 FEED")
    info_solv = stream_info("TO C0601 SOLVENT")
    info_raff = stream_info("Raffinate oil")
    info_bott = stream_info("c0601_bott")
    info_wat = stream_info("wate to c0604")

    log("\n================ Temperature Profile vs 2026/5/13 DCS ================")
    log("Tray | DCS Tag | DCS (C) | Sim (C) | Err (Sim-DCS)")
    sq = []
    for tray, (tag, tdcs) in sorted(DCS_TRAYS.items()):
        tsim = t_prof[tray - 1]
        err = tsim - tdcs
        sq.append(err * err)
        log(f" {tray:3d} | {tag:7s} |  {tdcs:6.2f} |  {tsim:6.2f} |  {err:+6.2f}")
    rmse9 = math.sqrt(sum(sq) / len(sq))
    tbott = info_bott["T_C"] if info_bott and info_bott["T_C"] is not None else -32767.0
    err_b = tbott - DCS_TBOTT_C
    rmse10 = math.sqrt((sum(sq) + err_b * err_b) / (len(sq) + 1))
    log(f"Bott Outlet (TI06022): DCS={DCS_TBOTT_C:.2f} C | Sim={tbott:.2f} C | Err={err_b:+.2f} C")
    log(f"--> RMSE_9 (trays 1..76) = {rmse9:.2f} C | RMSE_10 (+TI06022) = {rmse10:.2f} C")

    def grp_flow(info, keys):
        if info is None or info["MassFlow_tph"] is None:
            return 0.0
        return info["MassFlow_tph"] * sum(info["mass_fracs"].get(k, 0.0) for k in keys)

    groups = [
        ("苯 (BZ_1*)", [nm_bz]),
        ("甲苯 (Tol_1*)", [nm_tol]),
        ("环己烷 (CH_1*)", [nm_ch]),
        ("C6 非芳合计", list(C6NA_SPLIT.keys())),
        ("C7 非芳 (nC7_1*)", [nm_c7]),
        ("C5 (nC5_1*)", [nm_c5]),
        ("水 (H2O)", [nm_h2o]),
        ("环丁砜 (SULFOLANE)", [nm_solv]),
    ]
    log("\n================ Key Component Mass Balance (t/h) ================")
    log(f"{'组分':18s} | {'进料In':>8s} | {'抽余油':>8s} | {'塔底抽出':>8s} | {'废水':>7s} | {'差值(出-进)':>10s}")
    for gname, gkeys in groups:
        g_in = grp_flow(info_feed, gkeys) + grp_flow(info_solv, gkeys)
        g_rf = grp_flow(info_raff, gkeys)
        g_bt = grp_flow(info_bott, gkeys)
        g_wt = grp_flow(info_wat, gkeys)
        diff = (g_rf + g_bt + g_wt) - g_in
        log(f"{gname:18s} | {g_in:8.3f} | {g_rf:8.3f} | {g_bt:8.3f} | {g_wt:7.3f} | {diff:+10.4f}")

    raff_bz = info_raff["mass_fracs"].get(nm_bz, 0.0) * 100.0 if info_raff else -1.0
    bott_hc_total = 0.0
    bott_bz_tph = grp_flow(info_bott, [nm_bz])
    bott_tol_tph = grp_flow(info_bott, [nm_tol])
    if info_bott and info_bott["MassFlow_tph"] is not None:
        non_solv_h2o = sum(
            v for k, v in info_bott["mass_fracs"].items()
            if k not in (nm_solv, nm_h2o)
        )
        bott_hc_total = info_bott["MassFlow_tph"] * non_solv_h2o
    bott_hc_bz = (bott_bz_tph / bott_hc_total * 100.0) if bott_hc_total > 1e-6 else 0.0
    bott_hc_tol = (bott_tol_tph / bott_hc_total * 100.0) if bott_hc_total > 1e-6 else 0.0

    log("\n================ Outlet Composition vs 2026/5/13 DCS ================")
    log(f"  Raffinate Oil Flow  : Sim={info_raff['MassFlow_tph']:.2f} t/h | DCS FIQ06050=36.00 t/h")
    log(f"  Raffinate Benzene   : Sim={raff_bz:.4f} wt% | DCS={DCS_RAFF_BZ_WT:.4f} wt%")
    log(f"  Bott HC Extract Flow: Sim={bott_hc_total:.2f} t/h | DCS FIC06019=21.80 t/h")
    log(f"  Bott HC Benzene     : Sim={bott_hc_bz:.2f} wt% | DCS C-0602顶={DCS_BOTT_HC_BZ_WT:.2f} wt%")
    log(f"  Bott HC Toluene     : Sim={bott_hc_tol:.2f} wt% | DCS C-0602顶={DCS_BOTT_HC_TOL_WT:.2f} wt%")

    out_data = {
        "tag": "2026/5/13 DCS Full Baseline v3 (76 stages, Feed=50, w/ Toluene & C7NA)",
        "T_profile_C": t_prof,
        "P_profile_kPa": p_prof,
        "RMSE_9": round(rmse9, 4),
        "RMSE_10": round(rmse10, 4),
        "filled_bips": filled,
        "streams": {
            "feed": info_feed,
            "solvent": info_solv,
            "raffinate": info_raff,
            "bottom": info_bott,
            "water": info_wat,
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out_data, f, indent=2, ensure_ascii=False)
    case.SaveAs(KSC_OUT)
    log(f"\nSaved: {OUT_JSON}")
    log(f"Saved: {KSC_OUT}")
    log("=== 22_c0601_dcs0513_full_baseline_v3.py Completed ===")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("\n[FATAL EXCEPTION]")
        log(traceback.format_exc())
        raise
