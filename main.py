import math
import os
import struct
import zlib

W = 1024
H = 1024
BUF = bytearray(W * H * 3)

# Palette
INK = (43, 24, 18)
TEAL_D = (18, 58, 62)
TEAL_L = (38, 105, 104)
WARM = (255, 205, 116)
WOOD_D = (112, 63, 34)
WOOD_L = (184, 116, 62)
ORANGE_D = (205, 105, 28)
ORANGE = (244, 145, 42)
ORANGE_L = (255, 190, 92)
CREAM = (255, 238, 205)
PINK = (244, 130, 145)
RED_D = (145, 35, 38)
RED = (205, 55, 48)
RED_L = (240, 105, 82)
COFFEE_D = (62, 32, 16)
COFFEE = (105, 58, 28)
COFFEE_L = (158, 96, 48)
GOLD = (255, 205, 55)
BLUE = (105, 205, 245)


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def mix(c1, c2, t):
    t = clamp(t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def px(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            BUF[i] = color[0]
            BUF[i + 1] = color[1]
            BUF[i + 2] = color[2]
        else:
            BUF[i] = int(BUF[i] * (1 - alpha) + color[0] * alpha)
            BUF[i + 1] = int(BUF[i + 1] * (1 - alpha) + color[1] * alpha)
            BUF[i + 2] = int(BUF[i + 2] * (1 - alpha) + color[2] * alpha)


def rect(x0, y0, x1, y1, c_top, c_bot=None):
    if c_bot is None:
        c_bot = c_top
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    y0 = max(0, int(y0)); y1 = min(H - 1, int(y1))
    span = max(1, y1 - y0)
    for y in range(y0, y1 + 1):
        c = mix(c_top, c_bot, (y - y0) / span)
        row = bytes(c) * (x1 - x0 + 1)
        i = (y * W + x0) * 3
        BUF[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, color, color2=None, outline=0, alpha=1.0):
    x0 = max(0, int(cx - rx - 2)); x1 = min(W - 1, int(cx + rx + 2))
    y0 = max(0, int(cy - ry - 2)); y1 = min(H - 1, int(cy + ry + 2))
    irx = max(1.0, rx - outline)
    iry = max(1.0, ry - outline)
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        idy = (y - cy) / iry
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            d = dx * dx + dy * dy
            if d <= 1.0:
                if outline:
                    idx = (x - cx) / irx
                    if idx * idx + idy * idy > 1.0:
                        px(x, y, INK, alpha)
                        continue
                if color2 is not None:
                    t = clamp(0.62 * (x - (cx - rx)) / (2 * rx)
                              + 0.38 * (y - (cy - ry)) / (2 * ry))
                    # Pseudo-3D: light from upper left, shade lower right.
                    light = clamp(1.0 - math.sqrt(d))
                    c = mix(color2, color, t)
                    c = mix(c, (255, 255, 255), light * 0.10)
                    px(x, y, c, alpha)
                else:
                    px(x, y, color, alpha)


def rot_ellipse(cx, cy, rx, ry, angle_deg, color, ring=0, alpha=1.0):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    ext = int(math.sqrt(rx * rx + ry * ry)) + 3
    for y in range(max(0, int(cy - ext)), min(H - 1, int(cy + ext)) + 1):
        for x in range(max(0, int(cx - ext)), min(W - 1, int(cx + ext)) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = u * u + v * v
            if d <= 1.0:
                if ring:
                    irx, iry = max(1, rx - ring), max(1, ry - ring)
                    iu = (dx * ca + dy * sa) / irx
                    iv = (-dx * sa + dy * ca) / iry
                    if iu * iu + iv * iv <= 1.0:
                        continue
                px(x, y, color, alpha)


def polygon(points, color, color2=None, alpha=1.0):
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys))); y1 = min(H - 1, int(max(ys)))
    n = len(points)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % n]
            if (y_a <= y < y_b) or (y_b <= y < y_a):
                nodes.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            xa = max(0, int(nodes[i])); xb = min(W - 1, int(nodes[i + 1]))
            for x in range(xa, xb + 1):
                if color2 is not None:
                    px(x, y, mix(color, color2, (y - y0) / max(1, y1 - y0)), alpha)
                else:
                    px(x, y, color, alpha)


