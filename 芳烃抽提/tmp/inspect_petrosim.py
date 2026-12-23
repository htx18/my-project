# -*- coding: utf-8 -*-
"""
inspect_petrosim.py
Stage-1 Full Inspector for Petro-SIM (COM Automation via pywin32).
Run this once inside the remote VM where Petro-SIM is open (or with 芳烃抽提20260826.ksc on Desktop).
Outputs a complete UTF-8 report: petrosim_inspect_report.txt
"""

import os
import sys
import traceback
import winreg
import win32com.client


KSC_FILENAME = "芳烃抽提20260826.ksc"
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "petrosim_inspect_report.txt")


def find_petrosim_progids():
    """Scan HKCR for PetroSIM / HYSYS COM ProgIDs for diagnostics."""
    found = []
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "") as root:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(root, i)
                    low = name.lower()
                    if "petrosim" in low or "kbc." in low:
                        found.append(name)
                    i += 1
                except OSError:
                    break
    except Exception:
        pass
    return sorted(set(found))


def connect_petrosim():
    """Attach to running Petro-SIM instance or launch via COM."""
    candidates = [
        "PetroSIM.Application",
        "PetroSIM.Application.7",
        "PetroSIM.Application.7.6",
        "HYSYS.Application",
    ]
    # Add any discovered ProgIDs ending with Application
    for pid in find_petrosim_progids():
        if "application" in pid.lower() and pid not in candidates:
            candidates.append(pid)

    app = None
    used_progid = None
    for pid in candidates:
        try:
            app = win32com.client.GetActiveObject(pid)
            used_progid = pid + " (Active)"
            break
        except Exception:
            pass

    if app is None:
        for pid in candidates:
            try:
                app = win32com.client.Dispatch(pid)
                used_progid = pid + " (Dispatched)"
                break
            except Exception:
                pass

    if app is None:
        raise RuntimeError(
            "无法连接 Petro-SIM COM 接口。扫描到的相关 ProgID: " + str(find_petrosim_progids())
        )

    app.Visible = True
    case = None
    try:
        case = app.ActiveDocument
    except Exception:
        pass

    if case is None:
        desktop_ksc = os.path.join(os.path.expanduser("~"), "Desktop", KSC_FILENAME)
        if not os.path.exists(desktop_ksc):
            raise FileNotFoundError(f"未打开任何算例，且桌面未找到文件: {desktop_ksc}")
        case = app.SimulationCases.Open(desktop_ksc)

    return app, case, used_progid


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


