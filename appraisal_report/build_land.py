#!/usr/bin/env python3
"""감정평가사사무소 경율 — 토지·건물(또는 토지만) 감정평가서 생성기.

토지만: building 없이, other_factor에 trade 대신 adopted·text를 두면 거래사례 없이 보정치를 쓴다.

    python3 build_land.py cases/<건>.json [--html-only]

토지: 공시지가기준법(그 밖의 요인 보정은 거래사례 기준) + 거래사례비교법으로 합리성 검토
건물: 원가법(정액법)
지분: report.share = [분자, 분모] 이면 전체가액 × 지분, 끝수 처리 없이 나오는 금액 그대로(필요하면 report.final_round)
"""
import argparse
import json
import math
import re
import subprocess
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

import build as B

HERE = Path(__file__).resolve().parent
NO_SEAL = bool(__import__("os").environ.get("NO_SEAL"))
SUFFIX = "_도장없음" if NO_SEAL else ""


def time_factor(periods):
    """periods: [[기간, 변동률(%), 일수, 기간일수], ...] → (시점수정치, 산식)."""
    t, terms = 1.0, []
    for label, rate, days, total, *_ in periods:   # 5번째 값은 비고(예: "2026년 10월 누계")
        r = rate / 100
        t *= 1 + r * days / total
        terms.append(f"(1 + {r:.5f})" if days == total else f"(1 + {r:.5f} × {days}/{total})")
    return round(t, 5), " × ".join(terms)


def prod(xs, nd=3):
    out = 1.0
    for x in xs:
        out *= x
    return round(out, nd)


def trade_land_unit(t):
    """거래가격에서 건물가격(신축단가 × 잔존/내용 × 면적)을 빼고 토지면적으로 나눈 토지단가."""
    if not t.get("bldg_area"):
        bunit = 0
    elif t.get("bldg_exact"):   # 적용단가를 천원 미만 절사하지 않음(상대 감정서 산식 그대로)
        bunit = t["bldg_unit"] * t["bldg_remain"] / t["bldg_life"]
    else:
        bunit = math.floor(t["bldg_unit"] * t["bldg_remain"] / t["bldg_life"] / 1000) * 1000
    bval = math.floor(bunit * (t.get("bldg_area") or 0))
    land = t["price"] - bval
    unit = land / t["land_area"]
    if t.get("unit_round"):   # 사례 토지단가를 단위 반올림해 적용(예: 100,000원)
        unit = B.round_to(unit, t["unit_round"])
    return dict(bldg_applied=bunit, bldg_value=bval, land_value=land, unit=unit)


