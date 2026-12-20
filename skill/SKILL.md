---
name: inspection-balloon-sheet
description: 把机械零件图纸 PDF（CAD 导出的 A3/A4 矢量图）做成「检验气泡图 + Excel 检验表 + A3 打印版 PDF」三件套：图上的圆圈编号与逐项检验表一一对应，表内含图纸标注、公差范围、上下限、量具、检测数据栏和自动 OK/NG 判定。用于首件检验、检验作业指导书、气泡图、上图下表，也可辅助批量同系列图纸。
---

# 图纸 → 检验气泡图 + 检验表

## 定位与安全边界

把 CAD 导出的零件 PDF 做成车间可核对的检验资料：

| 产出（默认 `<图号>_<零件名>_...`） | 用途 |
|---|---|
| `_检验气泡图.pdf` | 原图 + 带编号的圆圈气泡；原图纸幅面，矢量绘制。 |
| `_检验表.xlsx` | 可编辑；A3 纵向一页，上半张内嵌气泡图，下半张逐项检验表。 |
| `_检验表(A3打印版).pdf` | 由上面的工作簿经 LibreOffice 无头转换，供不开 Excel 的人打印。 |

**这是工程文书草稿工具，不是自动出检验结论的认证软件。**

- 所有尺寸、公差、材料、检验项目、量具必须来自受控原图与工程师确认；看不清/被线遮挡的标注写「图样不清，需确认」，**绝不猜、不补全、不从相似图直接继承而不再核对**。
- 程序能可靠地画气泡、算公式、排版，但**不会自动证明读到的字就是正确的尺寸**。交付前必须由有资格的人对照原图逐项复核并批准。自动 OK/NG 只是对录入的「检测数据」与上下限做算术比较，不代替量测与质量判定。
- 工作簿里保留检测数据为空，等待检验员填写，不要把演示数据当真实测量结果。

## 环境准备

- 需要 Python 3.10+ 与 Node.js 不需要（脚本均为纯 Python）。
- 第三方依赖见同目录 `requirements.txt`：`pymupdf`、`openpyxl`、`Pillow`、`numpy`。在所用 Python 环境安装：`python -m pip install -r <技能目录>\requirements.txt`。
- 生成 A3 打印版 PDF 另需 LibreOffice（`soffice` 在 PATH，或设置 `SOFFICE_PATH`，或给 `make_deliverables.py --soffice <路径>`）。只出气泡图和 Excel 不依赖它。
- **不内置 OCR/视觉模型**。本技能面向能看图、裁图、调用脚本的代理会话；读尺寸依赖会话的多模态读图能力或另配的 OCR，且必须复核。纯文本模型不应声称已读清标注。
- 适用：由 CAD 导出的矢量 PDF，页面 A3/A4 横向或纵向。文字可能是曲线（`get_text()` 为空），这是正常的；程序按几何与像素定位。扫描图片/手机照片不属于已验证输入，须先矢量重绘或人工处理。

下文 `<skill>` 指本文件所在目录（DSH 加载技能时会在资源提示给出绝对路径）。

## 脚本地图

| 脚本 | 作用 |
|---|---|
| `probe_pdf.py 图纸.pdf [--clusters]` | 页数/幅面、可提取文字、线宽、最长横竖线、小图元聚类（直径符号等锚点）。 |
| `tiles.py 图纸.pdf 输出目录 --dpi 1200 "名:x0,y0,x1,y1[:cw]"…` | 按 pt 坐标一次裁多块放大图；`--list`/`--auto` 可用。 |
| `contact_sheet.py 图纸.pdf -o contact.png [--cluster 10] [--region x0,y0,x1,y1]` | 把几何聚出的文字块裁出拼成带编号的拼图，同时写 `blocks.json`、可选 `clusters.json`。适合字被炸成曲线、旋转标注被拆开的图。 |
| `grid_overlay.py`、`textblocks.py`、`anchors.py` | 细网格裁图、笔画聚块、候选尺寸线/符号锚点，辅助精确读图。 |
| `texthash.py`、`diffdrawings.py`、`transfer.py`、`survey.py` | **批量候选**工具：笔画指纹、差异区放大、母版气泡坐标迁移、版式分组。适用于同系列近似图，所有继承结果必须逐张人工核对；图案/文字的像素相似不等于尺寸相同。 |
| `place_balloons.py 图纸.pdf blocks.json mapping.json -o balloons.json` | 给块编号或近似坐标，自动选空位放气泡； `--debug` 可选。 |
| `place2.py 图纸.pdf items.json -o balloons.json` | 更推荐：每项给精确的引线目标 `tip`，程序栅格化算墨迹，选不与文字/线重叠的气泡位置；可给 `r/hint/fixed/zone`，输出确定可复现。 |
| `draw_balloons.py 图纸.pdf balloons.json --lint` | 只体检：量每个气泡内墨迹占比。不加 `-o` 不写图。 |
| `draw_balloons.py 图纸.pdf balloons.json -o <目录> --prefix <前缀> [--check x0,y0,x1,y1]` | 画矢量气泡输出 `_检验气泡图.pdf` 与 `bubble.png`；`--check` 另出局部放大。 |
| `build_check_sheet.py check_sheet.json bubble.png 输出.xlsx` | 从规格 JSON 生成上图下表的 A3 纵向工作簿。 |
| `make_deliverables.py --pdf 图纸.pdf --balloons balloons.json --spec check_sheet.json --outdir <目录> --prefix <图号>_<零件名> [--no-copy-src] [--soffice <路径>]` | 一条命令出三件套；也会生成 `bubble.png` 与 `_spec_tuned.json`。outdir 应使用空的新目录或专属交付目录。 |
| `verify_sheet.py <交付目录> --drawing <图号> --balloons balloons.json` | 结构与一致性验收（见后）；只验证文件/编号/页面等，不证明标注读对。 |

