# -*- coding: utf-8 -*-
"""Regenerate the clearly-labelled synthetic A3 target chart used by examples/tests."""
from pathlib import Path
import pymupdf

OUT = Path(__file__).with_name("demo_drawing.pdf")
W, H = 1190.55, 841.89
doc = pymupdf.open()
page = doc.new_page(width=W, height=H)
page.draw_rect(pymupdf.Rect(30, 30, 1160.55, 811.89), color=(0, 0, 0), width=1.2)
page.insert_text((65, 95), "SYNTHETIC INSPECTION DEMO - NOT A REAL DRAWING",
                 fontname="hebo", fontsize=30, color=(0, 0, 0))
page.insert_text((65, 130), "Artificial target lines and labels for smoke-testing the balloon workflow only.",
                 fontname="helv", fontsize=15, color=(0, 0, 0))
page.insert_text((65, 160), "No real part, no customer, no production use.  Units: mm",
                 fontname="helv", fontsize=15, color=(0, 0, 0))
for x, label in zip([210, 480, 750, 1020], ["40 0/-0.10", "30 +0.05/0", "M8x1.25-6H", "Ra 1.6"]):
    w = pymupdf.get_text_length(label, fontname="hebo", fontsize=24)
    page.insert_text((x - w / 2, 300), label, fontname="hebo", fontsize=24, color=(0, 0, 0))
    y = 365
    page.draw_line(pymupdf.Point(x - 75, y), pymupdf.Point(x + 75, y), color=(0, 0, 0), width=1.0)
    page.draw_line(pymupdf.Point(x - 75, y - 9), pymupdf.Point(x - 75, y + 9), color=(0, 0, 0), width=1.0)
    page.draw_line(pymupdf.Point(x + 75, y - 9), pymupdf.Point(x + 75, y + 9), color=(0, 0, 0), width=1.0)
    page.draw_line(pymupdf.Point(x, y - 12), pymupdf.Point(x, y + 12), color=(0, 0, 0), width=1.0)
page.draw_rect(pymupdf.Rect(65, 540, 1125, 730), color=(0, 0, 0), width=1.0, fill=(0.94, 0.96, 0.98))
page.insert_text((90, 590), "DEMO NOTES", fontname="hebo", fontsize=22, color=(0, 0, 0))
notes = [
    "1. This drawing is generated from code solely for the public plugin smoke test.",
    "2. All four annotations are synthetic; none describes a manufactured article.",
    "3. Balloons are placed below their target ticks by the bundled example JSON.",
    "4. Replace the demo files with your own reviewed drawing and inspection data.",
]
for i, text in enumerate(notes):
    page.insert_text((90, 630 + i * 26), text, fontname="helv", fontsize=16, color=(0, 0, 0))
page.insert_text((65, 775), "DEMO-001  |  Synthetic target chart  |  Sheet 1 of 1",
                 fontname="helv", fontsize=14, color=(0, 0, 0))
doc.save(OUT)
doc.close()
print("wrote", OUT, OUT.stat().st_size, "bytes")
