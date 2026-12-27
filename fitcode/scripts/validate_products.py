#!/usr/bin/env python3
"""메이저핏 MAJORFIT — data/products.json 자동 검증 스크립트

사용법:
    python3 fitcode/scripts/validate_products.py
    python3 fitcode/scripts/validate_products.py path/to/products.json
    python3 fitcode/scripts/validate_products.py --quiet      # 요약만 출력

검사 항목 (오류가 하나라도 있으면 종료 코드 1):
  1. 필수 필드 존재: id, kind, gender, brand, name, price, site, url, color, occ, img, season
  2. 중복 ID / 중복 URL (이름·브랜드가 같아도 URL이 다르면 오류 아님 — 경고만)
  3. 가격 형식: 정수(불리언 아님), 1,000원 이상 2,000,000원 이하
  4. 허용값: kind(outer|top|bottom|shoes), gender(M|F),
             occ(daily|work|date|formal), season(spring|summer|fall|winter) — 비어 있으면 오류
  5. URL 형식: https:// 로 시작하는 절대 주소(공백 없음)
  6. 썸네일(img): https:// 절대 주소 또는 data:image/... 내장 이미지여야 존재로 인정
  7. 느슨한 검사(경고): 알려지지 않은 판매처(site), data:image가 아닌 http:// 이미지,
     호스트가 비어 있는 URL, 선택 필드(priceNote·ageBest·rankNote) 타입 불일치

검증 기준(정직성): 상품명·가격·URL은 실제 상품 페이지에서 확인한 값만 넣는다.
이 스크립트는 형식과 중복을 자동으로 막을 뿐, 썸네일과 상품이 실제로 같은지는
사람이 눈으로 확인해야 한다(data/product_queue.json의 thumbnail_matched 항목).
"""
from __future__ import annotations

import argparse
import base64
import binascii
import collections
import json
import re
import sys
from urllib.parse import urlsplit
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # .../fitcode
DEFAULT_FILE = ROOT / "data" / "products.json"

KINDS = ("outer", "top", "bottom", "shoes")
KIND_KO = {"outer": "아우터", "top": "상의", "bottom": "하의", "shoes": "신발"}
GENDERS = ("M", "F")
GENDER_KO = {"M": "남성", "F": "여성"}
OCCASIONS = ("daily", "work", "date", "formal")
SEASONS = ("spring", "summer", "fall", "winter")
KNOWN_SITES = ("무신사", "29CM", "SSF샵", "테무", "쿠팡", "네이버쇼핑", "알리익스프레스", "에이블리", "지그재그")
AGE_BEST_VALUES = (10, 20, 30, 40, 50)

PRICE_MIN = 1_000
PRICE_MAX = 2_000_000

ID_RE = re.compile(r"^(?:[a-z0-9]+-[A-Za-z0-9]+|p-[0-9a-f]{10})$")
URL_RE = re.compile(r"^https://[^\s/?#]+(?:[/?#][^\s]*)?$")

def valid_https_url(value: str) -> bool:
    """HTTPS 절대 URL인지 확인하고 사용자 정보·공백·잘못된 호스트를 거부한다."""
    if not isinstance(value, str) or not value or any(ch.isspace() for ch in value):
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme.lower() == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and bool(URL_RE.match(value))
        )
    except ValueError:
        return False


def valid_data_image(value: str) -> bool:
    """내장 이미지의 MIME/기본64 인코딩을 실제로 확인한다."""
    if not isinstance(value, str) or len(value) < 200:
        return False
    if value.startswith("data:image/svg+xml"):
        return bool(DATA_IMG_RE.match(value))
    match = re.match(r"^data:image/(?:jpeg|png|webp|gif);base64,([A-Za-z0-9+/=]+)$", value)
    if not match:
        return False
    try:
        base64.b64decode(match.group(1), validate=True)
        return True
    except (binascii.Error, ValueError):
        return False
DATA_IMG_RE = re.compile(r"^data:image/[a-z0-9.+-]+;?[^,]*;base64,[A-Za-z0-9+/=\s]+$|^data:image/svg\+xml[;,].+$")

