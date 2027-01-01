#!/usr/bin/env python3
"""scia_openapi_demo.py - drive SCIA Engineer from Python through its OpenAPI + ADM.

Builds a simply supported beam in the Analysis Data Model (ADM), sends it to SCIA
Engineer, runs the linear calculation and writes the internal forces and deflection
to CSV (SI units: N, N.m, m, rad). Use it as the template for scripted calculation; for geometry only, a SAF
file (saf_writer.py) is simpler and works on any OS.

Adapted from SCIA's official example notebook
https://github.com/scia-garage/open-api-adm-jupyter (MIT License, (c) 2025 SCIA nv).

Requirements (Windows only)
  * SCIA Engineer installed and licensed on this PC (OpenAPI availability on student
    licences is not confirmed here: try it, and read the error if it refuses)
  * 64-bit Python matching the SCIA bitness, pip install pythonnet psutil
  * --scia-version picks the installed SCIA (registry key HKCU\\Software\\SCIA\\ESA\\<version>):
    24, 24.0, 25, 26.0 ... all work; leave it out to use the newest installed one, or run
    --list-versions. Tested key names: 24.0, 25.0, 26.0 (SCIA Engineer 24, 25, 2026)

Usage
    python scia_openapi_demo.py --scia-version 26.0 --span 6000 --load -10 --out results
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import tempfile
from pathlib import Path

CHILD_PROCESSES = ("esastartupscreen.exe", "esa.exe", "sciaengineer.exe",
                   "sciatools.admtoadm.hubclient.exe", "sciatools.admtoadm.hubserver.exe")
ADM_DLLS = [
    "UnitsNet.dll", "System.ValueTuple.dll", "ModelExchanger.Excel.Conversion.Contracts.dll",
    "ModelExchanger.Excel.Conversion.Implementation.dll", "ModelExchanger.Excel.Integration.Bootstrapper.dll",
    "AutoMapper.dll", "AutoMapper.Extensions.EnumMapping.dll", "ModelExchanger.AnalysisDataModel.dll",
    "ModelExchanger.AnalysisDataModel.Implementation.dll", "ModelExchanger.AnalysisDataModel.Contracts.dll",
    "ModelExchanger.AnalysisDataModel.Integration.Bootstrapper.dll", "ModelExchanger.Shared.Implementation.dll",
    "ModelExchanger.Shared.Models.dll", "CSInfrastructure.dll", "FluentValidation.dll", "Newtonsoft.Json.dll",
    "SimpleInjector.dll", "Infrastructure.Geometry.dll", "MathNet.Spatial.dll", "MathNet.Numerics.dll",
]
OPENAPI_DLLS = ["SCIA.OpenAPI.dll"]  # must come from the installation folder, not OpenAPI_dll


def installed_versions():
    """Version keys under HKCU\\Software\\SCIA\\ESA that have an Admin\\Dir entry, oldest first."""
    import winreg
    found = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\SCIA\\ESA") as root:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                try:
                    winreg.OpenKey(root, f"{name}\\Admin\\Dir").Close()
                    found.append(name)
                except OSError:
                    pass
    except OSError:
        pass

    def key(v):
        return tuple(int(x) if x.isdigit() else 0 for x in v.split("."))
    return sorted(found, key=key)


def resolve_version(wanted):
    have = installed_versions()
    if not have:
        raise SystemExit("No SCIA Engineer found under HKCU\\Software\\SCIA\\ESA. Start SCIA once with this Windows user.")
    if not wanted:
        return have[-1]
    w = str(wanted).strip()
    for cand in (w, w + ".0", w.rstrip("0").rstrip(".") if "." in w else w):
        if cand in have:
            return cand
    same_major = [v for v in have if v.split(".")[0] == w.split(".")[0]]
    if same_major:
        return same_major[-1]
    raise SystemExit(f"SCIA {w} not installed for this user; installed: {', '.join(have)}")


def scia_paths(version: str):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, f"Software\\SCIA\\ESA\\{version}\\Admin\\Dir") as key:
        install = Path(winreg.QueryValueEx(key, "SYSTEM")[0])
        temp = Path(winreg.QueryValueEx(key, "Temp")[0])
    return install, temp, install / "OpenAPI_dll"


OPTIONAL_DLLS = {"System.ValueTuple.dll", "AutoMapper.Extensions.EnumMapping.dll"}  # not shipped by every version


def add_references(install: Path, openapi: Path) -> None:
    try:
        import clr
    except ImportError:
        raise SystemExit("pip install pythonnet (64-bit Python, same bitness as SCIA)")
    sys.path.extend([str(install), str(openapi)])
    for dll in ADM_DLLS + OPENAPI_DLLS:
        for folder in (install, openapi):
            f = folder / dll
            if f.is_file():
                clr.AddReference(str(f))
                break
        else:
            if dll in OPTIONAL_DLLS:
                print(f"note: {dll} not in this SCIA version, skipped")
                continue
            raise FileNotFoundError(f"{dll} not found in {install} or {openapi}; is this SCIA version older than 21.1?")


def find(adm_model, name):
    return next((it for it in adm_model if it.Name == name), None)


def build_model(span_mm: float, load_kn_m: float):
    import System
    import UnitsNet
    import ModelExchanger.AnalysisDataModel as adm

    mm = UnitsNet.Units.LengthUnit.Millimeter
    model = adm.Models.AnalysisModel()
    scope = adm.Integration.Bootstrapper.AnalysisDataModelBootstrapper().CreateThreadedScope()
    service = scope.GetService[adm.Contracts.IAnalysisModelService]()
    add = lambda obj: service.AddItemToModel(model, obj)  # noqa: E731

    info = adm.ModelInformation(System.Guid.NewGuid(), "OpenAPI demo")
    info.NationalCode = adm.Enums.NationalCode.EC_Standard_EN
    info.SourceApplication = "scia-engineer-skills"
    add(info)
    mat = adm.Libraries.StructuralMaterial(System.Guid.NewGuid(), "C30/37", adm.Enums.MaterialType.Concrete, "C30/37")
    add(mat)
    params = System.Collections.Generic.List[UnitsNet.Length]()
    params.Add(UnitsNet.Length(600, mm))
    params.Add(UnitsNet.Length(300, mm))
    cs = adm.Libraries.StructuralParametricCrossSection(System.Guid.NewGuid(), "R600x300", mat,
                                                        adm.Enums.ProfileLibraryId.Rectangle, params)
    add(cs)
    for name, x in (("n1", 0.0), ("n2", span_mm)):
        add(adm.StructuralElements.StructuralPointConnection(System.Guid.NewGuid(), name, UnitsNet.Length(x, mm),
                                                             UnitsNet.Length(0, mm), UnitsNet.Length(0, mm)))
    PC = adm.StructuralElements.StructuralPointConnection
    nodes = System.Collections.Generic.List[PC]()
    nodes.Add(find(model, "n1"))
    nodes.Add(find(model, "n2"))
    curves = System.Collections.Generic.List[adm.Subtypes.Curve[PC]]()
    curves.Add(adm.Subtypes.Curve[PC](adm.Enums.CurveGeometricalShape.Line, nodes))
    beam = adm.StructuralElements.StructuralCurveMember(System.Guid.NewGuid(), "B1", curves, cs)
    add(beam)

    def constraint(kind, rigid):
        c = adm.Subtypes.Constraint[System.Nullable[kind]]()
        c.Type = adm.Enums.ConstraintType.Rigid if rigid else adm.Enums.ConstraintType.Free
        return c

    T, R = UnitsNet.ForcePerLength, UnitsNet.RotationalStiffness
    for name, node, fixed_x in (("Sn1", "n1", True), ("Sn2", "n2", False)):
        s = adm.StructuralElements.StructuralPointSupport(System.Guid.NewGuid(), name, find(model, node))
        s.TranslationX = constraint(T, fixed_x)
        s.TranslationY = constraint(T, True)
        s.TranslationZ = constraint(T, True)
        s.RotationX = constraint(R, True)
        s.RotationY = constraint(R, False)
        s.RotationZ = constraint(R, False)
        add(s)

    import CSInfrastructure as cs_infra
    lg = adm.Loads.StructuralLoadGroup(System.Guid.NewGuid(), "LG1", adm.Enums.LoadGroupType.Permanent)
    lg.Relation = adm.Enums.Relation.Standard
    lg.Load = cs_infra.FlexibleEnum[adm.Enums.Load](adm.Enums.Load.Domestic)
    add(lg)
    sw = adm.Loads.StructuralLoadCase(System.Guid.NewGuid(), "SW", adm.Enums.ActionType.Permanent, lg,
                                      adm.Enums.LoadCaseType.SelfWeight)
    add(sw)
    g2 = adm.Loads.StructuralLoadCase(System.Guid.NewGuid(), "G2", adm.Enums.ActionType.Permanent, lg,
                                      adm.Enums.LoadCaseType.Standard)
    add(g2)
    ref = adm.StructuralReferences.Curves.CurveStructuralReferenceOnBeam(beam)
    load = adm.Loads.StructuralCurveAction[adm.StructuralReferences.Curves.CurveStructuralReferenceOnBeam](
        System.Guid.NewGuid(), "LF1", adm.Enums.CurveForceAction.OnBeam,
        UnitsNet.ForcePerLength(load_kn_m, UnitsNet.Units.ForcePerLengthUnit.KilonewtonPerMeter), g2, ref)
    load.Direction = adm.Enums.ActionDirection.Z
    add(load)
    # ULS combination of the demo: 1.35 on both load cases (self weight and LF1). SCIA's example
    # notebook uses 1.35 for self weight and 1.5 for its variable load case; the API is the same,
    # the factors here are 1.35 + 1.35. Shows how combinations go into the ADM.
    data = System.Collections.Generic.List[adm.Subtypes.StructuralLoadCombinationData]()
    data.Add(adm.Subtypes.StructuralLoadCombinationData(sw, 1.35, 1.0))
    data.Add(adm.Subtypes.StructuralLoadCombinationData(g2, 1.35, 1.0))
    combo = adm.Loads.StructuralLoadCombination(System.Guid.NewGuid(), "ULS",
                                                adm.Enums.LoadCaseCombinationCategory.UltimateLimitState, data)
    combo.Description = "ultimate limit state"
    combo.Type = adm.Enums.LoadCaseCombinationType.Linear
    add(combo)
    service.ValidateModel(model)
    scope.Dispose()
    return model


def require_scia_idle() -> None:
    """Do not attach to, terminate, or alter an existing SCIA session."""
    import psutil
    running = []
    for proc in psutil.process_iter(["pid", "name"]):
        name = proc.info.get("name") or ""
        if name.casefold() in CHILD_PROCESSES:
            running.append(f"{name} (PID {proc.info['pid']})")
    if running:
        raise SystemExit(
            "SCIA is already running: " + ", ".join(running)
            + ". Save your work and close SCIA normally before running this demo."
        )


def new_demo_directory(configured_temp: Path) -> Path:
    """Create a unique working directory; never delete existing SCIA files."""
    # If the configured parent is absent, use the OS temporary directory.
    parent = configured_temp if configured_temp.is_dir() else None
    return Path(tempfile.mkdtemp(prefix="scia-openapi-", dir=parent))


def run(version: str, span: float, load: float, out: Path, show: bool) -> int:
    if os.name != "nt":
        print("SCIA Engineer OpenAPI runs on Windows only. Use saf_writer.py on other systems.")
        return 2
    require_scia_idle()
    version = resolve_version(version)
    print(f"SCIA Engineer registry key {version}")
    install, configured_temp, openapi = scia_paths(version)
    add_references(install, openapi)
    model = build_model(span, load)
    # Recheck before launch in case SCIA opened during model preparation.
    require_scia_idle()

    from SCIA.OpenAPI import Environment as SciaEnvironment
    from SCIA.OpenAPI import SaveMode
    from SCIA.OpenAPI import ApiGuid
    import SCIA.OpenAPI.Utils as SciaUtils  # import before SciaTools.Kernel
    import SCIA.OpenAPI.Results as SciaResults
    from SciaTools.Kernel.ModelExchangerExtension.Models.Exchange import AdmChangeStatus
    import Results64Enums as RE

    temp = new_demo_directory(configured_temp)
    print(f"Demo working directory (retained for inspection): {temp}")
    env = SciaEnvironment(str(install), str(temp), "1.0.0.0")
    gui = SciaEnvironment.GuiMode
    mode = gui.ShowWindowShow if show else getattr(gui, "ShowWindowHide", gui.ShowWindowShow)
    try:
        if not env.RunSCIAEngineer(mode):
            print("SCIA failed to start; no project was opened.")
            return 1
        template = SciaUtils.SciaFileGetter().PrepareBasicEmptyFile(str(temp))
        proj = env.OpenProject(str(template))
        for el in model:
            res = proj.Model.CreateAdmObject(el)
            if res.PartialAddResult.Status != AdmChangeStatus.Ok:
                print(f"{el.Name}: {res.PartialAddResult.Errors}")
        proj.Model.RefreshModel_ToSCIAEngineer()
        proj.RunCalculation()
        rapi = proj.Model.InitializeResultsAPI()
        if rapi is None:
            print("calculation failed: no results")
            return 1
        out.mkdir(parents=True, exist_ok=True)
        for lc in ("SW", "G2"):
            for kind, rtype in (("forces", RE.eResultType.eFemBeamInnerForces), ("deformation", RE.eResultType.eFemBeamDeformation)):
                key = SciaResults.ResultKey()
                key.CaseType = RE.eDsElementType.eDsElementType_LoadCase
                key.CaseId = ApiGuid(find(model, lc).Id)
                key.EntityType = RE.eDsElementType.eDsElementType_Beam
                key.EntityName = "B1"
                key.Dimension = RE.eDimension.eDim_1D
                key.ResultType = rtype
                key.CoordSystem = RE.eCoordSystem.eCoordSys_Local
                r = rapi.LoadResult(key)
                n = r.GetSectionCount()
                cols = [r.GetMagnitudeName(i) for i in range(r.GetMagnitudesCount())]
                path = out / f"B1_{lc}_{kind}.csv"
                with path.open("w", newline="", encoding="utf-8") as fh:
                    w = csv.writer(fh)
                    # the Results API returns SI units: N, N.m, m, rad (as in SCIA's example notebook)
                    w.writerow(["x [m]"] + cols)
                    for s in range(n):
                        w.writerow([r.GetSectionPosX(s)] + [r.GetValue(i, s) for i in range(len(cols))])
                print(f"written {path}")
        proj.CloseProject(SaveMode.SaveChangesNo)
    finally:
        env.Dispose()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Build, calculate and read back a beam with the SCIA OpenAPI.")
    ap.add_argument("--scia-version", help="24, 25, 26.0 ...; default: newest installed")
    ap.add_argument("--list-versions", action="store_true", help="print the installed SCIA versions and stop")
    ap.add_argument("--span", type=float, default=6000, help="beam span in mm")
    ap.add_argument("--load", type=float, default=-10, help="line load in kN/m (negative = down)")
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--show", action="store_true", help="show the SCIA window")
    a = ap.parse_args()
    if a.list_versions:
        if os.name != "nt":
            print("Windows only")
            return 2
        print("\n".join(installed_versions()) or "none")
        return 0
    return run(a.scia_version, a.span, a.load, a.out, a.show)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
