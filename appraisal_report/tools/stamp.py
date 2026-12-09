#!/usr/bin/env python3
"""날인본(발송본) 만들기: 감정서 PDF 표지에 직인·발송도장(날짜판)을 찍는다.
    python3 tools/stamp.py <감정서.pdf> <발송도장.png> <결과.pdf>
감정평가표의 서명·도장은 데이터 office.signature_image / seal_image 로 넣고 감정서를 다시 만든 뒤 쓴다."""
import io, sys
from pathlib import Path
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent.parent
src, stamp, out = sys.argv[1:4]
W, H = 595.28, 841.89
buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(W, H))
j = Image.open(HERE / 'private/seals/직인_선명.png'); jw = 78; jh = jw * j.height / j.width
c.drawImage(ImageReader(j), 430 - jw / 2, H - 718 - jh / 2, jw, jh, mask='auto')
d = 140 * W / 827; cx, cy = 565 * W / 827, H - 540 * W / 827
c.drawImage(ImageReader(stamp), cx - d / 2, cy - d / 2, d, d, mask='auto')
c.save(); buf.seek(0); ov = PdfReader(buf).pages[0]
r = PdfReader(src); w = PdfWriter()
for i, p in enumerate(r.pages):
    if i == 0:
        p.merge_page(ov)
    w.add_page(p)
w.write(out)
print('발송본:', out)
