#!/usr/bin/env python3
"""감정평가사사무소 경율 — 감정평가 의뢰서 생성기.

감정서 데이터 파일(JSON)의 "request" 항목으로 의뢰서 PDF를 만든다.
    python3 build_request.py cases/<건>.json
결과: 데이터 파일과 같은 폴더에 <감정서번호>_의뢰서.pdf

"request" 예시:
    "request": {
      "date": "2026-12-03",              # 의뢰일
      "kind": "아파트",                   # 토지/건물/단독주택/아파트/다세대·연립주택/상가/산림/동산
      "kind_other": "",                  # 기타 물건(선택)
      "purpose": "",                     # 처분/매수/관리/자산재평가/임대차/일반거래/법원제출용/세무서제출용/투자자문/컨설팅
      "purpose_other": "시가참고",        # 기타 사용목적(선택)
      "owner_phone": "", "owner_address": "",
      "client_address": "", "client_org": "", "client_phone": "",
      "base_date_text": "",              # 비우면 기준시점 날짜
      "note": "기준가치 : 시장가치 / 감정평가조건 : 없음",
      "bank": "카카오뱅크 3333-05-6170233",
      "prepaid": 0                        # 착수금
    }
"""
import json
import subprocess
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

import build as B
from build_invoice import long_date_plain

HERE = Path(__file__).resolve().parent


def main(data_path: Path):
    d = json.loads(data_path.read_text(encoding="utf-8"))
    rpt = d["report"]
    y, m, dd = rpt["received_date"].split("-")
    rpt["number"] = f"GY{y}-{m}{dd}-{int(rpt.get('seq', 1)):03d}"
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(won=B.won, korean=B.korean_amount, long_date=B.long_date,
                       long_date_plain=long_date_plain)
    html = env.get_template("request.html.j2").render(d=d)
    stem = f"{rpt['number']}_의뢰서"
    html_path = data_path.parent / f"{stem}.html"
    pdf_path = data_path.parent / f"{stem}.pdf"
    html_path.write_text(html, encoding="utf-8")
    subprocess.run(["node", str(HERE / "to_pdf.js"), str(html_path), str(pdf_path)], check=True)
    html_path.unlink()
    print(f"PDF : {pdf_path}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
