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
    "batten": (0.68, 0.50, 0.29),
    "cladding_inside": (0.91, 0.72, 0.45),
    "cladding_outside": (0.80, 0.61, 0.38),
    "bench": (0.93, 0.75, 0.49),
    "heater": (0.20, 0.22, 0.24),
    "guard": (0.86, 0.68, 0.42),
    "pipe": (0.18, 0.48, 0.64),
    "reference": (0.85, 0.20, 0.16),
}

TRANSPARENCY = {
    "framing": 25,
    "blocking": 45,
    "insulation": 75,
    "foil": 82,
    "batten": 35,
    "cladding_inside": 50,
    "cladding_outside": 65,
    "bench": 15,
    "heater": 20,
    "guard": 20,
    "pipe": 35,
    "reference": 85,
}


def wall_build_up(parameters: dict) -> float:
    wall = parameters["wall"]
    return (
        wall["internal_cladding_thickness"]
        + wall["internal_batten_depth"]
        + wall["stud_depth"]
        + wall["external_cladding_thickness"]
    )


def load_parameters() -> dict:
    with PARAMETERS_PATH.open(encoding="utf-8") as stream:
        parameters = json.load(stream)
    room = parameters["room"]
    build_up = wall_build_up(parameters)
    room["interior_width"] = room["outer_width"] - 2 * build_up
    room["interior_depth"] = room["outer_depth"] - 2 * build_up
    if min(room["interior_width"], room["interior_depth"]) <= 0:
        raise ValueError("Finished outer dimensions are too small for the wall build-up")
    door = parameters["door"]
    if door.get("position") == "centered":
        door["x"] = (room["interior_width"] - door["width"]) / 2
    elif "x" not in door:
        raise ValueError("Door requires either position='centered' or an x coordinate")
    return parameters


def safe_name(value: str) -> str:
    return "".join(character if character.isalnum() else "_" for character in value)


