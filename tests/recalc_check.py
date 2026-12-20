# -*- coding: utf-8 -*-
"""Manual verification helper: enter sample readings, ask LibreOffice to recalc, show verdicts."""
import csv
import os
import shutil
import subprocess
import sys
import tempfile

import openpyxl

src, outdir = sys.argv[1:3]
temp = tempfile.mkdtemp(prefix='recalc-')
wb = openpyxl.load_workbook(src)
ws = wb.active
print('before:', ws['J31'].value, ws['J32'].value, ws['J33'].value, ws['J34'].value)
# row 31: 39.90..40.00 -> within limits; row 32: 30.00..30.05 -> oversize;
# row 33: thread gauge -> manual verdict; row 34: roughness 0..1.6 -> at the upper limit.
ws['I31'] = 39.95
ws['I32'] = 30.06
ws['I33'] = 'OK'
ws['I34'] = 1.6
filled = os.path.join(temp, 'filled.xlsx')
wb.save(filled)
soffice = sys.argv[3] if len(sys.argv) > 3 else r'C:\Program Files\LibreOffice\program\soffice.exe'
r = subprocess.run(
    [soffice, '--headless', '--norestore', '--convert-to',
     'csv:Text - txt - csv (StarCalc):44,34,76', '--outdir', temp, filled],
    capture_output=True, text=True, timeout=90, encoding='utf-8', errors='replace')
print('rc:', r.returncode)
print(r.stdout[:400])
print(r.stderr[:400])
csv_path = os.path.join(temp, 'filled.csv')
print('csv exists:', os.path.exists(csv_path))
if not os.path.exists(csv_path):
    sys.exit(2)
rows = list(csv.reader(open(csv_path, encoding='utf-8', errors='replace')))
for i in range(29, 35):
    if i < len(rows):
        print(i + 1, rows[i][:11])
os.makedirs(outdir, exist_ok=True)
shutil.copy(csv_path, os.path.join(outdir, 'recalc-demo.csv'))
# Assertions on parsed columns: A seq, B bubble, I reading, J verdict.
expected = {31: 'OK', 32: 'NG', 34: 'OK'}
for row_no, verdict in expected.items():
    got = rows[row_no - 1][9]
    print('row', row_no, 'verdict =', got, 'expected =', verdict)
    assert got == verdict, (row_no, got, verdict)
assert rows[32][8].strip() == 'OK'
assert rows[30][8].strip() == '39.95'
assert rows[31][8].strip() != ''
print('RECALC OK: formulas evaluate in LibreOffice')
shutil.rmtree(temp, ignore_errors=True)
