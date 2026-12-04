# 경율 용역 견적서 PDF 생성: python3 make_yongyeok.py estimates/<이름>.json output/<이름>.pdf (나눔고딕 글꼴 필요)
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
@page {{ size: A4; margin: 0; }}
:root {{ --green: #16443a; --gold: #a8873a; --gold-lt: #cfbd92; --head: #e7eeeb; --cream: #fbf1dc; --line: #b9c3bf; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; }}
body {{ font-family: "NanumGothic", sans-serif; font-size: 10pt; color: #222; }}
.sheet {{ width: 210mm; height: 296mm; padding: 10mm 12mm 9mm; display: flex; flex-direction: column; }}
.topbar {{ height: 11mm; background: var(--green); border-bottom: 2mm solid var(--gold); }}
.frame {{ flex: 1; border: 0.3mm solid var(--gold); border-top: none; padding: 0 12mm 6mm; display: flex; flex-direction: column; }}
.meta {{ display: flex; justify-content: space-between; font-size: 8.5pt; color: #777; margin-top: 5mm; }}
.meta b {{ color: var(--green); }}
h1 {{ text-align: center; font-size: 25pt; font-weight: 800; letter-spacing: 9pt; margin: 5mm 0 1.5mm; color: #1d1d1d; }}
.sub {{ text-align: center; font-size: 10pt; letter-spacing: 4pt; color: var(--green); }}
.rule {{ display: flex; height: 1.2mm; margin: 5mm 0 0; }}
.rule i {{ width: 22%; background: var(--green); }}
.rule s {{ flex: 1; background: var(--gold-lt); }}
.tag {{ align-self: flex-start; background: var(--green); color: #fff; font-weight: 700; font-size: 10pt; padding: 2mm 6mm; border-bottom: 0.8mm solid var(--gold); margin: 4.5mm 0 2.2mm; letter-spacing: 0.5pt; }}
table {{ width: 100%; border-collapse: collapse; border-top: 0.5mm solid var(--green); border-bottom: 0.5mm solid var(--green); }}
th, td {{ padding: 2.1mm 4mm; border-bottom: 0.25mm solid var(--line); vertical-align: middle; }}
tr:last-child th, tr:last-child td {{ border-bottom: none; }}
th {{ width: 40mm; background: var(--head); text-align: left; font-weight: 700; color: #1f3b34; border-right: 0.25mm solid var(--line); }}
td.c {{ text-align: center; }}
tr.sum td, td.hl {{ background: var(--cream); font-size: 12pt; font-weight: 700; }}
.fee td.amt {{ text-align: right; width: 34%; }}
.fee td.note {{ border-left: 0.25mm solid var(--line); text-align: center; font-size: 9pt; line-height: 1.7; color: #444; }}
.submit {{ text-align: center; margin-top: 6mm; line-height: 2.1; }}
.sign {{ text-align: center; margin-top: 2mm; margin-bottom: 4mm; }}
.sign .firm {{ font-size: 20pt; font-weight: 800; letter-spacing: 3pt; }}
.sign .rep {{ font-size: 13pt; font-weight: 700; letter-spacing: 5pt; margin-top: 2mm; }}
.bank {{ margin-top: auto; display: flex; align-items: center; justify-content: center; gap: 5mm; background: var(--cream); border: 0.4mm solid var(--gold); border-left: 2.5mm solid var(--green); padding: 3mm 5mm; }}
.bank span {{ font-size: 10pt; font-weight: 700; color: var(--green); letter-spacing: 1pt; }}
.bank b {{ font-size: 14pt; font-weight: 800; color: #111; letter-spacing: 0.5pt; }}
.foot {{ margin-top: 3mm; padding-top: 3mm; border-top: 0.3mm solid var(--gold-lt); text-align: center; font-size: 8.8pt; line-height: 1.8; color: #444; }}
</style></head><body><div class="sheet">
<div class="topbar"></div>
<div class="frame">
<div class="meta"><span>{e(d['docno'])}</span><b>감정평가사사무소 경율</b></div>
<h1>용역 견적서</h1>
<div class="sub">APPRAISAL ESTIMATE</div>
<div class="rule"><i></i><s></s></div>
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
<tr><th>순 수수료(a)</th><td class="amt">{w(fee)}</td><td class="note" rowspan="5">국토교통부 훈령 「감정평가법인등의<br>보수에 관한 기준」을 준수하였음.</td></tr>
<tr><th>여비(b)</th><td class="amt">{w(trip)}</td></tr>
<tr><th>물건조사비 등(c)</th><td class="amt">{w(exp)}</td></tr>
<tr><th>소계(d=a+b+c)</th><td class="amt">{w(sub)}</td></tr>
<tr><th>부가가치세(e)</th><td class="amt">{w(vat)}</td></tr>
<tr><th>총 수수료(d+e)</th><td class="amt hl">{w(tot)}</td><td class="note">부가가치세 포함</td></tr>
</table>
<div class="submit">상기와 같이 견적서를 제출합니다<br>{e(d['date'])}</div>
<div class="sign"><div class="firm">감정평가사사무소 경율</div><div class="rep">대표 감정평가사&nbsp;&nbsp;이 민 수</div></div>
<div class="bank"><span>입금계좌</span><b>카카오뱅크 3333-05-6170233</b></div>
<div class="foot">TEL. 02-1666-8499&nbsp;&nbsp;&nbsp;&nbsp;H.P. 010-2295-5301<br>경기도 시흥시 거북섬둘레길 34, 더오션2 3층 306호</div>
</div>
</div></body></html>'''
hp = out[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
subprocess.run(['/opt/pw-browsers/chromium-1243/chrome-linux64/chrome', '--headless', '--no-sandbox', '--disable-gpu',
                '--no-pdf-header-footer', f'--print-to-pdf={out}', 'file://' + hp], stderr=subprocess.DEVNULL, check=True)
print(json.dumps(dict(sub=sub, vat=vat, total=tot), ensure_ascii=False))
