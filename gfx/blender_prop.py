"""blender_prop.py: a library icon as a soft 3D prop (drawing bake-off variant E, 2026-12-04).

blender -b -P gfx/blender_prop.py -- <icon.svg> <out.png> <hex colour> [size px]
The SVG (Phosphor duotone / Tabler) is imported as curves, extruded and bevelled, lit by a key light and a soft world, and
rendered with EEVEE on a transparent background, slightly turned, so a flat icon reads as a small toy-like object. The PNG goes
into a scene as a "prop" with "src": "file:<png>" (gfx/prop_lib.mjs), its idle float/tilt keeps it alive.
"""
import importlib
import math
import sys

# bpy exists only inside Blender (blender -b -P), not in the project venv the type checker reads
bpy = importlib.import_module("bpy")


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def main(argv):
    svg, out, colour = argv[0], argv[1], argv[2]
    size = int(argv[3]) if len(argv) > 3 else 800
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"  # palette colours stay the colours we asked for (Filmic/AgX would wash them)

    bpy.ops.import_curve.svg(filepath=svg)
    curves = [o for o in sc.objects if o.type == "CURVE"]
    if not curves:
        sys.exit(f"blender_prop: no curves in {svg}")
    rgb = tuple(srgb_to_linear(c) for c in hex_rgb(colour))
    mat = bpy.data.materials.new("prop")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = 0.35
    for o in curves:
        o.data.extrude = 0.0035
        o.data.bevel_depth = 0.0012
        o.data.bevel_resolution = 3
        o.data.materials.clear()
        o.data.materials.append(mat)
    # one object, centred at the origin, about 2 units wide
    bpy.ops.object.select_all(action="DESELECT")
    for o in curves:
        o.select_set(True)
    bpy.context.view_layer.objects.active = curves[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    obj.location = (0, 0, 0)
    s = 2.0 / max(obj.dimensions.x, obj.dimensions.y)
    obj.scale = (s, s, s * 1.6)  # a bit thicker than the flat icon
    obj.rotation_euler = (math.radians(90 - 14), math.radians(-12), math.radians(8))

    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    bpy.ops.object.light_add(type="AREA", location=(2.5, -3.5, 4))
    key = bpy.context.object
    key.data.energy = 900
    key.data.size = 4
    key.rotation_euler = (math.radians(45), 0, math.radians(35))
    bpy.ops.object.camera_add(location=(0, -7, 0), rotation=(math.radians(90), 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.7
    sc.camera = cam
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
