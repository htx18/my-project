"""
20_c0601_dcs0513_full_baseline.py
---------------------------------
Purpose:
  1. Probe Basis-3 component indices for C5/C6/C7/C8/BZ/Tol/H2O/SULFOLANE.
  2. Print UNIQUAC BIPs (Aij, Aji) with SULFOLANE and clearly report any
     missing (-32767.0) pairs. Fill missing pairs safely (CanSolve=False ->
     Dispatch(cell).Value -> CanSolve=True, NO StartBasisChange!) using
     chemically analogous initial guesses so the column can run.
  3. Apply FULL 2026/5/13 17:29 DCS boundary conditions (flows, pressures,
     temperatures, reflux ratio, and complete feed composition INCLUDING
     C5, C6NA, C7NA, Benzene, and Toluene).
  4. Solve C-0601 (76 stages, C6 feed @ stage 50) with stepped warm-start.
  5. Audit key-component MASS BALANCE (Benzene, Toluene, Cyclohexane, C6NA,
     C7NA, H2O, SULFOLANE), compare full tray temps vs 2026/5/13 DCS, and
     compare Raffinate & Bottom-hydrocarbon compositions vs DCS analyzers.
  6. Save report (20_report.txt), profile JSON (20_profile.json), and a
     safe copy of the case (芳烃抽提20260826_dcs0513.ksc).
"""

import json
import math
import shutil
import sys
import time
from pathlib import Path

import win32com.client
from win32com.client import Dispatch

# ------------------ Paths ------------------
ORIG_KSC = Path(r"C:\Users\Administrator\Desktop\芳烃抽提20260826.ksc")
WORK_KSC = Path(r"C:\Users\Administrator\Desktop\芳烃抽提20260826_dcs0513.ksc")
REPORT_TXT = Path(r"C:\Users\Administrator\20_report.txt")
PROFILE_JSON = Path(r"C:\Users\Administrator\20_profile.json")

# ------------------ 2026/5/13 DCS Boundary Conditions ------------------
FEED_T_C = 98.0              # TIC06004
FEED_P_KPA = 300.0           # Keep liquid before column valve
FEED_FLOW_TPH = 56.7         # FIC06007

SOLV_T_C = 94.7              # TIC06009
SOLV_P_KPA = 900.0           # Keep liquid before column valve
SOLV_FLOW_TPH = 184.2        # FIC06004

COL_P_TOP_KPA = 151.3        # PIC06003 = 0.050 MPa(g) + 101.3 kPa
COL_P_BOT_KPA = 221.3        # PI06009  = 0.120 MPa(g) + 101.3 kPa

BOTT_DRAW_TPH = 205.5        # FIC06015 (c0601_bott)
REFLUX_RATIO = 9.61 / 36.00  # FIC06009 / FIQ06050 = 0.2669
BOILUP_RATIO = 0.30          # Default .ksc value (no direct DCS meter)

SOLV_WATER_FRAC = 0.0325     # Original .ksc lean solvent water (spec <= 0.02)

# 2026/5/13 DCS Feed online analyzer (mass fraction, wt% / 100)
DCS_FEED_WT = {
    "C5": 0.006523,
    "C6NA": 0.376272,
    "C7NA": 0.229951 + 0.001022,  # lump trace C8NA (0.1022%) into C7NA
    "BZ": 0.205116,
    "TOL": 0.181120,
}

# Distribute C6NA using the same relative isomer split from our earlier C6 basis
C6NA_SPLIT = {
    "22DMB_1*": 0.041 / 0.67,
    "23DMB_1*": 0.041 / 0.67,
    "2MP_1*": 0.201 / 0.67,
    "3MP_1*": 0.152 / 0.67,
    "nC6_1*": 0.199 / 0.67,
    "MCP_1*": 0.085 / 0.67,  # Note: normalized below
    "CH_1*": 0.055 / 0.67,
}
# Normalize C6NA_SPLIT strictly to 1.0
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
    76: ("TI06019", 130.4),  # vapor above sump; TI06018 collector = 124.8 C
}
DCS_TBOTT_C = 169.1          # TI06022 (TI06021=166.3, TI06024=168.3)
DCS_RAFF_BZ_WT = 0.4785      # %
DCS_BOTT_HC_BZ_WT = 53.230   # % (C-0602 overhead extract)
DCS_BOTT_HC_TOL_WT = 39.650  # % (C-0602 overhead extract)


