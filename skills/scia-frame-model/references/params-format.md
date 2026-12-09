# params.yaml format (frame_builder.py)

All lengths and levels in **mm**. Area loads in **kN/m2**, negative = downwards.
Unknown keys are ignored, so comment freely. Errors name the key to fix.

## Top level
| Key | Required | Meaning |
| --- | --- | --- |
| `extends` | no | path of a base YAML to merge over (dicts merge, lists replace) |
| `name`, `description` | name yes | model name (also the output file name) |
| `national_code` | no | SAF Model sheet value, default `EC-Standard-EN` |
| `saf_version` | no | `2.0.0` (default, SCIA Engineer 21.1 and later) or `1.0.5` (SCIA 19.1, 20, 21.0); the CLI flag `--saf-version` overrides it |
| `grids` | yes | grid lines, below |
| `storeys` | yes, >= 2 | list of `{name, level}`; the lowest is the base |
| `materials` | no | list of `{name, type, quality?, unit_mass?, E?, G?, poisson?, thermal?}`; default C30/37 concrete. Leave numbers out to use SCIA library values. `type`: Concrete, Steel, Timber, Aluminium, Masonry, Other |
| `sections` | yes | list, below |
| `defaults` | no | `column_section`, `beam_section`, `slab_thickness`, `slab_material`, `support` |
| `columns`, `beams`, `extra_beams`, `slabs`, `roofs`, `walls` | as needed | below |
| `supports` | no | default fixed supports at all column bases; set `supports: none` (or `[]` / `false`) for no supports |
| `loads` | no | below; omit for geometry only |
| `todo` | no | list of assumptions; printed and written to the batch summary |

## grids
```yaml
grids:
  x: {labels: "1-9", spacing: [6000]}            # one spacing = all bays equal
  y: {labels: {range: A-K, skip: [I]}, spacing: [7200]}
  # or explicit: x: {labels: [1, 2, 3], coords: [0, 6000, 13500]}, origin: 0 (mm) optional
  extra_x: {"1a": -2400}                           # extra line by coordinate
  separator: "/"                                   # point syntax 3/E
```
`labels`: a list, `"1-9"`, `"A-K"`, or `{range: A-K, skip: [I]}`. Number of spacings = labels - 1, or one value.

## Points
| Form | Example | Meaning |
| --- | --- | --- |
| grid ref | `"3/E"`, `"1/2/C"` or `[3, E]` | intersection of x and y grid lines (fractional labels like `1/2` match known axis keys) |
| coordinates | `[12600, 9000]` | plain numbers are mm |
| offset | `{at: "1/A", dx: -2000, dy: 0}` | intersection plus offset |
| with level (3D) | `"3/E@L1"`, `[3, E, L1]`, `{at: "3/E", z: L1, dz: 1500}` | level = storey name or mm |

## Regions
`{x: [3, 5], y: [B, D]}`: rectangle between grid lines, inclusive. Used by `columns.at`, `except`,
`beams.within`, slab `outline`, `openings`.

## sections
```yaml
- {name: C500, shape: rect, h: 500, b: 500, material: C30/37}
- {name: D400, shape: circle, d: 400}
- {name: T1, shape: T Section, params: [600, 300, 150, 250]}   # SAF shape + parameter order
- {name: HEB300, profile: HEB300, form_code: 1, material: S355} # rolled profile from the library
```

## columns (list of rules)
`{at: all | main | region | [points], from: storey, to: storey, section?, except: [points or regions], layer?}`
`all` includes `extra_x` / `extra_y` intersections; use `main` (or `{x: [..], y: [..], main_only: true}`) to place
columns only on the main `grids.x` / `grids.y` lines when `extra_x` / `extra_y` are auxiliary beam/partition lines.
A column from Base to Roof is split at every storey in between.

## beams (list of rules, one per level)
`{level, section?, except: [regions], within: region?, directions: [x, y], also_at: [points], layer?}`
Beams run along grid lines between consecutive column points of that level. A segment whose midpoint
lies strictly inside an `except` region is left out, so the atrium edge beams stay.

## extra_beams
`{from: point3d, to: point3d, level?, section?, type: Beam, name?, hinged: Begin|End|Both}`
`level` is used for points without their own level. Cantilevers: from a grid point to an offset point.

## slabs
`{name?, level, outline: all | main | region | [points], thickness?, material?, openings: [region or points], layer?}`
`main` covers only the main `grids.x` / `grids.y` extent (ignoring outside `extra_x` / `extra_y` lines).
For a void that touches the outer slab boundary (such as a stair shaft against an exterior grid line),
trace a concave outer polygon around the void instead of placing an edge-touching opening.
Give slabs a `name` when loads must target them by name.

## roofs, walls
`{name?, outline: [3D points], thickness, material?, openings?}`. Every corner needs a level
(`"3/E@Roof"` or `{at: "3/E", z: Roof, dz: 1500}`). A plate must be flat: split a hipped roof into
triangles/trapezoids. Walls are vertical plates (type Wall).

## supports
`{at: column_bases | [points], type: Fixed | Hinged | Sliding | Custom, dofs: [6 x Rigid/Free], level?, extra: [points]}`

## loads
```yaml
loads:
  self_weight: true                 # case SW, type Self weight
  combinations: en                  # en | linear | none
  gamma_G: 1.35                     # linear only
  gamma_Q: 1.5
  cases:
    - {name: G2, type: permanent, value: -1.5, on: slabs}
    - {name: Q1, type: variable, load_type: Offices, duration: Short, value: -3.0, on: {level: L1}}
    - {name: S, type: variable, load_type: Snow, value: -0.7, on: roofs}
    - {name: Qt, type: variable, load_type: Domestic, value: -4.0, on: [Terrace]}
```
A case may combine an area load (`value` + `on`), line loads and point loads:
```yaml
    - name: G_facade
      type: permanent
      line: {level: L1, beams: perimeter, value: -8.0}          # kN/m; beams: all | perimeter | interior
      point: {at: ["4/C@Roof", "4/D@Roof"], value: -20.0}      # kN per node
    - name: G_wall
      type: permanent
      line: {along: [["2/A@L1", "2/D@L1"]], value: -6.0}        # every beam lying on these lines
```
`line` and `point` also take a list of such blocks. `perimeter` means beams on the outline of the
column grid at that level (cantilevers are not perimeter).
`on`: `slabs` (all slabs), `roofs`, `{level: name}`, or a list of slab/roof names. (`on` is a YAML 1.1
boolean keyword; the builder accepts it anyway, `target:` is an alias.)
Variable cases get one load group per `load_type` (SCIA's category text, e.g. Domestic, Offices,
Snow, Wind; check the spelling against SCIA's load group dialog if the import complains).
`en` writes two combinations SCIA expands with EN 1990 factors: EN-ULS (STR/GEO) Set B and
EN-SLS Characteristic. `linear` writes ULS = gamma_G G + gamma_Q Q and SLS = G + Q.
