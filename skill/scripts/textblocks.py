# -*- coding: utf-8 -*-
"""从「文字被炸成线段」的 CAD 图里自动提取**尺寸文字块**的位置。

这类 PDF 没有字体（get_text() 为空），每个字符由若干条短线段描边组成。
本脚本把短线段聚成字形，再把字形聚成文字块，从而给出每个尺寸标注的
精确外框——批量做气泡图时，用它替代"靠眼睛在预览图上量坐标"。

用法：
    python textblocks.py 图纸.pdf                    # 列出所有文字块
    python textblocks.py 图纸.pdf --json blocks.json # 存成 JSON
    python textblocks.py 图纸.pdf --draw out.pdf     # 把识别出的框画出来，肉眼验证
    python textblocks.py 图纸.pdf --min-h 6 --max-seg 20
"""
import argparse
import json
import math


def _seglist(pg, max_seg):
    """取出所有短线段（字迹），过滤掉尺寸线/轮廓/剖面线等长线"""
    segs = []
    for d in pg.get_drawings():
        w = d.get("width") or 0.3
        for it in d["items"]:
            if it[0] != "l":
                continue
            a, b = it[1], it[2]
            L = math.hypot(a.x - b.x, a.y - b.y)
            if L <= max_seg:
                segs.append((min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y), w))
    return segs


def _grow(boxes, pad):
    """并查集式合并：反复合并互相靠近的框，直到稳定"""
    boxes = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        out = []
        boxes.sort(key=lambda t: t[1])
        while boxes:
            c = boxes.pop(0)
            merged = False
            for i, o in enumerate(out):
                if not (c[2] + pad < o[0] or o[2] + pad < c[0] or c[3] + pad < o[1] or o[3] + pad < c[1]):
                    out[i] = [min(c[0], o[0]), min(c[1], o[1]), max(c[2], o[2]), max(c[3], o[3])]
                    merged = changed = True
                    break
            if not merged:
                out.append(c)
        boxes = out
    return boxes


def blocks(pdf, max_seg=14.0, glyph_pad=1.6, block_pad=3.2,
           min_h=6.0, max_h=70.0, min_w=3.0, max_w=120.0):
    import pymupdf
    pg = pymupdf.open(pdf)[0]
    segs = _seglist(pg, max_seg)
    # 1) 线段 → 字形
    glyphs = _grow([s[:4] for s in segs], glyph_pad)
    # 2) 字形 → 文字块（先按纵向可合并的再合）
    tb = _grow(glyphs, block_pad)
    # 3) 过滤：文字块应该有合理尺寸
    res = []
    for b in tb:
        w, h = b[2] - b[0], b[3] - b[1]
        if min_h <= h <= max_h and min_w <= w <= max_w:
            res.append([round(v, 1) for v in b])
    # 4) 太"扁"又很宽的多半是尺寸线残余，丢掉
    res = [b for b in res if (b[3] - b[1]) >= min_h]
    res.sort(key=lambda b: (round(b[1] / 12), b[0]))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--json")
    ap.add_argument("--draw")
    ap.add_argument("--max-seg", type=float, default=14.0)
    ap.add_argument("--block-pad", type=float, default=3.2)
    ap.add_argument("--min-h", type=float, default=6.0)
    a = ap.parse_args()

    bs = blocks(a.pdf, max_seg=a.max_seg, block_pad=a.block_pad, min_h=a.min_h)
    print("文字块 %d 个" % len(bs))
    for i, b in enumerate(bs):
        print("%3d  x %7.1f..%7.1f  y %7.1f..%7.1f   (w %5.1f h %5.1f)" %
              (i, b[0], b[2], b[1], b[3], b[2] - b[0], b[3] - b[1]))
    if a.json:
        json.dump(bs, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("->", a.json)
    if a.draw:
        import pymupdf
        doc = pymupdf.open(a.pdf)
        pg = doc[0]
        for i, b in enumerate(bs):
            pg.draw_rect(pymupdf.Rect(*b), color=(1, 0, 0), width=0.5)
            pg.insert_text((b[0], b[1] - 1.5), str(i), fontname="helv", fontsize=5, color=(0, 0, 1))
        doc.save(a.draw)
        print("->", a.draw)


if __name__ == "__main__":
    main()
