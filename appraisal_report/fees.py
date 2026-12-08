#!/usr/bin/env python3
"""감정평가 순 수수료 계산 (국토교통부 훈령 「감정평가법인등의 보수에 관한 기준」 기준요율, 사무소 확정 방식).

    python3 fees.py <감정평가액> [배율=1.0] [지분할증=없음]
      예) python3 fees.py 557000000          → 기준요율
          python3 fees.py 1430000000 0.8     → 하한(80%)
          python3 fees.py 357500000 1 1.3    → 지분 감정평가액 기준 × 1.3배

규칙
- 구간별 기본액 + (감정평가액 − 구간 하한) × 요율, 천원 미만 절사
- 하한·상한(0.8~1.2): 250,000 + (기준요율 수수료 − 250,000) × 배율, 천원 미만 절사.
  최저 수수료 250,000원에는 배율을 적용하지 않는다(5천만원 이하는 언제나 250,000원).
- 지분평가: 지분 감정평가액 기준 수수료 × 할증배율, 천원 미만 절사.
- 소계(순 수수료 + 여비 + 물건조사비 등)는 백원 단위 절사(= 천원 미만 절사), 부가세 10%.
"""
import math
import sys

MIN_FEE = 250_000
# (구간 하한, 기본액, 초과분 요율)
TIERS = [
    (1_000_000_000_000, 306_895_000, 1 / 10_000),
    (600_000_000_000, 226_895_000, 2 / 10_000),
    (300_000_000_000, 136_895_000, 3 / 10_000),
    (100_000_000_000, 56_895_000, 4 / 10_000),
    (50_000_000_000, 31_895_000, 5 / 10_000),
    (10_000_000_000, 7_895_000, 6 / 10_000),
    (5_000_000_000, 4_395_000, 7 / 10_000),
    (1_000_000_000, 1_195_000, 8 / 10_000),
    (500_000_000, 745_000, 9 / 10_000),
    (50_000_000, 250_000, 11 / 10_000),
]


def floor1000(x):
    return int(math.floor(round(x, 6) / 1000) * 1000)


def base_fee(value):
    """기준요율 수수료(절사 전)."""
    for lo, base, rate in TIERS:
        if value > lo:
            return base + (value - lo) * rate
    return MIN_FEE


def net_fee(value, multiplier=1.0, share_multiplier=None):
    """순 수수료. multiplier: 하한·상한 배율(0.8~1.2), share_multiplier: 지분평가 할증배율."""
    std = floor1000(base_fee(value))
    fee = std if multiplier == 1.0 else floor1000(MIN_FEE + (std - MIN_FEE) * multiplier)
    fee = max(fee, MIN_FEE)
    if share_multiplier:
        fee = floor1000(fee * share_multiplier)
    return fee


def resolve(fee):
    """데이터 파일의 fee 값: 숫자면 그대로, {"value": 감정평가액, "multiplier": 0.8~1.2, "share_multiplier": 1.3} 이면 계산."""
    if isinstance(fee, dict):
        return net_fee(fee["value"], fee.get("multiplier", 1.0), fee.get("share_multiplier"))
    return fee


if __name__ == "__main__":
    v = float(sys.argv[1])
    m = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    s = float(sys.argv[3]) if len(sys.argv) > 3 else None
    print(f"기준요율 {base_fee(v):,.0f} → 순 수수료 {net_fee(v, m, s):,}원")