def poly_outline(points, width, color=INK):
    for i in range(len(points)):
        thick_line(points[i], points[(i + 1) % len(points)], width, color)


def thick_line(p1, p2, width, color, alpha=1.0):
    x1, y1 = p1; x2, y2 = p2
    r = width / 2.0
    x0 = max(0, int(min(x1, x2) - r - 2)); x1b = min(W - 1, int(max(x1, x2) + r + 2))
    y0 = max(0, int(min(y1, y2) - r - 2)); y1b = min(H - 1, int(max(y1, y2) + r + 2))
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(y0, y1b + 1):
        for x in range(x0, x1b + 1):
            t = clamp(((x - x1) * dx + (y - y1) * dy) / length2)
            ex = x - (x1 + t * dx); ey = y - (y1 + t * dy)
            if ex * ex + ey * ey <= r * r:
                px(x, y, color, alpha)


def curve(points, width, color, alpha=1.0):
    # Catmull-Rom through control points, drawn as thick segments.
    pts = [points[0]] + list(points) + [points[-1]]
    prev = None
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(25):
            t = s / 25.0
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            if prev is not None:
                thick_line(prev, (x, y), width, color, alpha)
            prev = (x, y)


def blob(cx, cy, rx, ry, color, color2=None, alpha=1.0):
    ellipse(cx, cy, rx, ry, color, color2, alpha=alpha)
    ellipse(cx - rx * 0.55, cy + ry * 0.25, rx * 0.45, ry * 0.72, color, color2, alpha=alpha)
    ellipse(cx + rx * 0.58, cy + ry * 0.18, rx * 0.42, ry * 0.68, color, color2, alpha=alpha)
    ellipse(cx + rx * 0.15, cy - ry * 0.42, rx * 0.48, ry * 0.58, color, color2, alpha=alpha)


def pawprint(cx, cy, scale, angle_deg):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def place(ox, oy, rx, ry):
        x = cx + (ox * ca - oy * sa) * scale
        y = cy + (ox * sa + oy * ca) * scale
        rot_ellipse(x, y, rx * scale, ry * scale, angle_deg, COFFEE_D)

    place(0, 12, 30, 24)          # main pad
    place(-34, -16, 13, 18)       # four toes
    place(-12, -30, 13, 19)
    place(12, -30, 13, 19)
    place(34, -16, 13, 18)


def background():
    rect(0, 0, W - 1, 668, TEAL_D, TEAL_L)
    # Warm window, upper left.
    rect(52, 58, 322, 438, (92, 58, 34))
    rect(70, 76, 304, 420, (255, 224, 150), (244, 164, 84))
    ellipse(238, 150, 48, 48, (255, 244, 190))
    polygon([(70, 420), (180, 250), (250, 420)], (255, 196, 112), alpha=0.55)
    rect(178, 76, 194, 420, (92, 58, 34))
    rect(70, 238, 304, 254, (92, 58, 34))
    # Soft shaft of warm light toward the table.
    polygon([(300, 120), (760, 668), (430, 668), (120, 300)],
            (255, 214, 130), alpha=0.13)
    # Wooden table.
    rect(0, 668, W - 1, H - 1, WOOD_L, WOOD_D)
    rect(0, 668, W - 1, 684, (92, 50, 28))
    for i, x in enumerate(range(-160, 1180, 190)):
        thick_line((x, 684), (x - 120, 1024), 5, (96, 54, 30), alpha=0.65)
    for y in (742, 824, 918):
        thick_line((0, y), (1024, y + 10), 4, (128, 74, 40), alpha=0.45)


