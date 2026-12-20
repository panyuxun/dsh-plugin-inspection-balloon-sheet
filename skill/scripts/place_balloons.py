# -*- coding: utf-8 -*-
"""按「文字块编号」自动放置气泡：不再靠肉眼估坐标。

思路：textblocks 已经把每段尺寸文字的外框算出来了（编号见 --draw 图）。
只要给出「气泡号 → 文字块编号」的对应关系，本脚本就会：
  1) 在文字块四周试 8 个方向、若干距离；
  2) 用原图的墨迹率挑一个不压字、不压线、也不与已放气泡重叠的位置；
  3) 引线从气泡边缘连到文字块最近的点。
坐标全部由程序算，不依赖目测。

用法：
    python place_balloons.py 图纸.pdf blocks.json mapping.json -o balloons.json
    # mapping.json: {"1": 12, "2": 13, ...}  气泡号 -> blocks.json 里的下标
"""
import argparse
import json
import math


def ink(pg, cx, cy, r, cache=None):
    import pymupdf
    if cache is None:
        cache = {}
    key = (round(cx, 1), round(cy, 1), r)
    if key in cache:
        return cache[key]
    clip = pymupdf.Rect(cx - r, cy - r, cx + r, cy + r)
    pix = pg.get_pixmap(clip=clip, dpi=150)
    s = pix.samples
    n = pix.n
    dark = tot = 0
    for i in range(0, len(s), n):
        tot += 1
        if s[i] < 120:
            dark += 1
    v = (dark / tot * 100.0) if tot else 0.0
    cache[key] = v
    return v


DIRS = [(0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("blocks")
    ap.add_argument("mapping")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("-r", "--radius", type=float, default=9.5)
    ap.add_argument("--maxink", type=float, default=6.0)
    ap.add_argument("--maxsnap", type=float, default=30.0, help="近似点离最近文字块超过这个距离就不吸附")
    a = ap.parse_args()

    import pymupdf
    pg = pymupdf.open(a.pdf)[0]
    page_w, page_h = pg.rect.width, pg.rect.height
    edge = max(8.0, min(72.0, 0.05 * min(page_w, page_h)))
    blocks = json.load(open(a.blocks, encoding="utf-8"))
    mapping = json.load(open(a.mapping, encoding="utf-8"))
    if isinstance(blocks, dict):
        blocks = blocks.get("blocks") or blocks.get("items")
    if not blocks:
        raise SystemExit("blocks.json 为空：先运行 textblocks.py 生成文字块")
    ink_cache = {}

    placed = []
    out = []
    report = []
    for key in sorted(mapping, key=lambda k: int(k)):
        n = int(key)
        val = mapping[key]
        forced = None
        if isinstance(val, (list, tuple)):
            # 给的是近似坐标 -> 吸附到最近的文字块（太远就不用吸附，直接用该点）
            px, py = float(val[0]), float(val[1])
            idx = min(range(len(blocks)),
                      key=lambda i: ((blocks[i][0] + blocks[i][2]) / 2 - px) ** 2 +
                                    ((blocks[i][1] + blocks[i][3]) / 2 - py) ** 2)
            bc = ((blocks[idx][0] + blocks[idx][2]) / 2, (blocks[idx][1] + blocks[idx][3]) / 2)
            if math.hypot(bc[0] - px, bc[1] - py) > a.maxsnap:
                forced = (px, py)
        else:
            idx = int(val)
        b = blocks[idx] if forced is None else [forced[0] - 4, forced[1] - 5, forced[0] + 4, forced[1] + 5]
        cx, cy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        w, h = b[2] - b[0], b[3] - b[1]
        best = None
        for (dx, dy) in DIRS:
            for gap in (a.radius + 4, a.radius + 10, a.radius + 18, a.radius + 28):
                bx = cx + dx * (w / 2 + gap)
                by = cy + dy * (h / 2 + gap)
                if not (edge <= bx <= page_w - edge and edge <= by <= page_h - edge):
                    continue
                v = ink(pg, bx, by, a.radius, ink_cache)
                if v > a.maxink:
                    continue
                clash = any(math.hypot(bx - p[0], by - p[1]) < (a.radius + p[2] + 2) for p in placed)
                if clash:
                    continue
                # 引线目标：文字块上离气泡最近的点
                tx = min(max(bx, b[0]), b[2])
                ty = min(max(by, b[1]), b[3])
                best = (bx, by, tx, ty, v, gap)
                break
            if best:
                break
        if not best:
            bx = cx
            by = cy - h / 2 - a.radius - 6
            best = (bx, by, cx, b[1], 99, 0)
        bx, by, tx, ty, v, gap = best
        placed.append((bx, by, a.radius))
        row = [n, round(tx, 1), round(ty, 1), round(bx, 1), round(by, 1)]
        if a.radius != 9.5:
            row.append(a.radius)
        out.append(row)
        report.append((n, idx, round(v, 1)))

    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in report if r[2] > 6]
    print("放置 %d 个气泡；墨迹>6%% 的：%s" % (len(out), bad if bad else "无"))
    print("->", a.out)


if __name__ == "__main__":
    main()
