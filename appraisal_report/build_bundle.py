#!/usr/bin/env python3
"""여러 물건을 감정서 한 권으로 묶는다 (같은 의뢰인의 여러 건을 한 번호로).

    python3 build_bundle.py cases/<묶음>.json
    NO_SEAL=1 python3 build_bundle.py cases/<묶음>.json   → _도장없음

묶음 데이터 예시:
    {
      "received_date": "2026-12-26", "seq": 5,          # 감정서번호 GY2026-1226-005
      "title": "서울특별시 금천구 가산동 673 ... 외 4건",   # 표지·감정평가표 건명
      "client": "이철민", "submit_to": "이철민",         # 비우면 첫 물건 값
      "other_notes": "기호 1 : ...\\n기호 2 : ...",        # 비우면 물건 목록으로 자동 작성
      "parts": ["cases/2026_가산동673_1217-F.json", ...]  # 기호 순서
    }
표지·감정평가표는 묶음 하나, 그 뒤에 기호별 산출근거·요항표·명세표·위치도·사진을 차례로 싣는다.
쪽 번호(산출근거 쪽)는 기호를 넘어 이어진다.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import build as B

HERE = Path(__file__).resolve().parent
SECTION = re.compile(r"<section class=\"page[^\"]*\".*?</section>", re.S)


def main(bundle_path: Path):
    bd = json.loads(bundle_path.read_text(encoding="utf-8"))
    parts = [(HERE / p).resolve() if not Path(p).is_absolute() else Path(p) for p in bd["parts"]]

    def common(d):
        r = d["report"]
        r["received_date"], r["seq"] = bd["received_date"], bd["seq"]
        for k in ("client", "submit_to", "written_date", "survey_date"):
            if bd.get(k):
                r[k] = bd[k]

    # 1) 기호별 본문: 표지·감정평가표를 뺀 나머지 쪽, 쪽 번호를 이어 붙임
    bodies, rows, total, titles, pg = [], [], 0, [], 0
    head = tail = None
    for i, p in enumerate(parts, 1):
        def patch(d, pg=pg):
            common(d)
            d["_pg_start"] = pg
        html, calc, d = B.render(p, patch)
        if calc["final"] is None:
            sys.exit(f"{p.name}: 감정평가액 미산정 — 먼저 ★ 항목을 채우세요")
        secs = SECTION.findall(html)
        body = secs[2:]
        # 기호 표시: 첫 산출근거 쪽 본문 맨 위
        tag = (f'<div style="font-weight:700;font-size:11pt;border:1.5px solid var(--brand);'
               f'padding:1.5mm 3mm;margin-bottom:3mm">【기호 {i}】 {d["report"]["title"]}</div>')
        body[0] = body[0].replace('<div class="opbody">', '<div class="opbody">' + tag, 1)
        bodies += body
        pg += sum(s.count('class="pn"') for s in body)
        rows.append([f'{d["report"]["property_kind"]}({i})', len(d["units"]), calc["final"]])
        total += calc["final"]
        titles.append(f'기호 {i} : {d["report"]["title"]}')
        if head is None:
            head, tail = html[:html.index("<section")], html[html.rindex("</section>") + len("</section>"):]
        print(f"  기호 {i}: {B.won(calc['final'])}원  {d['report']['title']}")

    # 2) 표지·감정평가표: 첫 물건 데이터에 묶음 값을 넣어 다시 그림
    def patch0(d):
        common(d)
        r = d["report"]
        r["title"] = bd["title"]
        r["other_notes"] = bd.get("other_notes") or "\n".join(titles)
        d["_bundle_rows"] = rows
    first_html, calc0, d0 = B.render(parts[0], patch0)
    # 합계 금액으로 바꿔 다시 렌더링 (calc는 첫 물건 기준이라 final만 교체)
    calc0["final"], calc0["final_korean"] = total, B.korean_amount(total)
    env = B.Environment(loader=B.FileSystemLoader(HERE / "templates"), autoescape=True,
                        trim_blocks=True, lstrip_blocks=True)
    env.filters.update(won=B.won, num=B.num, area=B.area, dotted=B.dotted, long_date=B.long_date,
                       nl2br=B.nl2br, korean=B.korean_amount, fmt=B.fmt)
    base = parts[0].parent.parent
    env.globals["img"] = lambda p: B.img_src(p, base)
    front_html = env.get_template("report.html.j2").render(d=d0, c=calc0)
    front = SECTION.findall(front_html)[:2]
    front[1] = front[1].replace('style="text-align:left">', 'style="text-align:left;white-space:pre-line;font-size:8.5pt">', 1)

    html = head + "\n".join(front + bodies) + tail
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