def draw_spill_and_prints():
    # Ground shadows.
    ellipse(650, 955, 330, 58, (70, 38, 22), alpha=0.45)
    ellipse(245, 862, 250, 52, (70, 38, 22), alpha=0.45)
    # Big coffee puddle spilling toward the viewer.
    blob(292, 892, 272, 80, COFFEE, COFFEE_D)
    blob(300, 884, 225, 58, COFFEE_L, COFFEE, alpha=0.85)
    ellipse(205, 872, 95, 20, (205, 145, 88), alpha=0.55)
    ellipse(390, 918, 70, 14, (205, 145, 88), alpha=0.45)
    for (x, y, r) in [(120, 930, 17), (505, 930, 13), (455, 842, 10), (88, 852, 11)]:
        ellipse(x, y, r, r * 0.55, COFFEE_D)
    # Stream pouring from the mug rim into the puddle.
    polygon([(352, 742), (408, 776), (470, 884), (350, 902), (330, 806)],
             COFFEE, COFFEE_D)
    curve([(372, 770), (408, 824), (420, 878)], 17, COFFEE_L, alpha=0.8)
    # THE EVIDENCE: clear coffee pawprints, mug -> puddle edge -> guilty paw.
    pawprint(438, 950, 0.92, -18)
    pawprint(522, 912, 0.98, 14)
    pawprint(590, 868, 1.02, -12)


def draw_mug():
    # Handle sticking up after the tip-over (dark underlay, then red).
    curve([(205, 612), (222, 512), (292, 486), (322, 606)], 46, INK)
    curve([(205, 612), (222, 512), (292, 486), (322, 606)], 32, RED)
    curve([(222, 520), (258, 498), (298, 522)], 10, RED_L, alpha=0.8)
    # Cylinder body lying on its side.
    body = [(148, 592), (352, 626), (352, 826), (148, 822)]
    polygon(body, RED_L, RED_D)
    ellipse(150, 707, 46, 116, RED_D, RED, outline=7)
    ellipse(150, 707, 24, 82, RED, RED_D)
    # Cream stripe + dots on the body.
    polygon([(205, 602), (248, 610), (248, 824), (205, 823)], CREAM, (232, 205, 165))
    for (x, y) in [(292, 682), (292, 758), (322, 720)]:
        ellipse(x, y, 17, 17, CREAM)
    thick_line((150, 592), (352, 626), 9, INK)
    thick_line((150, 822), (352, 826), 9, INK)
    # Shading sheen along the cylinder.
    curve([(175, 640), (255, 655), (335, 672)], 20, (255, 170, 140), alpha=0.55)
    # Rim facing right, dark coffee inside.
    ellipse(356, 726, 64, 104, CREAM, (222, 196, 158), outline=8)
    ellipse(360, 726, 47, 86, COFFEE_D, COFFEE)
    ellipse(348, 672, 20, 34, COFFEE_L, alpha=0.75)
    # Drips running off the rim.
    curve([(398, 790), (412, 838), (408, 878)], 15, COFFEE_D)
    ellipse(408, 890, 13, 17, COFFEE_D)
    # Steam curls rising from the spill.
    for pts in [[(395, 700), (360, 625), (405, 555), (375, 480)],
                [(455, 820), (425, 745), (468, 675), (440, 605)],
                [(300, 830), (272, 760), (312, 695), (288, 628)]]:
        curve(pts, 15, (255, 246, 226), alpha=0.75)
        curve(pts, 6, (255, 255, 255), alpha=0.8)


