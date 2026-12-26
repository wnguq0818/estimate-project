#!/usr/bin/env python3
"""감정서·청구서·의뢰서를 한 번에 만든다.
    python3 build_all.py cases/<건>.json
- 감정서: output/<감정서번호>.pdf (build.py)
- 청구서: 데이터 파일 폴더/<감정서번호>_청구서.pdf (데이터에 "invoice"가 있을 때)
- 의뢰서: 데이터 파일 폴더/<감정서번호>_의뢰서.pdf (데이터에 "request"가 있을 때)
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

data = Path(sys.argv[1]).resolve()
d = json.loads(data.read_text(encoding="utf-8"))
run = lambda script: subprocess.run([sys.executable, str(HERE / script), str(data)], check=True, cwd=HERE)
run("build_land.py" if d.get("land") else "build.py")
for key, script, name in (("invoice", "build_invoice.py", "청구서"), ("request", "build_request.py", "의뢰서")):
    if d.get(key):
        run(script)
    else:
        print(f"[알림] 데이터에 \"{key}\" 항목이 없어 {name}는 만들지 않았습니다.")
