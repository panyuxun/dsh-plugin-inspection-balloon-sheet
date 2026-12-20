# -*- coding: utf-8 -*-
"""给图纸裁剪区域套上带坐标标注的网格，用来「目测读出 PDF 坐标」。

文字是曲线的图纸没法靠 get_text 定位尺寸，气泡坐标只能靠看图。
网格标的是 **PDF 坐标（pt）**，直接抄进 balloons.json 即可。

用法：
    python grid_overlay.py 图纸.pdf 240 170 340 470 -o chk.png
    python grid_overlay.py 图纸.pdf 150 100 800 570 --step 20 --dpi 300 --zoom 1.6
"""
import argparse


def main():
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont

    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("x0", type=float)
    ap.add_argument("y0", type=float)
    ap.add_argument("x1", type=float)
    ap.add_argument("y1", type=float)
    ap.add_argument("-o", "--out", default="grid.png")
    ap.add_argument("--dpi", type=int, default=400)
    ap.add_argument("--step", type=float, default=10, help="网格间距(pt)")
    ap.add_argument("--zoom", type=float, default=1.0, help="输出图片放大倍数")
    a = ap.parse_args()

    doc = pymupdf.open(a.pdf)
    pg = doc[0]
    clip = pymupdf.Rect(a.x0, a.y0, a.x1, a.y1)
    pix = pg.get_pixmap(clip=clip, dpi=a.dpi)
    tmp = a.out + ".base.png"
    pix.save(tmp)
    im = Image.open(tmp).convert("RGB")
    if a.zoom != 1.0:
        im = im.resize((int(im.width * a.zoom), int(im.height * a.zoom)), Image.LANCZOS)
        pix_w = im.width / a.zoom
    else:
        pix_w = im.width
    s = pix_w / (a.x1 - a.x0)     # px per pt（基于缩放前像素）
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 13)
    except Exception:
        f = ImageFont.load_default()

    x = a.x0
    while x <= a.x1:
        px = (x - a.x0) * s * a.zoom
        major = abs((x / 20) - round(x / 20)) < 1e-6
        d.line([(px, 0), (px, im.height)], fill=(255, 120, 120) if major else (205, 205, 255), width=1)
        if major:
            d.text((px + 1, 1), "%d" % round(x), fill=(190, 0, 0), font=f)
        x += a.step
    y = a.y0
    while y <= a.y1:
        py = (y - a.y0) * s * a.zoom
        major = abs((y / 20) - round(y / 20)) < 1e-6
        d.line([(0, py), (im.width, py)], fill=(255, 120, 120) if major else (205, 205, 255), width=1)
        if major:
            d.text((1, py), "%d" % round(y), fill=(190, 0, 0), font=f)
        y += a.step
    im.save(a.out)
    print("saved", a.out, im.size, "  (网格标注 = PDF pt 坐标)")


if __name__ == "__main__":
    main()
