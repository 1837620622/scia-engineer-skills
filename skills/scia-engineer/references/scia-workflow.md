# Working in SCIA Engineer after the import

Menu names differ between the classic interface and the new interface (SCIA 2026 and later, the
only UI in 2027 releases). Search the command name in SCIA's command search when a path is not where
described. Steps are the same in both.

1. **Project data.** Code (EC-EN plus national annex), materials, structure type (General XYZ for
   3D frames), functionality (switch on Concrete, Steel, Dynamics ... only what is needed).
2. **Import.** File > Open from > SAF model. In the SAF exchange dialog, map any `NotMapped` materials
   or rolled steel (`Manufactured`) sections to SCIA library items (C25/30, C30/37, S 355, HEB300 ...).
   Note: `Parametric` cast-in-place sections (Rectangle, Circle) appear under the `Ignored` tab with
   `NotMapped (0)` and a green status bar in SCIA 24 — this is normal because SCIA imports them directly
   by their parametric dimensions; click OK and check the import log ("Loaded correctly").
3. **Check structure data.** Run it, fix duplicate nodes, zero-length members, members on top
   of each other.
4. **Connect members/nodes.** Connects beams that cross or end on slabs/other members. Without it
   SCIA treats crossing elements as unconnected.
5. **Supports and hinges.** Confirm the base supports and any pinned beam ends.
6. **Loads.** Load cases (self weight is automatic in its own case), area loads on slabs, line loads
   on beams, load groups (permanent, variable with category), combinations (EN-ULS (STR/GEO) Set B,
   EN-SLS characteristic/quasi-permanent) or result classes.
7. **Mesh.** Default 2D element size is usually acceptable for coursework; refine around openings.
8. **Calculate.** Linear calculation. Read warnings: "singular" or "mechanism" = missing support or
   hinge chain; huge deflection = unconnected member.
9. **Results.** 1D internal forces (N, Vz, My), deformations, 2D internal forces (mx, my, mxy),
   reactions. Check the sum of reactions against total load by hand.
10. **Design checks** (only if asked): Concrete (required reinforcement As,req for beams/columns/slabs),
    Steel code check (EN 1993 unity checks).
11. **Report.** Engineering report: model pictures, materials, sections, load cases, combinations,
    results pictures, check tables. Export to PDF/DOCX.

## Screenshots a coursework delivery usually needs
3D view of the model, each storey plan with grid labels, section list, load case pictures, deflection
plot, My diagram of main beams, reactions table. Name them and number them.

## Quick hand checks
- total vertical reaction = self weight + sum of (area load x area) per load case
- midspan moment of a simply supported beam ~ q L^2 / 8, continuous beam ~ q L^2 / 10 to / 12
- deflection limit span/250 (quasi-permanent) is a common target in EN 1992
