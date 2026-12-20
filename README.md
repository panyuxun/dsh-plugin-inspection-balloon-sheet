# dsh-plugin-inspection-balloon-sheet

**机械图纸 PDF → 检验气泡图 + Excel 检验表 + A3 打印版 PDF。**

面向来料/首件检验、过程检验作业指导书和检验记录准备的 DeepSeek Harness（DSH）bundle 插件。安装后为代理注册内置技能 `inspection-balloon-sheet`；技能随包带有实际可运行的图纸气泡绘制、检验表生成、三件套串联和验收脚本，不是只把提示词换个地方存放。

![合成演示图纸生成的三件套预览：A3 纵向零件检验表，上图下表](skill/assets/demo_preview.png)

> 上图完全由包内 `skill/assets/make_demo.py` 与合成 JSON 生成：`DEMO-001 / 合成演示零件`。没有任何真实客户、真实产品尺寸或生产数据。

## 它解决什么

- **图上一个号，表里一行**：在 CAD 图纸旁放编号气泡，Excel 同一编号对应检验项目；气泡数、编号连续性、表行数由验收脚本检查。
- **不用手工排版表格**：先从受控图纸逐项读出尺寸与公差，写成结构化的 `check_sheet.json`；脚本再按固定 A3 纵向版式输出「上半张气泡图、下半张检验表」——一键出 `.xlsx`、气泡图 PDF、由 LibreOffice 转出的 A3 打印版 PDF。读图、定公差与选量具仍由人（或经复核的代理）负责，脚本不会凭空识别并批准尺寸。
- **公差范围 + 自动判定**：数值型项目有 `lo` / `hi`，Excel 判定列用真实公式对检验员录入的实测值自动输出 OK / NG；螺纹、粗糙度、形位公差、外观等可以设手工 OK / NG 下拉，而不是硬造数值范围。
- **坐标可复现，不靠“大概看得见”**：`place2.py` 按精确的引线尖端与栅格墨迹选气泡空位；`draw_balloons.py --lint --check` 帮助发现气泡压住尺寸数字、引线穿字。
- **批量有辅助，但每张都要人核对**：随包提供笔画面貌指纹、差异区域放大和母版坐标迁移脚本，用来缩小重复工作量；绝不会把“自动迁移”冒充成“工程确认”。

## 适用边界（请先读）

✅ 适合：

- CAD 导出的 A3/A4 机械零件 PDF，矢量线条和标注（文字被转成曲线、`get_text()` 为空也可以处理）。
- 单张精细制作；同系列多张在人工复核下批量准备。
- 希望由有资格的质量工程师复核并批准检验项、量具、公差依据的用户。

❌ 不适合直接自动出厂的场景：

- 扫描件/照片等非矢量 PDF（几何定位工具不是为这类图设计的）。
- 代理没有读图能力或看不到原图的纯文本模型——**本包不内置 OCR 引擎**。读字依赖你的 DSH 会话可用的视觉/OCR 工具，且每个尺寸公差都应放大复核。
- 把输出直接当作认证、法规符合性、量具选型审批或实测合格证明。

> ⚠️ 工程文书草稿：**`verify_sheet.py` 全 PASS 只能证明文件齐全、页面正确、编号对齐、至少一行等结构与一致性，不能证明尺寸公差抄读正确。** 看图抄录可能存在误差；图样不清必须标注待确认，最终由用户与质量工程师逐项对照受控原图批准。代理不得编造尺寸、检测数据或声称已做实物检验。

## 安装

### 从插件市场（上架后）

在 DSH 插件市场搜索本包名安装即可。作者尚未代为发布；仓库/压缩包是上架候选，实际是否已上架以市场页面为准。

### 本地安装发布包

将 `dsh-plugin-inspection-balloon-sheet-1.0.0.tgz` 作为本地插件安装到你的 DSH profile（条目名 `dsh-plugin-inspection-balloon-sheet`）：在 DSH 插件设置中选择本地插件/安装包，或让代理用官方 `plugin_manager` 的本地目录安装入口指向解包目录。它是标准 DSH bundle：`package.json` 的 `dsh.bundle.patch` 指向 `cordis.patch.yml`，入口 `lib/index.js` 使用命名导出 `name` / `inject` / `apply`，通过 `ctx.skills.registerProvider` 注册技能；显示元数据由 `locale/zh.json`、`locale/en.json` 与 `icon.svg` 提供。安装插件本身只登记技能并提供说明，**不会执行 Python、不会上传图纸**。

插件声明零 npm 运行时依赖（`dependencies` 为空）；文件是普通 ESM JavaScript，不需要编译。运行环境：DSH `^0.3.0-rc.4`、Node.js ≥ 20；主要脚本只依赖 Python 3.10+。

### Python 运行依赖

脚本为独立 Python 程序，由代理在需要处理图纸时调用：

```powershell
python -m pip install -r "<包目录>\skill\requirements.txt"
```

依赖：`pymupdf`、`openpyxl`、`Pillow`、`numpy`。三件套中的打印版 PDF 另需本机 LibreOffice，且 `soffice` 位于 PATH、设置了 `SOFFICE_PATH` 或通过 `--soffice` 指定；缺 LibreOffice 时仍可生成 PDF 气泡图与 Excel，但脚本会明确报缺，不会伪造打印版。