class ModelBuilder:
    def __init__(self, parameters: dict):
        self.p = parameters
        self.doc = App.newDocument("SaunaConcept")
        self.groups: dict[str, object] = {}
        self.solids: list[object] = []
        self.cut_parts: list[dict] = []
        self.quantities: list[dict] = []
        self.checks: list[dict] = []
        self.wall_insulation_area = 0.0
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
    ):
        if min(size) <= 0:
            raise ValueError(f"Non-positive size for {name}: {size}")
        obj = self.doc.addObject("Part::Box", safe_name(name))
        obj.Label = name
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
            ("Cladding board width", self.p["wall"]["cladding_board_width"], "mm", "CladdingBoardWidth"),
            ("Cladding cover width", self.p["wall"]["cladding_cover_width"], "mm", "CladdingBoardCover"),
            ("Cladding stock length", self.p["wall"]["cladding_stock_length"], "mm", "CladdingBoardStockLength"),
            ("Door width", self.p["door"]["width"], "mm", "DoorWidth"),
            ("Door height", self.p["door"]["height"], "mm", "DoorHeight"),
            ("Upper bench height", self.p["benches"]["upper_height"], "mm", "UpperBenchHeight"),
            ("Lower bench height", self.p["benches"]["lower_height"], "mm", "LowerBenchHeight"),
            ("Bench board section", f"{self.p['benches']['slat_thickness']}x{self.p['benches']['slat_width']}", "mm", "BenchBoardSection"),
            ("Bench board stock length", self.p["benches"]["board_stock_length"], "mm", "BenchBoardStockLength"),
            ("Bench board gap", self.p["benches"]["slat_gap"], "mm", "BenchBoardGap"),
            ("Bench support", self.p["benches"]["support"].replace("_", " "), "", "BenchSupport"),
            ("Heater power", self.p["heater"]["power_kw"], "kW", "HeaterPower"),
            ("Ceiling attachment rail width", self.p["ceiling_attachment"]["rail_width"], "mm", "CeilingRailWidth"),
            ("Ceiling attachment rail depth", self.p["ceiling_attachment"]["rail_depth"], "mm", "CeilingRailDepth"),
            ("Pipe placeholder axis", self.p["ceiling_pipes"]["axis"], "", "PipePlaceholderAxis"),
            ("Pipe placeholder diameter", self.p["ceiling_pipes"]["outer_diameter"], "mm", "PipePlaceholderDiameter"),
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
    def stud_positions(span: float, stud_width: float, spacing: float) -> list[float]:
        positions = [0.0]
        position = spacing
        while position + stud_width < span:
            positions.append(position)
            position += spacing
        last = span - stud_width
        if not math.isclose(positions[-1], last):
            positions.append(last)
        return positions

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
        rail = self.p["ceiling_attachment"]
        rail_bottom = room["basement_clear_height"] - rail["rail_depth"]
        stud_z = sw
        stud_height = rail_bottom - stud_z
        section = f"{int(sw)}x{int(sd)}"

        for wall_name, x, y, sx, sy, span in (
            ("Front", 0, y_front, width, sd, width),
            ("Back", 0, y_back, width, sd, width),
            ("Left", x_left, 0, sd, depth, depth),
            ("Right", x_right, 0, sd, depth, depth),
        ):
            self.add_box("Framing", f"{wall_name} bottom plate", (x, y, 0), (sx, sy, sw), category="Plate", material="Structural softwood", color="framing", cut_length=span, section=section, notes="Provide capillary break at tiled floor", count_in_cutlist=True)

        outer_frame_width = width + 2 * (inside_offset + sd)
        rail_section = f"{int(rail['rail_depth'])}x{int(rail['rail_width'])}"
        for rail_name, xyz, size, cut_length in (
            ("Front ceiling anchor rail", (x_left, y_front, rail_bottom), (outer_frame_width, rail["rail_width"], rail["rail_depth"]), outer_frame_width),
            ("Back ceiling anchor rail", (x_left, y_back, rail_bottom), (outer_frame_width, rail["rail_width"], rail["rail_depth"]), outer_frame_width),
            ("Left ceiling anchor rail", (x_left, 0, rail_bottom), (rail["rail_width"], depth, rail["rail_depth"]), depth),
            ("Right ceiling anchor rail", (x_right, 0, rail_bottom), (rail["rail_width"], depth, rail["rail_depth"]), depth),
        ):
            self.add_box("CeilingAttachment", rail_name, xyz, size, category="Ceiling attachment rail", material="Structural softwood", color="framing", cut_length=cut_length, section=rail_section, notes="Flat to reinforced concrete; anchors and joints not designed", count_in_cutlist=True)

        front_positions = self.stud_positions(width, sw, spacing)
        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        for index, x in enumerate(front_positions, start=1):
            if x + sw > opening_start - sw and x < opening_end + sw:
                continue
            self.add_box("Framing", f"Front stud {index:02d}", (x, y_front, stud_z), (sw, sd, stud_height), category="Stud", material="Structural softwood", color="framing", cut_length=stud_height, section=section, count_in_cutlist=True)
        for side, x in (("left", opening_start - sw), ("right", opening_end)):
            self.add_box("Framing", f"Door {side} king stud", (x, y_front, stud_z), (sw, sd, stud_height), category="Stud", material="Structural softwood", color="framing", cut_length=stud_height, section=section, notes="Door rough opening provisional", count_in_cutlist=True)
        header_z = door["height"]
        self.add_box("Framing", "Door header", (opening_start - sw, y_front, header_z), (door["width"] + 2 * sw, sd, sw), category="Header", material="Structural softwood", color="framing", cut_length=door["width"] + 2 * sw, section=section, notes="Size/detail provisional", count_in_cutlist=True)

        for wall_name, fixed, positions in (
            ("Back", y_back, self.stud_positions(width, sw, spacing)),
            ("Left", x_left, self.stud_positions(depth, sw, spacing)),
            ("Right", x_right, self.stud_positions(depth, sw, spacing)),
        ):
            for index, position in enumerate(positions, start=1):
                if wall_name == "Back":
                    xyz, size = (position, fixed, stud_z), (sw, sd, stud_height)
                else:
                    xyz, size = (fixed, position, stud_z), (sd, sw, stud_height)
                self.add_box("Framing", f"{wall_name} stud {index:02d}", xyz, size, category="Stud", material="Structural softwood", color="framing", cut_length=stud_height, section=section, count_in_cutlist=True)

        bench = self.p["benches"]
        slat_t = bench["slat_thickness"]
        frame_depth = bench["frame_depth"]
        ledger_height = bench["frame_width"]
        upper_y = depth - bench["upper_depth"]
        lower_y = upper_y - bench["lower_depth"]
        side_bays = self.clear_bays(depth, sw, self.stud_positions(depth, sw, spacing))
        back_bays = self.clear_bays(width, sw, self.stud_positions(width, sw, spacing))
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
            supported_side_bays = [
                bay for bay in side_bays if bay[0] < ledger_end and bay[1] > y_start
            ]
            for side, wall_x in (("left", x_left), ("right", x_right)):
                for bay_index, (bay_start, bay_end) in enumerate(supported_side_bays, start=1):
                    bay_length = bay_end - bay_start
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
                        f"{tier} rear bench ledger full-bay blocking {bay_index:02d}",
                        (bay_start, y_back, ledger_z),
                        (bay_length, sd, ledger_height),
                        category="Bench ledger blocking",
                        material="Structural softwood",
                        color="blocking",
                        cut_length=bay_length,
                        section=section,
                        notes=notes,
                        count_in_cutlist=True,
                    )

        heater = self.p["heater"]
        heater_block_y = heater["offset_from_front"] + heater["width"] / 2 - sw / 2
        heater_wall_x = x_left if heater["wall"] == "left" else x_right
        self.add_box("Blocking", "Heater mounting block lower", (heater_wall_x, heater_block_y, heater["bottom_height"] + 100), (sd, sw, sw), category="Blocking", material="Structural softwood", color="blocking", cut_length=sw, section=section, notes="Placeholder only; relocate to selected heater bracket", count_in_cutlist=True)
        self.add_box("Blocking", "Heater mounting block upper", (heater_wall_x, heater_block_y, heater["bottom_height"] + heater["height"] - 100), (sd, sw, sw), category="Blocking", material="Structural softwood", color="blocking", cut_length=sw, section=section, notes="Placeholder only; relocate to selected heater bracket", count_in_cutlist=True)

    def wall_segments(self, depth_from_inner: float, thickness: float, layer_height: float | None = None):
        room, wall, door = self.p["room"], self.p["wall"], self.p["door"]
        width, depth = room["interior_width"], room["interior_depth"]
        height = layer_height if layer_height is not None else room["interior_height"]
        front_y = -depth_from_inner - thickness
        back_y = depth + depth_from_inner
        left_x = -depth_from_inner - thickness
        right_x = width + depth_from_inner
        return [
            ("Front left", (0, front_y, 0), (door["x"], thickness, height)),
            ("Front right", (door["x"] + door["width"], front_y, 0), (width - door["x"] - door["width"], thickness, height)),
            ("Front header", (door["x"], front_y, door["height"]), (door["width"], thickness, height - door["height"])),
            ("Back", (0, back_y, 0), (width, thickness, height)),
            ("Left", (left_x, 0, 0), (thickness, depth, height)),
            ("Right", (right_x, 0, 0), (thickness, depth, height)),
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
        full_batten_height = height - 2 * end_clearance

        front_y = -(inside + batten_depth)
        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        front_positions = self.stud_positions(width, batten_width, spacing)
        front_positions.extend((opening_start - batten_width, opening_end))
        for index, x in enumerate(sorted(set(front_positions)), start=1):
            overlaps_opening = x < opening_end and x + batten_width > opening_start
            z = door["height"] if overlaps_opening else end_clearance
            batten_height = height - end_clearance - z
            self.add_box("Battens", f"Front internal batten {index:02d}", (x, front_y, z), (batten_width, batten_depth, batten_height), category="Internal batten", material="Softwood", color="batten", cut_length=batten_height, section=section, notes=notes, count_in_cutlist=True)

        back_y = depth + inside
        for index, x in enumerate(self.stud_positions(width, batten_width, spacing), start=1):
            self.add_box("Battens", f"Back internal batten {index:02d}", (x, back_y, end_clearance), (batten_width, batten_depth, full_batten_height), category="Internal batten", material="Softwood", color="batten", cut_length=full_batten_height, section=section, notes=notes, count_in_cutlist=True)

        left_x = -(inside + batten_depth)
        right_x = width + inside
        for side, x in (("Left", left_x), ("Right", right_x)):
            for index, y in enumerate(self.stud_positions(depth, batten_width, spacing), start=1):
                self.add_box("Battens", f"{side} internal batten {index:02d}", (x, y, end_clearance), (batten_depth, batten_width, full_batten_height), category="Internal batten", material="Softwood", color="batten", cut_length=full_batten_height, section=section, notes=notes, count_in_cutlist=True)

        ceiling_z = height + inside
        ceiling_span = depth - 2 * end_clearance
        ceiling_length = width - 2 * end_clearance
        ceiling_positions = [end_clearance + position for position in self.stud_positions(ceiling_span, batten_width, spacing)]
        for index, y in enumerate(ceiling_positions, start=1):
            self.add_box("Battens", f"Ceiling internal batten {index:02d}", (end_clearance, y, ceiling_z), (ceiling_length, batten_width, batten_depth), category="Internal batten", material="Softwood", color="batten", cut_length=ceiling_length, section=section, notes=notes, count_in_cutlist=True)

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
            "Siberian larch AB Softline tongue-and-groove, smooth planed; "
            f"{int(board_width)} mm overall / {int(cover)} mm cover; horizontal walls; "
            "flat visible-cover geometry omits the tongue-and-groove profile; "
            "perimeter gap remains open behind trim"
        )

        course_count = math.ceil((wall_top - gap) / cover)
        for course in range(course_count):
            z_start = gap + course * cover
            z_end = min(wall_top, z_start + cover)
            visible_height = z_end - z_start
            number = course + 1
            self.add_internal_cladding_board(
                f"Back internal larch board {number:02d}",
                (gap, depth, z_start),
                (wall_width, thickness, visible_height),
                wall_width,
                notes,
            )
            self.add_internal_cladding_board(
                f"Left internal larch board {number:02d}",
                (-thickness, gap, z_start),
                (thickness, wall_depth, visible_height),
                wall_depth,
                notes,
            )
            self.add_internal_cladding_board(
                f"Right internal larch board {number:02d}",
                (width, gap, z_start),
                (thickness, wall_depth, visible_height),
                wall_depth,
                notes,
            )

            lower_height = max(0.0, min(z_end, door["height"]) - z_start)
            if lower_height > 0:
                self.add_internal_cladding_board(
                    f"Front left internal larch board {number:02d}",
                    (gap, -thickness, z_start),
                    (front_left_length, thickness, lower_height),
                    front_left_length,
                    notes,
                )
                self.add_internal_cladding_board(
                    f"Front right internal larch board {number:02d}",
                    (opening_end, -thickness, z_start),
                    (front_right_length, thickness, lower_height),
                    front_right_length,
                    notes,
                )
            upper_start = max(z_start, door["height"])
            if z_end > upper_start:
                self.add_internal_cladding_board(
                    f"Front header internal larch board {number:02d}",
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
                f"Ceiling internal larch board {course + 1:02d}",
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
        section = f"{int(wall['internal_cladding_thickness'])}x{int(wall['cladding_board_width'])}"
        self.add_box(
            "InternalCladding",
            name,
            xyz,
            size,
            category="Internal cladding board",
            material="Siberian larch",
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
        section = f"{int(wall['external_cladding_thickness'])}x{int(wall['cladding_board_width'])}"
        self.add_box(
            "ExternalCladding",
            name,
            xyz,
            size,
            category="External cladding board",
            material="Siberian larch",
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
        side_length = depth + 2 * core_offset
        front_y = -finished_offset
        back_y = depth + core_offset
        left_x = -finished_offset
        right_x = width + core_offset
        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        left_length = opening_start - outer_left
        right_length = outer_left + outer_width - opening_end
        notes = (
            "Siberian larch AB Softline tongue-and-groove, smooth planed; "
            f"{int(board_width)} mm overall / {int(cover)} mm cover; horizontal; "
            "flat visible-cover geometry omits the tongue-and-groove profile"
        )

        course_count = math.ceil(layer_height / cover)
        for course in range(course_count):
            z_start = course * cover
            z_end = min(layer_height, z_start + cover)
            visible_height = z_end - z_start
            number = course + 1

            self.add_external_cladding_board(
                f"Back external larch board {number:02d}",
                (outer_left, back_y, z_start),
                (outer_width, thickness, visible_height),
                outer_width,
                notes,
            )
            self.add_external_cladding_board(
                f"Left external larch board {number:02d}",
                (left_x, side_start, z_start),
                (thickness, side_length, visible_height),
                side_length,
                notes,
            )
            self.add_external_cladding_board(
                f"Right external larch board {number:02d}",
                (right_x, side_start, z_start),
                (thickness, side_length, visible_height),
                side_length,
                notes,
            )

            lower_height = max(0.0, min(z_end, door["height"]) - z_start)
            if lower_height > 0:
                self.add_external_cladding_board(
                    f"Front left external larch board {number:02d}",
                    (outer_left, front_y, z_start),
                    (left_length, thickness, lower_height),
                    left_length,
                    notes,
                )
                self.add_external_cladding_board(
                    f"Front right external larch board {number:02d}",
                    (opening_end, front_y, z_start),
                    (right_length, thickness, lower_height),
                    right_length,
                    notes,
                )
            upper_start = max(z_start, door["height"])
            if z_end > upper_start:
                self.add_external_cladding_board(
                    f"Front header external larch board {number:02d}",
                    (outer_left, front_y, upper_start),
                    (outer_width, thickness, z_end - upper_start),
                    outer_width,
                    notes,
                )

    @staticmethod
    def stock_piece_count(cut_lengths: list[float], stock_length: float) -> int:
        """Estimate stock with deterministic first-fit-decreasing cutting."""
        remaining: list[float] = []
        for cut_length in sorted(cut_lengths, reverse=True):
            for index, capacity in enumerate(remaining):
                if capacity + 1e-6 >= cut_length:
                    remaining[index] -= cut_length
                    break
            else:
                if cut_length > stock_length + 1e-6:
                    raise ValueError(f"Cladding cut {cut_length} mm exceeds {stock_length} mm stock")
                remaining.append(stock_length - cut_length)
        return len(remaining)

    @staticmethod
    def clear_bays(span: float, member_width: float, member_positions: list[float]) -> list[tuple[float, float]]:
        intervals = sorted((max(0.0, position), min(span, position + member_width)) for position in member_positions)
        bays: list[tuple[float, float]] = []
        previous_end = 0.0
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
                    if wall_name in ("Front", "Back"):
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
        cavity_bottom = sw
        cavity_top = room["basement_clear_height"] - self.p["ceiling_attachment"]["rail_depth"]

        opening_start = door["x"]
        opening_end = opening_start + door["width"]
        front_positions = [
            position
            for position in self.stud_positions(width, sw, spacing)
            if not (position + sw > opening_start - sw and position < opening_end + sw)
        ]
        front_positions.extend((opening_start - sw, opening_end))
        front_obstructions = [
            (opening_start, opening_end, cavity_bottom, door["height"]),
            (opening_start - sw, opening_end + sw, door["height"], door["height"] + sw),
        ]
        self.add_wall_insulation_bays(
            "Front",
            y_front,
            self.clear_bays(width, sw, front_positions),
            front_obstructions,
            cavity_bottom,
            cavity_top,
        )

        standard_bays_x = self.clear_bays(width, sw, self.stud_positions(width, sw, spacing))
        ledger_height = bench["frame_width"]
        upper_frame_z = bench["upper_height"] - bench["slat_thickness"] - bench["frame_depth"]
        upper_ledger_z = upper_frame_z - ledger_height
        self.add_wall_insulation_bays(
            "Back",
            y_back,
            standard_bays_x,
            [(0, width, upper_ledger_z, upper_ledger_z + ledger_height)],
            cavity_bottom,
            cavity_top,
        )

        standard_bays_y = self.clear_bays(depth, sw, self.stud_positions(depth, sw, spacing))
        upper_y = depth - bench["upper_depth"]
        lower_y = upper_y - bench["lower_depth"]
        lower_frame_z = bench["lower_height"] - bench["slat_thickness"] - bench["frame_depth"]
        lower_ledger_z = lower_frame_z - ledger_height
        side_obstructions = []
        for bay_start, bay_end in standard_bays_y:
            if bay_start < upper_y and bay_end > lower_y:
                side_obstructions.append((bay_start, bay_end, lower_ledger_z, lower_ledger_z + ledger_height))
            if bay_start < depth and bay_end > upper_y:
                side_obstructions.append((bay_start, bay_end, upper_ledger_z, upper_ledger_z + ledger_height))
        left_obstructions = list(side_obstructions)
        right_obstructions = list(side_obstructions)
        heater_block_start = heater["offset_from_front"] + heater["width"] / 2 - sw / 2
        heater_obstructions = [
            (heater_block_start, heater_block_start + sw, heater["bottom_height"] + 100, heater["bottom_height"] + 100 + sw),
            (heater_block_start, heater_block_start + sw, heater["bottom_height"] + heater["height"] - 100, heater["bottom_height"] + heater["height"] - 100 + sw),
        ]
        if heater["wall"] == "left":
            left_obstructions.extend(heater_obstructions)
        else:
            right_obstructions.extend(heater_obstructions)
        self.add_wall_insulation_bays("Left", x_left, standard_bays_y, left_obstructions, cavity_bottom, cavity_top)
        self.add_wall_insulation_bays("Right", x_right, standard_bays_y, right_obstructions, cavity_bottom, cavity_top)

        joist = self.p["ceiling"]
        ceiling_z = cavity_top - joist["joist_depth"]
        ceiling_bays = self.clear_bays(width, joist["joist_width"], self.stud_positions(width, joist["joist_width"], joist["joist_spacing"]))
        for index, (x_start, x_end) in enumerate(ceiling_bays, start=1):
            self.add_box(
                "Insulation",
                f"Ceiling insulation bay {index:02d}",
                (x_start, 0, ceiling_z),
                (x_end - x_start, depth, joist["joist_depth"]),
                category="Insulation",
                material="Mineral wool",
                color="insulation",
                notes="Nominal snug-fit cavity fill between ceiling joists",
            )
            self.ceiling_insulation_area += (x_end - x_start) * depth

    def build_envelope(self):
        room, wall = self.p["room"], self.p["wall"]
        width, depth, height = room["interior_width"], room["interior_depth"], room["interior_height"]
        inside = wall["internal_cladding_thickness"]
        batten = wall["internal_batten_depth"]
        foil = wall["foil_thickness_display"]
        rail_bottom = room["basement_clear_height"] - self.p["ceiling_attachment"]["rail_depth"]

        self.build_internal_cladding()
        self.build_internal_battens()
        self.add_layer("Foil", "Aluminium vapour barrier", inside + batten, foil, "Vapour barrier", "Sauna aluminium foil", "foil", layer_height=rail_bottom)
        self.build_bay_insulation()
        self.build_external_cladding(rail_bottom)

        self.add_box("Foil", "Ceiling aluminium vapour barrier", (0, 0, height + inside + batten), (width, depth, foil), category="Vapour barrier", material="Sauna aluminium foil", color="foil")

        joist = self.p["ceiling"]
        section = f"{int(joist['joist_width'])}x{int(joist['joist_depth'])}"
        joist_y = -(inside + batten)
        joist_length = depth + 2 * (inside + batten)
        joist_z = rail_bottom - joist["joist_depth"]
        for index, x in enumerate(self.stud_positions(width, joist["joist_width"], joist["joist_spacing"]), start=1):
            self.add_box("CeilingFraming", f"Ceiling joist {index:02d}", (x, joist_y, joist_z), (joist["joist_width"], joist_length, joist["joist_depth"]), category="Ceiling joist", material="Structural softwood", color="framing", cut_length=joist_length, section=section, notes="Fits between ceiling rails; connection not designed", count_in_cutlist=True)

        structural_wall_area = 2 * (width + depth) * rail_bottom - self.p["door"]["width"] * self.p["door"]["height"]
        ceiling_area = width * depth
        stock_length = wall["cladding_stock_length"]
        internal_stock_count = self.stock_piece_count(self.internal_cladding_cut_lengths, stock_length)
        external_stock_count = self.stock_piece_count(self.external_cladding_cut_lengths, stock_length)
        combined_stock_count = self.stock_piece_count(
            self.internal_cladding_cut_lengths + self.external_cladding_cut_lengths,
            stock_length,
        )
        allowance_stock_count = (combined_stock_count * 110 + 99) // 100
        internal_installed_length = sum(self.internal_cladding_cut_lengths) / 1000
        external_installed_length = sum(self.external_cladding_cut_lengths) / 1000
        combined_price = combined_stock_count * wall["cladding_price_per_piece_eur"]
        allowance_price = allowance_stock_count * wall["cladding_price_per_piece_eur"]
        self.quantities.extend(
            [
                {"item": "Internal Siberian larch Softline 19x90 mm", "quantity": internal_stock_count, "unit": "4000 mm pieces", "basis": "Walls and ceiling; first-fit-decreasing estimate from modeled cuts; 80 mm cover"},
                {"item": "Internal Siberian larch installed length", "quantity": round(internal_installed_length, 2), "unit": "lfm", "basis": "Modeled wall and ceiling board cuts before saw kerf"},
                {"item": "External Siberian larch Softline 19x90 mm", "quantity": external_stock_count, "unit": "4000 mm pieces", "basis": "Walls; first-fit-decreasing estimate from modeled horizontal cuts; 80 mm cover"},
                {"item": "External Siberian larch installed length", "quantity": round(external_installed_length, 2), "unit": "lfm", "basis": "Modeled board cuts before saw kerf"},
                {"item": "Combined Siberian larch optimized purchase", "quantity": combined_stock_count, "unit": "4000 mm pieces", "basis": "Interior and exterior cuts optimized together; no saw kerf or defect allowance"},
                {"item": "Combined Siberian larch practical order", "quantity": allowance_stock_count, "unit": "4000 mm pieces", "basis": "Combined cutting estimate plus 10% allowance, rounded up"},
                {"item": "Combined Siberian larch material estimate", "quantity": round(combined_price, 2), "unit": "EUR", "basis": f"{combined_stock_count} pieces at EUR {wall['cladding_price_per_piece_eur']:.2f}; shipping excluded"},
                {"item": "Combined Siberian larch estimate with allowance", "quantity": round(allowance_price, 2), "unit": "EUR", "basis": f"{allowance_stock_count} pieces at EUR {wall['cladding_price_per_piece_eur']:.2f}; shipping excluded"},
                {"item": "Wall mineral wool 70 mm", "quantity": round(self.wall_insulation_area / 1_000_000, 2), "unit": "m2", "basis": "Modeled cavity area excluding framing, door, header and blocking; no waste"},
                {"item": "Ceiling mineral wool 70 mm", "quantity": round(self.ceiling_insulation_area / 1_000_000, 2), "unit": "m2", "basis": "Modeled cavity area between joists; no waste"},
                {"item": "Aluminium vapour barrier", "quantity": round((structural_wall_area + ceiling_area) / 1_000_000, 2), "unit": "m2", "basis": "Net area; overlaps and waste excluded"},
            ]
        )

    def build_bench(self, tier: str, height: float, depth: float, y_start: float, board_count: int):
        room, bench = self.p["room"], self.p["benches"]
        width = room["interior_width"]
        slat_t, slat_w, gap = bench["slat_thickness"], bench["slat_width"], bench["slat_gap"]
        boarded_depth = board_count * slat_w + max(0, board_count - 1) * gap
        if boarded_depth > depth:
            raise ValueError(f"{tier} bench boards need {boarded_depth} mm but bench depth is only {depth} mm")
        section = f"{int(slat_t)}x{int(slat_w)}"
        board_notes = f"Aspen; cut from {bench['board_stock_length']} mm stock; {int(gap)} mm gaps"
        for index in range(board_count):
            y = y_start + index * (slat_w + gap)
            self.add_box("Benches", f"{tier} bench top board {index + 1:02d}", (0, y, height - slat_t), (width, slat_w, slat_t), category=f"{tier} bench top board", material="Aspen", color="bench", cut_length=width, section=section, notes=board_notes, count_in_cutlist=True)

        fw, fd = bench["frame_width"], bench["frame_depth"]
        frame_z = height - slat_t - fd
        frame_section = f"{int(fw)}x{int(fd)}"
        for side, y in (("front", y_start), ("rear", y_start + depth - fw)):
            self.add_box("Benches", f"{tier} bench {side} rail", (0, y, frame_z), (width, fw, fd), category="Bench rail", material="Structural softwood", color="bench", cut_length=width, section=frame_section, count_in_cutlist=True)
        support_positions = self.stud_positions(width, fw, 600)
        for index, x in enumerate(support_positions, start=1):
            self.add_box("Benches", f"{tier} bench cross rail {index:02d}", (x, y_start, frame_z), (fw, depth, fd), category="Bench cross rail", material="Structural softwood", color="bench", cut_length=depth, section=frame_section, count_in_cutlist=True)

        ledger_z = frame_z - fw
        ledger_notes = "Fix through the lining into aligned in-wall blocking; fixing and load capacity not designed"
        self.add_box("Benches", f"{tier} left wall ledger", (0, y_start, ledger_z), (fd, depth, fw), category="Bench wall ledger", material="Structural softwood", color="bench", cut_length=depth, section=frame_section, notes=ledger_notes, count_in_cutlist=True)
        self.add_box("Benches", f"{tier} right wall ledger", (width - fd, y_start, ledger_z), (fd, depth, fw), category="Bench wall ledger", material="Structural softwood", color="bench", cut_length=depth, section=frame_section, notes=ledger_notes, count_in_cutlist=True)
        if math.isclose(y_start + depth, room["interior_depth"]):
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
        support_notes = "Align with rear-wall framing; attachment and vapour-barrier sealing detail pending"
        for index, x in enumerate(self.stud_positions(width, support_width, wall["stud_spacing"]), start=1):
            self.add_box("Benches", f"Backrest support {index:02d}", (x, depth - support_depth, bottom_z), (support_width, support_depth, backrest_height), category="Backrest support", material="Structural softwood", color="bench", cut_length=backrest_height, section=support_section, notes=support_notes, count_in_cutlist=True)

        board_y = depth - support_depth - board_t
        board_section = f"{int(board_t)}x{int(board_w)}"
        board_notes = f"Aspen; cut from {bench['board_stock_length']} mm stock; {int(gap)} mm gaps"
        for index in range(board_count):
            z = bottom_z + index * (board_w + gap)
            self.add_box("Benches", f"Backrest board {index + 1:02d}", (0, board_y, z), (width, board_t, board_w), category="Backrest board", material="Aspen", color="bench", cut_length=width, section=board_section, notes=board_notes, count_in_cutlist=True)

    def build_benches(self):
        room, bench = self.p["room"], self.p["benches"]
        upper_y = room["interior_depth"] - bench["upper_depth"]
        lower_y = upper_y - bench["lower_depth"]
        self.build_bench("Upper", bench["upper_height"], bench["upper_depth"], upper_y, bench["upper_board_count"])
        self.build_bench("Lower", bench["lower_height"], bench["lower_depth"], lower_y, bench["lower_board_count"])

        fascia_count = bench["upper_fascia_count"]
        if fascia_count != 1:
            raise ValueError(f"The current upper fascia layout requires exactly one board, got {fascia_count}")
        board_t, board_w, gap = bench["slat_thickness"], bench["slat_width"], bench["slat_gap"]
        board_section = f"{int(board_t)}x{int(board_w)}"
        board_notes = f"Aspen; cut from {bench['board_stock_length']} mm stock"
        self.add_box("Benches", "Upper bench front fascia", (0, upper_y - board_t, bench["upper_height"] - board_w), (room["interior_width"], board_t, board_w), category="Upper bench fascia board", material="Aspen", color="bench", cut_length=room["interior_width"], section=board_section, notes=board_notes, count_in_cutlist=True)

        self.build_backrest()
        aspen_board_count = bench["upper_board_count"] + fascia_count + bench["lower_board_count"] + bench["backrest_board_count"]
        self.quantities.append(
            {
                "item": f"Aspen boards {int(board_t)}x{int(board_w)}x{int(bench['board_stock_length'])} mm",
                "quantity": aspen_board_count,
                "unit": "pieces",
                "basis": "6 upper top + 1 upper fascia + 4 backrest + 4 lower top",
            }
        )

    def build_heater_placeholder(self):
        room, heater = self.p["room"], self.p["heater"]
        x = 0 if heater["wall"] == "left" else room["interior_width"] - heater["depth"]
        y = heater["offset_from_front"]
        z = heater["bottom_height"]
        self.add_box("Heater", "8 kW heater placeholder", (x, y, z), (heater["depth"], heater["width"], heater["height"]), category="Heater placeholder", material="Metal", color="heater", notes="Replace with exact selected product")
        clearance_x = heater["placeholder_front_clearance"]
        clearance_y = heater["placeholder_side_clearance"]
        keep_clear_x = 0 if heater["wall"] == "left" else x - clearance_x
        self.add_box("References", "Heater provisional keep-clear volume", (keep_clear_x, max(0, y - clearance_y), 0), (heater["depth"] + clearance_x, heater["width"] + 2 * clearance_y, z + heater["height"] + 200), category="Reference only", material="Not applicable", color="reference", notes="Not an approved safety distance; use selected heater manual", transparency=85)

        guard_height = 650
        post = 35
        guard_x = x + heater["depth"] + clearance_x - post if heater["wall"] == "left" else x - clearance_x
        guard_front = max(0, y - clearance_y)
        guard_back = min(room["interior_depth"], y + heater["width"] + clearance_y)
        for index, gy in enumerate((guard_front, guard_back - post), start=1):
            self.add_box("HeaterGuard", f"Heater guard post {index}", (guard_x, gy, 0), (post, post, guard_height), category="Heater guard", material="Sauna timber", color="guard", cut_length=guard_height, section=f"{post}x{post}", notes="Placeholder geometry; manufacturer clearances govern", count_in_cutlist=True)
        self.add_box("HeaterGuard", "Heater guard top rail", (guard_x, guard_front, guard_height - post), (post, guard_back - guard_front, post), category="Heater guard", material="Sauna timber", color="guard", cut_length=guard_back - guard_front, section=f"{post}x{post}", notes="Placeholder geometry; manufacturer clearances govern", count_in_cutlist=True)

    def build_reference_geometry(self):
        room, wall = self.p["room"], self.p["wall"]
        ceiling_top = room["interior_height"] + wall["internal_cladding_thickness"] + wall["internal_batten_depth"] + wall["insulation_depth"]
        remaining = room["basement_clear_height"] - ceiling_top
        self.quantities.append({"item": "Clear internal volume", "quantity": round(room["interior_width"] * room["interior_depth"] * room["interior_height"] / 1_000_000_000, 2), "unit": "m3", "basis": "Before benches and heater"})
        self.quantities.append({"item": "Ceiling attachment zone to concrete", "quantity": round(remaining, 1), "unit": "mm", "basis": "Occupied by ceiling rails; not free clearance"})

        rail_bottom = room["basement_clear_height"] - self.p["ceiling_attachment"]["rail_depth"]
        derived_outer_width = room["interior_width"] + 2 * wall_build_up(self.p)
        derived_outer_depth = room["interior_depth"] + 2 * wall_build_up(self.p)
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
                "check": "Ceiling build-up to attachment-rail underside",
                "status": "PASS" if ceiling_top <= rail_bottom else "FAIL",
                "value": f"finish top {ceiling_top:.1f} mm; rail underside {rail_bottom:.1f} mm",
                "requirement": "Ceiling build-up must not extend above rail underside",
                "notes": "No tolerance or installation allowance remains",
            }
        )
        self.checks.append(
            {
                "check": "Heater minimum room height",
                "status": "PENDING",
                "value": f"{room['interior_height']:.0f} mm clear",
                "requirement": "Selected heater installation manual",
                "notes": "Some 8 kW wall heaters require 2000 mm",
            }
        )
        self.checks.append(
            {
                "check": "Bench wall-ledger support",
                "status": "PENDING",
                "value": "No floor legs; ledgers bear on full-clear-bay noggings fixed between studs",
                "requirement": "Size ledgers, blocking and corrosion-resistant fixings for the design loads",
                "notes": "Seal vapour-barrier penetrations and verify the complete load path before construction",
            }
        )
        clear_stud_bay = self.p["wall"]["stud_spacing"] - self.p["wall"]["stud_width"]
        self.checks.append(
            {
                "check": "Mineral-wool product and framing grid",
                "status": "PENDING",
                "value": f"{self.p['wall']['stud_spacing']:.0f} mm stud centres; {clear_stud_bay:.0f} mm clear bays; {self.p['wall']['insulation_depth']:.0f} mm depth",
                "requirement": "Select an insulation product suitable for the assembly and cut it for a firm, gap-free fit",
                "notes": "The 600 mm grid suits common German 575/600 mm flexible products better than a 400 mm grid; verify the required 70 mm thickness",
            }
        )

        pipes = self.p["ceiling_pipes"]
        pipe_soffit = pipes["centre_height"] - pipes["outer_diameter"] / 2
        intrusion = max(0.0, rail_bottom - pipe_soffit)
        self.checks.append(
            {
                "check": "Ceiling pipe versus framing zone",
                "status": "REVIEW" if intrusion > 0 else "PASS",
                "value": f"placeholder soffit {pipe_soffit:.1f} mm; intrusion {intrusion:.1f} mm",
                "requirement": "Measured services must clear or be framed around",
                "notes": "Pipe positions and insulated diameters are placeholders",
            }
        )
        if pipes["axis"] == "x":
            pipe_length = room["interior_width"] + 400
            pipe_direction = (1, 0, 0)
            pipe_origins = [(-200, centre_y, pipes["centre_height"]) for centre_y in pipes["centre_y"]]
        elif pipes["axis"] == "y":
            pipe_length = room["interior_depth"] + 400
            pipe_direction = (0, 1, 0)
            pipe_origins = [(centre_x, -200, pipes["centre_height"]) for centre_x in pipes["centre_x"]]
        else:
            raise ValueError(f"Unsupported ceiling pipe axis: {pipes['axis']}")
        for index, origin in enumerate(pipe_origins, start=1):
            self.add_cylinder(
                "CeilingServices",
                f"Insulated ceiling pipe placeholder {index}",
                origin,
                pipe_direction,
                pipe_length,
                pipes["outer_diameter"],
                category="Reference only",
                material="Insulated water pipe placeholder",
                color="pipe",
                notes="Survey centreline, direction, insulated diameter, hangers and valves",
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
            ("CeilingFraming", "03 Ceiling framing"),
            ("CeilingAttachment", "04 Concrete ceiling attachment rails"),
            ("Insulation", "05 Mineral wool"),
            ("Foil", "06 Aluminium vapour barrier"),
            ("Battens", "07 Internal battens"),
            ("InternalCladding", "08 Internal Siberian larch cladding"),
            ("ExternalCladding", "09 External Siberian larch cladding"),
            ("Benches", "10 Benches"),
            ("Heater", "11 Heater placeholder"),
            ("HeaterGuard", "12 Heater guard placeholder"),
            ("CeilingServices", "90 Ceiling pipe placeholders"),
            ("References", "99 Reference / keep-clear volumes"),
        ):
            self.group(name, label)
        self.add_inputs_sheet()
        self.build_framing()
        self.build_envelope()
        self.build_benches()
        self.build_heater_placeholder()
        self.build_reference_geometry()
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
