"""밥톨이 Lv.1(삼각김밥)을 고해상도로 새로 그린다. 원본(180px 일러스트)을 보고 같은 모양으로 그렸다.

python draw_bobtori.py <내보낼 png> [크기=2048]
좌표는 1000x1000 기준이고, 4배 크게 그린 뒤 줄여서 테두리가 매끈하다.
"""
import math
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SS = 4  # 크게 그리는 배율 (매끈한 테두리)

LINE = (88, 56, 34, 255)        # 갈색 테두리
RICE = (255, 252, 244, 255)     # 밥
RICE_SHADE = (240, 228, 210)    # 밥 아래쪽 그늘
BAND = (233, 102, 47, 255)      # 머리띠 주황
BAND_DARK = (196, 74, 30, 255)
NORI = (58, 68, 55, 255)        # 김
NORI_LIGHT = (84, 96, 78, 255)
CHEEK = (246, 160, 150, 170)
MOUTH = (84, 40, 30, 255)
TONGUE = (240, 128, 120, 255)
FOOT = (112, 66, 38, 255)
SPARK = (238, 138, 52, 255)


def _hull(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _blob(circles, grow=0.0):
    """원 여러 개를 감싸는 둥근 모양 (삼각김밥 몸통)."""
    pts = []
    for cx, cy, r in circles:
        for i in range(180):
            a = 2 * math.pi * i / 180
            pts.append((round(cx + (r + grow) * math.cos(a), 3), round(cy + (r + grow) * math.sin(a), 3)))
    return _hull(pts)


class Canvas:
    def __init__(self, size):
        self.size = size
        self.k = size * SS / 1000
        self.img = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))

    def p(self, *xy):
        return [v * self.k for v in xy]

    def layer(self):
        return Image.new("RGBA", self.img.size, (0, 0, 0, 0))

    def add(self, layer, clip=None):
        if clip is not None:
            a = ImageChops.multiply(layer.getchannel("A"), clip)
            layer.putalpha(a)
        self.img.alpha_composite(layer)

    def ellipse(self, d, cx, cy, rx, ry, fill, outline=None, width=0):
        d.ellipse(self.p(cx - rx, cy - ry, cx + rx, cy + ry), fill=fill,
                  outline=outline, width=round(width * self.k) if width else 0)

    def poly(self, d, pts, fill):
        d.polygon([(x * self.k, y * self.k) for x, y in pts], fill=fill)

    def line(self, d, pts, fill, width):
        w = width * self.k
        xy = [(x * self.k, y * self.k) for x, y in pts]
        d.line(xy, fill=fill, width=round(w), joint="curve")
        for x, y in (xy[0], xy[-1]):  # 둥근 끝
            d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=fill)

    def done(self):
        return self.img.resize((self.size, self.size), Image.LANCZOS)


BODY = [(494, 405, 262), (300, 690, 205), (700, 684, 205)]   # 넓고 통통하게, 머리 끝은 둥글게
OUT = 17  # 테두리 두께


