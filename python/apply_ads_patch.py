"""팀원 앱 public/index.html 에 광고를 끼우는 두 곳을 고친다. 여러 번 돌려도 한 번만 고친다.

python apply_ads_patch.py [index.html 경로]   (기본: public/index.html)

1) <script src="config.js"></script> 앞에 <script src="ads.js"></script>
2) 지도 가게 목록 두 곳: n.all.map(row) / list.map(row) -> HonbapAds.mix(..., 기준점)
"""
import os
import sys

TAG = '<script src="ads.js"></script>'
CHANGES = [
    ('<script src="config.js"></script>', TAG + '\n<script src="config.js"></script>'),
    ("n.all.map(row).join('')",
     "(window.HonbapAds?HonbapAds.mix(n.all.map(row),n.c):n.all.map(row)).join('')"),
    ("$('#mapList').innerHTML=list.map(row).join('')",
     "$('#mapList').innerHTML=(window.HonbapAds?HonbapAds.mix(list.map(row),a):list.map(row)).join('')"),
]


def patch(html):
    if TAG in html:
        return html, False
    for old, new in CHANGES:
        if html.count(old) != 1:
            raise SystemExit(f"index.html 에서 고칠 곳을 정확히 한 번 찾지 못했어요: {old!r}\n"
                             "앱이 바뀌었으면 INTEGRATION.md 의 '직접 고치기'를 보고 손으로 고쳐 주세요.")
        html = html.replace(old, new)
    return html, True


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "public", "index.html")
    with open(path, encoding="utf-8") as f:
        html = f.read()
    new, changed = patch(html)
    if not changed:
        print("이미 고쳐져 있어요.")
        return
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(new)
    print(f"고쳤어요: {path}")


if __name__ == "__main__":
    main()
