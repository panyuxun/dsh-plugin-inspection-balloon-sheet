# -*- coding: utf-8 -*-
"""按「引线目标点」自动放气泡：墨迹图选位 + 引线避字 + 互不重叠。

跟 place_balloons.py 的区别（标注密集的图纸优先用这个）：
  * 你把**目标点**（引线要指的那条尺寸线上的点）直接给出，不用先认文字块编号；
  * 整页只栅格化一次（numpy 墨迹图），选位/避让都是数组切片，比反复 get_pixmap 快一个量级；
  * 评分里带**引线路径墨迹**，引线压字会被扣分；
  * 支持 `fixed`（手工钉死）和 `zone`（只许在这个范围里找），死角位一次调好。

items.json 每项：
    {"n": 11, "tip": [345.2, 120.1], "r": 7, "hint": "down"}
    {"n": 17, "tip": [334, 211],     "r": 7, "fixed": [280, 222]}
    {"n": 23, "tip": [1076.4, 380],  "r": 9.5, "zone": [1000, 340, 1070, 420]}
  n     气泡号
  tip   引线尖端（必须落在尺寸线/延长线上，别落空白）
  r     半径，默认 9.5；拥挤处 6.5~8
  hint  up/down/left/right，偏好方向（只是加分，不是硬约束）
  fixed 直接钉死圆心（省得算）
  zone  [x0,y0,x1,y1] 只在这个矩形内找圆心

用法：
    python place2.py 图纸.pdf items.json -o balloons.json
    python place2.py 图纸.pdf items.json -o balloons.json --seed 上一版.json
输出直接喂给 draw_balloons.py -o outdir --prefix <图号>。
"""
import argparse
import json
import math
import sys

DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
DPI = 200.0


def fix_stdout():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass


class InkMap:
    """整页栅格化成 0/1 墨迹图，圆内墨迹率 = 切片均值。"""

    def __init__(self, pdf, dpi=DPI):
        import numpy as np
        import pymupdf
        self.np = np
        page = pymupdf.open(pdf)[0]
        self.page_w, self.page_h = page.rect.width, page.rect.height
        pix = page.get_pixmap(dpi=int(dpi))
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
            pix.height, pix.width, pix.n)
        g = img[:, :, :3].mean(axis=2)
        self.ink = (g < 128).astype(np.float32)
        self.H, self.W = self.ink.shape
        self.s = dpi / 72.0
        self._masks = {}

    def _mask(self, r):
        rp = max(2, int(round(r * self.s)))
        if rp not in self._masks:
            y, x = self.np.ogrid[-rp:rp + 1, -rp:rp + 1]
            self._masks[rp] = (x * x + y * y <= rp * rp)
        return rp, self._masks[rp]

    def ink_circle(self, cx, cy, r):
        rp, m = self._mask(r)
        px, py = int(round(cx * self.s)), int(round(cy * self.s))
        x0, y0 = px - rp, py - rp
        if x0 < 0 or y0 < 0 or x0 + 2 * rp + 1 > self.W or y0 + 2 * rp + 1 > self.H:
            return 100.0
        sub = self.ink[y0:y0 + 2 * rp + 1, x0:x0 + 2 * rp + 1]
        return float(sub[m].mean() * 100.0)

    def ink_line(self, ax, ay, bx, by, pad=4.0):
        L = math.hypot(bx - ax, by - ay)
        if L < 2 * pad + 4:
            return 0.0            # 引线太短，忽略（短引线不可能压字）
        ux, uy = (bx - ax) / L, (by - ay) / L
        n = max(2, int(L / 1.5))
        vals = []
        for i in range(n + 1):
            d = L * i / n
            if d < pad or d > L - pad:
                continue
            x, y = ax + ux * d, ay + uy * d
            px, py = int(x * self.s), int(y * self.s)
            if 0 <= px < self.W and 0 <= py < self.H:
                vals.append(self.ink[py, px])
        return float(self.np.mean(vals) * 100.0) if vals else 0.0


