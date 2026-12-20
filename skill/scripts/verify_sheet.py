# -*- coding: utf-8 -*-
"""交付物验收：气泡图 PDF / 检验表 xlsx / A3 打印版 PDF 三件套一次扫完。

用法：
    python verify_sheet.py "输出目录/DEMO-001_示例零件_检验资料" --drawing DEMO-001
    python verify_sheet.py --root "输出目录/批次"              # 批量：扫所有 *_检验资料 子夹
    python verify_sheet.py 目录 --balloons "输出目录/balloons.json"   # 再核气泡数

检查项（全 PASS 才 exit 0）：
  1 气泡图 PDF：1 页，原图纸幅面 A3（420×297 / 297×420）或 A4（297×210 / 210×297）
  2 打印版 PDF：1 页、297×420mm（A3 纵向，由检验表 xlsx 转出）
  3 xlsx：A3 + 纵向 + 缩放1页 + 内嵌 1 张图 + E2 图号 == 目录名里的图号
  4 表体：序号 1..N 连续、气泡号 == 1..N、（给了 balloons.json 时）N == 气泡数
  5 备注列长度告警（>16 字符在 A3 上容易换行压行）

说明：目录名约定为 <图号>_..._检验资料，或显式给 --drawing。校验通过只表示文件齐全、
版式与编号一致，不表示尺寸/公差抄录已经正确；工程师仍须逐项对照原图复核。
"""
import argparse
import glob
import os
import sys


def fix_stdout():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass


def check_one(folder, drawing=None, balloons=None, verbose=True):
    import pymupdf
    from openpyxl import load_workbook

    res = []

    def chk(name, cond, info=""):
        res.append((name, bool(cond), info))
        if verbose:
            print(("  PASS " if cond else "  FAIL ") + name + (("   " + info) if info else ""))

    tag = os.path.basename(folder.rstrip("\\/"))
    if drawing is None:
        drawing = tag.split("_")[0]
    if verbose:
        print("\n=== %s  (图号 %s)" % (tag, drawing))

    def find(*pats):
        for p in pats:
            hit = glob.glob(os.path.join(folder, p))
            if hit:
                return hit[0]
        return None

    bp = find("*检验气泡图*.pdf")
    xl = find("*检验表*.xlsx")
    pp = find("*打印版*.pdf")
    chk("三件套齐全", bp and xl and pp,
        "气泡图%s 表%s 打印版%s" % (bool(bp), bool(xl), bool(pp)))

    if bp:
        d = pymupdf.open(bp)
        w, h = d[0].rect.width / 72 * 25.4, d[0].rect.height / 72 * 25.4
        a3_or_a4 = any(abs(w - ew) < 1.5 and abs(h - eh) < 1.5
                       for ew, eh in ((420, 297), (297, 420), (297, 210), (210, 297)))
        chk("气泡图 = 1 页 A3/A4 幅面", len(d) == 1 and a3_or_a4,
            "%d页 %.0fx%.0fmm" % (len(d), w, h))

    if pp:
        d2 = pymupdf.open(pp)
        w2, h2 = d2[0].rect.width / 72 * 25.4, d2[0].rect.height / 72 * 25.4
        chk("打印版 = 1 页 A3 纵向", len(d2) == 1 and abs(w2 - 297) < 1.5 and abs(h2 - 420) < 1.5,
            "%d页 %.0fx%.0fmm" % (len(d2), w2, h2))

    n_items = None
    if xl:
        ws = load_workbook(xl).active
        ps = ws.page_setup
        chk("xlsx = A3 + 纵向 + 缩放1页",
            ps.paperSize == 8 and ps.orientation == "portrait"
            and ps.fitToWidth == 1 and ps.fitToHeight == 1,
            "paper=%s orient=%s fit=%s/%s" % (ps.paperSize, ps.orientation,
                                              ps.fitToWidth, ps.fitToHeight))
        chk("xlsx 内嵌图纸 1 张", len(getattr(ws, "_images", [])) == 1,
            str(len(getattr(ws, "_images", []))))
        chk("E2 图号 == %s" % drawing, ws["E2"].value == drawing, str(ws["E2"].value))

        # 表头行之后，只认 A 列是整数的行 —— 表尾「技术要求 / 说明 / 签名」
        # 也占用 A 列，不这么写会把它们当成数据行（我第一次就误报成 32 行）
        hdr = None
        for r in range(1, 80):
            if ws.cell(row=r, column=1).value == "序号":
                hdr = r
                break
        chk("找到表头「序号」行", hdr is not None, "第 %s 行" % hdr)
        if hdr:
            rows = []
            r = hdr + 1
            while isinstance(ws.cell(row=r, column=1).value, int):
                rows.append(ws.cell(row=r, column=2).value)
                r += 1
            n_items = len(rows)
            chk("至少 1 个检验项", n_items > 0, "N=%d" % n_items)
            chk("气泡号连续 1..N", rows == list(range(1, len(rows) + 1)), "N=%d" % n_items)
            notes = [ws.cell(row=hdr + 1 + i, column=11).value for i in range(len(rows))]
            long_notes = [str(v) for v in notes if v and len(str(v)) > 16]
            if long_notes:
                print("  WARN 备注偏长（可能换行压行）:", long_notes)
            manual = [rows[i] for i in range(len(rows))
                      if not (isinstance(ws.cell(row=hdr + 1 + i, column=10).value, str)
                              and str(ws.cell(row=hdr + 1 + i, column=10).value).startswith("="))]
            if manual:
                print("  INFO 判定为手工下拉（通止规等）的行:", manual)

    if balloons:
        import json
        bl = json.load(open(balloons, encoding="utf-8"))
        if isinstance(bl, dict):
            bl = bl.get("balloons") or bl.get("items") or []
        chk("图上气泡数 == 表格行数", n_items is not None and len(bl) == n_items,
            "%d vs %s" % (len(bl), n_items))
        nums = sorted(int(b[0]) for b in bl)
        chk("气球编号无重复/连续", nums == list(range(1, len(nums) + 1)), "N=%d" % len(nums))

    return res


def main():
    fix_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", help="单个 *_检验资料 目录")
    ap.add_argument("--root", default=None, help="批量：父目录，扫其下所有 *_检验资料 子夹")
    ap.add_argument("--drawing", default=None, help="图号（默认取目录名第一个 _ 之前）")
    ap.add_argument("--balloons", default=None)
    a = ap.parse_args()

    targets = []
    if a.root:
        for d in sorted(glob.glob(os.path.join(a.root, "*_检验资料"))):
            targets.append(d)
        if not targets:
            print("--root 下没有 *_检验资料 子夹:", a.root)
            return 2
    elif a.folder:
        targets = [a.folder]
    else:
        ap.error("要么给目录，要么给 --root")

    allres = []
    for t in targets:
        if not os.path.isdir(t):
            print("目录不存在:", t)
            return 2
        allres += check_one(t, a.drawing if len(targets) == 1 else None, a.balloons)

    bad = [x for x in allres if not x[1]]
    print("\n合计 %d 项检查：PASS %d / FAIL %d" % (len(allres), len(allres) - len(bad), len(bad)))
    if bad:
        print("不通过的项：")
        for n, _, info in bad:
            print("  -", n, info)
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
