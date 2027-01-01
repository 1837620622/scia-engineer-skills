# Getting a model into SCIA Engineer

Sources: SCIA BIM training manual (SCIA 25, "Advanced Training integration with BIM Workflows"),
SCIA help 24.0/26.0 (Data exchange), CADS Revit-SCIA link release notes (builds 745, 750).

## No extra licence module needed
Import/export of XML, DNF, FGBM, SAF, Bimplus, BIM Cloud, IFC, IFC compressed, Allplan (IFC), SDS/2,
CEA plant-4D, Stepsteel and graphic formats (jpg, dwg, dxf, pdf) needs no additional module.
The Revit link is module sen.11 (included in the Concept, Professional, Expert and Ultimate editions).
Whether a student licence includes sen.11 is not confirmed; test it before promising it.

## Routes, best first for each input

| Input | Route | Notes |
| --- | --- | --- |
| Dimensions, sketches, coursework brief | SAF written by script | `scripts/saf_writer.py`, or the `scia-frame-model` skill. Works on any OS. |
| SAF from another program (Dlubal, SOFiSTiK, AxisVM, FEM-Design, RISA, Archicad, Allplan ...) | File > Open from > SAF model | "Update from SAF" also exists to merge changes into an open model. |
| Revit with an analytical model | CADS Revit SCIA Engineer Link (free plug-in, Revit ribbon tab CADS) | Revit and SCIA on the same Windows PC; SCIA does not need to be authorised on the Revit side. Only the analytical model transfers, architectural elements do not. Build 750 (Sept 2026): Revit 2026/2027 with SCIA 2027/26.0. Build 745: SCIA 26.0/25.0. Download: scia.net/en/scia-engineer/downloads (SCIA Engineer Plugins). |
| Revit without analytical elements (architectural model) | Ask for an IFC, try SCIA AutoConverter, else rebuild from the plans by script | Walls/floors of an architectural model are often not usable as an analysis model. A .rvt file is binary and needs Revit itself: no script or coding agent reads it. With Revit on hand, export each floor plan to DWG (File > Export > CAD Formats) or the whole model to IFC. |
| IFC | SCIA AutoConverter (IFC -> SAF analytical model) or File > Import > IFC | AutoConverter has a free online SAF viewer, handy to check a SAF without SCIA. |
| DWG/DXF plan | The `scia-frame-model` skill (`cad_extract.py`) reads grids and columns into a draft params.yaml; or import as a background drawing in SCIA and draw over it | DWG uses the free ODA File Converter or a local Windows AutoCAD `accoreconsole.exe` fallback (otherwise save as DXF in CAD). One Chinese DWG often holds several plans side by side; the script lists them with detected titles/sizes and picks one with `--plan`. |
| Tekla, Archicad | Tekla link (BIM links module), Archicad SCIA add-on (exports via SAF) | |
| Existing .esa to modify by script | ESA XML (File > Update from > XML) or the OpenAPI | senpy: SCIA add-on that writes SCIA XML from Python (nodes, beams, supports). |

## Version rules
- A project saved in a newer SCIA does not open in an older one. Ask which version the client runs.
- Student licence projects do not open in a commercial licence (and results carry a Student mark).
- SAF itself is version independent; when the client's version is unknown deliver the SAF too.
