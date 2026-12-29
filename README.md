# Basement sauna concept

Parametric concept model for a small timber-framed sauna in a tiled basement
room in Germany. The current model is deliberately provisional: dimensions and
heater-specific safety requirements still need to be confirmed.

## Open the model

```bash
freecad sauna.FCStd
```

The model tree separates framing, envelope layers, benches, heater and guard,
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

- Finished outside footprint: 2296 x 1800 mm
- Derived clear internal cabin: 2040 x 1544 x 2020 mm
- Reinforced-concrete ceiling height: 2280 mm, estimated from photos. The sauna's
  interior height is derived from it (`"interior_height": "auto"`) so that the
  sauna ceiling passes below the water pipes.
- Existing basement room (Wasch-/Trockenraum) modelled at 5440 x 3500 mm with
  three doors and one window; opening positions are scaled from the floor plan
- Shower, a proposed 800 x 450 mm sink, floor drain, radiator, two ceiling lights
  and the hot/cold water pipes in that room, estimated from photos. The 100 mm
  insulated ceiling pipes pass above the sauna ceiling and through openings in
  the cladding above the front and back walls.
- Sauna provisionally placed 200 mm off the east wall, to clear the water pipes,
  and 2060 mm from the north wall with its door facing west; move it with
  `basement_room.sauna_position`
- Side cladding extended to the masonry, closing the 200 mm gap behind the sauna
- No bottom plates: studs stand on solid rubber pads, and walls and door end 20 mm
  above the floor all round (`wall.floor_gap`), which also ventilates the cabin
- Four freestanding walls on the existing tiled floor
- 45 x 70 mm timber studs spaced evenly at up to about 600 mm centres, with
  three studs at each corner and a diagonal board let into the back and side
  walls and the ceiling
- Uninterrupted 70 x 45 mm top plates on all four walls, below the pipes, with
  the ceiling joists resting on them; the sauna stands free, 20 mm below the
  concrete, and is not fixed to it
- 70 mm mineral wool modelled as individual wall and ceiling bay fills, cut
  around framing and blocking
- Aluminium vapour barrier
- Discrete 20 x 45 mm internal service/ventilation battens at nominal 600 mm
  spacing, with open ends for cavity drainage and drying
- Individual Siberian-larch AB Softline tongue-and-groove boards internally and
  externally: 19 x 90 x 4000 mm, with 80 mm cover width. Wall boards run
  horizontally; ceiling boards run front-to-back.
- The modeled cutting estimate is 59 four-metre boards for the interior and 61
  for the exterior if ordered separately, or 117 when all cuts are optimized
  together. The schedule recommends 129 boards including a 10% allowance.
- Two tiered benches, the lower one notched around the heater, supported without floor legs on wall ledgers,
  with full-clear-bay blocking end-fixed between studs behind every ledger
- Bench tops, upper fascia and backrest from fifteen 28 x 90 x 2100 mm aspen
  boards, trimmed to fit and spaced 12 mm apart
- Outward-opening door for the 700 x 1900 mm opening: 45 mm insulated timber
  frame, larch boards on both faces aligned with the walls, 83 mm thick, on two
  galvanised strap hinges with adjustable pins, with an outside
  roller latch, a push-in seal in the door stops and a 300 x 480 mm safety-glass window. `door.open_angle` sets how far open it is drawn.
- Harvia Spirit SP60FC, 6 kW, on the left wall near the door, with its safety
  distances, timber guard, sensor, Fenix panel and power unit

See [DESIGN_NOTES.md](DESIGN_NOTES.md) before treating any part of the concept as
construction information.
