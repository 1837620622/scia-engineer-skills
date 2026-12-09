# SAF import and model problems

| Symptom | Cause | Fix |
| --- | --- | --- |
| Sheet or column ignored on import | Header text differs from the SAF spec (case, spaces, units in brackets) | Use the headers in assets/saf-2.0.0-headers.json, or export an empty SCIA model to SAF and copy its headers |
| Coordinates 1000x too big | Millimetres written where SAF expects metres | Coordinates in m, section sizes and thickness in mm |
| Material or section shown as unknown / mapping dialog | Quality name not in SCIA's library | Use library names (C25/30, C30/37; steel in SCIA is written like S 355); map in the import dialog |
| Parametric concrete sections shown under `Ignored` in SAF exchange | Normal in SCIA 24: only `Manufactured` profiles use the mapping table; `Parametric` sections import directly by size | Verify `NotMapped (0)` and green status bar, then click OK |
| Member LCS error | LCS vector parallel to the member axis | saf_writer uses Y by vector for vertical members and Z by vector otherwise |
| 2D member rejected | Not planar, repeated or collinear-only corners, edges count wrong | Split into flat pieces; one Line per corner |
| Beams not connected to slab | Elements only touch geometrically | Run Connect members/nodes; frame_builder also inserts beam nodes on slab edges |
| Calculation: singular matrix / mechanism | Missing support, hinges on both ends of a chain, floating member | saf_check warnings list floating nodes; add supports or remove hinges |
| Combination imported empty | Load case names in the combination do not exist, or a linear combination without factors | Check names; use national_standard for code combinations |
| Decimal comma problems | xlsx written with text numbers | Write numbers as numbers (openpyxl does); never "3,6" strings |
| Opening not cut or geometry check fails on edge void | Opening corners not inside the slab, not in its plane, or collinear with the slab outer edge | Keep same z and strictly inside the outline; for edge-touching voids (e.g. stair shafts along an exterior grid), trace a concave outer slab polygon around the void instead of an Opening |
| Client cannot open the .esa | Saved in a newer SCIA than the client's (26 file in 24) | Rebuild from the SAF in the client's version and save there |
| DWG grid lines or columns missing in cad_extract.py | 天正 (TArch) custom objects are proxies | In 天正: 图形导出 to T3, or explode, then save as DXF again |
| Student/commercial clash | Project saved with a student licence | Deliver the SAF so a commercial user can rebuild the .esa |

When an import keeps failing: build the same object by hand in SCIA, export it to SAF, compare cell by
cell with your file. That is faster than guessing.
