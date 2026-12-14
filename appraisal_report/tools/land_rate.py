"""용도지역별 지가변동률 시점수정치 (부동산원 지가변동률 계산 프로그램과 같은 방식).

사용: python3 tools/land_rate.py <시군구> <용도지역> <시작일> <기준시점> [--set cases/x.json 위치]
  예: python3 tools/land_rate.py 영주시 계획관리지역 2024-07-01 2026-12-09
      --set 위치: std_time | other_factor | trade_check  (json의 periods/time_periods를 바꿈)

계산 방식 (2026.12 사용자 확인, 프로그램 화면과 대조):
  1) 시작일이 1월 1일이 아니면 그 해는 월별 변동률을 쓴다. 첫 달은 (시작일~말일 일수)/그 달 일수로 안분.
  2) 시작일 다음 해부터 마지막 공표 연도 전까지 완결된 해는 연간 변동률(연 표)을 쓴다.
  3) 마지막 공표월이 속한 해를 1월부터 쓰면 1월~공표월 누계를 지가지수로 구한다
     (공표월 지수 ÷ 전년 12월 지수 − 1). 월별 변동률을 곱해서 누계를 내지 않는다(끝수 차이 남).
  4) 미공표 기간(공표월 다음 달 1일 ~ 기준시점)은 마지막 공표월 변동률 × 경과일수 / 공표월 일수.
  5) 변동률은 % 소수 셋째 자리, 시점수정치는 소수 다섯째 자리 반올림.
"""
import calendar
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

T_MONTH_RATE = "A_2024_00007"       # (월) 용도지역별 지가변동률
T_MONTH_INDEX = "A_2024_00003"      # (월) 용도지역별 지가지수
T_YEAR_RATE = "T257803138871680"    # (연) 용도지역별 지가변동률
CACHE = Path(os.environ.get("RONE_CACHE", Path.home() / ".cache" / "rone"))


def _get(url):
    for _ in range(6):
        out = subprocess.run(["curl", "-s", "-m", "90", url], capture_output=True, text=True).stdout
        try:
            return json.loads(out)
        except Exception:
            time.sleep(4)
    raise RuntimeError("R-ONE 응답 없음")


def fetch(tbl, cyc, t, region, zone):
    """값 하나(문자열 → float) 또는 None(미공표)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{tbl}_{t}_{region}_{zone}.json"
    if f.exists():
        return json.loads(f.read_text())["v"]
    vals = {}
    for pi in range(1, 10):
        url = (f"https://www.reb.or.kr/r-one/openapi/SttsApiTblData.do?KEY={os.environ['RONE_KEY']}"
               f"&Type=json&pSize=1000&pIndex={pi}&STATBL_ID={tbl}&DTACYCLE_CD={cyc}&WRTTIME_IDTFR_ID={t}")
        d = _get(url)
        if "SttsApiTblData" not in d:
            break
        rows = d["SttsApiTblData"][1]["row"]
        for r in rows:
            if r.get("GRP_NM") == region and r.get("CLS_NM") == zone:
                vals[r.get("GRP_ID")] = float(r["DTA_VAL"])
        if len(rows) < 1000:
            break
    if len(vals) > 1:
        raise SystemExit(f"'{region}' 이름이 여러 지역에 있음: {vals}")
    v = next(iter(vals.values()), None)
    if v is not None:
        f.write_text(json.dumps({"v": v}))
    return v


def ym(y, m):
    return f"{y}{m:02d}"


def last_published(region, zone, base):
    y, m = base.year, base.month
    for _ in range(6):
        if fetch(T_MONTH_RATE, "MM", ym(y, m), region, zone) is not None:
            return y, m
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    raise SystemExit("최근 6개월 안에 공표된 변동률이 없음")


def r3(x):
    return float(f"{x:.3f}")


def periods(region, zone, start, base):
    s, b = dt.date.fromisoformat(start), dt.date.fromisoformat(base)
    ly, lm = last_published(region, zone, b)
    last_end = dt.date(ly, lm, calendar.monthrange(ly, lm)[1])
    out = []
    pub_end = min(b, last_end)          # 공표 자료로 덮는 마지막 날
    cur = s
    while cur <= pub_end:
        y = cur.year
        mdays = calendar.monthrange(y, cur.month)[1]
        if cur.month == 1 and cur.day == 1:
            if y < ly and dt.date(y, 12, 31) <= pub_end:          # 2) 완결 연도
                v = fetch(T_YEAR_RATE, "YY", str(y), region, zone)
                out.append([f"{y}.01.01 ~ {y}.12.31", v, 1, 1, f"{y}년 연간"])
                cur = dt.date(y + 1, 1, 1)
                continue
            # 3) 공표 연도 1월~(기준시점 전 마지막 완결 공표월) 누계: 지가지수
            em = lm if pub_end == last_end else pub_end.month - 1
            if em >= 1:
                i0 = fetch(T_MONTH_INDEX, "MM", ym(y - 1, 12), region, zone)
                i1 = fetch(T_MONTH_INDEX, "MM", ym(y, em), region, zone)
                v = r3((i1 / i0 - 1) * 100)
                e = dt.date(y, em, calendar.monthrange(y, em)[1])
                print(f"  ({y}년 누계 = 지가지수 {i1:.5f} ÷ {i0:.5f} − 1)")
                out.append([f"{y}.01.01 ~ {e:%Y.%m.%d}", v, 1, 1, f"{y}년 1월~{em}월 누계"])
                cur = e + dt.timedelta(days=1)
                continue
        # 1) 월별 (첫 달·마지막 달은 일수 안분)
        mend = dt.date(y, cur.month, mdays)
        e = min(mend, pub_end)
        v = fetch(T_MONTH_RATE, "MM", ym(y, cur.month), region, zone)
        days = (e - cur).days + 1
        out.append([f"{cur:%Y.%m.%d} ~ {e:%Y.%m.%d}", v, days if days != mdays else 1,
                    mdays if days != mdays else 1])
        cur = e + dt.timedelta(days=1)
    if b > last_end:                                                # 4) 미공표 추정
        es = max(s, last_end + dt.timedelta(days=1))
        v = fetch(T_MONTH_RATE, "MM", ym(ly, lm), region, zone)
        out.append([f"{es:%Y.%m.%d} ~ {b:%Y.%m.%d}", v, (b - es).days + 1, last_end.day,
                    f"미공표, 전월({ly}년 {lm}월) 변동률로 추정"])
    return out


def factor(ps):
    f = 1.0
    for _, rate, days, total, *_ in ps:
        f *= 1 + rate / 100 * days / total
    return round(f + 1e-12, 5)


if __name__ == "__main__":
    a = sys.argv[1:]
    setp = None
    if "--set" in a:
        i = a.index("--set"); setp = a[i + 1:i + 3]; a = a[:i]
    region, zone, start, base = a
    ps = periods(region, zone, start, base)
    for p in ps:
        print(p)
    print("시점수정치:", f"{factor(ps):.5f}")
    if setp:
        path, where = setp
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if where == "std_time":
            d["std_time"]["periods"] = ps
        else:
            d[where]["time_periods"] = ps
        Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        print("반영:", path, where)