REQUIRED_STR = ("id", "kind", "gender", "brand", "name", "site", "url", "color", "img")


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def load_products(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data, None
    if isinstance(data, dict) and isinstance(data.get("products"), list):
        return data["products"], data
    raise SystemExit(f"[오류] {path} 형식이 올바르지 않습니다. 배열 또는 {{\"products\": [...]}} 이어야 합니다.")


def validate(path: Path):
    errors: list[str] = []
    warnings: list[str] = []
    products, envelope = load_products(path)

    if not products:
        errors.append("상품 목록이 비어 있습니다.")

    seen_id: dict[str, int] = {}
    seen_url: dict[str, int] = {}
    seen_name_brand: dict[tuple[str, str], int] = {}

    for idx, p in enumerate(products):
        where = f"[{idx}] id={p.get('id', '?') if isinstance(p, dict) else '?'}"
        if not isinstance(p, dict):
            errors.append(f"[{idx}] 상품이 객체가 아닙니다.")
            continue

        # 1) 필수 필드
        for key in REQUIRED_STR:
            v = p.get(key)
            if not isinstance(v, str) or not v.strip():
                errors.append(f"{where}: 필수 필드 '{key}'가 비어 있거나 문자열이 아닙니다.")
        for key in ("occ", "season"):
            v = p.get(key)
            if not isinstance(v, list) or not v:
                errors.append(f"{where}: 필수 필드 '{key}'는 비어 있지 않은 배열이어야 합니다.")
        if "price" not in p:
            errors.append(f"{where}: 필수 필드 'price'가 없습니다.")

        # 2) 허용값
        if p.get("kind") not in KINDS:
            errors.append(f"{where}: kind '{p.get('kind')}' 는 허용값 {KINDS} 밖입니다.")
        if p.get("gender") not in GENDERS:
            errors.append(f"{where}: gender '{p.get('gender')}' 는 허용값 {GENDERS} 밖입니다.")

        occ = p.get("occ")
        if isinstance(occ, list):
            bad = [o for o in occ if o not in OCCASIONS]
            if bad:
                errors.append(f"{where}: occ {bad} 는 허용값 {OCCASIONS} 밖입니다.")
            if len(set(map(str, occ))) != len(occ):
                errors.append(f"{where}: occ 에 중복 값이 있습니다: {occ}")
            if not all(isinstance(o, str) for o in occ):
                errors.append(f"{where}: occ 값은 문자열이어야 합니다.")

        season = p.get("season")
        if isinstance(season, list):
            bad = [s for s in season if s not in SEASONS]
            if bad:
                errors.append(f"{where}: season {bad} 는 허용값 {SEASONS} 밖입니다.")
            if len(set(map(str, season))) != len(season):
                errors.append(f"{where}: season 에 중복 값이 있습니다: {season}")
            if not all(isinstance(s, str) for s in season):
                errors.append(f"{where}: season 값은 문자열이어야 합니다.")

        # 3) 가격
        price = p.get("price")
        if not is_int(price):
            errors.append(f"{where}: price '{price!r}' 는 정수가 아닙니다.")
        elif not (PRICE_MIN <= price <= PRICE_MAX):
            errors.append(f"{where}: price {price:,} 는 허용 범위({PRICE_MIN:,}~{PRICE_MAX:,}원) 밖입니다.")

        # 4) ID 형식 + 중복
        pid = p.get("id")
        if isinstance(pid, str) and pid.strip():
            if not ID_RE.match(pid):
                errors.append(f"{where}: id '{pid}' 형식이 올바르지 않습니다(예: musinsa-1234567, 29cm-1234567, p-0123456789).")
            if pid in seen_id:
                errors.append(f"{where}: id 중복 — [{seen_id[pid]}] 와 같습니다.")
            else:
                seen_id[pid] = idx

        # 5) URL
        url = p.get("url")
        if isinstance(url, str) and url.strip():
            if not valid_https_url(url):
                errors.append(f"{where}: url 은 사용자 정보가 없고 호스트가 유효한 HTTPS 절대 주소여야 합니다: {url[:80]}")
            if url in seen_url:
                errors.append(f"{where}: url 중복 — [{seen_url[url]}] 와 같습니다.")
            else:
                seen_url[url] = idx

        # 6) 썸네일
        img = p.get("img")
        if isinstance(img, str) and img.strip():
            if img.startswith("data:image/"):
                if not valid_data_image(img):
                    errors.append(f"{where}: data:image 썸네일 MIME 또는 base64 데이터가 올바르지 않습니다(길이 {len(img)}).")
            elif img.startswith("https://"):
                if not valid_https_url(img):
                    errors.append(f"{where}: 썸네일은 사용자 정보가 없고 호스트가 유효한 HTTPS 절대 주소여야 합니다: {img[:80]}")
            elif img.startswith("http://"):
                warnings.append(f"{where}: 썸네일이 http:// 입니다(https 권장): {img[:80]}")
            else:
                errors.append(f"{where}: 썸네일이 https:// 주소도 data:image도 아닙니다: {img[:80]}")

        # 7) 느슨한 검사
        site = p.get("site")
        if isinstance(site, str) and site.strip() and site not in KNOWN_SITES:
            warnings.append(f"{where}: 알려지지 않은 판매처 site='{site}' (새 판매처라면 스크립트 KNOWN_SITES에 추가하세요).")
        if "priceNote" in p and not isinstance(p["priceNote"], str):
            errors.append(f"{where}: priceNote 는 문자열이어야 합니다.")
        if "rankNote" in p and not isinstance(p["rankNote"], str):
            errors.append(f"{where}: rankNote 는 문자열이어야 합니다.")
        if "ageBest" in p:
            ab = p["ageBest"]
            if not isinstance(ab, list) or any(not is_int(v) or v not in AGE_BEST_VALUES for v in ab):
                errors.append(f"{where}: ageBest 는 {AGE_BEST_VALUES} 값의 배열이어야 합니다: {ab!r}")

        nb = (str(p.get("brand", "")).strip(), str(p.get("name", "")).strip())
        if nb[0] or nb[1]:
            if nb in seen_name_brand:
                warnings.append(f"{where}: 브랜드+상품명이 [{seen_name_brand[nb]}] 와 같습니다(URL이 다르면 다른 옵션·색상 상품일 수 있음): {nb[0]} {nb[1]}")
            else:
                seen_name_brand[nb] = idx

    # 8) 봉투(envelope) 메타 검사
    if envelope is not None:
        if "count" in envelope and envelope["count"] != len(products):
            errors.append(f"메타 count({envelope['count']})가 실제 상품 수({len(products)})와 다릅니다.")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(envelope.get("updated_at", ""))):
            errors.append("메타 updated_at 이 YYYY-MM-DD 형식이 아닙니다.")
        if not envelope.get("derived_fields"):
            warnings.append("메타에 derived_fields(파생 필드 설명)가 없습니다.")

    return products, envelope, errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description="메이저핏 data/products.json 검증")
    ap.add_argument("file", nargs="?", default=str(DEFAULT_FILE), help="products.json 경로 (기본: fitcode/data/products.json)")
    ap.add_argument("--quiet", action="store_true", help="요약만 출력")
    args = ap.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"[오류] 파일이 없습니다: {path}")
        return 1

    try:
        products, envelope, errors, warnings = validate(path)
    except json.JSONDecodeError as e:
        print(f"[오류] JSON 파싱 실패: {e}")
        return 1

    print(f"검증 대상: {path}")
    print(f"상품 수: {len(products)}")
    if envelope:
        print(f"메타: schema {envelope.get('schema_version', '-')} · updated_at {envelope.get('updated_at', '-')} · checked_at {envelope.get('checked_at', '-')}")
    try:
        rel = path.resolve().relative_to(ROOT)
        print(f"파일 크기: {path.stat().st_size:,} bytes")
    except ValueError:
        pass

    if not args.quiet and products:
        print("성별:", " · ".join(f"{GENDER_KO.get(g, g)} {n}개" for g, n in sorted(collections.Counter(p.get("gender") for p in products).items())))
        print("카테고리:", " · ".join(f"{KIND_KO.get(k, k)} {n}개" for k, n in sorted(collections.Counter(p.get("kind") for p in products).items(), key=lambda kv: KINDS.index(kv[0]) if kv[0] in KINDS else 9)))
        print("판매처:", " · ".join(f"{s} {n}개" for s, n in collections.Counter(p.get("site") for p in products).most_common()))
        prices = [p.get("price") for p in products if is_int(p.get("price"))]
        if prices:
            print("가격 최저/최고:", f"{min(prices):,}원 / {max(prices):,}원")
        else:
            print("가격 최저/최고: (유효한 정수 가격 없음)")

    for w in warnings:
        print("WARN  " + w)
    for e in errors:
        print("ERROR " + e)

    print(f"결과: 오류 {len(errors)}개 · 경고 {len(warnings)}개 — {'통과' if not errors else '실패'}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
