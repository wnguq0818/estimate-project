#!/usr/bin/env python3
"""여러 물건(같은 의뢰인)을 감정서 한 권으로 묶는다 — 기호 가·나·다… 로 정리한 한 권.

    python3 build_bundle.py cases/<묶음>.json
    NO_SEAL=1 python3 build_bundle.py cases/<묶음>.json   → _도장없음

묶음 데이터 예시:
    {
      "received_date": "2026-12-21", "seq": 2,            # 감정서번호 GY2026-1221-002
      "title": "서울특별시 금천구 가산동 673 ... 외 4건",    # 표지·감정평가표 건명
      "client": "이철민", "submit_to": "이철민",
      "other_notes": "",                                   # 감정평가표 기타 참고사항(기본 공란)
      "parts": ["cases/2026_가산동673_1217-F.json", ...]   # 기호 가, 나, 다 … 순서
    }
구성: 표지 → 감정평가표(기호별 한 줄) → 개요·방법(한 번) → 개황(기호 표 하나) →
기호별 산출(2쪽씩) → 결정(표 하나) → 요항표(하나) → 명세표(하나) → 위치도(한 쪽에 기호 2개) → 사진(기호별 2장).
"""
import json
import subprocess
import sys
from pathlib import Path

import build as B

HERE = Path(__file__).resolve().parent
CODES = "가나다라마바사아자차카타파하"
CUT = "{# ============================================================ 산출근거"


def main(bundle_path: Path):
    bd = json.loads(bundle_path.read_text(encoding="utf-8"))
    parts = [(HERE / p).resolve() if not Path(p).is_absolute() else Path(p) for p in bd["parts"]]

    def common(d):
        r = d["report"]
        r["received_date"], r["seq"] = bd["received_date"], bd["seq"]
        for k in ("client", "submit_to", "written_date", "survey_date", "base_date"):
            if bd.get(k):
                r[k] = bd[k]

    P, rows, total, area_total, unit_total, notes = [], [], 0, 0.0, 0, []
    ci = 0
    for i, p in enumerate(parts):
        _, calc, d = B.render(p, common)
        if calc["final"] is None:
            sys.exit(f"{p.name}: 감정평가액 미산정 — 먼저 ★ 항목을 채우세요")
        n = len(d["units"])
        codes = list(CODES[ci:ci + n]); ci += n          # 호실마다 기호 하나(가지번호 없음)
        code = "·".join(codes)
        P.append({"code": code, "codes": codes, "d": d, "c": calc})
        rows.append([f'{d["report"]["property_kind"]}({code})', n, calc["final"]])
        total += calc["final"]
        unit_total += n
        area_total += sum(u["area"] for u in d["units"])
        notes.append(f'기호 {code} : {d["report"]["title"]}')
        print(f"  기호 {code}: {B.won(calc['final'])}원  {d['report']['title']}")

    def patch0(d):
        common(d)
        r = d["report"]
        r["title"] = bd["title"]
        r["other_notes"] = bd.get("other_notes", "")   # 기본 공란
        d["_bundle_rows"] = [[d["report"]["property_kind"], unit_total, total]]   # 감정평가표: 한 줄(총 개호수·총액)
    _, calc0, d0 = B.render(parts[0], patch0)
    calc0["final"], calc0["final_korean"] = total, B.korean_amount(total)

    env = B.Environment(loader=B.FileSystemLoader(HERE / "templates"), autoescape=True,
                        trim_blocks=True, lstrip_blocks=True)
    env.filters.update(won=B.won, num=B.num, area=B.area, dotted=B.dotted, long_date=B.long_date,
                       nl2br=B.nl2br, korean=B.korean_amount, fmt=B.fmt)
    base = parts[0].parent.parent
    env.globals["img"] = lambda p: B.img_src(p, base)
    src = (HERE / "templates" / "report.html.j2").read_text(encoding="utf-8")
    body = (HERE / "templates" / "report_multi_body.j2").read_text(encoding="utf-8")
    tpl = env.from_string(src[:src.index(CUT)] + body)
    html = tpl.render(d=d0, c=calc0, P=P, unit_total=unit_total, area_total=round(area_total, 4))
    # 감정평가표 기타 참고사항: 줄바꿈 살림
    html = html.replace('class="l" style="text-align:left">기호 ',
                        'class="l" style="text-align:left;white-space:pre-line;font-size:8.5pt">기호 ', 1)

    out_dir = HERE / "output"
    out_dir.mkdir(exist_ok=True)
    stem = d0["report"]["number"] + B.SUFFIX
    hp = out_dir / f"{stem}.html"
    hp.write_text(html, encoding="utf-8")
    print(f"감정평가액 합계: {B.won(total)}원 ({B.korean_amount(total)}원정)")
    pdf = out_dir / f"{stem}.pdf"
    subprocess.run(["node", str(HERE / "to_pdf.js"), str(hp), str(pdf)], check=True)
    print(f"PDF : {pdf}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
