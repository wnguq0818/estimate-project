# -*- coding: utf-8 -*-
"""감정서 PDF에서 쪽 아래로 넘쳐 잘린 글(쪽 번호 줄 아래·쪽 끝에 걸린 글)을 찾는다.
    py tools/overflow_check.py <감정서.pdf>"""
import re
import sys
import fitz

doc = fitz.open(sys.argv[1])
bad = 0
for i, p in enumerate(doc):
    H = p.rect.height
    words = p.get_text('words')
    W = p.rect.width
    foot = [w for w in words if re.fullmatch(r'-?\d+-?', w[4]) and w[1] > H * 0.85 and abs((w[0] + w[2]) / 2 - W / 2) < 30]   # 가운데 쪽 번호만
    limit = min(w[1] for w in foot) - 3 if foot else H - 20   # 쪽 번호 줄 위쪽까지가 본문
    over = [w for w in words if w[3] > limit and not (foot and abs(w[1] - foot[0][1]) < 4)]
    if over:
        bad += 1
        print(f'{i + 1}쪽: 아래로 넘친 글 → ' + ' '.join(w[4] for w in over[:12]))
print('넘친 쪽 없음' if not bad else f'넘친 쪽 {bad}개')
