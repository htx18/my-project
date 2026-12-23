# -*- coding: utf-8 -*-
"""
inspect_full_and_extract_c0601.py
Stage-1 Deep Inspector for the full Yunnan Petro-SIM case:
  yunnan-case(1)-基础模拟-20260720-5-按产品氢气算价格(4)-加芳烃抽提20260803.ksc
Extracts:
  1. All FluidPackages, Components, and exact COM API syntax/values for UNIQUAC Aij/Bij BIPs.
  2. Full Aromatics Extraction (600#) & C6 Hydrotreating (500#) streams, named compositions,
     energy streams, column specs, and tray-by-tray temperature profiles.
  3. Automatic cross-check table against MODEL_filled.xlsx (July 22 daily average).
Outputs:
  - full_model_c0601_report.txt
  - c0601_full_feeds.json (ready-to-inject feed compositions & conditions for standalone C-0601)
"""

import os
import glob
import json
import traceback
import win32com.client


TARGET_FILENAME = "yunnan-case(1)-基础模拟-20260720-5-按产品氢气算价格(4)-加芳烃抽提20260803.ksc"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_REPORT = os.path.join(OUT_DIR, "full_model_c0601_report.txt")
OUT_JSON = os.path.join(OUT_DIR, "c0601_full_feeds.json")

# Key DCS benchmarks from MODEL_filled.xlsx (7月22日日均值)
EXCEL_DCS_REF = {
    "C6_feed_flow_kgh": 65989.1,
    "C6_feed_T_C": 104.01,
    "Solvent_flow_kgh": 193340.0,
    "Solvent_T_in_tray9_C": 93.40,
    "C0601_top_T_C": 84.59,
    "C0601_top_P_kPa_abs": 151.2,     # 0.0499 MPa(g) + 101.325
    "C0601_reflux_kgh": 13594.7,
    "C0601_raffinate_kgh": 42362.4,   # FIQ06050 = 44101.6
    "C0601_bott_T_C": 174.66,
    "C0601_bott_P_kPa_abs": 238.1,    # 0.1368 MPa(g) + 101.325
    "C0601_bott_flow_kgh": 213389.1,
    "C0601_tray_T_C": {9: 96.76, 18: 94.98, 32: 100.66, 45: 105.65, 50: 105.65, 55: 113.06, 62: 116.26},
}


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


def find_target_ksc():
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    exact = os.path.join(desktop, TARGET_FILENAME)
    if os.path.exists(exact):
        return exact
    matches = glob.glob(os.path.join(desktop, "*yunnan-case*.ksc"))
    if matches:
        return matches[0]
    raise FileNotFoundError(f"Desktop 中未找到目标文件: {exact}")


def connect_and_open_full():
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

    target_path = find_target_ksc()
    # Check if already open
    case = None
    try:
        docs = app.SimulationCases
        for i in range(docs.Count):
            d = docs.Item(i)
            fn = safe_get(d, "FullName", "")
            if os.path.basename(fn) == os.path.basename(target_path):
                case = d
                break
    except Exception:
        pass

    if case is None:
        case = app.SimulationCases.Open(target_path)

    return app, case, target_path


