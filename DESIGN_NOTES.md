# Design notes and unresolved decisions

Status: **concept only — not construction-ready**

## Assumptions used for the first model

1. "70 cm wide studs" has been interpreted as **45 x 70 mm studs**, not 700 mm
   timber and not 700 mm stud spacing.
2. The stated 2 x 2 x 2 m dimensions are treated as clear internal dimensions.
3. The basement clear height is provisionally 2100 mm. It must be measured at
   the lowest point over the complete cabin footprint.
4. The cabin is modelled as four freestanding walls, with pine cladding visible
   both inside and outside. No existing masonry wall is used as part of the
   sauna envelope.
5. Both benches are on the rear wall. The upper bench is 600 mm deep at 900 mm;
   the lower bench is 450 mm deep at 450 mm and sits in front of the upper tier.
6. The door is centred on the front wall and opens outward. Its exact product,
   rough opening, threshold and glass specification are not yet selected.
7. Four 70 x 45 mm timber rails are modelled flat against the concrete ceiling
   in a perimeter square. They act as top plates for the four vertical walls.
   Their section, joints, anchors and exact offsets remain provisional.
8. Two 80 mm overall-diameter insulated pipes are shown running left-to-right
   at provisional locations. They are clash markers, not surveyed services.
9. The heater is shown on the front-left and is only a dimensional placeholder.
   Its mounting, safety zone,
   guard, ventilation, controls, sensor and cable route are not approved.

## Measurements needed next

- Basement ceiling height at all four cabin corners and at the centre
- Available footprint and required external maximum dimensions
- Centreline, direction, insulated outside diameter and lowest soffit of each
  ceiling pipe; include valves, unions, hangers and other projections
- Positions of basement walls, doors, drains, pipes, ducts and windows
- Whether the 2 m target is internal or external
- Intended stud cross-section and spacing
- Door product or desired clear opening and preferred location
- Exact heater make and model, including control/sensor arrangement
- Available ventilation route into and out of the basement room

## Construction and safety hold points

- The default ceiling build-up is 105 mm above a 1950 mm clear internal height,
  reaching the 2055 mm underside of the ceiling attachment rails. There is no
  spare depth in this stack-up. Pipe clashes or uneven concrete will require a
  lower ceiling, a revised build-up, or a changed cabin position.
- A 1950 mm clear interior is below the 2000 mm minimum stated for some common
  8 kW wall heaters, including the Harvia SW80 example. Select a heater whose
  instructions explicitly permit the final measured height, or revise the cabin.
- Heater clearances vary materially by model. Do not size the timber guard,
  blocking, benches, air openings, or sensor position from the placeholder.
- The heater manufacturer must confirm that the final cabin volume and height
  suit the selected 8 kW heater. Glazing and other uninsulated surfaces can alter
  the effective volume used for heater sizing.
- Air inlet and outlet sizes and positions must follow the selected heater and
  control-system instructions. Insufficient ventilation can overheat equipment.
- Electrical design and final connection must be completed by the electrician,
  including supply, protective devices, control unit, sensor, lighting and cable
  temperature ratings.
- Fixings into the reinforced-concrete ceiling require a suitable anchor design,
  knowledge of reinforcement/services, and approval for the substrate. The model
  does not specify anchors.
- Timber should not bear directly on a potentially wet tiled floor. The sill
  detail, capillary break, drainage and drying strategy remain unresolved.
- Aluminium foil joints, corners and penetrations require a continuous sealed
  system. The internal battens provide a service space so cladding fixings do not
  unnecessarily perforate the field of the foil.
- Verify the complete assembly against applicable German building, fire,
  electrical and product requirements before construction.

## Manufacturer references reviewed

These are examples establishing that the final heater model matters; they are
not specifications for the placeholder in this model.

- Harvia The Wall SW80, 8 kW: published room range 7–12 m3 and model-specific
  clearances and 2 m minimum room height:
  <https://www.harvia.com/de/produkts/HSW800400M/the-wall-sw80-80-kw-blacksteel>
- Harvia KIP80, 8 kW: a similar-size heater with different published clearance
  values: <https://www.harvia.com/en/products/HBK800230S/kip80-steel>
- EOS Majesty installation instructions: gives heater-specific cabin volume,
  clearance, and air-opening requirements:
  <https://www.eos-sauna.com/fileadmin/user_upload/EOS/pdf/gbaw/englisch/saunaoefen/Majesty_-_MA_en.pdf>
