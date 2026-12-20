# dsh-plugin-inspection-balloon-sheet

**Turn mechanical CAD PDFs into a ballooned drawing, an editable inspection sheet, and an A3 print-ready PDF — for DeepSeek Harness (DSH).**

This is a DSH skill bundle. Installing it registers the `inspection-balloon-sheet` skill through `ctx.skills.registerProvider`; the package ships the actual Python scripts, not just a prompt. The skill guides an agent to read a vector engineering drawing with the user's available vision/OCR tools, place numbered balloons, build a structured check sheet, generate an A3 portrait workbook with the ballooned drawing on top and the inspection table below, and verify structure and numbering.

![Preview generated from a synthetic demo drawing](skill/assets/demo_preview.png)

## Highlights

- **One bubble = one inspection row**, with numeric limits and an Excel formula that returns `OK`/`NG` from the recorded measurement. Thread gauges and other attribute checks use a manual `OK,NG` dropdown instead of fabricated numeric limits.
- **Deterministic helpers** for PDF probing, high-resolution tile reading, ink-aware balloon placement (`place2.py`), overlap linting, and one-command deliverables.
- **Batch helpers are candidates only**: stroke fingerprints, difference crops, and template-coordinate transfer can speed up similar drawings, but every drawing must still be reviewed by a qualified person.
- **Zero npm runtime dependencies**, MIT licensed, local-only processing, no network calls or telemetry.

## Requirements

- DSH with the skills service (standard DSH desktop/CLI runtime).
- Python 3.10+: `python -m pip install -r skill/requirements.txt` (`pymupdf`, `openpyxl`, `Pillow`, `numpy`).
- Optional for the print-ready PDF: LibreOffice (`soffice` on PATH, `SOFFICE_PATH`, or `--soffice`). Without it the balloon PDF and `.xlsx` can still be generated; the print conversion fails explicitly and is not faked.
- **No OCR engine is bundled.** The agent needs vision/OCR ability to read the drawing, and a human must verify every transcribed dimension and tolerance.

## Important limits

- Intended for CAD-exported vector A3/A4 PDFs. Scans/photos are not a validated input.
- Output is a **draft engineering document**, not a certification or a substitute for a qualified quality engineer's approval.
- `verify_sheet.py` passing means files exist, pages/fit/ids/counts are consistent. It does **not** prove that a dimension or tolerance was read correctly from the drawing. Never invent unclear values; mark them for confirmation.
- The included `DEMO-001` drawing, preview and JSON files are synthetic test fixtures, not real product data. No customer drawings, internal paths, or company-specific knowledge bases are included.

See [`skill/SKILL.md`](skill/SKILL.md) for the full workflow (Chinese) and [`README.md`](README.md) for the detailed overview. Run `npm test` to execute provider and synthetic end-to-end tests (tests live in the source repository and are not needed at runtime).
