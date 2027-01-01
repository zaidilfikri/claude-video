"""Scene Blender: motor C70 lama Pak Samad, motor sahaja.

Setiap "efek" ialah satu suis. Scene dibina semula dari kosong untuk setiap
kombinasi suis, jadi gambar sebelum dan selepas datang dari bentuk yang sama.

Guna:  python scene.py OUT.png --cam wide --on key,noise,bump --scale 0.5
"""
import argparse
import math
import random
import sys
import time

import bpy
from mathutils import Vector

FX = ["key", "noise", "bump", "scatter", "rough", "practical", "volume", "dof"]

# nama: (kedudukan kamera, titik pandang, lens mm, f-stop)
CAMS = {
    "wide":      ((2.55, -3.05, 1.35), (-0.02, 0.0, 0.66), 42, 0.35),
    "key":       ((2.0, -2.9, 1.15), (-0.02, 0.0, 0.60), 42, 0.5),
    "noise":     ((1.45, -1.85, 1.10), (0.06, 0.0, 0.62), 50, 0.8),
    "bump":      ((1.75, -1.75, 0.62), (0.50, -0.10, 0.20), 48, 0.8),
    "scatter":   ((2.1, -3.2, 0.72), (0.15, -0.1, 0.48), 42, 0.8),
    "rough":     ((-1.35, -1.75, 0.72), (-0.42, 0.0, 0.42), 50, 0.8),
    "practical": ((2.75, -2.35, 1.05), (0.12, 0.0, 0.66), 42, 0.5),
    "volume":    ((-2.5, -2.4, 1.0), (-0.82, 0.0, 0.70), 40, 0.8),
    "dof":       ((2.35, -2.5, 1.05), (0.02, 0.0, 0.66), 46, 0.25),
}

ON = set()
MATS = {}
RNG = random.Random(70)


