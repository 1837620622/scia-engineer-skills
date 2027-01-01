# Coursework and client models: from drawing to delivery

## 1. Read the drawings
- List every grid line with its label and the dimension to the next one; add them up and compare
  with the overall dimension. Skipped letters (I, O) are common in grid naming.
- Levels: floor-to-floor heights, roof level, parapet (not structural), ridge height of sloped roofs.
- Where columns stop: voids, atriums, long-span halls, cantilevered blocks, columns standing on beams.
- Roof: flat slab, sloped plates, a long-span hall roof (often steel trusses or beams; model as beams
  with a section and say so).
- Anything unreadable or contradictory goes in `todo` and back to the client as one short question.

## 2. Assumptions to state when nothing is given (typical RC frame coursework)
- concrete C30/37, columns 500x500, main beams span/12 deep (e.g. 300x600 for 7 m),
  secondary beams span/15, slabs 120-200 mm (span/30 for two-way slabs)
- fixed column bases
- finishes 1.5 kN/m2, imposed load by use (offices 3.0, restaurants 3.0, halls/lobbies 5.0,
  accessible roof as the use below it, non-accessible roof 0.4 kN/m2), snow from the site
These are starting values for a model, not a design; write them as assumptions.

## 3. Build, check, preview
`python scripts/frame_builder.py params.yaml --preview`. Zero errors. Compare the preview plan with
the drawing grid by grid. Compare quantities with a rough take-off (total column length = number of
columns x height).

## 4. In SCIA (Windows)
Open from SAF, Check structure data, Connect members/nodes, review supports, mesh, linear
calculation, results, optional concrete design, engineering report. The `scia-engineer` skill has
the same steps in more detail (its scia-workflow reference).

## 5. Results (only when analysis is part of the job)
Loads and combinations in the params, then in SCIA mesh and Linear calculation.
`python scripts/saf_results.py plan out/<name>_saf.xlsx` lists the pictures (3D displacement, 3D
stress, slab uz, beam My, column N, reactions) with tree paths and settings and writes `results.yaml`.
Fill it from SCIA, `saf_results.py check` until it passes. A too-large displacement means the
structure needs columns or sections, not a smaller picture scale.

## 6. Delivery checklist
- [ ] SAF xlsx (opens in any SCIA version that reads SAF) and the .esa if finished in SCIA
- [ ] the SCIA version and licence type used (student output is marked and stays educational)
- [ ] screenshots: 3D, each storey plan, sections, loads, deflection, moments, reactions
- [ ] for analysis jobs: the contour pictures from results_plan.md and a passing `saf_results.py check`
- [ ] assumption list (from `todo`)
- [ ] for several students: each model differs where their brief differs; check each preview

## Time per model (for planning)
Reading one new drawing set and writing params: 0.5-1 day for a first building, about an hour for a
variant of a known one. Generation: seconds. Opening, connecting, checking and screenshotting in
SCIA: about an hour per model.
