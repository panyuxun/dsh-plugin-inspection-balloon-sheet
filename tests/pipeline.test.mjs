import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, mkdtempSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const scripts = join(root, 'skill', 'scripts')
const assets = join(root, 'skill', 'assets')
const py = process.env.DSH_TEST_PYTHON || process.env.PYTHON || 'python'
const demoPdf = join(assets, 'demo_drawing.pdf')
const demoBalloons = join(assets, 'balloons.example.json')
const demoSpec = join(assets, 'check_sheet.example.json')
const env = { ...process.env, PYTHONIOENCODING: 'utf-8' }

function python(args, options = {}) {
  return spawnSync(py, ['-X', 'utf8', ...args], {
    encoding: 'utf8', env, maxBuffer: 24 * 1024 * 1024, timeout: 180000, ...options,
  })
}

function ok(res, label) {
  assert.equal(res.error, undefined, `${label}: ${res.error?.message}`)
  assert.equal(res.stderr?.includes('Traceback'), false, `${label}\n${res.stderr}`)
}

function makeTemp(t) {
  const dir = mkdtempSync(join(tmpdir(), 'dsh-inspection-test-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  return dir
}

function findSoffice() {
  if (process.env.SOFFICE_PATH && existsSync(process.env.SOFFICE_PATH)) return process.env.SOFFICE_PATH
  for (const c of [
    'C:\\Program Files\\LibreOffice\\program\\soffice.exe',
    'C:\\Program Files (x86)\\LibreOffice\\program\\soffice.exe',
    '/usr/bin/soffice', '/usr/bin/libreoffice', '/usr/local/bin/soffice',
    '/Applications/LibreOffice.app/Contents/MacOS/soffice',
  ]) if (existsSync(c)) return c
  const probe = spawnSync('soffice', ['--version'], { encoding: 'utf8', timeout: 15000 })
  return probe.status === 0 ? 'soffice' : null
}

const soffice = findSoffice()

test('all bundled Python helpers parse as Python 3 source', () => {
  const src = [
    'import ast, pathlib, sys',
    'files = sorted(pathlib.Path(sys.argv[1]).glob("*.py"))',
    'assert len(files) >= 15, len(files)',
    'for f in files:',
    '    ast.parse(f.read_text(encoding="utf-8"), filename=str(f))',
    'print(len(files))',
  ].join('\n')
  const r = python(['-c', src, scripts])
  ok(r, 'AST parse')
  assert.equal(r.status, 0, r.stderr)
  assert.ok(Number(r.stdout.trim()) >= 15, r.stdout)
})

test('balloon lint accepts the synthetic clean example', () => {
  const r = python([join(scripts, 'draw_balloons.py'), demoPdf, demoBalloons, '--lint'])
  ok(r, 'lint')
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, /墨迹%/)
  for (const n of ['1', '2', '3', '4']) assert.match(r.stdout, new RegExp(`^${n}\\s+`, 'm'))
  assert.match(r.stdout, /干净/)
})

test('malformed inputs are rejected instead of producing empty or misleading deliverables', (t) => {
  const dir = makeTemp(t)
  // Produce a real bubble.png for the builder rejection test.
  const draw = python([join(scripts, 'draw_balloons.py'), demoPdf, demoBalloons, '-o', dir, '--prefix', 'bad-spec-probe'])
  ok(draw, 'probe draw')
  assert.equal(draw.status, 0, draw.stderr)
  // draw_balloons.py deliberately writes the page raster under a stable name.
  const bubblePng = join(dir, 'bubble.png')
  assert.ok(existsSync(bubblePng))

  const raw = JSON.parse(readFileSync(demoSpec, 'utf8'))
  raw.items = []
  const emptySpec = join(dir, 'empty.json')
  writeFileSync(emptySpec, JSON.stringify(raw), 'utf8')
  const emptyBuild = python([join(scripts, 'build_check_sheet.py'), emptySpec, bubblePng, join(dir, 'empty.xlsx')])
  assert.notEqual(emptyBuild.status, 0)
  assert.match(emptyBuild.stderr + emptyBuild.stdout, /至少|items|检验项/i)
  assert.equal(existsSync(join(dir, 'empty.xlsx')), false)

  const badBalloons = join(dir, 'bad-balloons.json')
  writeFileSync(badBalloons, JSON.stringify({ wrong: 'shape' }), 'utf8')
  const badLint = python([join(scripts, 'draw_balloons.py'), demoPdf, badBalloons, '--lint'])
  assert.notEqual(badLint.status, 0)
  assert.match(badLint.stderr + badLint.stdout, /balloons|气泡|不是列表|非空/i)

  const badRows = join(dir, 'bad-rows.json')
  writeFileSync(badRows, JSON.stringify([[1, 'not-a-number', 2, 3, 4]]), 'utf8')
  const badRowRun = python([join(scripts, 'draw_balloons.py'), demoPdf, badRows, '--lint'])
  assert.notEqual(badRowRun.status, 0)
})

test('verification fails closed for missing or empty deliverable folders', (t) => {
  const dir = makeTemp(t)
  const missing = python([join(scripts, 'verify_sheet.py'), join(dir, 'does-not-exist'), '--drawing', 'DEMO-001'])
  assert.notEqual(missing.status, 0, 'missing folder must not pass')
  const empty = join(dir, 'empty-folder')
  mkdirSync(empty)
  const emptyRun = python([join(scripts, 'verify_sheet.py'), empty, '--drawing', 'DEMO-001'])
  assert.notEqual(emptyRun.status, 0, 'empty folder must not pass')
  assert.match(emptyRun.stdout + emptyRun.stderr, /FAIL|不存在|缺少|三件套/)
})

test('synthetic PDF → three deliverables → structural verification', (t) => {
  if (!soffice) {
    t.skip('LibreOffice not installed on this machine; full print-ready PDF conversion not exercised')
    return
  }
  const dir = makeTemp(t)
  const outdir = join(dir, 'DEMO-001_示例零件')
  const prefix = 'DEMO-001_示例零件'
  const made = python([
    join(scripts, 'make_deliverables.py'), '--pdf', demoPdf, '--balloons', demoBalloons,
    '--spec', demoSpec, '--outdir', outdir, '--prefix', prefix, '--no-copy-src', '--soffice', soffice,
  ])
  ok(made, 'make_deliverables stdout: ' + made.stdout + '\nstderr: ' + made.stderr)
  assert.equal(made.status, 0, `${made.stdout}\n${made.stderr}`)

  const bubblePdf = join(outdir, `${prefix}_检验气泡图.pdf`)
  const xlsx = join(outdir, `${prefix}_检验表.xlsx`)
  const printPdf = join(outdir, `${prefix}_检验表(A3打印版).pdf`)
  for (const f of [bubblePdf, xlsx, printPdf]) assert.ok(existsSync(f), `缺少 ${f}; files=${readdirSync(outdir)}`)
  assert.ok(existsSync(join(outdir, 'bubble.png')))
  assert.equal(existsSync(join(outdir, 'demo_drawing.pdf')), false, '--no-copy-src must not copy the source into delivery')

  const verify = python([join(scripts, 'verify_sheet.py'), outdir, '--drawing', 'DEMO-001', '--balloons', demoBalloons])
  ok(verify, 'verify')
  assert.equal(verify.status, 0, verify.stdout + verify.stderr)
  assert.match(verify.stdout, /PASS 三件套齐全/)
  assert.match(verify.stdout, /PASS 气泡图 = 1 页 A3\/A4 幅面/)
  assert.match(verify.stdout, /PASS 打印版 = 1 页 A3 纵向/)
  assert.match(verify.stdout, /PASS xlsx = A3 \+ 纵向 \+ 缩放1页/)
  assert.match(verify.stdout, /PASS xlsx 内嵌图纸 1 张/)
  assert.match(verify.stdout, /PASS 图(上)?气泡数 == 表格行数/)
  assert.match(verify.stdout, /PASS 气球编号无重复\/连续/)
  assert.match(verify.stdout, /全部通过/)
  assert.equal(/^\s*FAIL\b/m.test(verify.stdout), false, verify.stdout)

  // Independent OOXML / PDF readback (not trusting the producing scripts).
  const inspectPy = [
    'import json, sys',
    'import pymupdf, openpyxl, zipfile',
    'bubble_pdf, xlsx, print_pdf, prefix, balloon_path = sys.argv[1:6]',
    'out = {}',
    'd = pymupdf.open(bubble_pdf)',
    'out["bubble_pages"] = len(d)',
    'out["bubble_mm"] = [round(d[0].rect.width / 72 * 25.4, 1), round(d[0].rect.height / 72 * 25.4, 1)]',
    'd2 = pymupdf.open(print_pdf)',
    'out["print_pages"] = len(d2)',
    'out["print_mm"] = [round(d2[0].rect.width / 72 * 25.4, 1), round(d2[0].rect.height / 72 * 25.4, 1)]',
    'out["print_text_len"] = len(d2[0].get_text().strip())',
    'wb = openpyxl.load_workbook(xlsx)',
    'ws = wb.active',
    'out["sheet_names"] = wb.sheetnames',
    'out["dimensions"] = [ws.max_row, ws.max_column]',
    'out["paper"] = ws.page_setup.paperSize',
    'out["orientation"] = ws.page_setup.orientation',
    'out["fit"] = [ws.page_setup.fitToWidth, ws.page_setup.fitToHeight]',
    'out["fitToPage"] = bool(ws.sheet_properties.pageSetUpPr.fitToPage)',
    'out["images"] = len(ws._images)',
    'out["drawing"] = ws["E2"].value',
    'out["headers"] = [ws.cell(30, c).value for c in range(1, 12)]',
    'rows = []',
    'for r in range(31, 35):',
    '    rows.append({"bubble": ws.cell(r, 2).value, "lo": ws.cell(r, 6).value, "hi": ws.cell(r, 7).value, "tool": ws.cell(r, 8).value, "data": ws.cell(r, 9).value, "verdict": ws.cell(r, 10).value})',
    'out["rows"] = rows',
    'out["validations"] = [{"type": dv.type, "formula1": dv.formula1, "sqref": str(dv.sqref)} for dv in ws.data_validations.dataValidation]',
    'out["formula_31"] = ws["J31"].value',
    'with zipfile.ZipFile(xlsx) as z:',
    '    names = z.namelist()',
    '    out["xlsx_has_macros"] = any("vbaProject" in n.lower() for n in names)',
    '    out["xlsx_external_links"] = [n for n in names if "externalLink" in n]',
    '    out["xlsx_media"] = [n for n in names if n.startswith("xl/media/")]',
    'print(json.dumps(out, ensure_ascii=False))',
  ].join('\n')
  const inspect = python(['-c', inspectPy, bubblePdf, xlsx, printPdf, prefix, demoBalloons])
  ok(inspect, 'OOXML readback stderr: ' + inspect.stderr)
  assert.equal(inspect.status, 0, inspect.stderr)
  const info = JSON.parse(inspect.stdout.trim().split(/\r?\n/).pop())

  assert.equal(info.bubble_pages, 1)
  assert.deepEqual(info.bubble_mm, [420, 297])
  assert.equal(info.print_pages, 1)
  assert.deepEqual(info.print_mm, [297, 420])
  assert.ok(info.print_text_len > 30, 'print PDF should contain editable/vector text from converted xlsx')
  assert.deepEqual(info.sheet_names, ['检验表'])
  assert.equal(info.paper, 8, 'openpyxl paperSize 8 = A3')
  assert.equal(info.orientation, 'portrait')
  assert.deepEqual(info.fit, [1, 1])
  assert.equal(info.fitToPage, true)
  assert.equal(info.images, 1)
  assert.equal(info.drawing, 'DEMO-001')
  assert.equal(info.headers[0], '序号')
  assert.equal(info.headers[1], '气泡号')
  assert.equal(info.headers[8], '检测数据')
  assert.equal(info.headers[9], '判定')
  assert.deepEqual(info.rows.map(r => r.bubble), [1, 2, 3, 4])
  assert.equal(info.rows[0].lo, 39.9)
  assert.equal(info.rows[0].hi, 40)
  assert.equal(info.rows[1].lo, 30)
  assert.equal(info.rows[1].hi, 30.05)
  assert.equal(info.rows[2].lo, null)
  assert.equal(info.rows[2].hi, null)
  assert.equal(info.rows[3].lo, 0)
  assert.equal(info.rows[3].hi, 1.6)
  for (const r of info.rows) assert.equal(r.data, null, 'measurement cells must be blank for the inspector')
  assert.equal(info.formula_31, '=IF($I31="","",IF(ISNUMBER($I31),IF(AND($I31>=$F31,$I31<=$G31),"OK","NG"),""))')
  assert.match(info.rows[0].verdict, /^=IF\(\$I31=/)
  assert.match(info.rows[1].verdict, /^=IF\(\$I32=/)
  assert.match(info.rows[3].verdict, /^=IF\(\$I34=/)
  assert.equal(info.rows[2].verdict, null, 'thread gauge row must be a manual dropdown, not a fabricated numeric formula')
  assert.ok(info.validations.some(dv => dv.type === 'list' && dv.formula1 === '"OK,NG"' && dv.sqref.includes('J33')), JSON.stringify(info.validations))
  assert.equal(info.xlsx_has_macros, false)
  assert.deepEqual(info.xlsx_external_links, [])
  assert.equal(info.xlsx_media.length, 1, 'exactly one embedded raster drawing')

  // Actually evaluate the verdict formulas after typing sample readings into a copy.
  // Expected: in-range 39.95 → OK; oversize 30.06 → NG; manual thread-gauge row
  // stays under the inspector's control; roughness exactly 1.6 is inclusive → OK.
  const recalc = python([join(root, 'tests', 'recalc_check.py'), xlsx, join(dir, 'recalc'), soffice])
  ok(recalc, 'formula recalc stderr: ' + recalc.stderr)
  assert.equal(recalc.status, 0, recalc.stdout + recalc.stderr)
  assert.match(recalc.stdout, /RECALC OK: formulas evaluate in LibreOffice/)
})
