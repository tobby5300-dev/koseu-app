#!/usr/bin/env python3
"""메이저핏 MAJORFIT — 상품 칸(coverage) 커버리지 분석 + 1,440개 목표 로드맵

사용법:
    python3 fitcode/scripts/coverage_report.py
    python3 fitcode/scripts/coverage_report.py --products path/to/products.json \
        --json path/to/coverage.json --md path/to/coverage-report.md
    python3 fitcode/scripts/coverage_report.py --no-write     # 결과를 stdout으로만 확인

기본 실행 시 아래 두 파일을 갱신한다.
    fitcode/data/coverage.json
    fitcode/docs/coverage-report.md

칸 정의 (전부 6차원 교차)
    성별 2 × 계절 4 × 상황 4 × 나이대 9 × 카테고리 4 × 예산 구간 4 = 4,608칸

  · 계절   : products.json의 season 태그(상품명 키워드 기반 추정값). 상품이 해당 계절에
             포함되면 그 계절 칸에 1개로 센다.
  · 상황   : products.json의 occ(daily·work·date·formal)에 포함되면 1개.
  · 나이대 : index.html의 segmentTagsForProduct()와 같은 규칙으로 상품명에서 계산한
             ageBands(5세 구간 시작값)가 나이대의 5세 구간과 겹치면 1개.
  · 카테고리: products.json의 kind(outer·top·bottom·shoes).
  · 예산   : 앱 allocateBudget()의 배분 비율(아우터 포함 40/20/20/20, 여름 아우터 없음
             40/35/25)로 나눈 아이템별 목표액 기준.
             low(총 17만)·basic(27만)·solid(38.5만)는 가격 ≤ 2.2×목표액이면 그 구간 사용 가능,
             premium(총 56만, 상한 없음)은 가격 ≥ 0.35×목표액이면 사용 가능.
             (앱 budgetScore()가 크게 감점하는 비율 경계 0.35 / 2.2를 그대로 사용)

칸 상태
    empty  = 0개 (빈칸)
    weak   = 1~2개 (취약칸)
    ok     = 3~4개
    strong = 5개 이상

정직성: 이 리포트의 계절·나이대·예산 적합도는 상품명과 앱 규칙에서 계산한 추정 태그다.
실제 판매량이나 구간 베스트셀러를 뜻하지 않으며, 상품을 products.json에 넣을 때의
검증 기준(썸네일 일치·실가격 확인·URL 생존)은 낮추지 않는다.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import itertools
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # .../fitcode
DEFAULT_PRODUCTS = ROOT / "data" / "products.json"
DEFAULT_JSON = ROOT / "data" / "coverage.json"
DEFAULT_MD = ROOT / "docs" / "coverage-report.md"

KST = dt.timezone(dt.timedelta(hours=9))

GENDERS = [("M", "남성"), ("F", "여성")]
SEASONS = [("spring", "봄"), ("summer", "여름"), ("fall", "가을"), ("winter", "겨울")]
OCCASIONS = [("daily", "데일리"), ("work", "오피스"), ("date", "데이트"), ("formal", "포멀")]
AGE_GROUPS = [
    ("10s", "10대", 10, 19),
    ("20s-early", "20대 초반(20~24)", 20, 24),
    ("20s-late", "20대 후반(25~29)", 25, 29),
    ("30s-early", "30대 초반(30~34)", 30, 34),
    ("30s-late", "30대 후반(35~39)", 35, 39),
    ("40s", "40대", 40, 49),
    ("50s", "50대", 50, 59),
    ("60s", "60대", 60, 69),
    ("70s+", "70대 이상", 70, 99),
]
KINDS = [("outer", "아우터"), ("top", "상의"), ("bottom", "하의"), ("shoes", "신발")]
TIERS = [("low", "에센셜(22만 이하)"), ("basic", "시그니처(22~32만)"), ("solid", "프리미엄(32~45만)"), ("premium", "럭셔리(45만 이상)")]

TIER_TOTAL = {"low": 170_000, "basic": 270_000, "solid": 385_000, "premium": 560_000}
SHARE_WITH_OUTER = {"outer": 0.40, "top": 0.20, "bottom": 0.20, "shoes": 0.20}
SHARE_NO_OUTER = {"top": 0.40, "bottom": 0.35, "shoes": 0.25}

STATUS_KO = {"empty": "빈칸(0개)", "weak": "취약칸(1~2개)", "ok": "보통(3~4개)", "strong": "충분(5개 이상)"}

GOAL = 1440  # 1,440개 목표 (인수인계 8-1: 핵심 칸 1,152 + 예산 구간 확장, 상품 1개가 여러 칸 공유)

# 우선순위 가중치 (인수인계 8-3: 50대 여성·키 극단·저예산·신발부터 채우라는 지침 반영)
AGE_WEIGHT = {"10s": 0.6, "20s-early": 1.0, "20s-late": 1.0, "30s-early": 1.0, "30s-late": 1.0, "40s": 0.95, "50s": 1.1, "60s": 0.75, "70s+": 0.45}
KIND_WEIGHT = {"outer": 1.05, "top": 1.0, "bottom": 1.0, "shoes": 1.15}
OCC_WEIGHT = {"daily": 1.0, "work": 0.95, "date": 0.95, "formal": 0.85}
SEASON_WEIGHT = {"winter": 1.15, "fall": 1.0, "spring": 0.9, "summer": 0.95}
TIER_WEIGHT = {"low": 1.15, "basic": 1.0, "solid": 0.95, "premium": 0.9}
STATUS_WEIGHT = {"empty": 2.0, "weak": 1.0}

GENDER_KO = dict(GENDERS)
SEASON_KO = dict(SEASONS)
OCC_KO = dict(OCCASIONS)
AGE_KO = {g[0]: g[1] for g in AGE_GROUPS}
KIND_KO = dict(KINDS)
TIER_KO = dict(TIERS)


# ───────────────────────── index.html의 구간 태그 규칙(파이썬 이식) ─────────────────────────
def _segment_start(value: int, mn: int, mx: int) -> int:
    v = max(mn, min(mx, value))
    return min(mx - 4, (v - mn) // 5 * 5 + mn)


def _band_starts(lo: int, hi: int, mn: int = 0, mx: int = 99) -> list[int]:
    out = []
    v = _segment_start(lo, mn, mx)
    end = _segment_start(hi, mn, mx)
    while v <= end:
        out.append(v)
        v += 5
    return out


def _union(*lists) -> list[int]:
    s = set()
    for l in lists:
        s.update(l)
    return sorted(s)


def age_bands_for(name: str) -> list[int]:
    """index.html segmentTagsForProduct()의 ageBands 규칙과 동일."""
    n = name or ""
    youth = re.search(r"크롭|후드|스웨트|스니커즈|데님|로고|미니 스커트|카고|조거", n)
    formal = re.search(r"블레이저|터틀넥|첼시|더비|캐시미어|블라우스|발마칸", n)
    senior = re.search(r"밴딩|가디건|로퍼|코트|슬랙스|터틀넥|모크넥", n)
    ab: list[int] = []
    if re.search(r"후드|스웨트|스니커즈|가디건|밴딩|데님|카고|티셔츠|조거", n):
        ab = _union(ab, _band_starts(0, 14))
    if youth:
        ab = _union(ab, _band_starts(10, 34))
    if formal:
        ab = _union(ab, _band_starts(30, 74))
    if not youth and re.search(r"코트|니트|슬랙스|셔츠|가디건", n):
        ab = _union(ab, _band_starts(25, 74))
    if senior and not youth:
        ab = _union(ab, _band_starts(65, 99))
    if not ab:
        ab = _band_starts(20, 64)
    return ab


def age_groups_for(ab: list[int]) -> list[str]:
    out = []
    for key, _label, lo, hi in AGE_GROUPS:
        starts = set(range(lo - lo % 5, hi + 1, 5))
        if any(b in starts for b in ab):
            out.append(key)
    return out


def tier_fits(price: int, kind: str, tier: str) -> bool:
    total = TIER_TOTAL[tier]
    targets = [total * SHARE_WITH_OUTER[kind]]
    if kind in SHARE_NO_OUTER:
        targets.append(total * SHARE_NO_OUTER[kind])
    for target in targets:
        if tier == "premium":
            if price >= 0.35 * target:  # 상한 없음(럭셔리)
                return True
        elif price <= 2.2 * target:
            return True
    return False


def product_cells(p: dict) -> list[tuple]:
    """상품 1개가 채우는 칸 목록."""
    ab = age_bands_for(p.get("name", ""))
    ages = age_groups_for(ab)
    seasons = [s for s in p.get("season", []) if s in SEASON_KO]
    occs = [o for o in p.get("occ", []) if o in OCC_KO]
    kind = p.get("kind")
    tiers = [t for t, _ in TIERS if kind in KIND_KO and tier_fits(int(p.get("price", 0)), kind, t)]
    out = []
    for a, se, o, t in itertools.product(ages, seasons, occs, tiers):
        out.append((p.get("gender"), se, o, a, kind, t))
    return out


def status_of(count: int) -> str:
    if count <= 0:
        return "empty"
    if count <= 2:
        return "weak"
    if count <= 4:
        return "ok"
    return "strong"


def cell_key(c: tuple) -> str:
    return "|".join(c)


def urgency(cell: tuple) -> float:
    g, se, o, a, k, t = cell
    return (AGE_WEIGHT[a] * KIND_WEIGHT[k] * OCC_WEIGHT[o] * SEASON_WEIGHT[se] * TIER_WEIGHT[t])


def build_coverage(products: list[dict], today: dt.date):
    cells: collections.Counter = collections.Counter()
    per_product_hits = {}
    for p in products:
        cs = product_cells(p)
        per_product_hits[p.get("id")] = len(cs)
        for c in cs:
            cells[c] += 1

    all_cells = list(itertools.product(
        [g for g, _ in GENDERS],
        [s for s, _ in SEASONS],
        [o for o, _ in OCCASIONS],
        [a[0] for a in AGE_GROUPS],
        [k for k, _ in KINDS],
        [t for t, _ in TIERS],
    ))

    status_counts = collections.Counter()
    records = []
    for c in all_cells:
        n = cells.get(c, 0)
        st = status_of(n)
        status_counts[st] += 1
        records.append({"cell": c, "count": n, "status": st})

    total = len(all_cells)
    covered = total - status_counts["empty"]

    # 차원별 집계
    def rollup(index: int, values: list[tuple[str, str]]):
        out = {}
        for v, label in values:
            sub = [r for r in records if r["cell"][index] == v]
            sc = collections.Counter(r["status"] for r in sub)
            out[v] = {
                "label": label,
                "cells": len(sub),
                "empty": sc["empty"],
                "weak": sc["weak"],
                "ok": sc["ok"],
                "strong": sc["strong"],
                "coverage_rate": round((len(sub) - sc["empty"]) / len(sub), 4) if sub else 0,
                "empty_rate": round(sc["empty"] / len(sub), 4) if sub else 0,
            }
        return out

    by_dimension = {
        "gender": rollup(0, GENDERS),
        "season": rollup(1, SEASONS),
        "occasion": rollup(2, OCCASIONS),
        "age_group": rollup(3, [(a[0], a[1]) for a in AGE_GROUPS]),
        "kind": rollup(4, KINDS),
        "budget_tier": rollup(5, TIERS),
    }

    # 상품 수 분포 요약(칸당 상품 수)
    counts = [r["count"] for r in records]
    counts_sorted = sorted(counts)
    median = counts_sorted[len(counts_sorted) // 2]

    # 우선순위 Top 20 (빈칸 = 2배 가중, 취약칸 = 1배)
    cand = []
    for r in records:
        if r["status"] not in ("empty", "weak"):
            continue
        c = r["cell"]
        u = urgency(c) * STATUS_WEIGHT[r["status"]]
        cand.append((u, r))
    cand.sort(key=lambda x: (-x[0], x[1]["count"], cell_key(x[1]["cell"])))
    top20 = []
    for rank, (u, r) in enumerate(cand[:20], 1):
        g, se, o, a, k, t = r["cell"]
        top20.append({
            "rank": rank,
            "gender": g, "gender_ko": GENDER_KO[g],
            "season": se, "season_ko": SEASON_KO[se],
            "occ": o, "occ_ko": OCC_KO[o],
            "age_group": a, "age_group_ko": AGE_KO[a],
            "kind": k, "kind_ko": KIND_KO[k],
            "budget_tier": t, "budget_tier_ko": TIER_KO[t],
            "count": r["count"],
            "status": r["status"], "status_ko": STATUS_KO[r["status"]],
            "urgency": round(u, 3),
            "search_hint": f"{GENDER_KO[g]} {AGE_KO[a].split('(')[0].strip()} {SEASON_KO[se]} {OCC_KO[o]} {KIND_KO[k]}",
        })

    # 취약 그룹(성별 × 나이대 × 카테고리 × 상황) — 빈칸·취약칸이 몰린 유형
    # 우선순위 = 그 유형에 속한 빈칸·취약칸의 긴급도(urgency × 상태가중) 합계 (Top 20 칸과 같은 척도)
    groups = collections.defaultdict(lambda: {"cells": 0, "empty": 0, "weak": 0, "priority": 0.0})
    for r in records:
        g, se, o, a, k, t = r["cell"]
        key = (g, a, k, o)
        groups[key]["cells"] += 1
        if r["status"] == "empty":
            groups[key]["empty"] += 1
            groups[key]["priority"] += urgency(r["cell"]) * STATUS_WEIGHT["empty"]
        elif r["status"] == "weak":
            groups[key]["weak"] += 1
            groups[key]["priority"] += urgency(r["cell"]) * STATUS_WEIGHT["weak"]
    weak_groups = []
    for (g, a, k, o), v in groups.items():
        if v["empty"] + v["weak"] == 0:
            continue
        weak_groups.append({
            "gender": g, "gender_ko": GENDER_KO[g],
            "age_group": a, "age_group_ko": AGE_KO[a],
            "kind": k, "kind_ko": KIND_KO[k],
            "occ": o, "occ_ko": OCC_KO[o],
            "cells_in_group": v["cells"],
            "empty": v["empty"],
            "weak": v["weak"],
            "deficit_cells": v["empty"] + v["weak"],
            "priority": round(v["priority"], 3),
        })
    weak_groups.sort(key=lambda x: (-x["priority"], -x["deficit_cells"]))
    for i, w in enumerate(weak_groups[:20], 1):
        w["rank"] = i

    # 부족 유형 수 (빈칸이 하나라도 있는 성별×나이×카테고리×상황 그룹)
    deficit_groups = [w for w in weak_groups if w["empty"] > 0]

    # ── 1,440개 목표 도달 일정 ──
    count = len(products)
    remaining = max(0, GOAL - count)
    start = today + dt.timedelta(days=1)
    schedule = []
    for per_round in (40, 45, 50):
        rounds = math.ceil(remaining / per_round) if remaining else 0
        for per_day in (1, 2):
            days = math.ceil(rounds / per_day) if rounds else 0
            finish = start + dt.timedelta(days=max(0, days - 1)) if days else today
            schedule.append({
                "per_round": per_round,
                "rounds_needed": rounds,
                "rounds_per_day": per_day,
                "days_needed": days,
                "start_date": start.isoformat(),
                "finish_date": finish.isoformat(),
            })
    # 참고: 실제 최근 기록(round22~24, 2026-12-27: 58+50+39 = 147개 / 3라운드)
    recent_pace = {"date": "2026-12-27", "rounds": [58, 50, 39], "total": 147, "rounds_count": 3,
                   "avg_per_round": round(147 / 3, 1)}

    roadmap = {
        "goal": GOAL,
        "current": count,
        "remaining": remaining,
        "goal_basis": "인수인계 8-1: 성별 2 × 계절 4 × 상황 4 × 나이대 9 × 카테고리 4 = 1,152칸이 핵심 칸이고, 예산 구간(3~4단계)까지 나누면 칸이 3배가 된다. 상품 1개가 여러 칸을 공유하므로 1,152칸 전부를 1개씩 채우는 수보다 적을 수 있지만, 나이·계절·상황·예산이 갈리면 공유가 안 되는 칸이 많아 1,440개(≈1,152 × 1.25)를 목표선으로 둔다.",
        "min_viable_estimate": {
            "deficit_groups": len(deficit_groups),
            "note": "빈칸이 하나라도 있는 (성별×나이대×카테고리×상황) 유형 수. 유형마다 검증 상품 1~2개면 빈칸 대부분이 메워지는 것으로 추정(실제 반영 후 재측정 필요).",
            "estimated_products_to_fill_empty": len(deficit_groups) * 2,
        },
        "schedule": schedule,
        "recent_pace_reference": recent_pace,
        "verification_rule": "라운드당 40~50개는 모두 실제 상품 페이지에서 가격·썸네일·URL을 확인한 상품만 센다(썸네일 불일치·가격 미확인 상품 제외). 검증을 생략해 속도를 내지 않는다.",
    }

    # JSON용 칸 전체 목록(가벼운 키 문자열)
    all_cell_counts = {cell_key(r["cell"]): r["count"] for r in records}
    non_strong = [
        {"key": cell_key(r["cell"]), "gender": r["cell"][0], "season": r["cell"][1], "occ": r["cell"][2],
         "age_group": r["cell"][3], "kind": r["cell"][4], "budget_tier": r["cell"][5],
         "count": r["count"], "status": r["status"]}
        for r in records if r["status"] in ("empty", "weak")
    ]
    non_strong.sort(key=lambda x: (0 if x["status"] == "empty" else 1, cell_key((x["gender"], x["season"], x["occ"], x["age_group"], x["kind"], x["budget_tier"]))))

    data = {
        "generated_at": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "source": "data/products.json",
        "product_count": count,
        "methodology": {
            "cells": "성별 2 × 계절 4 × 상황 4 × 나이대 9 × 카테고리 4 × 예산 구간 4 = 4,608칸",
            "season": "products.json의 season 태그(상품명 키워드 기반 추정). 상품이 해당 계절 목록에 있으면 그 계절 칸에 포함.",
            "age_group": "index.html segmentTagsForProduct()와 같은 규칙으로 상품명에서 계산한 ageBands(5세 구간 시작값)가 나이대의 5세 구간과 겹치면 포함. 나이대: " + ", ".join(f"{a['label']}" for a in [{"label": g[1]} for g in AGE_GROUPS]),
            "budget_tier": "allocateBudget() 비율(아우터 포함 40/20/20/20, 여름 아우터 없음 40/35/25) × 구간 총액(low 17만·basic 27만·solid 38.5만·premium 56만). low/basic/solid는 가격 ≤ 2.2×목표액, premium은 가격 ≥ 0.35×목표액(상한 없음).",
            "status": {"empty": "0개(빈칸)", "weak": "1~2개(취약칸)", "ok": "3~4개", "strong": "5개 이상(충분)"},
            "urgency": "AGE_WEIGHT × KIND_WEIGHT × OCC_WEIGHT × SEASON_WEIGHT × TIER_WEIGHT × STATUS_WEIGHT(empty 2.0, weak 1.0). 50대·신발·겨울·저예산 가중.",
            "honesty": "계절·나이대·예산 적합도는 상품명과 앱 규칙으로 계산한 추정 태그이며, 실제 판매량·구간 베스트셀러를 뜻하지 않는다.",
        },
        "summary": {
            "total_cells": total,
            "covered_cells": covered,
            "empty": status_counts["empty"],
            "weak": status_counts["weak"],
            "ok": status_counts["ok"],
            "strong": status_counts["strong"],
            "coverage_rate": round(covered / total, 4),
            "strong_rate": round(status_counts["strong"] / total, 4),
            "avg_products_per_cell": round(sum(counts) / total, 2),
            "median_products_per_cell": median,
            "avg_cells_per_product": round(sum(per_product_hits.values()) / max(1, count), 1),
            "min_cells_per_product": min(per_product_hits.values()) if per_product_hits else 0,
        },
        "by_dimension": by_dimension,
        "priority_cells_top20": top20,
        "weak_groups_top20": weak_groups[:20],
        "non_strong_cells": non_strong,
        "all_cells": all_cell_counts,
        "roadmap_to_1440": roadmap,
    }
    return data


# ───────────────────────── Markdown 리포트 ─────────────────────────
def render_markdown(data: dict) -> str:
    s = data["summary"]
    L: list[str] = []
    L.append("# 메이저핏 MAJORFIT — 상품 칸(coverage) 커버리지 리포트")
    L.append("")
    L.append(f"- 생성: {data['generated_at']} · 원본: `{data['source']}` (실상품 **{data['product_count']}개**)")
    L.append("- 자동 생성 문서입니다. 다시 만들려면 `python3 fitcode/scripts/coverage_report.py`.")
    L.append("- 칸 정의: 성별 2 × 계절 4 × 상황 4 × 나이대 9 × 카테고리 4 × 예산 구간 4 = **4,608칸**")
    L.append("")
    L.append("## 1. 요약")
    L.append("")
    L.append("| 구분 | 칸 수 | 비율 |")
    L.append("| --- | ---: | ---: |")
    L.append(f"| 빈칸 (0개) | {s['empty']:,} | {s['empty']/s['total_cells']*100:.1f}% |")
    L.append(f"| 취약칸 (1~2개) | {s['weak']:,} | {s['weak']/s['total_cells']*100:.1f}% |")
    L.append(f"| 보통 (3~4개) | {s['ok']:,} | {s['ok']/s['total_cells']*100:.1f}% |")
    L.append(f"| 충분 (5개 이상) | {s['strong']:,} | {s['strong']/s['total_cells']*100:.1f}% |")
    L.append(f"| **합계** | **{s['total_cells']:,}** | 100% |")
    L.append("")
    L.append(f"- 채워진 칸(빈칸 아님): **{s['covered_cells']:,} / {s['total_cells']:,} ({s['coverage_rate']*100:.1f}%)** · 빈칸 {s['empty']:,}개")
    L.append(f"- 칸당 평균 상품 수 {s['avg_products_per_cell']}개(중앙값 {s['median_products_per_cell']}개) · 상품 1개가 평균 **{s['avg_cells_per_product']}칸**을 덮음(최소 {s['min_cells_per_product']}칸)")
    L.append("")
    L.append("## 2. 차원별 요약")
    L.append("")
    dims = [("성별", "gender"), ("계절", "season"), ("상황", "occasion"), ("나이대", "age_group"), ("카테고리", "kind"), ("예산 구간", "budget_tier")]
    for title, key in dims:
        L.append(f"### {title}")
        L.append("")
        L.append("| 값 | 전체 칸 | 빈칸 | 취약칸 | 보통 | 충분 | 빈칸 비율 |")
        L.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for v, row in data["by_dimension"][key].items():
            L.append(f"| {row['label']} | {row['cells']:,} | {row['empty']:,} | {row['weak']:,} | {row['ok']:,} | {row['strong']:,} | {row['empty_rate']*100:.1f}% |")
        L.append("")

    L.append("## 3. 가장 시급한 확충 우선순위 TOP 20 (빈칸·취약칸)")
    L.append("")
    L.append("가중치: 50대·신발·겨울·저예산일수록 높고, 빈칸은 취약칸의 2배. 같은 점수면 상품이 적은 칸이 먼저입니다.")
    L.append("")
    L.append("| 순위 | 성별 | 나이대 | 계절 | 상황 | 카테고리 | 예산 구간 | 현재 상품 수 | 상태 | 검색 힌트 |")
    L.append("| ---: | --- | --- | --- | --- | --- | --- | ---: | --- | --- |")
    for r in data["priority_cells_top20"]:
        L.append(f"| {r['rank']} | {r['gender_ko']} | {r['age_group_ko']} | {r['season_ko']} | {r['occ_ko']} | {r['kind_ko']} | {r['budget_tier_ko']} | {r['count']} | {r['status_ko']} | {r['search_hint']} |")
    L.append("")

    L.append("## 4. 취약 유형 TOP 20 (성별 × 나이대 × 카테고리 × 상황)")
    L.append("")
    L.append("같은 유형(계절·예산을 합쳐서 셈)에서 빈칸·취약칸이 몇 개인지 본 목록입니다. 한 상품을 넣으면 이 유형의 여러 칸이 한꺼번에 메워집니다.")
    L.append("")
    L.append("| 순위 | 성별 | 나이대 | 카테고리 | 상황 | 이 유형 전체 칸 | 빈칸 | 취약칸 | 결손 합계 |")
    L.append("| ---: | --- | --- | --- | --- | ---: | ---: | ---: | ---: |")
    for w in data["weak_groups_top20"]:
        L.append(f"| {w['rank']} | {w['gender_ko']} | {w['age_group_ko']} | {w['kind_ko']} | {w['occ_ko']} | {w['cells_in_group']} | {w['empty']} | {w['weak']} | {w['deficit_cells']} |")
    L.append("")

    rm = data["roadmap_to_1440"]
    L.append("## 5. 1,440개 목표 도달 일정")
    L.append("")
    L.append(f"- 목표: **{rm['goal']:,}개** · 현재 {rm['current']:,}개 · 남은 수량 **{rm['remaining']:,}개**")
    L.append(f"- 목표 근거: {rm['goal_basis']}")
    L.append(f"- 빈칸이 있는 유형 {rm['min_viable_estimate']['deficit_groups']}개 × 1~2개 ≈ **{rm['min_viable_estimate']['estimated_products_to_fill_empty']}개**면 빈칸 대부분이 메워질 추정(반영 후 재측정).")
    L.append(f"- 검증 원칙: {rm['verification_rule']}")
    L.append("")
    L.append("| 라운드당 추가 | 필요 라운드 | 하루 라운드 수 | 필요 일수 | 시작일 | 완료 예정일 |")
    L.append("| ---: | ---: | ---: | ---: | --- | --- |")
    for row in rm["schedule"]:
        L.append(f"| {row['per_round']}개 | {row['rounds_needed']}라운드 | {row['rounds_per_day']} | {row['days_needed']}일 | {row['start_date']} | {row['finish_date']} |")
    L.append("")
    rp = rm["recent_pace_reference"]
    L.append(f"- 참고 속도: {rp['date']} round22~24에서 {rp['rounds']} = {rp['total']}개(평균 {rp['avg_per_round']}개/라운드)를 하루에 추가한 기록이 있습니다.")
    L.append("")

    L.append("## 6. 확충 흐름 (조사 → 후보 큐 → 검증 → 반영)")
    L.append("")
    L.append("1. 매일 새벽 3시 트렌드·구간 조사에서 나온 후보를 `data/product_queue.json`에 `status: pending`으로 쌓는다.")
    L.append("2. 후보마다 `thumbnail_matched`(썸네일-상품 일치), `price_verified`(표시 가격 확인), `url_live`(URL 생존·상품 페이지 일치) 세 항목을 실제 페이지로 확인한다.")
    L.append("3. 세 항목이 모두 true인 후보만 `data/products.json`에 넣고 `status: verified`로 바꾼다. 실패는 `rejected` + 사유.")
    L.append("4. `python3 fitcode/scripts/validate_products.py` 통과 후 배포하고, 이 스크립트로 커버리지를 다시 잰다.")
    L.append("")
    L.append("## 7. 읽는 법과 한계")
    L.append("")
    L.append("- 계절 태그(`season`)와 나이대 구간(`ageBands`), 예산 구간 적합은 **상품명 키워드와 앱 규칙에서 계산한 추정**입니다. 실제 판매량·구간 베스트셀러가 아닙니다.")
    L.append("- 상품 1개가 여러 칸을 동시에 채우므로 칸당 상품 수가 큰 칸은 실제 추천에서 같은 상품이 반복될 수 있습니다.")
    L.append("- 빈칸이 적다고 좋은 추천이 보장되는 것은 아닙니다. 썸네일 불일치·품절·가격 오류가 없는지는 별도 검증(`validate_products.py` + 사람 눈 확인)이 필요합니다.")
    L.append("")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="메이저핏 상품 커버리지 리포트")
    ap.add_argument("--products", default=str(DEFAULT_PRODUCTS))
    ap.add_argument("--json", default=str(DEFAULT_JSON))
    ap.add_argument("--md", default=str(DEFAULT_MD))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--today", default=None, help="기준일 YYYY-MM-DD (기본: 오늘 KST)")
    args = ap.parse_args()

    pfile = Path(args.products)
    if not pfile.exists():
        print(f"[오류] 파일이 없습니다: {pfile}")
        return 1
    raw = json.loads(pfile.read_text(encoding="utf-8"))
    products = raw if isinstance(raw, list) else raw.get("products", [])
    if not isinstance(products, list) or not products:
        print("[오류] 상품 목록이 비어 있습니다.")
        return 1

    today = dt.date.fromisoformat(args.today) if args.today else dt.datetime.now(KST).date()
    data = build_coverage(products, today)
    s = data["summary"]

    print(f"상품 {data['product_count']}개 · 칸 {s['total_cells']:,}개")
    print(f"빈칸 {s['empty']:,} · 취약칸 {s['weak']:,} · 보통 {s['ok']:,} · 충분 {s['strong']:,} · 커버율 {s['coverage_rate']*100:.1f}%")
    print("차원별 빈칸:")
    for key in ("gender", "season", "occasion", "age_group", "kind", "budget_tier"):
        rows = data["by_dimension"][key]
        print("  " + key + ": " + " · ".join(f"{row['label']} {row['empty']}" for row in rows.values()))
    print("우선순위 TOP 10:")
    for r in data["priority_cells_top20"][:10]:
        print(f"  {r['rank']:>2}. {r['gender_ko']} {r['age_group_ko']} {r['season_ko']} {r['occ_ko']} {r['kind_ko']} {r['budget_tier_ko']} — {r['status_ko']} (현재 {r['count']}개)")
    rm = data["roadmap_to_1440"]
    print(f"1,440개 목표: 남은 {rm['remaining']}개 · " + " · ".join(f"{x['per_round']}개/라운드×{x['rounds_per_day']}/일 → {x['rounds_needed']}라운드 {x['days_needed']}일({x['finish_date']})" for x in rm["schedule"] if x["per_round"] == 45))

    if not args.no_write:
        jp = Path(args.json)
        mp = Path(args.md)
        jp.parent.mkdir(parents=True, exist_ok=True)
        mp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        mp.write_text(render_markdown(data), encoding="utf-8")
        print(f"저장: {jp} ({jp.stat().st_size:,} bytes)")
        print(f"저장: {mp} ({mp.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