def draw(size=2048):
    c = Canvas(size)

    # 바닥 그림자
    L = c.layer(); d = ImageDraw.Draw(L)
    c.ellipse(d, 505, 945, 320, 36, (120, 110, 100, 70))
    c.add(L.filter(ImageFilter.GaussianBlur(6 * c.k)))

    # 발
    L = c.layer(); d = ImageDraw.Draw(L)
    for fx in (385, 625):
        c.ellipse(d, fx, 905, 70, 46, LINE)
        c.ellipse(d, fx, 903, 57, 34, FOOT)
    c.add(L)

    # 팔 (몸통 뒤)
    L = c.layer(); d = ImageDraw.Draw(L)
    for ax, ay, rx, ry in ((96, 690, 46, 56), (908, 676, 46, 56)):
        c.ellipse(d, ax, ay, rx + OUT, ry + OUT, LINE)
        c.ellipse(d, ax, ay, rx, ry, RICE)
    c.add(L)

    # 몸통: 테두리 → 밥
    L = c.layer(); d = ImageDraw.Draw(L)
    c.poly(d, _blob(BODY, OUT), LINE)
    c.add(L)
    mask = Image.new("L", c.img.size, 0)
    c.poly(ImageDraw.Draw(mask), _blob(BODY), 255)
    L = c.layer(); d = ImageDraw.Draw(L)
    c.poly(d, _blob(BODY), RICE)
    c.add(L)

    # 밥 그늘 (아래쪽·오른쪽이 살짝 어둡게)
    L = c.layer(); d = ImageDraw.Draw(L)
    c.ellipse(d, 540, 900, 500, 170, RICE_SHADE + (170,))
    c.ellipse(d, 910, 680, 120, 240, RICE_SHADE + (120,))
    c.add(L.filter(ImageFilter.GaussianBlur(45 * c.k)), clip=mask)

    # 머리띠 (몸통 안으로 잘림, 왼쪽이 살짝 낮게)
    def edge(y_left, y_right):   # 가운데가 살짝 위로 휘는 머리띠 선
        return [(x, y_left + (y_right - y_left) * x / 1000 - 28 * math.sin(math.pi * x / 1000)) for x in range(0, 1001, 50)]
    top, bottom, shade = edge(392, 300), edge(508, 416), edge(482, 390)
    L = c.layer(); d = ImageDraw.Draw(L)
    c.poly(d, top + bottom[::-1], BAND)
    c.poly(d, shade + bottom[::-1], BAND_DARK)   # 아래 그늘
    c.line(d, top, LINE, 12)
    c.line(d, bottom, LINE, 12)
    c.add(L, clip=mask)

    # 김 (아래를 감쌈, 몸통 안으로 잘림)
    L = c.layer(); d = ImageDraw.Draw(L)
    d.rounded_rectangle(c.p(372, 652, 708, 1000), radius=round(40 * c.k), fill=LINE)
    d.rounded_rectangle(c.p(385, 665, 695, 1000), radius=round(32 * c.k), fill=NORI)
    for i, (x, y, r) in enumerate([(430, 720, 9), (520, 760, 7), (630, 705, 8), (660, 800, 9), (450, 830, 8), (570, 860, 7), (410, 780, 6)]):
        c.ellipse(d, x, y, r, r * 0.7, NORI_LIGHT)
    c.add(L, clip=mask)

    # 얼굴
    L = c.layer(); d = ImageDraw.Draw(L)
    c.ellipse(d, 318, 622, 55, 36, CHEEK)
    c.ellipse(d, 706, 606, 55, 36, CHEEK)
    c.add(L.filter(ImageFilter.GaussianBlur(4 * c.k)))
    L = c.layer(); d = ImageDraw.Draw(L)
    for ex, ey in ((398, 575), (618, 560)):
        c.ellipse(d, ex, ey, 27, 33, (40, 26, 20, 255))
        c.ellipse(d, ex + 8, ey - 12, 9, 10, (255, 255, 255, 255))
    # 웃는 입 (위가 평평한 반원) + 혀
    d.chord(c.p(452, 545, 572, 665), 0, 180, fill=MOUTH)
    tongue = c.layer(); td = ImageDraw.Draw(tongue)
    c.ellipse(td, 512, 650, 36, 24, TONGUE)
    mouth_mask = Image.new("L", c.img.size, 0)
    ImageDraw.Draw(mouth_mask).chord(c.p(452, 545, 572, 665), 0, 180, fill=255)
    c.add(L)
    c.add(tongue, clip=mouth_mask)

    # 머리띠 매듭과 꼬리 (몸통 왼쪽 밖으로)
    L = c.layer(); d = ImageDraw.Draw(L)
    tails = [[(118, 448), (8, 382), (0, 440), (96, 475)], [(118, 462), (24, 530), (66, 568), (140, 490)]]
    for t in tails:
        cx = sum(x for x, _ in t) / 4
        cy = sum(y for _, y in t) / 4
        big = [(cx + (x - cx) * 1.16, cy + (y - cy) * 1.2) for x, y in t]
        c.poly(d, big, LINE)
    for t in tails:
        c.poly(d, t, BAND)
    c.line(d, [(22, 402), (92, 450)], BAND_DARK, 7)
    c.line(d, [(44, 532), (112, 482)], BAND_DARK, 7)
    c.ellipse(d, 122, 462, 56, 52, LINE)
    c.ellipse(d, 122, 462, 42, 38, BAND)
    c.ellipse(d, 130, 470, 20, 16, BAND_DARK)
    c.add(L)

    # 반짝이는 선 (머리 왼쪽 위)
    L = c.layer(); d = ImageDraw.Draw(L)
    for (x1, y1, x2, y2) in ((218, 96, 252, 170), (128, 196, 200, 232), (312, 30, 318, 110)):
        c.line(d, [(x1, y1), (x2, y2)], SPARK, 17)
    c.add(L)

    return c.done()


if __name__ == "__main__":
    out = sys.argv[1]
    size = int(sys.argv[2]) if len(sys.argv) > 2 else 2048
    img = draw(size)
    img.save(out, optimize=True)
    print("그렸어요:", out, img.size)
