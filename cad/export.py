"""Експорт: STEP збірки, STL друкованих деталей, GLB для веб-переглядача."""
import os, sys, json
import cadquery as cq
sys.path.insert(0, os.path.dirname(__file__))
import model
from render import MAT

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/rfd/out/cad"
os.makedirs(f"{OUT}/stl", exist_ok=True)
parts = model.build()

assy = cq.Assembly(name="RF_Doctor")
for p in parts:
    col, *_ = MAT[p["color"]]
    op = MAT[p["color"]][3]
    assy.add(p["shape"], name=p["name"], color=cq.Color(*col, op))
assy.save(f"{OUT}/rf_doctor_assembly.step")
print("step ok")

printable = {
    "bottom_shell": "bottom_shell", "top_shell": "top_shell", "knob": "encoder_knob",
    "button0": "button_cap", "light_pipe": "light_pipe", "bumper_FL": "bumper_front_left",
    "bumper_FR": "bumper_front_right", "bumper_RL": "bumper_rear_left", "bumper_RR": "bumper_rear_right",
    "label_inlays": "label_inlays_white",
}
for p in parts:
    if p["name"] in printable:
        cq.exporters.export(p["shape"], f"{OUT}/stl/{printable[p['name']]}.stl", tolerance=0.02, angularTolerance=0.1)
print("stl ok")

# GLB для веб-переглядача: окремі меші по групах + метадані рознесення
try:
    import trimesh, numpy as np
    scene = trimesh.Scene()
    meta = []
    for p in parts:
        vs, ts = [], []
        off = 0
        for v in p["shape"].vals():
            a, b = v.tessellate(0.08, 0.3)
            vs += [(q.x, q.y, q.z) for q in a]
            ts += [(i + off, j + off, k + off) for i, j, k in b]
            off += len(a)
        if not ts:
            continue
        m = trimesh.Trimesh(vertices=np.array(vs), faces=np.array(ts), process=False)
        col, spec, sp, op = MAT[p["color"]]
        m.visual = trimesh.visual.ColorVisuals(m, face_colors=[int(c * 255) for c in col] + [int(op * 255)])
        scene.add_geometry(m, node_name=p["name"], geom_name=p["name"])
        meta.append(dict(name=p["name"], group=p["group"], explode=list(p["explode"]), color=p["color"]))
    scene.export(f"{OUT}/rf_doctor.glb")
    json.dump(meta, open(f"{OUT}/rf_doctor_parts.json", "w"), ensure_ascii=False)
    print("glb ok", os.path.getsize(f"{OUT}/rf_doctor.glb"))
except Exception as e:
    print("glb failed", e)
