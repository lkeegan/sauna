"""Create a simple Blender cutaway render from the generated FreeCAD OBJ."""

from pathlib import Path
import math

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
OBJ_PATH = ROOT / "output" / "sauna.obj"
RENDER_DIR = ROOT / "output" / "renders"
RENDER_PATH = RENDER_DIR / "concept.png"
BLEND_PATH = ROOT / "output" / "sauna_preview.blend"


def material(name, color, roughness=0.55, metallic=0.0):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1.0)
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return result


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


if not OBJ_PATH.exists():
    raise RuntimeError(f"Run ./scripts/build.sh first; missing {OBJ_PATH}")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

bpy.ops.wm.obj_import(
    filepath=str(OBJ_PATH),
    global_scale=0.001,
    forward_axis="Y",
    up_axis="Z",
    use_split_objects=True,
    use_split_groups=True,
)

pine = material("Pine cladding", (0.72, 0.43, 0.20), roughness=0.62)
bench_wood = material("Bench timber", (0.88, 0.66, 0.36), roughness=0.58)
guard_wood = material("Heater guard timber", (0.76, 0.50, 0.25), roughness=0.62)
heater_metal = material("Heater metal", (0.055, 0.065, 0.075), roughness=0.28, metallic=0.75)
structural_wood = material("Ceiling attachment timber", (0.54, 0.31, 0.14), roughness=0.68)
pipe_jacket = material("Insulated pipe placeholder", (0.12, 0.40, 0.62), roughness=0.48)

visible = []
for obj in list(bpy.context.scene.objects):
    label = obj.name.lower()
    show = False
    selected_material = None
    if "blocking" in label:
        show = False
    elif "internal cladding back" in label or "internal cladding right" in label:
        show = True
        selected_material = pine
    elif "bench" in label:
        show = True
        selected_material = bench_wood
    elif "heater guard" in label:
        show = True
        selected_material = guard_wood
    elif "8 kw heater" in label:
        show = True
        selected_material = heater_metal
    elif "ceiling anchor rail" in label:
        show = True
        selected_material = structural_wood
    elif "ceiling pipe placeholder" in label:
        show = True
        selected_material = pipe_jacket
    obj.hide_render = not show
    obj.hide_viewport = not show
    if show and obj.type == "MESH":
        obj.data.materials.clear()
        obj.data.materials.append(selected_material)
        bevel = obj.modifiers.new("Small edge bevel", "BEVEL")
        bevel.width = 0.004
        bevel.segments = 2
        visible.append(obj)

tile = material("Basement tile", (0.50, 0.52, 0.53), roughness=0.36)
bpy.ops.mesh.primitive_cube_add(location=(1.0, 1.0, -0.0125), scale=(1.18, 1.18, 0.0125))
floor = bpy.context.object
floor.name = "Existing tiled floor"
floor.data.materials.append(tile)

for coordinate in (-0.6, -0.2, 0.2, 0.6):
    bpy.ops.mesh.primitive_cube_add(location=(1.0 + coordinate, 1.0, 0.001), scale=(0.003, 1.18, 0.003))
    grout = bpy.context.object
    grout.data.materials.append(material(f"Grout X {coordinate}", (0.22, 0.23, 0.24), roughness=0.8))
for coordinate in (-0.6, -0.2, 0.2, 0.6):
    bpy.ops.mesh.primitive_cube_add(location=(1.0, 1.0 + coordinate, 0.001), scale=(1.18, 0.003, 0.003))
    grout = bpy.context.object
    grout.data.materials.append(material(f"Grout Y {coordinate}", (0.22, 0.23, 0.24), roughness=0.8))

bpy.ops.object.camera_add(location=(3.25, -3.35, 2.65))
camera = bpy.context.object
camera.data.lens = 48
point_at(camera, (1.0, 1.15, 0.9))
bpy.context.scene.camera = camera

bpy.ops.object.light_add(type="AREA", location=(0.4, 0.3, 2.7))
key = bpy.context.object
key.data.energy = 360
key.data.shape = "DISK"
key.data.size = 2.0
point_at(key, (1.0, 1.2, 0.8))

bpy.ops.object.light_add(type="AREA", location=(2.7, 0.7, 1.4))
fill = bpy.context.object
fill.data.energy = 180
fill.data.size = 1.4
point_at(fill, (1.1, 1.4, 0.8))

bpy.ops.object.light_add(type="AREA", location=(0.6, 2.6, 1.8))
warm = bpy.context.object
warm.data.energy = 110
warm.data.color = (1.0, 0.55, 0.28)
warm.data.size = 1.0
point_at(warm, (1.0, 1.5, 0.7))

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1100
scene.render.resolution_y = 850
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.film_transparent = False
scene.render.filepath = str(RENDER_PATH)
scene.render.image_settings.color_mode = "RGBA"
scene.world.color = (0.025, 0.025, 0.025)

scene.view_settings.look = "AgX - Medium High Contrast"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
bpy.ops.render.render(write_still=True)
print(f"Rendered {RENDER_PATH}")
