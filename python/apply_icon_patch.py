"""팀원 앱 public/index.html 에 앱 아이콘(밥톨이 삼각김밥) 태그를 넣는다. 여러 번 돌려도 한 번만 넣는다.

python apply_icon_patch.py [index.html 경로]   (기본: public/index.html)
필요한 파일: public/icons/*, public/manifest.webmanifest (이 폴더에 같이 있음)
"""
import os
import sys

MARK = '<link rel="manifest" href="/manifest.webmanifest">'
TAGS = """
<link rel="icon" href="/icons/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/icons/favicon-32.png">
<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png">
""" + MARK + """
<meta name="theme-color" content="#faf6f2">
<meta name="apple-mobile-web-app-title" content="밥친구">
<meta name="mobile-web-app-capable" content="yes">"""
ANCHOR = "<title>혼밥 밥친구</title>"


def patch(html):
    if MARK in html:
        return html, False
    if html.count(ANCHOR) != 1:
        raise SystemExit(f"index.html 에서 {ANCHOR!r} 를 정확히 한 번 찾지 못했어요. <head> 안에 TAGS 를 직접 넣어 주세요.")
    return html.replace(ANCHOR, ANCHOR + TAGS), True


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "public", "index.html")
    with open(path, encoding="utf-8") as f:
        html = f.read()
    new, changed = patch(html)
    if not changed:
        print("이미 넣어져 있어요.")
        return
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(new)
    print(f"아이콘 태그를 넣었어요: {path}")


if __name__ == "__main__":
    main()
