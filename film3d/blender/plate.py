"""Render the 3D plate of a film, or only measure where its signs stand.

blender -b --factory-startup --python-exit-code 1 -P plate.py -- --set <set.py> --script <script.json> --fps 24 --size 540x960
        --engine cycles --samples 16 (--out <folder>/f_#### [--range A B] | --signs <signs.json> --names a,b)

The set file defines build(kit, fps, end): it builds the set, its movement and the camera on the written clock.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

bpy = importlib.import_module("bpy")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit


def engine(scene, name: str, samples: int) -> None:
    if name == "cycles":                           # works on every computer, on the processor
        scene.render.engine = "CYCLES"
        scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "CPU", samples, True
        scene.cycles.max_bounces = 4
        return
    known = {i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in known else "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples


def sign_boxes(scene, names: list[str]) -> dict:
    """where every named sign stands in every frame, in pixels of a 1080x1920 page. No render"""
    view = importlib.import_module("bpy_extras.object_utils").world_to_camera_view
    lost = [n for n in names if n not in bpy.data.objects]
    if lost:
        raise SystemExit(f"plate: the set has no object named {', '.join(lost)} (film.json, signs)")
    all_frames = []
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        boxes = []
        for name in names:
            o = bpy.data.objects[name]
            corners = [view(scene, scene.camera, o.matrix_world @ kit.Vector(c)) for c in o.bound_box]
            if o.hide_render or min(c.z for c in corners) <= 0:
                continue
            xs, ys = [c.x * 1080 for c in corners], [(1 - c.y) * 1920 for c in corners]
            x0, y0, x1, y1 = max(0, min(xs)), max(0, min(ys)), min(1080, max(xs)), min(1920, max(ys))
            if x1 > x0 and y1 > y0:
                boxes.append([name, round(x0), round(y0), round(x1), round(y1)])
        all_frames.append(boxes)
    return {"fps": scene.render.fps, "names": names, "frames": all_frames}


def main() -> None:
    p = argparse.ArgumentParser()
    for name in ("--set", "--script"):
        p.add_argument(name, required=True, type=lambda s: Path(s).resolve())
    p.add_argument("--fps", type=int, required=True)
    p.add_argument("--size", required=True)
    p.add_argument("--engine", choices=("cycles", "eevee"), default="cycles")
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--out")
    p.add_argument("--range", nargs=2, type=int)
    p.add_argument("--signs", type=Path)
    p.add_argument("--names", default="")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    end = json.loads(a.script.read_text(encoding="utf-8"))["end"]
    scene.render.fps = a.fps
    scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in a.size.split("x"))
    scene.frame_start, scene.frame_end = 1, round(end * a.fps)
    spec = importlib.util.spec_from_file_location("film_set", a.set)
    if spec is None or spec.loader is None:
        raise SystemExit(f"plate: cannot load {a.set}")
    film_set = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(film_set)
    film_set.build(kit, a.fps, end)
    if scene.camera is None:
        raise SystemExit(f"plate: {a.set.name} makes no camera (kit.camera)")
    if a.signs:
        a.signs.write_text(json.dumps(sign_boxes(scene, [n for n in a.names.split(",") if n])), encoding="utf-8")
        return
    engine(scene, a.engine, a.samples)
    if a.range:
        scene.frame_start, scene.frame_end = a.range
    scene.render.use_overwrite, scene.render.use_placeholder = False, False   # frames already there stay: a stopped render goes on
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(Path(a.out).resolve())
    bpy.ops.render.render(animation=True)


main()
