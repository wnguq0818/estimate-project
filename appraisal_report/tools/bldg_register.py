"""건축물대장(공공데이터포털 BldRgstHubService) 조회 → 요약 출력 + JSON 저장.

사용: python3 tools/bldg_register.py <법정동코드10자리> <본번> <부번> [동] [호] [--out 파일.json]
  예: python3 tools/bldg_register.py 4128112800 785 0 615 1401 --out cases/images/행신/대장.json
  법정동코드·본번·부번은 tools/kakao_geocode.js로 구한다.

받는 것: 총괄표제부(recap), 표제부(title, 해당 동), 층별개요(flr, 해당 동), 전유공용면적(expos, 해당 호).
주의: API 자료는 참고용이다. 감정서에는 세움터에서 발급한 대장(PDF)과 등기를 기준으로 쓴다.
     API 응답에 주민번호 등 개인정보가 있으면 저장·출력하지 않는다(소유자 정보는 이 API에 없음).
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://apis.data.go.kr/1613000/BldRgstHubService/"


def call(code, bun, ji, op, **kw):
    p = dict(sigunguCd=code[:5], bjdongCd=code[5:], platGbCd="0", bun=f"{int(bun):04d}", ji=f"{int(ji):04d}",
             _type="json", numOfRows="200", pageNo="1")
    p.update(kw)
    q = urllib.parse.urlencode(p) + "&serviceKey=" + urllib.parse.quote(os.environ["DATA_GO_KR_KEY"], safe="")
    for _ in range(4):
        try:
            with urllib.request.urlopen(BASE + op + "?" + q, timeout=40) as r:
                d = json.loads(r.read().decode())
            items = d.get("response", {}).get("body", {}).get("items")
            if items is None:
                time.sleep(2)
                continue
            it = items.get("item", []) if isinstance(items, dict) else []
            return it if isinstance(it, list) else [it]
        except Exception:
            time.sleep(2)
    return []


def same_dong(x, dong):
    return not dong or str(x.get("dongNm", "")).replace("동", "").strip() == str(dong).replace("동", "").strip()


def main():
    a = sys.argv[1:]
    out = None
    if "--out" in a:
        i = a.index("--out"); out = a[i + 1]; a = a[:i] + a[i + 2:]
    code, bun, ji = a[:3]
    dong = a[3] if len(a) > 3 else ""
    ho = a[4] if len(a) > 4 else ""
    r = {"query": dict(b_code=code, bun=bun, ji=ji, dong=dong, ho=ho)}
    r["recap"] = call(code, bun, ji, "getBrRecapTitleInfo")
    r["title"] = [x for x in call(code, bun, ji, "getBrTitleInfo") if same_dong(x, dong)]
    r["flr"] = [x for x in call(code, bun, ji, "getBrFlrOulnInfo", numOfRows="500") if same_dong(x, dong)]
    r["expos"] = []
    if ho:   # API는 "107동", "302호"처럼 접미사까지 같아야 찾는다 → 여러 표기를 차례로 시도
        h0 = str(ho).rstrip("호"); d0 = str(dong).rstrip("동")
        for hv in (f"{h0}호", h0):
            for dv in ((f"{d0}동", d0) if d0 else ("",)):
                kw = {"hoNm": hv}
                if dv:
                    kw["dongNm"] = dv
                r["expos"] = [x for x in call(code, bun, ji, "getBrExposPubuseAreaInfo", **kw) if same_dong(x, dong)]
                if r["expos"]:
                    break
            if r["expos"]:
                break
    for k in ("recap", "title"):
        for x in r[k][:3]:
            print(f"[{k}] {x.get('bldNm')} {x.get('dongNm','')} | 대지 {x.get('platArea')}㎡ 연면적 {x.get('totArea')}㎡ | "
                  f"{x.get('mainPurpsCdNm')} {x.get('strctCdNm','')} | 지상 {x.get('grndFlrCnt','')} 지하 {x.get('ugrndFlrCnt','')} | "
                  f"세대 {x.get('hhldCnt')} | 사용승인 {x.get('useAprDay')}")
    for x in r["expos"]:
        print(f"[expos] {x.get('dongNm')} {x.get('hoNm')} {x.get('exposPubuseGbCdNm')} {x.get('flrNoNm')} "
              f"{x.get('mainPurpsCdNm')} {x.get('etcPurps','')} {x.get('area')}㎡")
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        json.dump(r, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("저장:", out)


if __name__ == "__main__":
    main()
