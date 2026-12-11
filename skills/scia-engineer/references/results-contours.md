# Results pictures (contour plots, 云图) and the numbers behind them

**Every contour picture is SCIA's own drawing, saved by SCIA.** The skill never draws a contour:
`saf_preview.py` pictures are model previews, not results. No redrawn, recoloured or retouched result
pictures, no matplotlib contours from exported numbers presented as SCIA output. That way the
pictures look exactly like the official ones (same colour palette, legend, watermark).

Most coursework asks for "stress and displacement contours" (受力云图): a 3D displacement picture, a
3D stress picture, often slab deflection isobands and beam/column internal force diagrams, plus the
extreme values in the text. SCIA draws all of them after a linear calculation. The scripts cannot
calculate: they plan the pictures and check the numbers.

```
python scripts/saf_results.py plan  model_saf.xlsx               # results_plan.md + results.yaml
# ... calculate in SCIA, take the pictures, fill results.yaml from SCIA ...
python scripts/saf_results.py check model_saf.xlsx results.yaml  # reactions vs hand totals, limits, gaps
```

`plan` picks the ULS and SLS combinations from the file, finds the longest beam span between columns
(deflection limit span/250 by default, `--ratio`), and lists every picture with its SCIA tree path,
result case, value and settings. `results.yaml` already holds the expected sum of reactions per load
case (minus the totals of `saf_report.py`). `check` fails while any value or picture is missing, when
a reaction differs by more than 2 % (6 % for self weight, joints are counted twice by hand) or when a
displacement exceeds the limit. Write only checked numbers into a report.

## SCIA versions
`saf_results.py` reads any SAF the other scripts read (1.0.5 to 2.2.0, any exporter, imperial units) and
does not depend on the SCIA version. `--scia-version` only changes the note on where to find the menu.

| SCIA Engineer | Interface | Where the results are |
| --- | --- | --- |
| 19.1, 20, 21, 22, 23, 24, 25 | classic | Main tree > Results (appears after Calculation) |
| 26 / 2026, 2027 | new | Results workstation; same command names, command search finds them |

The commands used here (3D displacement, 3D stress, Supports > Reactions and Resultant of reactions,
Beams > 1D internal forces, 2D Members > 2D displacement / 2D internal forces) carry the same names in
all of them; 3D stress on 2D members exists since 14.1. A student or trial licence calculates and
draws the same pictures (watermarked). OpenAPI (scia_openapi_demo.py) can export the numbers as CSV
instead of reading them from the screen; its licence use on student licences is not confirmed.

## Before results
- Loads and combinations exist (the model is not a geometry-only model). A model-only job has no results.
- Mesh generated, Linear calculation run without errors. The Results item appears in the tree only after
  a calculation; a greyed result means the model changed since: calculate again.
- Combinations: EN-ULS (STR/GEO) Set B for stress and internal forces, EN-SLS Characteristic (or
  quasi-permanent when the brief says so) for displacement. Envelope combinations show the extreme of
  all members, each possibly from another combination: say "envelope" in the caption.

## The pictures (SCIA Engineer 24 to 26, Main tree > Results)

| Picture | Tree | Result case | Value | Settings |
| --- | --- | --- | --- | --- |
| 3D displacement | 3D displacement | SLS | U_total (or u_z) | Selection All, Deformed structure On, Refresh |
| 3D stress | 3D stress | ULS | Basic magnitudes sigma_x (concrete), Principal magnitudes sigma_E (steel, von Mises) | 1D members On, 2D faces On, Deformed structure Off |
| Slab deflection | 2D Members > 2D displacement | SLS | uz | Location In nodes, avg. on macro; Drawing setup 2D: Isobands |
| Slab moments | 2D Members > 2D internal forces | ULS | mx, my (or mxD+ for design) | one storey selected, Isobands |
| Beam moments | Beams > 1D internal forces | ULS | My | Filter type of beam = beam, values on extremes |
| Column forces | Beams > 1D internal forces | ULS | N | Filter type of beam = column |
| Reactions | Supports > Reactions; Resultant of reactions | each load case | Rz | Resultant of reactions gives the sum directly |

3D displacement and 3D stress are made by the post-processor from 1D and 2D results; on a large model
they take a while: select one storey or set Selection Current. Wireframe mode (3D displacement) is
faster for the deformed shape of the whole building.

Concrete is not a von Mises material. For an RC frame show sigma_x (normal stress along the member,
tension and compression) and name it in the caption; use sigma_E only when the brief asks for it.

## 4K export (3840 x 2160), as SCIA recommends
SCIA FAQ "Create high resolution pictures": right-click in the graphic window > **Save image to file**
> choose PNG (or JPG) > in the image properties dialog:
- **Width 3840** px (allowed 10 to 100000). The height follows the aspect ratio of the graphic window,
  so for exactly 3840 x 2160 make the window 16:9 first: maximise SCIA on a 16:9 screen and dock or
  close side panels until the drawing area is 16:9 (check: width / height = 1.778).
- **Anti-aliasing: Super** (smooth lines and isobands).
- JPEG quality 100 when JPG is used; PNG is lossless and preferred.
- **Isoline palette** (the legend) On, coordinate axes as the brief wants.
- Perspective view and rendering give the nicest 3D pictures; turn structure nodes off.
Picture gallery pictures have their own width and height (Picture gallery manager > picture
properties); set 3840 x 2160 there when pictures go through the gallery or the Engineering report.
`saf_results.py check` reads each PNG/JPG/BMP header: width below 3840 fails (`--min-width`),
`--exact-4k` requires exactly 3840 x 2160, other ratios are flagged.

## Making the picture readable
- Drawing setup 2D: Isobands (smooth) for contours, Numbers for values; legend on; same colour scale
  for pictures that are compared.
- Turn off what clutters: node and member labels, supports symbols, load symbols on result pictures.
- Views: one axonometric (3D) plus top view per storey for slabs. Rotate so the extreme is visible.
- Deformed structure: the scale is exaggerated on purpose; state the real value from the legend.
- Save: right-click in the scene > Save image to file (PNG; DWG/DXF also possible), or add to the
  Picture gallery and insert it in the Engineering report (Results picture generator for live images).
- Numbers: Preview (table) of the same result, or the extreme in the legend. Never read a value from
  a colour.

## Hand checks (what `check` does, and what to look at yourself)
- Sum of vertical reactions per load case = total load of that case (saf_report.py).
- Deflection: span/250 (EN 1992 quasi-permanent) as a usual target; a cantilever uses twice its length.
- Beam moment order of magnitude: q L^2/8 simply supported, q L^2/10 to /12 continuous.
- Column N at the base: about tributary area x storeys x (g + q) factored.
- A result far off these (x10) means a missing connection (Connect members/nodes), a load on the wrong
  element, a hinge chain or a unit error.

## When the picture is not what the brief needs
- "3D stress" in a brief for an RC frame usually means a stress picture of the whole frame: 3D stress
  sigma_x on all members is the closest SCIA output. Say which value it is.
- A student licence prints a watermark on every picture; it stays. A trial (TRYOUT) licence works for
  results but its files carry the same limits: tell the client the licence used.
- Large spans with small sections give huge displacements: fix the structure (add columns or beams,
  larger sections) and list the change as an assumption, never scale the picture to hide it.

Sources: SCIA Engineer 24 help (Results basics, 3D stress / strain, 3D displacement), SCIA FAQ
"3D results" and "Export results to a dwg or dxf file", SCIA 24 Basic Concept Training 5.1.
