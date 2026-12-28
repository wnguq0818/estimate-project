#!/usr/bin/env python3
"""감정평가사사무소 경율 — 감정평가서 생성기.

사용법:
    python3 build.py data/sample_commercial.json            # output/<감정서번호>.html, .pdf 생성
    python3 build.py data/sample_commercial.json --html-only

데이터(JSON)의 입력값으로 시점수정치, 가치형성요인 비교치, 비준가액,
수익가액을 계산해 감정서 전체(표지~사진첨부용지)를 만듭니다.
"""
import argparse
import base64
import json
import math
from decimal import Decimal, ROUND_HALF_UP
import re
import mimetypes
import subprocess
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

HERE = Path(__file__).resolve().parent
NO_SEAL = bool(__import__("os").environ.get("NO_SEAL"))
SUFFIX = "_도장없음" if NO_SEAL else ""


# ---------------------------------------------------------------- 숫자/글자 변환
def won(n):
    """정수 금액에 천 단위 쉼표."""
    if n is None:
        return "-"
    return f"{int(round(n)):,}"


def num(n, digits=None):
    if n is None or n == "":
        return "-"
    if digits is None:
        s = f"{n:,}"
        return s
    return f"{n:,.{digits}f}"


def area(n):
    """면적: 불필요한 0 없이 표기 (46.2, 1,818.9, 29.656)."""
    if n is None:
        return "-"
    s = f"{n:,.4f}".rstrip("0").rstrip(".")
    return s


_DIGITS = "영일이삼사오육칠팔구"
_SMALL = ["", "십", "백", "천"]
_BIG = ["", "만", "억", "조"]


