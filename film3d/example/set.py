"""The 3D set of the example: a lighthouse at night, its beam, a boat that comes home. Everything is made of primitives."""
import math

TURN_S = 4.0            # one turn of the lamp; the beam points at the camera at 2, 6, 10 and 14 s (the events in scene.html)
SEEN_AT = 13.6          # the boat's own light goes on
NIGHT, SEA, STONE, WHITE = "#06101A", "#0A2A3A", "#1B2A35", "#C9D8E0"
TEAL, LIGHT = "#0891B2", "#A8F0FA"


def build(kit, fps, end):
    world(kit)
    sea(kit, fps, end)
    tower(kit, fps, end)
    boat(kit, fps, end)
    kit.lamp("moon", (-9, -6, 12), (0, 0, 2), 1500, "#BFD9E6", 6)
    kit.lamp("rim", (5, 14, 11), (0, 0, 3), 700, TEAL, 7)
    kit.camera([
        {"at": 0.0, "from": (0.0, -15.0, 2.6), "to": (0.0, 0.0, 4.3), "lens": 32, "zoom": 1.012},
        {"at": 4.6, "from": (1.6, -8.0, 5.0), "to": (0.0, 0.0, 5.0), "lens": 32, "zoom": 1.012},
        {"at": 8.0, "from": (-2.6, -13.0, 2.2), "to": (0.4, 0.0, 3.4), "lens": 30, "zoom": 1.010},
        {"at": 13.4, "from": (2.6, -13.0, 1.7), "to": (1.4, -2.0, 2.2), "lens": 34, "zoom": 1.012},
    ], end, fps)
    kit.glow()


def world(kit):
    w = kit.bpy.data.worlds.new("night")
    kit.bpy.context.scene.world = w
    w.use_nodes = True
    sky = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs["Color"].default_value, sky.inputs["Strength"].default_value = kit.rgba("#0B2230"), 0.6
    kit.bpy.context.scene.view_settings.view_transform = "Standard"
    stars = kit.material("stars", WHITE, light=2.0)
    for k in range(70):                                  # the same sky in every run: places from a fixed sequence
        x, z = -16 + 32 * ((k * 0.618) % 1), 5 + 17 * ((k * 0.367) % 1)
        kit.solid("uv_sphere", f"star{k}", stars, (x, 24, z), (0.035,) * 3, segments=6, ring_count=4)


def sea(kit, fps, end):
    water = kit.material("water", SEA, rough=0.35)
    o = kit.solid("grid", "sea", water, (0, 5, 0), (30, 25, 1), x_subdivisions=90, y_subdivisions=75)
    for name, size, height in (("swell", 0.9, 0.16), ("ripple", 0.3, 0.05)):
        wave = o.modifiers.new(name, "WAVE")
        wave.height, wave.width, wave.narrowness, wave.speed = height, size, 1.6 / size, 0.06
        wave.time_offset = -400                          # the waves have been running for a while in the first frame
        wave.start_position_x, wave.start_position_y = (-0.7, 0.3) if name == "swell" else (0.5, -0.4)


def tower(kit, fps, end):
    stone, white = kit.material("stone", STONE, rough=0.9), kit.material("white", WHITE, rough=0.7)
    band, dark = kit.material("band", TEAL, rough=0.6), kit.material("dark", NIGHT, rough=0.5)
    core = kit.material("core", LIGHT, light=9.0)
    for k, (x, y, s) in enumerate(((0, 0, 1.7), (1.3, -0.5, 0.9), (-1.4, -0.3, 1.0), (0.5, -1.2, 0.7))):
        kit.solid("ico_sphere", f"rock{k}", stone, (x, y, 0), (s, s, 0.55 * s), subdivisions=2)
    for k in range(5):                                   # five rings, each a little narrower
        r0, r1 = 0.85 - 0.07 * k, 0.85 - 0.07 * (k + 1)
        kit.solid("cone", f"ring{k}", white if k % 2 == 0 else band, (0, 0, 0.9 + 0.8 * k), vertices=96, radius1=r0, radius2=r1, depth=0.8)
    kit.solid("cylinder", "gallery", dark, (0, 0, 4.55), (0.72, 0.72, 0.06), vertices=48)
    kit.solid("cylinder", "lamp_core", core, (0, 0, 4.98), (0.2, 0.2, 0.26), vertices=32)
    for k in range(8):
        a = math.pi * k / 4 + 0.2
        kit.solid("cylinder", f"post{k}", dark, (0.45 * math.cos(a), 0.45 * math.sin(a), 4.98), (0.025, 0.025, 0.4), vertices=8)
    kit.solid("cone", "roof", band, (0, 0, 5.62), vertices=48, radius1=0.6, radius2=0.04, depth=0.5)
    kit.solid("cube", "board", dark, (0, -1.75, 0.95), (0.95, 0.05, 0.26), bevel=0.02)
    kit.sign("HARBOUR 7", "harbour_sign", kit.material("ink", WHITE, light=0.7), (0, -1.82, 0.95), 0.3)
    head = kit.empty("lamp_head", (0, 0, 4.98))
    beam = kit.haze("beam", LIGHT, 0.14, 1.2)
    for side in (90, -90):                               # two beams; a cone's tip is at its local z = +1, there the light is strong
        kit.solid("cone", f"beam{side}", beam, (6.2 * (1 if side < 0 else -1), 0, 0), turn=(0, side, 0), parent=head,
                  vertices=48, radius1=1.5, radius2=0.12, depth=12, end_fill_type="NOTHING")
    for t in (0.0, end):
        head.rotation_euler = (0, 0, math.pi * 2 * t / TURN_S / 2)     # two beams, so half a turn brings the next one round
        head.keyframe_insert("rotation_euler", frame=t * fps + 1)
    kit.interpolate(head, "LINEAR")


def boat(kit, fps, end):
    hull, white = kit.material("hull", TEAL, rough=0.5), kit.material("cabin", WHITE, rough=0.6)
    seen = kit.material("seen", "#FF8A5C", light=8.0)    # the one accent of the film
    b = kit.empty("boat", (9, -3.2, 0.2))
    kit.solid("cube", "hull", hull, size=(0.62, 0.24, 0.15), parent=b, bevel=0.08)
    kit.solid("cube", "cabin", white, (-0.12, 0, 0.27), (0.2, 0.15, 0.14), parent=b, bevel=0.03)
    kit.solid("cylinder", "mast", white, (0.2, 0, 0.5), (0.02, 0.02, 0.38), parent=b, vertices=8)
    light = kit.solid("uv_sphere", "boat_light", seen, (0.2, 0, 0.93), (0.07,) * 3, parent=b, segments=16, ring_count=8)
    for frame in range(1, round(end * fps) + 1):
        t = (frame - 1) / fps
        way = kit.ease((t - 9.5) / 5.5)
        b.location = (9 - 6.7 * way, -3.2, 0.2 + 0.05 * math.sin(2.1 * t))
        b.rotation_euler = (0.05 * math.sin(1.7 * t), 0.04 * math.sin(2.3 * t), math.pi)
        b.keyframe_insert("location", frame=frame)
        b.keyframe_insert("rotation_euler", frame=frame)
    for frame, on in ((1, False), (round(SEEN_AT * fps) + 1, True)):
        light.hide_render = not on
        light.keyframe_insert("hide_render", frame=frame)