**先看内置合成示例**：`assets/demo_drawing.pdf` 是代码合成、无任何真实零件的演示图（标题写明 SYNTHETIC，DEMO-001），配 `balloons.example.json`、`check_sheet.example.json`。`assets/make_demo.py` 可重新生成它。先跑一遍能确认环境与版式，不能把它当生产数据模板直接套真实尺寸。

## 流程

### 1. 明确交付范围并探测图纸

先问清（若任务已明确则不必重复问）：图号、零件名、是否按图纸全部标注逐项列检、未注公差依据、是否有指定量具/抽检方案、交付目录。批量任务先做一张样板并由人确认，再扩展。

```powershell
python <skill>\scripts\probe_pdf.py 图纸.pdf
python <skill>\scripts\contact_sheet.py 图纸.pdf -o work\contact.png --cluster 10
```

记下页面尺寸、有无文本层、主轮廓/尺寸线位置。CAD 标题栏比例可能不可信：用已知长度与其 PDF 线条长度反推 mm/pt，并用第二个尺寸交叉验证；不同系列不能套用同一常数。

### 2. 读图：逐项抄录，保留出处

- 用 `tiles.py` 在大 DPI 下裁局部图，逐处读清：直径（含上下偏差）、长度/宽度、角度、圆角、螺纹、`2-Øx 深y`、形位公差框、粗糙度、标题栏（图号/材料/比例/未注公差），以及技术要求。
- 标注密集时用 `contact_sheet.py --dpi 700~1200` 看带编号的块；必要时 `grid_overlay.py --step 5 --dpi 700` 精定位。只依据看清的字形，不靠预期。
- 公差规则：
  - 有明确上下偏差就照抄并换算为数值范围；没有才按标题栏未注公差表，须在备注写明来源。
  - 螺纹未注精度可依图纸指定标准/约定（如适用 GB/T 197 内螺纹 6H），量具写螺纹塞规；通止规类不给数值上下限，让判定列走手选下拉。
  - 形位公差是上限：`lo=0, hi=公差值`，量具可为三坐标/圆度仪等，并按实际要求填写；粗糙度也作为检验项，`lo=0, hi=Ra值`。
  - 重复标注/参考尺寸只列一次；技术要求（无毛刺、未注倒角/圆角等）可写进表尾要求或备注，是否单列气泡依客户规范，不要凭空造尺寸。
- 图样不清、标准版本不明、材料/工艺未知时：在 `note` 写待确认，并在给用户的回复里显式列出；不得用其它图纸或记忆补齐。

### 3. 写两类 JSON

**`balloons.json`**：列表，每行 `[编号, tip_x, tip_y, bubble_cx, bubble_cy, (可选)半径]`，坐标是 PDF pt、原点左上、y 向下。

```json
[
  [1, 210, 365, 210, 430],
  [2, 480, 365, 480, 430, 8.0]
]
```

- `tip` 是引线尖端，必须落在对应尺寸线/数字旁；编号与检验表 `bubble` 一一对应，建议从 1 连续。
- 自动放位见下节；密集图建议自己先根据坐标锚点写 `items.json` 再 `place2.py` 求气泡圆心。

**`check_sheet.json`**（完整字段示例见 `assets/check_sheet.example.json`）：

