# -*- coding: utf-8 -*-
"""探测机械图纸 PDF 的结构，决定后续做法。

用法：
    python probe_pdf.py 图纸.pdf
    python probe_pdf.py 图纸.pdf --clusters     # 额外输出小图元聚类（可用来定位 ⌀ / 基准符号）

输出要点：
    1. 页数、页面尺寸（pt / mm）——判断是 A3/A4、比例多少
    2. 是否有真正可提取的文字（很多 CAD 导出的 PDF 文字是曲线，get_text() 为空）
    3. 线宽分布（粗线=轮廓 0.9±，细线=尺寸/剖面线 0.4±）
    4. 长横/竖线清单——量出总长、总高，反推 mm/pt 比例
"""
import sys
import collections


def main():
    import pymupdf
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if not args:
        print(__doc__)
        return 1
    path = args[0]
    doc = pymupdf.open(path)
    print("页数:", doc.page_count)
    pg = doc[0]
    r = pg.rect
    print("页面: %.2f x %.2f pt  = %.1f x %.1f mm" % (r.width, r.height,
                                                     r.width / 72 * 25.4, r.height / 72 * 25.4))
    txt = pg.get_text().strip()
    print("可提取文字:", "有（%d 字符）" % len(txt) if txt else "无 —— 文字是曲线，必须靠看图/坐标网格读尺寸")
    if txt:
        print(txt[:800])

    widths = collections.Counter()
    H, V, small = [], [], []
    for d in pg.get_drawings():
        w = round(d.get("width") or 0, 2)
        widths[w] += 1
        rect = d["rect"]
        for it in d["items"]:
            if it[0] == "l":
                a, b = it[1], it[2]
                if abs(a.y - b.y) < 0.6 and abs(a.x - b.x) > 20:
                    H.append((round((a.y + b.y) / 2, 2), min(a.x, b.x), max(a.x, b.x), w))
                elif abs(a.x - b.x) < 0.6 and abs(a.y - b.y) > 20:
                    V.append((round((a.x + b.x) / 2, 2), min(a.y, b.y), max(a.y, b.y), w))
        if not rect.is_empty and 1 < rect.width <= 40 and 1 < rect.height <= 26:
            small.append([rect.x0, rect.y0, rect.x1, rect.y1])

    print("\n线宽分布(前 6 种):", widths.most_common(6))
    print("粗线(>=0.75)条数:", sum(1 for s in H + V if s[3] >= 0.75),
          " 细线条数:", sum(1 for s in H + V if s[3] < 0.75))

    print("\n最长横线（可量总长/直径）:")
    for s in sorted(H, key=lambda t: t[2] - t[1], reverse=True)[:8]:
        print("  y=%7.2f  x %7.2f..%7.2f  长 %.1f  线宽 %.2f" % (s[0], s[1], s[2], s[2] - s[1], s[3]))
    print("最长竖线（可量总高/直径）:")
    for s in sorted(V, key=lambda t: t[2] - t[1], reverse=True)[:8]:
        print("  x=%7.2f  y %7.2f..%7.2f  长 %.1f  线宽 %.2f" % (s[0], s[1], s[2], s[2] - s[1], s[3]))

    if "--clusters" in flags:
        # 小图元按邻近合并，⌀ 符号是 ~10x10pt 的圆，基准/形位符号也有固定尺寸
        def ov(a, b, pad=1.5):
            return not (a[2] + pad < b[0] or b[2] + pad < a[0] or a[3] + pad < b[1] or b[3] + pad < a[1])
        cl = [s[:] for s in small]
        changed = True
        while changed:
            changed, out = False, []
            while cl:
                c = cl.pop()
                for i, o in enumerate(out):
                    if ov(c, o):
                        out[i] = [min(c[0], o[0]), min(c[1], o[1]), max(c[2], o[2]), max(c[3], o[3])]
                        changed = True
                        break
                else:
                    out.append(c)
            cl = out
        print("\n小图元聚类（居中点 / 尺寸）：")
        for c in sorted(cl, key=lambda t: (round(t[1] / 8), t[0])):
            print("  cx %7.1f cy %7.1f   %4.1f x %4.1f" % ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2,
                                                           c[2] - c[0], c[3] - c[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
