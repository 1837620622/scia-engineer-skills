# SCIA OpenAPI and ADM from Python

What it is: SCIA ships .NET assemblies (SCIA.OpenAPI.dll, ModelExchanger.AnalysisDataModel*.dll).
With pythonnet, Python can build an Analysis Data Model (ADM), start SCIA, push the model,
calculate and read results. Official examples (MIT): github.com/scia-garage/open-api-adm-jupyter
(Python notebook) and github.com/scia-garage/open-api-adm-dotnet (C#). SCIA FAQ "ADM API with Python".

## Setup (Windows)
1. Install SCIA Engineer, run it once with a valid licence.
2. 64-bit Python 3.x, `pip install pythonnet psutil` (SCIA's notebook pins pythonnet 3.0.5, psutil 7.0).
3. Find the version key in regedit: HKCU\Software\SCIA\ESA\<version>\Admin\Dir (values SYSTEM, Temp).
4. Add references to the ADM dlls and to SCIA.OpenAPI.dll from the installation folder (not the
   OpenAPI_dll subfolder copy). scripts/scia_openapi_demo.py does this.

## Flow (scripts/scia_openapi_demo.py)
ADM model -> materials -> parametric cross-section (UnitsNet lengths) -> StructuralPointConnection ->
StructuralCurveMember -> StructuralPointSupport with Constraint (Rigid/Free) -> load group -> load cases
-> StructuralCurveAction -> StructuralLoadCombination (ULS, linear) -> ValidateModel -> check that no SCIA process is running and create an isolated demo directory -> Environment.RunSCIAEngineer
-> PrepareBasicEmptyFile -> OpenProject -> CreateAdmObject for every element ->
RefreshModel_ToSCIAEngineer -> RunCalculation -> InitializeResultsAPI -> ResultKey (load case, beam,
eFemBeamInnerForces / eFemBeamDeformation) -> LoadResult -> CSV. Same calls, names and order as the official notebook
(checked against scia-garage/open-api-adm-jupyter, 2025-09); values come back in SI units (N, N.m, m).
The notebook reuses the section count of the forces result for the deformation result; the demo
reads it per result.

## Contour pictures
OpenAPI gives numbers, not SCIA's contour pictures. Pictures for a report come from SCIA itself
(Save image to file), see results-contours.md; never redraw contours from API numbers and present
them as SCIA output.

## Limits and cautions
- Windows only; one SCIA instance. Save your work and close SCIA normally first. The demo refuses
  to run if a SCIA process is already present; it never kills an existing session.
- The demo uses a unique temporary subdirectory when the configured Temp directory exists, or a
  unique OS temporary directory otherwise. It never clears the shared SCIA Temp directory. The
  demo directory is retained for inspection; remove it manually only after SCIA has exited.
- OpenAPI cannot attach to a SCIA window the user opened by hand.
- Licence: OpenAPI use on student licences is not confirmed; test before relying on it.
- For a big model, build geometry by SAF and use the API only for calculation and results.
- Third-party projects: LLSM (github.com/Quincy987/LLSM) drives SCIA 24.0 from an LLM through an MCP
  server (rectangular sections, no slabs at the time of writing, no licence file); read it for ideas,
  do not copy code from it.
