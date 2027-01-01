"""Render pasangan sebelum/selepas. python shots.py OUTDIR SCALE SAMPLES nama..."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene
# urutan efek dalam video; setiap satu bertimbun atas yang sebelumnya
JOBS = {"wide0": ("wide", []), "wide1": ("wide", scene.FX)}
for i, e in enumerate(scene.FX):
    JOBS[f"{e}0"] = (e, scene.FX[:i])
    JOBS[f"{e}1"] = (e, scene.FX[:i + 1])
ANIM = {"volume": (54, (0.0, 0.25, 0.62, 0.95)), "wide": (75, (0.0, 0.33, 0.24, 0.80))}


def anim(out, cam):
    import bpy
    n, border = ANIM[cam]
    d = os.path.join(out, "anim_" + cam)
    os.makedirs(d, exist_ok=True)
    scene.build(scene.FX if cam == "wide" else scene.FX[:-1])
    mp = next(m.node_tree.nodes["GERAK"] for m in bpy.data.materials
              if m.node_tree and "GERAK" in m.node_tree.nodes)
    for i in range(n):
        p = os.path.join(d, f"{i:03d}.png")
        if os.path.exists(p):
            continue
        t = time.time()
        mp.inputs["Location"].default_value = (0.75 * i / 15, 0, -0.35 * i / 15)
        scene.render(p, cam, 0.3, 12, border)
        print("FRAME", cam, i, round(time.time() - t, 1), flush=True)


if __name__ == "__main__":
    out, scale, smp = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
    for n in sys.argv[4:]:
        p = os.path.join(out, n + ".png")
        if os.path.exists(p):
            continue
        t = time.time()
        if n.startswith("anim_"):            # asap bergerak: 15 fps, kawasan asap sahaja
            anim(out, n[5:])
            continue
        cam, on = JOBS[n]
        scene.build(on)
        scene.render(p, cam, scale, smp)
        print("JOB", n, round(time.time() - t, 1), flush=True)
