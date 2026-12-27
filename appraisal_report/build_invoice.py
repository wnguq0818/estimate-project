#!/usr/bin/env python3
"""감정평가사사무소 경율 — 청구서 생성기.

감정서 데이터 파일(JSON)의 "invoice" 항목으로 청구서 PDF를 만든다.
    python3 build_invoice.py cases/<건>.json
결과는 데이터 파일과 같은 폴더에 <감정서번호>_청구서.pdf 로 저장된다.

"invoice" 예시:
    "invoice": {
      "request_date": "2026-12-03",          # 의뢰일(감정평가의뢰서 일자)
      "date": "2026-12-05",                  # 청구일
      "fee": 1595000,                        # (가) 평가수수료
      "expenses": [["여비", 95600], ["물건조사비 등", 30000], ["기타실비", 0], ["특별용역비", 0]],
      "round_unit": 1000,                    # 합계(가+나) 절사 단위, 0이면 절사 안 함
      "vat_rate": 10,
      "prepaid": 0,                          # 기납부 착수금
      "bank": "카카오뱅크 3333-05-6170233",
      "holder": "",                          # 예금주(비우면 이민수)
      "jikin": "private/seals/직인.png"       # 직인 이미지(선택)
    }
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

import build as B
import fees
import travel

HERE = Path(__file__).resolve().parent


def dotted_short(d):
    return d.replace("-", ".") if B.is_date(d) else d


def long_date_plain(d):
    if not B.is_date(d):
        return d
    y, m, dd = d.split("-")
    return f"{y}년 {int(m)}월 {int(dd)}일"


def compute_invoice(inv):
    exps = [list(e) for e in inv.get("expenses", [])]
    exp_sum = sum(v or 0 for _, v in exps)
    inv["fee"] = fees.resolve(inv["fee"])
    raw = inv["fee"] + exp_sum
    unit = inv.get("round_unit") or 0
    subtotal = math.floor(raw / unit) * unit if unit else raw
    vat = round(subtotal * inv.get("vat_rate", 10) / 100)
    gross = subtotal + vat
    prepaid = inv.get("prepaid") or 0
    claim = gross - prepaid
    return dict(expenses=exps, exp_sum=exp_sum, raw=raw, subtotal=subtotal, cut=subtotal != raw,
                vat=vat, gross=gross, prepaid=prepaid, claim=claim,
                total_korean=B.korean_amount(claim))


def main(data_path: Path):
    d = json.loads(data_path.read_text(encoding="utf-8"))
    rpt = d["report"]
    y, m, dd = rpt["received_date"].split("-")
    rpt["number"] = rpt.get("invoice_number") or f"GY{y}-{m}{dd}-{int(rpt.get('seq', 1)):03d}"
    base = HERE
    inv = d["invoice"]
    inv["holder"] = inv.get("holder") or "이민수"   # 예금주 기본값
    for m in travel.resolve_expenses(inv.get("expenses", []), inv.get("travel_address") or rpt.get("title", "")):
        print("여비:", m)
    c = {"inv": compute_invoice(inv)}

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(won=B.won, dotted_short=dotted_short, long_date_plain=long_date_plain)
    env.globals["img"] = lambda p: B.img_src(p, base)
    html = env.get_template("invoice.html.j2").render(d=d, c=c)

    out_dir = data_path.parent
    stem = f"{rpt['number']}_청구서"
    html_path = out_dir / f"{stem}.html"
    pdf_path = out_dir / f"{stem}.pdf"
    html_path.write_text(html, encoding="utf-8")
    subprocess.run(["node", str(HERE / "to_pdf.js"), str(html_path), str(pdf_path)], check=True)
    html_path.unlink()
    i = c["inv"]
    print(f"PDF : {pdf_path}")
    print(f"합계(가+나) {B.won(i['raw'])} → {B.won(i['subtotal'])}, 부가세 {B.won(i['vat'])}, "
          f"정산청구액 {B.won(i['claim'])}원 ({i['total_korean']}원정)")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
