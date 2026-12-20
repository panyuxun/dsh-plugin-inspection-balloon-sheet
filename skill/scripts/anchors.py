# -*- coding: utf-8 -*-
"""提图纸的「尺寸锚点」：把可程序化定位的尺寸线、文字、分段边界一次列清楚。

批量做气泡图时，80% 的气泡可以按这些锚点直接算出来，只剩圆角/角度/粗糙度
这类没规律的要手放。

用法：
    python anchors.py 图纸.pdf
    python anchors.py 图纸.pdf --json anchors.json
"""
import argparse
import json
import sys
import os


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    import pymupdf
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--json")
    a = ap.parse_args()

    doc = pymupdf.open(a.pdf)
    pg = doc[0]
    W, H = pg.rect.width, pg.rect.height

    H_, V_ = [], []
    for d in pg.get_drawings():
        w = d.get("width") or 0.3
        for it in d["items"]:
            if it[0] != "l":
                continue
            p, q = it[1], it[2]
            if abs(p.y - q.y) < 0.6 and abs(p.x - q.x) > 6:
                H_.append((round((p.y + q.y) / 2, 1), round(min(p.x, q.x), 1), round(max(p.x, q.x), 1), w))
            elif abs(p.x - q.x) < 0.6 and abs(p.y - q.y) > 6:
                V_.append((round((p.x + q.x) / 2, 1), round(min(p.y, q.y), 1), round(max(p.y, q.y), 1), w))

    # Ø 文字：9~11pt 的方框
    dia = []
    for d in pg.get_drawings():
        r = d["rect"]
        if not r.is_empty and 9.0 <= r.width <= 11.0 and 9.0 <= r.height <= 11.0:
            dia.append((round((r.x0 + r.x1) / 2, 1), round((r.y0 + r.y1) / 2, 1)))
    dia.sort()

    # 长竖线 = 可能是 Ø 尺寸线
    vlong = [v for v in V_ if v[2] - v[1] > 120 and v[3] < 0.6]
    vlong.sort()
    # 轴线：最长的水平虚线（分段），取 y 中位数
    # 零件左右端面：最长的两条粗竖线
    vthick = sorted([v for v in V_ if v[3] > 0.8 and v[2] - v[1] > 150], key=lambda t: t[0])

    print("页面 %.0f x %.0f" % (W, H))
    print("\n[直径符号] 共 %d 个（符号中心 = 该直径标注文字所在位置）" % len(dia))
    for x, y in dia:
        print("   (%.1f, %.1f)" % (x, y))

    print("\n[长竖线-候选直径尺寸线] 共 %d 条" % len(vlong))
    for x, y0, y1, w in vlong:
        print("   x=%7.1f   y %7.1f..%7.1f   长 %.1f" % (x, y0, y1, y1 - y0))

    print("\n[粗竖线-候选端面/轮廓]")
    for x, y0, y1, w in vthick[:12]:
        print("   x=%7.1f   y %7.1f..%7.1f" % (x, y0, y1))

    # 顶部尺寸行：统计 y 上聚集的细横线（尺寸线）
    from collections import Counter
    cy = Counter()
    for y, x0, x1, w in H_:
        if w < 0.6 and 10 < x1 - x0 < 260:
            cy[round(y)] += 1
    rows = [y for y, c in cy.most_common(14)]
    print("\n[候选尺寸行 y]（细横线聚集处）")
    for y in sorted(rows)[:14]:
        segs = sorted([(x0, x1) for yy, x0, x1, w in H_ if abs(yy - y) < 1.2 and w < 0.6 and 10 < x1 - x0 < 260])
        if len(segs) >= 2:
            print("   y=%6.1f  段: %s" % (y, "  ".join("%.0f..%.0f" % s for s in segs[:10])))

    if a.json:
        json.dump({"dia": dia, "vlong": vlong, "vthick": vthick[:12],
                   "rows": sorted(rows)[:14]}, open(a.json, "w", encoding="utf-8"), indent=1)
        print("\n->", a.json)


if __name__ == "__main__":
    main()
