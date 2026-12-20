# -*- coding: utf-8 -*-
"""生成「上图下表」检验表 Excel（默认 A3 纵向、一页打印）。

用法：
    python build_check_sheet.py check_sheet.json bubble.png 输出.xlsx

check_sheet.json 格式见 assets/check_sheet.example.json。
要点：
  * 图片宽度 image_width_cm 决定图片占位行高，默认 26cm（A3 纵向，高约 18.4cm）
  * lo/hi 同时给出 → 判定列写公式自动 OK/NG；给 null → 判定列留空并加 OK/NG 下拉
  * 图片占位行数 = 24，行高 21.7pt（24 × 21.7 = 521pt ≈ 18.4cm），改图宽要同步改
"""
import argparse
import json
import os
import sys


def build(spec, png, out_xlsx):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    from openpyxl.utils.cell import range_boundaries
    from openpyxl.worksheet.properties import PageSetupProperties
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.worksheet.datavalidation import DataValidation
    from PIL import Image as PILImage

    FONT = "宋体"
    thin = Side(style="thin", color="000000")
    BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
    F_TITLE = Font(name=FONT, size=20, bold=True)
    F_HEAD = Font(name=FONT, size=10, bold=True)
    F_BODY = Font(name=FONT, size=9)
    F_SMALL = Font(name=FONT, size=8)
    CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
    LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
    FILL_HEAD = PatternFill("solid", fgColor="DCE6F1")
    FILL_INPUT = PatternFill("solid", fgColor="FFF9E0")
    FILL_LABEL = PatternFill("solid", fgColor="F2F2F2")

    if not isinstance(spec, dict):
        raise ValueError("check_sheet.json 顶层必须是对象")
    part = spec.get("part") or {}
    items = spec.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("check_sheet.json 的 items 必须是非空数组（每个气泡/检验项一行）")
    if not os.path.isfile(png):
        raise ValueError("找不到气泡图 PNG：%s" % png)
    wcm = spec.get("image_width_cm", 26.0)
    if not isinstance(wcm, (int, float)) or wcm <= 0 or wcm > 42:
        raise ValueError("image_width_cm 应在 (0, 42] 范围内")
    data_h = spec.get("data_row_height") or (16 if len(items) <= 26 else 14)
    if data_h <= 0:
        raise ValueError("data_row_height 必须大于 0")

    wb = Workbook()
    ws = wb.active
    ws.title = "检验表"
    ws.sheet_view.showGridLines = False
    for k, v in {"A": 9.5, "B": 6.5, "C": 18.0, "D": 17.0, "E": 19.0, "F": 9.0,
                 "G": 9.0, "H": 20.0, "I": 12.0, "J": 8.0, "K": 22.0}.items():
        ws.column_dimensions[k].width = v

    def setrow(r, h):
        ws.row_dimensions[r].height = h

    def box(rng):
        c1, r1, c2, r2 = range_boundaries(rng)
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                ws.cell(row=r, column=c).border = BORDER

    def m(rng, value=None, font=F_BODY, align=CENTER, fill=None):
        ws.merge_cells(rng)
        c = ws[rng.split(":")[0]]
        if value is not None:
            c.value = value
        c.font, c.alignment = font, align
        if fill:
            c.fill = fill
        box(rng)

    # 标题 + 表头
    setrow(1, 40)
    m("A1:K1", spec.get("title", "零 件 检 验 表"), F_TITLE)

    setrow(2, 26)
    m("A2:A2", "零件名称", F_HEAD, CENTER, FILL_LABEL)
    m("B2:C2", part.get("name", ""), F_BODY)
    m("D2:D2", "图号", F_HEAD, CENTER, FILL_LABEL)
    m("E2:F2", part.get("drawing", ""), F_BODY)
    m("G2:G2", "材料", F_HEAD, CENTER, FILL_LABEL)
    m("H2:H2", part.get("material", ""), F_BODY)
    m("I2:I2", "数量", F_HEAD, CENTER, FILL_LABEL)
    m("J2:J2", str(part.get("qty", "")), F_BODY)
    m("K2:K2", "版本 " + str(part.get("rev", "")), F_BODY)

    setrow(3, 26)
    m("A3:A3", "检验类别", F_HEAD, CENTER, FILL_LABEL)
    m("B3:C3", part.get("category", "全尺寸检验（首件 / 巡检）"), F_BODY)
    m("D3:D3", "比例", F_HEAD, CENTER, FILL_LABEL)
    m("E3:E3", part.get("scale", "1 : 1"), F_BODY)
    m("F3:F3", "单位", F_HEAD, CENTER, FILL_LABEL)
    m("G3:G3", part.get("unit", "mm"), F_BODY, CENTER)
    m("H3:H3", "未注公差", F_HEAD, CENTER, FILL_LABEL)
    m("I3:K3", part.get("tolerance_note", "线性 GB/T1804-m"), F_SMALL, LEFT)

    setrow(4, 6)
    m("A4:K4")

    # 图片区：24 行 × 21.7pt = 520.8pt ≈ 18.38cm
    IMG_TOP, IMG_ROWS, IMG_ROW_H = 5, 24, 21.7
    need_cm = IMG_ROWS * IMG_ROW_H / 72 * 2.54
    with PILImage.open(png) as p:
        w_px, h_px = p.size
    img_h_cm = wcm * h_px / w_px
    if abs(img_h_cm - need_cm) > 0.25:
        IMG_ROW_H = wcm * h_px / w_px / 2.54 * 72 / IMG_ROWS
        print("[info] 按图宽 %.1fcm 自动调整图片占位行高为 %.2fpt" % (wcm, IMG_ROW_H))
    for r in range(IMG_TOP, IMG_TOP + IMG_ROWS):
        setrow(r, IMG_ROW_H)
    m("A%d:K%d" % (IMG_TOP, IMG_TOP + IMG_ROWS - 1))

    img = XLImage(png)
    px_w = wcm / 2.54 * 96.0
    img.width = px_w
    img.height = px_w * h_px / w_px
    ws.add_image(img, "A%d" % IMG_TOP)

    # 表体
    HDR = IMG_TOP + IMG_ROWS
    setrow(HDR, 18)
    m("A%d:K%d" % (HDR, HDR), spec.get("table_title", "检验项目及要求（气泡号与图中数字一一对应）"),
      Font(name=FONT, size=10, bold=True), LEFT, FILL_LABEL)

    setrow(HDR + 1, 26)
    heads = ["序号", "气泡号", "检验项目", "图纸标注", "公差 / 范围", "下限", "上限",
             "量具 / 检验方法", "检测数据", "判定", "备注"]
    for i, h in enumerate(heads, start=1):
        c = ws.cell(row=HDR + 1, column=i, value=h)
        c.font, c.alignment, c.fill = F_HEAD, CENTER, FILL_HEAD
    box("A%d:K%d" % (HDR + 1, HDR + 1))

    first = HDR + 2
    manual_rows = []
    for i, it in enumerate(items):
        r = first + i
        setrow(r, data_h)
        vals = [i + 1, it.get("bubble", ""), it.get("name", ""), it.get("spec", ""),
                it.get("range", ""), it.get("lo"), it.get("hi"), it.get("tool", ""),
                None, None, it.get("note", "")]
        for j, v in enumerate(vals, start=1):
            c = ws.cell(row=r, column=j, value=v)
            c.font = F_BODY
            c.alignment = LEFT if j in (3, 4, 8, 11) else CENTER
            if j in (6, 7):
                c.number_format = "0.000"
                c.font = F_SMALL
            if j == 9:
                c.fill = FILL_INPUT
        lo, hi = it.get("lo"), it.get("hi")
        auto = it.get("auto", True) and (lo is not None) and (hi is not None)
        jc = ws["J%d" % r]
        if auto:
            jc.value = ('=IF($I{r}="","",IF(ISNUMBER($I{r}),'
                        'IF(AND($I{r}>=$F{r},$I{r}<=$G{r}),"OK","NG"),""))').format(r=r)
        else:
            jc.value = ""
            manual_rows.append(r)
        jc.font, jc.alignment = F_BODY, CENTER
    box("A%d:K%d" % (first, first + len(items) - 1))
    last = first + len(items) - 1

    ws.conditional_formatting.add(
        "J%d:J%d" % (first, last),
        FormulaRule(formula=['J%d="NG"' % first], fill=PatternFill("solid", fgColor="FFC7CE"),
                    font=Font(name=FONT, size=9, color="9C0006", bold=True)))
    ws.conditional_formatting.add(
        "J%d:J%d" % (first, last),
        FormulaRule(formula=['J%d="OK"' % first], fill=PatternFill("solid", fgColor="C6EFCE"),
                    font=Font(name=FONT, size=9, color="006100", bold=True)))

    if manual_rows:
        dv = DataValidation(type="list", formula1='"OK,NG"', allow_blank=True)
        ws.add_data_validation(dv)
        for r in manual_rows:
            dv.add(ws["J%d" % r])

    # 说明 + 签名
    r = last + 1
    setrow(r, 30)
    m("A%d:K%d" % (r, r), spec.get("requirements", ""), F_SMALL, LEFT)
    r += 1
    setrow(r, 30)
    m("A%d:K%d" % (r, r), spec.get("instructions", ""), F_SMALL, LEFT)

    r += 1
    setrow(r, 26)
    labels = spec.get("signature", ["检验结论", "检验员", "日期"])
    m("A%d:B%d" % (r, r), labels[0], F_HEAD, CENTER, FILL_LABEL)
    m("C%d:F%d" % (r, r), "", F_BODY)
    m("G%d:G%d" % (r, r), labels[1], F_HEAD, CENTER, FILL_LABEL)
    m("H%d:H%d" % (r, r), "", F_BODY)
    m("I%d:I%d" % (r, r), labels[2], F_HEAD, CENTER, FILL_LABEL)
    m("J%d:K%d" % (r, r), "", F_BODY)

    # 打印设置：A3 纵向、缩放 1 页
    ws.print_area = "A1:K%d" % r
    ws.page_setup.paperSize = 8
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_margins.left = ws.page_margins.right = 1.1
    ws.page_margins.top = ws.page_margins.bottom = 0.9
    ws.page_margins.header = ws.page_margins.footer = 0
    ws.print_options.horizontalCentered = True

    parent = os.path.dirname(os.path.abspath(out_xlsx))
    os.makedirs(parent, exist_ok=True)
    wb.save(out_xlsx)
    total_cm = (40 + 26 + 26 + 6 + IMG_ROWS * IMG_ROW_H + 18 + 26
                + len(items) * data_h + 30 + 30 + 26) / 72 * 2.54
    print("saved", out_xlsx, "| 估算总高 %.1fcm（A3 可用约 40cm）" % total_cm)
    if total_cm > 40.0:
        print("[warn] 超过 A3 一页高度，请减小 image_width_cm 或行高")
    return out_xlsx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("png")
    ap.add_argument("out")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    build(spec, a.png, a.out)


if __name__ == "__main__":
    main()
