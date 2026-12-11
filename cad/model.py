"""
RF Doctor — польовий тестер FPV-відеопередавачів (VTX) і антен.
Параметрична модель у CadQuery.

Система координат:  X — довжина (+X = передній торець з SMA-роз'ємами),
                    Y — ширина,  Z — висота (0 = дно корпусу).
Усі розміри в мм.

build() повертає список деталей: dict(name, shape, color, kind, explode, group)
  kind:    'print' — друкується на 3D-принтері (експортується в STL)
           'buy'   — купується (модель для візуалізації)
           'pcb'   — плата і компоненти
  explode: вектор зсуву деталі в розібраному вигляді
"""
import math
import random
import cadquery as cq

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# ---------------- головні параметри ----------------
L, W, H = 140.0, 76.0, 26.0      # зовнішні габарити корпусу
R_V = 9.0                         # радіус вертикальних ребер
R_E = 3.0                         # фаска/заокруглення верхнього та нижнього периметра
T_WALL = 2.2                      # товщина стінки
T_FLOOR = 2.0
T_TOP = 2.0
Z_SPLIT = 17.0                    # площина розʼєму корпусу
LIP_H, LIP_T, LIP_GAP = 1.5, 1.0, 0.2

PCB_Z0, PCB_T = 11.0, 1.6         # плата
PCB_Z1 = PCB_Z0 + PCB_T
PCB_MID = PCB_Z0 + PCB_T / 2
PCB_X, PCB_Y = 65.0, 31.0         # півгабарити плати

BOSS = [(sx * 61.0, sy * 29.0) for sx in (-1, 1) for sy in (-1, 1)]
PCB_STANDOFFS = [(-56.0, 23.0), (-56.0, -23.0), (20.0, 24.0), (30.0, -5.0)]

NOTCH = (26.0, 65.5, -31.5, -10.0)  # виріз плати під атенюатор (x0,x1,y0,y1)
JACK_VTX_Y, JACK_ANT_Y = -18.0, 18.0

DISP_C = (12.0, 0.0)              # центр активної зони дисплея
DISP_WIN = (42.5, 32.0)           # вікно в кришці (x, y)
ENC = (-42.0, 0.0)
BTNS = [(-42.0, -21.0), (-42.0, 21.0)]
LED = (46.0, -4.0)

Z_CEIL = H - T_TOP                # внутрішня стеля кришки


# ---------------- допоміжні функції ----------------
def rbox(lx, ly, z0, z1, r, fil=0.0, cx=0.0, cy=0.0):
    """Прямокутник з заокругленими вертикальними ребрами, витягнутий z0..z1."""
    s = (cq.Workplane("XY").workplane(offset=z0).center(cx, cy)
         .rect(lx, ly).extrude(z1 - z0).edges("|Z").fillet(r))
    if fil > 0:
        s = s.faces(">Z or <Z").edges().fillet(fil)
    return s


def rrect_ring(lx, ly, r, t, z0, z1):
    outer = rbox(lx, ly, z0, z1, r)
    inner = rbox(lx - 2 * t, ly - 2 * t, z0 - 1, z1 + 1, max(r - t, 0.3))
    return outer.cut(inner)


def cyl(d, z0, z1, x=0.0, y=0.0):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)


def cyl_x(d, x0, x1, y, z):
    return (cq.Workplane("YZ").workplane(offset=x0).center(y, z)
            .circle(d / 2).extrude(x1 - x0))


