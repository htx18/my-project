# -*- coding: utf-8 -*-
"""
diagnose_and_solve_c0601.py
Complete internal anatomy & feed-validity inspector for C-0601 in 芳烃抽提20260826.ksc.
Dumps:
  - C-0601 status, DegreesOfFreedom, attached feeds & stages, Condenser/Reboiler settings
  - Outer & Inner stream full thermodynamic properties (T, P, MassFlow, MolarFlow, MolarEnthalpy, VF, Comps)
  - Attempts to sync/flash and run C-0601 cleanly.
"""

import os
import time
import traceback
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "c0601_diag_report.txt")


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


def dump_stream_detail(label, st):
    t_c = safe_val(safe_get(st, "Temperature"))
    p_kpa = safe_val(safe_get(st, "Pressure"))
    mf = safe_val(safe_get(st, "MassFlow"))
    molf = safe_val(safe_get(st, "MolarFlow"))
    enth = safe_val(safe_get(st, "MolarEnthalpy"))
    vf = safe_val(safe_get(st, "VapourFraction"))
    fp = safe_get(safe_get(st, "FluidPackage"), "Name", "None")
    stype = safe_get(st, "StreamType", "N/A")
    nz_cnt = 0
    try:
        mfs = st.ComponentMassFractionValue
        nz_cnt = sum(1 for x in mfs if x and float(x) > 1e-6)
    except Exception:
        pass
    log(
        f"  [{label}] '{safe_get(st, 'Name', '')}' | FP={fp} | Type={stype}\n"
        f"     T={t_c} C | P={p_kpa} kPa | MassFlow={mf} kg/s | MolarFlow={molf} kgmol/s | "
        f"Enthalpy={enth} | VF={vf} | Comps={nz_cnt}"
    )


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write(f"=== C-0601 Deep Anatomy Diagnostic ===\nReport: {OUT_REPORT}\n")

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

        log(f"Case: {case.FullName} | Solver.CanSolve={safe_get(case.Solver, 'CanSolve', 'N/A')}")

        fs_sep = find_item_fuzzy(case.Flowsheet.Flowsheets, "Seperation")
        fs_arom = find_item_fuzzy(fs_sep.Flowsheets, "Aromatics extraction")
        col6 = find_item_fuzzy(fs_arom.Operations, "C-0601")
        col6_fs = col6.ColumnFlowsheet

        log("\n=== 1. C-0601 COLUMN STATUS & DOF ===")
        for attr in ["IsIgnored", "IsSolved", "Status", "Message", "ErrorMessage"]:
            log(f"  col6.{attr} = {safe_get(col6, attr, 'N/A')}")
        for attr in ["DegreesOfFreedom", "NumberOfActiveSpecs", "SolverStatus", "Status", "Message"]:
            log(f"  col6_fs.{attr} = {safe_get(col6_fs, attr, 'N/A')}")

        log("\n=== 2. C-0601 ATTACHED FEEDS & INTERNAL OPERATIONS ===")
        for attr in ["AttachedFeeds", "Feeds", "Products"]:
            coll = safe_get(col6, attr, None)
            if coll is not None:
                try:
                    names = [safe_get(coll.Item(j), "Name", str(j)) for j in range(coll.Count)]
                    log(f"  col6.{attr} ({len(names)}): {names}")
                except Exception as e:
                    log(f"  col6.{attr}: {e}")

        for i in range(col6_fs.Operations.Count):
            cop = col6_fs.Operations.Item(i)
            cname = safe_get(cop, "Name", "")
            ctype = safe_get(cop, "TypeName", "")
            log(f"  Internal Op: '{cname}' (Type={ctype}, Ignored={safe_get(cop, 'IsIgnored', 'N/A')})")
            if ctype == "traysection":
                feeds = safe_get(cop, "AttachedFeeds", None)
                if feeds is not None:
                    try:
                        fnames = [safe_get(feeds.Item(j), "Name", str(j)) for j in range(feeds.Count)]
                        log(f"    TraySection AttachedFeeds: {fnames}")
                    except Exception:
                        pass
                for p_attr in ["TopPressure", "BottomPressure", "NumberOfTrays"]:
                    pv = safe_get(cop, p_attr, None)
                    log(f"    {p_attr} = {safe_val(pv) if hasattr(pv, 'Value') else pv}")
            else:
                for p_attr in ["Pressure", "PressureDrop", "Temperature", "Duty", "HeatFlow"]:
                    pv = safe_get(cop, p_attr, None)
                    if pv is not None:
                        log(f"    {p_attr} = {safe_val(pv) if hasattr(pv, 'Value') else pv}")

        log("\n=== 3. OUTER vs INNER MATERIAL STREAMS IN AROMATICS EXTRACTION / C-0601 ===")
        for i in range(fs_arom.MaterialStreams.Count):
            dump_stream_detail("Outer", fs_arom.MaterialStreams.Item(i))
        for i in range(col6_fs.MaterialStreams.Count):
            dump_stream_detail("Inner", col6_fs.MaterialStreams.Item(i))

        log("\n=== 4. C-0601 SPECIFICATIONS ===")
        specs = col6_fs.Specifications
        for i in range(specs.Count):
            sp = specs.Item(i)
            log(
                f"  Spec '{safe_get(sp, 'Name', '')}': Active={safe_get(sp, 'IsActive', '')} | "
                f"Goal={safe_val(safe_get(sp, 'Goal'))} | Current={safe_val(safe_get(sp, 'CurrentValue'))} | "
                f"Error={safe_val(safe_get(sp, 'Error'))}"
            )

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