def main():
    fix_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("items")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--maxink", type=float, default=3.5,
                    help="圆心允许的墨迹上限%%，默认 3.5（相当于 --lint 的 3%%档，只是更早卡住）")
    ap.add_argument("--maxleader", type=float, default=26.0, help="引线允许的平均墨迹%%，默认 26")
    ap.add_argument("--seed", default=None, help="已放好的 balloons.json，作为占位起点")
    ap.add_argument("--w-ink", type=float, default=3.0)
    ap.add_argument("--w-leader", type=float, default=0.55)
    ap.add_argument("--w-dist", type=float, default=0.22)
    a = ap.parse_args()

    M = InkMap(a.pdf)
    edge = max(8.0, min(72.0, 0.05 * min(M.page_w, M.page_h)))
    items = json.load(open(a.items, encoding="utf-8"))
    placed = []
    if a.seed:
        for row in json.load(open(a.seed, encoding="utf-8")):
            placed.append((row[3], row[4], row[5] if len(row) > 5 else 9.5, row[0]))

    out, report = [], []
    for it in items:
        n = int(it["n"])
        tx, ty = [float(v) for v in it["tip"]]
        r = float(it.get("r", 9.5))
        hint = DIRS.get(it.get("hint", ""))
        zone = it.get("zone")

        def emit(bx, by, ib, il):
            placed.append((bx, by, r, n))
            row = [n, round(tx, 1), round(ty, 1), round(bx, 1), round(by, 1)]
            if r != 9.5:
                row.append(r)
            out.append(row)
            report.append((n, round(ib, 1), round(il, 1), round(bx, 1), round(by, 1)))
            return row

        if it.get("fixed"):
            bx, by = [float(v) for v in it["fixed"]]
            emit(bx, by, M.ink_circle(bx, by, r + 1.2), 0.0)
            continue

        best = None
        for ring in (1.0, 1.5, 2.1, 2.8, 3.7, 4.8, 6.2, 8.0, 10.0):
            dist = r + 5 + (ring - 1.0) * 13.0
            for ai in range(0, 360, 12):
                ang = math.radians(ai)
                dx, dy = math.cos(ang), math.sin(ang)
                bx, by = tx + dx * dist, ty + dy * dist
                # 以当前 PDF 页面实际尺寸为界，不假定一定是 A3 横向。
                if not (edge <= bx <= M.page_w - edge and edge <= by <= M.page_h - edge):
                    continue
                if zone and not (zone[0] <= bx <= zone[2] and zone[1] <= by <= zone[3]):
                    continue
                sx, sy = bx - dx * r, by - dy * r
                ex, ey = tx + dx * 1.5, ty + dy * 1.5
                ib = M.ink_circle(bx, by, r + 1.2)
                if ib > a.maxink:
                    continue
                il = M.ink_line(sx, sy, ex, ey)
                if il > a.maxleader:
                    continue
                if any(math.hypot(bx - p[0], by - p[1]) < (r + p[2] + 3.0) for p in placed):
                    continue
                score = a.w_ink * ib + a.w_leader * il + a.w_dist * dist
                if hint:
                    score += 6.0 * (1.0 - (dx * hint[0] + dy * hint[1]))
                if best is None or score < best[0]:
                    best = (score, bx, by, ib, il)
        if best is None:
            print("  [warn] #%d 附近找不到干净位，暂放正上方，请手工 fixed" % n)
            emit(tx, ty - r - 8, 99.0, 99.0)
            continue
        _, bx, by, ib, il = best
        emit(bx, by, ib, il)

    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("%-4s %8s %8s %9s %9s" % ("No", "balloon%", "leader%", "x", "y"))
    for rep in report:
        print("%-4d %8.1f %8.1f %9.1f %9.1f" % rep)
    bad = [x[0] for x in report if x[1] > 4.0]
    print("墨迹>4% 的:", bad if bad else "无")
    print("->", a.out)


if __name__ == "__main__":
    main()