# ---------------------------------------------------------------- material
def mat(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0, coat=0.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    MATS[name] = m
    return m


def _noise(nt, scale, detail=6, rough=0.6):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
    nt.nodes.remove(tc)
    return n.outputs[0]


def _ramp(nt, fac, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position, e[0].color = stops[0][0], (*stops[0][1], 1)
    e[1].position, e[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        x = e.new(p)
        x.color = (*c, 1)
    nt.links.new(fac, r.inputs["Fac"])
    return r.outputs["Color"]


def vary(m, scale, stops):
    """Procedural noise -> Base Color."""
    if "noise" in ON:
        nt = m.node_tree
        nt.links.new(_ramp(nt, _noise(nt, scale), stops),
                     nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def bumpy(m, scale, strength, dist=0.02):
    """Noise -> Bump -> Normal."""
    if "bump" in ON:
        nt = m.node_tree
        b = nt.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = dist
        nt.links.new(_noise(nt, scale, 10, 0.65), b.inputs["Height"])
        nt.links.new(b.outputs["Normal"],
                     nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def smudge(m, scale, lo, hi):
    """Noise -> Roughness."""
    if "rough" in ON:
        nt = m.node_tree
        c = _ramp(nt, _noise(nt, scale, 8), [(0.42, (lo,) * 3), (0.66, (hi,) * 3)])
        nt.links.new(c, nt.nodes["Principled BSDF"].inputs["Roughness"])
    return m


def materials():
    shiny = "rough" in ON
    blue = (0.035, 0.17, 0.36)
    rust = (0.20, 0.055, 0.016)
    mat("paint", blue, 0.45)
    vary(MATS["paint"], 9, [(0.36, (0.02, 0.10, 0.25)), (0.52, (0.05, 0.22, 0.42)),
                            (0.60, (0.10, 0.30, 0.46)), (0.635, rust), (0.72, (0.10, 0.028, 0.01))])
    smudge(MATS["paint"], 7, 0.16, 0.7)
    mat("cream", (0.78, 0.72, 0.58), 0.45)
    vary(MATS["cream"], 6, [(0.38, (0.80, 0.74, 0.58)), (0.56, (0.66, 0.55, 0.36)),
                            (0.66, (0.42, 0.28, 0.14)), (0.74, rust)])
    smudge(MATS["cream"], 6, 0.2, 0.65)
    mat("chrome", (0.62, 0.62, 0.62), 0.55, 1.0 if shiny else 0.35)
    vary(MATS["chrome"], 13, [(0.40, (0.72, 0.72, 0.73)), (0.60, (0.55, 0.52, 0.48)),
                              (0.68, (0.26, 0.11, 0.045))])
    smudge(MATS["chrome"], 10, 0.05, 0.5)
    mat("alloy", (0.32, 0.32, 0.33), 0.55, 0.5)
    vary(MATS["alloy"], 16, [(0.35, (0.36, 0.36, 0.36)), (0.7, (0.13, 0.10, 0.07))])
    smudge(MATS["alloy"], 14, 0.25, 0.7)
    mat("rubber", (0.018, 0.018, 0.02), 0.85)
    bumpy(mat("seat", (0.03, 0.022, 0.02), 0.5), 60, 0.5, 0.006)
    smudge(MATS["seat"], 9, 0.25, 0.6)
    mat("black", (0.015, 0.015, 0.016), 0.5)
    mat("white", (0.8, 0.8, 0.78), 0.7)
    mat("red", (0.5, 0.015, 0.012), 0.3)
    mat("amber", (0.8, 0.26, 0.02), 0.3)

    earth = mat("earth", (0.27, 0.165, 0.09), 0.95)
    vary(earth, 1.9, [(0.3, (0.15, 0.085, 0.042)), (0.5, (0.27, 0.16, 0.085)),
                      (0.7, (0.38, 0.25, 0.14))])
    bumpy(earth, 7, 1.0, 0.09)
    turf = mat("turf", (0.15, 0.25, 0.06), 0.95)
    vary(turf, 2.2, [(0.3, (0.07, 0.12, 0.025)), (0.7, (0.17, 0.22, 0.06))])
    bumpy(turf, 9, 1.0, 0.06)

    z = mat("zinc", (0.42, 0.43, 0.44), 0.55, 0.3)
    vary(z, 2.2, [(0.4, (0.44, 0.45, 0.46)), (0.56, (0.32, 0.25, 0.2)), (0.66, (0.24, 0.085, 0.03))])
    mat("leaf", (0.055, 0.16, 0.03), 0.55)
    mat("leaf2", (0.09, 0.21, 0.035), 0.55)
    mat("g0", (0.10, 0.24, 0.03), 0.6)
    mat("g1", (0.16, 0.30, 0.045), 0.6)
    mat("g2", (0.25, 0.29, 0.07), 0.6)

    mat("rattan", (0.46, 0.27, 0.10), 0.7)
    mat("coco", (0.13, 0.26, 0.045), 0.5)
    lit = "practical" in ON
    mat("lens", (0.75, 0.75, 0.7), 0.15, emit=(1, 0.80, 0.48) if lit else None, strength=7)
    mat("tail", (0.5, 0.012, 0.01), 0.25, emit=(1, 0.03, 0.015) if lit else None, strength=1.6)


# ---------------------------------------------------------------- bentuk
def link(o, m=None, smooth=True):
    if o.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(o)
    if m:
        o.data.materials.append(MATS[m])
    if smooth and o.type == "MESH":
        for p in o.data.polygons:
            p.use_smooth = True
    return o


def mesh(name, verts, faces, m, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    return link(bpy.data.objects.new(name, me), m, smooth)


def bevel(o, w, seg=3):
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.limit_method = w, seg, "ANGLE"
    return o


def box(c, s, m, rot=(0, 0, 0), bev=0.0):
    x, y, z = (d / 2 for d in s)
    v = [(a * x, b * y, d * z) for a in (-1, 1) for b in (-1, 1) for d in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh("box", v, f, m, False)
    o.location, o.rotation_euler = c, rot
    return bevel(o, bev) if bev else o


def ball(c, r, m, seg=32):
    r = (r, r, r) if isinstance(r, (int, float)) else r
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=c)
    o = bpy.context.object
    o.scale = r
    return link(o, m)


def tube(pts, r, m, cyclic=False, smooth=True, radii=None):
    cu = bpy.data.curves.new("tube", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = r, 5, 10
    cu.use_fill_caps = True
    if smooth:
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(len(pts) - 1)
        for i, (bp, p) in enumerate(zip(sp.bezier_points, pts)):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
            bp.radius = radii[i] if radii else 1
    else:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for i, (bp, p) in enumerate(zip(sp.points, pts)):
            bp.co = (*p, 1)
            bp.radius = radii[i] if radii else 1
    sp.use_cyclic_u = cyclic
    return link(bpy.data.objects.new("tube", cu), m)


def rod(a, b, r, m, r2=None):
    return tube([a, b], r, m, smooth=False, radii=[1, (r2 or r) / r])


def lathe(c, axis, prof, m, seg=40):
    """Putar profil [(jarak sepanjang paksi, jejari)] keliling paksi."""
    q = Vector(axis).to_track_quat("Z", "Y")
    v, f = [], []
    for h, r in prof:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            v.append(tuple(q @ Vector((r * math.cos(a), r * math.sin(a), h)) + Vector(c)))
    for i in range(len(prof) - 1):
        for k in range(seg):
            n = (k + 1) % seg
            f.append((i * seg + k, i * seg + n, (i + 1) * seg + n, (i + 1) * seg + k))
    return mesh("lathe", v, f, m)


def torus(c, R, r, m, axis="Y"):
    rot = (math.pi / 2, 0, 0) if axis == "Y" else (0, 0, 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=72,
                                     minor_segments=16, location=c, rotation=rot)
    return link(bpy.context.object, m)


def slab(poly, width, m, bev, sub=2, y=0.0):
    """Tarik poligon XZ jadi badan setebal `width`, tepi dibulatkan."""
    n = len(poly)
    v = [(x, y - width / 2, z) for x, z in poly] + [(x, y + width / 2, z) for x, z in poly]
    f = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    f += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    o = mesh("slab", v, f, m)
    bevel(o, bev, 5)
    return o


def spline(pts, n=10):
    """Catmull-Rom tertutup untuk poligon yang licin."""
    out, k = [], len(pts)
    for i in range(k):
        p0, p1, p2, p3 = (Vector(pts[(i + j) % k]) for j in (-1, 0, 1, 2))
        for s in range(n):
            t = s / n
            out.append(tuple(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                    + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)))
    return out


def fender(c, R, a0, a1, w, m, drop=0.035):
    nu, nv = 40, 10
    v, f = [], []
    for i in range(nu + 1):
        a = math.radians(a0 + (a1 - a0) * i / nu)
        for j in range(nv + 1):
            t = 2 * j / nv - 1
            r = R - drop * abs(t) ** 3
            v.append((c[0] + r * math.cos(a), c[1] + t * w / 2, c[2] + r * math.sin(a)))
    for i in range(nu):
        for j in range(nv):
            k = i * (nv + 1) + j
            f.append((k, k + 1, k + nv + 2, k + nv + 1))
    o = mesh("fender", v, f, m)
    s = o.modifiers.new("s", "SOLIDIFY")
    s.thickness = 0.006
    return o


def text(body, c, rot, size, m, extrude=0.002):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude = body, size, extrude
    cu.align_x = cu.align_y = "CENTER"
    o = bpy.data.objects.new("t", cu)
    o.location, o.rotation_euler = c, rot
    return link(o, m)


# ---------------------------------------------------------------- motor
def wheel(x):
    z, R = 0.285, 0.285
    torus((x, 0, z), R - 0.033, 0.033, "rubber")
    for k in range(56):                                     # bunga tayar
        a = 2 * math.pi * k / 56
        o = box((x + (R - 0.001) * math.cos(a), 0, z + (R - 0.001) * math.sin(a)),
                (0.005, 0.046, 0.011), "rubber", rot=(0, -a, 0))
    torus((x, 0, z), R - 0.068, 0.013, "chrome")
    lathe((x, -0.055, z), (0, 1, 0), [(0, 0), (0, 0.045), (0.012, 0.062), (0.03, 0.062),
          (0.035, 0.035), (0.075, 0.035), (0.08, 0.062), (0.098, 0.062), (0.11, 0.045), (0.11, 0)], "alloy")
    for k in range(32):
        a = 2 * math.pi * k / 32
        s = 1 if k % 2 else -1
        b = a + 0.32 * (1 if k % 4 < 2 else -1)
        rod((x + 0.058 * math.cos(b), s * 0.034, z + 0.058 * math.sin(b)),
            (x + (R - 0.07) * math.cos(a), s * 0.005, z + (R - 0.07) * math.sin(a)), 0.0017, "chrome")
    rod((x, -0.11, z), (x, 0.11, z), 0.009, "chrome")


def motor():
    F, B = 0.60, -0.59
    wheel(F)
    wheel(B)
    # badan besi tekan: leher, lengkung step-through, badan bawah seat, ekor
    body = spline([(0.335, 0.86), (0.265, 0.86), (0.16, 0.62), (0.05, 0.515), (-0.03, 0.56),
                   (-0.07, 0.67), (-0.20, 0.715), (-0.45, 0.70), (-0.60, 0.655), (-0.52, 0.60),
                   (-0.33, 0.56), (-0.24, 0.44), (-0.17, 0.36), (-0.02, 0.37), (0.13, 0.43), (0.25, 0.60)], 7)
    slab(body, 0.15, "paint", 0.035)
    # kotak bateri dan penapis, kiri kanan
    for s in (-1, 1):
        slab(spline([(-0.10, 0.62), (-0.10, 0.44), (-0.20, 0.40), (-0.31, 0.47), (-0.33, 0.61), (-0.2, 0.645)], 6),
             0.035, "cream", 0.012, y=s * 0.088)
        text("C70", (-0.205, s * 0.108, 0.535), (math.pi / 2, 0, 0 if s < 0 else math.pi), 0.07, "red")
    fender((B, 0, 0.285), 0.335, 20, 168, 0.145, "paint")
    fender((F, 0, 0.285), 0.325, 20, 172, 0.115, "paint")

    # leg shield krim
    nu, nv = 24, 24
    v, f = [], []
    for j in range(nv + 1):
        t = j / nv
        z = 0.845 - 0.575 * t
        hw = 0.075 + 0.19 * math.sin(min(1, t * 1.55) * math.pi / 2) ** 1.3 - 0.05 * max(0, t - 0.72) / 0.28
        xc = 0.352 - 0.085 * t
        for i in range(nu + 1):
            u = 2 * i / nu - 1
            v.append((xc - 0.13 * abs(u) ** 2.4 * min(1, t * 2), u * hw, z + 0.03 * abs(u) ** 3 * (t > 0.8) * (t - 0.8) * 5))
    for j in range(nv):
        for i in range(nu):
            k = j * (nu + 1) + i
            f.append((k, k + 1, k + nu + 2, k + nu + 1))
    o = mesh("shield", v, f, "cream")
    o.modifiers.new("s", "SOLIDIFY").thickness = 0.008
    rim = [v[j * (nu + 1)] for j in range(0, nv + 1, 2)] + [v[nv * (nu + 1) + i] for i in range(0, nu + 1, 3)] \
        + [v[j * (nu + 1) + nu] for j in range(nv, -1, -2)]
    tube(rim, 0.006, "chrome")
    text("PAK SAMAD", (0.345, 0, 0.60), (math.pi / 2, 0, math.pi / 2), 0.0001, "red")

    # fork hadapan, leading link
    for s in (-1, 1):
        y = s * 0.072
        tube([(0.335, y, 0.84), (0.44, y, 0.60), (0.515, y, 0.41), (0.525, y, 0.27)], 0.026, "paint",
             radii=[1.0, 1.05, 0.95, 0.7])
        rod((0.515, y * 1.15, 0.255), (F, y * 1.15, 0.285), 0.013, "chrome")
    slab([(0.30, 0.80), (0.30, 0.92), (0.38, 0.92), (0.40, 0.80)], 0.12, "paint", 0.03)

    # hendal dan kepala lampu
    ball((0.335, 0, 0.965), (0.115, 0.088, 0.072), "paint")
    lathe((0.40, 0, 0.955), (1, 0, -0.06), [(-0.02, 0.07), (0.03, 0.079), (0.048, 0.08), (0.052, 0.072)], "chrome")
    lathe((0.40, 0, 0.955), (1, 0, -0.06), [(0.046, 0.072), (0.06, 0.055), (0.068, 0.03), (0.07, 0.0)], "lens")
    lathe((0.315, 0, 1.022), (-0.35, 0, 1), [(0, 0.052), (0.014, 0.05), (0.016, 0.0)], "black")
    for s in (-1, 1):
        tube([(0.33, s * 0.05, 0.985), (0.30, s * 0.17, 1.02), (0.23, s * 0.30, 1.0)], 0.022, "paint",
             radii=[1.5, 0.9, 0.55])
        rod((0.235, s * 0.285, 1.001), (0.185, s * 0.385, 0.988), 0.0175, "rubber")
        tube([(0.285, s * 0.20, 1.01), (0.30, s * 0.28, 0.995), (0.255, s * 0.37, 0.985)], 0.0055, "chrome")
        tube([(0.275, s * 0.215, 1.02), (0.285, s * 0.25, 1.12), (0.27, s * 0.29, 1.19)], 0.0055, "chrome")
        lathe((0.268, s * 0.295, 1.225), (-1, 0, 0.05), [(-0.022, 0.0), (-0.016, 0.03), (0, 0.05), (0.006, 0.05), (0.007, 0)], "chrome")
        lathe((0.345, s * 0.10, 0.90), (1, s * 0.35, 0), [(0, 0.02), (0.03, 0.027), (0.045, 0.022), (0.052, 0)], "amber")
        lathe((-0.72, s * 0.10, 0.60), (-1, s * 0.35, 0), [(0, 0.02), (0.03, 0.027), (0.045, 0.022), (0.052, 0)], "amber")

    # seat, rak dan raga
    slab(spline([(0.0, 0.725), (-0.03, 0.775), (-0.16, 0.775), (-0.27, 0.80), (-0.42, 0.805), (-0.475, 0.77),
                 (-0.44, 0.715), (-0.2, 0.712)], 6), 0.225, "seat", 0.045)
    tube([(0.0, -0.113, 0.728), (-0.2, -0.116, 0.722), (-0.45, -0.113, 0.735)], 0.005, "chrome")
    tube([(0.0, 0.113, 0.728), (-0.2, 0.116, 0.722), (-0.45, 0.113, 0.735)], 0.005, "chrome")
    for s in (-1, 1):
        tube([(-0.44, s * 0.10, 0.70), (-0.52, s * 0.105, 0.745), (-0.80, s * 0.105, 0.745)], 0.008, "chrome")
        rod((-0.72, s * 0.105, 0.745), (-0.60, s * 0.11, 0.47), 0.007, "chrome")
    for x in (-0.54, -0.61, -0.68, -0.75, -0.80):
        rod((x, -0.105, 0.745), (x, 0.105, 0.745), 0.006, "chrome")
    for k in range(9):
        r = 0.115 + 0.0045 * k
        tube([((-0.665) + r * 1.1 * math.cos(a), r * math.sin(a), 0.765 + 0.022 * k)
              for a in [2 * math.pi * q / 20 for q in range(20)]], 0.011, "rattan", cyclic=True)
    for k in range(20):
        a = 2 * math.pi * k / 20
        rod((-0.665 + 0.125 * math.cos(a), 0.113 * math.sin(a), 0.755),
            (-0.665 + 0.172 * math.cos(a), 0.156 * math.sin(a), 0.955), 0.005, "rattan")
    for c in ((-0.60, -0.05, 0.94), (-0.72, -0.045, 0.945), (-0.67, 0.07, 0.94)):
        ball(c, (0.078, 0.074, 0.082), "coco")

    # lampu belakang dan nombor plat
    box((-0.835, 0, 0.60), (0.05, 0.085, 0.065), "tail", bev=0.015)
    box((-0.875, 0, 0.50), (0.008, 0.19, 0.115), "black", rot=(0, 0.2, 0), bev=0.003)
    text("SAMAD\n70", (-0.8804, 0, 0.516), (math.pi / 2 - 0.2, 0, -math.pi / 2), 0.046, "white")

    # enjin baring
    slab(spline([(0.06, 0.40), (0.09, 0.30), (0.02, 0.215), (-0.14, 0.205), (-0.22, 0.28), (-0.17, 0.38)], 6),
         0.20, "alloy", 0.03)
    for s in (-1, 1):
        lathe((-0.09, s * 0.095, 0.295), (0, s, 0), [(0, 0.085), (0.022, 0.082), (0.032, 0.06), (0.034, 0)], "alloy")
    for k in range(8):
        box((0.095 + 0.017 * k, 0, 0.335), (0.006, 0.145, 0.13), "alloy", bev=0.002)
    box((0.15, 0, 0.335), (0.13, 0.10, 0.09), "alloy", bev=0.01)
    box((0.245, 0, 0.335), (0.05, 0.12, 0.11), "alloy", bev=0.02)

    # ekzos krom sebelah kanan (-Y)
    tube([(0.235, -0.02, 0.285), (0.225, -0.07, 0.20), (0.10, -0.125, 0.165), (-0.15, -0.145, 0.175),
          (-0.32, -0.15, 0.20)], 0.0155, "chrome")
    lathe((-0.30, -0.152, 0.197), (-1, -0.01, 0.10), [(0, 0.015), (0.05, 0.036), (0.12, 0.043), (0.40, 0.045),
          (0.47, 0.036), (0.475, 0.016), (0.52, 0.014), (0.52, 0.009), (0.46, 0.009)], "chrome")
    # pelindung rantai (+Y)
    slab(spline([(-0.05, 0.345), (-0.05, 0.245), (-0.58, 0.215), (-0.66, 0.285), (-0.58, 0.355)], 6), 0.045,
         "cream", 0.012, y=0.10)
    for s in (-1, 1):
        y = s * 0.118
        rod((-0.20, y * 0.8, 0.30), (B, y * 0.8, 0.285), 0.015, "paint")
        rod((B, y, 0.30), (-0.515, y, 0.50), 0.018, "chrome")
        rod((-0.53, y, 0.455), (-0.475, y, 0.635), 0.024, "paint")
        rod((-0.06, 0, 0.20), (-0.06, s * 0.25, 0.205), 0.008, "chrome")
        rod((-0.06, s * 0.15, 0.204), (-0.06, s * 0.255, 0.206), 0.018, "rubber")
        rod((-0.12, s * 0.06, 0.21), (-0.20, s * 0.13, 0.012), 0.011, "black")     # tongkat dua
    tube([(-0.02, -0.11, 0.25), (0.02, -0.16, 0.19), (0.07, -0.18, 0.185)], 0.008, "chrome")


# ---------------------------------------------------------------- laman
def bush(c, rad, n, m, seed, leaf=0.16):
    r = random.Random(seed)
    v, f = [], []
    for _ in range(n):
        d = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
        p = Vector(c) + Vector((d.x * rad[0], d.y * rad[1], d.z * rad[2])) * r.uniform(0.72, 1.05)
        a = (d + Vector((r.uniform(-.8, .8), r.uniform(-.8, .8), r.uniform(-.8, .8)))).normalized()
        u = a.orthogonal().normalized()
        w = a.cross(u)
        th = r.uniform(0, 6.28)
        u, w = u * math.cos(th) + w * math.sin(th), w * math.cos(th) - u * math.sin(th)
        s = leaf * r.uniform(0.6, 1.25)
        b = len(v)
        v += [tuple(p - u * s), tuple(p + w * s * 0.42), tuple(p + u * s), tuple(p - w * s * 0.42)]
        f.append((b, b + 1, b + 2, b + 3))
    mesh("bush", v, f, m, False)


def path(x, y):
    """1 di atas laman tanah, 0 di atas rumput."""
    d = math.hypot((x - 0.1) / 1.45, (y - 0.05) / 0.85)
    return max(0.0, min(1.0, (1.0 + 0.10 * math.sin(x * 5.1) * math.sin(y * 4.3 + 1) - d) * 5))


def height(x, y):
    return -0.035 * path(x, y) + 0.02 * math.sin(x * 1.3 + 0.5) * math.sin(y * 1.1)\
        * (1 - path(x, y))


def tanah():
    n, S = 220, 7.0
    v = [(-S + 2 * S * i / n, -5 + 12 * j / n, 0) for j in range(n + 1) for i in range(n + 1)]
    v = [(x, y, height(x, y) + 0.033) for x, y, _ in v]
    f, mi = [], []
    for j in range(n):
        for i in range(n):
            q = j * (n + 1) + i
            f.append((q, q + 1, q + n + 2, q + n + 1))
            mi.append(0 if path(*v[q][:2]) > 0.5 else 1)
    o = mesh("ground", v, f, "earth")
    o.data.materials.append(MATS["turf"])
    for p, k in zip(o.data.polygons, mi):
        p.material_index = k
    r = random.Random(4)
    for _ in range(42):                                       # batu kecil
        x, y = r.uniform(-1.6, 1.9), r.uniform(-1.0, 1.4)
        s = r.uniform(0.012, 0.04)
        if path(x, y) > 0.8 and abs(y) > 0.16:
            ball((x, y, s * 0.3), (s, s * 0.8, s * 0.6), "zinc", 10)
    box((0, 0, -30), (400, 400, 0.1), "turf")


def rumput():
    clumps = []
    r = random.Random(11)
    for c in range(7):
        v, f = [], []
        for _ in range(34):
            a, rr = r.uniform(0, 6.28), 0.075 * math.sqrt(r.random())
            bx, by = rr * math.cos(a), rr * math.sin(a)
            h, ln, w = r.uniform(0.07, 0.19), r.uniform(0.02, 0.10), r.uniform(0.003, 0.0055)
            dx, dy = math.cos(a + r.uniform(-1, 1)), math.sin(a + r.uniform(-1, 1))
            b = len(v)
            for t in (0, 0.4, 0.75):
                px, py, pz = bx + dx * ln * t * t, by + dy * ln * t * t, h * t
                ww = w * (1 - t * 0.55)
                v += [(px - dy * ww, py + dx * ww, pz), (px + dy * ww, py - dx * ww, pz)]
            v.append((bx + dx * ln, by + dy * ln, h))
            f += [(b, b + 1, b + 3, b + 2), (b + 2, b + 3, b + 5, b + 4), (b + 4, b + 5, b + 6)]
        me = bpy.data.meshes.new(f"clump{c}")
        me.from_pydata(v, [], f)
        me.materials.append(MATS[f"g{(0, 0, 1, 1, 1, 0, 2)[c]}"])
        clumps.append(me)
    for _ in range(70):                                       # bunga kecil
        x, y = r.uniform(-3, 3.2), r.uniform(-3.2, 2)
        if path(x, y) < 0.05:
            z = r.uniform(0.13, 0.22)
            rod((x, y, 0), (x, y, z), 0.002, "g1")
            ball((x, y, z), 0.014, r.choice(["white", "amber", "white"]), 10)
    col = bpy.context.scene.collection
    n = 0
    while n < 15000:
        x, y = r.uniform(-4.2, 4.2), r.triangular(-4.2, 5.5, -1.2)
        n += 1
        p = path(x, y)
        if r.random() < p * 1.02 and r.random() > 0.012:
            continue
        o = bpy.data.objects.new("g", r.choice(clumps))
        s = r.uniform(0.6, 1.45) * (1.0 - 0.35 * p)
        o.location = (x, y, height(x, y) + 0.03)
        o.scale = (s, s, s * r.uniform(0.8, 1.25))
        o.rotation_euler = (0, 0, r.uniform(0, 6.28))
        col.objects.link(o)


# ---------------------------------------------------------------- cahaya
def area(loc, tgt, size, power, col):
    d = bpy.data.lights.new("a", "AREA")
    d.energy, d.size, d.color = power, size, col
    o = bpy.data.objects.new("a", d)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)


def point(loc, power, col, r=0.05):
    d = bpy.data.lights.new("p", "POINT")
    d.energy, d.color, d.shadow_soft_size = power, col, r
    o = bpy.data.objects.new("p", d)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)


def cahaya():
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    if "practical" in ON:
        stops, st = [(0.47, (0.03, 0.05, 0.10)), (0.53, (0.16, 0.13, 0.17)), (0.62, (0.03, 0.065, 0.16)),
                     (0.9, (0.008, 0.02, 0.07))], 1.5
    elif "key" in ON:
        stops, st = [(0.48, (0.35, 0.33, 0.28)), (0.52, (0.75, 0.80, 0.84)), (0.8, (0.30, 0.50, 0.80))], 0.55
    else:
        stops, st = [(0.4, (0.72, 0.73, 0.74)), (0.6, (0.78, 0.80, 0.82))], 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sx = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1
    nt.links.new(tc.outputs["Generated"], sx.inputs[0])
    nt.links.new(sx.outputs["Z"], mr.inputs["Value"])
    nt.links.new(_ramp(nt, mr.outputs[0], stops), bg.inputs["Color"])
    bg.inputs["Strength"].default_value = st

    if "practical" in ON:
        area((-3.2, -3.2, 3.6), (0, 0, 0.5), 2.0, 230, (0.55, 0.70, 1.0))      # cahaya bulan
        area((-0.8, 3.0, 2.6), (0, 0, 0.6), 1.2, 260, (1, 0.62, 0.32))       # cahaya tepi dari belakang
        area((3.4, -1.6, 1.9), (0.1, 0, 0.5), 0.9, 48, (1, 0.72, 0.42))     # cahaya hangat dari depan
        point((-0.95, 0, 0.58), 1.6, (1, 0.05, 0.02), 0.03)
        d = bpy.data.lights.new("s", "SPOT")
        d.energy, d.color, d.spot_size, d.spot_blend, d.shadow_soft_size = 420, (1, 0.82, 0.52), 0.85, 0.6, 0.04
        o = bpy.data.objects.new("s", d)
        o.location = (0.48, 0, 0.95)
        o.rotation_euler = Vector((1, -0.05, -0.30)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(o)
    elif "key" in ON:
        area((3.6, -2.6, 4.2), (0, 0.3, 0.5), 1.3, 620, (1, 0.90, 0.75))


def volume_box(c, s, build):
    o = box(c, s, "black")
    o.data.materials.clear()
    m = bpy.data.materials.new("vol")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.9, 0.9, 0.92, 1)
    pv.inputs["Anisotropy"].default_value = 0.25
    nt.links.new(pv.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    nt.links.new(build(nt), pv.inputs["Density"])
    o.data.materials.append(m)
    return o


def asap(t):
    """Asap ekzos (bergerak ikut masa t) dan pancaran lampu depan."""
    def M(nt, op, a, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, q in enumerate((a, b)):
            if q is None:
                continue
            if isinstance(q, (int, float)):
                n.inputs[i].default_value = q
            else:
                nt.links.new(q, n.inputs[i])
        return n.outputs[0]

    def pos(nt):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        s = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(g.outputs["Position"], s.inputs[0])
        return g, s.outputs

    def smoke(nt):
        g, (x, y, z) = pos(nt)
        # s: jarak dari hujung ekzos; asap naik melengkung ke atas
        s = M(nt, "SUBTRACT", -0.80, x)
        sc = M(nt, "MAXIMUM", s, 0.0)
        cz = M(nt, "ADD", 0.25, M(nt, "MULTIPLY", M(nt, "POWER", sc, 1.5), 0.95))
        rad = M(nt, "ADD", 0.035, M(nt, "MULTIPLY", sc, 0.42))
        dy = M(nt, "ADD", y, 0.155)
        dz = M(nt, "SUBTRACT", z, cz)
        d = M(nt, "SQRT", M(nt, "ADD", M(nt, "MULTIPLY", dy, dy), M(nt, "MULTIPLY", dz, dz)))
        fall = M(nt, "SUBTRACT", 1.0, M(nt, "DIVIDE", d, rad), True)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.name = "GERAK"
        mp.inputs["Location"].default_value = (0.75 * t, 0, -0.35 * t)
        nt.links.new(g.outputs["Position"], mp.inputs["Vector"])
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 6.5, 5
        n.inputs["Distortion"].default_value = 0.6
        nt.links.new(mp.outputs[0], n.inputs["Vector"])
        puff = M(nt, "MULTIPLY", M(nt, "SUBTRACT", n.outputs[0], 0.47, True), 7.0)
        fade = M(nt, "SUBTRACT", 1.0, M(nt, "DIVIDE", sc, 1.35), True)
        start = M(nt, "GREATER_THAN", s, 0.0)
        return M(nt, "MULTIPLY", M(nt, "MULTIPLY", M(nt, "MULTIPLY", fall, puff), M(nt, "MULTIPLY", fade, start)), 13.0)

    def beam(nt):
        g, (x, y, z) = pos(nt)
        s = M(nt, "SUBTRACT", x, 0.47)
        cz = M(nt, "SUBTRACT", 0.95, M(nt, "MULTIPLY", s, 0.16))
        rad = M(nt, "ADD", 0.07, M(nt, "MULTIPLY", s, 0.27))
        dz = M(nt, "SUBTRACT", z, cz)
        d = M(nt, "SQRT", M(nt, "ADD", M(nt, "MULTIPLY", y, y), M(nt, "MULTIPLY", dz, dz)))
        fall = M(nt, "SUBTRACT", 1.0, M(nt, "DIVIDE", d, rad), True)
        fade = M(nt, "SUBTRACT", 1.0, M(nt, "DIVIDE", s, 2.1), True)
        return M(nt, "MULTIPLY", M(nt, "MULTIPLY", fall, fade), 0.055)

    volume_box((-1.52, -0.155, 0.95), (1.44, 1.0, 1.9), smoke)
    volume_box((1.56, 0, 0.80), (2.16, 1.3, 1.30), beam)


# ---------------------------------------------------------------- render
def build(on, t=0.0):
    global RNG
    ON.clear()
    ON.update(on)
    MATS.clear()
    RNG = random.Random(70)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials()
    tanah()
    motor()
    for i, (c, r, n) in enumerate([((-3.6, 3.6, 1.3), (1.9, 1.1, 2.0), 13000), ((3.9, 3.8, 1.2), (1.8, 1.1, 1.9), 12000),
                                   ((0, 5.4, 1.8), (6.0, 1.2, 2.7), 30000), ((4.2, 0.4, 1.0), (0.9, 2.6, 1.7), 9000),
                                   ((-4.2, 0.2, 1.1), (0.9, 2.8, 1.9), 12000)]):
        bush(c, r, n, "leaf2" if i % 2 else "leaf", 20 + i, 0.10 if i < 3 else 0.075)
    if "scatter" in ON:
        rumput()
    if "volume" in ON:
        asap(t)
    cahaya()


def camera(name):
    loc, tgt, lens, fst = CAMS[name]
    c = bpy.data.cameras.new("c")
    c.lens, c.sensor_fit, c.sensor_height, c.sensor_width = lens, "VERTICAL", 36, 20.25
    o = bpy.data.objects.new("c", c)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    if "dof" in ON:
        c.dof.use_dof = True
        c.dof.focus_distance = (Vector((0.15, -0.05, 0.75)) - Vector(loc)).length
        c.dof.aperture_fstop = fst
    return o


def render(out, cam, scale=1.0, samples=64, border=None, exposure=0.0):
    s = bpy.context.scene
    camera(cam)
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.05
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.cycles.volume_bounces = 1
    s.cycles.volume_biased = True                         # 3x lebih laju, rupa sama
    s.cycles.volume_step_rate = 3
    s.cycles.sample_clamp_indirect = 4
    s.render.resolution_x, s.render.resolution_y = 1080, 1920
    s.render.resolution_percentage = int(scale * 100)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = exposure
    if border:
        s.render.use_border = True
        s.render.border_min_x, s.render.border_min_y, s.render.border_max_x, s.render.border_max_y = border
    s.render.filepath = out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("out")
    a.add_argument("--cam", default="wide")
    a.add_argument("--on", default="")
    a.add_argument("--scale", type=float, default=1)
    a.add_argument("--samples", type=int, default=64)
    a = a.parse_args(sys.argv[1:])
    t0 = time.time()
    build(FX if a.on == "all" else [x for x in a.on.split(",") if x])
    t1 = time.time()
    render(a.out, a.cam, a.scale, a.samples)
    print(f"build {t1 - t0:.1f}s render {time.time() - t1:.1f}s")
