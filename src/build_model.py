"""Generate the preliminary FreeCAD sauna model and material schedules."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import FreeCAD as App
import Mesh
import Part


ROOT = Path(__file__).resolve().parents[1]
PARAMETERS_PATH = ROOT / "parameters.json"
MODEL_PATH = ROOT / "sauna.FCStd"
OUTPUT_DIR = ROOT / "output"


COLORS = {
    "framing": (0.76, 0.58, 0.36),
    "blocking": (0.63, 0.42, 0.22),
    "insulation": (0.48, 0.63, 0.32),
    "foil": (0.75, 0.78, 0.82),
    "membrane": (0.45, 0.50, 0.55),
    "batten": (0.68, 0.50, 0.29),
    "cladding_inside": (0.95, 0.84, 0.64),
    "cladding_outside": (0.91, 0.78, 0.56),
    "bench": (0.93, 0.75, 0.49),
    "heater": (0.20, 0.22, 0.24),
    "guard": (0.86, 0.68, 0.42),
    "hinge": (0.70, 0.73, 0.76),
    "seal": (0.15, 0.15, 0.15),
    "roller": (0.93, 0.92, 0.88),
    "control_white": (0.96, 0.96, 0.96),
    "person": (0.42, 0.56, 0.72),
    "reference": (0.85, 0.20, 0.16),
    "room_wall": (0.62, 0.62, 0.60),
    "room_floor": (0.72, 0.74, 0.75),
    "room_door": (0.55, 0.40, 0.28),
    "room_window": (0.55, 0.78, 0.90),
    "sanitary": (0.95, 0.95, 0.96),
    "light": (0.98, 0.93, 0.60),
    "hot_water": (0.85, 0.25, 0.18),
    "cold_water": (0.15, 0.40, 0.85),
}

TRANSPARENCY = {
    "framing": 25,
    "blocking": 45,
    "insulation": 75,
    "foil": 82,
    "membrane": 60,
    "batten": 35,
    "cladding_inside": 50,
    "cladding_outside": 65,
    "bench": 15,
    "heater": 20,
    "guard": 20,
    "hinge": 0,
    "seal": 0,
    "control_white": 0,
    "roller": 0,
    "person": 0,
    "reference": 85,
    "room_wall": 70,
    "room_floor": 0,
    "room_door": 30,
    "room_window": 50,
    "sanitary": 0,
    "light": 0,
    "hot_water": 0,
    "cold_water": 0,
}


def wall_build_up(parameters: dict) -> float:
    wall = parameters["wall"]
    return (
        wall["internal_cladding_thickness"]
        + wall["internal_batten_depth"]
        + wall["stud_depth"]
        + wall["external_cladding_thickness"]
    )


def ceiling_build_up(parameters: dict) -> float:
    wall = parameters["wall"]
    return wall["internal_cladding_thickness"] + wall["internal_batten_depth"] + parameters["ceiling"]["joist_depth"]


def ceiling_pipe_soffit(parameters: dict) -> float:
    pipes = parameters["basement_room"]["water_pipes"]
    return parameters["room"]["basement_clear_height"] - pipes["ceiling_clearance"] - pipes["ceiling_insulated_diameter"]


def ceiling_plate_underside(parameters: dict) -> float:
    return parameters["room"]["basement_clear_height"] - parameters["ceiling_plate"]["depth"]


def stud_top(parameters: dict) -> float:
    """Studs run up past the ceiling plates, which lie against their inner faces."""
    return parameters["room"]["basement_clear_height"] - parameters["ceiling_plate"]["stud_gap_to_concrete"]


def load_parameters() -> dict:
    with PARAMETERS_PATH.open(encoding="utf-8") as stream:
        parameters = json.load(stream)
    room = parameters["room"]
    build_up = wall_build_up(parameters)
    room["interior_width"] = room["outer_width"] - 2 * build_up
    room["interior_depth"] = room["outer_depth"] - 2 * build_up
    if min(room["interior_width"], room["interior_depth"]) <= 0:
        raise ValueError("Finished outer dimensions are too small for the wall build-up")
    if room["interior_height"] == "auto":
        # Highest ceiling, in whole millimetres, whose build-up clears the pipes and ceiling plates.
        limit = min(
            ceiling_pipe_soffit(parameters) - parameters["ceiling"]["pipe_clearance"],
            ceiling_plate_underside(parameters),
        )
        room["interior_height"] = math.floor(limit - ceiling_build_up(parameters))
    door = parameters["door"]
    if room["interior_height"] <= door["height"] + parameters["wall"]["internal_batten_end_clearance"]:
        raise ValueError(f"Interior height {room['interior_height']:.0f} mm leaves no room above the {door['height']:.0f} mm door")
    if door.get("position") == "centered":
        door["x"] = (room["interior_width"] - door["width"]) / 2 + door.get("offset_from_centre", 0)
    elif "x" not in door:
        raise ValueError("Door requires either position='centered' or an x coordinate")
    return parameters


def rectangles_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    """Compare (x_min, y_min, x_max, y_max) rectangles; touching edges do not overlap."""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def safe_name(value: str) -> str:
    return "".join(character if character.isalnum() else "_" for character in value)


class ModelBuilder:
    def __init__(self, parameters: dict):
        self.p = parameters
        self.doc = App.newDocument("SaunaConcept")
        self.groups: dict[str, object] = {}
        self.solids: list[object] = []
        self.cut_parts: list[dict] = []
        self.braces: dict[str, tuple] = {}
        self.ceiling_plates: list[tuple] = []
        self.bench_supports: list[tuple] = []  # ledgers and the side wall blocks behind them
        self.quantities: list[dict] = []
        self.checks: list[dict] = []
        self.wall_insulation_area = 0.0
        self.ceiling_upper_insulation_area = 0.0
        self.door_foil_area = 0.0
        self.ceiling_insulation_area = 0.0
        self.internal_cladding_cut_lengths: list[float] = []
        self.external_cladding_cut_lengths: list[float] = []

    def group(self, name: str, label: str | None = None):
        group = self.doc.addObject("App::DocumentObjectGroup", safe_name(name))
        group.Label = label or name
        self.groups[name] = group
        return group

    def add_box(
        self,
        group_name: str,
        name: str,
        xyz: tuple[float, float, float],
        size: tuple[float, float, float],
        *,
        category: str,
        material: str,
        color: str,
        cut_length: float | None = None,
        section: str = "",
        notes: str = "",
        transparency: int | None = None,
        count_in_cutlist: bool = False,
        shape=None,
    ):
        """Add a box, or a fixed shape in global coordinates when one is given."""
        if min(size) <= 0:
            raise ValueError(f"Non-positive size for {name}: {size}")
        if shape is None and group_name in ("Framing", "Blocking", "Insulation"):
            shape = self.notched_for_braces(xyz, size)
        if shape is None and group_name in ("Foil", "InternalCladding", "ExternalCladding"):
            shape = self.cut_for_air_openings(xyz, size)
        obj = self.doc.addObject("Part::Feature" if shape else "Part::Box", safe_name(name))
        obj.Label = name
        if shape:
            obj.Shape = shape
        else:
            obj.Length, obj.Width, obj.Height = size
        obj.Placement.Base = App.Vector(*xyz)
        obj.addProperty("App::PropertyString", "Category", "Schedule")
        obj.addProperty("App::PropertyString", "Material", "Schedule")
        obj.addProperty("App::PropertyString", "Assembly", "Schedule")
        obj.addProperty("App::PropertyString", "NominalSection", "Schedule")
        obj.addProperty("App::PropertyString", "Notes", "Schedule")
        obj.addProperty("App::PropertyBool", "CountInCutlist", "Schedule")
        obj.Category = category
        obj.Material = material
        obj.Assembly = group_name
        obj.NominalSection = section
        obj.Notes = notes
        obj.CountInCutlist = count_in_cutlist
        if obj.ViewObject is not None:
            obj.ViewObject.ShapeColor = COLORS[color]
            obj.ViewObject.LineColor = tuple(channel * 0.55 for channel in COLORS[color])
            obj.ViewObject.Transparency = TRANSPARENCY[color] if transparency is None else transparency
        self.groups[group_name].addObject(obj)
        self.solids.append(obj)
        if count_in_cutlist:
            self.cut_parts.append(
                {
                    "mark": name,
                    "assembly": group_name,
                    "category": category,
                    "material": material,
                    "section_mm": section,
                    "cut_length_mm": round(cut_length or max(size), 1),
                    "quantity": 1,
                    "notes": notes,
                }
            )
        return obj

    def add_cylinder(
        self,
        group_name: str,
        name: str,
        xyz: tuple[float, float, float],
        direction: tuple[float, float, float],
        length: float,
        diameter: float,
        *,
        category: str,
        material: str,
        color: str,
        notes: str = "",
        transparency: int | None = None,
    ):
        obj = self.doc.addObject("Part::Cylinder", safe_name(name))
        obj.Label = name
        obj.Radius = diameter / 2
        obj.Height = length
        obj.Placement = App.Placement(
            App.Vector(*xyz),
            App.Rotation(App.Vector(0, 0, 1), App.Vector(*direction)),
        )
        obj.addProperty("App::PropertyString", "Category", "Schedule")
        obj.addProperty("App::PropertyString", "Material", "Schedule")
        obj.addProperty("App::PropertyString", "Assembly", "Schedule")
        obj.addProperty("App::PropertyString", "Notes", "Schedule")
        obj.Category = category
        obj.Material = material
        obj.Assembly = group_name
        obj.Notes = notes
        if obj.ViewObject is not None:
            obj.ViewObject.ShapeColor = COLORS[color]
            obj.ViewObject.LineColor = tuple(channel * 0.55 for channel in COLORS[color])
            obj.ViewObject.Transparency = TRANSPARENCY[color] if transparency is None else transparency
        self.groups[group_name].addObject(obj)
        self.solids.append(obj)
        return obj

    def add_inputs_sheet(self):
        sheet = self.doc.addObject("Spreadsheet::Sheet", "Inputs")
        sheet.Label = "Inputs — edit source values in parameters.json"
        rows = [
            ("Finished outer width", self.p["room"]["outer_width"], "mm", "OuterWidth"),
            ("Finished outer depth", self.p["room"]["outer_depth"], "mm", "OuterDepth"),
            ("Derived clear interior width", self.p["room"]["interior_width"], "mm", "InteriorWidth"),
            ("Derived clear interior depth", self.p["room"]["interior_depth"], "mm", "InteriorDepth"),
            ("Interior height", self.p["room"]["interior_height"], "mm", "InteriorHeight"),
            ("Basement clear height", self.p["room"]["basement_clear_height"], "mm", "BasementHeight"),
            ("Basement room length, north-south", self.p["basement_room"]["length_north_south"], "mm", "BasementRoomLength"),
            ("Basement room width, east-west", self.p["basement_room"]["width_east_west"], "mm", "BasementRoomWidth"),
            ("Basement room wall thickness", self.p["basement_room"]["wall_thickness"], "mm", "BasementWallThickness"),
            ("Sauna offset from north wall", self.p["basement_room"]["sauna_position"]["offset_from_north_wall"], "mm", "SaunaOffsetNorth"),
            ("Sauna gap to east wall", self.p["basement_room"]["sauna_position"]["gap_to_east_wall"], "mm", "SaunaGapEast"),
            ("Water pipe wall-run height", self.p["basement_room"]["water_pipes"]["wall_run_height"], "mm", "WaterPipeHeight"),
            ("Water pipe riser from north wall", self.p["basement_room"]["water_pipes"]["riser_from_north_wall"], "mm", "WaterPipeRiser"),
            ("Bare water pipe diameter", self.p["basement_room"]["water_pipes"]["bare_diameter"], "mm", "WaterPipeDiameter"),
            ("Insulated ceiling pipe diameter", self.p["basement_room"]["water_pipes"]["ceiling_insulated_diameter"], "mm", "CeilingPipeDiameter"),
            ("Stud width", self.p["wall"]["stud_width"], "mm", "StudWidth"),
            ("Stud depth", self.p["wall"]["stud_depth"], "mm", "StudDepth"),
            ("Nominal stud spacing", self.p["wall"]["stud_spacing"], "mm", "StudSpacing"),
            ("Internal cladding", self.p["wall"]["internal_cladding_thickness"], "mm", "InsideCladding"),
            ("Internal batten depth", self.p["wall"]["internal_batten_depth"], "mm", "BattenDepth"),
            ("Internal batten width", self.p["wall"]["internal_batten_width"], "mm", "BattenWidth"),
            ("Nominal internal batten spacing", self.p["wall"]["internal_batten_spacing"], "mm", "BattenSpacing"),
            ("Internal batten end clearance", self.p["wall"]["internal_batten_end_clearance"], "mm", "BattenEndClearance"),
            ("Internal cladding perimeter gap", self.p["wall"]["internal_cladding_perimeter_gap"], "mm", "CladdingPerimeterGap"),
            ("Insulation depth", self.p["wall"]["insulation_depth"], "mm", "InsulationDepth"),
            ("External cladding", self.p["wall"]["external_cladding_thickness"], "mm", "OutsideCladding"),
            ("Floor gap under walls and door", self.p["wall"]["floor_gap"], "mm", "FloorGap"),
            ("Cladding board width", self.p["wall"]["cladding_board_width"], "mm", "CladdingBoardWidth"),
            ("Cladding cover width", self.p["wall"]["cladding_cover_width"], "mm", "CladdingBoardCover"),
            ("Cladding longest stock length", max(pack["length"] for pack in self.p["wall"]["cladding_stock"]), "mm", "CladdingBoardStockLength"),
            ("Door width", self.p["door"]["width"], "mm", "DoorWidth"),
            ("Door height", self.p["door"]["height"], "mm", "DoorHeight"),
            ("Upper bench height", self.p["benches"]["upper_height"], "mm", "UpperBenchHeight"),
            ("Lower bench height", self.p["benches"]["lower_height"], "mm", "LowerBenchHeight"),
            ("Bench board section", f"{self.p['benches']['slat_thickness']}x{self.p['benches']['slat_width']}", "mm", "BenchBoardSection"),
            ("Bench board stock length", self.p["benches"]["board_stock_length"], "mm", "BenchBoardStockLength"),
            ("Bench board gap", self.p["benches"]["slat_gap"], "mm", "BenchBoardGap"),
            ("Bench support", self.p["benches"]["support"].replace("_", " "), "", "BenchSupport"),
            ("Heater model", self.p["heater"]["model"], "", "HeaterModel"),
            ("Heater power", self.p["heater"]["power_kw"], "kW", "HeaterPower"),
            ("Ceiling plate width", self.p["ceiling_plate"]["width"], "mm", "CeilingPlateWidth"),
            ("Ceiling plate depth", self.p["ceiling_plate"]["depth"], "mm", "CeilingPlateDepth"),
            ("Gap between studs and concrete", self.p["ceiling_plate"]["stud_gap_to_concrete"], "mm", "StudGap"),
        ]
        sheet.set("A1", "Parameter")
        sheet.set("B1", "Value")
        sheet.set("C1", "Unit")
        sheet.set("D1", "Status")
        sheet.setStyle("A1:D1", "bold", "add")
        for index, (label, value, unit, alias) in enumerate(rows, start=2):
            sheet.set(f"A{index}", label)
            sheet.set(f"B{index}", str(value))
            sheet.set(f"C{index}", unit)
            sheet.set(f"D{index}", "provisional")
            sheet.setAlias(f"B{index}", alias)
        sheet.setColumnWidth("A", 220)
        sheet.setColumnWidth("B", 90)
        sheet.setColumnWidth("C", 70)
        sheet.setColumnWidth("D", 100)

    @staticmethod
    def evenly_spaced(first: float, last: float, spacing: float) -> list[float]:
        """Members at both ends and evenly between them, never farther apart than the spacing."""
        bays = max(1, math.ceil((last - first) / spacing - 1e-9))
        return [first + index * (last - first) / bays for index in range(bays + 1)]

    @classmethod
    def stud_positions(cls, span: float, stud_width: float, spacing: float) -> list[float]:
        return cls.evenly_spaced(0.0, span - stud_width, spacing)

    def pipe_opening(self) -> tuple[float, float, float] | None:
        """Return (x_start, x_end, z_bottom) of the front/back wall opening for the ceiling pipes.

        The opening runs up to the concrete. None means that the pipes miss the
        cabin or run along a side wall, which build_room_services reports.
        """
        pipes = self.p["basement_room"]["water_pipes"]
        clearance = self.p["ceiling"]["pipe_clearance"]
        centre = pipes["riser_from_north_wall"] - self.p["basement_room"]["sauna_position"]["offset_from_north_wall"] - wall_build_up(self.p)
        half = pipes["ceiling_spacing"] / 2 + pipes["ceiling_insulated_diameter"] / 2 + clearance
        if centre - half < 0 or centre + half > self.p["room"]["interior_width"]:
            return None
        return centre - half, centre + half, ceiling_pipe_soffit(self.p) - clearance

    def wall_pipe_slots(self) -> tuple[float, dict[str, list[tuple[float, float]]]]:
        """Return the slot start and the slot heights in each side wall extension for the wall pipes."""
        pipes, position = self.p["basement_room"]["water_pipes"], self.p["basement_room"]["sauna_position"]
        bare, clearance = pipes["bare_diameter"], self.p["rear_closure"]["pipe_clearance"]
        build_up = wall_build_up(self.p)
        masonry = self.p["room"]["interior_depth"] + build_up + position["gap_to_east_wall"]
        cold_end = pipes["riser_from_north_wall"] + pipes["ceiling_spacing"] / 2 + pipes["cold_stub_past_riser"]
        hot_end = pipes["riser_from_north_wall"] - pipes["ceiling_spacing"] / 2
        runs = ((pipes["wall_run_height"] - pipes["wall_spacing"] / 2, cold_end), (pipes["wall_run_height"] + pipes["wall_spacing"] / 2, hot_end))
        left = position["offset_from_north_wall"]
        slots = {
            side: [(z - bare / 2 - clearance, z + bare / 2 + clearance) for z, end in runs if pipes["start_from_north_wall"] < x < end]
            for side, x in (("Left", left), ("Right", left + self.p["room"]["outer_width"]))
        }
        return masonry - pipes["wall_clearance"] - bare - clearance, slots

    def front_stud_positions(self) -> list[float]:
        """Door posts, with the wall on each side of the opening divided evenly, as the battens need."""
        door, wall = self.p["door"], self.p["wall"]
        sw, spacing = wall["stud_width"], wall["stud_spacing"]
        left, right, hinge = door["x"] - sw, door["x"] + door["width"], self.hinge_post_position()
        last = self.p["room"]["interior_width"] - sw
        if self.p["heater"]["wall"] == "front":
            mounts = self.heater_stud_positions()
            if mounts[0] < sw or mounts[1] > left - sw:
                raise ValueError("Heater studs do not fit between the corner and the door; move the heater")
            before = {*self.evenly_spaced(0.0, mounts[0], spacing), *self.evenly_spaced(mounts[1], left, spacing)}
        else:
            before = set(self.evenly_spaced(0.0, left, spacing))
        return sorted({*before, hinge, *self.evenly_spaced(right, last, spacing)})

    def corner_reach(self) -> tuple[float, float]:
        """Distances from the clear interior to the inner and outer faces of the wall studs."""
        wall = self.p["wall"]
        inner = wall["internal_cladding_thickness"] + wall["internal_batten_depth"]
        return inner, inner + wall["stud_depth"]

    def with_corner_studs(self, positions: list[float]) -> list[float]:
        """Extend front or back wall studs to the outer corners, where the side walls butt against them."""
        outer = self.corner_reach()[1]
        return [-outer, *positions, self.p["room"]["interior_width"] + outer - self.p["wall"]["stud_width"]]

    def hinge_post_position(self) -> float:
        """Return the start of the second door post, which doubles the king stud on the hinge side."""
        door, sw = self.p["door"], self.p["wall"]["stud_width"]
        return door["x"] - 2 * sw if door["hinge"] == "left" else door["x"] + door["width"] + sw

    def door_hinge_axis(self) -> tuple[float, float]:
        """Return the hinge axis as (distance beyond the opening edge, distance in front of the wall face).

        The pin plates sit on the studs in a cladding cut-out, centred on the joint
        between the two door posts so that their screws reach both.
        """
        wall, strap = self.p["wall"], self.p["door"]["strap_hinge"]
        return wall["stud_width"], strap["pin_distance"] - wall["external_cladding_thickness"]

    def door_swing_radius(self) -> float:
        """Return the distance from the hinge axis to the farthest corner of the door leaf."""
        door, wall = self.p["door"], self.p["wall"]
        beyond, in_front = self.door_hinge_axis()
        reach = beyond + door["width"] - door["edge_gap"]
        thickness = wall["external_cladding_thickness"] + door["frame_depth"] + wall["internal_cladding_thickness"]
        return max(
            math.hypot(reach, in_front + wall["external_cladding_thickness"]),
            math.hypot(reach - door["core_inset"], in_front + thickness),
        )

    def joist_positions(self) -> list[float]:
        """Joists in line with front wall studs; the outer two lie against the side wall studs.

        Wide gaps, such as the one over the door, get joists in between. Of the two
        posts on the hinge side of the door, only the hinge post has a joist.
        """
        door, width, joist, inner = self.p["door"], self.p["room"]["interior_width"], self.p["ceiling"], self.corner_reach()[0]
        king = door["x"] - self.p["wall"]["stud_width"] if door["hinge"] == "left" else door["x"] + door["width"]
        # The heater stud nearer the corner is an extra one and needs no joist.
        extra = self.heater_stud_positions()[0] if self.p["heater"]["wall"] == "front" else king
        studs = [x for x in self.front_stud_positions()[1:-1] if x not in (king, extra)]
        middle = {x for pair in zip(studs, studs[1:]) for x in self.evenly_spaced(*pair, joist["joist_spacing"])}
        return [-inner, *sorted(middle | set(studs)), width + inner - joist["joist_width"]]

    def back_stud_positions(self) -> list[float]:
        """Back wall studs, one behind each ceiling joist."""
        return [0.0, *self.joist_positions()[1:-1], self.p["room"]["interior_width"] - self.p["wall"]["stud_width"]]

    def joist_trimmers(self) -> dict[str, list[tuple[float, float]]]:
        """Return spans of trimmers between full studs, wherever joists or cut studs need support."""
        sw, door, opening = self.p["wall"]["stud_width"], self.p["door"], self.pipe_opening()
        width, joist = self.p["room"]["interior_width"], self.p["ceiling"]
        joists = self.joist_positions()[1:-1]  # the outer two are screwed to the side walls
        walls = {
            "Front": (self.front_stud_positions(), [(door["x"], door["x"] + door["width"])]),
            "Back": (self.back_stud_positions(), []),
        }
        trimmers = {}
        for wall_name, (full, needed) in walls.items():
            if opening:
                needed.append(opening[:2])
                full = [x for x in full if x + sw <= opening[0] or x >= opening[1]]
            for x in joists:
                # A joist needs at least 20 mm of a full stud behind its end.
                if not any(min(x + joist["joist_width"], stud + sw) - max(x, stud) >= 20 for stud in full):
                    needed.append((x + joist["joist_width"] / 2,) * 2)
            if any(start < min(full) + sw or end > max(full) for start, end in needed):
                raise ValueError(f"{wall_name} wall has no full-height stud on both sides of the pipe opening or a joist; the pipes are too close to a corner")
            spans = {(max(x + sw for x in full if x + sw <= start), min(x for x in full if x >= end)) for start, end in needed}
            merged: list[tuple[float, float]] = []
            for start, end in sorted(spans):
                if merged and start < merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
                else:
                    merged.append((start, end))
            trimmers[wall_name] = merged
        return trimmers

    def build_framing(self):
        room = self.p["room"]
        wall = self.p["wall"]
        door = self.p["door"]
        width, depth, height = room["interior_width"], room["interior_depth"], room["interior_height"]
        sw, sd, spacing = wall["stud_width"], wall["stud_depth"], wall["stud_spacing"]
        inside_offset = wall["internal_cladding_thickness"] + wall["internal_batten_depth"]
        x_left = -inside_offset - sd
        x_right = width + inside_offset
        y_front = -inside_offset - sd
        y_back = depth + inside_offset
        plate = self.p["ceiling_plate"]
        plate_bottom = ceiling_plate_underside(self.p)
        stud_z = wall["floor_gap"]
        stud_height = stud_top(self.p) - stud_z
        section = f"{int(sw)}x{int(sd)}"

        # Only the studs reach the floor, on rubber pads. Rails between them close the wall above the floor gap.
        reach = inside_offset + sd
        front_studs = self.with_corner_studs(self.front_stud_positions())
        back_studs = self.with_corner_studs(self.back_stud_positions())
        self.stud_pad_count = 0
        for wall_name, fixed, span, positions in (
            ("Front", y_front, width, front_studs),
            ("Back", y_back, width, back_studs),
            ("Left", x_left, depth, self.side_stud_positions("left")),
            ("Right", x_right, depth, self.side_stud_positions("right")),
        ):
            along_x = wall_name in ("Front", "Back")
            for index, position in enumerate(positions, start=1):
                xyz, size = ((position, fixed, 0), (sw, sd, stud_z)) if along_x else ((fixed, position, 0), (sd, sw, stud_z))
                self.add_box("Framing", f"{wall_name} stud pad {index:02d}", xyz, size, category="Stud pad", material="Solid EPDM rubber", color="seal", section=f"{sw:g}x{sd:g}", notes="Solid rubber, 65-80 Shore A, not granulate; screwed to the sealed stud end, heads sunk 5 mm")
                self.stud_pad_count += 1
            bays = [bay for bay in self.clear_bays(span, sw, positions, reach if along_x else 0) if wall_name != "Front" or not math.isclose(bay[0], door["x"])]
            if wall_name.lower() == self.p["heater"]["wall"]:  # the air inlet takes the place of this rail
                bays = [bay for bay in bays if not math.isclose(bay[0], self.heater_stud_positions()[0] + sw)]
            for index, (start, end) in enumerate(bays, start=1):
                xyz, size = ((start, fixed, stud_z), (end - start, sd, sw)) if along_x else ((fixed, start, stud_z), (sd, end - start, sw))
                self.add_box("Framing", f"{wall_name} raised bottom rail {index:02d}", xyz, size, category="Raised bottom rail", material="Structural softwood", color="framing", cut_length=end - start, section=section, notes="Between the studs above the floor gap; carries insulation, foil and lowest boards; end fixing not designed", count_in_cutlist=True)

        plate_section = f"{int(plate['depth'])}x{int(plate['width'])}"
        opening = self.pipe_opening()
        plate_notes = "Fixed flat to the concrete with 6 x 30 mm dowels and 5 x 80 mm screws, inside the studs, which are screwed to its edge"
        plate_width, side_length = plate["width"], depth + 2 * (inside_offset - plate["width"])
        spans = ((" left part", -inside_offset, opening[0]), (" right part", opening[1], x_right)) if opening else (("", -inside_offset, x_right),)
        layout = [
            (f"{wall_name} ceiling plate{suffix}", (start, y, plate_bottom), (end - start, plate_width, plate["depth"]))
            for wall_name, y in (("Front", -inside_offset), ("Back", y_back - plate_width))
            for suffix, start, end in spans
        ] + [
            (f"{wall_name} ceiling plate", (x, plate_width - inside_offset, plate_bottom), (plate_width, side_length, plate["depth"]))
            for wall_name, x in (("Left", -inside_offset), ("Right", x_right - plate_width))
        ]
        for name, corner, size in layout:
            self.ceiling_plates.append((corner, size))
            self.add_box("CeilingPlates", name, corner, size, category="Ceiling plate", material="Structural softwood", color="framing", cut_length=max(size), section=plate_section, notes=plate_notes, count_in_cutlist=True)

        joist_depth = self.p["ceiling"]["joist_depth"]
        joist_z = height + inside_offset
        for wall_name, spans in self.joist_trimmers().items():
            y = -inside_offset - sw if wall_name == "Front" else y_back
            for index, (start, end) in enumerate(spans, start=1):
                self.add_box("Framing", f"{wall_name} joist trimmer {index:02d}", (start, y, joist_z), (end - start, sw, joist_depth), category="Joist trimmer", material="Structural softwood", color="framing", cut_length=end - start, section=section, notes="On edge between full studs; carries joists and spans the pipe opening; size and hangers not designed", count_in_cutlist=True)

        def fitted_stud_height(x: float) -> float:
            """Studs that would hit the pipes stop below the joist trimmer."""
            if opening and x < opening[1] and x + sw > opening[0]:
                return joist_z - stud_z
            return stud_height

        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        hinge_post = self.hinge_post_position()
        front_positions = [x for x in front_studs if x not in (opening_start - sw, opening_end, hinge_post)]
        for index, x in enumerate(front_positions, start=1):
            self.add_box("Framing", f"Front stud {index:02d}", (x, y_front, stud_z), (sw, sd, fitted_stud_height(x)), category="Stud", material="Structural softwood", color="framing", cut_length=fitted_stud_height(x), section=section, count_in_cutlist=True)
        for side, x in (("left", opening_start - sw), ("right", opening_end)):
            self.add_box("Framing", f"Door {side} king stud", (x, y_front, stud_z), (sw, sd, fitted_stud_height(x)), category="Stud", material="Structural softwood", color="framing", cut_length=fitted_stud_height(x), section=section, notes="Door rough opening provisional", count_in_cutlist=True)
        self.add_box("Framing", "Door hinge post", (hinge_post, y_front, stud_z), (sw, sd, fitted_stud_height(hinge_post)), category="Stud", material="Structural softwood", color="framing", cut_length=fitted_stud_height(hinge_post), section=section, notes="Screw to the king stud along its full height; both carry the hinge pin plates", count_in_cutlist=True)
        header_z = door["height"]
        self.add_box("Framing", "Door header", (opening_start, y_front, header_z), (door["width"], sd, sw), category="Header", material="Structural softwood", color="framing", cut_length=door["width"], section=section, notes="Between the king studs, screwed through them; size/detail provisional", count_in_cutlist=True)

        for wall_name, fixed, positions in (
            ("Back", y_back, back_studs),
            ("Left", x_left, self.side_stud_positions("left")),
            ("Right", x_right, self.side_stud_positions("right")),
        ):
            for index, position in enumerate(positions, start=1):
                piece_height = fitted_stud_height(position) if wall_name == "Back" else stud_height
                if wall_name == "Back":
                    xyz, size = (position, fixed, stud_z), (sw, sd, piece_height)
                else:
                    xyz, size = (fixed, position, stud_z), (sd, sw, stud_height)
                self.add_box("Framing", f"{wall_name} stud {index:02d}", xyz, size, category="Stud", material="Structural softwood", color="framing", cut_length=piece_height, section=section, count_in_cutlist=True)

        bench = self.p["benches"]
        slat_t = bench["slat_thickness"]
        frame_depth = bench["frame_depth"]
        ledger_height = bench["frame_width"]
        upper_y = depth - bench["upper_depth"]
        lower_y = self.lower_bench_front()
        back_bays = self.clear_bays(width, sw, self.back_stud_positions())
        for tier, height, bench_depth, y_start in (
            ("Lower", bench["lower_height"], bench["lower_depth"], lower_y),
            ("Upper", bench["upper_height"], bench["upper_depth"], upper_y),
        ):
            frame_z = height - slat_t - frame_depth
            ledger_z = frame_z - ledger_height
            ledger_end = y_start + bench_depth
            notes = (
                f"Full clear-bay nogging between studs behind {tier.lower()} bench ledger; "
                "end fixing and load capacity not designed"
            )
            notch = self.lower_bench_notch() if tier == "Lower" else None
            for side, wall_x in (("left", x_left), ("right", x_right)):
                ledger_start = notch[1] if notch and side == self.heater_corner() else y_start
                supported_side_bays = [
                    bay for bay in self.clear_bays(depth, sw, self.side_stud_positions(side)) if bay[0] < ledger_end and bay[1] > ledger_start
                ]
                for bay_index, (bay_start, bay_end) in enumerate(supported_side_bays, start=1):
                    bay_length = bay_end - bay_start
                    ledger_back = min(ledger_end, depth - frame_depth) if tier == "Upper" else ledger_end
                    self.bench_supports.append((f"{tier} {side}", side, max(bay_start, ledger_start), min(bay_end, ledger_back), ledger_z + ledger_height / 2))
                    self.add_box(
                        "Blocking",
                        f"{tier} {side} bench ledger full-bay blocking {bay_index:02d}",
                        (wall_x, bay_start, ledger_z),
                        (sd, bay_length, ledger_height),
                        category="Bench ledger blocking",
                        material="Structural softwood",
                        color="blocking",
                        cut_length=bay_length,
                        section=section,
                        notes=notes,
                        count_in_cutlist=True,
                    )
            if math.isclose(y_start + bench_depth, depth):
                for bay_index, (bay_start, bay_end) in enumerate(back_bays, start=1):
                    bay_length = bay_end - bay_start
                    self.add_box(
                        "Blocking",
                        f"Back nogging {bay_index:02d}",
                        (bay_start, y_back, ledger_z + self.row_offset(bay_index)),
                        (bay_length, sd, ledger_height),
                        category="Nogging",
                        material="Structural softwood",
                        color="blocking",
                        cut_length=bay_length,
                        section=section,
                        notes="Keeps the studs straight; the rear bench ledger is screwed to the studs. Staggered, so that both ends can be screwed through the studs",
                        count_in_cutlist=True,
                    )

    def row_offset(self, index: int) -> float:
        """Every other nogging of a row sits higher, so that its ends can be screwed through the studs."""
        return self.p["wall"]["nogging_stagger"] * (index % 2)

    def plan_braces(self):
        """Lay out one diagonal board per wall without a door, let into the outer faces of the studs."""
        room, wall = self.p["room"], self.p["wall"]
        inner, outer = self.corner_reach()
        width, depth, thickness = room["interior_width"], room["interior_depth"], wall["brace_thickness"]
        low, top = wall["floor_gap"], stud_top(self.p)
        longest = wall["brace_stock_length"] - 20  # allowance for trimming the ends
        for name, along_x, face, start, end in (
            ("Back", True, depth + outer - thickness, -outer, width + outer),
            # On the side walls the lower end is at the back, so that the brace passes well above the heater bracket.
            ("Left", False, -outer, depth + inner, -inner),
            ("Right", False, width + outer - thickness, depth + inner, -inner),
        ):
            run = end - start
            if abs(run) >= longest:
                raise ValueError(f"{name} wall is too long for the bracing boards")
            # A board that is too short for the full height ends lower on the far corner stud.
            rise = min(top - low, math.sqrt(longest**2 - run**2))
            high, length = low + rise, math.hypot(run, rise)
            half = wall["brace_width"] / 2
            across = math.copysign(half * length / rise, run)
            up = half * length / abs(run)
            outline = [(start, low), (start + across, low), (end, high - up), (end, high), (end - across, high), (start, low + up)]
            points = [App.Vector(a, face, z) if along_x else App.Vector(face, a, z) for a, z in outline]
            normal = App.Vector(0, thickness, 0) if along_x else App.Vector(thickness, 0, 0)
            self.braces[name] = (points, normal, length)

    def brace_shape(self, name: str, origin: tuple[float, float, float] = (0, 0, 0)):
        """Return a brace relative to the origin given, because add_box places shapes at their corner."""
        points, normal, _ = self.braces[name]
        points = [point - App.Vector(*origin) for point in points]
        return Part.Face(Part.makePolygon(points + points[:1])).extrude(normal)

    def notched_for_braces(self, xyz: tuple[float, float, float], size: tuple[float, float, float]):
        """Return the box, relative to its own corner, with brace notches cut out, or None if it has none."""
        box, notched = Part.makeBox(*size), False
        for name in self.braces:
            brace = self.brace_shape(name, xyz)
            if box.BoundBox.intersect(brace.BoundBox) and box.common(brace).Volume > 1e-6:
                box, notched = box.cut(brace), True
        return box if notched else None

    def air_openings(self) -> dict[str, tuple[str, float, float, float, float]]:
        """Air openings straight through the walls as (wall, start, end, z start, z end).

        The inlet is between the two heater studs, where the bottom rail is left out so that
        it fits under the heater. The outlet stands on the bottom rail beside the first stud
        of the last bay, in the corner opposite the heater.
        """
        wall, vent = self.p["wall"], self.p["ventilation"]
        sw, batten, low = wall["stud_width"], wall["internal_batten_width"], wall["floor_gap"] + wall["stud_width"]
        lap = (batten - sw) / 2
        mounts = self.heater_stud_positions()
        side = "right" if self.heater_corner() == "left" else "left"
        start = self.side_stud_positions(side)[-2] + sw + lap
        return {
            "inlet": (self.p["heater"]["wall"].capitalize(), mounts[0] + sw + lap, mounts[1] - lap, wall["floor_gap"], wall["floor_gap"] + vent["inlet_height"]),
            "outlet": (side.capitalize(), start, start + vent["outlet_width"], low, low + vent["outlet_height"]),
        }

    def wall_box(self, wall_name: str, start: float, end: float, z_start: float, z_end: float, near: float, far: float):
        """Corner and size of a box in a wall, between two distances outwards from the inside face."""
        room = self.p["room"]
        across = {"Front": -far, "Left": -far, "Back": room["interior_depth"] + near, "Right": room["interior_width"] + near}[wall_name]
        if wall_name in ("Front", "Back"):
            return (start, across, z_start), (end - start, far - near, z_end - z_start)
        return (across, start, z_start), (far - near, end - start, z_end - z_start)

    def cut_for_air_openings(self, xyz: tuple[float, float, float], size: tuple[float, float, float]):
        """Return the box, relative to its own corner, with the air openings cut out, or None if it has none."""
        box, cut = Part.makeBox(*size), False
        for opening in self.air_openings().values():
            corner, extent = self.wall_box(*opening, -1, wall_build_up(self.p) + 1)
            hole = Part.makeBox(*extent, App.Vector(*corner) - App.Vector(*xyz))
            if box.BoundBox.intersect(hole.BoundBox) and box.common(hole).Volume > 1e-6:
                box, cut = box.cut(hole), True
        return box if cut else None

    def build_air_openings(self):
        """Frame the air openings with wood on all four sides, in the stud layer and in the batten layer."""
        wall = self.p["wall"]
        sw, sd, batten, thickness = wall["stud_width"], wall["stud_depth"], wall["internal_batten_width"], wall["internal_batten_depth"]
        inside, (inner, outer) = wall["internal_cladding_thickness"], self.corner_reach()
        for name, (wall_name, start, end, low, high) in self.air_openings().items():
            pieces = [("upper batten", start, end, high, high + batten), ("lower batten", start, end, wall["floor_gap"], low)]
            pieces = [piece for piece in pieces if piece[4] > piece[3]]
            if name == "outlet":
                corner, size = self.wall_box(wall_name, end, end + sw, low, high, inner, outer)
                self.add_box("Blocking", f"{wall_name} air outlet post", corner, size, category="Nogging", material="Structural softwood", color="blocking", cut_length=high - low, section=f"{int(sw)}x{int(sd)}", notes="Side of the air outlet; stands on the bottom rail", count_in_cutlist=True)
                pieces.append(("side batten", end, end + batten, low, high))
            for label, piece_start, piece_end, z_start, z_end in pieces:
                corner, size = self.wall_box(wall_name, piece_start, piece_end, z_start, z_end, inside, inside + thickness)
                length, height = max(piece_end - piece_start, z_end - z_start), min(piece_end - piece_start, z_end - z_start)
                self.add_box("Battens", f"Air {name} {label}", corner, size, category="Internal batten", material="Softwood", color="batten", cut_length=length, section=f"{int(thickness)}x{int(batten)}", notes="Closes the batten gap round the air opening; tape the foil to the wooden frame" + ("" if height == batten else f"; rip to {height:g} mm"), count_in_cutlist=True)

    def build_braces(self):
        wall = self.p["wall"]
        section = f"{wall['brace_thickness']:g}x{wall['brace_width']:g}"
        self.quantities.append({"item": f"Bracing board, planed spruce {section} mm", "quantity": len(self.braces), "unit": f"{wall['brace_stock_length']:g} mm pieces", "basis": "One per braced wall; no spare"})
        for name, (_, _, length) in self.braces.items():
            box = self.brace_shape(name).BoundBox
            corner, size = (box.XMin, box.YMin, box.ZMin), (box.XLength, box.YLength, box.ZLength)
            self.add_box("Bracing", f"{name} wall brace", corner, size, category="Diagonal brace", material="Structural softwood", color="batten", cut_length=length, section=section, notes="One board let into the outer faces; two screws per crossing, four at each end; joints not designed", count_in_cutlist=True, shape=self.brace_shape(name, corner))

    def build_noggings(self):
        wall, (inner, outer) = self.p["wall"], self.corner_reach()
        sd = wall["stud_depth"]
        for wall_name, pieces in self.noggings().items():
            far = {"Right": self.p["room"]["interior_width"] + inner, "Back": self.p["room"]["interior_depth"] + inner}
            fixed = far.get(wall_name, -outer)
            for label, start, end, z_start, z_end, notes in pieces:
                if wall_name in ("Front", "Back"):
                    xyz, size = (start, fixed, z_start), (end - start, sd, z_end - z_start)
                else:
                    xyz, size = (fixed, start, z_start), (sd, end - start, z_end - z_start)
                self.add_box("Blocking", f"{wall_name} {label}", xyz, size, category="Nogging", material="Structural softwood", color="blocking", cut_length=end - start, section=f"{int(z_end - z_start)}x{int(sd)}", notes=notes, count_in_cutlist=True)

    def heater_stud_positions(self) -> list[float]:
        """The two studs that carry the heater bracket, in the front or a side wall."""
        heater, sw = self.p["heater"], self.p["wall"]["stud_width"]
        centre, reach = heater["offset_from_corner"] + heater["width"] / 2, heater["bracket"]["upright_spacing"] / 2
        return [centre - reach - sw / 2, centre + reach - sw / 2]

    def guard_wall_upright(self) -> float:
        """Centre line, along the heater wall, of the guard upright that is fixed to that wall."""
        heater = self.p["heater"]
        return heater["offset_from_corner"] + heater["width"] + heater["side_clearance"] + heater["guard"]["upright"] / 2

    def guard_nogging_bay(self) -> tuple[float, float] | None:
        """Front wall bay behind the guard's wall upright, or None if a stud already backs it."""
        x, sw = self.guard_wall_upright(), self.p["wall"]["stud_width"]
        if any(stud < x < stud + sw for stud in self.front_stud_positions()):
            return None
        return next(bay for bay in self.clear_bays(self.p["room"]["interior_width"], sw, self.front_stud_positions()) if bay[0] <= x <= bay[1])

    def step_layout(self) -> tuple[str, float, float, float, float]:
        """Side wall that carries the step to the lower bench, its depth range, and the height range of its wall ledger."""
        bench, door = self.p["benches"], self.p["door"]
        step, width = bench["step"], self.p["room"]["interior_width"]
        side = "right" if self.heater_corner() == "left" else "left"
        end = self.lower_bench_front() - step["gap_to_bench"]
        start = end - step["board_count"] * (bench["slat_width"] + bench["slat_gap"]) + bench["slat_gap"]
        free = width - door["x"] - door["width"] if side == "right" else door["x"]
        if start < 0 or step["width"] > free:
            raise ValueError("The step does not fit in the corner beside the door")
        ledger_z = step["height"] - bench["slat_thickness"] - bench["frame_depth"] - bench["frame_width"]
        return side, start, end, ledger_z, ledger_z + bench["frame_width"]

    def noggings(self) -> dict[str, list[tuple[str, float, float, float, float, str]]]:
        """Blocks between studs, besides the bench blocking, as (label, start, end, z start, z end, notes)."""
        room, wall, door, bench, heater = self.p["room"], self.p["wall"], self.p["door"], self.p["benches"], self.p["heater"]
        width, depth, sw = room["interior_width"], room["interior_depth"], wall["stud_width"]
        row_z = bench["upper_height"] - bench["slat_thickness"] - bench["frame_depth"] - bench["frame_width"]
        row_notes = "Continues the row of upper bench blocking round the cabin; keeps the studs straight. Staggered, so that both ends can be screwed through the studs"
        mounts = self.heater_stud_positions()

        def heater_blocks(start: float, end: float):
            """Blocks between the heater studs, just above the bracket screws so that the fixings do not meet."""
            for level in ("lower", "upper"):
                z = heater["bottom_height"] + heater["bracket"][f"{level}_screw"] + 30
                yield (f"heater stud block {level}", start, end, z, z + sw, "Ties the two heater studs together; screw them together before standing them up")

        front_bays = [bay for bay in self.clear_bays(width, sw, self.front_stud_positions()) if not math.isclose(bay[0], door["x"])]
        blocks = {"Front": []}
        if heater["wall"] == "front":
            blocks["Front"].extend(heater_blocks(mounts[0] + sw, mounts[1]))
            guard_bay, guard_z = self.guard_nogging_bay(), heater["guard"]["lower_nogging_height"]
            if guard_bay:
                blocks["Front"].append(("heater guard nogging", *guard_bay, guard_z - sw / 2, guard_z + sw / 2, "Backs the lower end of the wall upright of the heater guard"))
                guard_top = heater["guard"]["height"]
                if not (row_z < guard_top - sw / 2 and row_z + sw / 2 > heater["guard"]["lower_nogging_height"]):
                    blocks["Front"].append(("heater guard nogging upper", *guard_bay, guard_top - 2 - sw, guard_top - 2, "Backs the upper end of the wall upright of the heater guard"))
            front_bays = [bay for bay in front_bays if not math.isclose(bay[0], mounts[0] + sw)]
        for index, bay in enumerate(front_bays, start=1):
            z = row_z + self.row_offset(index)
            blocks["Front"].append((f"nogging {index:02d}", *bay, z, z + sw, row_notes))
        row_lengths = {"Front": len(front_bays), "Back": len(self.clear_bays(width, sw, self.back_stud_positions()))}
        reach = self.corner_reach()[1] - sw
        for wall_name in ("Front", "Back"):
            for side, start, end, place in (("left", -reach, 0.0, 0), ("right", width, width + reach, row_lengths[wall_name] + 1)):
                z = row_z + self.row_offset(place)
                blocks.setdefault(wall_name, []).append((f"{side} corner block", start, end, z, z + sw, "Ties the corner stud to the stud beside it"))
        for side in ("left", "right"):
            pieces = blocks[side.capitalize()] = []
            number = 0
            side_bays = self.clear_bays(depth, sw, self.side_stud_positions(side))
            bench_bay = next(index for index, bay in enumerate(side_bays) if bay[1] > depth - bench["upper_depth"])
            for index, (start, end) in enumerate(side_bays):
                if side == heater["wall"] and math.isclose(start, mounts[0] + sw):
                    pieces.extend(heater_blocks(start, end))
                elif end <= depth - bench["upper_depth"]:
                    number += 1
                    z = row_z + self.row_offset(bench_bay - index)  # the bench blocks themselves stay in line
                    pieces.append((f"nogging {number:02d}", start, end, z, z + sw, row_notes))
        step_side, step_start, step_end, low, high = self.step_layout()
        for start, end in self.clear_bays(depth, sw, self.side_stud_positions(step_side)):
            if min(end, step_end) - max(start, step_start) > sw:
                blocks[step_side.capitalize()].append(("step nogging", start, end, low, high, "Backs the wall ledger of the step"))
        for name, (wall_name, start, end, _, high) in self.air_openings().items():
            bays = self.clear_bays(width, sw, self.front_stud_positions()) if wall_name == "Front" else self.clear_bays(depth, sw, self.side_stud_positions(wall_name.lower()))
            bay = next(bay for bay in bays if bay[0] <= start and end <= bay[1])
            blocks[wall_name].append((f"air {name} head", *bay, high, high + sw, f"Top of the air {name}"))
        return blocks

    def side_stud_positions(self, side: str) -> list[float]:
        """Stud starts along a side wall; the end studs meet the corner studs of the front and back walls.

        The studs between them are spaced so that the battens in front are even: the
        wide corner battens sit further in than the end studs.
        """
        wall, inner = self.p["wall"], self.corner_reach()[0]
        sw, spacing = wall["stud_width"], wall["stud_spacing"]
        first, last = -inner, self.p["room"]["interior_depth"] + inner - sw
        shift = wall["internal_batten_depth"] + (wall["corner_batten_width"] - sw) / 2  # end stud to its batten's centre line
        heater = self.p["heater"]
        if heater["wall"] == "front" and side == self.heater_corner():
            # One stud carries the corner post of the heater guard.
            post = heater["depth"] + heater["front_clearance"] - heater["guard"]["upright"] / 2 - sw / 2
            return [first, *self.evenly_spaced(first + shift, post, spacing)[1:], *self.evenly_spaced(post, last - shift, spacing)[1:-1], last]
        if side != heater["wall"]:
            return [first, *self.evenly_spaced(first + shift, last - shift, spacing)[1:-1], last]
        mounts = self.heater_stud_positions()
        if mounts[0] < first + sw or mounts[1] > last - sw:
            raise ValueError("Heater studs overlap the end studs of the side wall; move the heater")
        before = self.evenly_spaced(first + shift, mounts[0], spacing)[1:]
        return [first, *before, *self.evenly_spaced(mounts[1], last - shift, spacing)[:-1], last]

    def wall_segments(self, depth_from_inner: float, thickness: float, layer_height: float | None = None):
        room, wall, door = self.p["room"], self.p["wall"], self.p["door"]
        width, depth = room["interior_width"], room["interior_depth"]
        height = layer_height if layer_height is not None else room["interior_height"]
        floor_gap = wall["floor_gap"]
        reach = depth_from_inner  # so that neighbouring walls meet at the corners
        front_y = -depth_from_inner - thickness
        back_y = depth + depth_from_inner
        left_x = -depth_from_inner - thickness
        right_x = width + depth_from_inner
        return [
            ("Front left", (-reach, front_y, floor_gap), (door["x"] + reach, thickness, height - floor_gap)),
            ("Front right", (door["x"] + door["width"], front_y, floor_gap), (width + reach - door["x"] - door["width"], thickness, height - floor_gap)),
            ("Front header", (door["x"], front_y, door["height"]), (door["width"], thickness, height - door["height"])),
            ("Back", (-reach, back_y, floor_gap), (width + 2 * reach, thickness, height - floor_gap)),
            ("Left", (left_x, -reach, floor_gap), (thickness, depth + 2 * reach, height - floor_gap)),
            ("Right", (right_x, -reach, floor_gap), (thickness, depth + 2 * reach, height - floor_gap)),
        ]

    def add_layer(self, group_name: str, label: str, depth_from_inner: float, thickness: float, category: str, material: str, color: str, transparency: int | None = None, layer_height: float | None = None):
        for segment_name, xyz, size in self.wall_segments(depth_from_inner, thickness, layer_height):
            self.add_box(group_name, f"{label} {segment_name}", xyz, size, category=category, material=material, color=color, transparency=transparency, notes="Front opening dimensions provisional")

    def build_internal_battens(self):
        room, wall, door = self.p["room"], self.p["wall"], self.p["door"]
        width, depth, height = room["interior_width"], room["interior_depth"], room["interior_height"]
        inside = wall["internal_cladding_thickness"]
        batten_depth = wall["internal_batten_depth"]
        batten_width = wall["internal_batten_width"]
        spacing = wall["internal_batten_spacing"]
        end_clearance = wall["internal_batten_end_clearance"]
        section = f"{int(batten_depth)}x{int(batten_width)}"
        notes = "Ends kept clear for cavity drainage and drying; align wall battens with framing"
        batten_z = max(end_clearance, wall["floor_gap"])
        full_batten_height = height - end_clearance - batten_z

        front_y = -(inside + batten_depth)
        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        on_stud = (wall["stud_width"] - batten_width) / 2  # centres a batten on its stud
        front_mounts = self.heater_stud_positions() if self.p["heater"]["wall"] == "front" else []
        # Beside the door the battens end flush with the opening instead.
        beside_door = {opening_start - wall["stud_width"]: opening_start - batten_width, opening_end: opening_end}
        front_positions = [beside_door.get(x, x + on_stud) for x in self.front_stud_positions() if x != self.hinge_post_position() and x not in front_mounts]
        front_positions.append((opening_start + opening_end - batten_width) / 2)
        for index, x in enumerate(sorted(set(front_positions)), start=1):
            overlaps_opening = x < opening_end and x + batten_width > opening_start
            z = door["height"] if overlaps_opening else batten_z
            batten_height = height - end_clearance - z
            self.add_box("Battens", f"Front internal batten {index:02d}", (x, front_y, z), (batten_width, batten_depth, batten_height), category="Internal batten", material="Softwood", color="batten", cut_length=batten_height, section=section, notes=notes, count_in_cutlist=True)

        back_y = depth + inside
        for index, x in enumerate(self.back_stud_positions(), start=1):
            self.add_box("Battens", f"Back internal batten {index:02d}", (x + on_stud, back_y, batten_z), (batten_width, batten_depth, full_batten_height), category="Internal batten", material="Softwood", color="batten", cut_length=full_batten_height, section=section, notes=notes, count_in_cutlist=True)

        left_x = -(inside + batten_depth)
        right_x = width + inside
        for side, x in (("Left", left_x), ("Right", right_x)):
            # Wider corner battens reach from the end stud to behind the ends of the lining boards.
            wide = wall["corner_batten_width"]
            mounts = self.heater_stud_positions() if side.lower() == self.p["heater"]["wall"] else []
            middle = [(y + on_stud, batten_width) for y in self.side_stud_positions(side.lower())[1:-1] if y not in mounts]
            for index, (y, batten) in enumerate([(-inside, wide), *middle, (depth + inside - wide, wide)], start=1):
                self.add_box("Battens", f"{side} internal batten {index:02d}", (x, y, batten_z), (batten_depth, batten, full_batten_height), category="Internal batten", material="Softwood", color="batten", cut_length=full_batten_height, section=f"{int(batten_depth)}x{int(batten)}", notes=notes, count_in_cutlist=True)

        for index, position in enumerate(self.heater_stud_positions(), start=1):
            if front_mounts:
                corner, size = (position + on_stud, front_y, batten_z), (batten_width, batten_depth, full_batten_height)
            else:
                corner = (left_x if self.p["heater"]["wall"] == "left" else right_x, position + on_stud, batten_z)
                size = (batten_depth, batten_width, full_batten_height)
            self.add_box("Battens", f"Heater mounting batten {index:02d}", corner, size, category="Internal batten", material="Softwood", color="batten", cut_length=full_batten_height, section=section, notes="At the hole spacing of the heater bracket; fix through to the stud behind and seal the vapour barrier", count_in_cutlist=True)

        if front_mounts and self.guard_nogging_bay():
            # Fills the space between the boards and the two noggings that carry the guard.
            guard = self.p["heater"]["guard"]
            low = guard["lower_nogging_height"] - wall["stud_width"] / 2
            self.add_box("Battens", "Heater guard batten", (self.guard_wall_upright() - batten_width / 2, front_y, low), (batten_width, batten_depth, guard["height"] - low), category="Internal batten", material="Softwood", color="batten", cut_length=guard["height"] - low, section=section, notes="Screwed to the two noggings behind the heater guard", count_in_cutlist=True)

        # Fill the space between the boards and the blocks where the bench ledgers are screwed on.
        step_side, step_start, step_end, low, high = self.step_layout()
        step_bays = [bay for bay in self.clear_bays(depth, wall["stud_width"], self.side_stud_positions(step_side)) if min(bay[1], step_end) - max(bay[0], step_start) > wall["stud_width"]]
        supports = self.bench_supports + [("Step", step_side, max(start, step_start), min(end, step_end), (low + high) / 2) for start, end in step_bays]
        length = self.p["benches"]["support_packer_length"]
        for index, (label, side, start, end, z) in enumerate(supports, start=1):
            corner = (left_x if side == "left" else right_x, (start + end - length) / 2, z - batten_width / 2)
            self.add_box("Battens", f"{label} support packer {index:02d}", corner, (batten_depth, length, batten_width), category="Bench support packer", material="Softwood", color="batten", cut_length=length, section=section, notes="Screwed to the block behind the bench ledger, over the foil; two ledger screws go through it", count_in_cutlist=True)

        ceiling_z = height + inside
        ceiling_span = depth - 2 * end_clearance
        # Reach over the wall battens to the outer joists, which lie against the side walls.
        ceiling_x = end_clearance - inside - batten_depth
        ceiling_length = width - 2 * ceiling_x
        ceiling_positions = [end_clearance + position for position in self.stud_positions(ceiling_span, batten_width, spacing)]
        for index, y in enumerate(ceiling_positions, start=1):
            self.add_box("Battens", f"Ceiling internal batten {index:02d}", (ceiling_x, y, ceiling_z), (ceiling_length, batten_width, batten_depth), category="Internal batten", material="Softwood", color="batten", cut_length=ceiling_length, section=section, notes=notes, count_in_cutlist=True)

    def build_internal_cladding(self):
        room, wall, door = self.p["room"], self.p["wall"], self.p["door"]
        width, depth, height = room["interior_width"], room["interior_depth"], room["interior_height"]
        thickness = wall["internal_cladding_thickness"]
        gap = wall["internal_cladding_perimeter_gap"]
        board_width = wall["cladding_board_width"]
        cover = wall["cladding_cover_width"]
        orientation = wall["cladding_orientation"]
        if orientation != "horizontal":
            raise ValueError(f"Unsupported cladding orientation: {orientation}")
        if not 0 < cover <= board_width:
            raise ValueError("Cladding cover width must be positive and no greater than board width")

        wall_top = height - gap
        opening_end = door["x"] + door["width"]
        front_left_length = door["x"] - gap
        front_right_length = width - opening_end - gap
        wall_width = width - 2 * gap
        wall_depth = depth - 2 * gap
        notes = (
            "Spruce/fir tongue-and-groove; "
            f"{int(board_width)} mm overall / {int(cover)} mm cover; horizontal walls; "
            "flat visible-cover geometry omits the tongue-and-groove profile; "
            "perimeter gap remains open behind trim"
        )

        floor_gap = wall["floor_gap"]
        course_count = math.ceil((wall_top - floor_gap) / cover)
        for course in range(course_count):
            z_start = floor_gap + course * cover
            z_end = min(wall_top, z_start + cover)
            visible_height = z_end - z_start
            number = course + 1
            self.add_internal_cladding_board(
                f"Back internal board {number:02d}",
                (gap, depth, z_start),
                (wall_width, thickness, visible_height),
                wall_width,
                notes,
            )
            self.add_internal_cladding_board(
                f"Left internal board {number:02d}",
                (-thickness, gap, z_start),
                (thickness, wall_depth, visible_height),
                wall_depth,
                notes,
            )
            self.add_internal_cladding_board(
                f"Right internal board {number:02d}",
                (width, gap, z_start),
                (thickness, wall_depth, visible_height),
                wall_depth,
                notes,
            )

            lower_height = max(0.0, min(z_end, door["height"]) - z_start)
            if lower_height > 0:
                self.add_internal_cladding_board(
                    f"Front left internal board {number:02d}",
                    (gap, -thickness, z_start),
                    (front_left_length, thickness, lower_height),
                    front_left_length,
                    notes,
                )
                self.add_internal_cladding_board(
                    f"Front right internal board {number:02d}",
                    (opening_end, -thickness, z_start),
                    (front_right_length, thickness, lower_height),
                    front_right_length,
                    notes,
                )
            upper_start = max(z_start, door["height"])
            if z_end > upper_start:
                self.add_internal_cladding_board(
                    f"Front header internal board {number:02d}",
                    (gap, -thickness, upper_start),
                    (wall_width, thickness, z_end - upper_start),
                    wall_width,
                    notes,
                )

        ceiling_course_count = math.ceil(wall_width / cover)
        ceiling_notes = notes.replace("horizontal walls", "front-to-back ceiling boards")
        for course in range(ceiling_course_count):
            x_start = gap + course * cover
            visible_width = min(cover, width - gap - x_start)
            self.add_internal_cladding_board(
                f"Ceiling internal board {course + 1:02d}",
                (x_start, gap, height),
                (visible_width, wall_depth, thickness),
                wall_depth,
                ceiling_notes,
            )

    def add_internal_cladding_board(
        self,
        name: str,
        xyz: tuple[float, float, float],
        size: tuple[float, float, float],
        cut_length: float,
        notes: str,
    ):
        wall = self.p["wall"]
        section = f"{wall['internal_cladding_thickness']:g}x{wall['cladding_board_width']:g}"
        self.add_box(
            "InternalCladding",
            name,
            xyz,
            size,
            category="Internal cladding board",
            material="Spruce",
            color="cladding_inside",
            cut_length=cut_length,
            section=section,
            notes=notes,
            count_in_cutlist=True,
        )
        self.internal_cladding_cut_lengths.append(cut_length)

    def add_external_cladding_board(
        self,
        name: str,
        xyz: tuple[float, float, float],
        size: tuple[float, float, float],
        cut_length: float,
        notes: str,
    ):
        wall = self.p["wall"]
        section = f"{wall['external_cladding_thickness']:g}x{wall['cladding_board_width']:g}"
        self.add_box(
            "ExternalCladding",
            name,
            xyz,
            size,
            category="External cladding board",
            material="Spruce",
            color="cladding_outside",
            cut_length=cut_length,
            section=section,
            notes=notes,
            count_in_cutlist=True,
        )
        self.external_cladding_cut_lengths.append(cut_length)

    def build_external_cladding(self, layer_height: float):
        room, wall, door = self.p["room"], self.p["wall"], self.p["door"]
        width, depth = room["interior_width"], room["interior_depth"]
        thickness = wall["external_cladding_thickness"]
        board_width = wall["cladding_board_width"]
        cover = wall["cladding_cover_width"]
        orientation = wall["cladding_orientation"]
        if orientation != "horizontal":
            raise ValueError(f"Unsupported external cladding orientation: {orientation}")
        if not 0 < cover <= board_width:
            raise ValueError("External cladding cover width must be positive and no greater than board width")

        core_offset = (
            wall["internal_cladding_thickness"]
            + wall["internal_batten_depth"]
            + wall["stud_depth"]
        )
        finished_offset = core_offset + thickness
        outer_left = -finished_offset
        outer_width = width + 2 * finished_offset
        side_start = -core_offset
        # Side boards cover the ends of the back boards and run on to the masonry.
        rear_gap = self.p["basement_room"]["sauna_position"]["gap_to_east_wall"]
        side_end = depth + finished_offset + rear_gap - self.p["rear_closure"]["wall_gap"]
        side_length = side_end + core_offset
        front_y = -finished_offset
        back_y = depth + core_offset
        left_x = -finished_offset
        right_x = width + core_offset
        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        notes = (
            "Spruce/fir tongue-and-groove; "
            f"{int(board_width)} mm overall / {int(cover)} mm cover; horizontal; "
            "flat visible-cover geometry omits the tongue-and-groove profile"
        )

        opening = self.pipe_opening()

        def add_course(name: str, x: float, y: float, length: float, start: float, end: float):
            """Add a front course, notched or split around the ceiling pipes."""
            if not opening or end <= opening[2]:
                self.add_external_cladding_board(name, (x, y, start), (length, thickness, end - start), length, notes)
                return
            sides = (("left of pipes", x, opening[0]), ("right of pipes", opening[1], x + length))
            if start >= opening[2]:
                for suffix, side_start, side_end in sides:
                    self.add_external_cladding_board(f"{name} {suffix}", (side_start, y, start), (side_end - side_start, thickness, end - start), side_end - side_start, notes)
                return
            # One notched board: count it once, by the full-length strip below the notch.
            self.add_external_cladding_board(name, (x, y, start), (length, thickness, opening[2] - start), length, notes + "; notch top edge around ceiling pipes")
            for suffix, side_start, side_end in sides:
                self.add_box("ExternalCladding", f"{name} notch {suffix}", (side_start, y, opening[2]), (side_end - side_start, thickness, end - opening[2]), category="External cladding board", material="Spruce", color="cladding_outside", notes="Upper part of the notched board below")

        floor_gap = wall["floor_gap"]
        slot_start, slots = self.wall_pipe_slots()

        def add_side_course(name: str, side: str, x: float, start: float, end: float):
            """Add a side course, slotted at the masonry end where wall pipes pass through."""
            cuts = [(max(start, low), min(end, high)) for low, high in slots[side] if low < end and high > start]
            board_end = slot_start if cuts else side_end
            self.add_box("ExternalCladding", name, (x, side_start, start), (thickness, board_end - side_start, end - start), category="External cladding board", material="Spruce", color="cladding_outside", cut_length=side_length, section=f"{thickness:g}x{board_width:g}", notes=notes + ("; slot the masonry end for the water pipe" if cuts else ""), count_in_cutlist=True)
            self.external_cladding_cut_lengths.append(side_length)
            z = start
            for index, (low, high) in enumerate(cuts + [(end, end)] if cuts else [], start=1):
                if low > z:
                    self.add_box("ExternalCladding", f"{name} beside slot {index}", (x, slot_start, z), (thickness, side_end - slot_start, low - z), category="External cladding board", material="Spruce", color="cladding_outside", notes="Part of the slotted board")
                z = high

        strap = door["strap_hinge"]
        plate_reach = self.door_hinge_axis()[0] + strap["plate_width"] / 2 + strap["plate_clearance"]
        plate_cuts = [
            (z - strap["plate_below_strap_centre"] - strap["plate_clearance"], z - strap["plate_below_strap_centre"] + strap["plate_height"] + strap["plate_clearance"])
            for z in sorted(strap["heights"])
        ]

        def add_door_side_course(name: str, side: str, x_start: float, x_end: float, start: float, end: float):
            """Add a course beside the door, notched at the opening for the hinge pin plates."""
            length = x_end - x_start
            cuts = [(max(start, low), min(end, high)) for low, high in plate_cuts if side == door["hinge"] and low < end and high > start]
            if not cuts:
                self.add_external_cladding_board(name, (x_start, front_y, start), (length, thickness, end - start), length, notes)
                return
            rest_start, notch_start = (x_start + plate_reach, x_start) if side == "right" else (x_start, x_end - plate_reach)
            self.add_external_cladding_board(name, (rest_start, front_y, start), (length - plate_reach, thickness, end - start), length, notes + "; notch for the hinge pin plate")
            z = start
            for index, (low, high) in enumerate(cuts + [(end, end)], start=1):
                if low > z:
                    self.add_box("ExternalCladding", f"{name} beside hinge plate {index}", (notch_start, front_y, z), (plate_reach, thickness, low - z), category="External cladding board", material="Spruce", color="cladding_outside", notes="Part of the notched board")
                z = high

        # A batten joins the board ends at the masonry, interrupted at the pipe slots.
        batten_depth, batten_width = wall["internal_batten_depth"], wall["internal_batten_width"]
        for side, x in (("Left", left_x + thickness), ("Right", right_x - batten_depth)):
            z = floor_gap
            for index, (low, high) in enumerate(slots[side] + [(layer_height, layer_height)], start=1):
                if low - z >= 100:
                    self.add_box("Battens", f"{side} rear closure batten {index:02d}", (x, side_end - batten_width, z), (batten_depth, batten_width, low - z), category="Rear closure batten", material="Softwood", color="batten", cut_length=low - z, section=f"{int(batten_depth)}x{int(batten_width)}", notes="Joins the side boards at the masonry; fixing not designed", count_in_cutlist=True)
                z = high

        # The back is out of sight, so a breathable membrane on the studs replaces the boards.
        corner = (outer_left + thickness, back_y, floor_gap)
        size = (outer_width - 2 * thickness, wall["back_membrane_thickness_display"], layer_height - floor_gap)
        membrane = Part.makeBox(*size)
        if opening:
            membrane = membrane.cut(Part.makeBox(opening[1] - opening[0], size[1], layer_height - opening[2], App.Vector(opening[0] - corner[0], 0, opening[2] - floor_gap)))
        self.add_box("ExternalCladding", "Back breathable membrane", corner, size, category="Breathable membrane", material="Polypropylene membrane", color="membrane", notes="Stapled to the studs over the brace before the wall is stood up; overlaps taped; sd value well below 0.3 m; cool side only", shape=membrane)

        course_count = math.ceil((layer_height - floor_gap) / cover)
        for course in range(course_count):
            z_start = floor_gap + course * cover
            z_end = min(layer_height, z_start + cover)
            visible_height = z_end - z_start
            number = course + 1

            for side, x in (("Left", left_x), ("Right", right_x)):
                add_side_course(f"{side} external board {number:02d}", side, x, z_start, z_end)

            lower_height = max(0.0, min(z_end, door["height"]) - z_start)
            if lower_height > 0:
                add_door_side_course(f"Front left external board {number:02d}", "left", outer_left, opening_start, z_start, z_start + lower_height)
                add_door_side_course(f"Front right external board {number:02d}", "right", opening_end, outer_left + outer_width, z_start, z_start + lower_height)
            upper_start = max(z_start, door["height"])
            if z_end > upper_start:
                add_course(f"Front header external board {number:02d}", outer_left, front_y, outer_width, upper_start, z_end)

    @staticmethod
    def stock_pieces(cut_lengths: list[float], stock_lengths: list[float]) -> dict[float, int]:
        """Estimate the boards needed of each stock length, always cutting the best-used board next."""
        remaining = sorted(cut_lengths, reverse=True)
        if remaining and remaining[0] > max(stock_lengths):
            raise ValueError(f"Cladding cut {remaining[0]} mm exceeds the longest stock length")
        counts = {length: 0 for length in stock_lengths}
        while remaining:
            options = []
            for length in stock_lengths:
                if remaining[0] > length:
                    continue
                free, cuts = length - remaining[0], [0]
                for index, cut in enumerate(remaining[1:], start=1):
                    if cut <= free:
                        free, cuts = free - cut, cuts + [index]
                options.append((free / length, length, cuts))
            _, length, cuts = min(options)
            counts[length] += 1
            remaining = [cut for index, cut in enumerate(remaining) if index not in cuts]
        return counts

    @staticmethod
    def clear_bays(span: float, member_width: float, member_positions: list[float], overhang: float = 0.0) -> list[tuple[float, float]]:
        """Gaps between members from -overhang to span + overhang."""
        span += overhang
        intervals = sorted((max(-overhang, position), min(span, position + member_width)) for position in member_positions)
        bays: list[tuple[float, float]] = []
        previous_end = -overhang
        for start, end in intervals:
            if start > previous_end:
                bays.append((previous_end, start))
            previous_end = max(previous_end, end)
        if previous_end < span:
            bays.append((previous_end, span))
        return bays

    def add_wall_insulation_bays(
        self,
        wall_name: str,
        fixed_coordinate: float,
        bays: list[tuple[float, float]],
        obstructions: list[tuple[float, float, float, float]],
        cavity_bottom: float,
        cavity_top: float,
    ):
        wall = self.p["wall"]
        wall_depth = wall["stud_depth"]
        notes = "Nominal snug-fit cavity fill; excludes modeled framing and blocking"
        for bay_index, (bay_start, bay_end) in enumerate(bays, start=1):
            relevant = [
                obstruction
                for obstruction in obstructions
                if obstruction[0] < bay_end
                and obstruction[1] > bay_start
                and obstruction[2] < cavity_top
                and obstruction[3] > cavity_bottom
            ]
            span_breaks = {bay_start, bay_end}
            height_breaks = {cavity_bottom, cavity_top}
            for span_start, span_end, z_start, z_end in relevant:
                span_breaks.update((max(bay_start, span_start), min(bay_end, span_end)))
                height_breaks.update((max(cavity_bottom, z_start), min(cavity_top, z_end)))
            span_breaks_sorted = sorted(span_breaks)
            height_breaks_sorted = sorted(height_breaks)
            part_index = 0
            for span_start, span_end in zip(span_breaks_sorted, span_breaks_sorted[1:]):
                for z_start, z_end in zip(height_breaks_sorted, height_breaks_sorted[1:]):
                    span_mid = (span_start + span_end) / 2
                    z_mid = (z_start + z_end) / 2
                    blocked = any(
                        obstruction[0] <= span_mid < obstruction[1]
                        and obstruction[2] <= z_mid < obstruction[3]
                        for obstruction in relevant
                    )
                    if blocked:
                        continue
                    part_index += 1
                    if wall_name.startswith(("Front", "Back")):
                        xyz = (span_start, fixed_coordinate, z_start)
                        size = (span_end - span_start, wall_depth, z_end - z_start)
                    else:
                        xyz = (fixed_coordinate, span_start, z_start)
                        size = (wall_depth, span_end - span_start, z_end - z_start)
                    self.add_box(
                        "Insulation",
                        f"{wall_name} insulation bay {bay_index:02d} part {part_index:02d}",
                        xyz,
                        size,
                        category="Insulation",
                        material="Mineral wool",
                        color="insulation",
                        notes=notes,
                    )
                    self.wall_insulation_area += (span_end - span_start) * (z_end - z_start)

    def build_bay_insulation(self):
        room, wall, door, bench, heater = self.p["room"], self.p["wall"], self.p["door"], self.p["benches"], self.p["heater"]
        width, depth = room["interior_width"], room["interior_depth"]
        sw, sd, spacing = wall["stud_width"], wall["stud_depth"], wall["stud_spacing"]
        inside_offset = wall["internal_cladding_thickness"] + wall["internal_batten_depth"]
        x_left = -inside_offset - sd
        x_right = width + inside_offset
        y_front = -inside_offset - sd
        y_back = depth + inside_offset
        cavity_bottom = wall["floor_gap"] + sw
        # Lower part of the envelope, up to the top of the joists; the part above follows below.
        cavity_top = room["interior_height"] + ceiling_build_up(self.p)
        joist_z = cavity_top - self.p["ceiling"]["joist_depth"]
        trimmer_obstructions = {name: [(start, end, joist_z, cavity_top) for start, end in spans] for name, spans in self.joist_trimmers().items()}

        nogging_obstructions = {name: [piece[1:5] for piece in pieces] for name, pieces in self.noggings().items()}
        for name, (wall_name, start, end, low, high) in self.air_openings().items():
            # The whole width between the studs at the inlet, and the post as well at the outlet.
            nogging_obstructions[wall_name].append((start - sw / 2, end + (sw if name == "outlet" else sw / 2), low, high))

        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        front_positions = self.front_stud_positions()
        front_obstructions = [
            (opening_start, opening_end, cavity_bottom, door["height"]),
            (opening_start - sw, opening_end + sw, door["height"], door["height"] + sw),
        ] + trimmer_obstructions.get("Front", []) + nogging_obstructions["Front"]
        self.add_wall_insulation_bays(
            "Front",
            y_front,
            self.clear_bays(width, sw, self.with_corner_studs(front_positions), inside_offset + sd),
            front_obstructions,
            cavity_bottom,
            cavity_top,
        )

        standard_bays_x = self.clear_bays(width, sw, self.with_corner_studs(self.back_stud_positions()), inside_offset + sd)
        ledger_height = bench["frame_width"]
        upper_frame_z = bench["upper_height"] - bench["slat_thickness"] - bench["frame_depth"]
        upper_ledger_z = upper_frame_z - ledger_height
        self.add_wall_insulation_bays(
            "Back",
            y_back,
            standard_bays_x,
            [(*bay, upper_ledger_z + self.row_offset(index), upper_ledger_z + self.row_offset(index) + ledger_height) for index, bay in enumerate(standard_bays_x)] + trimmer_obstructions.get("Back", []) + nogging_obstructions["Back"],
            cavity_bottom,
            cavity_top,
        )

        side_bays = {side: self.clear_bays(depth, sw, self.side_stud_positions(side)) for side in ("left", "right")}
        upper_y = depth - bench["upper_depth"]
        lower_y = self.lower_bench_front()
        lower_frame_z = bench["lower_height"] - bench["slat_thickness"] - bench["frame_depth"]
        lower_ledger_z = lower_frame_z - ledger_height
        notch = self.lower_bench_notch()

        def ledger_obstructions(side: str) -> list[tuple[float, float, float, float]]:
            lower_start = notch[1] if notch and side == self.heater_corner() else lower_y
            obstructions = []
            for bay_start, bay_end in side_bays[side]:
                if bay_start < lower_y + bench["lower_depth"] and bay_end > lower_start:
                    obstructions.append((bay_start, bay_end, lower_ledger_z, lower_ledger_z + ledger_height))
                if bay_start < depth and bay_end > upper_y:
                    obstructions.append((bay_start, bay_end, upper_ledger_z, upper_ledger_z + ledger_height))
            return obstructions

        left_obstructions, right_obstructions = (ledger_obstructions(side) + nogging_obstructions[side.capitalize()] for side in ("left", "right"))
        self.add_wall_insulation_bays("Left", x_left, side_bays["left"], left_obstructions, cavity_bottom, cavity_top)
        self.add_wall_insulation_bays("Right", x_right, side_bays["right"], right_obstructions, cavity_bottom, cavity_top)

        joist = self.p["ceiling"]
        ceiling_z = cavity_top - joist["joist_depth"]
        ceiling_bays = self.clear_bays(width, joist["joist_width"], self.joist_positions(), inside_offset)
        for index, (x_start, x_end) in enumerate(ceiling_bays, start=1):
            self.add_box(
                "Insulation",
                f"Ceiling insulation bay {index:02d}",
                (x_start, -inside_offset, ceiling_z),
                (x_end - x_start, depth + 2 * inside_offset, joist["joist_depth"]),
                category="Insulation",
                material="Mineral wool",
                color="insulation",
                notes="Nominal snug-fit cavity fill between ceiling joists",
            )
            self.ceiling_insulation_area += (x_end - x_start) * (depth + 2 * inside_offset)

        # Above the joists, insulation fills up to the concrete beside a channel for the
        # pipes; the wall insulation continues up to the stud tops.
        concrete = room["basement_clear_height"]
        opening = self.pipe_opening()
        fill_start, fill_end = -inside_offset, width + inside_offset
        blocks = (("left of pipes", fill_start, opening[0]), ("right of pipes", opening[1], fill_end)) if opening else (("", fill_start, fill_end),)
        for suffix, x_start, x_end in blocks:
            corner, size = (x_start, -inside_offset, cavity_top), (x_end - x_start, depth + 2 * inside_offset, concrete - cavity_top)
            fill = Part.makeBox(*size)
            for plate_corner, plate_size in self.ceiling_plates:
                fill = fill.cut(Part.makeBox(*plate_size, App.Vector(*plate_corner) - App.Vector(*corner)))
            self.add_box("Insulation", f"Ceiling upper insulation {suffix}".strip(), corner, size, category="Insulation", material="Mineral wool", color="insulation", notes="Fills up to the concrete around the ceiling plates; cut to the measured height and line the pipe channel with breathable membrane", shape=fill)
            self.ceiling_upper_insulation_area += (x_end - x_start) * (depth + 2 * inside_offset)
        channel = [(opening[0], opening[1], cavity_top, stud_top(self.p))] if opening else []
        back_positions = self.back_stud_positions()
        for wall_name, fixed, span, positions, obstructions in (
            ("Front", y_front, width, self.with_corner_studs(front_positions), channel),
            ("Back", y_back, width, self.with_corner_studs(back_positions), channel),
            ("Left", x_left, depth, self.side_stud_positions("left"), []),
            ("Right", x_right, depth, self.side_stud_positions("right"), []),
        ):
            # Studs cut short below the pipes do not reach this height.
            full = [x for x in positions if not (channel and wall_name in ("Front", "Back") and x < opening[1] and x + sw > opening[0])]
            self.add_wall_insulation_bays(f"{wall_name} upper", fixed, self.clear_bays(span, sw, full, inside_offset + sd if wall_name in ("Front", "Back") else 0), obstructions, cavity_top, stud_top(self.p))

    def build_envelope(self):
        room, wall = self.p["room"], self.p["wall"]
        width, depth, height = room["interior_width"], room["interior_depth"], room["interior_height"]
        inside = wall["internal_cladding_thickness"]
        batten = wall["internal_batten_depth"]
        foil = wall["foil_thickness_display"]

        self.build_internal_cladding()
        self.build_internal_battens()
        self.add_layer("Foil", "Aluminium vapour barrier", inside + batten, foil, "Vapour barrier", "Sauna aluminium foil", "foil", layer_height=height + inside + batten + foil)
        self.build_bay_insulation()
        self.build_external_cladding(room["basement_clear_height"] - self.p["ceiling_plate"]["board_gap_to_concrete"])
        self.build_sauna_door()

        self.add_box("Foil", "Ceiling aluminium vapour barrier", (-inside - batten, -inside - batten, height + inside + batten), (width + 2 * (inside + batten), depth + 2 * (inside + batten), foil), category="Vapour barrier", material="Sauna aluminium foil", color="foil")

        joist = self.p["ceiling"]
        section = f"{int(joist['joist_width'])}x{int(joist['joist_depth'])}"
        joist_y = -(inside + batten)
        joist_length = depth + 2 * (inside + batten)
        joist_z = height + inside + batten
        for index, x in enumerate(self.joist_positions(), start=1):
            self.add_box("CeilingFraming", f"Ceiling joist {index:02d}", (x, joist_y, joist_z), (joist["joist_width"], joist_length, joist["joist_depth"]), category="Ceiling joist", material="Structural softwood", color="framing", cut_length=joist_length, section=section, notes="Outer joists screwed to the side wall studs" if index in (1, len(self.joist_positions())) else "Angle bracket under each end, on a stud; through the joist trimmer over the door", count_in_cutlist=True)

        self.quantities.append({"item": f"Angle bracket 60 x 60 x 40 mm under {joist['joist_width']:g} x {joist['joist_depth']:g} mm joists", "quantity": 2 * (len(self.joist_positions()) - 2) - 1, "unit": "pieces", "basis": "Both ends of the joists that are not screwed to a side wall, except over the door; size not designed"})
        foil_wall_area = 2 * (width + depth + 4 * (inside + batten)) * (height + inside + batten - wall["floor_gap"]) - self.p["door"]["width"] * (self.p["door"]["height"] - wall["floor_gap"]) + self.door_foil_area
        ceiling_area = (width + 2 * (inside + batten)) * (depth + 2 * (inside + batten))
        cuts = self.internal_cladding_cut_lengths + self.external_cladding_cut_lengths
        packs = {pack["length"]: pack for pack in wall["cladding_stock"]}
        cost = 0.0
        board = f"{wall['cladding_board_width']:g} x {wall['internal_cladding_thickness']:g} mm"
        for length, count in self.stock_pieces(cuts, sorted(packs)).items():
            pack = packs[length]
            order = math.ceil(count * 1.1 / pack["pack_size"] - 1e-9)
            cost += order * pack["pack_price_eur"]
            self.quantities.append({"item": f"Spruce/fir profile boards {board}, {length:g} mm", "quantity": order, "unit": f"packs of {pack['pack_size']}", "basis": f"{count} boards from modeled cuts, plus 10% allowance, rounded up to full packs; {wall['cladding_cover_width']:g} mm cover"})
        self.quantities.append({"item": "Profile boards, estimated cost", "quantity": round(cost, 2), "unit": "EUR", "basis": "Bauhaus prices, December 2026; delivery excluded"})
        for side, lengths in (("Internal", self.internal_cladding_cut_lengths), ("External", self.external_cladding_cut_lengths)):
            self.quantities.append({"item": f"{side} profile boards, installed length", "quantity": round(sum(lengths) / 1000, 2), "unit": "lfm", "basis": "Modeled cuts, door boards included, before saw kerf"})
        self.quantities.append({"item": "Breathable membrane, 10 x 1 m roll", "quantity": 1, "unit": "pieces", "basis": "Three overlapping strips on the back wall, about 7 m; the rest lines the pipe channel"})
        self.quantities.extend(
            [
                {"item": "Wall mineral wool 70 mm", "quantity": round(self.wall_insulation_area / 1_000_000, 2), "unit": "m2", "basis": "Modeled cavity area excluding framing, door, header and blocking; no waste"},
                {"item": "Ceiling mineral wool 70 mm", "quantity": round(self.ceiling_insulation_area / 1_000_000, 2), "unit": "m2", "basis": "Modeled cavity area between joists; no waste"},
                {"item": f"Ceiling mineral wool above joists, {self.p['room']['basement_clear_height'] - self.p['room']['interior_height'] - ceiling_build_up(self.p):.0f} mm", "quantity": round(self.ceiling_upper_insulation_area / 1_000_000, 2), "unit": "m2", "basis": "Up to the concrete beside the pipe channel; no waste; thickness follows the estimated room height"},
                {"item": "Aluminium vapour barrier", "quantity": round((foil_wall_area + ceiling_area) / 1_000_000, 2), "unit": "m2", "basis": "Net area; overlaps and waste excluded"},
            ]
        )

    def lower_bench_front(self) -> float:
        """Depth position of the lower bench front; its rear edge may reach under the upper bench."""
        bench = self.p["benches"]
        return self.p["room"]["interior_depth"] - bench["upper_depth"] + bench["lower_depth_under_upper"] - bench["lower_depth"]

    def heater_corner(self) -> str:
        """Side wall that the heater hangs on or, if it is on the front wall, stands next to."""
        return "right" if self.p["heater"]["wall"] == "right" else "left"

    def lower_bench_notch(self) -> tuple[float, float] | None:
        """Return (length from the side wall next to the heater, depth position where full-width boards start).

        Lower bench boards in front of that position stop short of the heater guard.
        None means that the whole bench is already behind the heater zone.
        """
        room, bench, heater = self.p["room"], self.p["benches"], self.p["heater"]
        pitch = bench["slat_width"] + bench["slat_gap"]
        bench_y = self.lower_bench_front()
        along_wall = heater["offset_from_corner"] + heater["width"] + heater["side_clearance"] + heater["guard"]["upright"] + heater["guard"]["rail_thickness"]
        off_wall = heater["depth"] + heater["front_clearance"] + heater["guard"]["rail_thickness"]
        zone_end, zone_length = (off_wall, along_wall) if heater["wall"] == "front" else (along_wall, off_wall)
        short_boards = math.ceil(max(0, zone_end - bench_y) / pitch)
        if short_boards == 0:
            return None
        if short_boards >= bench["lower_board_count"]:
            raise ValueError("Heater zone leaves no full-width lower bench board to carry the notched bench")
        return zone_length + bench["lower_heater_gap"], bench_y + short_boards * pitch

    def build_bench(self, tier: str, height: float, depth: float, y_start: float, board_count: int, notch: tuple[float, float] | None = None, trim: float = 0):
        room, bench = self.p["room"], self.p["benches"]
        width = room["interior_width"]
        heater_left = self.heater_corner() == "left"
        notch_length, notch_y = notch or (0, y_start)
        short_x, short_width = (notch_length if heater_left else 0), width - notch_length
        slat_t, slat_w, gap = bench["slat_thickness"], bench["slat_width"], bench["slat_gap"]
        # The rearmost board is sawn narrower where full boards would be deeper than the bench.
        last_width = min(slat_w, depth - (board_count - 1) * (slat_w + gap))
        if last_width < 40:
            raise ValueError(f"{tier} bench leaves only {last_width} mm for its rearmost board; use fewer boards")
        board_notes = f"Aspen; cut from {bench['board_stock_length']} mm stock; {int(gap)} mm gaps"
        for index in range(board_count):
            y = y_start + index * (slat_w + gap)
            board_x, board_length = (short_x, short_width) if y < notch_y else (0, width)
            board_w = last_width if index == board_count - 1 else slat_w
            section = f"{slat_t:g}x{board_w:g}"
            self.add_box("Benches", f"{tier} bench top board {index + 1:02d}", (board_x, y, height - slat_t), (board_length, board_w, slat_t), category=f"{tier} bench top board", material="Aspen", color="bench", cut_length=board_length, section=section, notes=board_notes, count_in_cutlist=True)

        # The front board overhangs the frame by the thickness of the trim below it.
        y_start, depth = y_start + trim, depth - trim
        if not notch:
            notch_y = y_start
        fw, fd = bench["frame_width"], bench["frame_depth"]
        frame_z = height - slat_t - fd
        frame_section = f"{int(fw)}x{int(fd)}"
        rails = [("front", y_start, short_x, short_width), ("rear", y_start + depth - fw, 0, width)]
        if notch:
            rails.insert(1, ("middle", notch_y, 0, width))
        for side, y, rail_x, rail_length in rails:
            self.add_box("Benches", f"{tier} bench {side} rail", (rail_x, y, frame_z), (rail_length, fw, fd), category="Bench rail", material="Structural softwood", color="bench", cut_length=rail_length, section=frame_section, count_in_cutlist=True)
        support_positions = self.stud_positions(width, fw, 600)
        if notch:
            support_positions = sorted(support_positions + [short_x if heater_left else short_width - fw])
        for index, x in enumerate(support_positions, start=1):
            in_notch = x < notch_length if heater_left else x + fw > short_width
            rail_y = notch_y if notch and in_notch else y_start
            rail_depth = y_start + depth - rail_y - 2 * fw  # fits between the long rails
            self.add_box("Benches", f"{tier} bench cross rail {index:02d}", (x, rail_y + fw, frame_z), (fw, rail_depth, fd), category="Bench cross rail", material="Structural softwood", color="bench", cut_length=rail_depth, section=frame_section, count_in_cutlist=True)

        if notch and notch_y - y_start > 150:
            # The notched front corner reaches too far past the middle rail to hang free.
            leg_x = short_x if heater_left else short_width - fw
            self.add_box("Benches", f"{tier} bench leg", (leg_x, y_start, 0), (fw, fd, frame_z), category="Bench leg", material="Structural softwood", color="bench", cut_length=frame_z, section=frame_section, notes="Carries the notched corner beside the heater; stand it on a rubber pad and shorten it to suit", count_in_cutlist=True)

        ledger_z = frame_z - fw
        at_rear_wall = math.isclose(y_start + depth, room["interior_depth"])
        ledger_notes = "Fix through the lining into aligned in-wall blocking; fixing and load capacity not designed"
        for side, x in (("left", 0), ("right", width - fd)):
            ledger_y = notch_y if (side == "left") == heater_left else y_start
            ledger_length = y_start + depth - ledger_y - (fd if at_rear_wall else 0)  # butts against the rear ledger
            self.add_box("Benches", f"{tier} {side} wall ledger", (x, ledger_y, ledger_z), (fd, ledger_length, fw), category="Bench wall ledger", material="Structural softwood", color="bench", cut_length=ledger_length, section=frame_section, notes=ledger_notes, count_in_cutlist=True)
        if at_rear_wall:
            self.add_box("Benches", f"{tier} rear wall ledger", (0, room["interior_depth"] - fd, ledger_z), (width, fd, fw), category="Bench wall ledger", material="Structural softwood", color="bench", cut_length=width, section=frame_section, notes=ledger_notes, count_in_cutlist=True)

    def build_backrest(self):
        room, wall, bench = self.p["room"], self.p["wall"], self.p["benches"]
        width, depth = room["interior_width"], room["interior_depth"]
        board_t, board_w, gap = bench["slat_thickness"], bench["slat_width"], bench["slat_gap"]
        board_count = bench["backrest_board_count"]
        bottom_z = bench["upper_height"] + bench["backrest_clearance_above_upper"]
        backrest_height = board_count * board_w + (board_count - 1) * gap
        support_depth = wall["internal_batten_depth"]
        support_width = wall["internal_batten_width"]
        support_section = f"{int(support_depth)}x{int(support_width)}"
        light = bench["backrest_light"]
        start, bottom = light["end_gap"] + light["recess"], bottom_z + light["recess"]
        end, top = width - start, bottom_z + backrest_height - light["recess"]
        frame_y, groove, groove_width = depth - support_depth, light["groove_depth"], light["groove_width"]
        # One groove round the outer edge of the whole frame, routed after assembly.
        ring_y = frame_y + (support_depth - groove_width) / 2
        ring = Part.makeBox(end - start, groove_width, top - bottom, App.Vector(start, ring_y, bottom)).cut(
            Part.makeBox(end - start - 2 * groove, groove_width, top - bottom - 2 * groove, App.Vector(start + groove, ring_y, bottom + groove))
        )
        groove_notes = f"Outer edge grooved {groove_width} x {groove} mm for the LED strip, after assembly; round the groove at the frame corners"
        upright_z, upright_length = bottom + support_width, top - bottom - 2 * support_width
        studs = [stud + (wall["stud_width"] - support_width) / 2 for stud in self.back_stud_positions()[1:-1]]
        pieces = [(f"rail {side}", (start, frame_y, z), (end - start, support_depth, support_width), True, groove_notes) for side, z in (("lower", bottom), ("upper", top - support_width))]
        for index, x in enumerate([start, *studs, end - support_width], start=1):
            stud_notes = "In front of a back wall stud; two 5 x 100 mm screws, through the gaps between the boards into the stud"
            pieces.append((f"support {index:02d}", (x, frame_y, upright_z), (support_width, support_depth, upright_length), x not in studs, stud_notes if x in studs else groove_notes))
        for name, corner, size, grooved, notes in pieces:
            shape = Part.makeBox(*size, App.Vector(*corner)).cut(ring) if grooved else None
            self.add_box("Benches", f"Backrest {name}", (0, 0, 0) if grooved else corner, size, category="Backrest rail" if "rail" in name else "Backrest support", material="Structural softwood", color="bench", cut_length=max(size), section=support_section, notes=notes, count_in_cutlist=True, shape=shape)

        board_y = depth - support_depth - board_t
        board_length = width - 2 * light["end_gap"]
        board_section = f"{int(board_t)}x{int(board_w)}"
        board_notes = f"Aspen; cut from {bench['board_stock_length']} mm stock; {int(gap)} mm gaps"
        for index in range(board_count):
            z = bottom_z + index * (board_w + gap)
            self.add_box("Benches", f"Backrest board {index + 1:02d}", (light["end_gap"], board_y, z), (board_length, board_t, board_w), category="Backrest board", material="Aspen", color="bench", cut_length=board_length, section=board_section, notes=board_notes, count_in_cutlist=True)

    def build_backrest_light(self):
        """LED strip in the groove round the backrest frame, facing outwards on all four sides.

        The strip only bends flat, like a belt. Its two ends meet at the lower corner on the
        heater side, where the cable leaves below 1 m. The groove walls keep the light from
        shining through the gaps between the boards.
        """
        room, wall, bench = self.p["room"], self.p["wall"], self.p["benches"]
        light = bench["backrest_light"]
        width, thickness = light["strip_width"], light["strip_thickness"]
        groove = light["groove_depth"]
        count, batten = bench["backrest_board_count"], wall["internal_batten_depth"]
        bottom = bench["upper_height"] + bench["backrest_clearance_above_upper"] + light["recess"]
        top = bottom + count * bench["slat_width"] + (count - 1) * bench["slat_gap"] - 2 * light["recess"]
        if thickness >= groove or width > light["groove_width"]:
            raise ValueError("Backrest light does not fit in its groove")
        start = light["end_gap"] + light["recess"]
        end = room["interior_width"] - start
        strip_y = room["interior_depth"] - (batten + width) / 2
        run = f"24 V LED strip {width} x {thickness} mm; one uncut loop"
        low, high = bottom + groove - thickness, top - groove
        left, right = start + groove - thickness, end - groove + thickness
        for name, xyz, size in (
            ("lower run", (left, strip_y, low), (right - left, width, thickness)),
            ("left run", (left, strip_y, low + thickness), (thickness, width, high - low - thickness)),
            ("right run", (right - thickness, strip_y, low + thickness), (thickness, width, high - low - thickness)),
            ("upper run", (left, strip_y, high), (right - left, width, thickness)),
        ):
            self.add_box("Lighting", f"Backrest light {name}", xyz, size, category="LED strip", material="LED strip", color="light", notes=run)
        # Along the middle of the strip, with the corners of the groove rounded.
        radius = light["groove_corner_radius"] + thickness / 2
        path = 2 * (right - left + high - low) - (8 - 2 * math.pi) * radius
        length, power = light["strip_length"], light["strip_length"] / 1000 * light["power_per_metre"]
        if not 10 <= path - length <= 40:
            raise ValueError(f"Backrest light strip of {length} mm does not suit its groove of {path:.0f} mm")
        if power > 0.8 * light["power_supply_watts"]:
            raise ValueError("Backrest light needs a stronger power supply")
        self.quantities.append({"item": "Backrest LED strip, 24 V RGBWW", "quantity": round(length / 1000, 2), "unit": "m", "basis": f"One piece; the groove round the backrest frame is {path:.0f} mm long; about {power:.0f} W"})

        outside = -wall_build_up(self.p)
        notes = "Position provisional, electrician to confirm; at most 40 C around it"
        # Both boxes are out of sight behind the sauna; the cable of the strip goes straight through the back wall.
        start_x, back = light["controls_start_x"], self.corner_reach()[1] + wall["back_membrane_thickness_display"]
        for name, note in (
            ("power_supply", "230 V to 24 V, switched by the light output of the Fenix control"),
            ("controller", "Dims and colours the strip; set it to RGBW; keeps its setting when switched off"),
        ):
            length_x, height_z, depth_y = light[name]
            bottom_height = light[f"{name}_bottom_height"]
            corner, size = self.wall_box("Back", start_x, start_x + length_x, bottom_height, bottom_height + height_z, back, back + depth_y)
            self.add_box("Lighting", f"Light {name.replace('_', ' ')}", corner, size, category="Light control", material="Control unit", color="seal", notes=f"{note}. Behind the sauna, reached through a removable piece of the side boards. {notes}")
        length_x, height_z, _ = light["controller"]
        reach = room["interior_depth"] + back - strip_y + abs(start_x + length_x / 2 - left) + light["controller_bottom_height"] + height_z / 2 - low
        if reach > 0.8 * light["cable_length"]:
            raise ValueError(f"Backrest light controller is {reach:.0f} mm of cable away from the strip; move it closer")
        self.add_cylinder("Lighting", "Light remote control", (light["remote_centre_x"], outside, light["remote_centre_height"]), (0, -1, 0), light["remote_thickness"], light["remote_diameter"], category="Light control", material="Control unit", color="seal", notes="Radio remote with two AAA batteries; needs no cable, screwed to the boards below the Fenix panel")

    def build_step(self):
        """Short third bench as a step: one side on a wall ledger, the other on two legs."""
        bench, width = self.p["benches"], self.p["room"]["interior_width"]
        step, pad = bench["step"], self.p["wall"]["floor_gap"]
        side, start, end, ledger_z, frame_z = self.step_layout()
        slat_t, slat_w, gap = bench["slat_thickness"], bench["slat_width"], bench["slat_gap"]
        fw, fd, depth = bench["frame_width"], bench["frame_depth"], end - start
        length = step["width"] - slat_t  # the trim covers the board ends within the overall width
        x, trim_x = (width - length, width - step["width"]) if side == "right" else (0, length)
        wall_x, free_x = (width - fw, x) if side == "right" else (0, length - fw)
        section = f"{fw:g}x{fd:g}"
        for index in range(step["board_count"]):
            self.add_box("Benches", f"Step top board {index + 1:02d}", (x, start + index * (slat_w + gap), step["height"] - slat_t), (length, slat_w, slat_t), category="Step top board", material="Aspen", color="bench", cut_length=length, section=f"{slat_t:g}x{slat_w:g}", notes="Screwed from below; round the edges", count_in_cutlist=True)
        self.add_box("Benches", "Step edge trim", (trim_x, start, step["height"] - slat_w), (slat_t, depth, slat_w), category="Step edge trim", material="Aspen", color="bench", cut_length=depth, section=f"{slat_t:g}x{slat_w:g}", notes="Covers the board ends; screw from behind through the cross rail and round the top edge", count_in_cutlist=True)
        timber = {"material": "Structural softwood", "color": "bench", "section": section, "count_in_cutlist": True}
        for name, y in (("front", start), ("rear", end - fw)):
            self.add_box("Benches", f"Step {name} rail", (x, y, frame_z), (length, fw, fd), category="Step rail", cut_length=length, **timber)
        for name, rail_x in (("wall-side", wall_x), ("free", free_x)):
            self.add_box("Benches", f"Step {name} cross rail", (rail_x, start + fw, frame_z), (fw, depth - 2 * fw, fd), category="Step cross rail", cut_length=depth - 2 * fw, **timber)
        self.add_box("Benches", "Step wall ledger", (width - fd if side == "right" else 0, start, ledger_z), (fd, depth, fw), category="Bench wall ledger", cut_length=depth, notes="Fix through the lining into the nogging and the stud behind it", **timber)
        for name, y in (("front", start), ("rear", end - fd)):
            self.add_box("Benches", f"Step {name} leg", (free_x, y, pad), (fw, fd, frame_z - pad), category="Step leg", cut_length=frame_z - pad, notes="Trim to the floor; seal the lower end", **timber)
            self.add_box("Benches", f"Step {name} leg pad", (free_x, y, 0), (fw, fd, pad), category="Step leg pad", material="Solid EPDM rubber", color="seal", section=section, notes="As under the studs")
        boards = self.stock_pieces([length] * step["board_count"] + [depth], [bench["board_stock_length"]])
        self.quantities.append({"item": "Aspen bench boards for the step", "quantity": sum(boards.values()), "unit": "pieces", "basis": f"{step['board_count']} boards of {length:g} mm and a trim of {depth:g} mm"})
        self.quantities.append({"item": "Solid EPDM rubber pads for the step legs", "quantity": 2, "unit": "pieces", "basis": "Same size as the stud pads"})

    def build_benches(self):
        room, bench = self.p["room"], self.p["benches"]
        upper_y = room["interior_depth"] - bench["upper_depth"]
        lower_y = self.lower_bench_front()
        self.build_bench("Upper", bench["upper_height"], bench["upper_depth"], upper_y, bench["upper_board_count"], trim=bench["slat_thickness"])
        self.build_bench("Lower", bench["lower_height"], bench["lower_depth"], lower_y, bench["lower_board_count"], self.lower_bench_notch())

        fascia_count = bench["upper_fascia_count"]
        if fascia_count != 1:
            raise ValueError(f"The current upper fascia layout requires exactly one board, got {fascia_count}")
        board_t, board_w, gap = bench["slat_thickness"], bench["slat_width"], bench["slat_gap"]
        trim_height = bench["upper_fascia_height"]
        if trim_height > board_w:
            raise ValueError("Upper bench front trim is higher than the board it is sawn from")
        board_notes = f"Aspen; cut from {bench['board_stock_length']} mm stock and sawn to {trim_height:g} mm height"
        self.add_box("Benches", "Upper bench front fascia", (0, upper_y, bench["upper_height"] - board_t - trim_height), (room["interior_width"], board_t, trim_height), category="Upper bench fascia board", material="Aspen", color="bench", cut_length=room["interior_width"], section=f"{board_t:g}x{trim_height:g}", notes=board_notes, count_in_cutlist=True)

        self.build_backrest()
        self.build_backrest_light()
        narrow = bench["upper_depth"] < bench["upper_board_count"] * (board_w + gap) - gap
        self.narrow_bench_boards, full_upper = int(narrow), bench["upper_board_count"] - int(narrow)
        aspen_board_count = full_upper + fascia_count + bench["lower_board_count"] + bench["backrest_board_count"]
        self.quantities.append(
            {
                "item": f"Aspen boards {int(board_t)}x{int(board_w)}x{int(bench['board_stock_length'])} mm",
                "quantity": aspen_board_count,
                "unit": "pieces",
                "basis": f"{full_upper} upper top + {fascia_count} upper fascia + {bench['backrest_board_count']} backrest + {bench['lower_board_count']} lower top",
            }
        )

    def build_heater(self):
        """Simplified Harvia Spirit outline with its published safety distances, guard, sensor and controls."""
        room, heater = self.p["room"], self.p["heater"]
        width, depth, height = heater["width"], heater["depth"], heater["height"]
        side, front = heater["side_clearance"], heater["front_clearance"]
        offset, z = heater["offset_from_corner"], heater["bottom_height"]
        on_front, on_right = heater["wall"] == "front", heater["wall"] == "right"

        def place(along: float, off: float, bottom: float, size_along: float, size_off: float, size_z: float):
            """Corner and size of a part, given its distances along the heater wall and off it."""
            if on_front:
                return (along, off, bottom), (size_along, size_off, size_z)
            return (room["interior_width"] - off - size_off if on_right else off, along, bottom), (size_off, size_along, size_z)

        # Barrel-shaped cage, drawn at the origin and placed by add_box: widest at mid height,
        # trimmed to the published envelope.
        corner, size = place(offset, 0, z, width, depth, height)
        rings = []
        for level, scale in ((0, 0.60), (0.25, 0.90), (0.55, 1.0), (0.85, 0.84), (1.0, 0.45)):
            circle = Part.Wire(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 1).toShape())
            half_depth, half_width = depth / 2 * max(scale, 0.7), width / 2 * scale
            if on_front:
                half_x, centre_x, half_y, centre_y = half_width, width / 2, half_depth, half_depth
            else:
                half_x, centre_x, half_y, centre_y = half_depth, depth - half_depth if on_right else half_depth, half_width, width / 2
            rings.append(circle.transformGeometry(App.Matrix(half_x, 0, 0, centre_x, 0, half_y, 0, centre_y, 0, 0, 1, level * height)))
        body = Part.makeLoft(rings, True).common(Part.makeBox(*size))
        self.add_box("Heater", heater["model"], corner, size, category="Heater", material="Steel and stones", color="heater", notes=f"{heater['item_number']}, {heater['power_kw']} kW; simplified outline within {width}x{depth}x{height} mm", shape=body)
        self.add_box("References", "Heater safety distances", *place(offset - side, 0, 0, width + 2 * side, depth + front, z + height + heater["ceiling_clearance"]), category="Reference only", material="Not applicable", color="reference", notes="Harvia product page distances to combustible material; the supplied manual governs", transparency=85)

        sensor = heater["sensor"]
        self.add_box("Heater", "Heater temperature sensor", *place(offset + width / 2 - sensor["width"] / 2, 0, room["interior_height"] - sensor["ceiling_distance"] - sensor["height"], sensor["width"], sensor["depth"], sensor["height"]), category="Heater control", material="Control unit", color="seal", notes="On the heater centre line, 100 mm below the ceiling; no air inlet within 1000 mm")
        outside = -wall_build_up(self.p)
        unit, panel = heater["power_unit"], heater["control_panel"]
        # Outside on the side wall next to the heater, round the corner from the door.
        corner, size = self.wall_box(self.heater_corner().capitalize(), unit["centre_y"] - unit["width"] / 2, unit["centre_y"] + unit["width"] / 2, unit["bottom_height"], unit["bottom_height"] + unit["height"], -outside, unit["depth"] - outside)
        self.add_box("Heater", "Heater power unit", corner, size, category="Heater control", material="Control unit", color="control_white", notes="Position provisional, electrician to confirm; cable glands must point down; keep its cover accessible")
        self.add_box("Heater", "Heater control panel", (panel["centre_x"] - panel["width"] / 2, outside - panel["depth"], panel["centre_height"] - panel["height"] / 2), (panel["width"], panel["depth"], panel["height"]), category="Heater control", material="Control unit", color="seal", notes="Fenix panel, included with the heater")

        # The guard is timber, so it hangs completely outside the safety distances. It is
        # carried by the two walls of the corner and does not touch the floor.
        guard = heater["guard"]
        post, thickness, rail_width = guard["upright"], guard["rail_thickness"], guard["rail_width"]
        bottom, top, count = guard["bottom_height"], guard["height"], guard["rail_count"]
        if top > z + height:
            raise ValueError("Heater guard must not be higher than the heater")
        if offset < side + post:
            raise ValueError("The guard post does not fit between the corner and the heater's side clearance")
        outer = offset + width + side + post  # outer faces of the uprights, which carry the rails
        guard_end = outer + thickness
        if on_front and guard_end > self.p["door"]["x"]:
            raise ValueError("Heater guard reaches into the door opening")
        pitch = (top - bottom - rail_width) / (count - 1)
        far_side, zone_front = "door" if on_front else "bench", depth + front

        def add_guard(name, corner_and_size, length, section, material, notes):
            self.add_box("HeaterGuard", f"Heater guard {name}", *corner_and_size, category="Heater guard", material=material, color="guard", cut_length=length, section=section, notes=notes, count_in_cutlist=True)

        for name, along, off, notes in (
            ("corner wall upright", 0, zone_front - post, "Screwed through lining and batten into the wall stud behind"),
            ("outer upright", outer - post, zone_front - post, "Hangs from the rails; does not touch the floor"),
            (f"{far_side}-side wall upright", outer - post, 0, "Screwed through lining and batten into two noggings"),
        ):
            add_guard(name, place(along, off, bottom, post, post, top - bottom), top - bottom, f"{post}x{post}", "Planed spruce", notes + "; choose a piece without knots or resin")
        for index in range(count):
            rail_z = bottom + index * pitch
            rail = (f"{thickness}x{rail_width}", "Aspen", f"{pitch - rail_width:.0f} mm gaps; screwed flat onto the outside of the uprights")
            add_guard(f"front rail {index + 1}", place(0, zone_front, rail_z, guard_end, thickness, rail_width), guard_end, *rail)
            add_guard(f"{far_side}-side rail {index + 1}", place(outer, 0, rail_z, thickness, zone_front, rail_width), zone_front, *rail)
        # The rails and the narrow rear board of the upper bench are sawn lengthwise from spare bench boards.
        bench, saw_cut = self.p["benches"], 3
        strips = self.narrow_bench_boards + sum(self.stock_pieces([guard_end, zone_front] * count, [bench["board_stock_length"]]).values())
        strips_per_board = int((bench["slat_width"] + saw_cut) // (rail_width + saw_cut))
        if thickness != bench["slat_thickness"] or strips_per_board < 1:
            raise ValueError("Heater guard rails cannot be sawn from the bench boards")
        self.quantities.append({"item": "Aspen bench boards to saw lengthwise", "quantity": math.ceil(strips / strips_per_board), "unit": "pieces", "basis": f"{strips} strips for {2 * count} heater guard rails and {self.narrow_bench_boards} narrow rear bench board, {strips_per_board} sawn from each board"})

        clear_above = room["interior_height"] - z - height
        floor_low, floor_high = heater["floor_clearance_range"]
        volume_low, volume_high = heater["room_volume_range"]
        window = self.p["door"]["window"]
        glass_area = (window["width"] + 2 * window["glass_lap"]) * (window["height"] + 2 * window["glass_lap"]) / 1_000_000
        volume = room["interior_width"] * room["interior_depth"] * room["interior_height"] / 1_000_000_000
        sizing_volume = volume + heater["uninsulated_volume_per_m2"] * glass_area
        source = f"{heater['model']}, Harvia product page"
        for check, passed, value, requirement in (
            ("Heater minimum room height", room["interior_height"] >= heater["min_room_height"], f"{room['interior_height']:.0f} mm clear", f"at least {heater['min_room_height']} mm"),
            ("Heater distance to ceiling", clear_above >= heater["ceiling_clearance"], f"{clear_above:.0f} mm", f"at least {heater['ceiling_clearance']} mm"),
            ("Heater distance to floor", floor_low <= z <= floor_high, f"{z:.0f} mm", f"{floor_low} to {floor_high} mm"),
            ("Heater output for sauna volume", volume_low <= volume and sizing_volume <= volume_high, f"{volume:.2f} m3; {sizing_volume:.2f} m3 with door glass", f"{volume_low} to {volume_high} m3"),
        ):
            self.checks.append({"check": check, "status": "PASS" if passed else "FAIL", "value": value, "requirement": requirement, "notes": source})

    def check_ventilation(self):
        """Compare the open area of the floor gap with the round air openings that Harvia recommends."""
        room, wall, heater, vent = self.p["room"], self.p["wall"], self.p["heater"], self.p["ventilation"]
        width, depth, gap, pad = room["interior_width"], room["interior_depth"], wall["floor_gap"], wall["stud_width"]
        total = (2 * (width + depth) - self.stud_pad_count * pad) * gap / 100
        heater_start, heater_end = heater["offset_from_corner"], heater["offset_from_corner"] + heater["width"]
        on_front = heater["wall"] == "front"
        bays = self.clear_bays(width if on_front else depth, pad, self.front_stud_positions() if on_front else self.side_stud_positions(heater["wall"]))
        reach = 100  # count only the gap within this distance of the heater
        near_heater = sum(max(0, min(end, heater_end + reach) - max(start, heater_start - reach)) for start, end in bays) * gap / 100
        inlet, outlet = (math.pi * vent[key] ** 2 / 400 for key in ("inlet_diameter", "outlet_diameter"))
        airflow = width * depth * room["interior_height"] / 1_000_000_000 * vent["air_changes_per_hour"]
        self.checks.append(
            {
                "check": "Ventilation through the floor gap",
                "status": "PENDING" if near_heater >= inlet and total - near_heater >= outlet else "FAIL",
                "value": f"{gap:.0f} mm gap all round: {total:.0f} cm2 in total, {near_heater:.0f} cm2 beside the heater",
                "requirement": f"at least {inlet:.0f} cm2 by the heater and {outlet:.0f} cm2 elsewhere, as {vent['inlet_diameter']} and {vent['outlet_diameter']} mm pipes; {airflow:.0f} m3/h for {vent['air_changes_per_hour']} air changes per hour",
                "notes": "Harvia specifies round openings, not a floor gap; confirm with the dealer; airflow is not calculated",
            }
        )
        inlet_area, outlet_area = ((end - start) * (high - low) / 100 for _, start, end, low, high in self.air_openings().values())
        self.checks.append(
            {
                "check": "Framed air openings",
                "status": "PASS" if inlet_area >= inlet and outlet_area >= outlet else "FAIL",
                "value": f"inlet {inlet_area:.0f} cm2 under the heater; outlet {outlet_area:.0f} cm2 in the opposite corner",
                "requirement": f"at least {inlet:.0f} and {outlet:.0f} cm2, as {vent['inlet_diameter']} and {vent['outlet_diameter']} mm pipes",
                "notes": "Harvia manual; keep both open while the heater is on, unless the floor gap proves to be enough",
            }
        )
        self.quantities.append({"item": f"Solid EPDM rubber stud pads, {wall['stud_width']:.0f}x{wall['stud_depth']:.0f}x{gap:.0f} mm", "quantity": self.stud_pad_count, "unit": "pieces", "basis": "One under each stud and door post"})

    def build_person(self):
        """Add simplified figures lying and sitting on both benches, for scale only."""
        room, bench, person = self.p["room"], self.p["benches"], self.p["person"]
        scale = person["height"] / 1800
        if person["height"] > room["interior_width"]:
            raise ValueError("Person is taller than the upper bench is long")
        # Drawn at 1800 mm: distance from the crown along the body, offset across it, height above the bench.
        x_dir = App.Vector(1, 0, 0)

        def limb(sections, side=0):
            wires = []
            for along, across, half_width, half_height in sections:
                ellipse_axes = (half_width, half_height)
                circle = Part.Wire(Part.Circle(App.Vector(0, 0, 0), x_dir, 1).toShape())
                matrix = App.Matrix(1, 0, 0, along, 0, ellipse_axes[0], 0, side * across, 0, 0, ellipse_axes[1], half_height)
                wires.append(circle.transformGeometry(matrix))
            return Part.makeLoft(wires, True)

        def ellipsoid(centre, radii):
            matrix = App.Matrix(radii[0], 0, 0, centre[0], 0, radii[1], 0, centre[1], 0, 0, radii[2], centre[2])
            return Part.makeSphere(1).transformGeometry(matrix)

        parts = [
            ellipsoid((118, 0, 100), (118, 78, 98)),
            limb(((190, 0, 58, 60), (330, 0, 70, 75))),
            limb(((285, 0, 95, 70), (340, 0, 205, 98), (480, 0, 180, 115), (680, 0, 150, 98), (860, 0, 175, 108), (950, 0, 150, 85))),
        ]
        for side in (-1, 1):
            parts += [
                limb(((860, 90, 82, 85), (1270, 95, 56, 60), (1400, 95, 56, 58), (1730, 95, 36, 40)), side),
                ellipsoid((1755, side * 100, 115), (45, 45, 115)),
                limb(((320, 215, 40, 60), (620, 232, 40, 42), (880, 232, 27, 30)), side),
                ellipsoid((950, side * 230, 24), (85, 38, 22)),
            ]
        figure = parts[0].multiFuse(parts[1:])
        figure = figure.scaled(scale) if scale != 1 else figure
        length_margin = (room["interior_width"] - person["height"]) / 2
        upper_front, lower_front = room["interior_depth"] - bench["upper_depth"], self.lower_bench_front()
        head_right = person["head_end"] == "right"
        origin_x = room["interior_width"] - length_margin if head_right else length_margin
        rotation = App.Rotation(App.Vector(0, 0, 1), 180 if head_right else 0)
        for tier, front, back in (("upper", upper_front, self.backrest_front()), ("lower", lower_front, lower_front + bench["lower_depth"])):
            lying = self.add_box("Person", f"Person lying on {tier} bench", (0, 0, 0), (1, 1, 1), category="Reference only", material="Not applicable", color="person", notes=f"{person['height']:.0f} mm tall figure for scale; hidden by default, select it and press the space bar to show it", shape=figure)
            lying.Placement = App.Placement(App.Vector(origin_x, (front + back) / 2, bench[f"{tier}_height"]), rotation)
            if lying.ViewObject is not None:
                lying.ViewObject.Visibility = False  # shares its bench with the sitting figure

        # On the upper bench the knees only bend in front of the seat, so the figure sits forward and leans on the
        # backrest. On the lower bench it sits upright against the front of the upper bench.
        knee_clearance = 10
        reach, shin = 555 * scale, 50 * scale
        for tier, x, seat, seat_front, rest in (
            ("upper", person["sitting_upper_x"], bench["upper_height"], upper_front, self.backrest_front()),
            ("lower", person["sitting_lower_x"], bench["lower_height"], lower_front, upper_front),
        ):
            back = min(rest, seat_front + reach - shin - knee_clearance)
            lean = math.degrees(math.asin(min(1, (rest - back) / (500 * scale))))
            floor = bench["lower_height"] if tier == "upper" else 0
            figure = self.sitting_figure(lean, hanging=seat - floor > 460 * scale)
            figure = figure.scaled(scale) if scale != 1 else figure
            self.add_box("Person", f"Person sitting on {tier} bench", (0, 0, 0), (1, 1, 1), category="Reference only", material="Not applicable", color="person", notes=f"{person['height']:.0f} mm tall figure for scale; select it and press the space bar to hide it", shape=figure).Placement.Base = App.Vector(x, back, seat)

    def backrest_front(self) -> float:
        """Depth position of the face of the backrest boards."""
        return next(o for o in self.solids if o.Label == "Backrest board 01").Shape.BoundBox.YMin

    @staticmethod
    def sitting_figure(lean: float, hanging: bool):
        """1800 mm tall figure sitting at the origin: back at y = 0, facing -y, seat at z = 0; lean in degrees."""
        def capsule(start, end, r_start, r_end):
            axis = end - start
            body = Part.makeCylinder(r_start, axis.Length, start, axis) if r_start == r_end else Part.makeCone(r_start, r_end, axis.Length, start, axis)
            return [body, Part.makeSphere(r_start, start), Part.makeSphere(r_end, end)]

        def stretched(shape, x, y=1.0, z=1.0):
            return shape.transformGeometry(App.Matrix(x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0))

        point, hip = App.Vector, App.Vector(0, -105, 100)
        turn = App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), -lean), hip)
        trunk = [stretched(shape, 1.7) for shape in capsule(hip, point(0, -105, 500), 100, 105)]
        trunk += capsule(point(0, -110, 560), point(0, -110, 760), 58, 55)
        head = stretched(Part.makeSphere(1), 78, 98, 118)
        head.translate(point(0, -115, 822))
        trunk.append(head)
        for shape in trunk:
            shape.Placement = turn.multiply(shape.Placement)
        parts = trunk
        for side in (-1, 1):
            shoulder = turn.multVec(point(side * 185, -105, 550))
            elbow, wrist = point(side * 225, -140, 300), point(side * 130, -400, 175)
            knee, ankle = point(side * 110, -555, 55), point(side * 110, -555, -370)
            toe = ankle + (point(0, -150, -95) if hanging else point(0, -185, -50))
            heel = ankle + (point(0, 25, -35) if hanging else point(0, 25, -45))
            for start, end, r_start, r_end in (
                (shoulder, elbow, 50, 40), (elbow, wrist, 40, 28), (wrist, point(side * 110, -480, 130), 28, 24),
                (point(side * 90, -105, 82), knee, 80, 55), (knee, ankle, 50, 36), (heel, toe, 35, 30),
            ):
                parts += capsule(start, end, r_start, r_end)
        return Part.makeCompound(parts)  # fusing them takes far longer and looks the same

    def build_reference_geometry(self):
        room, wall = self.p["room"], self.p["wall"]
        ceiling_top = room["interior_height"] + wall["internal_cladding_thickness"] + wall["internal_batten_depth"] + wall["insulation_depth"]
        remaining = room["basement_clear_height"] - ceiling_top
        self.quantities.append({"item": "Clear internal volume", "quantity": round(room["interior_width"] * room["interior_depth"] * room["interior_height"] / 1_000_000_000, 2), "unit": "m3", "basis": "Before benches and heater"})
        self.quantities.append({"item": "Space between ceiling build-up and concrete", "quantity": round(remaining, 1), "unit": "mm", "basis": "Above the sauna ceiling build-up; contains ceiling plates and water pipes"})

        plate_bottom = ceiling_plate_underside(self.p)
        derived_outer_width = room["interior_width"] + 2 * wall_build_up(self.p)
        derived_outer_depth = room["interior_depth"] + 2 * wall_build_up(self.p)
        opening, post = self.pipe_opening(), self.hinge_post_position()
        clear_of_pipes = opening is None or post + wall["stud_width"] <= opening[0] or post >= opening[1]
        self.checks.append(
            {
                "check": "Door hinge post runs full height",
                "status": "PASS" if clear_of_pipes else "REVIEW",
                "value": f"hinge post at {post:.0f} to {post + wall['stud_width']:.0f} mm" + (f"; pipe opening {opening[0]:.0f} to {opening[1]:.0f} mm" if opening else ""),
                "requirement": "At least one door post on the hinge side must reach the ceiling plate beside the pipes",
                "notes": "Shift the door with door.offset_from_centre once the pipes are measured",
            }
        )
        self.checks.append(
            {
                "check": "Finished outside footprint",
                "status": "PASS" if math.isclose(derived_outer_width, room["outer_width"]) and math.isclose(derived_outer_depth, room["outer_depth"]) else "FAIL",
                "value": f"{derived_outer_width:.0f} x {derived_outer_depth:.0f} mm",
                "requirement": f"{room['outer_width']:.0f} x {room['outer_depth']:.0f} mm",
                "notes": f"Derived clear interior {room['interior_width']:.0f} x {room['interior_depth']:.0f} mm",
            }
        )
        self.checks.append(
            {
                "check": "Ceiling build-up to ceiling-plate underside",
                "status": "PASS" if ceiling_top <= plate_bottom else "FAIL",
                "value": f"finish top {ceiling_top:.1f} mm; plate underside {plate_bottom:.1f} mm",
                "requirement": "Ceiling build-up must not extend above the ceiling-plate underside",
                "notes": f"{plate_bottom - ceiling_top:.0f} mm between ceiling build-up and ceiling-plate underside",
            }
        )
        self.checks.append(
            {
                "check": "Bench wall-ledger support",
                "status": "PENDING",
                "value": ("No floor legs; " if self.lower_bench_notch() is None else "Lower bench notched at the heater; ") + "ledgers bear on full-clear-bay noggings fixed between studs",
                "requirement": "Size ledgers, blocking and corrosion-resistant fixings for the design loads",
                "notes": "Seal vapour-barrier penetrations and verify the complete load path before construction",
            }
        )
        sw = self.p["wall"]["stud_width"]
        width, depth, door = room["interior_width"], room["interior_depth"], self.p["door"]
        spacing = self.p["wall"]["stud_spacing"]
        widest = {
            "front": max(end - start for start, end in self.clear_bays(width, sw, self.front_stud_positions()) if not math.isclose(start, door["x"])),
            "back": max(end - start for start, end in self.clear_bays(width, sw, self.back_stud_positions())),
            **{side: max(end - start for start, end in self.clear_bays(depth, sw, self.side_stud_positions(side))) for side in ("left", "right")},
        }
        self.checks.append(
            {
                "check": "Mineral-wool product and framing grid",
                "status": "PENDING",
                "value": "widest clear bay: " + ", ".join(f"{name} {bay:.0f} mm" for name, bay in widest.items()) + f"; {self.p['wall']['insulation_depth']:.0f} mm depth",
                "requirement": "Select an insulation product suitable for the assembly and cut it for a firm, gap-free fit",
                "notes": "Sized for common German 575/600 mm flexible products; verify the required 70 mm thickness",
            }
        )

    def build_sauna_door(self):
        """Build a framed, insulated and clad door that continues the wall boards.

        The leaf is thinner than the wall so that its inner edge clears the latch-side
        stud. Geometry is laid out closed with right-hand hinges, mirrored for left-hand
        ones, then turned about the hinge axis by open_angle.
        """
        room, wall, door = self.p["room"], self.p["wall"], self.p["door"]
        if door["hinge"] not in ("left", "right"):
            raise ValueError("Sauna door hinge must be 'left' or 'right'")
        hinge_left = door["hinge"] == "left"
        opening_start, opening_end = door["x"], door["x"] + door["width"]
        front_y = -wall_build_up(self.p)
        outer, inner = wall["external_cladding_thickness"], wall["internal_cladding_thickness"]
        core, member, foil = door["frame_depth"], door["frame_width"], wall["foil_thickness_display"]
        thickness = outer + core + inner
        gap, inset = door["edge_gap"], door["core_inset"]
        face_x = (opening_start + gap, opening_end - gap)
        core_x = (face_x[0] + inset, face_x[1] - inset)
        top = door["height"] - gap
        core_z = (wall["floor_gap"], top - inset)
        core_y, inner_y = front_y + outer, front_y + outer + core
        axis_beyond, axis_in_front = self.door_hinge_axis()
        axis_x, axis_y = opening_end + axis_beyond, front_y - axis_in_front
        # Each latch-side corner is closest to the stud as it passes the outer wall face.
        swing_clearance = min(
            axis_x - opening_start - math.sqrt((axis_x - x) ** 2 + (axis_in_front + corner_depth) ** 2 - axis_in_front**2)
            for x, corner_depth in ((face_x[0], outer), (core_x[0], thickness))
        )
        if swing_clearance <= 0:
            raise ValueError("Sauna door leaf is too thick to swing clear of the latch-side stud")

        pivot = App.Vector(opening_start + opening_end - axis_x if hinge_left else axis_x, axis_y, 0)
        turn = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), door["open_angle"] * (-1 if hinge_left else 1)), pivot)
        mass = 0.0
        densities = {"Tempered safety glass": 2500, "Spruce": 450, "Structural softwood": 450, "Mineral wool": 40}

        def add(name, x, y, z, *, moves=True, **properties):
            nonlocal mass
            x_start = opening_start + opening_end - x[1] if hinge_left else x[0]
            size = (x[1] - x[0], y[1] - y[0], z[1] - z[0])
            obj = self.add_box("Door", name, (x_start, y[0], z[0]), size, **properties)
            if moves:
                obj.Placement = turn.multiply(obj.Placement)
                mass += size[0] * size[1] * size[2] / 1e9 * densities.get(properties["material"], 0)
            return obj

        def add_round(name, x, y, z, direction, length, diameter, *, moves=True, **properties):
            obj = self.add_cylinder("Door", name, (opening_start + opening_end - x if hinge_left else x, y, z), direction, length, diameter, **properties)
            if moves:
                obj.Placement = turn.multiply(obj.Placement)
            return obj

        # Window: (x_start, x_end, z_start, z_end) of the visible glass, the pane and the core opening.
        window = door["window"]
        window_x = (opening_start + opening_end - window["width"]) / 2
        visible = (window_x, window_x + window["width"], window["bottom_height"], window["bottom_height"] + window["height"])

        def grown(margin):
            return visible[0] - margin, visible[1] + margin, visible[2] - margin, visible[3] + margin

        pane, rebate = grown(window["glass_lap"]), grown(window["glass_lap"] + window["glass_edge_gap"])

        strip = door["edge_strip_width"]
        field_x, field_z = (core_x[0] + strip, core_x[1] - strip), (core_z[0] + strip, core_z[1] - strip)
        strips = {"category": "Door edge strip", "material": "Spruce", "color": "cladding_inside", "section": f"{inner:g}x{strip:g}", "notes": "Flat face for the door seal, flush with the inner boards", "count_in_cutlist": True}
        inner_faces = (inner_y, inner_y + inner)
        for name, x in (("latch side", (core_x[0], field_x[0])), ("hinge side", (field_x[1], core_x[1]))):
            add(f"Door edge strip {name}", x, inner_faces, core_z, cut_length=core_z[1] - core_z[0], **strips)
        for name, z in (("bottom", (core_z[0], field_z[0])), ("top", (field_z[1], core_z[1]))):
            add(f"Door edge strip {name}", field_x, inner_faces, z, cut_length=field_x[1] - field_x[0], **strips)

        cover = wall["cladding_cover_width"]
        board_notes = "Door board aligned with the wall courses"
        for side, x, y, first, z_range, color, lengths, hole in (
            ("outer", face_x, (front_y, core_y), wall["floor_gap"], (wall["floor_gap"], top), "cladding_outside", self.external_cladding_cut_lengths, visible),
            ("inner", field_x, inner_faces, wall["floor_gap"], field_z, "cladding_inside", self.internal_cladding_cut_lengths, rebate),
        ):
            course = math.floor((z_range[0] - first) / cover)
            number = 0
            while first + course * cover < z_range[1]:
                z = (max(z_range[0], first + course * cover), min(z_range[1], first + (course + 1) * cover))
                number, course = number + 1, course + 1
                label = f"Door {side} board {number:02d}"
                style = {"category": "Door cladding board", "material": "Spruce", "color": color, "section": f"{y[1] - y[0]:g}x{wall['cladding_board_width']:g}"}
                beside = (("left of window", (x[0], hole[0])), ("right of window", (hole[1], x[1])))
                if hole[2] <= z[0] and z[1] <= hole[3]:
                    for suffix, part in beside:
                        add(f"{label} {suffix}", part, y, z, cut_length=part[1] - part[0], notes=board_notes, count_in_cutlist=True, **style)
                        lengths.append(part[1] - part[0])
                    continue
                full = (z[0], hole[2]) if z[0] < hole[2] < z[1] else (hole[3], z[1]) if z[0] < hole[3] < z[1] else z
                add(label, x, y, full, cut_length=x[1] - x[0], notes=board_notes + ("" if full == z else "; notched for the window"), count_in_cutlist=True, **style)
                lengths.append(x[1] - x[0])
                if full != z:
                    rest = (full[1], z[1]) if full[0] == z[0] else (z[0], full[0])
                    for suffix, part in beside:
                        add(f"{label} notch {suffix}", part, y, rest, notes="Part of the notched board", **style)

        section = f"{int(core)}x{int(member)}"
        frame = {"category": "Door frame member", "material": "Structural softwood", "color": "framing", "section": section, "notes": "Straight, dry timber; joints and bracing against sagging not designed", "count_in_cutlist": True}
        core_faces = (core_y, inner_y)
        for name, x in (("latch stile", (core_x[0], core_x[0] + member)), ("hinge stile", (core_x[1] - member, core_x[1]))):
            add(f"Door {name}", x, core_faces, core_z, cut_length=core_z[1] - core_z[0], **frame)
        rail_x = (core_x[0] + member, core_x[1] - member)
        bottom_rail = door["bottom_rail_width"]
        cavity_z = (core_z[0] + bottom_rail, core_z[1] - member)
        for name, z in (("bottom rail", (core_z[0], cavity_z[0])), ("top rail", (cavity_z[1], core_z[1]))):
            add(f"Door {name}", rail_x, core_faces, z, cut_length=rail_x[1] - rail_x[0], **{**frame, "section": f"{int(core)}x{z[1] - z[0]:.0f}"})

        mullion = window["mullion_width"]
        mullions = ((rebate[0] - mullion, rebate[0]), (rebate[1], rebate[1] + mullion))
        trimmers = ((rebate[2] - mullion, rebate[2]), (rebate[3], rebate[3] + mullion))
        if mullions[0][0] < rail_x[0] or mullions[1][1] > rail_x[1] or trimmers[0][0] < cavity_z[0] or trimmers[1][1] > cavity_z[1]:
            raise ValueError("Sauna door window does not fit between the door stiles and rails")
        small = {**frame, "section": f"{int(core)}x{int(mullion)}"}
        for name, z in zip(("below", "above"), trimmers):
            add(f"Door window rail {name}", rail_x, core_faces, z, cut_length=rail_x[1] - rail_x[0], **small)
        for name, x in zip(("latch side", "hinge side"), mullions):
            add(f"Door window mullion {name}", x, core_faces, rebate[2:], cut_length=rebate[3] - rebate[2], **small)
        cells = [((rail_x[0], mullions[0][0]), rebate[2:]), ((mullions[1][1], rail_x[1]), rebate[2:])]
        # A middle rail stiffens any tall cavity left above or below the window.
        for name, (low, high) in (("lower", (cavity_z[0], trimmers[0][0])), ("upper", (trimmers[1][1], cavity_z[1]))):
            if high - low > 800:
                middle = (low + high - mullion) / 2
                add(f"Door {name} middle rail", rail_x, core_faces, (middle, middle + mullion), cut_length=rail_x[1] - rail_x[0], **small)
                cells += [(rail_x, (low, middle)), (rail_x, (middle + mullion, high))]
            else:
                cells.append((rail_x, (low, high)))
        wool_area = 0.0
        for index, (x, z) in enumerate(cells, start=1):
            if x[1] > x[0] and z[1] > z[0]:
                add(f"Door insulation {index}", x, core_faces, z, category="Insulation", material="Mineral wool", color="insulation", notes="Cut for a firm fit so that it cannot settle")
                wool_area += (x[1] - x[0]) * (z[1] - z[0])
        self.door_foil_area = 0.0
        for name, x, z in (
            ("latch side", (core_x[0], rebate[0]), core_z),
            ("hinge side", (rebate[1], core_x[1]), core_z),
            ("below window", rebate[:2], (core_z[0], rebate[2])),
            ("above window", rebate[:2], (rebate[3], core_z[1])),
        ):
            add(f"Door aluminium vapour barrier {name}", x, (inner_y - foil, inner_y), z, category="Vapour barrier", material="Sauna aluminium foil", color="foil", notes="On the warm side; wrap and tape at the door and window edges")
            self.door_foil_area += (x[1] - x[0]) * (z[1] - z[0])

        glass_y = (core_y + window["glass_seal"], core_y + window["glass_seal"] + window["glass_thickness"])
        glass_size = (pane[1] - pane[0], pane[3] - pane[2], window["glass_thickness"])
        add("Door window glass", pane[:2], glass_y, pane[2:], category="Door glass", material="Tempered safety glass", color="room_window", notes="ESG; order to size, it cannot be cut later; bed in heat-resistant silicone tape")
        bead_y = (glass_y[1] + window["glass_seal"], inner_y + inner)
        bead = visible[0] - rebate[0]
        beads = {"category": "Glazing bead", "material": "Spruce", "color": "cladding_inside", "section": f"{bead:.0f}x{bead_y[1] - bead_y[0]:.0f}", "notes": "Screwed from inside so that the glass can be replaced", "count_in_cutlist": True}
        for name, x in (("latch side", (rebate[0], visible[0])), ("hinge side", (visible[1], rebate[1]))):
            add(f"Door glazing bead {name}", x, bead_y, rebate[2:], cut_length=rebate[3] - rebate[2], **beads)
        for name, z in (("bottom", (rebate[2], visible[2])), ("top", (visible[3], rebate[3]))):
            add(f"Door glazing bead {name}", visible[:2], bead_y, z, cut_length=visible[1] - visible[0], **beads)

        strap = door["strap_hinge"]
        eye = strap["pin_diameter"] + 2 * strap["thickness"]
        bar = axis_in_front - eye / 2
        if bar <= 0:
            raise ValueError("Sauna door hinge pins are too close to the door for the straps")
        half_width, half_bar = strap["width"] / 2, strap["bar_height"] / 2
        steel = {"category": "Hinge", "material": "Galvanised steel", "color": "hinge"}
        for index, z in enumerate(sorted(strap["heights"]), start=1):
            rail = (core_z[0], cavity_z[0]) if index == 1 else (cavity_z[1], core_z[1])
            if z - half_width < rail[0] or z + half_width > rail[1]:
                raise ValueError("Sauna door straps must lie over the top and bottom rails")
            add(f"Door hinge bar {index}", face_x, (front_y - bar, front_y), (z - half_bar, z + half_bar), category="Door hinge bar", material="Spruce", color="cladding_outside", cut_length=face_x[1] - face_x[0], section=f"{bar:g}x{strap['bar_height']:g}", notes="Packs the strap out to the pin; plane to thickness with the hinges in hand", count_in_cutlist=True)
            add(f"Door hinge {index} strap", (axis_x + eye / 2 - strap["length"], axis_x), (front_y - bar - strap["thickness"], front_y - bar), (z - half_width, z + half_width), notes="Bolt or screw through the bar and boards into the rail", **steel)
            add_round(f"Door hinge {index} eye", axis_x, axis_y, z - half_width, (0, 0, 1), strap["width"], eye, notes="Lifts off the pin", **steel)
            plate_z = z - strap["plate_below_strap_centre"]
            plate_y = front_y + outer
            add(f"Door hinge {index} pin plate", (axis_x - strap["plate_width"] / 2, axis_x + strap["plate_width"] / 2), (plate_y - strap["thickness"], plate_y), (plate_z, plate_z + strap["plate_height"]), moves=False, notes="Screwed directly to both door posts through a cut-out in the boards", **steel)
            add_round(f"Door hinge {index} pin base", axis_x, axis_y, z - half_width - 8, (0, 0, 1), 8, eye, moves=False, notes="Pin inside the strap eye not drawn", **steel)
            add_round(f"Door hinge {index} threaded arm", axis_x, axis_y, z - half_width - 6, (0, 1, 0), plate_y - strap["thickness"] - axis_y, 12, moves=False, notes=f"Adjusts {strap['pin_adjustment']:.0f} mm in and out", **steel)
        handle_x = (field_x[0], core_x[0] + member)
        for side, y in (("outer", (front_y - 50, front_y)), ("inner", (inner_y + inner, inner_y + inner + 50))):
            add(f"Door {side} handle", handle_x, y, (900, 1200), category="Door handle", material="Aspen", color="bench", notes="Wood on both sides; fixings must not conduct heat to the hand")

        # Roller latch on the latch-side post and its strike on the door. Closing, the roller
        # rides up the lead-in and over the ridge; it then rests on the holding ramp, whose
        # angle to the door's movement sets the push needed to open.
        latch = door["latch"]
        z, half_strike = latch["centre_height"], latch["strike_length"] / 2
        ramp_angle = math.radians(latch["strike_ramp_angle"])
        ridge_x, ridge_h, strike_h = face_x[0] - latch["strike_overhang"], latch["strike_ridge_height"], latch["strike_height"]
        ramp_back = (strike_h - ridge_h) * math.tan(ramp_angle)
        profile = (
            (ridge_x + latch["strike_lead_in"], 0),
            (ridge_x, ridge_h),
            (ridge_x + ramp_back, strike_h),
            (face_x[0] + latch["strike_width"], strike_h),
            (face_x[0] + latch["strike_width"], 0),
        )
        if profile[0][0] < face_x[0]:
            raise ValueError("Sauna door strike foot must sit on the door")
        points = [App.Vector(opening_start + opening_end - x if hinge_left else x, front_y - h, z - half_strike) for x, h in profile]
        strike_shape = Part.Face(Part.makePolygon(points + points[:1])).extrude(App.Vector(0, 0, latch["strike_length"]))
        strike = self.add_box("Door", "Door latch strike", (0, 0, 0), (1, 1, 1), category="Door latch strike", material="Beech", color="bench", cut_length=latch["strike_length"], section=f"{strike_h:g}x{latch['strike_width'] + latch['strike_overhang']:g}", notes=f"Trial piece with a {latch['strike_ramp_angle']:g} degree holding ramp; make 20, 25 and 30 degree versions, fix through slotted holes and aim for a 30 to 50 N push from inside", count_in_cutlist=True, shape=strike_shape)
        strike.Placement = turn.multiply(strike.Placement)

        latch_parts = {"moves": False, "category": "Door latch", "material": "Zinc die-cast", "color": "hinge", "notes": "Eliga 85005 roller latch; roller position estimated from photos; screw into the door post"}
        radius = latch["roller_diameter"] / 2
        roller_x = ridge_x + ramp_back / 2 - radius * math.cos(ramp_angle)
        roller_y = front_y - (ridge_h + strike_h) / 2 - radius * math.sin(ramp_angle)
        base_x = opening_start - (wall["stud_width"] + latch["base_width"]) / 2
        body_end = roller_x - radius
        half_base, half_roller = latch["base_length"] / 2, latch["roller_length"] / 2
        add("Door latch base", (base_x, base_x + latch["base_width"]), (front_y - 5, front_y), (z - half_base, z + half_base), **latch_parts)
        add("Door latch body", (base_x, body_end), (front_y - latch["height"], front_y - 5), (z - half_base / 2, z + half_base / 2), **latch_parts)
        add_round("Door latch roller", roller_x, roller_y, z - half_roller, (0, 0, 1), latch["roller_length"], latch["roller_diameter"], moves=False, category="Door latch", material="Plastic", color="roller", notes="Sprung roller, drawn resting on the strike with the door closed")

        # Each stop is an L-shaped strip. The seal's barbed edge goes sideways into a groove
        # in its inner corner; the seal's flat back lies on the face that the door closes against.
        seal, stop, step = door["seal"], door["stop_width"], door["seal"]["step"]
        door_back = front_y + thickness
        face_y = door_back + seal["closed_width"]
        groove_y = (face_y - seal["groove_width"], face_y)
        nose_y = groove_y[0] - seal["groove_front_wall"]
        overlap_start = core_x[0] - opening_start
        if nose_y < door_back and step >= overlap_start:
            raise ValueError("Sauna door edge would hit the stepped part of its stops")
        if not overlap_start < step + seal["contact_offset"] or step + seal["face_height"] > stop:
            raise ValueError("Sauna door seal does not lie between the door edge and the edge of the stop")
        back_y = nose_y + door["stop_depth"]
        stops = {"moves": False, "category": "Door stop", "material": "Spruce", "color": "cladding_inside"}
        rubber = {"moves": False, "category": "Door seal", "material": "TPE sauna door seal", "color": "seal", "notes": "Pressed into the groove without glue; profile simplified and drawn compressed"}
        side_z = (wall["floor_gap"], door["height"])
        seal_length = 0.0
        for name in ("latch side", "hinge side", "top"):
            def piece(suffix, across, y, setback, **properties):
                """Place a part by its distance from the opening edge, ending setback from the other stops."""
                if name == "top":
                    x, z = (opening_start + setback, opening_end - setback), (door["height"] - across[1], door["height"] - across[0])
                else:
                    x = (opening_start + across[0], opening_start + across[1]) if name == "latch side" else (opening_end - across[1], opening_end - across[0])
                    z = (side_z[0], side_z[1] - setback)
                add(suffix, x, y, z, **properties)
                return x[1] - x[0] if name == "top" else z[1] - z[0]

            end = stop if name == "top" else 0
            piece(f"Door stop {name}", (0, stop), (face_y, back_y), end, cut_length=door["width"] - 2 * end if name == "top" else side_z[1] - side_z[0], section=f"{int(stop)}x{int(door['stop_depth'])}", notes=f"Rebate {stop - step:g} x {face_y - nose_y:g} mm, then cut a {seal['groove_width']:g} x {seal['groove_depth']:g} mm groove sideways into the inner corner; fix last, with slotted holes for adjustment towards the door", count_in_cutlist=True, **stops)
            piece(f"Door stop {name} step", (0, step - seal["groove_depth"]), (nose_y, face_y), end, notes="Part of the L-shaped stop", **stops)
            piece(f"Door stop {name} groove front", (step - seal["groove_depth"], step), (nose_y, groove_y[0]), end, notes="Part of the L-shaped stop", **stops)
            piece(f"Door seal {name} in groove", (step - seal["groove_depth"], step), groove_y, end, **rubber)
            face = (step, step + seal["face_height"])
            seal_length += piece(f"Door seal {name}", face, (door_back, face_y), face[1] if name == "top" else face[0], **rubber)

        swing = self.add_cylinder("References", "Sauna door swing", (pivot.x, axis_y, 0), (0, 0, 1), 5, 2 * self.door_swing_radius(), category="Reference only", material="Not applicable", color="reference", notes="Outward door swing area; hinge side provisional")
        swing.Angle = 90
        swing.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), 270 if hinge_left else 180)

        self.quantities.append({"item": f"Door mineral wool {int(core)} mm", "quantity": round(wool_area / 1_000_000, 2), "unit": "m2", "basis": "Modeled door cavity; no waste"})
        self.quantities.append({"item": f"Door glass, tempered (ESG) {glass_size[0]:.0f}x{glass_size[1]:.0f}x{glass_size[2]:.0f} mm", "quantity": 1, "unit": "pieces", "basis": f"Visible window {window['width']:.0f} x {window['height']:.0f} mm"})
        self.quantities.append({"item": f"Galvanised strap hinge set, {strap['length']:g} mm straps, {strap['pin_diameter']:g} mm adjustable pins", "quantity": 1, "unit": "set", "basis": "Two straps and two pin plates; screws and bolts not included; load rating not published"})
        self.quantities.append({"item": "Surface-mounted sauna roller latch, 130-150 N spring", "quantity": 1, "unit": "pieces", "basis": "Eliga 85005 or colour variant; strike made from hardwood; screws not included"})
        self.quantities.append({"item": "Sauna door seal, push-in, 5 mm groove", "quantity": round(seal_length / 1000, 2), "unit": "m", "basis": "Top and both sides; order 5 m"})
        self.checks.append(
            {
                "check": "Sauna door",
                "status": "PENDING",
                "value": f"{thickness:.0f} mm thick; about {mass:.0f} kg; {door['width'] - 2 * stop:.0f} mm between stops; {axis_x - axis_in_front - thickness - opening_start - stop:.0f} mm clear when open at 90 degrees; {swing_clearance:.1f} mm latch-side swing clearance; {step + seal['contact_offset'] - overlap_start:.0f} mm from door edge to seal line",
                "requirement": "Opens outwards by pushing, without a lock or latch that can trap someone; hinges and hinge post rated for the mass",
                "notes": f"Mass excludes screws, hinges and moisture; hinge pins move the door {strap['pin_adjustment']:.0f} mm in or out against the seal, not sideways; hinge load rating not published",
            }
        )

    def build_basement_room(self):
        """Add the existing room around the sauna.

        Room coordinates start at the inside north-west floor corner, with +x south
        and +y east. Openings on the north and south walls are offset from the west
        wall; openings on the west and east walls are offset from the north wall.
        """
        room, basement = self.p["room"], self.p["basement_room"]
        length, width = basement["length_north_south"], basement["width_east_west"]
        height, thickness = room["basement_clear_height"], basement["wall_thickness"]
        position = basement["sauna_position"]
        build_up = wall_build_up(self.p)
        sauna_x = position["offset_from_north_wall"]
        sauna_y = width - position["gap_to_east_wall"] - room["outer_depth"]
        # The model origin stays at the sauna's clear interior corner.
        origin_x, origin_y = -build_up - sauna_x, -build_up - sauna_y

        def add_room_box(name, bounds, z, box_height, category, material, color, notes):
            x_min, y_min, x_max, y_max = bounds
            self.add_box("BasementRoom", name, (origin_x + x_min, origin_y + y_min, z), (x_max - x_min, y_max - y_min, box_height), category=category, material=material, color=color, notes=notes)

        floor_thickness = basement["floor_thickness_display"]
        add_room_box("Room tiled floor", (0, 0, length, width), -floor_thickness, floor_thickness, "Existing building", "Tiled floor", "room_floor", "Display thickness only; falls and drains not surveyed")

        # Wall: (runs along x, coordinate of inside face, direction out of the room, clear span)
        walls = {
            "north": (False, 0, -1, width),
            "south": (False, length, 1, width),
            "west": (True, 0, -1, length),
            "east": (True, width, 1, length),
        }

        def plan_bounds(wall_name, start, end, near, far):
            """Plan rectangle from a range along a wall and distances outwards from its inside face."""
            along_x, face, outward, _ = walls[wall_name]
            low, high = sorted((face + outward * near, face + outward * far))
            return (start, low, end, high) if along_x else (low, start, high, end)

        openings = [{"sill_height": 0, "kind": "door", **door} for door in basement["doors"]]
        openings += [{"kind": "window", **window} for window in basement["windows"]]
        if unknown := {opening["wall"] for opening in openings} - set(walls):
            raise ValueError(f"Unknown basement wall names: {sorted(unknown)}")

        for wall_name, (along_x, _, _, span) in walls.items():
            # The west and east walls carry the corners.
            cursor = -thickness if along_x else 0
            wall_end = span + thickness if along_x else span
            clear_from = 0
            label = f"Room {wall_name} wall"
            wall_style = ("Existing building", "Existing masonry", "room_wall", "Thickness from plan; clear height provisional")
            wall_openings = sorted((opening for opening in openings if opening["wall"] == wall_name), key=lambda opening: opening["offset"])
            for index, opening in enumerate(wall_openings, start=1):
                start, end = opening["offset"], opening["offset"] + opening["width"]
                top = opening["sill_height"] + opening["height"]
                if start < clear_from or end > span or top > height:
                    raise ValueError(f"{opening['name']} overlaps another opening or does not fit in the {wall_name} wall")
                if start > cursor:
                    add_room_box(f"{label} pier {index:02d}", plan_bounds(wall_name, cursor, start, 0, thickness), 0, height, *wall_style)
                if opening["sill_height"] > 0:
                    add_room_box(f"{label} below {opening['name']}", plan_bounds(wall_name, start, end, 0, thickness), 0, opening["sill_height"], *wall_style)
                if top < height:
                    add_room_box(f"{label} above {opening['name']}", plan_bounds(wall_name, start, end, 0, thickness), top, height - top, *wall_style)
                cursor = clear_from = end
            if cursor < wall_end:
                add_room_box(f"{label} pier {len(wall_openings) + 1:02d}", plan_bounds(wall_name, cursor, wall_end, 0, thickness), 0, height, *wall_style)

        leaf = basement["door_leaf_thickness"]
        swings_into_room = {}
        for opening in openings:
            wall_name = opening["wall"]
            along_x, face, outward, _ = walls[wall_name]
            start, end = opening["offset"], opening["offset"] + opening["width"]
            if opening["hinge"] not in ("start", "end") or opening["swing"] not in ("in", "out"):
                raise ValueError(f"{opening['name']} needs hinge 'start' or 'end' and swing 'in' or 'out'")
            hinge_at_start, swings_in = opening["hinge"] == "start", opening["swing"] == "in"
            near = 0 if swings_in else thickness
            far = -opening["width"] if swings_in else thickness + opening["width"]
            leaf_range = (start, start + leaf) if hinge_at_start else (end - leaf, end)
            if opening["kind"] == "window":
                leaf_style = ("Window placeholder", "room_window", "Shown open at 90 degrees, hinged at the wall face; sill, height and reveal not surveyed")
            else:
                leaf_style = ("Door placeholder", "room_door", "Shown open at 90 degrees as on plan; height not surveyed")
            add_room_box(f"Room {opening['name']} leaf", plan_bounds(wall_name, *leaf_range, near, far), opening["sill_height"], opening["height"], "Existing building", *leaf_style)

            swing_bounds = plan_bounds(wall_name, start, end, near, far)
            if swings_in:
                swings_into_room[opening["name"]] = swing_bounds
            hinge_along, hinge_across = (start if hinge_at_start else end), face + outward * near
            closed_sign, open_sign = (1 if hinge_at_start else -1), (-outward if swings_in else outward)
            hinge_xy, signs = ((hinge_along, hinge_across), (closed_sign, open_sign)) if along_x else ((hinge_across, hinge_along), (open_sign, closed_sign))
            swing = self.add_cylinder("References", f"Room {opening['name']} swing", (origin_x + hinge_xy[0], origin_y + hinge_xy[1], opening["sill_height"]), (0, 0, 1), 5, 2 * opening["width"], category="Reference only", material="Not applicable", color="reference", notes="Swing area; positions scaled from plan")
            swing.Angle = 90
            swing.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), {(1, 1): 0, (-1, 1): 90, (-1, -1): 180, (1, -1): 270}[signs])

        sauna = (sauna_x, sauna_y, sauna_x + room["outer_width"], sauna_y + room["outer_depth"])
        gaps = {"north": sauna[0], "south": length - sauna[2], "west": sauna[1], "east": width - sauna[3]}
        self.checks.append(
            {
                "check": "Sauna within basement room",
                "status": "PASS" if min(gaps.values()) >= 0 else "FAIL",
                "value": "; ".join(f"{name} {gap:.0f} mm" for name, gap in gaps.items()),
                "requirement": f"Finished outside footprint inside {length:.0f} x {width:.0f} mm room",
                "notes": "Provisional position; gaps are from finished sauna cladding to room walls",
            }
        )
        door = self.p["door"]
        sauna_door_x = sauna_x + build_up + door["x"]
        axis_beyond, axis_in_front = self.door_hinge_axis()
        sauna_door = (
            sauna_door_x - (axis_beyond if door["hinge"] == "left" else 0),
            sauna_y - axis_in_front - self.door_swing_radius(),
            sauna_door_x + door["width"] + (axis_beyond if door["hinge"] == "right" else 0),
            sauna_y,
        )
        clashes = [f"sauna / {name}" for name, bounds in swings_into_room.items() if rectangles_overlap(sauna, bounds)]
        clashes += [f"sauna door / {name}" for name, bounds in swings_into_room.items() if rectangles_overlap(sauna_door, bounds)]
        if sauna_door[1] < 0:
            clashes.append("sauna door / west wall")
        self.checks.append(
            {
                "check": "Sauna and door or window swings in basement room",
                "status": "FAIL" if clashes else "PASS",
                "value": "; ".join(clashes) or "no clashes",
                "requirement": "Sauna, its outward-opening door and inward-opening room doors and window must not overlap",
                "notes": "Square swing envelopes; room openings scaled from plan to about +/-50 mm",
            }
        )
        self.build_room_services((origin_x, origin_y), sauna)

    def build_room_services(self, origin: tuple[float, float], sauna: tuple[float, float, float, float]):
        """Add the shower, sink and hot/cold pipes in the room coordinates of build_basement_room."""
        basement = self.p["basement_room"]
        width, height = basement["width_east_west"], self.p["room"]["basement_clear_height"]
        shower, sink, pipes = basement["shower"], basement["sink"], basement["water_pipes"]
        group = "RoomServices"
        notes = "Estimated from photos or description; not surveyed"

        def add_fixture(name, bounds, z, box_height, color, category="Existing fixture placeholder"):
            x_min, y_min, x_max, y_max = bounds
            self.add_box(group, name, (origin[0] + x_min, origin[1] + y_min, z), (x_max - x_min, y_max - y_min, box_height), category=category, material="Existing fixture", color=color, notes=notes)

        shower_bounds = (0, width - shower["width_east_west"], shower["length_north_south"], width)
        add_fixture("Room shower tray", shower_bounds, 0, shower["tray_height"], "sanitary")
        add_fixture("Room shower enclosure", shower_bounds, shower["tray_height"], shower["enclosure_height"] - shower["tray_height"], "room_window")
        sink_start = shower_bounds[2] + sink["gap_to_shower"]
        sink_bounds = (sink_start, width - sink["projection"], sink_start + sink["width"], width)
        add_fixture("Room sink", sink_bounds, sink["rim_height"] - sink["body_height"], sink["body_height"], "sanitary")
        radiator = basement["radiator"]
        radiator_start = radiator["from_west_wall"]
        room_length = basement["length_north_south"]
        radiator_bounds = (room_length - radiator["projection"], radiator_start, room_length, radiator_start + radiator["length"])
        add_fixture("Room radiator", radiator_bounds, radiator["bottom_height"], radiator["height"], "sanitary")
        lights = basement["ceiling_lights"]
        light_bounds = []
        for light in lights["lights"]:
            if light["axis"] not in ("north-south", "east-west"):
                raise ValueError(f"{light['name']} needs axis 'north-south' or 'east-west'")
            along_x = light["axis"] == "north-south"
            x, y = light["from_north_wall"], light["from_west_wall"]
            bounds = (x, y, x + (light["length"] if along_x else lights["width"]), y + (lights["width"] if along_x else light["length"]))
            add_fixture(f"Room {light['name']}", bounds, height - lights["depth"], lights["depth"], "light")
            light_bounds.append((light["name"].lower(), bounds))
        drain = basement["floor_drain"]
        drain_x, drain_y, drain_half = drain["centre_from_north_wall"], width - drain["centre_from_east_wall"], drain["size"] / 2
        drain_bounds = (drain_x - drain_half, drain_y - drain_half, drain_x + drain_half, drain_y + drain_half)
        add_fixture("Room floor drain", drain_bounds, 0, 3, "heater")

        bare, insulated = pipes["bare_diameter"], pipes["ceiling_insulated_diameter"]
        if pipes["wall_spacing"] < bare or pipes["ceiling_spacing"] < insulated:
            raise ValueError("Water pipe spacing must be at least the pipe outer diameter")
        radius = bare / 2
        pipe_y = width - pipes["wall_clearance"] - radius
        ceiling_z = height - pipes["ceiling_clearance"] - insulated / 2
        end_y = -basement["wall_thickness"] - pipes["extension_past_west_wall"]
        build_up = wall_build_up(self.p)
        cabin = (sauna[0] + build_up, sauna[2] - build_up)
        obstructions = [name for name, bounds in (("shower", shower_bounds), ("sink", sink_bounds), ("floor drain", drain_bounds), ("radiator", radiator_bounds), *light_bounds) if rectangles_overlap(sauna, bounds)]
        for name, bounds, access in (("shower", shower_bounds, shower["front_access"]), ("sink", sink_bounds, sink["front_access"])):
            blocked = min(sauna[2], bounds[2]) - max(sauna[0], bounds[0])
            if rectangles_overlap(sauna, (bounds[0], bounds[1] - access, bounds[2], bounds[1])):
                obstructions.append(f"{blocked:.0f} mm of {name} front access")
        ceiling_crossings = []
        # Hot runs above cold on the wall and rises first, so the pipes never cross.
        for service, color, side in (("hot", "hot_water", 1), ("cold", "cold_water", -1)):
            wall_z = pipes["wall_run_height"] + side * pipes["wall_spacing"] / 2
            riser_x = pipes["riser_from_north_wall"] - side * pipes["ceiling_spacing"] / 2
            start_x = pipes["start_from_north_wall"]
            # Legs extend by one bare radius into each bend so the corners close.
            legs = (
                ("wall run", (start_x, pipe_y, wall_z), (1, 0, 0), riser_x - start_x + radius, bare),
                ("riser", (riser_x, pipe_y, wall_z - radius), (0, 0, 1), ceiling_z - wall_z + 2 * radius, bare),
                ("insulated ceiling run", (riser_x, pipe_y + radius, ceiling_z), (0, -1, 0), pipe_y + radius - end_y, insulated),
            )
            for leg, (x, y, z), direction, length, diameter in legs:
                is_ceiling = diameter == insulated
                self.add_cylinder(group, f"Room {service} water {leg}", (origin[0] + x, origin[1] + y, z), direction, length, diameter, category="Existing services placeholder", material="Insulated metal water pipe" if is_ceiling else "Bare metal water pipe", color=color, transparency=35 if is_ceiling else None, notes="Route from owner's description; diameter and offsets not surveyed")
            # The sauna runs from floor to concrete, so a plan overlap is a clash at any height.
            if rectangles_overlap(sauna, (start_x, pipe_y - radius, riser_x + radius, pipe_y + radius)):
                obstructions.append(f"{service} water wall run")
            if rectangles_overlap(sauna, (riser_x - radius, pipe_y - radius, riser_x + radius, pipe_y + radius)):
                obstructions.append(f"{service} water riser")
            pipe_x = (riser_x - insulated / 2, riser_x + insulated / 2)
            if rectangles_overlap(sauna, (pipe_x[0], end_y, pipe_x[1], pipe_y)):
                inside = cabin[0] <= pipe_x[0] and pipe_x[1] <= cabin[1]
                ceiling_crossings.append(f"{service} {'between side walls' if inside else 'runs along a side wall'}")

        cold_z = pipes["wall_run_height"] - pipes["wall_spacing"] / 2
        cold_riser_x = pipes["riser_from_north_wall"] + pipes["ceiling_spacing"] / 2
        hot_riser_x = pipes["riser_from_north_wall"] - pipes["ceiling_spacing"] / 2
        stub_end_x = cold_riser_x + pipes["cold_stub_past_riser"]
        self.add_cylinder(group, "Room cold water stub past riser", (origin[0] + cold_riser_x, origin[1] + pipe_y, cold_z), (1, 0, 0), pipes["cold_stub_past_riser"], bare, category="Existing services placeholder", material="Bare metal water pipe", color="cold_water", notes="Continues from the T at the cold riser; formerly for a washing machine")
        cold_tap_x = pipes["cold_tap_from_north_wall"]
        body, spout = 50, 60
        for name, x in (("Room cold tap beside sink", cold_tap_x), ("Room cold stub end valve", stub_end_x)):
            add_fixture(f"{name} body", (x - body / 2, pipe_y - radius - body, x + body / 2, pipe_y + radius), cold_z - body / 2, body, "heater")
            self.add_cylinder(group, f"{name} outlet", (origin[0] + x, origin[1] + pipe_y - radius - body / 2, cold_z - body / 2), (0, 0, -1), spout, 24, category="Existing fixture placeholder", material="Existing fixture", color="heater", notes="Former washing-machine connection; " + notes)
        if rectangles_overlap(sauna, (pipes["start_from_north_wall"], pipe_y - radius - body, stub_end_x + body / 2, pipe_y + radius)):
            obstructions.append("cold taps or stub")

        tap_x, tap_front, tap_size = sink["tap_from_north_wall"], pipe_y - radius, 60
        tap_z = pipes["wall_run_height"] - pipes["wall_spacing"] / 2
        add_fixture("Room sink tap body", (tap_x - tap_size / 2, tap_front - tap_size, tap_x + tap_size / 2, tap_front + radius), tap_z, pipes["wall_spacing"], "heater")
        self.add_cylinder(group, "Room sink tap spout", (origin[0] + tap_x, origin[1] + tap_front - tap_size, tap_z + 15), (0, -1, 0), 120, 24, category="Existing fixture placeholder", material="Existing fixture", color="heater", notes=notes)

        self.checks.append(
            {
                "check": "Sauna versus shower, sink and wall pipes",
                "status": "REVIEW" if obstructions else "PASS",
                "value": "obstructs: " + "; ".join(obstructions) if obstructions else "no obstructions",
                "requirement": "Sauna must clear the existing fixtures, the space in front of them, and the pipes on the wall",
                "notes": f"Wall pipes need {pipes['wall_clearance'] + bare:.0f} mm behind the sauna; dimensions estimated from photos",
            }
        )
        fittings = {"sink tap": tap_x, "cold tap": cold_tap_x, "hot riser bend": hot_riser_x, "cold riser T": cold_riser_x, "cold stub valve": stub_end_x}
        behind = [f"{name} {x - sauna[0]:.0f} mm from north end, {sauna[2] - x:.0f} mm from south end" for name, x in fittings.items() if sauna[0] < x < sauna[2]]
        self.checks.append(
            {
                "check": "Wall pipe connections enclosed behind sauna",
                "status": "REVIEW" if behind else "PASS",
                "value": "; ".join(behind) or "no connections behind sauna",
                "requirement": "Remove unused taps and joints before closing the gap",
                "notes": f"Rear gap {width - sauna[3]:.0f} mm; {width - sauna[3] - pipes['wall_clearance'] - bare:.0f} mm in front of the pipes; the side cladding closes the gap, so boards must be unscrewed for repairs",
            }
        )
        soffit = ceiling_pipe_soffit(self.p)
        ceiling_top = self.p["room"]["interior_height"] + ceiling_build_up(self.p)
        framed = not ceiling_crossings or self.pipe_opening() is not None
        self.checks.append(
            {
                "check": "Ceiling pipes versus sauna framing",
                "status": "PASS" if framed and soffit > ceiling_top else "REVIEW",
                "value": f"pipe soffit {soffit:.0f} mm; sauna ceiling build-up top {ceiling_top:.0f} mm; " + ("; ".join(ceiling_crossings) or "pipes clear of sauna"),
                "requirement": "Pipes pass above the sauna ceiling and through framed openings in the front and back walls",
                "notes": "Room height, pipe positions and insulated diameter estimated from photos",
            }
        )

    def write_schedules(self):
        OUTPUT_DIR.mkdir(exist_ok=True)
        with (OUTPUT_DIR / "member_schedule.csv").open("w", newline="", encoding="utf-8") as stream:
            fieldnames = ["mark", "assembly", "category", "material", "section_mm", "cut_length_mm", "quantity", "notes"]
            writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(self.cut_parts)
        grouped: dict[tuple, dict] = {}
        for part in self.cut_parts:
            key = (
                part["category"],
                part["material"],
                part["section_mm"],
                part["cut_length_mm"],
                part["notes"],
            )
            if key not in grouped:
                grouped[key] = {
                    "category": part["category"],
                    "material": part["material"],
                    "section_mm": part["section_mm"],
                    "cut_length_mm": part["cut_length_mm"],
                    "quantity": 0,
                    "total_length_mm": 0,
                    "notes": part["notes"],
                }
            grouped[key]["quantity"] += part["quantity"]
            grouped[key]["total_length_mm"] += part["cut_length_mm"] * part["quantity"]
        with (OUTPUT_DIR / "cutlist.csv").open("w", newline="", encoding="utf-8") as stream:
            fieldnames = ["category", "material", "section_mm", "cut_length_mm", "quantity", "total_length_mm", "notes"]
            writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(sorted(grouped.values(), key=lambda row: (row["material"], row["section_mm"], -row["cut_length_mm"], row["category"])))
        with (OUTPUT_DIR / "quantities.csv").open("w", newline="", encoding="utf-8") as stream:
            fieldnames = ["item", "quantity", "unit", "basis"]
            writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(self.quantities)
        with (OUTPUT_DIR / "design_checks.csv").open("w", newline="", encoding="utf-8") as stream:
            fieldnames = ["check", "status", "value", "requirement", "notes"]
            writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(self.checks)

    def save_and_export(self):
        self.doc.recompute()
        self.doc.saveAs(str(MODEL_PATH))
        OUTPUT_DIR.mkdir(exist_ok=True)
        exportable = [obj for obj in self.solids if obj.Category != "Reference only"]
        Part.export(exportable, str(OUTPUT_DIR / "sauna.step"))
        Mesh.export(self.solids, str(OUTPUT_DIR / "sauna.obj"))

    def build(self):
        for name, label in (
            ("Framing", "01 Wall framing"),
            ("Blocking", "02 Blocking"),
            ("Bracing", "03 Diagonal bracing"),
            ("CeilingFraming", "04 Ceiling framing"),
            ("CeilingPlates", "05 Ceiling plates"),
            ("Insulation", "06 Mineral wool"),
            ("Foil", "07 Aluminium vapour barrier"),
            ("Battens", "08 Internal battens"),
            ("InternalCladding", "09 Internal cladding"),
            ("ExternalCladding", "10 External cladding and back membrane"),
            ("Benches", "11 Benches"),
            ("Heater", "12 Heater, sensor and controls"),
            ("HeaterGuard", "13 Heater guard"),
            ("Door", "14 Sauna door"),
            ("Lighting", "15 Backrest light and controls"),
            ("Person", "70 Person for scale"),
            ("BasementRoom", "80 Existing basement room"),
            ("RoomServices", "81 Room fixtures and water pipes"),
            ("References", "99 Reference / keep-clear volumes"),
        ):
            self.group(name, label)
        self.add_inputs_sheet()
        self.plan_braces()
        self.build_framing()
        self.build_noggings()
        self.build_air_openings()
        self.build_braces()
        self.build_envelope()
        self.build_benches()
        self.build_step()
        self.build_heater()
        self.check_ventilation()
        self.build_person()
        self.build_reference_geometry()
        self.build_basement_room()
        self.write_schedules()
        self.save_and_export()


def main():
    builder = ModelBuilder(load_parameters())
    builder.build()
    print(f"Created {MODEL_PATH}")
    print(f"Created {OUTPUT_DIR / 'cutlist.csv'}")
    print(f"Created {OUTPUT_DIR / 'member_schedule.csv'}")
    print(f"Created {OUTPUT_DIR / 'quantities.csv'}")
    print(f"Created {OUTPUT_DIR / 'design_checks.csv'}")
    print(f"Created {OUTPUT_DIR / 'sauna.step'}")
    print(f"Created {OUTPUT_DIR / 'sauna.obj'}")


if __name__ == "__main__":
    main()