def hex_x(af, x0, x1, y, z):
    return (cq.Workplane("YZ").workplane(offset=x0).center(y, z)
            .polygon(6, af / math.cos(math.pi / 6)).extrude(x1 - x0))


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0).translate(
        ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def text_solid(txt, size, depth, x, y, z, rot=90.0, halign="center"):
    t = (cq.Workplane("XY")
         .text(txt, size, depth, fontPath=FONT, halign=halign, valign="center"))
    return t.rotate((0, 0, 0), (0, 0, 1), rot).translate((x, y, z))


# ---------------- корпус ----------------
def housing_raw():
    outer = rbox(L, W, 0, H, R_V, R_E)
    cavity = rbox(L - 2 * T_WALL, W - 2 * T_WALL, T_FLOOR, Z_CEIL, R_V - T_WALL)
    return outer.cut(cavity)


def bottom_shell():
    s = housing_raw().intersect(box(-100, 100, -100, 100, -1, Z_SPLIT))
    # язичок по периметру (входить у паз кришки)
    lip = rrect_ring(L - 2 * T_WALL + 2 * LIP_T, W - 2 * T_WALL + 2 * LIP_T,
                     R_V - T_WALL + LIP_T, LIP_T, Z_SPLIT, Z_SPLIT + LIP_H)
    s = s.union(lip)
    # бобишки під гвинти M3 корпусу
    for (x, y) in BOSS:
        s = s.union(cyl(7.0, T_FLOOR - 0.5, Z_SPLIT, x, y))
        s = s.cut(cyl(3.4, -1, Z_SPLIT + 1, x, y))
        s = s.cut(cyl(6.2, -1, 3.2, x, y))            # зенківка під голову
    # стійки під плату
    for (x, y) in PCB_STANDOFFS:
        s = s.union(cyl(5.5, T_FLOOR - 0.5, PCB_Z0, x, y))
        s = s.cut(cyl(2.2, T_FLOOR + 1.0, PCB_Z0 + 1, x, y))
    # ребра-ложемент акумулятора
    for x in (-63.5, -0.5):
        s = s.union(box(x - 0.6, x + 0.6, -14, 14, T_FLOOR - 0.5, T_FLOOR + 4))
    for y in (-20.5, 20.5):
        s = s.union(box(-50, -14, y - 0.6, y + 0.6, T_FLOOR - 0.5, T_FLOOR + 4))
    # опора атенюатора (V-подібне ложе)
    for x in (40.0, 56.0):
        cr = box(x - 1.2, x + 1.2, JACK_VTX_Y - 7, JACK_VTX_Y + 7, T_FLOOR - 0.5, PCB_MID - 3)
        cr = cr.cut(cyl_x(14.6, x - 2, x + 2, JACK_VTX_Y, PCB_MID))
        s = s.union(cr)
    # передня стінка: отвори SMA
    for y in (JACK_VTX_Y, JACK_ANT_Y):
        s = s.cut(cyl_x(6.7, L / 2 - 5, L / 2 + 1, y, PCB_MID))
    # задня стінка: USB-C і вимикач
    usb = (cq.Workplane("YZ").workplane(offset=-L / 2 - 1).center(-12, PCB_MID)
           .rect(10.4, 4.6).extrude(5).edges("|X").fillet(1.6))
    s = s.cut(usb)
    s = s.cut(box(-L / 2 - 1, -L / 2 + 4, 12 - 3.6, 12 + 3.6, 13.0, 16.2))
    # вентиляція під атенюатором (дно) і в бічній стінці
    for i in range(6):
        x = 33.0 + i * 4.6
        s = s.cut(box(x - 0.9, x + 0.9, -27, -9, -1, T_FLOOR + 1))
    for i in range(6):
        x = 30.0 + i * 4.2
        s = s.cut(box(x - 0.9, x + 0.9, -W / 2 - 1, -W / 2 + T_WALL + 1, 5.5, 15.0))
    # заглиблення під гумові ніжки
    for (x, y) in [(-55, -26), (-55, 26), (55, -26), (55, 26)]:
        s = s.cut(cyl(9.0, -1, 0.8, x, y))
    # маркування на дні
    s = s.cut(text_solid("RF DOCTOR  v1", 4.5, 0.6, -18, 0, -0.01, rot=90).mirror("XZ"))
    return s


def top_shell():
    s = housing_raw().intersect(box(-100, 100, -100, 100, Z_SPLIT, 100))
    # паз під язичок
    groove = rrect_ring(L - 2 * T_WALL + 2 * (LIP_T + LIP_GAP), W - 2 * T_WALL + 2 * (LIP_T + LIP_GAP),
                        R_V - T_WALL + LIP_T + LIP_GAP, LIP_T + 2 * LIP_GAP,
                        Z_SPLIT - 0.1, Z_SPLIT + LIP_H + LIP_GAP)
    s = s.cut(groove)
    # бобишки під термовставки M3
    for (x, y) in BOSS:
        s = s.union(cyl(7.0, Z_SPLIT + LIP_H + LIP_GAP + 0.01, Z_CEIL + 0.5, x, y))
        s = s.cut(cyl(4.2, Z_SPLIT, Z_CEIL - 0.8, x, y))
    # вікно дисплея + посадка під захисне скло
    cx, cy = DISP_C
    s = s.cut(rbox(DISP_WIN[0], DISP_WIN[1], Z_CEIL - 1, H + 1, 1.5, cx=cx, cy=cy))
    s = s.cut(rbox(49.6, 38.0, H - 1.0, H + 1, 3.0, cx=cx, cy=cy))
    # рамка-упор для модуля дисплея зсередини
    frame = rrect_ring(50.0, 38.5, 2.0, 1.2, Z_CEIL - 2.2, Z_CEIL + 0.1).translate((cx - 1.5, cy, 0))
    s = s.union(frame)
    # органи керування
    s = s.cut(cyl(7.6, Z_CEIL - 1, H + 1, *ENC))
    s = s.union(cyl(10.6, Z_CEIL - 1.0, Z_CEIL, *ENC).cut(cyl(7.6, Z_CEIL - 2, H, *ENC)))
    for (x, y) in BTNS:
        s = s.cut(cyl(8.6, Z_CEIL - 1, H + 1, x, y))
        s = s.cut(cyl(12.0, H - 0.6, H + 1, x, y))       # кільцева виїмка навколо кнопки
    s = s.cut(cyl(3.3, Z_CEIL - 1, H + 1, *LED))
    # гравіювання: написи і логотип (заповнюються білими вставками)
    for txt, x, y, size in LABELS:
        s = s.cut(text_solid(txt, size, 0.6, x, y, H - 0.6))
    s = s.cut(logo_mark().translate((0, 0, H - 0.6)))
    return s


LABELS = [
    ("VTX IN", 59.5, -15.5, 3.4),
    ("ANT", 59.5, 15.5, 3.4),
    ("5W MAX", 54.8, -15.5, 2.4),
    ("SWR", 54.8, 15.5, 2.4),
    ("RF DOCTOR", -23.0, 0.0, 5.2),
    ("MODE", -31.5, -21.0, 2.4),
    ("CAL", -31.5, 21.0, 2.4),
]


def logo_mark():
    """Логотип: стилізований імпульс радіосигналу між двома скобами."""
    pts = [(-8, 0), (-4, 0), (-2.5, 3.2), (-1, -3.2), (0.5, 3.2), (2, -3.2), (3.5, 0), (8, 0)]
    wave = cq.Workplane("XY")
    for (a, b) in zip(pts[:-1], pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy)
        ang = math.degrees(math.atan2(dy, dx))
        seg = (cq.Workplane("XY").rect(ln + 0.8, 0.8).extrude(0.6)
               .edges("|Z").fillet(0.39)
               .rotate((0, 0, 0), (0, 0, 1), ang)
               .translate(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0)))
        wave = seg if wave.vals() == [] else wave.union(seg)
    wave = wave.rotate((0, 0, 0), (0, 0, 1), 90)
    return wave.translate((-14.5, 0, 0))