def compute(d):
    c = {}
    L, S = d["land"], d["standard"]
    # 표준지 시점수정
    c["std_time"], c["std_time_formula"] = time_factor(d["std_time"]["periods"])
    c["std_indiv"] = prod(f[1] for f in d["std_factors"])

    # 그 밖의 요인 보정 (거래사례 기준)
    of = d["other_factor"]
    std_at_base = S["price"] * c["std_time"]
    if not of.get("trade"):   # 거래사례 없이 보정치를 정한 경우(토지만, 사례 희소)
        c["of"] = dict(adopted=of.get("adopted", 1.0), std_at_base=std_at_base, no_trade=True)
        adopted = c["of"]["adopted"]
    else:
        adopted = None
    tr = trade_land_unit(of["trade"]) if of.get("trade") else None
    if tr:
        of_time, of_formula = time_factor(of["time_periods"])
        of_indiv = prod(f[1] for f in of["factors"])
        case_based = tr["unit"] * of_time * of.get("region_factor", 1) * of_indiv
        ratio = case_based / std_at_base
        nd = of.get("decimals", 2)   # 그 밖의 요인 보정치: 소수 둘째 자리 미만 절사
        adopted = math.floor(ratio * 10 ** nd + 1e-9) / 10 ** nd
        c["of"] = dict(tr, time=of_time, formula=of_formula, indiv=of_indiv, std_at_base=std_at_base,
                       case_based=case_based, ratio=ratio, adopted=adopted)

    # 토지단가·토지가액
    raw = S["price"] * c["std_time"] * d.get("region_factor", 1) * c["std_indiv"] * adopted
    unit = B.round_to(raw, L.get("unit_round", 100000))
    c["land_raw"], c["land_unit"] = raw, unit
    c["land_rows"] = [dict(p, value=round(unit * p["area"], 4)) for p in L["parcels"]]
    c["land_area"] = sum(p["area"] for p in L["parcels"])
    c["land_total"] = sum(r["value"] for r in c["land_rows"])

    # 거래사례비교법 (합리성 검토)
    tc = d.get("trade_check")
    if tc:
        t2 = trade_land_unit(tc["trade"])
        t2_time, t2_formula = time_factor(tc["time_periods"])
        t2_indiv = prod(f[1] for f in tc["factors"])
        raw2 = t2["unit"] * tc.get("situation", 1) * t2_time * tc.get("region_factor", 1) * t2_indiv
        c["tc"] = dict(t2, time=t2_time, formula=t2_formula, indiv=t2_indiv, raw=raw2,
                       unit_price=B.round_to(raw2, L.get("unit_round", 100000)))

    # 건물 원가법 (토지만 평가하면 building 없음)
    bd = d.get("building") or {"life": 1, "elapsed": 0, "floors": []}
    remain = bd["life"] - bd["elapsed"]
    rows = []
    for f in bd["floors"]:
        applied = math.floor(f["unit"] * remain / bd["life"] / 1000) * 1000
        rows.append(dict(f, remain=remain, applied=applied, value=round(applied * f["area"])))
    c["bldg_rows"] = rows
    c["bldg_remain"] = remain
    c["bldg_area"] = round(sum(r["area"] for r in rows), 4)
    groups = []   # 적용단가가 같은 연속 층은 사정면적을 묶는다(온결 양식)
    for r in rows:
        if groups and groups[-1]["applied"] == r["applied"]:
            groups[-1]["rows"].append(r)
        else:
            groups.append(dict(applied=r["applied"], rows=[r]))
    for g in groups:
        g["area"] = round(sum(r["area"] for r in g["rows"]), 4)
        g["value"] = round(g["applied"] * g["area"])
    c["bldg_groups"] = groups
    c["bldg_sum"] = sum(r["value"] for r in rows)
    c["bldg_total"] = math.floor(c["bldg_sum"] / 1000) * 1000

    # 합계·지분
    c["whole"] = c["land_total"] + c["bldg_total"]
    sh = d["report"].get("share")
    fr = d["report"].get("final_round", 1)   # 토지·건물은 절사하지 않음
    if sh:
        n, m = sh
        c["land_share"] = math.floor(c["land_total"] * n / m)   # 원 미만 절사
        c["bldg_share"] = math.floor(c["bldg_total"] * n / m)
        c["share_raw"] = c["land_share"] + c["bldg_share"]
        # 지분평가: 공부란에 "면적×지분" 산식, 사정란에 지분 면적(소수 둘째 자리 반올림),
        # 금액은 단가 × 사정면적(원 미만 절사)을 더한다. 지분 전 전체 금액은 쓰지 않는다.
        q = lambda a: round(a * n / m + 1e-9, 2)
        for r in c["land_rows"]:
            r["share_area_num"] = q(r["area"]); r["share_area"] = f"{r['share_area_num']:,.2f}"
            r["share_value"] = math.floor(c["land_unit"] * r["share_area_num"] + 1e-6)
        for r in c["bldg_rows"]:
            r["share_area_num"] = q(r["area"]); r["share_area"] = f"{r['share_area_num']:,.2f}"
            r["share_value"] = math.floor(r["applied"] * r["share_area_num"] + 1e-6)
        c["land_share"] = sum(r["share_value"] for r in c["land_rows"])
        c["bldg_share"] = sum(r["share_value"] for r in c["bldg_rows"])
        c["share_raw"] = c["land_share"] + c["bldg_share"]
        c["final"] = math.floor(c["share_raw"] / fr) * fr
        c["land_share_area"] = f"{round(sum(r['share_area_num'] for r in c['land_rows']), 2):,.2f}"
        c["bldg_share_area"] = f"{round(sum(r['share_area_num'] for r in c['bldg_rows']), 2):,.2f}"
        c["final"] = math.floor(c["share_raw"] / fr) * fr
    else:
        c["final"] = math.floor(c["whole"] / fr) * fr
    c["final_korean"] = B.korean_amount(c["final"])
    return c


