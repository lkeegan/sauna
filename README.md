# Sauna

Todo:

- consider solid bottom plates, maybe with continuous rubber underneath
  - then there is a solid starting point at the bottom
  - also something to contain the insulation from the bottom
  - and a bottom for the door frame
  - BUT: floor is not flat, and exposes more wood to get wet from floor contact
- consider adding in/out aeration vents
  - should be framed to make it easy to seal around
  - heater specs define them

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

Draw the assembly manual after every change of the design:

```bash
./scripts/manual.sh
```

It writes `output/assembly_manual.pdf`: cutting lists, cutting plans and 23
building steps with the sizes and positions of all parts, taken directly from
the model. The texts are in `src/manual_steps.py`. It needs Python with
matplotlib and takes one to two minutes.

## Current concept

- Finished outside footprint: 2296 x 1800 mm
- Derived clear internal cabin: 2044 x 1548 x 2018 mm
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
- Two framed air openings as in Harvia's manual, under the heater and in the
  opposite corner; sliding covers can be added
- Four stud walls on the existing tiled floor
- 44 x 74 mm timber studs spaced evenly at up to 400 mm centres, with
  three studs at each corner and a diagonal board let into the back and side walls
- 74 x 44 mm plates fixed to the concrete ceiling inside the stud line, with the
  studs screwed to them sideways, and ceiling joists fixed to the studs with angle brackets
- 70 mm mineral wool modelled as individual wall and ceiling bay fills, cut
  around framing and blocking
- Aluminium vapour barrier
- Discrete 24 x 48 mm internal service/ventilation battens at up to 400 mm
  centres on the walls, each in front of a stud, and 550 mm on the ceiling, with open ends for cavity drainage and drying
- Individual spruce/fir tongue-and-groove boards inside and on the outside of the
  front and side walls: 14 x 121 mm with 111 mm cover width. Wall boards
  run horizontally; ceiling boards run front-to-back. The back wall has a
  breathable membrane outside instead.
- The quantities list 20 packs of seven 3 m boards, including a 10%
  allowance, for about EUR 760
- `SHOPPING_LIST.md` lists products, prices and shops
- Two tiered benches, supported without floor legs on wall ledgers,
  with full-clear-bay blocking end-fixed between studs behind every ledger
- A step to the lower bench in the corner beside the door, built like a short bench
  with a wall ledger and two legs
- Bench tops, upper fascia and backrest from eighteen 28 x 90 x 2100 mm
  natural aspen boards, trimmed to fit and spaced 12 mm apart
- Outward-opening door for the 700 x 1900 mm opening: 44 mm insulated timber
  frame, spruce boards on both faces aligned with the walls, 72 mm thick, on two
  galvanised strap hinges with adjustable pins, with an outside
  roller latch, a push-in seal in the door stops and a 300 x 480 mm safety-glass window. `door.open_angle` sets how far open it is drawn.
- Dimmable white and colour LED strip behind the backrest, shining out on all four sides, switched by the heater control
- Harvia Spirit SP60FC, 6 kW, on the front wall left of the door, with its safety
  distances, wall-hung timber guard, sensor, Fenix panel and power unit

See [DESIGN_NOTES.md](DESIGN_NOTES.md) before treating any part of the concept as
construction information.
