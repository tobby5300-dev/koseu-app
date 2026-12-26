#!/usr/bin/env python3
"""Daily trend update placeholder with honest failure handling.
No official shopping-mall data integration credentials are configured, so this
script does NOT scrape shopping malls. It records attempt status only.
Exit code 0 when status file is written; status success remains False until an
official integration is configured and verified.
"""
import json, pathlib, datetime
root = pathlib.Path(__file__).resolve().parents[1]
status_path = root / "data" / "update-status.json"
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat()
status = {
    "last_attempt_kst": now,
    "last_success_kst": None,
    "success": False,
    "reason": "공식 쇼핑몰 데이터 연동 자격이 확인되지 않아 자동 상품 갱신을 수행하지 않았습니다.",
    "integrations": {"temu": "미연동", "aliexpress": "미연동", "naver": "미연동", "coupang": "미연동", "musinsa": "미연동"},
}
status_path.parent.mkdir(parents=True, exist_ok=True)
status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(status, ensure_ascii=False))
