"""Building blocks for a 3D set: materials, lights, haze, signs and a camera that flies between framings.

Imported inside Blender by a film's set file. Everything is made of primitives, so a set needs no models or textures.
"""
from __future__ import annotations

import importlib
import math

# these exist only inside Blender, not in the project's environment that the type checker reads
bpy = importlib.import_module("bpy")
Vector = importlib.import_module("mathutils").Vector


def rgba(colour: str) -> tuple[float, float, float, float]:
    """#RRGGBB as the linear light Blender counts in"""
    c = [int(colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
    return r, g, b, 1.0


def material(name: str, colour: str, rough: float = 0.6, metal: float = 0.0, light: float = 0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = rgba(colour)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    if light:
        shader.inputs["Emission Color"].default_value = rgba(colour)
        shader.inputs["Emission Strength"].default_value = light
    return m


def haze(name: str, colour: str, amount: float, strength: float):
    """light seen in the air: strongest at one end of the object (its local z = 1), gone at the other. A thin shader on a cone
    or plane; real volume fog took 94 s a frame where this takes 2"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    def node(kind: str, **values):
        n = nt.nodes.new(kind)
        for k, v in values.items():
            setattr(n, k, v)
        return n

    where, axis = node("ShaderNodeTexCoord"), node("ShaderNodeSeparateXYZ")
    fade, part = node("ShaderNodeMath", operation="POWER"), node("ShaderNodeMath", operation="MULTIPLY")
    fade.inputs[1].default_value, part.inputs[1].default_value = 3.0, amount
    glow_, clear = node("ShaderNodeEmission"), node("ShaderNodeBsdfTransparent")
    glow_.inputs["Color"].default_value, glow_.inputs["Strength"].default_value = rgba(colour), strength
    mix, out = node("ShaderNodeMixShader"), node("ShaderNodeOutputMaterial")
    for a, b in ((where.outputs["Generated"], axis.inputs[0]), (axis.outputs["Z"], fade.inputs[0]), (fade.outputs[0], part.inputs[0]),
                 (part.outputs[0], mix.inputs[0]), (clear.outputs[0], mix.inputs[1]), (glow_.outputs[0], mix.inputs[2]),
                 (mix.outputs[0], out.inputs["Surface"])):
        nt.links.new(a, b)
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"        # dithered transparency shows as grain in a cone of light
    return m


def solid(kind: str, name: str, mat, at=(0, 0, 0), size=(1, 1, 1), turn=(0, 0, 0), parent=None, bevel: float = 0.0, **options):
    """a primitive (cube, cylinder, cone, uv_sphere, torus, plane) with one material; turn in degrees"""
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(**options)
    o = bpy.context.active_object
    o.name, o.scale, o.rotation_euler = name, size, [math.radians(a) for a in turn]
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
    if kind in ("uv_sphere", "torus"):
        bpy.ops.object.shade_smooth()
    o.parent, o.location = parent, at
    return o


def empty(name: str, at=(0, 0, 0), parent=None):
    """a point other things hang on, so that they move or turn together"""
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.parent, e.location = parent, at
    return e


def sign(text: str, name: str, mat, at, size: float, turn=(90, 0, 0), parent=None):
    """lettering in the set, in Blender's own font. Its name goes into the film's "signs": no headline may lie over it"""
    bpy.ops.object.text_add()
    o = bpy.context.active_object
    o.name = name
    o.data.body, o.data.size, o.data.align_x, o.data.align_y = text, size, "CENTER", "CENTER"
    o.data.extrude = 0.01 * size
    o.data.materials.append(mat)
    o.rotation_euler, o.parent, o.location = [math.radians(a) for a in turn], parent, at
    return o


def lamp(name: str, at, look_at, power: float, colour: str, size: float):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = power, size, rgba(colour)[:3]
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(look_at) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return o


def curves(animated) -> list:
    """animation curves in Blender 5 (layers, strips, channel bags) and before"""
    action = animated.animation_data.action if animated.animation_data else None
    if action is None:
        return []
    if hasattr(action, "fcurves"):
        return list(action.fcurves)
    return [c for layer in action.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves]


def interpolate(animated, how: str) -> None:
    for c in curves(animated):
        for key in c.keyframe_points:
            key.interpolation = how


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def camera(framings: list[dict], end: float, fps: int, flight: float = 1.2, sway: float = 0.05) -> None:
    """One camera for the whole plate. framings = [{"at": s, "from": (x, y, z), "to": (x, y, z), "lens": mm, "zoom": 1.02}, ...]:
    it holds each framing with a slow push (zoom per second) and a small sideways sway, and flies to the next in `flight`
    seconds, centred on that framing's time. A camera that only cuts between held framings reads as a slide show."""
    scene = bpy.context.scene
    data = bpy.data.cameras.new("camera")
    cam = bpy.data.objects.new("camera", data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.rotation_mode = "QUATERNION"

    def pose(k: int, t: float):
        f = framings[k]
        side = sway * math.sin(2 * math.pi * (t - f["at"]) / 7)
        return Vector(f["from"]) + Vector((side, 0, 0)), Vector(f["to"]), f["lens"] * f.get("zoom", 1.0) ** (t - f["at"])

    for frame in range(1, round(end * fps) + 1):
        t = (frame - 1) / fps
        k = max(i for i, f in enumerate(framings) if i == 0 or f["at"] - flight / 2 <= t)
        place, look, lens = pose(k, t)
        part = ease((t - framings[k]["at"]) / flight + 0.5) if k else 1.0
        if part < 1:
            place0, look0, lens0 = pose(k - 1, t)
            place, look, lens = place0.lerp(place, part), look0.lerp(look, part), lens0 + (lens - lens0) * part
        cam.location, cam.rotation_quaternion, data.lens = place, (look - place).to_track_quat("-Z", "Y"), lens
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_quaternion", frame=frame)
        data.keyframe_insert("lens", frame=frame)


def glow(threshold: float = 1.0, size: float = 0.5) -> None:
    """lit things bloom a little (compositor). Written for Blender 5; an older one renders without it and says so"""
    scene = bpy.context.scene
    if not hasattr(scene, "compositing_node_group"):
        print("film3d: this Blender is older than 5.0, the plate is rendered without the glow around lights")
        return
    tree = bpy.data.node_groups.new("glow", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = tree
    layers, glare, out = (tree.nodes.new(n) for n in ("CompositorNodeRLayers", "CompositorNodeGlare", "NodeGroupOutput"))
    for name, value in (("Type", "Fog Glow"), ("Quality", "Medium"), ("Threshold", threshold), ("Size", size)):
        glare.inputs[name].default_value = value
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], out.inputs[0])
