"""Мокап екрана пристрою (2.0" IPS 240×320, рендер у 2× для текстури)."""
import math
from PIL import Image, ImageDraw, ImageFont

F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FM = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

BG = (12, 14, 18)
CARD = (26, 30, 38)
TXT = (232, 236, 242)
DIM = (140, 150, 165)
OK = (46, 204, 113)
WARN = (255, 176, 32)
ACC = (255, 122, 26)


def f(path, s):
    return ImageFont.truetype(path, s)


def swr(fq, f0=5729.0):
    # модель КСХ антени (резонанс поблизу f0)
    x = (fq - f0) / 230.0
    gamma = 0.06 + 0.55 * (1 - math.exp(-x * x * 1.6))
    return (1 + gamma) / (1 - gamma)


def make(path, s=2):
    w, h = 240 * s, 320 * s
    im = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(im)
    # статус-бар
    d.text((8 * s, 5 * s), "VTX + ANT", font=f(FB, 12 * s), fill=TXT)
    d.text((112 * s, 6 * s), "Дрон #A-217", font=f(F, 10 * s), fill=DIM)
    d.rectangle([206 * s, 7 * s, 230 * s, 17 * s], outline=DIM, width=s)
    d.rectangle([231 * s, 10 * s, 233 * s, 14 * s], fill=DIM)
    d.rectangle([208 * s, 9 * s, 224 * s, 15 * s], fill=OK)
    # PASS
    d.rounded_rectangle([8 * s, 24 * s, 232 * s, 64 * s], radius=8 * s, fill=(18, 64, 40))
    d.text((18 * s, 31 * s), "✓ ПРИДАТНИЙ", font=f(FB, 21 * s), fill=OK)
    # картки вимірювань
    rows = [("ПОТУЖНІСТЬ", "29.7 dBm", "933 мВт  · ціль 1 Вт", OK),
            ("ЧАСТОТА", "5658 MHz", "R1 · відхил. −0.4 MHz", OK),
            ("АНТЕНА КСХ", "1.32", "@5658 · RL −17.2 dB", OK)]
    y = 72
    for t, v, sub, c in rows:
        d.rounded_rectangle([8 * s, y * s, 232 * s, (y + 44) * s], radius=6 * s, fill=CARD)
        d.rectangle([8 * s, (y + 6) * s, 11 * s, (y + 38) * s], fill=c)
        d.text((18 * s, (y + 5) * s), t, font=f(FB, 9 * s), fill=DIM)
        d.text((18 * s, (y + 17) * s), v, font=f(FM, 18 * s), fill=TXT)
        d.text((118 * s, (y + 22) * s), sub, font=f(F, 8 * s), fill=DIM)
        y += 49
    # графік КСХ
    gx0, gy0, gx1, gy1 = 22, 222, 230, 296
    d.rounded_rectangle([8 * s, 218 * s, 232 * s, 314 * s], radius=6 * s, fill=CARD)
    d.text((14 * s, 221 * s), "КСХ 5.6–6.0 ГГц", font=f(FB, 8 * s), fill=DIM)
    gy0 = 234
    for vv in (1.0, 1.5, 2.0, 3.0):
        yy = gy1 - (vv - 1.0) / 2.0 * (gy1 - gy0)
        d.line([gx0 * s, yy * s, gx1 * s, yy * s], fill=(48, 54, 66), width=1)
        d.text((10 * s, (yy - 5) * s), f"{vv:g}", font=f(F, 7 * s), fill=DIM)
    yy2 = gy1 - (2.0 - 1.0) / 2.0 * (gy1 - gy0)
    d.line([gx0 * s, yy2 * s, gx1 * s, yy2 * s], fill=(120, 60, 30), width=s)
    pts = []
    for i in range(121):
        fq = 5600 + i * 400 / 120
        v = min(swr(fq), 3.0)
        pts.append(((gx0 + (gx1 - gx0) * i / 120) * s, (gy1 - (v - 1) / 2 * (gy1 - gy0)) * s))
    d.line(pts, fill=ACC, width=2 * s, joint="curve")
    mx = gx0 + (gx1 - gx0) * (5658 - 5600) / 400
    mv = swr(5658)
    my = gy1 - (mv - 1) / 2 * (gy1 - gy0)
    d.line([mx * s, gy0 * s, mx * s, gy1 * s], fill=(90, 200, 255), width=s)
    d.ellipse([(mx - 3) * s, (my - 3) * s, (mx + 3) * s, (my + 3) * s], fill=(90, 200, 255))
    for fq, lab in ((5600, "5.6"), (5800, "5.8"), (6000, "6.0")):
        xx = gx0 + (gx1 - gx0) * (fq - 5600) / 400
        d.text(((xx - 6) * s, (gy1 + 3) * s), lab, font=f(F, 7 * s), fill=DIM)
    im.save(path)
    return path


if __name__ == "__main__":
    make("/tmp/rfd/out/screen_ui.png")
