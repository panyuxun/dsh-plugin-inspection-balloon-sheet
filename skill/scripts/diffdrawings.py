# -*- coding: utf-8 -*-
"""对比两张同版式图纸，找出**真正不同**的区域（通常是变化的尺寸数字）。

批量做检验表时：拿一张已读好的图当母版，其余同系列图只需读差异区，
其余尺寸值/公差直接继承母版，既快又不容易抄错。

用法：
    python diffdrawings.py 母版.pdf 目标.pdf                 # 列出差异区域
    python diffdrawings.py 母版.pdf 目标.pdf --crop outdir   # 同时导出差异区放大图（母版/目标各一张）
    python diffdrawings.py 母版.pdf 目标.pdf --crop outdir --dpi 600

输出：差异区域列表（PDF pt），按面积从大到小。
"""
import argparse
import os


def render(pdf, dpi):
    import pymupdf
    from PIL import Image
    import io
    doc = pymupdf.open(pdf)
    pix = doc[0].get_pixmap(dpi=dpi)
    return Image.open(io.BytesIO(pix.tobytes("png"))).convert("L"), doc[0].rect


def regions(a, b, cell_px, thresh=60):
    """把逐像素差异按 cell 网格聚合，再连通成区域"""
    import numpy as np
    if a.size != b.size:
        w = min(a.width, b.width)
        h = min(a.height, b.height)
        a = a.crop((0, 0, w, h))
        b = b.crop((0, 0, w, h))
    aa = np.asarray(a, dtype=np.int16)
    bb = np.asarray(b, dtype=np.int16)
    d = (np.abs(aa - bb) > thresh).astype(np.uint8)
    H, W = d.shape
    gh, gw = H // cell_px, W // cell_px
    grid = np.zeros((gh, gw), dtype=bool)
    for gy in range(gh):
        for gx in range(gw):
            blk = d[gy * cell_px:(gy + 1) * cell_px, gx * cell_px:(gx + 1) * cell_px]
            grid[gy, gx] = blk.sum() > 3
    # 连通
    seen = np.zeros_like(grid)
    out = []
    for y in range(gh):
        for x in range(gw):
            if grid[y, x] and not seen[y, x]:
                stack = [(y, x)]
                seen[y, x] = True
                y0 = y1 = y
                x0 = x1 = x
                while stack:
                    cy, cx = stack.pop()
                    y0, y1 = min(y0, cy), max(y1, cy)
                    x0, x1 = min(x0, cx), max(x1, cx)
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < gh and 0 <= nx < gw and grid[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                stack.append((ny, nx))
                out.append((x0, y0, x1 + 1, y1 + 1))
    return out, cell_px


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("master")
    ap.add_argument("target")
    ap.add_argument("--dpi", type=int, default=160)
    ap.add_argument("--crop")
    ap.add_argument("--cell", type=int, default=16, help="聚合网格像素")
    a = ap.parse_args()

    ia, rect = render(a.master, a.dpi)
    ib, _ = render(a.target, a.dpi)
    regs, cell = regions(ia, ib, a.cell)
    scale = 72.0 / a.dpi            # px -> pt
    boxes = []
    for (x0, y0, x1, y1) in regs:
        bx = (x0 * cell * scale, y0 * cell * scale, x1 * cell * scale, y1 * cell * scale)
        boxes.append(bx)
    boxes.sort(key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
    print("页面 %.0f x %.0f pt，差异区域 %d 个：" % (rect.width, rect.height, len(boxes)))
    for i, b in enumerate(boxes):
        print("  %2d  x %7.1f..%7.1f  y %7.1f..%7.1f   (%.1f x %.1f)" %
              (i, b[0], b[2], b[1], b[3], b[2] - b[0], b[3] - b[1]))

    if a.crop:
        import pymupdf
        os.makedirs(a.crop, exist_ok=True)
        for name, pdf in (("m", a.master), ("t", a.target)):
            doc = pymupdf.open(pdf)
            for i, b in enumerate(boxes):
                pad = 6
                clip = pymupdf.Rect(max(0, b[0] - pad), max(0, b[1] - pad), b[2] + pad, b[3] + pad)
                pix = doc[0].get_pixmap(clip=clip, dpi=700)
                pix.save(os.path.join(a.crop, "%02d_%s.png" % (i, name)))
        print("-> 差异区放大图:", a.crop)


if __name__ == "__main__":
    main()