def label_inlays():
    s = None
    for txt, x, y, size in LABELS:
        t = text_solid(txt, size, 0.45, x, y, H - 0.55)
        s = t if s is None else s.union(t)
    s = s.union(logo_mark().translate((0, 0, H - 0.55)).intersect(box(-100, 100, -100, 100, 0, H - 0.1)))
    return s


# ---------------- бампери (TPU) ----------------
def bumpers():
    """4 кутові бампери з TPU. Передні виступають на 8 мм і захищають SMA."""
    out = []
    ext = 8.0
    for sx in (1, -1):
        for sy in (1, -1):
            big = rbox(L + 2 * ext, W + 4.4, -2.2, H + 2.2, R_V + 2.2, R_E + 2.0)
            core = rbox(L - 0.01, W, 0, H, R_V, R_E)
            # тунель вперед/назад — порожнина далі за торцем
            tunnel = rbox(L + 2 * ext + 2, W - 3.0, -10, H + 10, R_V - 1.5)
            b = big.cut(core).cut(tunnel)
            reg = box(sx * (L / 2 - 16) if sx > 0 else -L / 2 - ext - 5,
                      L / 2 + ext + 5 if sx > 0 else -(L / 2 - 16),
                      27.0 if sy > 0 else -W / 2 - 5,
                      W / 2 + 5 if sy > 0 else -27.0, -5, H + 5)
            b = b.intersect(reg)
            if sx < 0:  # задні бампери коротші, без виступу
                b = b.cut(box(-200, -L / 2 - 3.0, -200, 200, -200, 200))
            out.append((f"bumper_{'F' if sx > 0 else 'R'}{'L' if sy < 0 else 'R'}", b, sx, sy))
    return out