def inspect_flowsheet(fs, indent, lines):
    fs_name = safe_get(fs, "TaggedName", safe_get(fs, "Name", "Flowsheet"))
    lines.append(f"{indent}=== FLOWSHEET: {fs_name} ===")

    # Material Streams
    mstreams = safe_get(fs, "MaterialStreams")
    if mstreams is not None:
        lines.append(f"{indent}  [MaterialStreams] count = {mstreams.Count}")
        for i in range(mstreams.Count):
            s = mstreams.Item(i)
            sname = safe_get(s, "Name", f"Stream_{i}")
            T_C = safe_val(safe_get(s, "Temperature"))
            P_kPa = safe_val(safe_get(s, "Pressure"))
            mflow_kgs = safe_val(safe_get(s, "MassFlow"))
            mflow_kgh = mflow_kgs * 3600.0 if isinstance(mflow_kgs, (int, float)) else None
            vf = safe_val(safe_get(s, "VapourFraction"))
            lines.append(
                f"{indent}    - {sname:<24} | T={T_C if T_C is not None else 'N/A'} C | "
                f"P={P_kPa if P_kPa is not None else 'N/A'} kPa | "
                f"MassFlow={f'{mflow_kgh:.2f}' if mflow_kgh is not None else 'N/A'} kg/h | VF={vf}"
            )
            try:
                comps = s.ComponentMassFractionValue
                if comps:
                    nz = [(idx, round(float(v), 5)) for idx, v in enumerate(comps) if v and float(v) > 1e-5]
                    lines.append(f"{indent}      NonZero MassFrac (idx, val): {nz}")
            except Exception:
                pass

    # Energy Streams
    estreams = safe_get(fs, "EnergyStreams")
    if estreams is not None:
        lines.append(f"{indent}  [EnergyStreams] count = {estreams.Count}")
        for i in range(estreams.Count):
            e = estreams.Item(i)
            ename = safe_get(e, "Name", f"Energy_{i}")
            q_kw = safe_val(safe_get(e, "HeatFlow"))
            lines.append(f"{indent}    - {ename:<24} | HeatFlow={q_kw} kW")

    # Operations
    ops = safe_get(fs, "Operations")
    if ops is not None:
        lines.append(f"{indent}  [Operations] count = {ops.Count}")
        for i in range(ops.Count):
            op = ops.Item(i)
            oname = safe_get(op, "Name", f"Op_{i}")
            otype = safe_get(op, "TypeName", "Unknown")
            is_ignored = safe_get(op, "IsIgnored", None)
            lines.append(f"{indent}    * Op: {oname} | Type: {otype} | Ignored: {is_ignored}")

            # Try inspecting ColumnFlowsheet if it is a Column
            col_fs = safe_get(op, "ColumnFlowsheet", None)
            if col_fs is not None:
                try:
                    n_stages = safe_get(col_fs, "NumberOfStages", None)
                    lines.append(f"{indent}      ColumnFlowsheet: NumberOfStages={n_stages}")
                except Exception:
                    pass
                # Column Specifications
                specs = safe_get(col_fs, "Specifications", None)
                if specs is not None:
                    lines.append(f"{indent}      [Column Specs] count = {specs.Count}")
                    for j in range(specs.Count):
                        sp = specs.Item(j)
                        sp_name = safe_get(sp, "Name", f"Spec_{j}")
                        sp_active = safe_get(sp, "IsActive", None)
                        sp_goal = safe_val(safe_get(sp, "Goal"))
                        sp_cur = safe_val(safe_get(sp, "CurrentValue"))
                        sp_err = safe_val(safe_get(sp, "Error"))
                        lines.append(
                            f"{indent}        - Spec '{sp_name}': Active={sp_active} | "
                            f"Goal={sp_goal} | Current={sp_cur} | Error={sp_err}"
                        )
                # Also inspect sub-operations/streams inside ColumnFlowsheet
                try:
                    inspect_flowsheet(col_fs, indent + "      ", lines)
                except Exception as e:
                    lines.append(f"{indent}      [Warn] ColumnFlowsheet recurse failed: {e}")

    # Sub-Flowsheets (e.g. Seperation / Aromatics extraction)
    sub_fss = safe_get(fs, "Flowsheets", None)
    if sub_fss is not None:
        lines.append(f"{indent}  [Sub-Flowsheets] count = {sub_fss.Count}")
        for i in range(sub_fss.Count):
            inspect_flowsheet(sub_fss.Item(i), indent + "    ", lines)


def inspect_basis(case, lines):
    lines.append("=== BASIS MANAGER (FLUID PACKAGES & COMPONENTS) ===")
    bm = safe_get(case, "BasisManager", None)
    if bm is None:
        lines.append("  [Warn] BasisManager not accessible.")
        return

    fps = safe_get(bm, "FluidPackages", None)
    if fps is not None:
        lines.append(f"  [FluidPackages] count = {fps.Count}")
        for i in range(fps.Count):
            fp = fps.Item(i)
            fp_name = safe_get(fp, "Name", f"FP_{i}")
            pp_name = safe_get(fp, "PropertyPackageName", "Unknown")
            lines.append(f"    * FluidPackage: {fp_name} | PropertyPackage: {pp_name}")
            comps = safe_get(fp, "Components", None)
            if comps is not None:
                comp_names = [safe_get(comps.Item(j), "Name", str(j)) for j in range(comps.Count)]
                lines.append(f"      Components ({len(comp_names)}): {comp_names}")
            # Try reading BIP matrix via PropertyPackage
            pp = safe_get(fp, "PropertyPackage", None)
            if pp is not None:
                for attr in ["BinaryInteractionParameters", "InteractionParameters", "Aij", "Bij"]:
                    obj = safe_get(pp, attr, None)
                    if obj is not None:
                        lines.append(f"      Found BIP attribute on PropertyPackage: {attr} -> {type(obj)}")


def main():
    lines = []
    try:
        app, case, used_progid = connect_petrosim()
        lines.append(f"Connected ProgID : {used_progid}")
        lines.append(f"Case FullName    : {safe_get(case, 'FullName', 'N/A')}")
        lines.append(f"Case Title       : {safe_get(case, 'Title', 'N/A')}")
        solver = safe_get(case, "Solver", None)
        lines.append(f"Solver CanSolve  : {safe_get(solver, 'CanSolve', 'N/A')}")
        lines.append("")

        inspect_basis(case, lines)
        lines.append("")
        inspect_flowsheet(case.Flowsheet, "", lines)

    except Exception as e:
        lines.append(f"[ERROR] {e}")
        lines.append(traceback.format_exc())

    report_text = "\n".join(lines)
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write(report_text)

    print(f"[DONE] Report written to: {OUT_REPORT}")
    print(f"Total lines: {len(lines)}")
    print("\n--- PREVIEW (first 60 lines) ---")
    print("\n".join(lines[:60]))


if __name__ == "__main__":
    main()