def probe_bips(fp, comp_names, lines):
    pp = safe_get(fp, "PropertyPackage", None)
    if pp is None:
        return
    aij = safe_get(pp, "Aij", None)
    bij = safe_get(pp, "Bij", None)
    lines.append(f"      [BIP Probe] PropertyPackage={safe_get(fp, 'PropertyPackageName', 'N/A')} | Aij={aij is not None} | Bij={bij is not None}")
    if aij is None:
        return

    # Inspect key components
    key_comps = ["BZ_1*", "Tol_1*", "nC6_1*", "CH_1*", "MCP_1*", "2MP_1*", "3MP_1*", "H2O", "SULFOLANE"]
    idx_map = {name: idx for idx, name in enumerate(comp_names) if name in key_comps}
    lines.append(f"      Key component indices: {idx_map}")

    # Probe how Aij / Bij exposes matrix values in Petro-SIM COM
    probe_methods = []
    for attr in ["Matrix", "Values", "Value", "GetValue", "Item"]:
        if hasattr(aij, attr):
            probe_methods.append(attr)
    lines.append(f"      Aij attributes detected: {probe_methods}")

    # Try accessing matrix
    mat_a, mat_b = None, None
    for getter in [
        lambda m: m.Matrix,
        lambda m: m.Values,
        lambda m: m.Value,
    ]:
        try:
            v = getter(aij)
            if v is not None:
                mat_a = v
                break
        except Exception:
            pass
    for getter in [
        lambda m: m.Matrix,
        lambda m: m.Values,
        lambda m: m.Value,
    ]:
        try:
            v = getter(bij)
            if v is not None:
                mat_b = v
                break
        except Exception:
            pass

    if mat_a is not None:
        try:
            lines.append(f"      Aij Matrix shape: {len(mat_a)} x {len(mat_a[0])}")
            lines.append("      Sample UNIQUAC BIPs (SULFOLANE / BZ_1* / nC6_1* / CH_1* / H2O):")
            s_idx = idx_map.get("SULFOLANE")
            if s_idx is not None:
                for cname, cidx in idx_map.items():
                    if cidx == s_idx:
                        continue
                    a_ij = mat_a[s_idx][cidx]
                    a_ji = mat_a[cidx][s_idx]
                    b_ij = mat_b[s_idx][cidx] if mat_b is not None else None
                    b_ji = mat_b[cidx][s_idx] if mat_b is not None else None
                    lines.append(
                        f"        SULFOLANE <-> {cname:<10} | Aij={a_ij}, Aji={a_ji} | Bij={b_ij}, Bji={b_ji}"
                    )
        except Exception as e:
            lines.append(f"      [Warn] Reading Aij matrix failed: {e}")
    else:
        # Try GetValue(i, j) or Item(i, j)
        s_idx = idx_map.get("SULFOLANE")
        b_idx = idx_map.get("BZ_1*")
        if s_idx is not None and b_idx is not None:
            for call_name, fn in [
                ("GetValue(i,j)", lambda m, i, j: m.GetValue(i, j)),
                ("Item(i,j)", lambda m, i, j: m.Item(i, j)),
                ("GetData(i,j)", lambda m, i, j: m.GetData(i, j)),
            ]:
                try:
                    val = fn(aij, s_idx, b_idx)
                    lines.append(f"      Aij.{call_name} worked! SULFOLANE-BZ_1* = {val}")
                    break
                except Exception as e:
                    lines.append(f"      Aij.{call_name} failed: {e}")


def get_stream_comp_dict(s, comp_names):
    res_mass = {}
    res_mole = {}
    try:
        mf = s.ComponentMassFractionValue
        if mf:
            for idx, val in enumerate(mf):
                if val is not None and float(val) > 1e-6 and idx < len(comp_names):
                    res_mass[comp_names[idx]] = float(val)
    except Exception:
        pass
    try:
        zf = s.ComponentMolarFractionValue
        if zf:
            for idx, val in enumerate(zf):
                if val is not None and float(val) > 1e-6 and idx < len(comp_names):
                    res_mole[comp_names[idx]] = float(val)
    except Exception:
        pass
    return res_mass, res_mole


