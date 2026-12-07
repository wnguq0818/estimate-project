# 감정평가사사무소 경율 — 감정평가서 생성기

데이터(JSON)를 채우고 실행하면 경율 양식의 감정평가서(HTML + A4 PDF)가 만들어집니다.

```bash
python3 build.py data/sample_commercial.json   # 집합상가(구분건물) 예시
python3 build.py data/sample_apartment.json    # 아파트(구분건물) 예시
# 결과: output/<감정서번호>.pdf
```
필요한 것: Python 3 + `jinja2`, Node + `playwright`(Chromium), 한글 글꼴(나눔스퀘어/나눔고딕).

## 구성
표지 → 감정평가표 → 감정평가명세표 → 산출근거 및 결정의견(Ⅰ 개요 · Ⅱ 대상 개황 · Ⅲ 감정평가방법의 적용 · Ⅳ 결정의견) → 감정평가요항표 → 광역/상세 위치도 → 사진첨부용지

## 자동 계산 항목
| 항목 | 계산 |
|---|---|
| 시점수정치 | `time.method`가 `"index"`면 기준시점 지수 ÷ 거래시점 지수(아파트 매매가격지수), 아니면 분기별 자본수익률을 일수 안분해 누적(상가) |
| 가치형성요인 비교치 | 격차율 곱 (소수 셋째 자리) |
| 비준단가 | 사례단가 × 사정보정 × 시점수정 × 지역요인(있을 때) × 개별요인 → `unit_round` 단위 반올림 |
| 시산가액 | 비준단가 × 전유면적 → `value_round` 미만 절사 |
| 수익가액 | PGI − 공실손실 → EGI − 영업경비 → NOI ÷ 환원율 (`income`이 `null`이면 수익환원법 생략, 생략 사유 문구 자동 삽입) |
| 감정평가액 한글 | 150,000,000 → 일억오천만원정 |

## 새 감정서를 만들 때
1. `data/` 의 예시 중 비슷한 유형을 복사해 `cases/` 폴더에 새 JSON을 만듭니다. `cases/`와 그 결과 PDF는 소유자 정보 등이 들어 있어 git에 올라가지 않습니다(.gitignore).
2. `report.received_date`(접수일, `YYYY-MM-DD`)와 `report.seq`(그날 접수 순번)를 넣으면 감정서번호가 `GY접수연도-접수월일-순번` 형식으로 자동으로 붙습니다. 예) 2025-09-18 첫 번째 접수 → `GY2025-0918-001`. 결과 파일 이름도 이 번호로 저장됩니다.
3. `office`의 감정평가사 이름·전화·팩스·주소를 실제 값으로 바꾸고, 서명·인장 이미지가 있으면 `signature_image`, `seal_image`에 경로를 넣습니다 (없으면 날인란이 비어 있음).
4. 위치도는 `maps.wide`, `maps.detail`, 사진은 `photos[].file`에 이미지 경로를 넣습니다 (`images/` 폴더 권장). `photos_per_page`는 2(세로 2장) 또는 4(2×2).
5. 아파트 형식 전용 항목: `units[].dong`, `units[].shared_area`(주거공용면적), `complex.facilities`(설비표), `sales_comparison.region_factor`(지역요인), `sales_comparison.factor_items`(개별요인 비교항목표).

## 청구서
감정서 데이터 파일에 `"invoice"` 항목(평가수수료, 실비, 절사 단위, 기납부 착수금, 입금계좌, 직인 이미지)을 넣고 실행합니다.
```bash
python3 build_invoice.py cases/<건>.json   # 데이터 파일과 같은 폴더에 <감정서번호>_청구서.pdf
```
항목 설명은 `build_invoice.py` 맨 위 주석에 있습니다.

## 의뢰서
감정서 데이터 파일에 `"request"` 항목(의뢰물건 종류, 사용목적, 소유자·의뢰인 주소, 착수금 등)을 넣고 실행합니다.
```bash
python3 build_request.py cases/<건>.json   # <감정서번호>_의뢰서.pdf
```
항목 설명은 `build_request.py` 맨 위 주석에 있습니다.

## 한 번에 만들기 (감정서 + 청구서 + 의뢰서)
```bash
python3 build_all.py cases/<건>.json
```
의뢰서의 의뢰인 서명·날인란은 비워 둡니다(의뢰인 본인이 직접 서명).

## 카카오 지도로 위치도 만들기
```bash
KAKAO_JS_KEY=... node tools/kakao_map.js "서울 구로구 신도림동 643" cases/images/<건> [상세레벨=3] [광역레벨=7]
```
- Kakao Developers 앱의 JavaScript 키 도메인에 `http://localhost`를 등록하고 카카오맵 사용을 켜야 합니다.
- 결과 `상세위치도.png`, `광역위치도.png`는 1000×1080(위치도 칸 비율)이고, 주소 좌표가 정중앙(500, 540)에 옵니다.
- 데이터 파일 `maps.markers`에 원 위치·반지름을 적으면 본건 원과 "본건" 표시가 들어갑니다. 아파트는 레벨 2(상세)·5(광역)가 적당합니다.

## 견적서
```bash
python3 build_estimate.py cases/estimates/<견적>.json   # <견적번호>_견적서.pdf
```
항목 설명은 `build_estimate.py` 맨 위 주석에 있습니다.

## 여비 (경기남부지회 기준)
견적서·청구서 데이터의 `expenses`에 `["여비", "auto"]`로 적으면 소재지(견적서는 `target`, 청구서는 `report.title`, 따로 쓰려면 `travel_address`)로 `data/travel_gyeonggi_south.json` 표를 찾아 금액을 넣습니다.
```bash
python3 travel.py "경기도 평택시 진위면 갈곶리 239-27"   # → 100,200원
```
제주·도서지역처럼 표에 금액이 없는 곳은 멈추고 사유를 알려 주므로 금액을 직접 넣습니다.
