"""혼밥 밥친구 앱 아이콘 만들기: 앱 캐릭터 '밥톨이' Lv.1(삼각김밥) 그림으로 휴대폰 홈 화면 아이콘을 만든다.

python make_icons.py <밥톨이 그림.png> <내보낼 폴더>
만드는 것: icon-1024.png, apple-touch-icon.png(180), icon-192.png, icon-512.png, icon-maskable-512.png, favicon-32.png, favicon.ico,
          preview.png(홈 화면 미리보기)
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

TOP, BOTTOM = (255, 246, 236), (250, 214, 186)   # 크림 → 살구 (앱 --bg, --brand-soft 톤)
BRAND = (184, 67, 15)                           # 앱 --brand


def background(size):
    img = Image.new("RGB", (size, size))
    d = ImageDraw.Draw(img)
    for y in range(size):
        t = y / (size - 1)
        d.line([(0, y), (size, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
    # 캐릭터 뒤 은은한 빛
    glow = Image.new("L", (size, size), 0)
    ImageDraw.Draw(glow).ellipse([size * 0.12, size * 0.10, size * 0.88, size * 0.86], fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(size * 0.08))
    img.paste(Image.new("RGB", (size, size), (255, 252, 247)), (0, 0), glow)
    return img


def character(src, width):
    """그림을 width 폭으로. 작은 원본을 키울 때는 살짝 선명하게."""
    h = round(src.height * width / src.width)
    out = src.resize((width, h), Image.LANCZOS)
    if width > src.width:
        rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
        rgb.putalpha(out.getchannel("A"))
        out = rgb
    return out


def icon(src, size, scale, transparent=False):
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0)) if transparent else background(size).convert("RGBA")
    ch = character(src, round(size * scale))
    x = (size - ch.width) // 2
    y = (size - ch.height) // 2 + round(size * 0.02)   # 발이 있어서 살짝 아래로
    shadow = Image.new("L", (size, size), 0)
    ImageDraw.Draw(shadow).ellipse([size * 0.30, y + ch.height * 0.90, size * 0.70, y + ch.height * 1.00], fill=60)
    if not transparent:
        base.paste(Image.new("RGBA", (size, size), (150, 80, 40, 255)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(size * 0.02)))
    base.alpha_composite(ch, (x, y))
    return base


def rounded(img, radius):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius, fill=255)
    out = img.copy()
    out.putalpha(mask)
    return out


def font(size):
    for name in ("malgunbd.ttf", "malgun.ttf", "AppleSDGothicNeo.ttc", "NotoSansKR-Bold.otf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def preview(icon512, out):
    """휴대폰 홈 화면처럼 보여 주는 미리보기 (아이폰식 둥근 모서리 / 안드로이드식 동그라미)."""
    W, H = 900, 520
    img = Image.new("RGB", (W, H), (36, 40, 58))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(round(46 + 40 * t), round(52 + 20 * t), round(84 + 30 * t)))
    f, small = font(30), font(22)
    d.text((40, 28), "홈 화면에서 보이는 모습", font=f, fill=(255, 255, 255))
    spots = [(120, "iPhone"), (380, "Android"), (640, "작게 (알림·탭)")]
    for i, (x, label) in enumerate(spots):
        size = 150 if i < 2 else 90
        y = 140 + (150 - size) // 2
        ic = icon512.resize((size, size), Image.LANCZOS)
        if i == 1:  # 안드로이드: 동그라미로 잘림
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
            ic.putalpha(mask)
        else:
            ic = rounded(ic, round(size * 0.225))
        img.paste(ic, (x, y), ic)
        d.text((x + size // 2, 320), "혼밥 밥친구", font=small, fill=(255, 255, 255), anchor="mm")
        d.text((x + size // 2, 352), label, font=font(18), fill=(200, 205, 225), anchor="mm")
    d.text((40, 450), "캐릭터: 앱의 '밥톨이' Lv.1 (삼각김밥) · 배경: 앱 색 (크림 → 살구)", font=font(20), fill=(220, 224, 240))
    img.save(out)


def main():
    src = Image.open(sys.argv[1]).convert("RGBA")
    src = src.crop(src.getbbox())
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    icon(src, 1024, 0.80).convert("RGB").save(os.path.join(out, "icon-1024.png"), optimize=True)   # 앱스토어·인쇄용 큰 판
    icon(src, 180, 0.80).convert("RGB").save(os.path.join(out, "apple-touch-icon.png"), optimize=True)
    icon(src, 192, 0.80).save(os.path.join(out, "icon-192.png"), optimize=True)
    big = icon(src, 512, 0.80)
    big.save(os.path.join(out, "icon-512.png"), optimize=True)
    # 안드로이드가 동그라미·물방울 모양으로 잘라도 캐릭터가 안 잘리게 (안쪽 80% 안에)
    icon(src, 512, 0.62).convert("RGB").save(os.path.join(out, "icon-maskable-512.png"), optimize=True)
    fav = icon(src, 64, 0.92)
    fav.resize((32, 32), Image.LANCZOS).save(os.path.join(out, "favicon-32.png"), optimize=True)
    fav.save(os.path.join(out, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
    preview(big, os.path.join(out, "preview.png"))
    print("만들었어요:", ", ".join(sorted(os.listdir(out))))


if __name__ == "__main__":
    main()
