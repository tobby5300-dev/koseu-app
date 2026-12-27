#!/usr/bin/env python3
"""Opt-in low-rate HTTP reachability audit for product and external image URLs.

This never scrapes page content or changes the catalogue. HTTP 403/429 are
reported as blocked/rate-limited, not dead. It does not verify prices, stock,
terms, or whether an image visually matches its product.
"""
from __future__ import annotations
import argparse, concurrent.futures, csv, json, threading, time, urllib.error, urllib.request
from concurrent.futures import FIRST_COMPLETED, wait
from collections import Counter, defaultdict, deque
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
FILES=[ROOT/"data/products.json",ROOT/"data/products-ably.json",ROOT/"data/products-temuali.json"]
LOCK=threading.Lock()
HOSTS={}
HOST_LAST_REQUEST={}
UA="MAJORFIT-Link-Audit/1.0 (+https://github.com/tobby5300-dev/koseu-app; low-rate quality check)"

def host_lock(url):
    host=(urlsplit(url).hostname or "").lower()
    with LOCK:
        if host not in HOSTS: HOSTS[host]=threading.Semaphore(1)
        return HOSTS[host]

def probe(url,timeout,retry_not_found=False):
    start=time.monotonic()
    headers={"User-Agent":UA,"Accept":"*/*"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers=headers,method="HEAD"),timeout=timeout) as r:
            return r.status,"HEAD",r.geturl(),time.monotonic()-start
    except urllib.error.HTTPError as e:
        if e.code not in (405,501) and not (retry_not_found and e.code in (404,410)): return e.code,"HEAD",e.geturl(),time.monotonic()-start
    except (urllib.error.URLError,TimeoutError,OSError) as e:
        return None,type(getattr(e,"reason",e)).__name__,url,time.monotonic()-start
    headers["Range"]="bytes=0-0"
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers=headers,method="GET"),timeout=timeout) as r:
            r.read(1)
            return r.status,"RANGE_GET",r.geturl(),time.monotonic()-start
    except urllib.error.HTTPError as e: return e.code,"RANGE_GET",e.geturl(),time.monotonic()-start
    except (urllib.error.URLError,TimeoutError,OSError) as e:
        return None,type(getattr(e,"reason",e)).__name__,url,time.monotonic()-start

def select_batch(items,limit,offset):
    """Select a bounded, non-wrapping batch; full audits may rotate their start."""
    if not items: return []
    start=offset % len(items)
    if not limit or limit>=len(items): return items[start:]+items[:start]
    return items[start:min(start+limit,len(items))]

def classify(code,method="HEAD"):
    # Some image CDNs reject even a one-byte Range GET with 501; that says
    # the probe method is unsupported, not that the image itself is dead.
    if code == 501 and method == "RANGE_GET": return "inconclusive"
    if code is None: return "network_error"
    if 200<=code<400: return "reachable"
    if code in (401,403,407,429): return "blocked_or_rate_limited"
    if code in (404,410): return "not_found"
    if code>=500: return "server_error"
    return "http_error"