## 使用

安装后在对话里直接说，例如：

- “把这张图纸做成检验气泡图和 Excel 检验表，A3 上图下表。”
- “这批同系列零件图按这张母版准备首件检验资料，每张都输出三件套。”
- “已有 balloons.json 和 check_sheet.json，帮我生成并验收。”

代理加载 `inspection-balloon-sheet` 技能，按流程读图、写 `balloons.json` / `check_sheet.json`、生成并检查。也可自己跑脚本，完整说明见 [`skill/SKILL.md`](skill/SKILL.md)。最小示例：

```powershell
$s = "<包目录>\skill\scripts"
$demo = "<包目录>\skill\assets"
python "$s\make_deliverables.py" `
  --pdf "$demo\demo_drawing.pdf" --balloons "$demo\balloons.example.json" `
  --spec "$demo\check_sheet.example.json" --outdir ".\out\DEMO-001_demo" `
  --prefix "DEMO-001_示例零件" --no-copy-src
python "$s\verify_sheet.py" ".\out\DEMO-001_demo" --drawing DEMO-001 --balloons "$demo\balloons.example.json"
```

输出示例：

```text
PASS 三件套齐全
PASS 气泡图 = 1 页 A3/A4 幅面
PASS 打印版 = 1 页 A3 纵向
PASS xlsx = A3 + 纵向 + 缩放1页
PASS xlsx 内嵌图纸 1 张
PASS E2 图号 == DEMO-001
PASS 找到表头「序号」行
PASS 至少 1 个检验项   N=4
PASS 气泡号连续 1..N   N=4
INFO 判定为手工下拉（通止规等）的行: [3]
PASS 图上气泡数 == 表格行数   4 vs 4
PASS 气球编号无重复/连续   N=4
```

### Excel 结构

- A3 纵向、适配一页；上半张为内嵌气泡图，下半张为表头 + 逐项检验表。
- 列：序号 / 气泡号 / 检验项目 / 图纸标注 / 公差或范围 / 下限 / 上限 / 量具或检验方法 / 检测数据 / 判定 / 备注。
- 判定公式：`=IF($I{r}="","",IF(ISNUMBER($I{r}),IF(AND($I{r}>=$F{r},$I{r}<=$G{r}),"OK","NG"),""))`，只对录入的实测数值做闭区间比较。
- 任一项上下限为空：该行判定使用 `OK,NG` 下拉，适合通止规、外观、耐压等手判项。
- 检验员填写检测数据，检验结论/签名/日期留给实际流程签署。

## 对原始个人技能的公开化改动

这个发布候选来自作者自用的图纸检验技能，但不含个人环境与真实生产样板：

- **删除真实图纸/客户/零件例子**：作者自用实做图纸的预览、真实零件规格与坐标不在包中；替换为纯合成的 `DEMO-001`（4 项合成标注）及其 JSON。合成示例仅用于冒烟测试，不是可直接用于真实零件的规格。
- **删除本机路径**：用相对技能资源目录和 `SOFFICE_PATH` / `--soffice` / 常见安装位置查找，不再绑定某台电脑的 LibreOffice 或 DSH Python 路径。
- **清除公司特定依赖**：不调用任何私有样册/知识库、不连接公司内网、不包含凭据。
- **加固**：空检验项、格式错误的气泡行、缺失图片、非法页面参数、不存在的输出目录给出明确错误；`verify_sheet.py` 不再把空/不存在目录当通过。
- **可移植性**：气泡选位边界按输入 PDF 页面尺寸计算；气泡图接受 A3/A4 幅面；不内置 OCR，不夸大能力。

## 测试与验证

```powershell
npm test
```

`tests/provider.test.mjs`：验证技能注册元数据、资源路径、`package.json` 清单/图标/locale、未知技能拒绝、隐私/凭据扫描。`tests/pipeline.test.mjs`：用 Python 从合成 PDF 实际生成三件套并通过 `verify_sheet.py`，独立回读 PDF 与 OOXML 检查内嵌图、A3 纵向/一页适配、图号、行数、数值上下限与 Excel 公式/下拉、坏输入被拒绝、不存在的目录不与成功混淆；再调用 `tests/recalc_check.py` 让 LibreOffice 重算实际录入值，核对 OK/NG 边界公式（含下限/上限闭区间）与手工通止规下拉行。需要本机 Python 依赖；无 LibreOffice 时打印版测试会明确 skip 并报告（不代表三件套 PDF 已生成）。参考运行环境为 Windows、Node.js 24、Python 3.13、LibreOffice；其他系统未做实机验证。`npm pack` 的发布包只含运行文件，`tests/` 不随 npm 包分发，克隆源码仓库后可运行完整测试。

## 隐私

- 插件运行时只处理本地文件；无网络请求、无遥测、无云上传、无外部服务调用。
- 图纸可能含商业机密：只在你授权的工作区处理；不要将输出目录、临时 JSON 或含图预览提交到公共仓库。生成的交付物由用户自行保管。

## License

MIT。见 `LICENSE`。欢迎在仓库 Issue 报告读图难题、提供**脱敏/可公开**的合成样例或贡献修复；请勿上传真实客户图纸与商业机密。英文概览见 [`README.en.md`](README.en.md)。
