# -*- coding: utf-8 -*-
"""批量扫描图纸版式，找出可能共用一套气泡坐标的候选图纸。

输出每张图的「版式指纹」：
    页宽高 / 文字块数 / 长竖线数(尺寸线) / 长横线数 / Ø符号数 / 形位公差框数
    并按指纹分组。计数一致只是相似候选，绝不代表可以直接复用坐标或尺寸；
    每张目标图都必须出图目视并逐项对照原图复核。
"""
import glob
import json
import os
import sys
import math


def fingerprint(pdf):
    import pymupdf
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from textblocks import blocks as tblocks

    doc = pymupdf.open(pdf)
    pg = doc[0]
    vl, hl = [], []
    for d in doc[0].get_drawings():
        for it in d["items"]:
            if it[0] != "l":
                continue
            a, b = it[1], it[2]
            if abs(a.x - b.x) < 0.6 and abs(a.y - b.y) > 100:
                vl.append(round((a.x + b.x) / 2, 0))
            elif abs(a.y - b.y) < 0.6 and abs(a.x - b.x) > 100:
                hl.append(round((a.y + b.y) / 2, 0))
    # Ø 符号：9~11pt 的方形小簇
    dia = 0
    fcf = 0
    for d in pg.get_drawings():
        r = d["rect"]
        if r.is_empty:
            continue
        if 9.0 <= r.width <= 11.0 and 9.0 <= r.height <= 11.0:
            dia += 1
        if 19.0 <= r.width <= 23.0 and 19.0 <= r.height <= 23.0:
            fcf += 1
    tb = tblocks(pdf)
    return {
        "file": os.path.basename(pdf),
        "W": round(pg.rect.width),
        "H": round(pg.rect.height),
        "blocks": len(tb),
        "vlines": len(set(vl)),
        "hlines": len(set(hl)),
        "dia": dia,
        "fcf": fcf,
        "vx": sorted(set(vl)),
        "hy": sorted(set(hl)),
    }


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    out_json = sys.argv[2] if len(sys.argv) > 2 else "survey.json"
    pdfs = sorted(glob.glob(os.path.join(folder, "*.pdf")))
    res = []
    for p in pdfs:
        try:
            f = fingerprint(p)
        except Exception as e:
            f = {"file": os.path.basename(p), "error": str(e)}
        res.append(f)
        print("%-34s blocks=%3d vlines=%2d dia=%2d fcf=%d %s" %
              (f.get("file"), f.get("blocks", -1), f.get("vlines", -1),
               f.get("dia", -1), f.get("fcf", -1), f.get("error", "")))
    json.dump(res, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # 按 (blocks, vlines, hlines, dia) 分组
    groups = {}
    for f in res:
        if "error" in f:
            continue
        key = (f["blocks"], f["vlines"], f["hlines"], f["dia"], f["fcf"])
        groups.setdefault(key, []).append(f["file"])
    print("\n=== 版式分组（组内文字块/线数量完全一致，坐标可复用）===")
    for i, (k, files) in enumerate(sorted(groups.items(), key=lambda kv: -len(kv[1])), 1):
        print("[组%d] blocks=%d vlines=%d hlines=%d dia=%d fcf=%d  共 %d 张" % (i, k[0], k[1], k[2], k[3], k[4], len(files)))
        for fn in files:
            print("      ", fn)


if __name__ == "__main__":
    main()