def expand_product_triage(rows):
    """Expand URL-level results to product-level references without editing catalogues."""
    expanded=[]
    for row in rows:
        for ref in row.get("references",[]):
            expanded.append({
                "catalogue":ref.get("catalogue",""),
                "product_id":ref.get("id",""),
                "seller":ref.get("site",""),
                "product_name":ref.get("name",""),
                "field":row.get("field",""),
                "url":row.get("url",""),
                "http_status":row.get("status"),
                "classification":row.get("classification",""),
                "method":row.get("method",""),
                "final_url":row.get("final_url",""),
            })
    return expanded

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--timeout",type=float,default=8)
    ap.add_argument("--workers",type=int,default=10)
    ap.add_argument("--limit",type=int,default=0,help="0 checks all unique product and external image URLs")
    ap.add_argument("--offset",type=int,default=0,help="rotating start offset for scheduled batches")
    ap.add_argument("--host-delay",type=float,default=1.0,help="minimum seconds between requests to the same host")
    ap.add_argument("--output",type=Path,default=Path("url-audit-report"))
    a=ap.parse_args()
    if not 1<=a.workers<=20 or not 2<=a.timeout<=30 or not 0.2<=a.host_delay<=10 or a.limit<0 or a.offset<0: ap.error("workers 1..20, timeout 2..30, host-delay 0.2..10 and non-negative limit/offset required")
    unique={}
    for file in FILES:
        data=json.loads(file.read_text(encoding="utf-8")); products=data.get("products",[]) if isinstance(data,dict) else data
        for p in products:
            if not isinstance(p,dict): continue
            for field in ("url","img"):
                u=p.get(field,"")
                if isinstance(u,str) and u.startswith("https://"):
                    unique.setdefault((field,u),[]).append({"catalogue":file.name,"id":p.get("id",""),"site":p.get("site",""),"name":p.get("name","")})
    all_items=list(unique.items())
    items=select_batch(all_items,a.limit,a.offset)
    def one(item,host):
        (field,url),refs=item
        wait_seconds=a.host_delay-(time.monotonic()-HOST_LAST_REQUEST.get(host,0))
        if wait_seconds>0: time.sleep(wait_seconds)
        code,method,final,elapsed=probe(url,a.timeout,retry_not_found=(field=="img"))
        HOST_LAST_REQUEST[host]=time.monotonic()
        return {"field":field,"url":url,"status":code,"classification":classify(code,method),"method":method,"final_url":final,"elapsed_seconds":round(elapsed,3),"reference_count":len(refs),"references":refs}

    # Dispatch at most one URL per host at a time. A host returns to the end
    # of the ready queue after each response, so a large seller/CDN queue cannot
    # occupy every worker while other hosts wait behind its rate limiter.
    host_queues=defaultdict(deque)
    host_order=[]
    for index,item in enumerate(items):
        host=(urlsplit(item[0][1]).hostname or "").lower()
        if host not in host_queues: host_order.append(host)
        host_queues[host].append((index,item))
    ready_hosts=deque(host_order)
    rows_by_index={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        active={}
        def dispatch():
            while ready_hosts and len(active)<a.workers:
                host=ready_hosts.popleft()
                index,item=host_queues[host].popleft()
                future=pool.submit(one,item,host)
                active[future]=(host,index)
        dispatch()
        completed=0
        while active:
            done,_=wait(active,return_when=FIRST_COMPLETED)
            for future in sorted(done,key=lambda f:active[f][1]):
                host,index=active.pop(future)
                rows_by_index[index]=future.result()
                completed+=1
                if host_queues[host]: ready_hosts.append(host)
                if completed==1 or completed%25==0 or completed==len(items):
                    print(f"URL audit progress: {completed:,}/{len(items):,} completed",flush=True)
            dispatch()
    rows=[rows_by_index[index] for index in range(len(items))]
    a.output.mkdir(parents=True,exist_ok=True)
    counts=Counter(x["classification"] for x in rows)
    payload={"generated_at_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"unique_urls_checked":len(rows),"unique_urls_in_catalogues":len(unique),"batch_offset":a.offset,"host_delay_seconds":a.host_delay,"scope":"HTTP reachability only; no price, inventory, terms, or visual-match verification","summary":dict(counts),"results":rows}
    (a.output/"url-audit.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    with (a.output/"url-audit.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["field","url","status","classification","method","final_url","elapsed_seconds","reference_count"]);w.writeheader()
        for row in rows: w.writerow({k:row[k] for k in w.fieldnames})
    triage=expand_product_triage(rows)
    with (a.output/"product-url-triage.csv").open("w",encoding="utf-8-sig",newline="") as f:
        fields=["catalogue","product_id","seller","product_name","field","url","http_status","classification","method","final_url"]
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(triage)
    seller_counts=Counter((x["seller"] or "미분류",x["classification"]) for x in triage)
    (a.output/"product-url-triage-summary.json").write_text(json.dumps({
        "generated_at_utc":payload["generated_at_utc"],
        "product_url_references":len(triage),
        "unique_products_referenced":len({(x["catalogue"],x["product_id"]) for x in triage if x["product_id"]}),
        "seller_classification_counts":[{"seller":seller,"classification":classification,"count":count} for (seller,classification),count in sorted(seller_counts.items())],
        "note":"URL reachability only. No price, stock, product identity, or visual image match is verified. Catalogue files are not modified."
    },ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Checked {len(rows):,}/{len(unique):,} unique URLs from offset {a.offset:,}: {dict(counts)}")
    print("403/429 are blocked/rate-limited, not proof of dead links.")
    return 0
if __name__=="__main__": raise SystemExit(main())