def draw_cat():
    # Tail curling around the front right.
    curve([(845, 790), (940, 845), (925, 945), (800, 972)], 74, INK)
    curve([(845, 790), (940, 845), (925, 945), (800, 972)], 58, ORANGE)
    curve([(905, 875), (918, 925), (880, 958)], 20, ORANGE_D)
    # Body: big, upright, pseudo-3D gradient.
    ellipse(652, 648, 262, 318, ORANGE, ORANGE_D, outline=9)
    ellipse(652, 716, 168, 222, CREAM, (238, 205, 160), outline=5)
    ellipse(520, 500, 95, 150, ORANGE_L, alpha=0.45)  # shoulder light
    # Body stripes.
    for pts in [[(452, 560), (505, 585), (520, 630)],
                [(452, 665), (500, 682), (512, 722)],
                [(852, 560), (800, 585), (786, 630)],
                [(852, 665), (805, 682), (794, 722)]]:
        curve(pts, 17, ORANGE_D, alpha=0.85)
    # Feet planted in front.
    ellipse(492, 950, 104, 52, ORANGE, ORANGE_D, outline=8)
    ellipse(812, 950, 104, 52, ORANGE, ORANGE_D, outline=8)
    for x in (462, 512, 782, 832):
        thick_line((x, 922), (x, 962), 7, INK)
    # Wet paw reaching left, toes in the coffee at the puddle's edge.
    curve([(520, 690), (470, 770), (612, 838)], 92, INK)
    curve([(520, 690), (470, 770), (612, 838)], 76, ORANGE)
    ellipse(630, 846, 72, 54, ORANGE, ORANGE_D, outline=8)
    ellipse(606, 872, 58, 30, COFFEE, COFFEE_D)  # coffee-soaked underside
    for (x, y) in [(582, 828), (622, 816), (662, 826)]:
        ellipse(x, y, 15, 19, PINK, outline=4)
        ellipse(x, y + 12, 13, 12, COFFEE_D)    # wet brown toe tips
    curve([(612, 884), (608, 918), (614, 942)], 10, COFFEE_D)  # drip
    ellipse(614, 950, 9, 13, COFFEE_D)
    # Raised paw: "wasn't me".
    curve([(812, 655), (878, 565), (902, 492)], 92, INK)
    curve([(812, 655), (878, 565), (902, 492)], 76, ORANGE)
    ellipse(908, 452, 64, 78, ORANGE, ORANGE_D, outline=8)
    ellipse(908, 478, 34, 27, PINK, outline=4)
    for (x, y) in [(862, 412), (900, 398), (938, 412)]:
        ellipse(x, y, 16, 21, PINK, outline=4)
    curve([(845, 600), (882, 545), (898, 505)], 15, ORANGE_D, alpha=0.8)


