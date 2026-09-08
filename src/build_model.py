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


def load_parameters() -> dict:
    with PARAMETERS_PATH.open(encoding="utf-8") as stream:
        return json.load(stream)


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
        transparency: int = 0,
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
            obj.ViewObject.Transparency = transparency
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
        transparency: int = 0,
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
            obj.ViewObject.Transparency = transparency
        self.groups[group_name].addObject(obj)
        self.solids.append(obj)
        return obj

    def add_inputs_sheet(self):
        sheet = self.doc.addObject("Spreadsheet::Sheet", "Inputs")
        sheet.Label = "Inputs — edit source values in parameters.json"
        rows = [
            ("Interior width", self.p["room"]["interior_width"], "mm", "InteriorWidth"),
            ("Interior depth", self.p["room"]["interior_depth"], "mm", "InteriorDepth"),
            ("Interior height", self.p["room"]["interior_height"], "mm", "InteriorHeight"),
            ("Basement clear height", self.p["room"]["basement_clear_height"], "mm", "BasementHeight"),
            ("Stud width", self.p["wall"]["stud_width"], "mm", "StudWidth"),
            ("Stud depth", self.p["wall"]["stud_depth"], "mm", "StudDepth"),
            ("Nominal stud spacing", self.p["wall"]["stud_spacing"], "mm", "StudSpacing"),
            ("Internal cladding", self.p["wall"]["internal_cladding_thickness"], "mm", "InsideCladding"),
            ("Internal batten depth", self.p["wall"]["internal_batten_depth"], "mm", "BattenDepth"),
            ("Insulation depth", self.p["wall"]["insulation_depth"], "mm", "InsulationDepth"),
            ("External cladding", self.p["wall"]["external_cladding_thickness"], "mm", "OutsideCladding"),
            ("Door width", self.p["door"]["width"], "mm", "DoorWidth"),
            ("Door height", self.p["door"]["height"], "mm", "DoorHeight"),
            ("Upper bench height", self.p["benches"]["upper_height"], "mm", "UpperBenchHeight"),
            ("Lower bench height", self.p["benches"]["lower_height"], "mm", "LowerBenchHeight"),
            ("Heater power", self.p["heater"]["power_kw"], "kW", "HeaterPower"),
            ("Ceiling attachment rail width", self.p["ceiling_attachment"]["rail_width"], "mm", "CeilingRailWidth"),
            ("Ceiling attachment rail depth", self.p["ceiling_attachment"]["rail_depth"], "mm", "CeilingRailDepth"),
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
        for tier, z in (("Lower", bench["lower_height"] - sw), ("Upper", bench["upper_height"] - sw)):
            self.add_box("Blocking", f"{tier} rear bench blocking", (0, y_back, z), (width, sd, sw), category="Blocking", material="Structural softwood", color="blocking", cut_length=width, section=section, notes="Final blocking positions to match bench support design", count_in_cutlist=True)
            block_length = min(bench["upper_depth"], depth)
            self.add_box("Blocking", f"{tier} left bench blocking", (x_left, depth - block_length, z), (sd, block_length, sw), category="Blocking", material="Structural softwood", color="blocking", cut_length=block_length, section=section, count_in_cutlist=True)
            self.add_box("Blocking", f"{tier} right bench blocking", (x_right, depth - block_length, z), (sd, block_length, sw), category="Blocking", material="Structural softwood", color="blocking", cut_length=block_length, section=section, count_in_cutlist=True)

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

    def add_layer(self, group_name: str, label: str, depth_from_inner: float, thickness: float, category: str, material: str, color: str, transparency: int = 0, layer_height: float | None = None):
        for segment_name, xyz, size in self.wall_segments(depth_from_inner, thickness, layer_height):
            self.add_box(group_name, f"{label} {segment_name}", xyz, size, category=category, material=material, color=color, transparency=transparency, notes="Front opening dimensions provisional")

    def build_envelope(self):
        room, wall = self.p["room"], self.p["wall"]
        width, depth, height = room["interior_width"], room["interior_depth"], room["interior_height"]
        inside = wall["internal_cladding_thickness"]
        batten = wall["internal_batten_depth"]
        foil = wall["foil_thickness_display"]
        stud = wall["stud_depth"]
        outside = wall["external_cladding_thickness"]
        rail_bottom = room["basement_clear_height"] - self.p["ceiling_attachment"]["rail_depth"]

        self.add_layer("InternalCladding", "Internal cladding", 0, inside, "Cladding", "Pine T&G", "cladding_inside")
        self.add_layer("Battens", "Internal batten zone", inside, batten, "Batten", "Softwood", "batten", 35)
        self.add_layer("Foil", "Aluminium vapour barrier", inside + batten, foil, "Vapour barrier", "Sauna aluminium foil", "foil", 20, rail_bottom)
        self.add_layer("Insulation", "Wall insulation", inside + batten, stud, "Insulation", "Mineral wool", "insulation", 65, rail_bottom)
        self.add_layer("ExternalCladding", "External cladding", inside + batten + stud, outside, "Cladding", "Pine T&G", "cladding_outside", layer_height=rail_bottom)

        self.add_box("InternalCladding", "Ceiling internal cladding", (0, 0, height), (width, depth, inside), category="Cladding", material="Pine T&G", color="cladding_inside")
        self.add_box("Battens", "Ceiling internal batten zone", (0, 0, height + inside), (width, depth, batten), category="Batten", material="Softwood", color="batten", transparency=35)
        self.add_box("Foil", "Ceiling aluminium vapour barrier", (0, 0, height + inside + batten), (width, depth, foil), category="Vapour barrier", material="Sauna aluminium foil", color="foil", transparency=20)
        self.add_box("Insulation", "Ceiling insulation", (0, 0, height + inside + batten), (width, depth, stud), category="Insulation", material="Mineral wool", color="insulation", transparency=65)

        joist = self.p["ceiling"]
        section = f"{int(joist['joist_width'])}x{int(joist['joist_depth'])}"
        joist_y = -(inside + batten)
        joist_length = depth + 2 * (inside + batten)
        joist_z = rail_bottom - joist["joist_depth"]
        for index, x in enumerate(self.stud_positions(width, joist["joist_width"], joist["joist_spacing"]), start=1):
            self.add_box("CeilingFraming", f"Ceiling joist {index:02d}", (x, joist_y, joist_z), (joist["joist_width"], joist_length, joist["joist_depth"]), category="Ceiling joist", material="Structural softwood", color="framing", cut_length=joist_length, section=section, notes="Fits between ceiling rails; connection not designed", count_in_cutlist=True)

        internal_wall_area = 2 * (width + depth) * height - self.p["door"]["width"] * self.p["door"]["height"]
        structural_wall_area = 2 * (width + depth) * rail_bottom - self.p["door"]["width"] * self.p["door"]["height"]
        ceiling_area = width * depth
        self.quantities.extend(
            [
                {"item": "Internal pine cladding", "quantity": round((internal_wall_area + ceiling_area) / 1_000_000, 2), "unit": "m2", "basis": "Net model area; no waste"},
                {"item": "External pine wall cladding", "quantity": round(structural_wall_area / 1_000_000, 2), "unit": "m2", "basis": "Net model area; no waste"},
                {"item": "Wall mineral wool 70 mm", "quantity": round(structural_wall_area / 1_000_000, 2), "unit": "m2", "basis": "Net model area; framing not deducted"},
                {"item": "Ceiling mineral wool 70 mm", "quantity": round(ceiling_area / 1_000_000, 2), "unit": "m2", "basis": "Net model area; framing not deducted"},
                {"item": "Aluminium vapour barrier", "quantity": round((structural_wall_area + ceiling_area) / 1_000_000, 2), "unit": "m2", "basis": "Net area; overlaps and waste excluded"},
            ]
        )

    def build_bench(self, tier: str, height: float, depth: float, y_start: float):
        room, bench = self.p["room"], self.p["benches"]
        width = room["interior_width"]
        slat_t, slat_w, gap = bench["slat_thickness"], bench["slat_width"], bench["slat_gap"]
        count = max(1, int((depth + gap) // (slat_w + gap)))
        actual_gap = (depth - count * slat_w) / max(1, count - 1) if count > 1 else 0
        section = f"{int(slat_t)}x{int(slat_w)}"
        for index in range(count):
            y = y_start + index * (slat_w + actual_gap)
            self.add_box("Benches", f"{tier} bench slat {index + 1:02d}", (0, y, height - slat_t), (width, slat_w, slat_t), category="Bench slat", material="Sauna bench timber", color="bench", cut_length=width, section=section, count_in_cutlist=True)

        fw, fd = bench["frame_width"], bench["frame_depth"]
        frame_z = height - slat_t - fd
        frame_section = f"{int(fw)}x{int(fd)}"
        for side, y in (("front", y_start), ("rear", y_start + depth - fw)):
            self.add_box("Benches", f"{tier} bench {side} rail", (0, y, frame_z), (width, fw, fd), category="Bench rail", material="Structural softwood", color="bench", cut_length=width, section=frame_section, count_in_cutlist=True)
        support_positions = self.stud_positions(width, fw, 600)
        for index, x in enumerate(support_positions, start=1):
            self.add_box("Benches", f"{tier} bench cross rail {index:02d}", (x, y_start, frame_z), (fw, depth, fd), category="Bench cross rail", material="Structural softwood", color="bench", cut_length=depth, section=frame_section, count_in_cutlist=True)
        for index, x in enumerate((0, width - fw), start=1):
            self.add_box("Benches", f"{tier} front leg {index:02d}", (x, y_start, 0), (fw, fw, frame_z), category="Bench leg", material="Structural softwood", color="bench", cut_length=frame_z, section=f"{int(fw)}x{int(fw)}", notes="Support design provisional", count_in_cutlist=True)

    def build_benches(self):
        room, bench = self.p["room"], self.p["benches"]
        upper_y = room["interior_depth"] - bench["upper_depth"]
        lower_y = upper_y - bench["lower_depth"]
        self.build_bench("Upper", bench["upper_height"], bench["upper_depth"], upper_y)
        self.build_bench("Lower", bench["lower_height"], bench["lower_depth"], lower_y)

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

        pipes = self.p["ceiling_pipes"]
        pipe_length = room["interior_width"] + 400
        pipe_start_x = -200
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
        for index, centre_y in enumerate(pipes["centre_y"], start=1):
            self.add_cylinder(
                "CeilingServices",
                f"Insulated ceiling pipe placeholder {index}",
                (pipe_start_x, centre_y, pipes["centre_height"]),
                (1, 0, 0),
                pipe_length,
                pipes["outer_diameter"],
                category="Reference only",
                material="Insulated water pipe placeholder",
                color="pipe",
                notes="Survey centreline, direction, insulated diameter, hangers and valves",
                transparency=20,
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
            ("InternalCladding", "08 Internal pine cladding"),
            ("ExternalCladding", "09 External pine cladding"),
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
