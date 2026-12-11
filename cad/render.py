"""Рендер збірки (VTK, offscreen OSMesa). Запуск:
VTK_DEFAULT_OPENGL_WINDOW=vtkOSOpenGLRenderWindow python3 render.py
"""
import os
import sys
import math
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
import model
import ui

OUT = "/tmp/rfd/out"
os.makedirs(OUT, exist_ok=True)

# колір, specular, specularPower, opacity
MAT = {
    "shell_top": ((0.20, 0.215, 0.235), 0.25, 18, 1),
    "shell_bot": ((0.15, 0.16, 0.175), 0.2, 15, 1),
    "orange": ((1.0, 0.42, 0.08), 0.15, 10, 1),
    "pcb": ((0.03, 0.30, 0.17), 0.35, 30, 1),
    "pcb_dark": ((0.05, 0.06, 0.08), 0.3, 30, 1),
    "metal": ((0.78, 0.79, 0.80), 0.8, 60, 1),
    "metal_dark": ((0.35, 0.36, 0.38), 0.7, 50, 1),
    "gold": ((0.92, 0.72, 0.30), 0.9, 70, 1),
    "brass": ((0.80, 0.62, 0.28), 0.8, 50, 1),
    "white": ((0.95, 0.95, 0.95), 0.1, 5, 1),
    "black": ((0.07, 0.07, 0.08), 0.3, 25, 1),
    "cap": ((0.62, 0.52, 0.38), 0.2, 10, 1),
    "ferrite": ((0.22, 0.22, 0.24), 0.3, 20, 1),
    "copper": ((0.85, 0.55, 0.30), 0.7, 50, 1),
    "anodized": ((0.10, 0.10, 0.12), 0.5, 35, 1),
    "red": ((0.85, 0.12, 0.10), 0.3, 20, 1),
    "battery": ((0.55, 0.60, 0.68), 0.5, 30, 1),
    "glass_black": ((0.02, 0.02, 0.03), 0.9, 90, 1),
    "fpc": ((0.85, 0.55, 0.15), 0.5, 40, 1),
    "clear": ((0.85, 0.92, 1.0), 0.9, 90, 0.10),
    "knob": ((0.12, 0.12, 0.13), 0.5, 40, 1),
    "rubber": ((0.05, 0.05, 0.05), 0.05, 5, 1),
    "ptfe": ((0.95, 0.95, 0.92), 0.1, 5, 1),
}

_cache = {}


def to_poly(shape, tol=0.03, ang=0.15):
    key = id(shape)
    if key in _cache:
        return _cache[key]
    verts, tris = [], []
    off = 0
    for v in shape.vals():
        vs, ts = v.tessellate(tol, ang)
        verts += [(p.x, p.y, p.z) for p in vs]
        tris += [(a + off, b + off, c + off) for a, b, c in ts]
        off += len(vs)
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.array(verts, dtype=np.float64), deep=True))
    t = np.array(tris, dtype=np.int64)
    cells = np.hstack([np.full((len(t), 1), 3, dtype=np.int64), t]).ravel()
    ca = vtk.vtkCellArray()
    ca.SetCells(len(t), numpy_to_vtkIdTypeArray(cells, deep=True))
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(ca)
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(pd)
    n.SetFeatureAngle(32)
    n.SplittingOn()
    n.ConsistencyOn()
    n.AutoOrientNormalsOff()
    n.Update()
    out = n.GetOutput()
    _cache[key] = out
    return out


def actor_for(part, offset=(0, 0, 0), edges=False):
    pd = to_poly(part["shape"])
    col, spec, sp, op = MAT[part["color"]]
    m = vtk.vtkPolyDataMapper()
    m.SetInputData(pd)
    a = vtk.vtkActor()
    a.SetMapper(m)
    pr = a.GetProperty()
    pr.SetColor(*col)
    pr.SetAmbient(0.12)
    pr.SetDiffuse(0.85)
    pr.SetSpecular(spec)
    pr.SetSpecularPower(sp)
    pr.SetOpacity(op)
    pr.SetInterpolationToPhong()
    a.SetPosition(*offset)
    acts = [a]
    if edges:
        fe = vtk.vtkFeatureEdges()
        fe.SetInputData(pd)
        fe.BoundaryEdgesOff()
        fe.ManifoldEdgesOff()
        fe.NonManifoldEdgesOff()
        fe.FeatureEdgesOn()
        fe.SetFeatureAngle(40)
        em = vtk.vtkPolyDataMapper()
        em.SetInputConnection(fe.GetOutputPort())
        em.ScalarVisibilityOff()
        ea = vtk.vtkActor()
        ea.SetMapper(em)
        ea.GetProperty().SetColor(0.05, 0.05, 0.06)
        ea.GetProperty().SetOpacity(0.35)
        ea.GetProperty().SetLineWidth(1.0)
        ea.GetProperty().LightingOff()
        ea.SetPosition(*offset)
        acts.append(ea)
    return acts


