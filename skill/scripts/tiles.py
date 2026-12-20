# -*- coding: utf-8 -*-
"""一次裁多块图（读尺寸时把 6~8 个局部图一次全出，别一块一块来）。

用法：
  python tiles.py 图纸.pdf 输出目录 "顶:x300,y85,x780,y150" "左:x180,y180,x330,y420" ...
  python tiles.py 图纸.pdf 输出目录 --dpi 1400 --list tiles.txt      # 每行 name:x0,y0,x1,y1[:cw|ccw]
  python tiles.py 图纸.pdf 输出目录 --auto                          # 自动出 6 块标准分区（A3 横图）

坐标是 PDF pt、y 向下。后缀 :cw / :ccw 会把这块图旋转（读 90° 竖排标注用）。
"""
import argparse
import os
import sys


AUTO = {
    "顶部尺寸": (280, 85, 620, 175),
    "左下": (180, 180, 340, 440),
    "右下直径": (470, 150, 700, 420),
    "底部尺寸": (290, 460, 520, 620),
    "右侧视图": (850, 120, 1170, 500),
    "标题栏": (650, 680, 1190, 840),
}


def parse(item):
    name, rest = item.split(":", 1)
    parts = rest.split(",")
    box = tuple(float(x) for x in parts[:4])
    rot = parts[4] if len(parts) > 4 else None
    return name, box, rot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("outdir")
    ap.add_argument("tiles", nargs="*")
    ap.add_argument("--dpi", type=int, default=1200)
    ap.add_argument("--list", default=None)
    ap.add_argument("--auto", action="store_true")
    a = ap.parse_args()

    import pymupdf
    doc = pymupdf.open(a.pdf)
    pg = doc[0]
    os.makedirs(a.outdir, exist_ok=True)

    items = []
    if a.list:
        for line in open(a.list, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#"):
                items.append(line)
    items.extend(a.tiles)
    if a.auto:
        items.extend("%s:%g,%g,%g,%g" % (k, *v) for k, v in AUTO.items())
    if not items:
        raise SystemExit("没有要裁的块")

    from PIL import Image
    for it in items:
        name, box, rot = parse(it)
        clip = pymupdf.Rect(*box)
        pix = pg.get_pixmap(dpi=a.dpi, clip=clip)
        out = os.path.join(a.outdir, "t_%s.png" % name)
        if rot:
            tmp = out + ".raw.png"
            pix.save(tmp)
            im = Image.open(tmp)
            im.rotate(-90 if rot == "cw" else 90, expand=True).save(out)
            os.remove(tmp)
        else:
            pix.save(out)
        print(out, pix.width, pix.height)


if __name__ == "__main__":
    main()
