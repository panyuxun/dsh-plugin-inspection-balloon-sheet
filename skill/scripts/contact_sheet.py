# -*- coding: utf-8 -*-
"""把「文字块」一个个裁下来拼成一张图，编号写在格子里 —— 用它读图纸上的字。

为什么需要它：
  CAD 导出的 PDF 文字被炸成曲线，`get_text()` 是空的；textblocks.py 虽然能把
  笔画聚成文字块，但旋转的尺寸文字会被拆成**一个字符一个框**（Ø79.2 +0.1/0 会
  散成 7 个块），叠在剖面线上的小字（Ø5、20°、2）还会和剖面线粘成一个大块或
  直接被尺寸过滤掉。
  肉眼看图纸看不出「第 37 号块到底是哪个字」——所以把这些块按原样裁下来、编号、
  拼到一张图上，一眼就能把「块编号 ↔ 实际标注」对上。

用法：
    python contact_sheet.py 图纸.pdf -o contact.png            # 全部文字块
    python contact_sheet.py 图纸.pdf -o contact.png --cluster 10
    python contact_sheet.py 图纸.pdf -o contact.png --region 190,85,700,665

输出：
    contact.png      带编号的拼图（编号 = blocks.json 里的下标）
    blocks.json      全部文字块 [[x0,y0,x1,y1], ...]
    clusters.json    （加 --cluster 时）文字簇 [[序号, [x0,y0,x1,y1], 块数], ...]

坐标全部是 PDF pt、y 向下。
"""
import argparse
import json
import os
import sys


def fix_stdout():
    """GBK 控制台 print 不出去 Ø（U+00D8）会抛 UnicodeEncodeError，这里降级成 ?"""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass


def is_arrow(b):
    """尺寸线端点的实心箭头：窄而高，不是字。"""
    w, h = b[2] - b[0], b[3] - b[1]
    return w <= 4.2 and h >= 9.0


def cluster(blocks, pad):
    """把挨得近的块并成文字簇（并查集式，反复合并到稳定）。"""
    groups = [[b] for b in blocks]
    changed = True
    while changed:
        changed = False
        out = []
        while groups:
            c = groups.pop(0)
            cb = [min(x[0] for x in c), min(x[1] for x in c),
                  max(x[2] for x in c), max(x[3] for x in c)]
            for i, o in enumerate(out):
                ob = [min(x[0] for x in o), min(x[1] for x in o),
                      max(x[2] for x in o), max(x[3] for x in o)]
                if not (cb[2] + pad < ob[0] or ob[2] + pad < cb[0]
                        or cb[3] + pad < ob[1] or ob[3] + pad < cb[1]):
                    out[i] = o + c
                    changed = True
                    break
            else:
                out.append(c)
        groups = out
    res = []
    for g in groups:
        bb = [min(x[0] for x in g), min(x[1] for x in g),
              max(x[2] for x in g), max(x[3] for x in g)]
        res.append([round(v, 1) for v in bb] + [len(g)])
    res.sort(key=lambda t: (round(t[1] / 20), t[0]))
    return res


def main():
    fix_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("-o", "--out", default="contact.png")
    ap.add_argument("--json", default=None, help="blocks.json 输出路径（默认与 -o 同目录）")
    ap.add_argument("--region", default=None, help="只取这个区域 x0,y0,x1,y1（pt）")
    ap.add_argument("--cluster", type=float, default=0.0,
                    help=">0 时额外输出文字簇（并簇阈值 pt，建议 10）")
    ap.add_argument("--keep-arrows", action="store_true", help="保留箭头块（默认过滤）")
    ap.add_argument("--dpi", type=int, default=700, help="单块裁图分辨率，默认 700")
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--cell", default="330x140", help="格子像素 WxH")
    a = ap.parse_args()

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from textblocks import blocks as get_blocks
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont

    pg = pymupdf.open(a.pdf)[0]
    bl = get_blocks(a.pdf)
    if a.region:
        x0, y0, x1, y1 = [float(v) for v in a.region.split(",")]
        bl = [b for b in bl if x0 <= (b[0] + b[2]) / 2 <= x1 and y0 <= (b[1] + b[3]) / 2 <= y1]
    if not a.keep_arrows:
        bl = [b for b in bl if not is_arrow(b)]

    base = os.path.dirname(os.path.abspath(a.out))
    jp = a.json or os.path.join(base, "blocks.json")
    json.dump(bl, open(jp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    items = [(i, b) for i, b in enumerate(bl)]
    if a.cluster > 0:
        cl = cluster(bl, a.cluster)
        cp = os.path.join(base, "clusters.json")
        json.dump([[i, c[:4], c[4]] for i, c in enumerate(cl)],
                  open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        items = [(i, c[:4]) for i, c in enumerate(cl)]
        print("文字块 %d -> 文字簇 %d  (%s)" % (len(bl), len(cl), cp))
    else:
        print("文字块 %d 个  (%s)" % (len(bl), jp))

    cw, ch = [int(v) for v in a.cell.lower().split("x")]
    cols = a.cols
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw, rows * ch), "white")
    dr = ImageDraw.Draw(sheet)
    try:
        fnt = ImageFont.truetype("arial.ttf", 22)
    except Exception:
        fnt = ImageFont.load_default()

    for k, (idx, bb) in enumerate(items):
        x0, y0 = max(0, bb[0] - 7), max(0, bb[1] - 7)
        x1, y1 = bb[2] + 7, bb[3] + 7
        pix = pg.get_pixmap(dpi=a.dpi, clip=pymupdf.Rect(x0, y0, x1, y1))
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        sc = min((cw - 8) / im.width, (ch - 32) / im.height)
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))),
                       Image.LANCZOS)
        cx, cy = (k % cols) * cw, (k // cols) * ch
        dr.rectangle([cx, cy, cx + cw - 1, cy + ch - 1], outline="black")
        dr.text((cx + 4, cy + 2), str(idx), fill="red", font=fnt)
        sheet.paste(im, (cx + 4, cy + 30))

    sheet.save(a.out)
    print("->", a.out, sheet.size)
    print("用法：看拼图记下「气泡号 -> 编号」，再写 items.json（供 place2.py 用）")


if __name__ == "__main__":
    main()
