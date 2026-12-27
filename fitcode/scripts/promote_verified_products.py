#!/usr/bin/env python3
"""Promote only candidates whose three verification checks and tags are complete."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, sys, tempfile
from pathlib import Path
from validate_products import validate
ROOT=Path(__file__).resolve().parents[1]; PRODUCTS=ROOT/"data/products.json"; QUEUE=ROOT/"data/product_queue.json"
KST=dt.timezone(dt.timedelta(hours=9)); OCC={"daily","work","date","formal"}; SEASONS={"spring","summer","fall","winter"}; KINDS={"outer","top","bottom","shoes"}; GENDERS={"M","F"}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--dry-run",action="store_true"); a=ap.parse_args()
    data=json.loads(PRODUCTS.read_text(encoding="utf-8")); q=json.loads(QUEUE.read_text(encoding="utf-8")); products=data.get("products",[])
    urls={p.get("url") for p in products}; ids={p.get("id") for p in products}; added=[]; skipped=[]
    for item in q.get("items",[]):
        if item.get("status")!="verified": continue
        checks=item.get("verification",{})
        if not all(checks.get(k) is True for k in ("thumbnail_matched","price_verified","url_live")):
            skipped.append([item.get("id"),"검증 체크 3개 미완료"]); continue
        raw=item.get("product",{}); target=item.get("target_cell",{}); occ=raw.get("occ",[]); season=raw.get("season",[])
        if target.get("kind") not in KINDS or target.get("gender") not in GENDERS:
            skipped.append([item.get("id"),"성별/카테고리 확인 필요"]); continue
        if not isinstance(occ,list) or not occ or any(x not in OCC for x in occ):
            skipped.append([item.get("id"),"product.occ에 확인된 상황 태그 입력 필요"]); continue
        if not isinstance(season,list) or not season or any(x not in SEASONS for x in season):
            skipped.append([item.get("id"),"product.season에 확인된 계절 태그 입력 필요"]); continue
        color=str(raw.get("color","")).strip()
        if not color or color=="확인 필요":
            skipped.append([item.get("id"),"실제 색상 입력 필요"]); continue
        pid=str(item.get("product_id") or ""); apiid=str(item.get("api",{}).get("productId") or "")
        if not pid: pid=("naver-"+apiid) if apiid else ("p-"+hashlib.sha256(str(raw.get("url","")).encode()).hexdigest()[:10])
        if pid in ids or raw.get("url") in urls:
            skipped.append([item.get("id"),"이미 등록된 ID 또는 URL"]); continue
        p={"id":pid,"kind":target["kind"],"gender":target["gender"],"brand":str(raw.get("brand","")).strip(),"name":str(raw.get("name","")).strip(),
           "price":raw.get("price"),"site":str(raw.get("site","")).strip(),"url":str(raw.get("url","")).strip(),"color":color,"occ":occ,"season":season,
           "seasonBasis":"manual-verified","img":str(raw.get("img","")).strip(),"rankNote":str(item.get("evidence",{}).get("rank_note",""))}
        added.append(p); ids.add(pid); urls.add(p["url"]); item["product_id"]=pid
    if not added:
        print(json.dumps({"promoted":0,"skipped":skipped},ensure_ascii=False,indent=2)); return 0
    today=dt.datetime.now(KST).date().isoformat(); data["products"]=products+added; data["count"]=len(data["products"]); data["updated_at"]=today; data["checked_at"]=today
    data["source_note"]=str(data.get("source_note","")).rstrip()+f" 실제 상품 페이지를 수동 검증한 네이버 쇼핑 후보 {len(added)}개를 {today}에 추가."
    data.setdefault("derived_fields",{})["seasonBasis"]="manual-verified: 실제 상품 페이지를 확인한 계절 태그. 상품명 키워드 기반 season 추정과 구분."
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",suffix=".json",delete=False) as f: json.dump(data,f,ensure_ascii=False,indent=2); tmp=Path(f.name)
    try: _,_,errors,warnings=validate(tmp)
    finally: tmp.unlink(missing_ok=True)
    if errors:
        print("[중단] products.json 검증 실패",file=sys.stderr)
        for e in errors[:100]: print("ERROR "+e,file=sys.stderr)
        return 1
    print(json.dumps({"promoted":len(added),"new_count":len(data["products"]),"skipped":skipped,"warnings":warnings[:20]},ensure_ascii=False,indent=2))
    if not a.dry_run:
        PRODUCTS.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        QUEUE.write_text(json.dumps(q,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return 0
if __name__=="__main__": raise SystemExit(main())