def dump_flowsheet_recursive(fs, comp_names_by_fp, indent, lines, extracted_feeds, column_summaries):
    fs_name = safe_get(fs, "TaggedName", safe_get(fs, "Name", "Flowsheet"))
    fp_obj = safe_get(fs, "FluidPackage", None)
    fp_name = safe_get(fp_obj, "Name", "Unknown") if fp_obj else "None"
    comp_names = comp_names_by_fp.get(fp_name, [])
    if not comp_names and comp_names_by_fp:
        # Fallback to Basis-3 or longest component list
        comp_names = comp_names_by_fp.get("Basis-3", list(comp_names_by_fp.values())[0])

    lines.append(f"{indent}=== FLOWSHEET: {fs_name} (FluidPackage={fp_name}) ===")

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
            mflow_kgh = mflow_kgs * 3600.0 if isinstance(mflow_kgs, (int, float)) and mflow_kgs > -30000 else None
            mol_kgh = safe_val(safe_get(s, "MolarFlow"))
            mol_kgh = mol_kgh * 3600.0 if isinstance(mol_kgh, (int, float)) and mol_kgh > -30000 else None
            vf = safe_val(safe_get(s, "VapourFraction"))

            lines.append(
                f"{indent}    - {sname:<28} | T={T_C if T_C is not None else 'N/A'} C | "
                f"P={P_kPa if P_kPa is not None else 'N/A'} kPa | "
                f"MassFlow={f'{mflow_kgh:.2f}' if mflow_kgh is not None else 'EMPTY'} kg/h | VF={vf}"
            )

            mass_dict, mole_dict = get_stream_comp_dict(s, comp_names)
            if mass_dict:
                sorted_m = sorted(mass_dict.items(), key=lambda x: -x[1])
                top_str = ", ".join(f"{k}:{v:.5f}" for k, v in sorted_m[:12])
                lines.append(f"{indent}      MassFrac (top {min(12, len(sorted_m))}/{len(sorted_m)}): {top_str}")

            # Capture key Aromatics extraction / C-0601 streams
            low_fs = str(fs_name).lower()
            low_sn = str(sname).lower()
            if ("aromatic" in low_fs or "0601" in low_sn or "solvent" in low_sn or "raffinate" in low_sn or "c6" in low_sn):
                extracted_feeds[f"{fs_name}::{sname}"] = {
                    "flowsheet": str(fs_name),
                    "stream_name": str(sname),
                    "fluid_package": str(fp_name),
                    "T_C": float(T_C) if isinstance(T_C, (int, float)) else None,
                    "P_kPa": float(P_kPa) if isinstance(P_kPa, (int, float)) else None,
                    "MassFlow_kgh": float(mflow_kgh) if mflow_kgh is not None else None,
                    "MolarFlow_kgmolh": float(mol_kgh) if mol_kgh is not None else None,
                    "VapourFraction": float(vf) if isinstance(vf, (int, float)) else None,
                    "MassFractions": mass_dict,
                    "MoleFractions": mole_dict,
                }

    # Energy Streams
    estreams = safe_get(fs, "EnergyStreams")
    if estreams is not None and estreams.Count > 0:
        lines.append(f"{indent}  [EnergyStreams] count = {estreams.Count}")
        for i in range(estreams.Count):
            e = estreams.Item(i)
            ename = safe_get(e, "Name", f"Energy_{i}")
            q_kw = safe_val(safe_get(e, "HeatFlow"))
            lines.append(f"{indent}    - {ename:<28} | HeatFlow={q_kw} kW")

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

            col_fs = safe_get(op, "ColumnFlowsheet", None)
            if col_fs is not None:
                col_info = {"name": str(oname), "flowsheet": str(fs_name), "specs": [], "tray_temps_C": []}
                # Specs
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
                            f"{indent}        - Spec '{sp_name}': Active={sp_active} | Goal={sp_goal} | Current={sp_cur} | Error={sp_err}"
                        )
                        col_info["specs"].append({
                            "name": str(sp_name), "active": sp_active,
                            "goal": sp_goal, "current": sp_cur, "error": sp_err
                        })

                # Try extracting tray-by-tray temperatures on Main TS
                try:
                    col_ops = safe_get(col_fs, "Operations", None)
                    if col_ops is not None:
                        for k in range(col_ops.Count):
                            cop = col_ops.Item(k)
                            if safe_get(cop, "TypeName", "") == "traysection":
                                n_trays = safe_get(cop, "NumberOfTrays", None)
                                temps = safe_get(cop, "TemperatureValue", None)
                                press = safe_get(cop, "PressureValue", None)
                                lines.append(f"{indent}      [TraySection '{safe_get(cop, 'Name', '')}'] NumberOfTrays={n_trays}")
                                if temps:
                                    t_list = [round(float(t), 2) for t in temps]
                                    col_info["tray_temps_C"] = t_list
                                    sample_idx = [0, 8, 17, 31, 44, 49, 54, 61, len(t_list)-1]
                                    sample_str = ", ".join(f"T{idx+1}={t_list[idx]}C" for idx in sample_idx if 0 <= idx < len(t_list))
                                    lines.append(f"{indent}        Sample Trays: {sample_str}")
                                if press:
                                    p_list = [round(float(p), 2) for p in press]
                                    lines.append(f"{indent}        Pressure range: [{p_list[0]}, {p_list[-1]}] kPa")
                except Exception as e:
                    lines.append(f"{indent}      [Warn] Tray profile extraction failed: {e}")

                column_summaries.append(col_info)
                dump_flowsheet_recursive(col_fs, comp_names_by_fp, indent + "      ", lines, extracted_feeds, column_summaries)

    # Sub-flowsheets
    sub_fss = safe_get(fs, "Flowsheets", None)
    if sub_fss is not None:
        for i in range(sub_fss.Count):
            dump_flowsheet_recursive(sub_fss.Item(i), comp_names_by_fp, indent + "    ", lines, extracted_feeds, column_summaries)


