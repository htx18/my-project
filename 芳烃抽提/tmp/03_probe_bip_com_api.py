# -*- coding: utf-8 -*-
"""
03_probe_bip_com_api.py
Introspects Petro-SIM 7.6 COM TypeInfo (methods & properties) on BasisManager,
FluidPackage, PropertyPackage, and Aij/Bij to determine whether and how
UNIQUAC BIPs can be edited via COM API.
Output: 03_bip_com_probe_report.txt
"""

import os
import traceback
import pythoncom
import win32com.client


KSC_IN = os.path.join(os.path.expanduser("~"), "Desktop", "芳烃抽提20260826.ksc")
OUT_REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "03_bip_com_probe_report.txt")


def log(msg):
    print(msg, flush=True)
    with open(OUT_REPORT, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


def dump_com_typeinfo(label, obj):
    log(f"\n=== COM TypeInfo: {label} ===")
    try:
        ti = obj._oleobj_.GetTypeInfo()
        attr = ti.GetTypeAttr()
        log(f"  Funcs={attr.cFuncs}, Vars={attr.cVars}")
        inv_kind_map = {1: "METHOD", 2: "PROPGET", 4: "PROPPUT", 8: "PROPPUTREF"}
        entries = []
        for idx in range(attr.cFuncs):
            fd = ti.GetFuncDesc(idx)
            names = ti.GetNames(fd.memid)
            fname = names[0] if names else f"memid_{fd.memid}"
            args = list(names[1:]) if len(names) > 1 else []
            kind = inv_kind_map.get(fd.invkind, str(fd.invkind))
            entries.append((fname, kind, args))
        entries.sort(key=lambda x: (x[0].lower(), x[1]))
        for fname, kind, args in entries:
            log(f"  [{kind:<8}] {fname}({', '.join(args)})")
    except Exception as e:
        log(f"  [TypeInfo failed: {e}] dir() fallback:")
        log("  " + str([m for m in dir(obj) if not m.startswith("_")]))


def main():
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("=== 03_probe_bip_com_api.py Started ===\n")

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

        case = None
        for i in range(app.SimulationCases.Count):
            d = app.SimulationCases.Item(i)
            if os.path.basename(str(getattr(d, "FullName", ""))) == os.path.basename(KSC_IN):
                case = d
                break
        if case is None:
            case = app.SimulationCases.Open(KSC_IN)

        bm = case.BasisManager
        fp = bm.FluidPackages.Item("Basis-3")
        pp = fp.PropertyPackage
        aij = pp.Aij

        dump_com_typeinfo("BasisManager", bm)
        dump_com_typeinfo("FluidPackage (Basis-3)", fp)
        dump_com_typeinfo("PropertyPackage (UNIQUAC - PR)", pp)
        dump_com_typeinfo("PropertyPackage.Aij", aij)

        # Also check PropertyPackage.Aij attributes/properties on individual cells or edit mode
        comp_names = [str(fp.Components.Item(j).Name) for j in range(fp.Components.Count)]
        i_s = comp_names.index("SULFOLANE")
        i_b = comp_names.index("BZ_1*")
        log(f"\nCurrent Aij[SULFOLANE, BZ_1*] = {aij.Values[i_s][i_b]}")

        # Test BasisManager.StartBasisEdit() if present
        if hasattr(bm, "StartBasisEdit"):
            log("\nTesting StartBasisEdit() -> Aij write -> EndBasisEdit()...")
            try:
                bm.StartBasisEdit()
                orig = float(aij.Values[i_s][i_b])
                mat = [list(r) for r in aij.Values]
                mat[i_s][i_b] = orig + 0.05
                try:
                    aij.SetValues(tuple(tuple(r) for r in mat), "")
                    log(f"  After SetValues in BasisEdit: {aij.Values[i_s][i_b]} (orig={orig})")
                except Exception as e1:
                    log(f"  SetValues inside BasisEdit failed: {e1}")
                # Restore
                mat[i_s][i_b] = orig
                try:
                    aij.SetValues(tuple(tuple(r) for r in mat), "")
                except Exception:
                    pass
                bm.EndBasisEdit()
            except Exception as e:
                log(f"  StartBasisEdit test failed: {e}")

    except Exception as e:
        log(f"[ERROR] {e}")
        log(traceback.format_exc())


if __name__ == "__main__":
    main()