def draw_head():
    # Ears flattened sideways in guilt.
    left_ear = [(455, 238), (268, 322), (292, 392), (448, 398)]
    right_ear = [(805, 238), (972, 318), (946, 392), (812, 398)]
    polygon(left_ear, ORANGE, ORANGE_D)
    polygon(right_ear, ORANGE, ORANGE_D)
    poly_outline(left_ear, 9)
    poly_outline(right_ear, 9)
    polygon([(432, 278), (322, 332), (438, 372)], PINK, (216, 96, 112))
    polygon([(828, 278), (934, 330), (822, 372)], PINK, (216, 96, 112))
    # Head.
    ellipse(630, 352, 252, 224, ORANGE_L, ORANGE_D, outline=9)
    ellipse(500, 262, 105, 72, (255, 214, 140), alpha=0.55)  # forehead light
    # Muzzle + chin.
    ellipse(630, 468, 138, 92, CREAM, (240, 210, 168), outline=5)
    # Forehead and cheek stripes.
    for pts in [[(560, 168), (566, 222), (558, 262)],
                [(630, 156), (632, 214), (630, 254)],
                [(700, 168), (694, 222), (702, 262)],
                [(408, 392), (466, 404), (500, 428)],
                [(852, 392), (794, 404), (760, 428)]]:
        curve(pts, 16, ORANGE_D, alpha=0.9)
    # Guilty slanted brows: inner ends raised.
    thick_line((468, 292), (592, 256), 21, INK)
    thick_line((792, 292), (668, 256), 21, INK)
    # Big eyes, pupils side-glancing RIGHT, away from the mug.
    for cx in (536, 724):
        ellipse(cx, 362, 64, 74, (255, 255, 255), (225, 232, 228), outline=7)
        ellipse(cx + 30, 344, 34, 42, (74, 160, 84), (38, 105, 58), outline=4)
        ellipse(cx + 38, 344, 16, 30, (18, 16, 16))
        ellipse(cx + 30, 326, 9, 12, (255, 255, 255))
        # Heavy upper lid pressing down.
        curve([(cx - 60, 330), (cx, 306), (cx + 60, 330)], 13, ORANGE_D)
    # Blush.
    ellipse(462, 452, 46, 26, PINK, alpha=0.55)
    ellipse(798, 452, 46, 26, PINK, alpha=0.55)
    # Nose.
    nose = [(598, 428), (662, 428), (630, 462)]
    polygon(nose, PINK, (214, 92, 110))
    poly_outline(nose, 6)
    ellipse(618, 437, 12, 6, (255, 205, 212))
    # Small whistling mouth, off to the innocent side.
    curve([(630, 462), (640, 484), (656, 492)], 7, INK)
    ellipse(682, 498, 21, 26, (122, 52, 48), outline=6)
    ellipse(682, 510, 12, 11, PINK)
    curve([(716, 478), (736, 498), (730, 522)], 7, INK)  # puffed cheek
    # Whiskers.
    for p1, p2 in [((520, 448), (398, 424)), ((522, 476), (404, 482)),
                   ((740, 448), (862, 424)), ((738, 476), (856, 482))]:
        thick_line(p1, p2, 6, (255, 248, 232))
    # One big sweat drop flying off.
    drop = [(884, 150), (918, 222), (906, 268), (862, 268), (850, 222)]
    polygon(drop, BLUE, (70, 160, 220))
    poly_outline(drop, 6)
    ellipse(872, 232, 11, 20, (225, 248, 255))
    # Ear-fold creases where the flattened ears bend.
    curve([(440, 262), (392, 318), (438, 384)], 10, ORANGE_D, alpha=0.9)
    curve([(820, 262), (868, 318), (822, 384)], 10, ORANGE_D, alpha=0.9)
    # Tilted halo of fake innocence.
    rot_ellipse(638, 96, 182, 44, -13, INK, ring=30)
    rot_ellipse(638, 96, 178, 41, -13, GOLD, ring=24)
    rot_ellipse(638, 90, 178, 41, -13, (255, 236, 150), ring=8, alpha=0.8)
    # Halo sparkles sell the pretend innocence at thumbnail size.
    for (sx, sy, sr) in [(452, 62, 22), (838, 118, 17), (756, 38, 13)]:
        star = [(sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28),
                (sx + sr, sy), (sx + sr * 0.28, sy + sr * 0.28),
                (sx, sy + sr), (sx - sr * 0.28, sy + sr * 0.28),
                (sx - sr, sy), (sx - sr * 0.28, sy - sr * 0.28)]
        polygon(star, (255, 240, 170))
        poly_outline(star, 4)


def main():
    background()
    draw_spill_and_prints()
    draw_cat()
    draw_mug()
    # Re-assert the evidence trail over the puddle edge and table.
    pawprint(438, 950, 0.92, -18)
    pawprint(522, 912, 0.98, 14)
    pawprint(590, 868, 1.02, -12)
    # Wet guilty paw back on top, touching the last print.
    ellipse(638, 838, 70, 52, ORANGE, ORANGE_D, outline=8)
    ellipse(614, 864, 56, 28, COFFEE, COFFEE_D)
    for (x, y) in [(590, 820), (630, 808), (670, 818)]:
        ellipse(x, y, 15, 19, PINK, outline=4)
        ellipse(x, y + 12, 13, 12, COFFEE_D)
    draw_head()

    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    parent = os.path.dirname(os.path.abspath(out))
    os.makedirs(parent, exist_ok=True)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(BUF[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(out, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