def main():
    lines = []
    extracted_feeds = {}
    column_summaries = []
    comp_names_by_fp = {}

    try:
        app, case, target_path = connect_and_open_full()
        lines.append(f"Full Case Opened : {target_path}")
        lines.append(f"Case Title       : {safe_get(case, 'Title', 'N/A')}")
        solver = safe_get(case, "Solver", None)
        lines.append(f"Solver CanSolve  : {safe_get(solver, 'CanSolve', 'N/A')}")
        lines.append("")

        # 1. Basis Manager
        lines.append("=== 1. BASIS MANAGER & UNIQUAC BIP PROBE ===")
        bm = safe_get(case, "BasisManager", None)
        if bm is not None:
            fps = safe_get(bm, "FluidPackages", None)
            if fps is not None:
                for i in range(fps.Count):
                    fp = fps.Item(i)
                    fp_name = safe_get(fp, "Name", f"FP_{i}")
                    pp_name = safe_get(fp, "PropertyPackageName", "Unknown")
                    comps = safe_get(fp, "Components", None)
                    cnames = [safe_get(comps.Item(j), "Name", str(j)) for j in range(comps.Count)] if comps else []
                    comp_names_by_fp[fp_name] = cnames
                    lines.append(f"  * FluidPackage: {fp_name} | PropertyPackage: {pp_name} | Comps: {len(cnames)}")
                    if "uniquac" in str(pp_name).lower() or "nrtl" in str(pp_name).lower():
                        probe_bips(fp, cnames, lines)

        lines.append("")
        lines.append("=== 2. FLOWSHEET HIERARCHY, STREAMS & COLUMNS ===")
        dump_flowsheet_recursive(case.Flowsheet, comp_names_by_fp, "", lines, extracted_feeds, column_summaries)

        # 3. Cross-check against MODEL_filled.xlsx
        lines.append("")
        lines.append("=== 3. CROSS-CHECK: FULL MODEL vs MODEL_filled.xlsx (7月22日日均值) ===")
        lines.append(f"Excel Ref: C6_feed = {EXCEL_DCS_REF['C6_feed_flow_kgh']} kg/h @ {EXCEL_DCS_REF['C6_feed_T_C']} C")
        lines.append(f"Excel Ref: Solvent = {EXCEL_DCS_REF['Solvent_flow_kgh']} kg/h @ {EXCEL_DCS_REF['Solvent_T_in_tray9_C']} C")
        lines.append(f"Excel Ref: C0601 Tray Temps = {EXCEL_DCS_REF['C0601_tray_T_C']}")
        for cs in column_summaries:
            if "0601" in cs["name"]:
                lines.append(f"Model Column {cs['name']} ({cs['flowsheet']}):")
                if cs["tray_temps_C"]:
                    for stg, ref_t in EXCEL_DCS_REF["C0601_tray_T_C"].items():
                        if stg - 1 < len(cs["tray_temps_C"]):
                            mt = cs["tray_temps_C"][stg - 1]
                            lines.append(f"  Tray {stg:2d}: Model = {mt:.2f} C | Excel DCS = {ref_t:.2f} C | Diff = {mt - ref_t:+.2f} C")

        # Save JSON
        payload = {
            "source_ksc": target_path,
            "comp_names_by_fp": comp_names_by_fp,
            "extracted_streams": extracted_feeds,
            "column_summaries": column_summaries,
        }
        with open(OUT_JSON, "w", encoding="utf-8") as jf:
            json.dump(payload, jf, ensure_ascii=False, indent=2)

    except Exception as e:
        lines.append(f"[ERROR] {e}")
        lines.append(traceback.format_exc())

    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"[DONE] Report: {OUT_REPORT} ({len(lines)} lines)")
    print(f"[DONE] JSON  : {OUT_JSON} ({len(extracted_feeds)} key streams extracted)")


if __name__ == "__main__":
    main()
