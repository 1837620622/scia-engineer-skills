# Examples

| File | What it shows |
| --- | --- |
| `../skills/scia-frame-model/assets/params.example.yaml` | 2-storey RC frame: atrium void, sloped atrium roof, cantilever balcony, area loads, EN combinations |
| `steel-portal-hall.yaml` | Steel hall: library profiles, pinned bases, sloped rafters from offset points, eaves and ridge beams |
| `variants/` | Batch: one base building and three variants (`python skills/scia-frame-model/scripts/batch.py --variants examples/variants/base.yaml examples/variants/variants.yaml -o jobs`) |

Build one: `python skills/scia-frame-model/scripts/frame_builder.py examples/steel-portal-hall.yaml --preview`
