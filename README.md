# Basement sauna concept

Parametric concept model for a small timber-framed sauna in a tiled basement
room in Germany. The current model is deliberately provisional: dimensions and
heater-specific safety requirements still need to be confirmed.

## Open the model

```bash
freecad sauna.FCStd
```

The model tree separates framing, envelope layers, benches, heater placeholders,
and reference geometry. Every generated solid is a normal editable FreeCAD box.
The materials use distinct colours and graduated transparency so the layered
construction remains visible. The `Inputs` spreadsheet records the controlling
dimensions and assumptions.

## Rebuild generated files

```bash
./scripts/build.sh
```

This regenerates:

- `sauna.FCStd`
- `output/cutlist.csv`
- `output/member_schedule.csv`
- `output/quantities.csv`
- `output/design_checks.csv`
- `output/sauna.step`
- `output/sauna.obj`

The STEP and OBJ exchange files are intentionally ignored by Git.

Validate an existing generated model with:

```bash
./scripts/validate.sh
```

Generate a Blender cutaway preview with:

```bash
./scripts/render_preview.sh
```

The render is written to `output/renders/concept.png`. It is a design-review
view, not a photorealistic material specification.

**Important:** rebuilding replaces `sauna.FCStd`. Manual FreeCAD edits should be
committed before a rebuild and reflected back into `parameters.json` or
`src/build_model.py` if they are intended to survive regeneration.

## Current concept

- Finished outside footprint: 2100 x 1800 mm
- Derived clear internal cabin: 1844 x 1544 x 1946 mm
- Provisional reinforced-concrete ceiling height: 2100 mm
- Four freestanding walls on the existing tiled floor
- 45 x 70 mm timber studs at nominal 600 mm centres
- Four 70 x 45 mm rails fixed flat beneath the concrete in a perimeter square;
  these act as the wall top plates
- 70 mm mineral wool modelled as individual wall and ceiling bay fills, cut
  around framing and blocking
- Aluminium vapour barrier
- Discrete 20 x 45 mm internal service/ventilation battens at nominal 600 mm
  spacing, with open ends for cavity drainage and drying
- Individual Siberian-larch AB Softline tongue-and-groove boards internally and
  externally: 19 x 90 x 4000 mm, with 80 mm cover width. Wall boards run
  horizontally; ceiling boards run front-to-back.
- The modeled cutting estimate is 52 four-metre boards for the interior and 50
  for the exterior if ordered separately, or 100 when all cuts are optimized
  together. The schedule recommends 110 boards including a 10% allowance.
- Two full-width tiered benches supported without floor legs on wall ledgers,
  with full-clear-bay blocking end-fixed between studs behind every ledger
- Bench tops, upper fascia and backrest from fifteen 28 x 90 x 2100 mm aspen
  boards, trimmed to fit and spaced 12 mm apart
- 700 x 1900 mm outward-opening door placeholder
- 8 kW wall-mounted heater placeholder on the left wall near the door
- Two 160 mm diameter insulated ceiling-pipe placeholders running front-to-back,
  awaiting measured positions and sizes

See [DESIGN_NOTES.md](DESIGN_NOTES.md) before treating any part of the concept as
construction information.
