#!/usr/bin/env python3
"""경기남부지회 기준 법정여비 찾기.

    python3 travel.py "경기도 평택시 진위면 갈곶리 239-27"
표: data/travel_gyeonggi_south.json (출장비_계산남부지회.xlsx 여비 시트, 경기남지회기준 열)
견적서·청구서 데이터에서 여비 금액을 "auto"로 두면 소재지로 이 표를 찾아 넣는다.
"""
import json
import re
import sys
from pathlib import Path

TABLE = json.loads((Path(__file__).resolve().parent / "data/travel_gyeonggi_south.json").read_text(encoding="utf-8"))
SIDO = {"서울": "수도권", "경기": "수도권", "인천": "광역시", "충청북": "충청북도", "충북": "충청북도",
        "충청남": "충청남도", "충남": "충청남도", "세종": "충청남도", "전라북": "전라북도", "전북": "전라북도",
        "전라남": "전라남도", "전남": "전라남도", "경상북": "경상북도", "경북": "경상북도",
        "경상남": "경상남도", "경남": "경상남도", "강원": "강원도"}
METRO = {"대전", "대구", "울산", "부산", "제주"}


def _stem(tok):
    return re.sub(r"(특별자치시|특별자치도|특별시|광역시|도|시|군|구|읍|면|리|동|가)$", "", tok)


def lookup(address):
    """(금액, 설명) — 표에서 정할 수 없으면 (None, 사유)."""
    toks = address.split()
    sido = next((v for k, v in SIDO.items() if toks and toks[0].startswith(k)), None)
    if toks and toks[0].startswith("광주광역"):
        return _pick("광주광역시", None, toks)
    best = None
    for i, t in enumerate(toks[:4]):
        s = _stem(t)
        for key in {r["name"] for r in TABLE["base"]} | set(TABLE["manual"]):
            if s == key or (i >= 1 and s.startswith(key) and len(key) >= 2 and t.endswith(("동", "면", "읍", "리", "도"))):
                if key in METRO and i > 0:
                    continue
                best = key
    if not best:
        return None, f"표에서 지역을 찾지 못함: {address}"
    return _pick(best, sido, toks)


def _pick(key, sido, toks):
    if key in TABLE["manual"]:
        return None, f"{key}: {TABLE['manual'][key]} (직접 입력 필요)"
    rows = [r for r in TABLE["base"] if r["name"] == key]
    if len(rows) > 1 and sido:
        rows = [r for r in rows if r["sido"] == sido] or rows
    amt = rows[0]["amount"]
    note = f"{key} {amt:,}원"
    for sp in TABLE["special"]:
        if sp["region"] == key and any(t == a or _stem(t) == a for t in toks[1:] for a in sp["areas"]):   # 특례 지역명은 줄이지 않고 비교("강동"→"강" 오인 방지)
            amt = sp["amount"]
            note = f"{key}({sp['note']}) {amt:,}원"
    return amt, note + " · 경기남부지회 기준"


def resolve_expenses(expenses, address):
    """[["여비", "auto"], ...] 의 auto를 금액으로 바꾼다."""
    msgs = []
    for e in expenses:
        if len(e) > 1 and e[1] == "auto":
            amt, msg = lookup(address)
            if amt is None:
                raise SystemExit(f"여비 자동 계산 불가 — {msg}")
            e[1] = amt
            msgs.append(msg)
    return msgs


if __name__ == "__main__":
    for a in sys.argv[1:]:
        print(a, "→", lookup(a))
