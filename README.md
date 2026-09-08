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
The `Inputs` spreadsheet records the controlling dimensions and assumptions.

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

- Clear internal cabin: 2000 x 2000 x 1950 mm
- Provisional reinforced-concrete ceiling height: 2100 mm
- Four freestanding walls on the existing tiled floor
- 45 x 70 mm timber studs at nominal 600 mm centres
- Four 70 x 45 mm rails fixed flat beneath the concrete in a perimeter square;
  these act as the wall top plates
- 70 mm mineral wool in walls and ceiling
- Aluminium vapour barrier
- 20 mm internal service/ventilation battens
- 15 mm pine cladding internally and externally on walls
- Two full-width tiered benches along the rear wall
- 700 x 1900 mm outward-opening door placeholder
- 8 kW wall-mounted heater placeholder on the left wall near the door
- Two insulated ceiling-pipe placeholders awaiting measured positions and sizes

See [DESIGN_NOTES.md](DESIGN_NOTES.md) before treating any part of the concept as
construction information.
