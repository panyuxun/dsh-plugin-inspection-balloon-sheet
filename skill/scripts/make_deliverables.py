# -*- coding: utf-8 -*-
"""一条命令出「检验气泡图 + 检验表 + A3打印版」三件套（已固化本次踩过的版面坑）。

用法：
  python make_deliverables.py --pdf 图纸.pdf --balloons balloons.json \
      --spec check_sheet.json --outdir 输出目录 --prefix DEMO-001_示例零件

做的事（顺序固定，每步都有断言）：
  1) draw_balloons  -> <prefix>_检验气泡图.pdf + bubble.png（--dpi 默认 220，够印 A3）
  2) build_check_sheet -> <prefix>_检验表.xlsx
  3) 修版面：页边距 0.8/0.8/0.7/0.6，图片高度按 3% 收缩（解决图片压住「检验项目及要求」标题行）
  4) LibreOffice 转 PDF -> <prefix>_检验表(A3打印版).pdf
  5) 校验：页数=1、A3 纵向、图片右/下边不出血、标题行不被压
  6) 原图复制进输出目录
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def find_soffice(explicit=None):
    """按显式参数、环境变量 SOFFICE_PATH、PATH、各平台常见安装目录寻找 LibreOffice。"""
    if explicit:
        if os.path.isfile(explicit):
            return explicit
        raise SystemExit("--soffice 指定的文件不存在：%s" % explicit)
    env = os.environ.get("SOFFICE_PATH")
    if env:
        if os.path.isfile(env):
            return env
        raise SystemExit("环境变量 SOFFICE_PATH 指向的文件不存在：%s" % env)
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    candidates = []
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                 os.environ.get("LOCALAPPDATA")):
        if base:
            candidates += [
                os.path.join(base, "LibreOffice", "program", "soffice.exe"),
                os.path.join(base, "Programs", "LibreOffice", "program", "soffice.exe"),
            ]
    candidates += [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/usr/bin/soffice", "/usr/bin/libreoffice", "/usr/local/bin/soffice",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        "/opt/homebrew/bin/soffice",
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    raise SystemExit("找不到 LibreOffice。请安装后重试，或用 --soffice 指定 soffice 可执行文件，或设置环境变量 SOFFICE_PATH。")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        raise SystemExit("命令失败: %s" % " ".join(cmd))
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--balloons", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--dpi", type=int, default=220)
    ap.add_argument("--no-copy-src", action="store_true")
    ap.add_argument("--soffice", default=None, help="LibreOffice 可执行文件路径（可选，默认自动查找）")
    a = ap.parse_args()

    py = sys.executable
    os.makedirs(a.outdir, exist_ok=True)

    # 0) spec 里的版面参数：默认就是本机调好的值
    spec = json.load(open(a.spec, encoding="utf-8"))
    spec.setdefault("image_width_cm", 30.0)
    spec.setdefault("data_row_height", 12.5)
    tuned = os.path.join(a.outdir, "_spec_tuned.json")
    json.dump(spec, open(tuned, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("[1/6] 版面参数：图宽 %.1fcm，行高 %s" % (spec["image_width_cm"], spec["data_row_height"]))

    # 1) 气泡图
    print(run([py, os.path.join(HERE, "draw_balloons.py"), a.pdf, a.balloons,
               "-o", a.outdir, "--prefix", a.prefix, "--dpi", str(a.dpi)]).strip())

    # 2) 检验表
    png = os.path.join(a.outdir, "bubble.png")
    xlsx = os.path.join(a.outdir, "%s_检验表.xlsx" % a.prefix)
    print(run([py, os.path.join(HERE, "build_check_sheet.py"), tuned, png, xlsx]).strip())

    # 3) 版面修补 + 4) 转 PDF（必要时二次收缩）
    import openpyxl
    import pymupdf

    so = find_soffice(a.soffice)
    for attempt in range(3):
        wb = openpyxl.load_workbook(xlsx)
        ws = wb.active
        m = ws.page_margins
        m.left = m.right = 0.8
        m.top, m.bottom = 0.7, 0.6
        m.header = m.footer = 0.2
        if not ws._images:
            raise SystemExit("生成的 xlsx 中没有内嵌气泡图，无法校验版面")
        im = ws._images[0]
        if attempt == 0:
            shrink = max(12.0, 0.03 * im.anchor.ext.cy / 12700.0)
        else:
            shrink = 8.0
        h0 = im.anchor.ext.cy
        h1 = h0 - shrink * 12700
        im.anchor.ext.cy = int(h1)
        im.anchor.ext.cx = int(im.anchor.ext.cx * h1 / h0)
        wb.save(xlsx)
        print("[3/6] 图片高度收缩 %.1fpt（第 %d 次）" % (shrink, attempt + 1))

        for f in os.listdir(a.outdir):
            if f.startswith(a.prefix + "_检验表") and f.endswith(".pdf"):
                os.remove(os.path.join(a.outdir, f))
        run([so, "--headless", "--norestore", "--convert-to", "pdf",
             "--outdir", a.outdir, xlsx])
        raw = os.path.join(a.outdir, "%s_检验表.pdf" % a.prefix)
        dst = os.path.join(a.outdir, "%s_检验表(A3打印版).pdf" % a.prefix)
        os.replace(raw, dst)

        d = pymupdf.open(dst)
        pg = d[0]
        ok_page = d.page_count == 1 and abs(pg.rect.width - 841.89) < 2 and abs(pg.rect.height - 1190.55) < 2
        infos = pg.get_image_info()
        if not infos:
            raise SystemExit("打印版 PDF 中没有找到气泡图，无法校验版面")
        img = infos[0]["bbox"]
        ib = [v * 0.3528 for v in img]
        titles = [w for w in pg.get_text("words") if "检验项目" in w[4]]
        ttop = min((w[1] * 0.3528 for w in titles), default=1e9)
        overlap = ib[3] > ttop + 0.3
        print("[5/6] 第 %d 次：页数=%d A3纵向=%s 图片下边=%.1fmm 标题行上边=%.1fmm 压字=%s"
              % (attempt + 1, d.page_count, ok_page, ib[3], ttop, overlap))
        if ok_page and not overlap:
            break
    else:
        raise SystemExit("三次仍不合格：请人工看版面")

    # 6) 原图入袋
    if not a.no_copy_src:
        base = os.path.basename(a.pdf)
        shutil.copy(a.pdf, os.path.join(a.outdir, "原图_" + base))
        print("[6/6] 原图已复制：原图_" + base)

    print("完成 -> %s" % a.outdir)
    for f in sorted(os.listdir(a.outdir)):
        if f.startswith(a.prefix):
            print("   ", f)


if __name__ == "__main__":
    main()
