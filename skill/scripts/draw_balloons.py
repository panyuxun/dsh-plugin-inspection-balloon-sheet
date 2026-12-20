# -*- coding: utf-8 -*-
"""在图纸上画检验气泡（balloon）+ 引线，输出矢量 PDF 与高分辨率 PNG。

用法：
    python draw_balloons.py 图纸.pdf balloons.json -o 输出目录 --prefix DEMO-001
    python draw_balloons.py 图纸.pdf balloons.json -o out --check 240,170,340,470
    python draw_balloons.py 图纸.pdf balloons.json -o out --lint     # 只做压图体检，不写文件

balloons.json 格式（每行一个气泡，坐标为 PDF pt，y 轴向下）：
    [编号, 目标点x, 目标点y, 气泡圆心x, 气泡圆心y]
    [编号, 目标点x, 目标点y, 气泡圆心x, 气泡圆心y, 半径]     # 拥挤处用小气泡，半径 6.5~7.5

目标点 = 引线尖端点，应落在尺寸线上（或尺寸数字旁 1~2pt），不要在空白处。

--lint：在**原图**上逐个量气泡圆内墨迹占比（画之前算），占比高的说明压到了尺寸数字/剖面线，
        是「引线没找准」或「气泡位置估歪」的第一信号。经验阈值：
            < 3%   干净（空白处）
            3~8%   压到尺寸线/细线，可接受
            > 8%   压到文字或剖面线，必须挪
"""
import argparse
import json
import math
import os

R_DEFAULT = 9.5


def ink_fraction(pg, cx, cy, r):
    """气泡圆内（按内切正方形近似）的墨迹像素占比"""
    import pymupdf
    clip = pymupdf.Rect(cx - r, cy - r, cx + r, cy + r)
    pix = pg.get_pixmap(clip=clip, dpi=160)
    s = pix.samples
    n = pix.n
    dark = tot = 0
    for i in range(0, len(s), n):
        tot += 1
        if s[i] < 120:
            dark += 1
    return (dark / tot * 100.0) if tot else 0.0


def lint(pdf, balloons):
    import pymupdf
    pg = pymupdf.open(pdf)[0]
    rows = []
    for row in balloons:
        n, bx, by = row[0], row[3], row[4]
        r = row[5] if len(row) > 5 else R_DEFAULT
        rows.append((n, bx, by, r, ink_fraction(pg, bx, by, r)))
    print("%-6s %8s %8s %5s %7s  %s" % ("气泡", "x", "y", "r", "墨迹%", "判定"))
    bad = []
    for n, x, y, r, p in rows:
        if p > 8:
            flag, bad = "★ 压到文字/剖面，必须挪", bad + [n]
        elif p > 3:
            flag = "压到线条（可接受）"
        else:
            flag = "干净"
        print("%-6s %8.1f %8.1f %5.1f %6.1f%%  %s" % (n, x, y, r, p, flag))
    if bad:
        print("\n需要处理的气泡：", bad)
    else:
        print("\n没有明显压图的气泡（吸压在尺寸线上的小气泡属正常）")
    return bad


def build(pdf, balloons, outdir, prefix, dpi=300, check=None):
    import pymupdf

    doc = pymupdf.open(pdf)
    pg = doc[0]
    for row in balloons:
        n, tx, ty, bx, by = row[0], row[1], row[2], row[3], row[4]
        r = row[5] if len(row) > 5 else R_DEFAULT
        dx, dy = tx - bx, ty - by
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        sx, sy = bx + ux * r, by + uy * r
        ex, ey = tx - ux * 1.2, ty - uy * 1.2
        pg.draw_line(pymupdf.Point(sx, sy), pymupdf.Point(ex, ey), color=(0, 0, 0), width=0.7)
        pg.draw_circle(pymupdf.Point(tx, ty), 1.0, color=(0, 0, 0), fill=(0, 0, 0), width=0)
        pg.draw_circle(pymupdf.Point(bx, by), r, color=(0, 0, 0), fill=(1, 1, 1), width=1.1)
        s = "%d" % n
        fs = 9.5 if n < 10 else 8.6
        if r < 8:
            fs = 7.2
        tw = pymupdf.get_text_length(s, fontname="hebo", fontsize=fs)
        pg.insert_text(pymupdf.Point(bx - tw / 2, by + fs * 0.36), s,
                       fontname="hebo", fontsize=fs, color=(0, 0, 0))

    os.makedirs(outdir, exist_ok=True)
    pdf_out = os.path.join(outdir, "%s_检验气泡图.pdf" % prefix)
    doc.save(pdf_out)
    png_out = os.path.join(outdir, "bubble.png")
    pg.get_pixmap(dpi=dpi).save(png_out)
    print("PDF:", pdf_out)
    print("PNG:", png_out, "(%.1f dpi)" % dpi)

    if check:
        x0, y0, x1, y1 = [float(v) for v in check.split(",")]
        pix = pg.get_pixmap(clip=pymupdf.Rect(x0, y0, x1, y1), dpi=500)
        chk = os.path.join(outdir, "check.png")
        pix.save(chk)
        print("CHECK:", chk)
    return pdf_out, png_out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("balloons")
    ap.add_argument("-o", "--outdir", default=".")
    ap.add_argument("--prefix", default=None, help="输出文件名前缀，默认取 PDF 文件名")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--check", default=None, help="反向核对区域 x0,y0,x1,y1（PDF pt）")
    ap.add_argument("--lint", action="store_true", help="只做压图体检，不输出文件")
    a = ap.parse_args()
    prefix = a.prefix or os.path.splitext(os.path.basename(a.pdf))[0]
    balloons = json.load(open(a.balloons, encoding="utf-8"))
    if isinstance(balloons, dict):          # 兼容 {"_说明": "...", "balloons": [...]} 写法
        balloons = balloons.get("balloons") or balloons.get("items") or []
    if not isinstance(balloons, list) or not balloons:
        raise SystemExit("balloons.json 为空或格式不符：需要非空的 [编号, 目标x, 目标y, 圆心x, 圆心y, (半径)] 数组")
    for row in balloons:
        if not isinstance(row, list) or len(row) < 5:
            raise SystemExit("气泡行格式错误（至少 5 项）：%r" % (row,))
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in row):
            raise SystemExit("气泡行含非数值或非有限数：%r" % (row,))
        if len(row) > 5 and row[5] <= 0:
            raise SystemExit("气泡半径必须大于 0：%r" % (row,))
    if a.lint:
        lint(a.pdf, balloons)
        return
    build(a.pdf, balloons, a.outdir, prefix, a.dpi, a.check)


if __name__ == "__main__":
    main()
