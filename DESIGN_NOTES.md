# Design notes and unresolved decisions

Status: **concept only — not construction-ready**

## Assumptions used for the first model

1. "70 cm wide studs" has been interpreted as **45 x 70 mm studs**, not 700 mm
   timber and not 700 mm stud spacing.
2. The finished outside footprint is 2100 mm across the door wall by 1800 mm
   deep. The 128 mm wall build-up on each side gives a derived clear interior of
   1844 x 1544 mm. The 19 mm ceiling lining reduces the clear height to 1946 mm
   while retaining the existing ceiling attachment elevation.
3. The basement clear height is provisionally 2100 mm. It must be measured at
   the lowest point over the complete cabin footprint.
4. The cabin is modelled as four freestanding walls, with Siberian-larch
   cladding inside and outside. No existing masonry wall is used as part of the
   sauna envelope.
5. Both benches are on the rear wall. The upper bench is 600 mm deep at 900 mm;
   the lower bench is 450 mm deep at 450 mm and sits in front of the upper tier.
   Neither tier has floor legs. Both rest on ledgers fixed to the side walls; the
   upper tier also has a rear-wall ledger. Each supporting block is a full-bay
   nogging fitted between and end-fixed to adjacent studs; blocks are included
   for every stud bay intersected by a ledger.
   Visible bench timber is 28 x 90 mm aspen cut from 2100 mm stock: six upper
   deck boards, one upper front fascia, four lower deck boards and four backrest
   boards. All adjacent boards have 12 mm clear gaps. The backrest starts 150 mm
   above the upper bench and is fixed to vertical supports aligned with the rear
   wall framing.
6. The door is centred on the front wall and opens outward. Its exact product,
   rough opening, threshold and glass specification are not yet selected.
7. Four 70 x 45 mm timber rails are modelled flat against the concrete ceiling
   in a perimeter square. They act as top plates for the four vertical walls.
   Their section, joints, anchors and exact offsets remain provisional.
8. Two 160 mm overall-diameter insulated pipes are shown running front-to-back
   at provisional locations. They are clash markers, not surveyed services.
9. The heater is shown on the front-left and is only a dimensional placeholder.
   Its mounting, safety zone,
   guard, ventilation, controls, sensor and cable route are not approved.
10. The 20 x 45 mm internal wall battens are shown vertically at nominal 600 mm
    spacing, and the ceiling battens run across the ceiling at the same nominal
    spacing. Batten ends stop 20 mm short of junctions, and the cladding has a
    10 mm perimeter gap, to keep the cavity open for drainage and drying. Final
    spacing and orientation must suit the selected cladding and all fixture and
    penetration locations.
11. The wall studs and aligned wall battens remain at nominal 600 mm spacing.
    With 45 mm studs this gives approximately 555 mm clear insulation bays and
    suits common German 575/600 mm flexible mineral-wool formats more efficiently
    than a 400 mm grid. The exact 70 mm-thick product is not yet selected.
12. Mineral wool is modelled as separate snug-fit pieces within each clear stud
    and ceiling-joist bay. Wall pieces are divided around the door header and
    modeled bench/heater blocking; pipe placeholders remain as visible clashes
    rather than being cut out of the insulation.
13. The internal and external finishes are modelled as individual Siberian-larch
    AB Softline tongue-and-groove boards. Each board is nominally
    19 x 90 x 4000 mm with 80 mm cover width. Wall boards run horizontally and
    ceiling boards run front-to-back. The geometry shows flat 80 mm cover strips
    rather than the detailed tongue-and-groove profile. Board attachment, corner
    trims, movement joints and the required substrate remain to be detailed.
    The modeled cutting estimate is 52 lengths inside and 50 outside if optimized
    separately, or 100 lengths when all cuts are combined; the purchasing
    allowance is 110 lengths.

## Measurements needed next

- Basement ceiling height at all four cabin corners and at the centre
- Verify the available footprint against the 2100 x 1800 mm finished outside size
- Centreline, direction, insulated outside diameter and lowest soffit of each
  ceiling pipe; include valves, unions, hangers and other projections
- Positions of basement walls, doors, drains, pipes, ducts and windows
- Intended stud cross-section and spacing
- Exact mineral-wool product, available thickness and cutting width
- Door product or desired clear opening and preferred location
- Exact heater make and model, including control/sensor arrangement
- Available ventilation route into and out of the basement room

## Construction and safety hold points

- The default ceiling build-up is 109 mm above a 1946 mm clear internal height,
  reaching the 2055 mm underside of the ceiling attachment rails. There is no
  spare depth in this stack-up. Pipe clashes or uneven concrete will require a
  lower ceiling, a revised build-up, or a changed cabin position.
- A 1946 mm clear interior is below the 2000 mm minimum stated for some common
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
- Bench ledgers, concealed blocking, connections and the bench frames must be
  sized for the intended occupancy and dynamic loads. Use corrosion-resistant
  fixings suitable for sauna conditions, fix through to the blocking rather
  than relying on cladding, and seal every vapour-barrier penetration.
- The quoted Softline product is sold as facade cladding. Obtain written supplier
  confirmation that it is suitable for the temperature, humidity, emissions and
  resin expectations inside a sauna before using it for the hot-room lining.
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
- ROCKWOOL Flexirock 035: current German timber-frame slab dimensions and fitting
  guidance: <https://www.rockwool.com/de/produkte/flexirock-035/>
