# -*- coding: utf-8 -*-
"""
12_test_bip_resolve.py
Tests WITHOUT StartBasisChange (which deadlocks Petro-SIM):
  1. Baseline at RR=0.31, A_sb=30.30
  2. Set A_sb=150.0 (CanSolve=False), then ACTUALLY solve at RR=0.35, then back to RR=0.31
     to force C-0601 to truly re-solve and see if T1/T76/Bz change!
  3. Also test col6_fs.Reset() + col6_fs.Run() at RR=0.31, A_sb=150.0.
"""

import os
import time
import win32com.client

KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
FIXED_RR = 0.31
FIXED_BOTT_TPH = 213.3891
FIXED_BU = 0.30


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


def wait_idle(case, max_wait=15.0):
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


def read_summary(fs_arom, tray_op, idx_bz):
    t_vals = [float(t) for t in tray_op.TemperatureValue]
    st_raff = find_item_fuzzy(fs_arom.MaterialStreams, "Raffinate oil")
    mfs = st_raff.ComponentMassFractionValue
    bz = float(mfs[idx_bz]) * 100.0 if mfs else -1.0
    return t_vals[0], t_vals[75], bz


def main():
    print("=== 12_test_bip_resolve.py Started ===", flush=True)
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
    cell_sb = win32com.client.Dispatch(aij.Variables[i_s][i_b])
    orig_sb = float(cell_sb.Value)
    print(f"Original A_sb = {orig_sb}", flush=True)

    fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
    fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
    col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
    col6_fs = col6.ColumnFlowsheet
    tray_op = next(col6_fs.Operations.Item(i) for i in range(col6_fs.Operations.Count)
                   if safe_get(col6_fs.Operations.Item(i), "TypeName", "") == "traysection")

    s_solv = find_item_fuzzy(fs_arom.MaterialStreams, "TO C0601 SOLVENT")
    s_solv.Temperature.Value = 93.4039
    s_solv.Pressure.Value = 900.0
    s_solv.MassFlow.Value = 199840.0 / 3600.0
    set_stream_mass_fracs(s_solv, comp_names, {"SULFOLANE": 0.96747, "H2O": 0.03253})

    s_feed = find_item_fuzzy(fs_arom.MaterialStreams, "C6 fraction TO  C0601 FEED")
    s_feed.Temperature.Value = 104.01
    s_feed.Pressure.Value = 300.0
    s_feed.MassFlow.Value = 65989.1 / 3600.0
    set_stream_mass_fracs(s_feed, comp_names, {
        "2MP_1*": 0.585 * 0.31697, "nC6_1*": 0.585 * 0.31389, "3MP_1*": 0.585 * 0.24005,
        "22DMB_1*": 0.585 * 0.06460, "23DMB_1*": 0.585 * 0.06450,
        "MCP_1*": 0.085 * 0.92620, "CH_1*": 0.085 * 0.07380, "BZ_1*": 0.330,
    })

    sp_rr = find_item_fuzzy(col6_fs.Specifications, "Reflux Ratio")
    sp_bt = find_item_fuzzy(col6_fs.Specifications, "c0601_bott Draw Rate")
    sp_bu = find_item_fuzzy(col6_fs.Specifications, "Reboiler Boilup Ratio")
    sp_rr.Goal.Value = FIXED_RR
    sp_bu.Goal.Value = FIXED_BU
    case.Solver.CanSolve = True
    for bt in [200.0, 208.0, FIXED_BOTT_TPH]:
        sp_bt.Goal.Value = bt / 3.6
        wait_idle(case, 10.0)
        try:
            col6_fs.Run()
        except Exception:
            pass
        wait_idle(case, 12.0)

    t1, t76, bz = read_summary(fs_arom, tray_op, i_b)
    print(f"[Baseline] A_sb={cell_sb.Value:.2f}, RR=0.31 -> T1={t1:.4f}C, T76={t76:.4f}C, Bz={bz:.4f}%", flush=True)

    # Step 1: Write A_sb = 150.0, then solve at RR = 0.35, then back to RR = 0.31
    case.Solver.CanSolve = False
    cell_sb.Value = 150.0
    sp_rr.Goal.Value = 0.35
    t0 = time.time()
    case.Solver.CanSolve = True
    try:
        col6_fs.Run()
    except Exception:
        pass
    ok_a = wait_idle(case, 15.0)
    t1_a, t76_a, bz_a = read_summary(fs_arom, tray_op, i_b)
    print(f"[Step 1a] A_sb=150.0, RR=0.35 (ok={ok_a}, dt={time.time()-t0:.2f}s) -> T1={t1_a:.4f}C, T76={t76_a:.4f}C, Bz={bz_a:.4f}%", flush=True)

    sp_rr.Goal.Value = FIXED_RR
    t0 = time.time()
    try:
        col6_fs.Run()
    except Exception:
        pass
    ok_b = wait_idle(case, 15.0)
    t1_b, t76_b, bz_b = read_summary(fs_arom, tray_op, i_b)
    print(f"[Step 1b] A_sb=150.0, back to RR=0.31 (ok={ok_b}, dt={time.time()-t0:.2f}s) -> T1={t1_b:.4f}C, T76={t76_b:.4f}C, Bz={bz_b:.4f}%", flush=True)

    # Step 2: Try col6_fs.Reset() + col6_fs.Run() with A_sb=150.0
    print("\n[Step 2] Trying col6_fs.Reset() + col6_fs.Run() with A_sb=150.0...", flush=True)
    t0 = time.time()
    try:
        col6_fs.Reset()
        col6_fs.Run()
    except Exception as e:
        print(f"  Reset/Run err: {e}", flush=True)
    ok_c = wait_idle(case, 15.0)
    t1_c, t76_c, bz_c = read_summary(fs_arom, tray_op, i_b)
    print(f"[Step 2]  A_sb=150.0 after Reset (ok={ok_c}, dt={time.time()-t0:.2f}s) -> T1={t1_c:.4f}C, T76={t76_c:.4f}C, Bz={bz_c:.4f}%", flush=True)

    # Restore
    case.Solver.CanSolve = False
    cell_sb.Value = orig_sb
    case.Solver.CanSolve = True
    print(f"\nRestored A_sb = {cell_sb.Value}", flush=True)


if __name__ == "__main__":
    main()
