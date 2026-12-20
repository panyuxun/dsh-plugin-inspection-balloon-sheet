# -*- coding: utf-8 -*-
"""给每张图里的**每段文字**做笔画指纹，用于跨图纸定位相同形状的文字以便人工复核。

原理：这些 CAD 图没有字体，每个字符都是若干条短线段描边。
笔画形状相同只说明字形可能相同，不等于尺寸、公差或工艺要求相同。
本工具只产生候选，不可未经工程师逐项确认就把母版的尺寸/公差继承到目标图。

用法：
    # 1) 母版：出指纹表（供人工读值后填成字典）
    python texthash.py 母版.pdf --hash master.hash.json

    # 2) 目标图：与母版比对，列出「与母版相同」和「母版里没有」的文字块
    python texthash.py 目标.pdf --match master.hash.json

    # 3) 每张图都存一份，便于批量
    python texthash.py 图纸.pdf --hash out.json
"""
import argparse
import hashlib
import json
import math
import sys
import os


def _segments(pg, max_seg=14.0):
    segs = []
    for d in pg.get_drawings():
        for it in d["items"]:
            if it[0] != "l":
                continue
            a, b = it[1], it[2]
            if math.hypot(a.x - b.x, a.y - b.y) <= max_seg:
                segs.append((a.x, a.y, b.x, b.y))
    return segs


def text_hashes(pdf, max_seg=14.0, glyph_pad=1.6, block_pad=5.5,
                min_h=7.0, max_h=40.0, min_w=3.0, max_w=110.0):
    """返回 [(block_bbox, hash, nseg)]，block 内笔画形状决定 hash（与位置无关）"""
    import pymupdf
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from textblocks import _grow

    pg = pymupdf.open(pdf)[0]
    segs = _segments(pg, max_seg)
    glyphs = _grow([[min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]), max(s[1], s[3])] for s in segs], glyph_pad)
    blocks = _grow(glyphs, block_pad)

    out = []
    for b in blocks:
        w, h = b[2] - b[0], b[3] - b[1]
        if not (min_h <= h <= max_h and min_w <= w <= max_w):
            continue
        inside = [s for s in segs
                  if b[0] - 0.6 <= min(s[0], s[2]) and max(s[0], s[2]) <= b[2] + 0.6
                  and b[1] - 0.6 <= min(s[1], s[3]) and max(s[1], s[3]) <= b[3] + 0.6]
        if len(inside) < 3:
            continue
        key = []
        for (x0, y0, x1, y1) in inside:
            key.append((round(x0 - b[0], 1), round(y0 - b[1], 1), round(x1 - b[0], 1), round(y1 - b[1], 1)))
        key.sort()
        h_ = hashlib.md5(repr(key).encode()).hexdigest()[:12]
        out.append({"box": [round(v, 1) for v in b], "hash": h_, "n": len(inside)})
    out.sort(key=lambda o: (round(o["box"][1] / 12), o["box"][0]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--hash")
    ap.add_argument("--match")
    a = ap.parse_args()

    lst = text_hashes(a.pdf)
    print("文字块 %d 个" % len(lst))
    if a.hash:
        json.dump(lst, open(a.hash, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("->", a.hash)
    if a.match:
        master = json.load(open(a.match, encoding="utf-8"))
        mh = {}
        for m in master:
            mh.setdefault(m["hash"], []).append(m["box"])
        same, new = [], []
        for t in lst:
            (same if t["hash"] in mh else new).append(t)
        print("\n与母版相同: %d 段" % len(same))
        print("母版里没有（需人工读）: %d 段" % len(new))
        for t in new:
            b = t["box"]
            print("   x %7.1f..%7.1f  y %7.1f..%7.1f  n=%d" % (b[0], b[2], b[1], b[3], t["n"]))


if __name__ == "__main__":
    main()
