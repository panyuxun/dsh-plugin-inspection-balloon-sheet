# -*- coding: utf-8 -*-
"""把母版的 balloons.json 迁移成同系列另一张图上的候选坐标，供人工复核。

思路：气泡的引线尖端点总是贴着某段尺寸文字。只要能在目标图里找到
**笔画指纹相同**的那段文字，就把「文字块中心 → 引线尖/气泡心」的相对位置
整体搬过去；指纹对不上的（变化的尺寸）标为待人工读值。自动迁移只是起点：
必须逐项核对 balloon 是否仍指向正确尺寸，修改 *_changed.json 中的值并重新出图。

用法：
    python transfer.py 母版balloons.json 母版.hash.json 目标.hash.json -o 目标balloons.json
"""
import argparse
import json
import math
import statistics


def center(b):
    return ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("balloons")
    ap.add_argument("master_hash")
    ap.add_argument("target_hash")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--reach", type=float, default=60.0, help="气泡目标点找最近文字块的半径")
    a = ap.parse_args()

    balloons = json.load(open(a.balloons, encoding="utf-8"))
    if isinstance(balloons, dict):
        balloons = balloons.get("balloons") or balloons["items"]
    mb = json.load(open(a.master_hash, encoding="utf-8"))
    tb = json.load(open(a.target_hash, encoding="utf-8"))

    # 1) 唯一匹配：同 hash 且双方唯一
    by_hash_t = {}
    for t in tb:
        by_hash_t.setdefault(t["hash"], []).append(t)
    by_hash_m = {}
    for m in mb:
        by_hash_m.setdefault(m["hash"], []).append(m)

    # 1) 哈希配对：同一句话可能有多个（如两处 "4"、两处 "8+0.2/0"），
    #    必须按"阅读顺序"一一对应，否则左右会串位
    pairs = []                      # (m, t) 直接对上的
    pair_of_m = {}                  # id(m) -> t
    for h, ms in by_hash_m.items():
        ts = by_hash_t.get(h)
        if not ts:
            continue
        ms = sorted(ms, key=lambda b: (round(b["box"][1] / 12), b["box"][0]))
        ts = sorted(ts, key=lambda b: (round(b["box"][1] / 12), b["box"][0]))
        for m, t in zip(ms, ts):
            pairs.append((m, t))
            pair_of_m[id(m)] = t

    # 2) 全局平移
    if pairs:
        dx = statistics.median([center(t["box"])[0] - center(m["box"])[0] for m, t in pairs])
        dy = statistics.median([center(t["box"])[1] - center(m["box"])[1] for m, t in pairs])
    else:
        dx = dy = 0.0
    shift = (dx, dy)

    used_t = set()

    def local_delta(mx, my):
        """用最近的若干锚点插值出该位置的平移量"""
        if not pairs:
            return dx, dy
        near = sorted(pairs, key=lambda p: (center(p[0]["box"])[0] - mx) ** 2 + (center(p[0]["box"])[1] - my) ** 2)[:3]
        wsum = 0.0
        ax = ay = 0.0
        for m, t in near:
            mcx, mcy = center(m["box"])
            tcx, tcy = center(t["box"])
            w = 1.0 / (1.0 + math.hypot(mcx - mx, mcy - my))
            ax += (tcx - mcx) * w
            ay += (tcy - mcy) * w
            wsum += w
        return ax / wsum, ay / wsum

    def resolve(m):
        """给母版文字块找目标图的对应块，返回 (block, 方式)"""
        # a) 已按阅读顺序配好的同字形块
        t0 = pair_of_m.get(id(m))
        if t0 is not None and id(t0) not in used_t:
            used_t.add(id(t0))
            return t0, "hash"
        # b) 文字变了：用锚点插值预测位置，再吸附到最近的未占用块
        mx, my = center(m["box"])
        ldx, ldy = local_delta(mx, my)
        pool = [t for t in tb if id(t) not in used_t]
        if pool:
            best = min(pool, key=lambda t: (center(t["box"])[0] - mx - ldx) ** 2 + (center(t["box"])[1] - my - ldy) ** 2)
            d = math.hypot(center(best["box"])[0] - mx - ldx, center(best["box"])[1] - my - ldy)
            if d <= 18:
                used_t.add(id(best))
                return best, "snap"
        return None, "delta"

    out = []
    stat = {"hash": 0, "snap": 0, "delta": 0}
    changed = []          # 文字变了的气泡号，需要人工读值
    for row in balloons:
        n, tx, ty, bx, by = row[:5]
        r = row[5] if len(row) > 5 else None
        # 找最近的母版文字块
        mx, my = tx, ty
        m = min(mb, key=lambda b: (center(b["box"])[0] - mx) ** 2 + (center(b["box"])[1] - my) ** 2)
        dmin = math.hypot(center(m["box"])[0] - mx, center(m["box"])[1] - my)
        if dmin <= a.reach:
            t, how = resolve(m)
            if t is not None:
                mcx, mcy = center(m["box"])
                tcx, tcy = center(t["box"])
                ddx, ddy = tcx - mcx, tcy - mcy
            else:
                ddx, ddy = local_delta(mx, my)
        else:
            how = "delta"
            ddx, ddy = local_delta(mx, my)
        stat[how] += 1
        if how != "hash":
            changed.append({"bubble": n, "box": [round(tx + ddx - 34, 1), round(ty + ddy - 16, 1),
                                                round(tx + ddx + 34, 1), round(ty + ddy + 16, 1)]})
        nrow = [n, round(tx + ddx, 1), round(ty + ddy, 1), round(bx + ddx, 1), round(by + ddy, 1)]
        if r is not None:
            nrow.append(r)
        out.append(nrow)

    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("全局平移 (%.1f, %.1f)pt；迁移 %d 个气泡：hash 精确 %d，吸附 %d，插值 %d"
          % (dx, dy, len(out), stat["hash"], stat["snap"], stat["delta"]))
    json.dump(changed, open(a.out.replace(".json", "_changed.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("需人工读值的气泡 %d 个 -> %s" % (len(changed), a.out.replace(".json", "_changed.json")))
    print("->", a.out)


if __name__ == "__main__":
    main()
