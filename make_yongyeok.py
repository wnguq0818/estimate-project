# 경율 용역 견적서 PDF 생성: python3 make_yongyeok.py estimates/<이름>.json output/<이름>.pdf (나눔고딕 글꼴 필요)
import json, sys, subprocess, os, html
d = json.load(open(sys.argv[1], encoding='utf-8'))
out = os.path.abspath(sys.argv[2])
e = html.escape
w = lambda n: f"{n:,}"
# 감정평가 보수기준 요율표 [하한, 상한, 1만분의], 최저 25만원, 배율(rate)은 최저액을 넘는 구간에만 적용, 천원 미만 절사
BANDS = [(5e7, 5e8, 11), (5e8, 1e9, 9), (1e9, 5e9, 8), (5e9, 1e10, 7), (1e10, 5e10, 6),
         (5e10, 1e11, 5), (1e11, 3e11, 4), (3e11, 6e11, 3), (6e11, 1e12, 2), (1e12, float('inf'), 1)]
def calc_fee(v, mult=1.0):
    acc = 0
    for lo, hi, r in BANDS:
        if v <= lo: break
        acc += (min(v, hi) - lo) * r / 10000
    return int((250000 + round(acc * mult)) // 1000 * 1000)
SHARE_MULT = 1.5  # 지분평가: 순수수료 × 1.5 (천원 미만 절사)
def site_fee(x, share=False):
    f = calc_fee(x['value'], d.get('rate', 1.0))
    return int(f * d.get('share_mult', SHARE_MULT)) // 1000 * 1000 if share else f
# 여비: "auto"면 경기남부지회 기준표(data/travel_gyeonggi_south.json)로 소재지를 찾아 넣음. 여러 소재지는 travel_address 목록으로 합산
if d.get('travel', 'auto') == 'auto':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from travel import lookup
    addrs = d.get('travel_address') or [d['address'].split('\n')[0]]
    if isinstance(addrs, str): addrs = [addrs]
    d['travel'] = 0
    for a in addrs:
        amt, msg = lookup(a)
        if amt is None: sys.exit(f'여비 자동 계산 불가 — {msg}')
        d['travel'] += amt
        print('여비:', msg, file=sys.stderr)
trip, exp = d['travel'], d['expense']
def totals(fee):
    if d.get('total_incl'):  # 총액(부가세 포함)을 맞출 때: 공급가액 = 총액/1.1, 순수수료 = 공급가액 - 여비 - 실비
        sub = round(d['total_incl'] / 1.1)
        return sub, d['total_incl'] - sub, d['total_incl']
    sub = (fee + trip + exp) // 1000 * 1000
    return sub, sub // 10, sub + sub // 10
NOTE = '국토교통부 훈령 「감정평가법인등의<br>보수에 관한 기준」을 준수하였음.'
def single_fee_table(fee, sub, vat, tot):
    return f'''<table class="fee">
<tr><th>순 수수료(a)</th><td class="amt">{w(fee)}</td><td class="note" rowspan="5">{NOTE}</td></tr>
<tr><th>여비(b)</th><td class="amt">{w(trip)}</td></tr>
<tr><th>물건조사비 등(c)</th><td class="amt">{w(exp)}</td></tr>
<tr><th>소계(d=a+b+c)</th><td class="amt">{w(sub)}</td></tr>
<tr><th>부가가치세(e)</th><td class="amt">{w(vat)}</td></tr>
<tr><th>총 수수료(d+e)</th><td class="amt hl">{w(tot)}</td><td class="note">부가가치세 포함</td></tr>
</table>'''
if 'scenarios' in d:  # 하한가·기준가·상한가 등 가격 기준별 견적
    sc = [dict(x, fee=x.get('fee') or calc_fee(x['value'], d.get('rate', 1.0))) for x in d['scenarios']]
    for x in sc: x['sub'], x['vat'], x['tot'] = totals(x['fee'])
    head = '<tr><th>구분</th>' + ''.join(f'<td class="c h">{e(x["label"])}</td>' for x in sc) + '</tr>'
    value_table = f'<table class="multi">{head}<tr class="sum"><th>예상 감정평가액</th>' + ''.join(f'<td class="c">약 {w(x["value"])}</td>' for x in sc) + '</tr></table>'
    if d.get('basis'): value_table += f'<div class="fnote top">{e(d["basis"])}</div>'
    if 'fee_on' in d:  # 수수료는 한 가격 기준으로만 산정
        x = next(x for x in sc if x['label'] == d['fee_on'])
        fee_table = f'<div class="fnote top" style="margin:0 0 1.5mm">※ 수수료는 {e(x["label"])}(약 {w(x["value"])}원) 기준으로 산정</div>' + single_fee_table(x['fee'], x['sub'], x['vat'], x['tot'])
        result = dict(basis=x['label'], fee=x['fee'], sub=x['sub'], vat=x['vat'], total=x['tot'])
    else:
        fee_table = f'<table class="fee multi">{head}'
        for lab, vals in [('순 수수료(a)', [x['fee'] for x in sc]), ('여비(b)', [trip] * len(sc)), ('물건조사비 등(c)', [exp] * len(sc)),
                          ('소계(d=a+b+c)', [x['sub'] for x in sc]), ('부가가치세(e)', [x['vat'] for x in sc])]:
            fee_table += f'<tr><th>{lab}</th>' + ''.join(f'<td class="amt">{w(v)}</td>' for v in vals) + '</tr>'
        fee_table += '<tr><th>총 수수료(d+e)</th>' + ''.join(f'<td class="amt hl">{w(x["tot"])}</td>' for x in sc) + '</tr></table>'
        fee_table += f'<div class="fnote">※ 총 수수료는 부가가치세 포함 · {NOTE.replace("<br>", " ")}</div>'
        result = [dict(label=x['label'], value=x['value'], fee=x['fee'], sub=x['sub'], vat=x['vat'], total=x['tot']) for x in sc]
else:
    if d.get('total_incl'): fee = round(d['total_incl'] / 1.1) - trip - exp
    elif d.get('fee'): fee = d['fee']
    elif any('share' in s for s in d['sites']):  # 물건별 산정 후 합산 (지분 물건은 1.5배)
        fee = sum(site_fee(s, s.get('share')) for s in d['sites'])
    else: fee = site_fee({'value': sum(s['value'] for s in d['sites'])}, d.get('share'))
    sub, vat, tot = totals(fee)
    sites = d['sites']
    site_rows = ''.join(f'<tr><th>{e(s.get("label", f"SITE {i+1}"))}</th><td class="c">약 {w(s["value"])}</td></tr>' for i, s in enumerate(sites))
    total_val = sum(s['value'] for s in sites)
    value_table = f'<table>{site_rows}<tr class="sum"><th>합계</th><td class="c">약 {w(total_val)}</td></tr></table>'
    fee_table = single_fee_table(fee, sub, vat, tot)
    result = dict(fee=fee, sub=sub, vat=vat, total=tot)
# 1페이지 자동 맞춤: 넘치면 간격을 단계적으로 줄인다(필요한 만큼만 줄여 아래 빈 공간이 생기지 않게). "compact": true면 최소 1단계부터
FIT = ['',
 'th, td { padding: 1.7mm 4mm; } .addr { font-size: 9.3pt; line-height: 1.55; }',
 'th, td { padding: 1.4mm 4mm; } .tag { margin: 3.5mm 0 1.8mm; } h1 { margin: 4mm 0 1mm; } .rule { margin: 4mm 0 0; } .addr { font-size: 9pt; line-height: 1.5; }',
 '''th, td { padding: 1.25mm 4mm; } .tag { margin: 3mm 0 1.6mm; padding: 1.6mm 6mm; } h1 { margin: 3.5mm 0 1mm; }
.rule { margin: 3.5mm 0 0; } .submit { margin-top: 3.5mm; line-height: 1.8; } .sign { margin-bottom: 3mm; } .addr { font-size: 9pt; line-height: 1.5; }''',
 '''th, td { padding: 1mm 4mm; } .tag { margin: 3mm 0 1.6mm; padding: 1.6mm 6mm; } h1 { margin: 3.5mm 0 1mm; }
.rule { margin: 3.5mm 0 0; } .submit { margin-top: 3.5mm; line-height: 1.8; } .sign { margin-bottom: 3mm; } .addr { font-size: 9pt; line-height: 1.5; }
.meta { margin-top: 3.5mm; } .sign .firm { font-size: 17pt; } .sign .rep { margin-top: 1mm; }
.bank { padding: 2.2mm 5mm; } .foot { margin-top: 2mm; padding-top: 2mm; line-height: 1.6; } .fee td.note { line-height: 1.5; }''']
COMPACT = '/*FIT*/'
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
.multi td.h {{ background: var(--head); font-weight: 700; color: #1f3b34; }}
.multi td {{ border-left: 0.25mm solid var(--line); white-space: nowrap; }}
.multi tr.sum td {{ font-size: 11pt; }}
.multi th {{ width: 34mm; }}
.fee.multi td.amt {{ width: auto; }}
.fnote {{ font-size: 8.5pt; color: #555; margin-top: 1.5mm; text-align: right; }}
.fnote.top {{ text-align: left; margin: 1.5mm 0 0; color: #333; }}
.submit {{ text-align: center; margin-top: 6mm; line-height: 2.1; }}
.sign {{ text-align: center; margin-top: 2mm; margin-bottom: 4mm; }}
.sign .firm {{ font-size: 20pt; font-weight: 800; letter-spacing: 3pt; }}
.sign .rep {{ font-size: 13pt; font-weight: 700; letter-spacing: 5pt; margin-top: 2mm; }}
.bank {{ margin-top: auto; display: flex; align-items: center; justify-content: flex-start; gap: 8mm; background: var(--cream); border: 0.4mm solid var(--gold); border-left: 2.5mm solid var(--green); padding: 3mm 6mm; }}
.bank span {{ font-size: 10pt; font-weight: 700; color: var(--green); letter-spacing: 1pt; }}
.bank b {{ font-size: 14pt; font-weight: 800; color: #111; letter-spacing: 0.5pt; }}
.foot {{ margin-top: 3mm; padding-top: 3mm; border-top: 0.3mm solid var(--gold-lt); text-align: center; font-size: 8.8pt; line-height: 1.8; color: #444; }}
{COMPACT}</style></head><body><div class="sheet">
<div class="topbar"></div>
<div class="frame">
<div class="meta"><span>{e(d['docno'])}</span><b>감정평가사사무소 경율</b></div>
<h1>용역 견적서</h1>
<div class="sub">APPRAISAL ESTIMATE</div>
<div class="rule"><i></i><s></s></div>
<div class="tag">용역내용</div>
<table>
<tr><th>의뢰처</th><td>{e(d.get('client', '-'))}</td></tr>
<tr><th>평가대상</th><td class="addr" style="white-space:pre-line">{e(d['address'])}</td></tr>
<tr><th>평가목적</th><td>{e(d.get('purpose') or '-')}</td></tr>
<tr><th>기준시점</th><td>{e(d.get('basedate') or '-')}</td></tr>
</table>
<div class="tag">예상 감정평가액(원)</div>
{value_table}
<div class="tag">예상 수수료(원)</div>
{fee_table}
<div class="submit">상기와 같이 견적서를 제출합니다<br>{e(d['date'])}</div>
<div class="sign"><div class="firm">감정평가사사무소 경율</div><div class="rep">대표 감정평가사&nbsp;&nbsp;이 민 수</div></div>
<div class="bank"><span>입금계좌</span><b>{e(d.get("bank", "카카오뱅크 3333-05-6170233 이민수"))}</b></div>
<div class="foot">TEL. 02-1666-8499&nbsp;&nbsp;&nbsp;&nbsp;H.P. 010-2295-5301<br>경기도 시흥시 거북섬둘레길 34, 더오션2 3층 306호</div>
</div>
</div></body></html>'''
hp = out[:-4] + '.html'
for css in FIT[(1 if d.get('compact') else 0):]:
    open(hp, 'w', encoding='utf-8').write(doc.replace('/*FIT*/', css))
    subprocess.run(['/opt/pw-browsers/chromium-1243/chrome-linux64/chrome', '--headless', '--no-sandbox', '--disable-gpu',
                    '--no-pdf-header-footer', f'--print-to-pdf={out}', 'file://' + hp], stderr=subprocess.DEVNULL, check=True)
    pages = int(next(l.split()[-1] for l in subprocess.run(['pdfinfo', out], capture_output=True, text=True).stdout.splitlines() if l.startswith('Pages:')))
    if pages == 1: break
print(json.dumps(result, ensure_ascii=False))
