# 경율 용역 견적서 PDF 생성: python3 make_yongyeok.py estimates/<이름>.json output/<이름>.pdf (나눔명조·나눔고딕 글꼴 필요)
import json, sys, subprocess, os, html
d = json.load(open(sys.argv[1], encoding='utf-8'))
out = os.path.abspath(sys.argv[2])
e = html.escape
w = lambda n: f"{n:,}"
fee, trip, exp = d['fee'], d['travel'], d['expense']
sub = (fee + trip + exp) // 1000 * 1000
vat = sub // 10
tot = sub + vat
sites = d['sites']
site_rows = ''.join(f'<tr><th>{e(s.get("label", f"SITE {i+1}"))}</th><td class="c">약 {w(s["value"])}</td></tr>' for i, s in enumerate(sites))
total_val = sum(s['value'] for s in sites)
doc = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>용역 견적서</title><style>
@page {{ size: A4; margin: 16mm 18mm 14mm; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; }}
body {{ font-family: "NanumMyeongjo", serif; font-size: 10.5pt; color: #222; }}
.page {{ height: 264mm; display: flex; flex-direction: column; }}
.head {{ display: flex; align-items: flex-end; gap: 6mm; margin-top: 4mm; }}
.head h1 {{ font-size: 25pt; font-weight: 700; letter-spacing: 5pt; margin: 0 0 2.5mm 2mm; white-space: nowrap; }}
.head .line {{ flex: 1; }}
.rule {{ height: 1.4mm; background: #8a8a8a; border-radius: 1mm; margin: 2mm 0 0 0; }}
.docno {{ text-align: right; font-size: 9pt; color: #555; margin-top: 2mm; font-family: "NanumGothic", sans-serif; }}
.tag {{ display: inline-block; width: 42mm; background: #5a1a1c; color: #fff; text-align: center; font-size: 10pt; padding: 2.2mm 0; margin: 6mm 0 3mm 0; letter-spacing: 1pt; }}
table {{ width: 100%; border-collapse: collapse; border-top: 0.8mm solid #c8c8c8; border-bottom: 0.8mm solid #c8c8c8; }}
th, td {{ padding: 2.4mm 4mm; border-bottom: 0.25mm solid #e2e2e2; font-weight: 400; vertical-align: middle; }}
tr:last-child th, tr:last-child td {{ border-bottom: none; }}
th {{ width: 42mm; background: #f1f1f1; text-align: left; border-right: 0.25mm solid #d0d0d0; }}
td.c {{ text-align: center; }}
tr.sum td {{ background: #f6eeee; font-size: 12pt; }}
.fee td.note {{ border-left: 0.25mm solid #d0d0d0; text-align: center; font-size: 9.5pt; line-height: 1.7; width: 37%; }}
.fee td.hl {{ background: #f6eeee; font-size: 12pt; }}
.submit {{ text-align: center; margin-top: 6mm; line-height: 2.2; font-size: 10.5pt; }}
.sign {{ text-align: center; margin-top: 5mm; }}
.sign .firm {{ font-size: 23pt; font-weight: 700; letter-spacing: 6pt; }}
.sign .rep {{ font-size: 18pt; font-weight: 700; letter-spacing: 7pt; margin-top: 2mm; }}
.foot {{ margin-top: auto; border-top: 0.25mm solid #c8c8c8; padding-top: 3mm; font-family: "NanumGothic", sans-serif; font-size: 9pt; line-height: 1.8; color: #333; text-align: center; }}
</style></head><body><div class="page">
<div class="head"><h1>용역 견적서</h1><div class="line"><div class="rule"></div></div></div>
<div class="docno">{e(d['docno'])}</div>
<div class="tag">용역내용</div>
<table>
<tr><th>의뢰처</th><td>{e(d.get('client') or '-')}</td></tr>
<tr><th>평가대상</th><td>{e(d['address'])}</td></tr>
<tr><th>평가목적</th><td>{e(d.get('purpose') or '-')}</td></tr>
<tr><th>기준시점</th><td>{e(d.get('basedate') or '-')}</td></tr>
</table>
<div class="tag">예상 감정평가액(원)</div>
<table>{site_rows}<tr class="sum"><th>합계</th><td class="c">약 {w(total_val)}</td></tr></table>
<div class="tag">예상 수수료(원)</div>
<table class="fee">
<tr><th>순 수수료(a)</th><td>{w(fee)}</td><td class="note" rowspan="5">국토교통부 훈령 「감정평가법인등의<br>보수에 관한 기준」을 준수하였음.</td></tr>
<tr><th>여비(b)</th><td>{w(trip)}</td></tr>
<tr><th>물건조사비 등(c)</th><td>{w(exp)}</td></tr>
<tr><th>소계(d=a+b+c)</th><td>{w(sub)}</td></tr>
<tr><th>부가가치세(e)</th><td>{w(vat)}</td></tr>
<tr><th>총 수수료(d+e)</th><td class="hl">{w(tot)}</td><td class="note">부가가치세 포함</td></tr>
</table>
<div class="submit">상기와 같이 견적서를 제출합니다<br>{e(d['date'])}</div>
<div class="sign"><div class="firm">감정평가사사무소 경율</div><div class="rep">대표 감정평가사&nbsp;&nbsp;이 민 수</div></div>
<div class="foot">경기도 시흥시 거북섬둘레길 34 더오션2 3층 306호<br>카카오뱅크 3333-05-6170233</div>
</div></body></html>'''
hp = out[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
subprocess.run(['/opt/pw-browsers/chromium-1243/chrome-linux64/chrome', '--headless', '--no-sandbox', '--disable-gpu',
                '--no-pdf-header-footer', f'--print-to-pdf={out}', 'file://' + hp], stderr=subprocess.DEVNULL, check=True)
print(json.dumps(dict(sub=sub, vat=vat, total=tot), ensure_ascii=False))
