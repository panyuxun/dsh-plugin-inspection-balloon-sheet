# 更新记录

## 1.0.0 — 2026-12-20

首个可分发版本。

- 以 DSH bundle 插件注册 `inspection-balloon-sheet` skill，随包提供图纸气泡绘制、检验表生成、一键三件套、验收与定位辅助脚本。
- 删除内部个人路径与真实零件/客户样例；仓库内只保留明确标注为合成的 `DEMO-001` 演示图纸、4 项合成规格和对应气泡坐标。
- `make_deliverables.py`：LibreOffice 查找跨平台化（`--soffice`、`SOFFICE_PATH`、PATH、常见安装目录），无图片或缺失依赖时给出明确失败原因。
- `build_check_sheet.py` / `draw_balloons.py`：增加空 items、坏气泡行、缺图、非法版面参数校验。
- `verify_sheet.py`：目录不存在不再误报通过；要求至少 1 个检验项；兼容 `{balloons:[...]}` 输入；明确“校验通过≠尺寸抄录正确”。
- `place2.py` / `place_balloons.py`：选位边界改为按当前 PDF 页面尺寸计算，不再假设 A3 横向；修复可变默认缓存参数。
- 文档强调：图纸读取与公差抄录必须对照原图逐项复核，机器只能辅助定位；自动迁移/相似版式结果只是候选，不能替代工程判定。
- 新增自动测试：provider 元数据与脱敏扫描、合成图纸绘制、气泡 PDF、Excel 内容/公式、端到端 LibreOffice 三件套、验收脚本失败路径。