class Logger:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")

    def log(self, msg=""):
        print(msg, flush=True)
        self.f.write(msg + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def valid_num(x):
    return x is not None and isinstance(x, (int, float)) and abs(x) < 1e10 and x > -30000.0


def find_comp_idx(comp_names, candidates):
    for cand in candidates:
        for i, nm in enumerate(comp_names):
            if nm.strip().lower() == cand.lower():
                return i, nm
    return None, None


def connect_petrosim(log):
    try:
        app = win32com.client.GetActiveObject("PetroSIM.Application.7.6")
        log("Connected (Active): PetroSIM.Application.7.6")
        return app
    except Exception:
        app = win32com.client.Dispatch("PetroSIM.Application.7.6")
        log("Connected (Dispatched): PetroSIM.Application.7.6")
        return app


def get_child_case(app, case_path, log):
    app.Visible = True
    case = app.SimulationCases.Open(str(case_path))
    return case


def get_obj_by_name(coll, target_name):
    t = target_name.strip().lower()
    for i in range(coll.Count):
        o = coll.Item(i)
        if str(o.name).strip().lower() == t:
            return o
    # substring fallback
    for i in range(coll.Count):
        o = coll.Item(i)
        if t in str(o.name).strip().lower():
            return o
    return None


def main():
    L = Logger(REPORT_TXT)
    L.log("=== 20_c0601_dcs0513_full_baseline.py Started ===")
    if not ORIG_KSC.exists():
        raise FileNotFoundError(f"Missing source case: {ORIG_KSC}")
    shutil.copy2(ORIG_KSC, WORK_KSC)
    L.log(f"Working copy: {WORK_KSC}")

    app = connect_petrosim(L.log)
    case = get_child_case(app, WORK_KSC, L.log)
    solver = case.Solver
    fs = case.Flowsheet

    # 1. Inspect Basis-3 components & BIPs
    fp = case.BasisManager.FluidPackages.Item("Basis-3")
    pp = fp.PropertyPackage
    comp_names = [fp.Components.Item(i).name for i in range(fp.Components.Count)]
    L.log(f"Basis-3 total components: {len(comp_names)}")

    # Print any C5/C7/C8/Tol/Sulfolane related components
    c_hits = []
    for i, nm in enumerate(comp_names):
        low = nm.lower()
        if any(k in low for k in ["c5", "c6", "c7", "tol", "bz", "mch", "mcp", "ch_1", "sulf", "h2o", "2mp", "3mp", "22dmb", "23dmb"]):
            c_hits.append((i, nm))
    L.log(f"Candidate component indices ({len(c_hits)}):")
    L.log("  " + ", ".join(f"{nm}:{i}" for i, nm in c_hits))

    idx_solv, nm_solv = find_comp_idx(comp_names, ["SULFOLANE"])
    idx_h2o, nm_h2o = find_comp_idx(comp_names, ["H2O", "Water"])
    idx_bz, nm_bz = find_comp_idx(comp_names, ["BZ_1*", "Benzene"])
    idx_tol, nm_tol = find_comp_idx(comp_names, ["Tol_1*", "Toluene", "TOL"])
    idx_c7, nm_c7 = find_comp_idx(comp_names, ["nC7_1*", "n-Heptane", "nC7"])
    idx_c5, nm_c5 = find_comp_idx(comp_names, ["nC5_1*", "n-Pentane", "nC5"])
    idx_nc6, nm_nc6 = find_comp_idx(comp_names, ["nC6_1*"])
    idx_ch, nm_ch = find_comp_idx(comp_names, ["CH_1*"])

    L.log(f"Resolved key indices: SOLV={nm_solv}({idx_solv}), H2O={nm_h2o}({idx_h2o}), "
          f"BZ={nm_bz}({idx_bz}), TOL={nm_tol}({idx_tol}), C7={nm_c7}({idx_c7}), C5={nm_c5}({idx_c5}), "
          f"nC6={nm_nc6}({idx_nc6}), CH={nm_ch}({idx_ch})")

    c6_idx_map = {}
    for k in C6NA_SPLIT:
        ii, nn = find_comp_idx(comp_names, [k])
        if ii is None:
            raise RuntimeError(f"Component {k} not found in Basis-3!")
        c6_idx_map[k] = ii

    # Probe & fill missing BIPs with SULFOLANE (NO StartBasisChange!)
    aij = pp.Aij
    aij_vars = aij.Variables

    def read_aij(i, j):
        return float(Dispatch(aij_vars[i][j]).Value)

    def write_aij(i, j, val):
        cell = Dispatch(aij_vars[i][j])
        cell.Value = float(val)
        return float(cell.Value)

    check_list = [
        ("BZ", idx_bz, nm_bz),
        ("TOL", idx_tol, nm_tol),
        ("C7", idx_c7, nm_c7),
        ("C5", idx_c5, nm_c5),
        ("nC6", idx_nc6, nm_nc6),
        ("CH", idx_ch, nm_ch),
        ("H2O", idx_h2o, nm_h2o),
    ]
    L.log("\n--- UNIQUAC Aij with SULFOLANE (Before Fill) ---")
    bips = {}
    for tag, idx, nm in check_list:
        if idx is None:
            continue
        v_ij = read_aij(idx_solv, idx)
        v_ji = read_aij(idx, idx_solv)
        bips[tag] = (v_ij, v_ji)
        L.log(f"  SULFOLANE <-> {nm:10s}: Aij={v_ij:10.3f}, Aji={v_ji:10.3f}")

    # Fill missing pairs using safe chemical-analog initial guesses
    # (TOL <- BZ, C7/C5 <- nC6) — clearly flagged in log!
    solver.CanSolve = False
    filled = []
    if idx_tol is not None:
        v_ij, v_ji = bips["TOL"]
        if not valid_num(v_ij) or not valid_num(v_ji):
            ref_ij, ref_ji = bips["BZ"]
            r1 = write_aij(idx_solv, idx_tol, ref_ij)
            r2 = write_aij(idx_tol, idx_solv, ref_ji)
            filled.append(f"SULFOLANE<->{nm_tol}: filled with BZ analog ({r1:.2f}, {r2:.2f})")
    for tag, idx, nm in [("C7", idx_c7, nm_c7), ("C5", idx_c5, nm_c5)]:
        if idx is not None:
            v_ij, v_ji = bips[tag]
            if not valid_num(v_ij) or not valid_num(v_ji):
                ref_ij, ref_ji = bips["nC6"]
                r1 = write_aij(idx_solv, idx, ref_ij)
                r2 = write_aij(idx, idx_solv, ref_ji)
                filled.append(f"SULFOLANE<->{nm}: filled with nC6 analog ({r1:.2f}, {r2:.2f})")

    if filled:
        L.log("\n[BIP AUTO-FILL NOTICE] Missing pairs initialized with analogs:")
        for msg in filled:
            L.log("  " + msg)
    else:
        L.log("\nAll checked SULFOLANE BIP pairs were already populated.")

    # 2. Build 100-component vectors
    solv_vec = [0.0] * len(comp_names)
    solv_vec[idx_solv] = 1.0 - SOLV_WATER_FRAC
    solv_vec[idx_h2o] = SOLV_WATER_FRAC

    feed_vec = [0.0] * len(comp_names)
    feed_vec[idx_c5] = DCS_FEED_WT["C5"]
    feed_vec[idx_c7] = DCS_FEED_WT["C7NA"]
    feed_vec[idx_bz] = DCS_FEED_WT["BZ"]
    feed_vec[idx_tol] = DCS_FEED_WT["TOL"]
    for k, frac in C6NA_SPLIT.items():
        feed_vec[c6_idx_map[k]] = DCS_FEED_WT["C6NA"] * frac
    fsum = sum(feed_vec)
    feed_vec = [x / fsum for x in feed_vec]
    L.log(f"\nFeed vector sum={sum(feed_vec):.6f} | Solv vector sum={sum(solv_vec):.6f}")

    # Disable redundant C-0601-1 if present
    dup = get_obj_by_name(fs.Operations, "C-0601-1")
    if dup is not None:
        dup.IsIgnored = True
        L.log("Set redundant 'C-0601-1' IsIgnored = True")

    col = get_obj_by_name(fs.Operations, "C-0601")
    s_solv = get_obj_by_name(fs.MaterialStreams, "TO C0601 SOLVENT")
    s_feed = get_obj_by_name(fs.MaterialStreams, "C6 fraction TO  C0601 FEED")

    # Temporarily ignore column while flashing feeds
    col.IsIgnored = True
    s_solv.ComponentMassFraction.SetValues(tuple(solv_vec), "")
    s_solv.Temperature.SetValue(SOLV_T_C, "C")
    s_solv.Pressure.SetValue(SOLV_P_KPA, "kPa")
    s_solv.MassFlow.SetValue(SOLV_FLOW_TPH * 1000.0 / 3600.0, "kg/s")

    s_feed.ComponentMassFraction.SetValues(tuple(feed_vec), "")
    s_feed.Temperature.SetValue(FEED_T_C, "C")
    s_feed.Pressure.SetValue(FEED_P_KPA, "kPa")
    s_feed.MassFlow.SetValue(FEED_FLOW_TPH * 1000.0 / 3600.0, "kg/s")

    solver.CanSolve = True
    L.log(f"Feed flash VF: Solvent={s_solv.VapourFractionValue}, C6Feed={s_feed.VapourFractionValue}")
    col.IsIgnored = False

    # 3. Configure C-0601 specs & pressures & feed stage 50
    cf = col.ColumnFlowsheet
    tray_op = cf.Operations.Item("Main TS")
    # Move C6 feed to stage 50 (0-based arg=49)
    try:
        for i in range(tray_op.TraySectionFeeds.Count):
            fo = tray_op.TraySectionFeeds.Item(i)
            if "c6" in str(fo.name).lower() or "feed" in str(fo.name).lower():
                tray_op.SpecifyFeedLocation(fo, 49)
                L.log(f"Moved '{fo.name}' to stage 50 (arg=49)")
                break
    except Exception as e:
        L.log(f"[WARN] Feed stage move skipped: {e}")

    # Set column top/bottom pressure
    try:
        tray_op.TopStagePressure.SetValue(COL_P_TOP_KPA, "kPa")
        tray_op.BottomStagePressure.SetValue(COL_P_BOT_KPA, "kPa")
        L.log(f"Set column pressure: Top={COL_P_TOP_KPA} kPa, Bot={COL_P_BOT_KPA} kPa")
    except Exception as e:
        L.log(f"[WARN] Column pressure set err: {e}")

    # Activate Specs: Reflux Ratio (row 1), Bott Draw Rate (row 9), Boilup Ratio (row 11)
    specs = cf.Specifications
    sp_rr = specs.Item("Reflux Ratio")
    sp_bott = specs.Item("c0601_bott Draw Rate")
    sp_bu = specs.Item("Reboiler Boilup Ratio")

    for i in range(specs.Count):
        sp = specs.Item(i)
        sp.IsActive = False
    sp_rr.IsActive = True
    sp_bott.IsActive = True
    sp_bu.IsActive = True

    sp_rr.GoalValue = REFLUX_RATIO
    sp_bu.GoalValue = BOILUP_RATIO

    # Stepped warm-start on c0601_bott draw rate
    L.log("\n--- Stepped Warm-Start to 2026/5/13 DCS Bott Draw ---")
    # Note: c0601_bott Draw Rate internal units are kg/s
    for b_tph in [192.0, 199.0, BOTT_DRAW_TPH]:
        t0 = time.time()
        sp_bott.GoalValue = b_tph * 1000.0 / 3600.0
        cf.Reset()
        cf.Run()
        dt = time.time() - t0
        ok = bool(cf.CfsConverged)
        st = tray_op.SeparationStages
        t1 = float(st.Item(0).TemperatureValue)
        t76 = float(st.Item(st.Count - 1).TemperatureValue)
        L.log(f"  bott={b_tph:6.2f} t/h | converged={ok} | T1={t1:.2f}C | T76={t76:.2f}C | dt={dt:.2f}s")

    # 4. Read profiles & outlet streams
    st = tray_op.SeparationStages
    n_stg = st.Count
    t_prof = [round(float(st.Item(i).TemperatureValue), 4) for i in range(n_stg)]
    p_prof = [round(float(st.Item(i).PressureValue), 4) for i in range(n_stg)]

    s_raff = get_obj_by_name(fs.MaterialStreams, "Raffinate oil")
    s_bott = get_obj_by_name(fs.MaterialStreams, "c0601_bott")
    s_wat = get_obj_by_name(fs.MaterialStreams, "wate to c0604")

    def stream_info(ms):
        if ms is None:
            return None
        mf_kgs = ms.MassFlowValue
        mf_tph = mf_kgs * 3.6 if valid_num(mf_kgs) else None
        vals = ms.ComponentMassFractionValue
        comp_dict = {}
        if vals is not None:
            for i, v in enumerate(vals):
                if v is not None and float(v) > 1e-6:
                    comp_dict[comp_names[i]] = float(v)
        return {
            "name": str(ms.name).strip(),
            "T_C": float(ms.TemperatureValue) if valid_num(ms.TemperatureValue) else None,
            "P_kPa": float(ms.PressureValue) if valid_num(ms.PressureValue) else None,
            "MassFlow_tph": mf_tph,
            "mass_fracs": comp_dict,
        }

    info_feed = stream_info(s_feed)
    info_solv = stream_info(s_solv)
    info_raff = stream_info(s_raff)
    info_bott = stream_info(s_bott)
    info_wat = stream_info(s_wat)

    # 5. Print temperature comparison vs 2026/5/13 DCS
    L.log("\n================ Temperature Profile vs 2026/5/13 DCS ================")
    L.log("Tray | DCS Tag | DCS (C) | Sim (C) | Err (Sim-DCS)")
    sq = []
    for tray, (tag, tdcs) in sorted(DCS_TRAYS.items()):
        tsim = t_prof[tray - 1]
        err = tsim - tdcs
        sq.append(err * err)
        L.log(f" {tray:3d} | {tag:7s} |  {tdcs:6.2f} |  {tsim:6.2f} |  {err:+6.2f}")
    rmse9 = math.sqrt(sum(sq) / len(sq))
    tbott = info_bott["T_C"] if info_bott and info_bott["T_C"] is not None else -32767.0
    err_b = tbott - DCS_TBOTT_C
    rmse10 = math.sqrt((sum(sq) + err_b * err_b) / (len(sq) + 1))
    L.log(f"Bott Outlet (TI06022): DCS={DCS_TBOTT_C:.2f} C | Sim={tbott:.2f} C | Err={err_b:+.2f} C")
    L.log(f"--> RMSE_9 (trays 1..76) = {rmse9:.2f} C | RMSE_10 (+TI06022) = {rmse10:.2f} C")

    # 6. Key-component MASS BALANCE audit
    def grp_flow(info, keys):
        if info is None or info["MassFlow_tph"] is None:
            return 0.0
        tot = info["MassFlow_tph"]
        return tot * sum(info["mass_fracs"].get(k, 0.0) for k in keys)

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
    L.log("\n================ Key Component Mass Balance (t/h) ================")
    L.log(f"{'组分':18s} | {'进料In':>8s} | {'抽余油':>8s} | {'塔底抽出':>8s} | {'废水':>7s} | {'差值(出-进)':>10s}")
    for gname, gkeys in groups:
        g_in = grp_flow(info_feed, gkeys) + grp_flow(info_solv, gkeys)
        g_rf = grp_flow(info_raff, gkeys)
        g_bt = grp_flow(info_bott, gkeys)
        g_wt = grp_flow(info_wat, gkeys)
        diff = (g_rf + g_bt + g_wt) - g_in
        L.log(f"{gname:18s} | {g_in:8.3f} | {g_rf:8.3f} | {g_bt:8.3f} | {g_wt:7.3f} | {diff:+10.4f}")

    # 7. Compare key outlet compositions vs DCS online analyzers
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

    L.log("\n================ Outlet Composition vs 2026/5/13 DCS ================")
    L.log(f"  Raffinate Oil Flow  : Sim={info_raff['MassFlow_tph']:.2f} t/h | DCS FIQ06050=36.00 t/h")
    L.log(f"  Raffinate Benzene   : Sim={raff_bz:.4f} wt% | DCS={DCS_RAFF_BZ_WT:.4f} wt%")
    L.log(f"  Bott HC Extract Flow: Sim={bott_hc_total:.2f} t/h | DCS FIC06019=21.80 t/h")
    L.log(f"  Bott HC Benzene     : Sim={bott_hc_bz:.2f} wt% | DCS C-0602顶={DCS_BOTT_HC_BZ_WT:.2f} wt%")
    L.log(f"  Bott HC Toluene     : Sim={bott_hc_tol:.2f} wt% | DCS C-0602顶={DCS_BOTT_HC_TOL_WT:.2f} wt%")

    out_data = {
        "tag": "2026/5/13 DCS Full Baseline (76 stages, Feed=50, w/ Toluene & C7NA)",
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
    PROFILE_JSON.write_text(json.dumps(out_data, indent=2, ensure_ascii=False), encoding="utf-8")
    case.SaveAs(str(WORK_KSC))
    L.log(f"\nSaved: {PROFILE_JSON}")
    L.log(f"Saved: {WORK_KSC}")
    L.log("=== 20_c0601_dcs0513_full_baseline.py Completed ===")
    L.close()


if __name__ == "__main__":
    main()