```json
{
  "part": {"drawing": "DEMO-001", "name": "合成演示零件（非真实图纸）", "material": "DEMO", "qty": "1"},
  "items": [
    {"bubble": 1, "name": "外径 Ø40", "spec": "Ø40 0/-0.10", "range": "39.90 ~ 40.00", "lo": 39.9, "hi": 40.0, "tool": "外径千分尺", "note": "示例"},
    {"bubble": 3, "name": "内螺纹 M8×1.25", "spec": "M8×1.25-6H", "range": "6H（通止规）", "lo": null, "hi": null, "tool": "螺纹塞规 M8×1.25-6H", "note": "示例：手判"}
  ]
}
```

- `lo`/`hi` 都为数值才启用自动公式判定；若任一项为 `null`，判定列为「OK / NG」下拉，由检验员按通止规/外观等手判。切勿为了“自动”给螺纹、外观强造数值上下限。
- `tool` 写实际量具/方法；不要声称某量具已被批准，必要时备注「示例/按检验规范」。
- 填写前核对 `items` 非空、编号连续且与气泡一致、上限≥下限。

### 4. 放气泡并检查

**单张推荐**：给每项找到精确的尺寸锚点，写 `items.json`：

```json
[
  {"n": 1, "tip": [210, 365], "r": 8, "hint": "down"},
  {"n": 2, "tip": [480, 365], "r": 8, "hint": "down"}
]
```

`tip` 用 `probe_pdf.py` 的长线/聚类坐标定位，别靠缩放后预览目测。`hint` 可取上/下/左/右等方向；死角可在 `fixed` 给定圆心、`zone` 限候选矩形。然后：

```powershell
python <skill>\scripts\place2.py 图纸.pdf items.json -o balloons.json
python <skill>\scripts\draw_balloons.py 图纸.pdf balloons.json --lint
```

`--lint` 墨迹阈值：圆内墨迹 `<3%` 空白好；`3~8%` 骑在线上可接受；`>8%` 可能压住数字/剖面线，必须移动。再画图并用放大裁图逐项目检：①尖端是否指向**正确**的尺寸；②引线是否穿过别的文字；③气泡是否压住标注；④目标/气泡是否落到空白处。

**批量**：可用 `place_balloons.py`，或对母版用 `texthash.py` / `diffdrawings.py` / `transfer.py` 找候选再逐张人工核对。任何自动迁移、自动吸附、像素相似都只给候选；表面看起来排版通过也算不得尺寸读对。

### 5. 生成三件套并验收

```powershell
python <skill>\scripts\make_deliverables.py `
  --pdf 图纸.pdf --balloons balloons.json --spec check_sheet.json `
  --outdir "交付\DEMO-001_示例零件" --prefix "DEMO-001_示例零件" --no-copy-src
python <skill>\scripts\verify_sheet.py "交付\DEMO-001_示例零件" --drawing DEMO-001 --balloons balloons.json
```

`verify_sheet.py` 检查：目录存在、三件套齐全、气泡图 1 页且为 A3/A4 幅面、打印版 1 页 A3 纵向、xlsx 为 A3 纵向缩放一页、至少 1 个检验项、xlsx 内嵌图纸 1 张、E2 图号一致、找到表头行、图号气泡号连续/不重复、气泡数=行数。INFO 提示哪些行是手工下拉。**PASS 仅表示文件结构和编号一致，不代表图纸抄录/量具/工程结论正确。**

之后仍需打开/渲染产物检查版面（文字截断、气泡清晰、表内公式与数值），并让工程师复核原图对照。LibreOffice 缺失时三件套中的打印版会明确失败；可安装后重试，或仅用 Excel 打开 xlsx 打印，但不能谎称已生成打印 PDF。

### 6. 自动判定公式（工作簿内）

- `=IF($I{r}="","",IF(ISNUMBER($I{r}),IF(AND($I{r}>=$F{r},$I{r}<=$G{r}),"OK","NG"),""))`：检测数据落于闭区间 [lo, hi] 判 OK，否则 NG；空值保持空白。
- 螺纹/外观等：判定列数据验证下拉 `OK,NG`。
- 只有录入实测值的检验员对该数据负责；代理只演示可用空表，不伪造实测结果，也不把公式重算失败当成合格。

## 交付时必须说清

- 实际生成文件路径、项数/气泡数、`verify_sheet.py` 结果；说明哪些项是人工下拉、哪些标注图样不清需确认。
- 未做或无法确认的：例如未逐字 OCR、未核实未注公差标准版本、未做量具能力/抽样方案评估、未在生产环境验证打印机。不要把工具验证说成计量器具或质量管理体系认证。
- 输出是可编辑草稿；正式发布前由用户/质量工程师确认图号、公差、量具、抽样与批准流程。插件不联网上传任何图纸。