def screen_actor(offset=(0, 0, 0)):
    png = os.path.join(OUT, "screen_ui.png")
    ui.make(png)
    cx, cy = model.DISP_C
    ax, ay = 40.8, 30.6
    z = model.screen_plane_z()
    ps = vtk.vtkPlaneSource()
    ps.SetOrigin(cx + ax / 2, cy - ay / 2, z)
    ps.SetPoint1(cx + ax / 2, cy + ay / 2, z)
    ps.SetPoint2(cx - ax / 2, cy - ay / 2, z)
    rd = vtk.vtkPNGReader()
    rd.SetFileName(png)
    tex = vtk.vtkTexture()
    tex.SetInputConnection(rd.GetOutputPort())
    tex.InterpolateOn()
    tex.MipmapOn()
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(ps.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.SetTexture(tex)
    a.GetProperty().SetAmbient(1.0)
    a.GetProperty().SetDiffuse(0.0)
    a.GetProperty().SetSpecular(0.0)
    a.SetPosition(*offset)
    return a


def make_renderer(size, bg_top=None, bg_bot=None):
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(*size)
    rw.SetMultiSamples(0)
    r = vtk.vtkRenderer()
    r.SetBackground(*GROUND_RGB)
    rw.AddRenderer(r)
    lk = vtk.vtkLightKit()
    lk.SetKeyLightIntensity(0.95)
    lk.SetKeyToFillRatio(2.6)
    lk.SetKeyToHeadRatio(3.0)
    lk.SetKeyLightElevation(55)
    lk.SetKeyLightAzimuth(25)
    lk.AddLightsToRenderer(r)
    # SSAO + FXAA
    basic = vtk.vtkRenderStepsPass()
    ssao = vtk.vtkSSAOPass()
    ssao.SetRadius(6.0)
    ssao.SetBias(0.05)
    ssao.SetKernelSize(128)
    ssao.BlurOn()
    ssao.SetDelegatePass(basic)
    r.SetPass(ssao)
    r.UseFXAAOn()
    r.UseDepthPeelingOn()
    r.SetMaximumNumberOfPeels(8)
    return rw, r


def set_cam(r, pos, focal, up=(0, 0, 1), angle=26, parallel=None):
    c = r.GetActiveCamera()
    c.SetPosition(*pos)
    c.SetFocalPoint(*focal)
    c.SetViewUp(*up)
    c.SetViewAngle(angle)
    if parallel:
        c.ParallelProjectionOn()
        c.SetParallelScale(parallel)
    r.ResetCameraClippingRange()


def grab(rw, path, down=2):
    rw.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.ReadFrontBufferOff()
    w2i.Update()
    img = w2i.GetOutput()
    w, h, _ = img.GetDimensions()
    arr = vtk.util.numpy_support.vtk_to_numpy(img.GetPointData().GetScalars()).reshape(h, w, -1)[::-1]
    im = Image.fromarray(arr[:, :, :3].copy())
    if down > 1:
        im = im.resize((w // down, h // down), Image.LANCZOS)
    im.save(path)
    return im


def world_to_px(r, p, down=2):
    c = vtk.vtkCoordinate()
    c.SetCoordinateSystemToWorld()
    c.SetValue(*p)
    x, y = c.GetComputedDoubleDisplayValue(r)
    h = r.GetRenderWindow().GetSize()[1]
    return x / down, (h - y) / down


def part_center(p):
    bb = p["shape"].val().BoundingBox()
    return np.array([(bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2, (bb.zmin + bb.zmax) / 2])


GROUND_RGB = (0.925, 0.93, 0.94)


def ground_actor(z, size=3000.0, px=4096):
    path = os.path.join(OUT, "_shadow.png")
    if not os.path.exists(path):
        g = tuple(int(c * 255) for c in GROUND_RGB)
        im = Image.new("RGB", (px, px), g)
        d = ImageDraw.Draw(im)
        s = px / size
        def rr(w, h, rad, a):
            ov = Image.new("L", (px, px), 0)
            dd = ImageDraw.Draw(ov)
            dd.rounded_rectangle([px / 2 - w / 2 * s, px / 2 - h / 2 * s, px / 2 + w / 2 * s, px / 2 + h / 2 * s],
                                 radius=rad * s, fill=a)
            return ov
        m1 = rr(150, 82, 12, 150).filter(ImageFilter.GaussianBlur(14 * s / 1.0))
        m2 = rr(146, 78, 10, 120).filter(ImageFilter.GaussianBlur(2.5 * s))
        dark = Image.new("RGB", (px, px), (60, 64, 72))
        im = Image.composite(dark, im, m1)
        im = Image.composite(Image.new("RGB", (px, px), (40, 42, 48)), im, m2)
        im.save(path)
    ps = vtk.vtkPlaneSource()
    # зображення: x → +X світу, y → +Y
    ps.SetOrigin(-size / 2, -size / 2, z)
    ps.SetPoint1(size / 2, -size / 2, z)
    ps.SetPoint2(-size / 2, size / 2, z)
    rd = vtk.vtkPNGReader()
    rd.SetFileName(path)
    tex = vtk.vtkTexture()
    tex.SetInputConnection(rd.GetOutputPort())
    tex.InterpolateOn()
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(ps.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.SetTexture(tex)
    a.GetProperty().SetAmbient(1.0)
    a.GetProperty().SetDiffuse(0.0)
    a.GetProperty().SetSpecular(0.0)
    return a


def scene(parts, explode=0.0, hide=(), edges=False, screen=True, ground=None):
    acts = []
    for p in parts:
        if p["name"] in hide or p["group"] in hide:
            continue
        off = tuple(explode * np.array(p["explode"]))
        acts += actor_for(p, off, edges=edges and (p["kind"] == "print" or p["name"] == "lens"))
    if ground is not None:
        acts.append(ground_actor(ground))
    if screen and "Дисплей 2.0\" IPS" not in hide:
        disp = next(p for p in parts if p["name"] == "disp_glass")
        acts.append(screen_actor(tuple(explode * np.array(disp["explode"]))))
    return acts


def _grab_rgba(rw):
    rw.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.SetInputBufferTypeToRGBA()
    w2i.ReadFrontBufferOff()
    w2i.Update()
    img = w2i.GetOutput()
    w, h, _ = img.GetDimensions()
    arr = vtk.util.numpy_support.vtk_to_numpy(img.GetPointData().GetScalars()).reshape(h, w, -1)[::-1]
    return Image.fromarray(arr.copy(), "RGBA")


def render_view(parts, path, cam, size=(3200, 2200), explode=0.0, hide=(), edges=False,
                callouts=None, title=None, ground=-2.3):
    # прохід 1: підлога з тінню (без SSAO)
    rwg = vtk.vtkRenderWindow(); rwg.SetOffScreenRendering(1); rwg.SetSize(*size)
    rg = vtk.vtkRenderer(); rg.SetBackground(*GROUND_RGB); rwg.AddRenderer(rg)
    if ground is not None:
        rg.AddActor(ground_actor(ground))
    set_cam(rg, **cam)
    # прохід 2: обʼєкти з SSAO на прозорому тлі
    rw, r = make_renderer(size)
    rw.SetAlphaBitPlanes(1)
    r.SetBackgroundAlpha(0.0)
    for a in scene(parts, explode, hide, edges, ground=None):
        r.AddActor(a)
    set_cam(r, **cam)
    # однакові межі відсікання
    r.ResetCameraClippingRange()
    bg = _grab_rgba(rwg).convert("RGB")
    fg = _grab_rgba(r.GetRenderWindow())
    im = Image.alpha_composite(bg.convert("RGBA"), fg).convert("RGB")
    im = im.resize((size[0] // 2, size[1] // 2), Image.LANCZOS)
    im.save(path)
    if callouts:
        annotate(im, r, parts, explode, callouts, path)
    autocrop(path)
    return im


def autocrop(path, pad=50):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(int)
    bg = np.array([int(c * 255) for c in GROUND_RGB])
    diff = np.abs(a - bg).sum(axis=2) > 40
    ys, xs = np.where(diff)
    if len(xs) == 0:
        return
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, im.width)
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, im.height)
    im.crop((x0, y0, x1, y1)).save(path)


def annotate(im, r, parts, explode, callouts, path):
    """callouts: list of (group, anchor) where anchor = part name or None (centroid of group)."""
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 25)
    groups = {}
    for p in parts:
        groups.setdefault(p["group"], []).append(p)
    byname = {p["name"]: p for p in parts}
    W, Hh = im.size
    items = []
    for i, (grp, anchor) in enumerate(callouts):
        if isinstance(anchor, str):
            p = byname[anchor]
            c = part_center(p) + explode * np.array(p["explode"])
        elif anchor is not None:
            p = groups[grp][0]
            c = np.array(anchor) + explode * np.array(p["explode"])
        else:
            ps = groups[grp]
            c = np.mean([part_center(p) + explode * np.array(p["explode"]) for p in ps], axis=0)
        x, y = world_to_px(r, c)
        items.append([grp, x, y])
    xs = sorted(it[1] for it in items)
    midx = W / 2
    for side in ("L", "R"):
        sel = [it for it in items if (it[1] < midx) == (side == "L")]
        sel.sort(key=lambda it: it[2])
        n = len(sel)
        if n == 0:
            continue
        ys = [it[2] for it in sel]
        # розподіл міток з мінімальним кроком
        step = 62
        lab = []
        for yv in ys:
            yv = max(yv, (lab[-1] + step) if lab else 40)
            lab.append(yv)
        over = lab[-1] - (Hh - 40)
        if over > 0:
            lab = [v - over for v in lab]
            for k in range(1, n):
                lab[k] = max(lab[k], lab[k - 1] + step)
        for it, ty in zip(sel, lab):
            it += [side, ty]
    num = 0
    for grp, x, y, side, ty in sorted(items, key=lambda it: (it[3], it[4])):
        num += 1
        lbl = grp
        tw = d.textlength(lbl, font=font)
        bw = tw + 30
        bx0 = 30 if side == "L" else W - 30 - bw
        ex = bx0 + bw if side == "L" else bx0
        kx = ex + (40 if side == "L" else -40)
        d.line([(ex, ty), (kx, ty), (x, y)], fill=(48, 52, 60), width=2, joint="curve")
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 106, 20), outline=(255, 255, 255), width=2)
        d.rounded_rectangle([bx0, ty - 19, bx0 + bw, ty + 19], radius=9, fill=(255, 255, 255),
                            outline=(48, 52, 60), width=2)
        d.text((bx0 + 15, ty - 15), lbl, font=font, fill=(30, 32, 38))
    im.save(path)


if __name__ == "__main__":
    parts = model.build()
    which = sys.argv[1:] or ["hero", "exploded", "top", "front", "inside", "back"]
    F = (0, 0, 10)
    if "hero" in which:
        render_view(parts, f"{OUT}/01_assembled_iso.png",
                    dict(pos=(260, -190, 210), focal=(4, 0, 8), angle=27))
    if "exploded" in which:
        co = [("Захисне скло 1 мм", "lens"), ("Ручка енкодера", "knob"), ("Кнопки", "button1"),
              ("Верхня частина корпусу", (-20, -38, 22)), ("Термовставки M3", (61, -29, 17.6)), ("Дисплей 2.0\" IPS", (12, -17, 22)),
              ("Основна плата", (-40, -31, 12)), ("Роз'єм SMA ANT", "sma_ant"),
              ("Атенюатор 40 дБ 5 Вт", "att_body"), ("Бампери TPU", "bumper_FL"),
              ("Акумулятор 1S 2000 мА·год", "battery"), ("Нижня частина корпусу", (-30, -38, 10)),
              ("Гумові ніжки", "foot0"), ("Гвинти M3×20", "screw0")]
        render_view(parts, f"{OUT}/02_exploded_iso.png",
                    dict(pos=(380, -380, 300), focal=(0, 0, 4), angle=31),
                    size=(3800, 3400), explode=1.0, edges=True, callouts=co, ground=-80)
    if "top" in which:
        render_view(parts, f"{OUT}/03_top.png",
                    dict(pos=(0, 0, 400), focal=(0, 0, 0), up=(-1, 0, 0), parallel=86), size=(2400, 3400))
    if "front" in which:
        render_view(parts, f"{OUT}/04_front_ports.png",
                    dict(pos=(290, -120, 105), focal=(40, 0, 12), angle=26))
    if "inside" in which:
        render_view(parts, f"{OUT}/05_inside.png",
                    dict(pos=(170, -200, 230), focal=(0, 0, 8), angle=30),
                    hide=("Верхня частина корпусу", "Захисне скло 1 мм", "Ручка енкодера", "Кнопки",
                          "Світловод", "Термовставки M3", "Дисплей 2.0\" IPS", "Бампери TPU"))
    if "back" in which:
        render_view(parts, f"{OUT}/06_rear_bottom.png",
                    dict(pos=(-230, 170, -120), focal=(0, 0, 10), angle=27))
    print("done")
