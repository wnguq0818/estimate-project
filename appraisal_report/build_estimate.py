#!/usr/bin/env python3
"""감정평가사사무소 경율 — 용역 견적서 생성기.

    python3 build_estimate.py cases/estimates/<견적>.json
결과: 데이터 파일과 같은 폴더에 <견적번호>_견적서.pdf

데이터 예시:
    {
      "office": {...감정서와 같은 office 항목...},
      "estimate": {
        "date": "2026-12-07", "seq": 1,          # 견적일, 그날 순번 → 견적번호 GY2026-1207-001
        "client": "-",                          # 의뢰처
        "target": "경기도 고양시 덕양구 소원로 157, 615동 1401호",
        "use": "아파트",                         # 이용현황
        "purpose": "-", "base_date": "-",
        "sites": [["SITE 1", 300000000]],       # 예상 감정평가액, 앞에 '약' 표시
        "fee": 525000,                          # 순 수수료(a)
        "expenses": [["여비", "auto"]  # auto = 경기남부지회 여비표에서 소재지로 찾음 (travel.py), ["물건조사비 등", 30000, "공부발급비, 사진촬영비"]],
        "round_unit": 1000,                     # 소계 절사 단위
        "vat_rate": 10,
        "notes": ["본 견적은 ..."],              # 견적 의견(선택)
        "bank": "카카오뱅크 3333-05-6170233"
      }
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
from build_invoice import long_date_plain

HERE = Path(__file__).resolve().parent


def main(data_path: Path):
    d = json.loads(data_path.read_text(encoding="utf-8"))
    e = d["estimate"]
    y, m, dd = e["date"].split("-")
    e["number"] = e.get("number") or f"GY{y}-{m}{dd}-{int(e.get('seq', 1)):03d}"
    exps = [list(x) + [""] * (3 - len(x)) for x in e.get("expenses", [])]
    for m in travel.resolve_expenses(exps, e.get("travel_address") or e["target"]):
        print("여비:", m)
    e["fee"] = fees.resolve(e["fee"])
    raw = e["fee"] + sum(v or 0 for _, v, _ in exps)
    unit = e.get("round_unit") or 0
    sub = math.floor(raw / unit) * unit if unit else raw
    vat = round(sub * e.get("vat_rate", 10) / 100)
    if e.get("vat_round_unit"):   # 부가세 끝수 절사(예: 1000 → 백원 단위 절사)
        vat = math.floor(vat / e["vat_round_unit"]) * e["vat_round_unit"]
    c = dict(expenses=exps, raw=raw, sub=sub, cut=sub != raw, vat=vat, total=sub + vat,
             site_sum=sum(v for _, v in e["sites"]))
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(won=B.won, long_date_plain=long_date_plain)
    html = env.get_template("estimate.html.j2").render(d=d, c=c)
    stem = f"{e['number']}_견적서"
    html_path = data_path.parent / f"{stem}.html"
    pdf_path = data_path.parent / f"{stem}.pdf"
    html_path.write_text(html, encoding="utf-8")
    subprocess.run(["node", str(HERE / "to_pdf.js"), str(html_path), str(pdf_path)], check=True)
    html_path.unlink()
    print(f"PDF : {pdf_path}")
    print(f"소계 {B.won(raw)} → {B.won(sub)}, 부가세 {B.won(vat)}, 총 수수료 {B.won(c['total'])}원")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