# ---------------- плата і компоненти ----------------
def pcb_board():
    p = (cq.Workplane("XY").workplane(offset=PCB_Z0).rect(2 * PCB_X, 2 * PCB_Y).extrude(PCB_T)
         .edges("|Z").fillet(2.0))
    for (x, y) in BOSS:
        p = p.cut(cyl(9.0, 0, 30, x, y))
    x0, x1, y0, y1 = NOTCH
    p = p.cut(box(x0, x1 + 5, y0 - 5, y1, 0, 30))
    p = p.cut(box(-PCB_X - 1, -PCB_X + 7.5, -12 - 4.7, -12 + 4.7, 0, 30))   # під mid-mount USB-C
    p = p.cut(box(-12, -2, -2.5, 2.5, 0, 30).translate((0, 0, 0)).translate((-6, -26, 0)))  # проріз дротів АКБ
    for (x, y) in PCB_STANDOFFS:
        p = p.cut(cyl(2.7, 0, 30, x, y))
    return p


def sma_edge(x_edge, y, thread_len, nut=True):
    """Крайовий SMA-роз'єм (гніздо), напрямок +X."""
    g = box(x_edge - 2.5, x_edge + 1.5, y - 3.2, y + 3.2, PCB_MID - 3.2, PCB_MID + 3.2)
    g = g.cut(box(x_edge - 3, x_edge - 0.3, y - 4, y + 4, PCB_Z0 - 0.05, PCB_Z1 + 0.05))  # щілина під плату
    g = g.union(cyl_x(6.3, x_edge + 1.5, x_edge + 1.5 + thread_len, y, PCB_MID))
    g = g.cut(cyl_x(4.2, x_edge + 1.5 + thread_len - 2.0, x_edge + 2 + thread_len, y, PCB_MID))
    pin = cyl_x(0.9, x_edge + 1.5 + thread_len - 2.4, x_edge + 1.5 + thread_len - 0.4, y, PCB_MID)
    diel = cyl_x(4.2, x_edge + 1.5 + thread_len - 2.0, x_edge + 1.5 + thread_len - 1.6, y, PCB_MID).cut(
        cyl_x(1.2, x_edge, x_edge + 40, y, PCB_MID))
    parts = {"gold": g.union(pin), "ptfe": diel}
    if nut:
        xn = L / 2
        n = hex_x(7.9, xn, xn + 2.4, y, PCB_MID).cut(cyl_x(6.3, xn - 1, xn + 4, y, PCB_MID))
        wsh = cyl_x(9.5, xn, xn + 0.5, y, PCB_MID).cut(cyl_x(6.4, xn - 1, xn + 4, y, PCB_MID))
        parts["nut"] = n.translate((0.5, 0, 0)).union(wsh)
    return parts


def attenuator():
    """Атенюатор 40 дБ / 5 Вт DC–6 ГГц з радіатором."""
    y, z = JACK_VTX_Y, PCB_MID
    x_in_tip = L / 2 + 6.6
    body = hex_x(7.9, 27.0, 32.0, y, z)                      # гайка штекера
    body = body.union(cyl_x(9.0, 32.0, 34.0, y, z))
    core = cyl_x(9.0, 34.0, 61.0, y, z)
    fins = None
    for i in range(11):
        x = 34.6 + i * 2.45
        f = cyl_x(14.0, x, x + 1.1, y, z)
        fins = f if fins is None else fins.union(f)
    black = body.union(core).union(fins).union(hex_x(7.9, 61.0, 64.0, y, z))
    black = black.cut(cyl_x(4.2, 26.5, 28.5, y, z))
    gold = cyl_x(6.3, 64.0, x_in_tip, y, z).cut(cyl_x(4.2, x_in_tip - 2.0, x_in_tip + 1, y, z))
    gold = gold.union(cyl_x(0.9, x_in_tip - 2.4, x_in_tip - 0.4, y, z))
    gold = gold.union(cyl_x(1.0, 25.6, 28.0, y, z))           # центральний штир штекера
    ptfe = cyl_x(4.2, x_in_tip - 2.0, x_in_tip - 1.6, y, z).cut(cyl_x(1.2, 0, 200, y, z))
    xn = L / 2
    nut = hex_x(7.9, xn + 0.5, xn + 2.9, y, z).cut(cyl_x(6.3, xn - 1, xn + 4, y, z))
    nut = nut.union(cyl_x(9.5, xn, xn + 0.5, y, z).cut(cyl_x(6.4, xn - 1, xn + 4, y, z)))
    # гравіювання на радіаторі не робимо — лише кільце-маркер
    ring = cyl_x(9.4, 32.3, 33.3, y, z).cut(cyl_x(8.0, 30, 36, y, z))
    return black, gold, ptfe, nut, ring