def build(data_path: Path, html_only=False):
    d = json.loads(data_path.read_text(encoding="utf-8"))
    if (d.get("other_factor", {}).get("trade") or d.get("trade_check")) and not d.get("trade_list"):
        print("★ 경고: 인근 거래사례 목록(trade_list)이 없음 — 거래사례 선정 전에 목록표를 넣어야 함")
    if NO_SEAL:   # 도장 없는 본: 감정평가표 서명·도장 이미지를 빼고 파일명에 "_도장없음"
        d.setdefault("office", {}).update(signature_image="", seal_image="")
    rpt = d["report"]
    y, m, dd = rpt["received_date"].split("-")
    rpt["number"] = f"GY{y}-{m}{dd}-{int(rpt.get('seq', 1)):03d}"
    c = compute(d)
    base = data_path.parent.parent

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(won=B.won, num=B.num, area=B.area, dotted=B.dotted, long_date=B.long_date,
                       nl2br=B.nl2br, korean=B.korean_amount, fmt=B.fmt)
    env.globals["img"] = lambda p: B.img_src(p, base)
    # 구분건물 양식의 CSS를 그대로 쓴다
    css = re.search(r"<style>(.*?)</style>", (HERE / "templates/report.html.j2").read_text(encoding="utf-8"), re.S).group(1)
    maps = d.get("maps", {})
    c["maps"] = {k: B.prep_map(maps.get(k), base, (maps.get("markers") or {}).get(k),
                               (maps.get("centers") or {}).get(k)) for k in ("wide", "detail")}

    html = env.get_template("report_land.html.j2").render(d=d, c=c, css=css)
    out_dir = HERE / "output"
    out_dir.mkdir(exist_ok=True)
    html_path = out_dir / f"{rpt['number']}{SUFFIX}.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"HTML: {html_path}")
    of = c["of"]
    if of.get("no_trade"):
        print(f"표준지 시점 {c['std_time']}, 개별 {c['std_indiv']}, 그밖요인 {of['adopted']} (사례 없음)")
    else:
        print(f"표준지 시점 {c['std_time']}, 개별 {c['std_indiv']}, 그밖요인 {of['ratio']:.4f} → {of['adopted']}"
              f" (사례 시점 {of['time']}, 개별 {of['indiv']})")
    print(f"토지단가 {B.won(c['land_raw'])} → {B.won(c['land_unit'])}, 토지 {B.won(c['land_total'])}, "
          f"건물 {B.won(c['bldg_total'])}, 전체 {B.won(c['whole'])}")
    if c.get("tc"):
        print(f"거래사례비교법 {B.won(c['tc']['raw'])} → {B.won(c['tc']['unit_price'])}")
    print(f"감정평가액: {B.won(c['final'])}원 ({c['final_korean']}원정)")
    if not html_only:
        pdf_path = out_dir / f"{rpt['number']}{SUFFIX}.pdf"
        subprocess.run(["node", str(HERE / "to_pdf.js"), str(html_path), str(pdf_path)], check=True)
        print(f"PDF : {pdf_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--html-only", action="store_true")
    a = ap.parse_args()
    build(Path(a.data).resolve(), a.html_only)