def korean_amount(n):
    """150000000 -> '일억오천만'."""
    n = int(n)
    if n == 0:
        return "영"
    out = []
    big = 0
    while n > 0:
        chunk = n % 10000
        if chunk:
            s = ""
            for i in range(3, -1, -1):
                d = (chunk // (10 ** i)) % 10
                if d:
                    s += _DIGITS[d] + _SMALL[i]
            out.append(s + _BIG[big])
        n //= 10000
        big += 1
    return "".join(reversed(out))


def round_to(x, unit, mode="round"):
    if not unit:
        return x
    if mode == "floor":
        return math.floor(round(x / unit, 6)) * unit   # 부동소수 오차(…29.9999) 보정
    return round(x / unit) * unit


MISSING = "★입력필요"


def is_date(d):
    return isinstance(d, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) is not None


def fmt(x, spec):
    """'%.5f' 등 서식 적용. 값이 비어 있으면 ★ 표시 (초안 단계)."""
    return "★" if x is None else spec % x


def mul(*xs):
    """곱셈. 하나라도 비어 있으면 None (초안에서 값이 없을 때)."""
    if any(x is None for x in xs):
        return None
    out = 1.0
    for x in xs:
        out *= x
    return out


def dotted(d):
    """'2025-09-17' -> '2025. 09. 17'."""
    if not is_date(d):
        return d
    y, m, dd = d.split("-")
    return f"{y}. {m}. {dd}"


def long_date(d):
    if not is_date(d):
        return d
    y, m, dd = d.split("-")
    return f"{y}년 {m}월 {dd}일"


def nl2br(s):
    from markupsafe import Markup, escape
    return Markup("<br>".join(escape(s).split("\n"))) if s else ""


def img_src(path, base):
    """이미지 파일을 data URI로 넣어 PDF/HTML 하나로 완결되게 함."""
    if not path:
        return ""
    p = (base / path) if not Path(path).is_absolute() else Path(path)
    if not p.exists():
        print(f"[경고] 이미지 없음: {p}", file=sys.stderr)
        return ""
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def group_floors(floors):
    """등기 층별 면적 [["1층", 443.174], ["2층", 424.974], ...]에서
    면적이 같은 연속 층을 "2층 ~ 15층 (각 층)" 한 줄로 묶는다."""
    out = []
    i = 0
    while i < len(floors):
        j = i
        while j + 1 < len(floors) and floors[j + 1][1] == floors[i][1]:
            j += 1
        if j > i:
            out.append([f"{floors[i][0]} ~ {floors[j][0]} (각 층)", floors[i][1]])
        else:
            out.append(list(floors[i]))
        i = j + 1
    return out


MAP_W_MM, MAP_H_MM = 176, 190   # 위치도 지도 칸 크기


def prep_map(path, base, marker=None, center=None, extra=None):
    """위치도 이미지를 지도 칸 비율에 맞게 자르고(본건이 가운데 오도록),
    본건 표시 위치를 % 좌표로 돌려준다.
    marker: 원본 이미지의 픽셀 좌표 [x, y] 또는 [x, y, 원 반지름(mm)],
    center: 본건 표시 없이 가운데로 둘 픽셀 좌표 [x, y]."""
    from io import BytesIO
    from PIL import Image
    if not path:
        return None
    p = (base / path) if not Path(path).is_absolute() else Path(path)
    if not p.exists():
        print(f"[경고] 이미지 없음: {p}", file=sys.stderr)
        return None
    im = Image.open(p).convert("RGB")
    W, H = im.size
    aspect = MAP_W_MM / MAP_H_MM
    cx, cy = (center or marker or (W / 2, H / 2))[:2]
    if W / H > aspect:          # 가로가 넓으면 좌우를 자른다
        cw, ch = round(H * aspect), H
    else:                       # 세로가 길면 위아래를 자른다
        cw, ch = W, round(W / aspect)
    x0 = min(max(round(cx - cw / 2), 0), W - cw)
    y0 = min(max(round(cy - ch / 2), 0), H - ch)
    im = im.crop((x0, y0, x0 + cw, y0 + ch))
    buf = BytesIO()
    im.save(buf, "PNG", optimize=True)
    out = {"src": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}
    if marker:
        out["mx"] = (marker[0] - x0) / cw * 100
        out["my"] = (marker[1] - y0) / ch * 100
        out["r"] = marker[2] if len(marker) > 2 else 9   # 원 반지름(mm)
    # 사례 표시: [[x, y, "기호", "거래사례"|"평가사례"], ...]
    # 지시선: [x, y, "기호", 종류, 라벨x, 라벨y] — 라벨 좌표가 있으면 사례 위치에서 선을 그어 라벨을 단다
    out["extra"] = [{"x": (e[0] - x0) / cw * 100, "y": (e[1] - y0) / ch * 100, "label": e[2],
                     "kind": e[3] if len(e) > 3 else "거래사례",
                     "lx": ((e[4] if len(e) > 5 else e[0]) - x0) / cw * 100,
                     "ly": ((e[5] if len(e) > 5 else e[1]) - y0) / ch * 100,
                     "lead": len(e) > 5}
                    for e in (extra or []) if x0 <= e[0] <= x0 + cw and y0 <= e[1] <= y0 + ch]
    return out


# ---------------------------------------------------------------- 계산
def half_up(x, nd):
    """사사오입 (1.0575 → 1.058; float round는 1.057이 됨)"""
    return float(Decimal(repr(round(x, 12))).quantize(Decimal(1).scaleb(-nd), ROUND_HALF_UP))


def quarter_factor(quarters):
    """시점수정치: Π(1 + 분기수익률 × 경과일수/분기일수). 분기 자료가 없으면 (None, [])."""
    t = 1.0 if quarters else None
    terms = []
    for q in quarters or []:
        r = q["rate"] / 100
        rs = f"{r:.4f}" if r >= 0 else f"({r:.5f})"   # 음수는 괄호: (1+(-0.00120)*171/91)
        if q["days"] == q["total"]:
            terms.append(f"(1+{rs})".replace("+0.0000", "+0"))
            t *= 1 + r
        else:
            terms.append(f"(1+{rs}*{q['days']}/{q['total']})".replace("+0.0000*", "+0*"))
            t *= 1 + r * q["days"] / q["total"]
    return t, terms


def compute(d):
    """계산. 사례·지수·격차율 등이 아직 비어 있으면 해당 결과를 None으로 두고 초안을 만든다."""
    sc = d["sales_comparison"]
    inc = d.get("income")
    calc = {}

    tm = sc["time"]
    terms = []
    if tm.get("method") == "index":
        # 시점수정치: 기준시점 지수 / 거래시점 지수 (지수는 소수 첫째 자리까지, index_decimals로 변경 가능)
        nd = tm.get("index_decimals", 1)
        for k in ("base_index", "trade_index"):
            if tm.get(k) is not None and nd is not None:
                tm[k] = round(tm[k], nd)
        t = (tm["base_index"] / tm["trade_index"]
             if tm.get("base_index") is not None and tm.get("trade_index") else None)
    else:
        t, terms = quarter_factor(tm.get("quarters"))
    time_factor = None if t is None else round(t, 5)
    # 사례가 여러 개(물건별 비교사례)일 때: sales_comparison.case_times = {"㉠": {"trade_date":..., "quarters":[...]}, ...}
    case_tf = {}
    for no, ct in (sc.get("case_times") or {}).items():
        ct_t, ct_terms = quarter_factor(ct.get("quarters"))
        ct["factor"] = None if ct_t is None else round(ct_t, 5)
        ct["pct"] = "★" if ct_t is None else f"{(ct['factor'] - 1) * 100:.3f}%"
        ct["formula"] = "*".join(ct_terms)
        case_tf[no] = ct["factor"]
    calc["time_factor"] = time_factor
    calc["time_pct"] = "★" if t is None else f"{(time_factor - 1) * 100:.3f}%"
    calc["time_formula"] = "*".join(terms)

    # 가치형성요인 비교치 (누계)
    v = mul(*[f["rate"] for f in sc["factors"]])
    fd = sc.get("factor_decimals", 3)   # 가치형성요인 누계 자릿수 (기본 소수 셋째 자리)
    calc["vf_fmt"] = f"%.{fd}f"
    def vf_round(x):   # factor_round_mode "floor": 누계 셋째 자리 미만 절사 (기본은 반올림)
        if x is None:
            return None
        return math.floor(x * 10 ** fd + 1e-9) / 10 ** fd if sc.get("factor_round_mode") == "floor" else half_up(x, fd)
    value_factor = vf_round(v)
    calc["value_factor"] = value_factor

    selected = next((x for x in sc["trades"] if x["no"] == sc["selected"]), {})
    calc["selected"] = selected

    # 비준단가·비준가액 (물건별)
    rows = []
    total_area = 0
    total_value = 0
    for u in d["units"]:
        # 물건별 격차율: units[].factor_overrides = {"호별요인": {"rate": 1.25, "note": "..."}}
        ov = u.get("factor_overrides") or {}
        u_factors = [dict(f, **ov.get(f["cond"], {})) for f in sc["factors"]]
        uv = mul(*[f["rate"] for f in u_factors])
        u_vf = vf_round(uv)
        cno = u.get("case") or sc["selected"]
        u_sel = next((x for x in sc["trades"] if x["no"] == cno), selected)
        u_tf = case_tf.get(cno, time_factor)
        raw_unit = mul(u_sel.get("unit"), sc["situation_factor"], u_tf,
                       sc.get("region_factor", 1.0), u_vf)
        if raw_unit is None:
            unit_price = None
        elif sc.get("unit_sig_digits"):
            # 결정단가를 유효숫자 n자리로 반올림 (예: 15,491,965 → 15,500,000)
            unit_price = round_to(raw_unit, 10 ** (len(str(int(raw_unit))) - sc["unit_sig_digits"]))
        else:
            unit_price = round_to(raw_unit, sc.get("unit_round", 10000))
        if u.get("unit_price_override"):
            # 결정단가 직접 지정 (상대 감정서와 맞출 때 등)
            unit_price = u["unit_price_override"]
        computed = mul(unit_price, u["area"])
        if computed is None:
            value = None
        elif sc.get("value_sig_digits"):
            # 유효숫자 n자리로 반올림 (예: 1,498,851,500 → 1,500,000,000)
            unit = 10 ** (len(str(int(computed))) - sc["value_sig_digits"])
            value = round_to(computed, unit, sc.get("value_sig_mode", "round"))   # "floor": 유효숫자 n자리 미만 절사
        else:
            value = round_to(computed, sc.get("value_round", 1000000), sc.get("value_round_mode", "floor"))
        rows.append({"unit": u, "case_unit": u_sel.get("unit"), "case_no": cno, "time_factor": u_tf, "raw_unit": raw_unit,
                     "factors": u_factors, "value_factor": u_vf,
                     "unit_price": unit_price, "computed": computed, "value": value})
        total_area = None if total_area is None or u["area"] is None else total_area + u["area"]
        total_value = None if total_value is None or value is None else total_value + value
    calc["sc_rows"] = rows
    calc["factors_differ"] = any(u.get("factor_overrides") for u in d["units"])
    calc["sc_total_area"] = total_area
    calc["sc_total"] = total_value

    calc["final"] = total_value
    calc["final_korean"] = "★미산정" if total_value is None else korean_amount(total_value)
    calc["income"] = None
    if not inc:
        return calc

    # 수익환원법
    a = inc["applied"]
    deposit_income = (a.get("deposit") or 0) * inc.get("deposit_yield", 0) / 100
    annual_rent = (a.get("monthly") or 0) * 12
    annual_mgmt = (a.get("mgmt") or 0) * 12
    pgi = deposit_income + annual_rent + annual_mgmt
    vl = pgi * inc["vacancy_rate"] / 100
    other = 0
    egi = pgi - vl + other
    oe = egi * inc["opex_rate"] / 100
    noi = egi - oe
    inc_value = round_to(noi / (inc["cap_rate"] / 100), inc.get("value_round", 1000), "floor")
    vs = inc["vacancy_stats"]["values"]
    calc["income"] = dict(deposit_income=deposit_income, annual_rent=annual_rent,
                          annual_mgmt=annual_mgmt, pgi=pgi, vl=vl, other=other, egi=egi,
                          oe=oe, noi=noi, value=inc_value,
                          vacancy_avg=sum(vs) / len(vs))

    # 최종 감정평가액 = 거래사례비교법 시산가액
    return calc


# ---------------------------------------------------------------- 빌드
def render(data_path: Path, patch=None):
    """감정서 HTML을 만들어 (html, calc, d)로 돌려준다. patch(d)로 데이터를 고친 뒤 계산한다."""
    d = json.loads(data_path.read_text(encoding="utf-8"))
    if patch:
        patch(d)
    if NO_SEAL:   # 도장 없는 본: 감정평가표 서명·도장 이미지를 빼고 파일명에 "_도장없음"
        d.setdefault("office", {}).update(signature_image="", seal_image="")
    # 감정서번호: GY접수연도-접수월일-일련번호(3자리), 예) GY2025-0918-001
    rpt = d["report"]
    if is_date(rpt.get("received_date")):
        y, m, dd = rpt["received_date"].split("-")
        rpt["number"] = f"GY{y}-{m}{dd}-{int(rpt.get('seq', 1)):03d}"
    else:
        rpt["number"] = f"GY접수일미입력-{int(rpt.get('seq', 1)):03d}"
    cx = d["complex"]
    if cx.get("floors_registry"):
        cx["floor_areas"] = group_floors(cx["floors_registry"])
    calc = compute(d)
    tpl = "report.html.j2"
    if d.get("iju"):   # 입주권: 권리가액 + 기납입액 + 프리미엄(아파트 가액 - 조합원 분양가)
        tpl = "report_iju.html.j2"
        ij = d["iju"]
        A = calc["sc_total"]
        calc["apt_value"] = A
        calc["premium"] = None if A is None else A - ij["supply_price"]
        calc["iju_raw"] = None if A is None else ij["right_value"] + (ij.get("paid") or 0) + calc["premium"]
        if A is None:
            calc["final"] = None
        elif ij.get("value_sig_digits"):   # 유효숫자 n자리 반올림 (아파트 감정서와 같은 방식)
            raw = calc["iju_raw"]
            calc["final"] = round_to(raw, 10 ** (len(str(int(raw))) - ij["value_sig_digits"]))
        else:
            calc["final"] = round_to(calc["iju_raw"], ij.get("value_round", 1000000))
        calc["final_korean"] = "★미산정" if calc["final"] is None else korean_amount(calc["final"])
    base = data_path.parent.parent  # appraisal_report/

    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(won=won, num=num, area=area, dotted=dotted, long_date=long_date,
                       nl2br=nl2br, korean=korean_amount, fmt=fmt)
    env.globals["img"] = lambda p: img_src(p, base)
    maps = d.get("maps", {})
    calc["maps"] = {k: prep_map(maps.get(k), base, (maps.get("markers") or {}).get(k),
                                (maps.get("centers") or {}).get(k),
                                (maps.get("cases") or {}).get(k))
                    for k in ("wide", "detail")}

    html = env.get_template(tpl).render(d=d, c=calc)
    return html, calc, d


def build(data_path: Path, html_only=False):
    html, calc, d = render(data_path)
    out_dir = HERE / "output"
    out_dir.mkdir(exist_ok=True)
    stem = d["report"]["number"] + SUFFIX
    html_path = out_dir / f"{stem}.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"HTML: {html_path}")

    if calc["final"] is None:
        print("감정평가액: 미산정 (초안 — ★ 표시 항목을 채우면 계산됩니다)")
    else:
        print(f"감정평가액: {won(calc['final'])}원 ({calc['final_korean']}원정)")
    print(f"  시점수정치 {calc['time_factor']}, 가치형성요인 {calc['value_factor']}"
          + (f", 수익가액 {won(calc['income']['value'])}원" if calc["income"] else ""))

    if not html_only:
        pdf_path = out_dir / f"{stem}.pdf"
        subprocess.run(["node", str(HERE / "to_pdf.js"), str(html_path), str(pdf_path)], check=True)
        print(f"PDF : {pdf_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="?", default=str(HERE / "data" / "sample_commercial.json"))
    ap.add_argument("--html-only", action="store_true")
    args = ap.parse_args()
    build(Path(args.data).resolve(), args.html_only)