def shield_can(cx, cy, lx, ly, h=3.4):
    c = box(cx - lx / 2, cx + lx / 2, cy - ly / 2, cy + ly / 2, PCB_Z1, PCB_Z1 + h)
    c = c.edges("|Z").fillet(0.6).faces(">Z").edges().fillet(0.4)
    # ряд технологічних отворів
    for i in range(int(lx // 4) - 1):
        c = c.cut(cyl(1.0, PCB_Z1 + h - 0.5, PCB_Z1 + h + 1, cx - lx / 2 + 4 + i * 4, cy + ly / 2 - 2.5))
    return c


def components():
    """Повертає список (name, shape, color_key)."""
    comps = []
    z1 = PCB_Z1
    # ESP32-S3-WROOM-1
    esp = box(-36.75, -11.25, 11.0, 29.0, z1, z1 + 0.8)
    comps.append(("esp32_pcb", esp, "pcb_dark"))
    comps.append(("esp32_can", box(-36.0, -18.5, 11.8, 28.2, z1 + 0.8, z1 + 3.2).edges("|Z").fillet(0.5), "metal"))
    # RF-екрани
    comps.append(("can_vtx", shield_can(12.0, -20.0, 24.0, 19.0), "metal"))
    comps.append(("can_ant", shield_can(46.0, 16.0, 30.0, 24.0), "metal"))
    # RX5808 (приймач 5.8 ГГц)
    comps.append(("rx5808", box(-10.0, 18.0, 1.5, 19.5, z1, z1 + 4.8).edges("|Z").fillet(0.4), "metal_dark"))
    # енкодер EC11
    ex, ey = ENC
    comps.append(("enc_body", box(ex - 6, ex + 6, ey - 6.3, ey + 6.3, z1, z1 + 6.5), "metal_dark"))
    comps.append(("enc_bush", cyl(7.0, z1 + 6.5, z1 + 11.5, ex, ey), "metal"))
    shaft = cyl(6.0, z1 + 11.5, H + 6.0, ex, ey).cut(box(ex + 1.5, ex + 4, ey - 4, ey + 4, H - 1, H + 7))
    comps.append(("enc_shaft", shaft, "metal"))
    # тактові кнопки
    for i, (x, y) in enumerate(BTNS):
        comps.append((f"sw{i}_base", box(x - 3, x + 3, y - 3, y + 3, z1, z1 + 3.5), "black"))
        comps.append((f"sw{i}_stem", cyl(3.4, z1 + 3.5, 22.0, x, y), "black"))
    # USB-C (mid-mount), вимикач, зумер
    comps.append(("usbc", (cq.Workplane("YZ").workplane(offset=-L / 2 + 2.0).center(-12, PCB_MID)
                          .rect(8.94, 3.2).extrude(7.5).edges("|X").fillet(1.3)), "metal"))
    comps.append(("switch", box(-PCB_X, -PCB_X + 4.0, 12 - 4.3, 12 + 4.3, z1, z1 + 3.5), "metal"))
    comps.append(("switch_lever", box(-PCB_X - 3.6, -PCB_X, 12.8, 14.3, z1 + 0.8, z1 + 2.8), "black"))
    comps.append(("buzzer", cyl(9.0, z1, z1 + 5.0, -54.0, -12.0).cut(cyl(1.8, z1 + 4.4, z1 + 6, -54, -12)), "black"))
    # мікросхеми
    ics = [("ads1115", -6, -8, 3.0, 3.0, 1.0), ("ip5306", -28, -6, 5.0, 4.0, 1.4),
           ("ldo", -26, 6.5, 3.0, 1.7, 1.1), ("tcxo", 36, -6, 3.2, 2.5, 0.9),
           ("rf_switch", 24, 3.5, 3.0, 3.0, 0.9), ("ntc_amp", 20, -6.5, 2.0, 2.0, 0.8)]
    for n, x, y, a, b, h in ics:
        comps.append((n, box(x - a / 2, x + a / 2, y - b / 2, y + b / 2, z1, z1 + h), "black"))
    comps.append(("inductor", box(-30, -26, 0, 4, z1, z1 + 2.0).edges("|Z").fillet(0.6), "ferrite"))
    comps.append(("jst_bat", box(-23.0, -17.0, -28.5, -24.0, z1, z1 + 6.0), "white"))
    comps.append(("hdr_disp", box(-15.5, -12.9, -10.2, 10.2, z1, 20.4), "black"))
    led_x, led_y = LED
    comps.append(("led", box(led_x - 1.6, led_x + 1.6, led_y - 1.4, led_y + 1.4, z1, z1 + 1.1), "white"))
    # друкована антена «SNIFF» (мендер) біля переднього краю
    m = None
    for i in range(5):
        y = -8.0 + i * 2.0
        seg = box(52.0, 63.0, y - 0.35, y + 0.35, z1, z1 + 0.04)
        m = seg if m is None else m.union(seg)
    for i in range(4):
        x = 63.0 if i % 2 == 0 else 52.0
        m = m.union(box(x - 0.35, x + 0.35, -8.0 + i * 2.0, -6.0 + i * 2.0, z1, z1 + 0.04))
    comps.append(("pcb_antenna", m, "copper"))
    # гвинти плати
    for i, (x, y) in enumerate(PCB_STANDOFFS):
        comps.append((f"pcb_screw{i}", cyl(4.5, z1, z1 + 1.6, x, y).cut(box(x - 0.4, x + 0.4, y - 3, y + 3, z1 + 1.0, z1 + 2)), "metal"))
    # дрібні SMD (детерміновано)
    rnd = random.Random(7)
    keep_out = [(-37, -11, 11, 29), (-2, 26, -30, -10), (31, 61, 4, 28), (-10, 18, 1.5, 19.5),
                (-48, -36, -6.3, 6.3), (-66, -58, -17, 17), (-59, -49, -17, -7), (51, 64, -9, 1),
                (-46, -38, -25, -17), (-46, -38, 17, 25), (-16, -12, -11, 11), (-24, -16, -29, -23), (-52, -30, -30, -27)]
    placed = 0
    tries = 0
    while placed < 70 and tries < 4000:
        tries += 1
        x = rnd.uniform(-60, 62)
        y = rnd.uniform(-29, 29)
        if NOTCH[0] - 1 < x < NOTCH[1] and y < NOTCH[3] + 1:
            continue
        if any(a - 1 < x < b + 1 and c - 1 < y < d + 1 for a, b, c, d in keep_out):
            continue
        if any(math.hypot(x - bx, y - by) < 6 for bx, by in BOSS + PCB_STANDOFFS):
            continue
        a, b = (1.6, 0.8) if rnd.random() < 0.7 else (2.0, 1.25)
        if rnd.random() < 0.5:
            a, b = b, a
        col = "cap" if rnd.random() < 0.6 else "black"
        comps.append((f"smd{placed}", box(x - a / 2, x + a / 2, y - b / 2, y + b / 2, z1, z1 + 0.6), col))
        placed += 1
    return comps


def silk():
    t1 = text_solid("RF DOCTOR v1.0", 2.0, 0.03, -41, -28.6, PCB_Z1, rot=0)
    t2 = text_solid("VTX PATH", 1.6, 0.03, 12, -8.6, PCB_Z1, rot=0)
    t3 = text_solid("ANT / SWR PATH", 1.6, 0.03, 44, 29.6, PCB_Z1, rot=0)
    t4 = text_solid("SNIFF ANT", 1.4, 0.03, 57.5, 1.9, PCB_Z1, rot=0)
    return t1.union(t2).union(t3).union(t4)


# ---------------- дисплей, кнопки, ручка, скло ----------------
def display_module():
    cx, cy = DISP_C
    pcb = box(cx - 28.0, cx + 28.0, cy - 17.5, cy + 17.5, 20.4, 21.4)
    for (dx, dy) in [(-25.5, -15), (-25.5, 15), (25.5, -15), (25.5, 15)]:
        pcb = pcb.cut(cyl(2.4, 19, 23, cx + dx, cy + dy))
    glass = box(cx - 23.5, cx + 23.5, cy - 17.0, cy + 17.0, 21.4, 23.6)
    fpc = box(cx + 23.5, cx + 26.5, cy - 6, cy + 6, 21.4, 21.6)
    return pcb, glass, fpc


def screen_plane_z():
    return 23.61


def lens():
    cx, cy = DISP_C
    return rbox(49.3, 37.7, H - 1.0, H - 0.05, 2.85, cx=cx, cy=cy)


def knob():
    ex, ey = ENC
    k = cyl(17.0, H + 0.6, H + 9.6, ex, ey)
    k = k.faces(">Z").edges().fillet(1.4)
    for i in range(24):
        a = 2 * math.pi * i / 24
        k = k.cut(cyl(1.2, H + 0.6 - 1, H + 7.8, ex + 8.7 * math.cos(a), ey + 8.7 * math.sin(a)))
    k = k.cut(cyl(6.1, H, H + 7.0, ex, ey))
    k = k.cut(box(ex + 4.0, ex + 7.5, ey - 0.6, ey + 0.6, H + 9.0, H + 11))  # мітка
    return k


def button_cap(x, y):
    c = cyl(8.0, 22.0, H + 1.4, x, y).union(cyl(10.6, 22.0, 23.2, x, y))
    c = c.faces(">Z").edges().fillet(0.8)
    c = c.cut(cyl(3.5, 21.0, 24.5, x, y))
    return c


def light_pipe():
    x, y = LED
    p = cyl(3.0, PCB_Z1 + 1.2, H + 0.4, x, y).union(cyl(4.4, Z_CEIL - 1.6, Z_CEIL - 0.6, x, y))
    return p.faces(">Z").edges().fillet(0.6)


def battery():
    b = box(-62.0, -2.0, -19.0, 19.0, 2.6, 10.4).edges("|Z").fillet(1.5).edges(">Z or <Z").fillet(1.2)
    tab = box(-2.0, 1.0, -6, 6, 6.0, 7.0)
    w1 = box(1.0, 4.0, -3.5, -2.5, 6.0, 7.0)
    return b.union(tab), w1


def screws():
    out = []
    for (x, y) in BOSS:
        hd = cyl(5.5, 0.2, 3.2, x, y).cut(
            (cq.Workplane("XY").workplane(offset=0.0).center(x, y).polygon(6, 2.9).extrude(2.0)))
        sh = cyl(3.0, 3.2, 3.2 + 20.0, x, y)
        out.append((hd.union(sh)))
    return out


def inserts():
    return [cyl(4.0, Z_CEIL - 6.6, Z_CEIL - 0.8, x, y).cut(cyl(2.6, 0, 40, x, y)) for (x, y) in BOSS]


def feet():
    return [cyl(8.4, -0.6, 0.8, x, y).faces("<Z").edges().fillet(0.5)
            for (x, y) in [(-55, -26), (-55, 26), (55, -26), (55, 26)]]


def cal_standards():
    """Калібрувальні заглушки OPEN і LOAD 50 Ом (SMA-штекер), на ланцюжку."""
    out = []
    for i, nm in enumerate(["OPEN", "LOAD"]):
        y = -10 + i * 20
        z = 4.5
        x0 = 0.0
        nut = hex_x(7.9, x0, x0 + 5.0, y, z)
        body = cyl_x(8.0, x0 + 5.0, x0 + 13.0, y, z)
        band = cyl_x(8.3, x0 + 9.0, x0 + 11.0, y, z)
        out.append((nm, nut.union(body), band))
    return out


# ---------------- збірка ----------------
def build():
    P = []

    def add(name, shape, color, kind, explode, group):
        P.append(dict(name=name, shape=shape, color=color, kind=kind, explode=explode, group=group))

    E_BOT, E_BAT, E_PCB, E_DISP, E_TOP, E_LENS, E_CTRL = -48, -20, 0, 26, 56, 72, 82
    add("bottom_shell", bottom_shell(), "shell_bot", "print", (0, 0, E_BOT), "Нижня частина корпусу")
    for i, f in enumerate(feet()):
        add(f"foot{i}", f, "rubber", "buy", (0, 0, E_BOT - 12), "Гумові ніжки")
    for i, s in enumerate(screws()):
        add(f"screw{i}", s, "metal_dark", "buy", (0, 0, E_BOT - 30), "Гвинти M3×20")
    bat, wire = battery()
    add("battery", bat, "battery", "buy", (0, 0, E_BAT), "Акумулятор 1S 2000 мА·год")
    add("battery_wire", wire, "red", "buy", (0, 0, E_BAT), "Акумулятор 1S 2000 мА·год")

    add("pcb", pcb_board(), "pcb", "pcb", (0, 0, E_PCB), "Основна плата")
    add("pcb_silk", silk(), "white", "pcb", (0, 0, E_PCB), "Основна плата")
    for n, s, c in components():
        add(n, s, c, "pcb", (0, 0, E_PCB), "Основна плата")
    for tag, x_edge, y, tl in [("ant", PCB_X, JACK_ANT_Y, 10.0)]:
        sp = sma_edge(x_edge, y, tl)
        add(f"sma_{tag}", sp["gold"], "gold", "buy", (0, 0, E_PCB), "Роз'єм SMA ANT")
        add(f"sma_{tag}_ptfe", sp["ptfe"], "white", "buy", (0, 0, E_PCB), "Роз'єм SMA ANT")
        add(f"sma_{tag}_nut", sp["nut"], "gold", "buy", (26, 0, E_PCB), "Роз'єм SMA ANT")
    sp = sma_edge(NOTCH[0], JACK_VTX_Y, 0.8, nut=False)  # крайове гніздо в кінці вирізу
    add("sma_att_pcb", sp["gold"], "gold", "buy", (0, 0, E_PCB), "Основна плата")

    blk, gold, ptfe, nut, ring = attenuator()
    E_ATT = (0, -0, -12)
    add("att_body", blk, "anodized", "buy", E_ATT, "Атенюатор 40 дБ 5 Вт")
    add("att_gold", gold, "gold", "buy", E_ATT, "Атенюатор 40 дБ 5 Вт")
    add("att_ptfe", ptfe, "white", "buy", E_ATT, "Атенюатор 40 дБ 5 Вт")
    add("att_ring", ring, "red", "buy", E_ATT, "Атенюатор 40 дБ 5 Вт")
    add("att_nut", nut, "gold", "buy", (26, 0, -12), "Атенюатор 40 дБ 5 Вт")

    dp, dg, df = display_module()
    add("disp_pcb", dp, "pcb_dark", "buy", (0, 0, E_DISP), "Дисплей 2.0\" IPS")
    add("disp_glass", dg, "glass_black", "buy", (0, 0, E_DISP), "Дисплей 2.0\" IPS")
    add("disp_fpc", df, "fpc", "buy", (0, 0, E_DISP), "Дисплей 2.0\" IPS")
    for i, s in enumerate(inserts()):
        add(f"insert{i}", s, "brass", "buy", (0, 0, E_TOP - 8), "Термовставки M3")
    add("light_pipe", light_pipe(), "clear", "print", (0, 0, E_TOP - 10), "Світловод")
    add("top_shell", top_shell(), "shell_top", "print", (0, 0, E_TOP), "Верхня частина корпусу")
    add("label_inlays", label_inlays(), "white", "print", (0, 0, E_TOP), "Верхня частина корпусу")
    add("lens", lens(), "clear", "buy", (0, 0, E_LENS), "Захисне скло 1 мм")
    add("knob", knob(), "knob", "print", (0, 0, E_CTRL), "Ручка енкодера")
    for i, (x, y) in enumerate(BTNS):
        add(f"button{i}", button_cap(x, y), "orange", "print", (0, 0, E_CTRL), "Кнопки")
    for nm, b, sx, sy in bumpers():
        add(nm, b, "orange", "print", (sx * 58, sy * 8, -48), "Бампери TPU")
    return P


if __name__ == "__main__":
    import time
    t = time.time()
    parts = build()
    for p in parts:
        v = p["shape"].val()
        assert v.isValid(), p["name"]
    print(len(parts), "parts OK in", round(time.time() - t, 1), "s")
