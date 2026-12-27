#!/usr/bin/env python3
"""Collect Naver Shopping candidates into the review queue; never auto-publish them."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, html, json, os, re, sys, time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote_plus, urlsplit
from urllib.request import Request, urlopen
ROOT=Path(__file__).resolve().parents[1]
PRODUCTS=ROOT/"data/products.json"; COVERAGE=ROOT/"data/coverage.json"; QUEUE=ROOT/"data/product_queue.json"
API="https://openapi.naver.com/v1/search/shop.json"; KST=dt.timezone(dt.timedelta(hours=9))
AGE={"10s":"10대","20s-early":"20대 초반","20s-late":"20대 후반","30s-early":"30대 초반","30s-late":"30대 후반","40s":"40대","50s":"50대","60s":"60대","70s+":"70대 이상"}
SEASON={"spring":"봄","summer":"여름","fall":"가을","winter":"겨울"}
OCC={"daily":"데일리 캐주얼","work":"출근 오피스 비즈니스","date":"데이트 소개팅","formal":"정장 하객 격식"}
KIND={"outer":"코트 재킷 자켓 패딩 아우터","top":"셔츠 니트 티셔츠 상의","bottom":"슬랙스 팬츠 바지 하의","shoes":"로퍼 더비 구두 스니커즈 신발"}
PATTERN={"outer":r"코트|패딩|점퍼|자켓|재킷|블레이저|가디건|트렌치|아우터","top":r"티셔츠|셔츠|니트|스웨터|맨투맨|후드|블라우스|폴로|상의","bottom":r"바지|슬랙스|데님|청바지|팬츠|스커트|치마|조거|쇼츠|반바지|하의","shoes":r"구두|로퍼|더비|스니커즈|운동화|부츠|샌들|신발"}
COLORS=("블랙","검정","화이트","흰색","아이보리","크림","그레이","회색","차콜","네이비","남색","블루","파랑","브라운","갈색","베이지","카키","그린","초록","레드","빨강","핑크","노랑","옐로")
SITES=((("무신사",),"무신사"),(("29cm",),"29CM"),(("ssf","삼성물산"),"SSF샵"),(("쿠팡",),"쿠팡"),(("에이블리",),"에이블리"),(("지그재그",),"지그재그"),(("테무","temu"),"테무"),(("알리익스프레스","aliexpress"),"알리익스프레스"))
TOTAL={"low":170000,"basic":270000,"solid":385000,"premium":560000}
WITH_OUTER={"outer":.40,"top":.20,"bottom":.20,"shoes":.20}; WITHOUT_OUTER={"top":.40,"bottom":.35,"shoes":.25}
def clean(v): return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]*>","",str(v or "")))).strip()
def is_https(v):
    try:
        p=urlsplit(str(v or "")); return p.scheme=="https" and bool(p.hostname) and p.username is None and p.password is None
    except ValueError: return False
def fits(price,kind,tier):
    targets=[TOTAL[tier]*WITH_OUTER[kind]]
    if kind in WITHOUT_OUTER: targets.append(TOTAL[tier]*WITHOUT_OUTER[kind])
    return any(price>=.35*t if tier=="premium" else price<=2.2*t for t in targets)
def make_query(c):
    return " ".join(x for x in (("남성" if c["gender"]=="M" else "여성"),"주니어" if c["age_group"]=="10s" else "",AGE.get(c["age_group"],""),SEASON.get(c["season"],""),OCC.get(c["occ"],""),KIND.get(c["kind"],"")) if x)
def site_for(mall):
    m=(mall or "").lower()
    for aliases,site in SITES:
        if any(a in m for a in aliases): return site
    return "네이버쇼핑"
def kind_ok(item,k):
    text=clean(item.get("title",""))+" "+" ".join(str(item.get("category"+str(i),"")) for i in range(1,5))
    return bool(re.search(PATTERN[k],text))
def gender_conflict(item,g):
    cats=" ".join(str(item.get("category"+str(i),"")) for i in range(1,5))
    return ("여성의류" in cats or "여성 신발" in cats) if g=="M" else ("남성의류" in cats or "남성 신발" in cats)
def fetch(q,n,cid,secret):
    url=API+"?"+urlencode({"query":q,"display":min(100,max(1,n)),"start":1,"sort":"sim","exclude":"used:rental:cbshop"})
    req=Request(url,headers={"X-Naver-Client-Id":cid,"X-Naver-Client-Secret":secret,"Accept":"application/json","User-Agent":"MAJORFIT-product-curation/1.0"})
    try:
        with urlopen(req,timeout=25) as res: return json.loads(res.read().decode("utf-8")).get("items",[])
    except HTTPError as e: raise RuntimeError(f"Naver API HTTP {e.code}: {e.read().decode('utf-8',errors='replace')[:400]}") from e
    except URLError as e: raise RuntimeError(f"Naver API network error: {e}") from e
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--max-targets",type=int,default=12); ap.add_argument("--per-query",type=int,default=30); ap.add_argument("--max-per-target",type=int,default=8); ap.add_argument("--dry-run",action="store_true"); a=ap.parse_args()
    cid=os.getenv("NAVER_CLIENT_ID","").strip(); secret=os.getenv("NAVER_CLIENT_SECRET","").strip()
    if not cid or not secret: print("GitHub Secrets NAVER_CLIENT_ID / NAVER_CLIENT_SECRET가 필요합니다.",file=sys.stderr); return 2
    pd=json.loads(PRODUCTS.read_text(encoding="utf-8")); products=pd.get("products",[])
    existing_urls={p.get("url") for p in products}; existing_ids={p.get("id") for p in products}
    qd=json.loads(QUEUE.read_text(encoding="utf-8")); queue=qd.setdefault("items",[])
    queued_urls={x.get("product",{}).get("url") for x in queue}
    queued_ids={str(x.get("api",{}).get("productId","")) for x in queue if x.get("api",{}).get("productId")}
    cov=json.loads(COVERAGE.read_text(encoding="utf-8")); targets=cov.get("priority_cells_top20",[])[:max(1,a.max_targets)]
    today=dt.datetime.now(KST).date().isoformat(); run=os.getenv("GITHUB_RUN_ID","manual")
    added=0; counts={"kind":0,"gender":0,"price":0,"url":0,"duplicate":0,"other":0}
    for target in targets:
        query=make_query(target); print("[검색]",query)
        try: items=fetch(query,a.per_query,cid,secret)
        except RuntimeError as e: print(e,file=sys.stderr); return 1
        per_target=0
        for rank,it in enumerate(items,1):
            title=clean(it.get("title")); link=str(it.get("link","")).strip(); img=str(it.get("image","")).strip()
            mall=str(it.get("mallName","")).strip(); typ=str(it.get("productType","")).strip(); api_id=str(it.get("productId","")).strip()
            try: price=int(str(it.get("lprice","0")).replace(",",""))
            except ValueError: price=0
            if not title or price<1000 or price>2000000 or not is_https(link) or not is_https(img): counts["url"]+=1; continue
            if typ and typ not in {"1","2","3"}: counts["other"]+=1; continue
            if not kind_ok(it,target["kind"]): counts["kind"]+=1; continue
            if gender_conflict(it,target["gender"]): counts["gender"]+=1; continue
            if not fits(price,target["kind"],target["budget_tier"]): counts["price"]+=1; continue
            stable=api_id or hashlib.sha256(link.encode()).hexdigest()[:10]
            candidate_id=("naver-"+stable) if api_id else ("p-"+stable)
            if link in existing_urls or link in queued_urls or candidate_id in existing_ids or api_id in queued_ids: counts["duplicate"]+=1; continue
            color=next((x for x in COLORS if x in title),"확인 필요")
            item={
              "id":f"queue-{today}-{len(queue)+1:04d}","created_at":today,"source_date":today,"status":"pending",
              "target_cell":{k:target[k] for k in ("gender","season","occ","age_group","kind","budget_tier")},
              "proposed_tags":{"note":"검색 대상 칸에서 나온 제안값입니다. 실제 시즌·상황·연령 적합성을 뜻하지 않으므로 확인 후 product.season/product.occ를 직접 확정하세요.",**{k:target[k] for k in ("gender","season","occ","age_group","kind","budget_tier")}},
              "product":{"brand":str(it.get("brand") or it.get("maker") or "브랜드 미상").strip(),"name":title,"price":price,"site":site_for(mall),"url":link,"color":color,"img":img,"occ":[],"season":[]},
              "api":{"provider":"Naver Shopping Search API","productId":api_id,"productType":typ,"mallName":mall,"categories":[it.get("category"+str(i),"") for i in range(1,5)],"search_rank":rank},
              "evidence":{"source_url":"https://search.shopping.naver.com/search/all?query="+quote_plus(query),"rank_note":f"네이버 쇼핑 검색 노출 {rank}번째 · 판매량 순위 근거 아님 · 판매처: {mall or '정보 없음'}","checked_by":f"majorfit-product-collector-{run}","checked_at":today},
              "verification":{"thumbnail_matched":False,"price_verified":False,"url_live":False},"product_id":"","reject_reason":""}
            queue.append(item); queued_urls.add(link)
            if api_id: queued_ids.add(api_id)
            per_target+=1; added+=1
            if per_target>=a.max_per_target: break
        time.sleep(.2)
    qd["updated_at"]=today
    qd["last_collection"]={"date":today,"provider":"Naver Shopping Search API","queries":len(targets),"candidates_added":added,"status":"pending_only","note":"수집 결과는 후보 큐에만 저장됩니다. 실제 상품 페이지·가격·썸네일·분류를 사람이 확인하기 전에는 products.json에 반영되지 않습니다."}
    print(json.dumps({"queries":len(targets),"candidates_added":added,"rejected":counts},ensure_ascii=False,indent=2))
    if not a.dry_run: QUEUE.write_text(json.dumps(qd,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return 0
if __name__=="__main__": raise SystemExit(main())
